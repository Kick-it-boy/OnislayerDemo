"""Refine the existing katana to common real-world proportions, preserving v11.

Only Hero_Sword and Hero_Scabbard mesh coordinates are changed. The hero, all
45 rig bones, all animation channels, materials and rigid weapon weights stay
unchanged. Save to a new v12 Blend.
"""
from pathlib import Path
import json
import math
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_Secondary_v11.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_Katana_v12.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v12"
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
assert len(sword.data.vertices) == 6634
assert len(scabbard.data.vertices) == 7554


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
            keys = [(float(k.co.x), float(k.co.y), k.interpolation) for k in curve.keyframe_points]
            result.append((action.name, curve.data_path, curve.array_index, keys))
    return sorted(result)


original_animation = animation_snapshot()
original_body_groups = [group.name for group in body.vertex_groups]
original_sword_materials = [slot.material.name for slot in sword.material_slots]
original_scabbard_materials = [slot.material.name for slot in scabbard.material_slots]

# The mesh vertices are in armature space. The rigid weapon bones' rest matrices
# recover the authoring coordinates: +Y from guard/mouth toward the tip.
sword_to_local = rig.data.bones["weapon_sword"].matrix_local.inverted()
scabbard_to_local = rig.data.bones["weapon_scabbard"].matrix_local.inverted()
sword_from_local = rig.data.bones["weapon_sword"].matrix_local.copy()
scabbard_from_local = rig.data.bones["weapon_scabbard"].matrix_local.copy()

HANDLE_OLD = 0.298
HANDLE_NEW = 0.260
BLADE_OLD = 0.751 - 0.026
BLADE_NEW = 0.750
SCABBARD_OLD = 0.759
SCABBARD_NEW = 0.780
HANDLE_SCALE = HANDLE_NEW / HANDLE_OLD
BLADE_SCALE = BLADE_NEW / BLADE_OLD
SCABBARD_SCALE = SCABBARD_NEW / SCABBARD_OLD

blade_vertex_indices = set()
for polygon in sword.data.polygons:
    material_name = sword.data.materials[polygon.material_index].name
    if material_name in {"M_Katana_Steel", "M_Katana_Edge"}:
        blade_vertex_indices.update(polygon.vertices)
assert len(blade_vertex_indices) > 100

# Component-wide measurements keep annuli and fittings coherent; scaling only
# their outer vertices would distort the guard and washers.
original_sword_local = [sword_to_local @ vertex.co for vertex in sword.data.vertices]
adjacency = [[] for _ in sword.data.vertices]
for edge in sword.data.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(sword.data.vertices)
component_info = []
for start in range(len(sword.data.vertices)):
    if component_of[start] >= 0:
        continue
    cid = len(component_info)
    stack = [start]
    component_of[start] = cid
    indices = []
    while stack:
        index = stack.pop()
        indices.append(index)
        for other in adjacency[index]:
            if component_of[other] < 0:
                component_of[other] = cid
                stack.append(other)
    points = [original_sword_local[index] for index in indices]
    component_info.append({
        "min_y": min(point.y for point in points),
        "max_y": max(point.y for point in points),
        "center_y": sum(point.y for point in points) / len(points),
        "radial_max": max(max(abs(point.x), abs(point.z)) for point in points),
    })
scabbard_vertex_materials = [set() for _ in scabbard.data.vertices]
for polygon in scabbard.data.polygons:
    material_name = scabbard.data.materials[polygon.material_index].name
    for index in polygon.vertices:
        scabbard_vertex_materials[index].add(material_name)

counts = {"handle": 0, "blade": 0, "tsuba": 0, "habaki": 0, "unchanged_fittings": 0}
for vertex in sword.data.vertices:
    local = sword_to_local @ vertex.co
    y = local.y
    if vertex.index in blade_vertex_indices:
        t = max(0.0, min(1.0, (y - 0.026) / 0.710))
        old_center = -0.033 * t * t
        old_half_width = 0.022 * (1.0 - 0.36 * t**4)
        profile_z = (local.z - old_center) / max(old_half_width, 1e-6)
        # 3.20 cm motohaba, approximately 2.46 cm near the kissaki.
        new_half_width = 0.016 * (1.0 - 0.23 * t**4)
        new_center = -0.024 * t * t
        if y > 0.745:  # The authored tip is a single vertex at y=.751, z=-.038.
            t = 1.0
            profile_z = 0.0
            new_center = -0.026
        local.y = 0.026 + (y - 0.026) * BLADE_SCALE
        local.z = new_center + profile_z * new_half_width
        counts["blade"] += 1
    elif y <= -0.012:
        local.y = y * HANDLE_SCALE
        counts["handle"] += 1
    else:
        component = component_info[component_of[vertex.index]]
        if component["min_y"] >= -0.012 and component["max_y"] <= 0.008 and component["radial_max"] > 0.040:
            # Tsuba: approximately 10.4 x 8.8 cm -> 8.84 x 7.48 cm.
            local.x *= 0.85
            local.z *= 0.85
            counts["tsuba"] += 1
        elif (component["min_y"] >= 0.009 and component["max_y"] <= 0.036
              and component["center_y"] > 0.015 and component["radial_max"] <= 0.032):
            # Habaki follows the narrower blade, while seppa remains unchanged.
            local.z *= 0.70
            counts["habaki"] += 1
        else:
            counts["unchanged_fittings"] += 1
    vertex.co = sword_from_local @ local
sword.data.update()

for vertex in scabbard.data.vertices:
    local = scabbard_to_local @ vertex.co
    old_y = local.y
    t = max(0.0, min(1.0, old_y / 0.754))
    old_center = -0.034 * t * t
    new_center = -0.0245 * t * t
    local.x *= 0.92
    local.z = new_center + (local.z - old_center) * 0.84
    material_names = scabbard_vertex_materials[vertex.index]
    if old_y > 0.5 or "M_Katana_WineLacquer" in material_names:
        local.y = old_y * SCABBARD_SCALE
    vertex.co = scabbard_from_local @ local
scabbard.data.update()

# Exact measurements from the transformed authoring coordinates.
sword_local = [sword_to_local @ vertex.co for vertex in sword.data.vertices]
scabbard_local = [scabbard_to_local @ vertex.co for vertex in scabbard.data.vertices]
handle_min = min(point.y for point in sword_local)
blade_tip = max(point.y for point in (sword_local[i] for i in blade_vertex_indices))
scabbard_tip = max(point.y for point in scabbard_local)
blade_base = 0.026
measurements = {
    "handle_length_m": -handle_min,
    "blade_length_m": blade_tip - blade_base,
    "blade_to_handle_ratio": (blade_tip - blade_base) / (-handle_min),
    "overall_sword_length_m": blade_tip - handle_min,
    "scabbard_length_m": scabbard_tip,
    "blade_base_width_m": 0.032,
    "blade_near_tip_width_m": 0.016 * (1.0 - 0.23) * 2.0,
    "tsuba_width_m": 0.052 * 2.0 * 0.85,
    "tsuba_height_m": 0.044 * 2.0 * 0.85,
}
assert abs(measurements["handle_length_m"] - HANDLE_NEW) < 1e-5, measurements
assert abs(measurements["blade_length_m"] - BLADE_NEW) < 1e-5, measurements
assert abs(measurements["scabbard_length_m"] - SCABBARD_NEW) < 1e-5, measurements
assert animation_snapshot() == original_animation
assert [group.name for group in body.vertex_groups] == original_body_groups
assert [slot.material.name for slot in sword.material_slots] == original_sword_materials
assert [slot.material.name for slot in scabbard.material_slots] == original_scabbard_materials
for obj in (sword, scabbard):
    assert len(obj.vertex_groups) == 1
    for vertex in obj.data.vertices:
        assert len(vertex.groups) == 1 and abs(vertex.groups[0].weight - 1.0) < 1e-6

sword["blade_length_m"] = measurements["blade_length_m"]
sword["handle_length_m"] = measurements["handle_length_m"]
sword["blade_to_handle_ratio"] = measurements["blade_to_handle_ratio"]
sword["proportion_reference"] = "Common katana: 75 cm blade, 26 cm handle; not a universal historical standard"
scabbard["scabbard_length_m"] = measurements["scabbard_length_m"]
text = bpy.data.texts.get("KATANA_PROPORTIONS.json") or bpy.data.texts.new("KATANA_PROPORTIONS.json")
text.clear()
text.write(json.dumps(measurements, indent=2))

rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
report = {
    "source": str(SOURCE),
    "output": str(OUTPUT),
    "previous": {"handle_length_m": HANDLE_OLD, "blade_length_m": BLADE_OLD, "ratio": BLADE_OLD / HANDLE_OLD, "scabbard_length_m": SCABBARD_OLD},
    "current": measurements,
    "changed_vertices": counts,
    "body_and_animation_preserved": True,
    "rigid_weapon_weights_preserved": True,
    "materials_preserved": True,
}
report_path = OUT / "katana_proportion_authoring.json"
report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(report_path), "measurements": measurements}, ensure_ascii=False))
