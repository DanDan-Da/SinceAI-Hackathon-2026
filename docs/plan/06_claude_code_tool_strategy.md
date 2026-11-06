# 06 · Claude Code tool strategy

Status was checked in the planning sandbox on 2026-11-06. "Installed" = present in this repo's config or the synced account.

| Capability | What it does | Status | Use it when | Tasks |
|---|---|---|---|---|
| **superpowers:brainstorming** | Structured requirement/design exploration | ✅ synced (v6.4.2) | Already applied in this plan; reuse only if direction changes | Concept changes |
| **superpowers:writing-plans** | Turns a spec into a bite-sized, checkable plan | ✅ | Right after approval: convert `10_implementation_plan.md` into the executable plan file | Phase 0 |
| **superpowers:test-driven-development** | Red → green → refactor discipline | ✅ | **Every** extractor and rule; golden values first | All phases |
| **superpowers:subagent-driven-development** + **dispatching-parallel-agents** | One subagent per independent task, with review between | ✅ | Phase 2–3 parallel streams (below) | Ingest / rules / report / PERSEUS |
| **superpowers:using-git-worktrees** | Isolated branch per stream | ✅ | When two or more streams run in parallel | Parallel streams |
| **superpowers:systematic-debugging** | Root-cause before fix | ✅ | Any failing golden test or calibration drift | Testing |
| **superpowers:verification-before-completion** | Evidence before "done" | ✅ | Every checkpoint gate; before submission | Checkpoints |
| **superpowers:requesting-code-review** | Independent review | ✅ | End of Phase 3, plus the rule arithmetic | MVP gate |
| **document-skills (pdf)** | PDF reading, extraction, rendering recipes | ✅ project | Table extraction, page renders | Ingest |
| **Context7 MCP** | Current library docs (`resolve-library-id`, `query-docs`) | ✅ configured in `.mcp.json`, needs approval on first run | Before using any PyMuPDF / Pydantic v2 / Shapely 2 / Typer API you aren't sure of | Ingest, model |
| **Read-only guard hook** | Blocks writes to `designs/` | ✅ project (tested) | Always on | Safety |
| engineering:testing-strategy, :architecture, :documentation, :deploy-checklist | Test plans, ADRs, docs, release checklist | ✅ synced | Phase 1 (test plan + ADR for layer maps); Phase 6 (DEPLOYMENT.md, checklist) | Docs, deploy |
| anthropic-skills:frontend-design, dataviz | Distinctive HTML design; chart rules | ✅ synced | Phase 4 report styling; GZ chart | Polish |
| Built-in subagents: **Explore**, **Plan**, general-purpose | Search, planning, multi-step | ✅ built-in | Explore for "where is X" in big extracted JSON; general-purpose for parallel streams | All |
| Playwright MCP | Browser automation | ❌ not installed (optional) | Only if the stretch web UI is built: a screenshot test of report.html | Testing |
| Docling MCP | Advanced PDF parsing | ❌ not installed, not needed | Only if PERSEUS tables defeat the custom parser | – |

## Coordinated workflow
1. **Session start:** Claude reads `CLAUDE.md` → `docs/plan/00_INDEX.md` → the current phase in `07_execution_roadmap.md`.
2. **Phase 1 (serial, one agent):** freeze the schema (`model/`), the CLI skeleton and the golden-test harness. Nothing runs in parallel until the schema is frozen.
3. **Phases 2–3 (parallel, up to 4 worktrees):**
   - **Stream A, ingest/geometry:** calibration, WT bulkheads, rooms/berths, escapes (Dana V).
   - **Stream B, rule engine + GA rules:** R1–R4 against fixture ShipModels (no PDF dependency; uses hand-built fixtures).
   - **Stream C, report/overlay:** HTML + SVG envelope renderer against fixture Results.
   - **Stream D, documents:** PERSEUS table parsers, conflicts (R5), IS Code stability (R6).
   The contracts between streams are the frozen Pydantic types, so streams B, C and D never wait for A.
4. **Integration checkpoint:** wire A → B → C on Dana V; run golden tests; request a code review.
5. **Polish → test → docs → video**, each gated by verification-before-completion.

## Standards and memory
- Coding: ruff + black defaults, type hints everywhere, no function over ~60 lines, one rule per file with a docstring that
  quotes the clause and its source grade.
- Tests: every rule has PASS, FAIL (what-if fixture), NOT_APPLICABLE and NOT_EVALUABLE tests. Every extractor has a golden test.
- Project memory: `CLAUDE.md` (rules), `docs/plan/DECISIONS.md` (append-only decision log), `docs/ACCURACY.md` (measured vs verified).
- Context management: never paste whole PDFs; extract to `work/*.json` and query those. `/clear` between streams. Subagents
  get a task card from `10_implementation_plan.md`, not the whole history.
- AI-use disclosure (required by Since AI): README "Built with Claude Code (Opus), Superpowers skills, Context7".
