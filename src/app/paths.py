"""Keep every generated artifact in work/, including through symlinks."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def work_path(path: Path) -> Path:
    candidate = path if path.is_absolute() else PROJECT_ROOT / path
    resolved = candidate.resolve()
    if not resolved.is_relative_to(PROJECT_ROOT / 'work'):
        raise ValueError('Generated output must stay inside the project work/ directory')
    return resolved
