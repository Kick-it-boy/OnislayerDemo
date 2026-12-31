from pathlib import Path
_blend_output = Path('C:\\Users\\ROGx\\Documents\\Unreal Projects\\GameRepository\\AI_Assets\\hero_rebuild\\OniHero_Rebuilt_v01.blend')
if _blend_output.is_symlink() or (_blend_output.exists() and not _blend_output.is_file()):
    raise RuntimeError('Blend target is not a regular file')
if _blend_output.exists() and not False:
    raise RuntimeError('Blend target already exists; refusing overwrite')
import bpy
import json
import math
P = json.loads('{"collection":"OniHero_Rebuilt","container":"OniHero_Root","extension":".glb","groundZ":0.0,"path":"C:\\\\Users\\\\ROGx\\\\Documents\\\\Unreal Projects\\\\GameRepository\\\\AI_Assets\\\\hero_rebuild\\\\OniHero_Rebuilt_v01.glb","targetMaxDimension":1.8862796,"targetXY":[0.0,0.0]}')

from mathutils import Vector

def _world_bounds(objects):
    corners = []
    for obj in objects:
        if obj.type != 'MESH':
            continue
        corners.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    if not corners:
        return None
    minimum = [min(point[index] for point in corners) for index in range(3)]
    maximum = [max(point[index] for point in corners) for index in range(3)]
    dimensions = [maximum[index] - minimum[index] for index in range(3)]
    center = [(minimum[index] + maximum[index]) * 0.5 for index in range(3)]
    return {
        'min': [round(float(v), 6) for v in minimum],
        'max': [round(float(v), 6) for v in maximum],
        'dimensions': [round(float(v), 6) for v in dimensions],
        'center': [round(float(v), 6) for v in center],
    }

path = P['path']
ext = P['extension']
if bpy.data.objects.get(P['container']) is not None:
    raise RuntimeError(f"Container already exists: {P['container']}")
before = set(bpy.data.objects)
if ext in {'.glb', '.gltf'}:
    bpy.ops.import_scene.gltf(filepath=path)
elif ext == '.fbx':
    try:
        bpy.ops.wm.fbx_import(filepath=path)
    except (AttributeError, RuntimeError):
        bpy.ops.import_scene.fbx(filepath=path)
elif ext == '.obj':
    try:
        bpy.ops.wm.obj_import(filepath=path)
    except (AttributeError, RuntimeError):
        bpy.ops.import_scene.obj(filepath=path)
elif ext in {'.usd', '.usda', '.usdc'}:
    bpy.ops.wm.usd_import(filepath=path)
elif ext == '.abc':
    bpy.ops.wm.alembic_import(filepath=path)
else:
    raise RuntimeError(f"Unsupported model extension: {ext}")
bpy.context.view_layer.update()
created = sorted((obj for obj in bpy.data.objects if obj not in before), key=lambda obj: obj.name)
if not created:
    raise RuntimeError('Importer completed without creating any object')
created_set = set(created)
meshes = [obj for obj in created if obj.type == 'MESH']
if not meshes:
    raise RuntimeError('Imported data contains no mesh object')
target_collection = bpy.data.collections.get(P['collection'])
if target_collection is None:
    target_collection = bpy.data.collections.new(P['collection'])
    bpy.context.scene.collection.children.link(target_collection)
container = bpy.data.objects.new(P['container'], None)
target_collection.objects.link(container)
roots = [obj for obj in created if obj.parent not in created_set]
for obj in roots:
    world_matrix = obj.matrix_world.copy()
    obj.parent = container
    obj.matrix_world = world_matrix
bpy.context.view_layer.update()
initial_bounds = _world_bounds(meshes)
if initial_bounds is None:
    raise RuntimeError('Unable to calculate imported mesh bounds')
scale_factor = 1.0
if P['targetMaxDimension'] is not None:
    current_max = max(initial_bounds['dimensions'])
    if current_max <= 0:
        raise RuntimeError('Imported mesh has zero-size world bounds')
    scale_factor = P['targetMaxDimension'] / current_max
    container.scale = [scale_factor, scale_factor, scale_factor]
    bpy.context.view_layer.update()
scaled_bounds = _world_bounds(meshes)
delta = Vector((
    P['targetXY'][0] - scaled_bounds['center'][0],
    P['targetXY'][1] - scaled_bounds['center'][1],
    P['groundZ'] - scaled_bounds['min'][2],
))
container.location += delta
bpy.context.view_layer.update()
result = {
    'sourcePath': path,
    'createdObjects': [obj.name for obj in created],
    'rootObjects': [obj.name for obj in roots],
    'meshObjects': [obj.name for obj in meshes],
    'container': container.name,
    'collection': target_collection.name,
    'initialBounds': initial_bounds,
    'scaleFactor': round(float(scale_factor), 8),
    'finalBounds': _world_bounds(meshes),
}
bpy.ops.wm.save_as_mainfile(filepath=str(_blend_output))
if not _blend_output.is_file() or _blend_output.stat().st_size <= 0:
    raise RuntimeError('Blender did not save a non-empty project')
result['savedBlend'] = str(_blend_output)
print('KIMI_BLENDER_RESULT=' + json.dumps(result, ensure_ascii=False, sort_keys=True))
