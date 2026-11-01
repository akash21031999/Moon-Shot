from dubai_hotel_bot import config as C
from dubai_hotel_bot.models import HotelResult, Offer
from dubai_hotel_bot.prices import parse_price, parse_minutes
from dubai_hotel_bot.rules import (qualification, cheapest, breakfast_premium, breakfast_verdict,
                                   evaluate_alerts, dedupe_offers, build_record)
from dubai_hotel_bot.scrapers.booking import parse_room_row_text, _name_match
from dubai_hotel_bot.scrapers.google_hotels import parse_seller_rows


def offer(seller, rt, total, taxes=True, ok=True):
    return Offer(seller=seller, room_type=rt, currency_as_shown="CAD", total_3n_shown=total,
                 taxes_included=taxes, total_3n_cad=total, nightly_cad=round(total / 3, 2), dates_confirmed=ok)


def hotel(**kw):
    base = dict(name="Test Hotel", star_rating=4, google_rating=4.3, google_review_count=5000,
                walk_min=12, metro_min=30)
    base.update(kw)
    return HotelResult(**base)


def test_trip_fixed():
    assert C.CHECK_IN.isoformat() == "2027-01-09" and C.CHECK_IN.weekday() == 5
    assert C.NIGHTS == 3


def test_parse_price():
    assert parse_price("CA$412") == (412.0, "CAD")
    assert parse_price("AED 1,234.50") == (1234.5, "AED")
    assert parse_price("US$99") == (99.0, "USD")
    assert parse_price("$87", default_currency="CAD") == (87.0, "CAD")
    assert parse_price("$87") == (None, None)  # bare $ never guessed
    assert parse_minutes("1 hr 5 min") == 65 and parse_minutes("14 min") == 14


def test_location_rules():
    assert qualification(hotel(walk_min=15, metro_min=None))[0]
    assert qualification(hotel(walk_min=40, metro_min=25))[0]
    ok, fails, _ = qualification(hotel(walk_min=16, metro_min=26))
    assert not ok and fails
    ok, _, unv = qualification(hotel(walk_min=None, metro_min=None))
    assert not ok and "walk/metro time" in unv


def test_star_review_rules():
    assert not qualification(hotel(star_rating=2))[0]
    assert not qualification(hotel(google_review_count=999))[0]
    assert not qualification(hotel(star_rating=None))[0]


def test_breakfast_rule():
    ro, bf = offer("A", "room_only", 270), offer("B", "breakfast", 315)
    p = breakfast_premium(ro, bf)
    assert p == 15.0 and breakfast_verdict(p).startswith("good pick")
    assert "prefer room-only" in breakfast_verdict(25.0)


def test_cheapest_prefers_tax_inclusive_and_dated():
    h = hotel(offers=[offer("A", "room_only", 250, taxes=None), offer("B", "room_only", 280),
                      offer("C", "room_only", 100, ok=False)])
    assert cheapest(h, "room_only").seller == "B"


def test_dedupe():
    out = dedupe_offers([offer("A", "room_only", 300), offer("A", "room_only", 280), offer("A", "breakfast", 330)])
    assert len(out) == 2 and min(o.total_3n_cad for o in out) == 280


def test_alerts_no_spam_and_drop():
    st = {}
    h = hotel(offers=[offer("A", "room_only", 270)])  # 90/night
    a1 = evaluate_alerts([h], st)
    assert len(a1) == 1 and "NEW" in a1[0]["reason"]
    assert evaluate_alerts([h], st) == []  # same price, silent
    h.offers = [offer("A", "room_only", 264)]  # 88/night, -2.2%
    assert evaluate_alerts([h], st) == []
    h.offers = [offer("A", "room_only", 255)]  # 85/night, -5.6%
    a = evaluate_alerts([h], st)
    assert len(a) == 1 and "dropped" in a[0]["reason"]


def test_no_alert_over_threshold_or_unqualified():
    st = {}
    assert evaluate_alerts([hotel(offers=[offer("A", "room_only", 330)])], st) == []
    assert evaluate_alerts([hotel(walk_min=30, metro_min=40, offers=[offer("A", "room_only", 200)])], st) == []


def test_booking_row_parse():
    txt = ("Deluxe King\nMax people: 2\nCAD 410\nCAD 360\n+CAD 54 taxes and charges\n"
           "Breakfast included\nFree cancellation before 6 January 2027\nNo prepayment needed")
    [o] = parse_room_row_text(txt, "u")
    assert o.room_type == "breakfast" and o.total_3n_shown == 414 and o.taxes_included
    assert o.refundable and "6 January" in o.cancellation_terms
    [o] = parse_room_row_text("Room\nCAD 300\nNon-refundable", "u")
    assert o.room_type == "room_only" and o.refundable is False and o.taxes_included is None


def test_google_rows():
    txt = "Prices\nBooking.com\nFree cancellation\nCA$95\nAgoda\nBreakfast included\nCA$110\nExpedia\nVisit site"
    offers = parse_seller_rows(txt, "u")
    assert {(o.seller, o.room_type) for o in offers} == {("Booking.com", "room_only"), ("Agoda", "breakfast")}
    assert offers[0].total_3n_shown == 285


def test_name_match():
    assert _name_match("Rove Downtown Dubai", "Rove Downtown")
    assert not _name_match("Rove Downtown Dubai", "Address Downtown")


def test_record_fields():
    r = build_record(hotel(offers=[offer("A", "room_only", 270)]), "t")
    for k in ("date_checked", "hotel_name", "star_rating", "google_rating", "google_review_count",
              "walk_minutes_to_burj_khalifa_dubai_mall", "metro_minutes_to_burj_khalifa_dubai_mall_station",
              "seller", "room_only_nightly_cad", "room_only_total_3n_cad", "breakfast_nightly_cad",
              "breakfast_total_3n_cad", "breakfast_premium_per_night_cad", "currency_as_shown",
              "cancellation_terms", "booking_url"):
        assert k in r


def test_parallel_merge_drops_unconfirmed():
    from dubai_hotel_bot.scrapers.parallel_ai import merge
    h = HotelResult(name="X")
    merge(h, {"star_class": 4, "google_review_count": 2500, "google_rating": 4.2,
              "walk_minutes_to_dubai_mall": 12, "metro_minutes_to_burj_khalifa_dubai_mall_station": None,
              "offers": [
                  {"seller": "Agoda", "dates_priced": "2027-01-09 to 2027-01-12", "breakfast_included": False,
                   "total_price_3_nights": 270, "currency": "CAD", "url": "https://a", "adults": 2},
                  {"seller": "Expedia", "dates_priced": "2027-01-10 to 2027-01-13", "breakfast_included": False,
                   "total_price_3_nights": 200, "currency": "CAD", "url": "https://e"},
                  {"seller": "Trip.com", "dates_priced": "2027-01-09 to 2027-01-12", "breakfast_included": True,
                   "total_price_3_nights": 300, "currency": "CAD", "url": ""},
              ]}, [])
    assert h.star_rating == 4 and h.google_review_count == 2500 and h.walk_min == 12
    assert [o.seller for o in h.offers] == ["Agoda (via Parallel)"]
    assert any("2 offer(s) dropped" in n for n in h.notes)


def test_serpapi_apply_and_dates():
    from dubai_hotel_bot.scrapers import serpapi
    good = {"search_parameters": {"check_in_date": "2027-01-09", "check_out_date": "2027-01-12", "adults": 2}}
    bad = {"search_parameters": {"check_in_date": "2027-01-16", "check_out_date": "2027-01-19", "adults": 2}}
    assert serpapi.dates_ok(good) and not serpapi.dates_ok(bad)
    prop = {"name": "Rove Downtown", "extracted_hotel_class": 3, "overall_rating": 4.4, "reviews": 15000,
            "link": "https://rove", "featured_prices": [
                {"source": "Booking.com", "link": "https://b", "free_cancellation": True,
                 "free_cancellation_until_date": "Jan 6",
                 "rooms": [{"name": "Rove Room", "total_rate": {"extracted_lowest": 285}},
                           {"name": "Rove Room with Breakfast", "total_rate": {"extracted_lowest": 330}}]}]}
    h = HotelResult(name="Rove Downtown Dubai")
    serpapi.apply(h, prop, confirmed=True)
    assert h.star_rating == 3 and h.google_review_count == 15000
    assert {(o.room_type, o.total_3n_shown) for o in h.offers} == {("room_only", 285.0), ("breakfast", 330.0)}
    assert serpapi.find([prop], "Rove Downtown Dubai") is prop
    h2 = HotelResult(name="X")
    serpapi.apply(h2, prop, confirmed=False)
    assert h2.offers == [] and h2.seller_status["SerpApi"].startswith("dates not confirmed")


def test_serpapi_budget():
    from dubai_hotel_bot.scrapers.serpapi import Budget
    b = Budget(); b.left = 2
    assert b.take() and b.take() and not b.take() and b.used == 2
