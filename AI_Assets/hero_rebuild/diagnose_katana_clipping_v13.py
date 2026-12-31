"""Read-only BVH diagnosis and unsaved close-ups for katana/body intersections."""
from pathlib import Path
from collections import Counter
import json
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
variant = args[0] if args else "before"
fixed = variant in {"fixed", "14", "15", "16"}
source_name = f"OniHero_Rebuilt_KatanaClear_v{variant}.blend" if variant in {"14", "15", "16", "17"} else "OniHero_Rebuilt_KatanaClear_v13.blend" if fixed else "OniHero_Rebuilt_Katana_v12.blend"
SOURCE = ROOT / source_name
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v13" / variant
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
weapons = [bpy.data.objects["Hero_Sword"], bpy.data.objects["Hero_Scabbard"]]
scene = bpy.context.scene


def activate(name, frame):
    action = bpy.data.actions[name]
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = __import__("mathutils").Quaternion()
        pose.scale = (1, 1, 1)
    rig.animation_data.action = action
    try:
        rig.animation_data.action_slot = action.slots[0]
    except Exception:
        pass
    scene.frame_set(frame)
    bpy.context.view_layer.update()


def evaluated_bvh(obj, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    points = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    polygons = [tuple(polygon.vertices) for polygon in mesh.polygons]
    tree = BVHTree.FromPolygons(points, polygons, all_triangles=False)
    return tree, points, polygons, mesh, evaluated


report = {"source": str(SOURCE), "samples": []}
for action_name, frame in (("A_Hero_Idle_Breath", 1), ("A_Hero_Run", 1), ("A_Hero_Run", 7), ("A_Hero_Run", 13), ("A_Hero_Run", 19), ("A_Hero_Jump", 16)):
    activate(action_name, frame)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    body_tree, body_points, body_polygons, body_mesh, body_eval = evaluated_bvh(body, depsgraph)
    for weapon in weapons:
        weapon_tree, weapon_points, weapon_polygons, weapon_mesh, weapon_eval = evaluated_bvh(weapon, depsgraph)
        overlaps = body_tree.overlap(weapon_tree)
        body_indices = sorted({pair[0] for pair in overlaps})
        centers = [sum((body_points[i] for i in body_polygons[index]), Vector()) / len(body_polygons[index]) for index in body_indices]
        weights = Counter()
        for index in body_indices:
            for vertex_index in body_polygons[index]:
                for group in body.data.vertices[vertex_index].groups:
                    weights[body.vertex_groups[group.group].name] += group.weight
        sample = {
            "action": action_name,
            "frame": frame,
            "weapon": weapon.name,
            "overlap_pairs": len(overlaps),
            "body_polygons": len(body_indices),
            "bounds_min": [min(p[i] for p in centers) for i in range(3)] if centers else None,
            "bounds_max": [max(p[i] for p in centers) for i in range(3)] if centers else None,
            "dominant_body_weights": weights.most_common(10),
            "sample_centers": [list(p) for p in centers[:30]],
        }
        report["samples"].append(sample)
        print("OVERLAP", action_name, frame, weapon.name, len(overlaps), weights.most_common(5))
        weapon_eval.to_mesh_clear()
    body_eval.to_mesh_clear()
(OUT / "clipping_diagnosis.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

# Build world-space, unsaved duplicates at idle and color intersecting body faces.
activate("A_Hero_Idle_Breath", 1)
depsgraph = bpy.context.evaluated_depsgraph_get()
body_tree, body_points, body_polygons, body_mesh, body_eval = evaluated_bvh(body, depsgraph)
intersecting = set()
weapon_bvhs = {}
for weapon in weapons:
    tree, points, polygons, mesh, evaluated = evaluated_bvh(weapon, depsgraph)
    weapon_bvhs[weapon.name] = (tree, points, polygons, mesh, evaluated)
    intersecting.update(pair[0] for pair in body_tree.overlap(tree))
body_copy_mesh = bpy.data.meshes.new("QA_ClippingBodyMesh")
body_copy_mesh.from_pydata(body_points, [], body_polygons)
body_copy_mesh.update()
for material in body.data.materials:
    body_copy_mesh.materials.append(material)
red = bpy.data.materials.new("QA_Clipping_Red")
red.diffuse_color = (1, 0.02, 0.01, 1)
red.use_nodes = True
shader = next(node for node in red.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
shader.inputs["Base Color"].default_value = (1, 0.02, 0.01, 1)
shader.inputs["Emission Color"].default_value = (0.5, 0.0, 0.0, 1)
shader.inputs["Emission Strength"].default_value = 0.4
body_copy_mesh.materials.append(red)
for index in intersecting:
    body_copy_mesh.polygons[index].material_index = len(body_copy_mesh.materials) - 1
body_copy = bpy.data.objects.new("QA_ClippingBody", body_copy_mesh)
scene.collection.objects.link(body_copy)
weapon_copies = []
for weapon in weapons:
    tree, points, polygons, mesh, evaluated = weapon_bvhs[weapon.name]
    copy_mesh = bpy.data.meshes.new("QA_" + weapon.name)
    copy_mesh.from_pydata(points, [], polygons)
    copy_mesh.update()
    for material in weapon.data.materials:
        copy_mesh.materials.append(material)
    for polygon in copy_mesh.polygons:
        polygon.material_index = weapon.data.polygons[polygon.index].material_index
    copy_obj = bpy.data.objects.new("QA_" + weapon.name, copy_mesh)
    scene.collection.objects.link(copy_obj)
    weapon_copies.append(copy_obj)
for obj in (body, rig, *weapons):
    obj.hide_render = True

scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1000
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.045, 0.055, 0.072, 1)
background.inputs["Strength"].default_value = 0.45


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area(name, location, energy, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = 1.5
    data.color = color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0.23, 0.05, 0.93))


area("QA_Key", (1.8, -2.2, 3.0), 350, (1.0, 0.86, 0.73))
area("QA_Fill", (1.8, 2.2, 2.6), 400, (0.65, 0.78, 1.0))
camera_data = bpy.data.cameras.new("QA_Camera")
camera = bpy.data.objects.new("QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = 0.88
for label, location in (("front_left", (2.2, -1.8, 1.45)), ("back_left", (2.0, 2.2, 1.45)), ("outer_left", (3.0, 0.2, 1.30))):
    camera.location = location
    aim(camera, (0.23, 0.07, 0.93))
    scene.render.filepath = str(OUT / f"clipping_{label}.png")
    bpy.ops.render.render(write_still=True)
    print("KIMI_RENDER=" + scene.render.filepath)
for _, _, _, _, evaluated in weapon_bvhs.values():
    evaluated.to_mesh_clear()
body_eval.to_mesh_clear()
print("KIMI_DIAGNOSIS=" + str(OUT / "clipping_diagnosis.json"))
