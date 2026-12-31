"""Summarize mesh islands relevant to hair and coat secondary-motion regions."""
from pathlib import Path
import json

root = Path(__file__).resolve().parent
report = json.loads((root.parent.parent / "Saved/QA/hero-secondary-v11/input_structure.json").read_text(encoding="utf-8"))
components = report["components"]
hair = [c for c in components if c["max"][2] > 1.34 and c["vertices"] >= 4]
coat = [c for c in components if c["max"][2] < 1.24 and c["min"][2] > 0.60 and c["vertices"] >= 8]
for title, items in (("HAIR_CANDIDATES", hair), ("COAT_CANDIDATES", coat)):
    print(title, len(items))
    for c in items:
        print(json.dumps({k: c[k] for k in ("component", "vertices", "center", "min", "max", "dominant_average_weights")}, ensure_ascii=False))
