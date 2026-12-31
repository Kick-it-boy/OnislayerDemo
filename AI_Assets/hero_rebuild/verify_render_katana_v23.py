"""Reopen v23, verify preserved rig data, and render final material previews."""
from pathlib import Path
import json
import math
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v23.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v23"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly reopen {SOURCE}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
sword = bpy.data.objects["Hero_Sword"]
scabbard = bpy.data.objects["Hero_Scabbard"]
scene = bpy.context.scene
assert len(rig.data.bones) == 45
assert len(body.data.vertices) == 18834
assert len(sword.data.vertices) == 6634
assert len(scabbard.data.vertices) == 7554
for name in ("SECONDARY_MOTION_SETTINGS.json", "KATANA_PROPORTIONS.json", "KATANA_CLEARANCE.json", "KATANA_DYNAMIC_CLEARANCE.json"):
    assert bpy.data.texts.get(name), name
assert {a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")} == {"A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump"}
for obj, bone_name in ((sword, "weapon_sword"), (scabbard, "weapon_scabbard")):
    assert len(obj.vertex_groups) == 1 and obj.vertex_groups[0].name == bone_name
    assert len([m for m in obj.modifiers if m.type == "ARMATURE" and m.object == rig]) == 1
    for vertex in obj.data.vertices:
        assert len(vertex.groups) == 1 and abs(vertex.groups[0].weight - 1.0) < 1e-6
for vertex in body.data.vertices:
    assert abs(sum(group.weight for group in vertex.groups) - 1.0) < 0.002
measurements = json.loads(bpy.data.texts["KATANA_PROPORTIONS.json"].as_string())
clearance = json.loads(bpy.data.texts["KATANA_DYNAMIC_CLEARANCE.json"].as_string())
scan = json.loads((OUT / "full_motion_clipping_scan.json").read_text(encoding="utf-8"))
assert scan["all_frames_clear"] and scan["total_overlap_pairs"] == 0
assert clearance["animation"]["A_Hero_Run"]["selected_outward_angles_deg"] == [2] * 25
assert clearance["animation"]["A_Hero_Jump"]["selected_outward_angles_deg"] == [2, 2, 2] + [0] * 33


def activate(name, frame):
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)
    action = bpy.data.actions[name]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    scene.frame_set(frame)
    bpy.context.view_layer.update()


activate("A_Hero_Idle_Breath", 1)
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = False
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.050, 0.060, 0.078, 1)
background.inputs["Strength"].default_value = 0.42


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, location, target, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, target)


area("QA_Key", (1.8, -2.2, 3.3), (0.1, 0.05, 0.9), 430, 2.0, (1.0, 0.86, 0.73))
area("QA_Fill", (-1.8, -0.8, 2.0), (0.1, 0.05, 0.9), 250, 2.0, (0.60, 0.73, 1.0))
area("QA_Rim", (0.8, 2.0, 2.6), (0.1, 0.05, 0.9), 520, 1.5, (1.0, 0.62, 0.42))
area("QA_LeftFill", (2.0, 1.7, 2.3), (0.2, 0.05, 0.95), 280, 1.7, (0.74, 0.84, 1.0))
camera_data = bpy.data.cameras.new("QA_Camera")
camera = bpy.data.objects.new("QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.clip_start = 0.001
camera_data.type = "PERSP"
shots = (
    ("idle_full", "A_Hero_Idle_Breath", 1, (2.75, -3.60, 2.15), (0.03, 0.08, 0.96), 65, (1000, 1200)),
    ("idle_waist", "A_Hero_Idle_Breath", 1, (1.30, -1.65, 1.40), (0.20, 0.08, 0.94), 72, (1200, 900)),
    ("run_waist", "A_Hero_Run", 1, (1.75, -1.65, 1.43), (0.22, 0.07, 0.96), 72, (1200, 900)),
    ("jump_full", "A_Hero_Jump", 16, (2.65, -3.50, 2.12), (0.03, -0.02, 1.00), 65, (1000, 1200)),
)
for label, action, frame, location, target, lens, resolution in shots:
    activate(action, frame)
    camera.location = location
    aim(camera, target)
    camera_data.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.filepath = str(OUT / f"{label}.png")
    bpy.ops.render.render(write_still=True)
    print("KIMI_RENDER=" + scene.render.filepath, flush=True)
report = {
    "reopened": str(SOURCE), "blender_version": bpy.app.version_string,
    "bone_count": len(rig.data.bones), "body_vertices": len(body.data.vertices),
    "actions_preserved": True, "secondary_motion_preserved": True,
    "body_weights_normalized": True, "weapon_rigid_weights_valid": True,
    "measurements": measurements,
    "all_frame_scan": {"frames": 182, "all_frames_clear": True, "total_overlap_pairs": 0},
    "left_arm_outward_deg": {name: clearance["animation"][name]["selected_outward_angles_deg"] for name in ("A_Hero_Run", "A_Hero_Jump")},
    "renders": [str(OUT / f"{shot[0]}.png") for shot in shots],
}
path = OUT / "final_reopen_verification.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_FINAL_VERIFIED=" + json.dumps({"report": str(path), "bones": 45, "framesClear": 182, "renders": len(shots)}, ensure_ascii=False), flush=True)
