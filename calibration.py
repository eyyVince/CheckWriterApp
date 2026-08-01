"""
calibration.py

Generates a ruler/grid PDF sized to match a bank profile's page dimensions.
Print this directly onto a blank check (or a real one you don't mind
marking up, or hold a printed sheet up to a light against the check) to
read off the inch coordinates of each printed field -- then type those
numbers into bank_profiles.json for that bank.

Usage:
    python calibration.py "BDO (Banco de Oro)"
"""

import sys
import json
from reportlab.pdfgen import canvas

INCH = 72


def generate_calibration_sheet(profile, output_path="calibration.pdf"):
    page_w_in = profile["page_width_in"]
    page_h_in = profile["page_height_in"]
    page_w = page_w_in * INCH
    page_h = page_h_in * INCH

    c = canvas.Canvas(output_path, pagesize=(page_w, page_h))
    c.setLineWidth(0.4)

    # Vertical grid lines every 0.1", labeled every 0.5", measured from left edge
    x = 0.0
    while x <= page_w_in + 0.001:
        x_pt = x * INCH
        is_major = abs((x * 10) % 5) < 0.01
        c.setStrokeGray(0.5 if is_major else 0.85)
        c.line(x_pt, 0, x_pt, page_h)
        if is_major:
            c.setFont("Helvetica", 6)
            c.setFillGray(0.3)
            c.drawString(x_pt + 1, page_h - 9, f"{x:.1f}")
        x += 0.1

    # Horizontal grid lines every 0.1", labeled every 0.5", measured from TOP edge
    y = 0.0
    while y <= page_h_in + 0.001:
        y_pt = page_h - (y * INCH)
        is_major = abs((y * 10) % 5) < 0.01
        c.setStrokeGray(0.5 if is_major else 0.85)
        c.line(0, y_pt, page_w, y_pt)
        if is_major:
            c.setFont("Helvetica", 6)
            c.setFillGray(0.3)
            c.drawString(2, y_pt - 7, f"{y:.1f}")
        y += 0.1

    # Title / instructions footer
    c.setFillGray(0)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(
        page_w / 2 - 140,
        4,
        "Calibration grid -- numbers are INCHES from top-left. Match against your check's printed fields."
    )

    c.save()
    return output_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python calibration.py \"<Bank Profile Name>\" [output.pdf]")
        print("Available profiles:")
        with open("bank_profiles.json") as f:
            profiles = json.load(f)
        for name in profiles:
            if not name.startswith("_"):
                print(f"  - {name}")
        sys.exit(1)

    bank_name = sys.argv[1]
    output = sys.argv[2] if len(sys.argv) > 2 else "calibration.pdf"

    with open("bank_profiles.json") as f:
        profiles = json.load(f)

    if bank_name not in profiles:
        print(f"Unknown profile: {bank_name}")
        sys.exit(1)

    path = generate_calibration_sheet(profiles[bank_name], output)
    print(f"Wrote {path} -- print this onto your check stock (or hold a printed "
          f"copy up against it) and read off the inch coordinates of each field.")
