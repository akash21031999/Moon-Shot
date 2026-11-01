"""Currency conversion to CAD. Uses free public rates. Never guesses a rate."""
import requests

_CACHE: dict[str, float] = {}


def rates_to_cad() -> dict[str, float]:
    """Return {currency: CAD per 1 unit}. Empty dict if unavailable."""
    if _CACHE:
        return _CACHE
    for url in ("https://open.er-api.com/v6/latest/CAD", "https://api.exchangerate.host/latest?base=CAD"):
        try:
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            rates = r.json().get("rates") or {}
            if rates.get("AED") and rates.get("USD"):
                _CACHE.update({k: 1.0 / v for k, v in rates.items() if v})
                _CACHE["CAD"] = 1.0
                return _CACHE
        except Exception:
            continue
    return {}


def to_cad(amount: float | None, currency: str | None) -> float | None:
    if amount is None or not currency:
        return None
    if currency == "CAD":
        return round(amount, 2)
    rate = rates_to_cad().get(currency)
    return round(amount * rate, 2) if rate else None
