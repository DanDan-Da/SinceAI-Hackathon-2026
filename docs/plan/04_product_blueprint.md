# 04 · Product blueprint: Plimsoll

## Core vision
- **For:** Meyer Turku design and compliance engineers in concept and basic design.
- **Problem:** compliance is checked manually and late. A bulkhead moved in basic design or a POB change in the spec silently
  breaks a SOLAS clause or contradicts another document, and is found weeks downstream.
- **Product:** a CLI plus a self-contained HTML report that ingests GA PDFs and spec text, builds a typed ship model, runs
  clause-coded rules, and overlays the results onto the original drawing with full evidence.
- **Why it matters:** each finding is reviewable in seconds (clause, measured value, limit, arithmetic, location), so engineers
  trust it and act early.

## User journey
1. `plimsoll check designs/23007-…pdf --spec designs/6790.4_Final.pdf --out work/report.html`
   (originals are read only and copied into `work/`; the checksum is shown in the report header).
2. **Ingest panel:** "Detected AutoCAD layers: 93 · scale 1:150 confirmed (frame fit residual 0.001) · 8 WT bulkheads · 28 cabins / 38 berths".
   The engineer sees *what the tool understood* before any verdict. This is the trust moment.
3. **Findings list,** sorted FAIL → WARN → PASS → N/A → NOT_EVALUABLE. Each row: rule ID, clause, one-line why.
4. **Click a finding:** the drawing zooms to the element. The **rule envelope is drawn on the drawing** (green band = allowed
   zone; the element is outlined red or green), with a side card showing the clause text excerpt, the measured value, the
   limit, the arithmetic, the assumptions, and the confidence.
5. **What-if:** a slider moves the collision bulkhead frame (or POB); the envelope and verdict recompute live. The report labels
   this "HYPOTHETICAL".
6. **Conflicts tab** (multi-document): "Crew: Spec §1.7 = 2 · GA p.72 = 4 · Weight estimate p.99 = 4. Persons: Spec §1.7 '8 pax.
   total' · GA p.72 4 + 4+4 scientists · Weights '4+8'". Governing source per Spec §1.1: the Specification. Downstream rules affected: liferaft
   capacity, accommodation.
7. **Stability tab:** GZ curve computed from the document's own KN tables and KG, with IS Code 2008 limits drawn as shaded
   regions, and the max-allowable-KG margin.
8. **Export:** findings JSON (machine-readable, for a CI gate) and the HTML report (shareable, works offline).

## Essential features (MVP only)
1. Vector-PDF ingest with layer + text + geometry extraction, and frame-scale calibration per view.
2. Typed `ShipModel` (principal particulars, frames, bulkheads, decks, rooms, berths, escapes, documents, facts with provenance).
3. Rule engine: applicability → evaluation → result with evidence, margin and assumptions.
4. Six to seven rules (see doc 07): collision bulkhead, aft/machinery bulkheads, machinery escape, accommodation
   consistency, cross-document conflicts, IS Code intact stability.
5. HTML report with SVG overlays on a rendered drawing, plus a what-if slider for the collision bulkhead.
6. Golden tests + an accuracy table; Docker + README deployment.

## Since AI integration (honest)
Since AI is the event platform (submission, participant vote, jury), not a technical AI platform. Use it well:
- **Submission:** tagline tuned for the 20-comparison participant vote: *"Plimsoll draws the rulebook onto your ship."*
- **Optional CSC/Aitta inference:** run the explanation/extraction LLM on EU sovereign compute → story: *"confidential yard
  data never leaves European infrastructure; the core works fully offline."* Only if a teammate is pre-registered (❓).
  Otherwise use the Claude API, with a no-LLM offline mode as the default.

## Visual identity
- "Drawing-office redline": white drawing, **navy line-work**, rule envelopes in translucent **sea-green** (allowed), violations in
  **signal red**, low-margin warnings in **amber**. Monospace numerals for measurements. A small Plimsoll-disc logo (circle + bar).
- The report reads like an engineer's markup, not a SaaS dashboard.

## Scope control: we will NOT build
Chatbots; login or user accounts; a database; a web upload server (unless the stretch slot is reached); 3D/IFC; DXF;
MARPOL/COLREG/Tonnage/Load-Line freeboard calculations (data not available, say so); DNV rules without Veracity text;
GO SARS OCR before the MVP is done; any editing of design files; multi-user features; mobile layout.
