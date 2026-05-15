"""Build apps/scorecard.html by inlining the rankings data into the template.

Reads:   data/rankings.json   (column-oriented pandas-style dump)
Writes:  apps/scorecard.html

Run from the repo root:
    python3 scripts/build_scorecard.py
"""

import json
import os
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data" / "rankings.json"
TEMPLATE = REPO / "scripts" / "scorecard.template.html"
OUT = REPO / "apps" / "scorecard.html"


def main() -> None:
    raw = json.loads(DATA.read_text())

    # Pivot column-oriented JSON ({col: {row_idx: value}}) into row records,
    # deduped on (PLP, Item). Both Top100From=Baseline and Top100From=LPO
    # can hold the same (PLP, Item) row with identical rank values.
    n = len(raw["Item"])
    seen: set[tuple[str, str]] = set()
    rows = []
    for i in range(n):
        s = str(i)
        item = raw["Item"][s]
        plp = raw["PLP"][s]
        key = (plp, item)
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "Item": item,
            "IMAGE_URL": raw["IMAGE_URL"][s],
            "Base": raw["Baseline"][s],
            "P":    raw["Popularity"][s],
            "T":    raw["Trendiness"][s],
            "E":    raw["Engagement"][s],
            "PT":   raw["Popularity+Trendiness"][s],
            "PE":   raw["Popularity+Engagement"][s],
            "TE":   raw["Trendiness+Engagement"][s],
            "PTE":  raw["Popularity+Trendiness+Engagement"][s],
            "PLP":  plp,
        })

    print(f"Deduped: {len(rows)} unique (PLP, Item) rows")
    data_json = json.dumps(rows, separators=(",", ":"))

    template = TEMPLATE.read_text()
    html = template.replace("__DATA__", data_json)
    OUT.write_text(html)
    print(f"Wrote {len(html):,} bytes to {OUT}")


if __name__ == "__main__":
    main()
