"""10-second motion test: Thragg vs Mark, built from still frames of the official Prime clip.
All motion is ours: camera moves, speed lines, impact frames, shockwaves, debris, shake, colour split, text slam.
Usage: python3 anim.py OUT.mp4 [--frames t1 t2 ...]"""
import math, random, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageChops

W, H, FPS, DUR = 1080, 1920, 30, 10.0
SRC = Path("/home/hovo/Downloads/Invincible_shorts/anim_test/src")  # stills from footage/CaaOHjcbosE.mp4 (f_<seconds>.png)
FONT = "/usr/share/fonts/truetype/noto/NotoSansDisplay-CondensedBlackItalic.ttf"
RED, YEL, INK = (236, 40, 46), (255, 214, 0), (14, 12, 16)
IM = {k: Image.open(SRC / f"f_{v}.png").convert("RGB") for k, v in
      {"glare": "291.5", "fly": "162.4", "behind": "166.2", "grab": "168.4", "hurt": "170.2"}.items()}


def ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def eout(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def lerp(a, b, k): return a + (b - a) * k


def cam(img, cx, cy, h, rot=0.0, dx=0, dy=0):
    """9:16 window of height h centred on (cx, cy) in source pixels, rotated by rot degrees."""
    s = h / H; c, si = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    # output pixel (x, y) -> source
    a, b = s * c, -s * si; d, e = s * si, s * c
    ox, oy = W / 2 + dx, H / 2 + dy
    cst = cx - (a * ox + b * oy); fst = cy - (d * ox + e * oy)
    return img.transform((W, H), Image.AFFINE, (a, b, cst, d, e, fst), Image.BICUBIC, fillcolor=(8, 10, 18))


def speed_lines(im, c, n, rng, inner=260, col=(255, 255, 255), alpha=170, width=(3, 9)):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for _ in range(n):
        ang = rng.uniform(0, 2 * math.pi); r0 = inner + rng.uniform(0, 260); r1 = 1700
        w = rng.randint(*width)
        x0, y0 = c[0] + math.cos(ang) * r0, c[1] + math.sin(ang) * r0
        x1, y1 = c[0] + math.cos(ang) * r1, c[1] + math.sin(ang) * r1
        nx, ny = -math.sin(ang) * w, math.cos(ang) * w
        d.polygon([(x0, y0), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny)], fill=col + (alpha,))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")


def streaks(im, t, c, seed, n=90, speed=2600, col=(220, 235, 255)):
    """star streaks rushing outward from c (camera flying forward)"""
    rng = random.Random(seed); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for i in range(n):
        ang = rng.uniform(0, 2 * math.pi); ph = rng.uniform(0, 1)
        r = ((ph + t * speed / 1800) % 1.0) ** 2 * 1600 + 40
        L = 40 + r * 0.35
        x0, y0 = c[0] + math.cos(ang) * r, c[1] + math.sin(ang) * r
        x1, y1 = c[0] + math.cos(ang) * (r + L), c[1] + math.sin(ang) * (r + L)
        d.line([(x0, y0), (x1, y1)], fill=col + (int(80 + 150 * min(1, r / 900)),), width=3 if r > 600 else 2)
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")


def impact_frame(img, invert=False, tint=None):
    g = ImageOps.grayscale(img).filter(ImageFilter.MedianFilter(5))
    bw = g.point(lambda v: 255 if v > 95 else 0)
    if invert: bw = ImageOps.invert(bw)
    out = bw.convert("RGB")
    if tint: out = ImageChops.multiply(out, Image.new("RGB", out.size, tint))
    return out


def ring(im, c, r, width, alpha):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.ellipse([c[0] - r, c[1] - r * 0.82, c[0] + r, c[1] + r * 0.82], outline=(255, 255, 255, int(alpha)), width=int(width))
    ov = ov.filter(ImageFilter.GaussianBlur(2))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")


def debris(im, t, c, seed, n=26):
    rng = random.Random(seed); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    for _ in range(n):
        ang = rng.uniform(0, 2 * math.pi); sp = rng.uniform(900, 2400); sz = rng.uniform(8, 30)
        r = sp * eout(t / 1.2) * 0.9
        x, y = c[0] + math.cos(ang) * r, c[1] + math.sin(ang) * r + 300 * t * t
        rot = rng.uniform(0, 6.28) + t * 8
        pts = [(x + math.cos(rot + k * 2.1) * sz * rng.uniform(0.6, 1.2), y + math.sin(rot + k * 2.1) * sz) for k in range(3)]
        col = rng.choice([(200, 190, 180), (120, 110, 105), (255, 240, 220)])
        d.polygon(pts, fill=col + (int(255 * max(0, 1 - t / 1.4)),))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")


def chroma(im, k):
    if k < 0.5: return im
    r, g, b = im.split()
    return Image.merge("RGB", (ImageChops.offset(r, int(k), 0), g, ImageChops.offset(b, -int(k), 0)))


def flash(im, k, col=(255, 255, 255)):
    return im if k <= 0 else Image.blend(im, Image.new("RGB", im.size, col), min(1, k))


def vignette(im, k=0.55, col=(0, 0, 0)):
    m = Image.new("L", (W // 4, H // 4), 0); d = ImageDraw.Draw(m)
    d.ellipse([-W // 8, -H // 10, W // 4 + W // 8, H // 4 + H // 10], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(60)).resize((W, H))
    dark = Image.blend(im, Image.new("RGB", im.size, col), k)
    return Image.composite(im, dark, m)


def slam_text(im, text, t, y, size=230, col=RED):
    if t < 0: return im
    s = lerp(2.4, 1.0, eout(t / 0.18)); a = min(1, t / 0.08)
    f = ImageFont.truetype(FONT, int(size * s))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    bb = d.textbbox((0, 0), text, font=f); tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x, yy = (W - tw) / 2 - bb[0], y - th / 2 - bb[1]
    d.text((x + 14, yy + 14), text, font=f, fill=INK + (int(255 * a),))
    d.text((x, yy), text, font=f, fill=col + (int(255 * a),), stroke_width=10, stroke_fill=INK + (int(255 * a),))
    lay = lay.rotate(-4, resample=Image.BICUBIC, center=(W / 2, y))
    return Image.alpha_composite(im.convert("RGBA"), lay).convert("RGB")


def shake(t, amp, seed=3, decay=6.0):
    if amp <= 0: return 0, 0
    rng = random.Random(int(t * FPS) * 7 + seed); a = amp * math.exp(-decay * t)
    return rng.uniform(-a, a), rng.uniform(-a, a)


def frame(t):
    rng = random.Random(int(t * FPS))
    # A 0.0-2.0  Thragg's glare: slow push to the eyes, red pulse, text slam
    if t < 2.0:
        u = t / 2.0
        im = cam(IM["glare"], 960, lerp(560, 450, ease(u)), lerp(1080, 780, ease(u)), rot=lerp(-1.5, 1.5, u))
        im = vignette(im, 0.35 + 0.25 * (0.5 + 0.5 * math.sin(t * 9)), (90, 0, 0))
        if t > 1.15:
            dx, dy = shake(t - 1.15, 26)
            im = cam(IM["glare"], 960 - dx, lerp(560, 470, ease(u)) - dy, lerp(1080, 620, ease(u)), rot=lerp(-1.5, 1.5, u))
            im = vignette(im, 0.5, (90, 0, 0))
            im = flash(im, 0.8 - (t - 1.15) * 5)
        im = slam_text(im, "THRAGG", t - 1.15, 1620)
        return im
    # B 2.0-3.9  Mark flees toward camera, Thragg closing behind
    if t < 3.9:
        u = (t - 2.0) / 1.9
        im = cam(IM["fly"], lerp(1250, 1100, ease(u)), lerp(420, 330, ease(u)), lerp(1080, 760, u ** 1.4), rot=math.sin(t * 7) * 1.2)
        im = streaks(im, t, (W / 2, H * 0.42), 11)
        if u > 0.55:
            c = (W / 2 + (1180 - lerp(1250, 1100, ease(u))) * 1920 / lerp(1080, 760, u ** 1.4) * 1.0, 0)
        im = flash(im, 0.9 - (t - 2.0) * 6)
        return chroma(im, 6 * u)
    # C 3.9-4.25  impact frames
    if t < 4.25:
        k = int((t - 3.9) * FPS)
        src = cam(IM["behind"], 640, 470, 980)
        im = impact_frame(src, invert=k % 2 == 1, tint=None if k % 3 else (255, 70, 60))
        im = speed_lines(im, (W / 2, H * 0.4), 70, rng, inner=200, col=(0, 0, 0) if k % 2 == 0 else (255, 255, 255), alpha=230)
        return im
    # D 4.25-6.1  Thragg right behind him: rack from Thragg's face to Mark's eye
    if t < 6.1:
        u = (t - 4.25) / 1.85
        dx, dy = shake(t - 4.25, 34)
        im = cam(IM["behind"], lerp(620, 1290, ease(u)) + dx, lerp(470, 430, ease(u)) + dy, lerp(760, 820, u), rot=lerp(-3, 2, ease(u)))
        im = ring(im, (W / 2, H * 0.4), 200 + 1500 * eout((t - 4.25) / 0.7), 40 * (1 - min(1, (t - 4.25) / 0.7)) + 2, 255 * (1 - min(1, (t - 4.25) / 0.7)))
        im = chroma(im, 10 * math.exp(-4 * (t - 4.25)))
        return vignette(im, 0.45)
    # E 6.1-8.3  the hit: push in, shake, shockwave, debris, impact frames on the beat
    if t < 8.3:
        lt = t - 6.1; hit = 0.55
        u = lt / 2.2
        pre = lt < hit
        h = lerp(1080, 900, ease(lt / hit)) if pre else lerp(780, 700, (lt - hit) / 1.65)
        cx = 760 if pre else 720
        dx, dy = (0, 0) if pre else shake(lt - hit, 60, decay=3.5)
        im = cam(IM["grab"], cx + dx, 460 + dy, h, rot=0 if pre else 2.5 * math.exp(-3 * (lt - hit)))
        if pre:
            im = speed_lines(im, (W * 0.55, H * 0.42), 40, rng, inner=420, alpha=int(150 * lt / hit))
            return vignette(im, 0.4)
        k = int((lt - hit) * FPS)
        if k < 4:
            im2 = impact_frame(im, invert=k % 2 == 0, tint=(255, 70, 60) if k == 2 else None)
            return speed_lines(im2, (W * 0.6, H * 0.36), 80, rng, inner=150, col=(255, 255, 255) if k % 2 == 0 else (0, 0, 0), alpha=240)
        c = (W * 0.6, H * 0.36)
        im = ring(im, c, 120 + 1400 * eout((lt - hit) / 0.6), 46 * (1 - min(1, (lt - hit) / 0.6)) + 2, 255 * (1 - min(1, (lt - hit) / 0.6)))
        im = ring(im, c, 60 + 900 * eout((lt - hit - 0.1) / 0.7), 22, 200 * max(0, 1 - (lt - hit - 0.1) / 0.7)) if lt - hit > 0.1 else im
        im = debris(im, lt - hit, c, 5)
        im = chroma(im, 14 * math.exp(-3 * (lt - hit)))
        return vignette(im, 0.4)
    # F 8.3-10  aftermath in slow motion, text
    lt = t - 8.3; u = lt / 1.7
    im = cam(IM["hurt"], lerp(1260, 1240, u), lerp(430, 400, u), lerp(980, 860, ease(u)), rot=lerp(1.5, -1, u))
    im = vignette(im, 0.5)
    im = flash(im, 0.7 - lt * 4)
    im = slam_text(im, "WHO WINS?", lt - 0.55, 1500, size=170, col=YEL)
    return im


def main():
    out = sys.argv[1]
    if "--frames" in sys.argv:
        for x in sys.argv[sys.argv.index("--frames") + 1:]:
            frame(float(x)).save(Path(out).with_name(f"fr_{x}.jpg"), quality=88)
        return
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        p.stdin.write(frame(i / FPS).tobytes())
    p.stdin.close(); p.wait()


if __name__ == "__main__":
    main()
