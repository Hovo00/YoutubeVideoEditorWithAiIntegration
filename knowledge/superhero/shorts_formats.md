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

## Workflow notes
- Facts: comic events from imagecomics.fandom.com (character pages), show events from
  invincible.fandom.com. Both have APIs (`api.php?action=parse&page=…&prop=wikitext`).
- Comic images: same wikis, `prop=images` on a page, then `prop=imageinfo&iiprop=url`.
- Footage: official Prime Video clips on YouTube. They carry a small "prime" logo bottom-left and an
  episode box in the first seconds: keep crops away from x < 300 and y > 850 (1920x1080).
- Exact line timings for show-audio cutaways: the clip's `en-orig` VTT has word timestamps.
- Music: `scripts/football_shorts/music.py` (original synth track), ducked under the voice.
