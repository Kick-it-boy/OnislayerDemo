"""Reopen armed v07 and render the same three material QA views."""
from pathlib import Path
import bpy
from mathutils import Vector
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
assert len(body.data.vertices) == 18834 and len(rig.data.bones) == 24
images = [image for image in bpy.data.images if image.name.startswith("Color_")]
assert len(images) == 1 and images[0].filepath.endswith("T_Hero_Rebuilt_BaseColor_SkinFixed_v07.png")
assert images[0].packed_file
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
for name in ("Hero_Sword", "Hero_Scabbard"):
    bpy.data.objects[name].hide_render = True
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_x = 1000
scene.render.resolution_y = 1000
scene.world.color = (0.035, 0.035, 0.035)
if scene.world.use_nodes:
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.055, 0.065, 0.080, 1)
    background.inputs["Strength"].default_value = 0.32

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

def area(name, location, energy, color, size, target):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, target)

area("QA_Key", (1.8, -2.2, 3.3), 430, (1.0, 0.86, 0.73), 2.0, (0, 0, 1.1))
area("QA_Fill", (-1.8, -0.8, 2.0), 250, (0.60, 0.73, 1.0), 2.0, (0, 0, 1.1))
area("QA_Rim", (0.8, 2.0, 2.6), 520, (1.0, 0.42, 0.26), 1.5, (0, 0, 1.1))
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
print("SKIN_FINAL_RENDERS_V07=" + str(OUT))
