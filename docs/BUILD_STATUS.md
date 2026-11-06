# Python / R1 handoff — 2026-11-07

Branch: `codex/r1-dana-v`. Existing unrelated changes to `.claude/settings.json` and `CLAUDE.md` were not included.

## Requested work

| Item | Result |
|---|---|
| Plan in repo | Verified all twelve original `docs/plan/` documents were already on remote main. Ten match the supplied plan zip; intelligence and decisions preserve later updates. Added `docs/plan/SUMMARY.md`. |
| Dana V available to teammate | Added a working copy at `data/samples/dana-v.pdf`, with publisher URL, hash and ownership notice. Original `designs/` files were not accessed or modified by this build. |
| Sharing and work split | User confirmed sharing and Danial R1/R2, Leevi R3/R4. No invitations or messages sent. Leevi's own clone access was not impersonated or independently tested. |
| Language | Python 3.12, with PyMuPDF, Pydantic v2 and Typer; pinned installation available through pip or uv. |
| Finding format | `src/engine/model.py` and `docs/FINDING_FORMAT.md`: edition, clause, source grade, verdict, arithmetic, evidence page/bbox/frame, assumptions, confidence. |
| README and layout | Setup and one-command demo documented. App, samples, reviewed extracted data, golden expectations and docs have separate folders. |
| R1 formula | `docs/R1.md` and primary text reference `SOLAS-R1` in `rules/SOURCES.md`. |
| Extraction | Eight WT frames, LPP and spacing saved in `data/extracted/dana-v.json`, with exact quotes, hash, bboxes and calibrated raw frames. |
| Visual check | Independently rendered title-block and profile crops inspected by Codex; golden fixture and `docs/ACCURACY.md` record the result. **Human marine-engineer review remains open.** |
| R1 and tests | Explicit benchmark: Dana frame 102 → 6.20 m, PASS with 0.17 m low-margin warning. Frame 101 → 6.80 m, FAIL by 0.43 m. Missing inputs and unconfirmed basis → NOT_EVALUABLE. |
| Overlay | Offline HTML and standalone SVG, full profile plus bow detail. Hypothetical result is labelled; source PDF is unchanged. Desktop and 390 px mobile layouts inspected. |
| Working-step commits | Shared contract/sample → extraction/golden → R1/tests → offline CLI/report/README. No application code for Leevi's R3/R4 stream was added. |

## Verification

- Full suite: **81 passed**, 5 upstream PyMuPDF SWIG deprecation warnings on Python 3.12 (not suppressed).
- Fresh local clone of the committed branch and an empty Python 3.12 environment: installed only `requirements.txt`, ran the demo and full suite, and checked dependency consistency. No Codex/Claude configuration or API key is needed.
- Source working-sample SHA-256 checked; real extraction tests verify it is byte-identical after reading/reporting.
- `git diff --check` and Python compilation passed.
- Browser: PASS and hypothetical FAIL overlays reviewed, including mobile. The local preview server logged a missing default favicon (404); report content and all embedded images rendered. No external report assets are required.
- Generated reports, browser screenshots and temporary artifacts are in ignored `work/`; they are not committed.

## Run

```sh
.venv/bin/python -m src.app demo
```

Open `work/demo/report.html`. For the failure case:

```sh
.venv/bin/python -m src.app demo --what-if-frame 101 --output-dir work/frame-101
```

Expected exit codes: PASS 0, FAIL 1, NOT_EVALUABLE/input error 2.

## Limits to carry forward

This is a conditional R1 position benchmark, not a statutory compliance certificate or full structural review. Dana-specific extraction uses profile WT labels, not a complete steel/watertightness check. Applicability, statutory L, FP datum, bow correction and governing current edition need engineering confirmation. R2, R3 and R4 remain to build. The full ShipModel schema is not frozen; only Finding v1 is established. The included PDF is for the private team repo at the owner's request; public distribution and PyMuPDF licensing need separate consideration.
