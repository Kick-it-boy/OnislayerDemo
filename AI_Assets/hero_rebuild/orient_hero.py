from pathlib import Path
_blend_output = Path('C:\\Users\\ROGx\\Documents\\Unreal Projects\\GameRepository\\AI_Assets\\hero_rebuild\\OniHero_Rebuilt_v01_oriented.blend')
if _blend_output.is_symlink() or (_blend_output.exists() and not _blend_output.is_file()):
    raise RuntimeError('Blend target is not a regular file')
if _blend_output.exists() and not False:
    raise RuntimeError('Blend target already exists; refusing overwrite')
import bpy
import json
import math
P = json.loads('{"location":null,"object":"OniHero_Root","rotationDegrees":[0.0,0.0,-90.0],"scale":null}')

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

obj = bpy.data.objects.get(P['object'])
if obj is None:
    raise RuntimeError(f"Object not found: {P['object']}")
before = {
    'location': [float(v) for v in obj.location],
    'rotationDegrees': [math.degrees(float(v)) for v in obj.rotation_euler],
    'scale': [float(v) for v in obj.scale],
    'worldBounds': _world_bounds([obj]),
}
if P['location'] is not None:
    obj.location = P['location']
if P['rotationDegrees'] is not None:
    obj.rotation_mode = 'XYZ'
    obj.rotation_euler = [math.radians(value) for value in P['rotationDegrees']]
if P['scale'] is not None:
    obj.scale = P['scale']
bpy.context.view_layer.update()
after = {
    'location': [round(float(v), 6) for v in obj.location],
    'rotationDegrees': [round(math.degrees(float(v)), 6) for v in obj.rotation_euler],
    'scale': [round(float(v), 6) for v in obj.scale],
    'worldBounds': _world_bounds([obj]),
}
result = {'object': obj.name, 'before': before, 'after': after}
bpy.ops.wm.save_as_mainfile(filepath=str(_blend_output))
if not _blend_output.is_file() or _blend_output.stat().st_size <= 0:
    raise RuntimeError('Blender did not save a non-empty project')
result['savedBlend'] = str(_blend_output)
print('KIMI_BLENDER_RESULT=' + json.dumps(result, ensure_ascii=False, sort_keys=True))
