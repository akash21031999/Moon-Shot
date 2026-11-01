"""Direct probes for sellers without a reliable parser.

These record reachability only. Prices for these sellers come from the
Google Hotels seller list. A block is logged as 'blocked, not verified',
never as sold out.
"""
from urllib.parse import quote_plus

from .. import config as C
from ..models import HotelResult, BLOCKED
from .browser import goto, looks_blocked, polite_pause

ci, co = C.CHECK_IN.isoformat(), C.CHECK_OUT.isoformat()

URLS = {
    "Expedia": lambda n: f"https://www.expedia.ca/Hotel-Search?destination={quote_plus(n + ' Dubai')}"
                         f"&startDate={ci}&endDate={co}&adults={C.ADULTS}&rooms={C.ROOMS}",
    "Hotels.com": lambda n: f"https://ca.hotels.com/Hotel-Search?destination={quote_plus(n + ' Dubai')}"
                            f"&startDate={ci}&endDate={co}&adults={C.ADULTS}&rooms={C.ROOMS}",
    "Agoda": lambda n: f"https://www.agoda.com/search?textToSearch={quote_plus(n + ' Dubai')}"
                       f"&checkIn={ci}&checkOut={co}&rooms=1&adults=2&children=0&currencyCode=CAD",
    "Trip.com": lambda n: f"https://ca.trip.com/hotels/list?keyword={quote_plus(n + ' Dubai')}"
                          f"&checkin={ci}&checkout={co}&adult=2&crn=1&curr=CAD",
    "HotelsCombined": lambda n: f"https://www.hotelscombined.ca/hotels/Dubai,United-Arab-Emirates-c13151/{ci}/{co}/2adults",
    "Stayforlong": lambda n: f"https://www.stayforlong.com/en/search?q={quote_plus(n + ' Dubai')}",
    "MakeMyTrip": lambda n: f"https://www.makemytrip.com/hotels/hotel-listing/?checkin={C.CHECK_IN:%m%d%Y}"
                            f"&checkout={C.CHECK_OUT:%m%d%Y}&city=CTDXB&roomStayQualifier=2e0e"
                            f"&searchText={quote_plus(n)}",
    "Clicktrip": lambda n: "https://www.clicktrip.com/",
}


def probe(page, h: HotelResult, sellers_seen: set[str]) -> None:
    for seller, mk in URLS.items():
        if seller in sellers_seen:
            continue  # already priced via Google Hotels
        status, text = goto(page, mk(h.name))
        if text.startswith("__error__") or looks_blocked(status, text):
            h.seller_status[seller] = BLOCKED
        else:
            h.seller_status[seller] = "reachable; no parser — not listed on Google Hotels, price unverified"
        polite_pause(2, 4)
