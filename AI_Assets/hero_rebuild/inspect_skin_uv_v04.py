"""Capture skin artifacts and export head/hand UV polygons for targeted repair."""
from pathlib import Path
import json
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
OUT.mkdir(parents=True, exist_ok=True)
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
mesh = body.data
uv_layer = mesh.uv_layers.active.data
polygons = []
for poly in mesh.polygons:
    center = body.matrix_world @ poly.center
    normal = (body.matrix_world.to_3x3() @ poly.normal).normalized()
    region = None
    if 1.48 <= center.z <= 1.76 and abs(center.x) <= 0.16 and center.y <= 0.025:
        region = "head"
    elif abs(center.x) >= 0.27 and 0.70 <= center.z <= 0.915:
        region = "hand_l" if center.x > 0 else "hand_r"
    if region:
        polygons.append({
            "index": poly.index,
            "region": region,
            "center": list(center),
            "normal": list(normal),
            "uv": [list(uv_layer[loop_index].uv) for loop_index in poly.loop_indices],
        })
(OUT / "skin_uv_polygons.json").write_text(json.dumps({"texture_size": [4096, 4096], "polygons": polygons}), encoding="utf-8")
print("SKIN_UV_POLYGONS=" + json.dumps({name: sum(p["region"] == name for p in polygons) for name in ("head", "hand_l", "hand_r")}))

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
    ("head_before", (0.52, -1.30, 1.79), (0, -0.035, 1.62)),
    ("hand_l_before", (0.78, -0.65, 1.08), (0.36, -0.045, 0.81)),
    ("hand_r_before", (-0.78, -0.65, 1.08), (-0.36, -0.045, 0.81)),
):
    camera.location = location
    aim(camera, target)
    scene.render.filepath = str(OUT / (label + ".png"))
    bpy.ops.render.render(write_still=True)
print("SKIN_BEFORE_RENDERS=" + str(OUT))
