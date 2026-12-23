# Comic Capes (@ComicCapes): English superhero channel (Marvel, DC, Invincible…)

New English channel about superhero movies and animated shows (started 2026-12-21).
We start with **Invincible YouTube Shorts**.

Set by the user:
- Media: **real show footage + comic book images**. No AI-generated media (see `../generic/rules.md`).
- Make our own **signature type** of Shorts, not copies of other channels.
- Long videos by other channels are fine as a source of ideas and facts for Shorts.

Files:
- `invincible_shorts_research.md`: channels, what gets views, long videos to mine, proposed formats
- `shorts_formats.md`: our Short formats, length/hook/question rules, publishing text, the engine and the workflow
- `brand.md`: name, colours, fonts, logo/banner generator
- `data/`: raw CSVs behind the research
- `english/`: TTS and language rules for this channel (empty until we voice the first Short)

Re-run the channel stats: `python3 scripts/research/shorts_stats.py <channel_id> out.json`
(reads a channel's Shorts tab sorted by Latest and Popular, with views and subscriber count).
