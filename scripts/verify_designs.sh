#!/usr/bin/env bash
# Prove the Meyer/sample design originals are untouched: compares against designs/CHECKSUMS.txt.
set -euo pipefail
cd "$(dirname "$0")/../designs"
sha256sum -c CHECKSUMS.txt
