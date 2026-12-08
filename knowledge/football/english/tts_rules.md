# Football, English: TTS and script notes

## Voice
- Preferred: **en-US-AndrewMultilingualNeural**, rate **1.0**. The user picked it over Ryan, Brian and Ollie.
- Older default: en-GB-RyanNeural, rate 1.03 (Arsenal vs Man City). Clear, but sounds like an older voice.

## Names
- **Lamine Yamal**: TTS mispronounces "Lamine".
  - Full name → `Lamin` + 0.2 s SSML break + `Yamal`.
  - Alone → alternate **"Yamal"** and **"Lamin"**.
  - On-screen cards keep the correct spelling "Lamine Yamal".
- Check other foreign names the same way: generate a short sample first if unsure.

## Channel lessons
- Topic choice matters most. Tactical previews (e.g. Arsenal vs City) got under 250 views.
  Scandals and polarising stars (Messi/Ronaldo, Yamal, Real vs Barça referee wars) work better.
- Titles must start with the player's full name and carry search keywords (see generic rules).
- Avoid LaLiga/UEFA/FIFA broadcast clips where possible: they get Content ID claims. Prefer club
  training videos, press conferences, interviews, news reports and photos.
- Example build: `/home/hovo/Downloads/Yamal_hated/` (60% photos / 40% clips, 3.2 s clips,
  Andrew voice, original music at −16 dB).
