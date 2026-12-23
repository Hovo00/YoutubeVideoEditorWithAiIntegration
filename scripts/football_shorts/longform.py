"""Long-form (16:9, 1920x1080) cinematic graphics toolkit for football documentaries.

Style: dark stadium with floodlight bokeh, red/blue split light (one colour per player), light rays,
gold serif typography with shine, glass cards, photo "plates" (real photos graded and melted into the
background with feathered masks), rolling odometer counters, progress rings, timelines, ability meters,
stamps, VS flashes, strike-throughs, gold dust, film grain, letterbox bars.
A video is a Python scene script (see /home/hovo/Downloads/Football_shorts/long_aged_better/part1.py)
that calls these primitives per frame; `render()` pipes frames to ffmpeg and mixes voice + music.
"""
import math, random, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops
import engine as E
import cards as C

W, H, FPS = 1920, 1080, 30
F = E.F
GOLD1, GOLD2, RED, BLUE = C.GOLD1, C.GOLD2, (220, 40, 52), (40, 110, 230)
SERIF_BI, SERIF_I, SERIF_B, CAPS = C.SERIF_BI, C.SERIF_I, C.SERIF_B, C.CAPS
clamp, lerp, smooth = E.clamp, E.lerp, E.smooth
ease_out, ease_back = C.ease_out, C.ease_back
gold_text, plain, glass, put = C.gold_text, C.plain, C.glass, C.put


def k_in(t, t0, d=.5): return ease_out((t - t0) / d)
def k_out(t, t1, d=.35): return 1 - ease_out((t - (t1 - d)) / d)


# ---------------- background ----------------
_BG = {}
def stadium(seed=7):
    if seed in _BG: return _BG[seed]
    rnd = random.Random(seed); bw, bh = 2240, 1260
    im = Image.new("RGB", (bw, bh)); d = ImageDraw.Draw(im)
    for y in range(bh):
        k = y / bh; d.line([(0, y), (bw, y)], fill=(int(9 - 3 * k), int(10 - 4 * k), int(18 - 9 * k)))
    lay = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for _ in range(90):
        x, y = rnd.uniform(-40, bw + 40), rnd.uniform(30, 430); r = rnd.uniform(8, 30) * (1.3 - y / 600)
        ld.ellipse([x - r, y - r, x + r, y + r], fill=(255, 236, 200, int(rnd.uniform(30, 120))) if rnd.random() < .6 else (200, 220, 255, int(rnd.uniform(30, 110))))
    for x0 in (260, 860, 1400, 1980):
        for i in range(11):
            for j in range(3): ld.ellipse([x0 + i * 15 - 80, 70 + j * 15, x0 + i * 15 - 70, 80 + j * 15], fill=(255, 250, 235, 235))
    bl = lay.filter(ImageFilter.GaussianBlur(12)); im.paste(bl, (0, 0), bl)
    st = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
    for i in range(12): y = 380 + i * 30; sd.rectangle([0, y, bw, y + 14], fill=(44, 50, 66, 54 - i * 3))
    bl = st.filter(ImageFilter.GaussianBlur(9)); im.paste(bl, (0, 0), bl)
    gl = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); gd = ImageDraw.Draw(gl)
    gd.ellipse([-300, 820, bw + 300, 1700], fill=(18, 66, 56, 100)); gd.ellipse([300, 60, bw - 300, 600], fill=(255, 220, 160, 22))
    bl = gl.filter(ImageFilter.GaussianBlur(140)); im.paste(bl, (0, 0), bl)
    n = Image.effect_noise((bw // 2, bh // 2), 18).resize((bw, bh)).convert("L")
    im = Image.blend(im, ImageChops.multiply(im, Image.merge("RGB", (n, n, n)).point(lambda v: 200 + v // 5)), .5)
    _BG[seed] = im; return im


_GL = {}
def glows(lc, rc, a=110):
    key = (tuple(lc) if lc else None, tuple(rc) if rc else None, a)
    if key not in _GL:
        g = Image.new("RGBA", (W // 4, H // 4), (0, 0, 0, 0)); d = ImageDraw.Draw(g)
        if lc: d.ellipse([-170, -30, 150, 300], fill=tuple(lc) + (a,))
        if rc: d.ellipse([W // 4 - 150, -30, W // 4 + 170, 300], fill=tuple(rc) + (a,))
        _GL[key] = g.filter(ImageFilter.GaussianBlur(45)).resize((W, H), Image.BILINEAR)
    return _GL[key]


_RAYS = []
def rays(t, a=1.0):
    if not _RAYS:
        r = Image.new("L", (W // 2, H // 2), 0); d = ImageDraw.Draw(r)
        for i, (x, w) in enumerate(((260, 40), (420, 26), (560, 60), (700, 30), (820, 46))):
            d.polygon([(x, -10), (x + w, -10), (x + w * 3 - 120, H // 2), (x - 160, H // 2)], fill=40 + 8 * (i % 3))
        _RAYS.append(r.filter(ImageFilter.GaussianBlur(16)).resize((W, H), Image.BILINEAR))
    m = _RAYS[0].point(lambda v: int(v * a * (0.8 + 0.2 * math.sin(t * .8))))
    lay = Image.new("RGBA", (W, H), (255, 235, 200, 0)); lay.putalpha(m); return lay


def background(t, lc=RED, rc=BLUE, ga=110, ray=0.8):
    bg = stadium(); z = 1.04 + 0.025 * math.sin(t * .11)
    cw, ch = int(W * 1.1 / z), int(H * 1.1 / z); ox = int((bg.width - cw) / 2 + 40 * math.sin(t * .07)); oy = int((bg.height - ch) / 2)
    im = bg.crop((ox, oy, ox + cw, oy + ch)).resize((W, H), Image.BILINEAR).convert("RGBA")
    if lc or rc: im.alpha_composite(glows(lc, rc, ga))
    if ray: im.alpha_composite(rays(t, ray))
    return im


_VIG, _GRAIN = [], []
def finish(im, t, i, letter=0.0):
    if not _VIG:
        m = Image.new("L", (W // 4, H // 4), 0); ImageDraw.Draw(m).ellipse([-90, -60, W // 4 + 90, H // 4 + 60], fill=255)
        a = m.filter(ImageFilter.GaussianBlur(40)).resize((W, H)).point(lambda v: int((255 - v) * .85))
        v = Image.new("RGBA", (W, H), (0, 0, 0, 0)); v.putalpha(a); _VIG.append(v)
        for s in range(6):
            g = Image.effect_noise((W // 2, H // 2), 60).resize((W, H)).convert("L")
            _GRAIN.append(Image.merge("RGBA", (g, g, g, Image.new("L", (W, H), 10))))
    im.alpha_composite(_VIG[0]); im.alpha_composite(_GRAIN[i % 6])
    if letter > 0:
        d = ImageDraw.Draw(im); b = int(110 * letter); d.rectangle([0, 0, W, b], fill=(0, 0, 0, 255)); d.rectangle([0, H - b, W, H], fill=(0, 0, 0, 255))
    return im


def dust(im, t, n=34, seed=5, a=1.0):
    rnd = random.Random(seed); lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for i in range(n):
        x0, sp, ph, r = rnd.uniform(0, W), rnd.uniform(15, 50), rnd.uniform(0, 1), rnd.uniform(1.5, 4.2)
        y = H - ((t * sp + ph * H) % (H + 80)); x = x0 + 40 * math.sin(t * .5 + i)
        al = int(a * max(0, 130 + 110 * math.sin(t * 1.7 + i))); d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD1 + (al,))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(1.6))); im.alpha_composite(lay)


# ---------------- photo plates ----------------
_PL = {}
def plate(path, w, h, focus=(0.5, 0.3), zoom=1.0, tint=None, tint_a=0.22, sat=0.85, fade="both", bw=False):
    """Graded photo melted into the scene: cover-crop to w x h around focus, colour grade, feathered alpha."""
    key = (path, w, h, tuple(focus), zoom, tuple(tint) if tint else None, tint_a, sat, fade, bw)
    if key in _PL: return _PL[key]
    ph = Image.open(path).convert("RGB"); sc = max(w / ph.width, h / ph.height) * zoom
    ph = ph.resize((int(ph.width * sc) + 1, int(ph.height * sc) + 1), Image.LANCZOS)
    x0 = int(clamp(focus[0] * ph.width - w / 2, 0, ph.width - w)); y0 = int(clamp(focus[1] * ph.height - h * .38, 0, ph.height - h))
    ph = ph.crop((x0, y0, x0 + w, y0 + h))
    if bw: ph = ImageEnhance.Color(ph).enhance(0)
    ph = ImageEnhance.Contrast(ph).enhance(1.18); ph = ImageEnhance.Color(ph).enhance(sat); ph = ImageEnhance.Brightness(ph).enhance(.92)
    if tint:
        tl = Image.new("RGB", (w, h), tuple(tint)); ph = Image.blend(ph, ImageChops.screen(ph, tl), tint_a)
    m = Image.new("L", (w, h), 255); md = ImageDraw.Draw(m)
    fw = int(w * .22); fh = int(h * .3)
    for i in range(fw):
        a = int(255 * (i / fw) ** 1.4)
        if fade in ("both", "left", "all"): md.line([(i, 0), (i, h)], fill=a)
        if fade in ("both", "right", "all"): md.line([(w - 1 - i, 0), (w - 1 - i, h)], fill=a)
    bot = Image.new("L", (w, h), 255); bd = ImageDraw.Draw(bot)
    for i in range(fh): bd.line([(0, h - 1 - i), (w, h - 1 - i)], fill=int(255 * (i / fh) ** 1.2))
    m = ImageChops.multiply(m, bot)
    if fade == "all":
        top = Image.new("L", (w, h), 255); td = ImageDraw.Draw(top)
        for i in range(fh // 2): td.line([(0, i), (w, i)], fill=int(255 * (i / (fh // 2))))
        m = ImageChops.multiply(m, top)
    out = ph.convert("RGBA"); out.putalpha(m.filter(ImageFilter.GaussianBlur(6)))
    _PL[key] = out; return out


def show(im, img, cx, cy, a=1.0, s=1.0):
    put(im, img, cx, cy, clamp(a), s)


# ---------------- graphics ----------------
_DG = {}
def digit(ch, size, grad=(GOLD1, GOLD2)):
    k = (ch, size, grad)
    if k not in _DG: _DG[k] = gold_text(ch, F(SERIF_B, size), grad=grad)
    return _DG[k]


def odometer(value, size=220, ndig=None, grad=(GOLD1, GOLD2), commas=True):
    """Rolling counter image for a float value (the last digit scrolls); thousands separators."""
    v = max(0.0, value); iv = int(v); frac = v - iv
    s = f"{iv:,}" if commas and iv >= 1000 else str(iv).rjust(ndig or len(str(iv)), "0")
    g0 = digit("0", size, grad); dw = g0.width - 12; dh = g0.height; cw = int(dw * .45)
    out = Image.new("RGBA", (sum(cw if c == "," else dw for c in s) + 40, dh), (0, 0, 0, 0)); x = 0
    for i, ch in enumerate(s):
        if ch == ",":
            x += cw; continue   # thin-space thousands separator (a serif comma renders like an apostrophe)
        a = digit(ch, size, grad)
        if i == len(s) - 1 and frac > 0.02:
            b = digit(str((int(ch) + 1) % 10), size, grad); off = int(frac * dh * .8)
            tmp = Image.new("RGBA", a.size, (0, 0, 0, 0)); tmp.paste(a, (0, -off), a); tmp.paste(b, (0, int(dh * .8) - off), b)
            out.alpha_composite(tmp, (x, 0))
        else:
            out.alpha_composite(a, (x, 0))
        x += dw
    return out


def ring(im, cx, cy, r, frac, col=GOLD1, w=14, track=True):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    if track: d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, 40), width=w)
    if frac > 0: d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * clamp(frac), fill=tuple(col) + (255,), width=w)
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10))); im.alpha_composite(lay)


def shock(im, cx, cy, u, col=GOLD1, rmax=700):
    if not 0 < u < 1: return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); r = rmax * ease_out(u)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=tuple(col) + (int(200 * (1 - u)),), width=int(10 * (1 - u)) + 2)
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(4))); im.alpha_composite(lay)


def flash(im, u, col=(255, 245, 225), a=230):
    if 0 <= u < 1: im.alpha_composite(Image.new("RGBA", (W, H), tuple(col) + (int(a * (1 - u) ** 2),)))


def kicker(im, text, cx, cy, a=1.0, col=GOLD1, size=30, line=True):
    s = plain(text, F(CAPS, size), col, spacing=7); put(im, s, cx, cy, a)
    if line and a > 0:
        d = ImageDraw.Draw(im); L = 120 * a
        d.line([(cx - s.width / 2 - 30 - L, cy), (cx - s.width / 2 - 30, cy)], fill=GOLD2 + (int(220 * a),), width=2)
        d.line([(cx + s.width / 2 + 30, cy), (cx + s.width / 2 + 30 + L, cy)], fill=GOLD2 + (int(220 * a),), width=2)


def italic(im, text, cx, cy, size=64, a=1.0, col=(240, 236, 228)):
    put(im, plain(text, F(SERIF_I, size), col, glow=3), cx, cy, a)


def headline(im, text, cx, cy, size=150, a=1.0, shine=None, s=1.0, font=SERIF_BI):
    put(im, gold_text(text, F(font, size), shine=shine), cx, cy, a, s)


def strike(im, x0, y, x1, k, col=RED, w=10):
    if k <= 0: return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line([(x0, y + 6), (lerp(x0, x1, ease_out(k)), y - 6)], fill=tuple(col) + (255,), width=w)
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6))); im.alpha_composite(lay)


def stamp(im, text, cx, cy, u, col=RED, rot=-7, size=1.0):
    if u <= 0: return
    sk = clamp(u / .18); put(im, C.stamp(text, col, rot), cx, cy, clamp(sk * 1.3), (1.9 - .9 * sk) * size)


def glass_card(w, h, tint=GOLD2, edge=None, r=26):
    return glass(w, h, r=r, tint=tint, edge=edge or (GOLD1 + (120,)), fill_a=24)


def meter(im, x, y, w, label, level, col=GOLD1, a=1.0):
    if a < .02: return
    d = ImageDraw.Draw(im)
    d.text((x, y - 34), label, font=F(CAPS, 28), fill=(235, 230, 220, int(255 * a)), anchor="ls")
    d.rounded_rectangle([x, y, x + w, y + 22], 11, fill=(255, 255, 255, int(40 * a)))
    if level > 0:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle([x, y, x + max(22, w * level), y + 22], 11, fill=tuple(col) + (int(255 * a),))
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(8))); im.alpha_composite(lay)
    d.text((x + w + 20, y + 11), f"{int(round(level * 100))}%", font=F(SERIF_B, 34), fill=tuple(col) + (int(255 * a),), anchor="lm")


# ---------------- render ----------------
def render(scene_fn, T, out, voice=None, music=None, crf=18):
    """scene_fn(t, i) -> RGBA 1920x1080 frame. voice: [(wav, t0)], music: wav path."""
    out = Path(out); vtmp = out.with_name(out.stem + "_v.mp4"); n = int(round(T * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p", str(vtmp)], stdin=subprocess.PIPE)
    for i in range(n):
        enc.stdin.write(scene_fn(i / FPS, i).convert("RGB").tobytes())
        if i % 150 == 0: print(f"frame {i}/{n}", flush=True)
    enc.stdin.close(); enc.wait()
    ins, fc = [], []
    for j, (w, t0) in enumerate(voice or []):
        ins += ["-i", str(w)]; fc.append(f"[{j + 1}:a]aresample=48000,adelay={int(t0 * 1000)}:all=1[v{j}]")
    nv = len(voice or []); mix = "".join(f"[v{j}]" for j in range(nv))
    fc.append(f"{mix}amix=inputs={nv}:normalize=0:duration=longest,volume=3.5dB[vo]")
    ins += ["-i", str(music)]; fc.append(f"[{nv + 1}:a]aresample=48000,atrim=0:{T:.3f},asetpts=PTS-STARTPTS,volume=-16dB,afade=out:st={T - 1.5:.2f}:d=1.5[mu]")
    fc.append(f"[vo][mu]amix=inputs=2:normalize=0:duration=longest,atrim=0:{T:.3f},alimiter=limit=0.89,loudnorm=I=-14:TP=-1.5[a]")
    E.run(["ffmpeg", "-v", "error", "-y", "-i", str(vtmp), *ins, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)])
    print(out, T)
