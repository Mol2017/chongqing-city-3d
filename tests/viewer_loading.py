"""Exercise the public viewer in an empty mobile Chrome profile.

Run with: python tests/viewer_loading.py URL
Requires Playwright for Python and an installed Google Chrome.
"""
import argparse
from pathlib import Path
import re
import shutil
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import sync_playwright


FIRST_FRAME = """
performance.setResourceTimingBufferSize(2048);
new MutationObserver((mutations, observer) => {
  if (!document.querySelector('#stage.rendered')) return;
  const entries = [...performance.getEntriesByType('navigation'), ...performance.getEntriesByType('resource')];
  window.firstCityFrame = {
    ms: performance.now(),
    bytes: entries.reduce((total, entry) => total + entry.encodedBodySize, 0)
  };
  observer.disconnect();
}).observe(document, {subtree:true, attributes:true, attributeFilter:['class']});
"""
DETAIL_READY = "document.querySelector('#detail-state').textContent === '近景已加载'"


def check(browser, url, recovery, screenshot=None):
    context = browser.new_context(viewport={"width": 390, "height": 760}, is_mobile=True,
                                  has_touch=True, device_scale_factor=1, service_workers="block")
    try:
        page = context.new_page()
        cdp = context.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
        page.set_default_timeout(90000)
        page.add_init_script(FIRST_FRAME)
        errors, requests = [], []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("request", lambda request: requests.append(urlsplit(request.url).path))
        if recovery:
            # Prove that the bundled decoder also works without native gzip streams.
            page.add_init_script("window.DecompressionStream = undefined;")
            page.route("**/nearby/*.gz", lambda route: route.abort("internetdisconnected"))
        else:
            cdp.send("Network.emulateNetworkConditions", {
                "offline": False, "latency": 120, "downloadThroughput": 500000,
                "uploadThroughput": 125000, "connectionType": "cellular4g",
            })
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_function("window.firstCityFrame")
        stats = page.evaluate("window.firstCityFrame")
        count = page.locator("#tot").text_content()
        assert "渐进画质" in count and re.search(r"[1-9][\d,]* 个模型", count), count
        assert 0 < stats["bytes"] < 6_000_000, stats
        print(f"Cold start: {count}, {stats['bytes']:,} encoded bytes, {stats['ms']/1000:.1f}s", flush=True)
        if recovery:
            page.wait_for_function("!document.querySelector('#detail-retry').hidden")
            context.set_offline(True)
            page.unroute("**/nearby/*.gz")
            page.locator("#t-day").evaluate("button => button.click()")
            assert page.evaluate("!navigator.onLine")
            with page.expect_event("requestfailed", predicate=lambda request: "/nearby/" in request.url):
                page.locator('[data-view="hongyaCliff"]').evaluate("button => button.click()")
            page.wait_for_function("document.querySelector('#stage.day.rendered') && document.querySelector('#status').hidden")
            page.wait_for_function("!document.querySelector('#detail-retry').hidden")
            context.set_offline(False)
        page.wait_for_function(DETAIL_READY)
        assert not any(re.search(r"/scene-\d+\.bin$", path) for path in requests), requests
        details = {path for path in requests if "/nearby/" in path}
        assert details, "No view detail was requested"
        assert not errors, errors
        print(f"{'Offline recovery' if recovery else 'Throttled mobile'}: {len(details)} distinct detail files", flush=True)
        if screenshot:
            page.screenshot(path=str(screenshot), type="jpeg", quality=88)
    finally:
        context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("google-chrome"),
            args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-dev-shm-usage"])
        try:
            check(browser, urljoin(args.url, "?view=hongyaCliff&time=day"), False, args.screenshot)
            check(browser, args.url, True)
        finally:
            browser.close()
