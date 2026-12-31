"""Read-only per-frame search for minimal extra upper-arm clearance angles."""
from pathlib import Path
import json
import math
import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v21.blend"
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError("Load v21 explicitly")
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v21"
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
weapons = [bpy.data.objects["Hero_Sword"], bpy.data.objects["Hero_Scabbard"]]
scene = bpy.context.scene


def reset_pose():
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)


def tree(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    points = [evaluated.matrix_world @ v.co for v in mesh.vertices]
    polygons = [tuple(p.vertices) for p in mesh.polygons]
    result = BVHTree.FromPolygons(points, polygons, all_triangles=False)
    evaluated.to_mesh_clear()
    return result


def overlap_count():
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    body_tree = tree(body, depsgraph)
    return {obj.name: len(body_tree.overlap(tree(obj, depsgraph))) for obj in weapons}

report = {"source": str(SOURCE), "cases": []}
for name, frames in (("A_Hero_Run", (5, 6, 21, 22)), ("A_Hero_Jump", (10, 36))):
    reset_pose()
    action = bpy.data.actions[name]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    for frame in frames:
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        pose = rig.pose.bones["upperarm_l"]
        base = pose.rotation_quaternion.copy()
        parent_space = pose.parent.matrix.to_3x3() @ pose.bone.matrix_local.to_3x3()
        local_axis = (parent_space.inverted() @ Vector((0, 1, 0))).normalized()
        candidates = []
        for degrees in (0, 2, -2, 4, -4, 6, -6, 8, -8, 10, -10, 12, -12, 15, -15, 18):
            pose.rotation_quaternion = (Quaternion(local_axis, math.radians(-degrees)) @ base).normalized()
            counts = overlap_count()
            candidates.append({"extra_outward_deg": degrees, "overlaps": counts, "hand_head": list(rig.pose.bones["hand_l"].head)})
            pose.rotation_quaternion = base.copy()
            bpy.context.view_layer.update()
        case = {"action": name, "frame": frame, "candidates": candidates}
        report["cases"].append(case)
        print("PROBE", name, frame, json.dumps(candidates), flush=True)
path = OUT / "arm_clearance_angle_probe.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_PROBE=" + str(path))
