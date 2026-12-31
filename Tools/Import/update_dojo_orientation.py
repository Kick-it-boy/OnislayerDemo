"""Update only our refined mesh, preserve native materials, and correct FBX north/south."""
import unreal, json
from pathlib import Path
ROOT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
FBX=ROOT/'AI_Assets'/'dojo_refined'/'Dojo_Refined_v06.fbx'
MESH='/Game/dojo_tutorial/SM_Dojo_Courtyard_Refined'
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)
o=unreal.FbxImportUI()
o.set_editor_property('import_mesh',True); o.set_editor_property('import_as_skeletal',False)
o.set_editor_property('import_animations',False); o.set_editor_property('import_materials',False); o.set_editor_property('import_textures',False)
s=o.get_editor_property('static_mesh_import_data')
s.set_editor_property('combine_meshes',True); s.set_editor_property('convert_scene',True); s.set_editor_property('convert_scene_unit',True)
s.set_editor_property('force_front_x_axis',False); s.set_editor_property('import_uniform_scale',1.0)
s.set_editor_property('auto_generate_collision',False); s.set_editor_property('build_nanite',True)
o.set_editor_property('static_mesh_import_data',s)
t=unreal.AssetImportTask(); t.set_editor_property('filename',str(FBX)); t.set_editor_property('destination_path','/Game/dojo_tutorial')
t.set_editor_property('destination_name','SM_Dojo_Courtyard_Refined'); t.set_editor_property('automated',True)
t.set_editor_property('replace_existing',True); t.set_editor_property('save',True); t.set_editor_property('options',o)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
mesh=unreal.EditorAssetLibrary.load_asset(MESH)
assert isinstance(mesh,unreal.StaticMesh)
for i,slot in enumerate(mesh.get_editor_property('static_materials')):
    name=str(slot.material_slot_name)
    mat=unreal.EditorAssetLibrary.load_asset('/Game/dojo_tutorial/RefinedMaterials/M_'+name)
    assert isinstance(mat,unreal.Material),name
    mesh.set_material(i,mat)
mesh.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
ns=mesh.get_editor_property('nanite_settings'); ns.enabled=True
mesh.set_editor_property('nanite_settings',ns)
assert unreal.EditorAssetLibrary.save_asset(MESH,only_if_is_dirty=False)
# The static high-poly hero is also a large non-Nanite VSM mark source.
hero=unreal.EditorAssetLibrary.load_asset('/Game/hero/SM_HeroBody_Cel')
assert isinstance(hero,unreal.StaticMesh)
hns=hero.get_editor_property('nanite_settings'); hns.enabled=True
hero.set_editor_property('nanite_settings',hns)
assert unreal.EditorAssetLibrary.save_asset('/Game/hero/SM_HeroBody_Cel',only_if_is_dirty=False)
MAP='/Game/Tutorial'
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors=sub.get_all_level_actors()
dojo=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard']
assert len(dojo)==1
dojo=dojo[0]
dojo.get_component_by_class(unreal.StaticMeshComponent).set_static_mesh(mesh)
# This particular FBX conversion maps source -Y to UE +Y. A 180-degree actor yaw
# restores the established Tutorial layout while preserving position and scale.
dojo.set_actor_rotation(unreal.Rotator(pitch=0,yaw=180,roll=0),False)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert unreal.EditorLoadingAndSavingUtils.save_map(world,MAP)
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
dojo=[a for a in sub.get_all_level_actors() if a.get_actor_label()=='SM_Dojo_Courtyard'][0]
assert abs(dojo.get_actor_rotation().yaw-180)<.01
assert dojo.get_actor_location()==unreal.Vector(0,0,0)
assert dojo.get_actor_scale3d()==unreal.Vector(1,1,1)
report={'mesh':MESH,'nanite_enabled':mesh.get_editor_property('nanite_settings').enabled,'hero_nanite_enabled':hero.get_editor_property('nanite_settings').enabled,'actor_yaw':dojo.get_actor_rotation().yaw,'reason':'Restore original Tutorial north/south after FBX coordinate conversion','map_saved_and_reloaded':True}
(ROOT/'Saved'/'QA'/'dojo-refined'/'orientation_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('DOJO_ORIENTATION='+json.dumps(report))
