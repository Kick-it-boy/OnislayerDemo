import bpy, json
from pathlib import Path
from mathutils import Vector
OUT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_refined')
blend=OUT/'Dojo_Refined_v05.blend'
assert Path(bpy.data.filepath)==blend
ob=bpy.data.objects['Exterior_Ground']
xs=[v.co.x for v in list(ob.data.vertices)[:8]]; ys=[v.co.y for v in list(ob.data.vertices)[:8]]
assert abs(max(xs)-200)<.001 and abs(min(xs)+200)<.001
assert abs(max(ys)-201)<.001 and abs(min(ys)+199)<.001
assert len(bpy.data.collections['DOJO_MODEL'].all_objects)==28
fbx=OUT/'Dojo_Refined_v05.fbx'
# Fresh scene is allowed only after explicitly verifying the loaded source above.
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(fbx))
meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
assert len(meshes)==28
assert all(o.data.uv_layers and o.data.materials for o in meshes)
pts=[o.matrix_world@Vector(c) for o in meshes for c in o.bound_box]
mins=[min(p[i] for p in pts) for i in range(3)]; maxs=[max(p[i] for p in pts) for i in range(3)]
assert abs(mins[0]+200)<.02 and abs(maxs[0]-200)<.02 and abs(mins[1]+199)<.02 and abs(maxs[1]-201)<.02
report={'blend_reopened_and_verified':True,'fbx_reimport_verified':True,'mesh_objects':len(meshes),'bounds_m':{'min':mins,'max':maxs}}
(OUT/'v04_verify_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('KIMI_DOJO_V04_VERIFY='+json.dumps(report))
