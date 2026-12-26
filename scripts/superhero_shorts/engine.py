"""Superhero Shorts engine: 1080x1920 Shorts from real show footage + comic panels, driven by a JSON spec.

Formats it was built for (knowledge/superhero/): "what the comic reveals next", "show vs comic" (split screen,
show on top, comic below) and "fight breakdown" (body-part highlights, freeze frames, slow motion).

Spec (all coordinates are SOURCE pixels of the video frame / image):
{
  "name": "s1_thragg", "language": "en",
  "voice": {"name": "en-US-AndrewMultilingualNeural", "rate": 1.0},
  "music": {"path": "music.wav", "db": -16},             # optional
  "key_words": {"yellow": ["thragg"], "red": ["dies"]},  # caption colours
  "cap_style": "panel",                                   # default "panel" = comic caption boxes (narration = paper box,
                                                          # show audio = yellow box + speaker tag from the line's "who")
                                                          # "classic" = the old white/yellow outlined captions
  "sources": {"truce": "/path/clip.mp4"},                 # videos
  "images":  {"death": "/path/panel.png"},                # comic panels
  "lines": [
    {"text": "Narration sentence.", "shots": [SHOT, ...]},            # voiced line, shots share its length by "w"
    {"clip": {"src": "truce", "t": 290.5, "d": 2.2}, "caption": "I accept your terms.", "shots": [SHOT]}  # show audio
  ]
}
SHOT:
  {"v": "truce", "t": 12.0, "speed": 1.0, "freeze": false, "cam": [[0, cx, cy, h], [1, cx, cy, h]], "fx": [...], "w": 1}
  {"img": "death", "cam": [[0, cx, cy, h], [1, cx, cy, h]], "fx": [...]}       (Ken Burns over a panel)
  {"split": {"top": SHOT, "bot": SHOT}}                                          (show vs comic, 1080x952 each)
  optional on any shot: "tag": "SHOW" / "COMIC #12" (small chip), "in": "flash" (white flash on the cut)
  cam: keyframes [u, centre x, centre y, window height] with u = 0..1 of the shot; default = whole frame height.
FX (t0/t1 in seconds from the shot start, coordinates in source pixels):
  {"k": "hl", "ell": [x, y, rx, ry] | "poly": [[x, y], ...], "col": "yellow"}  body-part highlight: rest of frame dark + grey
  {"k": "spot", "c": [x, y], "r": 200}            darken everything but a soft circle
  {"k": "ring", "c": [x, y], "r": 120, "col": "red"}   pulsing ring
  {"k": "arc", "pts": [[x, y], [x, y], [x, y]], "col": "yellow"}   arrow drawn on
  {"k": "burst", "c": [x, y], "r": 260}           comic speed lines around a point
  {"k": "flash"}  {"k": "shake", "a": 18}
  {"dark": true}  instead of "v"/"img": navy comic background for full-screen graphics
LINE GRAPHICS (calculation cards, gfx_v.py): "gfx": [{"k": "counter", "at": "w:twelve", ...}] on a line.
  "at": seconds from the line start or "w:<word>" (when that word of the line is spoken); "span": n lines to stay
  on screen (default 1); "lat" (and the 2nd item of "lines"/5th of "items") take the same anchors. Each element
  also gets a synthesized sound effect (gfx_v.SFX_OF), mixed by sfx.py.
Commands (system python3; TTS + Whisper run in the project venv):
  python3 engine.py render SPEC [--draft] [--lines A-B]
  python3 engine.py frames SPEC t1 t2 ...         (render single frames of the final timeline for checking)
"""
import hashlib, json, math, os, random, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageEnhance
import gfx_v

PROJ = Path(__file__).resolve().parents[2]
VPY = str(PROJ / ".venv/bin/python")
KEYS = Path("/home/hovo/Downloads/keys.txt")
W, H, FPS = 1080, 1920, 30
NOTO = "/usr/share/fonts/truetype/noto/"
CAP = NOTO + "NotoSansDisplay-ExtraCondensedBlack.ttf"
BOLD = NOTO + "NotoSansDisplay-CondensedBlack.ttf" if os.path.exists(NOTO + "NotoSansDisplay-CondensedBlack.ttf") else CAP
COL = {"white": (255, 255, 255), "yellow": (255, 214, 0), "red": (236, 40, 46), "cyan": (70, 220, 255),
       "green": (60, 230, 120), "orange": (255, 140, 0), "pink": (255, 80, 190)}
INK = (250, 247, 240)
_F = {}


def F(p, s):
    if (p, s) not in _F: _F[(p, s)] = ImageFont.truetype(p, s)
    return _F[(p, s)]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode: print(r.stderr[-2500:]); raise SystemExit(1)
    return r.stdout


def dur(p): return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))
def smooth(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def lerp(a, b, k): return a + (b - a) * k


class Spec:
    def __init__(self, path):
        self.path = Path(path).resolve(); self.s = s = json.loads(self.path.read_text())
        self.dir = self.path.parent; self.work = self.dir / "work"; self.work.mkdir(exist_ok=True)
        self.name = s["name"]; self.lang = s.get("language", "en")
        self.voice = s.get("voice", {}).get("name", "en-US-AndrewMultilingualNeural")
        self.rate = s.get("voice", {}).get("rate", 1.0)
        self.phon = s.get("phonemes", {})
        self.key = {w.lower(): COL[c] for c, ws in s.get("key_words", {}).items() for w in ws}
        self.src = {k: Path(v) for k, v in s.get("sources", {}).items()}
        self.img = {k: Path(v) for k, v in s.get("images", {}).items()}
        self._imcache = {}
        global PANEL; PANEL = s.get("cap_style", "panel") == "panel"

    def image(self, k):
        if k not in self._imcache: self._imcache[k] = Image.open(self.img[k]).convert("RGB")
        return self._imcache[k]

    def plain(self, t):
        for k, (w, _) in self.phon.items(): t = t.replace(k, w)
        return t


# ---------------- voice + word timing ----------------
def voice(spec, text):
    h = hashlib.md5((text + spec.voice + str(spec.rate) + json.dumps(spec.phon)).encode()).hexdigest()[:10]
    mp3, wav = spec.work / f"v_{h}.mp3", spec.work / f"v_{h}.wav"
    if not mp3.exists():
        env = dict(os.environ)
        for line in KEYS.read_text().splitlines():
            if line.startswith("export ") and "=" in line:
                k, v = line[7:].split("=", 1); env[k.strip()] = v.strip().strip('"').strip("'")
        raw = {k: f'<phoneme alphabet="ipa" ph="{ipa}">{w}</phoneme>' for k, (w, ipa) in spec.phon.items()}
        raw["[[br]]"] = '<break time="250ms"/>'
        # Inject the raw SSML (phonemes, breaks) after the backend escapes the text. Older backends escape with
        # AT.escape, newer ones build the SSML with AT.to_ssml(text, transform); patch whichever exists.
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import backend.azure_tts as AT; raw = json.loads(sys.argv[5])\n"
                "def fix(t):\n    for k, v in raw.items(): t = t.replace(k, v)\n    return t\n"
                "if hasattr(AT, 'escape'):\n    e = AT.escape; AT.escape = lambda t: fix(e(t))\n"
                "else:\n    ts = AT.to_ssml; AT.to_ssml = lambda t, f=(lambda s: s): fix(ts(t, f))\n"
                "AT.synthesize_to_file(sys.argv[2], sys.argv[3], sys.argv[4], rate=float(sys.argv[6]))")
        run([VPY, "-c", code, str(PROJ), text, spec.voice, str(mp3), json.dumps(raw), str(spec.rate)], cwd=str(PROJ), env=env)
    if not wav.exists():
        run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af",
             "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "aresample=48000", "-ac", "1", str(wav)])
    return wav


def whisper_batch(spec, wavs):
    todo = [str(w) for w in wavs if not w.with_suffix(".words.json").exists()]
    if not todo: return
    code = ("import whisper, json, sys; m = whisper.load_model('small', device='cpu')\n"
            "for p in sys.argv[2:]:\n"
            "    r = m.transcribe(p, language=sys.argv[1], word_timestamps=True, fp16=False)\n"
            "    json.dump([[w['word'], w['start'], w['end']] for s in r['segments'] for w in s['words']], open(p[:-4] + '.words.json', 'w'))")
    run([VPY, "-c", code, spec.lang, *todo])


def word_times(spec, wav, text):
    ww = json.load(open(wav.with_suffix(".words.json")))
    words = spec.plain(text).replace("[[br]]", " ").split(); D = dur(wav)
    if len(ww) == len(words): st = [w[1] for w in ww]
    else:
        a, b = (ww[0][1], ww[-1][2]) if ww else (0, D)
        tot = sum(len(w) + 1 for w in words); acc, st = 0, []
        for w in words: st.append(a + (b - a) * acc / tot); acc += len(w) + 1
    st[0] = 0.0
    return list(zip(words, st))


def chunks(wt, maxc=18):
    out, cur = [], []
    for w, t in wt:
        if cur and (len(" ".join(x for x, _ in cur + [(w, t)])) > maxc or len(cur) == 3): out.append(cur); cur = []
        cur.append((w, t))
        if w[-1] in ".?!,—:": out.append(cur); cur = []
    if cur: out.append(cur)
    return out


def cap_img(spec, chunk, now, quote=False):
    """Caption chunk; the word being spoken is yellow (or its key colour) and slightly bigger."""
    size = 118
    f = F(CAP, size); words = [w.upper() for w, _ in chunk]
    active = max([i for i, (_, t) in enumerate(chunk) if t <= now] or [0])
    tw = sum(f.getlength(w + " ") for w in words) + 80
    tmp = Image.new("RGBA", (int(tw), 190), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp); x = 40
    for i, w in enumerate(words):
        key = spec.key.get(w.lower().strip(".,?!—:\"'"))
        col = key or ((255, 214, 0) if (i == active and not quote) else INK)
        d.text((x, 95), w, font=f, fill=col, anchor="lm", stroke_width=10, stroke_fill=(6, 6, 8))
        x += f.getlength(w + " ")
    if tmp.width > W - 60: tmp = tmp.resize((W - 60, int(tmp.height * (W - 60) / tmp.width)), Image.LANCZOS)
    age = now - chunk[0][1]; sc = 1.0 + max(0.0, 0.16 * (1 - age / 0.1))
    if sc != 1: tmp = tmp.resize((int(tmp.width * sc), int(tmp.height * sc)), Image.LANCZOS)
    return tmp


# ---------------- "panel" captions (Comic Capes look) ----------------
PANEL_F = NOTO + "NotoSansDisplay-CondensedBlackItalic.ttf"
P_RED, P_YEL, P_INK, P_PAPER = (232, 34, 46), (255, 212, 0), (11, 11, 15), (250, 246, 236)
P_TILT = [-2.6, 1.8, -1.4, 2.4, -2.0, 1.2]


def slab(d, x0, y0, x1, y1, fill, skew=0.2):
    """Slanted parallelogram (matches the italic), used for word highlights and the speaker tag."""
    k = (y1 - y0) * skew
    d.polygon([(x0 + k, y0), (x1 + k, y0), (x1 - k, y1), (x0 - k, y1)], fill=fill)


def cap_panel(spec, chunk, now, quote=False, who=None):
    """Comic caption box. Narration: paper box, red hard shadow, the spoken word on a red slab.
    Show audio (quote): yellow box, ink shadow, speaker tag above."""
    size = 100; f = F(PANEL_F, size); words = [w.upper() for w, _ in chunk]
    active = max([i for i, (_, t) in enumerate(chunk) if t <= now] or [0])
    sp = f.getlength(" "); ws = [f.getlength(w) for w in words]
    pad_x, pad_y, th = 44, 26, int(size * 1.12)
    bw = int(sum(ws) + sp * (len(words) - 1) + pad_x * 2); bh = th + pad_y * 2
    top = 70 if (quote and who) else 0; sh = 16
    im = Image.new("RGBA", (bw + sh + 40, bh + sh + top + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    bx, by = 14, top + 8
    box = [bx, by, bx + bw, by + bh]
    d.rectangle([box[0] + sh, box[1] + sh, box[2] + sh, box[3] + sh], fill=P_INK if quote else P_RED)
    d.rectangle(box, fill=P_YEL if quote else P_PAPER, outline=P_INK, width=7)
    if quote and who:
        tf = F(PANEL_F, 50); tw = tf.getlength(who.upper())
        slab(d, bx + 26, 6, bx + 26 + tw + 44, 72, P_INK, 0.25)
        slab(d, bx + 20, 0, bx + 20 + tw + 44, 66, P_RED, 0.25)
        d.text((bx + 42 + tw / 2, 33), who.upper(), font=tf, fill=P_PAPER, anchor="mm")
    x = bx + pad_x; cy = by + bh / 2
    for i, w in enumerate(words):
        key = spec.key.get(w.lower().strip(".,?!—:\"'"))
        on = (i == active and not quote)
        if on: slab(d, x - 14, cy - th / 2 + 4, x + ws[i] + 14, cy + th / 2 - 2, P_RED)
        elif key is not None and not quote and key[0] > 200 and key[1] > 150:   # yellow key word: marker stripe
            slab(d, x - 10, cy + 6, x + ws[i] + 10, cy + th / 2 - 4, P_YEL)
        col = P_PAPER if on else (P_RED if (key is not None and key[1] < 100 and not quote) else P_INK)
        d.text((x, cy + 2), w, font=f, fill=col, anchor="lm")
        x += ws[i] + sp
    seed = int(chunk[0][1] * 1000) // 37
    ang = P_TILT[seed % len(P_TILT)]
    age = now - chunk[0][1]; k = min(1.0, max(0.0, age / 0.14))
    sc = 0.78 + 0.22 * k + 0.07 * math.sin(math.pi * k)      # pop with a small overshoot
    im = im.rotate(ang * (0.4 + 0.6 * k), resample=Image.BICUBIC, expand=True)
    mw = W - 50
    s2 = sc * min(1.0, mw / im.width)
    if s2 != 1: im = im.resize((max(1, int(im.width * s2)), max(1, int(im.height * s2))), Image.LANCZOS)
    return im


# ---------------- sources ----------------
class VideoReader:
    def __init__(self, path, t, speed, n, freeze=False):
        self.n, self.freeze = n, freeze
        vf = f"setpts=PTS/{speed},fps={FPS}" if not freeze else "null"
        sw, sh = map(int, run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                               "-of", "csv=p=0", str(path)]).strip().split(",")[:2])
        self.size = (sw, sh)
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{t}", "-i", str(path), "-frames:v", str(1 if freeze else n),
                                   "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None

    def frames(self):
        sw, sh = self.size
        for k in range(self.n):
            if not (self.freeze and self.last is not None):
                b = self.p.stdout.read(sw * sh * 3)
                if len(b) == sw * sh * 3: self.last = Image.frombytes("RGB", (sw, sh), b)
            yield self.last
        self.p.stdout.close(); self.p.wait()


def cam_at(cam, u, sw, sh):
    if not cam: return [sw / 2, sh / 2, sh]
    if u <= cam[0][0]: return list(cam[0][1:])
    for a, b in zip(cam, cam[1:]):
        if u <= b[0]:
            k = smooth((u - a[0]) / max(1e-6, b[0] - a[0])); return [lerp(x, y, k) for x, y in zip(a[1:], b[1:])]
    return list(cam[-1][1:])


class Win:
    def __init__(self, cx, cy, h, sw, sh, aw, ah, clamp=True):
        self.s = ah / h; w = aw / self.s
        self.x0 = min(max(cx - w / 2, 0), sw - w) if (w <= sw and clamp) else cx - w / 2
        self.y0 = min(max(cy - h / 2, 0), sh - h) if (h <= sh and clamp) else cy - h / 2
        self.w, self.h, self.aw, self.ah = w, h, aw, ah

    def pt(self, p): return ((p[0] - self.x0) * self.s, (p[1] - self.y0) * self.s)


_BG = {}
def framed(src, win, key=None):
    """Crop the window out of src and scale to the area; outside the source = blurred, darkened copy."""
    sw, sh = src.size; aw, ah = win.aw, win.ah
    inside = win.x0 >= 0 and win.y0 >= 0 and win.x0 + win.w <= sw + 0.5 and win.y0 + win.h <= sh + 0.5
    if inside:
        return src.resize((aw, ah), Image.BILINEAR, box=(win.x0, win.y0, win.x0 + win.w, win.y0 + win.h))
    bk = (key, aw, ah)
    if key is None or bk not in _BG:
        sc = max(aw / sw, ah / sh); small = src.resize((max(1, int(sw * sc / 8)), max(1, int(sh * sc / 8))))
        bg = small.filter(ImageFilter.GaussianBlur(6)).resize((int(sw * sc), int(sh * sc)))
        bg = ImageEnhance.Brightness(bg.crop(((bg.width - aw) // 2, (bg.height - ah) // 2, (bg.width - aw) // 2 + aw, (bg.height - ah) // 2 + ah))).enhance(0.45)
        if key is not None: _BG[bk] = bg
    else: bg = _BG[bk]
    out = bg.copy()
    ix0, iy0 = max(0, win.x0), max(0, win.y0); ix1, iy1 = min(sw, win.x0 + win.w), min(sh, win.y0 + win.h)
    fg = src.resize((max(1, int((ix1 - ix0) * win.s)), max(1, int((iy1 - iy0) * win.s))), Image.BILINEAR, box=(ix0, iy0, ix1, iy1))
    out.paste(fg, (int((ix0 - win.x0) * win.s), int((iy0 - win.y0) * win.s)))
    return out


# ---------------- effects ----------------
def bez(pts, n=40):
    if len(pts) == 2: pts = [pts[0], ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2), pts[1]]
    p0, p1, p2 = pts
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]


def glow_line(base, draw_fn, col, width):
    """Draw a neon line: blurred wide glow (computed at 1/4 size) + crisp core."""
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(lay), col + (255,), width)
    sm = lay.resize((base.width // 4, base.height // 4)).filter(ImageFilter.GaussianBlur(5)).resize(base.size)
    base.alpha_composite(sm); base.alpha_composite(sm)
    core = Image.new("RGBA", base.size, (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(core), (255, 255, 255, 235), max(3, width // 3))
    base.alpha_composite(lay); base.alpha_composite(core)


def apply_fx(im, fxs, t, win, rng):
    im = im.convert("RGBA")
    for a in fxs:
        t0, t1 = a.get("t0", 0), a.get("t1", 1e9)
        if t < t0 or t > t1: continue
        k = smooth((t - t0) / a.get("dur", 0.3)); kind = a["k"]; col = COL[a.get("col", "yellow")]
        if kind in ("hl", "spot"):
            m = Image.new("L", im.size, 0); md = ImageDraw.Draw(m)
            if "ell" in a or kind == "spot":
                x, y, rx, ry = (a["ell"] if "ell" in a else [*a["c"], a["r"], a["r"]])
                (cx, cy) = win.pt((x, y)); rx, ry = rx * win.s, ry * win.s
                shape = [cx - rx, cy - ry, cx + rx, cy + ry]; md.ellipse(shape, fill=255)
                drawer = lambda d, c, wd: d.ellipse(shape, outline=c, width=wd)
            else:
                pts = [win.pt(p) for p in a["poly"]]; md.polygon(pts, fill=255)
                drawer = lambda d, c, wd: d.line(pts + [pts[0]], fill=c, width=wd, joint="curve")
            soft = m.filter(ImageFilter.GaussianBlur(14 if kind == "hl" else 50))
            rgb = im.convert("RGB")
            dim = ImageEnhance.Brightness(ImageOps.grayscale(rgb).convert("RGB")).enhance(0.35)
            out = Image.composite(rgb, dim, soft)
            if kind == "hl":   # warm tint inside the highlighted part
                tint = Image.new("RGB", im.size, col); out = Image.composite(Image.blend(out, tint, 0.18), out, soft)
            out = Image.blend(rgb, out, k).convert("RGBA")
            if kind == "hl" and k > 0.2: glow_line(out, drawer, col, 10)
            im = out
        elif kind == "ring":
            (cx, cy) = win.pt(a["c"]); r = a["r"] * win.s * (1 + 0.06 * math.sin((t - t0) * 9)) * (0.6 + 0.4 * k)
            glow_line(im, lambda d, c, wd: d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c, width=wd), col, 9)
        elif kind == "arc":
            pts = [win.pt(p) for p in bez(a["pts"])]; seg = pts[:max(2, int(len(pts) * k))]
            def dr(d, c, wd, seg=seg, full=k >= 1, pts=pts):
                d.line(seg, fill=c, width=wd, joint="curve")
                if full:
                    (x1, y1), (x2, y2) = pts[-5], pts[-1]; ang = math.atan2(y2 - y1, x2 - x1)
                    for s in (2.6, -2.6): d.line([(x2, y2), (x2 + 46 * math.cos(ang + s), y2 + 46 * math.sin(ang + s))], fill=c, width=wd)
            glow_line(im, dr, col, 11)
        elif kind == "burst":
            (cx, cy) = win.pt(a["c"]); r = a["r"] * win.s; lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
            rr = random.Random(int(t * 12))
            for _ in range(46):
                ang = rr.uniform(0, 2 * math.pi); r0 = r * rr.uniform(1.0, 1.4); r1 = r0 + rr.uniform(300, 900)
                wd = rr.randint(3, 10)
                d.line([(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)), (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang))],
                       fill=(255, 255, 255, int(150 * (1 - 0.5 * k + 0.5))), width=wd)
            im.alpha_composite(lay)
        elif kind == "flash":
            al = int(255 * max(0.0, 1 - (t - t0) / 0.22))
            if al > 0: im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, al)))
    return im


PANEL = False


def tag(im, text, pos="tl"):
    if PANEL:   # slanted ink + yellow chip, matches the panel captions
        f = F(PANEL_F, 50); tw = f.getlength(text); d = ImageDraw.Draw(im)
        x, y = (40, 40) if pos == "tl" else (im.width - tw - 100, 40)
        slab(d, x + 8, y + 8, x + tw + 52, y + 74, P_INK, 0.25); slab(d, x, y, x + tw + 44, y + 66, P_YEL, 0.25)
        d.text((x + 22 + tw / 2, y + 33), text, font=f, fill=P_INK, anchor="mm"); return
    f = F(CAP, 54); tw = f.getlength(text); d = ImageDraw.Draw(im)
    x, y = (36, 36) if pos == "tl" else (im.width - tw - 80, 36)
    d.rounded_rectangle([x, y, x + tw + 44, y + 74], 12, fill=(236, 40, 46, 235))
    d.text((x + 22, y + 37), text, font=f, fill=(255, 255, 255), anchor="lm")


# ---------------- shot rendering ----------------
class ShotRun:
    """Yields area-sized frames for one (non-split) shot."""
    def __init__(self, spec, shot, n, aw, ah):
        self.spec, self.s, self.n, self.aw, self.ah = spec, shot, n, aw, ah
        self.rng = random.Random(hash(json.dumps(shot, sort_keys=True)) & 0xffff)

    def frames(self):
        s = self.s
        if s.get("dark"):
            src = dark_v(); gen = (src for _ in range(self.n)); key = "_dark"
        elif "img" in s:
            src = self.spec.image(s["img"]); gen = (src for _ in range(self.n)); key = s["img"]
        else:
            vr = VideoReader(self.spec.src[s["v"]], s.get("t", 0), s.get("speed", 1.0), self.n, s.get("freeze", False))
            gen = vr.frames(); key = None
        for i, fr in enumerate(gen):
            if fr is None: fr = Image.new("RGB", (self.aw, self.ah))
            u = i / max(1, self.n - 1); t = i / FPS
            cx, cy, h = cam_at(s.get("cam"), u, *fr.size)
            for a in s.get("fx", []):
                if a["k"] == "shake" and a.get("t0", 0) <= t <= a.get("t1", 1e9):
                    amp = a.get("a", 16) * max(0, 1 - (t - a.get("t0", 0)) / a.get("dur", 0.5))
                    cx += self.rng.uniform(-amp, amp); cy += self.rng.uniform(-amp, amp)
            win = Win(cx, cy, h, fr.size[0], fr.size[1], self.aw, self.ah, s.get("clamp", True))
            im = apply_fx(framed(fr, win, key), s.get("fx", []), t, win, self.rng)
            if s.get("in") == "flash" and t < 0.2: im.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, int(255 * (1 - t / 0.2)))))
            if s.get("tag"): tag(im, s["tag"], s.get("tag_pos", "tl"))
            yield im


def shot_frames(spec, shot, n):
    if "split" in shot:
        ah = (H - 16) // 2
        top = ShotRun(spec, shot["split"]["top"], n, W, ah).frames()
        bot = ShotRun(spec, dict(shot["split"]["bot"], tag_pos="tr"), n, W, H - 16 - ah).frames()
        for a, b in zip(top, bot):
            im = Image.new("RGBA", (W, H), (255, 214, 0, 255)); im.alpha_composite(a, (0, 0)); im.alpha_composite(b, (0, ah + 16))
            yield im
    else:
        yield from ShotRun(spec, shot, n, W, H).frames()


_DARK = []
def dark_v():
    if not _DARK:
        bg = gfx_v.G.dark_bg(1.0); sc = H / bg.height
        bg = bg.resize((int(bg.width * sc), H), Image.LANCZOS); x = (bg.width - W) // 2
        _DARK.append(bg.crop((x, 0, x + W, H)))
    return _DARK[0]


_VIG = []
def vignette():
    if not _VIG:
        m = Image.new("L", (W // 8, H // 8), 0); d = ImageDraw.Draw(m)
        d.ellipse([-W // 16, -H // 32, W // 8 + W // 16, H // 8 + H // 32], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(18)).resize((W, H))
        v = Image.new("RGBA", (W, H), (0, 0, 0, 0)); v.putalpha(ImageOps.invert(m).point(lambda x: int(x * 0.55)))
        _VIG.append(v)
    return _VIG[0]


# ---------------- timeline ----------------
def timeline(spec, idx):
    lines = spec.s["lines"]; audio, caps, plan, t = [], [], [], 0.0
    starts, pend = [], []
    vo = [(i, voice(spec, lines[i].get("say", lines[i]["text"]))) for i in idx if "clip" not in lines[i]]
    whisper_batch(spec, [w for _, w in vo]); vo = dict(vo)
    for i in idx:
        ln = lines[i]
        if "clip" in ln:
            c = ln["clip"]; D = c["d"] + ln.get("pause", 0.1)
            audio.append(("clip", c, t))
            ws_ = ln.get("caption", "").split(); tot = sum(len(w) + 1 for w in ws_) or 1; acc, wt = 0, []
            for w in ws_: wt.append((w, c.get("lead", 0.1) + (c["d"] - 0.3) * acc / tot)); acc += len(w) + 1
            for ch in chunks(wt):
                caps.append((t + ch[0][1], [(w, t + st) for w, st in ch], True, None, ln.get("who")))
            lw = wt
        else:
            wav = vo[i]; D = dur(wav) + ln.get("pause", 0.22)
            audio.append(("vo", wav, t))
            lw = word_times(spec, wav, ln["text"])
            for ch in chunks(lw):
                caps.append((t + ch[0][1], [(w, t + st) for w, st in ch], False, None, None))
        ws = sum(s.get("w", 1) for s in ln["shots"]); tt = t
        for s in ln["shots"]:
            L = D * s.get("w", 1) / ws; plan.append((tt, L, s)); tt += L
        starts.append(t); pend += [(len(starts) - 1, g, t, lw) for g in ln.get("gfx", [])]
        t += D
    starts.append(t); spec.gfx = []
    for li, g0, t0, lw in pend:
        g = dict(g0); st = t0 + anchor(g.get("at", 0), lw); g["_s"] = st
        g["_e"] = starts[min(len(starts) - 1, li + g.get("span", 1))] + (0.5 if li + g.get("span", 1) >= len(starts) - 1 else 0)
        if "until" in g: g["_e"] = t0 + anchor(g["until"], lw)
        if "lat" in g: g["_lat"] = t0 + anchor(g["lat"], lw) - st
        for key, pos in (("lines", 1), ("items", 4)):
            if key in g: g["_at"] = [max(0.0, t0 + anchor(it[pos] if len(it) > pos else 0, lw) - st) for it in g[key]]
        spec.gfx.append(g)
    return audio, caps, plan, t


def norm(w): return re.sub(r"[^a-z0-9]", "", w.lower())


def anchor(at, lw):
    """Seconds from the line start: a number, or "w:<word>" (first matching word of the line, "#2" = second match)."""
    if not isinstance(at, str): return float(at)
    word, _, nth = at[2:].partition("#"); nth = int(nth or 1)
    hits = [st for w, st in lw if norm(w) == norm(word)]
    if len(hits) < nth: raise SystemExit(f"anchor {at!r} not found in: {' '.join(w for w, _ in lw)}")
    return hits[nth - 1]


def compose(spec, caps, now, im):
    for g in getattr(spec, "gfx", []):
        if g["_s"] <= now < g["_e"]:   # own layer, so semi-transparent shapes blend instead of replacing pixels
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); gfx_v.DRAW[g["k"]](lay, g, now - g["_s"]); im.alpha_composite(lay)
    cur = [c for c in caps if c[0] <= now and (c[3] is None or now <= c[3] + 0.15)]
    if cur:
        st, ch, quote, _, who = cur[-1]
        if ch:
            if spec.s.get("cap_style", "panel") == "panel": ci = cap_panel(spec, ch, now, quote, who)
            else: ci = cap_img(spec, ch, now, False)
            y = 960 if spec.s.get("cap_y") == "mid" else spec.s.get("cap_y", 1330)
            im.alpha_composite(ci, (int(W / 2 - ci.width / 2), int(y - ci.height / 2)))
    return im


def render(spec, line_range=None, draft=False, only_frames=None):
    idx = list(range(len(spec.s["lines"])))
    if line_range: idx = idx[line_range[0] - 1:line_range[1]]
    audio, caps, plan, T = timeline(spec, idx)
    T += 0.5; plan[-1] = (plan[-1][0], plan[-1][1] + 0.5, plan[-1][2])
    tag_ = ("_draft" if draft else "") + (f"_l{line_range[0]}-{line_range[1]}" if line_range else "")
    if only_frames:
        for want in only_frames:
            for st, L, s in plan:
                if st <= want < st + L:
                    n = int(round(L * FPS)); k = min(n - 1, int((want - st) * FPS))
                    for j, fr in enumerate(shot_frames(spec, s, k + 1)): pass
                    im = compose(spec, caps, want, fr); im.alpha_composite(vignette())
                    p = spec.work / f"frame_{want:.1f}.jpg"; im.convert("RGB").resize((540, 960)).save(p, quality=85); print(p)
        return
    vtmp = spec.work / f"{spec.name}{tag_}_v.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast" if draft else "medium", "-crf", "24" if draft else "18",
                            "-pix_fmt", "yuv420p", str(vtmp)], stdin=subprocess.PIPE)
    gi = 0
    for st, L, s in plan:
        n = int(round((st + L) * FPS)) - gi
        for fr in shot_frames(spec, s, n):
            now = gi / FPS; im = compose(spec, caps, now, fr); im.alpha_composite(vignette())
            enc.stdin.write(im.convert("RGB").tobytes()); gi += 1
    enc.stdin.close(); enc.wait()
    # audio: voice-over + show-audio clips (+ music, ducked by sidechain under the voice)
    inputs, fc, labels = [], [], []
    for i, (kind, a, at) in enumerate(audio):
        if kind == "vo":
            inputs += ["-i", str(a)]; fc.append(f"[{i + 1}:a]adelay={int(at * 1000)}:all=1,volume=1.45[a{i}]")
        else:
            inputs += ["-ss", str(a["t"]), "-t", str(a["d"]), "-i", str(spec.src[a["src"]])]
            fc.append(f"[{i + 1}:a]aresample=48000,afade=in:d=0.05,afade=out:st={a['d'] - 0.12:.2f}:d=0.12,volume={a.get('vol', 1.3)},"
                      f"adelay={int(at * 1000)}:all=1[a{i}]")
        labels.append(f"[a{i}]")
    ev = [(g["_s"], gfx_v.SFX_OF[g["k"]]) for g in getattr(spec, "gfx", []) if g["k"] in gfx_v.SFX_OF]
    ev += [(st + a.get("t0", 0), "hit") for st, L, s in plan for a in s.get("fx", []) if a["k"] == "shake"]
    ev += [(st, "whoosh") for st, L, s in plan if s.get("in") == "flash"]
    if ev:
        sfx = spec.work / "sfx.wav"; (spec.work / "sfx.json").write_text(json.dumps({"total": T, "events": sorted(ev)}))
        run([VPY, str(Path(__file__).parent / "sfx.py"), str(spec.work / "sfx.json"), str(sfx)])
        inputs += ["-i", str(sfx)]; fc.append(f"[{len(audio) + 1}:a]aresample=48000,volume={spec.s.get('sfx_db', -4)}dB[sx]"); labels.append("[sx]")
    n = len(labels); mix = "".join(labels)
    fc.append(f"{mix}amix=inputs={n}:normalize=0:duration=longest[voice]")
    mu = spec.s.get("music")
    if mu:
        inputs += ["-ss", str(mu.get("start", 0)), "-i", mu["path"]]
        fc.append(f"[{len(audio) + (2 if ev else 1)}:a]atrim=0:{T:.3f},asetpts=PTS-STARTPTS,aresample=48000,volume={mu.get('db', -16)}dB,afade=out:st={T - 1.2:.2f}:d=1.2[m]")
        fc.append("[voice]asplit[v1][v2];[m][v2]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=300[md];"
                  f"[v1][md]amix=inputs=2:normalize=0:duration=longest,atrim=0:{T:.3f},loudnorm=I=-14:TP=-1.5[out]")
    else:
        fc.append(f"[voice]atrim=0:{T:.3f},loudnorm=I=-14:TP=-1.5[out]")
    out = spec.dir / f"{spec.name}{tag_}.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(vtmp), *inputs, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[out]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    print(out, round(dur(out), 2))
    return T


def timing(spec):
    """Print the line start times (to place music hits and check pacing)."""
    _, caps, plan, T = timeline(spec, list(range(len(spec.s["lines"]))))
    t = 0
    for st, L, s in plan: print(f"{st:6.2f} {L:5.2f} {s.get('v') or s.get('img') or 'split'}")
    print("total", round(T, 2))


if __name__ == "__main__":
    cmd, sp = sys.argv[1], Spec(sys.argv[2])
    lr = None
    if "--lines" in sys.argv: a, b = sys.argv[sys.argv.index("--lines") + 1].split("-"); lr = (int(a), int(b))
    if cmd == "render": render(sp, lr, "--draft" in sys.argv)
    elif cmd == "frames": render(sp, lr, True, [float(x) for x in sys.argv[3:] if not x.startswith("--")])
    elif cmd == "timing": timing(sp)
