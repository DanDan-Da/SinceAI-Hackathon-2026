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

Expected **conditional numeric result**: frame 102, distance 6.20 m, allowed interval 3.37–6.37 m, **PASS with a 0.17 m low-margin warning**.

Show the failing hypothetical design:

```sh
.venv/bin/python -m src.app demo --what-if-frame 101 --output-dir work/frame-101
```

This writes a second report labelled **HYPOTHETICAL** and exits **1**: 6.80 m exceeds 6.37 m by 0.43 m. It never changes the input drawing.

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
