# 01 · Challenge intelligence

Legend: ✅ confirmed from a source · ⚠️ assumption / inference · ❓ missing, needed from you

## 1. What Meyer asks for (source: `docs/challenge/MeyerTurku_SinceAI_2026_Challenge_Brief.pdf`)
| Item | Brief says | Ref |
|---|---|---|
| Title | "Automated class and regulatory compliance checking" ✅ | §01 |
| Rule sets | SOLAS, MARPOL, COLREG, Load Line, Tonnage, Class (e.g. DNV), PVAG, ADA ✅ (the table also lists Ballast Water Mgmt) | §02, §05 |
| Users | Assist *engineers* to check designs early and inform them of issues ✅ | §02 |
| Guiding question | "How could designs be checked … early, **before conflicts propagate downstream**?" ✅ | §03 |
| Data | No Meyer files. Public GAs and studies via links; rules are often only public as summaries; DNV via Veracity ✅ | §05 |
| **Evaluation** | "**Accuracy is very important** … good usability is a plus. … demonstrate that your solution can **properly interpret design documents** (written text / technical drawings / 3D models) and **highlight why something is not compliant with a specific aspect of a standard**. A **solid foundation is more crucial than a polished product.**" ✅ | §06 |
| Deliverables | Short demo, code repository, documentation that covers deployment ✅ | §07 |
| Contacts | Eric Jacobsen (EN, DE), Markus Lehtopohja (EN, FI) ✅ | §08 |

**Implications for judging (⚠️ inference, but tightly tied to §06):**
1. Accuracy beats breadth. One rule that is provably right beats ten approximate ones.
2. "Interpret design documents" means drawings *and* text. Showing both is directly on-criterion.
3. "Why not compliant with a specific aspect" means clause-level explanation with the arithmetic.
4. "Solid foundation over polish" means architecture, tests and traceability are scored. Polish is a bonus.
5. Recommended AI approaches are left blank (§04): no bias toward RAG or agents.

## 2. Event rules (source: sinceai.ai/hackathon, fetched 2026-11-06)
- ✅ **Submissions close Sunday 8 Nov, 10:00 EET** in sinceai.app (not Devpost). Required: project name, one-sentence
  tagline, description, technologies, repo link, **YouTube demo video**, source code **.zip**, acceptance of the challenge IP
  terms. Optional: demo URL, pitch deck, documents. "Working demos come first."
- ✅ By 12:00 every eligible builder does 20 comparisons in a participant vote. 13:30: each company's top three are announced.
  14:00: five finalists (the best project from five different company challenges) pitch live to the jury.
- ✅ Each company judges its own challenge. Meyer prizes: €2,000 / €750 / €250. Overall winner: €5,000.
- ✅ Teams of up to 5. AI-assisted development allowed; **disclose the main AI tools**. Keep pre-existing work separate.
- ✅ Optional compute: CSC LUMI and the Aitta inference service for pre-registered participants (details in the Field Guide).
- ❓ **sinceai.app/dashboard is login-only** (the robots/login wall blocked fetching). Not seen: the Field Guide, Meyer's
  IP terms, any participant API or credit details, the dashboard "collected information" the brief mentions. *Please paste
  or export these if they contain anything beyond the above.*

## 3. What the sample documents actually contain (verified by inspection)
| Doc | Machine-readability | Usable facts (verified) |
|---|---|---|
| **Dana V GA** (DTU, 2023) | ✅ Vector + text + **93 CAD layers** (`Door_WT`, `Doors`, `Lifesaving`, `Stairs-railing`, `Frameline`, `Steel_1..4`, `Windows`, `Text_GA_ENGLISH` …). The overlay render confirms the semantics: `Door_WT` = WT doors in the tank-top bulkheads, `Stairs-railing` = stairs, `Lifesaving` = LSA zones | LOA 69.80, LPP 67.40, B 16.00, D 5.70, T 5.20/5.40, frame 0.60 m. BV class incl. *Special Service/Research Vessel SP38*, Ice IA, Polar Class 6, DYNAPOS AM/AT. 38 persons. **Frame scale fit: 11.339 pt/frame = 0.6 m @ 1:150 exactly, residual 0.001 frame.** "WT" labels at frames **4, 28, 43, 60, 66, 78, 90, 102**. Room labels with m² areas. 18 × "1 PERS." + 10 × "2 PERS." = **38 berths**, consistent with the title block (6 single + 10 double on the shelter deck, 12 single on the fo'c'sle) and with SP38 |
| **9281 GA** (60 m Arctic FRV) | ✅ Vector, 218 layers (`200-WT1`, `200-WT3` …), 178 words; ⚠️ frame numbers are vector glyphs, so OCR is needed | LOA 60.00, LPP 52.20, B 15.00, frame 600 mm, 1:125, "W.T." labels |
| **GO SARS GA** (Skipsteknisk 04650 rev H) | ⚠️ 230k vector paths, **0 words, no layers** (text was converted to outlines) | Readable only after OCR of a raster render (tesseract is NOT installed on the dev Mac as of 2026-11-07) |
| **PERSEUS D7.4** (19.5 m Al RV) | ✅ Text spec + GA image page + tables | Spec: crew 2 and "8 pax. total" (§1.7, PDF p.14), 2 × 15-person liferafts (§5.6, p.28), 16 kn, LOA 19.50, LWL 17.40, max displ. 48 t, RINA class. **GA (p.72): Crew 4, Scientists 4+4, 16 knots.** **Weight estimate (p.99): crew 4+8, speed 12.0 kn, LBP 18.65, lightship 45.83 t; item 3.3 (p.105): 4 × 6-person liferafts.** Hydrostatics (pp.88–92) and **KN cross-curves tables** (pp.95–98, trims −0.5/0/+0.5) as text. Spec §1.1 (p.10): "In case of discrepancies between this Specification and the general arrangement, Specification shall prevail" |
| **NOAA SWATH** (1990) | ✅ OCR text | 60-person accommodation, ABS / USCG references, requirement-style statements |

**These are genuine, document-internal inconsistencies in PERSEUS**: persons on board, liferaft outfit, speed, and length.
That is exactly "conflicts propagating downstream", in real public documents, with no fabrication needed.

## 4. Rules: what is publicly verifiable now
| Rule | Status | Source |
|---|---|---|
| SOLAS II-1/12.1 collision bulkhead: ≥ min(0.05L, 10 m) and ≤ max(0.08L, 0.05L + 3 m) aft of FP | ✅ reputable secondary (Gard, citing SOLAS 2014 Ch II-1 Reg 12.1); class rule text (PRS) matches | gard.no, prs.pl |
| IS Code 2008 Part A 2.2: area 0–30° ≥ 0.055 m·rad, 0–40° (or θf) ≥ 0.09, 30–40° ≥ 0.03; GZ ≥ 0.20 m at ≥ 30°; max GZ at ≥ 25°; GM0 ≥ 0.15 m | ✅ German flag admin. (BSH) circular quoting the original text, plus multiple secondary sources | deutsche-flagge.de |
| SOLAS III/31.1: cargo-ship liferafts on either side with aggregate capacity for total POB (with variants) | ✅ secondary; applicability depends on GT and voyage | US 46 CFR 199 mirrors it |
| SOLAS II-2/13 two means of escape from machinery spaces | ⚠️ known rule; exact paragraph text still to be pulled | to fetch (IMO summaries) |
| SOLAS II-1/12 aft peak / machinery-space bulkheads, stern tube enclosure | ⚠️ known requirement; **sub-paragraph numbers to verify** | to fetch |
| DNV class rules (e.g. Pt.3 number of WT bulkheads) | ❓ needs a free Veracity login | ask a teammate to register |
| PVAG door clear width / accessible routes | ⚠️ public (US Access Board); not applicable to these vessels except in "what-if" mode | to fetch |

## 5. Critical constraints
- ⏱ About 33 build hours remain (Fri 23:00 → Sun 08:30 buffer → 10:00 deadline), **including sleep**.
- 🔒 Read-only originals, no Blender (setup file).
- ⚖️ Licences: PyMuPDF is **AGPL-3.0** (fine for an open hackathon repo; Meyer would need a commercial licence or a swap to
  pypdfium2 / pdfplumber for internal use, so say so in the docs). The Dana V PDF carries a confidentiality notice: do not
  commit it, and fetch it from the public URL instead.
- 🚢 None of the sample ships is a cruise ship. All are research or fishery vessels, so applicability logic is essential
  (e.g. Dana V "SP38" = special-purpose ship, SPS Code territory; PVAG/ADA do not apply). Turn this into a strength:
  the tool *knows when a rule does not apply* and says why.

## 6. Update 2026-11-06 23:15: read from sinceai.app (team page) and the Builder Field Guide
- ✅ Team **Clover**: Danial Mohseni (owner) + Leevi Nurmi. 2 people, building all of Saturday.
- ✅ **IP terms:** "Your team owns what you build. Meyer Turku can use it in its business."
- ✅ **The full Meyer challenge pack** `MeyerTurku_SinceAI2026 (3).zip` (144 KB, team-only, do not share) is on the team page. **Not yet read.** Download it before building, since it may change the plan.
- ✅ **Company judging criteria (Field Guide):** what was built during the event, whether it works, whether it answers the challenge; real-world relevance and business value; technical quality; feasibility; how well the team understands and explains its system; responsible handling of privacy, security and data.
- ✅ **Demo video:** YouTube only (public or unlisted), **ideally under 2 minutes**. Voters see only the video (not the repo).
- ✅ **Participant vote** Sun 10:00–12:00 (20 pairwise comparisons). **Finals:** ≤ 4 min live presentation + ≤ 6 min jury questions; finalists to the side of the stage at 13:00.
- ✅ **Source .zip** ≤ 100 MB, no node_modules or data files. Every member accepts the challenge terms personally.
- ✅ **Meyer Q&A:** Sat 09:00–12:00 and 14:30–18:00 at Joki (Showroom, floors 1–2).
- ✅ **Data rule:** don't send confidential data to external AI providers without permission → our offline/no-LLM default fits.
- ❌ **CSC LUMI/Aitta:** registration closed Fri 30 Oct and activation took days → **not available. Dropped.**

## 7. Update 2026-11-06 23:30: Meyer challenge presentation (`work/resources/originals/MEYER Turku Challenge Presentation_SinceAI 2026.pdf`)
- ✅ **Meyer's evaluation slide:** **Accuracy** (correctly identifies compliant vs non-compliant; minimises incorrect or misleading
  findings: *"Can we trust the assessment?"*) · **Design interpretation** (understands documents, drawings and/or 3D models; clearly
  highlights why something is not compliant) · **Quality & usability** (solid technical foundation; usability in an engineering
  context; clear demonstration of how it works). *"A robust foundation matters more than a polished UI."*
  → Plan impact: keep NOT_EVALUABLE/NOT_APPLICABLE instead of guessing (minimises misleading findings); show the evidence chain; keep the UI simple.
- ✅ The task: "assists our engineers in their day-to-day work and informs them of any issues found in the design." Rule list adds **Lloyd's** next to DNV.
- ✅ The featured design is the **Oregon State RCRV** (3D model needs Autodesk Navisworks). "You are not required to use the material provided by us."
  The RCRV GA PDFs (`osu-general-arrangement.pdf`, `RCRV_GlostenGeneralArrangement.pdf`) are PScript/Distiller output with **no text layer**
  (like GO SARS), so they'd need OCR. **Dana V stays primary**; RCRV is a stretch (S4: OCR the RCRV profile and run R1). `rcrv-particulars.pdf` has text (LOA 199.5 ft, LWL 184 ft, beam 41 ft, draft 12.5 ft).
- ✅ **Contacts:** Eric Jacobsen and **Mikko Vaahtoranta** (development engineers). Discord, and Joki on Saturday 08:00–19:00; Sunday from 08:00.
- ✅ The repo already has Codex-collected resources in `work/resources/` (26 PDFs + text + `REPORT.md`); those are git-ignored via `work/`.
