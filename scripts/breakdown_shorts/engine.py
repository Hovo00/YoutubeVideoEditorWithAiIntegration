"""Breakdown-shorts engine: technique-breakdown Shorts (1080x1920) from a JSON spec.

Layout: top 560 px analyst board (header chip, step title / options list, captions),
bottom 1360 px fight footage with slow motion and animated drawings (arc, box, label, spot).
Rules for content and workflow: knowledge/mma/breakdown_shorts.md

Commands (run with system python3; TTS and Whisper are called in the project venv):
  python3 engine.py sheet  SPEC SOURCE START END [STEP]   1-per-STEP-s contact sheet of the source (cropped), for finding moments
  python3 engine.py grid   SPEC SOURCE T [T ...]           full-size frames with a labelled 50 px grid -> coordinates for drawings
  python3 engine.py render SPEC [--lines A-B] [--draft]    render the short (or only some lines; --draft = fast, lower quality)

Coordinates in a spec are always in SOURCE pixels after the source "crop" (what `grid` shows).
"""
import hashlib, json, math, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJ = Path(__file__).resolve().parents[2]
VPY = str(PROJ / ".venv/bin/python")
LIB = PROJ / "media/library"
KEYS = Path("/home/hovo/Downloads/keys.txt")
W, H, FPS, TOP = 1080, 1920, 30, 560
FH = H - TOP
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
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import backend.azure_tts as AT; e = AT.escape; raw = json.loads(sys.argv[5])\n"
                "def p(t):\n    t = e(t)\n    for k, v in raw.items(): t = t.replace(k, v)\n    return t\n"
                "AT.escape = p; AT.synthesize_to_file(sys.argv[2], sys.argv[3], sys.argv[4], rate=float(sys.argv[6]))")
        run([VPY, "-c", code, str(PROJ), text, spec.voice, str(mp3), json.dumps(raw), str(spec.rate)], cwd=str(PROJ), env=env)
    if not wav.exists():
        run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af",
             "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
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


def cap_img(spec, chunk, age):
    f = F(CAP, 88); s = " ".join(w for w, _ in chunk).upper()
    tmp = Image.new("RGBA", (int(f.getlength(s)) + 60, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp); x = 30
    for w in s.split():
        col = spec.key.get(w.lower().strip(".,?!—:«»"), INK)
        d.text((x, 75), w, font=f, fill=col, anchor="lm", stroke_width=7, stroke_fill=(8, 8, 10)); x += f.getlength(w + " ")
    if tmp.width > W - 80: tmp = tmp.resize((W - 80, int(150 * (W - 80) / tmp.width)), Image.LANCZOS)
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
    """Maps source(cropped) coordinates to the 1080x1360 footage area for one shot."""
    def __init__(self, crop, cx):
        self.cx0, self.cy0, self.cw, self.ch = crop
        self.w = self.ch * W / FH                       # crop width that fills 1080x1360 at full height
        self.x0 = max(0, min(self.cw - self.w, cx - self.w / 2))
        self.s = FH / self.ch

    def pt(self, p): return ((p[0] - self.x0) * self.s, p[1] * self.s)


def shot_frames(path, view, start, speed, n, draft):
    vf = (f"crop={view.w:.0f}:{view.ch}:{view.cx0 + view.x0:.0f}:{view.cy0},scale={W}:{FH}:flags={'bilinear' if draft else 'lanczos'},"
          + ("" if draft else "unsharp=5:5:0.8,") + f"eq=contrast=1.08:saturation=1.08,setpts=PTS/{speed},fps={FPS}")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start}", "-i", str(path), "-frames:v", str(n), "-vf", vf,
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


def draw_anns(im, anns, t, view):
    if not anns: return im.convert("RGBA")
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for a in anns:
        if t < a.get("t0", 0) or t > a.get("t1", 1e9): continue
        k = min(1.0, (t - a.get("t0", 0)) / max(.01, a.get("dur", .35)))
        col = COL[a.get("col", "white")]
        kind = a["kind"]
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
        elif kind == "label":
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


# ---------------- render ----------------
def render(spec, line_range=None, draft=False):
    lines = spec.s["lines"]
    idx = list(range(len(lines)))
    if line_range: a, b = line_range; idx = idx[a - 1:b]
    audio, caps, plan, t = [], [], [], 0.0
    for i in idx:
        ln = lines[i]; say = ln.get("say", ln["text"])
        wav = voice(spec, say); D = dur(wav) + ln.get("pause", 0.25)
        for st, c in chunks(word_times(spec, wav, ln["text"])): caps.append((t + st, c))
        audio.append((wav, t)); ws = sum(s.get("w", 1) for s in ln["shots"]); tt = t
        for s in ln["shots"]:
            L = D * s.get("w", 1) / ws; plan.append(dict(t=tt, L=L, shot=s, board=ln["board"], line_t=t)); tt += L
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
        s = p["shot"]; path, crop = spec.source(s.get("src", "main")); view = View(crop, s.get("cx", crop[2] / 2))
        sp = s.get("speed", 1.0); n = int(round(p["L"] * FPS))
        for k, fr in enumerate(shot_frames(path, view, s["t"], sp, n, draft)):
            fr = fr or last; last = fr; now = gi / FPS
            foot = draw_anns(fr, s.get("anns", []), k / FPS, view)
            if sp < .9:
                d = ImageDraw.Draw(foot); d.rounded_rectangle([W - 210, 24, W - 30, 84], 12, fill=(0, 0, 0, 180))
                d.text((W - 120, 54), f"x{sp:g}".replace(".", ","), font=F(MONO, 36), fill=COL["cyan"], anchor="mm")
            im = Image.new("RGBA", (W, H), (0, 0, 0, 255)); im.alpha_composite(foot, (0, TOP))
            im.alpha_composite(board(spec, p["board"], now - p["line_t"]), (0, 0))
            ImageDraw.Draw(im).rectangle([0, TOP - 4, W, TOP + 4], fill=COL["red"])
            cur = [c for c in caps if c[0] <= now]
            if cur:
                ci = cap_img(spec, cur[-1][1], now - cur[-1][0]); im.alpha_composite(ci, (int(W / 2 - ci.width / 2), int(492 - ci.height / 2)))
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
