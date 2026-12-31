"""Add baked, exportable spring-lag motion to existing hair locks and coat hems.

Input is always Armed v10. The source mesh, materials, body animation and weapons
are preserved. Only new secondary bones, blended weights and new action channels
are written to a new v11 Blend.
"""
from pathlib import Path
from collections import deque
import json
import math
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_Armed_v10.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_Secondary_v11.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-secondary-v11"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load source: {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")

rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
mesh = body.data
if len(rig.data.bones) != 24 or len(mesh.vertices) != 18834:
    raise RuntimeError("Unexpected source rig or mesh")
if any(bone.name.startswith(("hair_", "coat_")) for bone in rig.data.bones):
    raise RuntimeError("Secondary bones already exist in the input")
scene = bpy.context.scene
FPS = 30
DT = 1.0 / FPS
scene.render.fps = FPS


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


def source_snapshot(action):
    result = []
    for curve in action_curves(action):
        if curve.data_path.startswith(('pose.bones["hair_', 'pose.bones["coat_')):
            continue
        keys = [(float(k.co.x), float(k.co.y), k.interpolation) for k in curve.keyframe_points]
        result.append((curve.data_path, curve.array_index, keys))
    return sorted(result)


action_names = ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")
original_actions = {name: source_snapshot(bpy.data.actions[name]) for name in action_names}
original_materials = [slot.material.name if slot.material else None for slot in body.material_slots]

# Identify disconnected islands and sample their existing UV colors. Red cloth
# has a much lower green/red ratio than the brown hair in this specific texture.
image = None
for slot in body.material_slots:
    if not slot.material or not slot.material.use_nodes:
        continue
    for node in slot.material.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image and node.image.name.startswith("Color_"):
            image = node.image
            break
    if image:
        break
if image is None:
    raise RuntimeError("Existing base-color image not found")
width, height = image.size
pixels = image.pixels[:]
uv_data = mesh.uv_layers.active.data


def sample_uv(uv):
    x = max(0, min(width - 1, int((uv.x % 1.0) * width)))
    y = max(0, min(height - 1, int((uv.y % 1.0) * height)))
    index = 4 * (y * width + x)
    return pixels[index:index + 3]


adjacency = [[] for _ in mesh.vertices]
for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(mesh.vertices)
components = []
for start in range(len(mesh.vertices)):
    if component_of[start] >= 0:
        continue
    cid = len(components)
    queue = deque([start])
    component_of[start] = cid
    indices = []
    while queue:
        index = queue.popleft()
        indices.append(index)
        for other in adjacency[index]:
            if component_of[other] < 0:
                component_of[other] = cid
                queue.append(other)
    points = [mesh.vertices[i].co for i in indices]
    components.append({
        "id": cid,
        "indices": indices,
        "center": sum(points, Vector()) / len(points),
        "min": [min(p[i] for p in points) for i in range(3)],
        "max": [max(p[i] for p in points) for i in range(3)],
        "rgb": [0.0, 0.0, 0.0],
        "samples": 0,
        "region": "body",
    })
for polygon in mesh.polygons:
    component = components[component_of[polygon.vertices[0]]]
    for loop_index in polygon.loop_indices:
        rgb = sample_uv(uv_data[loop_index].uv)
        for channel in range(3):
            component["rgb"][channel] += rgb[channel]
        component["samples"] += 1
for component in components:
    component["rgb"] = [value / component["samples"] for value in component["rgb"]]

# These four islands were inspected in front/back/side region renders. They are
# coat hems, not the overlapping hand or trouser islands.
coat_components = {21, 40, 91, 117}
for component in components:
    cid = component["id"]
    x, y, z = component["center"]
    minz, maxz = component["min"][2], component["max"][2]
    width_x = component["max"][0] - component["min"][0]
    depth_y = component["max"][1] - component["min"][1]
    red, green, blue = component["rgb"]
    green_ratio = green / max(red, 1e-6)
    blue_ratio = blue / max(red, 1e-6)
    brown_hair = green_ratio > 0.43 and blue_ratio > 0.38 and red < 0.36
    if cid in coat_components:
        component["region"] = "coat"
    elif (maxz > 1.38 and minz > 0.98 and -0.21 < y < -0.045
          and 0.045 < abs(x) < 0.25 and width_x < 0.20 and depth_y < 0.20 and brown_hair):
        component["region"] = "hair_front"
    elif maxz > 1.30 and minz > 1.12 and y > 0.015 and abs(x) < 0.27 and brown_hair:
        component["region"] = "hair_back"

# Rest-space chains. Character left is +X; front is -Y.
chain_specs = {}
for suffix, sign in (("l", 1.0), ("r", -1.0)):
    chain_specs[f"hair_front_{suffix}"] = {
        "kind": "hair", "parent": "head", "driver": "head",
        "points": [(sign * 0.105, -0.105, 1.56), (sign * 0.120, -0.130, 1.42), (sign * 0.135, -0.145, 1.27), (sign * 0.140, -0.150, 1.12)],
    }
    chain_specs[f"hair_back_{suffix}"] = {
        "kind": "hair", "parent": "head", "driver": "head",
        "points": [(sign * 0.090, 0.105, 1.63), (sign * 0.105, 0.135, 1.49), (sign * 0.120, 0.155, 1.35), (sign * 0.130, 0.160, 1.21)],
    }
    chain_specs[f"coat_{suffix}"] = {
        "kind": "coat", "parent": "pelvis", "driver": "spine_02",
        "points": [(sign * 0.150, -0.020, 0.98), (sign * 0.170, -0.035, 0.88), (sign * 0.190, -0.050, 0.78), (sign * 0.200, -0.060, 0.68)],
    }
chain_specs["hair_back_mid"] = {
    "kind": "hair", "parent": "head", "driver": "head",
    "points": [(0, 0.125, 1.64), (0, 0.150, 1.50), (0, 0.165, 1.36), (0, 0.170, 1.22)],
}
parameters = {
    "hair": [
        {"lag": 1.0, "stiffness": 85.0, "damping": 14.0, "gain": 1.35, "limit": 10.0, "accel": 0.006},
        {"lag": 2.5, "stiffness": 70.0, "damping": 12.0, "gain": 1.60, "limit": 16.0, "accel": 0.007},
        {"lag": 4.0, "stiffness": 55.0, "damping": 10.0, "gain": 1.85, "limit": 22.0, "accel": 0.008},
    ],
    "coat": [
        {"lag": 1.5, "stiffness": 110.0, "damping": 16.0, "gain": 0.90, "limit": 8.0, "accel": 0.010},
        {"lag": 3.0, "stiffness": 85.0, "damping": 14.0, "gain": 1.10, "limit": 14.0, "accel": 0.012},
        {"lag": 4.5, "stiffness": 65.0, "damping": 12.0, "gain": 1.25, "limit": 20.0, "accel": 0.014},
    ],
}

bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for chain_name, spec in chain_specs.items():
    parent_name = spec["parent"]
    for index in range(3):
        name = f"{chain_name}_{index + 1:02d}"
        bone = rig.data.edit_bones.new(name)
        bone.head = spec["points"][index]
        bone.tail = spec["points"][index + 1]
        bone.parent = rig.data.edit_bones[parent_name] if index == 0 else rig.data.edit_bones[f"{chain_name}_{index:02d}"]
        bone.use_deform = True
        bone.align_roll(Vector((0, 1, 0)))
bpy.ops.object.mode_set(mode="OBJECT")

hair_collection = rig.data.collections.new("SECONDARY | Hair")
coat_collection = rig.data.collections.new("SECONDARY | Coat")
for chain_name, spec in chain_specs.items():
    for index in range(3):
        name = f"{chain_name}_{index + 1:02d}"
        bone = rig.data.bones[name]
        (hair_collection if spec["kind"] == "hair" else coat_collection).assign(bone)
        bone.color.palette = "THEME04" if spec["kind"] == "hair" else "THEME03"
        bone["secondary_chain"] = chain_name
        bone["secondary_order"] = index + 1
        for key, value in parameters[spec["kind"]][index].items():
            bone["secondary_" + key] = value
        pose = rig.pose.bones[name]
        pose.rotation_mode = "QUATERNION"
        body.vertex_groups.new(name=name)


def smoothstep(value):
    return value * value * (3.0 - 2.0 * value)


def segment_weights(t):
    if t < 0.5:
        return (1.0 - 2.0 * t, 2.0 * t, 0.0)
    return (0.0, 2.0 - 2.0 * t, 2.0 * t - 1.0)


weighted_vertices = {"hair_front": 0, "hair_back": 0, "coat": 0}
for component in components:
    region = component["region"]
    if region == "body":
        continue
    for index in component["indices"]:
        vertex = mesh.vertices[index]
        x, y, z = vertex.co
        if region == "hair_front":
            chain = "hair_front_l" if x > 0 else "hair_front_r"
            t = max(0.0, min(1.0, (1.53 - z) / (1.53 - 1.08)))
            maximum = 0.82
        elif region == "hair_back":
            chain = "hair_back_l" if x > 0.055 else "hair_back_r" if x < -0.055 else "hair_back_mid"
            t = max(0.0, min(1.0, (1.62 - z) / (1.62 - 1.21)))
            maximum = 0.86
        else:
            chain = "coat_l" if x > 0 else "coat_r"
            t = max(0.0, min(1.0, (0.98 - z) / (0.98 - 0.67)))
            maximum = 0.88
        influence = maximum * smoothstep(t)
        if influence <= 1e-7:
            continue
        original = [(group.group, group.weight) for group in vertex.groups if group.weight > 1e-7]
        for group_index, weight in original:
            body.vertex_groups[group_index].add([index], weight * (1.0 - influence), "REPLACE")
        for order, weight in enumerate(segment_weights(t), 1):
            if weight > 0:
                body.vertex_groups[f"{chain}_{order:02d}"].add([index], influence * weight, "REPLACE")
        weighted_vertices[region] += 1

# Capture only the original body animation before adding any secondary keys.
def reset_pose():
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)


def activate(action):
    reset_pose()
    rig.animation_data_create()
    rig.animation_data.action = action
    try:
        rig.animation_data.action_slot = action.slots[0]
    except Exception:
        pass


def relative_quaternion(pose, bone):
    return (pose.matrix.to_quaternion() @ bone.matrix_local.to_quaternion().inverted()).normalized()


def scaled_quaternion(quaternion, factor):
    vector = rotation_vector(quaternion) * factor
    if vector.length < 1e-9:
        return Quaternion()
    return Quaternion(vector.normalized(), vector.length).normalized()


def rotation_vector(quaternion):
    q = quaternion.normalized()
    if q.w < 0:
        q.negate()
    angle = 2.0 * math.acos(max(-1.0, min(1.0, q.w)))
    if angle < 1e-8:
        return Vector()
    scale = angle / math.sin(angle * 0.5)
    return Vector((q.x * scale, q.y * scale, q.z * scale))


def clamp_rotation(quaternion, maximum_degrees):
    vector = rotation_vector(quaternion)
    maximum = math.radians(maximum_degrees)
    if vector.length <= maximum or vector.length < 1e-8:
        return quaternion.normalized()
    axis = vector.normalized()
    return Quaternion(axis, maximum)


def acceleration_rotation(samples, frame, gain, limit):
    previous = samples[frame - 1]["driver_position"]
    current = samples[frame]["driver_position"]
    following = samples[frame + 1]["driver_position"]
    acceleration = (following - 2.0 * current + previous) / (DT * DT)
    pitch = max(-limit, min(limit, -acceleration.z * gain))
    roll = max(-limit, min(limit, acceleration.x * gain * 0.6))
    qx = Quaternion(Vector((1, 0, 0)), pitch)
    qz = Quaternion(Vector((0, 0, 1)), roll)
    return (qx @ qz).normalized()


bake_report = {}
for action_name, start, end, loop in (
    ("A_Hero_Idle_Breath", 1, 121, True),
    ("A_Hero_Run", 1, 25, True),
    ("A_Hero_Jump", 1, 36, False),
):
    action = bpy.data.actions[action_name]
    activate(action)
    period = end - start
    pre_roll = 120 if loop else 30
    first = start - pre_roll
    samples = {}

    def mapped_frame(logical):
        if loop:
            return start + ((logical - start) % period)
        return max(start, min(end, logical))

    # One extra sample at either end supplies central-difference acceleration.
    for logical in range(first - 7, end + 2):
        scene.frame_set(mapped_frame(logical))
        bpy.context.view_layer.update()
        driver = rig.pose.bones["head"] if action_name != "A_Hero_Jump" else rig.pose.bones["head"]
        samples[logical] = {
            "head_q": relative_quaternion(rig.pose.bones["head"], rig.data.bones["head"]),
            "spine_q": relative_quaternion(rig.pose.bones["spine_02"], rig.data.bones["spine_02"]),
            "pelvis_q": relative_quaternion(rig.pose.bones["pelvis"], rig.data.bones["pelvis"]),
            "thigh_q": relative_quaternion(rig.pose.bones["thigh_l"], rig.data.bones["thigh_l"]),
            "head_position": rig.pose.bones["head"].matrix.translation.copy(),
            "spine_position": rig.pose.bones["spine_02"].matrix.translation.copy(),
        }

    for spec in chain_specs.values():
        spec["states"] = [Quaternion() for _ in range(3)]
        spec["velocities"] = [Vector() for _ in range(3)]
    maximum_angles = {f"{chain}_{i + 1:02d}": 0.0 for chain in chain_specs for i in range(3)}

    def delayed_base(chain_name, frame):
        spec = chain_specs[chain_name]
        kind = spec["kind"]
        lower = math.floor(frame)
        upper = math.ceil(frame)
        key = "head_q" if kind == "hair" else "spine_q"
        q = samples[lower][key].copy()
        if kind == "coat":
            q = (q @ scaled_quaternion(samples[lower]["thigh_q"], 0.08)).normalized()
        if upper != lower:
            q2 = samples[upper][key].copy()
            if kind == "coat":
                q2 = (q2 @ scaled_quaternion(samples[upper]["thigh_q"], 0.08)).normalized()
            q = q.slerp(q2, frame - lower).normalized()
        return q

    for logical in range(first, end + 1):
        desired_world = {}
        for chain_name, spec in chain_specs.items():
            kind = spec["kind"]
            for order in range(3):
                name = f"{chain_name}_{order + 1:02d}"
                settings = parameters[kind][order]
                delayed = delayed_base(chain_name, logical - settings["lag"])
                target = scaled_quaternion(delayed, settings["gain"])
                position_key = "head_position" if kind == "hair" else "spine_position"
                # Present the selected position series under one generic key for
                # the acceleration helper without allocating another sample set.
                accel_samples = samples
                previous = samples[logical - 1][position_key]
                current = samples[logical][position_key]
                following = samples[logical + 1][position_key]
                acceleration = (following - 2.0 * current + previous) / (DT * DT)
                limit = math.radians(3.0 if kind == "hair" else 4.0)
                pitch = max(-limit, min(limit, -acceleration.z * settings["accel"]))
                roll = max(-limit, min(limit, acceleration.x * settings["accel"] * 0.6))
                target = (Quaternion(Vector((1, 0, 0)), pitch) @ Quaternion(Vector((0, 0, 1)), roll) @ target).normalized()
                state = spec["states"][order]
                velocity = spec["velocities"][order]
                error = rotation_vector(target @ state.inverted())
                velocity += (error * settings["stiffness"] - velocity * settings["damping"]) * DT
                if velocity.length > 9.0:
                    velocity = velocity.normalized() * 9.0
                angle = velocity.length * DT
                if angle > 1e-9:
                    state = (Quaternion(velocity.normalized(), angle) @ state).normalized()
                spec["states"][order] = state
                spec["velocities"][order] = velocity
                desired_world[name] = (state @ rig.data.bones[name].matrix_local.to_quaternion()).normalized()

        if logical < start:
            continue
        scene.frame_set(logical)
        for chain_name, spec in chain_specs.items():
            for order in range(3):
                name = f"{chain_name}_{order + 1:02d}"
                bone = rig.data.bones[name]
                parent_bone = bone.parent
                if order == 0:
                    # Convert the desired armature-space rotation into the real
                    # parent bone's current space. Coat is driven by spine_02 but
                    # remains parented to pelvis for correct runtime attachment.
                    parent_delta_q = samples[logical]["head_q"] if spec["kind"] == "hair" else samples[logical]["pelvis_q"]
                    parent_pose_q = parent_delta_q @ parent_bone.matrix_local.to_quaternion()
                else:
                    parent_pose_q = desired_world[parent_bone.name]
                q_basis = (bone.matrix_local.to_quaternion().inverted()
                           @ parent_bone.matrix_local.to_quaternion()
                           @ parent_pose_q.inverted()
                           @ desired_world[name]).normalized()
                q_basis = clamp_rotation(q_basis, parameters[spec["kind"]][order]["limit"])
                angle = math.degrees(rotation_vector(q_basis).length)
                maximum_angles[name] = max(maximum_angles[name], angle)
                pose = rig.pose.bones[name]
                pose.rotation_quaternion = q_basis
                pose.keyframe_insert(data_path="rotation_quaternion", frame=logical, group="Secondary | " + chain_name)

    for curve in action_curves(action):
        if any(curve.data_path.startswith(f'pose.bones["{chain}_') for chain in chain_specs):
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
            if loop and not any(mod.type == "CYCLES" for mod in curve.modifiers):
                curve.modifiers.new("CYCLES")
    if source_snapshot(action) != original_actions[action_name]:
        raise RuntimeError(f"Original body channels changed in {action_name}")
    bake_report[action_name] = {"range": [start, end], "loop": loop, "pre_roll_frames": pre_roll, "maximum_local_angle_deg": maximum_angles}
    print("BAKED", action_name, "max_angle", round(max(maximum_angles.values()), 3))

settings_text = {
    "source": str(SOURCE),
    "fps": FPS,
    "method": "Time-delayed quaternion spring-damper, baked every frame; no runtime handlers or drivers",
    "chains": {name: {"kind": spec["kind"], "parent": spec["parent"], "driver": spec["driver"], "points": spec["points"]} for name, spec in chain_specs.items()},
    "parameters": parameters,
    "hair_color_filter": "UV base-color green/red > 0.43 and blue/red > 0.38; scalp and face excluded",
    "coat_components": sorted(coat_components),
}
text = bpy.data.texts.get("SECONDARY_MOTION_SETTINGS.json") or bpy.data.texts.new("SECONDARY_MOTION_SETTINGS.json")
text.clear()
text.write(json.dumps(settings_text, indent=2))
rig["secondary_motion_version"] = 11
rig["secondary_motion_method"] = "Baked quaternion spring-lag; 30 fps; source body channels preserved"

activate(bpy.data.actions["A_Hero_Idle_Breath"])
scene.frame_set(1)
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
if [slot.material.name if slot.material else None for slot in body.material_slots] != original_materials:
    raise RuntimeError("Material slots changed")

report = {
    "source": str(SOURCE),
    "output": str(OUTPUT),
    "blender_version": bpy.app.version_string,
    "original_bones": 24,
    "new_bones": len(chain_specs) * 3,
    "total_bones": len(rig.data.bones),
    "weighted_vertices": weighted_vertices,
    "selected_components": {region: [c["id"] for c in components if c["region"] == region] for region in weighted_vertices},
    "source_body_channels_preserved": True,
    "materials_preserved": True,
    "bakes": bake_report,
}
report_path = OUT / "secondary_motion_authoring.json"
report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(report_path), "bones": len(rig.data.bones), "weightedVertices": weighted_vertices}, ensure_ascii=False))
