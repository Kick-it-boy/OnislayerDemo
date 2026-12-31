"""Save v10, reopen it, verify rig/actions, then render matching closeups."""
from pathlib import Path
import json
import bpy
from mathutils import Vector
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
TEXTURE = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v10.png"
OUTPUT = ROOT / "OniHero_Rebuilt_Armed_v10.blend"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
images = [image for image in bpy.data.images if image.name.startswith("Color_")]
assert len(images) == 1 and images[0].filepath.endswith("T_Hero_Rebuilt_BaseColor_SkinFixed_v06.png")
image = images[0]
if image.packed_file:
    image.unpack(method="REMOVE")
image.filepath = str(TEXTURE)
image.reload()
image.colorspace_settings.name = "sRGB"
image.pack()
assert len(body.data.vertices) == 18834 and len(rig.data.bones) == 24
assert {a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")} == {"A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump"}
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
bpy.ops.wm.open_mainfile(filepath=str(OUTPUT))
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
images = [image for image in bpy.data.images if image.name.startswith("Color_")]
assert len(images) == 1 and images[0].filepath.endswith(TEXTURE.name) and images[0].packed_file
assert len(body.data.vertices) == 18834 and len(rig.data.bones) == 24
assert {a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")} == {"A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump"}
report = {"output": str(OUTPUT), "texture": str(TEXTURE), "packed": True, "bone_count": 24, "body_vertices": 18834, "reopened_verified": True}
(OUT / "blend_v10_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
for name in ("Hero_Sword", "Hero_Scabbard"):
    bpy.data.objects[name].hide_render = True
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_x = scene.render.resolution_y = 1000
scene.world.color = (0.035, 0.035, 0.035)
if scene.world.use_nodes:
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.055, 0.065, 0.080, 1)
    background.inputs["Strength"].default_value = 0.32

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

def area(name, location, energy, color, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 1.1))

area("QA_Key", (1.8, -2.2, 3.3), 430, (1.0, 0.86, 0.73), 2.0)
area("QA_Fill", (-1.8, -0.8, 2.0), 250, (0.60, 0.73, 1.0), 2.0)
area("QA_Rim", (0.8, 2.0, 2.6), 520, (1.0, 0.42, 0.26), 1.5)
camera_data = bpy.data.cameras.new("QA_Camera")
camera = bpy.data.objects.new("QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.lens = 85
for label, location, target in (
    ("head_final", (0.52, -1.30, 1.79), (0, -0.035, 1.62)),
    ("hand_l_final", (0.78, -0.65, 1.08), (0.36, -0.045, 0.81)),
    ("hand_r_final", (-0.78, -0.65, 1.08), (-0.36, -0.045, 0.81)),
):
    camera.location = location
    aim(camera, target)
    scene.render.filepath = str(OUT / (label + ".png"))
    bpy.ops.render.render(write_still=True)
print("SKIN_FIXED_BLEND_AND_RENDERS_V10=" + json.dumps(report, ensure_ascii=False))
