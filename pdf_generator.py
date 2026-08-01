"""
pdf_generator.py

Renders a check's variable fields (date, payee, amount, memo) as a
text-only PDF sized to match a specific bank's check stock, positioned
using that bank's profile coordinates (see bank_profiles.json).

The PDF is meant to be printed directly onto blank/pre-printed check
paper fed through your printer -- it deliberately draws NO borders,
boxes, or background, only the text, so it doesn't fight with whatever
is already printed on the check.

Formatting conventions applied here (standard check-writing / OCR
practice):
  - date_str is expected to already be numeric MM-DD-YYYY (enforced in
    app.py) -- never spelled-out months, for OCR/clearing readability.
  - amount_numeric is printed as plain "1,234.56" with no currency
    symbol baked in; the peso sign belongs outside the box (usually
    already pre-printed on the check stock).
"""

from reportlab.pdfgen import canvas
from amount_to_words import amount_to_peso_words

INCH = 72  # points per inch, reportlab's native unit


def _in_to_pt(value_in):
    return value_in * INCH


def build_check_fields(profile, payee, amount, date_str, memo):
    """
    Computes the exact list of text fields to render for a check, given a
    bank profile and the check's data. Shared by both the PDF renderer
    and the direct-to-printer (GDI) renderer so preview and print always
    match.

    Returns (fields, words) where fields is a list of dicts:
        {"x": <inches from left>, "y": <inches from top>,
         "font_size": <points>, "text": <str>}
    and words is the (un-padded) amount-in-words string (for
    registers/dialogs).
    """
    if amount <= 0:
        raise ValueError("Amount must be greater than zero")

    fields = []

    def add(field_spec, text):
        fields.append({
            "x": field_spec["x"],
            "y": field_spec["y"],
            "font_size": field_spec.get("font_size", 10),
            "text": text,
        })

    # --- Date: numeric MM-DD-YYYY only, no spelled-out months ---
    add(profile["date"], date_str)

    # --- Payee: printed exactly as entered (full legal name expected) ---
    add(profile["payee"], payee)

    # --- Amount in figures: plain decimal notation, no currency symbol
    #     baked into the box (the peso sign sits outside/pre-printed) ---
    add(profile["amount_numeric"], f"{amount:,.2f}")

    # --- Amount in words, wrapped across up to two lines ---
    words = amount_to_peso_words(amount)
    line1_field = profile["amount_words_line1"]
    max_chars = line1_field.get("max_chars", 78)
    if len(words) > max_chars:
        # naive word-wrap by character budget, keeping whole words together
        words_list = words.split(" ")
        line1, line2 = "", ""
        for w in words_list:
            candidate = (line1 + " " + w).strip()
            if len(candidate) <= max_chars:
                line1 = candidate
            else:
                line2 = (line2 + " " + w).strip()
        lines = [line1, line2] if line2 else [line1]
    else:
        lines = [words]

    add(line1_field, lines[0])

    if len(lines) > 1 and "amount_words_line2" in profile:
        add(profile["amount_words_line2"], lines[1])

    # --- Memo ---
    if memo:
        add(profile["memo"], memo)

    return fields, words


def _draw_field_top_left(c, page_height_pt, field, default_font="Helvetica"):
    """Draws one field dict (as produced by build_check_fields) onto a
    reportlab canvas, converting from top-left-origin inches to
    reportlab's bottom-left-origin points."""
    x_pt = _in_to_pt(field["x"])
    y_pt = page_height_pt - _in_to_pt(field["y"])
    c.setFont(default_font, field["font_size"])
    c.drawString(x_pt, y_pt, field["text"])


def generate_check_pdf(profile, payee, amount, date_str, memo, output_path,
                        check_no=None):
    """
    profile   : dict loaded from bank_profiles.json for the chosen bank
    payee     : str, "Pay to the order of" -- full legal name expected
    amount    : float, peso amount (e.g. 1234.56)
    date_str  : str, numeric MM-DD-YYYY (validated by the caller)
    memo      : str, optional memo line (can be "")
    output_path: where to write the .pdf
    check_no  : optional, only used for the on-screen confirmation / register,
                not printed (check numbers are usually pre-printed on the stock)

    Returns the (un-padded) words-format amount string used, so callers
    can show it in a confirmation dialog / register before printing.
    """
    fields, words = build_check_fields(profile, payee, amount, date_str, memo)

    page_w = _in_to_pt(profile["page_width_in"])
    page_h = _in_to_pt(profile["page_height_in"])

    c = canvas.Canvas(output_path, pagesize=(page_w, page_h))
    for field in fields:
        _draw_field_top_left(c, page_h, field)
    c.save()

    return words


if __name__ == "__main__":
    import json
    with open("bank_profiles.json") as f:
        profiles = json.load(f)
    profile = profiles["Generic (calibrate me)"]
    words = generate_check_pdf(
        profile,
        payee="Juan Dela Cruz",
        amount=45678.90,
        date_str="07-24-2026",
        memo="Rent - July 2026",
        output_path="test_check.pdf",
    )
    print("Amount in words:", words)
    print("Wrote test_check.pdf")