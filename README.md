# LENGUAYUDA

**Context is the best helper.**

Lenguayuda is a local-first, CEFR-aligned language acquisition companion built with Python, FastAPI, SQLite, and local Ollama inference. It bridges a learner's native language and English into a target language (currently **German (`DE`)**) through cross-linguistic word-order alignment, case explanations, adaptive AI tutor personas, and low-anxiety pacing.

---

## Disclaimer

> **Study-Aid & Accessibility Notice:** Lenguayuda is a self-directed study and context helper—it is **not** meant to fully replace formal language classes, live instruction, or accredited CEFR examination bodies. Formal CEFR certification can only be granted by recognized testing institutions. Lenguayuda is built as a practical, zero-subscription aid for learners who want structured contextual scaffolding or cannot readily afford formal language courses.

---

## Key Features

- **Cross-Linguistic Context Helper:** Displays natural equivalents, word-for-word target-aligned slot order ("jumbled bridge"), and case alignment tables (e.g., German *Nominativ* / *Akkusativ* mapped against Tagalog *ang* / *ng* markers and English roles)[cite: 12].
- **Scaffolded Wave Progression (`Word → Phrase → Sentence`):** Dynamically generates prompts via `/api/next-prompt` in three-step pedagogical waves—introducing single words with articles first, then functional chunks (*Redemittel*), and then full sentences incorporating previously introduced items[cite: 11, 15].
- **Adaptive Tutor Routing:** Dynamically selects between three local tutor roles (`APPLIED_LINGUIST`, `CIA_FSI_SPECIALIST`, and `EDU_PSYCHOLOGIST`) and adjusts model temperature based on pacing settings, dyslexia spacing mode, and recent accuracy streaks[cite: 1, 6].
- **Low-Anxiety, Anti-Gamified UX:**
  - No streak penalties or artificial countdown pressure.
  - Built-in **Stop** safety valve that unlocks after 5 incorrect attempts within a 3-minute rolling window so learners can pause guilt-free and resume later.
  - Optional **Dyslexia spacing** mode and quick German diacritic insertion (`ä`, `ö`, `ü`, `ß`, `Ä`, `Ö`, `Ü`) alongside keyboard approximations (`ae`, `oe`, `ue`, `ss`)[cite: 12].
- **Local-First & Offline-Capable:** Runs entirely on localhost using SQLite (`lg_db/lenguayuda.db`) and Ollama (`gemma4:latest` by default) with zero cloud API keys or subscriptions[cite: 3, 4].

---

## Architecture Overview

```text
lenguayuda/
├── lg_api/
│   ├── app.py              # FastAPI endpoints (/api/health, /api/state, /api/evaluate, /api/next-prompt)
│   ├── lg_db_client.py     # SQLite connection, syllabus queries, proficiency progression, error logging
│   ├── lg_evaluator.py     # Prompt construction, Ollama JSON calls, dynamic wave generator
│   └── lg_router.py        # Adaptive role & temperature routing engine
├── lg_db/
│   ├── lg_init.sql         # Relational schema & constraints (PRAGMA foreign_keys = ON)
│   └── lg_init.py          # Idempotent database initializer and baseline seed script
├── lg_ui/
│   ├── index.html          # Single-page practice interface & accessible dialogs
│   ├── index_styles.css    # High-contrast, low-glare UI stylesheet
│   ├── index_main.js       # Event wiring, diacritic insertion, spacing toggles, language switcher
│   ├── index_eval.js       # Evaluation state machine, dynamic prompt fetching, error log rendering
│   ├── index_dialogs.js    # Verdict, explainer, proficiency approximation, and pause dialogs
│   └── index_stopwatch.js  # Non-intrusive SVG donut latency indicator
├── tests/
│   └── test_stage3_core.py # Core DB constraint, routing, and error-logging verification
├── requirements.txt
├── .gitignore
├── LICENSE
└── README.md