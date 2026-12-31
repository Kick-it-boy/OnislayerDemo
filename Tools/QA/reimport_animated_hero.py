"""Round-trip the animated FBX through a clean Blender scene and audit it."""
from pathlib import Path
import json
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "AI_Assets/hero_rebuild/OniHero_Rebuilt_Rigged_Animated_v02.fbx"
OUTPUT = ROOT / "Saved/QA/hero-animation-v02/fbx_roundtrip.json"
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for action in list(bpy.data.actions):
    bpy.data.actions.remove(action)
bpy.ops.import_scene.fbx(filepath=str(SOURCE), use_anim=True)
bpy.context.view_layer.update()
armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if len(armatures) != 1 or len(meshes) != 1:
    raise RuntimeError(f"Unexpected round-trip objects: {len(armatures)} armatures, {len(meshes)} meshes")
mesh = meshes[0]
points = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
minimum = [min(p[i] for p in points) for i in range(3)]
maximum = [max(p[i] for p in points) for i in range(3)]
report = {
    "source": str(SOURCE),
    "armatures": [{"name": o.name, "bones": len(o.data.bones), "scale": list(o.scale)} for o in armatures],
    "meshes": [{"name": o.name, "vertices": len(o.data.vertices), "triangles": sum(len(p.vertices)-2 for p in o.data.polygons), "materials": [m.name for m in o.data.materials if m], "bounds_min": minimum, "bounds_max": maximum, "dimensions": [maximum[i]-minimum[i] for i in range(3)], "vertex_groups": len(o.vertex_groups)} for o in meshes],
    "actions": [{"name": a.name, "range": list(a.frame_range)} for a in bpy.data.actions],
}
if report["armatures"][0]["bones"] != 22:
    raise RuntimeError("Round-trip bone count mismatch")
if not (1.7 < report["meshes"][0]["dimensions"][2] < 2.1):
    raise RuntimeError("Round-trip height mismatch")
for clip in ("Idle", "Run", "Jump"):
    if not any(clip in action["name"] for action in report["actions"]):
        raise RuntimeError("Missing round-trip clip " + clip)
OUTPUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps(report))
