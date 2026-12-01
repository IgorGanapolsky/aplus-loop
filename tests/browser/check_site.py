"""Render the checked-out site at phone, tablet, and desktop widths.

Run separately from the dependency-free CLI tests. The local HTTP server and
browser contexts live only for this process; all page requests stay local.
Screenshots and metrics are evidence for review, not a visual-diff baseline.
"""

import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import subprocess
import sys
import threading
from urllib.parse import unquote, urlparse

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [(320, 780), (390, 844), (768, 1024), (961, 1000), (1440, 1000)]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


@contextmanager
def serve_checkout():
    handler = partial(QuietHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:{}/docs/".format(server.server_port)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def check_links(page):
    """Resolve same-page anchors and repository file links against this tree."""
    links = page.locator("a").evaluate_all("nodes => nodes.map(n => n.getAttribute('href'))")
    for href in links:
        require(bool(href), "Link has no destination")
        if href.startswith("#"):
            target = href[1:]
            require(page.locator('[id="{}"]'.format(target)).count() == 1,
                    "Missing or duplicate anchor: " + href)
        parsed = urlparse(href)
        prefix = "/IgorGanapolsky/aplus-loop/blob/main/"
        if parsed.netloc == "github.com" and parsed.path.startswith(prefix):
            path = (ROOT / unquote(parsed.path[len(prefix):])).resolve()
            require(ROOT in path.parents and path.is_file(), "Missing linked repository file: " + href)


def check_page(page, url, width, height, output, name, expected_output):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("requestfailed", lambda request: errors.append("Request failed: " + request.url))
    page.on("response", lambda response: errors.append("HTTP {}: {}".format(response.status, response.url))
            if response.status >= 400 and response.request.resource_type in
            ("document", "stylesheet", "script", "image", "font") else None)
    response = page.goto(url, wait_until="networkidle")
    require(response is not None and response.ok, "Site did not load")
    require(page.locator("h1").count() == 1, "Expected one page heading")
    check_links(page)

    # Capture the actual layout even if an assertion below fails.
    page.screenshot(path=str(output / (name + ".png")), full_page=True)
    metrics = page.evaluate("""() => ({
        viewport: {width: innerWidth, height: innerHeight},
        documentWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        documentHeight: document.documentElement.scrollHeight,
        horizontalLeaks: Array.from(document.querySelectorAll('body *')).filter(el => {
            if (el.closest('pre') || el.classList.contains('skip')) return false;
            const box = el.getBoundingClientRect();
            return box.width > 0 && (box.right > innerWidth + 1 || box.left < -1);
        }).map(el => ({tag: el.tagName, text: el.textContent.trim().slice(0, 80)})),
        clippedResults: Array.from(document.querySelectorAll('.result')).filter(el =>
            el.scrollWidth > el.clientWidth + 1).map(el => el.textContent.trim()),
        codeBlocks: Array.from(document.querySelectorAll('pre')).map(el => ({
            clientWidth: el.clientWidth, scrollWidth: el.scrollWidth,
            overflowX: getComputedStyle(el).overflowX, focusable: el.tabIndex >= 0
        }))
    })""")
    (output / (name + ".json")).write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    require(metrics["viewport"]["width"] == width, "Mobile viewport is not respected")
    require(metrics["documentWidth"] <= metrics["clientWidth"] + 1, "Page scrolls horizontally")
    require(not metrics["horizontalLeaks"], "Content exceeds the viewport: " + repr(metrics["horizontalLeaks"]))
    require(not metrics["clippedResults"], "Before/after result text is clipped")
    for block in metrics["codeBlocks"]:
        require(block["focusable"], "Scrollable commands need keyboard access")
        if block["scrollWidth"] > block["clientWidth"] + 1:
            require(block["overflowX"] in ("auto", "scroll"), "Long commands must scroll inside their block")

    expected = page.get_by_label("Expected check output").inner_text()
    require(expected in expected_output, "Displayed expected output differs from the running checker")
    cta = page.get_by_role("link", name=re.compile("Run the first check"))
    box = cta.bounding_box()
    require(box and box["y"] + box["height"] <= height, "Primary action is below the first viewport")
    for control in page.locator(".button, nav a, .brand").all():
        if control.is_visible():
            bounds = control.bounding_box()
            require(bounds["height"] >= 44 and bounds["width"] >= 44, "Primary navigation has a small touch target")
    cta.click()
    require(page.url.endswith("#first-check"), "Primary action did not navigate to the first check")
    top = page.locator("#check-title").bounding_box()["y"]
    require(0 <= top < height / 2, "First-check heading is not visible after navigation")
    # Let the anchor scroll paint before saving the viewport evidence.
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    page.screenshot(path=str(output / (name + "-first-check.png")))
    require(not errors, "Browser errors: " + repr(errors))
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "site-test-results")
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    demo_check = subprocess.run(
        [sys.executable, str(ROOT / "scripts/battery.py"), str(ROOT / "example/DEMO.md"), "--strict"],
        cwd=ROOT, check=True, capture_output=True, text=True)
    reports = []
    with serve_checkout() as url, sync_playwright() as playwright:
        for browser_name in ("chromium", "webkit"):
            browser = getattr(playwright, browser_name).launch()
            try:
                for width, height in VIEWPORTS:
                    for theme in ("light", "dark"):
                        name = "{}-{}-{}".format(browser_name, width, theme)
                        context = browser.new_context(
                            viewport={"width": width, "height": height},
                            color_scheme=theme, is_mobile=width < 768,
                            has_touch=width < 768, device_scale_factor=1)
                        origin = urlparse(url).netloc
                        context.route("**/*", lambda route: route.continue_()
                                      if urlparse(route.request.url).netloc == origin else route.abort())
                        page = context.new_page()
                        page.set_default_timeout(10000)
                        report = {"name": name, "browser": browser_name,
                                  "browser_version": browser.version, "width": width,
                                  "height": height, "theme": theme}
                        try:
                            report["metrics"] = check_page(page, url, width, height, output,
                                                           name, demo_check.stdout)
                            report["status"] = "passed"
                            print("PASS " + name, flush=True)
                        except Exception as error:
                            report["status"] = "failed"
                            report["error"] = str(error)
                            print("FAIL {}: {}".format(name, error), flush=True)
                        finally:
                            reports.append(report)
                            (output / "report.json").write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")
                            context.close()
                if browser_name == "chromium":
                    context = browser.new_context(viewport={"width": 1200, "height": 630})
                    try:
                        page = context.new_page()
                        response = page.goto(url.replace("/docs/", "/assets/before-after.svg"))
                        require(response is not None and response.ok, "Before/after visual did not load")
                        page.screenshot(path=str(output / "before-after-visual.png"))
                    finally:
                        context.close()
            finally:
                browser.close()
    failures = [report for report in reports if report["status"] != "passed"]
    print("{} of {} browser/viewport/theme combinations passed".format(len(reports) - len(failures), len(reports)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
