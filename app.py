"""
app.py -- Philippine Bank Check Writer (desktop GUI)

Run with:
    python app.py

Features:
  - Pick a bank profile (see bank_profiles.json)
  - Fill in payee, amount, date, memo
  - Preview the generated PDF before printing
  - Print directly, or save the PDF to print later
  - Keeps a simple CSV register of checks you've issued
  - Built-in calibration sheet generator (Tools menu) to help you line up
    fields precisely on your actual check stock

Formatting conventions enforced by this app (standard check-writing /
OCR-clearing practice):
  - Date is entered and printed as numeric MM-DD-YYYY (never spelled out),
    since automated clearing/OCR systems expect a strict numeric format.
  - Payee should be the full legal name (no abbreviations) -- this is on
    the user to type correctly; the app does not alter what's typed.
  - Amount in figures is printed as plain "1,250.50" with no currency
    symbol baked into the box (banks expect the peso sign, if used, to
    sit outside the printed amount box, usually pre-printed on the stock).
  - Amount in words gets asterisks/dashes appended to fill the remaining
    line so nothing can be inserted after it.
"""

import os
import re
import sys
import csv
import json
import datetime
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from pdf_generator import generate_check_pdf
from amount_to_words import amount_to_peso_words
from calibration import generate_calibration_sheet
import printing

# When packaged with PyInstaller (--onefile), sys.frozen is True and
# the app runs out of a temporary extraction folder (_MEIxxxxx) --
# NOT the folder the .exe actually sits in. We want bank_profiles.json,
# checks/, and check_register.csv to live next to the .exe itself (so
# they're editable and persist between runs), so resolve APP_DIR to
# the .exe's own folder when frozen, and to this script's folder
# otherwise (normal `python app.py` use).
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))

PROFILES_PATH = os.path.join(APP_DIR, "bank_profiles.json")
OUTPUT_DIR = os.path.join(APP_DIR, "checks")
REGISTER_PATH = os.path.join(APP_DIR, "check_register.csv")

# If bank_profiles.json was bundled into the exe (via --add-data), this
# is where PyInstaller extracted it to at runtime -- used as a one-time
# fallback/default if the real file isn't next to the exe yet.
_BUNDLED_PROFILES_PATH = os.path.join(
    getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))),
    "bank_profiles.json"
)

# Strict numeric MM-DD-YYYY, e.g. 07-15-2026. This is the format most
# PH clearing/OCR systems expect -- never spell out the month.
DATE_RE = re.compile(r"^(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])-(\d{4})$")


def load_profiles():
    # First run after a fresh build/copy: bank_profiles.json isn't next
    # to the exe yet. Seed it from the bundled default (if one was
    # packaged in) instead of crashing, so the app still starts and the
    # user has a file they can immediately edit/calibrate in place.
    if not os.path.isfile(PROFILES_PATH):
        if os.path.isfile(_BUNDLED_PROFILES_PATH):
            with open(_BUNDLED_PROFILES_PATH, "r", encoding="utf-8") as src:
                bundled_data = src.read()
            with open(PROFILES_PATH, "w", encoding="utf-8") as dst:
                dst.write(bundled_data)
        else:
            raise FileNotFoundError(
                f"bank_profiles.json was not found at:\n{PROFILES_PATH}\n\n"
                f"Place a bank_profiles.json file next to the .exe and restart."
            )

    with open(PROFILES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {name: profile for name, profile in data.items() if not name.startswith("_")}


def append_to_register(row):
    file_exists = os.path.isfile(REGISTER_PATH)
    with open(REGISTER_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Timestamp", "Bank", "Check No.", "Date", "Payee", "Amount", "Amount in Words", "Memo"])
        writer.writerow(row)


def open_file_with_default_app(path):
    """Open a file with the OS default application (works on Windows/macOS/Linux)."""
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa: F821 (Windows-only builtin)
    elif sys.platform == "darwin":
        subprocess.call(["open", path])
    else:
        subprocess.call(["xdg-open", path])


def print_file_default(path):
    """Kept only as a last-resort manual fallback: just open the PDF so
    the user can print it themselves (e.g. via Ctrl+P)."""
    open_file_with_default_app(path)


class CheckWriterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Philippine Bank Check Writer")
        self.resizable(False, False)

        os.makedirs(OUTPUT_DIR, exist_ok=True)

        self.profiles = load_profiles()
        self.last_pdf_path = None
        self.last_check_data = None

        self._build_menu()
        self._build_form()

    # ---------------- UI construction ----------------

    def _build_menu(self):
        menubar = tk.Menu(self)

        tools_menu = tk.Menu(menubar, tearoff=0)
        tools_menu.add_command(label="Generate calibration sheet for selected bank...",
                                command=self.on_generate_calibration)
        tools_menu.add_command(label="Open bank_profiles.json for editing",
                                command=self.on_edit_profiles)
        tools_menu.add_command(label="Reload bank profiles", command=self.on_reload_profiles)
        menubar.add_cascade(label="Tools", menu=tools_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About / Calibration guide", command=self.on_show_help)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.config(menu=menubar)

    def _build_form(self):
        pad = {"padx": 10, "pady": 6}
        frame = ttk.Frame(self)
        frame.grid(row=0, column=0, sticky="nsew")

        row = 0
        ttk.Label(frame, text="Bank / Check Layout:").grid(row=row, column=0, sticky="w", **pad)
        self.bank_var = tk.StringVar(value=next(iter(self.profiles)))
        self.bank_combo = ttk.Combobox(frame, textvariable=self.bank_var,
                                        values=list(self.profiles.keys()),
                                        state="readonly", width=40)
        self.bank_combo.grid(row=row, column=1, sticky="w", **pad)
        row += 1

        ttk.Label(frame, text="Printer:").grid(row=row, column=0, sticky="w", **pad)
        printers = printing.list_printers()
        default_printer = printing.get_default_printer()
        printer_options = ["(system default)"] + printers
        self.printer_var = tk.StringVar(
            value=default_printer if default_printer else "(system default)"
        )
        self.printer_combo = ttk.Combobox(frame, textvariable=self.printer_var,
                                           values=printer_options, state="readonly", width=40)
        self.printer_combo.grid(row=row, column=1, sticky="w", **pad)
        row += 1

        if printing.HAVE_WIN32PRINT:
            engine_note = "Direct printing: enabled (pywin32) -- fully automatic"
        elif printing.find_sumatra_path():
            engine_note = "Direct printing: enabled via SumatraPDF"
        else:
            engine_note = "Direct printing: not available -- run 'pip install pywin32' (see Help)"
        ttk.Label(frame, text=engine_note, foreground="#777", font=("", 8)).grid(
            row=row, column=1, sticky="w", padx=10)
        row += 1

        ttk.Label(frame, text="Check No. (for your records only):").grid(row=row, column=0, sticky="w", **pad)
        self.check_no_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.check_no_var, width=42).grid(row=row, column=1, sticky="w", **pad)
        row += 1

        # --- Date: strict numeric MM-DD-YYYY, never spelled out ---
        ttk.Label(frame, text="Date (MM-DD-YYYY):").grid(row=row, column=0, sticky="w", **pad)
        today = datetime.date.today().strftime("%m-%d-%Y")
        self.date_var = tk.StringVar(value=today)
        date_entry = ttk.Entry(frame, textvariable=self.date_var, width=42)
        date_entry.grid(row=row, column=1, sticky="w", **pad)
        row += 1

        self.date_hint_var = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.date_hint_var, foreground="#a33",
                  font=("", 8)).grid(row=row, column=1, sticky="w", padx=10)
        date_entry.bind("<KeyRelease>", self.on_date_changed)
        row += 1

        ttk.Label(frame, text="Pay to the order of:").grid(row=row, column=0, sticky="w", **pad)
        self.payee_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.payee_var, width=42).grid(row=row, column=1, sticky="w", **pad)
        row += 1

        ttk.Label(frame, text="(Use the full legal name -- avoid abbreviations)",
                  foreground="#777", font=("", 8)).grid(row=row, column=1, sticky="w", padx=10)
        row += 1

        ttk.Label(frame, text="Amount (numbers, e.g. 1234.56):").grid(row=row, column=0, sticky="w", **pad)
        self.amount_var = tk.StringVar()
        amount_entry = ttk.Entry(frame, textvariable=self.amount_var, width=42)
        amount_entry.grid(row=row, column=1, sticky="w", **pad)
        amount_entry.bind("<KeyRelease>", self.on_amount_changed)
        row += 1

        ttk.Label(frame, text="Amount in figures (preview):").grid(row=row, column=0, sticky="w", **pad)
        self.figures_var = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.figures_var, foreground="#444").grid(
            row=row, column=1, sticky="w", **pad)
        row += 1

        ttk.Label(frame, text="Amount in words (preview):").grid(row=row, column=0, sticky="w", **pad)
        self.words_var = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.words_var, foreground="#444",
                  wraplength=320, justify="left").grid(row=row, column=1, sticky="w", **pad)
        row += 1

        ttk.Label(frame, text="Memo (optional):").grid(row=row, column=0, sticky="w", **pad)
        self.memo_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.memo_var, width=42).grid(row=row, column=1, sticky="w", **pad)
        row += 1

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=row, column=0, columnspan=2, pady=(12, 4))
        ttk.Button(btn_frame, text="Preview", command=self.on_preview).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Print", command=self.on_print).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Save PDF As...", command=self.on_save_as).pack(side="left", padx=5)
        row += 1

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(frame, textvariable=self.status_var, foreground="#006600").grid(
            row=row, column=0, columnspan=2, sticky="w", padx=10, pady=(4, 10))

    # ---------------- event handlers ----------------

    def on_date_changed(self, event=None):
        text = self.date_var.get().strip()
        if not text:
            self.date_hint_var.set("")
            return
        if DATE_RE.match(text):
            self.date_hint_var.set("")
        else:
            self.date_hint_var.set("Use numeric MM-DD-YYYY, e.g. 07-15-2026 (no spelled-out months)")

    def on_amount_changed(self, event=None):
        text = self.amount_var.get().strip()
        if not text:
            self.words_var.set("")
            self.figures_var.set("")
            return
        try:
            amount = float(text)
            if amount <= 0:
                raise ValueError
            self.words_var.set(amount_to_peso_words(amount))
            # Plain decimal notation, no currency symbol baked in --
            # the peso sign belongs outside the printed box, usually
            # already pre-printed on the check stock itself.
            self.figures_var.set(f"{amount:,.2f}")
        except ValueError:
            self.words_var.set("(enter a valid positive amount)")
            self.figures_var.set("")

    def _validate_and_build(self):
        bank = self.bank_var.get()
        if bank not in self.profiles:
            messagebox.showerror("Error", "Please choose a valid bank profile.")
            return None

        payee = self.payee_var.get().strip()
        if not payee:
            messagebox.showerror("Error", "Please enter a payee (Pay to the order of).")
            return None

        try:
            amount = float(self.amount_var.get().strip())
            if amount <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Please enter a valid positive amount, e.g. 1234.56")
            return None

        date_str = self.date_var.get().strip() or datetime.date.today().strftime("%m-%d-%Y")
        if not DATE_RE.match(date_str):
            messagebox.showerror(
                "Error",
                "Date must be numeric MM-DD-YYYY (e.g. 07-15-2026) -- "
                "spelled-out months aren't OCR/clearing-safe."
            )
            return None

        memo = self.memo_var.get().strip()
        check_no = self.check_no_var.get().strip()

        profile = self.profiles[bank]
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_payee = "".join(c if c.isalnum() else "_" for c in payee)[:30]
        filename = f"check_{safe_payee}_{timestamp}.pdf"
        output_path = os.path.join(OUTPUT_DIR, filename)

        words = generate_check_pdf(
            profile=profile,
            payee=payee,
            amount=amount,
            date_str=date_str,
            memo=memo,
            output_path=output_path,
            check_no=check_no,
        )

        append_to_register([
            datetime.datetime.now().isoformat(timespec="seconds"),
            bank, check_no, date_str, payee, f"{amount:.2f}", words, memo
        ])

        self.last_pdf_path = output_path
        self.last_check_data = {
            "profile": profile,
            "payee": payee,
            "amount": amount,
            "date_str": date_str,
            "memo": memo,
        }
        return output_path

    def on_preview(self):
        path = self._validate_and_build()
        if not path:
            return
        self.status_var.set(f"Preview generated: {os.path.basename(path)}")
        try:
            open_file_with_default_app(path)
        except Exception as e:
            messagebox.showwarning(
                "Couldn't auto-open PDF",
                f"The PDF was created at:\n{path}\n\nbut couldn't be opened automatically ({e})."
            )

    def on_print(self):
        path = self._validate_and_build()
        if not path:
            return

        selected_printer = self.printer_var.get()
        printer_name = None if selected_printer == "(system default)" else selected_printer

        confirm = messagebox.askyesno(
            "Confirm print",
            "Make sure your check stock is loaded correctly in the printer "
            "(right orientation, right tray).\n\n"
            f"Send this check to '{selected_printer}' now?"
        )
        if not confirm:
            self.status_var.set("Print cancelled. PDF saved for manual printing.")
            return

        try:
            method = printing.print_pdf(
                path, printer_name=printer_name, check_data=self.last_check_data
            )
            method_labels = {
                "gdi": "direct printing (pywin32)",
                "sumatra": "SumatraPDF",
                "shell_verb": "Windows default handler",
            }
            label = method_labels.get(method, method)
            self.status_var.set(f"Sent to printer via {label}: {os.path.basename(path)}")
        except printing.PrintError as e:
            self.status_var.set("Automatic printing failed -- see dialog.")
            choice = messagebox.askyesno(
                "Automatic printing failed",
                f"{e}\n\nThe PDF is saved at:\n{path}\n\n"
                f"Open it now so you can print manually (Ctrl+P)?"
            )
            if choice:
                open_file_with_default_app(path)
        except Exception as e:
            messagebox.showerror("Print failed", f"Unexpected error: {e}\n\n"
                                                   f"The PDF is saved at:\n{path}")

    def on_save_as(self):
        path = self._validate_and_build()
        if not path:
            return
        dest = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=os.path.basename(path),
        )
        if dest:
            with open(path, "rb") as src, open(dest, "wb") as dst:
                dst.write(src.read())
            self.status_var.set(f"Saved to {dest}")

    def on_generate_calibration(self):
        bank = self.bank_var.get()
        profile = self.profiles[bank]
        dest = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=f"calibration_{bank}.pdf",
        )
        if not dest:
            return
        generate_calibration_sheet(profile, dest)
        self.status_var.set(f"Calibration sheet saved: {os.path.basename(dest)}")
        messagebox.showinfo(
            "Calibration sheet ready",
            "Print this onto your actual check stock (or hold a printed copy up "
            "against it) and read off the inch coordinates for each field.\n\n"
            "Then update those x/y values for this bank in bank_profiles.json."
        )
        open_file_with_default_app(dest)

    def on_edit_profiles(self):
        open_file_with_default_app(PROFILES_PATH)

    def on_reload_profiles(self):
        self.profiles = load_profiles()
        self.bank_combo["values"] = list(self.profiles.keys())
        printers = printing.list_printers()
        self.printer_combo["values"] = ["(system default)"] + printers
        self.status_var.set("Bank profiles and printer list reloaded.")

    def on_show_help(self):
        if printing.HAVE_WIN32PRINT:
            engine_status = "pywin32 direct printing: available (this is what's being used)"
        elif printing.find_sumatra_path():
            engine_status = f"SumatraPDF: found at {printing.find_sumatra_path()}"
        else:
            engine_status = "Neither pywin32 nor SumatraPDF found -- automatic printing is unavailable"
        messagebox.showinfo(
            "About / Calibration guide",
            "This tool prints ONLY the variable text (date, payee, amount, memo) "
            "positioned to line up with your bank's pre-printed check paper.\n\n"
            "Coordinates in bank_profiles.json are starting estimates and must be "
            "calibrated against your real check stock:\n"
            "1. Tools -> Generate calibration sheet for selected bank\n"
            "2. Print it on your check stock (or a spare/voided check)\n"
            "3. Read off the inch position of each field from the ruler grid\n"
            "4. Update those x/y numbers in bank_profiles.json\n"
            "5. Reload profiles and do a test print on a voided check before "
            "using this for a real one.\n\n"
            f"{engine_status}\n\n"
            "For fully automatic printing with no extra downloads, just run:\n"
            "    pip install pywin32\n"
            "in your virtual environment and restart the app."
        )


if __name__ == "__main__":
    try:
        app = CheckWriterApp()
        app.mainloop()
    except Exception as e:
        # Show a real dialog instead of a silent console crash --
        # matters most for the packaged .exe, where there's no console
        # window to read the traceback from.
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Check Writer failed to start", str(e))
        except Exception:
            pass
        raise