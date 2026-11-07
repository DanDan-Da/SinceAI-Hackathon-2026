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
| 2026-11-07 | Python 3.12 selected by the owner; Danial R1/R2, Leevi R3/R4 confirmed | Current user instruction; no collaborator actions needed | Danial |
| 2026-11-07 | Bundle a working Dana V copy in the private team repo | Owner explicitly requested the PDF in GitHub; overrides earlier link-only plan, not a public redistribution licence | Danial |
| 2026-11-07 | Finding v1 uses five verdicts with evidence and edition required; low-margin PASS carries a warning | Shared contract for both streams; full ShipModel is not frozen yet | Codex |
| 2026-11-07 | R1 benchmark uses verified historical MSC.216(82) text, with explicit applicability, L/FP and bow assumptions | Primary source found; avoid claiming current statutory compliance from a GA alone | Codex |
| 2026-11-07 | Finding v2 (additive): `mode` ASSESSMENT/BENCHMARK, typed `inputs` with CONFIRMED/ASSUMED/MISSING, `missing_inputs`, `arithmetic_steps`, `drawing_location`; ASSESSMENT + any ASSUMED/MISSING required input → NOT_EVALUABLE (validator). Five verdicts kept | Makes the R1 benchmark basis explicit data instead of prose; keeps the shared contract and rule 6 intact for Leevi's R3/R4 | Danial |
| 2026-11-07 | R2 is a project-defined internal consistency check ("R2 consistency specification v1"): drawn PERS. labels = title-block persons = BV SP suffix = cabin-breakdown total. FAIL = inconsistent stated information, not a regulatory violation. SP = total persons per BV NR467 Pt A (Jul 2026) Ch1 Sec2 4.16.4 (owner-reported source) | Owner reviewed the drawing: 28 labels, 12 forecastle + 16 shelter cabins, sickbay uncounted | Danial |
| 2026-11-07 | The brief names no single challenge ship (§05 lists seven public examples; RCRV = "3D model & GA", Dana V = "GA"). Dana V stays the primary verified demo; RCRV is a second ship file | Meyer cannot be asked; ship identity, frame-0 and units become ship-file inputs rather than assumptions | Danial |
| 2026-11-07 | Plimsoll v2: rules are YAML in `rules/` (each names a `source_id` present in `rules/SOURCES.md`), ships are files in `ships/`, unknown inputs may carry a range or candidate set and the engine reports PASS/FAIL/DEPENDS_ON with thresholds. Evolve in place on Python 3.12; the Python R1/R2 are the parity oracle until retired. No FastAPI (offline static HTML + embedded results); only new dependency PyYAML | Removes the dependency on unobtainable Meyer answers; keeps the Finding contract and existing tests as the regression net | Danial |
| 2026-11-07 | DEPENDS_ON is not a sixth verdict: it is `NOT_EVALUABLE` plus an additive `conditional` field (variable, thresholds, plain-language condition) | Keeps the five-verdict contract (CLAUDE.md rule 6) that R3/R4 code against | Danial |
| 2026-11-07 | `Meyer Files/` (OSU RCRV set incl. 305 MB .nwd) is git-ignored; the .nwd is not ingestible without Navisworks or Autodesk's cloud API (compressed #LcUStream binary, no readable names) | Source .zip limit 100 MB; closed format | Danial |
