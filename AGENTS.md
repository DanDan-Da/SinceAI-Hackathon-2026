Codex has no designs/ guard hook; never write to designs/ and never run commands that target it.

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
   the verification status marked (primary text / reputable secondary / unverified).
6. Applicability first: every rule declares when it applies (ship type, length, GT, voyage). Results are
   PASS / FAIL / WARN (low margin) / NOT_APPLICABLE / NOT_EVALUABLE (missing data), never a silent pass.
7. Submission deadline: **Sun 8 Nov 2026, 10:00 EET** in sinceai.app (name, tagline, description, tech,
   repo link, YouTube demo, source .zip, IP terms). Protect the critical path in `docs/plan/07_execution_roadmap.md`.

## Engineering conventions
- Python 3.12, Pydantic v2 models, Typer CLI, pytest. TDD (superpowers:test-driven-development).
- Golden-file tests on the real sample drawings: extracted facts are checked against hand-verified values.
- Use the existing `src/` layout (see AGENTS.md). It maps onto the plan's modules like this:
  `src/extract/` = ingest (PDF → primitives) + extractors (+ LLM quote-or-reject extraction) ·
  `src/engine/` = ShipModel types (`src/engine/model.py`) + rules (one file per rule in `src/engine/rules/`) ·
  `src/explain/` = optional LLM explainer · `src/app/` = Typer CLI + HTML/SVG report. Clause sources go in `rules/SOURCES.md`.
  The ShipModel schema is frozen after Phase 1; changing it needs a note in `docs/plan/DECISIONS.md`.
- Where docs/plan says `plimsoll/ingest`, `model/`, `rules/` or `report/`, read it as the mapping above.
- Keep large PDFs out of the context window: extract to JSON in `work/`, then read the JSON.
- Use Context7 for current library docs (PyMuPDF, Pydantic, Shapely, Typer, pytest) instead of guessing APIs.
