"""Builds icon.ico (EXE) and frontend/public/favicon.ico (window icon) from the pixel logo.

The logo's gold frame and margins are cropped away so the hat fills the icon square.
- Sizes that are whole multiples of the 40px art (40, 80, 120...) and every larger size
  are drawn pixel by pixel (nearest neighbour): crisp pixel art.
- Smaller sizes (16-36: title bar, taskbar, Explorer lists) are reduced from the 4x art
  with a high-quality filter and lightly sharpened, like the in-app logo at small sizes.
  Dropping pixels there (nearest neighbour) breaks thin lines such as the quill.
Every size Windows asks for at 100%-300% display scale is stored, so Windows never
rescales (blurs) the icon itself.

Also builds frontend/public/case.ico, the icon of a shared case file (.ashaf): a parchment
document with a folded corner and the hat on it (user chose 9.12). The launcher copies it
next to the preferences and registers it as the file type's icon.

Usage (needs Pillow): python make_icon.py
"""
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).parent
LOGO = ROOT / "frontend" / "src" / "assets" / "app-logo.png"  # the 48px art enlarged 4x
CROP_X, CROP_Y, CROP_SIZE = 5, 3, 40  # in native 48px art: hat, feather and book, no frame
SIZES = [16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 120, 128, 160, 200, 240, 256]


def icon_images() -> list[Image.Image]:
    logo = Image.open(LOGO).convert("RGBA")
    scale = logo.width // 48
    big = logo.crop((CROP_X * scale, CROP_Y * scale, (CROP_X + CROP_SIZE) * scale, (CROP_Y + CROP_SIZE) * scale))
    native = big.resize((CROP_SIZE, CROP_SIZE), Image.NEAREST)
    images = []
    for size in SIZES:
        if size >= CROP_SIZE:
            images.append(native.resize((size, size), Image.NEAREST))
        else:
            small = big.resize((size, size), Image.LANCZOS)
            images.append(small.filter(ImageFilter.UnsharpMask(radius=0.6, percent=80, threshold=0)))
    return images


# --- Case file icon -------------------------------------------------------------------------
CASE_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 128, 144, 192, 240, 256]
# The logo's dark background and glow colours, removed around the hat (flood fill from the edges)
LOGO_BG = {
    (0x23, 0x2C, 0x38), (0x1A, 0x22, 0x2C), (0x14, 0x1A, 0x22), (0x0F, 0x14, 0x1A), (0x0A, 0x0D, 0x12),
    (0x06, 0x08, 0x0B), (0x7A, 0x67, 0x38), (0x5A, 0x4E, 0x33), (0x3E, 0x39, 0x2D), (0x2A, 0x2C, 0x2D),
    (0x1D, 0x23, 0x29),
}
INK = (0x07, 0x08, 0x0A, 255)
PAPER = [(0xFB, 0xF7, 0xEA, 255), (0xEF, 0xE6, 0xCC, 255), (0xD9, 0xCB, 0xA4, 255), (0xB8, 0xA6, 0x7A, 255)]


def _hat_without_background(native: Image.Image) -> Image.Image:
    """The 40px art with its background made transparent, and loose sparkles (< 30 px) dropped."""
    im = native.copy()
    px = im.load()
    n = im.width
    stack = [(x, y) for x in range(n) for y in (0, n - 1)] + [(x, y) for y in range(n) for x in (0, n - 1)]
    seen = set()
    while stack:
        x, y = stack.pop()
        if (x, y) in seen or not (0 <= x < n and 0 <= y < n):
            continue
        seen.add((x, y))
        if px[x, y][:3] in LOGO_BG:
            px[x, y] = (0, 0, 0, 0)
            stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    seen = set()
    for y in range(n):
        for x in range(n):
            if not px[x, y][3] or (x, y) in seen:
                continue
            part, todo = [], [(x, y)]
            while todo:
                p = todo.pop()
                a, b = p
                if p in seen or not (0 <= a < n and 0 <= b < n) or not px[a, b][3]:
                    continue
                seen.add(p)
                part.append(p)
                todo += [(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)]
            if len(part) < 30:
                for p in part:
                    px[p] = (0, 0, 0, 0)
    return im


def case_icon_48(native: Image.Image) -> Image.Image:
    """48px pixel art: parchment page (folded top corner, two text lines) with the hat on it."""
    from PIL import ImageDraw

    im = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1, fold = 7, 1, 40, 46, 9
    d.polygon([(x0, y0), (x1 - fold, y0), (x1, y0 + fold), (x1, y1), (x0, y1)], fill=PAPER[0], outline=INK)
    d.line([(x0 + 2, y1 - 1), (x1 - 1, y1 - 1)], fill=PAPER[2])
    d.line([(x1 - 1, y0 + fold + 1), (x1 - 1, y1 - 1)], fill=PAPER[2])
    d.polygon([(x1 - fold, y0), (x1 - fold, y0 + fold), (x1, y0 + fold)], fill=PAPER[2], outline=INK)
    d.line([(x0 + 4, y0 + 6), (x0 + 19, y0 + 6)], fill=PAPER[3])
    d.line([(x0 + 4, y0 + 9), (x0 + 16, y0 + 9)], fill=PAPER[3])
    hat = _hat_without_background(native).resize((160, 160), Image.NEAREST).resize((26, 26), Image.LANCZOS)
    hat = hat.filter(ImageFilter.UnsharpMask(radius=0.6, percent=80, threshold=0))
    im.alpha_composite(hat, (11, 18))
    return im


def case_icon_images() -> list[Image.Image]:
    logo = Image.open(LOGO).convert("RGBA")
    scale = logo.width // 48
    big = logo.crop((CROP_X * scale, CROP_Y * scale, (CROP_X + CROP_SIZE) * scale, (CROP_Y + CROP_SIZE) * scale))
    art = case_icon_48(big.resize((CROP_SIZE, CROP_SIZE), Image.NEAREST))
    images = []
    for size in CASE_SIZES:
        if size % 48 == 0:
            images.append(art.resize((size, size), Image.NEAREST))  # whole multiples: crisp
        elif size > 48:
            k = size // 48  # nearest whole multiple, centred on a transparent square
            tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            tile.alpha_composite(art.resize((48 * k, 48 * k), Image.NEAREST), ((size - 48 * k) // 2,) * 2)
            images.append(tile)
        else:
            small = art.resize((48 * 4, 48 * 4), Image.NEAREST).resize((size, size), Image.LANCZOS)
            images.append(small.filter(ImageFilter.UnsharpMask(radius=0.6, percent=80, threshold=0)))
    return images


def _save_ico(images: list[Image.Image], path: Path) -> None:
    largest = images[-1]
    largest.save(path, format="ICO", sizes=[im.size for im in images], append_images=images[:-1])
    print(f"{path.relative_to(ROOT)} written")


def main() -> None:
    images = icon_images()
    for path in (ROOT / "icon.ico", ROOT / "frontend" / "public" / "favicon.ico"):
        _save_ico(images, path)
    _save_ico(case_icon_images(), ROOT / "frontend" / "public" / "case.ico")


if __name__ == "__main__":
    main()
