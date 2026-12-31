"""Render the still images that stand in for the live sculpture.

  static/portfolio/img/sculpture.webp   shown without WebGL (or upload your own: Site profile, "Hero image")
  static/portfolio/img/card.jpg         link preview for social media
  seed_media/case-surface.webp          background of project pages ("Case image" in the studio)

Needs Playwright, Pillow and Chrome, which are not site requirements. With the site running:
    python scripts/render_stills.py http://127.0.0.1:8000
"""
import io
import re
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "portfolio/static/portfolio/img"


def alone(page, state, css):
    """Leave only the sculpture on the page, in one state, filling a given box."""
    page.add_style_tag(content="body > *:not(canvas):not(main), .hero > *:not(.hero__stage), main > *:not(.layers), .layers > *:not(.hero) { visibility: hidden !important }"
                       ".still { display: none !important } .hero { min-height: 100vh !important }" + css)
    page.evaluate(f"document.querySelector('[data-state={state}]').click()")
    page.mouse.move(2, 2)
    page.evaluate("scrollTo(0, 0)")
    page.evaluate("dispatchEvent(new Event('resize'))")
    page.wait_for_timeout(3600)
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True, args=["--use-angle=metal"])

    def visit(w, h, scale, keep=()):
        page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale, reduced_motion="no-preference")

        def unmask(route):  # the form normally thins out behind text; keep it whole here
            reply = route.fetch()
            html = reply.text()
            for tag in re.findall(r"<[^>]*data-sculpture-mask[^>]*>", html):
                if not any(k in tag for k in keep):
                    html = html.replace(tag, tag.replace("data-sculpture-mask", ""))
            route.fulfill(response=reply, body=html)

        page.route(BASE + "/", unmask)
        page.goto(BASE + "/", wait_until="load")
        page.wait_for_selector(".has-sculpture", timeout=20000)
        return page

    full = ".hero__stage { position: fixed !important; inset: 0 !important; width: 100vw !important; height: 100vh !important }"
    alone(visit(900, 900, 1.34), "representation", full).save(IMG / "sculpture.webp", "WEBP", quality=84, method=6)
    wide = ".hero__stage { position: fixed !important; inset: -34vh -6vw -30vh 14vw !important; width: auto !important; height: auto !important }"
    alone(visit(1500, 690, 1.6), "boundary", wide).save(ROOT / "seed_media/case-surface.webp", "WEBP", quality=84, method=6)

    page = visit(1200, 630, 1, keep=("data-name", "hero__who"))
    page.add_style_tag(content=".bar, .states, .hero__acts, .hero__links, .hero__calm { visibility: hidden !important } .hero { padding-top: 44px !important; min-height: 630px !important } .hero__stage { top: 110px !important }")
    page.wait_for_timeout(3600)
    Image.open(io.BytesIO(page.screenshot())).convert("RGB").save(IMG / "card.jpg", quality=88)
    browser.close()
print("done")
