"""Offline CLI. Defaults demonstrate R1, not whole-vessel compliance."""
import hashlib
import json
from pathlib import Path
from typing import Annotated

import typer
from pymupdf import FileDataError, EmptyFileError

from src.app.paths import PROJECT_ROOT, work_path
from src.app.report import write_report
from src.engine.model import Finding
from src.engine.rules.r1 import evaluate
from src.engine.rules.r2 import evaluate as evaluate_r2
from src.extract.dana_accommodation import DanaAccommodation, extract_accommodation
from src.extract.dana_v import DanaDrawing, extract_dana_v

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
    typer.echo(f'R1 {finding.verdict}: {finding.arithmetic}')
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


@app.command()
def schema():
    """Print the shared Finding JSON schema for the other rule stream."""
    typer.echo(json.dumps(Finding.model_json_schema(), indent=2))


if __name__ == '__main__':
    app()
