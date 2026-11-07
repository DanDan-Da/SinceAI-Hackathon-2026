"""Offline CLI. Defaults demonstrate R1, not whole-vessel compliance."""
import hashlib
import json
from pathlib import Path
from typing import Annotated

import typer
from pymupdf import FileDataError, EmptyFileError

from src.app.paths import PROJECT_ROOT, work_path
from src.app.report import write_report
from src.app.overlay import build_payload, render_html, render_png
from src.engine.engine import EngineError, check as engine_check, scan as engine_scan
from src.engine.expr import ExpressionError
from src.engine.loader import RuleError, load_rules
from src.engine.model import Finding
from src.engine.ship import ShipError, load_ship
from src.engine.rules.r1 import evaluate
from src.engine.rules.r2 import evaluate as evaluate_r2
from src.extract.dana_accommodation import DanaAccommodation, extract_accommodation
from src.extract.dana_v import DanaDrawing, extract_dana_v
from src.engine.consistency import check_consistency
from src.extract.perseus import extract_perseus

app = typer.Typer(no_args_is_help=True, help='Plimsoll: evidence-backed, offline drawing checks.')


def output_folder(path: Path) -> Path:
    output = work_path(path)
    output.mkdir(parents=True, exist_ok=True)
    return output


def emit(pdf: Path, drawing: DanaDrawing, accommodation: DanaAccommodation, output_dir: Path,
         assume_demo_basis: bool, what_if_frame: float | None) -> None:
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if digest != drawing.sha256 or digest != accommodation.sha256:
        raise ValueError('PDF hash differs from the reviewed extraction')
    finding = evaluate(drawing, assume_demo_basis=assume_demo_basis, what_if_frame=what_if_frame)
    r2 = evaluate_r2(accommodation)
    findings = [finding, r2]
    output = output_folder(output_dir)
    work_path(output/'extraction.json').write_text(drawing.model_dump_json(indent=2)+'\n', encoding='utf-8')
    work_path(output/'accommodation.json').write_text(accommodation.model_dump_json(indent=2)+'\n', encoding='utf-8')
    work_path(output/'findings.json').write_text(json.dumps([f.model_dump(mode='json') for f in findings], indent=2)+'\n', encoding='utf-8')
    write_report(pdf, drawing, finding, output, accommodation, r2)
    shown = f'PROVISIONAL {finding.verdict}' if finding.verdict in ('PASS', 'FAIL') and any(i.status in ('ASSUMED', 'RANGE') for i in finding.inputs) else finding.verdict
    typer.echo(f'R1 {shown}: {finding.arithmetic}')
    typer.echo(f'R2 {r2.verdict}: {r2.arithmetic}')
    typer.echo(f'Report: {output / "report.html"}')
    verdicts = {f.verdict for f in findings}
    if 'FAIL' in verdicts:
        raise typer.Exit(1)
    if 'NOT_EVALUABLE' in verdicts:
        raise typer.Exit(2)


def invalid(exc: Exception) -> None:
    typer.echo(f'Cannot evaluate: {exc}', err=True)
    raise typer.Exit(2)


@app.command()
def demo(output_dir: Annotated[Path, typer.Option(help='Output inside work/.')] = Path('work/demo'),
         what_if_frame: Annotated[float | None, typer.Option(help='Hypothetical collision-bulkhead frame.')] = None):
    """Run the reviewed Dana V benchmark under the explicitly labelled demo assumptions."""
    try:
        drawing = DanaDrawing.model_validate_json((PROJECT_ROOT/'data/extracted/dana-v.json').read_text(encoding='utf-8'))
        accommodation = DanaAccommodation.model_validate_json(
            (PROJECT_ROOT/'data/extracted/dana-v-accommodation.json').read_text(encoding='utf-8'))
        emit(PROJECT_ROOT/'data/samples/dana-v.pdf', drawing, accommodation, output_dir, True, what_if_frame)
    except (OSError, ValueError, FileDataError, EmptyFileError) as exc:
        invalid(exc)


@app.command()
def ingest(pdf: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
           output_dir: Annotated[Path, typer.Option()] = Path('work/ingest')):
    """Extract Dana V facts and locations from a working PDF; no compliance verdict."""
    try:
        drawing = extract_dana_v(pdf)
        output = output_folder(output_dir)
        work_path(output/'extraction.json').write_text(drawing.model_dump_json(indent=2)+'\n', encoding='utf-8')
        typer.echo(f'Extracted {len(drawing.bulkheads)} WT marks: {output / "extraction.json"}')
    except (OSError, ValueError, FileDataError, EmptyFileError) as exc:
        invalid(exc)


@app.command()
def check(pdf: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
          output_dir: Annotated[Path, typer.Option()] = Path('work/check'),
          assume_demo_basis: Annotated[bool, typer.Option(help='Explicitly accept the Dana benchmark L/FP/applicability/bow assumptions.')] = False,
          what_if_frame: Annotated[float | None, typer.Option()] = None):
    """Extract and check R1. Unconfirmed statutory basis returns NOT_EVALUABLE."""
    try:
        emit(pdf, extract_dana_v(pdf), extract_accommodation(pdf), output_dir, assume_demo_basis, what_if_frame)
    except (OSError, ValueError, FileDataError, EmptyFileError) as exc:
        invalid(exc)


def _overrides(items: list[str]) -> dict:
    out = {}
    for item in items:
        name, sep, raw = item.partition('=')
        if not sep or not name.strip() or not raw.strip():
            raise ValueError(f'--set expects name=value, got {item!r}')
        try:
            out[name.strip()] = float(raw)
        except ValueError:
            out[name.strip()] = raw.strip()
    return out


def _frames(spec: str) -> range:
    lo, sep, hi = spec.partition(':')
    if not sep:
        raise ValueError('--scan expects first:last, for example 95:112')
    return range(int(lo), int(hi) + 1)


def _extras(r) -> list[str]:
    """Always show the assumed ranges and what would settle the result, for anything that is not a verified verdict."""
    f = r.finding
    lines = []
    if f.provisional:
        lines.append('  assumed: ' + '; '.join(f.provisional.assumed))
    elif f.conditional:
        lines.append('  assumed: ' + '; '.join(f'{i.name}: {i.value}' for i in f.inputs if i.status in ('ASSUMED', 'RANGE')))
    if f.settle_with:
        lines.append('  what would settle it: ' + '; '.join(f.settle_with))
    return lines


def _line(r) -> str:
    f = r.finding
    detail = r.pass_when or ('' if r.outcome in ('PASS', 'FAIL') or r.outcome.startswith('PROVISIONAL') else f.arithmetic)
    margin = '' if f.margin is None else f' margin {f.margin:+.3f} {f.unit or ""}'.rstrip()
    return f'{r.outcome}{margin} {detail}'.rstrip()


@app.command('check-ship')
def check_ship(ship: Annotated[Path, typer.Option(exists=True, dir_okay=False, help='Ship file (YAML).')],
               rules: Annotated[Path, typer.Option(help='Folder of rule files (YAML).')] = PROJECT_ROOT / 'rules',
               output_dir: Annotated[Path, typer.Option(help='Output inside work/.')] = Path('work/check-ship'),
               set_: Annotated[list[str], typer.Option('--set', help='Override a fact, e.g. bulb_projection=0.2 (native unit).')] = [],
               scan: Annotated[str | None, typer.Option(help='Scan a rule over first:last, e.g. 95:112.')] = None,
               assume_demo_basis: Annotated[bool, typer.Option(help='Run in BENCHMARK mode: assumed inputs may support a verdict.')] = False):
    """Check a ship file against every rule file. Exit 0 only when every outcome is a verified PASS; unknown or assumed inputs never give a final verdict."""
    try:
        ship_file, ruleset, overrides = load_ship(ship), load_rules(rules), _overrides(set_)
        mode = 'BENCHMARK' if assume_demo_basis else None
        results = []
        for rule in (r for r in ruleset.values() if r.kind == 'expression'):     # consistency rules run via check-docs
            if scan and rule.scan_input:
                rows = engine_scan(rule, ship_file, _frames(scan), overrides, mode)
                for r in rows:
                    typer.echo(f'{rule.id} frame {r.frame} {_line(r)}')
                safe = [r.frame for r in rows if r.outcome in ('PASS', 'PROVISIONAL_PASS')]
                final = all(r.outcome == 'PASS' for r in rows if r.frame in safe)
                typer.echo(f'{rule.id} frames {"" if final else "provisionally "}safe for every value in the unknown ranges: {", ".join(map(str, safe)) or "none"}')
                for line in _extras(engine_check(rule, ship_file, overrides, mode)):     # the ship's assumptions, not the scanned frame
                    typer.echo(line)
                results += rows
            else:
                r = engine_check(rule, ship_file, overrides, mode)
                typer.echo(f'{rule.id} {_line(r)}')
                for line in _extras(r):
                    typer.echo(line)
                results.append(r)
        output = output_folder(output_dir)
        work_path(output/'findings.json').write_text(
            json.dumps([r.finding.model_dump(mode='json') for r in results], indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError, ShipError, RuleError, EngineError, ExpressionError) as exc:
        invalid(exc)
    outcomes = {r.outcome for r in results}
    if outcomes & {'FAIL', 'PROVISIONAL_FAIL'}:
        raise typer.Exit(1)
    if outcomes - {'PASS'}:          # provisional pass, depends on, not evaluable: nothing is settled
        raise typer.Exit(2)


@app.command('check-docs')
def check_docs(pdf: Annotated[Path, typer.Argument(exists=True, dir_okay=False, help='PERSEUS 6790.4 PDF (designs/6790.4_Final.pdf).')],
               rules: Annotated[Path, typer.Option(help='Folder of rule files (YAML).')] = PROJECT_ROOT / 'rules',
               output_dir: Annotated[Path, typer.Option(help='Output inside work/.')] = Path('work/check-docs')):
    """R3: list every disagreement between the documents of one ship, with both sources. Exit 0 only when every outcome is a verified PASS."""
    try:
        rule = load_rules(rules).get('R3')
        if rule is None:
            raise ValueError(f'No R3 consistency rule in {rules}')
        report = check_consistency(rule, list(extract_perseus(pdf).claims))
        for r in report.results:
            typer.echo(f'{r.rule_id} {r.outcome} {r.finding.arithmetic}')
            for w in r.finding.warnings:
                typer.echo(f'    note: {w}')
        for name in report.no_claims:
            typer.echo(f'{rule.id}.{name} NOT_EVALUABLE no document states it (no evidence, no finding)')
        output = output_folder(output_dir)
        work_path(output/'findings.json').write_text(
            json.dumps([r.finding.model_dump(mode='json') for r in report.results], indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError, RuleError, FileDataError, EmptyFileError) as exc:
        invalid(exc)
    outcomes = {r.outcome for r in report.results}
    if outcomes & {'FAIL', 'PROVISIONAL_FAIL'}:
        raise typer.Exit(1)
    if outcomes - {'PASS'} or report.no_claims:
        raise typer.Exit(2)


@app.command()
def overlay(ship: Annotated[Path, typer.Option(exists=True, dir_okay=False, help='Ship file (YAML).')],
            pdf: Annotated[Path, typer.Option(exists=True, dir_okay=False, help='Drawing to draw on.')],
            rules: Annotated[Path, typer.Option(help='Folder of rule files (YAML).')] = PROJECT_ROOT / 'rules',
            rule: Annotated[str | None, typer.Option(help='Rule id; default: the first rule that declares an overlay.')] = None,
            page: Annotated[int, typer.Option(help='PDF page, 1-based.')] = 1,
            clip: Annotated[str | None, typer.Option(help='Crop in PDF points: x0,y0,x1,y1.')] = None,
            frames: Annotated[str | None, typer.Option(help='Candidate frames, e.g. 4,5,7 (default: around the ship file value).')] = None,
            output_dir: Annotated[Path, typer.Option(help='Output inside work/.')] = Path('work/overlay'),
            assume_demo_basis: Annotated[bool, typer.Option(help='BENCHMARK mode for the engine column.')] = False):
    """Write overlay.html: click two known frames on the drawing and the rule's window is drawn on it."""
    try:
        ship_file, ruleset = load_ship(ship), load_rules(rules)
        chosen = ruleset.get(rule) if rule else next((r for r in ruleset.values() if r.overlay), None)
        if chosen is None or not chosen.overlay:
            raise ValueError(f'No rule with an overlay{f" named {rule}" if rule else ""} in {rules}')
        box = tuple(float(v) for v in clip.split(',')) if clip else None
        if box is not None and len(box) != 4:
            raise ValueError('--clip expects x0,y0,x1,y1')
        if frames:
            candidates = [int(v) for v in frames.split(',')]
        else:
            fact = ship_file.get(chosen.scan_input)
            if fact is None or not isinstance(fact.value, (int, float)):
                raise ValueError(f'The ship file has no value for {chosen.scan_input}: pass --frames')
            candidates = [int(fact.value) + d for d in range(-3, 4)]
        mode = 'BENCHMARK' if assume_demo_basis else None
        payload = build_payload(chosen, ship_file, candidates, mode=mode)
        png = render_png(pdf, page, box)
        output = output_folder(output_dir)
        work_path(output/'overlay.html').write_text(render_html(payload, png), encoding='utf-8')
        typer.echo(f'Overlay: {output / "overlay.html"}')
    except (OSError, ValueError, IndexError, ShipError, RuleError, EngineError, ExpressionError, FileDataError, EmptyFileError, RuntimeError) as exc:
        invalid(exc)


@app.command()
def schema():
    """Print the shared Finding JSON schema for the other rule stream."""
    typer.echo(json.dumps(Finding.model_json_schema(), indent=2))


if __name__ == '__main__':
    app()
