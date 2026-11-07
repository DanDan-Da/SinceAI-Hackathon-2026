# Shared finding format (Python, version 2)

Both rule streams return `src.engine.model.Finding`. Its JSON is the report contract.

| Field | Meaning |
|---|---|
| `rule_id`, `verdict` | R1/R2/R3/R4; PASS, FAIL, WARN, NOT_APPLICABLE, NOT_EVALUABLE |
| `clause`, `rule_edition`, `rule_source`, `source_grade` | Clause, edition, entry in `rules/SOURCES.md`, primary/secondary/unverified |
| `measured_value`, `unit`, `limit`, `margin`, `arithmetic` | Measured number, limit, signed margin and reproducible calculation |
| `applicability_reason`, `assumptions`, `warnings` | Why the check applies; explicit demo assumptions and low-margin notes |
| `evidence` | Nonempty list: source document, SHA-256, one-based page, bbox and/or frame, method, verbatim quote for text, confidence |
| `mode` | `ASSESSMENT` (default: a real check) or `BENCHMARK` (an explicitly labelled what-if basis) |
| `inputs` | Each rule input: `name`, `value`, `unit`, `status` CONFIRMED / ASSUMED / MISSING, `required`, `source` (Evidence), `note`. CONFIRMED needs a source and value; MISSING has no value |
| `missing_inputs` | What blocks a real verdict: every required non-confirmed input name, plus free-text extraction problems |
| `arithmetic_steps`, `drawing_location` | Ordered human-readable calculation steps; the Evidence of the element being judged |
| `confidence` | Extraction confidence in [0,1], not a probability of compliance |

Bboxes are `(x0,y0,x1,y1)` in PDF points, origin at page top-left, y increasing down.
**Gate (enforced by the model):** in ASSESSMENT mode, any required input that is ASSUMED or MISSING forces NOT_EVALUABLE, and `missing_inputs` must list it. In BENCHMARK mode ASSUMED inputs may support a verdict, but MISSING still forces NOT_EVALUABLE. NOT_APPLICABLE is always allowed.
**Outcomes from the rules-as-data engine (additive, v2.1).** The verdict set is unchanged; the engine adds an outcome and fields that keep unsettled results from looking final:

| Engine outcome | `verdict` | Meaning |
|---|---|---|
| `PASS` / `FAIL` | same | Every input is VERIFIED (cited from a document). The only final results. |
| `PROVISIONAL_PASS` / `PROVISIONAL_FAIL` | `NOT_EVALUABLE` + `provisional` | Same result across the whole range of the ASSUMED inputs; `provisional.assumed` lists every assumed value and range. |
| `DEPENDS_ON` | `NOT_EVALUABLE` + `conditional` | The result flips inside an assumed range; `conditional` gives the variable, thresholds and "passes only if x <= 0.34 m". |
| `NOT_EVALUABLE` | `NOT_EVALUABLE` | An input is unknown with no range; `missing_inputs` names it. |

`settle_with` lists the documents that would verify each unsettled input ("what would settle it"). `Input.status` gains `RANGE` (unknown but bounded; `range` or `candidates`). Evidence with `method: user_input` may cite a note instead of a drawing location. A provisional result keeps `verdict=NOT_EVALUABLE`, so anything that only reads `verdict` cannot mistake it for a pass. A what-if override is itself an assumption, so it can never give a final result. CLI exit codes: 0 only when every outcome is a verified `PASS`; 1 for `FAIL` or `PROVISIONAL_FAIL`; 2 otherwise.

v2 is additive: all v1 fields and the five verdicts are unchanged, and the new fields have defaults.
Keep missing data as NOT_EVALUABLE and inapplicable checks as NOT_APPLICABLE; do not collapse these into PASS.
A low-margin numeric PASS keeps `verdict=PASS` and has a warning; a future rule may return WARN when appropriate.
Text/LLM facts must be quote-matched against their source before becoming evidence. The R1 implementation uses deterministic extraction only.

The extraction model is Dana-specific. This freezes only Finding v2, not the complete future ShipModel schema.
