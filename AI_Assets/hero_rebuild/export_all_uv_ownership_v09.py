"""Export every body UV polygon so reused texels can be protected exactly."""
from pathlib import Path
import json
import bpy
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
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
    item = {"index": poly.index, "center": list(center), "uv": [list(uv_layer[loop_index].uv) for loop_index in poly.loop_indices]}
    for name in indices:
        values = [weights[name].get(index, 0.0) for index in poly.vertices]
        item[name] = sum(values) / len(values)
    polygons.append(item)
path = OUT / "all_body_uv_ownership_v09.json"
path.write_text(json.dumps({"texture_size": [4096, 4096], "polygons": polygons}), encoding="utf-8")
print(f"ALL_BODY_UV_OWNERSHIP={len(polygons)} polygons -> {path}")
