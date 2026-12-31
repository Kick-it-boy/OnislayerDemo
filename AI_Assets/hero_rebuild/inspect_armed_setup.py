"""Read-only inspection of the animated hero before adding the sword rig."""
from pathlib import Path
import json
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-armed-v03"
OUT.mkdir(parents=True, exist_ok=True)
rig = bpy.data.objects.get("Hero_Rig")
mesh = bpy.data.objects.get("Hero_Surface")
if rig is None or rig.type != "ARMATURE" or mesh is None or mesh.type != "MESH":
    raise RuntimeError("Expected Hero_Rig and Hero_Surface in the loaded source project")

bones = []
for bone in rig.data.bones:
    matrix = bone.matrix_local
    bones.append({
        "name": bone.name,
        "parent": bone.parent.name if bone.parent else None,
        "head": list(bone.head_local),
        "tail": list(bone.tail_local),
        "matrix_local": [list(row) for row in matrix],
        "x_axis": list(matrix.to_3x3() @ Vector((1, 0, 0))),
        "y_axis": list(matrix.to_3x3() @ Vector((0, 1, 0))),
        "z_axis": list(matrix.to_3x3() @ Vector((0, 0, 1))),
        "use_deform": bone.use_deform,
    })

tracks = []
for track in rig.animation_data.nla_tracks if rig.animation_data else []:
    tracks.append({
        "name": track.name,
        "mute": track.mute,
        "strips": [{
            "name": strip.name,
            "action": strip.action.name if strip.action else None,
            "start": strip.frame_start,
            "end": strip.frame_end,
        } for strip in track.strips],
    })

world_points = [mesh.matrix_world @ Vector(corner) for corner in mesh.bound_box]
report = {
    "source": bpy.data.filepath,
    "bone_count": len(bones),
    "bones": bones,
    "mesh": mesh.name,
    "mesh_vertices": len(mesh.data.vertices),
    "mesh_triangles": sum(len(p.vertices) - 2 for p in mesh.data.polygons),
    "mesh_world_min": [min(p[i] for p in world_points) for i in range(3)],
    "mesh_world_max": [max(p[i] for p in world_points) for i in range(3)],
    "mesh_materials": [slot.material.name if slot.material else None for slot in mesh.material_slots],
    "mesh_modifiers": [{"name": m.name, "type": m.type} for m in mesh.modifiers],
    "active_action": rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None,
    "nla_tracks": tracks,
    "actions": [{"name": a.name, "frame_range": list(a.frame_range)} for a in bpy.data.actions],
    "collections": [c.name for c in bpy.data.collections],
}
(OUT / "inspect_input.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps({
    "source": report["source"], "bone_count": report["bone_count"],
    "mesh_vertices": report["mesh_vertices"], "mesh_triangles": report["mesh_triangles"],
    "mesh_world_min": report["mesh_world_min"], "mesh_world_max": report["mesh_world_max"],
    "mesh_materials": report["mesh_materials"], "active_action": report["active_action"],
    "nla_tracks": tracks, "report": str(OUT / "inspect_input.json")
}, ensure_ascii=False))
