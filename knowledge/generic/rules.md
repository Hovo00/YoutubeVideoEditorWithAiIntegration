# Generic rules (any topic, any language)

## Workflow
1. **Research**: articles, YouTube (subtitles/VTT; Whisper only on CPU, GPU hangs), interviews,
   Shorts, Instagram. Verify facts; label anything unconfirmed and keep it out of the script.
2. **Script**: send it to the user for review before voicing.
3. **TTS only**: the user listens and sends fixes. Re-voice only the paragraphs that changed.
4. **Build the video** (footage, photos, cards, music), then thumbnails, titles, description, shorts.
- When the user **asks a question**, answer it. Don't start fixes or renders unless asked.
- Don't commit to git unless asked.
- Percent targets are approximate: 21.3% footage instead of 20% was fine. Don't re-render for that.
- **A one-off request is not a rule.** Apply it to that video only. Add something to `knowledge/` only when
  the user states it as general (pronunciation fixes, banned words, standing preferences) or confirms it;
  if unsure, ask in one line. (2026-12-04: "don't open with event data" was added after a one-off request
  and the user said "that's not a rule".)
- **Answer, then stop.** For a question, explain the cause and offer the fix as an option; act only on an
  explicit instruction. (2026-11-27: a question about a black-screen video was answered with a re-encode
  the user hadn't asked for.)

## Narrator voice (the user's choice)
- **Never pick or switch the narrator voice yourself.** Use the voice the user last named for that kind
  of video, or ask before voicing. (Dec 2026: carrying Macerio over from another project was wrong; the
  Tsarukyan/Nina video uses fr-FR-RemyMultilingualNeural, with Dmitry for Arman and Svetlana for Nina in
  dubbed clips.) Current defaults per channel are in `knowledge/README.md`.
- **"Dmitri / Dmitriy voice" means Azure `ru-RU-DmitryNeural`** (backend/azure_tts.py), not the local Piper
  `ru_RU-dmitri-medium` model. For Russian narration default to Azure Dmitry. If Azure fails (e.g. the key
  is rejected), ask the user; don't fall back to Piper on your own.

## Media
- **Only real photos and real footage.** No AI-generated images or video. Drawn cards
  (quotes, stats, tables) are fine.
- Photos can come from anywhere on the internet (news articles, agencies), not only Wikipedia.
  Pick interesting ones: the person with partners, at parties, in training, emotional moments.
- **Photo/video split**: whatever the user sets for the video. Past values were 80/20 (Arsenal),
  65/35 (Arman vs Islam) and 60/40 (Yamal).
- **Clip length**: 3–3.5 s at most per video fragment.
- **Zoom on clips**: 110–125% depending on the clip (cuts logos and reduces Content ID matches).
- **The first 2–4 minutes must be the most interesting part**: open on action, use the strongest
  footage, and cut fast.
- Don't sit on one source for long. Example: 40 s of the same press conference was boring.
- When talking about a person, **show that person**: their photos, fights, matches, training.
- When **quoting** someone, show that person's interview footage or photo.
- Check frames after every render (contact sheet), especially the opening. Avoid black text-panel
  videos and vertical phone clips.

## Collecting resources (standing rules, set by the user 2026-12-04)
- **Default split: 60% photos / 40% video**, unless the user sets another split for a video.
- Photos and clips must be **interesting and match what the narration says at that moment**.
- **No image may appear more than 2 times** in one rendered video. Check this in the plan before
  rendering (count every image URL); find more photos instead of repeating.
- Search **beyond Wikimedia/Wikipedia**: news sites (og:image), agencies, league/promotion sites,
  fighters'/players' social posts, YouTube frames, press conferences.
- **Each video fragment ≤ 3.5 s.**
- Footage types to collect: **fights/matches**, **training**, **interviews and press conferences
  where the people we talk about speak**, face-offs, weigh-ins, backstage. If such interviews
  exist, they must be in the video, especially when the script quotes that person.
- **The first minutes must be the most interesting**: the best fight moments and the most
  dramatic photos go there.
- **Music**: always create an original track for the video that matches the story's mood.

## Copyright (Content ID)
- Broadcast match footage from **LaLiga, UEFA and FIFA** gets claimed, even at 3 s with zoom.
- Safer sources: club **training** videos (e.g. FC Barcelona channel), press conferences,
  interviews, behind-the-scenes, news reports, photos.
- When claims appear, **don't re-render**: find the claimed shot's exact cut points and overlay a
  replacement clip of the same length. Copy the audio unchanged.

## Audio
- Music: **original, synthesized for the video** (no samples, no copyrighted tracks), matched to
  the video's mood.
- Music at **−14…−18 dB** (we use −16), voice **+3…+4 dB** (we use +3.5), plus a limiter.

## Azure TTS
- Keys are in `/home/hovo/Downloads/keys.txt`. **Never print or repeat the key.**
- Free F0 tier: **500,000 characters per month**. Standard and Multilingual neural voices count
  toward it (Dmitry, Ryan, Andrew, Brian, Ollie, Remy). Usage is tracked in `azure_tts_usage.json`.
- If Azure returns 401, the trial/subscription credit expired. The user reactivates it and the same key works.
- For a pause the text can't express, use an SSML `<break time="200ms"/>`. The backend escapes
  text, so inject it by patching `backend.azure_tts.escape` in the voicing script (see
  `/home/hovo/Downloads/Yamal_hated/voice_tts_andrew.py`).

## Thumbnails and titles
- Make **4 thumbnails** with different angles (face + stat, conflict, scandal, question).
  Use real photos with drawn text.
- Keep the text on thumbnails true. Example: "60% of La Liga hate", not "60% of all hate in Spain".
- **Titles must be long and contain the full name at the start** (search!). Add the keywords
  people search for (club, rival, tournament, "scandal", "explained"…). Stay under 100 characters.
- Provide the description with **timestamps** (computed from the real scene lengths) and the
  photo credits (Commons licences need attribution).

## Rendering
- Don't re-render the whole video for a small fix. Re-render only the affected scenes and splice
  them in frame-accurately, or overlay the fix.
- Long jobs run in the background. If the session or the power drops, check what finished:
  the scene files may all be done, so only the join is needed.
