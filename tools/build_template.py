#!/usr/bin/env python3
"""
Build templates/profile.svg, the card shown on github.com/zahichemaly.

Run this locally whenever the copy or layout below changes, then commit the
new template. CI never runs it: generate_images.py only fills in the
{{ placeholders }} with live numbers.

    python -m pip install fonttools brotli uharfbuzz
    python tools/build_template.py

Fonts (Geist and Geist Mono; SIL Open Font License) are downloaded from
github.com/google/fonts into tools/.fonts/ (gitignored), measured with
HarfBuzz for layout, then subset and embedded in the SVG so the card renders
in the site's typefaces inside a GitHub README.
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

NAME = ("Zahi", "Chemaly")  # the second word gets the gradient, like the site
EYEBROW = "Senior Software Engineer"
LEDE = "I build .NET backends, Android apps and developer tools."
ABOUT = ("I like owning a product end to end, from the API to the app and the "
         "pipeline that ships it. Most of my work lives in C# / .NET and Kotlin, "
         "with Azure, MongoDB and message brokers never far away.")

# The Backend, Mobile and Cloud chips from the site's Toolbox, in order
TOOLBOX = [
    "C#", ".NET / ASP.NET Core", "MassTransit", "RabbitMQ", "Azure Service Bus",
    "MongoDB", "Redis", "Serilog", "Angular",
    "Kotlin", "Jetpack Compose", "Material 3", "Coroutines & Flow", "Ktor",
    "Koin", "Firebase", "Java",
    "Azure", "Azure Pipelines", "Docker", "docker-compose", "GitHub Actions",
    "AppGallery Connect",
]

STATS = [  # (label, placeholder)
    ("Stars", "stars"),
    ("Forks", "forks"),
    ("Contributions", "contributions"),
    ("Lines changed", "lines_changed"),
    ("Views, last 14 days", "views"),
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


SANS, MONO = Face("sans"), Face("mono")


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


def wrap(text: str, size: float, max_w: float, weight: int = 400,
         tracking: float = -0.005) -> list:
    """Greedy word wrap. Returns the lines as strings."""
    space = SANS.width(" ", size, weight, tracking)
    lines, line, line_w = [], [], 0.0
    for word in text.split():
        ww = SANS.width(word, size, weight, tracking)
        add = ww + (space if line else 0)
        if line and line_w + add > max_w:
            lines.append(" ".join(line))
            line, line_w, add = [], 0.0, ww
        line.append(word)
        line_w += add
    if line:
        lines.append(" ".join(line))
    return lines


def heading(x, y, label, delay):
    """Section heading, like the site's card titles: plain, white, semibold."""
    return (f'<text x="{x}" y="{y}" class="h in" '
            f'style="animation-delay:{delay}s">{esc(label)}</text>')


################################################################################
# Build
################################################################################


def build() -> str:
    parts = []

    # terminal prompt, scaled up from the favicon. The cursor is a rect, not
    # a straight path: a filter on a zero-height path renders nothing.
    s = 1.9
    mark = 64 * s
    bx, by = W - PAD - mark, 46
    copy_w = INNER - mark - 28  # hero text stays clear of the mark

    # ---------------------------------------------------------------- hero
    parts.append(
        f'<g class="in" style="animation-delay:.05s">'
        f'<rect x="{PAD}" y="55.5" width="30" height="1" fill="{ORANGE}"/>'
        f'<text x="{PAD + 42}" y="61" class="mono eyebrow">'
        f'{esc(EYEBROW)}</text></g>')

    name_size, name_track = 60, -0.05
    nx = PAD - 3
    second_x = nx + SANS.width(NAME[0] + " ", name_size, 600, name_track)
    parts.append(
        f'<g class="in" style="animation-delay:.12s">'
        f'<text x="{nx}" y="128" class="name">{esc(NAME[0])}</text>'
        f'<text x="{f(second_x)}" y="128" class="name grad">'
        f'{esc(NAME[1])}</text></g>')

    lede_size, lede_lh = 21, 30
    y = 170
    for line in wrap(LEDE, lede_size, copy_w, tracking=-0.01):
        parts.append(
            f'<text x="{PAD}" y="{y}" class="lede in" '
            f'style="animation-delay:.2s">{esc(line)}</text>')
        y += lede_lh
    y -= lede_lh  # back to the last baseline

    # soft glow behind the mark, like .hero-mark::before on the site
    cx, cy = bx + mark / 2, by + mark / 2
    parts.append(
        f'<g class="in" style="animation-delay:.3s">'
        f'<circle cx="{f(cx - 12)}" cy="{f(cy - 12)}" r="{f(mark * 0.95)}" fill="url(#glowO)"/>'
        f'<circle cx="{f(cx + 18)}" cy="{f(cy + 14)}" r="{f(mark * 0.85)}" fill="url(#glowL)"/>'
        f'<g transform="translate({f(bx)} {by}) scale({s})">'
        f'<rect width="64" height="64" rx="16" fill="#0b0b0f" '
        f'stroke="{BORDER_2}" stroke-width=".5"/>'
        f'<path d="M15 20l13 12-13 12" fill="none" stroke="{ORANGE}" '
        f'stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<rect class="caret" x="31" y="41" width="21" height="6" rx="3" '
        f'fill="{LIME}" filter="url(#glow)"/>'
        f'</g></g>')

    # ---------------------------------------------------------------- about
    body, lh = 19, 29
    y += 50
    for line in wrap(ABOUT, body, INNER):
        parts.append(
            f'<text x="{PAD}" y="{y}" class="body in" '
            f'style="animation-delay:.4s">{esc(line)}</text>')
        y += lh
    y -= lh  # back to the last baseline

    # ---------------------------------------------------------------- toolbox
    y += 54
    parts.append(heading(PAD, y, "Toolbox", .5))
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
    y += 50
    parts.append(heading(PAD, y, "GitHub stats", .65))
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
            f'<text x="{f(left_x + pin + 2)}" y="{f(cy + 5.2)}" class="statlabel">'
            f'{esc(label)}</text>'
            f'<text x="{f(left_x + pw - pin - 2)}" y="{f(cy + 7.7)}" class="num" '
            f'text-anchor="end">{{{{ {key} }}}}</text>')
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
        f'<text x="{f(lx)}" y="{f(y + pin + 10)}" class="statlabel">Languages</text>'
        f'<text x="{f(lx + lw)}" y="{f(y + pin + 10)}" class="note" '
        f'text-anchor="end">By file size</text>'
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
        f'<text x="{PAD}" y="{f(y)}" class="foot">Updated {{{{ updated }}}}</text>'
        f'<text x="{W - PAD}" y="{f(y)}" class="mono link" text-anchor="end">'
        f'{esc(SITE)} ↗</text></g>')
    height = int(round(y + 26))

    return wrap_svg("".join(parts), height)


def wrap_svg(content: str, h: int) -> str:
    sans_chars = ASCII + "·—–’…"
    mono_chars = ASCII + "·↗→"
    fonts = (embed(SANS, sans_chars, "Geist", "100 900") +
             embed(MONO, mono_chars, "Geist Mono", "100 900"))
    sans = "'Geist',ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"
    mono = "'Geist Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
    css = f"""
{fonts}
text{{font-family:{sans};fill:{TEXT};white-space:pre}}
.mono{{font-family:{mono}}}
.eyebrow{{font-size:14px;fill:{MUTED}}}
.name{{font-size:60px;font-weight:600;letter-spacing:-.05em}}
.grad{{fill:url(#grad)}}
.lede{{font-size:21px;letter-spacing:-.01em;fill:{MUTED}}}
.h{{font-size:20px;font-weight:600;letter-spacing:-.025em}}
.body{{font-size:19px;letter-spacing:-.005em;fill:{MUTED}}}
.chip{{fill:rgba(255,255,255,.035);stroke:{BORDER};stroke-width:1}}
.chiptext{{font-size:15px;letter-spacing:-.005em}}
.panel{{fill:rgba(255,255,255,.022);stroke:{BORDER};stroke-width:1}}
.statlabel{{font-size:15px;fill:{MUTED}}}
.note{{font-size:13px;fill:{DIM}}}
.num{{font-size:22px;font-weight:600;letter-spacing:-.03em;font-variant-numeric:tabular-nums}}
.lang{{font-size:15px}}
.pct{{font-size:13px;fill:{MUTED};font-variant-numeric:tabular-nums}}
.foot{{font-size:13px;fill:{DIM}}}
.link{{font-size:12px;fill:{MUTED}}}
.seg{{transform-box:fill-box;transform-origin:left center}}
@media (prefers-reduced-motion:no-preference){{
.in{{animation:in .9s cubic-bezier(.22,1,.36,1) both}}
.caret{{animation:caret 1.2s step-end infinite}}
.seg{{animation:grow 1.4s cubic-bezier(.22,1,.36,1) both}}
}}
@keyframes in{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
@keyframes caret{{50%{{opacity:0}}}}
@keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
"""
    defs = f"""
<linearGradient id="grad" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="{ORANGE}"/><stop offset=".45" stop-color="{AMBER}"/><stop offset="1" stop-color="{LIME}"/>
</linearGradient>
<radialGradient id="glowO"><stop offset="0" stop-color="{ORANGE}" stop-opacity=".28"/><stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></radialGradient>
<radialGradient id="glowL"><stop offset="0" stop-color="{LIME}" stop-opacity=".14"/><stop offset="1" stop-color="{LIME}" stop-opacity="0"/></radialGradient>
<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="11" cy="11" r="1.1" fill="#fff"/></pattern>
<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<mask id="dotmask"><rect width="{W}" height="270" fill="url(#fade)"/></mask>
<clipPath id="card"><rect width="{W}" height="{h}" rx="22"/></clipPath>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
"""
    title = (f"{' '.join(NAME)}, {EYEBROW}. {LEDE} {ABOUT} "
             "Toolbox and GitHub stats.")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" '
        f'viewBox="0 0 {W} {h}" role="img" aria-label="{esc(title)}">\n'
        f'<title>{esc(title)}</title>\n'
        f'<!-- Built by tools/build_template.py. Edit that script, not this file. -->\n'
        f'<style>{css}</style>\n<defs>{defs}</defs>\n'
        f'<g clip-path="url(#card)">'
        f'<rect width="{W}" height="{h}" fill="{BG}"/>'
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
