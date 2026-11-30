"""One-off: turn data/portrait-source.png into data/portrait.txt (ASCII art).

Run locally when the photo changes:  python scripts/make_portrait.py
Needs Pillow. The daily workflow only reads portrait.txt, so it never needs the photo.
"""
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "portrait-source.png"
OUT = ROOT / "data" / "portrait.txt"

COLS = 78                 # characters per line
CHAR_ASPECT = 0.52        # glyph width / line height of the mono font as drawn
CROP = (0.06, 0.0, 0.94, 0.66)   # left, top, right, bottom as fractions: head and shoulders
RAMP = " .:-=+*cs#%@"     # light -> dark
GAMMA = 0.62              # < 1 darkens mid-tones so a brightly lit face keeps its detail


def main() -> None:
    img = Image.open(SRC).convert("RGBA")
    w, h = img.size
    img = img.crop((int(CROP[0] * w), int(CROP[1] * h), int(CROP[2] * w), int(CROP[3] * h)))
    alpha = img.getchannel("A")
    gray = ImageOps.grayscale(img.convert("RGB"))
    gray = ImageEnhance.Contrast(ImageOps.autocontrast(gray, cutoff=1)).enhance(1.15)

    rows = round(COLS * (img.height / img.width) * CHAR_ASPECT)
    gray = gray.resize((COLS, rows), Image.LANCZOS)
    alpha = alpha.resize((COLS, rows), Image.LANCZOS)

    lines = []
    for y in range(rows):
        line = []
        for x in range(COLS):
            if alpha.getpixel((x, y)) < 110:          # transparent background
                line.append(" ")
                continue
            darkness = (1 - gray.getpixel((x, y)) / 255) ** GAMMA
            line.append(RAMP[min(len(RAMP) - 1, int(darkness * len(RAMP)))])
        lines.append("".join(line).rstrip())
    OUT.write_text("\n".join(lines) + "\n")
    print(f"wrote {OUT} ({COLS}x{rows})")


if __name__ == "__main__":
    main()
