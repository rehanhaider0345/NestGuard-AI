"""Build logo assets from the official logo (Resources/logo-flat.png).

The source is a flat logo on a plain grey background. We:
  1. make the outer grey transparent (with smooth anti-aliased edges),
  2. turn grey "holes" inside the mark (faces, gaps) white,
  3. export the mark, the full logo, toolbar icons and a favicon.

Run from the project root:  server/.venv/bin/python scripts/make_assets.py
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Resources" / "logo-flat.png"
SPLIT_Y = 1310          # empty band between the shield and the "NestGuard AI" wordmark
EDGE = 110.0            # colour distance treated as fully opaque


def cut_out(img: Image.Image) -> Image.Image:
    rgb = np.asarray(img.convert("RGB")).astype(float)
    h, w, _ = rgb.shape
    grey = np.median(np.concatenate([rgb[:10].reshape(-1, 3), rgb[-10:].reshape(-1, 3)]), axis=0)
    dist = np.sqrt(((rgb - grey) ** 2).sum(-1))
    alpha = np.clip(dist / EDGE, 0, 1)

    # Grey region connected to the image border = outside background.
    near_grey = Image.fromarray(np.where(dist < 40, 255, 0).astype(np.uint8)).copy()
    for corner in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        ImageDraw.floodfill(near_grey, corner, 128)
    outside = np.asarray(near_grey) == 128
    outside = np.asarray(Image.fromarray(outside.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))) > 0

    a = alpha[..., None]
    # Outside edge pixels: un-mix the grey to recover the true colour, keep partial alpha.
    fg = np.where(a > 0, (rgb - (1 - a) * grey) / np.maximum(a, 1e-3), 0)
    # Inside pixels: replace the grey with white (holes become white, edges blend into white).
    inside = rgb + (1 - a) * (255 - grey)

    out_rgb = np.where(outside[..., None], fg, inside)
    out_a = np.where(outside, alpha, 1.0)
    rgba = np.dstack([np.clip(out_rgb, 0, 255), out_a * 255]).astype(np.uint8)
    return Image.fromarray(rgba)


def trim_square(img: Image.Image, pad: float = 0.04) -> Image.Image:
    img = img.crop(img.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox())
    side = int(max(img.size) * (1 + pad * 2))
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
    return canvas


def tile(mark: Image.Image, size: int = 512) -> Image.Image:
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
    base.paste(Image.new("RGBA", (size, size), (255, 255, 255, 255)), (0, 0), mask)
    inner = mark.resize((int(size * 0.92), int(size * 0.92)), Image.LANCZOS)
    base.alpha_composite(inner, ((size - inner.width) // 2, (size - inner.height) // 2))
    return base


def main() -> None:
    full = cut_out(Image.open(SRC))
    mark = trim_square(full.crop((0, 0, full.width, SPLIT_Y)))
    full_logo = full.crop(full.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox())

    for folder in (ROOT / "extension/images", ROOT / "server/assets"):
        folder.mkdir(parents=True, exist_ok=True)
        mark.resize((512, 512), Image.LANCZOS).save(folder / "logo-mark.png", optimize=True)
        full_logo.resize((900, int(900 * full_logo.height / full_logo.width)), Image.LANCZOS).save(folder / "logo-full.png", optimize=True)

    t = tile(mark)
    for n in (16, 32, 48, 128):
        icon = t.resize((n, n), Image.LANCZOS)
        if n <= 32:
            icon = icon.filter(ImageFilter.UnsharpMask(radius=1, percent=60))
        icon.save(ROOT / f"extension/icons/icon{n}.png", optimize=True)
    t.resize((64, 64), Image.LANCZOS).save(ROOT / "server/assets/favicon.png", optimize=True)
    print("assets written")


if __name__ == "__main__":
    main()
