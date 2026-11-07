# Dana V extraction review

Reviewed 2026-11-07 by Codex using independently rendered crops of the PDF; **human marine-engineer sign-off is still required**. The expected values in `tests/golden/dana-v.json` were recorded before the production extractor was written.

| Quantity | Visual reading, page 1 | Extracted |
|---|---|---|
| Length between perpendiculars | 67,40 m in principal particulars | 67.40 m |
| Frame spacing | 0,60 m in principal particulars | 0.60 m |
| Profile WT marks | Frames 4, 28, 43, 60, 66, 78, 90, 102 | Same eight integer frames |
| Forwardmost WT mark | Frame 102, between labelled 100 and 105 ticks | 102 |
| Scale | 1:150; 0.60 m/frame | 11.339 pt/frame, maximum frame-row residual 0.00113 frame |

WT words have small typographic offsets from their frame ticks (largest measured offset about 0.051 frame). This adapter records the raw positions and snaps labels within 0.1 frame to the nearest integer frame; an off-grid label is rejected. The fitted frame-number row itself must have residual ≤0.05 frame. These are adapter tolerances, not regulatory allowances.

The adapter does not cross-check the complete steel structure or prove watertightness. The profile WT marker is the evidence. Do not label this as a structural survey or reuse Dana-specific view logic on an unrelated drawing.

`data/extracted/dana-v.json` contains the source SHA-256, one-based page, PDF-point bboxes, raw coordinates, exact numeric/WT quotes and extraction confidence. Golden tests compare real extracted values with the independently inspected fixture. Generated crops are in local `work/r1/` and are not committed.
