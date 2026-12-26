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
  flowing sentence instead («И Павлович падает без сознания.»).
- **Show the pattern, not just tell it.** If the breakdown rests on a pattern (a weakness the
  fighter has shown before, like Oliveira getting dropped by hooks; a setup repeated in earlier
  rounds; a trap the fighter always uses), find **2–3 real earlier episodes**, put them in the
  script and show them on screen, so the viewer sees the pattern with their own eyes. Verify each
  one on the footage (opponent, year, which hand) before naming it.
- **On screen: subtitles only.** During the breakdown the only text is the captions. No titles,
  no lists, no labels, no speed chips, no header. Drawings (arcs, boxes, spot) are fine because
  they aren't text. Footage fills the whole 9:16 frame. Only the very end may carry a short
  branded element (an outro card).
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
4. **The pattern, shown:** 2–3 earlier episodes (earlier rounds or earlier fights) cut fast,
   one phrase each («Чендлер — левый хук. Порье — снова хук.» style, but as flowing speech).
5. **Payoff:** the KO or the key shot, slow motion, drawings.
6. **Closing line:** the lesson in one phrase (no source credit).

## Visual grammar (engine features)
- Default `"layout": "full"`: footage fills 1080x1920, captions in the lower third. The old split
  layout with a text board (`"layout": "split"`) is no longer used for new shorts.
- `speed` 0.33–0.85 for slow motion, `arc` = path of a strike (draws on, arrowhead), `box` =
  target/opening, `spot` = darken everything except the key point. `label` exists in the engine
  but is not allowed during the breakdown (text rule). Real speed first, then the same moment
  slowed down with drawings.
- `outro`: optional branded card over the last line (the only non-caption text).
- Freeze frames: a paused source frame works, but don't hold one static frame longer than ~5 s.
- Key words in captions: yellow = technique, red = mistake/result.

## High-level breakdown kit (25 Dec 2026, Umar vs Song Yadong; user asked for "more high-level breakdowns")
Example spec: `/home/hovo/Downloads/Umar_Song/spec.json` (33.7 s). What makes it look high-level:
- **`iso` = fighter isolation** (the main tool): the fighter keeps full colour with a glowing outline, the rest of the
  frame turns dark grey. Masks come from `scripts/breakdown_shorts/segment.py` (torchvision Mask R-CNN on the GPU, in
  `~/mma-imagegen/venv`), tracked frame to frame, cached in `work/iso_*`. Works on moving footage, not only freezes.
  `pt` = a source-pixel point on the fighter's torso at the shot start. Two isos in one shot = both fighters in colour
  (convention: attacker/winner **red**, the fighter whose mistake we show **yellow**). Not available inside `stack`.
- **`zoom`** (shot-level): slow camera punch-in on the key point; drawings zoom with the footage.
- Per line, one idea: real-speed moment → the same moment in slow motion with iso + trail/fat arrow → freeze with a
  glow on the body part (head, hand) → payoff with `flash` at the impact and a zoom.
- Pattern episodes: `stack` of 2 strips, slow (0.5), `flash` at each impact. Static `glow` circles drift on moving
  footage; use them only where the body part stays put, otherwise only `flash`.
- Footage: replays are the best source (slow motion, no scorebug). For live shots with a scorebug, add a source with
  `crop` that cuts the bottom bar. Wide shots in 9:16: `fit` 900–1150 so both fighters stay in frame.
- Captions: `"style": "brutal"` (red slash on the active word, yellow = technique, red = mistake/result).
- Music: original synth per Short (`/home/hovo/Downloads/Umar_Song/music_synth.py`, tension bed) at −18 dB.
- Engine voice step: `azure_tts` handles `<phoneme>` tags itself now (fixed 24 Dec 2026).

## Titles
Short, intriguing, names included: «Как лоу-кики Перейры сломали Павловича»,
«Ловушка Перейры: как лоу-кик привёл к нокауту». Hashtags: #ufc #<fighter> #разбор #mma.

## Token budget
- Work in a **fresh session per short**: this conversation's history is the biggest cost.
- Images are the expensive part: 1 sheet per source window, `grid` frames only for the 5–8 key
  moments, draft renders for changed lines only.
