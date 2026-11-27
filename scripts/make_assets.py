"""Render PNG icons from the SVG logo (extension/images/logo.svg).

Uses headless Google Chrome to rasterise the SVG, then Pillow to resize.
Run from the project root:  server/.venv/bin/python scripts/make_assets.py
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "extension" / "images" / "logo.svg"
CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "google-chrome",
    "chromium",
]

TILE_HTML = """<html><body style="margin:0;background:transparent">
<div style="width:512px;height:512px;border-radius:116px;overflow:hidden;
  background:radial-gradient(circle at 30% 20%,#1d3f8f,#0a1838 70%);
  display:flex;align-items:center;justify-content:center">
  <img src="{svg}" style="width:470px;height:470px;margin-top:10px"></div></body></html>"""

MARK_HTML = """<html><body style="margin:0;background:transparent">
<img src="{svg}" style="width:512px;height:512px"></body></html>"""


def chrome() -> str:
    for path in CHROME_PATHS:
        if Path(path).exists() or shutil.which(path):
            return path
    raise SystemExit("Google Chrome not found")


def render(html: str, out: Path) -> Image.Image:
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html.format(svg=SVG.as_uri()))
        subprocess.run(
            [chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
             "--allow-file-access-from-files", "--default-background-color=00000000",
             "--window-size=512,512", f"--screenshot={out}", page.as_uri()],
            check=True, capture_output=True,
        )
    return Image.open(out).convert("RGBA")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tile = render(TILE_HTML, Path(tmp) / "tile.png")
        mark = render(MARK_HTML, Path(tmp) / "mark.png")
    for n in (16, 32, 48, 128):
        icon = tile.resize((n, n), Image.LANCZOS)
        if n <= 32:
            icon = icon.filter(ImageFilter.UnsharpMask(radius=1, percent=50))
        icon.save(ROOT / f"extension/icons/icon{n}.png", optimize=True)
    tile.resize((64, 64), Image.LANCZOS).save(ROOT / "server/assets/favicon.png", optimize=True)
    mark.resize((256, 256), Image.LANCZOS).save(ROOT / "server/assets/logo.png", optimize=True)
    print("icons written")


if __name__ == "__main__":
    main()
