# 10 · Implementation-ready plan (task cards for Claude Code)

**Approved 2026-11-06.** Owners: **D** = Danial (drawing stream: T5–T7, T9–T13, T17, T20–T21), **L** = Leevi (documents + report stream: T14–T16, T22, T24–T25); T1–T4, T8, T18–T19 and T26 are done together. After approval, feed this file to `superpowers:writing-plans`, then execute with
`superpowers:subagent-driven-development` (TDD on every card). Each card is self-contained so it can be handed to a subagent.

Conventions: every card writes failing tests first, then the code; "Done" means `pytest -q` is green plus the card's acceptance
check, verified with `superpowers:verification-before-completion`.

| Card | Title | Depends | Stream | Acceptance (verifiable) |
|---|---|---|---|---|
| T1 | Package skeleton: `pyproject.toml`, `plimsoll/cli.py` (Typer: `ingest`, `check`, `report`), ruff, pytest | – | serial | `plimsoll --help` lists 3 commands; CI-style `pytest -q` runs |
| T2 | Pydantic types (doc 05): Provenance, Fact, FrameSystem, Bulkhead, Deck, Room, Escape, ShipModel, Assumption, Result, Rule protocol; JSON-schema export | T1 | serial | Round-trip tests; `plimsoll schema` writes `work/schema.json`; **schema frozen** (logged in DECISIONS.md) |
| T3 | Ingest: copy original → `work/<sha8>/`, record sha256, dump words/spans/drawings (with `layer`)/OCGs to `primitives.json` | T2 | serial | For Dana V: 93 OCGs, ≥ 1,400 words, drawings with the `Door_WT` layer present; the original's sha256 is unchanged after the run |
| T4 | Golden harness + `tests/golden/dana_v.yaml` (WT frames 4,28,43,60,66,78,90,102; LPP 67.40; frame 0.60; berths 18/10; POB 38) and `perseus.yaml` (values in doc 01 §3) | T2 | serial | Harness loads YAML; tests are marked xfail until the extractors exist |
| T5 | View detection + frame calibration: cluster numeric words into rows, least-squares x→frame per row, residual check, attach to the nearest view title | T3 | A | Dana V profile row: 11.339 ± 0.002 pt/frame, residual < 0.01; 7 rows found; a residual > 0.05 → NOT_EVALUABLE |
| T6 | WT bulkhead extractor: `WT`/`W.T.` labels (layer-map regex) under the profile → frames; cross-check vertical `Steel_*` strokes within ±0.5 frame; classify collision (most forward) / aft peak (most aft) | T5 | A | The golden WT frames match exactly; confidence 1.0 when the stroke agrees |
| T7 | Rooms/berths: text lines `\d PERS.` → berth counts; room-name + `NN m 2` area pairing by proximity; title-block "ACCOMMODATION FOR N PERSONS", the cabin breakdown, and the class notation `SP\d+` | T3 | A | 18 single, 10 double, POB 38, SP38; the cabin breakdown parsed (6+10 shelter, 12 fo'c'sle) |
| T8 | Rule engine: registry, applicability gate, status logic incl. WARN for margin < threshold, NOT_EVALUABLE on missing facts, evidence required (assert) | T2 | B | Engine refuses a Result with no evidence; tests for all 5 statuses with fixture models |
| T9 | **R1** SOLAS II-1/12.1: d = x_FP − x_collision; window [min(0.05L,10), max(0.08L, 0.05L+3)]; assumptions A1/A2; `envelope()` returns the band in model metres; bulbous-bow note (clause 12.2) as an assumption | T8 | B | Fixture Dana V: d = 6.20, window [3.37, 6.37], PASS/WARN with margin 0.17; fr 101 → FAIL 6.80 > 6.37; L missing → NOT_EVALUABLE |
| T10 | **R2** accommodation consistency (drawn berths vs title block vs SPxx) | T8 | B | Dana V PASS; a fixture with 37 berths → FAIL citing both sources |
| T11 | What-if: `--what-if bulkhead.collision.frame=101`; the model is copied, the change is recorded as an Assumption(kind="hypothetical"), and the report is banner-labelled | T9 | B | The report contains "HYPOTHETICAL"; originals untouched |
| T12 | Report: render the page to PNG (zoomable tiles optional), SVG overlay layer, model-metre → page-pt transform from the calibration, draw envelopes and element outlines | T2 (fixtures), T5 | C | Envelope band x-range = frames 101.72–106.72 on the Dana V profile (the window converted to frames); a visual snapshot is saved |
| T13 | Finding card + list (Jinja2, single self-contained HTML, no external requests) | T12 | C | The HTML opens offline; each finding shows clause, measured, limit, arithmetic, assumptions, page and bbox |
| T14 | PERSEUS parsers: spec facts (§1.6, 1.7, 1.9, 5.6) via regex with quotes; weight summary p.99; liferaft line (weights 3.3); KN tables pp.95/97/98; hydrostatics pp.88–92; GA p.72 crop OCR | T3 | D | Golden PERSEUS facts match; every fact has a verbatim quote and a page |
| T15 | **R3** cross-document conflicts: same-quantity facts from ≥ 2 docs that disagree → a finding listing all values and the precedence clause (spec §1.1) | T8, T14 | D | ≥ 4 conflicts: POB, crew, liferaft outfit, speed (and LBP vs LWL flagged as "different quantities, check") |
| T16 | **R4** IS Code 2008 A/2.2–2.3: GZ(φ) = KN(φ, T) − KG·sin φ at the displacement's draft (interpolated); areas by Simpson; criteria checks; if KG unknown, solve the max KG per criterion | T14 | D | Unit tests on an analytic GZ; PERSEUS gives either a verdict with KG provenance or a max-KG table, NOT_EVALUABLE |
| T17 | **R5/R6** machinery-space and aft-peak bulkhead presence, using room labels (PROPULSION/GENERATOR/ENGINE) between WT frames on the tank-top view | T6, T7 | A/B | Dana V PASS with frames cited; clause sub-paragraphs filled from `rules/SOURCES.md`, else source_grade="unverified" |
| T18 | Integration: `plimsoll check <ga> [--spec <pdf>] --out work/report.html --json work/findings.json` | T6,T7,T9,T10,T13 | serial | One command reproduces the checkpoint-1 results end-to-end |
| T19 | `--fail-on FAIL` exit code; findings.json schema-valid | T18 | serial | The exit code is non-zero on a what-if FAIL |
| T20 | What-if slider in HTML: recompute R1 in JS from embedded model numbers (the same formula, tested against Python outputs for frames 95–110) | T12 | C | The JS and Python results are identical for all 16 frames (test via a node script or a pytest-embedded comparison) |
| T21 | Visual identity (frontend-design skill): navy/sea-green/red/amber, monospace numerals, Plimsoll-disc logo (SVG, original) | T13 | C | Visual check; WCAG contrast OK on text |
| T22 | GZ chart SVG with the criteria regions | T16 | C/D | Chart axes and labels correct; values match R4 |
| T23 | LLM explainer (optional): one `Explainer` interface, Claude API or Aitta; cached; quote-or-reject for extraction; `--no-llm` default | T18 | B | Tests run with no network; explanations never change a status |
| T24 | Accuracy: `docs/ACCURACY.md` generated from the golden tests (value, extracted, source page, delta) | T18 | serial | All golden facts within tolerance |
| T25 | Docs: README (quick start, Docker, CI gate, offline/LLM, licences, AI disclosure), DEPLOYMENT.md, ARCHITECTURE.md (the diagrams from doc 05), `rules/SOURCES.md` | T18 | serial | A clean clone → fetch → docker run → report succeeds |
| T26 | Demo video (doc 08), YouTube upload, source .zip, sinceai.app form | T25 | serial | Submission confirmation by Sun 09:30 |

## Checkpoint gates (stop and verify before continuing)
- **G0** (after T4): schema frozen, golden files written, hook active.
- **G1** (Sat 13:00): R1 + R2 on Dana V, R3 on PERSEUS, all golden green.
- **G2** (Sat 18:00, MVP freeze): a single command produces the full report for both documents; code review done.
- **G3** (Sun 00:30): ACCURACY.md complete; every Result has evidence; what-if FAIL tests pass.
- **G4** (Sun 08:00): docs + Docker verified on a clean clone.
- **G5** (Sun 09:30): submitted.
