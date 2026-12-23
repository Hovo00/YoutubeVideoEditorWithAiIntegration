"""Original cinematic underscore for long football documentaries (numpy synthesis, no samples, no existing melodies).
Cue-driven: a JSON file lists sections (start time + mood) and hit/riser times, so the music follows the edit.
SFX lists: hits, booms, risers, shimmers, whooshes, ticks (use sections [[0, "silence"]] for SFX only).
Moods: "drone" (low sub + dark pad), "tension" (8th-note string ostinato + heartbeat), "epic" (big chord, low
brass-like swell, toms), "investigate" (piano motif + soft pulse + pad), "warm" (piano arps, strings), "silence".
D minor world, 92 BPM. Run with the project venv:
  .venv/bin/python score_long.py cues.json out.wav
cues.json: {"dur": 65.3, "sections": [[0, "drone"], [2.5, "tension"], ...], "hits": [1.3, 26.4], "risers": [26.4], "booms": [1.3]}
"""
import json, sys, wave
import numpy as np

cues = json.load(open(sys.argv[1])); OUT = sys.argv[2]
SR = 44100; BPM = cues.get("bpm", 92); BEAT = 60 / BPM; BAR = 4 * BEAT
T = cues["dur"]; N = int((T + 3) * SR); L = np.zeros(N, np.float32); R = np.zeros(N, np.float32)
rng = np.random.default_rng(cues.get("seed", 3))


def hz(m): return 440 * 2 ** ((m - 69) / 12)
def tt(d): return np.arange(int(d * SR)) / SR
def lp(x, cut):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (f / cut) ** 4); return np.fft.irfft(X, len(x)).astype(np.float32)
def hp(x, cut):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (cut / np.maximum(f, 1)) ** 4); return np.fft.irfft(X, len(x)).astype(np.float32)


class Sec:
    FADE = 1.2
    def __init__(s, a, b): s.a, s.b = a, b
    def add(s, t0, sig, pan=0.0, gain=1.0):
        if t0 > s.b + s.FADE or t0 + len(sig) / SR < s.a - s.FADE: return
        i = int(t0 * SR); j = min(N, i + len(sig))
        if i < 0 or j <= i: return
        tabs = t0 + np.arange(j - i) / SR
        env = np.clip((tabs - s.a + s.FADE) / s.FADE, 0, 1) * np.clip((s.b + s.FADE - tabs) / s.FADE, 0, 1)
        x = sig[:j - i] * env * gain; L[i:j] += x * np.sqrt((1 - pan) / 2); R[i:j] += x * np.sqrt((1 + pan) / 2)
    def bars(s):
        return range(int(max(0, s.a - s.FADE) // BAR), int((s.b + s.FADE) // BAR) + 1)


def add_abs(t0, sig, pan=0.0):
    i = int(t0 * SR); j = min(N, i + len(sig))
    if i < 0 or j <= i: return
    L[i:j] += sig[:j - i] * np.sqrt((1 - pan) / 2); R[i:j] += sig[:j - i] * np.sqrt((1 + pan) / 2)


# ---------------- instruments ----------------
def strings(notes, d, amp=.03, cut=1800, att=.6):
    t = tt(d); s = np.zeros_like(t)
    for n in notes:
        for dt in (-.06, 0, .06):
            vib = 1 + .003 * np.sin(2 * np.pi * 5.2 * t + dt * 30)
            ph = 2 * np.pi * np.cumsum(hz(n + dt) * vib) / SR
            s += sum(np.sin(k * ph) / k ** 1.25 for k in range(1, 9))
    e = np.minimum(1, t / att) * np.minimum(1, (d - t) / .8)
    return lp((s * e).astype(np.float32), cut) * amp / len(notes)
def piano(n, d=2.4, amp=.07, bright=1.0):
    t = tt(d); f = hz(n); s = np.zeros_like(t)
    for k, a in ((1, 1), (2, .45 * bright), (3, .2 * bright), (4, .1 * bright), (6, .04 * bright)):
        s += a * np.sin(2 * np.pi * f * k * 1.0008 ** (k - 1) * t) * np.exp(-t * (1.4 + .8 * k))
    return (s * np.minimum(1, t / .004) * amp).astype(np.float32)
def sub(n, d, amp=.22):
    t = tt(d); s = np.sin(2 * np.pi * hz(n) * t) + .25 * np.sin(4 * np.pi * hz(n) * t)
    return (s * np.minimum(1, t / .05) * np.minimum(1, (d - t) / .3) * amp).astype(np.float32)
def pulse(n, d, amp=.09):
    t = tt(d); ph = 2 * np.pi * hz(n) * t; s = np.sin(ph) + .6 * sum(np.sin(k * ph) / k for k in range(2, 6))
    return lp((s * np.exp(-t * 7) * np.minimum(1, t / .004)).astype(np.float32), 1200) * amp
def kick(amp=.38, decay=7):
    t = tt(.5); f = 42 + 110 * np.exp(-t * 30); return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * decay) * amp).astype(np.float32)
def tom(n=45, amp=.25):
    t = tt(.8); f = hz(n) * (1 + .5 * np.exp(-t * 20)); s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5)
    return (s + lp(rng.standard_normal(len(t)).astype(np.float32), 900) * np.exp(-t * 18) * .3).astype(np.float32) * amp
def boom(amp=.7):
    t = tt(4.5); f = 30 + 70 * np.exp(-t * 6); s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.1)
    n = lp(rng.standard_normal(len(t)).astype(np.float32), 400) * np.exp(-t * 2.5) * .5
    return ((s + n) * amp).astype(np.float32)
def hit(amp=.6):
    t = tt(3.5); b = boom(1)[:len(t)] * .8
    crash = hp(rng.standard_normal(len(t)).astype(np.float32), 3500) * np.exp(-t * 1.8) * .25
    brass = strings([38, 45, 50, 57], 3.5, .5, 900, .02)[:len(t)] * np.exp(-t * .6)
    return ((b + crash + brass) * amp).astype(np.float32)
def riser(d=2.5, amp=.16):
    t = tt(d); u = t / d
    s = hp(rng.standard_normal(len(t)).astype(np.float32), 1200) * u ** 3
    tone = np.sin(2 * np.pi * np.cumsum(120 + 700 * u ** 2) / SR) * u ** 2 * .35
    rev = np.zeros_like(t); rev[-int(.12 * SR):] = 0
    return ((s + tone) * amp).astype(np.float32)
def whoosh(d=.6, amp=.22):
    t = tt(d); u = t / d; env = np.sin(np.pi * u) ** 2
    n = rng.standard_normal(len(t)).astype(np.float32)
    lo = lp(n, 600 + 5000 * u.mean()); hi = hp(n, 1500)
    return ((lo * .6 + hi * .4) * env * amp).astype(np.float32)
def shimmer(n, amp=.02):
    t = tt(4); s = sum(np.sin(2 * np.pi * hz(n + o) * t) for o in (0, 12, 19)) * np.exp(-t * .7) * np.minimum(1, t / .5)
    return (s * amp).astype(np.float32)


Dm, Bb, F, C, Gm, A = (50, [0, 3, 7]), (46, [0, 4, 7]), (53, [0, 4, 7]), (48, [0, 4, 7]), (55, [0, 3, 7]), (45, [0, 4, 7])


def m_drone(s):
    for b in s.bars():
        t0 = b * BAR
        if b % 2 == 0: s.add(t0, sub(38, 2 * BAR + .5, .2)); s.add(t0, strings([50, 57, 62], 2 * BAR + 1, .025, 900, 1.5))
def m_tension(s):
    prog = [Dm, Dm, Bb, A]
    for b in s.bars():
        r, iv = prog[b % 4]; t0 = b * BAR
        s.add(t0, strings([r + 12 + x for x in iv], BAR + .6, .028, 1600, .4), pan=.15 * (-1) ** b)
        for k in range(8): s.add(t0 + k * BEAT / 2, pulse(r - 12 + (12 if k in (3, 7) else 0), BEAT / 2, .08), pan=-.2)
        s.add(t0, kick(.3, 8)); s.add(t0 + BEAT * .5, kick(.16, 10)); s.add(t0 + 2 * BEAT, kick(.3, 8))
        s.add(t0, sub(r - 12, BAR * .95, .14))
def m_epic(s):
    prog = [Dm, Bb, F, A]
    for b in s.bars():
        r, iv = prog[b % 4]; t0 = b * BAR
        s.add(t0, strings([r + x for x in iv] + [r + 12 + x for x in iv], BAR + .6, .045, 2400, .2))
        s.add(t0, sub(r - 12, BAR, .2))
        for k in (0, 1.5, 2, 3, 3.5): s.add(t0 + k * BEAT, tom(45 if k < 3 else 40, .22), pan=.1 * k - .2)
def m_investigate(s):
    prog = [Dm, Gm, Bb, A]; motif = [74, 72, 69, 65]
    for b in s.bars():
        r, iv = prog[b % 4]; t0 = b * BAR
        s.add(t0, strings([r + 12 + x for x in iv], BAR + .8, .02, 1300, .8), pan=-.2)
        for k in range(4): s.add(t0 + k * BEAT, pulse(r - 12, BEAT * .9, .06), pan=.2)
        s.add(t0, kick(.22, 10)); s.add(t0 + 2.5 * BEAT, kick(.14, 12))
        if b % 2 == 0:
            for k, n in enumerate(motif): s.add(t0 + k * BEAT, piano(n - (0 if b % 4 == 0 else 2), 2.2, .05), pan=.3)
        s.add(t0, sub(r - 12, BAR * .95, .12))
def m_warm(s):
    prog = [F, C, Dm, Bb]
    for b in s.bars():
        r, iv = prog[b % 4]; t0 = b * BAR
        s.add(t0, strings([r + 12 + x for x in iv], BAR + 1, .024, 2000, .8))
        for k in range(8): s.add(t0 + k * BEAT / 2, piano([r + 24, r + 24 + iv[1], r + 24 + iv[2], r + 36][k % 4], 1.6, .035, 1.1), pan=.3 * np.cos(k))
def m_silence(s): pass


MOODS = {"drone": m_drone, "tension": m_tension, "epic": m_epic, "investigate": m_investigate, "warm": m_warm, "silence": m_silence}
secs = cues["sections"]
for i, (a, mood) in enumerate(secs):
    b = secs[i + 1][0] if i + 1 < len(secs) else T + 2
    MOODS[mood](Sec(a, b))
for h in cues.get("risers", []): add_abs(h - 2.5, riser(2.5))
for h in cues.get("hits", []): add_abs(h, hit(.55))
for h in cues.get("booms", []): add_abs(h, boom(.75))
for h in cues.get("shimmers", []): add_abs(h, shimmer(74), .2)
for h in cues.get("whooshes", []): add_abs(h - .3, whoosh(.6), 0)
for h in cues.get("ticks", []): add_abs(h, pulse(86, .25, .05), .3)

L = lp(L, 9000); R = lp(R, 9000)
m = max(np.abs(L).max(), np.abs(R).max()); L /= m * 1.12; R /= m * 1.12
fade = np.minimum(1, np.arange(N) / (.8 * SR)) * np.minimum(1, (N - np.arange(N)) / (3 * SR))
st = (np.stack([L * fade, R * fade], 1) * 32767).astype(np.int16)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
print("score", OUT, round(N / SR, 1))
