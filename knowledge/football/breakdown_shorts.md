# Football breakdown Shorts (format #1): rules and workflow

Our **number-one format** for the football channel (set by the user, 22 Dec 2026): a 18–25 s vertical
Short that breaks down ONE recent moment (a goal, a run, a defensive mistake) on **real footage**,
mixing **official highlights** with **fan footage from the stands**, with freezes, highlights painted on
the pitch and premium motion graphics. First example (approved): `B_tzolis_goal.mp4`
(Tzolis's first Arsenal goal vs Man United, 20 Dec 2026), spec `scripts/football_shorts/specs/B_tzolis_goal.json`.
Engine: `scripts/football_shorts/breakdown.py` (see `scripts/football_shorts/README.md`).

## Hard rules (set by the user)
- **Real footage only.** Never the animated pitch-board redraw (the Mbappé-style Short) for a breakdown.
  No AI images or video.
- **Open straight on breakdown step 1.** No intro/title card, no plain un-annotated replay of the
  moment first ("football Short watchers don't like that"). A short outro card at the end is fine.
- **Every step must SHOW its point on the footage**: a freeze with the key players ringed/tagged, zones
  painted on the grass, arrows. Text alone never explains a moment (the Liverpool quick-throw Short
  failed because the trick was only written, not visible).
- **Measure, never guess, positions.** Read the frames at the exact freeze times and place every ring,
  tag, zone and arrow in source pixels. Arrows must follow the real path (e.g. the shot arrow ends where
  the ball actually crosses the line, not "towards the goal").
- **Pick moments where the clever thing is visible in the footage** (the Suárez dummy worked; the
  Liverpool substitution trick happened off camera and didn't).
- **Facts from match reports** (scorer, minute, score, "first goal for the club"). Defenders are named
  by the shirt number seen in the footage unless a report names them.
- **Music:** our synthesized track (`music.py`), never popular music. **No voice** by default.
- The user accepts the copyright-claim risk of broadcast and fan footage for this format.

## Sources
1. **Official highlights** (club or league channel): 1080p, close-up replays. Search
   `"<Team A> <score> <Team B> highlights"`; prefer the club's own upload.
2. **Fan footage from the stands**: the full move from a wide, high angle that broadcasts don't show.
   Search YouTube/Shorts for `"<player> goal angle"`, `"from the stands"`, `"fan view"`,
   `"amazing angle"`. Usually 480p–1080p vertical; keep it wide (zoom ≤ ~3×), freeze to explain.
3. Compilation channels (Foot4k etc.) only as a last resort: their captions, face stickers and
   watermark must be cropped or removed.

## Workflow
1. **Pick the moment**: a big match of the last 1–3 days; one goal/action with a clear "why it worked".
2. **Download** with `PATH=.venv/bin:$PATH yt-dlp`; retry on HTTP 403; video-only is fine.
   **Remux** every download (`ffmpeg -i in -c copy -an out.mp4`): fragmented DASH files seek ~5 s wrong.
3. **Read the footage**: contact sheets (6–9 frames per image, with a grid and source-pixel labels),
   first coarse, then dense around the moment. Identify the scorer, the defenders and the ball path;
   cross-check with the official replay.
4. **Write the steps** (3–5, in match order), e.g. over the top → first to the ball → the open lane →
   no pressure → the finish. Mix sources per step: wide fan angle for space and lanes, official
   close-up for duels and the finish.
5. **Spec + render**: `python3 scripts/football_shorts/breakdown.py spec.json --sheet t1,t2,... out.jpg`
   to check 2–3 frames per step, then render (≈2–3 min). Fix anything that lands off target.
6. **Title, description, tags** in a `.txt` next to the video: search words first (player, teams,
   score), steps as an emoji list, one comment question, ≤ 8 hashtags, a tags line. Do not credit
   other creators in the public description (internal notes only).

## Style v2 (user, 23 Dec 2026): use for every new breakdown (`"style": "v2"` in the spec)
- **No text above the footage and no graphics below it** (no header block, no 1-2-3 step counter). The footage is
  a 4:5 window (crop keyframe `side` = window height, width = 0.8 × side) centred on screen and feathered into its
  own blurred copy.
- Step title, match line ("1/4 · CHELSEA 0-2 ASTON VILLA · 9'"), sub line and FREEZE/SLOW-MO badges sit **on the
  footage**, top-left over a soft shadow. Keep tags/labels below ~band y 330 (source y ≳ 265 at side 1080) so they
  don't collide with the title.
- **Always end on the signature sting** (`{"card": "sign", "freeze": true, "dur": 2.6, ...}` on the last frame):
  the frame drains to mono, a gold line draws the halfway line + centre circle, warm glow, "THE BREAKDOWN" wordmark
  and the slogan "EVERY GOAL HAS A REASON". Never a plain text outro card. Put a music hit at sign start + 1.0 s.
- First v2 Short: `B_alysson_header.mp4` (spec `specs/B_alysson_header.json`). The square-band layout below is the
  old v1 look (Tzolis).

## On screen (v1 layout, what the engine draws without "style": "v2")
- Footage in a square band in the middle (sharp: 1:1 crop where the source allows; crops avoid the
  scoreboard and club crest), blurred copy of the frame behind, gold top/bottom lines.
- Top: red "BREAKDOWN" chip, match line (teams, score, minute), progress bar, gold serif step title +
  italic subtitle. Bottom: 1-2-3-… step counter. Corner badges FREEZE / SLOW-MO.
- Per step: slow motion (0.45–0.6×) into a freeze (1.8–2.4 s) with: spotlight, name tag on the key
  player, rings under feet (yellow = our player, red = defenders' mistakes, orange = keeper), zones
  painted on the grass in perspective (space, shooting lane), dashed arrows (runs, passes, shot path),
  short red/yellow labels ("#5 WAITS", "TOO LATE", "KEEPER BEATEN").
- Finish in slow motion with a stamp ("FIRST GOAL") on a music hit; short outro card.
- Export 1440×2560 (YouTube gives ≥1440p uploads the better encode).

## What did not work (so we don't repeat it)
- Pitch-board redraws of real moments: "not interesting".
- A static arrow "towards goal" on fan footage: wrong and unexplained.
- Intro cards and a plain replay before the breakdown.
- Narrow 9:16 crops of 1080p broadcast blown up 3.5×: blurry. Use the square band instead.
