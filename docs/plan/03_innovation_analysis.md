# 03 · Innovation analysis

## What judges will most likely see from other teams (⚠️ inference)
1. "Chat with SOLAS": a RAG chatbot over rule PDFs. Fails Meyer's accuracy bar and doesn't read designs.
2. Vision-LLM on a GA image: "this looks compliant". Unverifiable and non-deterministic.
3. A checklist dashboard with hand-entered values. Doesn't interpret documents.

Our differentiation must be the opposite of all three: **reads real design files, computes deterministically, and proves
every claim on the drawing itself.**

## Concepts considered
| # | Concept | One-liner | Verdict |
|---|---|---|---|
| A | **Plimsoll: rules drawn onto the drawing** | Parse the GA's CAD layers into a ship model (frames, WT bulkheads, rooms, berths, stairs, doors), run clause-coded checks, and **render each rule as a geometric envelope on the original drawing** (e.g. the SOLAS collision-bulkhead window as a band on the bow); violations are where the design leaves the envelope | **Core. Chosen** |
| B | **Conflict radar** | Cross-check facts across spec, GA and calculations for the same ship; report contradictions with the governing precedence clause | **Chosen as Act 2.** Real PERSEUS conflicts exist; directly answers the guiding question |
| C | **Rule compiler** | LLM drafts a typed rule (inputs, limits, applicability) from clause text; an engineer approves; then it's deterministic and tested | **Stretch/roadmap.** Answers "how does this scale to thousands of clauses?" Show one example in docs |
| D | **What-if design probe** | Move a bulkhead or change POB in the model and see the envelope react live | **Folded into A**: the WOW interaction |
| E | Compliance RAG chatbot | Q&A over rules | Rejected: generic, accuracy risk, ignores designs |
| F | Vision-LLM GA reviewer | Screenshot → findings | Rejected: non-deterministic, unprovable |
| G | 3D/IFC model checker (RCRV model) | Load the 3D model and check clearances | Rejected for now: format unknown, time, Blender ban. Roadmap via the ingest seam |
| H | CAD plug-in (AutoCAD/NAPA) | Live checks inside the CAD tool | Rejected: no CAD licence or API at the event. Mention as the deployment endgame |

## Scoring (1–5, weights from Meyer §06 + feasibility)
| Criterion (weight) | A | B | C | E | F |
|---|---|---|---|---|---|
| Accuracy / determinism (×3) | 5 | 5 | 4 | 2 | 1 |
| Interprets design docs (×3) | 5 | 4 | 2 | 2 | 3 |
| Explains *why* per clause (×2) | 5 | 4 | 4 | 3 | 2 |
| Originality / memorability (×2) | 5 | 4 | 4 | 1 | 2 |
| Feasible in ~30 h (×2) | 4 | 5 | 3 | 5 | 4 |
| Demo strength (×2) | 5 | 4 | 3 | 2 | 3 |
| **Weighted total (max 70)** | **68** | **62** | **48** | **31** | **31** |

## Final recommendation: Plimsoll (A + B, with C as the scaling story)
**One sentence:** *Plimsoll reads a ship's drawings the way a class surveyor does, then draws the rulebook back onto them,
so every finding points to the exact bulkhead, the exact clause and the exact arithmetic.*

**Why the name:** the Plimsoll line is the original "regulation drawn onto a ship". That's the metaphor of the product in one
word, and maritime judges will get it instantly. (⚠️ Pitch history: Samuel Plimsoll's 1870s campaign made load-line marks
compulsory on British ships; check the exact year before saying it on stage.)

**The breakthrough:** CAD layers survive in PDF exports. A vector GA is therefore not a picture to be guessed at but a
*structured, measurable* document: frame numbers calibrate the scale to 0.001 frame, `WT` labels and `Door_WT` / `Stairs`
layers give semantics. That turns "AI looks at a drawing" into **metrology plus law**: measured facts, typed rules, visual proof.

**Why it beats the alternatives:** it is the only concept that scores top marks on all three of Meyer's explicit criteria
(accuracy, interpretation, clause-level why) *and* produces a visual moment. B rides on the same engine and data model at
low cost, and adds the "early, before conflicts propagate" message with real findings.

**Honesty guardrails (non-negotiable):** the sample designs are approved, real ships, so most checks will PASS. We show genuine
PASS-with-low-margin results (Dana V collision bulkhead: ~0.17 m margin under our stated assumptions), *genuine* PERSEUS
document conflicts, and clearly labelled **what-if** modifications to demonstrate FAIL behaviour. We never fake a violation
in a real design.
