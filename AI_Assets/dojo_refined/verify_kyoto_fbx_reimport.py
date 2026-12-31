"""Empty-scene structural reimport check for both v07 FBX deliverables."""
import bpy, json
from pathlib import Path
OUT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_refined')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
report={}
source_report=json.loads((OUT/'kyoto_backdrop_build_report.json').read_text(encoding='utf-8'))
for filename,expected_objects,expected_triangles in [('Dojo_Refined_v07.fbx',29,source_report['dojo_triangles']),('Kyoto_Machiya_Backdrop_v01.fbx',57,48544)]:
    before=set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(OUT/filename))
    objects=[o for o in set(bpy.data.objects)-before if o.type=='MESH']
    assert len(objects)==expected_objects,(filename,len(objects))
    triangles=0
    for obj in objects:
        obj.data.calc_loop_triangles()
        triangles+=len(obj.data.loop_triangles)
        assert len(obj.data.vertices)>0
        assert len(obj.data.materials)>0
    assert triangles==expected_triangles,(filename,triangles)
    report[filename]={'mesh_objects':len(objects),'triangles':triangles,'materials':sorted({m.name for o in objects for m in o.data.materials if m})}
(OUT/'fbx_reimport_report_v07.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('KYOTO_FBX_REIMPORT_OK='+json.dumps(report,ensure_ascii=False))
