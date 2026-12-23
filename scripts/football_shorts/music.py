"""Original backing track for football Shorts, synthesized from scratch (no samples, no existing melodies).
A-minor, driving: pluck arpeggio + sub bass + four-on-the-floor; a noise riser into every --hits time
and an impact (boom + crash) on it; inside --slow ranges the band is low-passed and the drums drop out.
Run with the project venv (needs numpy):
  .venv/bin/python music.py out.wav 27.5 --bpm 124 --seed 7 --hits 15.2 --slow 3-14
"""
import argparse, wave
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("dur", type=float)
ap.add_argument("--bpm", type=float, default=124); ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--hits", default=""); ap.add_argument("--slow", default="")
A = ap.parse_args()
SR = 44100; BEAT = 60 / A.bpm; BAR = 4 * BEAT
N = int((A.dur + 2) * SR); L = np.zeros(N, np.float32); R = np.zeros(N, np.float32)
D = np.zeros(N, np.float32)  # drums bus (separate so slow sections can mute it)
rng = np.random.default_rng(A.seed)
hits = [float(x) for x in A.hits.split(",") if x]
slow = [tuple(map(float, s.split("-"))) for s in A.slow.split(";") if s]


def hz(m): return 440 * 2 ** ((m - 69) / 12)
def tt(d): return np.arange(int(d * SR)) / SR
def lp(x, cut):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (f / cut) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)
def hp(x, cut):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (cut / np.maximum(f, 1)) ** 4)
    return np.fft.irfft(X, len(x)).astype(np.float32)
def add(buf, t0, s, pan=0.0, buf2=None):
    i = int(t0 * SR); j = min(N, i + len(s))
    if i < 0 or j <= i: return
    if buf2 is None:
        L[i:j] += s[:j - i] * np.sqrt((1 - pan) / 2); R[i:j] += s[:j - i] * np.sqrt((1 + pan) / 2)
    else: buf[i:j] += s[:j - i]


def pluck(n, d=0.35, amp=0.05):
    t = tt(d); f = hz(n); s = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.2 for k in range(1, 7))
    return lp((s * np.exp(-t * 9) * np.minimum(1, t / 0.003)).astype(np.float32), 3500) * amp
def pad(notes, d, amp=0.02):
    t = tt(d); s = np.zeros_like(t)
    for n in notes:
        for dt in (-0.08, 0, 0.08): ph = 2 * np.pi * hz(n + dt) * t; s += np.sin(ph) + 0.4 * np.sin(2 * ph) + 0.2 * np.sin(3 * ph)
    return lp((s * np.minimum(1, t / 0.6) * np.minimum(1, (d - t) / 0.5)).astype(np.float32), 1800) * amp
def sub(n, d, amp=0.2):
    t = tt(d); ph = 2 * np.pi * hz(n) * t; s = np.sin(ph) + 0.3 * np.sin(2 * ph)
    return (s * np.minimum(1, t / 0.01) * np.minimum(1, (d - t) / 0.04) * amp).astype(np.float32)
def kick(amp=0.5):
    t = tt(0.4); f = 46 + 130 * np.exp(-t * 35)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * amp).astype(np.float32)
def clap(amp=0.14):
    t = tt(0.3); e = np.exp(-t * 25) + 0.6 * np.exp(-np.maximum(0, t - 0.012) * 30) * (t > 0.012)
    return lp(hp(rng.standard_normal(len(t)).astype(np.float32), 900), 6000) * e * amp
def hat(amp=0.04, d=0.05):
    t = tt(d); return hp(rng.standard_normal(len(t)).astype(np.float32), 8000) * np.exp(-t * 80) * amp
def riser(d=2.0, amp=0.12):
    t = tt(d); s = hp(rng.standard_normal(len(t)).astype(np.float32), 1500) * (t / d) ** 2.5
    tone = np.sin(2 * np.pi * np.cumsum(200 + 900 * (t / d) ** 2) / SR) * (t / d) ** 2 * 0.3
    return ((s + tone) * amp).astype(np.float32)
def impact(amp=0.6):
    t = tt(2.5); f = 35 + 90 * np.exp(-t * 12)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    crash = hp(rng.standard_normal(len(t)).astype(np.float32), 4000) * np.exp(-t * 2.5) * 0.35
    return ((boom + crash) * amp).astype(np.float32)


# Am F C G  (midi roots)
prog = [(57, [0, 3, 7]), (53, [0, 4, 7]), (48, [0, 4, 7]), (55, [0, 4, 7])]
arp_shape = [0, 2, 1, 2, 0, 2, 1, 3]
nbars = int(A.dur / BAR) + 2
for b in range(nbars):
    r, iv = prog[b % 4]; t0 = b * BAR
    add(L, t0, pad([r + x for x in iv] + [r + 12], BAR + 0.6), pan=0.15 * (-1) ** b)
    for k in range(16):
        n = r + 12 + ([*iv, 12][arp_shape[k % 8]]) + (12 if k in (6, 14) else 0)
        add(L, t0 + k * BEAT / 4, pluck(n, 0.3, 0.045 if k % 4 else 0.06), pan=0.4 * np.sin(k * 1.3))
    for k in range(8):
        add(L, t0 + k * BEAT / 2, sub(r - 24 + (12 if k % 4 == 3 else 0), BEAT / 2 * 0.85))
    intro = t0 < 2 * BAR * 0.5
    for k in range(4):
        if not intro or k % 2 == 0: add(D, t0 + k * BEAT, kick(), buf2=True)
        if k in (1, 3) and not intro: add(D, t0 + k * BEAT, clap(), buf2=True)
    for k in range(8): add(D, t0 + k * BEAT / 2 + BEAT / 4, hat(0.05 if k % 2 else 0.035), buf2=True)

# slow sections: low-pass the band, duck the drums to a heartbeat
mask = np.zeros(N, np.float32)
for a, b in slow:
    i, j = int(a * SR), int(b * SR); mask[i:j] = 1
ramp = int(0.25 * SR); k = np.ones(ramp, np.float32) / ramp
mask = np.convolve(mask, k, "same")[:N]
Ls, Rs = lp(L, 700), lp(R, 700)
L = L * (1 - mask) + Ls * mask * 1.3; R = R * (1 - mask) + Rs * mask * 1.3
D = D * (1 - 0.85 * mask)
for a, b in slow:  # heartbeat kick in slow-mo
    t = a
    while t < b: add(L, t, kick(0.35) * 0.7); add(L, t + 0.22, kick(0.2) * 0.7); t += 2 * BEAT
for h in hits:
    add(L, h - 2.0, riser(2.0)); add(L, h, impact(), pan=0.0)
L += D; R += D
m = max(np.abs(L).max(), np.abs(R).max()); L /= m * 1.1; R /= m * 1.1
fade = np.minimum(1, np.arange(N) / (0.05 * SR))
st = (np.stack([L * fade, R * fade], 1) * 32767).astype(np.int16)
with wave.open(A.out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
print("music", A.out, round(N / SR, 2))
