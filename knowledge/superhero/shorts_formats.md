# Superhero Shorts: our three formats and the engine

Engine: `scripts/superhero_shorts/engine.py` (one JSON spec per Short; docs at the top of the file).
First examples (2026-12-21): `/home/hovo/Downloads/Invincible_shorts/s1_thragg`, `s2_thinkmark`, `s3_conquest`.

Set by the user:
- Every Short uses **real show footage + comic panels**.
- Voice: **Azure en-US-AndrewMultilingualNeural, rate 1.0** (chosen for these demos).
- Fight breakdowns need **better graphics than plain frames**: highlight the body part we talk
  about (glowing outline, rest of the frame grey and dark), zoom in on it, freeze, slow motion,
  rings, impact flashes. Use different techniques, not one effect everywhere.
- Captions: **always the "panel" style** (set 2026-12-21, engine default): tilted comic caption box,
  Noto Sans Display Condensed Black Italic. Narration = paper-white box, ink outline, red hard
  shadow, the spoken word on a slanted red block, yellow marker stripe on key names. Show audio =
  yellow box with a red speaker tag (the line's `"who"`). SHOW/COMIC chips = slanted yellow chips.
  First used in `s4_thragg_watch`. Don't go back to the old outlined captions.
- Length: **34 seconds maximum** (set 2026-12-26; was 38 s). Aim for 30–34 s. Cut whole lines (side facts,
  extra quotes) rather than speeding up the voice. Keep a longer cut only as a spare file.
- **The first 2 seconds are the most interesting part of the video** (set 2026-12-22): open on the
  strongest frame (action or a striking face, flash + freeze/shake) with a short, surprising
  first line of about 5 words that fits in ~2 s ("Spider-Man is in Invincible.").
  No slow setup, no channel intro.
- **Every Short asks the audience a question** (set 2026-12-22), normally as the last line, one
  that anyone can answer in a comment with a word or a name ("Which Marvel hero should Mark meet
  next?"). The same question goes in the description and in a pinned comment.
- Keep a new surprise every 10–15 s ("And it's no accident.", "But the show kept the joke…").
- Footage: official Prime Video clips first. When Prime hasn't posted a scene, **fan uploads of
  the show are OK** (used in s4 and s5); tell the user which shots came from fan uploads.

## 1. What the comic reveals next
Open on the latest show scene (hook), then answer it with comic panels.
Example: Season 4 ends with Mark accepting Thragg's truce → the comic shows Thragg's road to his
death in the sun. Show-audio cutaways ("There are 37 of us left", "I accept your terms") sell the hook.

## 2. Show vs Comic
Split screen: show on top, comic below, "SHOW"/"COMIC" chips, captions on the seam.
Pick a famous moment with a verified difference. Example: "Think, Mark! Think!" exists only in the
comic (the show says "Think, Mark."), the subway-train moment was added by the show, both end on "Dad?".
Sources for differences: episode pages ("Trivia") on invincible.fandom.com.

## 3. Fight breakdown
Our MMA breakdown method on show fights: one idea, the pattern shown with 2–3 earlier moments,
the payoff in slow motion with highlights, and the comic version of the same fight at the end.
Example: Mark vs Conquest rematch, won with a choke (air) after losing every punch exchange.

## 4. Hidden crossover / reference
A show detail with a real comic or real-world story behind it, proven with the comic.
Example `s5_spiderman` (33 s): Agent Spider and Prof. Ock in S2E08 stand in for Spider-Man and
Doc Ock, because in Marvel Team-Up #14 (2005) Kirkman sent Mark into the Marvel Universe. Agent
Spider is voiced by Josh Keaton (Spectacular Spider-Man); the show moved Mark's "lazy name" joke
to Batman. Facts: marvel.fandom.com issue pages (synopsis + Trivia) and the Invincible wiki.

## Examples so far (all in `/home/hovo/Downloads/Invincible_shorts/`)
`s1_thragg`, `s2_thinkmark`, `s3_conquest` (first demos, old captions), `s4_thragg_watch`
(panel captions), `s5_spiderman` (33 s, hook + audience question), `s6_battlebeast` (30.6 s, Show vs
Comic design: show "kitty" vs comic lion, helmet in Invincible #19), `s7_power` (31 s, power inconsistency: survives a subway train in S1,
dropped by the Maulers' ray gun in S3, Multi-Paul holds him back), `s8_moon` (33.9 s, Power Problem math:
the S3E1 Moon trip = 17.7 kt at a slow 10 min, ~560 Hiroshimas at the 27.5 s shown on screen; first Short with
calculation graphics). Each folder has its `spec.json`.

## Publishing text (give it with every finished Short)
- Title: 3 options, recommend one. Character names people search for first ("Spider-Man",
  "Invincible", "Thragg"), a curiosity hook, under ~70 characters.
  **Always end the title with hashtags** (set 2026-12-24): 2–3 tags such as `#Invincible #BattleBeast #Shorts`,
  keeping the whole title under 100 characters.
- Description: the question → the facts in short paragraphs or bullets → the audience question →
  "The comics know first. Subscribe to Comic Capes…" → 6–8 hashtags (first 3 show above the title).
- Also give: a tags list for YouTube Studio, the pinned-comment question, and the best thumbnail frame.
- The channel handle is not chosen yet: leave it out until the user gives it.

## Motion effects (test, 2026-12-22)
`scripts/superhero_shorts/motion_test.py` builds a 10 s clip from still frames with our own motion:
camera push/rotate, star streaks, black-white/red impact frames with speed lines, shockwave rings,
debris, shake, colour split, text slam. Not in the engine yet; reuse these effects for hooks and
key hits when the user asks. Characters can't move their bodies this way (stills only).
AI video tools (Kling etc.) were discussed but are **not allowed**: the no-AI-media rule still
stands unless the user changes it.

## Workflow notes
- Calculation graphics in Shorts (Power Problem): a line's `"gfx"` list in the spec draws cards from
  `scripts/superhero_shorts/gfx_v.py` (Earth–Moon trip, stopwatch, counter, the math card, energy bars, a grid of
  icons, stamp, assumption chip), timed to spoken words (`"at": "w:word"`), with synthesized sound effects (`sfx.py`).
  `{"dark": true}` shots give a plain comic background behind full-screen math.
- Facts: comic events from imagecomics.fandom.com (character pages), show events from
  invincible.fandom.com. Both have APIs (`api.php?action=parse&page=…&prop=wikitext`).
- Comic images: same wikis, `prop=images` on a page, then `prop=imageinfo&iiprop=url`.
- Footage: official Prime Video clips on YouTube. They carry a small "prime" logo bottom-left and an
  episode box in the first seconds: keep crops away from x < 300 and y > 850 (1920x1080).
- Exact line timings for show-audio cutaways: the clip's `en-orig` VTT has word timestamps.
- Music: `scripts/football_shorts/music.py` (original synth track), ducked under the voice.
