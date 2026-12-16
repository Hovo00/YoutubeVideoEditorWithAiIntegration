# Breakdown Shorts (technique breakdowns): rules and workflow

Format we make often: a 45–60 s vertical Short that explains ONE moment or pattern of a fresh fight
(why a KO happened, a trap, a setup), Fight Lab style. Engine: `scripts/breakdown_shorts/engine.py`
(one JSON spec per short). First example: `/home/hovo/Downloads/MM_Pereira/spec.json`.

## Hard rules (set by the user, December 2026)
- **Never reveal where the analysis came from.** We don't name, quote, show or credit the expert
  or channel whose breakdown we used. No "as X said". Say the idea in our own words.
  Their logo, face cam, overlays and channel name must never be on screen (crop them out).
- **Real footage only.** No AI-generated or "simulation" fights, no 3D cartoons. Check every new
  source: some YouTube "full fight" uploads are AI simulations (end card "AI-BASED FIGHT SIMULATION")
  or cartoons. Check the shorts/trunks/arena against real photos of the event.
- **No single-word robotic lines** like «Нокаут.» on its own. Remy reads them flat. Write a
  flowing sentence instead («И Павлович падает без сознания.»). The board can still show «НОКАУТ».
- The general MMA TTS rules apply (`knowledge/mma/russian/tts_rules.md`), and the narrator voice
  is the user's choice (so far Remy, rate 1.08).

## Workflow
1. **Pick the fight**: fresh UFC event, the finish or the most talked-about exchange.
2. **Get expert breakdowns** (English technique channels + Russian coach interviews: Ушатайка, Meta Fight) from the channel list (`/home/hovo/Downloads/breakdown_channels.md`).
   Download subtitles (VTT `en-orig`, sleep between requests). Use Whisper only if there are no subs.
3. **Choose ONE pattern** with a chain: setup → reaction → mistake → payoff. Good patterns:
   a weapon that forces the opponent into a bad choice; a trap that looks like a mistake;
   a defence habit that opened the KO; a fix between rounds.
4. **Find footage** for every step. Priority: official UFC uploads (highlights, free fights,
   octagon interviews) → broadcast highlight uploads → the fight panel inside a breakdown video
   (crop it, cut their logo). Write down exact seconds with `engine.py sheet`.
5. **Verify the claims on the footage.** The expert's claim must match what we show (which hand,
   which round, stance). If we can't see it, don't say it.
6. **Script** (template below), 110–140 Russian words ≈ 45–55 s at rate 1.08.
7. **Coordinates**: `engine.py grid SPEC main T …` gives frames with a 50 px grid. Read the points
   for arcs, boxes, labels and spots from those (always in cropped-source pixels).
8. **Draft test**: `engine.py render SPEC --lines A-B --draft` for the lines you changed. Look at
   2–3 frames per line, not the whole video.
9. **Final render**: `engine.py render SPEC`. Check one contact sheet, then send with 2–3 titles.

## Script template (Fight Lab pattern)
1. **Hook, 0–5 s:** a paradox about one exchange. «X не просто …, это была ловушка» /
   «Кажется, что … , но на самом деле …».
2. **Mechanics:** what each fighter wanted and what it opened.
3. **Options or twist:** «у бойца есть три варианта …», «но есть проблема …».
4. **Back to the setup:** the earlier moment where the pattern started.
5. **Payoff:** the KO or the key shot, slow motion, drawings.
6. **Closing line:** the lesson in one phrase (no source credit).

## Visual grammar (engine features)
- Top 560 px board: «РАЗБОР» chip + fighters/event, step title (`title`/`sub`) or the options
  list (`options`, `hi` = the chosen one lights up red), captions.
- Footage 1080x1360: `speed` 0.33–0.85 for slow motion (the chip shows x0,5), `arc` = path of a
  strike (draws on, arrowhead), `box` = target/opening, `label` = short caps text, `spot` = darken
  everything except the key point. Real speed first, then the same moment slowed down with drawings.
- Freeze frames: a paused source frame works, but don't hold one static frame longer than ~5 s.
- Key words in captions: yellow = technique, red = mistake/result.

## Titles
Short, intriguing, names included: «Как лоу-кики Перейры сломали Павловича»,
«Ловушка Перейры: как лоу-кик привёл к нокауту». Hashtags: #ufc #<fighter> #разбор #mma.

## Token budget
- Work in a **fresh session per short**: this conversation's history is the biggest cost.
- Images are the expensive part: 1 sheet per source window, `grid` frames only for the 5–8 key
  moments, draft renders for changed lines only.
