"""Shared headless Chromium with polite, realistic behaviour."""
import os
import random
import re
import time
from contextlib import contextmanager

from .. import config as C

BLOCK_PATTERNS = re.compile(
    r"unusual traffic|are you a robot|captcha|access denied|request blocked|"
    r"pardon our interruption|verify you are human|bot detection|px-captcha|"
    r"temporarily blocked|403 forbidden|too many requests",
    re.I,
)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")


def polite_pause(lo: float = C.MIN_DELAY_S, hi: float = C.MAX_DELAY_S):
    time.sleep(random.uniform(lo, hi))


def looks_blocked(status: int | None, text: str) -> bool:
    if status in (401, 403, 405, 407, 429, 503):
        return True
    return bool(BLOCK_PATTERNS.search(text[:20000] if text else ""))


@contextmanager
def browser_context():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        kw = {"headless": True}
        exe = os.environ.get("CHROMIUM_PATH")
        if exe:
            kw["executable_path"] = exe
            kw["args"] = ["--no-sandbox"]
        b = p.chromium.launch(**kw)
        ctx = b.new_context(
            user_agent=UA, locale="en-CA", timezone_id=C.REPORT_TZ,
            viewport={"width": 1366, "height": 900},
        )
        ctx.set_default_timeout(25000)
        try:
            yield ctx
        finally:
            ctx.close()
            b.close()


def goto(page, url: str) -> tuple[int | None, str]:
    """Navigate. Returns (http_status, body_text). Raises nothing."""
    try:
        resp = page.goto(url, wait_until="domcontentloaded")
        page.wait_for_timeout(random.randint(2500, 4500))
        _dismiss_consent(page)
        text = page.inner_text("body")
        return (resp.status if resp else None), text
    except Exception as e:  # network refusal, timeout
        return None, f"__error__ {e}"


def _dismiss_consent(page):
    for label in ("Accept all", "Accept", "I agree", "Reject all", "OK"):
        try:
            btn = page.get_by_role("button", name=label, exact=True)
            if btn.count():
                btn.first.click(timeout=2000)
                page.wait_for_timeout(800)
                return
        except Exception:
            pass
