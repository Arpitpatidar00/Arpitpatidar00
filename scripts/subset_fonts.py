"""One-off: shrink fonts/src/*.woff2 to the characters the cards use -> fonts/*.woff2.

Run locally after adding a font or a new symbol:  pip install fonttools brotli && python scripts/subset_fonts.py
Fonts are OFL-licensed (Instrument Serif, Geist, Geist Mono) and embedded in the SVGs.
"""
import json
from pathlib import Path
from fontTools import subset

ROOT = Path(__file__).resolve().parent.parent
TEXT = "".join(chr(c) for c in range(0x20, 0x7F)) + "→↗·★—–’‘“”…✦●×"
FONTS = {
    "instrument-serif-latin-400-normal.woff2": "serif-400.woff2",
    "instrument-serif-latin-400-italic.woff2": "serif-italic.woff2",
    "geist-latin-400-normal.woff2": "sans-400.woff2",
    "geist-latin-600-normal.woff2": "sans-600.woff2",
    "geist-mono-latin-400-normal.woff2": "mono-400.woff2",
}

metrics = {}
for src, dst in FONTS.items():
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    font = subset.load_font(ROOT / "fonts" / "src" / src, opts)
    sub = subset.Subsetter(opts)
    sub.populate(text=TEXT)
    sub.subset(font)
    subset.save_font(font, ROOT / "fonts" / dst, opts)
    cmap, hmtx, upem = font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm
    metrics[dst] = {ch: round(hmtx[cmap[ord(ch)]][0] / upem, 4) for ch in TEXT if ord(ch) in cmap}
    print(dst, (ROOT / "fonts" / dst).stat().st_size, "bytes")

(ROOT / "fonts" / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False) + "\n")
print("wrote fonts/metrics.json (advance widths in em, used for text layout)")
