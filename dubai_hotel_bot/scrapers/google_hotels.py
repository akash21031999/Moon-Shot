"""Google Hotels: star class, Google rating + review count, seller price list.

Google shows NIGHTLY prices by default. Totals are nightly x 3 and labelled as such.
"""
import re
from urllib.parse import quote_plus

from .. import config as C
from ..models import HotelResult, Offer, OK, BLOCKED, NOT_FOUND, PARSE_FAILED, DATES_UNCONFIRMED
from ..prices import parse_price
from .browser import goto, looks_blocked, polite_pause

KNOWN_SELLERS = {
    "booking.com": "Booking.com", "expedia": "Expedia", "expedia.ca": "Expedia",
    "agoda": "Agoda", "trip.com": "Trip.com", "hotels.com": "Hotels.com",
    "hotelscombined": "HotelsCombined", "stayforlong": "Stayforlong",
    "clicktrip": "Clicktrip", "makemytrip": "MakeMyTrip", "priceline": "Priceline",
    "kayak": "Kayak", "travelocity": "Travelocity", "vio.com": "Vio.com",
    "trivago": "Trivago", "orbitz": "Orbitz", "goibibo": "Goibibo",
    "official site": "Official site",
}


def _search_url(name: str, hint: str) -> str:
    return (f"https://www.google.com/travel/search?q={quote_plus(name + ' ' + hint)}"
            f"&hl=en&gl=ca&curr=CAD")


def _set_dates(page) -> bool:
    """Type dates into Google's date inputs; confirm Sat Jan 9 -> Tue Jan 12."""
    try:
        ci = page.locator('input[aria-label="Check-in"]').first
        co = page.locator('input[aria-label="Check-out"]').first
        ci.click(); ci.fill("Sat, Jan 9, 2027"); ci.press("Enter")
        page.wait_for_timeout(800)
        co.click(); co.fill("Tue, Jan 12, 2027"); co.press("Enter")
        page.wait_for_timeout(800)
        for label in ("Done", "Search"):
            b = page.get_by_role("button", name=label)
            if b.count():
                b.first.click(timeout=3000)
                break
        page.wait_for_timeout(4000)
        return _dates_confirmed(page)
    except Exception:
        return False


def _dates_confirmed(page) -> bool:
    try:
        ci = page.locator('input[aria-label="Check-in"]').first.input_value()
        co = page.locator('input[aria-label="Check-out"]').first.input_value()
    except Exception:
        return False
    # "Sat, Jan 9" proves 2027 (Jan 9 2026 was a Friday).
    return bool(re.search(r"Sat.*Jan\s*9\b", ci) and re.search(r"Tue.*Jan\s*12\b", co))


def _set_occupancy_2(page):
    # Google defaults to 2 adults. Verify; leave as-is otherwise and note it.
    try:
        txt = page.inner_text("body")
        return bool(re.search(r"\b2\b\s*(guests|adults|travell?ers)", txt, re.I)) or "2" in \
            page.locator('[aria-label*="travelers" i], [aria-label*="guests" i]').first.inner_text()
    except Exception:
        return False


def check(page, h: HotelResult, hint: str) -> None:
    url = _search_url(h.name, hint)
    status, text = goto(page, url)
    if text.startswith("__error__") or looks_blocked(status, text):
        h.seller_status["Google Hotels"] = BLOCKED
        h.notes.append(f"Google Hotels: {BLOCKED} (HTTP {status}). Star/reviews/prices unverified.")
        return

    # If we landed on a results list, open the first matching property.
    if "/travel/hotels/entity/" not in page.url:
        try:
            first = page.get_by_role("link", name=re.compile(re.escape(h.name.split()[0]), re.I)).first
            first.click(timeout=6000)
            page.wait_for_timeout(4000)
        except Exception:
            pass

    dates_ok = _set_dates(page)
    text = page.inner_text("body")
    if looks_blocked(None, text):
        h.seller_status["Google Hotels"] = BLOCKED
        return

    m = re.search(r"\b([1-5])-star hotel", text)
    if m:
        h.star_rating = float(m.group(1)); h.star_source = "Google Hotels"
    m = re.search(r"\b([1-5]\.\d)\s*\(([\d,]+)\)", text) or \
        re.search(r"\b([1-5]\.\d)\b[^\n]{0,20}\n?\s*([\d,]+)\s+reviews", text)
    if m:
        h.google_rating = float(m.group(1))
        h.google_review_count = int(m.group(2).replace(",", ""))

    # Open the Prices tab if present.
    try:
        tab = page.get_by_role("tab", name=re.compile("^Prices", re.I))
        if tab.count():
            tab.first.click(timeout=5000); page.wait_for_timeout(3500)
            text = page.inner_text("body")
    except Exception:
        pass

    if not dates_ok:
        h.seller_status["Google Hotels"] = DATES_UNCONFIRMED
        h.notes.append("Google Hotels: could not confirm Jan 9-12 2027 dates; prices discarded.")
        return
    if not _set_occupancy_2(page):
        h.notes.append("Google Hotels: 2-adult occupancy not confirmed on page.")

    offers = parse_seller_rows(text, page.url)
    if not offers:
        h.seller_status["Google Hotels"] = PARSE_FAILED if "Prices" in text else NOT_FOUND
        return
    h.seller_status["Google Hotels"] = OK
    for o in offers:
        o.dates_confirmed = True
        h.seller_status.setdefault(o.seller, f"{OK} (via Google Hotels)")
    h.offers.extend(offers)
    h.notes.append("Google Hotels shows nightly rates; 3-night totals = nightly x 3.")
    polite_pause()


def parse_seller_rows(text: str, url: str) -> list[Offer]:
    """Find '<Seller> ... <price>' blocks in the Prices panel text."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    out: list[Offer] = []
    for i, line in enumerate(lines):
        seller = KNOWN_SELLERS.get(line.lower())
        if not seller and re.fullmatch(r"(Official site|.*\bOfficial Site\b.*)", line, re.I):
            seller = "Official site"
        if not seller:
            continue
        nxt = lines[i + 1:i + 8]
        for j, l in enumerate(nxt):
            if l.lower() in KNOWN_SELLERS:
                nxt = nxt[:j]
                break
        window = " | ".join(nxt)
        amt, cur = parse_price(window, default_currency="CAD")
        if amt is None:
            continue
        low = window.lower()
        bf = "breakfast" in low and "no breakfast" not in low
        refundable = True if "free cancellation" in low else (False if "non-refundable" in low else None)
        taxes = True if re.search(r"incl(\.|uding)? taxes|with taxes", low) else None
        o = Offer(
            seller=seller, room_type="breakfast" if bf else "room_only",
            currency_as_shown=cur, total_3n_shown=round(amt * C.NIGHTS, 2), taxes_included=taxes,
            refundable=refundable,
            cancellation_terms=("Free cancellation (per Google listing; confirm deadline on seller)"
                                if refundable else "Non-refundable" if refundable is False else "unverified"),
            url=url,
        )
        out.append(o)
    return out
