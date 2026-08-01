# Philippine Bank Check Writer — Windows Quickstart

A desktop app that fills in the *variable* parts of a check (date, payee,
amount in figures, amount in words, memo) and prints them at exact
positions onto your **pre-printed check stock** — it never draws borders,
logos, or the bank's own layout, only the text.

> ⚠️ **Every bank's coordinates need calibration.** The positions in
> `bank_profiles.json` are reasonable starting estimates for typical PH
> check layouts, not verified measurements of any specific bank's actual
> check book. Check layouts vary by bank, by account type (personal vs.
> business), and sometimes by print run. **Always calibrate and test-print
> on a voided/spare check before using this on a real one.**

---

## 1. Install Python (if you don't have it)

Download and install Python 3.11+ from https://www.python.org/downloads/
During install, check **"Add python.exe to PATH"**. The standard
python.org installer includes Tkinter (the GUI toolkit this app uses)
automatically — no extra steps needed.

## 2. Set up the project

Open PowerShell and navigate to the folder containing these files:

```powershell
cd D:\Mine\checkwriter
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> If PowerShell blocks the activation script, run this once (as your
> normal user, not admin):
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
> ```

## 3. Run it

```powershell
python app.py
```

A window opens with: bank dropdown, check number, date, payee, amount,
a live "amount in words" preview, memo, and Preview / Print / Save buttons.

---

## 4. Calibrating a bank profile (do this before printing anything real)

Every bank's check layout is different, and even within one bank the
exact position can shift a little between print batches — so treat the
included coordinates as a first draft.

1. In the app, select the bank from the dropdown.
2. Menu: **Tools → Generate calibration sheet for selected bank...**
   Save it somewhere convenient.
3. Print that calibration PDF **directly onto a spare/voided check** from
   that bank (or print it on plain paper and hold it up to the light
   against a real check).
4. The sheet shows a ruler grid in inches, measured from the check's
   top-left corner. Read off where each field should sit:
   - Where does "Date" go?
   - Where does "Pay to the order of" start?
   - Where does the amount-in-figures box start?
   - Where does the amount-in-words line start, and how many characters
     fit before it needs to wrap to a second line?
   - Where's a safe blank spot for a memo line?
5. Open `bank_profiles.json` in a text editor (or Tools → Open
   bank_profiles.json for editing) and update the `x`/`y` values (and
   `page_width_in` / `page_height_in` if the check itself is a different
   size than assumed) for that bank.
6. Back in the app: **Tools → Reload bank profiles**.
7. Fill in test data, hit **Preview**, and check the PDF against your
   ruler measurements again before trying an actual print.
8. Do a real test print on a voided/cancelled check first. Small
   adjustments (a few points, i.e. fractions of an inch) are common —
   printers have their own margins too.

### Tips for getting it right
- Your printer's own margins matter. If text is consistently off by the
  same amount in one direction across every field, it's often a printer
  margin issue rather than a wrong coordinate — check your printer's
  page setup for "borderless" or "actual size" (not "fit to page").
- `amount_words_line1` / `amount_words_line2` have a `max_chars` setting
  that controls when the text wraps to the second line — tune this to
  match how much horizontal space is actually available before the words
  would run into the printed edge of the check.
- Keep `bank_profiles.json` in version control or backed up once you've
  dialed in a bank's coordinates — you won't want to recalibrate from
  scratch later.

---

## 5. Where things are saved

- Generated check PDFs: `checks/` folder (auto-created next to `app.py`)
- A running log of every check you generate: `check_register.csv` in the
  same folder — timestamp, bank, check no., date, payee, amount, amount
  in words, and memo. Good for reconciling against your bank statement.

## 6. Printing

- **Preview** opens the PDF in your default PDF viewer so you can check
  it before committing paper.
- **Print** sends it straight to your default printer (after a
  confirmation dialog) using Windows' built-in "print" file action.
- **Save PDF As...** lets you save a copy elsewhere, e.g. to print later
  from a different computer.

Make sure your check stock is loaded in the correct orientation and tray
before hitting Print — most printers need pre-printed stock fed a
specific way, and there's no universal standard for this.

---

## Files in this project

| File | Purpose |
|---|---|
| `app.py` | Main GUI application — run this |
| `pdf_generator.py` | Draws the check fields onto a PDF at exact coordinates |
| `amount_to_words.py` | Converts a peso amount into check-writing words |
| `calibration.py` | Generates the ruler-grid calibration sheet |
| `bank_profiles.json` | Per-bank field coordinates — **edit this to calibrate** |
| `requirements.txt` | Python dependencies (just `reportlab`) |

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'tkinter'` | Reinstall Python from python.org (not a minimal/embeddable build), making sure to not deselect optional features during install |
| Text prints in the wrong spot | Recalibrate that bank's profile (see above); also check your printer isn't scaling the page ("fit to page" should be off, use "actual size / 100%") |
| Amount in words runs off the edge | Lower `max_chars` for that bank's `amount_words_line1` in `bank_profiles.json` so it wraps to line 2 sooner |
| Nothing happens when clicking Print | Check you have a default printer set in Windows Settings → Printers & Scanners |
| PowerShell won't run `Activate.ps1` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then retry |

## Extending it

- Add more bank profiles by copying an existing entry in
  `bank_profiles.json` and calibrating it
- Add a running balance / linked ledger by expanding `check_register.csv`
  handling in `app.py`
- Add a "void check" watermark option for spoiled checks
- Add per-user signature image overlay if you want a scanned signature
  printed too (note: many banks and auditors discourage printed
  signatures for security reasons — a wet signature is usually preferred)
