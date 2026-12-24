"""Open the page on a phone and a desk screen with every outside request refused.

python tests/browser_smoke.py _site     # docs/site plus docs/results.json
"""

import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(page, base, width):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
    page.set_default_timeout(20000)
    page.goto(base + "/", wait_until="networkidle")
    assert page.inner_text("#h-apps") == "24,274"
    assert page.locator("#register li").count() == 5
    assert "15.79%" in page.inner_text("#register")
    assert page.locator("#frontier circle").count() >= 20
    seen = set()
    for pattern in ["timer", "busy", "rare"]:
        for policy in ["fixed10", "fixed60", "hybrid"]:
            page.select_option("#pattern", pattern)
            page.select_option("#policy", policy)
            seen.add(page.inner_text("#strip-sum"))
    assert len(seen) >= 7, seen
    page.select_option("#pattern", "timer")
    page.select_option("#policy", "hybrid")
    assert page.inner_text("#strip-sum").startswith("12 calls: 0 cold")
    page.select_option("#policy", "fixed10")
    assert page.inner_text("#strip-sum").startswith("12 calls: 12 cold")
    assert page.inner_text("#strip-sum").endswith("loaded 120 of 360 minutes, 120 of them idle")
    assert page.locator("#groups tbody tr").count() >= 8
    assert page.locator("#groups td.best").count() >= 16
    assert page.locator("#cdf polyline").count() == 4
    page.locator("img.sky-photo").evaluate("image => image.decode()")
    assert page.evaluate("document.fonts.check('800 40px Bricolage')")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert not errors, errors


if __name__ == "__main__":
    site = Path(sys.argv[1] if len(sys.argv) > 1 else "_site").resolve()
    handler = partial(Quiet, directory=str(site))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as http:
        Thread(target=http.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{http.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
            for width, height in [(390, 844), (1280, 900)]:
                tab = browser.new_page(viewport={"width": width, "height": height})
                exercise(tab, base, width)
                print("Passed", width)
                if os.getenv("SHOTS"):
                    tab.screenshot(path=f"{os.getenv('SHOTS')}/full-{width}.png", full_page=True)
                tab.close()
            browser.close()
        http.shutdown()
