# 08 · Demo & pitch strategy

## The WOW moment
On a real, public tender drawing (DANA V), Plimsoll draws SOLAS II-1/12.1 **onto the ship**: a translucent green band on the
bow where the collision bulkhead is legally allowed. The actual bulkhead (frame 102, read from the drawing's own vectors)
sits inside it, **17 cm from the edge**. The presenter drags the what-if slider one frame aft and the band edge turns red,
the arithmetic updates, and the finding card cites the clause. *That's the moment: law as geometry on the engineer's own drawing.*

## Video script (≤ 2:00; voters see only the video)
| t | Visual | Voice-over (gist) |
|---|---|---|
| 0:00 | A0 GA plus a stack of rulebooks | "Ship designs are checked against SOLAS and class rules by hand, and late." |
| 0:10 | `plimsoll check dana_v_ga.pdf`; the ingest panel lights up layers | "Plimsoll reads the drawing itself: 93 CAD layers, scale 1:150 confirmed from the frame numbers, 8 watertight bulkheads, 38 berths." |
| 0:30 | **Envelope on the bow** | "SOLAS II-1/12: the collision bulkhead must sit 3.37–6.37 m behind the forward perpendicular. It's at 6.20 m: pass, 17 cm margin, flagged amber." |
| 0:50 | Drag slider → red | "One frame of design creep and Plimsoll tells you instantly: clause, numbers, location." |
| 1:05 | Conflicts tab (PERSEUS) | "Across documents: this real package says 2 crew in the spec and 4 in the drawing; liferafts 2 × 15 vs 4 × 6. Plimsoll flags it and quotes the spec's own precedence clause." |
| 1:25 | GZ curve with IS Code limits | "Intact stability from the package's own hydrostatic tables, computed, not guessed." |
| 1:40 | Tests + ACCURACY.md + findings.json | "Every number is traceable to a page and a coordinate. The AI never decides. It runs offline in Docker." |
| 1:52 | Logo | "Plimsoll: the rulebook, drawn onto your ship." |

## Live pitch (finals: ≤ 4 min + ≤ 6 min jury Q&A): same arc. Prepare answers on: the L/FP assumptions, how new rules are added, PyMuPDF licensing, data privacy (offline)
1. **Problem (20 s):** late, manual compliance; one moved bulkhead costs weeks.
2. **Insight (20 s):** vector GAs keep their CAD layers, so a drawing is data, not a picture.
3. **Demo (90 s):** envelope → what-if → conflicts → stability.
4. **Proof (30 s):** accuracy table, tests, evidence pointers; the LLM is never the judge.
5. **Path to Meyer (20 s):** add rules through the rule compiler + engineer approval; plug into NAPA/AutoCAD exports; a CI gate on every drawing revision.

## Proof that it genuinely works
- Run live on the public PDFs, from a clean checkout, in front of the judges (no pre-baked values).
- Show `docs/ACCURACY.md`: each extracted value next to the hand-measured value and its page.
- Show a test that injects a FAIL (what-if) and one that returns NOT_EVALUABLE when data is missing.
- State the assumptions on screen (A1/A2). Judges from a shipyard will respect it.

## Fallbacks
| Failure | Fallback |
|---|---|
| Laptop/projector issue | The YouTube video plus a pre-generated `report.html` on a USB stick and a second laptop |
| LLM/API down | `--no-llm` (the default in the demo anyway); cached explanations |
| Slider JS bug | Two pre-rendered reports (as-designed / what-if) |
| Network | Everything is offline-capable; designs are on local disk |
