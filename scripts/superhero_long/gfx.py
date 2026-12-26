"""Motion graphics for the superhero long-video engine (Comic Capes). Pure PIL (system python3), drawn in a 1920x1080
coordinate space and scaled by S (S=0.5 for previews). Every element is a function draw_<kind>(fr, g, t, ctx) that draws
on the RGBA frame `fr` at time t seconds after the element starts. No AI images: all icons are drawn here."""
import math, random
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont

NOTO = "/usr/share/fonts/truetype/noto/"
F_BLK = NOTO + "NotoSansDisplay-CondensedBlack.ttf"
F_BLKI = NOTO + "NotoSansDisplay-CondensedBlackItalic.ttf"
F_XBI = NOTO + "NotoSansDisplay-ExtraCondensedBlackItalic.ttf"
F_BOLD = NOTO + "NotoSansDisplay-CondensedBold.ttf"
F_MONO = NOTO + "NotoMono-Regular.ttf"

INK = (10, 12, 22); NAVY = (16, 22, 42); PAPER = (250, 247, 240)
COL = {"Y": (255, 214, 0), "R": (236, 40, 46), "G": (60, 220, 120), "O": (255, 150, 30), "W": PAPER, "K": INK,
       "B": (70, 190, 255)}
W0, H0 = 1920, 1080


def _safe(fn):
    def wrap(self, xy, *a, **k):
        try:
            if len(xy) == 4 and all(isinstance(v, (int, float)) for v in xy): x0, y0, x1, y1 = xy
            else: (x0, y0), (x1, y1) = xy
        except (TypeError, ValueError):
            return fn(self, xy, *a, **k)
        if x1 - x0 < 1 or y1 - y0 < 1: return None
        return fn(self, [x0, y0, x1, y1], *a, **k)
    return wrap


for _n in ("ellipse", "rectangle", "rounded_rectangle"):
    setattr(ImageDraw.ImageDraw, _n, _safe(getattr(ImageDraw.ImageDraw, _n)))


def col(c): return COL.get(c, c) if isinstance(c, str) else c
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def ease_io(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def pop(x):  # 0 -> overshoot -> 1
    x = max(0.0, min(1.0, x)); return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2 if x < 1 else 1.0
def lerp(a, b, k): return a + (b - a) * k


@lru_cache(maxsize=256)
def font(path, size): return ImageFont.truetype(path, max(6, int(size)))


class Ctx:
    def __init__(self, S, dur, words=None):
        self.S = S; self.dur = dur; self.words = words or []

    def p(self, v): return int(round(v * self.S))
    def f(self, path, size): return font(path, size * self.S)


# ---------------------------------------------------------------- text helpers
FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
FB_CHARS = set("≈×½²³⁶¹⁰⁹⁸⁷⁵⁴πρ→≥≤−√∙")


def _runs(txt):
    out = []
    for ch in txt:
        fb = ch in FB_CHARS
        if out and out[-1][1] == fb: out[-1][0] += ch
        else: out.append([ch, fb])
    return out


@lru_cache(maxsize=512)
def text_img(txt, path, size, fill, stroke=0, stroke_fill=(0, 0, 0), shear=0.0):
    if any(ch in FB_CHARS for ch in txt):  # mixed fonts: draw runs on a common baseline
        runs = [(r, font(FALLBACK, size * 0.92) if fb else font(path, size)) for r, fb in _runs(txt)]
        wsum = int(sum(f.getlength(r) for r, f in runs)) + 8 + 2 * stroke
        asc = max(f.getmetrics()[0] for _, f in runs); desc = max(f.getmetrics()[1] for _, f in runs)
        pad = int(abs(shear) * (asc + desc)) + 2
        im = Image.new("RGBA", (wsum + pad, asc + desc + 4 + 2 * stroke), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        x = 2 + stroke + (pad if shear > 0 else 0)
        for r, f in runs:
            d.text((x, asc + 2 + stroke), r, font=f, fill=fill, anchor="ls", stroke_width=stroke, stroke_fill=stroke_fill)
            x += f.getlength(r)
        bb = im.getbbox() or (0, 0, 1, 1); im = im.crop((0, max(0, bb[1] - 2), im.width, min(im.height, bb[3] + 2)))
        if shear:
            im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * im.height if shear > 0 else 0, 0, 1, 0), Image.BICUBIC)
        return im
    fnt = font(path, size)
    l, t, r, b = fnt.getbbox(txt, stroke_width=stroke)
    w, h = r - l + 4, b - t + 4
    pad = int(abs(shear) * h) + 2
    im = Image.new("RGBA", (w + pad, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - l + (pad if shear > 0 else 0), 2 - t), txt, font=fnt, fill=fill,
                            stroke_width=stroke, stroke_fill=stroke_fill)
    if shear:
        im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * h if shear > 0 else 0, 0, 1, 0), Image.BICUBIC)
    return im


def put_text(fr, ctx, xy, txt, path=F_BLK, size=60, fill=PAPER, anchor="lt", stroke=0, shear=0.0, alpha=1.0, scale=1.0):
    im = text_img(txt, path, int(size * ctx.S * scale), tuple(fill) + ((255,) if len(fill) == 3 else ()),
                  int(stroke * ctx.S), (0, 0, 0), shear)
    if alpha < 1:
        a = im.getchannel("A").point(lambda v: int(v * alpha)); im = im.copy(); im.putalpha(a)
    x, y = ctx.p(xy[0]), ctx.p(xy[1])
    if anchor[0] == "m": x -= im.width // 2
    elif anchor[0] == "r": x -= im.width
    if anchor[1] == "m": y -= im.height // 2
    elif anchor[1] == "b": y -= im.height
    _paste(fr, im, x, y)
    return im.width / ctx.S, im.height / ctx.S


def _paste(fr, im, x, y):
    # alpha_composite needs non-negative offsets: crop the sprite instead
    if x <= -im.width or y <= -im.height: return
    if x < 0 or y < 0:
        im = im.crop((max(0, -x), max(0, -y), im.width, im.height)); x, y = max(0, x), max(0, y)
    if x >= fr.width or y >= fr.height: return
    if x + im.width > fr.width or y + im.height > fr.height:
        im = im.crop((0, 0, min(im.width, fr.width - x), min(im.height, fr.height - y)))
    fr.paste(im, (x, y), im)


def text_w(ctx, txt, path, size):
    l, t, r, b = font(path, size * ctx.S).getbbox(txt); return (r - l) / ctx.S


def poly(d, ctx, pts, fill=None, outline=None, width=0):
    d.polygon([(ctx.p(x), ctx.p(y)) for x, y in pts], fill=fill, outline=outline, width=ctx.p(width) if width else 0)


def rect(d, ctx, x0, y0, x1, y1, fill=None, outline=None, width=0, r=0):
    box = [ctx.p(x0), ctx.p(y0), ctx.p(x1), ctx.p(y1)]
    if box[2] <= box[0] or box[3] <= box[1]: return
    if r: d.rounded_rectangle(box, ctx.p(r), fill=fill, outline=outline, width=ctx.p(width) if width else 0)
    else: d.rectangle(box, fill=fill, outline=outline, width=ctx.p(width) if width else 0)


def slant_box(d, ctx, x, y, w, h, fill, k=0.22, outline=None, width=0):
    s = h * k
    poly(d, ctx, [(x + s, y), (x + w + s, y), (x + w, y + h), (x, y + h)], fill=fill, outline=outline, width=width)


def fmt_num(v, dec=0):
    return f"{v:,.{dec}f}"


# ---------------------------------------------------------------- backgrounds
@lru_cache(maxsize=4)
def dark_bg(S):
    W, H = int(W0 * S), int(H0 * S)
    im = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(im)
    for y in range(0, H, 2):  # vertical gradient
        k = y / H; c = tuple(int(lerp(a, b, k)) for a, b in zip((22, 30, 58), INK)); d.line([(0, y), (W, y)], fill=c, width=2)
    step = max(6, int(22 * S))
    for yy in range(0, H + step, step):  # halftone dots, stronger at the bottom-right
        for xx in range(0, W + step, step):
            k = (xx / W + yy / H) / 2; r = (0.6 + 2.6 * k) * S * 2.2
            d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(30, 40, 72))
    for i in range(-H, W, int(160 * S)):  # faint diagonal speed lines
        d.line([(i, H), (i + H * 0.6, 0)], fill=(26, 34, 62), width=max(1, int(3 * S)))
    return im


# ---------------------------------------------------------------- persistent chips / tags
def draw_tag(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = ease(t / 0.3)
    txt = g["text"]; c = col(g.get("col", "Y"))
    w = text_w(ctx, txt, F_BLKI, 34) + 44
    x = lerp(-w - 40, 54, k); y = 48
    slant_box(d, ctx, x, y, w, 58, c)
    put_text(fr, ctx, (x + 24, y + 9), txt, F_BLKI, 34, INK)


def draw_estimate(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    x, y = 1640, 990
    slant_box(d, ctx, x, y, 200, 44, COL["Y"] + (int(230 * a),))
    put_text(fr, ctx, (x + 18, y + 6), "ESTIMATE", F_BLKI, 28, INK, alpha=a)


def draw_note(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.4)
    txt = g["text"]; w = text_w(ctx, txt, F_BOLD, 30) + 70
    rect(d, ctx, 54, 1000, 54 + w, 1050, fill=(0, 0, 0, int(170 * a)))
    rect(d, ctx, 54, 1000, 62, 1050, fill=COL["Y"] + (int(255 * a),))
    put_text(fr, ctx, (80, 1008), txt, F_BOLD, 30, PAPER, alpha=a)


def draw_flash(fr, g, t, ctx):
    a = max(0.0, 1 - t / 0.2) * g.get("a", 0.85)
    if a > 0:
        ImageDraw.Draw(fr, "RGBA").rectangle([0, 0, fr.width, fr.height], fill=(255, 255, 255, int(255 * a)))


def draw_ring(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); x, y = g["c"]; r = g.get("r", 120) * (1 + 0.08 * math.sin(t * 7)) * pop(t / 0.35)
    c = col(g.get("col", "R"))
    for k, a in ((10, 255), (18, 90)):
        d.ellipse([ctx.p(x - r), ctx.p(y - r), ctx.p(x + r), ctx.p(y + r)], outline=c + (a,), width=ctx.p(k))


# ---------------------------------------------------------------- big cards
def draw_chapter(fr, g, t, ctx):
    dur = g.get("dur", 2.2)
    if t > dur: return
    d = ImageDraw.Draw(fr, "RGBA")
    kin, kout = ease(t / 0.35), ease((t - dur + 0.3) / 0.3) if t > dur - 0.3 else 0
    d.rectangle([0, 0, fr.width, fr.height], fill=(0, 0, 0, int(150 * kin * (1 - kout))))
    y = 380 - 600 * kout
    bx = lerp(-1400, 0, kin)
    poly(d, ctx, [(bx, y), (bx + 1500, y), (bx + 1420, y + 320), (bx, y + 320)], fill=INK + (235,))
    poly(d, ctx, [(bx, y + 300), (bx + 1426, y + 300), (bx + 1420, y + 320), (bx, y + 320)], fill=COL["R"])
    put_text(fr, ctx, (bx + 110, y + 30), g["num"], F_XBI, 250, COL["Y"])
    put_text(fr, ctx, (bx + 420, y + 70), "CHAPTER " + g["num"], F_BLKI, 44, COL["R"])
    put_text(fr, ctx, (bx + 420, y + 120), g["title"], F_XBI, 130, PAPER)
    if t < 0.12: draw_flash(fr, {"a": 0.9}, t, ctx)


def _card(fr, t, ctx, small, big, c1, c2, hold=2.0):
    """Big label card in the middle-left; after `hold` s it shrinks into a chip at the top-right."""
    d = ImageDraw.Draw(fr, "RGBA")
    if t < hold:
        k = pop(t / 0.3); x = 110; y = 640
        w = max(text_w(ctx, big, F_XBI, 110), 300) + 80
        slant_box(d, ctx, x, y - 70 * k, 260, 64 * k, c1)
        put_text(fr, ctx, (x + 26, y - 64 * k), small, F_BLKI, 40 * k, INK if c1 == COL["Y"] else PAPER)
        slant_box(d, ctx, x, y, w * k, 150 * k, INK + (235,))
        put_text(fr, ctx, (x + 40, y + 10), big, F_XBI, 110 * k, c2)
    else:
        k = ease((t - hold) / 0.3)
        txt = f"{small} · {big}"; w = text_w(ctx, txt, F_BLKI, 30) + 40
        x = lerp(1960, 1866 - w, k); y = 52
        slant_box(d, ctx, x, y, w, 52, INK + (220,), outline=c1, width=3)
        put_text(fr, ctx, (x + 22, y + 8), txt, F_BLKI, 30, c2)


def draw_testcard(fr, g, t, ctx): _card(fr, t, ctx, f"TEST {g['n']}", g["title"], COL["Y"], COL["Y"])
def draw_problem(fr, g, t, ctx): _card(fr, t, ctx, f"PROBLEM {g['n']:02d}", g["title"], COL["R"], PAPER)
def draw_exhibit(fr, g, t, ctx): _card(fr, t, ctx, f"EXHIBIT {g['n']}", g["title"], COL["Y"], PAPER, hold=2.4)


def draw_logo(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = pop(t / 0.4)
    cx, cy = 960, 420 if not g.get("top") else 180
    w = 1240 * k
    slant_box(d, ctx, cx - w / 2, cy - 110 * k, w, 220 * k, INK + (240,), outline=COL["Y"], width=6)
    put_text(fr, ctx, (cx - 110, cy), "POWER PROBLEM", F_XBI, 150 * k, PAPER, anchor="mm")
    r = 88 * k
    d.ellipse([ctx.p(cx + 470 - r), ctx.p(cy - r), ctx.p(cx + 470 + r), ctx.p(cy + r)], fill=COL["R"])
    put_text(fr, ctx, (cx + 470, cy), "#1", F_XBI, 110 * k, PAPER, anchor="mm")
    put_text(fr, ctx, (cx, cy + 160), "WE MEASURE THE SHOW", F_BLKI, 46, COL["Y"], anchor="mm", alpha=ease((t - 0.4) / 0.4))


def draw_stamp(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = 1 + 1.4 * (1 - ease(t / 0.16))
    c = col(g.get("col", "R")); txt = g["text"]; a = min(1, t / 0.08)
    size = g.get("size", 130)
    im = text_img(txt, F_XBI, int(size * ctx.S * k), c + (255,))
    pad = int(30 * ctx.S * k)
    box = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    bd = ImageDraw.Draw(box); bw = max(3, int(10 * ctx.S * k))
    bd.rectangle([bw // 2, bw // 2, box.width - bw // 2, box.height - bw // 2], fill=INK + (200,), outline=c + (255,), width=bw)
    box.alpha_composite(im, (pad, pad)); box = box.rotate(g.get("rot", -6), expand=True, resample=Image.BICUBIC)
    if a < 1: box.putalpha(box.getchannel("A").point(lambda v: int(v * a)))
    x, y = g.get("xy", (960, 560))
    _paste(fr, box, ctx.p(x) - box.width // 2, ctx.p(y) - box.height // 2)


def draw_verdict(fr, g, t, ctx):
    g2 = dict(g); g2.setdefault("xy", (1450, 760)); g2.setdefault("size", 96); g2.setdefault("rot", -8)
    draw_stamp(fr, g2, t, ctx)


# ---------------------------------------------------------------- numbers
def panel_pos(pos):
    return {"left": (90, 300, 820), "right": (1040, 300, 820), "center": (560, 330, 800), "bottom": (560, 760, 800),
            "top": (560, 160, 800)}[pos]


def draw_counter(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = ease(t / 1.0); a = ease(t / 0.25)
    x, y, w = panel_pos(g.get("pos", "center")); c = col(g.get("col", "Y"))
    v = g["to"] * k; dec = g.get("dec", 0)
    num = g.get("prefix", "") + fmt_num(v, dec)
    bump = 1 + 0.12 * max(0, 1 - abs(t - 1.0) / 0.15) if t > 0.85 else 1
    slant_box(d, ctx, x, y, w, 230, INK + (int(215 * a),))
    rect(d, ctx, x, y, x + 12, y + 230, fill=c)
    if g.get("label"): put_text(fr, ctx, (x + 50, y + 22), g["label"], F_BLKI, 38, c, alpha=a)
    nw, nh = put_text(fr, ctx, (x + 48, y + 70), num, F_XBI, 130 * bump, PAPER, alpha=a)
    if g.get("unit"): put_text(fr, ctx, (x + 70 + nw, y + 128), g["unit"], F_BLKI, 52, c, alpha=a)


def draw_stats(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); x0, y0 = 240, 270
    rect(d, ctx, x0 - 60, y0 - 90, 1700, y0 + 560, fill=INK + (200,))
    put_text(fr, ctx, (x0, y0 - 70), "GDA TRAINING REPORT · 90 DAYS", F_BLKI, 40, COL["Y"])
    for i, (lab, val, at) in enumerate(g["items"]):
        y = y0 + 40 + i * 170
        tt = t - g["_at"][i]
        put_text(fr, ctx, (x0, y), lab, F_BLKI, 54, PAPER)
        rect(d, ctx, x0 + 380, y + 10, x0 + 380 + 960, y + 70, fill=(255, 255, 255, 30))
        if tt < 0: continue
        k = ease(tt / 0.8); frac = min(1.0, val / 140.0) * k
        c = COL["R"] if val > 100 else COL["Y"]
        rect(d, ctx, x0 + 380, y + 10, x0 + 380 + 960 * frac, y + 70, fill=c)
        put_text(fr, ctx, (x0 + 400 + 960 * frac, y + 2), f"+{int(val * k)}%", F_XBI, 72, c)


def draw_eq(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    x = 1010 if g.get("pos", "right") == "right" else 80
    y = g.get("y", 300); w = 830; n = len(g["lines"])
    rect(d, ctx, x, y, x + w, y + 90 + n * 110, fill=INK + (int(225 * a),))
    rect(d, ctx, x, y, x + 10, y + 90 + n * 110, fill=COL["Y"] + (int(255 * a),))
    put_text(fr, ctx, (x + 40, y + 20), "THE MATH", F_BLKI, 32, COL["Y"], alpha=a)
    for i, (txt, at) in enumerate(g["lines"]):
        tt = t - g["_at"][i]
        if tt < 0: continue
        nch = int(len(txt) * min(1, tt / max(0.25, len(txt) / 45)))
        last = i == n - 1
        fw, fh = put_text(fr, ctx, (x + 40, y + 70 + i * 110), txt[:nch], F_BLK, 62 if last else 52,
                          COL["Y"] if last else PAPER)
        if last and nch == len(txt):
            k = ease((tt - len(txt) / 45) / 0.3)
            rect(d, ctx, x + 40, y + 70 + i * 110 + fh + 2, x + 40 + fw * k, y + 70 + i * 110 + fh + 12, fill=COL["R"])


def draw_bars2(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA")
    base = 900; maxh = 560; scale = maxh / 100
    for i, spec in enumerate((g["a"], g["b"])):
        lab, val, unit = spec[:3]; tt = t - (g["_bat"] if i else 0)
        x = 560 + i * 520; c = COL["R"] if i == 0 else COL["Y"]
        put_text(fr, ctx, (x + 150, base + 20), lab, F_BLKI, 44, PAPER, anchor="mt")
        if tt < 0: continue
        k = ease(tt / 0.9); h = val * scale * k
        rect(d, ctx, x, base - h, x + 300, base, fill=c)
        put_text(fr, ctx, (x + 150, base - h - 20), f"{val * k:.0f} {unit}", F_XBI, 88, c, anchor="mb")
    rect(d, ctx, 480, base, 1440, base + 8, fill=PAPER)


def draw_versus(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    x, y = 1010, 640
    rect(d, ctx, x, y, x + 830, y + 330, fill=INK + (int(225 * a),))
    for i, (lab, val, c, num) in enumerate(((g["a"], g["av"], COL["Y"], 17.7), (g["b"], g["bv"], COL["R"], 15.0))):
        yy = y + 40 + i * 140; k = ease((t - 0.2 * i) / 0.8)
        put_text(fr, ctx, (x + 40, yy), lab, F_BLKI, 40, c, alpha=a)
        rect(d, ctx, x + 40, yy + 56, x + 40 + 600 * num / 17.7 * k, yy + 106, fill=c)
        put_text(fr, ctx, (x + 660, yy + 50), val, F_XBI, 60, PAPER, alpha=k)


def draw_shrink(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = ease((t - 0.4) / 1.2)
    x, y, w = 160, 330, 1600
    put_text(fr, ctx, (x, y - 80), g["label"], F_BLKI, 48, COL["Y"])
    rect(d, ctx, x, y, x + w, y + 90, fill=(255, 255, 255, 40))
    rect(d, ctx, x, y, x + w * lerp(1, 0.01, k), y + 90, fill=COL["Y"])
    put_text(fr, ctx, (x + w, y + 110), g["from"], F_XBI, 56, PAPER, anchor="rt", alpha=1 - k)
    put_text(fr, ctx, (x, y + 110), g["to"], F_XBI, 76, COL["Y"], alpha=k)


# ---------------------------------------------------------------- icons (drawn, not AI)
def icon(d, ctx, kind, x, y, s, c=PAPER, clip=1.0):
    """Draw one icon with its bottom-left at (x, y), height s (base px). clip<1 draws only the left part."""
    P = lambda pts: [(ctx.p(x + px * s), ctx.p(y - py * s)) for px, py in pts]
    if kind == "saturn":  # Saturn V silhouette, 1 unit tall, 0.14 wide
        w = 0.13
        d.polygon(P([(0.01, 0), (w - 0.01, 0), (w - 0.01, 0.62), (w * 0.8, 0.7), (w * 0.8, 0.86), (w / 2, 1.0),
                     (w * 0.2, 0.86), (w * 0.2, 0.7), (0.01, 0.62)]), fill=c)
        d.polygon(P([(-0.03, 0), (0.02, 0), (0.02, 0.1)]), fill=c); d.polygon(P([(w + 0.03, 0), (w - 0.02, 0), (w - 0.02, 0.1)]), fill=c)
        for yy in (0.18, 0.36, 0.5):
            (ax, ay), (bx, by) = P([(0.01, yy + 0.03), (w - 0.01, yy)])
            d.rectangle([ax, ay, bx, by], fill=INK)
        return w + 0.06
    if kind == "person":
        d.ellipse([ctx.p(x + 0.18 * s), ctx.p(y - 1.0 * s), ctx.p(x + 0.42 * s), ctx.p(y - 0.76 * s)], fill=c)
        d.polygon(P([(0.08, 0), (0.24, 0), (0.3, 0.3), (0.36, 0), (0.52, 0), (0.5, 0.72), (0.1, 0.72)]), fill=c)
        return 0.6
    if kind == "car":  # subway car, 1 unit tall, 3 wide
        d.rounded_rectangle([ctx.p(x), ctx.p(y - s), ctx.p(x + 3 * s * clip), ctx.p(y)], ctx.p(0.12 * s), fill=c)
        for i in range(5):
            wx = 0.25 + i * 0.55
            if wx + 0.35 <= 3 * clip:
                d.rectangle([ctx.p(x + wx * s), ctx.p(y - 0.8 * s), ctx.p(x + (wx + 0.35) * s), ctx.p(y - 0.45 * s)], fill=INK)
        return 3.15
    return 1.0


def draw_icons(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); n = g["n"]; dur = g.get("dur", 1.2); kind = g["kind"]
    shown = n * ease(t / dur) if dur > 0 else n
    pos = g.get("pos", "right")
    if kind == "car":
        s = 46; x0, y0, gap = 110, 200, 3.15 * s
        rect(d, ctx, x0 - 30, y0 - s - 40, 1860, y0 + 40, fill=INK + (200,))
        for i in range(int(math.ceil(shown))):
            icon(d, ctx, "car", x0 + i * gap, y0, s, COL["Y"], clip=min(1, shown - i))
        put_text(fr, ctx, (1840, y0 - s - 20), g.get("label", ""), F_XBI, 70, PAPER, anchor="rt")
        return
    big = g.get("big"); s = 480 if big else 420
    x0 = 1080 if pos == "right" else 120; y0 = 900
    a = ease(t / 0.3)
    rect(d, ctx, x0 - 40, y0 - s - 60, x0 + 790, y0 + 110, fill=INK + (int(200 * a),))
    step = (0.19 if kind == "saturn" else 0.7) * s
    for i in range(int(math.ceil(shown))):
        frac = min(1.0, shown - i)
        if frac < 1:  # partial rocket: draw it fully, then cover the missing top part
            icon(d, ctx, kind, x0 + i * step, y0, s, COL["Y"])
            rect(d, ctx, x0 + i * step - 10, y0 - s - 10, x0 + i * step + step, y0 - s * frac, fill=INK + (235,))
        else:
            icon(d, ctx, kind, x0 + i * step, y0, s, COL["Y"])
    put_text(fr, ctx, (x0, y0 + 20), g.get("label", ""), F_XBI, 60, PAPER, alpha=a)


def draw_crowd(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA")
    k = ease(t / 3.0); v = int(1 + (g["to"] - 1) * (k ** 3))
    cols, rows = 36, 12; total = cols * rows
    shown = int(1 + (total - 1) * min(1, (t / 2.2) ** 2))
    x0, y0, sx, sy = 930, 150, 26, 46
    for i in range(shown):
        cx, cy = i % cols, i // cols
        icon(d, ctx, "person", x0 + cx * sx, y0 + cy * sy + 40, 40, COL["R"] if i else COL["Y"])
    put_text(fr, ctx, (900, 780), fmt_num(v), F_XBI, 150, PAPER)
    put_text(fr, ctx, (906, 950), g.get("label", ""), F_BLKI, 44, COL["R"])


# ---------------------------------------------------------------- gauges
def draw_thermo(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = ease(t / 1.3); a = ease(t / 0.3)
    x = 1560 if g.get("pos", "right") == "right" else 220; top, bot = 200, 820
    rect(d, ctx, x - 140, top - 60, x + 300, bot + 160, fill=INK + (int(210 * a),))
    rect(d, ctx, x, top, x + 70, bot, fill=(255, 255, 255, 50), r=35)
    h = (bot - top - 20) * k * min(1, g["to"] / 1200)
    rect(d, ctx, x + 12, bot - h, x + 58, bot - 10, fill=COL["R"], r=23)
    d.ellipse([ctx.p(x - 25), ctx.p(bot - 30), ctx.p(x + 95), ctx.p(bot + 90)], fill=COL["R"])
    for i in range(0, 1201, 300):
        yy = bot - (bot - top - 20) * i / 1200
        rect(d, ctx, x + 80, yy - 2, x + 110, yy + 2, fill=PAPER)
        put_text(fr, ctx, (x + 120, yy), f"{i}", F_BOLD, 28, PAPER, anchor="lm", alpha=a)
    put_text(fr, ctx, (x + 35, bot + 120), f"{int(g['to'] * k):,} °C", F_XBI, 70, COL["R"], anchor="mm")


def draw_stopwatch(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = ease(t / 1.6); a = ease(t / 0.3)
    cx = 1560 if g.get("pos", "right") == "right" else 360; cy, r = 470, 210
    d.ellipse([ctx.p(cx - r - 30), ctx.p(cy - r - 30), ctx.p(cx + r + 30), ctx.p(cy + r + 30)], fill=INK + (int(220 * a),))
    d.ellipse([ctx.p(cx - r), ctx.p(cy - r), ctx.p(cx + r), ctx.p(cy + r)], outline=PAPER + (int(255 * a),), width=ctx.p(10))
    rect(d, ctx, cx - 30, cy - r - 70, cx + 30, cy - r - 30, fill=PAPER + (int(255 * a),))
    sec = g["to"] * k
    ang = (sec % 60) / 60 * 2 * math.pi - math.pi / 2
    d.line([(ctx.p(cx), ctx.p(cy)), (ctx.p(cx + 0.85 * r * math.cos(ang)), ctx.p(cy + 0.85 * r * math.sin(ang)))],
           fill=COL["R"], width=ctx.p(10))
    d.ellipse([ctx.p(cx - 16), ctx.p(cy - 16), ctx.p(cx + 16), ctx.p(cy + 16)], fill=COL["R"])
    put_text(fr, ctx, (cx, cy + r + 90), f"{int(sec // 60)}:{int(sec % 60):02d}", F_XBI, 110, COL["Y"], anchor="mm", alpha=a)


def draw_ruler(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = ease(t / 0.7)
    x0, x1, y = g["x0"], g["x1"], g["y"]; xe = lerp(x0, x1, k)
    for off, c, w in ((4, (0, 0, 0, 160), 14), (0, COL["Y"], 8)):
        d.line([(ctx.p(x0), ctx.p(y + off)), (ctx.p(xe), ctx.p(y + off))], fill=c, width=ctx.p(w))
    for i in range(0, 11):
        xx = x0 + (x1 - x0) * i / 10
        if xx <= xe: rect(d, ctx, xx - 3, y - (30 if i % 5 == 0 else 16), xx + 3, y + 16, fill=COL["Y"])
    if k > 0.6: put_text(fr, ctx, ((x0 + x1) / 2, y + 30), g["label"], F_XBI, 84, COL["Y"], anchor="mt", stroke=4)


def draw_distance(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    y = 860; ex, mx = 260, 1660
    rect(d, ctx, 120, y - 170, 1800, y + 150, fill=INK + (int(200 * a),))
    d.ellipse([ctx.p(ex - 90), ctx.p(y - 90), ctx.p(ex + 90), ctx.p(y + 90)], fill=(60, 130, 230))
    d.ellipse([ctx.p(mx - 40), ctx.p(y - 40), ctx.p(mx + 40), ctx.p(y + 40)], fill=(200, 200, 205))
    for xx in range(ex + 110, mx - 50, 40): rect(d, ctx, xx, y - 3, xx + 20, y + 3, fill=(255, 255, 255, 120))
    p = (t / 2.4) % 2; p = p if p <= 1 else 2 - p
    mxp = lerp(ex + 100, mx - 50, ease_io(p))
    d.ellipse([ctx.p(mxp - 18), ctx.p(y - 18), ctx.p(mxp + 18), ctx.p(y + 18)], fill=COL["Y"])
    put_text(fr, ctx, (960, y - 150), g["label"], F_XBI, 70, PAPER, anchor="mt", alpha=a)
    put_text(fr, ctx, (ex, y + 100), "EARTH", F_BLKI, 32, PAPER, anchor="mt", alpha=a)
    put_text(fr, ctx, (mx, y + 60), "MOON", F_BLKI, 32, PAPER, anchor="mt", alpha=a)


def draw_earth(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.5)
    cx, cy, R = 520, 1500, 1100
    for rr, c in ((R, (110, 80, 50)), (R - 70, (200, 90, 30)), (R - 330, (240, 140, 40)), (R - 600, (255, 210, 90))):
        d.ellipse([ctx.p(cx - rr), ctx.p(cy - rr), ctx.p(cx + rr), ctx.p(cy + rr)], fill=c + (int(255 * a),))
    yd = cy - R + 220
    k = ease((t - 0.5) / 0.8)
    d.line([(ctx.p(cx), ctx.p(cy - R - 40)), (ctx.p(cx), ctx.p(lerp(cy - R - 40, yd, k)))], fill=COL["Y"], width=ctx.p(8))
    if k > 0.9:
        d.ellipse([ctx.p(cx - 20), ctx.p(yd - 20), ctx.p(cx + 20), ctx.p(yd + 20)], fill=COL["Y"])
        put_text(fr, ctx, (cx + 50, yd - 70), g["depth"], F_XBI, 80, PAPER, stroke=4)
        put_text(fr, ctx, (cx + 50, yd + 20), g["label"], F_BLKI, 48, COL["Y"], stroke=3)
    put_text(fr, ctx, (90, 120), "CRUST → UPPER MANTLE", F_BLKI, 40, PAPER, alpha=a)


# ---------------------------------------------------------------- the Scale (series signature)
def draw_scale(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA")
    kf = g["_tilt"]; ang = kf[0][1]
    for (t0, a0), (t1, a1) in zip(kf, kf[1:]):
        if t >= t1: ang = a1
        elif t >= t0: ang = lerp(a0, a1, ease_io((t - t0) / 0.6)) if t - t0 < 0.6 else a1; break
    else:
        if t >= kf[-1][0]: ang = kf[-1][1]
    wob = 1.2 * math.sin(t * 2.2) * math.exp(-0.3 * t)
    ang = math.radians(-(ang + wob))  # positive tilt = left side down
    cx, cy, L = 960, 360, 560
    poly(d, ctx, [(cx, cy), (cx - 110, 980), (cx + 110, 980)], fill=(40, 50, 80))
    rect(d, ctx, cx - 260, 970, cx + 260, 1000, fill=(40, 50, 80))
    dx, dy = L * math.cos(ang), L * math.sin(ang)
    lx, ly, rx, ry = cx - dx, cy - dy, cx + dx, cy + dy
    d.line([(ctx.p(lx), ctx.p(ly)), (ctx.p(rx), ctx.p(ry))], fill=PAPER, width=ctx.p(18))
    d.ellipse([ctx.p(cx - 26), ctx.p(cy - 26), ctx.p(cx + 26), ctx.p(cy + 26)], fill=COL["Y"])
    for side, (px, py), c, items, ats in ((0, (lx, ly), COL["Y"], g.get("left", []), g["_lat"]),
                                          (1, (rx, ry), COL["R"], g.get("right", []), g["_rat"])):
        pan_y = py + 300
        d.line([(ctx.p(px), ctx.p(py)), (ctx.p(px - 200), ctx.p(pan_y))], fill=(200, 200, 210), width=ctx.p(4))
        d.line([(ctx.p(px), ctx.p(py)), (ctx.p(px + 200), ctx.p(pan_y))], fill=(200, 200, 210), width=ctx.p(4))
        poly(d, ctx, [(px - 240, pan_y), (px + 240, pan_y), (px + 190, pan_y + 40), (px - 190, pan_y + 40)], fill=c)
        n = 0
        for (txt, _), at in zip(items, ats):
            tt = t - at
            if tt < 0: continue
            k = pop(tt / 0.3); yy = pan_y - 8 - (n + 1) * 66 * k
            w = text_w(ctx, txt, F_BLKI, 40) + 40
            slant_box(d, ctx, px - w / 2, yy, w, 58, INK + (240,), outline=c, width=4)
            put_text(fr, ctx, (px - w / 2 + 22, yy + 7), txt, F_BLKI, 40, c)
            n += 1
    put_text(fr, ctx, (cx, 90), "THE SCALE", F_XBI, 70, PAPER, anchor="mt", alpha=ease(t / 0.4))


def draw_scale_intro(fr, g, t, ctx):
    g2 = {"left": [], "right": [], "_lat": [], "_rat": [], "_tilt": [[0, 0]]}
    k = ease(t / 0.5)
    tmp = Image.new("RGBA", fr.size, (0, 0, 0, 0)); draw_scale(tmp, g2, t, ctx)
    if k < 1: tmp.putalpha(tmp.getchannel("A").point(lambda v: int(v * k)))
    fr.paste(tmp, (0, 0), tmp)


# ---------------------------------------------------------------- recap / score / rule / question / quotes
def draw_recap(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA")
    for i, (txt, _) in enumerate(g["items"]):
        tt = t - g["_at"][i]
        if tt < 0: continue
        k = pop(tt / 0.3); x = 140 + i * 580; y = 760
        slant_box(d, ctx, x, y, 520 * k, 170, INK + (235,), outline=COL["Y"], width=5)
        put_text(fr, ctx, (x + 40, y + 30), txt, F_XBI, 96 * k, COL["Y"])


def draw_score(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    put_text(fr, ctx, (960, 70), "THE SCOREBOARD", F_XBI, 90, PAPER, anchor="mt", alpha=a)
    for ci, (head, c, items) in enumerate(g["cols"]):
        x = 90 + ci * 600; c = col(c)
        slant_box(d, ctx, x, 220, 540, 90, c + (int(255 * a),))
        put_text(fr, ctx, (x + 30, 232), head, F_XBI, 60, INK, alpha=a)
        for ii, (txt, _) in enumerate(items):
            tt = t - g["_at"][ci][ii]
            if tt < 0: continue
            k = ease(tt / 0.3)
            rect(d, ctx, x, 340 + ii * 120, x + 540, 440 + ii * 120, fill=INK + (int(230 * k),), outline=c, width=3)
            put_text(fr, ctx, (x + 26, 362 + ii * 120), txt, F_BLKI, 46, PAPER, alpha=k)


def draw_rule(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    put_text(fr, ctx, (960, 250), "POWER IS MEASURED IN…", F_BLKI, 64, PAPER, anchor="mt", alpha=a)
    w, h = put_text(fr, ctx, (960, 420), g["a"], F_XBI, 170, (180, 180, 190), anchor="mt", alpha=a)
    k = ease((t - 0.3) / 0.4)
    d.line([(ctx.p(960 - w / 2 - 20), ctx.p(520)), (ctx.p(960 - w / 2 - 20 + (w + 40) * k), ctx.p(500))], fill=COL["R"], width=ctx.p(22))
    tb = t - g["_bat"]
    if tb >= 0: draw_stamp(fr, {"text": g["b"], "col": "Y", "xy": (960, 820), "size": 150}, tb, ctx)


def draw_question(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = pop(t / 0.35)
    put_text(fr, ctx, (960, 700), g["text"], F_XBI, 90 * k, COL["Y"], anchor="mt", stroke=5)
    for i, o in enumerate(g["opts"]):
        tt = t - 0.5 - 0.25 * i
        if tt < 0: continue
        kk = pop(tt / 0.3); x = 300 + i * 460
        slant_box(d, ctx, x, 830, 400 * kk, 100, INK + (240,), outline=COL["R"], width=5)
        put_text(fr, ctx, (x + 200, 880), o, F_XBI, 60 * kk, PAPER, anchor="mm")


def draw_subscribe(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = pop(t / 0.35)
    slant_box(d, ctx, 1360, 960, 500 * k, 90, COL["R"])
    put_text(fr, ctx, (1390, 972), "SUBSCRIBE · COMIC CAPES", F_BLKI, 44 * k, PAPER)


def draw_splitlabels(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); k = ease(t / 0.3)
    for i, (txt, c) in enumerate(((g["a"], COL["Y"]), (g["b"], COL["R"]))):
        x = 40 + i * 960; w = text_w(ctx, txt, F_BLKI, 40) + 50
        slant_box(d, ctx, x, 980 + 120 * (1 - k), w, 64, INK + (235,), outline=c, width=4)
        put_text(fr, ctx, (x + 24, 990 + 120 * (1 - k)), txt, F_BLKI, 40, c)


def draw_tests(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA")
    for i, txt in enumerate(("HEAT", "WEIGHT", "SPEED")):
        tt = t - 0.15 * i
        if tt < 0: continue
        k = pop(tt / 0.3); x = 300 + i * 460
        slant_box(d, ctx, x, 800, 400 * k, 110, INK + (235,), outline=COL["Y"], width=5)
        put_text(fr, ctx, (x + 200, 855), f"{i + 1} · {txt}", F_XBI, 70 * k, COL["Y"], anchor="mm")


def draw_quote(fr, g, t, ctx):
    """Show-audio caption: yellow comic box + red speaker tag, words revealed over the clip."""
    d = ImageDraw.Draw(fr, "RGBA")
    words = g["text"].split(); n = max(1, int(math.ceil(len(words) * min(1, (t + 0.2) / max(0.5, g["dur"] * 0.85)))))
    txt = " ".join(words[:n]); full = " ".join(words)
    fw = min(1500, text_w(ctx, full, F_XBI, 66) + 80)
    lines = [full] if text_w(ctx, full, F_XBI, 66) < 1420 else None
    if lines is None:  # two lines
        half = len(words) // 2 + 1; lines = [" ".join(words[:half]), " ".join(words[half:])]
        fw = max(text_w(ctx, l, F_XBI, 66) for l in lines) + 80
    h = 40 + 80 * len(lines); x = 960 - fw / 2; y = 1030 - h
    poly(d, ctx, [(x + 10, y + 10), (x + fw + 10, y + 4), (x + fw + 4, y + h + 10), (x + 4, y + h + 14)], fill=COL["R"])
    poly(d, ctx, [(x, y), (x + fw, y - 6), (x + fw - 6, y + h), (x - 6, y + h + 4)], fill=COL["Y"], outline=INK, width=5)
    shown = 0
    for i, l in enumerate(lines):
        lw = l.split(); take = max(0, min(len(lw), n - shown)); shown += len(lw)
        put_text(fr, ctx, (x + 40, y + 22 + i * 80), " ".join(lw[:take]), F_XBI, 66, INK)
    tw = text_w(ctx, g["who"], F_BLKI, 34) + 36
    slant_box(d, ctx, x + 30, y - 46, tw, 50, COL["R"])
    put_text(fr, ctx, (x + 48, y - 40), g["who"], F_BLKI, 34, PAPER)


DRAW = {k[5:]: v for k, v in globals().items() if k.startswith("draw_")}


def draw_rules(fr, g, t, ctx):
    d = ImageDraw.Draw(fr, "RGBA"); a = ease(t / 0.3)
    put_text(fr, ctx, (960, 150), g["title"], F_XBI, 110, PAPER, anchor="mt", alpha=a)
    for i, (txt, _) in enumerate(g["items"]):
        tt = t - g["_at"][i]
        if tt < 0: continue
        k = ease(tt / 0.35); y = 380 + i * 190; x = lerp(-900, 260, k)
        slant_box(d, ctx, x, y, 1400, 140, INK + (235,), outline=COL["Y"], width=5)
        put_text(fr, ctx, (x + 50, y + 18), str(i + 1), F_XBI, 110, COL["Y"])
        put_text(fr, ctx, (x + 170, y + 30), txt, F_XBI, 80, PAPER)


DRAW = {k[5:]: v for k, v in globals().items() if k.startswith("draw_")}
