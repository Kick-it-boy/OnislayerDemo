"""Summarize mesh islands implicated by the all-frame collision scan."""
from pathlib import Path
from collections import defaultdict
import json
import sys

root = Path(__file__).resolve().parent
version = sys.argv[1] if len(sys.argv) > 1 else "20"
qa = root.parent.parent / "Saved" / "QA"
scan = json.loads((qa / f"hero-katana-v{version}" / "full_motion_clipping_scan.json").read_text(encoding="utf-8"))
structure = json.loads((qa / "hero-secondary-v11" / "input_structure.json").read_text(encoding="utf-8"))
components = {item["component"]: item for item in structure["components"]}
cases = defaultdict(list)
for item in scan["intersections"]:
    for cid, faces in item["components"]:
        cases[cid].append((item["action"], item["frame"], item["weapon"], faces))
for cid in sorted(cases):
    print(json.dumps({"geometry": components[cid], "collisionCases": cases[cid][:16], "caseCount": len(cases[cid])}, ensure_ascii=False))
