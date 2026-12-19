"""Exercise the deployed files on a project subpath in fresh signed-out contexts.

Run python build.py first. Set DEMO_URL to test the public Pages deployment.
"""

import json
import math
import os
import re
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "/pendulum-forecast/"
SOURCE = "https://github.com/loaff123/pendulum-forecast"
PAGES = "https://loaff123.github.io" + PROJECT


@pytest.fixture(scope="module")
def url(tmp_path_factory):
    if live := os.environ.get("DEMO_URL"):
        assert live == PAGES
        yield live
        return

    assert (ROOT / "dist/index.html").is_file(), "Run python build.py before browser tests"
    folder = tmp_path_factory.mktemp("site")
    shutil.copytree(ROOT / "dist", folder / PROJECT.strip("/"))
    handler = partial(SimpleHTTPRequestHandler, directory=str(folder))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{PROJECT}"
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        options = {}
        if not Path(p.chromium.executable_path).exists() and shutil.which("chromium"):
            options["executable_path"] = shutil.which("chromium")
        chromium = p.chromium.launch(**options)
        yield chromium
        chromium.close()


def test_readme_link():
    intro = (ROOT / "README.md").read_text(encoding="utf-8")[:1000]
    assert f"]({PAGES})" in intro or f'href="{PAGES}"' in intro


def check_readings(page, series, law, sample):
    """Check the actual rendered geometry and score against the checked-in data."""
    assert int(page.input_value("#scrub")) == sample
    assert f"{sample / 100:.2f}" in page.inner_text("#time")
    error = [m - s for m, s in zip(series[law], series["measured"], strict=True)]
    mae = math.fsum(map(abs, error[2000:])) / 4000
    values = {
        "measured": series["measured"][sample],
        "predicted": series[law][sample],
        "difference": abs(error[sample]),
        "mae": mae,
    }
    for name, degrees in values.items():
        display = page.inner_text(f"#{name}").replace("−", "-").lstrip("+")
        assert display == f"{degrees:.2f}°".replace("-0.00°", "0.00°"), name
    for arm, name in (("sensor", "measured"), ("model", "predicted")):
        transform = page.get_attribute(f"#{arm}-arm", "transform")
        rotation = float(re.fullmatch(r"rotate\(([^)]+)\)", transform)[1])
        assert rotation == pytest.approx(-values[name], abs=0.005)
    return error


def check_trace(page, selector, expected):
    path = page.locator(selector)
    expect(path).to_be_visible()
    zero = float(path.get_attribute("data-zero"))
    scale = float(path.get_attribute("data-scale"))
    assert scale > 0
    coords = re.findall(r"[ML](-?[\d.]+),(-?[\d.]+)", path.get_attribute("d"))
    assert len(coords) == len(expected)
    # Test each SVG vertex. A stale line from any other law or trial must fail.
    previous = -math.inf
    for (x, y), value in zip(coords, expected, strict=True):
        assert float(x) > previous
        previous = float(x)
        assert abs(float(y) - (zero - value * scale)) <= 0.02


def positive_swings(values):
    """Locate complete positive lobes and time their peaks in milliseconds."""
    signs = "".join("+" if x > 0 else "-" for x in values)
    for lobe in re.finditer(r"(?<=-)\++(?=-)", signs):
        indices = range(*lobe.span())
        height = max(values[i] for i in indices)
        plateau = [i for i in indices if values[i] == height]
        yield height, 5 * (plateau[0] + plateau[-1])  # midpoint at 10 ms/sample


def check_diagnostics(page, series, law):
    measured = list(positive_swings(series["measured"]))
    predicted = list(positive_swings(series[law]))
    n = min(len(measured), len(predicted))
    assert n >= 58
    check_trace(page, "#peaks-0", [h for h, t in predicted[:n]])
    check_trace(page, "#peaks-1", [h for h, t in measured[:n]])
    check_trace(page, "#lag-0", [predicted[i][1] - measured[i][1] for i in range(n)])


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_replay_and_compare(browser, url, width, height):
    trials = json.loads((ROOT / "web/trajectories.json").read_text(encoding="utf-8"))["trials"]
    with browser.new_context(viewport={"width": width, "height": height},
                             is_mobile=width < 500, has_touch=width < 500) as context:
        page = context.new_page()
        problems = []
        page.on("pageerror", lambda exc: problems.append(str(exc)))
        page.on("console", lambda msg: problems.append(msg.text) if msg.type == "error" else None)
        page.on("requestfailed", lambda req: problems.append((req.url, req.failure)))
        page.on("response", lambda r: problems.append((r.url, r.status))
                if r.status >= 400 or not r.url.startswith(url) else None)
        assert page.goto(url).ok
        assert page.url == url
        assert page.get_attribute("#source", "href") == SOURCE
        assert page.get_attribute("html", "lang") == "en"
        expect(page.locator("#predict")).to_have_text("Predict the rest")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        check_readings(page, trials[0], "none", 3750)

        # Capture the first frame synchronously, independently of machine speed.
        page.evaluate("""() => document.addEventListener('click', () => {
            window.replayStart = document.querySelector('#scrub').valueAsNumber;
        }, {once: true})""")
        page.click("#predict")
        assert page.evaluate("window.replayStart") == 2000
        page.wait_for_function("document.querySelector('#scrub').valueAsNumber > 2000")
        page.click("#toggle")
        paused = int(page.input_value("#scrub"))
        check_readings(page, trials[0], "none", paused)

        scrub = page.locator("#scrub")
        width_px = scrub.bounding_box()["width"]
        scrub.click(position={"x": width_px * 0.20, "y": 50})
        assert 0 < int(scrub.input_value()) < 2000
        scrub.click(position={"x": width_px * 0.70, "y": 50})
        assert 2000 < int(scrub.input_value()) < 5999
        scrub.press("Home")
        check_readings(page, trials[0], "none", 0)
        scrub.press("End")
        scrub.press("ArrowLeft")
        assert int(scrub.input_value()) == 5998
        scrub.press("Shift+ArrowLeft")
        sample = 5898
        assert int(scrub.input_value()) == sample

        page.check("#errors")
        page.click("#diagnostics summary")
        for index, series in enumerate(trials):
            page.select_option("#trial", str(index))
            for law in ("none", "linear", "quadratic"):
                page.check(f'input[name=law][value="{law}"]')
                check_trace(page, "#error-line", check_readings(page, series, law, sample))
                check_trace(page, "#angle-chart-0", series[law])
                check_trace(page, "#angle-chart-1", series["measured"])
                check_diagnostics(page, series, law)

        page.click("#zh")
        expect(page.locator("#predict")).to_have_text("预测后 40 秒")
        assert page.get_attribute("html", "lang").lower().startswith("zh")
        assert page.input_value("#trial") == "2"
        assert page.is_checked('input[value="quadratic"]')
        assert page.is_checked("#errors")
        assert page.is_visible("#peaks")
        check_trace(page, "#error-line", check_readings(page, trials[2], "quadratic", sample))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        page.click("#reset")
        assert page.input_value("#trial") == "0"
        assert page.is_checked('input[value="none"]')
        assert not page.is_checked("#errors")
        assert not page.is_visible("#errors-panel")
        expect(page.locator("#predict")).to_have_text("预测后 40 秒")
        page.click("#en")
        expect(page.locator("#predict")).to_have_text("Predict the rest")
        check_readings(page, trials[0], "none", 3750)
        page.click("#methods summary")
        page.click("#inspect")
        check_trace(page, "#error-line", check_readings(page, trials[1], "linear", 4012))
        check_diagnostics(page, trials[1], "linear")
        page.keyboard.press("r")
        check_readings(page, trials[0], "none", 3750)
        assert not problems

        if url == PAGES:
            # Exercise the public round trip without saved GitHub or Pages cookies.
            with page.expect_popup() as popup:
                page.click("#source")
            repo = popup.value
            repo.wait_for_load_state("domcontentloaded")
            expect(repo).to_have_url(SOURCE)
            target = repo.locator(f'article a[href="{PAGES}"]').first
            expect(target).to_be_visible()
            target.click()
            # The rendered README or browser may open the link in a new tab.
            demo = context.pages[-1]
            expect(demo).to_have_url(PAGES)
            expect(demo.locator("#mae")).to_have_text("24.77°")
            check_readings(demo, trials[0], "none", 3750)
