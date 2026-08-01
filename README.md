# ✍️ CheckWriterApp

A desktop application for writing Philippine bank cheques — converts numeric amounts to words, fills cheque fields, 
generates a PDF preview, and sends to the printer. Built with Python, Flask (backend logic), ReportLab (PDF generation), 
and packaged as a standalone `.exe` via PyInstaller.

---

## 📁 Project Structure

```
CheckWriterApp/
├── app.py                  # Main entry point — Flask app & GUI launcher
├── amount_to_words.py      # Converts numeric amount → written words (Philippine format)
├── pdf_generator.py        # Renders cheque layout to PDF using ReportLab
├── printing.py             # Sends generated PDF to the printer
├── calibration.py          # Cheque field position calibration tool
├── bank_profiles.json      # Bank-specific cheque layout profiles
├── check_register.csv      # Log/register of printed cheques
├── requirements.txt        # Python dependencies
├── app.spec                # PyInstaller build config
├── build.bat               # Windows build script
├── quickstart.md           # Quick usage guide
└── checks/                 # Output folder for generated cheque PDFs
```

---

## 🔄 Application Flow

```mermaid
flowchart TD
    A([User Launches App]) --> B[app.py starts Flask server\n& loads GUI]
    B --> C[User selects Bank Profile\nfrom bank_profiles.json]
    C --> D[User fills in cheque fields:\nPayee, Date, Amount]
    D --> E[amount_to_words.py\nConverts amount to written words]
    E --> F{Preview or Print?}
    F -->|Preview| G[pdf_generator.py\nRenders cheque to PDF]
    G --> H[PDF opened for preview\nin checks/ folder]
    F -->|Print| G
    G --> I[printing.py\nSends PDF to printer]
    I --> J[Cheque entry logged\nto check_register.csv]
    J --> K([Done])
```

---

## 🏦 Bank Profile Loading Flow

```mermaid
flowchart LR
    A[bank_profiles.json] -->|Load on startup| B[app.py]
    B --> C[Populate bank selector dropdown]
    C --> D[User picks bank]
    D --> E[Profile defines field positions\nlayout dimensions\nfont sizes]
    E --> F[pdf_generator.py uses\nprofile to place fields\non cheque template]
```

---

## 💰 Amount to Words Flow

```mermaid
flowchart TD
    A([Input: Numeric Amount\ne.g. 12500.75]) --> B{Has decimal?}
    B -->|Yes| C[Split into\npesos and centavos]
    B -->|No| D[Treat as whole pesos]
    C --> E[Convert pesos to words]
    C --> F[Convert centavos to words]
    D --> E
    E --> G[Combine:\nPESOS amount AND xx/100]
    F --> G
    G --> H([Output: Written string\ne.g. TWELVE THOUSAND FIVE HUNDRED PESOS AND 75/100])
```

---

## 📄 PDF Generation Flow

```mermaid
flowchart TD
    A([pdf_generator.py called]) --> B[Load bank profile\nfield coordinates]
    B --> C[Create ReportLab canvas\nmatching cheque dimensions]
    C --> D[Place text fields:\n• Date\n• Payee name\n• Amount in numbers\n• Amount in words]
    D --> E[Apply font size\n& positioning from profile]
    E --> F[Save PDF to checks/ folder]
    F --> G([Return PDF path])
```

---

## 🖨️ Print Flow

```mermaid
flowchart TD
    A([printing.py called\nwith PDF path]) --> B{OS detected}
    B -->|Windows| C[Use win32print or\nShellExecute to print]
    B -->|Other| D[Use lp / lpr command]
    C --> E[Send PDF to\ndefault/selected printer]
    D --> E
    E --> F([Print job submitted])
```

---

## 🔧 Calibration Tool

```mermaid
flowchart TD
    A([Run calibration.py]) --> B[Load blank cheque template]
    B --> C[User adjusts field\nX/Y coordinates interactively]
    C --> D[Preview placement on cheque]
    D --> E{Satisfied?}
    E -->|No| C
    E -->|Yes| F[Save updated coordinates\nto bank_profiles.json]
    F --> G([Calibration saved])
```

---

## 🛠️ Tech Stack

| Component | Technology |
|---|---|
| App Entry Point | Python / Flask |
| GUI | Tkinter or Flask web UI |
| PDF Generation | ReportLab |
| Amount Conversion | Custom Python logic |
| Printing | win32print / OS shell |
| Build/Packaging | PyInstaller |
| Bank Profiles | JSON |
| Cheque Register | CSV |

---

## 🚀 Getting Started

### Prerequisites
- Python 3.8+
- pip

### Install dependencies
```bash
pip install -r requirements.txt
```

### Run the app
```bash
python app.py
```

### Build standalone `.exe` (Windows)
```bash
build.bat
```
Or manually:
```bash
pyinstaller app.spec
```
The executable will be output to `build/app/`.

---

## 📋 Quick Usage

1. Launch the app
2. Select your bank from the dropdown
3. Fill in the **Payee**, **Date**, and **Amount**
4. Click **Preview** to review the generated cheque PDF
5. Click **Print** to send directly to your printer
6. Cheque details are automatically saved to `check_register.csv`

> For field calibration per bank, run `calibration.py` and adjust coordinates as needed.

---

## 📂 Output

Generated cheque PDFs are saved in the `checks/` folder with a timestamped filename.

---

## 👤 Author

**Vince** — [eyyVince](https://github.com/eyyVince)  
Portfolio: [webportfolio-amber-theta.vercel.app](https://webportfolio-amber-theta.vercel.app)
