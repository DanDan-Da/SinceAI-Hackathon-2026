# 09 · Risk register

| # | Risk | Likelihood | Impact | Prevention | Recovery |
|---|---|---|---|---|---|
| 1 | Run out of time before Sun 10:00 | High | Fatal | Critical path + MVP freeze at Sat 18:00; submit at 09:30 | Use the cut list (doc 07); submit whatever passes tests plus a video of it |
| 2 | Wrong rule text or limits (paywalled SOLAS/DNV) | Med | High (accuracy is criterion #1) | `rules/SOURCES.md` grades each clause; only encode verified limits; quote the source in the docstring | Mark the rule `unverified` in the report; never claim beyond the source |
| 3 | Load-line length L and the FP position differ from LPP/frame 112.33 (A1/A2) | Med | Med | State the assumptions on every R1 result; show a sensitivity (± 1 % L) | The WARN status already communicates low margin; let the engineer enter L |
| 4 | Frame calibration fails on other views/drawings | Med | High | Per-view least squares with a residual threshold (> 0.05 frame → NOT_EVALUABLE) | Manual view bbox in the layer-map YAML |
| 5 | Layer naming differs per design office (Dana V vs 9281) | High | Med | Layer-map YAML per drawing family | Fallback to text labels ("WT", "W.T.") |
| 6 | "WT" label ≠ actual bulkhead line (label offset) | Low | Med | Cross-check the label x against vertical steel strokes in the profile; require agreement within 0.5 frame | Report the label-only confidence (< 1.0) |
| 7 | KG not derivable from the PERSEUS weight estimate | Med | Med | Spike the weight-table parse early (T14) | Output the max-allowable-KG curve; pass/fail NOT_EVALUABLE with the reason |
| 8 | PERSEUS GA p.72 is an image (person counts) | Certain | Low | tesseract on the crop | Hand-verified fact with `user_input` provenance, shown as such |
| 9 | LLM hallucinated facts | Med | High | Quote-or-reject string match; the LLM never sets a status | `--no-llm` mode |
| 10 | Sample ships aren't cruise ships, so applicability gets mis-stated | Med | Med | An applicability gate with an explicit reason; the SP38 / SPS Code note | Prefer NOT_APPLICABLE over a wrong PASS |
| 11 | Licence: PyMuPDF AGPL | Certain | Low (hackathon) / Med (Meyer adoption) | Disclose in the README; isolate behind the `ingest/` interface | Swap to pypdfium2 later |
| 12 | Dana V confidentiality notice | Low | Med | Don't commit PDFs; fetch from the public URL; show only crops in the video | Blur or replace with 9281 in the public video if Meyer objects |
| 13 | Design originals modified | Low | High | Hook + chmod + checksums + Docker `:ro` mount | `verify_designs.sh`, re-fetch |
| 14 | The demo machine fails live | Low | High | Offline, a pre-rendered report, the video | Second laptop / USB |
| 15 | Scope creep (MARPOL, 3D, web app) | High | High | Doc 04 "will NOT build"; MVP freeze | The cut list |
| 16 | Hook too strict (blocks legit reads) | Low | Low | 12 allowed-command tests | Adjust the regex, add a test |
| 17 | Since AI dashboard/IP terms contain a constraint we haven't seen | Med | Med | ❓ ask the user to paste the Field Guide / IP terms now | Adapt the licence/README |
