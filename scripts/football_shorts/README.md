# Football Shorts engines

Rules and workflow for the channel's main format: `knowledge/football/breakdown_shorts.md`.

| Engine | Use | Status |
|---|---|---|
| `breakdown.py` | **Format #1**: real-footage breakdowns (official highlights + fan footage), square band layout, freezes, pitch zones, rings, tags, arrows, step counter, stamp | main format |
| `cards.py` | Card countdowns (transfer sagas, rankings): stadium look, gold serif, player cards (Wikimedia Commons photos), chips, counters, stamps | in use |
| `footage.py` | Full-screen 9:16 footage with overlays (CoxerEdit style). Its drawing helpers are reused by `breakdown.py` | superseded for breakdowns |
| `engine.py` | Animated 2D pitch board. Do NOT use for breakdowns (user rule). Keeps shared helpers (fonts, music mix `mux`) | helpers only |
| `music.py` | Original synthesized track (run with the project venv: numpy) | used by all |

All engines: one JSON spec per Short in `specs/`, frames drawn with PIL and piped to ffmpeg,
output to `/home/hovo/Downloads/Football_shorts/`, export 1440×2560, music synthesized and mixed by `engine.mux`.

## breakdown.py spec (example: `specs/B_tzolis_goal.json`)
```json
{
  "name": "B_tzolis_goal", "out_dir": "/home/hovo/Downloads/Football_shorts",
  "src": "official.mp4", "src_w": 1920, "src_h": 1080, "src_fps": 25,
  "chip": "BREAKDOWN", "header": "ARSENAL 3-2 MAN UTD · 7'", "steps": 4,
  "music": {"bpm": 124, "seed": 41, "hits": [18.0], "slow": [[2.0, 3.8]]},
  "outro": {"title": "TZOLIS", "sub": "remember the name", "cta": "FOLLOW FOR MORE BREAKDOWNS"},
  "shots": [
    {"t0": 12.6, "t1": 13.8, "speed": 0.6, "crop": [[0, 1060, 540, 1080]], "step": 1, "title": "1 · OVER THE TOP", "sub": "#3 gets turned"},
    {"freeze": true, "t0": 13.8, "dur": 1.8, "crop": [[0, 1060, 540, 1080]], "step": 1, "title": "...",
     "anns": [{"kind": "ring", "at": [1000, 868], "r": 75, "col": "red", "t0": 0.1},
              {"kind": "label", "text": "#3 TURNED", "at": [1000, 960], "col": "red", "t0": 0.2}]},
    {"source": {"src": "fan.mp4", "src_w": 480, "src_h": 852, "src_fps": 30},
     "freeze": true, "t0": 7.5, "dur": 2.4, "crop": [[0, 205, 330, 400]], "step": 3, "title": "3 · THE OPEN LANE",
     "anns": [{"kind": "zone", "poly": [[172, 378], [30, 286], [150, 251]], "col": "yellow"}]},
    {"card": "outro", "freeze": true, "t0": 11.6, "dur": 2.2, "crop": [[0, 1100, 540, 1080]]}
  ]
}
```
- `crop`: keyframes `[u, cx, cy, side]` in **source pixels** (square window; `side` = source height gives 1:1 sharpness).
- `source`: per-shot override to mix videos (official + fan).
- Annotation kinds: `ring` (under feet), `tag` (name above head), `label`, `zone` (polygon on the grass), `arrow` (2–3 points, `style: dash`), `line`, `spot`; times `t0/t1/dur` are seconds into the shot; positions in source pixels, `kf: [[u, x, y], ...]` to track.
- Shot extras: `flash_in`, `stamp: {"text", "t0", "col"}`, `card: "intro"|"outro"` (intro is off by rule).

Style v2 (default for new Shorts, user 23 Dec 2026): `"style": "v2"` puts the footage in a centred 4:5 window with titles on the
footage (nothing above/below) and ends on the signature sting `{"card": "sign", "freeze": true, "dur": 2.6, "t0": ..., "crop": [...]}`.

Check frames: `python3 breakdown.py specs/X.json --sheet 1.0,4.5,9.0 out.jpg`; render: `python3 breakdown.py specs/X.json`.
Downloads: remux to a normal mp4 first (`ffmpeg -i in -c copy -an out.mp4`), otherwise seeking is off by seconds.
