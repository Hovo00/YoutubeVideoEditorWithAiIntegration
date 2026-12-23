# Invincible Shorts: market research (2026-12-21)

How this was collected: YouTube searches (16 general queries + 16 queries filtered to videos under
4 minutes + the #invincible hashtag feed) found about 280 channels. For each one we read its Shorts tab,
sorted by **Latest** and by **Popular** (`scripts/research/shorts_stats.py`), and kept the channels
with 6 or more Invincible Shorts. We also pulled details and captions for the top 30 Shorts and
built contact sheets for 6 of them.

Raw data:
- `data/invincible_shorts_channels.csv`: 40 channels with subscribers, Invincible share and view medians
- `data/top_invincible_shorts.csv`: the 150 most-viewed Invincible Shorts we found
- `data/invincible_long_videos.csv`: 80 long Invincible videos (ideas to turn into Shorts)

Caveats: "Popular" lists a channel's best 48 Shorts, so it shows the ceiling, not the average.
"Latest" medians are closer to what a normal upload gets today. View counts are rounded by YouTube.

## 1. Channels to study (sorted by best Invincible Short)

| # | Channel | Subs | Invincible share (latest) | Best Short | Median, popular | Median, latest | What they make |
|---|---|---|---|---|---|---|---|
| 1 | [Tsaava](https://www.youtube.com/@Tsaava1338/shorts) | 371K | 8% (moved on) | 8.1M | 2.7M | 22K | **Comic lore Q&A**, full-screen comic panels, voiceover, word-by-word subtitles |
| 2 | [Nihiu](https://www.youtube.com/@nihiu.z/shorts) | 98K | 2% | 7.8M | 500K | 8K | "Ranking viral Invincible edits" compilations |
| 3 | [Dopa Dolkin](https://www.youtube.com/@dopadolkin/shorts) | 399K | 33% | 6.6M | 3.8M | 52K | "Ranking the best edits / funniest memes / variants" PART 1…258 |
| 4 | [ReiRanked](https://www.youtube.com/@ReiRanked/shorts) | 24K | 83% | 4.9M | 112K | 36K | Edit-ranking compilations |
| 5 | [SethSparta](https://www.youtube.com/@SethSparta/shorts) | 35K | 100% | 4.8M | 187K | 4K | "the X situation is INSANE⁉️" (10–16 s scene clip + hook title), quizzes, DIY |
| 6 | [Dylan Stark](https://www.youtube.com/@imdylanstark/shorts) | 313K | 6% | 4.0M | 2.8M | 62K | Face-cam explainer: footage on top, him at the bottom. Variant backstories, power-scaling drama |
| 7 | [Sarcastic Chorus](https://www.youtube.com/@SarcasticChorus/shorts) | 597K | 15% | 2.1M | 529K | 158K | Theory/lore over show footage, bold 2-colour subtitles |
| 8 | [Animation Nation](https://www.youtube.com/@animationnationhq/shorts) | 26K | 79% | 1.7M | 46K | 36K | "Could X survive / beat Thragg?", biology/lore, show clips + subtitles |
| 9 | [Aleks Le](https://www.youtube.com/@AleksLe/shorts) | 806K | 21% | 1.7M | 493K | 392K | Voice actor of the Invincible VS game (personal brand, not copyable) |
| 10 | [Nulk](https://www.youtube.com/@Nullbread11.official/shorts) | 17K | 27% | 1.2M | 27K | 10K | Roblox/meme edits |
| 11 | [WaffleMan](https://www.youtube.com/@waffleman214/shorts) | 88K | 23% | 1.1M | 125K | 38K | Music-meme edits |
| 12 | [RK-MASTERX](https://www.youtube.com/@RK08002/shorts) | 2K | 29% | 1.1M | 20K | 2K | Edits (one viral) |
| 13 | [SUPER COMICS](https://www.youtube.com/@SUPERCOMICS100/shorts) | 15K | 100% | 848K | 133K | 6K | Season 4 reveals and comic context, show stills, big yellow one-word captions |
| 14 | [Lonk's Takes](https://www.youtube.com/@lonkstakes/shorts) | 105K | 6% | 690K | 384K | 309K | Versus takes across franchises |
| 15 | [Kam Coalition](https://www.youtube.com/@Kamexplains2/shorts) | 7K | 98% | 491K | 36K | 36K | Explainers |
| 16 | [Xyles](https://www.youtube.com/@Xyless-1/shorts) | 3K | 4% | 452K | 10K | 3K | Fight clips |
| 17 | [Grand region edits](https://www.youtube.com/@emperored-Edits/shorts) | 6K | 85% | 309K | 49K | 33K | Edits |
| 18 | [LegacyOfKaiser](https://www.youtube.com/@LegacyOfKaiser/shorts) | 187K | 27% | 228K | 188K | 26K | Power scaling |
| 19 | [MrWood](https://www.youtube.com/@iiWoody/shorts) | 4K | 73% | 147K | 10K | 10K | Edits |
| 20 | [Foltest Animations](https://www.youtube.com/@FoltestAnimations/shorts) | 106K | 18% | 129K | 33K | 33K | Fan animation |
| 21 | [tyler](https://www.youtube.com/@orangteler/shorts) | 8K | 92% | 108K | 8K | 7K | Edits |
| 22 | [Cal Chassar](https://www.youtube.com/@God.Of.Vengeance/shorts) | 5K | 15% | 104K | 8K | 7K | Edits |
| 23 | [OmniVerse21](https://www.youtube.com/@OmniVerse-21/shorts) | 3K | 96% | 75K | 26K | 20K | Invincible-only clips/edits |
| 24 | [Manager Jojo](https://www.youtube.com/@ManagerJojo/shorts) | 8K | 75% | 40K | 5K | 2K | Clips |
| 25 | [Comic Casual](https://www.youtube.com/@ComicCasualVideos/shorts) | 40K | 40% | 33K | 13K | 13K | Comic explainers |
| 26 | [Manga Mythos](https://www.youtube.com/@MangaMytho/shorts) | <1K | 94% | 31K | 18K | 18K | Lore (new channel, 18K median with 480 subs) |
| 27 | [Sir Censorious](https://www.youtube.com/@SirCensorious/shorts) | 8K | 21% | 29K | 6K | 6K | Analysis |
| 28 | [ACTION SCENE COMMENTARY RECAP](https://www.youtube.com/@ACTIONSCENECOMMENTARYRECAP/shorts) | 5K | 48% | 27K | 3K | 3K | Scene recap with commentary |

Twelve smaller channels are in the CSV. Two one-off hits worth knowing:
- **Bunaye**: "I Re-Animated Invincible's Worst Animation…", 15.7M views, 594K likes. It's an art re-draw and can't be copied with real footage.
- **PRIME Takeaway**: Season 4 scene recaps.

## 2. What actually gets views

Median views of the Invincible Shorts we found, by title type (1,261 Shorts; 404 didn't fit a type):

| Format | Shorts | Median | Mean | Shorts over 1M |
|---|---|---|---|---|
| Compilation "Ranking the best edits/memes PART N" | 193 | 86K | 821K | 35 |
| Season 4 reveal / news | 39 | 34K | 113K | 0 |
| **Lore Q&A** (why / how / who is / explained / weakness / strongest / death) | 143 | 23K | **449K** | 18 |
| Scene clip + hook caption ("the X situation…", parallels) | 52 | 22K | 278K | 3 |
| Fan edit / AMV | 217 | 11K | 54K | 2 |
| Versus / "could X beat Y" | 213 | 5K | 89K | 7 |

What this means:
1. **Edit and meme compilations** have the most views, but they are other people's edits re-uploaded.
   They break our "real footage + our own work" idea and risk YouTube's reused-content rule.
   **Not for us.**
2. **Lore Q&A is the best format we can actually make.** Tsaava's top 10 are all of this type,
   2.2M–8.1M each, with 30–42 s of voiceover over **comic panels**. Titles ask a question or
   promise a secret: "Atom Eve is Immortal", "Only Way To Kill Atom Eve", "Why do all Viltrumites
   wear a mustache?", "Main Weaknesses of Viltrumites", "Most Brutal Death in Invincible", "Omni Man
   gets humbled by Allen". Like/view ratio is about 6% (very high).
3. **Timing with the show matters.** The 2026 hits (Dylan Stark 4.0M, SethSparta 4.8M, SUPER COMICS
   848K, Animation Nation 1.7M) were all uploaded **March–May 2026, while Season 4 aired**.
   Plan a burst of Shorts around every new episode, trailer or announcement.
4. **"Comic tells you what's coming" is the top hook** during a season: "We finally see Omni-Man's
   father", "How the Scourge Virus killed Viltrumites", variant backstories ("because Amazon won't").
5. **Versus/power-scaling** has many uploads but a low median (5K). It works only with a sharp,
   specific matchup (Captain Brit vs Thragg's punch, 1.6M) and a clear answer.
6. **Length**: the best voiced Shorts are 30–45 s. Explainers by known faces run up to 110–170 s.
   Clip-only Shorts are 10–16 s.

## 3. How the winners look on screen (contact sheets)

- **Tsaava**: full-screen comic panels, slow zoom/pan across a page. White subtitles, 2–4 words,
  centred low. Opens with the title phrase on screen ("DID YOU KNOW THAT ATOM EVE…").
- **SUPER COMICS**: show stills and short clips, one **big yellow word** at a time in the centre.
- **Animation Nation**: show clips with arrows pointing at small characters, a cross-franchise
  image (One-Punch Man), a watermark at the bottom.
- **Sarcastic Chorus**: show footage, bold subtitles with key words in a second colour.
- **Dylan Stark**: split screen, show footage on top and face cam below (we don't do face cam).

## 4. Long videos to mine for Short ideas

Each long video holds 5–15 Short-sized facts. Full list in `data/invincible_long_videos.csv`.

| Views | Channel | Video |
|---|---|---|
| 5.3M | Key Issues | [Invincible (Mark Grayson) Comic History Explained](https://www.youtube.com/watch?v=CYurQUQwNtk) |
| 5.0M | Schaffrillas Productions | [How Invincible Crafted the Perfect Twist Villain](https://www.youtube.com/watch?v=YPq_pD7Nvow) |
| 4.1M | Wallace | [Why It Sucks to Be Born as a Viltrumite](https://www.youtube.com/watch?v=klU0-ZoEi0k) |
| 3.9M | Turtle Quirk | [All 27 INVINCIBLE Variants Explained](https://www.youtube.com/watch?v=208OUPBMEFc) |
| 3.5M | Uniquenameosaurus | [The Biggest Difference Between the Show and Comic](https://www.youtube.com/watch?v=z_c_R7zOnXc) |
| 3.1M | Wallace | [Your Life as Every Viltrumite Rank](https://www.youtube.com/watch?v=n6c6jvYlI9M) |
| 2.8M | Comics Explained | [Invincible Vol 1 to the Viltrumite War, Full Story](https://www.youtube.com/watch?v=6rlqSOLlvQo) (5.4 h) |
| 2.7M | Key Issues | [Battle Beast Comic History Explained](https://www.youtube.com/watch?v=vywH0abATGk) |
| 2.6M | Hundred and Hundred Comics | [How Strong is Emperor Invincible?](https://www.youtube.com/watch?v=qU3dmLqJYxE) |
| 2.5M | OhHeckItsTristan | [the entire history of Invincible i guess](https://www.youtube.com/watch?v=j-7OlHJvSGk) |
| 2.5M | Anime Balls Deep | [Can Emperor Mark Beat Every Viltrumite?](https://www.youtube.com/watch?v=yVJVNykoCVc) |
| 2.5M | Cj Dachamp | [The Trial of Thragg: Viltrum's Final Boss](https://www.youtube.com/watch?v=IeVHsPsNYMA) |
| 2.3M | Chuck | [How Strong Is Invincible?](https://www.youtube.com/watch?v=UKwY5oy9lcY) |
| 1.7M | just lance and corbin | [WHY is Invincible so different than its COMICS??](https://www.youtube.com/watch?v=UGJRJ6NvcAQ) |
| 1.6M | Hundred and Hundred Comics | [How Strong is Thragg?](https://www.youtube.com/watch?v=YNX2y9avrnM) |
| 1.6M | DammyTave | [Every Mark Variant in the Invincible War Explained](https://www.youtube.com/watch?v=smUrdC49Dpw) |
| 1.4M | Bays Talks | [Ranking Heroes by Their Chances of Beating Thragg](https://www.youtube.com/watch?v=l2IB4csHjSA) |
| 1.2M | Turtle Quirk | [The 8 Strongest Non-Viltrumites Ranked](https://www.youtube.com/watch?v=A4BYBJig0Zo) |
| 1.1M | Hundred and Hundred Comics | [The Final Battle of Invincible Explained (Mark vs Thragg)](https://www.youtube.com/watch?v=qk4pE_0C5lA) |
| 1.0M | Sir Censorious | [Invincible's Power Consistency Problem](https://www.youtube.com/watch?v=D7u3lv8CaCk) |

The most-viewed fight-clip uploads (Alpenglow Visions "Invincible vs Conquest full fight" 7.8M,
Daryl Dixon episode clips 1–2M) show which **scenes** people search for: Mark vs Conquest,
Thragg vs Battle Beast/Omni-Man/Thaedus, young Nolan vs his parents, Mark vs Anissa.

## 5. Proposed signature formats (real show footage + comic panels)

Proposals for the user to choose from. Not rules yet.

1. **Show vs Comic**: split screen, the show scene on top and the same moment in the comic below.
   The narration says what changed and why it matters. Every Short uses both kinds of material,
   which the big channels don't do in Shorts. Strong for "Biggest difference" topics (3.5M long video).
2. **What the comic reveals next**: open on a show scene (hook), then cut to the comic panels that
   answer it ("In the comic, this is how Thragg dies"). This is Tsaava's proven lore Q&A, with show
   footage added for the hook. Highest expected views.
3. **Fight breakdown**: our MMA breakdown engine applied to show fights (freeze frame, slow-mo,
   2–3 earlier pattern episodes, e.g. "every time Mark loses to a Viltrumite"). Search demand
   for these fights is proven by the clip uploads above. Hardly anyone does real analysis of them.
4. **Season-drop bursts**: 3–5 Shorts within 48 hours of each new episode or trailer
   ("we finally see…", "comic readers know what this means").

Style to match the winners: 30–45 s, voiceover from the first frame, title phrase on screen in the
first second, short punchy subtitles with key words highlighted, full-screen 9:16 footage and panels,
slow pan over comic pages.

## 6. Risks to keep in mind

- **Content ID**: Amazon (show footage) and Image/Skybound (comics). Short show clips (≤3.5 s,
  zoomed) mixed with comic panels and our own narration are the safest mix. Pure clip reposts
  (Daryl Dixon, Alpenglow) are exactly what gets claimed.
- **Reused content**: don't re-upload other creators' edits or memes, however many views they get.
- **Tsaava's latest median is only 22K**: lore Shorts peak when the show is on air.
  Between seasons, comic-only lore still needs strong hooks.
