"""Bake the viewer's local skyline reflections. Requires Playwright, Pillow and Chrome."""
import argparse
import base64
from io import BytesIO
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile

from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright


def bake(viewer, chrome, output):
    side = 256
    atlas = Image.new("RGB", (side * 6, side * 4))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome, args=[
            "--use-angle=gl", "--enable-gpu", "--ignore-gpu-blocklist", "--disable-dev-shm-usage"
        ])
        page = browser.new_page(viewport={"width": side, "height": side}, device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" and "THREE" in msg.text else None)
        page.goto(viewer.rstrip("/") + "/?shot=facadeProbe&time=day&t=30", wait_until="domcontentloaded")
        page.wait_for_function("document.title === 'ready' && typeof captureFacadeFace === 'function'", timeout=90000)
        for row in range(4):
            for face in range(6):
                url = page.evaluate("([row, face]) => captureFacadeFace(row, face)", [row, face])
                with Image.open(BytesIO(base64.b64decode(url.partition(",")[2]))) as image:
                    if image.size != (side, side):
                        raise ValueError(f"Unexpected cube face size {image.size}")
                    blurred = image.convert("RGB").filter(ImageFilter.GaussianBlur(1.35))
                    atlas.paste(blurred, (face * side, row * side))
        browser.close()
        if errors:
            raise RuntimeError("\n".join(errors))
    with NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        atlas.save(temp, format="JPEG", quality=90, optimize=True)
        temp.chmod(0o644)
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--viewer", default="http://localhost:8765")
    parser.add_argument("--chrome", default=shutil.which("google-chrome") or shutil.which("chromium"))
    args = parser.parse_args()
    bake(args.viewer, args.chrome, Path(__file__).resolve().parents[1] / "viewer" / "facade-env-day.jpg")
