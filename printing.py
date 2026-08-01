"""
printing.py

Robust Windows printing for the check writer.

os.startfile(path, "print") relies on some installed app having
registered a "print" shell verb for .pdf files -- if nothing has (no
Adobe Reader, a browser-only PDF association, etc.), Windows raises
WinError 1155 ("No application is associated with the specified file
for this operation"). That's exactly the error you hit.

This module fixes it two ways:

1. PREFERRED: drive SumatraPDF (free, portable, no install) in
   command-line mode to print directly to a named printer. This talks to
   the Windows print driver the same way for any brand (Epson, Brother,
   Canon, ...) since Sumatra doesn't care about the printer, only about
   sending a rendered page to whatever driver Windows already has
   installed for it.

2. FALLBACK: the old os.startfile(path, "print") approach, in case you'd
   rather not grab Sumatra -- now with a clear error message instead of
   a crash when WinError 1155 happens, and a suggestion of what to do.

Printer discovery uses pywin32 if installed (optional); if it's not
present, printer selection just falls back to "system default".
"""

import os
import sys
import shutil
import subprocess

try:
    import win32print  # from pywin32; optional
    import win32ui
    import win32con
    HAVE_WIN32PRINT = True
except ImportError:
    HAVE_WIN32PRINT = False


class PrintError(Exception):
    """Raised with a human-readable, actionable message."""
    pass


# ---------------- printer discovery ----------------

def list_printers():
    """Returns a list of installed printer names, or [] if pywin32 isn't
    available / none are found. Does not raise."""
    if not HAVE_WIN32PRINT:
        return []
    try:
        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        printers = win32print.EnumPrinters(flags)
        return sorted(p[2] for p in printers)  # p[2] is the printer name
    except Exception:
        return []


def get_default_printer():
    if not HAVE_WIN32PRINT:
        return None
    try:
        return win32print.GetDefaultPrinter()
    except Exception:
        return None


# ---------------- SumatraPDF discovery ----------------

def find_sumatra_path():
    """
    Looks for SumatraPDF.exe in, in order:
      1. SUMATRA_PDF_PATH environment variable (if set)
      2. Next to this script (project folder)
      3. Common install locations
      4. Anywhere on PATH
    Returns the path if found, else None.
    """
    candidates = []

    env_path = os.environ.get("SUMATRA_PDF_PATH")
    if env_path:
        candidates.append(env_path)

    app_dir = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(app_dir, "SumatraPDF.exe"))
    candidates.append(os.path.join(app_dir, "tools", "SumatraPDF.exe"))

    candidates.append(r"C:\Program Files\SumatraPDF\SumatraPDF.exe")
    candidates.append(r"C:\Program Files (x86)\SumatraPDF\SumatraPDF.exe")
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        candidates.append(os.path.join(local_appdata, "SumatraPDF", "SumatraPDF.exe"))

    for path in candidates:
        if path and os.path.isfile(path):
            return path

    found_on_path = shutil.which("SumatraPDF.exe") or shutil.which("SumatraPDF")
    if found_on_path:
        return found_on_path

    return None


# ---------------- printing ----------------

def print_with_sumatra(pdf_path, printer_name=None, sumatra_path=None):
    """
    Prints pdf_path using SumatraPDF's command-line mode.
    Raises PrintError with a clear message on failure.
    """
    sumatra = sumatra_path or find_sumatra_path()
    if not sumatra:
        raise PrintError("SumatraPDF.exe was not found.")

    # "noscale" keeps the check's exact custom page size instead of the
    # printer driver shrinking/fitting it to a standard paper size --
    # critical for keeping fields aligned with pre-printed check stock.
    args = [sumatra, "-print-settings", "noscale"]

    if printer_name:
        args += ["-print-to", printer_name]
    else:
        args += ["-print-to-default"]

    args += ["-silent", pdf_path]

    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise PrintError(f"Could not run SumatraPDF at: {sumatra}")
    except subprocess.TimeoutExpired:
        raise PrintError("Printing timed out. Check that the printer is on, "
                          "connected, and not paused/out of paper.")

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise PrintError(
            f"SumatraPDF reported an error trying to print to "
            f"'{printer_name or '(default printer)'}'"
            + (f":\n{detail}" if detail else ".")
        )


def print_with_gdi(profile, payee, amount, date_str, memo, printer_name=None,
                    doc_name="Check"):
    """
    Prints a check directly to a Windows printer using GDI -- no PDF file,
    external viewer, or SumatraPDF involved at all, just pywin32 talking
    straight to the printer driver. This is the most "automatic" option:
    it needs nothing beyond `pip install pywin32`.

    Because text is drawn at an absolute pixel offset from the printer
    page's top-left corner (derived from the printer's own reported DPI),
    there's no PDF page-size/scaling step to go wrong -- whatever paper
    size the printer driver is currently set to, the check fields still
    land at the correct physical offset from the top-left of whatever is
    fed through.

    Raises PrintError with a clear message on failure.
    """
    if not HAVE_WIN32PRINT:
        raise PrintError("pywin32 is not installed (needed for direct GDI printing). "
                          "Run: pip install pywin32")

    from pdf_generator import build_check_fields  # local import: keeps a hard
                                                    # reportlab dependency out of
                                                    # callers that only need printing

    try:
        fields, _words = build_check_fields(profile, payee, amount, date_str, memo)
    except ValueError as e:
        raise PrintError(str(e))

    target_printer = printer_name or get_default_printer()
    if not target_printer:
        raise PrintError("No printer specified and no Windows default printer is set.")

    try:
        dc = win32ui.CreateDC()
        dc.CreatePrinterDC(target_printer)
    except Exception as e:
        raise PrintError(f"Could not open printer '{target_printer}': {e}")

    try:
        dpi_x = dc.GetDeviceCaps(win32con.LOGPIXELSX)
        dpi_y = dc.GetDeviceCaps(win32con.LOGPIXELSY)

        dc.StartDoc(doc_name)
        dc.StartPage()

        for field in fields:
            x_px = int(round(field["x"] * dpi_x))
            y_px = int(round(field["y"] * dpi_y))
            height_px = int(round(field["font_size"] * dpi_y / 72.0))

            font = win32ui.CreateFont({
                "name": "Arial",
                "height": height_px,
                "weight": 400,
            })
            dc.SelectObject(font)
            dc.TextOut(x_px, y_px, field["text"])

        dc.EndPage()
        dc.EndDoc()
    except Exception as e:
        try:
            dc.AbortDoc()
        except Exception:
            pass
        raise PrintError(f"Printing to '{target_printer}' failed partway through: {e}")
    finally:
        try:
            dc.DeleteDC()
        except Exception:
            pass


def print_with_shell_verb(pdf_path):
    """
    Old approach: ask Windows to run the file's registered 'print' verb.
    Raises PrintError with a clear explanation on WinError 1155.
    """
    if not sys.platform.startswith("win"):
        raise PrintError("Direct printing via shell verb is Windows-only.")

    try:
        os.startfile(pdf_path, "print")  # noqa: F821 (Windows-only builtin)
    except OSError as e:
        if getattr(e, "winerror", None) == 1155:
            raise PrintError(
                "Windows has no application registered to handle 'print' for "
                "PDF files (WinError 1155). Either install SumatraPDF for "
                "reliable direct printing, or set a default PDF app "
                "(e.g. Adobe Acrobat Reader) under "
                "Settings > Apps > Default apps > search '.pdf'."
            )
        raise PrintError(f"Windows could not print the file automatically ({e}).")


def print_pdf(pdf_path, printer_name=None, sumatra_path=None, check_data=None):
    """
    Main entry point used by the app. Tries, in order:

      1. Direct GDI printing (needs only `pip install pywin32`, no
         external tools) -- used if `check_data` is provided, i.e. the
         caller has the check's profile/payee/amount/date/memo on hand,
         not just a rendered PDF path.
      2. SumatraPDF, if installed -- prints the actual PDF file, works
         with any printer brand and a specific printer name.
      3. The OS shell "print" verb -- only works if some app has
         registered that action for .pdf, and only targets the current
         Windows default printer.

    `check_data`, if given, should be a dict with keys: profile, payee,
    amount, date_str, memo.

    Raises PrintError with an actionable message if everything fails --
    callers should catch this and fall back to opening the PDF for
    manual printing.

    Returns a string naming which method succeeded: "gdi", "sumatra", or
    "shell_verb".
    """
    if check_data is not None and HAVE_WIN32PRINT:
        print_with_gdi(
            profile=check_data["profile"],
            payee=check_data["payee"],
            amount=check_data["amount"],
            date_str=check_data["date_str"],
            memo=check_data["memo"],
            printer_name=printer_name,
        )
        return "gdi"

    sumatra = sumatra_path or find_sumatra_path()
    if sumatra:
        print_with_sumatra(pdf_path, printer_name=printer_name, sumatra_path=sumatra)
        return "sumatra"

    # No Sumatra available -- try the shell verb, but only if the user
    # didn't specifically ask for a non-default printer (the shell verb
    # can only target whatever Windows' default printer is).
    if printer_name and printer_name != get_default_printer():
        raise PrintError(
            f"Printing to a specific printer ('{printer_name}') requires "
            f"either pywin32 (pip install pywin32) or SumatraPDF, neither of "
            f"which was usable here. Or switch '{printer_name}' to be your "
            f"Windows default printer and try again."
        )

    print_with_shell_verb(pdf_path)
    return "shell_verb"