"""Trace visible QA pixels back to mesh polygons, UVs and hand weights."""
from pathlib import Path
import json
import bpy
from mathutils import Vector
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
for name in ("Hero_Sword", "Hero_Scabbard"):
    bpy.data.objects[name].hide_render = True
    bpy.data.objects[name].hide_viewport = True
scene = bpy.context.scene
scene.render.resolution_x = scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
camera_data = bpy.data.cameras.new("QA_Diagnostic_Camera")
camera = bpy.data.objects.new("QA_Diagnostic_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.lens = 85

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

mesh = body.data
uv_layer = mesh.uv_layers.active.data
indices = {name: body.vertex_groups[name].index for name in ("hand_l", "hand_r")}
weights = {name: {} for name in indices}
for vertex in mesh.vertices:
    for group in vertex.groups:
        for name, index in indices.items():
            if group.group == index:
                weights[name][vertex.index] = group.weight
results = []
for label, location, target, points in (
    ("left", (0.78, -0.65, 1.08), (0.36, -0.045, 0.81), {"trouser_white": (246, 766), "sleeve_white": (280, 411), "finger_dark": (563, 280), "thumb_dark": (360, 158)}),
    ("right", (-0.78, -0.65, 1.08), (-0.36, -0.045, 0.81), {"trouser_white": (740, 780), "sleeve_white": (728, 473), "finger_dark": (470, 280), "thumb_dark": (664, 270)}),
):
    camera.location = location
    aim(camera, target)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    half_tan = camera_data.sensor_width / (2 * camera_data.lens)
    for point_name, (px, py) in points.items():
        local = Vector(((px / 1000 - 0.5) * 2 * half_tan, (0.5 - py / 1000) * 2 * half_tan, -1))
        direction = camera.matrix_world.to_quaternion() @ local.normalized()
        hit, loc, normal, face_index, obj, matrix = scene.ray_cast(depsgraph, camera.location, direction)
        item = {"view": label, "point": point_name, "pixel": [px, py], "hit": hit}
        if hit:
            poly = mesh.polygons[face_index]
            center = body.matrix_world @ poly.center
            uv = uv_layer[poly.loop_indices[0]].uv
            tx, ty = round(uv.x * 4095), round((1 - uv.y) * 4095)
            item.update({
                "object": obj.name, "polygon": face_index, "center": list(center),
                "hand_l": sum(weights["hand_l"].get(i, 0) for i in poly.vertices) / len(poly.vertices),
                "hand_r": sum(weights["hand_r"].get(i, 0) for i in poly.vertices) / len(poly.vertices),
                "uv": list(uv), "texel": [tx, ty],
            })
        results.append(item)
path = OUT / "camera_pixel_uv_diagnosis.json"
path.write_text(json.dumps(results, indent=2), encoding="utf-8")
print(json.dumps(results, indent=2))
