"""
amount_to_words.py

Converts a peso amount (e.g. 12345.67) into the words format used on
Philippine checks, e.g.:

    12345.67  ->  "Twelve Thousand Three Hundred Forty-Five Pesos and 67/100"
    1.00      ->  "One Peso Only"
    500000.00 ->  "Five Hundred Thousand Pesos Only"
    0.50      ->  "Zero Pesos and 50/100"

Centavos are written as a fraction ("xx/100"), which is the standard,
bank-accepted convention in the Philippines (and matches how the numeric
box is written), rather than spelling them out as words. When there are
no centavos, the fraction is omitted and "Only" is appended instead.
"""

ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen"
]

TENS = [
    "", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy",
    "Eighty", "Ninety"
]

# Scale words for groups of 3 digits, largest first.
SCALES = [
    (1_000_000_000_000, "Trillion"),
    (1_000_000_000, "Billion"),
    (1_000_000, "Million"),
    (1_000, "Thousand"),
]


def _three_digit_to_words(n):
    """Convert a number from 0-999 into words."""
    if n == 0:
        return ""
    words = []
    hundreds = n // 100
    remainder = n % 100
    if hundreds:
        words.append(f"{ONES[hundreds]} Hundred")
    if remainder:
        if remainder < 20:
            words.append(ONES[remainder])
        else:
            tens_part = TENS[remainder // 10]
            ones_part = remainder % 10
            if ones_part:
                words.append(f"{tens_part}-{ONES[ones_part]}")
            else:
                words.append(tens_part)
    return " ".join(words)


def integer_to_words(n):
    """Convert a non-negative integer into words (no currency label)."""
    if n == 0:
        return "Zero"

    parts = []
    remaining = n
    for value, name in SCALES:
        if remaining >= value:
            count = remaining // value
            remaining %= value
            parts.append(f"{_three_digit_to_words(count)} {name}")

    if remaining > 0:
        parts.append(_three_digit_to_words(remaining))

    return " ".join(p for p in parts if p)


def amount_to_peso_words(amount):
    """
    Convert a float/Decimal peso amount into check-writing words, e.g.:
    'One Thousand Two Hundred Thirty-Four Pesos and 56/100'

    When the amount has no centavos, the fraction is dropped and "Only"
    is appended instead, e.g. 'Five Hundred Thousand Pesos Only'.

    Raises ValueError for negative amounts or amounts too large to be a
    realistic check (sanity cap at 999,999,999,999.99).
    """
    if amount < 0:
        raise ValueError("Amount cannot be negative")
    if amount > 999_999_999_999.99:
        raise ValueError("Amount is too large")

    # Round to avoid floating point artifacts, then split pesos/centavos.
    cents_total = round(amount * 100)
    pesos, centavos = divmod(cents_total, 100)

    peso_words = integer_to_words(pesos)
    peso_label = "Peso" if pesos == 1 else "Pesos"

    if centavos == 0:
        return f"{peso_words} {peso_label} Only"
    return f"{peso_words} {peso_label} and {centavos:02d}/100"


if __name__ == "__main__":
    # Quick self-test / demo
    tests = [0, 1, 1.00, 0.5, 21, 100, 1234.56, 1000000, 45000.75, 500000, 999999999999.99]
    for t in tests:
        print(f"{t:>18} -> {amount_to_peso_words(t)}")