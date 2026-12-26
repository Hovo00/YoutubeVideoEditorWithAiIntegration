"""Vertical (1080x1920) motion graphics for Comic Capes Shorts: calculation cards for "Power Problem" Shorts.
Drawn with PIL only (no AI images); helpers (fonts, mixed-font text, easing) come from the long-video gfx module.
Each element: draw_<kind>(fr, g, t) on the RGBA frame, t = seconds since the element started. Coordinates are
output pixels. Keep graphics in y 140..1180: captions sit around y 1330, the Shorts UI covers the bottom and right.
  {"k": "dim", "a": 0.5}                                   darken the footage behind the graphics
  {"k": "trip", "label": "384,400 km", "total": "768,800 km", "lat": "w:word"}   Earth -> Moon -> Earth, a dot flying
  {"k": "stopwatch", "to": 600, "label": "GENEROUS: 10 MIN"}
  {"k": "counter", "to": 1281, "unit": "KM/S", "label": "SPEED", "y": 820, "col": "Y", "dec": 0}
  {"k": "eq", "lines": [["E = ½·m·v²", 0], ["…", "w:word"]], "y": 200}        last line = result (yellow, underlined)
  {"k": "bars", "items": [["HIROSHIMA", 15, "15 kt", "R"], ["MARK'S FLIGHT", 17.7, "17.7 kt", "Y", "w:word"]]}
  {"k": "bombs", "n": 560, "label": "× HIROSHIMA"}          grid of drawn mushroom clouds filling in, with a counter
  {"k": "stamp", "text": "SLOW ESTIMATE", "xy": [540, 640], "col": "R"}
  {"k": "chip", "text": "ASSUMED: 90 kg", "y": 1120}         small assumption note
"""
import math, sys
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "superhero_long"))
import gfx as G   # noqa: E402  (also installs the safe ellipse/rectangle wrappers)

C1 = G.Ctx(1.0, 0)
Y, R, PAPER, INK = G.COL["Y"], G.COL["R"], G.PAPER, G.INK
ease, lerp = G.ease, G.lerp


def txt(fr, xy, s, size, fill=PAPER, path=G.F_BLK, anchor="lt", alpha=1.0, stroke=0, scale=1.0):
    return G.put_text(fr, C1, xy, s, path, size, fill, anchor=anchor, alpha=alpha, stroke=stroke, scale=scale)


def card(d, x0, y0, x1, y1, a, accent=Y):
    d.rectangle([x0 + 14, y0 + 14, x1 + 14, y1 + 14], fill=(0, 0, 0, int(150 * a)))
    d.rectangle([x0, y0, x1, y1], fill=INK + (int(228 * a),), outline=accent + (int(255 * a),), width=6)


def draw_dim(fr, g, t):
    a = g.get("a", 0.5) * ease(t / 0.3)
    fr.alpha_composite(Image.new("RGBA", fr.size, (0, 0, 0, int(255 * a))))


# ---------------------------------------------------------------- Earth -> Moon -> Earth
@lru_cache(maxsize=4)
def planet(kind, r):
    s = 4; im = Image.new("RGBA", (2 * r * s, 2 * r * s), (0, 0, 0, 0)); d = ImageDraw.Draw(im); R_ = r * s
    if kind == "earth":
        d.ellipse([0, 0, 2 * R_, 2 * R_], fill=(40, 110, 220))
        for cx, cy, rx, ry in ((0.55, 0.35, 0.28, 0.18), (0.35, 0.62, 0.2, 0.25), (0.75, 0.7, 0.14, 0.12)):
            d.ellipse([R_ * 2 * (cx - rx), R_ * 2 * (cy - ry), R_ * 2 * (cx + rx), R_ * 2 * (cy + ry)], fill=(70, 170, 90))
        d.ellipse([R_ * 0.25, R_ * 0.15, R_ * 1.1, R_ * 0.45], fill=(245, 248, 255, 170))
    else:
        d.ellipse([0, 0, 2 * R_, 2 * R_], fill=(196, 198, 204))
        for cx, cy, rr in ((0.35, 0.35, 0.12), (0.65, 0.55, 0.16), (0.4, 0.72, 0.08), (0.72, 0.28, 0.07)):
            d.ellipse([R_ * 2 * (cx - rr), R_ * 2 * (cy - rr), R_ * 2 * (cx + rr), R_ * 2 * (cy + rr)], fill=(160, 162, 170))
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).ellipse([0, 0, 2 * R_, 2 * R_], fill=255)
    shade = Image.new("RGBA", im.size, (0, 0, 20, 0)); sd = ImageDraw.Draw(shade)   # night side
    sd.ellipse([R_ * 0.7, R_ * 0.5, R_ * 2.9, R_ * 2.7], fill=(0, 0, 20, 140))
    im.alpha_composite(Image.composite(shade, Image.new("RGBA", im.size, (0, 0, 0, 0)), m))
    return im.resize((2 * r, 2 * r), Image.LANCZOS)


def draw_trip(fr, g, t):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    x0, y0, x1, y1 = 70, 150, 1010, 1160
    card(d, x0, y0, x1, y1, a)
    E, M = (240, 830), (840, 330)
    ctrl = (170, 300)
    def bz(u, flip=False):
        c = ctrl if not flip else (930, 860)
        return ((1 - u) ** 2 * E[0] + 2 * (1 - u) * u * c[0] + u * u * M[0], (1 - u) ** 2 * E[1] + 2 * (1 - u) * u * c[1] + u * u * M[1])
    k = ease((t - 0.2) / 0.8)
    for flip in (False, True):   # outbound (left arc) and return (right arc), dashed
        for i in range(0, 40, 2):
            u0, u1 = i / 40, (i + 1) / 40
            if u0 > k: break
            d.line([bz(u0, flip), bz(u1, flip)], fill=(255, 255, 255, int(150 * a)), width=6)
    e = planet("earth", 120); m = planet("moon", 70)
    G._paste(fr, e, E[0] - 120, E[1] - 120); G._paste(fr, m, M[0] - 70, M[1] - 70)
    txt(fr, (E[0], E[1] + 135), "EARTH", 44, PAPER, G.F_BLKI, "mt", a)
    txt(fr, (M[0], M[1] - 85), "MOON", 44, PAPER, G.F_BLKI, "mb", a)
    p = (t / 2.2) % 1.0   # dot: out on the left arc, back on the right arc
    u, flip = (p * 2, False) if p < 0.5 else (2 - p * 2, True)
    for j in range(8, -1, -1):   # trail
        uu = max(0.0, min(1.0, u - (0.025 * j if not flip else -0.025 * j)))
        x, y = bz(uu, flip); r = 20 - 2 * j
        d.ellipse([x - r, y - r, x + r, y + r], fill=Y + (int(255 * (1 - j / 9) * a),))
    txt(fr, (560, 540), g.get("label", "384,400 km"), 60, PAPER, G.F_XBI, "mm", a)
    lt = t - g.get("_lat", 1e9)
    if lt >= 0:
        sc = G.pop(lt / 0.25)
        G.put_text(fr, C1, (600, 1130), g.get("total", "768,800 km"), G.F_XBI, 104, Y, anchor="mb", scale=sc, stroke=3)


# ---------------------------------------------------------------- stopwatch / counter
def draw_stopwatch(fr, g, t):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3); k = ease(t / 1.4)
    cx, cy, r = g.get("c", (540, 470))[0], g.get("c", (540, 470))[1], 210
    d.ellipse([cx - r - 34, cy - r - 34, cx + r + 34, cy + r + 34], fill=INK + (int(225 * a),))
    d.rectangle([cx - 34, cy - r - 96, cx + 34, cy - r - 36], fill=PAPER + (int(255 * a),))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=PAPER + (int(255 * a),), width=12)
    for i in range(12):
        an = i / 12 * 2 * math.pi
        d.line([(cx + 0.82 * r * math.cos(an), cy + 0.82 * r * math.sin(an)), (cx + 0.94 * r * math.cos(an), cy + 0.94 * r * math.sin(an))],
               fill=PAPER + (int(255 * a),), width=6)
    sec = g["to"] * k; frac = (sec / g["to"]) if g["to"] else 0
    d.pieslice([cx - 0.78 * r, cy - 0.78 * r, cx + 0.78 * r, cy + 0.78 * r], -90, -90 + 360 * frac, fill=Y + (int(110 * a),))
    an = (sec % 60) / 60 * 2 * math.pi - math.pi / 2
    d.line([(cx, cy), (cx + 0.86 * r * math.cos(an), cy + 0.86 * r * math.sin(an))], fill=R, width=12)
    d.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=R)
    txt(fr, (cx, cy + r + 50), f"{int(sec // 60)}:{int(sec % 60):02d}", 120, Y, G.F_XBI, "mt", a, stroke=4)
    if g.get("label"): txt(fr, (cx, cy + r + 190), g["label"], 46, PAPER, G.F_BLKI, "mt", a)


def draw_counter(fr, g, t):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.25); k = ease(t / g.get("dur", 1.0))
    y = g.get("y", 820); c = G.col(g.get("col", "Y")); x0, x1 = 90, 990
    card(d, x0, y, x1, y + 250, a, c)
    v = g["to"] * k
    bump = 1 + 0.12 * max(0, 1 - abs(t - g.get("dur", 1.0)) / 0.15)
    if g.get("label"): txt(fr, (x0 + 40, y + 24), g["label"], 44, c, G.F_BLKI, alpha=a)
    nw, nh = G.put_text(fr, C1, (x0 + 40, y + 84), G.fmt_num(v, g.get("dec", 0)), G.F_XBI, 140, PAPER, alpha=a, scale=bump)
    if g.get("unit"): txt(fr, (x0 + 70 + nw, y + 150), g["unit"], 60, c, G.F_BLKI, alpha=a)


# ---------------------------------------------------------------- the math card
def draw_eq(fr, g, t):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    y = g.get("y", 200); n = len(g["lines"]); x0, x1 = 60, 1020
    card(d, x0, y, x1, y + 110 + n * 130, a)
    txt(fr, (x0 + 40, y + 26), g.get("title", "THE MATH"), 40, Y, G.F_BLKI, alpha=a)
    for i, (s, _) in enumerate(g["lines"]):
        tt = t - g["_at"][i]
        if tt < 0: continue
        nch = int(len(s) * min(1, tt / max(0.25, len(s) / 40)))
        last = i == n - 1
        fw, fh = txt(fr, (x0 + 40, y + 92 + i * 130), s[:nch], 76 if last else 62, Y if last else PAPER)
        if last and nch == len(s):
            kk = ease((tt - len(s) / 40) / 0.3)
            d.rectangle([x0 + 40, y + 92 + i * 130 + fh + 6, x0 + 40 + fw * kk, y + 92 + i * 130 + fh + 18], fill=R)


# ---------------------------------------------------------------- energy bars
def draw_bars(fr, g, t):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    y0 = g.get("y", 260); n = len(g["items"]); x0, x1 = 60, 1020
    card(d, x0, y0, x1, y0 + 80 + n * 230, a)
    txt(fr, (x0 + 40, y0 + 24), g.get("title", "ENERGY"), 40, Y, G.F_BLKI, alpha=a)
    vmax = max(it[1] for it in g["items"])
    for i, it in enumerate(g["items"]):
        lab, val, vs, c = it[:4]; c = G.col(c)
        tt = t - g["_at"][i]
        yy = y0 + 90 + i * 230
        if tt < 0: continue
        k = ease(tt / 0.8)
        txt(fr, (x0 + 40, yy), lab, 54, c, G.F_BLKI)
        d.rectangle([x0 + 40, yy + 80, x0 + 40 + 600, yy + 170], fill=(255, 255, 255, 30))
        d.rectangle([x0 + 40, yy + 80, x0 + 40 + 600 * val / vmax * k, yy + 170], fill=c)
        txt(fr, (x0 + 670, yy + 125), vs, 92, PAPER, G.F_XBI, "lm", min(1, tt / 0.3))


# ---------------------------------------------------------------- the Hiroshima grid
@lru_cache(maxsize=2)
def mushroom(s):
    k = 4; im = Image.new("RGBA", (s * k, s * k), (0, 0, 0, 0)); d = ImageDraw.Draw(im); S = s * k
    d.rectangle([S * 0.42, S * 0.42, S * 0.58, S * 0.86], fill=(255, 170, 60))
    d.ellipse([S * 0.12, S * 0.10, S * 0.88, S * 0.52], fill=(255, 120, 40))
    d.ellipse([S * 0.24, S * 0.16, S * 0.76, S * 0.40], fill=(255, 214, 90))
    d.ellipse([S * 0.18, S * 0.80, S * 0.82, S * 0.98], fill=(255, 120, 40))
    return im.resize((s, s), Image.LANCZOS)


@lru_cache(maxsize=2)
def grid(n, cols, s, gap):
    rows = math.ceil(n / cols); im = Image.new("RGBA", (cols * (s + gap), rows * (s + gap)), (0, 0, 0, 0)); m = mushroom(s)
    pos = []
    for i in range(n):
        x, y = (i % cols) * (s + gap), (i // cols) * (s + gap); im.alpha_composite(m, (x, y)); pos.append((x, y))
    return im, tuple(pos)


def draw_bombs(fr, g, t):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3); n = g["n"]
    cols, s, gap = 28, 30, 3
    im, pos = grid(n, cols, s, gap)
    x0 = (1080 - im.width) // 2; y0 = g.get("y", 250)
    card(d, x0 - 30, y0 - 150, x0 + im.width + 30, y0 + im.height + 30, a, R)
    dur = g.get("dur", 2.2); shown = int(n * ease(t / dur) if t < dur else n)
    if shown >= n: G._paste(fr, im, x0, y0)
    elif shown > 0:
        last = pos[shown - 1]
        full_rows = im.crop((0, 0, im.width, last[1]))
        G._paste(fr, full_rows, x0, y0)
        G._paste(fr, im.crop((0, last[1], last[0] + s + gap, last[1] + s + gap)), x0, y0 + last[1])
    bump = 1 + 0.15 * max(0, 1 - abs(t - dur) / 0.15)
    G.put_text(fr, C1, (x0, y0 - 130), f"{G.fmt_num(n * min(1, shown / n))}", G.F_XBI, 120, Y, alpha=a, scale=bump)
    txt(fr, (x0 + im.width, y0 - 70), g.get("label", "× HIROSHIMA"), 60, PAPER, G.F_BLKI, "rm", a)


# ---------------------------------------------------------------- stamp / chip
def draw_stamp(fr, g, t):
    g2 = dict(g); g2.setdefault("xy", (540, 640)); g2.setdefault("size", 120)
    G.draw_stamp(fr, g2, t, C1)


def draw_chip(fr, g, t):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.25)
    f = G.font(G.F_BLKI, 40); w = f.getlength(g["text"]); y = g.get("y", 1120); x = (1080 - w) / 2 - 30
    G.slant_box(d, C1, x, y, w + 60, 70, INK + (int(220 * a),))
    txt(fr, (540, y + 35), g["text"], 40, G.col(g.get("col", "Y")), G.F_BLKI, "mm", a)


DRAW = {k[5:]: v for k, v in globals().items() if k.startswith("draw_")}
SFX_OF = {"trip": "whoosh", "stopwatch": "roll", "counter": "roll", "eq": "tick", "bars": "whoosh", "bombs": "pops",
          "stamp": "stamp", "chip": "tick"}
