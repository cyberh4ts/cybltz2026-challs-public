"""Submit the correct cell for every photo and print the score and flag.

Usage: python sol/solve.py [base_url]   (default http://localhost:8080)
"""

import json
import sys
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/")
# Cell index = row * cols + col, counted from 0 at the top-left.
# Point rounds take a list of [x, y] clicks, as fractions of the image width and height.
# Decoy photos (untouched) are answered with an empty list.
PICKS = [
    [4],
    [7, 13],
    [],
    [[0.55, 0.67]],
    [12],
    [17],
    [12],
    [7, 8],
    [[0.80, 0.42], [0.46, 0.74]],
    [],
    [13],
    [23],
]

req = urllib.request.Request(
    f"{BASE}/api/submit",
    data=json.dumps({"picks": PICKS}).encode(),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(req) as res:
    result = json.load(res)
print(f"score: {result.get('score', 'below the pass mark')} / {result['total']}")
print(f"flag: {result.get('flag', '(not earned)')}")
