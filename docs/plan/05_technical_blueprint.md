# 05 · Technical blueprint

## Architecture
```mermaid
flowchart LR
  subgraph IN["Inputs (read-only)"]
    GA["GA PDF (vector + CAD layers)"]
    SPEC["Spec / calc PDF (text + tables)"]
  end
  subgraph INGEST["ingest/ (deterministic)"]
    COPY["copy to work/ + sha256"]
    PRIM["PyMuPDF: words, spans, drawings, OCG layers"]
    CAL["view detection + frame-scale calibration"]
    TAB["table parsers: hydrostatics, KN, weights"]
  end
  subgraph EXTRACT["extract/"]
    GEO["geometry extractors via layer map YAML"]
    LLM["LLM fact extractor (optional): quote-or-reject"]
  end
  MODEL[("ShipModel (Pydantic)\nfacts + provenance")]
  subgraph RULES["rules/ (deterministic)"]
    APP["applicability gate"]
    EVAL["evaluate → Result + Evidence"]
  end
  subgraph OUT["report/"]
    JSON["findings.json"]
    HTML["report.html: SVG overlays, envelopes, what-if"]
    EXPL["LLM explainer (optional, cached)"]
  end
  GA --> COPY --> PRIM --> CAL --> GEO --> MODEL
  SPEC --> COPY
  PRIM --> TAB --> MODEL
  PRIM --> LLM --> MODEL
  MODEL --> APP --> EVAL --> JSON --> HTML
  EVAL --> EXPL --> HTML
```

## Data flow for the hero rule (SOLAS II-1/12.1)
```mermaid
sequenceDiagram
  participant P as PDF page (Dana V)
  participant C as Calibrator
  participant X as Bulkhead extractor
  participant R as Rule II-1/12.1
  participant H as Report
  P->>C: numeric words on profile frame row (y≈742): -5 … 110
  C->>C: least-squares x→frame (11.339 pt/frame, residual 0.001)
  P->>X: "WT" labels below profile + vertical Steel_* strokes
  X->>X: frames 4,28,43,60,66,78,90,102 (label ↔ stroke agreement)
  X->>R: collision BHD = most forward WT bhd = fr 102 → x = 61.20 m from fr 0
  R->>R: FP = LPP = 67.40 m (assumption A1), L = LPP (assumption A2)
  R->>R: d = 6.20 m; window [min(3.37,10), max(5.39, 6.37)] = [3.37, 6.37]
  R->>H: PASS, margin 0.17 m (WARN-low-margin threshold 0.5 frame), evidence bbox + arithmetic
```

## Key types (sketch, frozen after Phase 1)
```python
class Provenance(BaseModel):          # every fact has one
    doc_sha256: str; doc_name: str; page: int
    bbox: tuple[float, float, float, float] | None
    method: Literal["vector", "text", "table", "ocr", "llm_quote", "user_input"]
    quote: str | None                 # verbatim source text when method in text/table/llm_quote
    confidence: float                 # 1.0 vector/text exact; <1 for OCR/LLM

class Fact[T](BaseModel):
    value: T; unit: str | None; provenance: list[Provenance]

class Bulkhead(BaseModel):
    frame: float; x_m: Fact[float]; watertight: bool; kind: Literal["collision", "aft_peak", "machinery", "other"]

class ShipModel(BaseModel):
    particulars: dict[str, Fact]      # LOA, LPP, B, D, T, frame_spacing, class_notation, POB …
    frames: FrameSystem               # spacing, origin, per-view pt→frame transforms
    bulkheads: list[Bulkhead]; decks: list[Deck]; rooms: list[Room]; escapes: list[Escape]
    documents: list[DocRef]; assumptions: list[Assumption]

class Result(BaseModel):
    rule_id: str; clause: str; status: Literal["PASS", "FAIL", "WARN", "NOT_APPLICABLE", "NOT_EVALUABLE"]
    measured: Fact | None; limit: str; margin: float | None; arithmetic: str
    applicability_reason: str; assumptions: list[str]; evidence: list[Provenance]; explanation: str | None

class Rule(Protocol):
    id: str; clause: str; source_grade: Literal["primary", "secondary", "unverified"]
    def applies(self, m: ShipModel) -> tuple[bool | None, str]: ...
    def evaluate(self, m: ShipModel) -> Result: ...
    def envelope(self, m: ShipModel, view: View) -> list[SvgShape]: ...   # the "draw the rule" hook
```

## Layer maps (per drawing family, YAML)
```yaml
# rules/layer_maps/knud_e_hansen.yaml (Dana V)
watertight_door: [Door_WT]
door: [Doors]
stairs: [Stairs-railing]
lifesaving: [Lifesaving, "Lifesaving Equipment"]
structure: [Steel_1, Steel_2, Steel_3, Steel_4]
wt_label_regex: '^W\.?T\.?$'
```

## Technology stack (simplest effective)
| Need | Choice | Why / alternative |
|---|---|---|
| PDF primitives + layers | **PyMuPDF** (`get_drawings()` exposes the `layer` per path; `get_ocgs()`) | Verified on all three GAs. AGPL; alternative pypdfium2 for a licence-clean Meyer build |
| Text tables (PERSEUS) | PyMuPDF words + small custom parsers | pdfplumber as fallback |
| OCR (stretch: GO SARS, 9281 frame digits) | tesseract (NOT installed on the dev Mac as of 2026-11-07; install it or use the click-to-calibrate overlay) on a crop render | Only after the MVP |
| Geometry | Shapely 2 | Compartment intervals, bbox containment |
| Models / CLI | Pydantic v2, Typer | Typed, JSON-schema export |
| Report | Jinja2 → **single self-contained HTML** with an inline PNG/SVG of the page + SVG overlays + ~150 lines vanilla JS (zoom, slider) | Works offline, no server, trivially "deployable" |
| Charts (GZ) | inline SVG generated in Python | No JS chart library |
| LLM (optional) | Anthropic Claude API (or Aitta-hosted open model) behind one `Explainer` interface; responses cached to `work/llm_cache/` | `--no-llm` default for tests and the demo fallback |
| Tests | pytest, golden JSON, hypothesis (optional) for the arithmetic | |
| Packaging | `pyproject.toml`, Dockerfile (python:3.12-slim + tesseract) | README deploy section |

## Repository layout
```
plimsoll/            ingest/ extract/ model/ rules/ report/ cli.py
rules/SOURCES.md     clause → source URL → grade → date checked
rules/layer_maps/    *.yaml
tests/               unit/  golden/ (hand-verified expected facts per sample doc)
designs/             originals (git-ignored, read-only, checksummed)
work/                all generated output (git-ignored)
docs/                plan/, SETUP.md, DEPLOYMENT.md, ACCURACY.md, ARCHITECTURE.md
```

## Deployment (what the docs will cover)
1. `pip install -e .` or `docker build -t plimsoll . && docker run -v $PWD/designs:/designs:ro -v $PWD/work:/work plimsoll check /designs/…`
   (the `:ro` mount enforces read-only at the OS level as well).
2. Offline by default. Set `ANTHROPIC_API_KEY` (or an `AITTA_*` endpoint) to enable explanations.
3. CI usage: `plimsoll check … --format json --fail-on FAIL` returns a non-zero exit code, for a design-review gate.
