"""Reopen armed v03, verify rigid binding and render presentation views."""
from pathlib import Path
import json
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
QA = ROOT.parent.parent / "Saved" / "QA" / "hero-armed-v03"
QA.mkdir(parents=True, exist_ok=True)
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
assert len(rig.data.bones) == 24, len(rig.data.bones)
assert len(body.data.vertices) == 18834
assert sum(len(p.vertices)-2 for p in body.data.polygons) == 29382
assert rig.data.bones["weapon_scabbard"].parent.name == "pelvis"
assert rig.data.bones["weapon_sword"].parent.name == "weapon_scabbard"
assert set(a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")) == {"A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump"}
weapon_objects = {"weapon_sword": bpy.data.objects["Hero_Sword"], "weapon_scabbard": bpy.data.objects["Hero_Scabbard"]}
for bone_name, obj in weapon_objects.items():
    assert len(obj.vertex_groups) == 1 and obj.vertex_groups[0].name == bone_name
    assert len(obj.data.vertices) > 0
    for vertex in obj.data.vertices:
        assert len(vertex.groups) == 1
        assert abs(vertex.groups[0].weight - 1.0) < 1e-6
    modifiers = [m for m in obj.modifiers if m.type == "ARMATURE" and m.object == rig]
    assert len(modifiers) == 1

# Evaluate the actual deformed meshes in all three clips. A rigid attachment
# must exactly follow its bone's rest-to-pose transform, without any drift.
rigid_errors = {}
for action_name, frame in (("A_Hero_Idle_Breath", 31), ("A_Hero_Run", 13), ("A_Hero_Jump", 16)):
    rig.animation_data.action = bpy.data.actions[action_name]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for bone_name, obj in weapon_objects.items():
        transform = rig.matrix_world @ rig.pose.bones[bone_name].matrix @ rig.data.bones[bone_name].matrix_local.inverted() @ obj.matrix_local.inverted()
        evaluated = obj.evaluated_get(depsgraph)
        evaluated_mesh = evaluated.to_mesh()
        error = max(((obj.matrix_world @ vertex.co) - (transform @ obj.matrix_world @ source.co)).length for vertex, source in zip(evaluated_mesh.vertices, obj.data.vertices))
        evaluated.to_mesh_clear()
        rigid_errors[action_name + "/" + bone_name] = error
        assert error < 0.0001, (action_name, bone_name, error)

rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
report = {
    "source": bpy.data.filepath,
    "bone_count": len(rig.data.bones),
    "body_vertices": len(body.data.vertices),
    "body_triangles": sum(len(p.vertices)-2 for p in body.data.polygons),
    "actions": [a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")],
    "rigid_binding_max_error_m": rigid_errors,
    "weapons": {name: {"object": obj.name, "vertices": len(obj.data.vertices), "triangles": sum(len(p.vertices)-2 for p in obj.data.polygons), "materials": [m.name for m in obj.data.materials]} for name, obj in weapon_objects.items()},
}
(QA / "reopen_verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_REOPEN_VERIFIED=" + json.dumps(report, ensure_ascii=False))

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.film_transparent = False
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
    aim(obj, (0.1, 0.05, 0.9))


area("QA_Key", (1.8, -2.2, 3.3), 430, (1.0, 0.86, 0.73), 2.0)
area("QA_Fill", (-1.8, -0.8, 2.0), 250, (0.60, 0.73, 1.0), 2.0)
area("QA_Rim", (0.8, 2.0, 2.6), 520, (1.0, 0.42, 0.26), 1.5)
camera_data = bpy.data.cameras.new("QA_Camera")
camera = bpy.data.objects.new("QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.lens = 65
camera.location = (2.75, -3.60, 2.15)
aim(camera, (0.03, 0.08, 0.96))
scene.render.resolution_x = 1000
scene.render.resolution_y = 1200
scene.render.filepath = str(QA / "armed_full.png")
bpy.ops.render.render(write_still=True)
camera.location = (1.32, -1.48, 1.44)
aim(camera, (0.22, 0.10, 0.95))
camera_data.lens = 72
scene.render.resolution_x = 1200
scene.render.resolution_y = 900
scene.render.filepath = str(QA / "armed_waist.png")
bpy.ops.render.render(write_still=True)
print("KIMI_RENDER_RESULTS=" + json.dumps([str(QA / "armed_full.png"), str(QA / "armed_waist.png")]))
