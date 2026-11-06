# 02 · Prototype audit

The "existing plan" is the constraint set in `docs/challenge/CLAUDE_CODE_SETUP.md` (§ Project constraints). No code
or repository existed before this session.

| Element of the preliminary plan | Verdict | Why |
|---|---|---|
| Python CLI core | **Keep** | Engineers can script it and CI can run it. Deployment docs stay trivial (pip/Docker) |
| Deterministic typed rule engine with clause IDs and evidence pointers | **Keep, make it the hero** | This *is* the accuracy story Meyer asks for (§06). Strengthen it with applicability, margins and an assumptions ledger |
| LLM only extracts facts and explains | **Keep, harden** | Add "quote-or-reject": an extracted fact without a verbatim source span that string-matches is discarded |
| Start narrow: 5–10 rules on 2D GA plans | **Keep, re-aim** | Narrow is right. But "2D GA" should mean **CAD-layered vector PDFs** (a discovery: Dana V/9281 keep their AutoCAD layers), not raster vision. Add **text documents** (PERSEUS spec/tables), because Meyer's criterion names written text too |
| Libraries: trimesh, cadquery, ifcopenshell, ezdxf | **Remove from MVP** | No IFC, STEP, mesh or DXF exists in the provided data. They would be dead weight. Keep a `ingest/` plug-in seam and mention IFC/DXF as roadmap |
| Blender ban, read-only originals, work on copies | **Keep** | Implemented: hook + checksums + chmod |
| Context7 for ezdxf/Shapely/PyMuPDF/ifcopenshell/Pydantic/pytest | **Keep, re-target** | Use it for PyMuPDF, Pydantic v2, Shapely, Typer, Jinja2. Drop ifcopenshell/ezdxf lookups |
| Docling MCP (optional) | **Don't install** | Text extraction from these PDFs already works (verified) |
| Playwright MCP (optional) | **Only if** the stretch web UI is built; then use it for a smoke test of the report |
| Deliverables: video, repo, docs | **Keep** | Plus the sinceai.app fields (tagline, .zip, IP terms) |

## What the preliminary plan missed
1. **The deadline.** There was no time plan; submissions close Sun 10:00. The roadmap now has a critical path and hard cut-offs.
2. **A WOW moment.** A CLI that prints PASS/FAIL is invisible on video. → Draw the rule *onto the drawing* (doc 03/08).
3. **Applicability.** The sample ships are not cruise ships; naive SOLAS/PVAG checks would be wrong. → Applicability gate per rule.
4. **Measuring accuracy.** No plan to prove correctness. → Hand-verified golden values, a published accuracy table, and
   `NOT_EVALUABLE` instead of guessing.
5. **Rule provenance.** Rule texts are paywalled. → `rules/SOURCES.md` with a verification grade per clause.
6. **Cross-document conflicts.** The guiding question literally says "before conflicts propagate downstream", and PERSEUS has
   real conflicts. Cheap to build, highly on-message.
7. **Per-yard layer naming differs** (Dana V `Door_WT` vs 9281 `200-WT1`). → A small per-drawing "layer map" YAML, not hard-coding.
8. **Licensing** (PyMuPDF AGPL; the Dana V notice). → Documented.
