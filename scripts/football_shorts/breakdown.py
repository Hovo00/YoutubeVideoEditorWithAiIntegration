"""Breakdown engine: real-footage football breakdowns in a premium vertical layout (1080x1920, 30 fps).

Layout: the footage sits in a square band (1080x1080, y 380..1460) cropped from the source with little or no
upscaling (sharp); above it a header + step text on glass, below it a 1-2-3 step counter; behind everything a
blurred, darkened copy of the footage. On the footage: zones painted on the grass in perspective (polygons
given in source pixels), rings under players, name tags, arrows, spotlight, freezes, slow motion, a stamp.
Intro/outro cards reuse the gold card style from cards.py. Music/mix from engine.py.

Spec: {"src", "src_w", "src_h", "src_fps", "header", "intro": {...}, "shots": [...], "outro": {...}}
Shot: {"t0", "t1"|"dur"+"freeze", "speed", "crop": [[u, cx, cy, side], ...], "step": n, "title", "sub",
       "anns": [...], "flash_in", "stamp": {"text", "t0"}}
Run: python3 breakdown.py spec.json [--sheet t1,t2,... out.jpg]
"""
import json, math, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
import engine as E
import footage as G
import cards as C

W, H, FPS = 1080, 1920, 30
BAND_Y, BAND = 380, 1080
F, col, clamp, lerp, smooth, pop = E.F, E.col, E.clamp, E.lerp, E.smooth, E.pop


class Win:
    def __init__(self, cx, cy, side, sw, sh):
        side = min(side, sh, sw); self.x0 = clamp(cx - side / 2, 0, sw - side); self.y0 = clamp(cy - side / 2, 0, sh - side)
        self.w = self.h = side; self.s = BAND / side
    def pt(self, p): return ((p[0] - self.x0) * self.s, (p[1] - self.y0) * self.s)
    def box(self): return (int(self.x0), int(self.y0), int(self.x0 + self.w), int(self.y0 + self.h))


def ring(d, x, y, rx, k, c, w=7):
    ry = rx * .38
    d.arc([x - rx, y - ry, x + rx, y + ry], -90, -90 + 360 * k, fill=c, width=w)
    if k >= 1: d.ellipse([x - rx * .25, y - ry * .25, x + rx * .25, y + ry * .25], fill=c[:3] + (90,))


def anns_on(band, sh, u, win):
    P = win.pt; live = [a for a in sh.get("anns", []) if a.get("t0", 0) <= u <= a.get("t1", 1e9)]
    track = lambda a: P(G.lin_at(a["kf"], u)) if "kf" in a else P(a["at"])
    for a in live:   # spotlight first
        if a["kind"] == "spot":
            k = pop(u - a.get("t0", 0), .3); x, y = track(a); r = a.get("r", 220) * win.s / 4
            m = Image.new("L", (BAND // 4, BAND // 4), int(165 * k)); ImageDraw.Draw(m).ellipse([x / 4 - r, y / 4 - r * 1.2, x / 4 + r, y / 4 + r * 1.2], fill=0)
            band.paste((0, 0, 0, 255), (0, 0), m.filter(ImageFilter.GaussianBlur(10)).resize((BAND, BAND)))
    lay = Image.new("RGBA", (BAND, BAND), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for a in live:
        k = pop(u - a.get("t0", 0), a.get("dur", .4)); c = col(a.get("col", "yellow"))
        if a["kind"] == "zone":
            pts = [P(p) for p in a["poly"]]; pul = .75 + .25 * math.sin(7 * (u - a.get("t0", 0)))
            cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
            pts = [(cx + (x - cx) * (0.6 + 0.4 * k), cy + (y - cy) * (0.6 + 0.4 * k)) for x, y in pts]
            d.polygon(pts, fill=c[:3] + (int(70 * k * pul),)); d.line(pts + [pts[0]], fill=c[:3] + (int(240 * k),), width=6)
        elif a["kind"] == "ring":
            x, y = track(a); ring(d, x, y, a.get("r", 60) * win.s, k, c)
        elif a["kind"] == "arrow":
            pts = [P(p) for p in E.bez(a["pts"])]; seg = pts[:max(2, int(len(pts) * k))]
            (E.dashed(d, seg, c, a.get("w", 10)) if a.get("style") == "dash" else d.line(seg, fill=c, width=a.get("w", 10), joint="curve"))
            if k >= .98: E.head(d, pts, c, a.get("w", 10), a.get("w", 10) * 4.2)
        elif a["kind"] == "line":
            p, q = P(a["pts"][0]), P(a["pts"][1]); d.line([p, (lerp(p[0], q[0], k), lerp(p[1], q[1], k))], fill=c, width=a.get("w", 7))
    band.alpha_composite(lay.filter(ImageFilter.GaussianBlur(8))); band.alpha_composite(lay)
    d = ImageDraw.Draw(band)
    for a in live:
        k = pop(u - a.get("t0", 0), .25)
        if a["kind"] == "tag":
            x, y = track(a); G.name_tag(d, x, y, a["text"], a.get("col", "white"), k)
        elif a["kind"] == "label":
            x, y = track(a); G.glow_text(band, a["text"], x, y, a.get("size", 54), a.get("col", "red"), k, maxw=BAND - 60)


# ---------------- layout pieces ----------------
_BGC = {}
def srcspec(spec, sh):
    """A shot may use another source video: sh["source"] = {"src", "src_w", "src_h", "src_fps"}."""
    return dict(spec, **sh["source"]) if sh.get("source") else spec


def backdrop(frame_img):
    """Blurred, darkened copy of the current source frame behind everything (cover-fit, any aspect)."""
    fw, fh = frame_img.size; sc = max(W / fw, H / fh) / 8
    small = frame_img.resize((max(1, int(fw * sc)), max(1, int(fh * sc))), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6))
    x0, y0 = (small.width - W // 8) // 2, (small.height - H // 8) // 2
    bg = small.crop((x0, y0, x0 + W // 8, y0 + H // 8)).resize((W, H), Image.BILINEAR)
    bg = ImageEnhance.Brightness(bg).enhance(.38).convert("RGBA")
    bg.alpha_composite(C.vignette()); return bg


def header(im, spec, frac):
    s = C.plain(spec.get("chip", "BREAKDOWN"), F(C.CAPS, 34), (255, 255, 255), spacing=5)
    d = ImageDraw.Draw(im); w = s.width + 20
    d.rounded_rectangle([W / 2 - w / 2, 64, W / 2 + w / 2, 122], 14, fill=col("red")); C.put(im, s, W / 2, 93)
    C.put(im, C.plain(spec["header"], F(C.CAPS, 30), C.GOLD1, spacing=4), W / 2, 160)
    d.rectangle([0, 0, W, 8], fill=(30, 30, 34)); d.rectangle([0, 0, int(W * frac), 8], fill=C.GOLD1)


def step_title(im, sh, u):
    if not sh.get("title"): return
    k = C.ease_out(u / .35)
    t = C.gold_text(sh["title"], F(C.SERIF_BI, 84), shine=(u - .3) / .9); C.put(im, t, W / 2, 255 + 20 * (1 - k), k)
    if sh.get("sub"): C.put(im, C.plain(sh["sub"], F(C.SERIF_I, 46), (240, 236, 228)), W / 2, 335, C.ease_out((u - .2) / .35))


def step_counter(im, n, cur, u):
    if not cur: return
    d = ImageDraw.Draw(im); y = 1600; gap = 200; x0 = W / 2 - gap * (n - 1) / 2
    for i in range(n):
        x = x0 + i * gap; on = i + 1 == cur; done = i + 1 < cur
        if i < n - 1:
            d.line([(x + 52, y), (x + gap - 52, y)], fill=C.GOLD1 + (220,) if done else (255, 255, 255, 70), width=5)
        r = 46 if on else 36
        if on:
            g = Image.new("RGBA", (200, 200), (0, 0, 0, 0)); ImageDraw.Draw(g).ellipse([100 - r - 8, 100 - r - 8, 100 + r + 8, 100 + r + 8], fill=C.GOLD2 + (160,))
            im.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)), (int(x - 100), int(y - 100))); d = ImageDraw.Draw(im)
        d.ellipse([x - r, y - r, x + r, y + r], fill=C.GOLD1 + (255,) if on else ((235, 230, 220, 255) if done else (24, 26, 32, 230)),
                  outline=C.GOLD1 + (255,), width=3)
        d.text((x, y + 3), str(i + 1), font=F(C.SERIF_B, 54 if on else 42), fill=(16, 14, 12, 255) if (on or done) else C.GOLD1 + (255,), anchor="mm")


def band_frame(im, band):
    d = ImageDraw.Draw(im)
    sh = Image.new("RGBA", (W, BAND + 60), (0, 0, 0, 0)); ImageDraw.Draw(sh).rectangle([0, 30, W, BAND + 30], fill=(0, 0, 0, 170))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)), (0, BAND_Y - 30)); im.alpha_composite(band, (0, BAND_Y))
    d.line([(0, BAND_Y), (W, BAND_Y)], fill=C.GOLD1 + (200,), width=3); d.line([(0, BAND_Y + BAND), (W, BAND_Y + BAND)], fill=C.GOLD1 + (200,), width=3)


# ---------------- intro / outro cards ----------------
def intro(im, c, t):
    k = C.ease_out(t / .5)
    C.put(im, C.plain(c.get("small", ""), F(C.CAPS, 34), C.GOLD1, spacing=8, glow=4), W / 2, 520 - 30 * (1 - k), k)
    C.put(im, C.gold_text(c["title"], F(C.SERIF_BI, 150), shine=(t - .5) / .9), W / 2, 690 + 50 * (1 - k), k, 1 + .1 * (1 - k))
    if c.get("title2"):
        k2 = C.ease_out((t - .25) / .5); C.put(im, C.gold_text(c["title2"], F(C.SERIF_BI, 110), shine=(t - .7) / .9), W / 2, 840 + 50 * (1 - k2), k2)
    C.put(im, C.plain(c["sub"], F(C.SERIF_I, 54), (240, 236, 228)), W / 2, 960, C.ease_out((t - .5) / .4))
    kk = C.ease_back((t - .8) / .45)
    if kk > 0:
        g = C.glass(700, 110, r=55, tint=C.GOLD2, edge=C.GOLD1 + (160,), fill_a=30); C.put(im, g, W / 2, 1120 + 80 * (1 - kk), clamp(kk))
        C.put(im, C.plain(c["chip"], F(C.CAPS, 40), (245, 242, 235), spacing=4), W / 2, 1120 + 80 * (1 - kk), clamp(kk))


def outro(im, c, t):
    k = C.ease_out(t / .45)
    C.put(im, C.gold_text(c["title"], F(C.SERIF_BI, 120), shine=(t - .3) / .9), W / 2, 760 + 40 * (1 - k), k)
    C.put(im, C.plain(c["sub"], F(C.SERIF_I, 52), (240, 236, 228)), W / 2, 900, C.ease_out((t - .3) / .4))
    ImageDraw.Draw(im).text((W / 2, 1060), c.get("cta", ""), font=F(C.CAPS, 40), fill=C.GOLD1 + (int(255 * clamp((t - .7) / .4)),), anchor="mm")


# ---------------- style v2: footage-first, titles on the footage, signature ending ----------------
# Spec "style": "v2". The footage is a 4:5 window (1080x1350) centred on screen and feathered into its own blurred
# copy; no header above it and no step counter below it. Step title, match line and badges sit ON the footage.
# Every v2 Short ends on the same signature sting ("card": "sign"): the last frame drains to mono, a gold line draws
# the halfway line and centre circle, and THE BREAKDOWN wordmark + slogan land inside it.
V2_W, V2_H = 1080, 1350; V2_Y = (H - V2_H) // 2
SLOGAN = "EVERY GOAL HAS A REASON"


class Win2(Win):
    """4:5 source window: `side` is the window height in source pixels, width = 0.8 * side."""
    def __init__(self, cx, cy, side, sw, sh):
        side = min(side, sh, sw / .8); w = side * .8
        self.x0 = clamp(cx - w / 2, 0, sw - w); self.y0 = clamp(cy - side / 2, 0, sh - side)
        self.w, self.h = w, side; self.s = V2_W / w


def v2_anns(band, sh, u, win):
    """Reuse the square-band annotation code on a 1080x1350 band (draw into the top/bottom halves via a tall canvas)."""
    global BAND
    keep = BAND; BAND = V2_H          # anns_on sizes its layers with BAND; a 1350 square covers the 1080x1350 band
    sq = Image.new("RGBA", (V2_H, V2_H), (0, 0, 0, 0)); sq.paste(band, (0, 0))
    anns_on(sq, sh, u, win); BAND = keep
    return sq.crop((0, 0, V2_W, V2_H))


def v2_feather(band):
    m = Image.new("L", (V2_W, V2_H), 255); d = ImageDraw.Draw(m); f = 70
    for i in range(f):
        a = int(255 * (i / f) ** 1.6); d.line([(0, i), (V2_W, i)], fill=a); d.line([(0, V2_H - 1 - i), (V2_W, V2_H - 1 - i)], fill=a)
    band.putalpha(ImageChops_multiply(band.split()[3], m)); return band


def ImageChops_multiply(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


def v2_title(im, spec, sh, u):
    """Match line + step + title + sub, top-left on the footage, over a soft dark gradient."""
    g = Image.new("RGBA", (V2_W, 330), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    for y in range(330): gd.line([(0, y), (V2_W, y)], fill=(0, 0, 0, int(175 * (1 - y / 330) ** 1.4)))
    im.alpha_composite(g, (0, V2_Y)); x = 58; y0 = V2_Y + 70
    k = C.ease_out(u / .35); d = ImageDraw.Draw(im)
    step = f"{sh['step']}/{spec.get('steps', 3)}" if sh.get("step") else ""
    small = (step + "   " if step else "") + spec["header"]
    d.text((x, y0), small, font=F(C.CAPS, 28), fill=C.GOLD1 + (int(230 * k),), anchor="lm")
    if sh.get("step"):
        w = d.textlength(step, font=F(C.CAPS, 28)); d.line([(x, y0 + 22), (x + w, y0 + 22)], fill=C.GOLD1 + (int(230 * k),), width=3)
    title = sh.get("title", "").split("·")[-1].strip()
    if title:
        t = C.gold_text(title, F(C.SERIF_BI, 92), shine=(u - .3) / .9)
        C.put(im, t, x + t.width / 2 - 10 + 40 * (1 - k), y0 + 90, k)
    if sh.get("sub"):
        s = C.plain(sh["sub"], F(C.SERIF_I, 44), (245, 242, 235)); C.put(im, s, x + s.width / 2, y0 + 168, C.ease_out((u - .2) / .35))


def v2_badges(im, sh):
    d = ImageDraw.Draw(im); y = V2_Y + 60
    if sh.get("speed", 1) < .9 and not sh.get("freeze"):
        d.rounded_rectangle([W - 222, y - 26, W - 40, y + 26], 26, fill=(0, 0, 0, 150), outline=C.GOLD1 + (210,), width=2)
        d.text((W - 131, y), "SLOW-MO", font=F(C.CAPS, 26), fill=C.GOLD1, anchor="mm")
    if sh.get("freeze"):
        d.rounded_rectangle([W - 200, y - 26, W - 40, y + 26], 26, fill=(255, 255, 255, 225))
        d.text((W - 120, y), "FREEZE", font=F(C.CAPS, 26), fill=(16, 14, 12), anchor="mm")


def signature(im, band, u):
    """The channel's signature ending (always the same, ~2.6 s)."""
    k0 = C.ease_out(u / .5)
    mono = ImageEnhance.Color(band.convert("RGB")).enhance(1 - k0); mono = ImageEnhance.Brightness(mono).enhance(1 - .7 * k0)
    z = 1 + .06 * C.ease_out(u / 2.6); mw, mh = int(V2_W * z), int(V2_H * z)
    mono = mono.resize((mw, mh), Image.LANCZOS).crop(((mw - V2_W) // 2, (mh - V2_H) // 2, (mw - V2_W) // 2 + V2_W, (mh - V2_H) // 2 + V2_H))
    im.alpha_composite(v2_feather(mono.convert("RGBA")), (0, V2_Y))
    cx, cy, R = W / 2, H / 2 - 20, 330
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    kl = C.ease_out((u - .15) / .55)                               # halfway line grows from the centre out
    if kl > 0:
        for x0, x1 in ((cx - R, cx - R - (cx - R + 40) * kl), (cx + R, cx + R + (W - cx - R + 40) * kl)):
            d.line([(x0, cy), (x1, cy)], fill=C.GOLD1 + (255,), width=6)
    kc = C.ease_out((u - .35) / .7)                                # centre circle draws clockwise from the top
    if kc > 0:
        d.arc([cx - R, cy - R, cx + R, cy + R], -90, -90 + 360 * kc, fill=C.GOLD1 + (255,), width=7)
        spot_a = kc * (1 - clamp((u - .95) / .15))                 # centre spot fades as the wordmark lands
        if spot_a > 0: d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=C.GOLD1 + (int(255 * spot_a),))
    kd = C.ease_out((u - .9) / .4)                                 # dark disc inside the circle + warm glow behind it
    if kd > 0:
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(gl).ellipse([cx - R - 90, cy - R - 90, cx + R + 90, cy + R + 90], fill=C.GOLD2 + (int(95 * kd),))
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(70)))
        disc = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(disc).ellipse([cx - R + 6, cy - R + 6, cx + R - 6, cy + R - 6], fill=(8, 8, 10, int(205 * kd)))
        im.alpha_composite(disc)
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10))); im.alpha_composite(lay)
    ks = (u - 1.0) / .7                                            # shock ring on the hit
    if 0 < ks < 1:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); rr = R + 260 * C.ease_out(ks)
        ImageDraw.Draw(sh).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=C.GOLD1 + (int(200 * (1 - ks)),), width=int(10 * (1 - ks)) + 1)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    kt = C.ease_back((u - 1.0) / .45)
    if kt > 0:
        C.put(im, C.plain("THE", F(C.CAPS, 34), C.GOLD1, spacing=14), cx, cy - 84, clamp(kt))
        C.put(im, C.gold_text("BREAKDOWN", F(C.SERIF_BI, 82), shine=(u - 1.4) / .8), cx, cy + 6, clamp(kt), .7 + .3 * clamp(kt))
        ImageDraw.Draw(im).line([(cx - 120 * clamp(kt), cy + 78), (cx + 120 * clamp(kt), cy + 78)], fill=C.GOLD1 + (200,), width=3)
    ks2 = C.ease_out((u - 1.45) / .5)
    if ks2 > 0:
        C.put(im, C.plain(SLOGAN, F(C.CAPS, 30), (245, 242, 235), spacing=9), cx, cy + R + 70 + 20 * (1 - ks2), ks2)
    if 1.0 <= u < 1.12: im.alpha_composite(Image.new("RGBA", (W, H), (255, 236, 190, int(120 * (1 - (u - 1.0) / .12)))))


def compose_v2(spec, sh, u, fr, gt, T):
    cx, cy, side = G.kf_at(sh["crop"], u); win = Win2(cx, cy, side, spec["src_w"], spec["src_h"])
    band = fr.crop(tuple(int(v) for v in (win.x0, win.y0, win.x0 + win.w, win.y0 + win.h))).resize((V2_W, V2_H), Image.LANCZOS)
    band = ImageEnhance.Contrast(band).enhance(1.06); band = ImageEnhance.Color(band).enhance(1.1)
    band = band.filter(ImageFilter.UnsharpMask(1.2, 60, 3)).convert("RGBA")
    im = backdrop(fr); C.dust(im, gt, n=10)
    if sh.get("card") == "sign":
        signature(im, band, u); return im
    if sh.get("freeze"): band = ImageEnhance.Color(band).enhance(.8)
    band = v2_anns(band, sh, u, win)
    im.alpha_composite(v2_feather(band), (0, V2_Y))
    v2_title(im, spec, sh, u); v2_badges(im, sh)
    if sh.get("stamp") and u >= sh["stamp"]["t0"]:
        ts = u - sh["stamp"]["t0"]; sk = clamp(ts / .18)
        C.put(im, C.stamp(sh["stamp"]["text"], col(sh["stamp"].get("col", "red"))[:3]), W / 2, V2_Y + V2_H * .58, clamp(sk * 1.3), 1.8 - .8 * sk)
    if sh.get("flash_in") and u < .15: im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(220 * (1 - u / .15)))))
    if u < .12 and not sh.get("flash_in"): im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(200 * (1 - u / .12)))))
    return im


# ---------------- render ----------------
def plan(spec):
    out, t = [], 0.0
    for sh in spec["shots"]:
        d = sh["dur"] if sh.get("freeze") or "dur" in sh else (sh["t1"] - sh["t0"]) / sh.get("speed", 1)
        out.append((t, d, sh)); t += d
    return out, t


def compose(spec, sh, u, fr, gt, T):
    if spec.get("style") == "v2": return compose_v2(spec, sh, u, fr, gt, T)
    cx, cy, side = G.kf_at(sh["crop"], u); win = Win(cx, cy, side, spec["src_w"], spec["src_h"])
    band = fr.crop(win.box()).resize((BAND, BAND), Image.LANCZOS)
    band = ImageEnhance.Contrast(band).enhance(1.06); band = ImageEnhance.Color(band).enhance(1.1)
    band = band.filter(ImageFilter.UnsharpMask(1.2, 60, 3)).convert("RGBA")
    if sh.get("freeze"): band = ImageEnhance.Color(band).enhance(.8)
    anns_on(band, sh, u, win)
    im = backdrop(fr); C.dust(im, gt, n=14)
    if sh.get("card") == "intro" or sh.get("card") == "outro":
        dim = ImageEnhance.Brightness(band.convert("RGB")).enhance(.35).convert("RGBA").filter(ImageFilter.GaussianBlur(6))
        band_frame(im, dim); (intro if sh["card"] == "intro" else outro)(im, spec[sh["card"]], u)
    else:
        band_frame(im, band); step_title(im, sh, u)
        if sh.get("stamp") and u >= sh["stamp"]["t0"]:
            ts = u - sh["stamp"]["t0"]; sk = clamp(ts / .18)
            C.put(im, C.stamp(sh["stamp"]["text"], col(sh["stamp"].get("col", "red"))[:3]), W / 2, BAND_Y + BAND * .55, clamp(sk * 1.3), 1.8 - .8 * sk)
        step_counter(im, spec.get("steps", 3), sh.get("step"), u)
        if sh.get("slow") or (sh.get("speed", 1) < .9 and not sh.get("freeze")):
            d = ImageDraw.Draw(im); d.rounded_rectangle([W - 230, BAND_Y + 24, W - 30, BAND_Y + 80], 14, fill=(0, 0, 0, 170), outline=C.GOLD1 + (200,), width=2)
            d.text((W - 130, BAND_Y + 52), "SLOW-MO", font=F(C.CAPS, 28), fill=C.GOLD1, anchor="mm")
        if sh.get("freeze"):
            d = ImageDraw.Draw(im); d.rounded_rectangle([30, BAND_Y + 24, 200, BAND_Y + 80], 14, fill=(0, 0, 0, 170), outline=(255, 255, 255, 160), width=2)
            d.text((115, BAND_Y + 52), "FREEZE", font=F(C.CAPS, 26), fill=(255, 255, 255), anchor="mm")
    header(im, spec, gt / T)
    if sh.get("flash_in") and u < .15: im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(220 * (1 - u / .15)))))
    if u < .12 and not sh.get("flash_in"): im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(200 * (1 - u / .12)))))
    return im


def shot_frames(spec, sh, d):
    n = int(round(d * FPS)); sfps = spec["src_fps"]
    if sh.get("freeze"): idxs, t0, t1 = [0] * n, sh["t0"], sh["t0"] + .1
    else:
        sp = sh.get("speed", 1); idxs = [int(round(i / FPS * sp * sfps)) for i in range(n)]; t0, t1 = sh["t0"], sh["t0"] + d * sp
    return zip(range(n), G.src_frames(spec, t0, t1, idxs))


def render(spec):
    out_dir = Path(spec.get("out_dir", "/home/hovo/Downloads/Football_shorts")); work = out_dir / "work"; work.mkdir(parents=True, exist_ok=True)
    pl, T = plan(spec); vtmp = work / f"{spec['name']}_v.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-vf", "scale=1440:2560:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", str(vtmp)],
                           stdin=subprocess.PIPE)
    for st, d, sh in pl:
        ss = srcspec(spec, sh)
        for i, fr in shot_frames(ss, sh, d):
            enc.stdin.write(compose(ss, sh, i / FPS, fr, st + i / FPS, T).convert("RGB").tobytes())
        print("shot", round(st + d, 2), flush=True)
    enc.stdin.close(); enc.wait()
    out = out_dir / f"{spec['name']}.mp4"; E.mux(spec, vtmp, T, work, out); print(out, round(T, 2))


def sheet(spec, times, path):
    pl, T = plan(spec); ims = []
    for t in times:
        for st, d, sh in pl:
            if t < st + d:
                u = t - st; s_t = sh["t0"] if sh.get("freeze") else sh["t0"] + u * sh.get("speed", 1)
                ss = srcspec(spec, sh); fr = next(G.src_frames(ss, s_t, s_t + .1, [0])); ims.append(compose(ss, sh, u, fr, t, T).convert("RGB").resize((270, 480))); break
    cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols
    out = Image.new("RGB", (270 * cols, 480 * rows)); dd = ImageDraw.Draw(out)
    for i, im in enumerate(ims): out.paste(im, (270 * (i % cols), 480 * (i // cols))); dd.text((270 * (i % cols) + 6, 480 * (i // cols) + 14), f"{times[i]:.1f}", font=F(E.MONO, 22), fill=(0, 255, 255))
    out.save(path, quality=88); print(path)


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); a = sys.argv[2:]
    if "--sheet" in a:
        i = a.index("--sheet"); sheet(spec, [float(x) for x in a[i + 1].split(",")], a[i + 2])
    else: render(spec)
