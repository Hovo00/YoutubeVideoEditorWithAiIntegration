# Knowledge base: what we learned making videos

Lessons from real projects, grouped by topic and language. Read the matching
files **before** writing a script or voicing it. Start at `generic/rules.md`: it also holds
the rules for working with the user (answer questions, voice choice, one-off vs standing rules).

```
knowledge/
├── videos_made.md   every video/Short already made (check before suggesting topics; update when one is finished)
├── generic/            rules for every video, whatever the topic or language
│   └── rules.md
├── mma/
│   ├── breakdown_shorts.md   technique-breakdown Shorts: rules, workflow, engine
│   ├── russian/        Russian MMA channel (Azure Dmitry / Remy)
│   │   └── tts_rules.md
│   └── english/        (nothing yet)
├── football/
│   ├── breakdown_shorts.md   FORMAT #1: real-footage breakdowns (official + fan footage), rules, workflow, engine
│   ├── english/        English football channel (Azure Andrew)
│   │   └── tts_rules.md
│   └── russian/        (nothing yet)
└── superhero/          English superhero channel (Invincible Shorts first)
    ├── README.md
    ├── brand.md        Comic Capes brand
    ├── shorts_formats.md   Shorts formats, captions (always "panel" style)
    ├── invincible_shorts_research.md   channels, formats that get views, ideas
    ├── data/           raw CSVs (channels, top Shorts, long videos)
    └── english/        (nothing yet)
```

How to add to it:
- Each time the user corrects a pronunciation, a word, a name or a working
  habit, add it to the right file the same day, with a one-line reason.
- Rules that apply to everything go in `generic/`. Rules for one topic or one
  language go in its own folder.
- A new topic (boxing, tennis…) gets its own folder with `russian/` and `english/`.
