# Shared finding format (Python, version 1)

Both rule streams return `src.engine.model.Finding`. Its JSON is the report contract.

| Field | Meaning |
|---|---|
| `rule_id`, `verdict` | R1/R2/R3/R4; PASS, FAIL, WARN, NOT_APPLICABLE, NOT_EVALUABLE |
| `clause`, `rule_edition`, `rule_source`, `source_grade` | Clause, edition, entry in `rules/SOURCES.md`, primary/secondary/unverified |
| `measured_value`, `unit`, `limit`, `margin`, `arithmetic` | Measured number, limit, signed margin and reproducible calculation |
| `applicability_reason`, `assumptions`, `warnings` | Why the check applies; explicit demo assumptions and low-margin notes |
| `evidence` | Nonempty list: source document, SHA-256, one-based page, bbox and/or frame, method, verbatim quote for text, confidence |
| `confidence` | Extraction confidence in [0,1], not a probability of compliance |

Bboxes are `(x0,y0,x1,y1)` in PDF points, origin at page top-left, y increasing down.
Keep missing data as NOT_EVALUABLE and inapplicable checks as NOT_APPLICABLE; do not collapse these into PASS.
A low-margin numeric PASS keeps `verdict=PASS` and has a warning; a future rule may return WARN when appropriate.
Text/LLM facts must be quote-matched against their source before becoming evidence. The R1 implementation uses deterministic extraction only.

The extraction model is Dana-specific. This freezes only Finding v1, not the complete future ShipModel schema.
