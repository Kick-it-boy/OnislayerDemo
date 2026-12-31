"""Reopen v07 read-only and verify source geometry, materials and hill normals."""
import bpy, json
from pathlib import Path
OUT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_refined')
assert Path(bpy.data.filepath)==OUT/'Dojo_Refined_v07.blend'
counts={}
total=0
for cname,expected in [('10_Machiya_Near',24),('11_Machiya_Far',32),('12_Kyoto_Street',1)]:
    objects=[o for o in bpy.data.collections[cname].all_objects if o.type=='MESH']
    assert len(objects)==expected,(cname,len(objects))
    triangles=0
    for obj in objects:
        obj.data.calc_loop_triangles()
        triangles+=len(obj.data.loop_triangles)
    counts[cname]={'objects':len(objects),'triangles':triangles}
    total+=triangles
assert total==48544,total
material_checks={}
for mat in bpy.data.materials:
    if not mat.name.startswith('Kyoto_'): continue
    nodes=list(mat.node_tree.nodes)
    bsdf=[n for n in nodes if n.bl_idname=='ShaderNodeBsdfPrincipled']
    output=[n for n in nodes if n.bl_idname=='ShaderNodeOutputMaterial']
    assert len(bsdf)==1 and len(output)==1,(mat.name,len(bsdf),len(output))
    images=[n.image for n in nodes if n.bl_idname=='ShaderNodeTexImage' and n.image]
    assert all(image.packed_file for image in images),mat.name
    material_checks[mat.name]={'principled_nodes':len(bsdf),'outputs':len(output),'packed_images':len(images)}
hill=bpy.data.objects['Distant_Hill_Ring']
average_z=sum(p.normal.z for p in hill.data.polygons)/len(hill.data.polygons)
assert average_z>.9,average_z
dojo_objects=[o for o in bpy.data.collections['DOJO_MODEL'].all_objects if o.type=='MESH']
assert len(dojo_objects)==29
dojo_triangles=0
depsgraph=bpy.context.evaluated_depsgraph_get()
for obj in dojo_objects:
    evaluated=obj.evaluated_get(depsgraph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    dojo_triangles+=len(mesh.loop_triangles)
    evaluated.to_mesh_clear()
report_path=OUT/'kyoto_backdrop_build_report.json'
report=json.loads(report_path.read_text(encoding='utf-8'))
report.update({'near_machiya':24,'far_machiya':32,'dojo_triangles':dojo_triangles,'source_reopen_verified':True,'collection_checks':counts,'material_checks':material_checks,'hill_average_normal_z':average_z})
report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('KYOTO_SOURCE_REOPEN_OK='+json.dumps({'triangles':total,'dojo_triangles':dojo_triangles,'collections':counts,'hill_average_normal_z':average_z,'materials':len(material_checks)}))
