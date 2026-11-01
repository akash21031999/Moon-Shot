"""Parse price strings like 'CA$412', 'AED 1,234', 'US$99', 'C$ 87'."""
import re

_SYMBOLS = [
    (r"CA\$|C\$|CAD", "CAD"),
    (r"US\$|USD", "USD"),
    (r"AED|د\.إ", "AED"),
    (r"€|EUR", "EUR"),
    (r"£|GBP", "GBP"),
    (r"₹|INR|Rs\.?", "INR"),
]
_NUM = r"(\d{1,3}(?:[,\s]\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)"


def parse_price(text: str, default_currency: str | None = None) -> tuple[float | None, str | None]:
    """Return (amount, ISO currency). Bare '$' maps to default_currency only."""
    if not text:
        return None, None
    t = text.replace("\xa0", " ")
    for pat, cur in _SYMBOLS:
        m = re.search(rf"(?:{pat})\s*{_NUM}", t) or re.search(rf"{_NUM}\s*(?:{pat})", t)
        if m:
            return float(re.sub(r"[,\s]", "", m.group(1))), cur
    m = re.search(rf"\$\s*{_NUM}", t)
    if m and default_currency:
        return float(re.sub(r"[,\s]", "", m.group(1))), default_currency
    return None, None


def parse_minutes(text: str) -> int | None:
    """'1 hr 5 min' -> 65, '14 min' -> 14."""
    if not text:
        return None
    h = re.search(r"(\d+)\s*h", text)
    m = re.search(r"(\d+)\s*min", text)
    if not h and not m:
        return None
    return (int(h.group(1)) * 60 if h else 0) + (int(m.group(1)) if m else 0)
