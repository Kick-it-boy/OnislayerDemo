"""Read-only all-frame BVH scan for the explicitly loaded katana character."""
from pathlib import Path
from collections import Counter
from collections import deque
import json
import sys
import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
version = args[0] if args else "18"
SOURCE = ROOT / f"OniHero_Rebuilt_KatanaClear_v{version}.blend"
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
OUT = ROOT.parent.parent / "Saved" / "QA" / f"hero-katana-v{version}"
OUT.mkdir(parents=True, exist_ok=True)
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
weapons = [bpy.data.objects["Hero_Sword"], bpy.data.objects["Hero_Scabbard"]]
scene = bpy.context.scene

adjacency = [[] for _ in body.data.vertices]
for edge in body.data.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(body.data.vertices)
cid = 0
for start in range(len(body.data.vertices)):
    if component_of[start] >= 0:
        continue
    queue = deque([start])
    component_of[start] = cid
    while queue:
        index = queue.popleft()
        for other in adjacency[index]:
            if component_of[other] < 0:
                component_of[other] = cid
                queue.append(other)
    cid += 1


def bvh(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    points = [evaluated.matrix_world @ v.co for v in mesh.vertices]
    polygons = [tuple(p.vertices) for p in mesh.polygons]
    tree = BVHTree.FromPolygons(points, polygons, all_triangles=False)
    return tree, points, polygons, evaluated

report = {"source": str(SOURCE), "fps": scene.render.fps, "frames_per_action": {}, "actions": {}, "intersections": []}
for name, end in (("A_Hero_Idle_Breath", 121), ("A_Hero_Run", 25), ("A_Hero_Jump", 36)):
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)
    action = bpy.data.actions[name]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    maximum = {"Hero_Sword": 0, "Hero_Scabbard": 0}
    nonzero_frames = {"Hero_Sword": [], "Hero_Scabbard": []}
    for frame in range(1, end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        depsgraph = bpy.context.evaluated_depsgraph_get()
        body_tree, body_points, body_polygons, body_eval = bvh(body, depsgraph)
        for weapon in weapons:
            weapon_tree, _, _, weapon_eval = bvh(weapon, depsgraph)
            overlaps = body_tree.overlap(weapon_tree)
            count = len(overlaps)
            maximum[weapon.name] = max(maximum[weapon.name], count)
            if count:
                nonzero_frames[weapon.name].append(frame)
                indices = sorted({pair[0] for pair in overlaps})
                weights = Counter()
                components = Counter()
                for polygon_index in indices:
                    components[component_of[body_polygons[polygon_index][0]]] += 1
                    for vertex_index in body_polygons[polygon_index]:
                        for group in body.data.vertices[vertex_index].groups:
                            weights[body.vertex_groups[group.group].name] += group.weight
                centers = [sum((body_points[i] for i in body_polygons[p]), Vector()) / len(body_polygons[p]) for p in indices]
                report["intersections"].append({
                    "action": name, "frame": frame, "weapon": weapon.name,
                    "overlap_pairs": count, "body_polygons": len(indices),
                    "components": components.most_common(),
                    "dominant_body_weights": weights.most_common(12),
                    "bounds_min": [min(p[i] for p in centers) for i in range(3)],
                    "bounds_max": [max(p[i] for p in centers) for i in range(3)],
                })
            weapon_eval.to_mesh_clear()
        body_eval.to_mesh_clear()
    report["frames_per_action"][name] = end
    report["actions"][name] = {"maximum_overlap_pairs": maximum, "nonzero_frames": nonzero_frames}
    print("SCAN", name, json.dumps(report["actions"][name]), flush=True)
report["total_overlap_pairs"] = sum(item["overlap_pairs"] for item in report["intersections"])
report["all_frames_clear"] = not report["intersections"]
path = OUT / "full_motion_clipping_scan.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_FULL_SCAN=" + json.dumps({"report": str(path), "allFramesClear": report["all_frames_clear"], "totalOverlapPairs": report["total_overlap_pairs"]}), flush=True)
