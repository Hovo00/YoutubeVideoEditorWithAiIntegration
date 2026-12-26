# YouTube video editor with AI integration

This repo is a video-making workspace for several YouTube channels (Russian MMA, English football,
English superhero Shorts) plus a desktop/web app for AI-assisted editing. Everything learned while
making videos is written down in `knowledge/`. **Read it before working on any video.**

## Read first, every time
0. `knowledge/videos_made.md`: every video and Short already made. **Never suggest a topic that is already
   there**, and add a line the same day a video is finished.
1. `knowledge/README.md`: index of all rules by topic and language, plus the voice per channel.
2. `knowledge/generic/rules.md`: rules for every video (workflow, media, audio, Azure TTS, thumbnails,
   titles, descriptions, rendering, how to work with the user).
3. The topic file for the video you are making, for example:
   - football Shorts: `knowledge/football/breakdown_shorts.md` (format #1, style v2, signature ending)
   - football voice: `knowledge/football/english/tts_rules.md`
   - MMA Shorts: `knowledge/mma/breakdown_shorts.md`; Russian voice: `knowledge/mma/russian/tts_rules.md`
   - superhero channel (Comic Capes): `knowledge/superhero/README.md`, `brand.md`, `shorts_formats.md`
4. App modes (re-voice edit, AI review parts, video from a script): `AI_EDITING_INSTRUCTIONS.md`.

## Must-follow rules (details in the files above)
- **Answer questions; don't act** unless the user asks for the change.
- **The narrator voice is the user's choice.** Never pick or switch it yourself; ask if unsure.
  "Dmitri voice" = Azure `ru-RU-DmitryNeural`, not Piper.
- **Only real footage and real photos.** Never AI-generated images or video. Credit photos in the description
  (MMA breakdown Shorts are the exception: never credit the source there).
- **One-off requests are not rules.** Add to `knowledge/` only what the user states as a standing rule.
  When they do state one, add it the same day to the right file.
- **Never print or repeat API keys.** Azure keys live in `/home/hovo/Downloads/keys.txt` (outside the repo).
- **Commit and push only when the user asks.**

## Where things are
- Channel engines: `scripts/football_shorts/` (see its README), `scripts/breakdown_shorts/` (MMA),
  `scripts/superhero_shorts/`, research helpers in `scripts/research/`. One JSON spec per Short in `specs/`.
- App code: `backend/`, `frontend/`. TTS: `backend/azure_tts.py` (Azure), Piper models in `tts_voices/`.
- Python: the project venv (`.venv`) has numpy, yt-dlp, torch but **no PIL**; the system `python3` has PIL.
  Render scripts that draw frames run with system `python3`; music/numpy scripts with `.venv/bin/python`.
- Outputs, downloaded footage and finished videos live outside the repo in `/home/hovo/Downloads/<project>/`
  (for example `/home/hovo/Downloads/Football_shorts/`). They are not in git; on another computer they must
  be copied over.
