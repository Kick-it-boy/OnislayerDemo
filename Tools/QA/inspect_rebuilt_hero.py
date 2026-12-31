"""Inspect a generated hero GLB in Blender and render deterministic QA views.

Run with Blender:
  blender.exe -b --factory-startup --python-exit-code 1 --python this.py -- input.glb output_dir
The source GLB is never modified or saved over.
"""
from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector


def arguments():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(argv) != 2:
        raise RuntimeError("Expected: -- input.glb output_dir")
    return Path(argv[0]).resolve(), Path(argv[1]).resolve()


def bounds(objects):
    points = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    if not points:
        raise RuntimeError("No mesh bounds available")
    minimum = Vector(tuple(min(point[i] for point in points) for i in range(3)))
    maximum = Vector(tuple(max(point[i] for point in points) for i in range(3)))
    return minimum, maximum


def aim(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def area_light(name, location, target, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, target)
    return obj


def main():
    source, output = arguments()
    if not source.is_file():
        raise RuntimeError(f"Missing source GLB: {source}")
    output.mkdir(parents=True, exist_ok=True)

    suffix = source.suffix.lower()
    if suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(source))
    elif suffix in {".glb", ".gltf", ".fbx"}:
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        if suffix == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(source), use_anim=False)
        else:
            bpy.ops.import_scene.gltf(filepath=str(source))
    else:
        raise RuntimeError(f"Unsupported inspection input: {source}")
    bpy.context.view_layer.update()

    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError("The GLB contains no mesh objects")

    triangles = 0
    vertices = 0
    polygons = 0
    mesh_report = []
    for obj in meshes:
        obj.data.calc_loop_triangles()
        count = len(obj.data.loop_triangles)
        triangles += count
        vertices += len(obj.data.vertices)
        polygons += len(obj.data.polygons)
        mesh_report.append({
            "name": obj.name,
            "vertices": len(obj.data.vertices),
            "polygons": len(obj.data.polygons),
            "triangles": count,
            "materials": [slot.material.name if slot.material else None for slot in obj.material_slots],
        })

    minimum, maximum = bounds(meshes)
    dimensions = maximum - minimum
    center = (minimum + maximum) * 0.5
    images = []
    for image in bpy.data.images:
        if image.type in {"RENDER_RESULT", "COMPOSITING"}:
            continue
        images.append({
            "name": image.name,
            "size": list(image.size),
            "packed": bool(image.packed_file),
            "filepath": image.filepath,
        })
    materials = []
    for material in bpy.data.materials:
        if not material.users:
            continue
        texture_nodes = []
        if material.use_nodes:
            texture_nodes = [
                {
                    "node": node.name,
                    "image": node.image.name if node.image else None,
                }
                for node in material.node_tree.nodes
                if node.bl_idname == "ShaderNodeTexImage"
            ]
        materials.append({"name": material.name, "texture_nodes": texture_nodes})

    report = {
        "source_file": str(source),
        "mesh_objects": len(meshes),
        "vertices": vertices,
        "polygons": polygons,
        "triangles": triangles,
        "target_triangle_range": [7000, 30000],
        "within_target_triangle_range": 7000 <= triangles <= 30000,
        "bounds_min_metres": list(minimum),
        "bounds_max_metres": list(maximum),
        "dimensions_metres": list(dimensions),
        "materials": materials,
        "images": images,
        "meshes": mesh_report,
    }
    (output / "source_glb_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 1400
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    world = bpy.data.worlds.new("Hero_QA_World")
    world.use_nodes = True
    background = next((node for node in world.node_tree.nodes if node.type == "BACKGROUND"), None)
    if background is None:
        background = world.node_tree.nodes.new("ShaderNodeBackground")
    background.inputs["Color"].default_value = (0.12, 0.14, 0.18, 1.0)
    background.inputs["Strength"].default_value = 0.55
    world_output = next((node for node in world.node_tree.nodes if node.type == "OUTPUT_WORLD"), None)
    if world_output is None:
        world_output = world.node_tree.nodes.new("ShaderNodeOutputWorld")
    if not world_output.inputs["Surface"].is_linked:
        world.node_tree.links.new(background.outputs["Background"], world_output.inputs["Surface"])
    scene.world = world

    height = max(dimensions.z, 0.01)
    distance = max(dimensions.x, dimensions.y, height) * 3.0
    target = Vector((center.x, center.y, center.z))
    area_light("QA_Key", target + Vector((-height * 1.8, -height * 2.4, height * 2.0)), target, 450.0 * height * height, height * 1.8, (1.0, 0.88, 0.76))
    area_light("QA_Fill", target + Vector((height * 2.0, -height * 1.2, height * 0.8)), target, 320.0 * height * height, height * 1.5, (0.74, 0.84, 1.0))
    area_light("QA_Rim", target + Vector((0.0, height * 1.8, height * 1.7)), target, 520.0 * height * height, height * 1.4, (1.0, 0.93, 0.82))

    camera_data = bpy.data.cameras.new("Hero_QA_Camera")
    camera = bpy.data.objects.new("Hero_QA_Camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = height * 1.16
    camera_data.clip_start = 0.001
    camera_data.clip_end = max(100.0, distance * 10.0)

    views = {
        "front": Vector((center.x, center.y - distance, center.z + height * 0.05)),
        "three_quarter": Vector((center.x + distance * 0.58, center.y - distance * 0.82, center.z + height * 0.22)),
        "side": Vector((center.x + distance, center.y, center.z + height * 0.05)),
        "back": Vector((center.x, center.y + distance, center.z + height * 0.05)),
    }
    for name, location in views.items():
        camera.location = location
        camera_data.ortho_scale = height * 1.16
        aim(camera, target)
        scene.render.filepath = str(output / f"source_{name}.png")
        bpy.ops.render.render(write_still=True)
        print(f"KIMI_BLENDER_RESULT={name}|{scene.render.filepath}")

    face_target = Vector((center.x, center.y, maximum.z - height * 0.13))
    camera.location = face_target + Vector((0.0, -distance, height * 0.025))
    camera_data.ortho_scale = height * 0.34
    aim(camera, face_target)
    scene.render.filepath = str(output / "source_face.png")
    bpy.ops.render.render(write_still=True)
    print(f"KIMI_BLENDER_RESULT=face|{scene.render.filepath}")
    print("HERO_SOURCE_INSPECTION_OK")


if __name__ == "__main__":
    main()
