"""Render every profile card as an animated SVG, in a light and a dark version.

Reads data/profile.json (your words), data/contributions.json + data/repos.json
(from fetch_data.py) and data/portrait.txt (from make_portrait.py).
Writes cards/<name>-light.svg and cards/<name>-dark.svg. Standard library only.

  python scripts/render_cards.py           # animated (what GitHub shows)
  STATIC=1 python scripts/render_cards.py  # final frame only, for previews
"""
from __future__ import annotations

import base64
import collections
import datetime as dt
import html
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "cards"
FONTS = ROOT / "fonts"
STATIC = os.environ.get("STATIC") == "1"

PROFILE = json.loads((DATA / "profile.json").read_text())
CONTRIB = json.loads((DATA / "contributions.json").read_text())
REPOS = json.loads((DATA / "repos.json").read_text())
METRICS = json.loads((FONTS / "metrics.json").read_text())

W = 880.0          # full-width card
THIRD = W / 3      # tile / repo card
INSET = 6          # every card is a rounded panel inset by this much, so cards placed
                   # edge to edge in the README get a 12px gutter between them

THEMES = {
    "light": {
        "bg": "#f4f2ed", "ink": "#1d1b18", "muted": "#6b665e", "faint": "#a39d93",
        "line": "#e2ddd3", "accent": "#c2690a",
        "scale": ["#e7e2d8", "#f6d6a2", "#eeb257", "#d8891a", "#a35d05"],
    },
    "dark": {
        "bg": "#151412", "ink": "#f1ede6", "muted": "#a19a8f", "faint": "#6d675e",
        "line": "#2a2824", "accent": "#f5a524",
        "scale": ["#23211d", "#4d3711", "#85581a", "#c7851f", "#f5a524"],
    },
}

FONT_FILES = {
    "serif": ("Instrument Serif", "serif-400.woff2", "normal", 400),
    "serif-italic": ("Instrument Serif", "serif-italic.woff2", "italic", 400),
    "sans": ("Geist", "sans-400.woff2", "normal", 400),
    "sans-bold": ("Geist", "sans-600.woff2", "normal", 600),
    "mono": ("Geist Mono", "mono-400.woff2", "normal", 400),
}
LANG_COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#e8c547", "Rust": "#dea584", "Python": "#3572a5",
    "HTML": "#e34c26", "Go": "#00add8", "Solidity": "#aa6746", "CSS": "#663399",
}


# ---------------------------------------------------------------- helpers

def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def text_width(text: str, font: str, size: float) -> float:
    widths = METRICS[FONT_FILES[font][1]]
    return sum(widths.get(ch, 0.6) for ch in text) * size


def wrap(text: str, font: str, size: float, max_width: float) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and text_width(trial, font, size) > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def fmt(n: int) -> str:
    return f"{n:,}"


def font_css(fonts: set[str]) -> str:
    rules = []
    for key in sorted(fonts):
        family, file, style, weight = FONT_FILES[key]
        b64 = base64.b64encode((FONTS / file).read_bytes()).decode()
        rules.append(
            f"@font-face{{font-family:'{family}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}"
        )
    return "".join(rules)


BASE_CSS = """
.serif{font-family:'Instrument Serif',Georgia,serif}
.it{font-family:'Instrument Serif',Georgia,serif;font-style:italic}
.sans{font-family:'Geist',-apple-system,'Segoe UI',sans-serif}
.bold{font-family:'Geist',-apple-system,'Segoe UI',sans-serif;font-weight:600}
.mono{font-family:'Geist Mono',ui-monospace,SFMono-Regular,Menlo,monospace}
.up{opacity:0;animation:up .7s cubic-bezier(.2,.7,.2,1) forwards}
@keyframes up{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}.up,.a{opacity:1!important;transform:none!important}}
"""
STATIC_CSS = "*{animation:none!important}.up,.a{opacity:1!important;transform:none!important}"


def card(name: str, width: float, height: float, title: str, fonts: set[str], css: str, body) -> None:
    """body(theme_dict) -> svg markup. Writes the light and dark versions."""
    OUT.mkdir(exist_ok=True)
    for theme_name, t in THEMES.items():
        panel = (f'<rect x="{INSET}" y="{INSET}" width="{width - 2 * INSET:.3f}" '
                 f'height="{height - 2 * INSET}" rx="18" fill="{t["bg"]}"/>')
        style = font_css(fonts) + BASE_CSS + css + (STATIC_CSS if STATIC else "")
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.3f}" height="{height}" '
            f'viewBox="0 0 {width:.3f} {height}" role="img" aria-label="{esc(title)}">'
            f"<title>{esc(title)}</title><style>{style}</style>{panel}{body(t)}</svg>"
        )
        (OUT / f"{name}-{theme_name}.svg").write_text(svg)


def delay(seconds: float) -> str:
    return f'style="animation-delay:{seconds:.3f}s"'


# ---------------------------------------------------------------- data

DAYS = CONTRIB["days"]
TOTAL_YEAR = sum(d["count"] for d in DAYS)
LIFETIME = sum(CONTRIB["years"].values())


def streaks() -> tuple[int, int]:
    counts = [d["count"] for d in DAYS]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current, i = 0, len(counts) - 1
    if counts and counts[i] == 0:      # today not done yet: count from yesterday
        i -= 1
    while i >= 0 and counts[i]:
        current += 1
        i -= 1
    return current, longest


def monthly() -> list[tuple[str, int]]:
    totals = collections.OrderedDict()
    for d in DAYS:
        totals[d["date"][:7]] = totals.get(d["date"][:7], 0) + d["count"]
    return list(totals.items())[-12:]


def fill(text: str) -> str:
    return text.replace("{lifetime_contributions}", fmt(LIFETIME)).replace(
        "{first_year}", str(PROFILE["first_year"]))


# ---------------------------------------------------------------- cards

def hero() -> None:
    p = PROFILE
    portrait = (DATA / "portrait.txt").read_text().rstrip("\n").split("\n")
    h = 452
    size, lh = 7.3, 8.6
    cols = max(len(line) for line in portrait)
    px = W - INSET - 28 - cols * size * 0.6
    py = (h - len(portrait) * lh) / 2 + size

    def portrait_svg(t):
        out = []
        for i, line in enumerate(portrait):
            runs, cur, cls = [], "", None
            for ch in line:
                c = "d" if ch in "#%@" else "l"
                if c != cls and cur:
                    runs.append((cls, cur))
                    cur = ""
                cls, cur = c, cur + ch
            if cur:
                runs.append((cls, cur))
            spans = "".join(
                f'<tspan fill="{t["ink"] if c == "d" else t["muted"]}">{esc(s)}</tspan>' for c, s in runs)
            out.append(f'<text class="mono a pl" x="{px:.1f}" y="{py + i * lh:.1f}" '
                       f'xml:space="preserve" {delay(0.25 + i * 0.028)}>{spans}</text>')
        return f'<g font-size="{size}">{"".join(out)}</g>'

    def body(t):
        y_tag = 330
        tagline = "".join(
            f'<text class="sans up" x="40" y="{y_tag + i * 26}" font-size="17.5" fill="{t["muted"]}" '
            f'{delay(0.45 + i * 0.08)}>{esc(line)}</text>' for i, line in enumerate(p["tagline"]))
        site_w = text_width(p["site_label"], "mono", 13)
        return (
            f'<text class="mono up" x="42" y="74" font-size="12" letter-spacing="2.4" fill="{t["accent"]}">'
            f'{esc(p["eyebrow"])}</text>'
            f'<text class="serif up" x="36" y="186" font-size="108" fill="{t["ink"]}" {delay(0.1)}>'
            f'{esc(p["name_first"])}</text>'
            f'<text class="it up" x="36" y="282" font-size="108" fill="{t["accent"]}" {delay(0.22)}>'
            f'{esc(p["name_last"])}</text>'
            f"{tagline}"
            f'<g class="up" {delay(0.7)}>'
            f'<text class="mono" x="42" y="410" font-size="13" fill="{t["ink"]}">{esc(p["site_label"])}'
            f'<tspan fill="{t["accent"]}"> ↗</tspan></text>'
            f'<text class="mono" x="{42 + site_w + 34:.1f}" y="410" font-size="13" fill="{t["faint"]}">'
            f'·  {esc(p["location"])}</text></g>'
            f"{portrait_svg(t)}"
        )

    css = (".pl{opacity:0;animation:pl .6s ease-out forwards}"
           "@keyframes pl{from{opacity:0;transform:translateX(-10px)}to{opacity:1;transform:none}}")
    title = f'{p["name_first"]} {p["name_last"]}. {p["eyebrow"].title()}. ' + " ".join(p["tagline"])
    card("hero", W, h, title, {"serif", "serif-italic", "sans", "mono"}, css, body)


def heatmap() -> None:
    h = 282
    pitch, gap = 15.5, 3.2
    first = dt.date.fromisoformat(DAYS[0]["date"])
    offset = (first.weekday() + 1) % 7               # GitHub weeks start on Sunday
    ncols = (len(DAYS) + offset + 6) // 7
    x0 = (W - (ncols * pitch - gap)) / 2
    y0 = 120

    def body(t):
        cells, months, seen = [], [], set()
        for i, d in enumerate(DAYS):
            col, row = divmod(i + offset, 7)
            x, y = x0 + col * pitch, y0 + row * pitch
            cells.append(f'<rect class="a c" x="{x:.1f}" y="{y:.1f}" width="{pitch - gap:.1f}" '
                         f'height="{pitch - gap:.1f}" rx="3" fill="{t["scale"][d["level"]]}" '
                         f'{delay(0.2 + col * 0.016)}><title>{d["count"]} on {d["date"]}</title></rect>')
            date = dt.date.fromisoformat(d["date"])
            key = d["date"][:7]
            if date.day <= 7 and row == 0 and key not in seen and col < ncols - 1:
                seen.add(key)
                months.append(f'<text class="mono" x="{x:.1f}" y="{y0 - 10}" font-size="10.5" '
                              f'fill="{t["faint"]}">{date.strftime("%b")}</text>')
        lx = W - x0 - 5 * pitch - text_width("more", "mono", 10.5) - 6
        legend = "".join(f'<rect x="{lx + i * pitch:.1f}" y="{h - 44}" width="{pitch - gap:.1f}" '
                         f'height="{pitch - gap:.1f}" rx="3" fill="{c}"/>' for i, c in enumerate(t["scale"]))
        return (
            f'<text class="mono up" x="{x0:.1f}" y="52" font-size="12" letter-spacing="2.4" '
            f'fill="{t["accent"]}">REFRESHED DAILY</text>'
            f'<text class="serif up" x="{x0 - 2:.1f}" y="90" font-size="34" fill="{t["ink"]}" {delay(0.08)}>'
            f'Every commit, <tspan class="it" fill="{t["accent"]}">in amber</tspan></text>'
            f'{"".join(months)}{"".join(cells)}'
            f'<text class="sans" x="{x0:.1f}" y="{h - 33}" font-size="13" fill="{t["muted"]}">'
            f'<tspan class="bold" fill="{t["ink"]}">{fmt(TOTAL_YEAR)}</tspan> contributions in the last year</text>'
            f'<text class="mono" x="{lx - 8:.1f}" y="{h - 34.5}" font-size="10.5" fill="{t["faint"]}" '
            f'text-anchor="end">less</text>{legend}'
            f'<text class="mono" x="{lx + 5 * pitch + 3:.1f}" y="{h - 34.5}" font-size="10.5" '
            f'fill="{t["faint"]}">more</text>'
        )

    css = (".c{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .45s ease-out forwards}"
           "@keyframes pop{from{opacity:0;transform:scale(.3)}to{opacity:1;transform:none}}")
    card("heatmap", W, h, f"Contribution graph: {fmt(TOTAL_YEAR)} contributions in the last year",
         {"serif", "serif-italic", "sans", "sans-bold", "mono"}, css, body)


def activity() -> None:
    h = 372
    months = monthly()
    current, longest = streaks()
    active = sum(1 for d in DAYS if d["count"])
    busiest = max(DAYS, key=lambda d: d["count"])
    busiest_day = dt.date.fromisoformat(busiest["date"]).strftime("%b %-d")
    peak = max(c for _, c in months) or 1
    bx0, bpitch, bw, base, bmax = 318, 44, 28, 214, 132

    def body(t):
        bars = []
        for i, (key, count) in enumerate(months):
            x = bx0 + i * bpitch
            bh = max(3, count / peak * bmax)
            colour = t["accent"] if count == peak else t["scale"][2]
            bars.append(f'<rect class="a b" x="{x}" y="{base - bh:.1f}" width="{bw}" height="{bh:.1f}" '
                        f'rx="5" fill="{colour}" {delay(0.3 + i * 0.05)}/>')
            label = dt.date.fromisoformat(key + "-01").strftime("%b")
            bars.append(f'<text class="mono" x="{x + bw / 2}" y="{base + 20}" font-size="10.5" '
                        f'fill="{t["faint"]}" text-anchor="middle">{label}</text>')
            if count == peak:
                bars.append(f'<text class="mono up" x="{x + bw / 2}" y="{base - bh - 9:.1f}" font-size="11.5" '
                            f'fill="{t["accent"]}" text-anchor="middle" {delay(0.9)}>{fmt(count)}</text>')

        def stat(x, big, small, label, d):
            return (f'<g class="up" {delay(d)}><text class="serif" x="{x}" y="{h - 62}" font-size="44" '
                    f'fill="{t["ink"]}">{big}<tspan fill="{t["faint"]}" font-size="30">{small}</tspan></text>'
                    f'<text class="sans" x="{x + 2}" y="{h - 36}" font-size="13" fill="{t["muted"]}">'
                    f'{esc(label)}</text></g>')

        return (
            f'<text class="mono up" x="42" y="58" font-size="12" letter-spacing="2.4" fill="{t["accent"]}">'
            f'THE LAST 12 MONTHS ON GITHUB</text>'
            f'<text class="serif up" x="38" y="158" font-size="84" fill="{t["ink"]}" {delay(0.1)}>'
            f'{fmt(TOTAL_YEAR)}</text>'
            f'<text class="sans up" x="42" y="190" font-size="16" fill="{t["muted"]}" {delay(0.18)}>'
            f'contributions</text>'
            f'{"".join(bars)}'
            f'<line x1="42" x2="{W - 42}" y1="{base + 46}" y2="{base + 46}" stroke="{t["line"]}"/>'
            + stat(42, current, f" / {longest}", "day streak now, and the longest", 1.0)
            + stat(42 + 270, active, " / 365", "days with a commit", 1.1)
            + stat(42 + 540, busiest["count"], "", f"on {busiest_day}, the busiest day", 1.2)
        )

    css = (".b{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);"
           "animation:grow .8s cubic-bezier(.2,.7,.2,1) forwards}"
           "@keyframes grow{to{transform:scaleY(1)}}")
    card("activity", W, h,
         f"{fmt(TOTAL_YEAR)} contributions in the last year, {current}-day streak, longest {longest}",
         {"serif", "sans", "mono"}, css, body)


def tile(spec: dict, index: int) -> None:
    h = 226
    value, size, base = fill(spec["value"]), 70, 132
    step = size * 1.1

    def odometer(t):
        x, parts = 28.0, []
        for k, ch in enumerate(value):
            w = text_width(ch, "serif", size)
            if ch.isdigit():
                d = int(ch)
                digits = "".join(f'<text x="{x:.1f}" y="{base + n * step:.1f}">{n}</text>' for n in range(10))
                parts.append(
                    f'<g clip-path="url(#clip{k})"><g class="roll" style="--to:{-d * step:.1f}px;'
                    f'animation-delay:{0.25 + k * 0.12:.2f}s;transform:translateY({-d * step:.1f}px)">'
                    f"{digits}</g></g>"
                    f'<clipPath id="clip{k}"><rect x="{x - 2:.1f}" y="{base - size * 0.78:.1f}" '
                    f'width="{w + 4:.1f}" height="{size * 1.0:.1f}"/></clipPath>')
            else:
                parts.append(f'<text x="{x:.1f}" y="{base}">{esc(ch)}</text>')
            x += w
        return f'<g class="serif" font-size="{size}" fill="{t["ink"]}">{"".join(parts)}</g>'

    def body(t):
        caption = "".join(
            f'<text class="sans" x="30" y="{186 + i * 19}" font-size="13" fill="{t["muted"]}">{esc(fill(line))}</text>'
            for i, line in enumerate(spec["caption"]))
        return (
            f'<text class="mono" x="30" y="50" font-size="12" letter-spacing="2.4" fill="{t["accent"]}">'
            f'{esc(spec["label"])}<tspan dx="6">→</tspan></text>'
            f"{odometer(t)}"
            f'<text class="sans" x="30" y="158" font-size="15" fill="{t["ink"]}">{esc(spec["unit"])}</text>'
            f'<g class="up" {delay(0.6 + index * 0.1)}>{caption}</g>'
        )

    # rolls from 0 up to the digit; without animation the inline transform shows the final digit
    css = (".roll{animation:roll 1.4s cubic-bezier(.2,.75,.15,1) both}"
           "@keyframes roll{from{transform:translateY(0)}to{transform:translateY(var(--to))}}")
    title = f'{spec["label"]}: {value} {spec["unit"]}. ' + " ".join(fill(c) for c in spec["caption"])
    card(f'tile-{spec["id"]}', THIRD, h, title, {"serif", "sans", "mono"}, css, body)


def section_title(name: str, plain: str, italic: str) -> None:
    h = 78

    def body(t):
        end = 40 + text_width(plain, "serif", 36) + text_width(italic, "serif-italic", 36) + 18
        return (f'<text class="serif" x="40" y="52" font-size="36" fill="{t["ink"]}">{esc(plain)}'
                f'<tspan class="it" fill="{t["accent"]}">{esc(italic)}</tspan></text>'
                f'<line x1="{end:.1f}" x2="{W - 42}" y1="42" y2="42" stroke="{t["line"]}" stroke-width="1.2"/>')

    card(f"title-{name}", W, h, plain + italic, {"serif", "serif-italic"}, "", body)


def repo_card(repo: dict, index: int) -> None:
    h = 200

    def body(t):
        lines = wrap(repo["description"], "sans", 13.5, THIRD - 2 * INSET - 52)[:4]
        if len(wrap(repo["description"], "sans", 13.5, THIRD - 2 * INSET - 52)) > 4:
            lines[-1] = lines[-1].rstrip(".,;") + "…"
        desc = "".join(f'<text class="sans" x="30" y="{82 + i * 20}" font-size="13.5" fill="{t["muted"]}">'
                       f"{esc(line)}</text>" for i, line in enumerate(lines))
        lang = repo["language"]
        meta = f"{lang}  ·  ★ {repo['stars']}" if lang else f"★ {repo['stars']}"
        dot = (f'<circle cx="34" cy="{h - 37}" r="5" fill="{LANG_COLORS.get(lang, t["faint"])}"/>' if lang else "")
        return (f'<g class="up" {delay(index * 0.1)}>'
                f'<text class="bold" x="30" y="50" font-size="17" fill="{t["ink"]}">{esc(repo["title"])}</text>'
                f'<text class="mono" x="{THIRD - 34:.1f}" y="50" font-size="15" fill="{t["accent"]}" '
                f'text-anchor="end">↗</text>{desc}{dot}'
                f'<text class="mono" x="{46 if lang else 30}" y="{h - 33}" font-size="12" fill="{t["muted"]}">'
                f"{esc(meta)}</text></g>")

    card(f'repo-{repo["repo"]}', THIRD, h, f'{repo["title"]}: {repo["description"]}',
         {"sans", "sans-bold", "mono"}, "", body)


def experience() -> None:
    rows = PROFILE["experience"]
    x_when, x_dot, x_text, width = 42, 228, 252, W - 252 - 42
    layout, y = [], 40
    for r in rows:
        lines = wrap(r["highlights"], "sans", 13.5, width)
        layout.append((y, r, lines))
        y += 34 + len(lines) * 20 + 22
    h = int(y + 10)

    def body(t):
        out = [f'<line x1="{x_dot}" x2="{x_dot}" y1="{layout[0][0] + 14}" y2="{layout[-1][0] + 14}" '
               f'stroke="{t["line"]}" stroke-width="2"/>']
        for i, (y0, r, lines) in enumerate(layout):
            current = i == 0
            role_w = text_width(r["role"], "sans-bold", 16)
            out.append(
                f'<g class="up" {delay(0.1 + i * 0.1)}>'
                f'<text class="mono" x="{x_when}" y="{y0 + 19}" font-size="12" '
                f'fill="{t["accent"] if current else t["muted"]}">{esc(r["when"])}</text>'
                f'<circle cx="{x_dot}" cy="{y0 + 14}" r="{6 if current else 4.5}" '
                f'fill="{t["accent"] if current else t["bg"]}" stroke="{t["accent"] if current else t["faint"]}" '
                f'stroke-width="2"/>'
                + (f'<circle class="pulse" cx="{x_dot}" cy="{y0 + 14}" r="6" fill="none" '
                   f'stroke="{t["accent"]}" stroke-width="2"/>' if current else "")
                + f'<text class="bold" x="{x_text}" y="{y0 + 20}" font-size="16" fill="{t["ink"]}">'
                f'{esc(r["role"])}</text>'
                f'<text class="sans" x="{x_text + role_w + 10:.1f}" y="{y0 + 20}" font-size="16" '
                f'fill="{t["muted"]}">· {esc(r["company"])}</text>'
                + "".join(f'<text class="sans" x="{x_text}" y="{y0 + 46 + k * 20}" font-size="13.5" '
                          f'fill="{t["muted"]}">{esc(line)}</text>' for k, line in enumerate(lines))
                + "</g>")
        return "".join(out)

    css = (".pulse{transform-box:fill-box;transform-origin:center;animation:pulse 2.4s ease-out infinite}"
           "@keyframes pulse{from{opacity:.7;transform:scale(1)}to{opacity:0;transform:scale(2.6)}}")
    title = "Experience: " + "; ".join(f'{r["role"]} at {r["company"]} ({r["when"]})' for r in rows)
    card("experience", W, h, title, {"sans", "sans-bold", "mono"}, css, body)


def main() -> None:
    hero()
    heatmap()
    activity()
    for i, spec in enumerate(PROFILE["tiles"]):
        tile(spec, i)
    section_title("building", "What I'm ", "building")
    section_title("worked", "Where I've ", "worked")
    section_title("toolbox", "My ", "toolbox")
    section_title("shipped", "Shipped ", "in production")
    for i, repo in enumerate(REPOS):
        repo_card(repo, i)
    experience()
    files = sorted(OUT.glob("*.svg"))
    print(f"rendered {len(files)} SVGs, {sum(f.stat().st_size for f in files) // 1024} KB total"
          f"{' (static)' if STATIC else ''}")


if __name__ == "__main__":
    main()
