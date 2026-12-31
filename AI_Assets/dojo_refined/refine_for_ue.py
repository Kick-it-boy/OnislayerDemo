"""Preserve v03, extend only the inaccessible exterior ground, save and export v04."""
import bpy, json
from pathlib import Path
OUT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_refined')
ob=bpy.data.objects.get('Exterior_Ground')
assert ob and ob.type=='MESH' and ob.data.users==1
assert len(ob.data.vertices)==32
# First primitive is the large ground box; the other 16 vertices are the gravel apron.
for v in list(ob.data.vertices)[:8]:
    v.co.x=200.0 if v.co.x>0 else -200.0
    v.co.y=1.0+(200.0 if v.co.y>1.0 else -200.0)
ob.data.update()
blend=OUT/'Dojo_Refined_v05.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
pre=OUT/'previews_v05'; pre.mkdir(exist_ok=True)
scene=bpy.context.scene
for name in ['Overview','Front']:
    scene.camera=bpy.data.objects['CAM_'+('PlayerView' if name=='Front' else name)]
    scene.render.filepath=str(pre/(name+'.png'))
    bpy.ops.render.render(write_still=True)
# Select only the model collection, never preview cameras/lights.
model=bpy.data.collections['DOJO_MODEL']
bpy.ops.object.select_all(action='DESELECT')
for o in model.all_objects: o.select_set(True)
fbx=OUT/'Dojo_Refined_v05.fbx'
bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',bake_anim=False,add_leaf_bones=False)
result={'blend':str(blend),'fbx':str(fbx),'ground_vertices':len(ob.data.vertices),'ground_size_m':[400,400,.58],'other_model_objects_unchanged':len(model.all_objects)-1}
print('KIMI_DOJO_V04='+json.dumps(result))
