"""Breakdown-shorts engine: technique-breakdown Shorts (1080x1920) from a JSON spec.

Default layout "full": footage fills 1080x1920, the ONLY text is the captions (rule), plus an optional
branded "outro" card over the last line. Legacy layout "split": top 560 px text board + 1080x1360 footage.
Drawings: iso (isolate a fighter: colour outline + glow, everything else dark/grey; masks from segment.py),
zoom (shot-level animated punch-in), arc, box, spot, glow (body-part outline), ring, trail (strike light trail), flash (impact burst), steps (footprints),
fat (tapered arrow), dim (darken frame); label is skipped in subtitles-only mode.
Style "brutal" (spec "style"): black-italic captions on a red slash with glitch, VS intro block (line "intro": true),
hazard-tape outro, white flash + RGB split on every cut (the look of the Mousasi long video).
Shots: speed 0 = freeze frame; "stack": [sub-shots] = 2-3 strips on one screen (pattern episodes).
Rules for content and workflow: knowledge/mma/breakdown_shorts.md

Commands (run with system python3; TTS and Whisper are called in the project venv):
  python3 engine.py sheet  SPEC SOURCE START END [STEP]   1-per-STEP-s contact sheet of the source (cropped), for finding moments
  python3 engine.py grid   SPEC SOURCE T [T ...]           full-size frames with a labelled 50 px grid -> coordinates for drawings
  python3 engine.py render SPEC [--lines A-B] [--draft]    render the short (or only some lines; --draft = fast, lower quality)

Coordinates in a spec are always in SOURCE pixels after the source "crop" (what `grid` shows).
"""
import hashlib, json, math, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

PROJ = Path(__file__).resolve().parents[2]
VPY = str(PROJ / ".venv/bin/python")
AIPY = "/home/hovo/mma-imagegen/venv/bin/python"   # torch + torchvision (CUDA) for segment.py
LIB = PROJ / "media/library"
KEYS = Path("/home/hovo/Downloads/keys.txt")
W, H, FPS = 1080, 1920, 30
TOP, FH = 0, 1920            # set per spec in render(): full = (0, 1920), split = (560, 1360)


def set_layout(layout):
    global TOP, FH
    TOP, FH = (560, 1360) if layout == "split" else (0, 1920)
NOTO = "/usr/share/fonts/truetype/noto/"
CAP, MONO = NOTO + "NotoSansDisplay-ExtraCondensedBlack.ttf", NOTO + "NotoSansMono-CondensedExtraBold.ttf"
COL = {"white": (255, 255, 255), "yellow": (255, 214, 0), "red": (226, 34, 40), "cyan": (80, 220, 255), "green": (60, 220, 120)}
INK = (248, 244, 236)
_FONTS = {}


def F(p, s):
    if (p, s) not in _FONTS: _FONTS[(p, s)] = ImageFont.truetype(p, s)
    return _FONTS[(p, s)]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode: print(r.stderr[-2500:]); raise SystemExit(1)
    return r.stdout


def dur(p): return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))


# ---------------- spec ----------------
class Spec:
    def __init__(self, path):
        self.path = Path(path).resolve(); s = json.loads(self.path.read_text())
        self.s = s; self.dir = self.path.parent
        self.work = self.dir / "work"; self.work.mkdir(exist_ok=True)
        self.name = s["name"]
        self.layout = s.get("layout", "full")
        self.brutal = s.get("style") == "brutal"
        self.subs_only = s.get("text_mode", "subtitles_only") == "subtitles_only"
        self.voice = s.get("voice", {}).get("name", "fr-FR-RemyMultilingualNeural")
        self.rate = s.get("voice", {}).get("rate", 1.08)
        self.phon = {k: v for k, v in s.get("phonemes", {}).items()}  # "[[KEY]]": ["word", "ipa"]
        self.key = {}
        for c, words in s.get("key_words", {}).items():
            for w in words: self.key[w.lower()] = COL[c]

    def source(self, key):
        src = self.s["sources"][key]
        p = Path(src["path"]) if "path" in src else LIB / src["library_id"] / "video.mp4"
        crop = src.get("crop")  # [x, y, w, h] in the original video
        if not crop:
            w, h = map(int, run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                 "-of", "csv=p=0", str(p)]).strip().split(","))
            crop = [0, 0, w, h]
        return p, crop

    def plain(self, t):
        for k, (w, _) in self.phon.items(): t = t.replace(k, w)
        return t


# ---------------- voice ----------------
def voice(spec, text):
    h = hashlib.md5((text + spec.voice + str(spec.rate) + json.dumps(spec.phon, ensure_ascii=False)).encode()).hexdigest()[:10]
    mp3, wav = spec.work / f"v_{h}.mp3", spec.work / f"v_{h}.wav"
    if not mp3.exists():
        env = dict(os.environ)
        for line in KEYS.read_text().splitlines():
            if line.startswith("export ") and "=" in line:
                k, v = line[7:].split("=", 1); env[k.strip()] = v.strip().strip('"').strip("'")
        raw = {k: f'<phoneme alphabet="ipa" ph="{ipa}">{w}</phoneme>' for k, (w, ipa) in spec.phon.items()}
        # azure_tts turns inline <phoneme> tags into real SSML itself (backend/phonemes.py) and escapes the rest
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import backend.azure_tts as AT; raw = json.loads(sys.argv[5])\n"
                "t = sys.argv[2]\nfor k, v in raw.items(): t = t.replace(k, v)\n"
                "AT.synthesize_to_file(t, sys.argv[3], sys.argv[4], rate=float(sys.argv[6]))")
        run([VPY, "-c", code, str(PROJ), text, spec.voice, str(mp3), json.dumps(raw), str(spec.rate)], cwd=str(PROJ), env=env)
    if not wav.exists():
        run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af",
             # tail: -65 dB and keep 0.12 s, a -45 dB trim cut soft word endings ("комментариях" lost its "х", 26 Dec 2026)
             "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
             "silenceremove=start_periods=1:start_threshold=-65dB:start_silence=0.12,areverse,"
             "aresample=48000", "-ac", "1", str(wav)])
    return wav


def word_times(spec, wav, text):
    js = wav.with_suffix(".words.json")
    if not js.exists():
        code = ("import whisper, json, sys; m = whisper.load_model('small', device='cpu');"
                "r = m.transcribe(sys.argv[1], language='ru', word_timestamps=True, fp16=False);"
                "json.dump([[w['word'], w['start'], w['end']] for s in r['segments'] for w in s['words']], open(sys.argv[2], 'w'))")
        run([VPY, "-c", code, str(wav), str(js)])
    ww = json.load(open(js)); words = spec.plain(text).split(); D = dur(wav)
    if len(ww) == len(words): st = [w[1] for w in ww]
    else:
        a, b = (ww[0][1], ww[-1][2]) if ww else (0, D)
        tot = sum(len(w) + 1 for w in words); acc, st = 0, []
        for w in words: st.append(a + (b - a) * acc / tot); acc += len(w) + 1
    st[0] = 0.0
    return list(zip(words, st))


def chunks(words_t, maxc=16):
    out, cur = [], []
    for w, t in words_t:
        if cur and (len(" ".join(x for x, _ in cur + [(w, t)])) > maxc or len(cur) == 3): out.append(cur); cur = []
        cur.append((w, t))
        if w[-1] in ".?!,—:": out.append(cur); cur = []
    if cur: out.append(cur)
    return [(c[0][1], c) for c in out]


def cap_style_img(spec, chunk, age, now, st):
    """Channel caption style (spec["caption"]): italic font, active word in a coloured pill (karaoke),
    key words in their colour, soft drop shadow + thin outline."""
    f = F(st.get("font", NOTO + "NotoSansDisplay-CondensedBlackItalic.ttf"), st.get("size", 100))
    words = [w.upper() for w, _ in chunk]; times = [t for _, t in chunk]
    act = max([i for i, t in enumerate(times) if t <= now] or [0])
    pad, gap = 18, f.getlength(" ")
    widths = [f.getlength(w) for w in words]
    tw = sum(widths) + gap * (len(words) - 1) + 2 * pad + 40
    hgt = int(st.get("size", 100) * 1.7)
    tmp = Image.new("RGBA", (int(tw), hgt), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    sh = Image.new("RGBA", tmp.size, (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
    pill = tuple(st.get("pill", (255, 92, 31))); ink = tuple(st.get("ink", (255, 255, 255)))
    x, cy = 20 + pad, hgt // 2
    for i, w in enumerate(words):
        col = spec.key.get(w.lower().strip(".,?!—:«»"), ink)
        if i == act:
            k = min(1, (now - times[i]) / 0.08) if now >= times[i] else 1
            d.rounded_rectangle([x - pad, cy - hgt * 0.36, x + widths[i] + pad, cy + hgt * 0.34], 18, fill=pill + (int(255 * k),))
            col = ink
        ds.text((x + 6, cy + 8), w, font=f, fill=(0, 0, 0, 200), anchor="lm")
        d.text((x, cy), w, font=f, fill=col, anchor="lm", stroke_width=st.get("stroke", 3), stroke_fill=(10, 10, 14))
        x += widths[i] + gap
    out = sh.filter(ImageFilter.GaussianBlur(8)); out.alpha_composite(tmp)
    if out.width > W - 60: out = out.resize((W - 60, int(out.height * (W - 60) / out.width)), Image.LANCZOS)
    sc = 1.0 + max(0.0, 0.10 * (1 - age / 0.12))
    if sc != 1: out = out.resize((int(out.width * sc), int(out.height * sc)), Image.LANCZOS)
    return out


# ---------------- style "brutal" ----------------
BR_RED, BR_YEL, BR_CYAN, BR_INK = (227, 0, 27), (255, 212, 0), (0, 220, 255), (244, 241, 234)
BR_HEAD = NOTO + "NotoSansDisplay-ExtraCondensedBlackItalic.ttf"
BR_MONO = NOTO + "NotoSansMono-CondensedBold.ttf"


def br_slash(d, x0, y0, x1, y1, col, skew=0.32):
    s = (y1 - y0) * skew
    d.polygon([(x0 + s, y0), (x1 + s, y0), (x1 - s * 0.2, y1), (x0 - s * 0.2, y1)], fill=col)


def br_text(im, xy, text, f, col, anchor="lm", shadow=8, glitch=0.0):
    """Hard offset shadow (no blur) + optional cyan/red misregistration."""
    d = ImageDraw.Draw(im); x, y = xy
    d.text((x + shadow, y + shadow), text, font=f, fill=(0, 0, 0, 235), anchor=anchor)
    if glitch > 0:
        g = int(10 * glitch)
        d.text((x - g, y), text, font=f, fill=BR_CYAN + (int(200 * glitch),), anchor=anchor)
        d.text((x + g, y), text, font=f, fill=BR_RED + (int(220 * glitch),), anchor=anchor)
    d.text((x, y), text, font=f, fill=col, anchor=anchor, stroke_width=3, stroke_fill=(8, 8, 10))


def cap_brutal_img(spec, chunk, age, now):
    """Captions: ExtraCondensed Black Italic caps, active word on a blood-red slash, key words hazard yellow,
    hard shadow, a short cyan/red glitch when a new caption appears."""
    st = spec.s.get("caption", {}); size = st.get("size", 132)
    f = F(BR_HEAD, size)
    words = [w.upper() for w, _ in chunk]; times = [t for _, t in chunk]
    act = max([i for i, t in enumerate(times) if t <= now] or [0])
    gap = f.getlength(" ") * 0.9; widths = [f.getlength(w) for w in words]
    hgt = int(size * 1.55); tw = int(sum(widths) + gap * (len(words) - 1) + 120)
    im = Image.new("RGBA", (tw, hgt), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    x, cy = 50, hgt // 2
    gl = max(0.0, 1 - age / 0.16)
    for i, w in enumerate(words):
        col = spec.key.get(w.lower().strip(".,?!—:«»"), BR_INK)
        if i == act:
            k = min(1, (now - times[i]) / 0.07) if now >= times[i] else 1
            pad = 16
            br_slash(d, x - pad, cy - size * 0.46, x - pad + (widths[i] + 2 * pad) * k, cy + size * 0.42, BR_RED + (255,))
            col = BR_INK if col == BR_INK else (col if col != BR_RED else BR_INK)
        br_text(im, (x, cy), w, f, col, glitch=gl)
        x += widths[i] + gap
    if im.width > W - 50: im = im.resize((W - 50, int(im.height * (W - 50) / im.width)), Image.LANCZOS)
    sc = 1.0 + max(0.0, 0.16 * (1 - age / 0.10))
    if sc != 1: im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
    return im


def br_tape(im, y, h, text, k=1.0, x0=-40, x1=W + 40):
    """Hazard tape: yellow/black diagonal stripes with a black label box."""
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rectangle([x0, y, x1, y + h], fill=BR_YEL + (255,))
    for sx in range(x0 - h, x1 + h, 56):
        d.polygon([(sx, y + h), (sx + 28, y + h), (sx + 28 + h, y), (sx + h, y)], fill=(12, 12, 12, 255))
    f = F(BR_MONO, int(h * 0.62)); tw = f.getlength(text)
    bx = W // 2 - tw / 2 - 26
    d.rectangle([bx, y + 6, bx + tw + 52, y + h - 6], fill=(10, 10, 11, 255))
    d.text((W // 2, y + h // 2), text, font=f, fill=BR_YEL + (255,), anchor="mm")
    lay = lay.rotate(-2.2, resample=Image.BICUBIC, center=(W // 2, y + h // 2))
    if k < 1: lay = ImageChops.offset(lay, int(-W * (1 - k)), 0)
    im.alpha_composite(lay)


def intro_brutal(spec, t_in):
    """VS block in the upper third over the first line: tape, FIGHTER A on a red slash, VS, FIGHTER B."""
    o = spec.s.get("intro", {}); im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ease = lambda a: 1 - (1 - min(1, max(0, a))) ** 3
    top = Image.new("RGBA", (W, 760), (0, 0, 0, 0)); g = ImageDraw.Draw(top)
    for y in range(760): g.line([(0, y), (W, y)], fill=(0, 0, 0, int(190 * (1 - y / 760) ** 1.3)))
    im.alpha_composite(top)
    if o.get("tape"): br_tape(im, 150, 64, o["tape"], ease(t_in / 0.35))
    fa = F(BR_HEAD, 150); d = ImageDraw.Draw(im)
    a = ease((t_in - 0.15) / 0.3)
    if a > 0:
        tw = fa.getlength(o.get("a", "")); x = 70 - (1 - a) * 900
        br_slash(d, x - 20, 262, x + tw + 30, 418, BR_RED + (255,))
        br_text(im, (x, 340), o.get("a", ""), fa, BR_INK, glitch=max(0, 1 - (t_in - 0.15) / 0.25))
    v = ease((t_in - 0.45) / 0.2)
    if v > 0:
        fv = F(BR_HEAD, int(120 * (2.2 - 1.2 * v)))
        br_text(im, (W // 2, 480), "VS", fv, BR_YEL + (int(255 * v),), anchor="mm", glitch=max(0, 1 - (t_in - 0.45) / 0.3))
    b = ease((t_in - 0.6) / 0.3)
    if b > 0:
        tw = fa.getlength(o.get("b", "")); x = W - 70 - tw + (1 - b) * 900
        br_text(im, (x, 620), o.get("b", ""), fa, BR_INK, glitch=max(0, 1 - (t_in - 0.6) / 0.25))
        ImageDraw.Draw(im).rectangle([x, 700, x + tw * b, 714], fill=BR_RED + (255,))
    return im


def outro_brutal(spec, t_in):
    o = spec.s.get("outro", {}); im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    k = min(1, max(0, t_in / .3)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, H], fill=(6, 6, 8, int(165 * k)))
    br_tape(im, 520, 70, o.get("chip", "ПОЛНЫЙ РАЗБОР"), k)
    if o.get("title"):
        f = F(BR_HEAD, 170)
        lines = o["title"].split("\n")
        for j, ln in enumerate(lines):
            a = min(1, max(0, (t_in - 0.2 - j * 0.15) / 0.25))
            if a <= 0: continue
            tw = f.getlength(ln); x = W // 2 - tw / 2; y = 720 + j * 175
            if j == len(lines) - 1: br_slash(d, x - 30, y - 80, x - 30 + (tw + 60) * a, y + 78, BR_RED + (255,))
            br_text(im, (x, y), ln, f, BR_INK + (int(255 * a),), glitch=max(0, 1 - (t_in - 0.2 - j * 0.15) / 0.25))
    if o.get("sub"):
        a = min(1, max(0, (t_in - 0.6) / 0.25)); fs = F(BR_HEAD, 84)
        y = 720 + 175 * len(o.get("title", "").split("\n")) + 30
        br_text(im, (W // 2, y), o["sub"], fs, BR_YEL + (int(255 * a),), anchor="mm")
        bob = 14 * math.sin(t_in * 6)
        ay = y + 110 + bob
        d.polygon([(W // 2 - 55, ay), (W // 2 + 55, ay), (W // 2, ay + 70)], fill=BR_YEL + (int(255 * a),))
    return im


def brutal_cut_fx(im, k):
    """First frames of every shot: white flash (2 frames) + RGB split decaying over 6 frames."""
    if k >= 6: return im
    rgb = im.convert("RGB")
    if k < 2: rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (255, 255, 255)), 0.55 if k == 0 else 0.25)
    sh = int(14 * (1 - k / 6))
    if sh:
        r, g, b = rgb.split()
        rgb = Image.merge("RGB", (ImageChops.offset(r, sh, 0), g, ImageChops.offset(b, -sh, 0)))
    return rgb.convert("RGBA")


def cap_img(spec, chunk, age, now=None):
    if spec.brutal and now is not None: return cap_brutal_img(spec, chunk, age, now)
    st = spec.s.get("caption")
    if st and now is not None: return cap_style_img(spec, chunk, age, now, st)
    size = 88 if spec.layout == "split" else 112
    f = F(CAP, size); s = " ".join(w for w, _ in chunk).upper()
    tmp = Image.new("RGBA", (int(f.getlength(s)) + 60, 150 + (size - 88)), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp); x = 30
    for w in s.split():
        col = spec.key.get(w.lower().strip(".,?!—:«»"), INK)
        d.text((x, tmp.height // 2), w, font=f, fill=col, anchor="lm", stroke_width=8, stroke_fill=(8, 8, 10)); x += f.getlength(w + " ")
    if tmp.width > W - 80: tmp = tmp.resize((W - 80, int(tmp.height * (W - 80) / tmp.width)), Image.LANCZOS)
    sc = 1.0 + max(0.0, 0.14 * (1 - age / 0.12))
    if sc != 1: tmp = tmp.resize((int(tmp.width * sc), int(tmp.height * sc)), Image.LANCZOS)
    return tmp


_GR = []
def grain(i):
    if not _GR:
        for k in range(6):
            g = Image.effect_noise((W // 2, H // 2), 40).resize((W, H)).convert("L")
            _GR.append(Image.merge("RGBA", (g, g, g, Image.new("L", (W, H), 14))))
    return _GR[i % 6]


# ---------------- footage + drawings ----------------
class View:
    """Maps source(cropped) coordinates to the footage area for one shot.
    fit=None: crop the full source height and fill the footage area (strong zoom).
    fit=N:    show N source px of width at full output width (sharper), blurred fill above/below."""
    def __init__(self, crop, cx, fit=None):
        self.cx0, self.cy0, self.cw, self.ch = crop
        self.fit = fit
        self.w = fit if fit else self.ch * W / FH
        self.w = min(self.w, self.cw)
        self.x0 = max(0, min(self.cw - self.w, cx - self.w / 2))
        self.s = W / self.w if fit else FH / self.ch
        self.oy = (FH - self.ch * self.s) / 2 if fit else 0

    def pt(self, p): return ((p[0] - self.x0) * self.s, p[1] * self.s + self.oy)


def shot_frames(path, view, start, speed, n, draft):
    fl = "bilinear" if draft else "lanczos"
    sharp = "" if draft else "unsharp=5:5:0.6,"
    tail = f"eq=contrast=1.08:saturation=1.08,setpts=PTS/{speed},fps={FPS}"
    if view.fit:
        fh = int(round(view.ch * view.s / 2) * 2)
        bgw = view.ch * W / FH
        bgx = view.cx0 + max(0, min(view.cw - bgw, view.x0 + view.w / 2 - bgw / 2))
        fc = (f"[0:v]split[a][b];[a]crop={bgw:.0f}:{view.ch}:{bgx:.0f}:{view.cy0},scale={W // 4}:{FH // 4},boxblur=12:2,"
              f"scale={W}:{FH},eq=brightness=-0.22:saturation=0.7[bg];"
              f"[b]crop={view.w:.0f}:{view.ch}:{view.cx0 + view.x0:.0f}:{view.cy0},scale={W}:{fh}:flags={fl},{sharp}null[fg];"
              f"[bg][fg]overlay=0:{int(view.oy)},{tail}[v]")
        args = ["-filter_complex", fc, "-map", "[v]"]
    else:
        args = ["-vf", f"crop={view.w:.0f}:{view.ch}:{view.cx0 + view.x0:.0f}:{view.cy0},scale={W}:{FH}:flags={fl},{sharp}{tail}"]
    if speed == 0:  # freeze frame: one frame held for the whole shot
        args = [x.replace(f"setpts=PTS/{speed},", "") for x in args]
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start}", "-i", str(path), "-frames:v", "1", *args,
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        b = p.stdout.read(W * FH * 3); p.stdout.close(); p.wait()
        im = Image.frombytes("RGB", (W, FH), b) if len(b) == W * FH * 3 else None
        for _ in range(n): yield im.copy() if im else None  # copy: drawings (dim/spot) paste into the frame
        return
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start}", "-i", str(path), "-frames:v", str(n), *args,
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    last = None
    for _ in range(n):
        b = p.stdout.read(W * FH * 3)
        if len(b) == W * FH * 3: last = Image.frombytes("RGB", (W, FH), b)
        yield last
    p.stdout.close(); p.wait()


def bez(pts, n=40):
    if len(pts) == 2: pts = [pts[0], ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2), pts[1]]
    p0, p1, p2 = pts
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]


def iso_draw(im, isos, t):
    """Isolate one or more fighters: outside the union of their masks grey + dark, each with its own coloured
    outline and glow."""
    ms = []
    for a in isos:
        files = a.get("_mfiles")
        if not files: continue
        k = min(1.0, (t - a.get("t0", 0)) / max(.01, a.get("dur", .3)))
        m = Image.open(files[min(len(files) - 1, int(round(t * FPS)))]).convert("L")
        if m.size != im.size: m = m.resize(im.size)
        ms.append((a, k, m.point(lambda v: 255 if v > 110 else 0)))
    if not ms: return im
    base = im.convert("RGB")
    union = ms[0][2]
    for _, _, m in ms[1:]: union = ImageChops.lighter(union, m)
    a0, k0 = ms[0][0], min(k for _, k, _ in ms)
    bg = ImageOps.grayscale(base).convert("RGB") if a0.get("gray", True) else base
    bg = Image.blend(bg, Image.new("RGB", im.size, (0, 0, 0)), max(a.get("dim", 150) for a, _, _ in ms) / 255)
    base.paste(bg, (0, 0), ImageChops.invert(union).point(lambda v: int(v * k0)))
    for a, k, m in ms:
        base = iso_outline(base, a, k, m)
    return base


def iso_outline(base, a, k, m):
    im = base
    col = COL[a.get("col", "red")]
    small = m.resize((im.width // 2, im.height // 2))
    edge = ImageChops.subtract(small.filter(ImageFilter.MaxFilter(7)), small).resize(im.size, Image.BILINEAR)
    glow = edge.filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, int(v * 2.2 * k)))
    base.paste(Image.new("RGB", im.size, col), (0, 0), glow)
    base.paste(Image.new("RGB", im.size, tuple(min(255, c + 70) for c in col)), (0, 0), edge.point(lambda v: int(v * k)))
    if a.get("fill"):
        base.paste(Image.new("RGB", im.size, col), (0, 0), m.point(lambda v: int(v * a["fill"] * k / 255)))
    return base


def apply_zoom(foot, s, t, view):
    """Shot-level "zoom": [{"c": [x, y] source px, "k": 1.6, "t0": s, "dur": s, "back": s (optional zoom-out time)}]."""
    z, c = 1.0, None
    for q in s.get("zoom", []):
        if t < q.get("t0", 0): continue
        u = min(1.0, (t - q.get("t0", 0)) / max(.01, q.get("dur", .5))); u = 1 - (1 - u) ** 3
        if q.get("back") is not None and t > q["back"]:
            v = min(1.0, (t - q["back"]) / max(.01, q.get("dur", .5))); u *= 1 - (1 - (1 - v) ** 3)
        z = 1 + (q.get("k", 1.6) - 1) * u; c = view.pt(q["c"])
    if c is None or z <= 1.001: return foot
    w, h = foot.width / z, foot.height / z
    x0 = max(0, min(foot.width - w, c[0] - w / 2)); y0 = max(0, min(foot.height - h, c[1] - h / 2))
    return foot.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize(foot.size, Image.BICUBIC)


def iso_prepare(spec, s, path, view, sp, n):
    """Writes the shot's frames to work/iso_<hash>/frames and runs segment.py once per shot (cached).
    Returns the frame files (render reads them instead of decoding the source again)."""
    isos = [a for a in s.get("anns", []) if a["kind"] == "iso"]
    if not isos: return None
    key = hashlib.md5(json.dumps([str(path), s["t"], sp, n, round(view.x0), round(view.w), view.fit,
                                  [a["pt"] for a in isos]]).encode()).hexdigest()[:10]
    d = spec.work / f"iso_{key}"; fd = d / "frames"
    if not (d / "done").exists():
        fd.mkdir(parents=True, exist_ok=True); last = None
        for k, fr in enumerate(shot_frames(path, view, s["t"], sp, 1 if sp == 0 else n, False)):
            fr = fr or last; last = fr
            if fr is not None: fr.save(fd / f"f{k:05d}.jpg", quality=93)
        pts = []
        for a in isos: x, y = view.pt(a["pt"]); pts += [f"{x:.0f}", f"{y:.0f}"]
        run([AIPY, str(Path(__file__).parent / "segment.py"), str(fd), str(d), *pts])
        (d / "done").write_text("ok")
    for i, a in enumerate(isos): a["_mfiles"] = sorted((d / f"p{i}").glob("f*.png"))
    return sorted(fd.glob("f*.jpg"))


def draw_anns(im, anns, t, view):
    if not anns: return im.convert("RGBA")
    isos = [a for a in anns if a["kind"] == "iso" and a.get("t0", 0) <= t <= a.get("t1", 1e9)]
    if isos: im = iso_draw(im, isos, t)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for a in anns:
        if a["kind"] == "iso": continue
        if t < a.get("t0", 0) or t > a.get("t1", 1e9): continue
        k = min(1.0, (t - a.get("t0", 0)) / max(.01, a.get("dur", .35)))
        col = COL[a.get("col", "white")]
        kind = a["kind"]
        if kind == "dim":
            im.paste(Image.new("RGB", im.size, (0, 0, 0)), (0, 0), Image.new("L", im.size, int(a.get("v", 120) * k)))
            continue
        if kind == "spot":
            m = Image.new("L", im.size, int(150 * k)); md = ImageDraw.Draw(m)
            (x, y), r = view.pt(a["c"]), a["r"] * view.s
            md.ellipse([x - r, y - r * 1.15, x + r, y + r * 1.15], fill=0)
            im.paste(Image.new("RGB", im.size, (0, 0, 0)), (0, 0), m.filter(ImageFilter.GaussianBlur(40)))
        elif kind == "arc":
            pts = [view.pt(p) for p in bez(a["pts"])]
            seg = pts[:max(2, int(len(pts) * k))]
            d.line(seg, fill=col + (255,), width=10, joint="curve")
            if k >= 1 and a.get("head", True):
                (x1, y1), (x2, y2) = pts[-4], pts[-1]; ang = math.atan2(y2 - y1, x2 - x1)
                for s in (2.6, -2.6): d.line([(x2, y2), (x2 + 42 * math.cos(ang + s), y2 + 42 * math.sin(ang + s))], fill=col + (255,), width=10)
        elif kind == "box":
            (x1, y1), (x2, y2) = view.pt(a["r"][:2]), view.pt(a["r"][2:])
            per = [(x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1)]
            L = 2 * ((x2 - x1) + (y2 - y1)) * k; pts = [per[0]]
            for i in range(4):
                (ax, ay), (bx, by) = per[i], per[i + 1]; sl = math.hypot(bx - ax, by - ay)
                if L >= sl: pts.append((bx, by)); L -= sl
                else: pts.append((ax + (bx - ax) * L / sl, ay + (by - ay) * L / sl)); break
            d.line(pts, fill=col + (255,), width=9)
        elif kind == "glow":   # glowing outline of a body part: ellipse c=[x,y], r=[rx,ry] (or r), optional pulse
            (x, y) = view.pt(a["c"]); r = a["r"] if isinstance(a["r"], list) else [a["r"], a["r"]]
            rx, ry = r[0] * view.s, r[1] * view.s
            pul = 0.75 + 0.25 * math.sin(t * 7) if a.get("pulse", True) else 1
            g = 1 + 0.08 * (1 - k)
            box = [x - rx * g, y - ry * g, x + rx * g, y + ry * g]
            d.ellipse(box, fill=col + (int(60 * k * pul),))
            d.ellipse(box, outline=col + (int(255 * k * pul),), width=a.get("w", 9))
        elif kind == "ring":   # thin circle drawn on progressively (e.g. around the clock)
            (x, y) = view.pt(a["c"]); r = a["r"] * view.s
            d.arc([x - r, y - r, x + r, y + r], -90, -90 + 360 * k, fill=col + (255,), width=a.get("w", 8))
        elif kind == "trail":  # light trail of a strike: a moving comet along a bezier, white core
            pts = [view.pt(p) for p in bez(a["pts"], 60)]; N = len(pts) - 1
            head = int(N * k); tail = max(0, head - int(N * a.get("len", 0.55)))
            if a.get("stay") and k >= 1: tail = 0
            for i in range(tail, head):
                f = (i - tail + 1) / max(1, head - tail)
                d.line([pts[i], pts[i + 1]], fill=col + (int(255 * f),), width=int(6 + 22 * f))
            for i in range(max(tail, head - 12), head):
                d.line([pts[i], pts[i + 1]], fill=(255, 255, 255, 230), width=7)
        elif kind == "flash":  # impact burst at c: expanding ring + rays
            u = min(1.0, (t - a.get("t0", 0)) / a.get("dur", 0.5)); (x, y) = view.pt(a["c"]); R = a.get("r", 90) * view.s / 2
            al = int(255 * (1 - u))
            rr = R * (0.4 + 1.4 * u); d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=col + (al,), width=10)
            for j in range(10):
                ang = j * math.pi / 5 + 0.3
                r1, r2 = R * (0.5 + u), R * (1.1 + 1.6 * u)
                d.line([(x + r1 * math.cos(ang), y + r1 * math.sin(ang)), (x + r2 * math.cos(ang), y + r2 * math.sin(ang))],
                       fill=(255, 255, 255, al), width=6)
            if u < 0.35: d.ellipse([x - R * .6, y - R * .6, x + R * .6, y + R * .6], fill=(255, 255, 255, int(200 * (1 - u / .35))))
        elif kind == "steps":  # footprints appearing one by one: pts=[[x,y,deg],...]
            gap = a.get("gap", 0.25)
            for j, (fx, fy, deg) in enumerate(a["pts"]):
                kk = min(1, max(0, (t - a.get("t0", 0) - j * gap) / 0.2))
                if kk <= 0: continue
                (x, y) = view.pt((fx, fy)); L, Wd = a.get("size", 40) * view.s, a.get("size", 40) * 0.45 * view.s
                c, sn = math.cos(math.radians(deg)), math.sin(math.radians(deg))
                poly = [(x + L * math.cos(q) * c - Wd * math.sin(q) * sn, y + L * math.cos(q) * sn + Wd * math.sin(q) * c)
                        for q in (i * math.pi / 10 for i in range(20))]
                d.polygon(poly, fill=col + (int(220 * kk),), outline=(255, 255, 255, int(255 * kk)))
        elif kind == "fat":    # thick tapered arrow (weight shift, movement): pts = 2 or 3 points
            pts = [view.pt(p) for p in bez(a["pts"], 30)]; seg = pts[:max(2, int(len(pts) * k))]
            for i in range(len(seg) - 1):
                f = i / max(1, len(pts) - 1)
                d.line([seg[i], seg[i + 1]], fill=col + (255,), width=int(10 + 18 * f))
            if k >= 1:
                (x1, y1), (x2, y2) = pts[-3], pts[-1]; ang = math.atan2(y2 - y1, x2 - x1); L2 = 60
                tip = (x2 + 20 * math.cos(ang), y2 + 20 * math.sin(ang))
                d.polygon([tip, (x2 - L2 * math.cos(ang - .55), y2 - L2 * math.sin(ang - .55)),
                           (x2 - L2 * math.cos(ang + .55), y2 - L2 * math.sin(ang + .55))], fill=col + (255,))
        elif kind == "label" and not a.get("_hide"):
            x, y = view.pt(a["at"]); f = F(CAP, 64); s = a["text"]; tw = f.getlength(s); al = int(255 * k)
            x = max(tw / 2 + 30, min(W - tw / 2 - 30, x))
            d.rounded_rectangle([x - tw / 2 - 22, y - 46, x + tw / 2 + 22, y + 46], 14, fill=COL[a.get("bg", "red")] + (al,))
            d.text((x, y), s, font=f, fill=(255, 255, 255, al), anchor="mm")
    im = im.convert("RGBA"); im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10))); im.alpha_composite(lay)
    return im


# ---------------- board ----------------
_BG = []
def board(spec, b, t_in):
    if not _BG:
        bg = Image.new("RGBA", (W, TOP)); d = ImageDraw.Draw(bg)
        for y in range(TOP): c = int(14 + 10 * y / TOP); d.line([(0, y), (W, y)], fill=(c, c, c + 4, 255))
        d.rectangle([40, 44, 250, 104], fill=COL["red"] + (255,)); d.text((145, 74), spec.s.get("chip", "РАЗБОР"), font=F(CAP, 52), fill=(255, 255, 255), anchor="mm")
        d.text((272, 74), spec.s["header"], font=F(MONO, 34), fill=INK, anchor="lm")
        _BG.append(bg)
    im = _BG[0].copy(); d = ImageDraw.Draw(im)
    pop = lambda a: min(1, max(0, a / .25))
    if b["type"] == "title":
        sz = 108
        while F(CAP, sz).getlength(b["title"]) > W - 90: sz -= 4
        d.text((W // 2, 210), b["title"], font=F(CAP, sz), fill=COL["yellow"] + (int(255 * pop(t_in)),), anchor="mm")
        if b.get("sub"): d.text((W // 2, 315), b["sub"], font=F(CAP, 72), fill=INK + (int(255 * pop(t_in - .4)),), anchor="mm")
    elif b["type"] == "options":
        for i, s in enumerate(b["items"]):
            a = pop(t_in - i * .55) if not b.get("hi") else 1
            if a <= 0: continue
            y = 150 + i * 92; on = b.get("hi") == i + 1
            if on: d.rounded_rectangle([60, y - 6, W - 60, y + 78], 14, fill=COL["red"] + (int(230 * a),))
            d.text((90, y + 36), f"{i + 1}. {s}", font=F(CAP, 70), fill=((255, 255, 255) if on else INK) + (int(255 * a),), anchor="lm")
    return im


def outro(spec, t_in):
    """Branded card over the end (the only non-caption text allowed)."""
    o = spec.s.get("outro")
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not o: return im
    k = min(1, max(0, t_in / .3)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, H], fill=(6, 6, 8, int(150 * k)))
    d.rectangle([W // 2 - 150, 640, W // 2 + 150, 716], fill=COL["red"] + (int(255 * k),))
    d.text((W // 2, 678), spec.s.get("chip", "РАЗБОР"), font=F(CAP, 64), fill=(255, 255, 255, int(255 * k)), anchor="mm")
    if o.get("title"):
        sz = 120
        while F(CAP, sz).getlength(o["title"]) > W - 90: sz -= 4
        d.text((W // 2, 830), o["title"], font=F(CAP, sz), fill=COL["yellow"] + (int(255 * k),), anchor="mm", stroke_width=6, stroke_fill=(8, 8, 10))
    if o.get("sub"): d.text((W // 2, 960), o["sub"], font=F(CAP, 72), fill=INK + (int(255 * k),), anchor="mm", stroke_width=5, stroke_fill=(8, 8, 10))
    return im


# ---------------- render ----------------
def render(spec, line_range=None, draft=False):
    set_layout(spec.layout)
    lines = spec.s["lines"]
    idx = list(range(len(lines)))
    if line_range: a, b = line_range; idx = idx[a - 1:b]
    audio, caps, plan, t = [], [], [], 0.0
    for i in idx:
        ln = lines[i]; say = ln.get("say", ln["text"])
        wav = voice(spec, say); D = dur(wav) + ln.get("pause", 0.25)
        for st, c in chunks(word_times(spec, wav, ln["text"])): caps.append((t + st, c, t))
        audio.append((wav, t)); ws = sum(s.get("w", 1) for s in ln["shots"]); tt = t
        for s in ln["shots"]:
            L = D * s.get("w", 1) / ws
            plan.append(dict(t=tt, L=L, shot=s, board=ln.get("board"), line_t=t, outro=bool(ln.get("outro")), intro=bool(ln.get("intro")))); tt += L
        t += D
    T = t + 0.6; plan[-1]["L"] += 0.6
    caps.sort(key=lambda x: x[0])
    name = spec.name + ("_draft" if draft else "") + (f"_l{line_range[0]}-{line_range[1]}" if line_range else "")
    vtmp = spec.work / f"{name}_v.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast" if draft else "medium", "-crf", "23" if draft else "18",
                            "-pix_fmt", "yuv420p", str(vtmp)], stdin=subprocess.PIPE)
    gi, last = 0, None
    for p in plan:
        s = p["shot"]; n = int(round(p["L"] * FPS))
        if "stack" in s:
            subs = []
            for q in s["stack"]:
                pq, cq = spec.source(q.get("src", "main")); vq = View(cq, q.get("cx", cq[2] / 2), q.get("fit"))
                subs.append((q, vq, shot_frames(pq, vq, q["t"], q.get("speed", 1.0), n, draft)))
            sh = FH // len(subs); lastq = [None] * len(subs)
            for k in range(n):
                now = gi / FPS; foot = Image.new("RGBA", (W, FH), (0, 0, 0, 255))
                for j, (q, vq, gen) in enumerate(subs):
                    fr = next(gen, None) or lastq[j]; lastq[j] = fr
                    if fr is None: continue
                    fr = draw_anns(fr, q.get("anns", []), k / FPS, vq)
                    cy = int(q.get("cy", 0.5) * FH); y0 = max(0, min(FH - sh, cy - sh // 2))
                    foot.alpha_composite(fr.crop((0, y0, W, y0 + sh)), (0, j * sh))
                dd = ImageDraw.Draw(foot)
                for j in range(1, len(subs)):
                    dd.rectangle([0, j * sh - 5, W, j * sh + 5], fill=COL[s.get("col", "red")] + (255,))
                im = Image.new("RGBA", (W, H), (0, 0, 0, 255)); im.alpha_composite(foot, (0, TOP))
                if p["outro"]: im.alpha_composite(outro(spec, now - p["line_t"]))
                cur = [c for c in caps if c[0] <= now]
                if cur:
                    ci = cap_img(spec, cur[-1][1], now - cur[-1][0], now - cur[-1][2])
                    im.alpha_composite(ci, (int(W / 2 - ci.width / 2), int(s.get("cap_y", 1500) - ci.height / 2)))
                if not draft: im.alpha_composite(grain(gi))
                enc.stdin.write(im.convert("RGB").tobytes()); gi += 1
            continue
        path, crop = spec.source(s.get("src", "main")); view = View(crop, s.get("cx", crop[2] / 2), s.get("fit"))
        sp = s.get("speed", 1.0)
        files = iso_prepare(spec, s, path, view, sp, n)
        gen = ((Image.open(files[min(j, len(files) - 1)]).convert("RGB") for j in range(n)) if files
               else shot_frames(path, view, s["t"], sp, n, draft))
        for k, fr in enumerate(gen):
            fr = fr or last; last = fr; now = gi / FPS
            anns = [dict(a, _hide=True) if (spec.subs_only and a["kind"] == "label") else a for a in s.get("anns", [])]
            foot = draw_anns(fr, anns, k / FPS, view)
            if s.get("zoom"): foot = apply_zoom(foot, s, k / FPS, view)
            if sp < .9 and not spec.subs_only:
                d = ImageDraw.Draw(foot); d.rounded_rectangle([W - 210, 24, W - 30, 84], 12, fill=(0, 0, 0, 180))
                d.text((W - 120, 54), f"x{sp:g}".replace(".", ","), font=F(MONO, 36), fill=COL["cyan"], anchor="mm")
            if spec.brutal: foot = brutal_cut_fx(foot, k)
            im = Image.new("RGBA", (W, H), (0, 0, 0, 255)); im.alpha_composite(foot, (0, TOP))
            if spec.brutal and p["intro"]: im.alpha_composite(intro_brutal(spec, now - p["line_t"]))
            if spec.layout == "split" and p["board"]:
                im.alpha_composite(board(spec, p["board"], now - p["line_t"]), (0, 0))
                ImageDraw.Draw(im).rectangle([0, TOP - 4, W, TOP + 4], fill=COL["red"])
            if p["outro"]: im.alpha_composite((outro_brutal if spec.brutal else outro)(spec, now - p["line_t"]))
            cur = [c for c in caps if c[0] <= now]
            if cur and not (spec.brutal and p["outro"] and spec.s.get("outro", {}).get("hide_caps")):
                ci = cap_img(spec, cur[-1][1], now - cur[-1][0], now - cur[-1][2])
                cy = 492 if spec.layout == "split" else spec.s.get("caption", {}).get("y", 1500)
                im.alpha_composite(ci, (int(W / 2 - ci.width / 2), int(cy - ci.height / 2)))
            if not draft: im.alpha_composite(grain(gi))
            enc.stdin.write(im.convert("RGB").tobytes()); gi += 1
    enc.stdin.close(); enc.wait()
    inputs, fc = [], []
    for i, (a, at) in enumerate(audio):
        inputs += ["-i", str(a)]; fc.append(f"[{i + 1}:a]adelay={int(at * 1000)}:all=1,volume=1.5[a{i}]")
    n = len(audio); mu = spec.s.get("music")
    mix = "".join(f"[a{i}]" for i in range(n))
    if mu:
        inputs += ["-i", mu["path"]]
        fc.append(f"[{n + 1}:a]atrim={mu.get('start', 0)}:{mu.get('start', 0) + T:.3f},asetpts=PTS-STARTPTS,aresample=48000,"
                  f"volume={mu.get('db', -19)}dB,afade=out:st={T - 1:.2f}:d=1[m]"); mix += "[m]"; n += 1
    fc.append(mix + f"amix=inputs={n}:normalize=0:duration=longest,atrim=0:{T:.3f},loudnorm=I=-14:TP=-1.5[out]")
    out = spec.dir / f"{name}.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(vtmp), *inputs, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[out]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)])
    print(out, round(dur(out), 2))


# ---------------- helpers for finding moments / coordinates ----------------
def sheet(spec, key, a, b, step=1.0):
    path, (x, y, w, h) = spec.source(key)
    out = spec.work / f"sheet_{key}_{int(a)}.jpg"
    n = int((b - a) / step)
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-to", str(b), "-i", str(path), "-vf",
         f"fps=1/{step},crop={w}:{h}:{x}:{y},scale=240:-2,drawtext=text='%{{pts\\:flt\\:{a}}}':fontcolor=yellow:fontsize=16:x=3:y=3:box=1:boxcolor=black@0.6,"
         f"tile=8x{max(1, math.ceil(n / 8))}", "-frames:v", "1", str(out)])
    print(out)


def grid(spec, key, times):
    path, (x, y, w, h) = spec.source(key)
    for t in times:
        out = spec.work / f"grid_{key}_{t}.jpg"
        tmp = spec.work / "_g.png"
        run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(path), "-frames:v", "1", "-vf", f"crop={w}:{h}:{x}:{y}", str(tmp)])
        im = Image.open(tmp).convert("RGB"); d = ImageDraw.Draw(im)
        for gx in range(0, w, 50): d.line([(gx, 0), (gx, h)], fill=(200, 200, 0), width=1); d.text((gx + 2, 2), str(gx), fill="yellow")
        for gy in range(0, h, 50): d.line([(0, gy), (w, gy)], fill=(200, 200, 0), width=1); d.text((2, gy + 2), str(gy), fill="yellow")
        if im.width > 1000: im = im.resize((1000, int(im.height * 1000 / im.width)))  # keep it cheap to look at
        im.save(out, quality=82); print(out)


if __name__ == "__main__":
    cmd, sp = sys.argv[1], Spec(sys.argv[2])
    if cmd == "render":
        lr = None
        if "--lines" in sys.argv: a, b = sys.argv[sys.argv.index("--lines") + 1].split("-"); lr = (int(a), int(b))
        render(sp, lr, "--draft" in sys.argv)
    elif cmd == "sheet": sheet(sp, sys.argv[3], float(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6]) if len(sys.argv) > 6 else 1.0)
    elif cmd == "grid": grid(sp, sys.argv[3], [float(x) for x in sys.argv[4:]])
