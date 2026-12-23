"""Card engine: cinematic motion-graphics Shorts (1080x1920, 30 fps) for transfer news, rankings, countdowns.

Look (inspired by premium football explainer channels): dark stadium with floodlight bokeh and club-colour
glows, gold serif typography with a shine sweep, glass cards, player cards that flip in with a light sweep,
club chips joined by drawn arrows, number counters, stamps that slam in with a shake, drifting gold dust.
Photos only from Wikimedia Commons (credited in the description). No club logos: clubs are colour chips.

Scenes (spec["scenes"]): "intro", "player", "outro". Music/mix from engine.py (synthesized).
Run:  python3 cards.py spec.json [--sheet t1,t2,... out.jpg]
"""
import json, math, random, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import engine as E

W, H, FPS = 1080, 1920, 30
N = "/usr/share/fonts/truetype/noto/"
SERIF_BI, SERIF_I, SERIF_B = N + "NotoSerifDisplay-BlackItalic.ttf", N + "NotoSerif-SemiBoldItalic.ttf", N + "NotoSerifDisplay-Bold.ttf"
CAPS = N + "NotoSansDisplay-Bold.ttf"
GOLD1, GOLD2 = (255, 232, 170), (196, 140, 60)
RED = (232, 44, 58)
F = E.F
clamp, lerp, smooth = E.clamp, E.lerp, E.smooth


def ease_out(u): u = clamp(u); return 1 - (1 - u) ** 3
def ease_back(u, s=1.6): u = clamp(u); u -= 1; return 1 + u * u * ((s + 1) * u + s)
def pop(t, d): return clamp(t / d)


# ---------------- background ----------------
_BG = {}
def stadium(seed=3):
    if seed in _BG: return _BG[seed]
    rnd = random.Random(seed); bw, bh = 1240, 2200
    im = Image.new("RGB", (bw, bh)); d = ImageDraw.Draw(im)
    for y in range(bh):
        k = y / bh; c = (int(10 - 4 * k), int(12 - 6 * k), int(22 - 12 * k)); d.line([(0, y), (bw, y)], fill=c)
    lay = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for _ in range(70):  # floodlight bokeh
        x, y = rnd.uniform(-40, bw + 40), rnd.uniform(40, 700); r = rnd.uniform(10, 34) * (1.4 - y / 900)
        warm = rnd.random() < .6; a = int(rnd.uniform(40, 150))
        ld.ellipse([x - r, y - r, x + r, y + r], fill=(255, 236, 200, a) if warm else (200, 220, 255, a))
    for x0 in (180, 620, 1060):  # floodlight banks
        for i in range(9):
            for j in range(3): ld.ellipse([x0 + i * 16 - 70, 120 + j * 16, x0 + i * 16 - 60, 130 + j * 16], fill=(255, 250, 235, 230))
    bl = lay.filter(ImageFilter.GaussianBlur(14)); im.paste(bl, (0, 0), bl)
    stands = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); sd = ImageDraw.Draw(stands)
    for i in range(14):  # tiers of the stand, faint
        y = 520 + i * 34; sd.rectangle([0, y, bw, y + 18], fill=(40, 46, 62, 60 - i * 3))
    im.paste(stands.filter(ImageFilter.GaussianBlur(10)), (0, 0), stands.filter(ImageFilter.GaussianBlur(10)))
    glow = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    gd.ellipse([-200, 1300, bw + 200, 2600], fill=(20, 70, 60, 90))      # pitch glow
    gd.ellipse([200, 200, bw - 200, 900], fill=(255, 220, 160, 26))       # light haze
    im.paste(glow.filter(ImageFilter.GaussianBlur(120)), (0, 0), glow.filter(ImageFilter.GaussianBlur(120)))
    n = Image.effect_noise((bw // 2, bh // 2), 18).resize((bw, bh)).convert("L")
    im = Image.blend(im, ImageChops.multiply(im, Image.merge("RGB", (n, n, n)).point(lambda v: 200 + v // 5)), .5)
    _BG[seed] = im; return im


_GL = {}
def side_glow(c1, c2):
    k = (tuple(c1), tuple(c2))
    if k not in _GL:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
        d.ellipse([-150, 90, 70, 380], fill=tuple(c1) + (95,)); d.ellipse([W // 4 - 70, 90, W // 4 + 150, 380], fill=tuple(c2) + (95,))
        _GL[k] = g.filter(ImageFilter.GaussianBlur(40)).resize((W, H), Image.BILINEAR)
    return _GL[k]


_VIG = []
def vignette():
    if not _VIG:
        m = Image.new("L", (W // 4, H // 4), 0); ImageDraw.Draw(m).ellipse([-80, -40, W // 4 + 80, H // 4 + 40], fill=255)
        a = m.filter(ImageFilter.GaussianBlur(45)).resize((W, H)).point(lambda v: int((255 - v) * .8))
        v = Image.new("RGBA", (W, H), (0, 0, 0, 0)); v.putalpha(a); _VIG.append(v)
    return _VIG[0]


def background(gt, c1, c2, mix=1.0):
    bg = stadium(); z = 1 + 0.04 * math.sin(gt * .15) + 0.0025 * gt; bw, bh = int(W * 1.12 / z * z), int(H * 1.12)
    ox = int((bg.width - W * 1.1 / z) / 2 + 20 * math.sin(gt * .2)); oy = int((bg.height - H * 1.1 / z) / 2)
    im = bg.crop((ox, oy, ox + int(W * 1.1 / z), oy + int(H * 1.1 / z))).resize((W, H), Image.BILINEAR).convert("RGBA")
    g = side_glow(c1, c2)
    if mix < 1: g = g.copy(); g.putalpha(g.getchannel("A").point(lambda v: int(v * mix)))
    im.alpha_composite(g); return im


def dust(im, gt, n=22, seed=5):
    rnd = random.Random(seed); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for i in range(n):
        x0, sp, ph, r = rnd.uniform(0, W), rnd.uniform(20, 60), rnd.uniform(0, 1), rnd.uniform(1.5, 4)
        y = H - ((gt * sp + ph * H) % (H + 100)); x = x0 + 30 * math.sin(gt * .7 + i)
        a = int(140 + 100 * math.sin(gt * 2 + i)); d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD1 + (max(0, a),))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.5))); im.alpha_composite(lay)


# ---------------- typography ----------------
def gold_text(s, font, shine=None, grad=(GOLD1, GOLD2), glow=True):
    """Gold-gradient text image (RGBA). shine in 0..1 moves a highlight band across."""
    bb = font.getbbox(s); w, h = bb[2] - bb[0] + 40, bb[3] - bb[1] + 40
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).text((20 - bb[0], 20 - bb[1]), s, font=font, fill=255)
    g = Image.new("RGB", (1, h))
    for y in range(h): k = y / h; g.putpixel((0, y), tuple(int(lerp(a, b, k)) for a, b in zip(*grad)))
    fill = g.resize((w, h))
    if shine is not None and 0 <= shine <= 1:
        band = Image.new("L", (w, h), 0); bd = ImageDraw.Draw(band); x = -h + (w + 2 * h) * shine
        bd.polygon([(x, 0), (x + 40, 0), (x + 40 - h, h), (x - h, h)], fill=255)
        fill.paste((255, 255, 250), (0, 0), band.filter(ImageFilter.GaussianBlur(6)))
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0)); out.paste(fill, (0, 0), m)
    if glow:
        gl = Image.new("RGBA", (w, h), (0, 0, 0, 0)); gl.paste(Image.new("RGBA", (w, h), GOLD2 + (150,)), (0, 0), m.filter(ImageFilter.GaussianBlur(10)))
        gl.alpha_composite(out); out = gl
    return out


def plain(s, font, col=(240, 236, 228), a=255, spacing=0, glow=None):
    if spacing:
        w = sum(font.getlength(ch) + spacing for ch in s) - spacing
    else: w = font.getlength(s)
    bb = font.getbbox("Ag"); h = bb[3] + 20
    out = Image.new("RGBA", (int(w) + 30, h), (0, 0, 0, 0)); d = ImageDraw.Draw(out); x = 15
    for ch in (s if spacing else [s]):
        d.text((x, 10), ch, font=font, fill=tuple(col) + (a,)); x += font.getlength(ch) + spacing
    if glow:
        g = out.filter(ImageFilter.GaussianBlur(glow)); g.alpha_composite(out); out = g
    return out


def put(im, img, cx, cy, alpha=1.0, scale=1.0):
    if scale != 1: img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BICUBIC)
    if alpha < 1: img = img.copy(); img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    im.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def glass(w, h, r=26, tint=(255, 255, 255), edge=(255, 255, 255, 70), fill_a=26):
    g = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    d.rounded_rectangle([20, 26, 20 + w, 26 + h], r, fill=(0, 0, 0, 110)); g = g.filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(g)
    d.rounded_rectangle([20, 20, 20 + w, 20 + h], r, fill=(14, 16, 24, 190))
    d.rounded_rectangle([20, 20, 20 + w, 20 + h], r, fill=tuple(tint) + (fill_a,), outline=edge, width=2)
    d.line([(20 + r, 22), (20 + w - r, 22)], fill=(255, 255, 255, 90), width=2)   # top highlight
    return g


# ---------------- player card ----------------
_CARD = {}
def player_card(p):
    key = p["photo"]
    if key in _CARD: return _CARD[key]
    cw, ch, r = 620, 860, 30
    ph = Image.open(p["photo"]).convert("RGB"); fx, fy, zoom = p.get("focus", [0.5, 0.3, 1.0])
    sc = max(cw / ph.width, ch / ph.height) * zoom; pw, phh = int(ph.width * sc), int(ph.height * sc)
    ph = ph.resize((pw, phh), Image.LANCZOS)
    x0 = int(clamp(fx * pw - cw / 2, 0, pw - cw)); y0 = int(clamp(fy * phh - ch * 0.36, 0, phh - ch))
    ph = ph.crop((x0, y0, x0 + cw, y0 + ch)).convert("RGBA")
    shade = Image.new("L", (1, ch))
    for y in range(ch): shade.putpixel((0, y), int(255 * clamp((y / ch - .45) / .55) ** 1.3))
    dark = Image.new("RGBA", (cw, ch), (8, 8, 14, 255)); dark.putalpha(shade.resize((cw, ch))); ph.alpha_composite(dark)
    tint = Image.new("RGBA", (cw, ch), tuple(p["club_col"]) + (40,)); ph.alpha_composite(tint)
    d = ImageDraw.Draw(ph)
    nm = p["name"].upper(); f = F(SERIF_B, 78)
    while f.getlength(nm) > cw - 70: f = F(SERIF_B, f.size - 4)
    nt = gold_text(nm, f, glow=False); ph.alpha_composite(nt, (int(cw / 2 - nt.width / 2), ch - 205))
    sub = plain(p["sub"], F(CAPS, 30), (235, 230, 220), spacing=4); ph.alpha_composite(sub, (int(cw / 2 - sub.width / 2), ch - 108))
    d.line([(cw / 2 - 90, ch - 120), (cw / 2 + 90, ch - 120)], fill=GOLD2 + (220,), width=2)
    mask = Image.new("L", (cw, ch), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], r, fill=255)
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0)); card.paste(ph, (0, 0), mask)
    bd = ImageDraw.Draw(card); bd.rounded_rectangle([1, 1, cw - 2, ch - 2], r, outline=GOLD1 + (230,), width=3)
    bd.rounded_rectangle([10, 10, cw - 11, ch - 11], r - 8, outline=GOLD2 + (110,), width=1)
    out = Image.new("RGBA", (cw + 120, ch + 120), (0, 0, 0, 0)); gl = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([60, 66, 60 + cw, 66 + ch], r, fill=GOLD2 + (120,)); out.alpha_composite(gl.filter(ImageFilter.GaussianBlur(26)))
    out.alpha_composite(card, (60, 60)); _CARD[key] = (out, mask); return _CARD[key]


def card_frame(p, t):
    """Card animated: flip-in (width), rise, then a light sweep and a gentle float."""
    img, mask = player_card(p); k = ease_out(t / .55)
    flip = abs(math.cos((1 - k) * math.pi / 2 * 0.98)); w = max(2, int(img.width * (0.15 + .85 * flip)))
    im = img.resize((w, img.height), Image.BICUBIC) if w != img.width else img.copy()
    if 0.6 < t < 1.6:   # light sweep
        u = (t - .6) / 1.0; sw = Image.new("L", im.size, 0); sd = ImageDraw.Draw(sw); x = -300 + (im.width + 600) * u
        sd.polygon([(x, 0), (x + 90, 0), (x - 260, im.height), (x - 350, im.height)], fill=90)
        sw = ImageChops.multiply(sw.filter(ImageFilter.GaussianBlur(20)), im.getchannel("A"))
        im.alpha_composite(Image.merge("RGBA", (Image.new("L", im.size, 255),) * 3 + (sw,)))
    return im, k


# ---------------- small parts ----------------
def chip(text, col, w=None, big=False):
    f = F(CAPS, 40 if big else 34); tw = f.getlength(text); w = w or int(tw + 100); h = 78 if big else 68
    g = glass(w, h, r=h // 2, tint=col, edge=tuple(col) + (200,), fill_a=40); d = ImageDraw.Draw(g)
    d.ellipse([20 + 22, 20 + h / 2 - 9, 20 + 40, 20 + h / 2 + 9], fill=tuple(col) + (255,))
    d.text((20 + 56, 20 + h / 2), text, font=f, fill=(245, 242, 235, 255), anchor="lm")
    return g


def stamp(text, col=RED, rot=-8):
    f = F(SERIF_BI, 92); tw = f.getlength(text); w, h = int(tw + 90), 150
    s = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0)); d = ImageDraw.Draw(s)
    d.rounded_rectangle([40, 40, 40 + w, 40 + h], 22, outline=tuple(col) + (255,), width=8)
    d.rounded_rectangle([54, 54, 26 + w, 26 + h], 14, outline=tuple(col) + (160,), width=2)
    d.text((40 + w / 2, 40 + h / 2 + 4), text, font=f, fill=tuple(col) + (255,), anchor="mm")
    g = s.filter(ImageFilter.GaussianBlur(14)); g.alpha_composite(s); g.alpha_composite(s.filter(ImageFilter.GaussianBlur(2)))
    return g.rotate(rot, resample=Image.BICUBIC, expand=True)


def arrow(d, a, b, k, col=GOLD1, w=6):
    x = lerp(a[0], b[0], k); y = lerp(a[1], b[1], k)
    E.dashed(d, [a, (x, y)], tuple(col) + (230,), w, 18, 12)
    if k > .95: E.head(d, [a, b], tuple(col) + (255,), w, 28)


def fmt_count(v, pre, suf):
    return f"{pre}{int(round(v))}{suf}"


# ---------------- scenes ----------------
def header(im, spec, idx, gt, T):
    s = plain(spec.get("kicker", "TRANSFER WINDOW · JANUARY 2027"), F(CAPS, 30), GOLD1, spacing=6); put(im, s, W / 2, 150)
    n = spec.get("count", 5); d = ImageDraw.Draw(im); sw = 120; x0 = W / 2 - (n * sw + (n - 1) * 14) / 2
    for i in range(n):
        x = x0 + i * (sw + 14); on = idx is not None and (n - i) >= idx and idx > 0
        d.rounded_rectangle([x, 196, x + sw, 202], 3, fill=GOLD1 + (230,) if on else (255, 255, 255, 50))


def scene_intro(im, sc, t, spec):
    k1, k2 = ease_out(t / .5), ease_out((t - .35) / .5)
    put(im, plain(sc.get("small", "JANUARY 2027"), F(CAPS, 40), GOLD1, spacing=10, glow=4), W / 2, 560 - 40 * (1 - k1), k1)
    big = gold_text(sc["title"], F(SERIF_BI, 150), shine=(t - .6) / 1.0)
    put(im, big, W / 2, 720 + 60 * (1 - k2), k2, 1 + .1 * (1 - k2))
    if sc.get("title2"):
        b2 = gold_text(sc["title2"], F(SERIF_BI, 150), shine=(t - .8) / 1.0); k3 = ease_out((t - .5) / .5)
        put(im, b2, W / 2, 880 + 60 * (1 - k3), k3, 1 + .1 * (1 - k3))
    k4 = ease_out((t - .9) / .5)
    put(im, plain(sc["sub"], F(SERIF_I, 58), (235, 230, 222)), W / 2, 1030, k4)
    # fanned card backs
    n = spec.get("count", 5)
    for i in range(n):
        kk = ease_back((t - 1.0 - i * .12) / .5)
        if kk <= 0: continue
        cb = glass(170, 240, r=18, tint=GOLD2, edge=GOLD1 + (200,), fill_a=40); d = ImageDraw.Draw(cb)
        d.text((20 + 85, 20 + 120), "?", font=F(SERIF_BI, 120), fill=GOLD1 + (255,), anchor="mm")
        ang = (i - (n - 1) / 2) * 9; cb = cb.rotate(-ang, resample=Image.BICUBIC, expand=True)
        x = W / 2 + (i - (n - 1) / 2) * 150; y = 1380 + abs(i - (n - 1) / 2) * 26 + 200 * (1 - kk)
        put(im, cb, x, y, clamp(kk))


def scene_player(im, sc, t, spec):
    p = sc
    # index number
    k = ease_out(t / .4)
    put(im, gold_text(str(p["rank"]), F(SERIF_BI, 220)), 150, 330 + 40 * (1 - k), k)
    put(im, plain("SAGA", F(CAPS, 28), GOLD1, spacing=8), 150, 460, k)
    # card
    card, kc = card_frame(p, t - .1)
    fl = 8 * math.sin(t * 1.6)
    put(im, card, W / 2 + 60, 820 + 260 * (1 - kc) + fl, clamp(kc * 1.5))
    # transfer row
    y = 1330; kr = ease_out((t - .9) / .4)
    if kr > 0:
        put(im, chip(p["from"], p["club_col"], big=True), 270, y, kr)
        ImageDraw.Draw(im).text((270, y - 70), "NOW", font=F(CAPS, 24), fill=(200, 196, 188, int(220 * kr)), anchor="mm")
    tos = p.get("to", [])
    for i, (name, c) in enumerate(tos):
        kt = ease_out((t - 1.25 - i * .25) / .35)
        if kt <= 0: continue
        ty = y + (i - (len(tos) - 1) / 2) * 92
        d = ImageDraw.Draw(im); arrow(d, (430, y), (590, ty), clamp((t - 1.15 - i * .25) / .3))
        put(im, chip(name, c), 790, ty, kt)
    if tos: ImageDraw.Draw(im).text((790, y - 70 - (len(tos) - 1) * 46), "LINKED", font=F(CAPS, 24), fill=(200, 196, 188, int(220 * clamp((t - 1.2) / .3))), anchor="mm")
    # stat card
    ks = ease_out((t - 1.7) / .4)
    if ks > 0:
        g = glass(880, 200, r=28, tint=GOLD2, edge=GOLD1 + (110,), fill_a=22); put(im, g, W / 2, 1560 + 30 * (1 - ks), ks)
        st = p["stat"]
        if "count" in st:
            v = st["count"] * ease_out((t - 1.8) / 1.0); txt = fmt_count(v, st.get("pre", ""), st.get("suf", ""))
        else: txt = st["text"]
        put(im, gold_text(txt, F(SERIF_B, 92)), W / 2, 1530 + 30 * (1 - ks), ks)
        put(im, plain(st["label"], F(CAPS, 28), (225, 220, 210), spacing=5), W / 2, 1615 + 30 * (1 - ks), ks)
    # stamp
    ts = t - p.get("stamp_t", 2.7)
    if ts > 0:
        sk = clamp(ts / .18); sc_ = 1.9 - .9 * sk; s_img = stamp(p["stamp"], tuple(p.get("stamp_col", RED)))
        put(im, s_img, W / 2 + 60, 950, clamp(sk * 1.3), sc_)


def scene_outro(im, sc, t, spec):
    k = ease_out(t / .5)
    put(im, gold_text(sc["title"], F(SERIF_BI, 140), shine=(t - .4) / 1.0), W / 2, 700 + 50 * (1 - k), k)
    put(im, plain(sc["sub"], F(SERIF_I, 56), (235, 230, 222)), W / 2, 850, ease_out((t - .3) / .5))
    ps = [s for s in spec["scenes"] if s["type"] == "player"]
    for i, p in enumerate(sorted(ps, key=lambda q: -q["rank"])):
        kk = ease_back((t - .5 - i * .1) / .45)
        if kk <= 0: continue
        img, _ = player_card(p); mini = img.resize((img.width // 4, img.height // 4), Image.BICUBIC)
        x = W / 2 + (i - (len(ps) - 1) / 2) * 196; put(im, mini, x, 1220 + 160 * (1 - kk), clamp(kk))
        ImageDraw.Draw(im).text((x, 1355), str(p["rank"]), font=F(SERIF_BI, 48), fill=GOLD1 + (int(255 * clamp(kk)),), anchor="mm")
    ImageDraw.Draw(im).text((W / 2, 1500), sc.get("cta", "COMMENT YOUR PICK"), font=F(CAPS, 40), fill=GOLD1 + (int(255 * clamp((t - 1.0) / .4)),), anchor="mm")


def frame(spec, gt, T):
    tl, t0 = [], 0
    for sc in spec["scenes"]: tl.append((t0, sc)); t0 += sc["dur"]
    st, sc = [x for x in tl if gt >= x[0]][-1]; t = gt - st
    c1, c2 = sc.get("glow", [(150, 20, 30), (20, 50, 140)]) if sc["type"] != "player" else (sc.get("glow1", sc["club_col"]), sc.get("glow2", (30, 40, 110)))
    im = background(gt, c1, c2)
    # stamp shake
    if sc["type"] == "player":
        ts = t - sc.get("stamp_t", 2.7)
        if 0.15 < ts < .4: sh = int(14 * math.sin(ts * 90) * (1 - (ts - .15) / .25))
        else: sh = 0
    else: sh = 0
    {"intro": scene_intro, "player": scene_player, "outro": scene_outro}[sc["type"]](im, sc, t, spec)
    dust(im, gt)
    header(im, spec, sc.get("rank") if sc["type"] == "player" else None, gt, T)
    im.alpha_composite(vignette())
    if sh: im = im.transform(im.size, Image.AFFINE, (1, 0, sh, 0, 1, sh // 2))
    if t < .22: im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (1 - t / .22)))))
    if sc["dur"] - t < .15: im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (1 - (sc["dur"] - t) / .15)))))
    return im


def total(spec): return sum(s["dur"] for s in spec["scenes"])


def render(spec):
    out_dir = Path(spec.get("out_dir", "/home/hovo/Downloads/Football_shorts")); work = out_dir / "work"; work.mkdir(parents=True, exist_ok=True)
    T = total(spec); vtmp = work / f"{spec['name']}_v.mp4"; n = int(round(T * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-vf", "scale=1440:2560:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", str(vtmp)],
                           stdin=subprocess.PIPE)
    for i in range(n):
        enc.stdin.write(frame(spec, i / FPS, T).convert("RGB").tobytes())
        if i % 150 == 0: print(f"frame {i}/{n}", flush=True)
    enc.stdin.close(); enc.wait()
    out = out_dir / f"{spec['name']}.mp4"; E.mux(spec, vtmp, T, work, out); print(out, round(T, 2))


def sheet(spec, times, path):
    T = total(spec); ims = [frame(spec, t, T).convert("RGB").resize((270, 480)) for t in times]
    cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols
    out = Image.new("RGB", (270 * cols, 480 * rows)); d = ImageDraw.Draw(out)
    for i, im in enumerate(ims): out.paste(im, (270 * (i % cols), 480 * (i // cols))); d.text((270 * (i % cols) + 6, 480 * (i // cols) + 8), f"{times[i]:.1f}", font=F(E.MONO, 22), fill=(0, 255, 255))
    out.save(path, quality=88); print(path)


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); a = sys.argv[2:]
    if "--sheet" in a:
        i = a.index("--sheet"); sheet(spec, [float(x) for x in a[i + 1].split(",")], a[i + 2])
    else: render(spec)
