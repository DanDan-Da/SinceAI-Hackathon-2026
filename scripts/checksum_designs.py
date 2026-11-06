#!/usr/bin/env python3
"""Write or verify SHA-256 hashes of everything in designs/.

Usage:
    python scripts/checksum_designs.py            # write designs/CHECKSUMS.txt
    python scripts/checksum_designs.py --verify   # verify against it
"""
import argparse
import hashlib
import sys
from pathlib import Path

DESIGNS = Path(__file__).resolve().parent.parent / "designs"
CHECKSUMS = DESIGNS / "CHECKSUMS.txt"
IGNORED = {CHECKSUMS.name, ".DS_Store", ".gitkeep"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def current() -> dict[str, str]:
    return {
        p.relative_to(DESIGNS).as_posix(): sha256(p)
        for p in sorted(DESIGNS.rglob("*"))
        if p.is_file() and p.name not in IGNORED
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verify", action="store_true", help="verify instead of write")
    args = ap.parse_args()
    now = current()

    if not args.verify:
        CHECKSUMS.write_text("".join(f"{h}  {n}\n" for n, h in now.items()))
        print(f"Wrote {len(now)} hashes to {CHECKSUMS}")
        return 0

    if not CHECKSUMS.exists():
        print(f"ERROR: {CHECKSUMS} not found; run without --verify first", file=sys.stderr)
        return 2
    recorded = {}
    for line in CHECKSUMS.read_text().splitlines():
        if line.strip():
            h, n = line.split("  ", 1)
            recorded[n] = h
    bad = False
    for n in sorted(recorded.keys() | now.keys()):
        if n not in now:
            print(f"MISSING   {n}"); bad = True
        elif n not in recorded:
            print(f"NEW       {n}"); bad = True
        elif recorded[n] != now[n]:
            print(f"MODIFIED  {n}"); bad = True
    print("FAILED" if bad else f"OK ({len(now)} files verified)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
