"""Planning spike (not application code): reproduces the Dana V facts cited in docs/plan.

Run:  python3 -I research/spike_dana_v.py designs/23007-01-101-0110-01-R2-14-General-arrangement.pdf
Reads only; writes nothing.
"""
import re
import statistics
import sys
from collections import Counter, defaultdict

import pymupdf

page = pymupdf.open(sys.argv[1])[0]
words = page.get_text("words")

# 1) CAD layers
print("OCG layers:", len(page.parent.get_ocgs()))
layers = Counter(d.get("layer") for d in page.get_drawings())
for name in ("Door_WT", "Doors", "Stairs-railing", "Lifesaving", "Frameline"):
    print(f"  {name:15s} {layers.get(name, 0)} paths")

# 2) Frame calibration on the profile row (largest numeric row in the top band)
rows = defaultdict(list)
for w in words:
    if re.fullmatch(r"-?\d{1,3}", w[4]) and w[1] < 800:
        rows[round(w[1])].append(w)
row = max(rows.values(), key=len)
xs = [(w[0] + w[2]) / 2 for w in row]
fs = [int(w[4]) for w in row]
mx, mf = statistics.mean(xs), statistics.mean(fs)
k = sum((x - mx) * (f - mf) for x, f in zip(xs, fs)) / sum((x - mx) ** 2 for x in xs)
b = mf - k * mx
resid = max(abs(k * x + b - f) for x, f in zip(xs, fs))
print(f"profile: {1 / k:.3f} pt/frame (0.6 m @1:150 = {600 / 150 / 25.4 * 72:.3f}), residual {resid:.4f} frame")

# 3) WT bulkhead labels under the profile
wt = sorted(round(k * (w[0] + w[2]) / 2 + b, 2) for w in words if w[4] == "WT" and w[1] < 800)
print("WT frames:", wt)

# 4) SOLAS II-1/12.1 window (assumptions: L = LPP = 67.40 m, FP at frame LPP/0.6, frame 0 = AP)
L, spacing = 67.40, 0.60
d = L - max(wt) * spacing
lo, hi = min(0.05 * L, 10.0), max(0.08 * L, 0.05 * L + 3.0)
print(f"collision bhd d = {d:.2f} m, window [{lo:.2f}, {hi:.2f}] -> {'PASS' if lo <= d <= hi else 'FAIL'}, margin {min(d - lo, hi - d):.2f} m")

# 5) Berths
lines = [" ".join(s["text"] for s in l["spans"]).strip()
         for blk in page.get_text("dict")["blocks"] for l in blk.get("lines", [])]
c = Counter(t for t in lines if re.match(r"^\d\s*PERS", t))
print("berth labels:", dict(c), "-> berths", sum(int(t[0]) * n for t, n in c.items()))
