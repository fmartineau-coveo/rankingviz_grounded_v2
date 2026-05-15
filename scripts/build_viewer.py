"""Build apps/rankings_viewer.html by inlining the rankings data into the template.

Reads:   data/rankings.json   (column-oriented pandas-style dump)
Writes:  apps/rankings_viewer.html

Run from the repo root:
    python3 scripts/build_viewer.py
"""

import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = REPO / "data" / "rankings.json"
TEMPLATE = REPO / "scripts" / "viewer.template.html"
OUT = REPO / "apps" / "rankings_viewer.html"


def main() -> None:
    raw = json.loads(DATA.read_text())
    data_json = json.dumps(raw, separators=(",", ":"))
    template = TEMPLATE.read_text()
    html = template.replace("__DATA__", data_json)
    OUT.write_text(html)
    print(f"Wrote {len(html):,} bytes to {OUT}")


if __name__ == "__main__":
    main()
