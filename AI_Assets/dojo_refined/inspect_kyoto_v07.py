"""Read-only inspection of the saved v07 scene."""
import bpy, json
from pathlib import Path
OUT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_refined')
assert Path(bpy.data.filepath)==OUT/'Dojo_Refined_v07.blend'
report={'collections':{},'materials':{},'hill':{}}
for cname in ['10_Machiya_Near','11_Machiya_Far','12_Kyoto_Street']:
    objects=[o for o in bpy.data.collections[cname].all_objects if o.type=='MESH']
    rows=[]
    for o in objects:
        o.data.calc_loop_triangles()
        rows.append({'name':o.name,'triangles':len(o.data.loop_triangles),'slots':[m.name for m in o.data.materials]})
    report['collections'][cname]={'objects':len(objects),'triangles':sum(r['triangles'] for r in rows),'largest':sorted(rows,key=lambda r:r['triangles'],reverse=True)[:3]}
for name in ['Kyoto_Cobblestone','Kyoto_WeatheredCedar','Kyoto_LimePlaster','Kyoto_ForestGround']:
    m=bpy.data.materials[name]
    report['materials'][name]={'nodes':[(n.name,n.bl_idname) for n in m.node_tree.nodes],'links':[(l.from_node.name,l.from_socket.name,l.to_node.name,l.to_socket.name) for l in m.node_tree.links]}
hill=bpy.data.objects['Distant_Hill_Ring']
report['hill']={'material':hill.data.materials[0].name,'average_normal_z':sum(p.normal.z for p in hill.data.polygons)/len(hill.data.polygons)}
(OUT/'inspect_v07.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
