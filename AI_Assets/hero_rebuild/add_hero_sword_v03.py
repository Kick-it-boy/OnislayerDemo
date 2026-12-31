"""Add a sheathed katana and two rigid weapon bones without changing the hero.

Run with the animated v02 Blend loaded by the Blender CLI. The source is never
overwritten. Local bone +Y points from the guard/scabbard mouth toward the tip.
"""
from pathlib import Path
import json
import math
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "OniHero_Rebuilt_Armed_v03.blend"
QA = ROOT.parent.parent / "Saved" / "QA" / "hero-armed-v03"
QA.mkdir(parents=True, exist_ok=True)
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects.get("Hero_Rig")
body = bpy.data.objects.get("Hero_Surface")
if rig is None or rig.type != "ARMATURE" or body is None:
    raise RuntimeError("Expected the existing Hero_Rig and Hero_Surface")
if rig.data.bones.get("weapon_scabbard") or rig.data.bones.get("weapon_sword"):
    raise RuntimeError("Weapon bones already exist; refusing to duplicate them")
original_body = {
    "vertices": len(body.data.vertices),
    "polygons": len(body.data.polygons),
    "materials": [m.name if m else None for m in body.data.materials],
    "groups": [g.name for g in body.vertex_groups],
}
original_actions = {name: bpy.data.actions[name].frame_range[:] for name in ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")}

# Character left is +X. The mouth sits just outside the left hip; the blade
# points backwards (+Y), slightly outwards and downwards. The handle points
# forwards, giving a compact traditional left-waist carry.
mouth = Vector((0.215, -0.065, 0.965))
axis_y = Vector((0.18, 0.965, -0.19)).normalized()
axis_x = Vector((1.0, 0.0, 0.0))
axis_x = (axis_x - axis_y * axis_x.dot(axis_y)).normalized()
axis_z = axis_x.cross(axis_y).normalized()
basis = Matrix((axis_x, axis_y, axis_z)).transposed()

bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
scabbard_bone = rig.data.edit_bones.new("weapon_scabbard")
scabbard_bone.head = mouth
scabbard_bone.tail = mouth + axis_y * 0.15
scabbard_bone.parent = rig.data.edit_bones["pelvis"]
scabbard_bone.use_deform = True
scabbard_bone.align_roll(axis_z)
sword_bone = rig.data.edit_bones.new("weapon_sword")
sword_bone.head = mouth
sword_bone.tail = mouth + axis_y * 0.15
sword_bone.parent = scabbard_bone
sword_bone.use_deform = True
sword_bone.align_roll(axis_z)
bpy.ops.object.mode_set(mode="OBJECT")
for name in ("weapon_scabbard", "weapon_sword"):
    rig.pose.bones[name].rotation_mode = "QUATERNION"
rig.data.bones["weapon_scabbard"]["usage"] = "Left-waist sheathed carry; parent of the sheathed sword"
rig.data.bones["weapon_sword"]["usage"] = "Rigid sword; follows scabbard when sheathed, retarget to hand_r draw socket for combat"
rig.data.bones["hand_r"]["future_socket"] = "SwordDrawSocket"

collection = bpy.data.collections.new("HERO_WEAPON")
bpy.context.scene.collection.children.link(collection)

material_specs = {
    "M_Katana_Steel": ((0.34, 0.39, 0.43, 1), 0.82, 0.28),
    "M_Katana_Edge": ((0.62, 0.67, 0.69, 1), 0.92, 0.19),
    "M_Katana_OldGold": ((0.29, 0.17, 0.055, 1), 0.72, 0.31),
    "M_Katana_DarkIron": ((0.027, 0.031, 0.036, 1), 0.72, 0.34),
    "M_Katana_WineLacquer": ((0.105, 0.012, 0.024, 1), 0.28, 0.25),
    "M_Katana_BlackWrap": ((0.014, 0.012, 0.016, 1), 0.0, 0.83),
    "M_Katana_WineWrap": ((0.082, 0.009, 0.019, 1), 0.0, 0.76),
    "M_Katana_Sageo": ((0.048, 0.008, 0.015, 1), 0.0, 0.88),
}
materials = {}
for name, (color, metallic, roughness) in material_specs.items():
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = color
    node = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if node is None:
        node = mat.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
    output_node = next((n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if output_node is None:
        output_node = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(node.outputs["BSDF"], output_node.inputs["Surface"])
    node.inputs["Base Color"].default_value = color
    node.inputs["Metallic"].default_value = metallic
    node.inputs["Roughness"].default_value = roughness
    materials[name] = mat


class MeshBuilder:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.face_materials = []
        self.face_smooth = []
        self.material_names = []

    def material_index(self, name):
        if name not in self.material_names:
            self.material_names.append(name)
        return self.material_names.index(name)

    def add(self, vertices, faces, material, smooth=True):
        offset = len(self.vertices)
        self.vertices.extend(tuple(v) for v in vertices)
        self.faces.extend(tuple(offset + i for i in f) for f in faces)
        self.face_materials.extend(self.material_index(material) for _ in faces)
        self.face_smooth.extend([smooth] * len(faces))

    def loft(self, sections, material, segments=32, cap_start=True, cap_end=True):
        # sections: (axis-Y, radius-X, radius-Z, center-Z)
        vertices = []
        for y, rx, rz, cz in sections:
            for i in range(segments):
                a = 2 * math.pi * i / segments
                vertices.append((rx * math.cos(a), y, cz + rz * math.sin(a)))
        faces = []
        for row in range(len(sections) - 1):
            a0 = row * segments
            a1 = (row + 1) * segments
            for i in range(segments):
                j = (i + 1) % segments
                faces.append((a0 + i, a1 + i, a1 + j, a0 + j))
        self.add(vertices, faces, material, True)
        caps = []
        if cap_start:
            caps.append(tuple(range(segments)))
        if cap_end:
            caps.append(tuple((len(sections) - 1) * segments + i for i in reversed(range(segments))))
        if caps:
            self.add(vertices, caps, material, False)

    def ring(self, y0, y1, outer, inner, material, segments=48, cz=0.0):
        vertices = []
        for y, radii in ((y0, outer), (y0, inner), (y1, outer), (y1, inner)):
            rx, rz = radii
            for i in range(segments):
                a = 2 * math.pi * i / segments
                vertices.append((rx * math.cos(a), y, cz + rz * math.sin(a)))
        o0, i0, o1, i1 = 0, segments, 2 * segments, 3 * segments
        outer_faces, inner_faces, front, back = [], [], [], []
        for i in range(segments):
            j = (i + 1) % segments
            outer_faces.append((o0+i, o1+i, o1+j, o0+j))
            inner_faces.append((i0+i, i0+j, i1+j, i1+i))
            front.append((o0+i, o0+j, i0+j, i0+i))
            back.append((o1+i, i1+i, i1+j, o1+j))
        self.add(vertices, outer_faces, material, True)
        self.add(vertices, inner_faces, material, True)
        self.add(vertices, front + back, material, False)

    def tube(self, points, radius, material, sides=7, closed=False):
        path = [Vector(p) for p in points]
        count = len(path)
        vertices = []
        for i, point in enumerate(path):
            before = path[(i - 1) % count] if closed or i > 0 else path[i]
            after = path[(i + 1) % count] if closed or i + 1 < count else path[i]
            tangent = (after - before).normalized()
            reference = Vector((0, 0, 1)) if abs(tangent.z) < 0.92 else Vector((1, 0, 0))
            u = tangent.cross(reference).normalized()
            v = tangent.cross(u).normalized()
            for j in range(sides):
                a = 2 * math.pi * j / sides
                vertices.append(point + radius * (math.cos(a) * u + math.sin(a) * v))
        faces = []
        for row in range(count if closed else count - 1):
            nxt = (row + 1) % count
            for j in range(sides):
                k = (j + 1) % sides
                faces.append((row*sides+j, row*sides+k, nxt*sides+k, nxt*sides+j))
        if not closed:
            faces.append(tuple(reversed(range(sides))))
            faces.append(tuple((count - 1) * sides + j for j in range(sides)))
        self.add(vertices, faces, material, True)

    def sphere(self, center, radii, material, segments=20, rings=10):
        vertices = []
        center = Vector(center)
        for r in range(rings + 1):
            phi = math.pi * r / rings
            for i in range(segments):
                a = 2 * math.pi * i / segments
                vertices.append(center + Vector((radii[0]*math.sin(phi)*math.cos(a), radii[1]*math.sin(phi)*math.sin(a), radii[2]*math.cos(phi))))
        faces = []
        for r in range(rings):
            for i in range(segments):
                j = (i + 1) % segments
                faces.append((r*segments+i, (r+1)*segments+i, (r+1)*segments+j, r*segments+j))
        self.add(vertices, faces, material, True)

    def finish(self, name, bone_name):
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata([mouth + basis @ Vector(v) for v in self.vertices], [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        for material_name in self.material_names:
            mesh.materials.append(materials[material_name])
        for polygon, material_index, smooth in zip(mesh.polygons, self.face_materials, self.face_smooth):
            polygon.material_index = material_index
            polygon.use_smooth = smooth
        group = obj.vertex_groups.new(name=bone_name)
        group.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
        modifier = obj.modifiers.new("Rigid_" + bone_name, "ARMATURE")
        modifier.object = rig
        obj.parent = rig
        obj["attachment_bone"] = bone_name
        obj["rig_contract"] = "100% rigid weight to one bone; local +Y is the blade/sheath axis"
        return obj


sword = MeshBuilder()
# Handle core and metal end fittings.
sword.loft([(-0.286, 0.017, 0.021, 0), (-0.270, 0.018, 0.022, 0), (-0.045, 0.018, 0.022, 0), (-0.025, 0.019, 0.024, 0)], "M_Katana_BlackWrap", 32)
sword.loft([(-0.298, 0.019, 0.024, 0), (-0.290, 0.021, 0.026, 0), (-0.278, 0.021, 0.026, 0)], "M_Katana_DarkIron", 32)
sword.ring(-0.283, -0.279, (0.0215, 0.0265), (0.018, 0.022), "M_Katana_OldGold", 40)
sword.loft([(-0.039, 0.021, 0.026, 0), (-0.018, 0.022, 0.027, 0), (-0.012, 0.020, 0.025, 0)], "M_Katana_DarkIron", 32)
sword.ring(-0.037, -0.033, (0.022, 0.027), (0.018, 0.022), "M_Katana_OldGold", 40)
# Crossed silk wrapping, with enough turns to read clearly at gameplay distance.
for handedness, material in ((1, "M_Katana_WineWrap"), (-1, "M_Katana_BlackWrap")):
    points = []
    for i in range(145):
        t = i / 144
        angle = handedness * 2 * math.pi * 5.25 * t
        points.append((0.0205 * math.cos(angle), -0.274 + 0.229*t, 0.0250 * math.sin(angle)))
    sword.tube(points, 0.0024, material, 6)
# Tsuba: dark iron plate, old-gold rim, and a raised seppa washer.
sword.ring(-0.009, 0.006, (0.052, 0.044), (0.010, 0.024), "M_Katana_DarkIron", 64)
points = [(0.052*math.cos(2*math.pi*i/96), -0.0015, 0.044*math.sin(2*math.pi*i/96)) for i in range(96)]
sword.tube(points, 0.0022, "M_Katana_OldGold", 7, closed=True)
sword.ring(0.006, 0.012, (0.023, 0.030), (0.008, 0.021), "M_Katana_OldGold", 48)
sword.loft([(0.010, 0.009, 0.025, 0), (0.035, 0.009, 0.025, -0.001)], "M_Katana_OldGold", 32)
# Curved single-edge blade. The edge is +Z; the spine has a restrained sori.
blade_profile = [(0, 1.0), (0.45, 0.15), (1.0, -0.55), (0.55, -1.0), (-0.55, -1.0), (-1.0, -0.55), (-0.45, 0.15)]
vertices = []
rows = 41
for row in range(rows):
    t = row / rows * 0.965
    y = 0.026 + 0.710 * t
    half_width = 0.022 * (1.0 - 0.36 * t**4)
    thickness = 0.0036 * (1.0 - 0.30*t)
    center_z = -0.033 * t*t
    for px, pz in blade_profile:
        vertices.append((px * thickness, y, center_z + pz * half_width))
faces, face_mats = [], []
profile_count = len(blade_profile)
for row in range(rows - 1):
    for i in range(profile_count):
        j = (i + 1) % profile_count
        faces.append((row*profile_count+i, row*profile_count+j, (row+1)*profile_count+j, (row+1)*profile_count+i))
        face_mats.append("M_Katana_Edge" if i in (0, 6) else "M_Katana_Steel")
# Group blade faces by material while retaining the same vertices.
for material in ("M_Katana_Steel", "M_Katana_Edge"):
    selected = [face for face, mat in zip(faces, face_mats) if mat == material]
    sword.add(vertices, selected, material, True)
tip_index = len(vertices)
vertices.append((0.0, 0.751, -0.038))
tip_faces = []
for i in range(profile_count):
    tip_faces.append(((rows-1)*profile_count+i, (rows-1)*profile_count+(i+1)%profile_count, tip_index))
sword.add(vertices, tip_faces, "M_Katana_Edge", False)
sword.add(vertices, [tuple(reversed(range(profile_count)))], "M_Katana_Steel", False)
sword_obj = sword.finish("Hero_Sword", "weapon_sword")

scabbard = MeshBuilder()
sections = []
for i in range(49):
    t = i / 48
    y = 0.754 * t
    sections.append((y, 0.024*(1-0.22*t**3), 0.032*(1-0.25*t**3), -0.034*t*t))
scabbard.loft(sections, "M_Katana_WineLacquer", 40, cap_start=False, cap_end=True)
# Mouth is a real annulus rather than a painted cap.
scabbard.ring(-0.004, 0.014, (0.0265, 0.0345), (0.012, 0.024), "M_Katana_OldGold", 56)
scabbard.ring(0.014, 0.024, (0.0250, 0.0330), (0.0235, 0.0315), "M_Katana_DarkIron", 48)
scabbard.loft([(0.724, 0.0200, 0.0252, -0.0314), (0.748, 0.0195, 0.0245, -0.0334), (0.759, 0.0175, 0.0220, -0.0345)], "M_Katana_DarkIron", 40)
scabbard.ring(0.723, 0.729, (0.0205, 0.0258), (0.0185, 0.0235), "M_Katana_OldGold", 40, cz=-0.0315)
# Sageo wrapping and a compact tied loop on the outer side.
points = []
for i in range(121):
    t = i / 120
    a = 2 * math.pi * 3.0 * t
    points.append((0.0262*math.cos(a), 0.078 + 0.060*t, -0.003 + 0.0348*math.sin(a)))
scabbard.tube(points, 0.0025, "M_Katana_Sageo", 7)
scabbard.sphere((0.030, 0.112, -0.004), (0.010, 0.014, 0.009), "M_Katana_DarkIron", 20, 10)
loop_points = []
for i in range(65):
    a = 2*math.pi*i/64
    loop_points.append((0.035 + 0.027*(1-math.cos(a)), 0.112 + 0.033*math.sin(a), -0.002 + 0.014*math.sin(a)))
scabbard.tube(loop_points, 0.0025, "M_Katana_Sageo", 7, closed=True)
scabbard.sphere((0.036, 0.112, -0.004), (0.007, 0.009, 0.007), "M_Katana_Sageo", 16, 8)
scabbard_obj = scabbard.finish("Hero_Scabbard", "weapon_scabbard")

# Keep the original idle clip active. The new bones have no curves in any old
# action, so they inherit a constant sheathed pose during idle, run, and jump.
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
for name, frame_range in original_actions.items():
    if bpy.data.actions[name].frame_range[:] != frame_range:
        raise RuntimeError("Original action changed: " + name)
if original_body["vertices"] != len(body.data.vertices) or original_body["polygons"] != len(body.data.polygons):
    raise RuntimeError("The hero body topology was modified")
if original_body["groups"] != [g.name for g in body.vertex_groups]:
    raise RuntimeError("The hero body vertex groups were modified")

bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
report = {
    "source_blend": bpy.data.filepath,
    "output_blend": str(OUTPUT),
    "body_unchanged": original_body,
    "bones": [{"name": b.name, "parent": b.parent.name if b.parent else None} for b in rig.data.bones],
    "actions": {name: list(bpy.data.actions[name].frame_range) for name in original_actions},
    "weapon": {
        "carry_side": "character left / Blender +X",
        "mouth_m": list(mouth), "axis_y": list(axis_y), "axis_z": list(axis_z),
        "overall_length_m": 1.057,
        "sword": {"object": sword_obj.name, "bone": "weapon_sword", "vertices": len(sword_obj.data.vertices), "triangles": sum(len(p.vertices)-2 for p in sword_obj.data.polygons)},
        "scabbard": {"object": scabbard_obj.name, "bone": "weapon_scabbard", "vertices": len(scabbard_obj.data.vertices), "triangles": sum(len(p.vertices)-2 for p in scabbard_obj.data.polygons)},
        "future_draw_socket": {"bone": "hand_r", "socket": "SwordDrawSocket"},
    },
}
(QA / "authoring_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "boneCount": len(rig.data.bones), "swordTriangles": report["weapon"]["sword"]["triangles"], "scabbardTriangles": report["weapon"]["scabbard"]["triangles"]}, ensure_ascii=False))

# Temporary presentation rig; deliberately not saved into the clean asset.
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
print("KIMI_RENDER_RESULTS=" + json.dumps([scene.render.filepath, str(QA / "armed_full.png")]))
