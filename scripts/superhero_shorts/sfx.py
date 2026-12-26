"""Synthesized sound-effect track for Shorts graphics (project venv: numpy). Same sounds as the long-video mixer.
  .venv/bin/python sfx.py events.json out.wav      events.json: {"total": seconds, "events": [[t, kind], ...]}"""
import json, sys, wave
import numpy as np

SR = 48000
P = json.load(open(sys.argv[1])); N = int((P["total"] + 1.5) * SR)
rng = np.random.default_rng(3)


def tt(d): return np.arange(int(d * SR)) / SR
def noise(d): return rng.standard_normal(int(d * SR)).astype(np.float32)
def lpf(x, cut):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (f / cut) ** 4); return np.fft.irfft(X, len(x)).astype(np.float32)
def hpf(x, cut):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / np.sqrt(1 + (cut / np.maximum(f, 1)) ** 4); return np.fft.irfft(X, len(x)).astype(np.float32)


def s_whoosh():
    d = 0.45; t = tt(d); env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return hpf(lpf(noise(d), 3500), 400) * env * 0.35
def s_hit():
    d = 0.5; t = tt(d); body = np.sin(2 * np.pi * (90 * t - 40 * t * t)) * np.exp(-t * 9)
    return (body * 0.8 + lpf(noise(d), 2500) * np.exp(-t * 30) * 0.5).astype(np.float32) * 0.7
def s_stamp():
    d = 0.4; t = tt(d)
    return (np.sin(2 * np.pi * 70 * t) * np.exp(-t * 14) * 0.9 + hpf(noise(d), 1500) * np.exp(-t * 45) * 0.6).astype(np.float32) * 0.8
def s_tick():
    d = 0.05; t = tt(d); return (np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 120)).astype(np.float32) * 0.25
def s_roll():
    d = 1.05; out = np.zeros(int(d * SR), np.float32); k = s_tick()
    for i, tm in enumerate(np.linspace(0, 0.95, 16) ** 1.3):
        j = int(tm * SR); out[j:j + len(k)] += k * (0.6 + 0.4 * i / 16)
    h = s_hit(); j = int(0.98 * SR); m = min(len(out) - j, len(h)); out[j:j + m] += h[:m] * 0.6
    return out
def s_pops():
    d = 2.3; out = np.zeros(int(d * SR), np.float32)
    for i in range(14):
        t = tt(0.08); p = (np.sin(2 * np.pi * (500 + 70 * i) * t) * np.exp(-t * 60)).astype(np.float32) * 0.3
        j = int((1 - (1 - i / 14) ** 2) * 2.0 * SR); out[j:j + len(p)] += p
    return out
def s_boom():
    d = 1.4; t = tt(d); body = np.sin(2 * np.pi * (55 * t - 12 * t * t)) * np.exp(-t * 3.2)
    return (body * 0.9 + lpf(noise(d), 900) * np.exp(-t * 5) * 0.6).astype(np.float32) * 0.8


SFX = {"whoosh": s_whoosh(), "hit": s_hit(), "boom": s_boom(), "stamp": s_stamp(), "tick": s_tick(), "roll": s_roll(), "pops": s_pops()}
out = np.zeros(N, np.float32); last = {}
for t, k in P["events"]:
    if t - last.get(k, -9) < 0.25: continue
    last[k] = t; s = SFX[k]; i = int(t * SR); j = min(N, i + len(s)); out[i:j] += s[:j - i]
with wave.open(sys.argv[2], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
