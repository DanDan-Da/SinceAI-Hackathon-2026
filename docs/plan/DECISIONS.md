# Decision log (append-only)

| Date | Decision | Reason | By |
|---|---|---|---|
| 2026-11-06 | Concept "Plimsoll" (rules drawn onto drawings + cross-document conflicts) proposed | Highest weighted score vs Meyer §06 criteria (doc 03) | Claude, pending approval |
| 2026-11-06 | MVP input = vector GA PDFs with CAD layers (Dana V primary) + PERSEUS text/tables | Verified machine-readable; no DXF/IFC in the provided data | Claude, pending approval |
| 2026-11-06 | Drop ezdxf / ifcopenshell / trimesh / cadquery from MVP | No such inputs exist; dead weight | Claude, pending approval |
| 2026-11-06 | Original PDFs are not committed; checksums are | Size + the Dana V confidentiality notice | Claude |
| 2026-11-06 | Superpowers not project-pinned (install failed twice in the sandbox); synced v6.4.2 is used | Setup rule: skip after 2 failures | Claude |
| 2026-11-06 | Drop CSC Aitta | Registration closed 30 Oct | Claude |
| 2026-11-06 | Video target ≤ 2:00 (was 2:45) | Field Guide: ideally under 2 minutes; voters see only the video | Claude |
| 2026-11-06 | Plan for 2 people (Danial + Leevi), Saturday full day | Team page | Claude |
| 2026-11-06 | **Plan approved** by Danial; core R1–R4; build in GitHub repo DanDan-Da/SinceAI-Hackathon-2026 | User approval | Danial |
| 2026-11-06 | Stream ownership: Danial = drawings (A+C), Leevi = documents (D) + report | 2-person team | Claude |
| 2026-11-06 | Use the repo's existing `src/{extract,engine,explain,app}` layout instead of `plimsoll/…` | Already scaffolded; matches AGENTS.md | Claude |
| 2026-11-06 | Dana V stays the primary demo ship; RCRV = stretch S4 (needs OCR) | RCRV GA PDFs have no text layer | Claude |
