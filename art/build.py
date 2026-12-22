"""Draws the town in assets/. Text becomes outlines, so GitHub needs no font.

Run: uv run --no-project --with fonttools --with brotli --with uharfbuzz python art/build.py

House rules that keep the town together:
- mint is only for what an app does (and for the moon and the glasses)
- every building uses the same windows, doors, sills and cornices, and is darker on its left
- Young Serif for names, Figtree for sentences
To add a project: write a building, then add it to STREETS.
"""
import io
import math
import random
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"

SKY, FAR, HILL, NEAR = "#2b2331", "#352838", "#443040", "#3a2936"
NIGHT, INK, KERB = "#17111b", "#0a0608", "#57464f"
BRICK, SAND, MAUVE, TEAL = ("#93321f", "#6f2316"), ("#d2bf92", "#ab9769"), ("#8b7b84", "#6a5c66"), ("#33575a", "#243f42")
GLOW, MINT, OCHRE, LEAF = "#f5d27e", "#cffaf4", ("#d08d38", "#a86c25"), ("#c65a2c", "#a04020")
WARM = "#f1e9e1"


# ---------- type ----------
class Face:
    def __init__(self, file, **axes):
        font = TTFont(HERE / "fonts" / file)
        font.flavor = None
        raw = io.BytesIO()
        font.save(raw)
        self.upem = font["head"].unitsPerEm
        self.font = hb.Font(hb.Face(raw.getvalue()))
        self.font.set_variations(axes)

    def shape(self, s):
        buf = hb.Buffer()
        buf.add_str(s)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, {"kern": True, "lnum": True})
        return list(zip(buf.glyph_infos, buf.glyph_positions))

    def width(self, s, size):
        return sum(p.x_advance for _, p in self.shape(s)) * size / self.upem


NAME, BODY = Face("young-serif.woff2"), Face("figtree.woff2", wght=500)


def text(s, x, y, size, face=BODY, fill=WARM, middle=False):
    if middle:
        x -= face.width(s, size) / 2
    k = size / face.upem
    pen = SVGPathPen(None, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for info, pos in face.shape(s):
        face.font.draw_glyph_with_pen(info.codepoint, TransformPen(pen, (k, 0, 0, -k, x + pos.x_offset * k, y)))
        x += pos.x_advance * k
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def wrap(s, size, limit):
    """Fewest lines that fit, then the narrowest ones, so no word ends up alone."""
    lines = fill(s, size, limit)
    while len(lines) > 1 and len(tighter := fill(s, size, limit - 4)) == len(lines) and max(BODY.width(t, size) for t in tighter) <= limit - 4:
        lines, limit = tighter, limit - 4
    return lines


def fill(s, size, limit):
    lines, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and BODY.width(trial, size) > limit:
            lines.append(line)
            line = word
        else:
            line = trial
    return [*lines, line]


# ---------- shapes ----------
def rect(x, y, w, h, fill, r=0, more=""):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r}" fill="{fill}" {more}/>'


def shape(d, fill, more=""):
    return f'<path d="{d}" fill="{fill}" {more}/>'


def line(d, color, w, more=""):
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" {more}/>'


def dot(x, y, r, fill, more=""):
    return f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" {more}/>'


def group(parts, move="", more=""):
    return f'<g transform="{move}" {more}>{"".join(parts)}</g>'


def star(x, y, r, fill):
    pts = [(x + math.sin(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.42), y - math.cos(i * math.pi / 5) * r * (1 if i % 2 == 0 else 0.42)) for i in range(10)]
    return shape("M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in pts) + "Z", fill)


# ---------- construction kit: x is centred on the building, the ground is y = 0 ----------
def wall(w, h, c):
    return rect(-w / 2, -h, w, h, c[0]) + rect(-w / 2, -h, 12, h, c[1])


def cornice(w, h, c):
    return rect(-w / 2 - 5, -h - 8, w + 10, 8, c[1])


def gable(w, h, rise, c):
    return shape(f"M{-w / 2 - 8} {-h}L0 {-h - rise}L{w / 2 + 8} {-h}Z", c[1])


def chimney(x, y, h=24):
    return rect(x, y - h, 16, h, BRICK[1]) + rect(x - 2, y - h, 20, 5, INK)


def window(x, y, lit=True, w=22, h=26):
    bars = rect(x + w / 2 - 1, y, 2, h, INK, 0, 'opacity=".4"') + rect(x, y + h / 2 - 1, w, 2, INK, 0, 'opacity=".4"')
    return rect(x, y, w, h, GLOW if lit else INK, 1, "" if lit else 'opacity=".38"') + (bars if lit else "") + rect(x - 3, y + h, w + 6, 3, INK, 0, 'opacity=".35"')


def door(x, c=TEAL):
    return rect(x, -52, 32, 52, c[1], 1) + rect(x + 6, -46, 20, 22, GLOW, 1) + dot(x + 26, -17, 2, GLOW)


def shopfront(x, w, h=54, goods=()):
    return rect(x, -12 - h, w, h, GLOW) + "".join(goods) + rect(x - 4, -16 - h, w + 8, 5, INK) + rect(x - 4, -13, w + 8, 4, INK)


def person(x, y, s=1.0):
    return dot(x, y - 17 * s, 6 * s, INK) + shape(f"M{x - 11 * s} {y}q0 {-10 * s} {11 * s} {-10 * s}t{11 * s} {10 * s}Z", INK)


def cat(x, y):
    return shape(f"M{x - 9} {y}q0 -10 8 -10l1 -6 4 4 4 -4 1 8v8Z", INK)


# ---------- buildings ----------
def limblight():
    bulbs = [dot(x, y, 2.1, GLOW) for y in (-98, -58) for x in range(-91, 98, 13)]
    return [
        rect(-54, -176, 108, 18, BRICK[1]), wall(180, 158, BRICK), cornice(180, 158, BRICK), rect(-60, -184, 120, 8, BRICK[1]),
        *[rect(x, -146, 8, 40, BRICK[1]) for x in (-58, -34, 26, 50)], window(-11, -144, w=22, h=34),
        rect(-98, -103, 196, 50, INK, 3), rect(-88, -93, 176, 30, MINT, 1), *bulbs, text("What’s on tonight?", 0, -73, 16.5, NAME, INK, True),
        rect(-74, -53, 148, 53, BRICK[1]), rect(-30, -46, 60, 46, GLOW), rect(-1.5, -46, 3, 46, BRICK[1]), dot(-6, -20, 2, INK), dot(6, -20, 2, INK),
        rect(-66, -44, 26, 34, TEAL[0]), dot(-53, -32, 6, SAND[0]), shape("M-66 -10v-8q13 -11 26 0v8Z", TEAL[1]), rect(40, -44, 26, 34, OCHRE[0]), shape("M40 -10v-9l9 -10 8 8 9 -5v16Z", BRICK[1]),
    ]


def limbrum():
    def screen(x, y, who):
        first = shape("M4 21Q11 13 18 20T32 16V25H4Z", TEAL[0]) + dot(25, 11, 3.2, BRICK[0])
        second = shape("M4 25L13 11L20 20L25 14L32 25Z", BRICK[0]) + dot(9, 10, 2.6, TEAL[0])
        people = {1: person(18, 40, 0.95), 2: person(10.5, 40, 0.8) + person(25.5, 40, 0.8), 3: cat(18, 40)}[who]
        return group([rect(0, 0, 36, 40, "#4b6b6e", 1), rect(4, 5, 28, 20, MINT), first, group([rect(4, 5, 28, 20, MINT), second], more='class="cut"'), people, rect(-3, 40, 42, 3, INK, 0, 'opacity=".35"')], f"translate({x} {y})")

    grid = [(-76, -178, 1), (-18, -178, 2), (40, -178, 3), (-76, -124, 2), (-18, -124, 3), (40, -124, 1), (-76, -70, 3), (40, -70, 2)]
    return [
        line("M-58 -200V-222M-68 -218H-48M-65 -212H-51", INK, 2.4), chimney(46, -196, 20), wall(188, 192, MAUVE), cornice(188, 192, MAUVE),
        *[screen(*g) for g in grid], door(-16), rect(-24, -60, 48, 5, MAUVE[1]),
    ]


def climb():
    film = lambda x: [rect(x, -68, 28, 54, INK), *[rect(x + 7, -65 + i * 17, 14, 14, MINT) for i in range(3)], *[rect(x + a, -65 + i * 6.4, 2.6, 3.6, GLOW) for i in range(8) for a in (2.2, 23.2)]]
    stripes = [shape(f"M{-88 + i * 22} -104H{-66 + i * 22}V-88q-11 9 -22 0Z", (SAND[0], BRICK[0])[i % 2]) for i in range(8)]
    return [
        chimney(38, -158), shape("M-94 -120L-78 -166H78L94 -120Z", TEAL[1]), wall(176, 120, TEAL), window(-52, -155), window(30, -155, False),
        shopfront(-74, 100, 58, [*film(-62), *film(-24)]), door(42, BRICK), *stripes, rect(-90, -108, 180, 5, INK),
        rect(88, -84, 26, 4, INK), dot(108, -60, 20, MINT), line("M102 -51L114 -72M114 -51L102 -72", INK, 3), dot(100.5, -48.5, 3.8, "none", f'stroke="{BRICK[0]}" stroke-width="2.8"'), dot(115.5, -48.5, 3.8, "none", f'stroke="{BRICK[0]}" stroke-width="2.8"'),
    ]


def tonecoach():
    return [
        chimney(28, -150), wall(132, 124, SAND), gable(132, 124, 58, BRICK), dot(0, -142, 10, GLOW),
        rect(-46, -108, 34, 42, GLOW), person(-29, -66, 1.1), shape("M-46 -108h-13v42l13 -4z", BRICK[0]), shape("M-12 -108h13v42l-13 -4z", BRICK[0]), rect(-50, -66, 42, 4, INK, 0, 'opacity=".35"'),
        window(24, -104), window(-40, -46), door(18),
        *[line(d, MINT, 6) for d in ("M-6 -196H16", "M30 -180L50 -206", "M64 -200Q72 -180 78 -191L85 -207", "M100 -208L118 -180")],
    ]


def paragraffe():
    def shelf(y, books):
        x, out = -80, []
        for w, h, c in books:
            out.append(rect(x, y - h, w - 1, h, c))
            x += w
        return [*out, rect(-84, y, 112, 3, INK, 0, 'opacity=".5"')]

    top = [(10, 19, TEAL[0]), (8, 16, BRICK[1]), (12, 21, MAUVE[1]), (9, 18, OCHRE[0]), (13, 15, TEAL[1]), (9, 20, BRICK[0]), (11, 17, SAND[1]), (9, 19, TEAL[0]), (12, 21, BRICK[1]), (10, 16, MAUVE[1])]
    return [
        rect(-46, -168, 4, 22, INK), rect(40, -174, 4, 28, INK),
        group([rect(-70, -8, 128, 16, BRICK[0]), rect(-70, -8, 128, 5, "#ad4630"), shape("M58 -8L84 0L58 8Z", SAND[0]), shape("M75 -2.8L84 0L75 2.8Z", BRICK[1]), rect(-80, -8, 10, 16, MAUVE[0]), rect(-92, -8, 12, 16, "#c98a80", 3)], "translate(0 -176) rotate(-6)"),
        wall(184, 142, MAUVE), cornice(184, 142, MAUVE), window(-74, -128), window(52, -128, False),
        rect(-38, -132, 76, 36, INK, 2), text("th", -16, -107, 24, NAME, MINT, True), line("M-29 -101q3.2 -4 6.4 0t6.4 0t6.4 0t6.4 0", "#e2603f", 2.4), line("M10 -114l6 7 11 -14", MINT, 3.2),
        shopfront(-84, 112, 58, [*shelf(-44, top), *shelf(-16, top[4:] + top[:4])]), door(44),
    ]


def aztrainer():
    grid = [window(-50 + (i % 3) * 39, -150 + (i // 3) * 36, i in (0, 1, 3, 5, 7)) for i in range(9)]
    cloud = "M-52 -166C-72 -166 -80 -180 -72 -191C-67 -201 -54 -203 -47 -198C-42 -218 -14 -226 4 -211C18 -223 44 -217 47 -198C66 -200 76 -188 71 -177C68 -169 60 -166 50 -166Z"
    return [
        wall(140, 160, TEAL), cornice(140, 160, TEAL), *grid, shape(cloud, MINT), shape("M-52 -166C-72 -166 -80 -180 -72 -191C-68 -181 -56 -177 -42 -179C-18 -174 36 -174 71 -177C68 -169 60 -166 50 -166Z", "#a9dcd6"),
        rect(-24, -42, 48, 42, INK), rect(-20, -38, 40, 38, GLOW), rect(-1, -38, 2, 38, INK), rect(-30, -46, 60, 5, TEAL[1]),
    ]


def records():
    sleeves = [rect(-78 + i * 17, -58 + (i % 2) * 3, 15, 26, c, 1) for i, c in enumerate((BRICK[0], TEAL[0], OCHRE[0], MAUVE[1], BRICK[1], TEAL[1]))]
    return [
        dot(0, -142, 52, INK), *[dot(0, -142, r, "none", 'stroke="#3d3139" stroke-width="1.6"') for r in (46, 39, 32, 25)], dot(0, -142, 17, OCHRE[0]), dot(0, -142, 3, INK),
        wall(184, 128, BRICK), cornice(184, 128, BRICK), rect(-74, -118, 148, 32, INK, 2),
        *[star(-52 + i * 26, -101, 10.5, MINT if i < 4 else "#4a4048") for i in range(5)], '<clipPath id="half"><path d="M36 -116h16v30h-16z"/></clipPath>', group([star(52, -101, 10.5, MINT)], more='clip-path="url(#half)"'),
        shopfront(-82, 106, 54, [*sleeves, rect(-80, -34, 102, 21, BRICK[1]), rect(-80, -26, 102, 2, INK, 0, 'opacity=".4"')]), door(44),
    ]


def corpore():
    bone = "#efe6d3"
    courses = [rect(-6, y, 78, 1.8, BRICK[1]) for y in range(-104, 0, 10)] + [rect(x + (i % 2) * 9, y + 1.8, 1.8, 8.2, BRICK[1]) for i, y in enumerate(range(-104, 0, 10)) for x in range(0, 72, 18)]
    figure = [dot(0, -9, 4, MINT), line("M0 -4V5M-13 -3H13M-11 -11L0 -2L11 -11M0 5L-7 15M0 5L7 15", MINT, 3)]
    return [
        chimney(-46, -176, 20), wall(136, 168, SAND), cornice(136, 168, SAND),
        '<clipPath id="peel"><path d="M68 -112C52 -116 50 -100 36 -98C26 -96 28 -82 16 -78C4 -74 10 -58 0 -50C-8 -42 2 -28 -4 -18C-8 -10 -4 -4 -6 0H68Z"/></clipPath>',
        group([rect(-10, -120, 80, 120, BRICK[0]), *courses, shape("M68 -66C58 -68 56 -54 46 -52C36 -50 40 -36 32 -30C24 -24 32 -10 26 0H68Z", bone), line("M68 -34H44M50 -34V-52M58 -18H32M46 -18V-34", "#cbbfa6", 1.8)], more='clip-path="url(#peel)"'),
        dot(0, -136, 23, INK), dot(0, -136, 19, "none", f'stroke="{MINT}" stroke-width="1.6"'), group(figure, "translate(0 -137)"),
        window(-50, -98), door(-52), window(36, -98),
    ]


def familly():
    sheet = lambda x, y, art: group([rect(-4, -4, 42, 44, GLOW), rect(0, 0, 34, 36, MINT, 1), *art, rect(-7, 40, 48, 3, INK, 0, 'opacity=".35"')], f"translate({x} {y})")
    todo = [line(f"M5 {8 + i * 10}l2.6 3 4.4 -6M16 {8 + i * 10}H{28 - i * 3}", INK, 2.2) for i in range(3)]
    dates = [rect(4, 5, 26, 6, BRICK[0]), *[rect(5 + (i % 4) * 6.6, 15 + (i // 4) * 6.4, 4.2, 4.2, BRICK[0] if i == 6 else INK) for i in range(12)]]
    gift = [rect(6, 16, 22, 15, BRICK[0]), rect(4, 12, 26, 5, BRICK[1]), rect(15, 12, 4, 19, INK), line("M17 12Q9 10 11 5T17 12Q25 10 23 5T17 12", INK, 2)]
    return [
        chimney(44, -146, 30), wall(172, 104, TEAL), gable(172, 104, 66, TEAL), dot(0, -126, 10, GLOW),
        sheet(-72, -92, todo), sheet(-17, -92, dates), sheet(38, -92, gift), door(-16, BRICK), window(-66, -38), window(44, -38),
    ]


def rdlc():
    teeth = [shape(f"M{-156 + i * 78} -100V-146L{-78 + i * 78} -100Z", MAUVE[1]) + shape(f"M{-150 + i * 78} -106V-133L{-104 + i * 78} -106Z", GLOW) for i in range(4)]
    page = lambda x, art: group([rect(0, 0, 34, 44, MINT, 1), *art], f"translate({x} -80)")
    dash = f'stroke-dasharray="3 3.6"'
    box = lambda *b: [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-width="1.6" {dash}/>' for x, y, w, h in b]
    logo, rows, total = rect(5, 6, 11, 6, BRICK[0]), rect(5, 17, 24, 4, INK) + line("M6 25H14M19 25H28M6 29H14M19 29H28", INK, 1.8), rect(18, 34, 11, 5, BRICK[0])
    return [
        chimney(118, -118, 58), *teeth, wall(312, 100, MAUVE), rect(-161, -104, 322, 6, MAUVE[1]),
        rect(-132, -86, 218, 62, INK, 1), page(-120, box((5, 6, 11, 6), (5, 17, 24, 13), (18, 34, 11, 5))), page(-68, [logo, *box((5, 17, 24, 13), (18, 34, 11, 5))]), page(-16, [logo, rows, *box((18, 34, 11, 5))]), page(36, [logo, rows, total]),
        rect(-132, -34, 218, 5, OCHRE[0]), *[dot(x, -28, 3, MAUVE[1]) for x in range(-124, 84, 16)], rect(-136, -24, 226, 4, INK, 0, 'opacity=".35"'), door(106),
    ]


def noodle():
    noodles = [line(f"M{x} -150C{x - 8} -168 {x + 10} -176 {x + 2} -196", SAND[0], 5) for x in (-16, -5, 6, 17)]
    cards = [rect(118 + (i % 3) * 19, -74 + (i // 3) * 21, 15, 16, MINT, 1) for i in range(6)] + [rect(121 + (i % 3) * 19, -71 + (i // 3) * 21, 9, 6, c) for i, c in enumerate((BRICK[0], TEAL[0], INK, OCHRE[0], INK, BRICK[0]))]
    lantern = lambda x: line(f"M{x} -92V-84", INK, 2) + f'<ellipse cx="{x}" cy="-75" rx="8" ry="9.5" fill="{OCHRE[0]}"/>' + rect(x - 4, -86, 8, 3, INK) + rect(x - 4, -67, 8, 3, INK)
    return [
        rect(-24, -118, 4, 14, INK), rect(20, -118, 4, 14, INK), *noodles, line("M-34 -186L66 -208M-34 -176L68 -192", BRICK[0], 4.5),
        shape("M-52 -152H52Q48 -122 24 -114H-24Q-48 -122 -52 -152Z", TEAL[0]), shape("M-52 -152H-34Q-32 -124 -12 -114H-24Q-48 -122 -52 -152Z", TEAL[1]), rect(-57, -155, 114, 6, SAND[0], 3),
        wall(212, 98, BRICK), cornice(212, 98, BRICK), shopfront(-92, 142, 58, [person(x, -24, 1.15) for x in (-70, -38, 0, 30)]), rect(-96, -24, 150, 12, BRICK[1]), door(62),
        *[lantern(x) for x in (-80, -46, -12, 22)],
        rect(121, -30, 4, 30, INK), rect(163, -30, 4, 30, INK), rect(112, -80, 65, 52, INK, 2), *cards,
    ]


def home():
    return [
        chimney(24, -92, 26), wall(108, 68, BRICK), gable(108, 68, 54, (INK, INK)), dot(-20, -40, 18, INK), dot(24, -40, 18, INK), rect(-6, -43, 14, 6, INK),
        dot(-20, -40, 12, MINT), dot(24, -40, 12, MINT), shape("M-5 0v-11q7 -8 14 0v11Z", INK),
    ]


# ---------- town ----------
STREETS = [
    ("film-night", "Film night", "Three apps that talk to each other. Vote on a film, watch it in sync, then clip the scene everyone keeps quoting.", [
        ("limblight", "Limblight", "Friends vote on tonight’s film in Discord.", limblight, 200),
        ("limb-rum", "limb-rum", "Everyone watches the same frame, wherever they are.", limbrum, 198),
        ("c-limb", "c-limb", "Snip the best scene from a film and post the clip.", climb, 206)]),
    ("practice", "Practice", "Tones, the English “th” and Azure. One app for each.", [
        ("tone-coach", "Tone Coach", "Say a Mandarin word and see which tone came out.", tonecoach, 160),
        ("paragraffe", "Paragraffe", "Read English aloud, get it back marked in red pencil.", paragraffe, 194),
        ("az-trainer", "AZ-900 Trainer", "Azure flashcards that return just before you forget.", aztrainer, 152)]),
    ("every-day", "Every day", "The small stuff, from album ratings to the family shopping list.", [
        ("records-recap", "Records Recap", "Notices when I finish an album, then asks for a rating.", records, 194),
        ("corpore", "Corpore", "Habits sink from skin to muscle to bone.", corpore, 146),
        ("familly", "Familly", "Shopping list, calendar and wishlists for the family.", familly, 188)]),
    ("everything-else", "Everything else", "RDLC Studio is for anyone who has ever nudged a report by one pixel and printed it again. Noodle is where a class shows what it made.", [
        ("rdlc-studio", "RDLC Studio", "Design Business Central reports and see the real PDF as you work.", rdlc, 322),
        ("noodle", "Noodle", "One page where a class posts its projects. Anyone can browse and follow.", noodle, 292)]),
]
WIDE, SMALL, GROUND = 828, 400, 252


def tree(x, y, c=LEAF, s=0.9):
    crown = "M0 -92C22 -92 30 -72 26 -60C38 -50 30 -26 10 -28C2 -22 -14 -22 -18 -30C-34 -32 -34 -54 -24 -60C-28 -78 -16 -92 0 -92Z"
    shade = "M-24 -60C-34 -54 -34 -32 -18 -30C-14 -22 2 -22 10 -28C-6 -34 -16 -46 -12 -66C-10 -80 -4 -90 0 -92C-16 -92 -28 -78 -24 -60Z"
    return group([rect(-3, -34, 6, 34, INK), shape(crown, c[0]), shape(shade, c[1])], f"translate({x} {y}) scale({s})")


def lamp(x, y):
    return group([dot(0, -80, 24, GLOW, 'opacity=".13"'), rect(-2, -74, 4, 74, INK), rect(-6, -4, 12, 4, INK), dot(0, -80, 7.5, GLOW), rect(-6, -91, 12, 4, INK, 2)], f"translate({x} {y})")


def stars(w, top, bottom, n, seed, hole=(0, 0, 0, 0)):
    r, out = random.Random(seed), []
    for _ in range(n):
        x, y, size, glow = r.randint(0, w), r.randint(top, bottom), r.choice((0.9, 1.2, 1.6)), r.choice((0.35, 0.6, 0.9))
        if not (hole[0] < x < hole[2] and hole[1] < y < hole[3]):
            out.append(dot(x, y, size, MINT, f'opacity="{glow}"'))
    return "".join(out)


def backdrop(row, w=WIDE):
    """Sky and hills, with the pavement of the street above hanging over the top edge."""
    a = 14 * (-1) ** row
    ridge = lambda y, k: f"M0 {y}C{w * 0.18:g} {y - k} {w * 0.32:g} {y + k} {w * 0.5:g} {y}S{w * 0.82:g} {y - k} {w} {y + k * 0.4:g}V{GROUND}H0Z"
    return [
        rect(0, 0, w, GROUND, SKY), shape(ridge(112, a * 1.6), FAR), stars(w, 26, 120, round(w / 16), row + 3), shape(ridge(168, -a * 1.7), HILL), shape(ridge(206, a * 1.3), NEAR),
        shape(f"M0 0H{w}V{12 - a * 0.4:g}C{w * 0.8:g} {16 + a} {w * 0.68:g} {10 - a * 0.7:g} {w * 0.5:g} 14S{w * 0.2:g} {14 + a} 0 {12 - a * 0.3:g}Z", NIGHT),
    ]


def pavement(w, h):
    return rect(0, GROUND, w, 7, KERB) + rect(0, GROUND + 7, w, h - GROUND - 7, NIGHT)


CSS = "<style>.cut{animation:cut 7s steps(1) infinite}@keyframes cut{0%{opacity:0}50%{opacity:1}}@media (prefers-reduced-motion:reduce){.cut{animation:none;opacity:0}}</style>"


def save(name, w, h, body, label, corners="", shown=None):
    shown = shown or w
    r = 12
    tl, tr, br, bl = (r if c in corners.split() else 0 for c in ("tl", "tr", "br", "bl"))
    edge = f"M{tl} 0H{w - tr}Q{w} 0 {w} {tr}V{h - br}Q{w} {h} {w - br} {h}H{bl}Q0 {h} 0 {h - bl}V{tl}Q0 0 {tl} 0Z"
    art = "".join(body)
    if corners:
        art = f'<clipPath id="edge"><path d="{edge}"/></clipPath><g clip-path="url(#edge)">{art}</g>'
    css = CSS if 'class="cut"' in art else ""
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{shown:g}" height="{h * shown / w:g}" viewBox="0 0 {w:g} {h:g}" role="img" aria-label="{label}">{css}{art}</svg>\n'
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")
    return len(svg)


def caption(name, sentence, w, size):
    lines = wrap(sentence, size, w - 44)
    return text(name, 24, GROUND + 46, size * 1.55, NAME, SAND[0]) + "".join(text(t, 24, GROUND + 46 + size * 1.55 + i * size * 1.3, size) for i, t in enumerate(lines))


PROPS = [
    [("tree", 14, LEAF), ("lamp", 276), ("lamp", 552)],
    [("lamp", 24), ("tree", 270, LEAF), ("tree", 560, OCHRE), ("lamp", 804)],
    [("tree", 16, OCHRE), ("lamp", 276), ("lamp", 548), ("tree", 814, LEAF)],
    [("tree", 14, LEAF), ("lamp", 410), ("tree", 816, OCHRE)],
]
# The three film apps talk to each other, so a line joins their roofs.
CABLE = line("M222 84V72M334 52V40M494 52V40M622 86V74", INK, 3) + line("M222 73Q282 112 334 41M494 41Q562 118 622 75", SAND[0], 1.6, 'opacity=".75"')


def draw_props(row):
    return [lamp(p[1], GROUND) if p[0] == "lamp" else tree(p[1], GROUND, p[2]) for p in PROPS[row]]


def street(row):
    slug, title, sentence, buildings = STREETS[row]
    first, last, total = row == 0, row == len(STREETS) - 1, 0
    for small in (False, True):
        w, size, shown, end = (SMALL, 18, 480, "-small") if small else (WIDE, 17, WIDE, "")
        lines = wrap(sentence, size, w - 48)
        h = 80 + (len(lines) - 1) * 25 + 16
        body = [rect(0, 0, w, h, NIGHT), text(title, 24, 50, 32, NAME, WARM), *[text(t, 24, 80 + i * 25, size, fill="#cfc4c6") for i, t in enumerate(lines)]]
        total += save(f"street-{slug}{end}", w, h, body, f"{title}. {sentence}", "tl tr" if first else "", shown)
    w, h = WIDE / len(buildings), GROUND + 116
    for i, (key, name, sentence, draw, _) in enumerate(buildings):
        label = f"{name}: {sentence}"
        scene = group([*backdrop(row), *([CABLE] if row == 0 else []), *draw_props(row)], f"translate({-i * w:g} 0)")
        corners = f"{'bl' if i == 0 else ''} {'br' if i == len(buildings) - 1 else ''}" if last else ""
        total += save(key, w, h, [scene, group(draw(), f"translate({w / 2 - (24 if key == 'noodle' else 0):g} {GROUND})"), pavement(w, h), caption(name, sentence, w, 16)], label, corners.strip())
        s = 0.94 if key == "rdlc-studio" else 1.0
        end = last and i == len(buildings) - 1
        sides = [tree(24, GROUND, (LEAF, OCHRE)[i % 2]), lamp(372, GROUND)] if w < 300 else []
        total += save(f"{key}-small", SMALL, h + 6, [*backdrop((row + i) % 2, SMALL), *sides, group(draw(), f"translate({SMALL / 2 - (24 if key == 'noodle' else 0)} {GROUND}) scale({s})"), pavement(SMALL, h + 6), caption(name, sentence, SMALL, 18)], label, "bl br" if end else "", 480)
    return total


def skyline(rows, w, y0, step, scale):
    """The same buildings as below, seen from across the valley."""
    out = []
    for r, items in enumerate(rows):
        gap = (w - 24 - sum(b[4] for b in items) * scale) / len(items)
        x, y = 12 + gap / 2, y0 + r * step
        out.append(rect(0, y, w, 60 if r < len(rows) - 1 else 200, NEAR if r < len(rows) - 1 else NIGHT))
        for i, b in enumerate(items):
            bw = b[4] * scale
            out.append(tree(x - gap / 2, y, (LEAF, OCHRE)[i % 2], 0.34))
            shift = 24 * scale if b[0] == "noodle" else 0
            out.append(group([s.replace("half", f"half{r}").replace("peel", f"peel{r}") for s in b[3]()], f"translate({x + bw / 2 - shift:.1f} {y}) scale({scale})"))
            x += bw + gap
        out.append(rect(0, y, w, 3, KERB))
    return out


def moon(x, y, r):
    return dot(x, y, r * 1.45, MINT, 'opacity=".07"') + dot(x, y, r, MINT) + "".join(dot(x + a * r, y + b * r, c * r, "#b4e6e0") for a, b, c in ((0.32, -0.2, 0.18), (-0.24, 0.36, 0.12), (-0.32, -0.28, 0.08)))


def hero():
    everything = [b for s in STREETS for b in s[3]]
    label = "Marius. I make small apps for film nights, full albums and Mandarin tones."
    say = ("I make small apps for film nights,", "full albums and Mandarin tones.")
    w, h = WIDE, 330
    n = save("hero", w, h, [
        rect(0, 0, w, h, SKY), shape(f"M0 128C200 92 430 150 {w} 96V{h}H0Z", FAR), stars(w, 6, 190, 110, 12, (20, 40, 390, 200)), moon(738, 78, 44),
        shape(f"M0 236C150 206 300 236 430 216S560 158 650 160S770 206 {w} 196V{h}H0Z", HILL), tree(566, 180, OCHRE, 0.55), tree(708, 176, LEAF, 0.6), group(home(), "translate(636 168) scale(.72)"),
        shape(f"M0 262C200 238 420 262 {w} 240V{h}H0Z", NEAR), *skyline([everything], w, 302, 0, 0.29),
        text("Marius", 32, 124, 108, NAME, SAND[0]), text(say[0], 38, 166, 21), text(say[1], 38, 193, 21),
    ], label, "tl tr br bl")
    w, h = SMALL, 440
    n += save("hero-small", w, h, [
        rect(0, 0, w, h, SKY), shape(f"M0 190C100 160 230 210 {w} 170V{h}H0Z", FAR), stars(w, 6, 230, 80, 5, (10, 30, 330, 190)), moon(346, 216, 30),
        shape(f"M0 306C90 290 150 258 222 262S330 300 {w} 288V{h}H0Z", HILL), tree(160, 280, OCHRE, 0.45), group(home(), "translate(218 272) scale(.56)"),
        *skyline([everything[:6], everything[6:]], w, 340, 72, 0.29),
        text("Marius", 24, 112, 98, NAME, SAND[0]), text(say[0], 28, 150, 20), text(say[1], 28, 176, 20),
    ], label, "tl tr br bl", 480)
    return n


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    size = hero() + sum(street(i) for i in range(len(STREETS)))
    print(f"{len(list(OUT.glob('*.svg')))} pictures, {size // 1024} KB")
