#!/usr/bin/env python3
"""
Build templates/profile.svg, the card shown on github.com/zahichemaly.

Run this locally whenever the copy or layout below changes, then commit the
new template. CI never runs it: generate_images.py only fills in the
{{ placeholders }} with live numbers.

    python -m pip install fonttools brotli uharfbuzz
    python tools/build_template.py

Fonts (Geist, Geist Mono, Instrument Serif; SIL Open Font License) are
downloaded from github.com/google/fonts into tools/.fonts/ (gitignored),
measured with HarfBuzz for layout, then subset and embedded in the SVG so the
card renders in the site's typefaces inside a GitHub README.
"""

import base64
import html
import io
import pathlib
import urllib.request

import uharfbuzz as hb
from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "tools" / ".fonts"
OUT = ROOT / "templates" / "profile.svg"

################################################################################
# Copy (keep it short and plain, matching zahichemaly.github.io)
################################################################################

EYEBROW = "Senior software engineer"
HEADLINE = "I design and build"
WORDS = [".NET backends", "Android apps", "developer tools", "cloud pipelines"]
TAIL = "end to end."

# Paragraphs as runs of (text, emphasised)
ABOUT = [
    [("I like owning a product end to end: the API, the app that talks to it, "
      "and the pipeline that ships both. Most of my work is in ", False),
     ("C# / .NET", True), (" and ", False), ("Kotlin", True),
     (", with Azure, MongoDB and message brokers never far away.", False)],
]

TOOLBOX = [
    "C#", ".NET / ASP.NET Core", "MassTransit", "RabbitMQ", "Azure Service Bus",
    "MongoDB", "Redis", "Serilog", "Angular",
    "Kotlin", "Jetpack Compose", "Material 3", "Coroutines & Flow", "Ktor",
    "Koin", "Firebase", "Java",
    "Azure", "Azure Pipelines", "Docker", "GitHub Actions", "AppGallery Connect",
]

STATS = [  # (label, placeholder)
    ("Stars", "stars"),
    ("Forks", "forks"),
    ("Contributions", "contributions"),
    ("Lines changed", "lines_changed"),
    ("Views · 14 days", "views"),
    ("Repositories", "repos"),
]

SITE = "zahichemaly.github.io"

################################################################################
# Design tokens (assets/css/style.css on the site)
################################################################################

BG = "#060608"
TEXT = "#ededf2"
MUTED = "#a1a1ad"
DIM = "#63636f"
ORANGE, AMBER, LIME = "#ff7a1a", "#ffb547", "#c4f542"
BORDER = "rgba(255,255,255,0.08)"
BORDER_2 = "rgba(255,255,255,0.15)"

W = 800          # card width (viewBox units)
PAD = 40         # side padding
INNER = W - 2 * PAD

################################################################################
# Fonts
################################################################################

FONT_SOURCES = {
    "sans": "ofl/geist/Geist%5Bwght%5D.ttf",
    "mono": "ofl/geistmono/GeistMono%5Bwght%5D.ttf",
    "serif": "ofl/instrumentserif/InstrumentSerif-Italic.ttf",
}


def font_bytes(key: str) -> bytes:
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    path = FONT_DIR / (key + ".ttf")
    if not path.exists():
        url = "https://raw.githubusercontent.com/google/fonts/main/" + \
            FONT_SOURCES[key]
        print("Downloading", url)
        with urllib.request.urlopen(url) as r:
            path.write_bytes(r.read())
    return path.read_bytes()


class Face:
    def __init__(self, key: str):
        self.data = font_bytes(key)
        self.face = hb.Face(self.data)
        self.upem = self.face.upem

    def width(self, text: str, size: float, weight: int = 400,
              tracking: float = 0.0) -> float:
        """Advance width of `text` in px, kerning included. `tracking` in em."""
        font = hb.Font(self.face)
        try:
            font.set_variations({"wght": weight})
        except Exception:
            pass
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, {"kern": True, "liga": True})
        adv = sum(p.x_advance for p in buf.glyph_positions)
        return adv / self.upem * size + tracking * size * len(text)


SANS, MONO, SERIF = Face("sans"), Face("mono"), Face("serif")


def embed(face: Face, chars: str, family: str, weights: str) -> str:
    """Subset a font to `chars` and return an @font-face rule (base64 woff2)."""
    font = TTFont(io.BytesIO(face.data))
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga", "tnum", "calt"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6]
    opts.notdef_outline = True
    sub = subset.Subsetter(opts)
    sub.populate(text=chars)
    sub.subset(font)
    out = io.BytesIO()
    font.flavor = "woff2"
    font.save(out)
    b64 = base64.b64encode(out.getvalue()).decode()
    return (f"@font-face{{font-family:'{family}';font-weight:{weights};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}")


ASCII = "".join(chr(c) for c in range(0x20, 0x7F))

################################################################################
# Helpers
################################################################################


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def f(n: float) -> str:
    return f"{n:.1f}".rstrip("0").rstrip(".")


def wrap(runs, size, max_w, weight=400, strong_weight=500, tracking=-0.005):
    """Greedy word wrap over styled runs. Returns lines of [[text, strong]]."""
    words, cur = [], []
    for text, strong in runs:
        for c in text:
            if c == " ":
                if cur:
                    words.append(cur)
                    cur = []
            else:
                cur.append((c, strong))
    if cur:
        words.append(cur)

    def segs(chars):
        out = []
        for c, strong in chars:
            if out and out[-1][1] == strong:
                out[-1][0] += c
            else:
                out.append([c, strong])
        return out

    def width(chars):
        return sum(SANS.width(t, size, strong_weight if st else weight, tracking)
                   for t, st in segs(chars))

    space = SANS.width(" ", size, weight, tracking)
    lines, line, line_w = [], [], 0.0
    for word in words:
        ww = width(word)
        add = ww + (space if line else 0)
        if line and line_w + add > max_w:
            lines.append(line)
            line, line_w, add = [], 0.0, ww
        line.append(word)
        line_w += add
    if line:
        lines.append(line)

    out = []
    for line in lines:
        flat = []
        for i, word in enumerate(line):
            if i:
                flat.append((" ", False))
            flat.extend(word)
        out.append(segs(flat))
    return out


def kicker(x, y, num, label, delay):
    """Section label like the site's `.kicker`: orange number, mono, rule."""
    lw = MONO.width(label.upper(), 13, 400, 0.14)
    nw = MONO.width(num, 13, 400, 0.14)
    lx = x + nw + 10
    return (f'<g class="in" style="animation-delay:{delay}s">'
            f'<text x="{x}" y="{y}" class="mono kick" fill="{ORANGE}">{num}</text>'
            f'<text x="{f(lx)}" y="{y}" class="mono kick" fill="{MUTED}">'
            f'{esc(label.upper())}</text>'
            f'<rect x="{f(lx + lw + 8)}" y="{y - 4.5}" width="32" height="1" '
            f'fill="{BORDER_2}"/></g>')


################################################################################
# Build
################################################################################


def build() -> str:
    parts = []

    # ---------------------------------------------------------------- hero
    parts.append(
        f'<g class="in" style="animation-delay:.05s">'
        f'<rect x="{PAD}" y="55.5" width="30" height="1.5" fill="url(#grad)"/>'
        f'<text x="{PAD + 42}" y="61" class="mono eyebrow">'
        f'{esc(EYEBROW.upper())}</text></g>')

    head_size, track = 44, -0.035
    parts.append(
        f'<text x="{PAD - 2}" y="112" class="head in" '
        f'style="animation-delay:.12s">{esc(HEADLINE)}</text>')

    words = []
    for i, word in enumerate(WORDS):
        ww = SANS.width(word, head_size, 600, track)
        words.append(
            f'<g class="w w{i}">'
            f'<text x="{PAD - 2}" y="162" class="head" fill="url(#grad)">'
            f'{esc(word)}</text>'
            f'<rect x="{PAD}" y="170" width="{f(ww - 3)}" height="2" rx="1" '
            f'fill="url(#grad)" opacity=".7"/></g>')
    parts.append(f'<g class="in" style="animation-delay:.2s">{"".join(words)}</g>')

    parts.append(
        f'<text x="{PAD}" y="214" class="serif in" '
        f'style="animation-delay:.28s">{esc(TAIL)}</text>')

    # robot eyes, scaled up from the favicon
    s = 1.9
    bx, by = W - PAD - 64 * s, 46
    parts.append(
        f'<g class="in" style="animation-delay:.35s">'
        f'<g transform="translate({f(bx)} {by}) scale({s})">'
        f'<rect width="64" height="64" rx="16" fill="#0b0b0f" '
        f'stroke="{BORDER_2}" stroke-width=".5"/>'
        f'<g class="eyes" filter="url(#glow)">'
        f'<circle cx="22" cy="27" r="7.5" fill="none" stroke="{LIME}" stroke-width="4.5"/>'
        f'<circle cx="42" cy="27" r="7.5" fill="none" stroke="{LIME}" stroke-width="4.5"/>'
        f'</g>'
        f'<path d="M12 46h40" stroke="{ORANGE}" stroke-width="6" stroke-linecap="round"/>'
        f'</g></g>')

    # ---------------------------------------------------------------- about
    body, lh = 19, 29
    y = 264
    for p_i, runs in enumerate(ABOUT):
        for line in wrap(runs, body, INNER):
            spans = "".join(
                (f'<tspan class="strong">{esc(t)}</tspan>' if strong else esc(t))
                for t, strong in line)
            parts.append(
                f'<text x="{PAD}" y="{y}" class="body in" '
                f'style="animation-delay:{.4 + p_i * .08:.2f}s">{spans}</text>')
            y += lh
        y += 8
    y -= lh + 8  # back to the last baseline

    # ---------------------------------------------------------------- toolbox
    y += 50
    parts.append(kicker(PAD, y, "01", "Toolbox", .5))
    y += 18

    chip_size, chip_h, chip_pad, gap = 15, 30, 11, 6
    widths = [SANS.width(c, chip_size, 400, -0.005) + 2 * chip_pad
              for c in TOOLBOX]

    def row_count(max_w):
        rows, x = 1, 0.0
        for cw in widths:
            if x and x + cw > max_w + 0.5:
                rows, x = rows + 1, 0.0
            x += cw + gap
        return rows

    # Narrowest width that keeps the same number of rows, so the rows come
    # out even instead of leaving one pill alone on the last line
    target = row_count(INNER)
    lo, hi = max(widths), float(INNER)
    while hi - lo > 1:
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if row_count(mid) <= target else (mid, hi)
    max_w = hi

    x, row = PAD, []
    for chip, cw in zip(TOOLBOX, widths):
        if x > PAD and x + cw > PAD + max_w + 0.5:
            x = PAD
            y += chip_h + gap
        row.append(
            f'<rect x="{f(x)}" y="{f(y)}" width="{f(cw)}" height="{chip_h}" '
            f'rx="8" class="chip"/>'
            f'<text x="{f(x + cw / 2)}" y="{f(y + chip_h / 2 + 5.2)}" '
            f'class="chiptext" text-anchor="middle">{esc(chip)}</text>')
        x += cw + gap
    parts.append(f'<g class="in" style="animation-delay:.55s">{"".join(row)}</g>')
    y += chip_h

    # ---------------------------------------------------------------- stats
    y += 44
    parts.append(kicker(PAD, y, "02", "GitHub stats", .65))
    y += 18

    pw = (INNER - 14) / 2
    ph = 224
    pin = 18  # panel padding
    left_x, right_x = PAD, PAD + pw + 14
    for px in (left_x, right_x):
        parts.append(f'<rect x="{f(px)}" y="{f(y)}" width="{f(pw)}" height="{ph}" '
                     f'rx="14" class="panel"/>')

    # left panel: numbers
    rows = []
    ry = y + pin
    row_h = (ph - 2 * pin) / len(STATS)
    for i, (label, key) in enumerate(STATS):
        cy = ry + row_h * i + row_h / 2
        rows.append(
            f'<text x="{f(left_x + pin + 2)}" y="{f(cy + 4.6)}" class="mono statlabel">'
            f'{esc(label.upper())}</text>'
            f'<text x="{f(left_x + pw - pin - 2)}" y="{f(cy + 7.7)}" class="num" '
            f'text-anchor="end" fill="url(#grad)">{{{{ {key} }}}}</text>')
        if i < len(STATS) - 1:
            rows.append(f'<rect x="{f(left_x + pin)}" y="{f(ry + row_h * (i + 1))}" '
                        f'width="{f(pw - 2 * pin)}" height="1" fill="{BORDER}"/>')
    parts.append(f'<g class="in" style="animation-delay:.7s">{"".join(rows)}</g>')

    # right panel: languages (filled in by generate_images.py)
    lx = right_x + pin + 2
    lw = pw - 2 * pin - 4
    legend_top = 52
    parts.append(
        f'<g class="in" style="animation-delay:.75s">'
        f'<text x="{f(lx)}" y="{f(y + pin + 10)}" class="mono statlabel">LANGUAGES</text>'
        f'<text x="{f(lx + lw)}" y="{f(y + pin + 10)}" class="mono note" '
        f'text-anchor="end">BY FILE SIZE</text>'
        f'<g transform="translate({f(lx)} {f(y + pin + 24)})" data-w="{f(lw)}" '
        f'data-h="10">{{{{ lang_bar }}}}</g>'
        f'<g transform="translate({f(lx)} {f(y + legend_top)})" data-w="{f(lw)}" '
        f'data-rowh="{f((ph - legend_top - pin + 4) / 7)}">{{{{ lang_legend }}}}</g>'
        f'</g>')
    y += ph

    # ---------------------------------------------------------------- footer
    y += 32
    parts.append(
        f'<g class="in" style="animation-delay:.8s">'
        f'<text x="{PAD}" y="{f(y)}" class="mono foot">UPDATED {{{{ updated }}}}</text>'
        f'<text x="{W - PAD}" y="{f(y)}" class="mono foot link" text-anchor="end">'
        f'{esc(SITE)} ↗</text></g>')
    height = int(round(y + 26))

    return wrap_svg("".join(parts), height)


def wrap_svg(content: str, h: int) -> str:
    sans_chars = ASCII + "·—–’…"
    mono_chars = ASCII + "·↗→"
    fonts = (embed(SANS, sans_chars, "Geist", "100 900") +
             embed(MONO, mono_chars, "Geist Mono", "100 900") +
             embed(SERIF, TAIL, "Instrument Serif", "400"))
    sans = "'Geist',ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"
    mono = "'Geist Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
    serif = "'Instrument Serif',Georgia,serif"
    n = len(WORDS)
    step = 3  # seconds each word is shown
    cycle = n * step
    pct_in = 0.45 / cycle * 100
    pct_hold = step / cycle * 100
    word_rules = "".join(
        f".w{i}{{animation-delay:{i * step - step / 2:.1f}s}}" for i in range(n))
    css = f"""
{fonts}
text{{font-family:{sans};fill:{TEXT};white-space:pre}}
.mono{{font-family:{mono}}}
.eyebrow{{font-size:13px;letter-spacing:.16em;fill:{MUTED}}}
.kick{{font-size:13px;letter-spacing:.14em}}
.head{{font-size:44px;font-weight:600;letter-spacing:-.035em}}
.serif{{font-family:{serif};font-style:italic;font-size:50px;letter-spacing:-.01em;fill:{TEXT}}}
.body{{font-size:19px;letter-spacing:-.005em;fill:{MUTED}}}
.strong{{fill:{TEXT};font-weight:500}}
.chip{{fill:rgba(255,255,255,.035);stroke:{BORDER};stroke-width:1}}
.chiptext{{font-size:15px;letter-spacing:-.005em}}
.panel{{fill:rgba(255,255,255,.022);stroke:{BORDER};stroke-width:1}}
.statlabel{{font-size:13px;letter-spacing:.08em;fill:{MUTED}}}
.note{{font-size:11.5px;letter-spacing:.08em;fill:{DIM}}}
.num{{font-size:22px;font-weight:600;letter-spacing:-.03em;font-variant-numeric:tabular-nums}}
.lang{{font-size:15px}}
.pct{{font-size:13px;fill:{MUTED};font-variant-numeric:tabular-nums}}
.foot{{font-size:12px;letter-spacing:.08em;fill:{DIM}}}
.link{{fill:{MUTED}}}
.w{{opacity:0}}
.w0{{opacity:1}}
.seg{{transform-box:fill-box;transform-origin:left center}}
@media (prefers-reduced-motion:no-preference){{
.in{{animation:in .9s cubic-bezier(.22,1,.36,1) both}}
.w{{animation:swap {cycle}s cubic-bezier(.22,1,.36,1) infinite both}}
{word_rules}
.eyes{{transform-box:fill-box;transform-origin:center;animation:blink 6s infinite}}
.orb{{animation:orb 22s ease-in-out infinite alternate}}
.seg{{animation:grow 1.4s cubic-bezier(.22,1,.36,1) both}}
}}
@keyframes in{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
@keyframes swap{{
0%{{opacity:0;transform:translateY(24px)}}
{pct_in:.2f}%{{opacity:1;transform:none}}
{pct_hold:.2f}%{{opacity:1;transform:none}}
{pct_hold + pct_in:.2f}%{{opacity:0;transform:translateY(-24px)}}
100%{{opacity:0;transform:translateY(-24px)}}}}
@keyframes blink{{0%,93%,100%{{transform:scaleY(1)}}96%{{transform:scaleY(.12)}}}}
@keyframes orb{{from{{transform:translate(0,0)}}to{{transform:translate(-60px,40px)}}}}
@keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
"""
    defs = f"""
<linearGradient id="grad" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="{ORANGE}"/><stop offset=".45" stop-color="{AMBER}"/><stop offset="1" stop-color="{LIME}"/>
</linearGradient>
<radialGradient id="orbO"><stop offset="0" stop-color="{ORANGE}" stop-opacity=".22"/><stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></radialGradient>
<radialGradient id="orbL"><stop offset="0" stop-color="{LIME}" stop-opacity=".10"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></radialGradient>
<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="11" cy="11" r="1.1" fill="#fff"/></pattern>
<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<mask id="dotmask"><rect width="{W}" height="270" fill="url(#fade)"/></mask>
<clipPath id="card"><rect width="{W}" height="{h}" rx="22"/></clipPath>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
"""
    title = (f"{EYEBROW}. {HEADLINE} {', '.join(WORDS)}, {TAIL} "
             "Toolbox and GitHub stats.")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" aria-label="{esc(title)}">\n'
        f'<title>{esc(title)}</title>\n'
        f'<!-- Built by tools/build_template.py. Edit that script, not this file. -->\n'
        f'<style>{css}</style>\n<defs>{defs}</defs>\n'
        f'<g clip-path="url(#card)">'
        f'<rect width="{W}" height="{h}" fill="{BG}"/>'
        f'<g class="orb"><circle cx="{W - 120}" cy="-10" r="380" fill="url(#orbO)"/>'
        f'<circle cx="{W - 20}" cy="170" r="300" fill="url(#orbL)"/></g>'
        f'<rect width="{W}" height="270" fill="url(#dots)" opacity=".07" '
        f'mask="url(#dotmask)"/>'
        f'{content}'
        f'</g>\n'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="21.5" '
        f'fill="none" stroke="{BORDER}"/>\n'
        f'</svg>\n')


if __name__ == "__main__":
    svg = build()
    OUT.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(svg.encode()) / 1024:.0f} KB)")
