"""Offline presentation of engine output; this module makes no verdict decisions."""
import base64
from html import escape
from pathlib import Path

import pymupdf

from src.app.paths import work_path
from src.engine.model import Finding
from src.engine.rules.r1 import window
from src.extract.dana_accommodation import DanaAccommodation
from src.extract.dana_v import DanaDrawing

SOURCE_URL = ('https://assets.publishing.service.gov.uk/media/68b051abfef950b0909c1773/'
              'TS_51.2025_Amendments_Convention_Safety_of_Life_at_Sea_1974.pdf#page=110')


def overlay(drawing: DanaDrawing, finding: Finding, png: bytes, *, detail=False) -> str:
    x0, y0, x1, y1 = drawing.profile_bbox
    view = (x0, y0, x1-x0, y1-y0)
    frame = next((e.frame for e in reversed(finding.evidence) if e.frame is not None), None)
    if detail and frame is not None:
        left = drawing.calibration.point_at(94)
        right = drawing.calibration.point_at(115)
        view = (left, max(y0, drawing.calibration.row_bbox[1]-170), right-left, 215)
    vb = ' '.join(f'{v:.4f}' for v in view)
    encoded = base64.b64encode(png).decode('ascii')
    shapes = []
    guide_top = drawing.calibration.row_bbox[1] - 145
    guide_bottom = drawing.calibration.row_bbox[3] + 25
    if finding.measured_value is not None and drawing.lpp_m and drawing.frame_spacing_m:
        bounds = window(drawing.lpp_m.value, drawing.lpp_m.value, drawing.frame_spacing_m.value)
        a = drawing.calibration.point_at(bounds.min_frame)
        b = drawing.calibration.point_at(bounds.max_frame)
        shapes.append(f'<rect id="allowed-window" x="{a:.4f}" y="{guide_top:.4f}" '
                      f'width="{b-a:.4f}" height="{guide_bottom-guide_top:.4f}" '
                      'fill="#0d9488" fill-opacity=".18" stroke="#0f766e" stroke-width=".8"/>')
    if frame is not None:
        x = drawing.calibration.point_at(frame)
        color = {'PASS': '#0f766e', 'FAIL': '#b91c1c'}.get(finding.verdict, '#475569')
        shapes.append(f'<line id="collision-bulkhead" x1="{x:.4f}" x2="{x:.4f}" '
                      f'y1="{guide_top-5:.4f}" y2="{guide_bottom:.4f}" '
                      f'stroke="{color}" stroke-width="1.5" stroke-dasharray="4 2"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" '
            'aria-label="Dana V profile with R1 position guides">'
            f'<image x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" '
            f'preserveAspectRatio="none" href="data:image/png;base64,{encoded}"/>'
            + ''.join(shapes) + '</svg>')


def accommodation_overlay(acc: DanaAccommodation, r2: Finding, png: bytes, clip: tuple) -> str:
    x0, y0, x1, y1 = clip
    color = {'PASS': '#0f766e', 'FAIL': '#b91c1c'}.get(r2.verdict, '#475569')
    encoded = base64.b64encode(png).decode('ascii')
    boxes = ''.join(
        f'<rect class="berth" x="{b.evidence.bbox[0]-2:.2f}" y="{b.evidence.bbox[1]-2:.2f}" '
        f'width="{b.evidence.bbox[2]-b.evidence.bbox[0]+4:.2f}" height="{b.evidence.bbox[3]-b.evidence.bbox[1]+4:.2f}" '
        f'fill="{color}" fill-opacity=".18" stroke="{color}" stroke-width=".8"><title>{escape(b.evidence.quote)}</title></rect>'
        for b in acc.berth_labels)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x0:.2f} {y0:.2f} {x1-x0:.2f} {y1-y0:.2f}" role="img" '
            'aria-label="Dana V accommodation with PERS. labels counted by R2">'
            f'<image x="{x0:.2f}" y="{y0:.2f}" width="{x1-x0:.2f}" height="{y1-y0:.2f}" preserveAspectRatio="none" '
            f'href="data:image/png;base64,{encoded}"/>{boxes}</svg>')


def r2_section(acc: DanaAccommodation, r2: Finding, svg: str) -> str:
    def val(i):
        return '—' if i.value is None else f'{i.value:g}' if isinstance(i.value, float) else str(i.value)
    inputs = ''.join(f'<tr><td>{escape(i.name)}</td><td>{escape(val(i))}</td><td class="{i.status}">{i.status}</td>'
                     f'<td>{escape(i.note or "")}</td></tr>' for i in r2.inputs)
    steps = ''.join(f'<li><code>{escape(t)}</code></li>' for t in r2.arithmetic_steps)
    facts = [e for e in r2.evidence if e.quote not in ('1 PERS.', '2 PERS.')]
    rows = ''.join(f'<tr><td>{escape(e.quote or "")}</td><td>{e.page}</td>'
                   f'<td>{escape(", ".join(f"{n:.0f}" for n in e.bbox))}</td></tr>' for e in facts)
    warn = ''.join(f'<p class="warning">{escape(w)}</p>' for w in r2.warnings)
    margin = '' if r2.margin is None else f' · margin {r2.margin:+.0f} persons'
    return (f'<section id="r2"><h2>R2 · Accommodation consistency</h2>'
            f'<p><strong>{escape(r2.clause)}</strong> · <span class="metric {r2.verdict}" style="font-size:22px">{r2.verdict}</span>{margin}</p>'
            f'{warn}<p class="muted">{escape(r2.applicability_reason)}</p>'
            f'<div class="scroll"><table><thead><tr><th>Input</th><th>Value</th><th>Status</th><th>Note</th></tr></thead><tbody>{inputs}</tbody></table></div>'
            f'<ol>{steps}</ol><div class="drawing">{svg}</div>'
            f'<p class="muted">Boxes: the {len(acc.berth_labels)} PERS. labels counted as berths.</p>'
            f'<div class="scroll"><table><thead><tr><th>Quote</th><th>Page</th><th>Bbox (PDF pt)</th></tr></thead><tbody>{rows}</tbody></table></div>'
            f'<ul>{"".join(f"<li>{escape(a)}</li>" for a in r2.assumptions)}</ul></section>')


def write_report(pdf: Path, drawing: DanaDrawing, finding: Finding, output_dir: Path,
                 accommodation: DanaAccommodation | None = None, r2: Finding | None = None) -> None:
    with pymupdf.open(pdf) as doc:
        pixmap = doc[drawing.page-1].get_pixmap(matrix=pymupdf.Matrix(1.7, 1.7),
                                               clip=pymupdf.Rect(drawing.profile_bbox))
        png = pixmap.tobytes('png')
    overview, detail = overlay(drawing, finding, png), overlay(drawing, finding, png, detail=True)
    work_path(output_dir/'profile.png').write_bytes(png)
    work_path(output_dir/'overlay.svg').write_text(overview, encoding='utf-8')
    r2_html = ''
    if accommodation is not None and r2 is not None and accommodation.berth_labels:
        boxes = [b.evidence.bbox for b in accommodation.berth_labels]
        clip = (min(b[0] for b in boxes) - 60, min(b[1] for b in boxes) - 60,
                max(b[2] for b in boxes) + 60, max(b[3] for b in boxes) + 60)
        with pymupdf.open(pdf) as doc:
            acc_png = doc[0].get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), clip=pymupdf.Rect(clip)).tobytes('png')
        acc_svg = accommodation_overlay(accommodation, r2, acc_png, clip)
        work_path(output_dir/'accommodation.svg').write_text(acc_svg, encoding='utf-8')
        r2_html = r2_section(accommodation, r2, acc_svg)
    measured = '—' if finding.measured_value is None else f'{finding.measured_value:.2f} m'
    margin = '—' if finding.margin is None else f'{finding.margin:+.2f} m'
    assumptions = ''.join(f'<li>{escape(a)}</li>' for a in finding.assumptions)
    warnings = ''.join(f'<p class="warning">{escape(w)}</p>' for w in finding.warnings)
    def location(e):
        return '—' if e.bbox is None else ', '.join(f'{n:.2f}' for n in e.bbox)

    rows = ''.join(f'<tr><td>{escape(e.document)}</td><td>{e.page}</td>'
                   f'<td>{escape('—' if e.frame is None else f'{e.frame:g}')}</td><td>{escape(location(e))}</td>'
                   f'<td>{escape(e.quote or e.method)}</td></tr>' for e in finding.evidence)
    def value(i):
        return '—' if i.value is None else f'{i.value:g}' if isinstance(i.value, float) else str(i.value)
    input_rows = ''.join(f'<tr><td>{escape(i.name)}</td><td>{escape(value(i))} {escape(i.unit or "")}</td>'
                         f'<td class="{i.status}">{i.status}{"" if i.required else " (optional)"}</td>'
                         f'<td>{escape(i.note or "")}</td></tr>' for i in finding.inputs)
    steps = ''.join(f'<li><code>{escape(t)}</code></li>' for t in finding.arithmetic_steps)
    blockers = ''.join(f'<li>{escape(t)}</li>' for t in finding.missing_inputs)
    # A final PASS/FAIL needs every input verified; the A1-A4 benchmark assumptions are not verified facts.
    assumed_basis = any(i.status in ('ASSUMED', 'RANGE') for i in finding.inputs)
    shown_verdict = f'PROVISIONAL {finding.verdict}' if assumed_basis and finding.verdict in ('PASS', 'FAIL') else finding.verdict
    scenario = 'HYPOTHETICAL' if any('HYPOTHETICAL' in a for a in finding.assumptions) else 'AS-DRAWN MARKERS'
    html = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Plimsoll · Dana V · R1</title><style>
:root{{color-scheme:light;font-family:system-ui,sans-serif;color:#162b3a;background:#eef3f3}}
*{{box-sizing:border-box}} body{{margin:0}} main{{max-width:1220px;margin:auto;padding:36px 24px 64px}}
header{{border-bottom:2px solid #173749;padding-bottom:22px;margin-bottom:26px}}
.brand{{font-weight:750;letter-spacing:.12em;color:#0f766e}} h1{{font-size:36px;line-height:1.15;margin:14px 0}}
h2{{font-size:21px;margin:0 0 16px}} p{{line-height:1.55}} .label{{font-size:12px;letter-spacing:.08em;font-weight:700}}
.basis{{background:#fff6df;border-left:4px solid #ba7b15;padding:12px 18px}}
.summary{{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;margin:24px 0}}
.metric{{font:600 30px ui-monospace,monospace;margin-top:8px}} .PASS{{color:#0f766e}} .FAIL{{color:#b91c1c}}
section{{background:white;padding:24px;margin:20px 0;border:1px solid #dbe4e6}}
svg{{display:block;width:100%;height:auto;background:white}} .drawing{{padding:12px}}
.detail{{max-width:760px;margin:auto}} code{{font:14px ui-monospace,monospace;overflow-wrap:anywhere}}
.warning{{color:#815716;font-weight:650}} li{{margin:9px 0;line-height:1.45}}
table{{border-collapse:collapse;width:100%;font-size:13px}} td,th{{text-align:left;border-bottom:1px solid #dde5e7;padding:10px}}
.prov{{font-style:italic;font-weight:500;border:1px dashed currentColor;padding:2px 8px}} .CONFIRMED{{color:#0f766e;font-weight:650}} .ASSUMED{{color:#815716;font-weight:650}} .MISSING{{color:#b91c1c;font-weight:650}}
.scroll{{overflow:auto}} .muted{{color:#536672;font-size:13px}} a{{color:#0f766e}}
@media(max-width:650px){{main{{padding:20px 12px}}h1{{font-size:28px}}section{{padding:16px}}.summary{{gap:10px}}.metric{{font-size:22px}}}}
</style></head><body><main>
<header><div class="brand">PLIMSOLL / R1</div><h1>The rule, drawn onto Dana V.</h1>
<p>Collision-bulkhead longitudinal position · {scenario} · drawing page {drawing.page}</p></header>
<div class="basis"><strong>{finding.mode}</strong> · {escape(finding.applicability_reason.removeprefix('BENCHMARK ONLY: '))}</div>
<div class="summary"><div><div class="label">NUMERIC RESULT</div><div class="metric {finding.verdict}{' prov' if assumed_basis else ''}">{shown_verdict}</div></div>
<div><div class="label">AFT OF ASSUMED FP</div><div class="metric">{measured}</div></div>
<div><div class="label">SIGNED MARGIN</div><div class="metric">{margin}</div></div></div>
{warnings}<section><h2>Clause & arithmetic</h2><p><strong>{escape(finding.clause)}</strong> · {escape(finding.limit)}</p>
<p><code>{escape(finding.arithmetic)}</code></p>{f'<ol>{steps}</ol>' if steps else ''}<p class="muted">{escape(finding.rule_edition)} · Source grade: {finding.source_grade}
· <a href="{SOURCE_URL}">Primary text, PDF page 110</a></p></section>
<section class="drawing"><h2>Profile overview</h2>{overview}<p class="muted">Green band: allowed longitudinal interval under the benchmark basis.
Dashed guide: evaluated frame position, not a traced structural boundary.</p></section>
<section><h2>Bow detail</h2><div class="detail">{detail}</div></section>
<section><h2>Inputs ({finding.mode.lower()} mode)</h2><div class="scroll"><table><thead><tr><th>Input</th><th>Value</th><th>Status</th><th>Note</th></tr></thead><tbody>{input_rows}</tbody></table></div>
{f'<p><strong>Blocking a real verdict:</strong></p><ul>{blockers}</ul>' if blockers else ''}</section>
<section><h2>Assumptions to confirm</h2><ul>{assumptions or '<li>Statutory basis has not been established.</li>'}</ul></section>
{r2_html}<section><h2>Source evidence</h2><div class="scroll"><table><thead><tr><th>Document</th><th>Page</th><th>Frame</th><th>Bbox (PDF pt)</th><th>Quote / method</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="muted">SHA-256: <code>{drawing.sha256}</code><br>Confidence {finding.confidence:.2f} describes extraction, not compliance probability.
WT labels were visually checked by Codex; marine-engineer sign-off remains open.</p></section>
<footer class="muted">Offline report · no external assets or AI calls · originals unchanged · R1 position only</footer>
</main></body></html>'''
    work_path(output_dir/'report.html').write_text(html, encoding='utf-8')
