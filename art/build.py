"""Draws every picture in assets/. Text becomes outlines, so GitHub needs no font.

Run: uv run --no-project --with fonttools --with brotli --with uharfbuzz python art/build.py
"""
import io
import math
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"

INK, PAPER, KRAFT = "#0b0a08", "#fbf1d8", "#d3b67a"
RED, DEEP, GREEN, PINE = "#e0522f", "#a93519", "#3f9f83", "#1f6b58"
YELLOW, WHITE = "#f4e04d", "#ffffff"


# ---------- type ----------
class Face:
    def __init__(self, file, **axes):
        font = TTFont(HERE / "fonts" / file)
        font.flavor = None
        raw = io.BytesIO()
        font.save(raw)
        self.face = hb.Face(raw.getvalue())
        self.font = hb.Font(self.face)
        if axes:
            self.font.set_variations(axes)
        self.cmap = font.getBestCmap()

    def shape(self, s):
        buf = hb.Buffer()
        buf.add_str(s)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, {"kern": True})
        return list(zip(buf.glyph_infos, buf.glyph_positions))


HEAD = [Face("big-shoulders-latin.woff2", wght=900, opsz=72)]
BODY = [Face("schibsted-grotesk-latin.woff2", wght=600), Face("schibsted-grotesk-latin-ext.woff2", wght=600)]
BOLD = [Face("schibsted-grotesk-latin.woff2", wght=800), Face("schibsted-grotesk-latin-ext.woff2", wght=800)]
IPA = [Face("gentium-book-plus-700-subset.woff2")]


def runs(s, faces):
    out = []
    for ch in s:
        face = next((f for f in faces if ord(ch) in f.cmap), None)
        if face is None:
            raise SystemExit(f"No glyph for {ch!r} in {s!r}")
        if out and out[-1][0] is face:
            out[-1][1] += ch
        else:
            out.append([face, ch])
    return out


def width(s, size, faces, track=0):
    return sum((p.x_advance * size / f.face.upem) + track for f, t in runs(s, faces) for _, p in f.shape(t))


def text(s, x, y, size, faces=BODY, fill=INK, anchor="start", track=0, extra=""):
    if anchor != "start":
        x -= width(s, size, faces, track) * (0.5 if anchor == "middle" else 1)
    pen = SVGPathPen(None, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for face, part in runs(s, faces):
        k = size / face.face.upem
        for info, pos in face.shape(part):
            face.font.draw_glyph_with_pen(info.codepoint, TransformPen(pen, (k, 0, 0, -k, x + pos.x_offset * k, y)))
            x += pos.x_advance * k + track
    return f'<path fill="{fill}" {extra} d="{pen.getCommands()}"/>'


def wrap(s, size, faces, limit):
    lines, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and width(trial, size, faces) > limit:
            lines.append(line)
            line = word
        else:
            line = trial
    return [*lines, line]


# ---------- drawing ----------
def st(w=5):
    return f'stroke="{INK}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'


def path(d, fill="none", w=5, extra=""):
    return f'<path d="{d}" fill="{fill}" {st(w) if w else ""} {extra}/>'


def rect(x, y, w, h, fill, sw=5, r=0, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {st(sw) if sw else ""} {extra}/>'


def circ(x, y, r, fill, w=5, extra=""):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" {st(w) if w else ""} {extra}/>'


def g(body, t="", extra=""):
    return f'<g {f"transform={chr(34)}{t}{chr(34)}" if t else ""} {extra}>{"".join(body)}</g>'


def tube(d, fill, w=9, edge=4):
    """A rope: an ink stroke with a coloured one on top."""
    a = 'fill="none" stroke-linecap="round" stroke-linejoin="round"'
    return f'<path d="{d}" {a} stroke="{INK}" stroke-width="{w + edge * 2}"/><path d="{d}" {a} stroke="{fill}" stroke-width="{w}"/>'


def dots(x0, y0, x1, y1, size, color, step=7, extra=""):
    """Halftone: dot size follows size(u, v), u and v running 0..1 across the box."""
    levels = {}
    row, y = 0, y0
    while y <= y1:
        x = x0 + (step / 2 if row % 2 else 0)
        while x <= x1:
            s = max(0, min(1, size((x - x0) / (x1 - x0), (y - y0) / (y1 - y0))))
            q = round(s * 8)
            if q:
                levels.setdefault(q, []).append(f"M{x:g} {y:g}h.01")
            x += step
        y += step / 2
        row += 1
    return "".join(
        f'<path d="{"".join(d)}" stroke="{color}" stroke-width="{q / 8 * step * 0.92:.2f}" stroke-linecap="round" fill="none" {extra}/>'
        for q, d in sorted(levels.items())
    )


clips = 0


def clip(shape, body):
    global clips
    clips += 1
    return f'<clipPath id="c{clips}">{shape}</clipPath><g clip-path="url(#c{clips})">{"".join(body)}</g>'


def star(x, y, r, fill, w=3):
    pts = [
        f"{x + math.sin(i * math.pi / 5) * (r if i % 2 == 0 else r * 0.45):.1f} {y - math.cos(i * math.pi / 5) * (r if i % 2 == 0 else r * 0.45):.1f}"
        for i in range(10)
    ]
    return path("M" + "L".join(pts) + "Z", fill, w)


MOTION = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def save(name, w, h, body, label, css=""):
    global clips
    style = f"<style>{css}{MOTION}</style>" if css else ""
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}"><title>{label}</title>{style}{"".join(body)}</svg>\n'
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
    clips = 0
    print(f"{name}.svg {len(svg) // 1024} KB")


def panel(name, w, title, line, bg, scene, css="", art=190):
    """One comic panel: the drawing on top, its caption underneath."""
    lines = wrap(line, 16, BODY, w - 36)
    h = 292
    save(
        name,
        w,
        h,
        [
            f'<clipPath id="f"><rect x="3" y="3" width="{w - 6}" height="{h - 6}" rx="5"/></clipPath>',
            f'<g clip-path="url(#f)">{rect(0, 0, w, h, PAPER, 0)}{clip(rect(0, 0, w, art, INK, 0), [rect(0, 0, w, art, bg, 0), *scene])}</g>',
            path(f"M0 {art}H{w}", w=5),
            text(title, 18, art + 41, 36, HEAD),
            *[text(t, 18, art + 64 + i * 20, 16) for i, t in enumerate(lines)],
            rect(3, 3, w - 6, h - 6, "none", 6, 5),
        ],
        f"{title}: {line}",
        css,
    )


# ---------- panels ----------
def limblight():
    def poster(fill, art, w=66, h=96):
        return [rect(5, 6, w, h, INK, 0, 2), rect(0, 0, w, h, fill, 4, 2), clip(rect(2, 2, w - 4, h - 4, fill, 0), art), rect(0, 0, w, h, "none", 4, 2)]

    moon = [circ(41, 38, 22, YELLOW, 4), path("M0 84Q22 58 44 78T84 70V124H0Z", PINE, 4), path("M20 116V92l8-9 8 9v24z", INK, 0), rect(25, 96, 6, 8, YELLOW, 0)]
    eye = [path("M6 48Q33 20 60 48Q33 76 6 48Z", PAPER, 4), circ(33, 48, 12, GREEN, 4), circ(33, 48, 4, INK, 0), path("M12 82H54", w=4)]
    fin = [path("M0 62Q16 52 33 62T66 62V100H0Z", GREEN, 4), path("M20 60Q28 24 50 18Q42 38 48 60Z", INK, 0), path("M10 80Q20 74 30 80", w=3)]
    votes = lambda x, y, n: [circ(x + i * 13, y, 4.5, YELLOW, 3) for i in range(n)]
    panel(
        "limblight", 270, "LIMBLIGHT", "Friends vote on tonight’s film in Discord.", RED,
        [
            dots(0, 0, 270, 190, lambda u, v: 0.62 - math.hypot(u - 0.5, (v - 0.45) * 0.8) * 1.0, YELLOW),
            g(poster(KRAFT, eye), "translate(20 48) rotate(-9 33 48)"),
            g(poster(PAPER, fin), "translate(184 46) rotate(9 33 48)"),
            g([g(poster(RED, moon, 84, 122), "translate(93 18)"), circ(180, 134, 19, GREEN, 5), path("M171 134l7 7 12-14", w=0, extra=f'stroke="{PAPER}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"')]),
            *votes(44, 168, 2), *votes(109, 168, 5), *votes(217, 168, 1),
        ],
    )


def limbrum():
    head = lambda x, y, fill, hair: g([path("M-34 60Q-34 24 0 24T34 60Z", fill, 5), circ(0, 8, 21, fill, 5), hair], f"translate({x} {y})")
    panel(
        "limb-rum", 270, "LIMB-RUM", "Everyone watches the same frame, wherever they are.", INK,
        [
            dots(0, 0, 270, 190, lambda u, v: 0.95 - math.hypot((u - 0.5) * 1.35, (v - 0.36) * 1.25) * 1.35, GREEN),
            rect(35, 18, 200, 112, PAPER, 5, 3),
            clip(rect(38, 21, 194, 106, INK, 0), [
                rect(38, 21, 194, 106, YELLOW, 0),
                dots(38, 21, 232, 100, lambda u, v: 0.75 - v, RED, 6),
                circ(135, 84, 30, RED, 4), rect(30, 86, 210, 50, GREEN, 4),
                path("M120 97H150M112 106H158M126 115H144", w=0, extra=f'stroke="{PAPER}" stroke-width="4" stroke-linecap="round"'),
                path("M170 86l12-26v26zM166 88h34l-7 10h-21z", PAPER, 3),
            ]),
            head(46, 134, RED, path("M-21 4Q-18 -18 0 -16T21 4Q8 -4 -21 4Z", INK, 3)),
            head(134, 138, KRAFT, circ(0, -18, 9, INK, 3)),
            head(222, 132, GREEN, path("M-22 14V4Q-20 -16 0 -16T22 4V14", w=6, extra="")),
        ],
    )


def climb():
    def film(x, n, frames):
        out = [rect(x, 66, n * 62, 78, INK, 5, 2)]
        for i in range(n):
            out.append(rect(x + i * 62 + 5, 81, 52, 48, frames[i], 0, 3))
            out += [rect(x + i * 62 + 6 + k * 16, yy, 8, 6, PAPER, 0, 1.5) for k in range(4) for yy in (70, 134)]
        return out

    runner = lambda x, a: g([circ(0, -12, 5, INK, 0), path(a, w=0, extra=f'stroke="{INK}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"')], f"translate({x} 105)")
    blade = "M0 -5L92 -3Q104 0 92 5L0 7Z"
    panel(
        "c-limb", 270, "C-LIMB", "Snip the best scene from a film and post the clip.", YELLOW,
        [
            dots(0, 0, 270, 190, lambda u, v: (u * 0.5 + v * 0.75) - 0.35, RED),
            g([*film(-44, 3, [RED, GREEN, KRAFT]), runner(-13, "M0 -6V6L-7 17M0 6L8 14M-8 -1L8 2"), runner(49, "M0 -6V6L-9 13M0 6L6 17M-9 3L8 -3"), runner(111, "M0 -6V6L-4 18M0 6L7 17M-7 3L8 0")], "translate(-6 -30) rotate(-7 100 105)"),
            g([*film(160, 3, [RED, GREEN, KRAFT]), runner(191, "M0 -6V6L-7 17M0 6L8 14M-9 -8L9 -8")], "translate(2 -30) rotate(8 160 105) translate(8 14)"),
            g([
                g([path(blade, PAPER, 4), path("M6 3L90 2", w=2)], "rotate(-15)"),
                g([path(blade, WHITE, 4), path("M6 3L90 2", w=2)], "rotate(15)"),
                tube("M-4 1C-20 -4 -26 -10 -38 -26A17 17 0 1 0 -60 -8C-48 4 -20 4 -4 1", RED, 9, 4),
                tube("M-4 -1C-20 4 -26 10 -38 26A17 17 0 1 1 -60 8C-48 -4 -20 -4 -4 -1", RED, 9, 4),
                circ(4, 0, 5, YELLOW, 4),
            ], "translate(150 128) rotate(-86) scale(.8)"),
        ],
    )


def tone():
    ys = [26 + i * 15 for i in range(5)]
    cell = lambda i: 30 + i * 54
    curve = [f"M{cell(0)} 28H{cell(0) + 38}", f"M{cell(1)} 58L{cell(1) + 38} 28", f"M{cell(2)} 72Q{cell(2) + 15} 98 {cell(2) + 22} 80L{cell(2) + 38} 44", f"M{cell(3)} 28L{cell(3) + 38} 84"]
    panel(
        "tone-coach", 270, "TONE COACH", "Say a Mandarin word and see which tone came out.", GREEN,
        [
            dots(0, 0, 270, 190, lambda u, v: v * 1.05 - 0.28, PINE),
            path("M22 10H248Q258 10 258 20V104Q258 114 248 114H176L150 138L148 114H22Q12 114 12 104V20Q12 10 22 10Z", PAPER, 5),
            *[path(f"M22 {y}H248", w=0, extra=f'stroke="{KRAFT}" stroke-width="2"') for y in ys],
            *[f'<g class="t" style="animation-delay:{i * 0.45}s">{tube(c, RED, 7, 3)}</g>' for i, c in enumerate(curve)],
            g([
                path("M-74 6Q-46 -26 -20 -30Q-8 -32 0 -24Q8 -32 20 -30Q46 -26 74 6Q46 50 0 50T-74 6Z", RED, 6),
                path("M-54 5Q-24 -10 0 -5Q24 -10 54 5Q26 25 0 25T-54 5Z", INK, 4),
                clip(path("M-54 5Q-24 -10 0 -5Q24 -10 54 5Q26 25 0 25T-54 5Z", INK, 0), [rect(-40, -14, 80, 19, WHITE, 3, 5), path("M-20 -10V5M0 -10V5M20 -10V5", w=2.5), path("M-26 28Q0 8 26 28Z", "#f08a70", 3)]),
                path("M-34 -14Q-24 -20 -16 -20", w=0, extra=f'stroke="{PAPER}" stroke-width="5" stroke-linecap="round"'),
                path("M-24 38Q0 43 22 38", w=0, extra=f'stroke="{PAPER}" stroke-width="4" stroke-linecap="round"'),
            ], "translate(132 152) scale(.62)"),
        ],
        ".t{animation:t 5s ease-in-out infinite}@keyframes t{0%,60%,100%{transform:none}8%{transform:translateY(-5px)}16%{transform:none}}",
    )


def paragraffe():
    wavy = lambda x, y, n: "M" + f"{x} {y}" + "".join(f"q4 {-6 if i % 2 else 6} 8 0" for i in range(n))
    red = f'stroke="{RED}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"'
    panel(
        "paragraffe", 270, "PARAGRAFFE", "Read English aloud, get it back marked in red pencil.", KRAFT,
        [
            dots(0, 0, 270, 190, lambda u, v: 0.9 - (u + v) * 0.62, DEEP),
            g([
                rect(7, 8, 200, 190, INK, 0, 2), rect(0, 0, 200, 190, WHITE, 5, 2),
                text("Three brothers", 18, 46, 23, BOLD), text("thought it", 18, 90, 23, BOLD), text("through.", 18, 134, 23, BOLD),
                path(wavy(19, 54, 8), w=0, extra=red), text("/θ/", 27, 23, 17, IPA, RED),
                path("M13 82C9 62 38 60 44 74S36 100 22 97S11 88 15 76", w=0, extra=red),
                path("M20 142H104", w=0, extra=red), path("M140 80l10 12 20-28", w=0, extra=red),
            ], "translate(26 20) rotate(-5)"),
            g([
                path("M-28 0L0 -10V10Z", PAPER, 5), path("M-28 0L-16 -4.3V4.3Z", RED, 0), path("M-28 0L0 -10V10Z", w=5),
                rect(0, -10, 96, 20, RED, 5), path("M2 -3H94", w=0, extra=f'stroke="#f08a70" stroke-width="4"'), rect(96, -10, 13, 20, PAPER, 5), rect(109, -10, 16, 20, "#f08a70", 5, 4),
            ], "translate(158 158) rotate(-32)"),
        ],
    )


def az():
    card = lambda fill: [rect(5, 6, 104, 134, INK, 0, 9), rect(0, 0, 104, 134, fill, 5, 9)]
    panel(
        "az-trainer", 270, "AZ-900 TRAINER", "Azure flashcards that return just before you forget.", RED,
        [
            dots(0, 0, 270, 190, lambda u, v: 0.85 - v * 1.05 + abs(u - 0.5) * 0.4, YELLOW),
            g(card(GREEN), "translate(52 40) rotate(-15 52 134) scale(.94)"),
            g(card(YELLOW), "translate(118 40) rotate(15 52 134) scale(.94)"),
            g([
                *card(PAPER),
                path("M27 84Q12 84 12 70T27 56Q28 36 48 36Q64 36 69 50Q92 48 92 67T74 84Z", WHITE, 5),
                clip(path("M27 84Q12 84 12 70T27 56Q28 36 48 36Q64 36 69 50Q92 48 92 67T74 84Z", WHITE, 0), [dots(12, 36, 92, 84, lambda u, v: v * 1.1 - 0.35 + u * 0.25, GREEN, 5)]),
                path("M27 84Q12 84 12 70T27 56Q28 36 48 36Q64 36 69 50Q92 48 92 67T74 84Z", w=5),
                text("?", 52, 78, 40, HEAD, INK, "middle"),
                path("M22 106H82M22 118H60", w=5),
            ], "translate(83 26)"),
        ],
    )


def records():
    panel(
        "records-recap", 270, "RECORDS RECAP", "Notices when I finish an album, then asks for a rating.", YELLOW,
        [
            dots(0, 0, 270, 190, lambda u, v: 0.95 - u * 1.2 - v * 0.2, RED),
            g([
                circ(0, 0, 62, INK, 5), *[circ(0, 0, r, "none", 0, f'stroke="#4a453b" stroke-width="1.6"') for r in (54, 47, 40, 33)],
                path("M-12 -50A52 52 0 0 1 30 -42L14 -20A25 25 0 0 0 -6 -24Z", PAPER, 0, 'opacity=".28"'), circ(0, 0, 23, RED, 4), path("M-13 -8H13M-9 10H9", w=3), circ(0, 0, 4, PAPER, 3),
            ], "translate(166 78)", 'class="r"'),
            rect(33, 21, 124, 124, INK, 0, 2), rect(26, 14, 124, 124, GREEN, 5, 2),
            clip(rect(28, 16, 120, 120, GREEN, 0), [
                dots(28, 16, 148, 136, lambda u, v: v * 0.95, PINE, 6), circ(88, 62, 27, YELLOW, 5),
                path("M20 112L58 74L82 100L104 80L156 122V150H20Z", RED, 5), path("M58 74L49 96L60 104L66 92L82 100Z", PAPER, 0), path("M20 112L58 74L82 100L104 80L156 122", w=5),
            ]),
            rect(26, 14, 124, 124, "none", 5, 2),
            rect(58, 146, 190, 36, PAPER, 5, 18),
            *[star(84 + i * 34, 165, 13, YELLOW if i < 4 else WHITE, 3) for i in range(5)],
            clip(rect(200, 148, 20, 34, INK, 0), [star(220, 165, 13, YELLOW, 3)]),
        ],
        ".r circle,.r path{transform-origin:0 0}",
    )


def corpore():
    skin, flesh, back = "#f0bb93", "#cf3f2c", "#c98f66"
    fibre = lambda d: path(d, w=0, extra=f'stroke="{PAPER}" stroke-width="2.5" stroke-linecap="round" opacity=".75"')
    bone = lambda x1, y1, x2, y2: [
        *[circ(x + a, y + b, 6.5, PAPER, 4) for x, y in ((x1, y1), (x2, y2)) for a, b in ((-4, 3), (4, -3))],
        tube(f"M{x1} {y1}L{x2} {y2}", PAPER, 8, 4), *[circ(x + a, y + b, 5, PAPER, 0) for x, y in ((x1, y1), (x2, y2)) for a, b in ((-4, 3), (4, -3))],
    ]
    panel(
        "corpore", 270, "CORPORE", "Habits sink from skin to muscle to bone.", GREEN,
        [
            dots(0, 0, 270, 190, lambda u, v: math.hypot((u - 0.5) * 1.42, v - 0.5) * 1.5 - 0.5, PINE),
            circ(135, 97, 86, YELLOW, 5), rect(65, 32, 140, 146, "none", 4), dots(60, 100, 210, 176, lambda u, v: (v * 0.75 - 0.15) if math.hypot(u - 0.5, (v - 0.0) * 0.5) < 0.5 else 0, RED, 7),
            tube("M118 78L72 44", back, 11), tube("M152 78L198 44", back, 11), tube("M126 118L94 166", back, 13), *bone(150, 126, 176, 165),
            tube("M150 74H200", skin, 12), tube("M120 74H70", flesh, 13), fibre("M112 71H76M108 77H82"),
            tube("M127 118L126 172", skin, 13), tube("M144 118L145 172", skin, 13),
            path("M112 68Q135 60 158 68L154 98L152 112H118L116 98Z", skin, 5), path("M117 106H153L155 128L137 124L115 128Z", PINE, 5),
            path("M121 82Q128 87 134 82M136 82Q142 87 149 82M129 95H141", w=3), circ(135, 46, 15, skin, 5), path("M120 44Q121 28 135 28T150 44Q142 36 135 38T120 44Z", INK, 3),
        ],
    )


def familly():
    panel(
        "familly", 270, "FAMILLY", "Shopping list, calendar and wishlists for the family.", KRAFT,
        [
            dots(0, 0, 270, 190, lambda u, v: 0.9 - v * 1.15 + u * 0.1, RED),
            rect(-5, 160, 280, 40, GREEN, 5),
            g([tube("M0 0L-16 -86", KRAFT, 24, 4), path("M-10 -14l12 -8M-14 -36l12 -8M-18 -58l12 -8", w=3.5)], "translate(74 98) rotate(-4)"),
            path("M102 92C96 60 78 44 82 26C96 34 102 44 106 58C108 38 116 22 132 18C134 38 126 52 120 64C130 54 142 50 150 54C146 74 130 84 124 94Z", GREEN, 5),
            circ(134, 84, 19, RED, 5), path("M134 66q2 -8 9 -10", w=4),
            path("M42 82H158L150 176H50Z", PAPER, 5), clip(path("M42 82H158L150 176H50Z", PAPER, 0), [dots(42, 82, 158, 176, lambda u, v: u * 1.25 - 0.6, KRAFT, 6)]),
            path("M42 82H158L150 176H50Z", w=5), path("M42 82l10 10 11 -10 11 10 11 -10 11 10 11 -10 11 10 11 -10 11 10 12 -10", w=3.5),
            g([rect(0, 0, 58, 60, WHITE, 4, 2), *[path(f"M8 {15 + i * 15}l4 4 7 -8", w=0, extra=f'stroke="{RED}" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"') for i in range(2)], rect(8, 41, 9, 9, "none", 2.5), path("M26 15H48M26 30H44M26 46H50", w=3.5)], "translate(70 104) rotate(-4)"),
            rect(176, 118, 74, 58, RED, 5, 2), rect(170, 102, 86, 20, RED, 5, 2), rect(205, 102, 16, 74, YELLOW, 4),
            path("M213 100C196 100 182 88 188 76S212 84 213 100C214 84 232 64 238 76S230 100 213 100Z", YELLOW, 5),
        ],
    )


def rdlc():
    page = lambda: [rect(7, 8, 122, 162, INK, 0, 2), rect(0, 0, 122, 162, WHITE, 5, 2)]
    handles = lambda x, y, w, h: [rect(x, y, w, h, "none", 0, 0, f'stroke="{RED}" stroke-width="3" stroke-dasharray="6 4"'), *[rect(a - 4, b - 4, 8, 8, WHITE, 3) for a in (x, x + w) for b in (y, y + h)]]
    panel(
        "rdlc-studio", 412, "RDLC STUDIO", "Design Business Central reports and see the real PDF as you work.", GREEN,
        [
            dots(0, 0, 412, 190, lambda u, v: abs(u - 0.5) * 1.5 - 0.12 + v * 0.1, PINE),
            g([*page(), *handles(14, 14, 44, 20), *handles(14, 52, 94, 52), *handles(60, 122, 48, 22), path("M14 69H108M45 52V104M77 52V104", w=0, extra=f'stroke="{RED}" stroke-width="2.5" stroke-dasharray="6 4"')], "translate(52 16) rotate(-4 61 80) scale(.94)"),
            path("M186 86H214V68L244 98L214 128V110H186Z", YELLOW, 5),
            g([
                *page(), rect(14, 14, 44, 20, RED, 0), path("M74 17H108M84 28H108", w=4),
                rect(14, 52, 94, 14, INK, 0), *[path(f"M16 {78 + i * 13}H40M52 {78 + i * 13}H70M90 {78 + i * 13}H106", w=3.5) for i in range(3)],
                rect(60, 122, 48, 22, YELLOW, 4), path("M70 133H98", w=4),
            ], "translate(258 14) rotate(3 61 80) scale(.94)"),
            path("M0 0L0 44L11 34L19 52L29 47L21 30H36Z", PAPER, 5, 'transform="translate(148 122)"'),
        ],
    )


def noodle():
    win = lambda fill, art: [rect(5, 6, 86, 62, INK, 0, 5), rect(0, 0, 86, 62, PAPER, 5, 5), clip(rect(2, 16, 82, 44, fill, 0), [rect(0, 14, 90, 50, fill, 0), *art]), path("M0 16H86", w=4), circ(10, 8.5, 2.4, INK, 0), circ(18, 8.5, 2.4, INK, 0), rect(0, 0, 86, 62, "none", 5, 5)]
    strands = ["M150 122C146 96 176 84 170 56S176 24 184 20", "M176 122C168 96 194 84 188 56S190 30 194 18", "M202 122C196 98 214 80 206 54S204 30 206 16", "M228 122C224 96 234 82 224 54S218 30 218 14"]
    panel(
        "noodle", 412, "NOODLE", "One page where a class posts its projects. Anyone can browse and follow.", YELLOW,
        [
            dots(0, 0, 412, 190, lambda u, v: v * 1.1 - 0.35 + abs(u - 0.5) * 0.5, RED),
            tube("M140 124C96 128 104 96 62 88", PAPER, 8, 4), tube("M254 124C300 132 296 104 344 94", PAPER, 8, 4),
            g(win(GREEN, [path("M34 27L58 40L34 53Z", PAPER, 4)]), "translate(18 28) rotate(-7)"),
            g(win(RED, [circ(26, 38, 11, YELLOW, 4), path("M46 32H74M46 44H66", w=4)]), "translate(306 32) rotate(6)"),
            *[tube(s, PAPER, 8, 4) for s in strands],
            path("M96 122H308Q304 166 262 186V200H142V186Q100 166 96 122Z", RED, 6),
            clip(path("M96 122H308Q304 166 262 186V200H142V186Q100 166 96 122Z", RED, 0), [dots(96, 122, 308, 200, lambda u, v: u * 1.1 + v * 0.4 - 0.62, INK, 6), path("M92 142H312", w=0, extra=f'stroke="{PAPER}" stroke-width="7"')]),
            path("M96 122H308Q304 166 262 186V200H142V186Q100 166 96 122Z", w=6), path("M86 122H318", w=9),
            tube("M158 40L334 -8", KRAFT, 7, 4), tube("M160 20L330 -30", KRAFT, 7, 4),
        ],
    )


# ---------- hero ----------
def clapper():
    stripes = lambda y: [path(f"M{x} {y}l14 0 -14 24 -14 0z", PAPER, 0) for x in range(14, 170, 30)]
    return [
        rect(8, 34, 150, 98, INK, 0, 4), rect(0, 26, 150, 98, INK, 5, 4), clip(rect(0, 26, 150, 24, INK, 0), stripes(26)), rect(0, 26, 150, 98, "none", 5, 4),
        path("M10 68H140M10 94H140M56 68V94M98 68V94", w=0, extra=f'stroke="{PAPER}" stroke-width="3"'), 
        text("FILM NIGHT", 75, 116, 20, HEAD, YELLOW, "middle"), text("1", 33, 88, 20, HEAD, PAPER, "middle"), text("A", 77, 88, 20, HEAD, PAPER, "middle"), text("24", 119, 88, 20, HEAD, PAPER, "middle"),
        g([rect(0, 0, 150, 24, INK, 5, 3), clip(rect(0, 0, 150, 24, INK, 0), stripes(0)), rect(0, 0, 150, 24, "none", 5, 3)], extra='class="k"'), circ(8, 26, 5, YELLOW, 3),
    ]


def disc():
    return [
        circ(6, 8, 108, INK, 0), circ(0, 0, 108, INK, 5), *[circ(0, 0, r, "none", 0, f'stroke="#514b3f" stroke-width="2"') for r in (98, 88, 78, 68, 58)],
        path("M-22 -94A97 97 0 0 1 44 -86L20 -40A45 45 0 0 0 -10 -44Z", PAPER, 0, 'opacity=".3"'), path("M22 94A97 97 0 0 1 -44 86L-20 40A45 45 0 0 0 10 44Z", PAPER, 0, 'opacity=".3"'),
        circ(0, 0, 42, YELLOW, 5), g([text("SIDE A", 0, -14, 17, HEAD, INK, "middle"), path("M-22 18H22M-14 27H14", w=3)]), circ(0, 0, 6, PAPER, 4),
    ]


def bubble():
    return [
        path("M16 0H186Q202 0 202 16V72Q202 88 186 88H92L58 116L62 88H16Q0 88 0 72V16Q0 0 16 0Z", INK, 0, 'transform="translate(6 7)"'),
        path("M16 0H186Q202 0 202 16V72Q202 88 186 88H92L58 116L62 88H16Q0 88 0 72V16Q0 0 16 0Z", PAPER, 5),
        *[text(s, 34 + i * 45, 73, 21, BOLD, INK, "middle") for i, s in enumerate(("mā", "má", "mǎ", "mà"))],
        *[path(d, w=0, extra=f'stroke="{RED}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"') for d in ("M22 18H46", "M67 40L91 18", "M112 28Q122 52 128 38L136 20", "M157 18L181 42")],
    ]


HERO_CSS = ".k{transform-origin:8px 24px;transform:rotate(-20deg);animation:k 7s ease-in infinite}@keyframes k{0%,88%,100%{transform:rotate(-20deg)}92%,94%{transform:rotate(0)}}.d{animation:d 14s linear infinite}@keyframes d{to{transform:rotate(360deg)}}"


def hero():
    label = "Hi, I'm Marius. I make small apps for film nights, full albums and Mandarin tones."
    w, h = 828, 330
    slab = "M476 -10H838V340H404Z"
    save("hero", w, h, [
        f'<clipPath id="f"><rect x="3" y="3" width="{w - 6}" height="{h - 6}" rx="6"/></clipPath><g clip-path="url(#f)">',
        rect(0, 0, w, h, RED, 0), dots(0, 0, 480, h, lambda u, v: u * 1.15 - v * 0.95 - 0.05, YELLOW, 8),
        path(slab, GREEN, 7), clip(path(slab, GREEN, 0), [dots(372, 0, 838, h, lambda u, v: 1.0 - v * 1.15 - (1 - u) * 0.25, PINE, 8)]), path(slab, w=7),
        g([g(disc(), extra='class="d"')], "translate(706 218) scale(.94)"), g(clapper(), "translate(464 168) rotate(-6) scale(.98)"), g(bubble(), "translate(528 24) rotate(3)"),
        text("HI, I’M", 36, 80, 54, HEAD, INK), text("MARIUS", 33, 214, 138, HEAD, INK, extra='transform="translate(6 7)"'), text("MARIUS", 33, 214, 138, HEAD, PAPER, extra=f'stroke="{INK}" stroke-width="5" paint-order="stroke" stroke-linejoin="round"'),
        *[text(t, 36, 260 + i * 27, 20, BOLD, INK) for i, t in enumerate(("I make small apps for film nights,", "full albums and Mandarin tones."))],
        "</g>", rect(3, 3, w - 6, h - 6, "none", 6, 6),
    ], label, HERO_CSS)

    w, h = 400, 548
    slab = "M-10 326L410 268V560H-10Z"
    save("hero-small", w, h, [
        f'<clipPath id="f"><rect x="3" y="3" width="{w - 6}" height="{h - 6}" rx="6"/></clipPath><g clip-path="url(#f)">',
        rect(0, 0, w, h, RED, 0), dots(0, 0, w, 300, lambda u, v: u * 1.0 - v * 1.3 - 0.1, YELLOW, 8),
        path(slab, GREEN, 7), clip(path(slab, GREEN, 0), [dots(0, 268, w, h, lambda u, v: 1.0 - v * 1.15, PINE, 8)]), path(slab, w=7),
        g([g(disc(), extra='class="d"')], "translate(290 450)"), g(clapper(), "translate(22 398) rotate(-6)"), g(bubble(), "translate(100 292) rotate(-4) scale(.98)"),
        text("HI, I’M", 26, 68, 48, HEAD, INK), text("MARIUS", 24, 186, 124, HEAD, INK, extra='transform="translate(6 7)"'), text("MARIUS", 24, 186, 124, HEAD, PAPER, extra=f'stroke="{INK}" stroke-width="5" paint-order="stroke" stroke-linejoin="round"'),
        *[text(t, 26, 226 + i * 25, 19, BOLD, INK) for i, t in enumerate(("I make small apps for film nights,", "full albums and Mandarin tones."))],
        "</g>", rect(3, 3, w - 6, h - 6, "none", 6, 6),
    ], label, HERO_CSS)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for draw in (hero, limblight, limbrum, climb, tone, paragraffe, az, records, corpore, familly, rdlc, noodle):
        draw()
