"""Exercise the public viewer in an empty mobile Chrome profile.

Run with: python tests/viewer_loading.py URL
Requires Playwright for Python and an installed Google Chrome.
"""
import argparse
import gzip
import json
import struct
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
NEAR_READY = "document.querySelector('#stage').dataset.nearReady === 'true'"
FULL_READY = "document.querySelector('#stage').dataset.quality === 'full'"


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
        with page.expect_response(lambda res: urlsplit(res.url).path.endswith("/overview-v2.gz")) as opening:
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
            page.locator('[data-view="hongyaCliff"]').evaluate("button => button.click()")
            page.wait_for_function("document.querySelector('#stage.day.rendered') && document.querySelector('#status').hidden")
            page.wait_for_function("document.querySelector('#detail-state').textContent.includes('网络已断开')")
            context.set_offline(False)
        page.wait_for_function(NEAR_READY, timeout=180000)
        print(f"Near view ready after {page.evaluate('performance.now()')/1000:.1f}s", flush=True)
        if not recovery:
            # The first frame and near scene were measured on the slow link.
            # Verify eventual completion promptly on the runner's native link.
            cdp.send("Network.emulateNetworkConditions", {
                "offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1,
            })
            page.wait_for_function(FULL_READY, timeout=360000)
        assert not any(re.search(r"/scene-\d+\.bin$", path) for path in requests), requests
        details = {path for path in requests if "/nearby/" in path}
        raw = opening.value.body()
        raw = gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw
        size, = struct.unpack_from("<I", raw)
        packs = json.loads(raw[4:4 + size])["detailPacks"]
        requested = {path.rsplit("/", 1)[-1] for path in details}
        surface = {p["file"] for name, p in packs.items() if name.startswith("ground/")}
        assert requested & surface and requested - surface, "Both original scenery and buildings must refine"
        if not recovery:
            detail_bytes = sum(p["bytes"] for p in packs.values() if p["file"] in requested)
            expected = {p["file"] for p in packs.values()}
            assert requested == expected, f"Missing {len(expected - requested)} original model packs"
            assert page.locator("#detail-state").text_content() == "已达完整画质"
            print(f"Automatic full quality: {len(requested)} original packs, {detail_bytes:,} compressed bytes", flush=True)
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
