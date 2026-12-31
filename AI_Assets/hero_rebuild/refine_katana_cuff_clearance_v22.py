"""Gather two small wrist-cuff islands medially to clear the scabbard."""
from pathlib import Path
from collections import deque
import json
import bpy

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v21.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_KatanaClear_v22.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v22"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
body = bpy.data.objects["Hero_Surface"]
mesh = body.data
rig = bpy.data.objects["Hero_Rig"]
adjacency = [[] for _ in mesh.vertices]
for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(mesh.vertices)
components = []
for start in range(len(mesh.vertices)):
    if component_of[start] >= 0:
        continue
    cid = len(components)
    queue = deque([start])
    component_of[start] = cid
    indices = []
    while queue:
        index = queue.popleft()
        indices.append(index)
        for other in adjacency[index]:
            if component_of[other] < 0:
                component_of[other] = cid
                queue.append(other)
    components.append(indices)
changed = []
for cid in (79, 122):
    for index in components[cid]:
        mesh.vertices[index].co.x -= 0.018
        changed.append(index)
mesh.update()
settings = {
    "source": str(SOURCE), "output": str(OUTPUT),
    "cuff_components": [79, 122], "cuff_vertices_adjusted": len(changed),
    "medial_offset_m": 0.018,
    "arm_animation_weights_weapon_dimensions_and_secondary_motion_preserved": True,
}
text = bpy.data.texts["KATANA_DYNAMIC_CLEARANCE.json"]
previous = json.loads(text.as_string())
settings["previous_dynamic_clearance"] = previous
text.clear()
text.write(json.dumps(settings, indent=2))
for pose in rig.pose.bones:
    pose.location = (0, 0, 0)
    from mathutils import Quaternion
    pose.rotation_quaternion = Quaternion()
    pose.scale = (1, 1, 1)
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
rig.animation_data.action_slot = rig.animation_data.action.slots[0]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
path = OUT / "cuff_clearance_authoring.json"
path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(path), "cuffVertices": len(changed)}, ensure_ascii=False))
