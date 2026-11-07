# CLAUDE.md: Plimsoll (Meyer Turku compliance challenge)

Read this first in every session. The approved plan lives in `docs/plan/` (start at `docs/plan/00_INDEX.md`).
**Status: APPROVED 2026-11-06 23:12 (R1–R4 core, R5–R7 only if time). Build in the GitHub repo DanDan-Da/SinceAI-Hackathon-2026. Team: Danial + Leevi.**

## Hard rules
1. `designs/` is read-only. Never write, edit, move or delete anything there; a PreToolUse hook enforces it
   (`.claude/hooks/guard_designs.py`). Work on copies in `work/`. Verify originals: `scripts/verify_designs.sh`.
2. No Blender, ever (Meyer: it damages their designs). Read-only libraries only.
3. The rule engine is deterministic and typed. The LLM may only (a) extract facts from text, and every fact
   must carry a verbatim quote that is string-matched against the source ("quote-or-reject"), and (b) explain
   findings in plain language. The LLM never decides pass/fail.
4. Every finding carries: rule ID, clause reference, source document, page, bbox/frame, measured value,
   limit, arithmetic, assumptions, and confidence. No evidence pointer means no finding.
5. Never invent rule text. A clause is only encoded if its source is listed in `rules/SOURCES.md`, with
   the verification status marked (primary text / reputable secondary / unverified). The rule loader enforces this:
   a rule file must name `source_ids` that exist in the register, or it is rejected.
6. Applicability first: every rule declares when it applies (ship type, length, GT, voyage). Results are
   PASS / FAIL / WARN (low margin) / NOT_APPLICABLE / NOT_EVALUABLE (missing data), never a silent pass.
   An unknown input with a plausible range gives NOT_EVALUABLE plus a `conditional` (DEPENDS_ON x, with the exact threshold).
7. Submission deadline: **Sun 8 Nov 2026, 10:00 EET** in sinceai.app (name, tagline, description, tech,
   repo link, YouTube demo, source .zip, IP terms). Protect the critical path in `docs/plan/07_execution_roadmap.md`.

## Engineering conventions
- Python 3.12, Pydantic v2 models, Typer CLI, pytest. TDD (superpowers:test-driven-development).
- Golden-file tests on the real sample drawings: extracted facts are checked against hand-verified values.
- Use the existing `src/` layout (see AGENTS.md). It maps onto the plan's modules like this:
  `src/extract/` = ingest (PDF → primitives) + extractors (+ LLM quote-or-reject extraction) ·
  `src/engine/` = Finding contract (`model.py`) + the rules-as-data engine (`expr.py` safe evaluator, `ship.py`, `loader.py`, `engine.py`). **Rules are YAML files in `rules/`; ships are YAML files in `ships/`** (engine knows no ship, clause or frame number). `src/engine/rules/r1.py`, `r2.py` are the audited Python oracles the YAML rules are tested against ·
  `src/explain/` = optional LLM explainer · `src/app/` = Typer CLI + HTML/SVG report. Clause sources go in `rules/SOURCES.md`.
  The ShipModel schema is frozen after Phase 1; changing it needs a note in `docs/plan/DECISIONS.md`.
- Where docs/plan says `plimsoll/ingest`, `model/`, `rules/` or `report/`, read it as the mapping above.
- Keep large PDFs out of the context window: extract to JSON in `work/`, then read the JSON.
- Use Context7 for current library docs (PyMuPDF, Pydantic, Shapely, Typer, pytest) instead of guessing APIs.

## Useful facts (verified during planning, see docs/plan/01_challenge_intelligence.md)
- Dana V GA (`designs/23007-...pdf`): AutoCAD vector, 93 CAD layers (Door_WT, Lifesaving, Stairs-railing,
  Frameline, Steel_1-4, Text_GA_ENGLISH ...), 1:150, frame 0.6 m = 11.339 pt. WT bulkheads at frames
  4, 28, 43, 60, 66, 78, 90, 102. LPP 67.40 m. 38 persons (18×1 + 10×2 berths).
- 9281 GA: AutoCAD vector, 218 layers, 178 words, frame numbers are vector glyphs (needs OCR), "W.T." labels.
- GO SARS GA: vector only, 0 text words, no layers (needs OCR; lowest priority).
- PERSEUS 6790.4: 148-page spec plus GA, hydrostatics and KN tables, weight estimate (text extractable).
- NOAA 30507: 1990 SWATH concept study, scanned with an OCR layer.

## Knowledge base (Obsidian)
Condensed project memory lives in the Obsidian vault folder
`/Users/dan/Library/CloudStorage/GoogleDrive-mohsenimojib@gmail.com/My Drive/Obsidian Notes/Meyer Solution/`
(start at `Meyer Solution - Home.md`). `docs/plan/` in this repo stays the source of truth. At every gate (G0–G5),
add an entry to `Progress Log.md` (newest on top), tick the boxes in `Task Cards.md`, and add any new decision to
`Decisions Log.md` and `docs/plan/DECISIONS.md`.
