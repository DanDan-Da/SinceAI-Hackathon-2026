# 07 · Execution roadmap

Times are EET. Team of 2 (Danial = drawing stream A+C, Leevi = documents stream D + report), each driving their own Claude Code session in their own git worktree/branch. Stream B (rule engine) is shared: Danial builds R1/R2, Leevi builds R3/R4. Use the Meyer Q&A at Joki (Sat 09:00–12:00, 14:30–18:00) for one check-in each window: ① 10:00 show the R1 envelope and ask whether margin warnings are useful; ② 15:00 show the MVP report.
**Hard stop: submit by Sun 09:30 (30 min buffer before the 10:00 close).**

## MVP rule set (ordered by build priority)
| ID | Rule | Data | Expected real result | Priority |
|---|---|---|---|---|
| **R1** | SOLAS II-1/12.1 collision bulkhead position window | Dana V vectors | PASS, **low margin** ≈ 0.17 m (assumptions A1 FP = frame 112.33, A2 L = LPP) | **Critical path** |
| **R2** | Accommodation consistency: drawn berths = title-block POB = class notation SPxx | Dana V text | PASS (18×1 + 10×2 = 38 = SP38) | Must |
| **R3** | Cross-document conflicts (POB, liferafts, speed, LBP), with the spec-precedence clause | PERSEUS text | **Real conflicts found** (crew 2 vs 4; persons "8 pax. total" vs 4+8; rafts 2×15 vs 4×6; 16 vs 12 kn). LBP 18.65 vs LWL 17.40 = different quantities, listed as "check", not a conflict | Must |
| **R4** | IS Code 2008 Part A 2.2–2.3 intact stability from the document's KN tables | PERSEUS tables (+ KG) | Computed. If KG is not derivable, report the **max allowable KG** curve (NOT_EVALUABLE for pass/fail) | Must |
| **R5** | Machinery-space bulkheads fore and aft of the engine room (SOLAS II-1/12, paragraph to verify) | Dana V vectors + room labels | Expected PASS | Should |
| **R6** | Aft peak bulkhead present (SOLAS II-1/12, paragraph to verify) | Dana V vectors | Expected PASS (WT at fr 4) | Should |
| **R7** | Two means of escape from machinery spaces (SOLAS II-2/13) | Dana V stairs layer + ESC labels | Probably PASS; NOT_EVALUABLE if the geometry is ambiguous | Could |
| S1 | R1 on 9281 via OCR of the frame digits | 9281 | stretch | Stretch |
| S2 | Applicability demo: SOLAS III/31 liferaft capacity on PERSEUS → NOT_APPLICABLE (< 500 GT / voyage) with reason | PERSEUS | stretch | Stretch |
| S3 | Rule-compiler example (LLM drafts a typed rule from clause text → human approves) | text | stretch | Stretch |

## Phases
### Phase 0 · Approval & kick-off (Fri 23:00–23:30)
- Approve the plan. Fill the ❓ items (team, Field Guide/IP terms). Run the hook check on a laptop (`docs/SETUP.md`).
- Run `superpowers:writing-plans` on `10_implementation_plan.md` → `docs/plan/EXEC_PLAN.md`.
- **Accept:** repo opens in Claude Code, hook blocks a test write, `verify_designs.sh` OK.

### Phase 1 · Foundation (Fri 23:30–Sat 02:00) · serial · CRITICAL PATH
1. `pyproject.toml`, package skeleton, Typer CLI `plimsoll check`, ruff, pytest. (T1)
2. Pydantic types from doc 05; `Result`/`Provenance` JSON schema export. **Freeze.** (T2)
3. Ingest: copy-to-work + sha256, PyMuPDF primitives dump to `work/<doc>/primitives.json`. (T3)
4. Golden harness: `tests/golden/dana_v.yaml` with hand-verified values (frames of the WT labels, LPP, berths). (T4)
- **Accept:** `plimsoll ingest designs/23007…pdf` writes primitives.json; the schema test passes; golden file exists.
- **Risk/fallback:** PyMuPDF API surprises → Context7; worst case, hard-code the profile view bbox for Dana V.

### Phase 2 · Core innovation (Sat 08:00–13:00) · parallel streams A/B/C/D
- **A:** view detection + frame calibration (T5), WT bulkhead extractor (T6), berths/rooms (T7).
- **B:** rule engine + applicability (T8), R1 (T9), R2 (T10), what-if parameter injection (T11).
- **C:** page render + SVG overlay + envelope drawing (T12), finding card (T13).
- **D:** PERSEUS parsers: spec facts, weight summary, KN/hydrostatics tables (T14); GA p.72 is an embedded image, so run tesseract
  on the "MAIN CHARACTERISTICS" crop (fallback: a hand-verified fact with `user_input` provenance, labelled as such); R3 (T15).
- **Checkpoint 1 (13:00):** `plimsoll check dana_v` → R1 PASS (margin 0.17 m), R2 PASS, with correct evidence bboxes;
  `plimsoll check perseus` → R3 lists ≥ 4 conflicts. All golden tests green.

### Phase 3 · Working MVP (Sat 13:00–18:00)
- R4 IS Code stability (T16), R5/R6 (T17), integration of A→B→C (T18), findings.json + `--fail-on` (T19).
- **Checkpoint 2 (18:00) = MVP FREEZE:** one command produces report.html for Dana V and PERSEUS. Code review requested.
  *After this point no new rules; only R7/S1–S3 if Phase 4 finishes early.*

### Phase 4 · Experience & polish (Sat 18:00–22:00)
- Ingest panel ("what Plimsoll understood"), what-if slider (T20), visual identity (T21), GZ chart (T22), LLM explainer with cache + `--no-llm` (T23).
- **Accept:** the slider at fr 101 turns R1 red with correct arithmetic; the report opens offline in Chrome/Firefox; no console errors.

### Phase 5 · Testing & accuracy (Sat 22:00–Sun 00:30)
- Full suite; what-if FAIL fixtures for every rule; `docs/ACCURACY.md` (each extracted number vs a hand-checked value and its source page) (T24).
- **Accept:** 100 % of golden facts match within tolerance (frames ±0.05, lengths ±0.01 m); every Result has ≥ 1 evidence pointer.

### Phase 6 · Deployment & docs (Sun 06:30–08:00)
- Dockerfile, README (quick start, deploy, CI gate, offline/LLM modes, licences, AI disclosure), ARCHITECTURE.md, rules/SOURCES.md complete (T25).
- **Accept:** a clean clone + `docker run` reproduces the report (designs fetched with `scripts/fetch_designs.sh`).

### Phase 7 · Winning demo (Sun 08:00–09:30)
- Record a **≤ 2:00** video per doc 08 (T26), upload to YouTube (unlisted is fine), make the source .zip, fill the sinceai.app form, accept the IP terms.
- **Accept:** submission confirmation received by **09:30**.

## Critical path
T1 → T2 → T3 → T5 → T6 → T9 → T12 → T18 → T26. Everything else can slip or be cut.

## Cut list (in this order, if behind schedule)
R7 → S1–S3 → LLM explainer (keep deterministic text) → R5/R6 → GZ chart styling → what-if slider (replace it with two pre-rendered
reports: as-designed vs. modified copy). **Never cut:** R1 with evidence overlay, R3 conflicts, tests, README deploy section, video.
