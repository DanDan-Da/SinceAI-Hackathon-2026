# Plimsoll: master plan (APPROVED 2026-11-06 23:12)

> **Plimsoll reads a ship's drawings the way a class surveyor does, then draws the rulebook back onto them, so every
> finding points to the exact bulkhead, the exact clause and the exact arithmetic.**

Tagline for sinceai.app: *"Plimsoll draws the rulebook onto your ship."*

| # | Document | What's in it |
|---|---|---|
| 01 | [Challenge intelligence](01_challenge_intelligence.md) | Verified brief and event rules, what each sample PDF really contains, rule sources, constraints |
| 02 | [Prototype audit](02_prototype_audit.md) | Keep / improve / remove from the preliminary plan |
| 03 | [Innovation analysis](03_innovation_analysis.md) | 8 concepts, weighted scoring, the final pick and its breakthrough |
| 04 | [Product blueprint](04_product_blueprint.md) | Vision, user journey, MVP features, Since AI use, visual identity, the not-build list |
| 05 | [Technical blueprint](05_technical_blueprint.md) | Architecture + sequence diagrams, types, layer maps, stack, deployment |
| 06 | [Claude Code tool strategy](06_claude_code_tool_strategy.md) | Which skills/MCP/agents, when, and the parallel-stream workflow |
| 07 | [Execution roadmap](07_execution_roadmap.md) | MVP rules, timed phases, checkpoints, critical path, cut list |
| 08 | [Demo & pitch](08_demo_and_pitch.md) | The WOW moment, video script, live pitch, fallbacks |
| 09 | [Risk register](09_risk_register.md) | 17 risks with prevention and recovery |
| 10 | [Implementation plan](10_implementation_plan.md) | 26 task cards with dependencies and acceptance tests, gates G0–G5 |
| – | [DECISIONS.md](DECISIONS.md) | Append-only decision log |

## The three discoveries the plan is built on (all verified on the files)
1. **The CAD layers survive in the PDFs.** Dana V has 93 named layers (`Door_WT`, `Stairs-railing`, `Lifesaving`, …) and 9281
   has 218. Drawings are data, not pictures.
2. **The scale can be calibrated exactly from the drawing.** Dana V's frame numbers fit 11.339 pt/frame = 0.6 m @ 1:150
   (residual 0.001 frame). WT bulkheads at frames 4, 28, 43, 60, 66, 78, 90, 102 → the collision bulkhead is 6.20 m aft of
   the FP against a SOLAS II-1/12.1 maximum of 6.37 m: **PASS with 17 cm margin** (assumptions stated).
3. **The PERSEUS package contradicts itself.** Crew: 2 (spec §1.7) vs 4 (GA p.72 and the weight
   estimate). Persons: spec "8 pax. total" (8, or 10 if crew are extra; the wording is itself ambiguous) vs 4 + 8 = 12 (GA, weights).
   Liferafts: 2 × 15 (spec §5.6) vs 4 × 6 (weight estimate). Speed: 16 kn (spec, GA) vs 12.0 kn (weight-estimate header). That's real "conflict propagating downstream" evidence.

## Decisions (resolved 2026-11-06 23:12)
- ✅ Concept approved; core = R1–R4, R5–R7 only if ahead of schedule.
- ✅ Team Clover = Danial + Leevi, full Saturday. Repo: DanDan-Da/SinceAI-Hackathon-2026 (Danial sets it up).
- ✅ The challenge pack zip contains only the brief already analysed (identical SHA-256).
- ❌ CSC Aitta unavailable (registration closed 30 Oct) → offline/no-LLM default; Claude API optional.
- Still open: a DNV Veracity login (optional).

### Original questions
1. ✅/✏️ Approve the concept (Plimsoll = A + B, doc 03) and the MVP rule set R1–R7 (doc 07).
2. ❓ Team size and hours available (it sets how many parallel streams run).
3. ❓ Paste the Since AI Field Guide / Meyer IP terms / anything from sinceai.app/dashboard (it's login-only for me).
4. ❓ LLM for explanations: Claude API key available? Is anyone pre-registered for CSC Aitta? (Default: offline, no LLM.)
5. ❓ Optional: does anyone have (or can create) a free DNV Veracity login, so we can encode one DNV class rule?
