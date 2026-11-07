# Plimsoll

Plimsoll draws a rule's position window onto a ship drawing and shows the source clause, evidence and arithmetic. This slice implements **R1 (collision-bulkhead window) and R2 (accommodation consistency) on Dana V**. Python 3.12 throughout; Danial owns R1/R2 and Leevi owns R3/R4. R3 and R4 are not implemented here.

The demo runs offline from a bundled drawing and reviewed extracted facts. It needs no Claude Code, plugins, API keys, Node, or live AI service.

## Install

Install **Git** and **64-bit Python 3.12**. The current implementation is on [PR #1](https://github.com/DanDan-Da/SinceAI-Hackathon-2026/pull/1), branch `codex/r1-dana-v`; use that branch until it is merged into main.

### Windows (PowerShell or Command Prompt)

```powershell
git clone --branch codex/r1-dana-v https://github.com/DanDan-Da/SinceAI-Hackathon-2026.git
cd SinceAI-Hackathon-2026
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.app demo
```

In PowerShell, open the report with `Invoke-Item .\work\demo\report.html`, or double-click it in File Explorer. No activation script, execution-policy change, Git Bash or WSL is needed. See [Windows commands and troubleshooting](docs/WINDOWS.md) for tests, extraction and the hypothetical FAIL demo.

Windows test run: `.\.venv\Scripts\python.exe -m pytest tests -q`. The optional `.sh` maintenance scripts (for example `scripts/verify_designs.sh`) are not needed by the app; run them from **Git Bash**: `bash scripts/verify_designs.sh`.

### macOS / Linux

```sh
git clone --branch codex/r1-dana-v https://github.com/DanDan-Da/SinceAI-Hackathon-2026.git
cd SinceAI-Hackathon-2026
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

PyMuPDF, Pydantic and Typer are listed in `pyproject.toml` and pinned with their dependencies in `requirements.txt` (exported from `uv.lock`). If you already use uv, `uv sync --locked` replaces the venv/install steps. Installation needs network access; the bundled Dana V demo does not need PDF downloads.

## Run: one command

macOS/Linux examples follow. On Windows, use `.\.venv\Scripts\python.exe` in place of `.venv/bin/python`.

```sh
.venv/bin/python -m src.app demo
```

Open **`work/demo/report.html`** in a browser. The command also writes `findings.json`, `extraction.json`, a standalone `overlay.svg`, and `profile.png`. The report is self-contained and works with networking disabled.

Expected **conditional numeric result**: frame 102, distance 6.20 m, allowed interval 3.37–6.37 m, **PROVISIONAL PASS with a 0.17 m low-margin warning** (the benchmark assumptions A1–A4 are not verified facts, so the result is never shown as a final PASS).

Show the failing hypothetical design:

```sh
.venv/bin/python -m src.app demo --what-if-frame 101 --output-dir work/frame-101
```

This writes a second report labelled **HYPOTHETICAL** and exits **1**: 6.80 m exceeds 6.37 m by 0.43 m. It never changes the input drawing.

## Rules as data, ships as files

The engine (`src/engine/engine.py`) contains no ship, clause or frame number. A **rule** is a YAML file in `rules/` (clause, `source_ids` that must exist in `rules/SOURCES.md`, inputs, formulas, check); a **ship** is a YAML file in `ships/`. Every fact has a source and either a verified value, an `assumed` value, an assumed `range`, `candidates`, a computed `expr`, or `unknown`.

```sh
.venv/bin/python -m src.app check-ship --ship ships/rcrv_revJ.yaml                # R1 and R2 against rev J
.venv/bin/python -m src.app check-ship --ship ships/dana-v.yaml --scan 95:112     # every frame: PASS / FAIL / DEPENDS_ON x
.venv/bin/python -m src.app check-ship --ship ships/dana-v.yaml --set bulb_projection=0.2
```

| Outcome | Meaning |
|---|---|
| `PASS` / `FAIL` | every input is VERIFIED |
| `PROVISIONAL_PASS` / `PROVISIONAL_FAIL` | the same across the whole range of the ASSUMED inputs (ranges always shown, with "what would settle it") |
| `DEPENDS_ON` | flips inside an assumed range; the exact threshold is given ("passes only if x <= 0.34 m") |
| `NOT_EVALUABLE` | an input is unknown with no range; it is named |

Exit code 0 means a verified PASS only. **Add a rule:** copy `rules/r1_collision_bulkhead.yaml`, change the clause, inputs and expressions (only numbers, `+ - * / **`, comparisons, `and/or/not`, `min/max/abs`; anything else is rejected at load), and cite a `source_ids` entry from `SOURCES.md`. **Add a ship:** copy `ships/dana_v_illustrative.yaml`; set `frame_zero` (AP: frames increase forward; FP: a forward datum, frames increase aft), spacing, `ap_to_fp` or `fp_offset`, and each fact with its source. `ships/dana-v.yaml` is generated from the reviewed extraction (`python -m src.extract.dana_ship`); `ships/rcrv_revJ.yaml` is read by hand from the rev J general arrangement (no text layer) and records what each assumed value needs to be verified.

**Overlay.** `python -m src.app overlay --ship ships/rcrv_revJ.yaml --pdf "<GA>.pdf" --page 6 --clip 110,130,1060,590 --frames 3,4,5,6,7,8` writes `work/overlay/overlay.html`: click two known frames on the drawing, type their numbers, and the page draws the FP, the possible and certain windows and each candidate frame, with sliders for the unknown values and the frame-0 convention toggle. The page evaluates the rule's own expressions, so it holds no ship values or clause logic. The 3D `.nwd` model is not ingested: Navisworks is a closed format and an IFC export would be the route.

## What PASS means here

R1 checks only the historical SOLAS II-1/12.1 longitudinal window, under explicit benchmark assumptions: L=LPP, frame 0=AP, FP at LPP, the forwardmost WT mark is the collision bulkhead, no bow-reference adjustment, and the rule is assumed applicable. Dana V's special-purpose classification, statutory length, bow treatment and applicable edition need engineering confirmation. This is **not a vessel-compliance certificate**.

General checking does not silently accept those assumptions:

```sh
.venv/bin/python -m src.app check data/samples/dana-v.pdf
```

It returns **NOT_EVALUABLE** (exit **2**) until you explicitly choose the benchmark basis:

```sh
.venv/bin/python -m src.app check data/samples/dana-v.pdf --assume-demo-basis
```

The current extractor is Dana V-specific. It rejects missing or unreliable frame calibration rather than using canned positions. WT markers are evidence of labelled positions, not proof of watertight construction.

## Extract and test

```sh
.venv/bin/python -m src.app ingest data/samples/dana-v.pdf
.venv/bin/python -m src.app schema
.venv/bin/python -m pytest tests -q
```

The saved extraction is `data/extracted/dana-v.json`; independent expected values and visual-review notes are in `tests/golden/dana-v.json` and [docs/ACCURACY.md](docs/ACCURACY.md). The demo verifies the drawing hash against the saved extraction. Re-extraction never overwrites the committed review artifact; its default output is `work/ingest/extraction.json`.

The suite covers real Dana extraction, provenance, the conditional PASS, frame-101 FAIL, both interval endpoints, unknown applicability, missing facts, output confinement and the offline CLI. PyMuPDF's SWIG bindings currently emit upstream deprecation warnings on Python 3.12; warnings are not suppressed.

## Shared contract and layout

- [Plan index](docs/plan/00_INDEX.md) and [current build summary](docs/plan/SUMMARY.md)
- [Finding format](docs/FINDING_FORMAT.md): both rule streams return `src.engine.model.Finding`; five verdicts preserve missing data and non-applicability
- [R1 formula and assumptions](docs/R1.md), [R2 consistency spec](docs/R2.md), [rule sources](rules/SOURCES.md)
- `src/extract/`: deterministic PDF reading and extracted facts
- `src/engine/`: typed finding contract and deterministic rules
- `src/app/`: CLI and drawing reports; `src/explain/`: reserved for optional explanations
- `data/samples/`: bundled team working sample and source/ownership metadata
- `data/extracted/`: reviewed input facts; `tests/golden/`: independent expectations
- `work/`: ignored generated reports, renders and intermediate extraction
- `docs/`: plan, accuracy, contracts and build notes

Never edit originals in `designs/`. All generated writes are confined to `work/`, with symlink escapes rejected. The app renders a working PDF into PNG and SVG; it does not save or modify the PDF. No Blender is used.

## Sources, licences and AI use

The rule source register identifies a primary government reproduction and its historical edition; newer consolidated provisions and Administration exceptions have not been checked. Drawing ownership metadata is in [data/samples/SOURCES.md](data/samples/SOURCES.md). The Dana copy was included at the owner's request in the private team repo; exclude it and derived drawing images from public redistribution until rights are clarified.

PyMuPDF is AGPL/commercial dual licensed; check its licence before distributing or integrating this prototype commercially. No application-wide licence grant is added by this change. Codex assisted implementation and visual review; the existing plan and spike were Claude-assisted. No LLM is called by the application or used to decide a verdict. The golden visual review is an AI inspection, not a human marine-engineer sign-off.
