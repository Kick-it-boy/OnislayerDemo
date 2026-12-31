"""Preserve v05 and add a continuous low-poly hill ring outside the playable courtyard."""
import bpy, math, json
from pathlib import Path
OUT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_refined')
coll=bpy.data.collections['09_Exterior']
verts=[]; faces=[]; n=96
# Continuous annulus: no horizon gaps, all geometry is beyond the invisible boundaries.
for ring in range(3):
    for i in range(n):
        a=2*math.pi*i/n
        wave=math.sin(a*5+.7)*2.2+math.sin(a*11)*1.1
        if ring==0: r=64+3*math.sin(a*7); z=1.0+wave*.15
        elif ring==1: r=103+5*math.sin(a*7); z=13.5+wave
        else: r=178; z=-.05
        verts.append((r*math.cos(a),1+r*math.sin(a),z))
for ring in range(2):
    for i in range(n):
        j=(i+1)%n
        faces.append((ring*n+i,ring*n+j,(ring+1)*n+j,(ring+1)*n+i))
me=bpy.data.meshes.new('Distant_Hill_Ring_Mesh'); me.from_pydata(verts,[],faces); me.update()
ob=bpy.data.objects.new('Distant_Hill_Ring',me); coll.objects.link(ob)
me.materials.append(bpy.data.materials['Dojo_MossGround'])
uv=me.uv_layers.new(name='UVMap')
for poly in me.polygons:
    for li in poly.loop_indices:
        co=me.vertices[me.loops[li].vertex_index].co
        uv.data[li].uv=(co.x*.025,co.y*.025)
blend=OUT/'Dojo_Refined_v06.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
pre=OUT/'previews_v06'; pre.mkdir(exist_ok=True)
scene=bpy.context.scene
for name,cam in [('Overview','CAM_Overview'),('Front','CAM_PlayerView')]:
    scene.camera=bpy.data.objects[cam]; scene.render.filepath=str(pre/(name+'.png')); bpy.ops.render.render(write_still=True)
model=bpy.data.collections['DOJO_MODEL']
bpy.ops.object.select_all(action='DESELECT')
for o in model.all_objects: o.select_set(True)
fbx=OUT/'Dojo_Refined_v06.fbx'
bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',bake_anim=False,add_leaf_bones=False)
print('KIMI_DOJO_HILLS='+json.dumps({'blend':str(blend),'fbx':str(fbx),'hills_radius_m':[64,178],'hill_segments':n,'model_mesh_objects':len(model.all_objects)}))
