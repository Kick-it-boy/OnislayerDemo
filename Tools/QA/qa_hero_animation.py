"""Reopen the animated hero, audit action channels and render motion QA views."""
from pathlib import Path
import json
import math

import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "AI_Assets/hero_rebuild/OniHero_Rebuilt_Animated_v02.blend"
OUTPUT = ROOT / "Saved/QA/hero-animation-v02"
OUTPUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError("Launch Blender with the animated source file explicitly loaded")

rig = bpy.data.objects.get("Hero_Rig")
mesh = bpy.data.objects.get("Hero_Surface")
if rig is None or rig.type != "ARMATURE" or mesh is None or mesh.type != "MESH":
    raise RuntimeError("Rigged hero is incomplete")
if not any(mod.type == "ARMATURE" and mod.object == rig for mod in mesh.modifiers):
    raise RuntimeError("Hero surface has no valid armature modifier")

scene = bpy.context.scene
scene.render.fps = 30
expected = {"A_Hero_Idle_Breath": (1, 121), "A_Hero_Run": (1, 25), "A_Hero_Jump": (1, 36)}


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


def activate(name, frame):
    action = bpy.data.actions.get(name)
    if action is None:
        raise RuntimeError("Missing action " + name)
    # An idle with chest-only channels must start from the authored rest pose;
    # otherwise Blender retains transforms left behind by the previous action.
    for bone in rig.pose.bones:
        bone.location = (0, 0, 0)
        bone.rotation_quaternion = Quaternion()
        bone.scale = (1, 1, 1)
    rig.animation_data_create()
    rig.animation_data.action = action
    try:
        rig.animation_data.action_slot = action.slots[0]
    except Exception:
        pass
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    return action


def bone_snapshot():
    return {bone.name: [float(v) for row in rig.pose.bones[bone.name].matrix for v in row] for bone in rig.pose.bones}


def max_matrix_delta(a, b):
    return max(abs(x - y) for name in a for x, y in zip(a[name], b[name]))


report = {"source": str(SOURCE), "bones": len(rig.data.bones), "vertices": len(mesh.data.vertices), "triangles": sum(len(p.vertices) - 2 for p in mesh.data.polygons), "actions": []}
for name, frame_range in expected.items():
    action = activate(name, frame_range[0])
    curves = action_curves(action)
    channels = sorted({curve.data_path for curve in curves})
    keyed_bones = sorted({curve.data_path.split('"')[1] for curve in curves if curve.data_path.startswith('pose.bones["')})
    report["actions"].append({
        "name": name,
        "expected_range": list(frame_range),
        "actual_range": list(action.frame_range),
        "keyed_bones": keyed_bones,
        "channels": channels,
        "curve_count": len(curves),
        "samples": [float(min(k.co.x for k in c.keyframe_points)) for c in curves if c.keyframe_points][:1],
    })

idle = bpy.data.actions["A_Hero_Idle_Breath"]
idle_curves = action_curves(idle)
idle_keyed_bones = sorted({c.data_path.split('"')[1] for c in idle_curves if c.data_path.startswith('pose.bones["')})
if idle_keyed_bones != ["spine_02"]:
    raise RuntimeError(f"Idle animates unexpected bones: {idle_keyed_bones}")
activate("A_Hero_Idle_Breath", 1)
idle_start = bone_snapshot()
activate("A_Hero_Idle_Breath", 31)
idle_peak = bone_snapshot()
report["idle_world_bone_deltas"] = {name: max_matrix_delta({name: idle_start[name]}, {name: idle_peak[name]}) for name in idle_start}

# Deterministic neutral studio for motion inspection only; never save these changes.
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 850
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.render.film_transparent = False
world = bpy.data.worlds.new("Animation_QA_World")
world.use_nodes = True
background = world.node_tree.nodes.get("Background")
if background is None:
    background = world.node_tree.nodes.new("ShaderNodeBackground")
background.inputs["Color"].default_value = (0.13, 0.15, 0.19, 1)
background.inputs["Strength"].default_value = 0.65
world_output = world.node_tree.nodes.get("World Output")
if world_output is None:
    world_output = world.node_tree.nodes.new("ShaderNodeOutputWorld")
if not world_output.inputs["Surface"].is_linked:
    world.node_tree.links.new(background.outputs["Background"], world_output.inputs["Surface"])
scene.world = world


def aim(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, location, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, Vector((0, 0, 0.95)))


area("QA_Key", (-2.8, -3.8, 4.0), 700, 3, (1, 0.88, 0.77))
area("QA_Fill", (3.0, -2.0, 2.0), 450, 2.5, (0.72, 0.84, 1))
area("QA_Rim", (0, 3.0, 3.8), 850, 2.4, (1, 0.94, 0.84))
camera_data = bpy.data.cameras.new("Animation_QA_Camera")
camera = bpy.data.objects.new("Animation_QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = 2.22
camera_data.clip_start = 0.001
camera_data.clip_end = 100

frames = [("A_Hero_Run", frame, f"run_{frame:03d}") for frame in (1, 7, 13)]
frames += [("A_Hero_Jump", 16, "jump_016"), ("A_Hero_Idle_Breath", 1, "idle_001"), ("A_Hero_Idle_Breath", 31, "idle_031")]
report["renders"] = []
for action_name, frame, prefix in frames:
    activate(action_name, frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = mesh.evaluated_get(depsgraph)
    corners = [evaluated.matrix_world @ Vector(c) for c in evaluated.bound_box]
    bounds_min = [min(v[i] for v in corners) for i in range(3)]
    bounds_max = [max(v[i] for v in corners) for i in range(3)]
    if not all(math.isfinite(v) for v in bounds_min + bounds_max) or max(bounds_max) > 20:
        raise RuntimeError(f"Invalid deformation bounds for {prefix}")
    for view, location in (("front", (0, -5.5, 1.12)), ("side", (5.5, 0, 1.12))):
        camera.location = location
        aim(camera, Vector((0, 0, 0.96)))
        path = OUTPUT / f"{prefix}_{view}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        report["renders"].append({"action": action_name, "frame": frame, "view": view, "path": str(path), "bounds_min": bounds_min, "bounds_max": bounds_max})
        print("KIMI_BLENDER_RESULT=" + str(path))

(OUTPUT / "animation_qa.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps({"report": str(OUTPUT / "animation_qa.json"), "renders": len(report["renders"]), "idleKeyedBones": idle_keyed_bones}))
