#!/usr/bin/env bash
# Download the public sample documents listed in Meyer's challenge brief into designs/, then verify checksums.
# Run once on a fresh clone. The guard hook blocks Claude from doing this; run it yourself in a terminal.
set -euo pipefail
cd "$(dirname "$0")/../designs"
fetch() { [ -f "$2" ] || curl -fL --retry 3 -o "$2" "$1"; }
fetch "https://www.hi.no/resources/04650-Rev.H-General-Arrangement-GO-SARS.pdf"                                   04650_Rev.H_General_Arrangement_GO_SARS.pdf
fetch "https://dana.dtu.dk/-/media/subsites/dana/23007-01-101-0110-01-r2-14-general-arrangement.pdf"              23007-01-101-0110-01-R2-14-General-arrangement.pdf
fetch "https://www.atlanticship.dk/wp-content/uploads/2020/03/9281-ga-plan-2017117-01-model-anynomized.pdf"       9281-ga-plan-2017117-01-model-anynomized.pdf
fetch "https://repository.library.noaa.gov/view/noaa/30507/noaa_30507_DS1.pdf"                                   noaa_30507_DS1.pdf
fetch "http://www.perseus-net.eu/assets/media/PDF/deliverables/6790.4_Final.pdf"                                  6790.4_Final.pdf
chmod a-w ./*.pdf
sha256sum -c CHECKSUMS.txt || echo "WARNING: a download differs from the files checksummed on 2026-11-06 (the source may have been updated)."
