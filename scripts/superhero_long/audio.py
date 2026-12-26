"""Audio mix for the superhero long-video engine (run with the project venv: numpy).
  .venv/bin/python audio.py plan.json out.wav
plan: {"sr", "total", "beats": [{"start", "vo"} | {"start", "clip", "t", "d"}], "events": [[t, kind]], "music": [[start, file]]}
Voice +3.5 dB on top; show audio as is; music (YouTube Audio Library tracks) ducked under speech; synthesized sound
effects (whoosh, hit, boom, stamp, tick, roll, pops) on graphic events; loudness normalised to -14 LUFS by ffmpeg."""
import json, subprocess, sys
import numpy as np

P = json.load(open(sys.argv[1])); OUT = sys.argv[2]; SR = P["sr"]
N = int((P["total"] + 1.0) * SR)
rng = np.random.default_rng(3)


def dec(path, t=None, d=None, ch=2):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{t:.3f}"] if t is not None else []) + ["-i", path] + \
          (["-t", f"{d:.3f}"] if d is not None else []) + ["-vn", "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    a = np.frombuffer(raw, np.float32)
    return a.reshape(-1, ch) if ch > 1 else a


def db(x): return 10 ** (x / 20)


def add(buf, sig, t):
    i = int(t * SR)
    if i >= len(buf): return
    j = min(len(buf), i + len(sig)); buf[i:j] += sig[:j - i]


voice = np.zeros((N, 2), np.float32); show = np.zeros((N, 2), np.float32); sfx = np.zeros((N, 2), np.float32)
speech = np.zeros(N, np.float32)
for b in P["beats"]:
    if "vo" in b:
        a = dec(b["vo"], ch=1) * db(3.5); add(voice, np.stack([a, a], 1), b["start"])
        add(speech, np.ones(len(a), np.float32), b["start"])
    else:
        a = dec(b["clip"], b["t"], b["d"])
        fade = min(len(a), int(0.06 * SR)); env = np.ones(len(a), np.float32); env[:fade] = np.linspace(0, 1, fade); env[-fade:] = np.linspace(1, 0, fade)
        add(show, a * env[:, None] * db(2.0), b["start"]); add(speech, 1.6 * np.ones(len(a), np.float32), b["start"])

# ---- sound effects (synthesized)
def tt(d): return np.arange(int(d * SR)) / SR
def noise(d): return rng.standard_normal(int(d * SR)).astype(np.float32)
def lp(x, a):  # one-pole low-pass
    y = np.empty_like(x); acc = 0.0
    for i in range(0, len(x), 1):
        acc += a * (x[i] - acc); y[i] = acc
    return y
def lpf(x, cut):  # FFT low-pass
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (f / cut) ** 4); return np.fft.irfft(X, len(x)).astype(np.float32)
def hpf(x, cut):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (cut / np.maximum(f, 1)) ** 4); return np.fft.irfft(X, len(x)).astype(np.float32)


def s_whoosh():
    d = 0.45; t = tt(d); n = noise(d); env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return hpf(lpf(n, 3500), 400) * env * 0.35
def s_hit():
    d = 0.5; t = tt(d); body = np.sin(2 * np.pi * (90 * t - 40 * t * t)) * np.exp(-t * 9)
    return (body * 0.8 + lpf(noise(d), 2500) * np.exp(-t * 30) * 0.5).astype(np.float32) * 0.7
def s_boom():
    d = 1.4; t = tt(d); body = np.sin(2 * np.pi * (55 * t - 12 * t * t)) * np.exp(-t * 3.2)
    return (body * 0.9 + lpf(noise(d), 900) * np.exp(-t * 5) * 0.6 + s_whoosh_pad(d) * 0.4).astype(np.float32) * 0.8
def s_whoosh_pad(d):
    w = s_whoosh(); out = np.zeros(int(d * SR), np.float32); out[:len(w)] = w; return out
def s_stamp():
    d = 0.4; t = tt(d); thud = np.sin(2 * np.pi * 70 * t) * np.exp(-t * 14)
    crack = hpf(noise(d), 1500) * np.exp(-t * 45)
    return (thud * 0.9 + crack * 0.6).astype(np.float32) * 0.8
def s_tick():
    d = 0.05; t = tt(d); return (np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 120)).astype(np.float32) * 0.25
def s_roll():
    d = 1.05; out = np.zeros(int(d * SR), np.float32); k = s_tick()
    for i, tm in enumerate(np.linspace(0, 0.95, 16) ** 1.3):
        j = int(tm * SR); out[j:j + len(k)] += k * (0.6 + 0.4 * i / 16)
    h = s_hit(); j = int(0.98 * SR); m = min(len(out) - j, len(h)); out[j:j + m] += h[:m] * 0.6
    return out
def s_pops():
    d = 1.3; out = np.zeros(int(d * SR), np.float32)
    for i in range(6):
        t = tt(0.08); p = (np.sin(2 * np.pi * (600 + 90 * i) * t) * np.exp(-t * 60)).astype(np.float32) * 0.3
        j = int(i * 0.2 * SR); out[j:j + len(p)] += p
    return out


SFX = {"whoosh": s_whoosh(), "hit": s_hit(), "boom": s_boom(), "stamp": s_stamp(), "tick": s_tick(), "roll": s_roll(), "pops": s_pops()}
last = {}
for t, k in P["events"]:
    if t - last.get(k, -9) < 0.25: continue
    last[k] = t; s = SFX[k]; add(sfx, np.stack([s, s], 1) * db(-6), t)

# ---- music: tracks placed at their start times, crossfaded, ducked under speech
music = np.zeros((N, 2), np.float32); tracks = P["music"]
for i, (st, f) in enumerate(tracks):
    end = tracks[i + 1][0] if i + 1 < len(tracks) else P["total"] + 1.0
    d = end - st + 1.5; a = dec(f, 0, d)
    if len(a) == 0: continue
    if len(a) < int(d * SR): a = np.tile(a, (int(d * SR) // len(a) + 1, 1))[:int(d * SR)]
    fi, fo = int(1.0 * SR), int(1.5 * SR); env = np.ones(len(a), np.float32)
    if i: env[:fi] = np.linspace(0, 1, fi)
    env[-fo:] = np.linspace(1, 0, fo); add(music, a * env[:, None], st)
# ducking: speech envelope smoothed (attack 60 ms, release 400 ms)
sp = np.minimum(speech, 1.0); k = int(0.02 * SR); sm = np.convolve(sp, np.ones(k) / k, mode="same")
g = np.empty_like(sm); acc = 0.0
for i in range(0, len(sm), 480):  # 10 ms steps
    target = sm[i]; a = 0.3 if target > acc else 0.025; acc += a * (target - acc); g[i:i + 480] = acc
music_gain = db(-15) * (1 - g) + db(-23) * g
clip_zone = np.minimum(np.maximum(speech - 1.0, 0) / 0.6, 1)  # show audio: duck a bit more
music_gain = music_gain * (1 - 0.5 * clip_zone)
mix = voice + show + sfx + music * music_gain[:, None]
mix = np.tanh(mix * 0.9) / 0.9
tmp = OUT + ".raw.wav"
import wave
with wave.open(tmp, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), OUT], check=True)
import os; os.remove(tmp)
print("mix", OUT)
