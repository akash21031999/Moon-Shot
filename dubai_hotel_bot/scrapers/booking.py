"""Booking.com: per-room rows with breakfast, cancellation and tax info for Jan 9-12 2027."""
import re
from urllib.parse import urlencode, urlparse, parse_qs

from .. import config as C
from ..models import HotelResult, Offer, OK, BLOCKED, NOT_FOUND, PARSE_FAILED, DATES_UNCONFIRMED
from ..prices import parse_price
from .browser import goto, looks_blocked, polite_pause

SELLER = "Booking.com"


def _params(ss: str, extra: dict | None = None) -> str:
    p = {
        "ss": ss, "checkin": C.CHECK_IN.isoformat(), "checkout": C.CHECK_OUT.isoformat(),
        "group_adults": C.ADULTS, "no_rooms": C.ROOMS, "group_children": C.CHILDREN,
        "selected_currency": "CAD", "lang": "en-gb",
    }
    p.update(extra or {})
    return urlencode(p)


def search_url(ss: str, extra: dict | None = None) -> str:
    return "https://www.booking.com/searchresults.html?" + _params(ss, extra)


def _dates_in_url(url: str) -> bool:
    q = parse_qs(urlparse(url).query)
    return q.get("checkin", [""])[0] == C.CHECK_IN.isoformat() and \
        q.get("checkout", [""])[0] == C.CHECK_OUT.isoformat()


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower())


def _name_match(want: str, got: str, aliases=()) -> bool:
    got_n = _norm(got)
    for w in (want, *aliases):
        toks = [t for t in _norm(w).split() if t not in {"hotel", "dubai", "by", "the"}]
        need = len(toks) if len(toks) <= 3 else -(-3 * len(toks) // 4)
        if toks and sum(t in got_n.split() for t in toks) >= need:
            return True
    return False


def check(page, h: HotelResult, aliases=()) -> None:
    status, text = goto(page, search_url(h.name + " Dubai"))
    if text.startswith("__error__") or looks_blocked(status, text):
        h.seller_status[SELLER] = BLOCKED
        return
    cards = page.locator('[data-testid="property-card"]')
    link = None
    for i in range(min(cards.count(), 8)):
        c = cards.nth(i)
        try:
            title = c.locator('[data-testid="title"]').inner_text()
        except Exception:
            continue
        if _name_match(h.name, title, aliases):
            link = c.locator('a[data-testid="title-link"]').first.get_attribute("href")
            if h.star_rating is None:
                stars = c.locator('[data-testid="rating-stars"] span, [data-testid="rating-squares"] span').count()
                if stars:
                    h.notes.append(f"Booking.com shows {stars} stars (Google star class preferred).")
            break
    if not link:
        h.seller_status[SELLER] = NOT_FOUND
        return
    polite_pause(2, 4)
    status, text = goto(page, link)
    if text.startswith("__error__") or looks_blocked(status, text):
        h.seller_status[SELLER] = BLOCKED
        return
    if not _dates_in_url(page.url):
        h.seller_status[SELLER] = DATES_UNCONFIRMED
        return
    offers = parse_room_table(page, page.url)
    if not offers:
        h.seller_status[SELLER] = PARSE_FAILED
        return
    for o in offers:
        o.dates_confirmed = True
    h.offers.extend(offers)
    h.seller_status[SELLER] = OK
    polite_pause()


def parse_room_table(page, url: str) -> list[Offer]:
    rows = page.locator("table.hprt-table tbody tr")
    out = []
    for i in range(min(rows.count(), 40)):
        r = rows.nth(i)
        try:
            txt = r.inner_text()
        except Exception:
            continue
        out.extend(parse_room_row_text(txt, url))
    return out


def parse_room_row_text(txt: str, url: str) -> list[Offer]:
    low = txt.lower()
    # Occupancy guard: skip rows explicitly for 1 guest.
    if re.search(r"max(imum)? (people|guests)[: ]*1\b", low):
        return []
    # Booking shows the full-stay price; strike-through original may appear first, take the last one.
    body = re.sub(r"\+\s*(?:CAD|CA\$|C\$|AED|US\$)\s?[\d,]+(?:\.\d+)?\s*taxes[^\n]*", "", txt, flags=re.I)
    prices = re.findall(r"(?:CAD|CA\$|C\$|AED|US\$)\s?[\d,]+(?:\.\d+)?", body)
    if not prices:
        return []
    amt, cur = parse_price(prices[-1])
    if amt is None:
        return []
    taxes = None
    extra = 0.0
    m = re.search(r"\+\s*((?:CAD|CA\$|C\$|AED|US\$)\s?[\d,]+(?:\.\d+)?)\s*taxes", txt, re.I)
    if m:
        add, _ = parse_price(m.group(1))
        extra = add or 0.0
        taxes = True
    elif re.search(r"includes taxes|incl\. taxes|taxes and (charges|fees) included", low):
        taxes = True
    bf = bool(re.search(r"breakfast (included|for 2|\w+ included)|includes breakfast|very good breakfast included", low))
    if "free cancellation" in low:
        refundable, m2 = True, re.search(r"free cancellation[^\n]*", txt, re.I)
        terms = m2.group(0).strip() if m2 else "Free cancellation"
    elif "non-refundable" in low:
        refundable, terms = False, "Non-refundable"
    else:
        refundable, terms = None, "unverified"
    pay = "No prepayment / pay at property" if ("no prepayment" in low or "pay at the property" in low) \
        else ("Pay online / prepay" if "prepay" in low or "pay online" in low else "unverified")
    promo = ", ".join(p for p in ("Genius", "Getaway Deal", "Limited-time Deal", "Early Booker", "Mobile-only")
                      if p.lower() in low)
    return [Offer(
        seller=SELLER, room_type="breakfast" if bf else "room_only",
        currency_as_shown=cur, total_3n_shown=round(amt + extra, 2), taxes_included=taxes,
        refundable=refundable, cancellation_terms=terms, pay_terms=pay, promo=promo, url=url,
    )]


def discover(page, query: str, limit: int) -> list[str]:
    """Return property names in a 3-5 star search, cheapest first."""
    url = search_url(query, {"nflt": "class=3;class=4;class=5", "order": "price"})
    status, text = goto(page, url)
    if text.startswith("__error__") or looks_blocked(status, text):
        return []
    names = []
    titles = page.locator('[data-testid="property-card"] [data-testid="title"]')
    for i in range(min(titles.count(), limit * 2)):
        try:
            names.append(titles.nth(i).inner_text().strip())
        except Exception:
            pass
    polite_pause()
    return names[:limit]
