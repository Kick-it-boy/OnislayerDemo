"""Rerunnable map stage for the already imported Kyoto backdrop and v07 dojo."""
from pathlib import Path
import json
import unreal
ROOT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT=ROOT/'Saved'/'QA'/'dojo-refined'
ASSET_DIR='/Game/dojo_tutorial'
DOJO_PATH=ASSET_DIR+'/SM_Dojo_Courtyard_Refined_v07'
CITY_PATH=ASSET_DIR+'/SM_Kyoto_Machiya_Backdrop'
if not unreal.EditorAssetLibrary.does_asset_exist(DOJO_PATH):
    options=unreal.FbxImportUI()
    options.set_editor_property('import_mesh',True)
    options.set_editor_property('import_as_skeletal',False)
    options.set_editor_property('import_animations',False)
    options.set_editor_property('import_materials',False)
    options.set_editor_property('import_textures',False)
    data=options.get_editor_property('static_mesh_import_data')
    data.set_editor_property('combine_meshes',True)
    data.set_editor_property('convert_scene',True)
    data.set_editor_property('convert_scene_unit',True)
    data.set_editor_property('force_front_x_axis',False)
    data.set_editor_property('import_uniform_scale',1.0)
    data.set_editor_property('auto_generate_collision',False)
    data.set_editor_property('build_nanite',False)
    options.set_editor_property('static_mesh_import_data',data)
    task=unreal.AssetImportTask()
    task.set_editor_property('filename',str(ROOT/'AI_Assets'/'dojo_refined'/'Dojo_Refined_v07.fbx'))
    task.set_editor_property('destination_path',ASSET_DIR)
    task.set_editor_property('destination_name','SM_Dojo_Courtyard_Refined_v07')
    task.set_editor_property('automated',True)
    task.set_editor_property('replace_existing',False)
    task.set_editor_property('save',True)
    task.set_editor_property('options',options)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
dojo=unreal.EditorAssetLibrary.load_asset(DOJO_PATH)
city=unreal.EditorAssetLibrary.load_asset(CITY_PATH)
assert isinstance(dojo,unreal.StaticMesh) and isinstance(city,unreal.StaticMesh)
for i,slot in enumerate(dojo.get_editor_property('static_materials')):
    name=str(slot.material_slot_name)
    directory='KyotoMaterials' if name.startswith('Kyoto_') else 'RefinedMaterials'
    mat=unreal.EditorAssetLibrary.load_asset(ASSET_DIR+'/'+directory+'/M_'+name)
    assert isinstance(mat,unreal.Material),name
    dojo.set_material(i,mat)
dojo.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
ns=dojo.get_editor_property('nanite_settings')
ns.enabled=False
dojo.set_editor_property('nanite_settings',ns)
assert unreal.EditorAssetLibrary.save_asset(DOJO_PATH,only_if_is_dirty=False)
# FBX payload contains 229642 triangles; the built UE render mesh has 229454.
assert dojo.get_num_triangles(0)==229454,dojo.get_num_triangles(0)
assert 'Kyoto_ForestGround' in [str(s.material_slot_name) for s in dojo.get_editor_property('static_materials')]
assert city.get_num_triangles(0)==48544,city.get_num_triangles(0)
for mesh in [dojo,city]:
    for slot in mesh.get_editor_property('static_materials'):
        assert isinstance(slot.material_interface,unreal.Material),str(slot.material_slot_name)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)
MAP='/Game/Tutorial'
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors=sub.get_all_level_actors()
dojos=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard']
assert len(dojos)==1
dojo_actor=dojos[0]
dojo_actor.get_component_by_class(unreal.StaticMeshComponent).set_static_mesh(dojo)
dojo_actor.set_actor_rotation(unreal.Rotator(pitch=0,yaw=180,roll=0),False)
existing=[a for a in actors if a.get_actor_label()=='Kyoto_Machiya_Backdrop']
assert len(existing)<=1
city_actor=existing[0] if existing else sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0),unreal.Rotator())
city_actor.set_actor_label('Kyoto_Machiya_Backdrop')
city_actor.set_actor_location(unreal.Vector(0,0,0),False,False)
city_actor.set_actor_rotation(unreal.Rotator(pitch=0,yaw=180,roll=0),False)
city_actor.set_actor_scale3d(unreal.Vector(1,1,1))
city_comp=city_actor.get_component_by_class(unreal.StaticMeshComponent)
city_comp.set_static_mesh(city)
city_comp.set_collision_profile_name('NoCollision')
city_comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
city_comp.set_editor_property('generate_overlap_events',False)
# The backdrop never participates in gameplay; excluding distant non-Nanite casters
# prevents VSM non-Nanite marking queue overflow while retaining received lighting.
city_comp.set_cast_shadow(False)
city_actor.set_actor_hidden_in_game(False)
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert unreal.EditorLoadingAndSavingUtils.save_map(world,MAP)
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
actors=sub.get_all_level_actors()
city_actor=[a for a in actors if a.get_actor_label()=='Kyoto_Machiya_Backdrop']
assert len(city_actor)==1
city_actor=city_actor[0]
city_comp=city_actor.get_component_by_class(unreal.StaticMeshComponent)
dojo_actor=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard'][0]
walls={}
for name in ['AirWall_North','AirWall_South','AirWall_West','AirWall_East']:
    found=[a for a in actors if a.get_actor_label()==name]
    assert len(found)==1,name
    actor=found[0]
    comp=actor.get_component_by_class(unreal.StaticMeshComponent)
    walls[name]={'location':[actor.get_actor_location().x,actor.get_actor_location().y,actor.get_actor_location().z],'profile':str(comp.get_collision_profile_name()),'collision_enabled':str(comp.get_collision_enabled()),'hidden_in_game':actor.hidden}
report={
    'dojo_mesh':DOJO_PATH,
    'dojo_triangles':dojo.get_num_triangles(0),
    'dojo_nanite':dojo.get_editor_property('nanite_settings').enabled,
    'dojo_collision':str(dojo.get_editor_property('body_setup').get_editor_property('collision_trace_flag')),
    'city_mesh':CITY_PATH,
    'city_triangles':city.get_num_triangles(0),
    'city_material_slots':[str(s.material_slot_name) for s in city.get_editor_property('static_materials')],
    'city_actor':{'location':[city_actor.get_actor_location().x,city_actor.get_actor_location().y,city_actor.get_actor_location().z],'yaw':city_actor.get_actor_rotation().yaw,'collision_enabled':str(city_comp.get_collision_enabled()),'profile':str(city_comp.get_collision_profile_name()),'cast_shadow':city_comp.get_editor_property('cast_shadow'),'hidden_in_game':city_actor.hidden},
    'dojo_actor_yaw':dojo_actor.get_actor_rotation().yaw,
    'air_walls':walls,
    'map_saved_and_reloaded':True,
    'old_blockout_preserved':unreal.EditorAssetLibrary.does_asset_exist(ASSET_DIR+'/SM_Dojo_Courtyard'),
    'texture_sets':['weathered_planks','painted_plaster_wall','clay_plaster','cobblestone_floor_01','forest_ground_04'],
}
(OUT/'kyoto_import_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('KYOTO_IMPORT_REPORT='+json.dumps(report,ensure_ascii=False))
unreal.log('KYOTO_IMPORT_OK')
