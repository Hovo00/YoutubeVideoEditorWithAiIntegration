"""Footage engine: "200 IQ moment" Shorts drawn over real match footage (1080x1920, 30 fps).

Each shot takes a piece of the source video (or a freeze of one frame), crops a 9:16 window from it
(keyframed: centre + height, in source pixels, eased) and draws on top: tracked name tags, glowing
"*TEXT*" beats, circles, curved arrows, lines, a lightbulb "IDEA" icon, a "200 IQ" brain badge,
spotlight, flash cuts. Annotation coordinates are SOURCE pixels and follow the crop.
Other creators' watermarks are removed with ffmpeg delogo (spec "delogo": [[x, y, w, h], ...]);
their captions/stickers are avoided by keeping the crop window away from them.
Music and mixing come from engine.py (synthesized track; optional voice the same way).

Run:  python3 footage.py spec.json [--sheet t1,t2,... out.jpg]
"""
import json, math, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops
import engine as E
from engine import F, CAP, BOLD, MONO, col, pop, smooth, lerp, clamp, bez, head, dashed

W, H, FPS = 1080, 1920, 30


def kf_at(kf, u):
    """[[u, a, b, c...], ...] eased (smoothstep) between keys."""
    if u <= kf[0][0]: return kf[0][1:]
    for a, b in zip(kf, kf[1:]):
        if u <= b[0]:
            k = smooth((u - a[0]) / max(1e-6, b[0] - a[0])); return [lerp(x, y, k) for x, y in zip(a[1:], b[1:])]
    return kf[-1][1:]


def lin_at(kf, u):
    if u <= kf[0][0]: return kf[0][1:]
    for a, b in zip(kf, kf[1:]):
        if u <= b[0]:
            k = (u - a[0]) / max(1e-6, b[0] - a[0]); return [lerp(x, y, k) for x, y in zip(a[1:], b[1:])]
    return kf[-1][1:]


class Win:
    def __init__(self, cx, cy, h, sw, sh):
        h = min(h, sh); w = h * 9 / 16
        self.x0 = clamp(cx - w / 2, 0, sw - w); self.y0 = clamp(cy - h / 2, 0, sh - h); self.w, self.h = w, h
        self.s = W / w
    def pt(self, p): return ((p[0] - self.x0) * self.s, (p[1] - self.y0) * self.s)
    def box(self): return (int(self.x0), int(self.y0), int(self.x0 + self.w), int(self.y0 + self.h))


# ---------------- source frames ----------------
def src_frames(spec, t0, t1, idxs):
    """Yield source frames (PIL RGB) for sorted source-frame offsets idxs (at source fps) from t0."""
    sw, sh, sfps = spec["src_w"], spec["src_h"], spec["src_fps"]
    vf = []
    for x, y, w, h in ([] if spec.get("delogo_mode") == "key" else spec.get("delogo", [])):   # remove, then soften the patch so crossing players don't streak
        vf.append(f"delogo=x={x}:y={y}:w={w}:h={h}")
    if spec.get("hq", True): vf.append("hqdn3d=2:1.5:3:3")   # clean compression noise before the upscale
    vf = ",".join(vf) or "null"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0 + 0.2:.3f}", "-i", spec["src"],
                          "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = sw * sh * 3; cur, last = -1, None
    for want in idxs:
        while cur < want:
            b = p.stdout.read(n)
            if len(b) < n: break
            last = Image.frombytes("RGB", (sw, sh), b); cur += 1
        yield last
    p.stdout.close(); p.kill()


_VIG = []
def vignette():
    if not _VIG:
        m = Image.new("L", (W // 4, H // 4), 0); ImageDraw.Draw(m).ellipse([-60, -40, W // 4 + 60, H // 4 + 40], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(40)).resize((W, H)); a = m.point(lambda v: int((255 - v) * .55))
        v = Image.new("RGBA", (W, H), (0, 0, 0, 0)); v.putalpha(a); _VIG.append(v)
    return _VIG[0]


def grade(im, hq=True):
    im = ImageEnhance.Contrast(im).enhance(1.08); im = ImageEnhance.Color(im).enhance(1.12)
    if not hq: return im.filter(ImageFilter.UnsharpMask(2, 60, 2))
    im = im.filter(ImageFilter.UnsharpMask(6, 35, 0))            # local contrast ("clarity")
    return im.filter(ImageFilter.UnsharpMask(1.3, 85, 3))        # fine detail


# ---------------- drawing ----------------
def glow_text(im, s, x, y, size=84, c="green", k=1.0, maxw=W - 80):
    f = F(CAP, size)
    while f.getlength(s) > maxw and size > 40: size -= 4; f = F(CAP, size)
    tw = f.getlength(s); pad = 40
    lay = Image.new("RGBA", (int(tw) + 2 * pad, size + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.text((pad, pad + size / 2), s, font=f, fill=col(c), anchor="lm")
    g = lay.filter(ImageFilter.GaussianBlur(14))
    out = Image.new("RGBA", lay.size, (0, 0, 0, 0)); out.alpha_composite(g); out.alpha_composite(g)
    d2 = ImageDraw.Draw(out); d2.text((pad, pad + size / 2), s, font=f, fill=col(c), anchor="lm", stroke_width=5, stroke_fill=(8, 10, 8))
    d2.text((pad, pad + size / 2), s, font=f, fill=(255, 255, 255, 255) if c == "white" else col(c), anchor="lm")
    sc = 1 + 0.18 * (1 - pop(k if k < 1 else 1, 1))
    if k < 1: out.putalpha(out.getchannel("A").point(lambda v: int(v * k)))
    x = clamp(x, out.width / 2 + 10, W - out.width / 2 - 10)
    im.alpha_composite(out, (int(x - out.width / 2), int(y - out.height / 2)))


def name_tag(d, x, y, s, c="white", k=1.0):
    f = F(CAP, 46); tw = f.getlength(s); y = max(y - 30 * (1 - k), 110)
    bx = clamp(x, tw / 2 + 30, W - tw / 2 - 30)   # keep the box on screen; the pointer stays on the player
    d.rounded_rectangle([bx - tw / 2 - 18, y - 92, bx + tw / 2 + 18, y - 38], 12, fill=(10, 12, 14, int(225 * k)), outline=col(c, 255 * k), width=3)
    d.text((bx, y - 65), s, font=f, fill=col(c, 255 * k), anchor="mm")
    d.polygon([(x - 14, y - 36), (x + 14, y - 36), (x, y - 14)], fill=col(c, 255 * k))


def bulb(im, x, y, k, label="IDEA"):
    s = 1.0 * (0.4 + 0.6 * smooth(k)); r = 34 * s
    lay = Image.new("RGBA", (300, 300), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); cx, cy = 150, 130
    for a in range(0, 360, 45):
        ra = math.radians(a - 90)
        if 200 <= a <= 340 or a == 0 or a in (45, 315): d.line([(cx + math.cos(ra) * r * 1.5, cy + math.sin(ra) * r * 1.5), (cx + math.cos(ra) * r * 2.1, cy + math.sin(ra) * r * 2.1)], fill=col("yellow"), width=6)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 225, 60, 255))
    d.rectangle([cx - r * .45, cy + r * .8, cx + r * .45, cy + r * 1.35], fill=(190, 190, 200, 255))
    g = lay.filter(ImageFilter.GaussianBlur(10)); g.alpha_composite(lay)
    if k < 1: g.putalpha(g.getchannel("A").point(lambda v: int(v * min(1, k * 1.5))))
    im.alpha_composite(g, (int(x - 150), int(y - 130 - 40)))
    if label: glow_text(im, f"*{label}*", x, y + 10, 50, "yellow", min(1, k * 1.5))


def iq_badge(im, x, y, k, text="200 IQ"):
    s = 1.7 * (0.5 + 0.5 * smooth(k)); lay = Image.new("RGBA", (520, 220), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    bx, by, r = 90, 110, 62
    for dx, dy, rr in ((-28, -10, 40), (22, -18, 42), (-14, 22, 38), (30, 20, 36), (0, 0, 44)):   # brain lobes
        d.ellipse([bx + dx - rr, by + dy - rr, bx + dx + rr, by + dy + rr], fill=(255, 120, 190, 255))
    for pts in (((60, 80), (80, 95), (70, 115)), ((100, 70), (95, 100), (115, 120)), ((80, 140), (100, 130), (120, 145))):
        d.line(bez(list(pts), 12), fill=(200, 60, 130, 255), width=6, joint="curve")
    d.line([(bx, by - 50), (bx, by + 50)], fill=(200, 60, 130, 255), width=5)
    d.text((180, 110), text, font=F(CAP, 110), fill=(255, 255, 255, 255), anchor="lm", stroke_width=6, stroke_fill=(120, 20, 80))
    g = lay.filter(ImageFilter.GaussianBlur(12)); out = Image.new("RGBA", lay.size, (0, 0, 0, 0)); out.alpha_composite(g); out.alpha_composite(lay)
    out = out.resize((int(out.width * s), int(out.height * s)), Image.BICUBIC)
    if k < 1: out.putalpha(out.getchannel("A").point(lambda v: int(v * min(1, k * 2))))
    im.alpha_composite(out, (int(x - out.width / 2), int(y - out.height / 2)))


def draw_anns(im, sh, u, win):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    P = lambda p: win.pt(p)
    track = lambda a: P(lin_at(a["kf"], u)) if "kf" in a else P(a["at"])
    live = [a for a in sh.get("anns", []) if a.get("t0", 0) <= u <= a.get("t1", 1e9)]
    for a in live:
        if a["kind"] == "spot":
            k = pop(u - a.get("t0", 0), .3); x, y = track(a); r = a.get("r", 160) * win.s / 4
            m = Image.new("L", (W // 4, H // 4), int(160 * k)); ImageDraw.Draw(m).ellipse([x / 4 - r, y / 4 - r, x / 4 + r, y / 4 + r], fill=0)
            im.paste((0, 0, 0, 255), (0, 0), m.filter(ImageFilter.GaussianBlur(12)).resize((W, H)))
    for a in live:
        k = pop(u - a.get("t0", 0), a.get("dur", .35)); c = col(a.get("col", "red"))
        if a["kind"] == "circle":
            x, y = track(a); rx = a.get("r", 40) * win.s; ry = rx * a.get("squash", .55)
            d.arc([x - rx, y - ry, x + rx, y + ry], -90, -90 + 360 * k, fill=c, width=a.get("w", 8))
        elif a["kind"] == "arrow":
            pts = [P(p) for p in bez(a["pts"])]; seg = pts[:max(2, int(len(pts) * k))]
            (dashed(d, seg, c, a.get("w", 10)) if a.get("style") == "dash" else d.line(seg, fill=c, width=a.get("w", 10), joint="curve"))
            if k >= .98: head(d, pts, c, a.get("w", 10), a.get("w", 10) * 4.2)
        elif a["kind"] == "line":
            p, q = P(a["pts"][0]), P(a["pts"][1]); d.line([p, (lerp(p[0], q[0], k), lerp(p[1], q[1], k))], fill=c, width=a.get("w", 8))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(7))); im.alpha_composite(lay)
    d = ImageDraw.Draw(im)
    for a in live:
        k = pop(u - a.get("t0", 0), .25)
        if a["kind"] == "tag":
            x, y = track(a); name_tag(d, x, y - a.get("lift", 0) * win.s, a["text"], a.get("col", "white"), k)
        elif a["kind"] == "bulb":
            x, y = track(a); bulb(im, x, y - a.get("lift", 60) * win.s, k, a.get("text", "IDEA"))
        elif a["kind"] == "iq":
            iq_badge(im, a.get("x", W / 2), a.get("y", 700), pop(u - a.get("t0", 0), .3), a.get("text", "200 IQ"))
        elif a["kind"] == "label":
            x, y = track(a); glow_text(im, a["text"], x, y + a.get("dy", 0), a.get("size", 56), a.get("col", "red"), k)


def render_shot(spec, sh):
    n = int(round(sh["dur"] * FPS)) if "dur" in sh else int(round((sh["t1"] - sh["t0"]) / sh.get("speed", 1) * FPS))
    sfps = spec["src_fps"]
    if sh.get("freeze"): idxs = [0] * n; t0, t1 = sh["t0"], sh["t0"] + 0.1
    else:
        sp = sh.get("speed", 1); idxs = [int(round(i / FPS * sp * sfps)) for i in range(n)]; t0, t1 = sh["t0"], sh["t0"] + n / FPS * sp
    for i, fr in enumerate(src_frames(spec, t0, t1, idxs)):
        yield i / FPS, fr


def key_out(fr, box, spec):
    """Remove a coloured text watermark (e.g. red script) without blurring what passes under it: only the
    watermark-coloured pixels are replaced, filled in from the surrounding pixels by diffusion."""
    m = 12; bx = (box[0] - m, box[1] - m, box[0] + box[2] + m, box[1] + box[3] + m); reg = fr.crop(bx)
    r, g, b = reg.split(); dom = ImageChops.darker(ImageChops.subtract(r, g), ImageChops.subtract(r, b))
    lo, mn = spec.get("delogo_key", [30, 70])
    mask = ImageChops.multiply(dom.point(lambda v: 255 if v > lo else 0), r.point(lambda v: 255 if v > mn else 0)).filter(ImageFilter.MaxFilter(spec.get("delogo_grow", 5)))
    keep = ImageChops.invert(mask); out = reg.copy(); out.paste(reg.filter(ImageFilter.GaussianBlur(12)).convert("L").convert("RGB"), (0, 0), mask)
    for _ in range(spec.get("delogo_iters", 40)):   # diffusion fill: blur, then put the known (non-watermark) pixels back
        out = out.filter(ImageFilter.GaussianBlur(3)); out.paste(reg, (0, 0), keep)
    fr = fr.copy(); fr.paste(out, bx[:2]); return fr


_FM = {}
def compose(spec, sh, u, fr, T, gt):
    cx, cy, h = kf_at(sh["crop"], u); win = Win(cx, cy, h, spec["src_w"], spec["src_h"])
    hq = spec.get("hq", True)
    if spec.get("delogo_mode") == "key":
        for bx in spec.get("delogo", []): fr = key_out(fr, bx, spec)
    for x, y, w, h in ([] if spec.get("delogo_mode") == "key" else spec.get("delogo", [])):   # feathered soft patch over the removed logo (no streaks, no hard edges)
        m = 40; box = (x - m, y - m, x + w + m, y + h + m); reg = fr.crop(box)
        if not _FM.get(box):
            fm = Image.new("L", reg.size, 0); ImageDraw.Draw(fm).rounded_rectangle([m // 2, m // 2, reg.width - m // 2, reg.height - m // 2], 30, fill=255)
            _FM[box] = fm.filter(ImageFilter.GaussianBlur(14))
        fr = fr.copy(); fr.paste(reg.filter(ImageFilter.GaussianBlur(10)), box[:2], _FM[box])
    im = grade(fr.crop(win.box()).resize((W, H), Image.LANCZOS if hq else Image.BICUBIC), hq).convert("RGBA")
    if sh.get("freeze"): im = ImageEnhance.Color(im).enhance(0.75)
    im.alpha_composite(vignette())
    draw_anns(im, sh, u, win)
    for tb in sh.get("texts", []):
        if tb["t0"] <= u <= tb.get("t1", 1e9):
            k = pop(u - tb["t0"], .18) * (1 - pop(u - tb.get("t1", 1e9) + .15, .15))
            glow_text(im, tb["text"], W / 2, tb.get("y", 520), tb.get("size", 84), tb.get("col", "green"), k)
    if sh.get("flash_in") and u < .15: im.alpha_composite(Image.new("RGBA", (W, H), (255, 255, 255, int(220 * (1 - u / .15)))))
    if sh.get("freeze") and spec.get("freeze_bars", True):  # thin bars = "paused" cue
        d = ImageDraw.Draw(im); d.rectangle([0, 0, W, 8], fill=col("yellow")); d.rectangle([0, H - 8, W, H], fill=col("yellow"))
    if spec.get("watermark"): ImageDraw.Draw(im).text((W / 2, H - 330), spec["watermark"], font=F(CAP, 34), fill=(255, 255, 255, 110), anchor="mm")
    return im


def total(spec):
    return sum(sh["dur"] if "dur" in sh else (sh["t1"] - sh["t0"]) / sh.get("speed", 1) for sh in spec["shots"])


def render(spec):
    out_dir = Path(spec.get("out_dir", "/home/hovo/Downloads/Football_shorts")); work = out_dir / "work"; work.mkdir(parents=True, exist_ok=True)
    T = total(spec); vtmp = work / f"{spec['name']}_v.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            *(["-vf", "scale=1440:2560:flags=lanczos"] if spec.get("hq", True) else []),   # 1440p upload -> YouTube's better encode
                            "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", str(vtmp)], stdin=subprocess.PIPE)
    gt = 0.0
    for k, sh in enumerate(spec["shots"]):
        for u, fr in render_shot(spec, sh):
            enc.stdin.write(compose(spec, sh, u, fr, T, gt + u).convert("RGB").tobytes())
        gt += sh["dur"] if "dur" in sh else (sh["t1"] - sh["t0"]) / sh.get("speed", 1); print("shot", k, round(gt, 2), flush=True)
    enc.stdin.close(); enc.wait()
    out = out_dir / f"{spec['name']}.mp4"; E.mux(spec, vtmp, T, work, out); print(out, round(T, 2))


def sheet(spec, times, path):
    ims = []
    for t in times:
        gt = 0.0
        for sh in spec["shots"]:
            d = sh["dur"] if "dur" in sh else (sh["t1"] - sh["t0"]) / sh.get("speed", 1)
            if t < gt + d:
                u = t - gt; st = sh["t0"] if sh.get("freeze") else sh["t0"] + u * sh.get("speed", 1)
                fr = next(src_frames(spec, st, st + .1, [0])); ims.append(compose(spec, sh, u, fr, 0, t).convert("RGB").resize((270, 480))); break
            gt += d
    cols = min(len(ims), 6); rows = (len(ims) + cols - 1) // cols
    out = Image.new("RGB", (270 * cols, 480 * rows)); dd = ImageDraw.Draw(out)
    for i, im in enumerate(ims):
        out.paste(im, (270 * (i % cols), 480 * (i // cols))); dd.text((270 * (i % cols) + 6, 480 * (i // cols) + 14), f"{times[i]:.1f}", font=F(MONO, 22), fill=(0, 255, 255))
    out.save(path, quality=85); print(path)


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1])); a = sys.argv[2:]
    if "--sheet" in a:
        i = a.index("--sheet"); sheet(spec, [float(x) for x in a[i + 1].split(",")], a[i + 2])
    else:
        render(spec)
