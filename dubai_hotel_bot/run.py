"""Daily run. Price check only: never books, pays, signs in or enters card details.

Usage:  python -m dubai_hotel_bot.run [--no-direct] [--no-discover] [--limit N]
"""
import argparse
import json
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import config as C
from .fx import to_cad
from .models import HotelResult
from .report import full_report
from .rules import build_record, dedupe_offers, evaluate_alerts
from .scrapers import booking, direct, google_hotels, maps, parallel_ai, serpapi
from .scrapers.browser import browser_context

LOC_CACHE_DAYS = 30


def load_state() -> dict:
    if C.STATE_FILE.exists():
        return json.loads(C.STATE_FILE.read_text())
    return {}


def save_state(s: dict):
    C.DATA.mkdir(parents=True, exist_ok=True)
    C.STATE_FILE.write_text(json.dumps(s, indent=2, sort_keys=True))


def _known(name: str, names: list[str]) -> bool:
    n = re.sub(r"[^a-z0-9]", "", name.lower())
    return any(re.sub(r"[^a-z0-9]", "", k.lower()) in n or n in re.sub(r"[^a-z0-9]", "", k.lower())
               for k in names)


def convert(h: HotelResult):
    for o in h.offers:
        o.total_3n_cad = to_cad(o.total_3n_shown, o.currency_as_shown)
        o.nightly_cad = round(o.total_3n_cad / C.NIGHTS, 2) if o.total_3n_cad is not None else None
        if o.total_3n_shown is not None and o.total_3n_cad is None:
            h.notes.append(f"{o.seller}: no FX rate for {o.currency_as_shown}; CAD unverified.")
    h.offers = dedupe_offers(h.offers)


def locate(page, h: HotelResult, hint: str, state: dict):
    cache = state.setdefault("locations", {})
    c = cache.get(h.name)
    now = datetime.now(timezone.utc)
    if c and c.get("walk") is not None and c.get("metro") is not None and \
            (now - datetime.fromisoformat(c["checked"])).days < LOC_CACHE_DAYS:
        h.walk_min, h.metro_min, h.metro_note = c["walk"], c["metro"], c["note"] + " (cached)"
        return
    h.walk_min, h.metro_min, h.metro_note = maps.times(page, h.name, hint)
    if h.walk_min is not None or h.metro_min is not None:
        cache[h.name] = {"walk": h.walk_min, "metro": h.metro_min, "note": h.metro_note,
                         "checked": now.isoformat()}
    if h.walk_min is None or h.metro_min is None:
        h.notes.append(f"Location: {h.metro_note}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-direct", action="store_true", help="skip direct seller probes")
    ap.add_argument("--no-discover", action="store_true")
    ap.add_argument("--no-parallel", action="store_true", help="skip Parallel AI research")
    ap.add_argument("--no-browser", action="store_true", help="Parallel AI only; skip Playwright scrapers")
    ap.add_argument("--limit", type=int, default=0, help="max hotels (debug)")
    a = ap.parse_args(argv)

    now = datetime.now(timezone.utc)
    t_to = now.astimezone(ZoneInfo(C.REPORT_TZ)).strftime("%Y-%m-%d %H:%M %Z")
    t_dx = now.astimezone(ZoneInfo(C.STAY_TZ)).strftime("%Y-%m-%d %H:%M %Z")
    state = load_state()

    targets = [(w["name"], w["address_hint"], w.get("aliases", []), False, False, w.get("stars"))
               for w in C.WATCHLIST]
    targets += [(b["name"], b["address_hint"], [], True, False, None) for b in C.BENCHMARKS]

    results: list[HotelResult] = []
    with browser_context() as ctx:
        page = ctx.new_page()
        if not a.no_discover and not a.no_browser:
            known = [t[0] for t in targets] + [al for t in targets for al in t[2]]
            new = []
            for q in C.DISCOVERY_QUERIES:
                for n in booking.discover(page, q, C.DISCOVERY_MAX_NEW):
                    if not _known(n, known + new):
                        new.append(n)
            targets += [(n, "Dubai", [], False, True, None) for n in new[:C.DISCOVERY_MAX_NEW]]
        if a.limit:
            targets = targets[:a.limit]

        # SerpApi: area searches first (cheap discovery), then per-hotel lookups within budget.
        budget = serpapi.Budget()
        serp_props = []
        if serpapi.key():
            for q in C.DISCOVERY_QUERIES:
                serp_props += serpapi.area_search(budget, q + " hotels")
            known = [t[0] for t in targets] + [al for t in targets for al in t[2]]
            for p in serp_props:
                if not _known(p.get("name", ""), known) and len(targets) < len(C.WATCHLIST) + len(C.BENCHMARKS) + 10:
                    targets.append((p["name"], "Dubai", [], False, True, None))
                    known.append(p["name"])

        # Start all Parallel research runs up front; they run server-side in parallel.
        par_runs = {}
        if not a.no_parallel:
            for t in targets:
                try:
                    par_runs[t[0]] = parallel_ai.start(t[0], t[1])
                except Exception as e:
                    print(f"[parallel] start failed for {t[0]}: {type(e).__name__}", flush=True)

        for name, hint, aliases, bench, disc, prior_stars in targets:
            h = HotelResult(name=name, is_benchmark=bench, is_discovered=disc)
            print(f"[check] {name}", flush=True)
            locate(page, h, hint, state)
            if serpapi.key():
                p = serpapi.find(serp_props, name, aliases)
                if p:
                    serpapi.apply(h, p, confirmed=True)
                if not bench and (not p or not p.get("prices")):
                    j = serpapi.property_lookup(budget, name, hint, p.get("property_token") if p else None)
                    if j and "__blocked__" not in j:
                        serpapi.apply(h, j, confirmed=serpapi.dates_ok(j))
                    elif j:
                        h.seller_status["SerpApi"] = "blocked, not verified"
            if not a.no_browser:
                google_hotels.check(page, h, hint)
            if h.star_rating is None and prior_stars:
                h.notes.append(f"Shortlist says {prior_stars}-star; not re-verified on Google this run.")
            if not bench and not a.no_browser:
                booking.check(page, h, aliases)
                if not a.no_direct:
                    direct.probe(page, h, {o.seller for o in h.offers})
            parallel_ai.apply(h, par_runs.get(name))
            convert(h)
            results.append(h)

    alerts = evaluate_alerts(results, state)
    C.DATA.mkdir(parents=True, exist_ok=True)
    with C.LOG_FILE.open("a") as f:
        for h in results:
            f.write(json.dumps(build_record(h, now.isoformat())) + "\n")
    report = full_report(results, alerts, t_to, t_dx)
    C.REPORT_FILE.write_text(report)
    if alerts:
        C.ALERT_FILE.write_text(report)
    elif C.ALERT_FILE.exists():
        C.ALERT_FILE.unlink()
    save_state(state)
    print(f"[done] {len(results)} hotels, {len(alerts)} alerts")
    if serpapi.key():
        print(f"[serpapi] searches used this run: {budget.used}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
