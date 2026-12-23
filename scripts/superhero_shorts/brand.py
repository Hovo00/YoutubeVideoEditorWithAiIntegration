"""Comic Capes brand kit: logo (profile picture), watermark, banner, Shorts outro card.
Everything is drawn in code (no AI images, no copyrighted art).

Run:  python3 brand.py OUT_DIR
"""
import math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

NOTO = "/usr/share/fonts/truetype/noto/"
TITLE = NOTO + "NotoSansDisplay-CondensedBlackItalic.ttf"
CAPF = NOTO + "NotoSansDisplay-ExtraCondensedBlack.ttf"
RED, RED_D = (232, 34, 46), (150, 14, 26)
YEL, YEL_L = (255, 212, 0), (255, 232, 92)
INK, NIGHT, NIGHT_L = (11, 11, 15), (18, 26, 58), (34, 48, 102)
PAPER = (250, 246, 236)
THEME = {"Cape Red": RED, "Hero Yellow": YEL, "Ink Black": INK, "Night Blue": NIGHT, "Paper White": PAPER}


def F(p, s): return ImageFont.truetype(p, s)


def bez(p0, p1, p2, n=30):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]


def burst(d, c, r_in, r_out, n, fill, rot=0.0):
    pts = []
    for i in range(n * 2):
        a = rot + math.pi * i / n; r = r_out if i % 2 == 0 else r_in
        pts.append((c[0] + r * math.cos(a), c[1] + r * math.sin(a)))
    d.polygon(pts, fill=fill)
    return pts


def rays(im, c, n, col, alpha=70):
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay); R = max(im.size) * 1.5
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = a0 + math.pi / n
        d.polygon([c, (c[0] + R * math.cos(a0), c[1] + R * math.sin(a0)), (c[0] + R * math.cos(a1), c[1] + R * math.sin(a1))], fill=col + (alpha,))
    im.alpha_composite(lay)


def halftone(im, box, col, step=22, grow="right", maxr=None):
    """Comic halftone dots growing towards one side of box."""
    x0, y0, x1, y1 = box; d = ImageDraw.Draw(im); maxr = maxr or step * 0.46
    for y in range(int(y0), int(y1), step):
        for x in range(int(x0) + (step // 2 if (y // step) % 2 else 0), int(x1), step):
            k = {"right": (x - x0) / (x1 - x0), "left": (x1 - x) / (x1 - x0), "down": (y - y0) / (y1 - y0), "up": (y1 - y) / (y1 - y0)}[grow]
            r = maxr * max(0.0, min(1.0, k)) ** 1.3
            if r > 0.8: d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def cape(d, ox, oy, s, outline=12):
    """Billowing cape silhouette (local units ~0..100), with fold lines."""
    """A cape flying in the wind: collar at the left, a wide wavy trailing edge sweeping right."""
    P = lambda x, y: (ox + x * s, oy + y * s)
    body = []
    body += bez(P(8, 30), P(40, 2), P(96, 6))            # top edge sweeping right
    body += bez(P(96, 6), P(84, 16), P(100, 24))         # trailing wave 1
    body += bez(P(100, 24), P(86, 32), P(96, 42))        # trailing wave 2
    body += bez(P(96, 42), P(80, 46), P(84, 58))         # trailing wave 3
    body += bez(P(84, 58), P(54, 52), P(26, 62))         # bottom edge back left
    body += bez(P(26, 62), P(14, 52), P(10, 40))         # back to the collar
    body += bez(P(10, 40), P(6, 36), P(8, 30))
    lw = max(6, int(outline))
    d.polygon(body, fill=RED)
    d.line(body + [body[0]], fill=INK, width=lw, joint="curve")
    for a, b, c in [((14, 34), (44, 16), (90, 14)), ((14, 38), (48, 30), (92, 34)), ((16, 44), (46, 44), (80, 52))]:
        d.line(bez(P(*a), P(*b), P(*c)), fill=RED_D, width=max(4, int(s * 1.6)), joint="curve")
    d.line(bez(P(20, 12), P(56, 4), P(88, 9)), fill=(255, 120, 120), width=max(3, int(s * 0.9)))   # highlight
    r = 6 * s; cx, cy = P(10, 36)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=YEL, outline=INK, width=max(3, int(s * 1.2)))  # clasp


def word(im, text, font, center, fill, stroke=14, shadow=(10, 12), rot=-7):
    """Comic wordmark: thick ink outline + offset ink shadow, slight rotation."""
    w = int(font.getlength(text)) + 200; h = int(font.size * 1.6)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.text((w / 2 + shadow[0], h / 2 + shadow[1]), text, font=font, fill=INK, anchor="mm", stroke_width=stroke, stroke_fill=INK)
    d.text((w / 2, h / 2), text, font=font, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=INK)
    lay = lay.rotate(-rot * -1, resample=Image.BICUBIC, expand=True)
    im.alpha_composite(lay, (int(center[0] - lay.width / 2), int(center[1] - lay.height / 2)))


# ---------------- logo (800x800, shown as a circle on YouTube) ----------------
def logo(size=800):
    S = size / 800
    im = Image.new("RGBA", (size, size), NIGHT + (255,))
    rays(im, (size * 0.5, size * 0.44), 22, NIGHT_L, 255)
    halftone(im, (0, size * 0.55, size, size), RED + (255,), step=int(24 * S), grow="down")
    d = ImageDraw.Draw(im)
    burst(d, (size * 0.5, size * 0.42), 250 * S, 345 * S, 14, INK, rot=0.1)
    burst(d, (size * 0.5, size * 0.42), 232 * S, 322 * S, 14, YEL, rot=0.1)
    cape(d, 150 * S, 95 * S, 5.2 * S, outline=12 * S)
    word(im, "COMIC", F(TITLE, int(178 * S)), (size * 0.5, size * 0.55), PAPER, stroke=int(13 * S), shadow=(int(9 * S), int(11 * S)))
    word(im, "CAPES", F(TITLE, int(178 * S)), (size * 0.5, size * 0.74), YEL, stroke=int(13 * S), shadow=(int(9 * S), int(11 * S)))
    return im


def circle_preview(im):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).ellipse([0, 0, im.width, im.height], fill=255)
    out = Image.new("RGBA", im.size, (255, 255, 255, 255)); out.paste(im, (0, 0), m); return out


# ---------------- banner (2560x1440; safe area for all devices: 1546x423 in the centre) ----------------
def banner():
    W, H = 2560, 1440
    im = Image.new("RGBA", (W, H), NIGHT + (255,))
    rays(im, (W / 2, H / 2), 40, NIGHT_L, 255)
    halftone(im, (0, 0, 760, H), RED + (255,), step=30, grow="left")
    halftone(im, (W - 760, 0, W, H), RED + (255,), step=30, grow="right")
    d = ImageDraw.Draw(im)
    # comic panel strip behind the title (safe area 507..2053 x 508..931)
    d.polygon([(380, 520), (2180, 470), (2200, 960), (360, 990)], fill=INK)
    d.polygon([(400, 538), (2160, 490), (2178, 942), (382, 970)], fill=YEL)
    halftone(im, (400, 520, 2160, 960), YEL_L + (255,), step=18, grow="up", maxr=6)
    d = ImageDraw.Draw(im)
    cape(d, 400, 590, 3.0, outline=10)
    word(im, "COMIC CAPES", F(TITLE, 250), (W / 2 + 120, 680), PAPER, stroke=16, shadow=(12, 14), rot=-3)
    tag = "THE COMICS KNOW FIRST"
    word(im, tag, F(CAPF, 120), (W / 2 + 120, 860), RED, stroke=10, shadow=(6, 8), rot=-3)
    burst(d, (2010, 560), 70, 110, 12, INK, rot=0.2); burst(d, (2010, 560), 60, 98, 12, RED, rot=0.2)
    d.text((2010, 560), "NEW\nSHORTS", font=F(CAPF, 40), fill=PAPER, anchor="mm", align="center", stroke_width=3, stroke_fill=INK)
    return im


# ---------------- watermark (150x150) and Shorts outro card ----------------
def outro_card():
    W, H = 1080, 1920
    im = Image.new("RGBA", (W, H), NIGHT + (255,))
    rays(im, (W / 2, 820), 24, NIGHT_L, 255)
    halftone(im, (0, 1300, W, H), RED + (255,), step=26, grow="down")
    lg = logo(640)
    m = Image.new("L", lg.size, 0); ImageDraw.Draw(m).ellipse([0, 0, 640, 640], fill=255)
    d = ImageDraw.Draw(im); d.ellipse([W / 2 - 336, 460, W / 2 + 336, 1132], fill=INK)
    im.paste(lg, (int(W / 2 - 320), 476), m)
    word(im, "FOLLOW FOR", F(CAPF, 120), (W / 2, 1290), PAPER, stroke=10, shadow=(7, 9), rot=-4)
    word(im, "WHAT THE COMIC", F(CAPF, 120), (W / 2, 1420), YEL, stroke=10, shadow=(7, 9), rot=-4)
    word(im, "SHOWS NEXT", F(CAPF, 120), (W / 2, 1550), YEL, stroke=10, shadow=(7, 9), rot=-4)
    return im


def swatches():
    im = Image.new("RGB", (1500, 360), PAPER); d = ImageDraw.Draw(im)
    for i, (n, c) in enumerate(THEME.items()):
        x = 30 + i * 294; d.rounded_rectangle([x, 30, x + 264, 230], 18, fill=c, outline=INK, width=4)
        d.text((x + 132, 270), n, font=F(CAPF, 44), fill=INK, anchor="mm")
        d.text((x + 132, 320), "#%02X%02X%02X" % c, font=F(CAPF, 38), fill=INK, anchor="mm")
    return im


if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    lg = logo(800); lg.convert("RGB").save(out / "logo_800.png"); circle_preview(lg).convert("RGB").save(out / "logo_circle_preview.png")
    logo(150).convert("RGB").save(out / "watermark_150.png")
    banner().convert("RGB").save(out / "banner_2560x1440.png")
    outro_card().convert("RGB").save(out / "shorts_outro_1080x1920.png")
    swatches().save(out / "theme_colours.png")
    print(out)
