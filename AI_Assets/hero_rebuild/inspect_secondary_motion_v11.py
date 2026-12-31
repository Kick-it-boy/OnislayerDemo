"""Read-only structure inspection for restrained hair and robe secondary motion."""
from pathlib import Path
from collections import deque, Counter
import json
import bpy

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-secondary-v11"
OUT.mkdir(parents=True, exist_ok=True)
EXPECTED = (ROOT / "OniHero_Rebuilt_Armed_v10.blend").resolve()
if Path(bpy.data.filepath).resolve() != EXPECTED:
    raise RuntimeError(f"Load the expected source explicitly: {EXPECTED}")

rig = bpy.data.objects.get("Hero_Rig")
body = bpy.data.objects.get("Hero_Surface")
if rig is None or body is None:
    raise RuntimeError("Hero_Rig and Hero_Surface are required")

mesh = body.data
adjacency = [[] for _ in mesh.vertices]
for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
seen = set()
components = []
for start in range(len(mesh.vertices)):
    if start in seen:
        continue
    queue = deque([start])
    seen.add(start)
    indices = []
    while queue:
        index = queue.popleft()
        indices.append(index)
        for other in adjacency[index]:
            if other not in seen:
                seen.add(other)
                queue.append(other)
    points = [mesh.vertices[i].co for i in indices]
    center = sum(points, points[0].__class__((0, 0, 0))) / len(points)
    weight_counter = Counter()
    for i in indices:
        for group in mesh.vertices[i].groups:
            weight_counter[body.vertex_groups[group.group].name] += group.weight
    dominant = [(name, round(weight / len(indices), 4)) for name, weight in weight_counter.most_common(5)]
    components.append({
        "component": len(components),
        "vertices": len(indices),
        "center": [round(v, 5) for v in center],
        "min": [round(min(p[i] for p in points), 5) for i in range(3)],
        "max": [round(max(p[i] for p in points), 5) for i in range(3)],
        "dominant_average_weights": dominant,
        "sample_indices": indices[:12],
    })
components.sort(key=lambda item: item["vertices"], reverse=True)

materials = []
for slot in body.material_slots:
    materials.append(slot.material.name if slot.material else None)

report = {
    "blender_version": bpy.app.version_string,
    "source": bpy.data.filepath,
    "objects": [{"name": obj.name, "type": obj.type, "vertices": len(obj.data.vertices) if obj.type == "MESH" else None} for obj in bpy.context.scene.objects],
    "body_vertices": len(mesh.vertices),
    "body_edges": len(mesh.edges),
    "body_polygons": len(mesh.polygons),
    "materials": materials,
    "modifiers": [{"name": mod.name, "type": mod.type} for mod in body.modifiers],
    "vertex_groups": [group.name for group in body.vertex_groups],
    "bones": [{"name": bone.name, "parent": bone.parent.name if bone.parent else None, "head": list(bone.head_local), "tail": list(bone.tail_local)} for bone in rig.data.bones],
    "actions": [{"name": action.name, "range": list(action.frame_range)} for action in bpy.data.actions],
    "components": components,
}
path = OUT / "input_structure.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps({"report": str(path), "components": len(components), "largest": components[:20]}, ensure_ascii=False))
