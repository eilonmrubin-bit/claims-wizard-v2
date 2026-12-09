"""Builds icon.ico (EXE) and frontend/public/favicon.ico (window icon) from the pixel logo.

The logo's gold frame and margins are cropped away so the hat fills the icon square.
- Sizes that are whole multiples of the 40px art (40, 80, 120...) and every larger size
  are drawn pixel by pixel (nearest neighbour): crisp pixel art.
- Smaller sizes (16-36: title bar, taskbar, Explorer lists) are reduced from the 4x art
  with a high-quality filter and lightly sharpened, like the in-app logo at small sizes.
  Dropping pixels there (nearest neighbour) breaks thin lines such as the quill.
Every size Windows asks for at 100%-300% display scale is stored, so Windows never
rescales (blurs) the icon itself.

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


def main() -> None:
    images = icon_images()
    largest = images[-1]
    for path in (ROOT / "icon.ico", ROOT / "frontend" / "public" / "favicon.ico"):
        largest.save(path, format="ICO", sizes=[im.size for im in images], append_images=images[:-1])
        print(f"{path.relative_to(ROOT)} written")


if __name__ == "__main__":
    main()
