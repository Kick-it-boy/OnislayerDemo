"""Build v23 from stable v16 with verified cloth fixes and smooth arm clearance.

Only coat weights, three sleeve islands and left upper-arm animation are changed.
Per-frame candidate poses are checked against both weapon meshes. A dynamic
program selects the smallest smooth sequence of collision-free outward angles.
"""
from pathlib import Path
from collections import deque, defaultdict
import json
import math
import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v16.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_KatanaClear_v23.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v23"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
mesh = body.data
weapons = [bpy.data.objects["Hero_Sword"], bpy.data.objects["Hero_Scabbard"]]
scene = bpy.context.scene
assert len(rig.data.bones) == 45 and len(mesh.vertices) == 18834

# Recover connected mesh islands without changing topology.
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

# The four secondary coat panels and rear-waist panel 46 must not inherit
# automatic limb weights. Their existing spring-bone weights are retained.
limb_names = {
    "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
}
coat_components = {21, 40, 46, 91, 117}
transferred = defaultdict(float)
reweighted = 0
for cid in sorted(coat_components):
    for index in components[cid]:
        vertex = mesh.vertices[index]
        original = {body.vertex_groups[g.group].name: g.weight for g in vertex.groups if g.weight > 1e-8}
        removed = sum(original.get(name, 0.0) for name in limb_names)
        if removed <= 1e-8:
            continue
        retained = {name: weight for name, weight in original.items() if name not in limb_names}
        retained["pelvis"] = retained.get("pelvis", 0.0) + removed
        for name in original:
            body.vertex_groups[name].add([index], 0.0, "REPLACE")
        for name, weight in retained.items():
            body.vertex_groups[name].add([index], weight, "REPLACE")
        for name in limb_names:
            transferred[name] += original.get(name, 0.0)
        reweighted += 1

# Gather the arm-bound inner sleeve toward the torso, away from the outboard
# katana. Hands, fingers and wrist-cuff islands retain their original geometry.
sleeve_components = {11, 24, 62}
sleeve_changed = []
for cid in sorted(sleeve_components):
    for index in components[cid]:
        vertex = mesh.vertices[index]
        x, y, z = vertex.co
        if not (x < 0.320 and 0.88 < z < 1.215):
            continue
        side_weight = max(0.0, min(1.0, (0.320 - x) / 0.120))
        side_weight = side_weight * side_weight * (3.0 - 2.0 * side_weight)
        lower_weight = max(0.0, min(1.0, (1.215 - z) / 0.120))
        lower_weight = lower_weight * lower_weight * (3.0 - 2.0 * lower_weight)
        delta = 0.025 * side_weight * lower_weight
        if delta > 1e-7:
            vertex.co.x -= delta
            sleeve_changed.append((index, delta))
mesh.update()


def reset_pose():
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)


def action_curves(action):
    result = []
    if hasattr(action, "fcurves"):
        try:
            result.extend(action.fcurves)
        except Exception:
            pass
    if not result:
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    bag = strip.channelbag(slot)
                    if bag:
                        result.extend(bag.fcurves)
    return result


def make_tree(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    evaluated_mesh = evaluated.to_mesh()
    points = [evaluated.matrix_world @ v.co for v in evaluated_mesh.vertices]
    polygons = [tuple(p.vertices) for p in evaluated_mesh.polygons]
    tree = BVHTree.FromPolygons(points, polygons, all_triangles=False)
    evaluated.to_mesh_clear()
    return tree


def overlap_count():
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    body_tree = make_tree(body, depsgraph)
    return {obj.name: len(body_tree.overlap(make_tree(obj, depsgraph))) for obj in weapons}


def local_outward_axis(pose):
    # Pose chain: parent_pose * inverse(parent_rest) * bone_rest * basis.
    parent_space = (pose.parent.matrix.to_3x3()
                    @ pose.parent.bone.matrix_local.to_3x3().inverted()
                    @ pose.bone.matrix_local.to_3x3())
    return (parent_space.inverted() @ Vector((0, 1, 0))).normalized()


def select_smooth(options, cyclic):
    magnitude_weight = 0.018
    transition_weight = 0.42
    starts = options[0] if cyclic else [None]
    best = None
    for start in starts:
        first_options = [start] if cyclic else options[0]
        costs = {angle: magnitude_weight * angle * angle for angle in first_options}
        previous = {angle: None for angle in first_options}
        backtrack = [previous]
        for frame in range(1, len(options)):
            current_costs = {}
            current_previous = {}
            for angle in options[frame]:
                prior = min(costs, key=lambda old: costs[old] + transition_weight * (angle - old) ** 2)
                current_costs[angle] = costs[prior] + transition_weight * (angle - prior) ** 2 + magnitude_weight * angle * angle
                current_previous[angle] = prior
            costs = current_costs
            backtrack.append(current_previous)
        if cyclic:
            end = min(costs, key=lambda angle: costs[angle] + transition_weight * (angle - start) ** 2)
            total = costs[end] + transition_weight * (end - start) ** 2
        else:
            end = min(costs, key=costs.get)
            total = costs[end]
        if best is None or total < best[0]:
            sequence = [end]
            for frame in range(len(options) - 1, 0, -1):
                sequence.append(backtrack[frame][sequence[-1]])
            sequence.reverse()
            best = (total, sequence)
    return best[1]


candidates = (-8, -6, -4, -2, 0, 2, 4, 6, 8, 10, 12, 15, 18, 22, 26)
animation_report = {}
for action_name, end, cyclic in (("A_Hero_Run", 25, True), ("A_Hero_Jump", 36, False)):
    reset_pose()
    action = bpy.data.actions[action_name]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    base_quaternions = {}
    zero_options = []
    baseline_total = 0
    for frame in range(1, end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        pose = rig.pose.bones["upperarm_l"]
        base = pose.rotation_quaternion.copy()
        base_quaternions[frame] = base
        axis = local_outward_axis(pose)
        valid = []
        frame_results = []
        for degrees in candidates:
            pose.rotation_quaternion = (Quaternion(axis, math.radians(-degrees)) @ base).normalized()
            counts = overlap_count()
            total = sum(counts.values())
            frame_results.append({"degrees": degrees, "overlaps": counts})
            if degrees == 0:
                baseline_total += total
            if total == 0:
                valid.append(degrees)
        pose.rotation_quaternion = base.copy()
        bpy.context.view_layer.update()
        if not valid:
            raise RuntimeError(f"No collision-free candidate: {action_name} frame {frame}: {frame_results}")
        zero_options.append(valid)
        print("CANDIDATES", action_name, frame, valid, flush=True)
    selected = select_smooth(zero_options, cyclic)
    for frame, degrees in enumerate(selected, 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        pose = rig.pose.bones["upperarm_l"]
        axis = local_outward_axis(pose)
        pose.rotation_quaternion = (Quaternion(axis, math.radians(-degrees)) @ base_quaternions[frame]).normalized()
        pose.keyframe_insert(data_path="rotation_quaternion", frame=frame, group="upperarm_l")
        counts = overlap_count()
        if sum(counts.values()) != 0:
            raise RuntimeError(f"Selected pose failed: {action_name} {frame} {degrees} {counts}")
    prefix = 'pose.bones["upperarm_l"].rotation_quaternion'
    for curve in action_curves(action):
        if curve.data_path == prefix:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    animation_report[action_name] = {
        "range": [1, end], "loop": cyclic,
        "baseline_overlap_pairs": baseline_total,
        "collision_free_candidate_angles": zero_options,
        "selected_outward_angles_deg": selected,
        "max_outward_deg": max(selected), "min_outward_deg": min(selected),
        "max_frame_to_frame_change_deg": max(abs(selected[i] - selected[i - 1]) for i in range(1, len(selected))),
    }
    print("SELECTED", action_name, selected, flush=True)

reset_pose()
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
rig.animation_data.action_slot = rig.animation_data.action.slots[0]
scene.frame_set(1)
bpy.context.view_layer.update()
if sum(overlap_count().values()) != 0:
    raise RuntimeError("Idle frame 1 is not clear")
for obj in weapons:
    for vertex in obj.data.vertices:
        assert len(vertex.groups) == 1 and abs(vertex.groups[0].weight - 1.0) < 1e-6
for vertex in mesh.vertices:
    assert abs(sum(g.weight for g in vertex.groups) - 1.0) < 0.002
settings = {
    "source": str(SOURCE), "output": str(OUTPUT),
    "coat_components": sorted(coat_components), "coat_vertices_reweighted": reweighted,
    "limb_weight_transferred_to_pelvis": dict(transferred),
    "secondary_spring_weights_preserved": True,
    "sleeve_components": sorted(sleeve_components),
    "sleeve_vertices_adjusted": len(sleeve_changed),
    "sleeve_max_medial_ease_m": max((value for _, value in sleeve_changed), default=0.0),
    "hand_and_cuff_geometry_preserved": True,
    "weapon_dimensions_preserved": True,
    "outward_axis": "Armature +Y; corrected parent-rest inverse conversion; negative angle abducts left arm",
    "angle_search_deg": list(candidates),
    "smooth_selection": "Minimize squared angle and frame-to-frame change; run uses cyclic closure",
    "animation": animation_report,
}
text = bpy.data.texts.get("KATANA_DYNAMIC_CLEARANCE.json") or bpy.data.texts.new("KATANA_DYNAMIC_CLEARANCE.json")
text.clear()
text.write(json.dumps(settings, indent=2))
body["left_waist_fabric_clearance"] = "Coat-only pelvis binding, medial sleeve ease, collision-aware smooth left-arm clearance"
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
path = OUT / "collision_aware_clearance_authoring.json"
path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(path), "reweightedCoatVertices": reweighted, "sleeveAdjusted": len(sleeve_changed)}, ensure_ascii=False), flush=True)
