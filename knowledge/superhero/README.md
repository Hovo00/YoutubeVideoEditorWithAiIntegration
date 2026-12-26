# Comic Capes (@ComicCapes): English superhero channel (Marvel, DC, Invincible…)

New English channel about superhero movies and animated shows (started 2026-12-21).
We start with **Invincible YouTube Shorts**.

Set by the user:
- Media: **real show footage + comic book images**. No AI-generated media (see `../generic/rules.md`).
- Make our own **signature type** of Shorts, not copies of other channels.
- Long videos by other channels are fine as a source of ideas and facts for Shorts.
- **"Power Problem" is one of the channel's main topics** (set 2026-12-25): long videos and Shorts about
  power inconsistencies in Invincible, explained clearly and **with calculations** (force of a hit, weight
  lifted, energy of a flight: "he held X in one episode, fell to a weaker hit in another"), presented with
  strong motion graphics. Show every assumption on screen and verify each feat against the episode.
  Episode 1 script: `/home/hovo/Downloads/Invincible_long/power_problem/script.md` (numbers in `calc/calc.py`).
  First Short on the theme: `s7_power`.
- Long videos (16:9) are built with `scripts/superhero_long/engine.py` (beats plan + code-drawn motion graphics:
  counters, equations, the Scale, icons, stamps; synthesized SFX; music ducked under the voice). Plan format and
  example: `/home/hovo/Downloads/Invincible_long/power_problem/beats.py`. Default zoom ≥ 1.2 centred up-right keeps
  the Prime logo out; start official clips after their episode box (first ~4 s).

Files:
- `invincible_shorts_research.md`: channels, what gets views, long videos to mine, proposed formats
- `shorts_formats.md`: our Short formats, length/hook/question rules, publishing text, the engine and the workflow
- `brand.md`: name, colours, fonts, logo/banner generator
- `data/`: raw CSVs behind the research
- `english/`: TTS and language rules for this channel (empty until we voice the first Short)

Re-run the channel stats: `python3 scripts/research/shorts_stats.py <channel_id> out.json`
(reads a channel's Shorts tab sorted by Latest and Popular, with views and subscriber count).
