"""Fix katana clipping with a small carry adjustment and local fabric clearance.

Input is v12. Weapon dimensions and rigid bindings are preserved by one common
rest-space rigid transform. Only eligible left-waist fabric vertices are moved;
hands, forearms, face, body weights, materials and animation channels are kept.
"""
from pathlib import Path
import json
import math
import sys
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
version = args[0] if args and args[0] in {"14", "15", "16"} else "13"
SOURCE = ROOT / "OniHero_Rebuilt_Katana_v12.blend"
OUTPUT = ROOT / f"OniHero_Rebuilt_KatanaClear_v{version}.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / f"hero-katana-v{version}"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
sword = bpy.data.objects["Hero_Sword"]
scabbard = bpy.data.objects["Hero_Scabbard"]
assert len(rig.data.bones) == 45
assert len(body.data.vertices) == 18834


def action_curves(action):
    curves = []
    if hasattr(action, "fcurves"):
        try:
            curves.extend(action.fcurves)
        except Exception:
            pass
    if not curves:
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    bag = strip.channelbag(slot)
                    if bag:
                        curves.extend(bag.fcurves)
    return curves


def animation_snapshot():
    result = []
    for action in bpy.data.actions:
        if not action.name.startswith("A_Hero_"):
            continue
        for curve in action_curves(action):
            result.append((action.name, curve.data_path, curve.array_index, [(float(k.co.x), float(k.co.y), k.interpolation) for k in curve.keyframe_points]))
    return sorted(result)


original_animation = animation_snapshot()
original_body_groups = [group.name for group in body.vertex_groups]
original_dimensions = {
    "blade_length_m": sword["blade_length_m"],
    "handle_length_m": sword["handle_length_m"],
    "scabbard_length_m": scabbard["scabbard_length_m"],
}
old_sword_matrix = rig.data.bones["weapon_sword"].matrix_local.copy()
old_scabbard_matrix = rig.data.bones["weapon_scabbard"].matrix_local.copy()
old_mouth = old_scabbard_matrix.translation.copy()
carry_offset = Vector((0.035, -0.020, 0.0)) if version in {"15", "16"} else Vector((0.085, -0.065, 0.015)) if version == "14" else Vector((0.055, -0.025, 0.0))
new_mouth = old_mouth + carry_offset
axis_y = Vector((0.020, 0.980, -0.19)).normalized() if version in {"15", "16"} else Vector((0.24, 0.958, -0.19)).normalized() if version == "14" else Vector((0.23, 0.963, -0.19)).normalized()
axis_x = Vector((1, 0, 0))
axis_x = (axis_x - axis_y * axis_x.dot(axis_y)).normalized()
axis_z = axis_x.cross(axis_y).normalized()
new_basis = Matrix((axis_x, axis_y, axis_z)).transposed().to_4x4()
new_basis.translation = new_mouth
new_sword_inv = new_basis.inverted()

# Move the rigid meshes and their two rest bones by exactly the same transform.
for obj, old_matrix in ((sword, old_sword_matrix), (scabbard, old_scabbard_matrix)):
    to_local = old_matrix.inverted()
    for vertex in obj.data.vertices:
        vertex.co = new_basis @ (to_local @ vertex.co)
    obj.data.update()

bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for name in ("weapon_scabbard", "weapon_sword"):
    bone = rig.data.edit_bones[name]
    bone.head = new_mouth
    bone.tail = new_mouth + axis_y * 0.15
    bone.align_roll(axis_z)
bpy.ops.object.mode_set(mode="OBJECT")
for name in ("weapon_scabbard", "weapon_sword"):
    actual = rig.data.bones[name].matrix_local
    error = max(abs(actual[row][col] - new_basis[row][col]) for row in range(4) for col in range(4))
    assert error < 1e-4, (name, error)

# Select fabric only. Arm and hand weights are explicit exclusion signals, since
# automatic weights also assigned some coat faces to thigh/forearm bones.
eligible = []
for vertex in body.data.vertices:
    p = vertex.co
    max_x = 0.315 if version == "16" else 0.47
    if not (0.055 < p.x < max_x and -0.31 < p.y < 0.42 and 0.67 < p.z < 1.12):
        continue
    if version != "16":
        weights = {body.vertex_groups[group.group].name: group.weight for group in vertex.groups}
        arm_weight = sum(weights.get(name, 0.0) for name in ("hand_l", "lowerarm_l", "upperarm_l", "clavicle_l"))
        if arm_weight > 0.12:
            continue
    eligible.append(vertex.index)
eligible_set = set(eligible)
adjacency = [[] for _ in body.data.vertices]
for edge in body.data.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)

displacements = {index: Vector() for index in eligible}
for index in eligible:
    vertex = body.data.vertices[index]
    local = new_sword_inv @ vertex.co
    candidates = []
    # Handle, guard and the body-adjacent portion of the scabbard. Radii include
    # additional cloth clearance rather than only the visible metal/lacquer.
    volumes = []
    if -0.30 < local.y < -0.008:
        volumes.append((0.045, 0.049, 0.0))
    if -0.020 < local.y < 0.040:
        volumes.append((0.065, 0.059, 0.0))
    if -0.010 < local.y < 0.46:
        t = max(0.0, min(1.0, local.y / 0.775))
        center_z = -0.0245 * t * t
        volumes.append((0.052, 0.057, center_z))
    for radius_x, radius_z, center_z in volumes:
        dx = local.x
        dz = local.z - center_z
        level = math.sqrt((dx / radius_x) ** 2 + (dz / radius_z) ** 2)
        if level >= 1.0:
            continue
        if version in {"15", "16"}:
            # Gather fabric medially, creating a channel between body and hand.
            target_x = -radius_x * 1.04
            target_z = local.z
        else:
            if level < 1e-6:
                direction = Vector((-1.0, 0.0))
            else:
                direction = Vector((dx / radius_x, dz / radius_z)).normalized()
            target_x = direction.x * radius_x * 1.04
            target_z = center_z + direction.y * radius_z * 1.04
        delta_local = Vector((target_x - local.x, 0.0, target_z - local.z))
        delta_world = new_basis.to_3x3() @ delta_local
        if delta_world.length <= (0.082 if version in {"15", "16"} else 0.060):
            candidates.append(delta_world)
    if candidates:
        displacements[index] = max(candidates, key=lambda delta: delta.length)

# Relax the displacement field into neighboring fabric to avoid a sharp dent.
for _ in range(3):
    relaxed = {}
    for index in eligible:
        current = displacements[index]
        neighbors = [displacements[other] for other in adjacency[index] if other in eligible_set]
        if neighbors:
            average = sum(neighbors, Vector()) / len(neighbors)
            relaxed[index] = current * (0.85 if version in {"15", "16"} else 0.72) + average * (0.15 if version in {"15", "16"} else 0.28)
        else:
            relaxed[index] = current
    displacements = relaxed

changed = []
for index, delta in displacements.items():
    if delta.length > 1e-6:
        body.data.vertices[index].co += delta
        changed.append((index, delta.length))
body.data.update()
assert animation_snapshot() == original_animation
assert [group.name for group in body.vertex_groups] == original_body_groups
assert sword["blade_length_m"] == original_dimensions["blade_length_m"]
assert sword["handle_length_m"] == original_dimensions["handle_length_m"]
assert scabbard["scabbard_length_m"] == original_dimensions["scabbard_length_m"]
for obj in (sword, scabbard):
    for vertex in obj.data.vertices:
        assert len(vertex.groups) == 1 and abs(vertex.groups[0].weight - 1.0) < 1e-6

sword["clipping_clearance_version"] = int(version)
scabbard["clipping_clearance_version"] = int(version)
body["left_waist_fabric_clearance"] = "Local rest-space clearance around katana handle, guard and scabbard; arm/hand vertices excluded"
settings = {
    "source": str(SOURCE),
    "carry_offset_m": list(carry_offset),
    "new_mouth_m": list(new_mouth),
    "new_axis_y": list(axis_y),
    "fabric_vertices_changed": len(changed),
    "fabric_max_displacement_m": max((length for _, length in changed), default=0.0),
    "fabric_mean_displacement_m": sum(length for _, length in changed) / len(changed) if changed else 0.0,
    "weapon_dimensions_preserved": original_dimensions,
    "animation_and_weights_preserved": True,
}
text = bpy.data.texts.get("KATANA_CLEARANCE.json") or bpy.data.texts.new("KATANA_CLEARANCE.json")
text.clear()
text.write(json.dumps(settings, indent=2))
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
report_path = OUT / "clipping_fix_authoring.json"
report_path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(report_path), "fabricChanged": len(changed), "maxDisplacement": settings["fabric_max_displacement_m"]}, ensure_ascii=False))
