"""Reopen v12, verify the asset, and render sheathed and full-sword QA views."""
from pathlib import Path
import json
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_Katana_v12.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v12"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly reopen {SOURCE}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
sword = bpy.data.objects["Hero_Sword"]
scabbard = bpy.data.objects["Hero_Scabbard"]
assert len(rig.data.bones) == 45
assert len(body.data.vertices) == 18834
assert len(sword.data.vertices) == 6634
assert len(scabbard.data.vertices) == 7554
assert bpy.data.texts.get("SECONDARY_MOTION_SETTINGS.json")
assert bpy.data.texts.get("KATANA_PROPORTIONS.json")
assert {a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")} == {"A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump"}
for obj, bone_name in ((sword, "weapon_sword"), (scabbard, "weapon_scabbard")):
    assert len(obj.vertex_groups) == 1 and obj.vertex_groups[0].name == bone_name
    assert len([m for m in obj.modifiers if m.type == "ARMATURE" and m.object == rig]) == 1
    for vertex in obj.data.vertices:
        assert len(vertex.groups) == 1 and abs(vertex.groups[0].weight - 1.0) < 1e-6
for vertex in body.data.vertices:
    assert abs(sum(group.weight for group in vertex.groups) - 1.0) < 0.002

rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
scene = bpy.context.scene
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
camera_data = bpy.data.cameras.new("QA_Camera")
camera = bpy.data.objects.new("QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.clip_start = 0.001

for label, location, target, lens, resolution in (
    ("sheathed_full", (2.75, -3.60, 2.15), (0.03, 0.08, 0.96), 65, (900, 1100)),
    ("sheathed_waist", (1.30, -1.65, 1.40), (0.20, 0.08, 0.94), 72, (1200, 900)),
):
    camera.location = location
    aim(camera, target)
    camera_data.type = "PERSP"
    camera_data.lens = lens
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.filepath = str(OUT / f"{label}.png")
    bpy.ops.render.render(write_still=True)
    print("KIMI_RENDER=" + scene.render.filepath)

# Local-space, unsaved duplicates expose the entire blade outside the sheath.
rotation = Matrix(((0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
duplicates = []
for original, bone_name, z_offset in ((sword, "weapon_sword", 0.05), (scabbard, "weapon_scabbard", -0.15)):
    duplicate = original.copy()
    duplicate.data = original.data.copy()
    duplicate.name = "QA_Local_" + original.name
    duplicate.parent = None
    duplicate.modifiers.clear()
    duplicate.animation_data_clear()
    scene.collection.objects.link(duplicate)
    to_local = rig.data.bones[bone_name].matrix_local.inverted()
    for vertex in duplicate.data.vertices:
        vertex.co = to_local @ vertex.co
    duplicate.matrix_world = rotation
    duplicate.location.z = z_offset
    duplicate.hide_render = False
    duplicates.append(duplicate)
for obj in (body, sword, scabbard, rig):
    obj.hide_render = True

# Dedicated neutral lights for the isolated inspection.
area("QA_SwordKey", (0.2, -1.5, 1.8), (0.25, 0, 0), 260, 1.4, (1.0, 0.90, 0.78))
area("QA_SwordRim", (0.4, 1.0, 1.1), (0.25, 0, 0), 320, 1.2, (0.68, 0.80, 1.0))
camera.location = (0.26, -2.8, 0.65)
aim(camera, (0.26, 0, -0.045))
camera_data.type = "ORTHO"
camera_data.ortho_scale = 1.22
scene.render.resolution_x = 1400
scene.render.resolution_y = 600
scene.render.filepath = str(OUT / "katana_full_blade.png")
bpy.ops.render.render(write_still=True)
print("KIMI_RENDER=" + scene.render.filepath)

measurements = json.loads(bpy.data.texts["KATANA_PROPORTIONS.json"].as_string())
report = {
    "reopened": str(SOURCE),
    "bone_count": len(rig.data.bones),
    "secondary_motion_preserved": True,
    "actions_preserved": True,
    "body_weights_valid": True,
    "weapon_rigid_weights_valid": True,
    "measurements": measurements,
    "renders": [str(OUT / name) for name in ("sheathed_full.png", "sheathed_waist.png", "katana_full_blade.png")],
}
(OUT / "katana_reopen_verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_REOPEN_VERIFIED=" + json.dumps({"bones": len(rig.data.bones), "measurements": measurements}, ensure_ascii=False))
