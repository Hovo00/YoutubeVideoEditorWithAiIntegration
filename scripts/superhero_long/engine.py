"""Superhero long-video engine (Comic Capes, 16:9): show footage + comic panels + code-drawn motion graphics, driven by a
beats.py plan (see /home/hovo/Downloads/Invincible_long/power_problem/beats.py for the format).

Commands (system python3; Azure TTS, Whisper and the audio mix run in the project venv):
  python3 engine.py voice   BEATS.py              voice every narration beat + Whisper word times
  python3 engine.py preview BEATS.py [--beats a-b] 960x540 draft (fast)  -> <dir>/<name>_preview.mp4
  python3 engine.py render  BEATS.py              1920x1080 final        -> <dir>/<name>.mp4
  python3 engine.py frames  BEATS.py t1 t2 ...    single frames of the timeline (jpg) for checking
  python3 engine.py sheet   BEATS.py [step]       contact sheet of the whole timeline (one frame every `step` s)
"""
import hashlib, importlib.util, json, math, os, random, subprocess, sys, wave
from multiprocessing import Pool
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import gfx

PROJ = Path(__file__).resolve().parents[2]
VPY = str(PROJ / ".venv/bin/python")
KEYS = Path("/home/hovo/Downloads/keys.txt")
FPS = 30
LEAD, TAIL, CLIP_TAIL = 0.12, 0.32, 0.18


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode: print(" ".join(map(str, cmd))[:400]); print(r.stderr[-2500:]); raise SystemExit(1)
    return r.stdout


def dur(p): return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))


def load(path):
    spec = importlib.util.spec_from_file_location("beats", path); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); m.DIR = Path(path).resolve().parent; m.WORK = m.DIR / "work"; m.WORK.mkdir(exist_ok=True)
    return m


# ------------------------------------------------------------------ voice
def env_with_keys():
    env = dict(os.environ)
    for line in KEYS.read_text().splitlines():
        if line.startswith("export ") and "=" in line:
            k, v = line[7:].split("=", 1); env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def vo_wav(B, text):
    h = hashlib.md5((text + B.VOICE["name"] + str(B.VOICE["rate"])).encode()).hexdigest()[:10]
    return B.WORK / f"vo_{h}.mp3", B.WORK / f"vo_{h}.wav"


def cmd_voice(B):
    env = None; todo = []
    for b in B.BEATS:
        if "vo" not in b: continue
        mp3, wav = vo_wav(B, b["vo"])
        if not mp3.exists():
            env = env or env_with_keys()
            code = ("import sys; sys.path.insert(0, sys.argv[1]); import backend.azure_tts as AT\n"
                    "AT.synthesize_to_file(sys.argv[2], sys.argv[3], sys.argv[4], rate=float(sys.argv[5]))")
            run([VPY, "-c", code, str(PROJ), b["vo"], B.VOICE["name"], str(mp3), str(B.VOICE["rate"])], cwd=str(PROJ), env=env)
            print("voiced", b["id"])
        if not wav.exists():
            run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af",
                 "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,"
                 "areverse,aresample=48000", "-ac", "1", str(wav)])
        if not wav.with_suffix(".words.json").exists(): todo.append(str(wav))
    if todo:
        code = ("import whisper, json, sys; m = whisper.load_model('small', device='cpu')\n"
                "for p in sys.argv[1:]:\n"
                "    r = m.transcribe(p, language='en', word_timestamps=True, fp16=False)\n"
                "    json.dump([[w['word'].strip(), w['start'], w['end']] for s in r['segments'] for w in s['words']], open(p[:-4] + '.words.json', 'w'))")
        print("whisper", len(todo)); run([VPY, "-c", code, *todo])
    tot = sum(dur(vo_wav(B, b["vo"])[1]) for b in B.BEATS if "vo" in b)
    print(f"narration {tot:.1f} s")


# ------------------------------------------------------------------ timeline
def norm(w): return "".join(ch for ch in w.lower() if ch.isalnum())


def align(text, ww, D):
    """Start time of every SCRIPT word: matched to Whisper words where the tokens agree (difflib), interpolated by
    character position elsewhere (Whisper writes numbers as digits, the script as words)."""
    import difflib
    sw = text.split(); sn = [norm(w) for w in sw]; wn = [norm(w[0]) for w in ww]
    pos, acc = [], 0
    for w in sw: pos.append(acc); acc += len(w) + 1
    known = {}
    for blk in difflib.SequenceMatcher(None, sn, wn, autojunk=False).get_matching_blocks():
        for k in range(blk.size): known[blk.a + k] = ww[blk.b + k][1]
    known.setdefault(0, ww[0][1] if ww else 0.0); known.setdefault(len(sw), D)
    pos.append(acc); ks = sorted(known)
    out = []
    for i, w in enumerate(sw):
        if i in known: out.append([w, known[i], 0]); continue
        a = max(k for k in ks if k < i); b = min(k for k in ks if k > i)
        f = (pos[i] - pos[a]) / max(1, pos[b] - pos[a]); out.append([w, known[a] + f * (known[b] - known[a]), 0])
    return out


def timeline(B):
    t = 0.0; out = []
    for b in B.BEATS:
        lead = b.get("lead", 0.55 if any(g["k"] == "chapter" for g in b.get("gfx", [])) else LEAD)
        if "vo" in b:
            wav = vo_wav(B, b["vo"])[1]; d = dur(wav)
            words = align(b["vo"], json.load(open(wav.with_suffix(".words.json"))), d)
            out.append(dict(b=b, start=t, dur=lead + d + TAIL + b.get("hold", 0.0), vo=str(wav), lead=lead, words=words))
        else:
            c = b["clip"]
            out.append(dict(b=b, start=t, dur=c["d"] + CLIP_TAIL + 0.1, vo=None, lead=0.1, words=[]))
        t += out[-1]["dur"]
    return out


def resolve(at, beat, default=0.0):
    if at is None: return default
    if isinstance(at, (int, float)): return float(at)
    if at == "end": return max(0.0, beat["dur"] - 0.9)
    if at.startswith("w:"):
        key = norm(at[2:])
        for w, s, e in beat["words"]:
            if norm(w).startswith(key): return beat["lead"] + s
        print(f"  ! word '{at}' not found in beat {beat['b']['id']}"); return beat["lead"]
    raise ValueError(at)


SFX_OF = {"chapter": "boom", "stamp": "stamp", "verdict": "stamp", "counter": "roll", "flash": "whoosh", "testcard": "hit",
          "problem": "hit", "exhibit": "hit", "logo": "boom", "icons": "pops", "crowd": "roll", "tag": "tick", "recap": "pops",
          "question": "hit", "rule": "whoosh", "rules": "pops", "stats": "roll", "ring": "tick", "shake": "hit", "subscribe": "tick"}


def prepare(B, tl):
    """Resolve every 'at' to seconds (relative to the beat or to the element) and collect sound-effect events."""
    events = []
    for bt in tl:
        b = bt["b"]; gl = []
        for g0 in b.get("gfx", []):
            g = dict(g0); s = resolve(g.get("at"), bt); g["_s"] = s
            rel = lambda a, d=0.0: max(0.0, resolve(a, bt, s + d) - s)
            if g["k"] == "stats": g["_at"] = [rel(a) if a != "end" else max(0, bt["dur"] - 1.2 - s) for _, _, a in g["items"]]
            if g["k"] == "eq": g["_at"] = [rel(a) for _, a in g["lines"]]
            if g["k"] in ("recap", "rules"): g["_at"] = [rel(a) for _, a in g["items"]]
            if g["k"] == "score": g["_at"] = [[rel(a) for _, a in items] for _, _, items in g["cols"]]
            if g["k"] == "scale":
                g["_lat"] = [rel(a) for _, a in g.get("left", [])]; g["_rat"] = [rel(a) for _, a in g.get("right", [])]
                g["_tilt"] = [[rel(a), v] for a, v in g.get("tilt", [[0, 0]])]
            if g["k"] == "bars2": g["_bat"] = rel(g["b"][3]) if len(g["b"]) > 3 else 0.0
            if g["k"] == "rule": g["_bat"] = rel(g.get("bat"))
            gl.append(g)
            snd = SFX_OF.get(g["k"])
            if snd: events.append((bt["start"] + s, snd))
            if g["k"] == "stamp" or g["k"] == "verdict": gl.append({"k": "shake", "_s": s, "a": 14})
        if "clip" in b:
            gl.append({"k": "quote", "_s": 0.1, "text": b["caption"], "who": b["who"], "dur": b["clip"]["d"]})
        bt["g"] = gl
    return events


# ------------------------------------------------------------------ backgrounds
def shot_list(bt):
    shots = bt["b"]["bg"]; ws = sum(s.get("w", 1) for s in shots); t = 0.0; out = []
    for s in shots:
        d = bt["dur"] * s.get("w", 1) / ws; out.append((t, d, s)); t += d
    return out


class Reader:
    """Frames of one video shot at the output size (cover-fit), read through an ffmpeg pipe."""
    def __init__(self, src, t, n, W, H, speed=1.0, freeze=False):
        self.W, self.H = W, H; self.freeze = freeze; self.last = None
        n_src = 1 if freeze else n
        vf = f"setpts=PTS/{speed},fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-an", "-vf", vf, "-frames:v", str(n_src),
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)

    def next(self):
        if self.freeze and self.last is not None: return self.last
        buf = self.p.stdout.read(self.W * self.H * 3)
        if len(buf) == self.W * self.H * 3: self.last = Image.frombytes("RGB", (self.W, self.H), buf)
        return self.last if self.last is not None else Image.new("RGB", (self.W, self.H))

    def close(self):
        try: self.p.stdout.close(); self.p.kill()
        except Exception: pass


def zoomed(im, z, c, S, W, H):
    if z <= 1.001 and c is None: return im
    cx, cy = (c if c else (960, 540)); cx, cy = cx * S, cy * S
    w, h = W / z, H / z
    x0 = min(max(0, cx - w / 2), W - w); y0 = min(max(0, cy - h / 2), H - h)
    return im.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + w, y0 + h))


class BG:
    def __init__(self, B, bt, S):
        self.B, self.bt, self.S = B, bt, S; self.W, self.H = int(1920 * S), int(1080 * S)
        self.shots = shot_list(bt); self.cur = None; self.readers = []

    def _open(self, i):
        for r in self.readers:
            if r: r.close()
        self.readers = []; t0, d, s = self.shots[i]; n = int(math.ceil(d * FPS)) + 2
        def mk(sh, W):
            if "v" in sh:
                z = sh.get("z", (1.2, 1.26)); z = (max(1.2, z[0]), max(1.2, z[1]))
                if sh.get("c") is None: sh["c"] = (1040, 480)  # keeps the bottom-left channel logo out of frame
                sh["_z"] = z
                return Reader(self.B.SOURCES[sh["v"]], sh["t"], n, W, self.H, sh.get("speed", 1.0), sh.get("freeze", False))
            return None
        if "split" in s:
            self.readers = [mk(s["split"][0], self.W // 2), mk(s["split"][1], self.W // 2)]
        else:
            self.readers = [mk(s, self.W)]
        self.cur = i

    def frame(self, t):
        i = max(j for j, (t0, d, s) in enumerate(self.shots) if t0 <= t + 1e-6)
        if i != self.cur: self._open(i)
        t0, d, s = self.shots[i]; u = (t - t0) / max(d, 1e-3)
        W, H, S = self.W, self.H, self.S
        if s.get("dark"): return gfx.dark_bg(S).copy()
        if "img" in s:
            im = Image.open(self.B.IMAGES[s["img"]]).convert("RGB")
            base = gfx.dark_bg(S).copy(); z = gfx.lerp(*s.get("z", (1.0, 1.1)), gfx.ease_io(u))
            k = H / im.height * 0.94 * z; im = im.resize((int(im.width * k), int(im.height * k)), Image.BILINEAR)
            base.paste(im, ((W - im.width) // 2, (H - im.height) // 2)); return base
        if "split" in s:
            out = Image.new("RGB", (W, H))
            for j, (sh, r) in enumerate(zip(s["split"], self.readers)):
                z = gfx.lerp(*sh["_z"], gfx.ease_io(u)); f = r.next()
                out.paste(zoomed(f, z, (1040, 480), S, W // 2, H), (j * (W // 2), 0))
            d = ImageDraw.Draw(out); d.rectangle([W // 2 - int(6 * S), 0, W // 2 + int(6 * S), H], fill=gfx.COL["Y"])
            return out
        f = self.readers[0].next(); z = gfx.lerp(*s["_z"], gfx.ease_io(u))
        return zoomed(f, z, s.get("c"), S, W, H)

    def close(self):
        for r in self.readers:
            if r: r.close()


# ------------------------------------------------------------------ beat rendering
def compose(bg, bt, t, S):
    fr = bg.frame(t)
    b = bt["b"]; dim = b.get("dim", 0)
    gl = bt["g"]
    heavy = any(g["k"] in ("eq", "counter", "stats", "icons", "crowd", "scale", "score", "shrink", "bars2", "earth", "rule",
                           "chapter", "versus", "distance") and t >= g["_s"] for g in gl)
    if dim or heavy:
        a = max(dim, 0.0)
        if a: ImageDraw.Draw(fr, "RGBA").rectangle([0, 0, fr.width, fr.height], fill=(0, 0, 0, int(255 * a)))
    ctx = gfx.Ctx(S, bt["dur"])
    for g in gl:
        if g["k"] == "shake" or t < g["_s"]: continue
        gfx.DRAW[g["k"]](fr, g, t - g["_s"], ctx)
    # shake: offset the whole frame
    off = 0
    for g in gl:
        if g["k"] == "shake" and 0 <= t - g["_s"] < 0.35:
            off = max(off, g.get("a", 16) * (1 - (t - g["_s"]) / 0.35))
    if off:
        rnd = random.Random(int(t * 1000)); dx, dy = int(rnd.uniform(-off, off) * S), int(rnd.uniform(-off, off) * S)
        sh = Image.new("RGB", fr.size); sh.paste(fr, (dx, dy)); fr = sh
    # series watermark
    return fr


def render_beat(args):
    B_path, i, S, out, crf, preset = args
    B = load(B_path); tl = timeline(B); prepare(B, tl); bt = tl[i]
    W, H = int(1920 * S), int(1080 * S); n = int(round(bt["dur"] * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p", str(out)],
                           stdin=subprocess.PIPE)
    bg = BG(B, bt, S)
    for k in range(n):
        enc.stdin.write(compose(bg, bt, k / FPS, S).tobytes())
    bg.close(); enc.stdin.close(); enc.wait()
    return i, n


def beat_range(arg, n):
    if not arg: return list(range(n))
    a, b = arg.split("-"); return list(range(int(a), int(b) + 1))


def cmd_render(B, B_path, preview, only=None):
    tl = timeline(B); events = prepare(B, tl)
    S, crf, preset, tag = (0.5, 30, "ultrafast", "_preview") if preview else (1.0, 18, "medium", "")
    seg = B.WORK / ("seg_prev" if preview else "seg_full"); seg.mkdir(exist_ok=True)
    idx = beat_range(only, len(tl))
    jobs = [(B_path, i, S, seg / f"b{i:03d}.mp4", crf, preset) for i in idx]
    with Pool(min(10, len(jobs))) as p:
        for i, n in p.imap_unordered(render_beat, jobs): print(f"  beat {i:02d} {tl[i]['b']['id']}: {n} frames", flush=True)
    # audio
    sub = [tl[i] for i in idx]; t0 = sub[0]["start"]
    plan = {"sr": 48000, "beats": [], "events": [(t - t0, k) for t, k in events if sub[0]["start"] <= t < sub[-1]["start"] + sub[-1]["dur"]],
            "music": [], "total": sum(b["dur"] for b in sub)}
    ids = {bt["b"]["id"]: bt["start"] - t0 for bt in sub}
    for bt in sub:
        b = bt["b"]
        if bt["vo"]: plan["beats"].append({"start": bt["start"] - t0 + bt["lead"], "vo": bt["vo"]})
        else: plan["beats"].append({"start": bt["start"] - t0 + 0.1, "clip": B.SOURCES[b["clip"]["src"]], "t": b["clip"]["t"], "d": b["clip"]["d"]})
    starts = [(ids.get(bid), f) for bid, f in B.MUSIC]
    known = [(s, f) for s, f in starts if s is not None]
    if not known:  # rendering a range: take the track that covers its start
        prev = [(bt["start"], f) for bid, f in B.MUSIC for bt in tl if bt["b"]["id"] == bid and bt["start"] <= t0]
        known = [(0.0, prev[-1][1])] if prev else []
    elif known[0][0] > 0:
        prev = [(bt["start"], f) for bid, f in B.MUSIC for bt in tl if bt["b"]["id"] == bid and bt["start"] <= t0]
        if prev: known = [(0.0, prev[-1][1])] + known
    plan["music"] = known
    pj = B.WORK / "audio_plan.json"; json.dump(plan, open(pj, "w"))
    wav = B.WORK / f"mix{tag}.wav"
    run([VPY, str(Path(__file__).parent / "audio.py"), str(pj), str(wav)])
    lst = B.WORK / "concat.txt"; lst.write_text("".join(f"file '{seg / f'b{i:03d}.mp4'}'\n" for i in idx))
    out = B.DIR / f"{B.NAME}{tag}{'' if not only else '_' + only}.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav), "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", str(out)])
    print(out, f"{dur(out):.1f} s")


def frame_at(B, tl, T, S):
    bt = next(b for b in tl if b["start"] <= T < b["start"] + b["dur"]) if T < tl[-1]["start"] + tl[-1]["dur"] else tl[-1]
    bg = BG(B, bt, S); im = compose(bg, bt, T - bt["start"], S); bg.close(); return im, bt


def cmd_frames(B, times):
    tl = timeline(B); prepare(B, tl)
    for T in times:
        im, bt = frame_at(B, tl, float(T), 1.0); p = B.WORK / f"frame_{float(T):.1f}.jpg"; im.save(p, quality=90); print(p, bt["b"]["id"])


def cmd_sheet(B, step=4.0):
    tl = timeline(B); prepare(B, tl); total = tl[-1]["start"] + tl[-1]["dur"]
    times = [i * step + 1.0 for i in range(int(total / step))]
    ims = []
    for T in times:
        im, bt = frame_at(B, tl, T, 0.25); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 150, 22], fill=(0, 0, 0)); d.text((4, 4), f"{int(T // 60)}:{T % 60:04.1f} {bt['b']['id']}", fill=(255, 255, 0))
        ims.append(im)
    cols = 6; w, h = ims[0].size
    for p0 in range(0, len(ims), cols * 8):
        part = ims[p0:p0 + cols * 8]; rows = math.ceil(len(part) / cols)
        sheet = Image.new("RGB", (cols * w, rows * h))
        for k, im in enumerate(part): sheet.paste(im, ((k % cols) * w, (k // cols) * h))
        p = B.WORK / f"sheet_{p0 // (cols * 8):02d}.jpg"; sheet.save(p, quality=85); print(p)
    print(f"total {total:.1f} s")


if __name__ == "__main__":
    cmd, path = sys.argv[1], sys.argv[2]; B = load(path)
    opt = sys.argv[sys.argv.index("--beats") + 1] if "--beats" in sys.argv else None
    if cmd == "voice": cmd_voice(B)
    elif cmd == "preview": cmd_render(B, path, True, opt)
    elif cmd == "render": cmd_render(B, path, False, opt)
    elif cmd == "frames": cmd_frames(B, sys.argv[3:])
    elif cmd == "sheet": cmd_sheet(B, float(sys.argv[3]) if len(sys.argv) > 3 else 4.0)
    elif cmd == "timeline":
        tl = timeline(B)
        for i, bt in enumerate(tl): print(f"{i:02d} {bt['start']:7.2f} {bt['dur']:5.2f} {bt['b']['id']}")
        print(f"total {tl[-1]['start'] + tl[-1]['dur']:.1f} s")
