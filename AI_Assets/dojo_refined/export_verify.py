import bpy, json, math
from pathlib import Path
from mathutils import Vector
ROOT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT=ROOT/'AI_Assets'/'dojo_refined'
model=bpy.data.collections.get('DOJO_MODEL')
assert model, 'DOJO_MODEL missing after reopening blend'
# Reopen verification: mesh/material counts and world-space bounds before export.
meshes=[o for o in model.all_objects if o.type=='MESH']
assert len(meshes)==28, f'Unexpected model mesh count: {len(meshes)}'
points=[o.matrix_world@Vector(corner) for o in meshes for corner in o.bound_box]
mins=[min(p[i] for p in points) for i in range(3)]
maxs=[max(p[i] for p in points) for i in range(3)]
assert -22.1 < mins[0] < -21.9 and 21.9 < maxs[0] < 22.1, (mins,maxs)
assert 5.4 < maxs[2] < 5.9, (mins,maxs)
assert all(len(o.data.materials)>0 for o in meshes)
# Export only the model hierarchy; cameras and preview lights stay in the blend.
bpy.ops.object.select_all(action='DESELECT')
for o in model.all_objects: o.select_set(True)
if meshes: bpy.context.view_layer.objects.active=meshes[0]
fbx=OUT/'Dojo_Refined_v03.fbx'
bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',bake_anim=False,add_leaf_bones=False)
assert fbx.exists() and fbx.stat().st_size>100000
report={'blend_reopened':bpy.data.filepath,'fbx':str(fbx),'fbx_bytes':fbx.stat().st_size,'mesh_objects':len(meshes),'bounds_m':{'min':mins,'max':maxs},'materials':sorted({m.name for o in meshes for m in o.data.materials if m})}
(OUT/'export_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('KIMI_DOJO_EXPORT='+json.dumps(report))
# Fresh-scene FBX reimport check, including UV and material survival.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(fbx))
imported=[o for o in bpy.context.scene.objects if o.type=='MESH']
assert len(imported)==28, f'FBX mesh count {len(imported)}'
assert all(len(o.data.uv_layers)>0 for o in imported), 'Missing UV layer'
assert all(len(o.data.materials)>0 for o in imported), 'Missing material slots'
points=[o.matrix_world@Vector(corner) for o in imported for corner in o.bound_box]
fbxmins=[min(p[i] for p in points) for i in range(3)]; fbxmaxs=[max(p[i] for p in points) for i in range(3)]
# Blender FBX import applies its own scene conversion, physical metre bounds must remain stable.
for a,b in zip(mins,fbxmins): assert abs(a-b)<.02,(mins,fbxmins)
for a,b in zip(maxs,fbxmaxs): assert abs(a-b)<.02,(maxs,fbxmaxs)
report={'reimport_mesh_objects':len(imported),'bounds_m':{'min':fbxmins,'max':fbxmaxs},'uv_and_materials':True}
(OUT/'reimport_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('KIMI_DOJO_REIMPORT='+json.dumps(report))
