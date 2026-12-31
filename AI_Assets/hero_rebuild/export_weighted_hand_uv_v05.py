"""Export exact hand UVs from existing hand-bone weights, excluding sleeves."""
from pathlib import Path
import json
import bpy
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
body = bpy.data.objects["Hero_Surface"]
mesh = body.data
uv_layer = mesh.uv_layers.active.data
indices = {name: body.vertex_groups[name].index for name in ("hand_l", "hand_r")}
weights = {name: {} for name in indices}
for vertex in mesh.vertices:
    for group in vertex.groups:
        for name, index in indices.items():
            if group.group == index:
                weights[name][vertex.index] = group.weight
polygons = []
for poly in mesh.polygons:
    center = body.matrix_world @ poly.center
    for name in ("hand_l", "hand_r"):
        values = [weights[name].get(index, 0.0) for index in poly.vertices]
        if values and sum(values)/len(values) >= 0.35 and 0.65 <= center.z <= 0.915:
            polygons.append({"index": poly.index, "region": name, "center": list(center), "mean_hand_weight": sum(values)/len(values), "uv": [list(uv_layer[loop_index].uv) for loop_index in poly.loop_indices]})
report = {"texture_size": [4096, 4096], "polygons": polygons}
(OUT / "weighted_hand_uv_v05.json").write_text(json.dumps(report), encoding="utf-8")
print("WEIGHTED_HAND_UV=" + json.dumps({name: {"polygons": sum(p["region"] == name for p in polygons), "max_mean_weight": max([p["mean_hand_weight"] for p in polygons if p["region"] == name], default=0)} for name in ("hand_l", "hand_r")}))
