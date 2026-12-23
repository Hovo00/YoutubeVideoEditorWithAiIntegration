"""Pitch-board engine for faceless football Shorts (1080x1920, 30 fps).

One JSON spec per Short. Scenes play back to back:
  title  - big two-colour text over a dimmed pitch
  board  - animated 2D pitch: players (keyframed, eased), ball, arrows, zones, spotlight,
           gap markers, step counter, text beats, slow motion via a time map
  outro  - chip + title + question card

Frames are drawn with PIL and piped as rawvideo to ffmpeg. Music is synthesized by music.py
(numpy, run with the project venv) unless the spec points at a wav. Optional voice-over:
spec["voice"] = [{"wav": path, "t": seconds}, ...] (pre-made wavs; the music is ducked under them).

Pitch coordinates are metres: x 0..68 across, y 0..105 along; the attacked goal is at y=105 (top).
Run:  python3 engine.py spec.json [--draft] [--sheet t1,t2,...]   (sheet = contact sheet of those times)
"""
import json, math, subprocess, sys, os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
VPY = str(PROJ / ".venv/bin/python")
W, H, FPS = 1080, 1920, 30
NOTO = "/usr/share/fonts/truetype/noto/"
CAP, BOLD, MONO = NOTO + "NotoSansDisplay-ExtraCondensedBlack.ttf", NOTO + "NotoSansDisplay-Bold.ttf", NOTO + "NotoSansMono-CondensedExtraBold.ttf"
COL = {"white": (255, 255, 255), "yellow": (255, 214, 0), "red": (235, 45, 58), "cyan": (80, 220, 255),
       "green": (60, 230, 130), "orange": (255, 140, 30), "grey": (150, 160, 170), "ink": (246, 244, 236)}
BX0, BY0, BX1, BY1 = 0, 440, W, 1560          # board rectangle on screen
BCX, BCY = (BX0 + BX1) / 2, (BY0 + BY1) / 2
_F = {}


def F(p, s):
    if (p, s) not in _F: _F[(p, s)] = ImageFont.truetype(p, int(s))
    return _F[(p, s)]


def col(c, a=255):
    c = COL.get(c, c) if isinstance(c, str) else tuple(c)
    return tuple(c[:3]) + (int(a),)


def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def smooth(u): u = clamp(u); return u * u * (3 - 2 * u)
def lerp(a, b, u): return a + (b - a) * u
def pop(t, d=.25): return clamp(t / d)


def pwl(pairs, t):
    """Piecewise-linear lookup in [[t, v...], ...]; returns list of values."""
    if t <= pairs[0][0]: return list(pairs[0][1:])
    for a, b in zip(pairs, pairs[1:]):
        if t <= b[0]:
            u = (t - a[0]) / max(1e-6, b[0] - a[0]); return [lerp(x, y, u) for x, y in zip(a[1:], b[1:])]
    return list(pairs[-1][1:])


def spline(kf, t, ease="cr"):
    """Keyframes [[t, x, y], ...] -> (x, y). 'cr' = Catmull-Rom (flowing run), 'step' = smoothstep stops."""
    if t <= kf[0][0]: return kf[0][1], kf[0][2]
    if t >= kf[-1][0]: return kf[-1][1], kf[-1][2]
    i = max(k for k in range(len(kf) - 1) if kf[k][0] <= t)
    p1, p2 = kf[i], kf[i + 1]; u = (t - p1[0]) / max(1e-6, p2[0] - p1[0])
    if ease == "step" or len(kf) == 2:
        u = smooth(u) if ease == "step" else u
        return lerp(p1[1], p2[1], u), lerp(p1[2], p2[2], u)
    p0, p3 = kf[max(0, i - 1)], kf[min(len(kf) - 1, i + 2)]
    def cr(a, b, c, d): return 0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (-a + 3 * b - 3 * c + d) * u ** 3)
    return cr(p0[1], p1[1], p2[1], p3[1]), cr(p0[2], p1[2], p2[2], p3[2])


# ---------------- camera ----------------
class Cam:
    def __init__(self, cx, cy, wm):
        self.cx, self.cy = cx, cy; self.s = (BX1 - BX0 - 40) / wm
    def pt(self, p): return BCX + (p[0] - self.cx) * self.s, BCY - (p[1] - self.cy) * self.s
    def key(self): return (round(self.cx, 1), round(self.cy, 1), round(self.s, 2))


def cam_at(sc, t):
    c = sc.get("cam", [[0, 34, 80, 60]])
    cx, cy, wm = pwl([[k[0]] + k[1:] for k in c], t) if len(c) > 1 else c[0][1:]
    if len(c) > 1:  # eased camera between keys
        i = max([k for k in range(len(c)) if c[k][0] <= t] or [0])
        if i < len(c) - 1:
            a, b = c[i], c[i + 1]; u = smooth((t - a[0]) / max(1e-6, b[0] - a[0]))
            cx, cy, wm = [lerp(x, y, u) for x, y in zip(a[1:], b[1:])]
    return Cam(cx, cy, wm)


# ---------------- pitch ----------------
def pitch_lines():
    L = [[(0, 0), (68, 0), (68, 105), (0, 105), (0, 0)], [(0, 52.5), (68, 52.5)]]
    circ = lambda cx, cy, r, a0=0, a1=360, n=72: [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)))
                                               for a in [a0 + (a1 - a0) * k / n for k in range(n + 1)]]
    L.append(circ(34, 52.5, 9.15))
    for y0, sg in ((0, 1), (105, -1)):
        L.append([(13.84, y0), (13.84, y0 + sg * 16.5), (54.16, y0 + sg * 16.5), (54.16, y0)])
        L.append([(24.84, y0), (24.84, y0 + sg * 5.5), (43.16, y0 + sg * 5.5), (43.16, y0)])
        L.append([(30.34, y0), (30.34, y0 - sg * 2.2), (37.66, y0 - sg * 2.2), (37.66, y0)])
        sp = y0 + sg * 11; d = math.degrees(math.acos(5.5 / 9.15))
        L.append(circ(34, sp, 9.15, 90 * sg - (90 - d), 90 * sg + (90 - d), 30))
        L.append(circ(34, sp, 0.25))
    L.append(circ(34, 52.5, 0.3))
    for cx, cy, a in ((0, 0, 0), (68, 0, 90), (68, 105, 180), (0, 105, 270)): L.append(circ(cx, cy, 1, a, a + 90, 10))
    return L


_PITCH = {}
def pitch(cam, glow=1.0):
    k = cam.key() + (glow,)
    if k in _PITCH: return _PITCH[k]
    if len(_PITCH) > 40: _PITCH.clear()
    im = Image.new("RGBA", (W, BY1 - BY0), (8, 12, 14, 255)); d = ImageDraw.Draw(im)
    off = lambda p: (p[0], p[1] - BY0)
    for i in range(20):  # mowing stripes
        a, b = cam.pt((0, i * 5.25)), cam.pt((68, (i + 1) * 5.25))
        d.rectangle([off(a)[0], off(b)[1], off(b)[0], off(a)[1]], fill=(14, 34, 30, 255) if i % 2 else (12, 30, 27, 255))
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    w = max(3, int(0.14 * cam.s))
    for ln in pitch_lines():
        ld.line([off(cam.pt(p)) for p in ln], fill=(150, 255, 220, int(200 * glow)), width=w, joint="curve")
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(9))); im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(3)))
    im.alpha_composite(lay)
    # vignette
    v = Image.new("L", im.size, 0); vd = ImageDraw.Draw(v)
    vd.rectangle([0, 0, im.width, im.height], fill=120); vd.ellipse([-120, -60, im.width + 120, im.height + 60], fill=0)
    im.paste((0, 0, 0, 255), (0, 0), v.filter(ImageFilter.GaussianBlur(90)))
    _PITCH[k] = im
    return im


# ---------------- scene state ----------------
def mtime(sc, t):
    tm = sc.get("tmap")
    if not tm: return t, 1.0
    m = pwl(tm, t)[0]; m2 = pwl(tm, t + 1 / FPS)[0]
    return m, (m2 - m) * FPS


def player_pos(sc, pid, m):
    p = sc["players"][pid]; return spline(p["kf"], m, p.get("ease", "cr"))


def ball_pos(sc, m):
    b = sc.get("ball")
    if not b: return None
    kf = b["kf"]
    res = lambda k, tt: player_pos(sc, k[1], tt) if isinstance(k[1], str) else (k[1], k[2])
    lead = lambda k, tt: (lambda p: (p[0] + b.get("lead", [0, 0.9])[0], p[1] + b.get("lead", [0, 0.9])[1]))(res(k, tt)) if isinstance(k[1], str) else res(k, tt)
    if m <= kf[0][0]: return lead(kf[0], m)
    for a, c in zip(kf, kf[1:]):
        if m <= c[0]:
            if isinstance(a[1], str) and isinstance(c[1], str) and a[1] == c[1]: return lead(a, m)
            u = (m - a[0]) / max(1e-6, c[0] - a[0]); u = 1 - (1 - u) ** 1.6
            p, q = lead(a, a[0]), lead(c, c[0]); return lerp(p[0], q[0], u), lerp(p[1], q[1], u)
    return lead(kf[-1], m)


def bez(pts, n=48):
    if len(pts) == 2: return [(lerp(pts[0][0], pts[1][0], k / n), lerp(pts[0][1], pts[1][1], k / n)) for k in range(n + 1)]
    if len(pts) == 3:
        p0, p1, p2 = pts
        return [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0], (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1])
                for u in (k / n for k in range(n + 1))]
    return list(pts)


def dashed(d, pts, fill, width, dash=26, gap=18):
    acc, on = 0.0, True; cur = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1]); pos = 0.0
        while L - pos > 1e-6:
            step = min((dash if on else gap) - acc, L - pos); pos += step; acc += step
            q = (a[0] + (b[0] - a[0]) * pos / L, a[1] + (b[1] - a[1]) * pos / L)
            if on: cur.append(q)
            if acc >= (dash if on else gap) - 1e-6:
                if on and len(cur) > 1: d.line(cur, fill=fill, width=width)
                on = not on; acc = 0.0; cur = [q]
    if on and len(cur) > 1: d.line(cur, fill=fill, width=width)


def head(d, pts, fill, width, size):
    (x1, y1), (x2, y2) = pts[max(0, len(pts) - 5)], pts[-1]; ang = math.atan2(y2 - y1, x2 - x1)
    d.polygon([(x2 + size * 0.4 * math.cos(ang), y2 + size * 0.4 * math.sin(ang)),
               (x2 + size * math.cos(ang + 2.6), y2 + size * math.sin(ang + 2.6)),
               (x2 + size * math.cos(ang - 2.6), y2 + size * math.sin(ang - 2.6))], fill=fill)


# ---------------- board scene ----------------
def draw_board(spec, sc, t):
    cam = cam_at(sc, t); m, slope = mtime(sc, t)
    im = pitch(cam, sc.get("glow", 1.0)).copy()
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    P = lambda p: (lambda q: (q[0], q[1] - BY0))(cam.pt(p))
    pos = {pid: player_pos(sc, pid, m) for pid in sc.get("players", {})}
    anns = [a for a in sc.get("anns", []) if a.get("t0", 0) <= t <= a.get("t1", 1e9)]
    # zones (under everything)
    for a in anns:
        if a["kind"] != "zone": continue
        k = pop(t - a.get("t0", 0), a.get("dur", .35)); c = a.get("col", "yellow")
        pul = 0.75 + 0.25 * math.sin(6 * (t - a.get("t0", 0)))
        if "r" in a:
            ctr = pos[a["at"]] if isinstance(a.get("at"), str) else a["c"]; x, y = P(ctr); r = a["r"] * cam.s * (0.6 + 0.4 * k)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col(c, 55 * k * pul), outline=col(c, 220 * k), width=5)
        else:
            pts = [P(p) for p in a["poly"]]
            d.polygon(pts, fill=col(c, 60 * k * pul)); d.line(pts + [pts[0]], fill=col(c, 220 * k), width=5)
        if a.get("text"):
            x, y = P(a.get("label_at", a.get("c", (0, 0)) if "label_at" in a or "c" in a else pos[a["at"]]))
            f = F(CAP, 50); tw = f.getlength(a["text"])
            d.text((clamp(x, tw / 2 + 20, W - tw / 2 - 20), y), a["text"], font=f, fill=col(c, 255 * k), anchor="mm", stroke_width=5, stroke_fill=(6, 8, 10, int(255 * k)))
    # player trails
    for pid, p in sc.get("players", {}).items():
        if not p.get("trail"): continue
        m0 = p["kf"][0][0]; n = 40; pts = [P(player_pos(sc, pid, m0 + (m - m0) * i / n)) for i in range(n + 1)]
        if m > m0 + .05: dashed(d, pts, col(p.get("trail_col", "white"), 150), 6, 14, 12)
    # arrows
    for a in anns:
        if a["kind"] not in ("arrow", "path", "gap"): continue
        k = pop(t - a.get("t0", 0), a.get("dur", .6)); c = col(a.get("col", "white")); wdt = a.get("w", 9)
        if a["kind"] == "gap":
            p, q = pos[a["a"]], pos[a["b"]]; pts = [P(p), P(q)]
            mx, my = (pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2
            hx, hy = (pts[1][0] - pts[0][0]) / 2 * k, (pts[1][1] - pts[0][1]) / 2 * k
            seg = [(mx - hx, my - hy), (mx + hx, my + hy)]
            dashed(d, seg, c, 7, 16, 10)
            if k >= 1:
                for e, o in ((seg[1], seg[0]), (seg[0], seg[1])): head(d, [o, e], c, 6, 26)
                if a.get("text"):
                    f = F(CAP, 46); s = a["text"]
                    if a.get("metres"): s = s.replace("{m}", f"{math.hypot(p[0] - q[0], p[1] - q[1]):.0f}")
                    tw = f.getlength(s); ox, oy = a.get("off", [0, -50])
                    d.rounded_rectangle([mx + ox - tw / 2 - 14, my + oy - 30, mx + ox + tw / 2 + 14, my + oy + 30], 10, fill=c)
                    d.text((mx + ox, my + oy), s, font=f, fill=(10, 10, 12, 255), anchor="mm")
            continue
        if a["kind"] == "path":
            pl = a["pid"]; n = 40; pts = [P(player_pos(sc, pl, a["m0"] + (a["m1"] - a["m0"]) * i / n)) for i in range(n + 1)]
        else:
            pts = [P(p) for p in bez(a["pts"])]
        seg = pts[:max(2, int(round(len(pts) * k)))]
        if a.get("style", "solid") == "dash": dashed(d, seg, c, wdt)
        else: d.line(seg, fill=c, width=wdt, joint="curve")
        if a.get("head", True) and len(seg) > 3: head(d, seg, c, wdt, wdt * 4.2)
    # glow pass for drawn shapes
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(8))); im.alpha_composite(lay)
    # spotlight
    for a in anns:
        if a["kind"] != "spot": continue
        k = pop(t - a.get("t0", 0), .3) * (1 - pop(t - a.get("t1", 1e9) + .3, .3))
        x, y = P(pos[a["pid"]] if "pid" in a else a["c"]); r = a.get("r", 7) * cam.s
        sw, sh = im.width // 4, im.height // 4
        mk = Image.new("L", (sw, sh), int(170 * k)); ImageDraw.Draw(mk).ellipse([(x - r) / 4, (y - r) / 4, (x + r) / 4, (y + r) / 4], fill=0)
        im.paste((0, 0, 0, 255), (0, 0), mk.filter(ImageFilter.GaussianBlur(10)).resize(im.size))
    # players
    d = ImageDraw.Draw(im); teams = spec["teams"]
    r0 = clamp(0.95 * cam.s, 20, 42)
    order = sorted(pos, key=lambda q: sc["players"][q].get("key", False))
    for pid in order:
        p = sc["players"][pid]; tm = teams[p["team"]]; x, y = P(pos[pid])
        a_in = pop(t - p.get("t_in", -1), .3)
        if a_in <= 0: continue
        dim = 0.35 if p.get("dim_after") is not None and m >= p["dim_after"] else 1.0
        r = r0 * (1.25 if p.get("key") else 1)
        if p.get("key"):
            g = Image.new("RGBA", (int(r * 6), int(r * 6)), (0, 0, 0, 0)); gd = ImageDraw.Draw(g); c = g.width / 2
            pr = r * (1.5 + 0.15 * math.sin(t * 7))
            gd.ellipse([c - pr, c - pr, c + pr, c + pr], outline=col("yellow", 230), width=7)
            g = g.filter(ImageFilter.GaussianBlur(5)); im.alpha_composite(g, (int(x - c), int(y - c)))
            d.ellipse([x - pr, y - pr, x + pr, y + pr], outline=col("yellow", 255), width=4)
        fill = col(tm["fill"], 255 * a_in * dim); edge = col(tm.get("edge", "white"), 255 * a_in * dim)
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=edge, width=4)
        if p.get("num"): d.text((x, y), str(p["num"]), font=F(CAP, r * 1.2), fill=col(tm.get("text", "white"), 255 * a_in * dim), anchor="mm")
        if p.get("name"):
            f = F(CAP, 40 if p.get("key") else 34); s = p["name"]; tw = f.getlength(s)
            ly = y + r + 30 if not p.get("label_up") else y - r - 30
            d.rounded_rectangle([x - tw / 2 - 12, ly - 24, x + tw / 2 + 12, ly + 24], 9,
                                fill=col("yellow", 245 * a_in) if p.get("key") else (10, 12, 16, int(215 * a_in * dim)))
            d.text((x, ly), s, font=f, fill=(12, 12, 14, int(255 * a_in)) if p.get("key") else col(tm.get("label", tm["fill"]), 255 * a_in * dim), anchor="mm")
    # ball
    b = ball_pos(sc, m)
    if b and t >= sc["ball"].get("t_in", -1):
        x, y = P(b); rb = clamp(0.42 * cam.s, 10, 20)
        g = Image.new("RGBA", (int(rb * 6), int(rb * 6)), (0, 0, 0, 0)); c = g.width / 2
        ImageDraw.Draw(g).ellipse([c - rb * 1.6, c - rb * 1.6, c + rb * 1.6, c + rb * 1.6], fill=(255, 255, 255, 150))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(6)), (int(x - c), int(y - c)))
        d.ellipse([x - rb, y - rb, x + rb, y + rb], fill=(255, 255, 255, 255), outline=(20, 20, 20, 255), width=3)
    # flash (goal)
    for a in anns:
        if a["kind"] == "flash":
            k = 1 - clamp((t - a["t0"]) / a.get("dur", .5))
            if k > 0: im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(105 * k))))
    # slow-mo badge
    if sc.get("slow_badge") and 0.01 < slope < 0.9:  # off by default
        s = f"SLOW-MO x{slope:.1f}"; f = F(MONO, 34); tw = f.getlength(s)
        d.rounded_rectangle([W - tw - 70, 22, W - 30, 80], 12, fill=(0, 0, 0, 190), outline=col("cyan"), width=3)
        d.text((W - 50 - tw / 2, 51), s, font=f, fill=col("cyan"), anchor="mm")
    if sc.get("badge"):
        s = sc["badge"]; f = F(MONO, 34); tw = f.getlength(s)
        d.rounded_rectangle([30, 22, 70 + tw, 80], 12, fill=(0, 0, 0, 190), outline=col("yellow"), width=3)
        d.text((50 + tw / 2, 51), s, font=f, fill=col("yellow"), anchor="mm")
    return im


# ---------------- overlays ----------------
def text_beat(im, tb, t, y0=None):
    """tb = {"t0","t1","lines": [[[text, colour], ...], ...], "size", "y"}"""
    k = pop(t - tb["t0"], .18) * (1 - pop(t - tb["t1"] + .18, .18))
    if k <= 0: return
    lines = tb["lines"]; sz = tb.get("size", 96); f = F(CAP, sz)
    full = lambda ln: sum(f.getlength(s) for s, _ in ln)
    while max(full(ln) for ln in lines) > W - 90 and sz > 40: sz -= 4; f = F(CAP, sz)
    sc = 1 + 0.12 * (1 - pop(t - tb["t0"], .14))
    lh = int(sz * 1.08); hh = lh * len(lines) + 40
    tmp = Image.new("RGBA", (W, hh), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    for i, ln in enumerate(lines):
        x = W / 2 - full(ln) / 2; y = 20 + lh * i + lh / 2
        for s, c in ln:
            d.text((x, y), s, font=f, fill=col(c), anchor="lm", stroke_width=7, stroke_fill=(6, 8, 10)); x += f.getlength(s)
    if sc != 1: tmp = tmp.resize((int(W * sc), int(hh * sc)), Image.LANCZOS)
    if k < 1: tmp.putalpha(tmp.getchannel("A").point(lambda v: int(v * k)))
    y = tb.get("y", 300 if y0 is None else y0)
    im.alpha_composite(tmp, (int(W / 2 - tmp.width / 2), int(y - tmp.height / 2)))


def steps(im, st, t):
    n = len(st["at"]); cur = max([i for i, a in enumerate(st["at"]) if a <= t] or [-1])
    if cur < 0 or t > st.get("t1", 1e9): return
    d = ImageDraw.Draw(im); y = st.get("y", 1640); gap = 200; x0 = W / 2 - gap * (n - 1) / 2
    for i in range(n):
        x = x0 + i * gap; on = i == cur; done = i < cur
        if i < n - 1:
            ax = x + 52; d.line([(ax, y), (ax + gap - 104, y)], fill=col("white" if done else "grey", 220 if done else 110), width=6)
            head(d, [(ax, y), (ax + gap - 104, y)], col("white" if done else "grey", 220 if done else 110), 6, 22)
        r = 46 if on else 38
        d.ellipse([x - r, y - r, x + r, y + r], fill=col("yellow") if on else ((240, 240, 240, 255) if done else (30, 34, 40, 255)),
                  outline=col("yellow" if on else "grey"), width=4)
        d.text((x, y + 2), str(i + 1), font=F(CAP, 60 if on else 48), fill=(12, 12, 14, 255) if (on or done) else col("grey"), anchor="mm")


def header(im, spec, frac):
    d = ImageDraw.Draw(im); s = spec.get("chip", "GENIUS MOMENT"); f = F(CAP, 54); tw = f.getlength(s)
    d.rounded_rectangle([40, 70, 40 + tw + 44, 140], 12, fill=col("red")); d.text((62 + tw / 2, 105), s, font=f, fill=(255, 255, 255), anchor="mm")
    if spec.get("header"): d.text((40 + tw + 70, 105), spec["header"], font=F(MONO, 34), fill=col("ink"), anchor="lm")
    d.rectangle([0, 0, W, 10], fill=(30, 30, 34)); d.rectangle([0, 0, int(W * frac), 10], fill=col("yellow"))


def bg():
    im = Image.new("RGBA", (W, H), (6, 8, 10, 255)); d = ImageDraw.Draw(im)
    for y in range(0, H, 4): c = int(6 + 8 * (1 - abs(y - H / 2) / (H / 2))); d.rectangle([0, y, W, y + 4], fill=(c, c + 2, c + 3, 255))
    return im


_PH = {}
def photo(im, ph, t):
    """Still-image card over the board: {"src","t0","t1","circle":[fx,fy,fr] (fractions of the image),"tag","y","w","tilt"}."""
    if not (ph["t0"] <= t <= ph["t1"]): return
    tin, tout = t - ph["t0"], ph["t1"] - t
    k = pop(tin, .22) * pop(tout, .2)
    if ph["src"] not in _PH: _PH[ph["src"]] = Image.open(ph["src"]).convert("RGBA")
    src = _PH[ph["src"]]; w = ph.get("w", 980); h = int(w * src.height / src.width); b = 12
    card = Image.new("RGBA", (w + 2 * b, h + 2 * b), (245, 245, 245, 255))
    card.alpha_composite(src.resize((w, h), Image.LANCZOS), (b, b)); d = ImageDraw.Draw(card)
    if ph.get("circle"):
        fx, fy, fr = ph["circle"]; cx, cy, r = b + fx * w, b + fy * h, fr * w
        kk = pop(tin - .3, .45); a1 = -90 + 360 * kk
        if kk > 0: d.arc([cx - r, cy - r, cx + r, cy + r], -90, a1, fill=col("yellow"), width=9)
    s = ph.get("tag", "REAL MOMENT"); f = F(CAP, 46); tw = f.getlength(s)
    d.rounded_rectangle([b + 14, b + 14, b + 44 + tw, b + 74], 10, fill=col("red")); d.text((b + 29 + tw / 2, b + 44), s, font=f, fill=(255, 255, 255), anchor="mm")
    card = card.rotate(ph.get("tilt", -2), resample=Image.BICUBIC, expand=True)
    sc = 0.86 + 0.14 * smooth(pop(tin, .25))
    card = card.resize((int(card.width * sc), int(card.height * sc)), Image.BICUBIC)
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0)); sh.putalpha(card.getchannel("A").point(lambda v: int(v * .6 * k)))
    if k < 1: card.putalpha(card.getchannel("A").point(lambda v: int(v * k)))
    im.alpha_composite(Image.new("RGBA", (W, BY1 - BY0), (0, 0, 0, int(150 * k))), (0, BY0))
    y = ph.get("y", BY0 + 40 + card.height // 2)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)), (int(W / 2 - card.width / 2 + 8), int(y - card.height / 2 + 14)))
    im.alpha_composite(card, (int(W / 2 - card.width / 2), int(y - card.height / 2)))


_BG = []
def frame(spec, sc, t, T, gt):
    if not _BG: _BG.append(bg())
    im = _BG[0].copy()
    if sc["type"] == "board":
        im.alpha_composite(draw_board(spec, sc, t), (0, BY0))
    elif sc["type"] in ("title", "outro"):
        if sc.get("pitch_cam"):
            p = pitch(Cam(*sc["pitch_cam"]), .5).copy(); p.alpha_composite(Image.new("RGBA", p.size, (0, 0, 0, 120))); im.alpha_composite(p, (0, BY0))
        d = ImageDraw.Draw(im)
        if sc["type"] == "outro":
            k = pop(t, .3); s = spec.get("chip", "GENIUS MOMENT"); f = F(CAP, 70); tw = f.getlength(s)
            d.rounded_rectangle([W / 2 - tw / 2 - 30, 560, W / 2 + tw / 2 + 30, 650], 14, fill=col("red", 255 * k))
            d.text((W / 2, 605), s, font=f, fill=(255, 255, 255, int(255 * k)), anchor="mm")
    for ph in sc.get("photos", []): photo(im, ph, t)
    for tb in sc.get("texts", []): text_beat(im, tb, t)
    if sc.get("steps"): steps(im, sc["steps"], t)
    header(im, spec, gt / T)
    fi = sc.get("fade_in", .2)
    if t < fi: im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (1 - t / fi)))))
    return im


# ---------------- audio ----------------
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(r.stderr[-2500:]); raise SystemExit(1)
    return r.stdout


def music(spec, T, work):
    mu = spec.get("music", {})
    if mu.get("path"): return mu["path"]
    out = work / f"{spec['name']}_music.wav"
    args = [VPY, str(HERE / "music.py"), str(out), f"{T:.2f}", "--bpm", str(mu.get("bpm", 124)), "--seed", str(mu.get("seed", 7)),
            "--hits", ",".join(f"{h:.2f}" for h in mu.get("hits", [])), "--slow", ";".join(f"{a:.2f}-{b:.2f}" for a, b in mu.get("slow", []))]
    run(args); return str(out)


def mux(spec, vtmp, T, work, out):
    inputs = ["-i", music(spec, T, work)]; mu = spec.get("music", {}); voice = spec.get("voice", [])
    db = mu.get("db", -3 if not voice else -15)
    fc = [f"[1:a]atrim=0:{T:.3f},asetpts=PTS-STARTPTS,aresample=48000,volume={db}dB,afade=out:st={T - 1.2:.2f}:d=1.2[m]"]
    mix = "[m]"
    for i, v in enumerate(voice):
        inputs += ["-i", v["wav"]]; fc.append(f"[{i + 2}:a]aresample=48000,adelay={int(v['t'] * 1000)}:all=1[v{i}]"); mix += f"[v{i}]"
    fc.append(mix + f"amix=inputs={1 + len(voice)}:normalize=0:duration=first,atrim=0:{T:.3f},loudnorm=I=-14:TP=-1.5[out]")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(vtmp), *inputs, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[out]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)])


# ---------------- render ----------------
def timeline(spec):
    tl, t = [], 0.0
    for sc in spec["scenes"]: tl.append((t, sc)); t += sc["dur"]
    return tl, t


def at(spec, gt):
    tl, T = timeline(spec)
    for t0, sc in reversed(tl):
        if gt >= t0: return frame(spec, sc, gt - t0, T, gt)


def render(spec, draft=False):
    out_dir = Path(spec.get("out_dir", "/home/hovo/Downloads/Football_shorts")); out_dir.mkdir(parents=True, exist_ok=True)
    work = out_dir / "work"; work.mkdir(exist_ok=True)
    tl, T = timeline(spec); name = spec["name"] + ("_draft" if draft else "")
    vtmp = work / f"{name}_v.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast" if draft else "medium", "-crf", "24" if draft else "17",
                            "-pix_fmt", "yuv420p", str(vtmp)], stdin=subprocess.PIPE)
    n = int(round(T * FPS))
    for i in range(n):
        gt = i / FPS; t0, sc = [x for x in tl if gt >= x[0]][-1]
        enc.stdin.write(frame(spec, sc, gt - t0, T, gt).convert("RGB").tobytes())
        if i % 150 == 0: print(f"frame {i}/{n}", flush=True)
    enc.stdin.close(); enc.wait()
    out = out_dir / f"{name}.mp4"; mux(spec, vtmp, T, work, out); print(out, round(T, 2))


def sheet(spec, times, path):
    ims = [at(spec, t).convert("RGB").resize((270, 480)) for t in times]
    cols = min(len(ims), 5); rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (270 * cols, 480 * rows)); d = ImageDraw.Draw(sh)
    for i, im in enumerate(ims):
        sh.paste(im, (270 * (i % cols), 480 * (i // cols))); d.text((270 * (i % cols) + 6, 480 * (i // cols) + 14), f"{times[i]:.1f}s", font=F(MONO, 22), fill=(0, 255, 255))
    sh.save(path, quality=85); print(path)


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); a = sys.argv[2:]
    if "--sheet" in a:
        ts = [float(x) for x in a[a.index("--sheet") + 1].split(",")]
        sheet(spec, ts, a[a.index("--sheet") + 2] if len(a) > a.index("--sheet") + 2 else "sheet.jpg")
    else:
        render(spec, draft="--draft" in a)
