"""Reopen v11, verify baked secondary motion and render textured motion phases."""
from pathlib import Path
import json
import math
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_Secondary_v11.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-secondary-v11"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly reopen {SOURCE}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
scene = bpy.context.scene
secondary = [bone.name for bone in rig.data.bones if bone.name.startswith(("hair_", "coat_"))]
assert len(rig.data.bones) == 45
assert len(secondary) == 21
assert len(body.data.vertices) == 18834
assert len(bpy.data.objects["Hero_Sword"].data.vertices) == 6634
assert len(bpy.data.objects["Hero_Scabbard"].data.vertices) == 7554
assert bpy.data.texts.get("SECONDARY_MOTION_SETTINGS.json")

weight_errors = []
for vertex in body.data.vertices:
    total = sum(group.weight for group in vertex.groups)
    if abs(total - 1.0) > 0.002:
        weight_errors.append({"vertex": vertex.index, "sum": total})
assert not weight_errors, weight_errors[:10]
weighted_counts = {name: 0 for name in secondary}
for vertex in body.data.vertices:
    for group in vertex.groups:
        name = body.vertex_groups[group.group].name
        if name in weighted_counts and group.weight > 1e-6:
            weighted_counts[name] += 1


def activate(name, frame):
    action = bpy.data.actions[name]
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)
    rig.animation_data_create()
    rig.animation_data.action = action
    try:
        rig.animation_data.action_slot = action.slots[0]
    except Exception:
        pass
    scene.frame_set(frame)
    bpy.context.view_layer.update()


def quaternion_angle(q):
    q = q.normalized()
    return math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(q.w)))))


motion = {name: {"angles": [], "tails": []} for name in secondary}
bounds = []
for frame in range(1, 26):
    activate("A_Hero_Run", frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = body.evaluated_get(depsgraph)
    evaluated_mesh = evaluated.to_mesh()
    points = [evaluated.matrix_world @ vertex.co for vertex in evaluated_mesh.vertices]
    assert points and all(math.isfinite(value) for point in points for value in point)
    bounds.append({"frame": frame, "min": [min(p[i] for p in points) for i in range(3)], "max": [max(p[i] for p in points) for i in range(3)]})
    evaluated.to_mesh_clear()
    for name in secondary:
        pose = rig.pose.bones[name]
        motion[name]["angles"].append(quaternion_angle(pose.rotation_quaternion))
        motion[name]["tails"].append(pose.tail.copy())

activate("A_Hero_Run", 1)
start_q = {name: rig.pose.bones[name].rotation_quaternion.copy() for name in secondary}
activate("A_Hero_Run", 25)
cycle_seam = {name: quaternion_angle(start_q[name].inverted() @ rig.pose.bones[name].rotation_quaternion) for name in secondary}
motion_report = {}
for name, data in motion.items():
    tail_ranges = [max(p[i] for p in data["tails"]) - min(p[i] for p in data["tails"]) for i in range(3)]
    motion_report[name] = {
        "weighted_vertices": weighted_counts[name],
        "max_local_angle_deg": max(data["angles"]),
        "tail_range_m": tail_ranges,
        "cycle_seam_deg": cycle_seam[name],
    }
    assert max(data["angles"]) < 22.1, (name, max(data["angles"]))
    assert max(tail_ranges) < 0.30, (name, tail_ranges)
assert max(cycle_seam.values()) < 1.0, max(cycle_seam.values())
assert max(motion_report[name]["max_local_angle_deg"] for name in secondary) > 1.0

report = {
    "reopened": str(SOURCE),
    "bone_count": len(rig.data.bones),
    "secondary_bones": len(secondary),
    "weight_sum_errors": weight_errors,
    "cycle_seam_max_deg": max(cycle_seam.values()),
    "run_bounds": bounds,
    "motion": motion_report,
    "runtime_drivers": sum(len(obj.animation_data.drivers) for obj in bpy.data.objects if obj.animation_data),
}
(OUT / "secondary_motion_reopen_verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_REOPEN_VERIFIED=" + json.dumps({"bones": len(rig.data.bones), "weightErrors": len(weight_errors), "cycleSeamMaxDeg": max(cycle_seam.values()), "maxAngleDeg": max(motion_report[name]["max_local_angle_deg"] for name in secondary), "drivers": report["runtime_drivers"]}, ensure_ascii=False))

# Unsaved neutral studio for visual QA.
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = False
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.045, 0.055, 0.072, 1)
background.inputs["Strength"].default_value = 0.45


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, location, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 1.1))


area("QA_Key", (1.8, -2.2, 3.3), 430, 2.0, (1.0, 0.86, 0.73))
area("QA_Fill", (-1.8, -0.8, 2.0), 250, 2.0, (0.60, 0.73, 1.0))
area("QA_Rim", (0.8, 2.0, 2.6), 520, 1.5, (1.0, 0.72, 0.52))
area("QA_BackFill", (-1.5, 2.5, 2.4), 360, 2.0, (0.72, 0.84, 1.0))
camera_data = bpy.data.cameras.new("QA_Camera")
camera = bpy.data.objects.new("QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.clip_start = 0.001

for obj_name in ("Hero_Sword", "Hero_Scabbard"):
    bpy.data.objects[obj_name].hide_render = True
for frame in (1, 7, 13, 19):
    activate("A_Hero_Run", frame)
    for label, location, target, scale in (
        ("back", (0, 4.0, 1.58), (0, 0.08, 1.43), 0.90),
        ("coat", (2.5, -4.0, 1.22), (0, -0.025, 0.87), 0.72),
    ):
        camera.location = location
        aim(camera, target)
        camera_data.ortho_scale = scale
        scene.render.resolution_x = 850
        scene.render.resolution_y = 850
        scene.render.filepath = str(OUT / f"run_{label}_f{frame:03d}.png")
        bpy.ops.render.render(write_still=True)
        print("KIMI_RENDER=" + scene.render.filepath)

for obj_name in ("Hero_Sword", "Hero_Scabbard"):
    bpy.data.objects[obj_name].hide_render = False
activate("A_Hero_Run", 7)
camera.location = (2.75, -3.60, 2.15)
aim(camera, (0.03, 0.08, 0.96))
camera_data.ortho_scale = 2.18
scene.render.resolution_x = 900
scene.render.resolution_y = 1100
scene.render.filepath = str(OUT / "secondary_full.png")
bpy.ops.render.render(write_still=True)
print("KIMI_RENDER=" + scene.render.filepath)
