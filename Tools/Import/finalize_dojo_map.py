"""Resume only the map phase after the hidden-property API correction."""
import unreal, json
from pathlib import Path
OUT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\dojo-refined')
MAP='/Game/Tutorial'
mesh=unreal.EditorAssetLibrary.load_asset('/Game/dojo_tutorial/SM_Dojo_Courtyard_Refined')
assert isinstance(mesh,unreal.StaticMesh)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors=sub.get_all_level_actors()
dojo=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard']
assert len(dojo)==1
dojo=dojo[0]
loc=dojo.get_actor_location(); rot=dojo.get_actor_rotation(); scale=dojo.get_actor_scale3d()
comps=dojo.get_components_by_class(unreal.StaticMeshComponent)
assert len(comps)==1
comps[0].set_static_mesh(mesh)
cube=unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube')
specs={'AirWall_West':((-465,0,250),(.30,18.2,6.0)),'AirWall_East':((465,0,250),(.30,18.2,6.0)),'AirWall_South':((0,-865,250),(9.6,.30,6.0)),'AirWall_North':((0,865,250),(9.6,.30,6.0))}
existing={a.get_actor_label():a for a in actors if a.get_actor_label() in specs}
assert not existing or set(existing)==set(specs), f'Incomplete prior wall set: {list(existing)}'
report={}
for name,(pos,sc) in specs.items():
    wall=existing.get(name) or sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(*pos),unreal.Rotator())
    wall.set_actor_label(name)
    wall.set_actor_scale3d(unreal.Vector(*sc))
    comp=wall.get_component_by_class(unreal.StaticMeshComponent)
    comp.set_static_mesh(cube)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_profile_name('BlockAll')
    wall.set_actor_hidden_in_game(True)
    report[name]={'location':[wall.get_actor_location().x,wall.get_actor_location().y,wall.get_actor_location().z],'scale':[wall.get_actor_scale3d().x,wall.get_actor_scale3d().y,wall.get_actor_scale3d().z],'hidden':wall.hidden,'collision_enabled':str(comp.get_collision_enabled()),'profile':str(comp.get_collision_profile_name())}
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
assert unreal.EditorLoadingAndSavingUtils.save_map(world,MAP)
# Reload the persisted map and verify every critical property from the saved state.
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
actors=sub.get_all_level_actors()
reloaded={a.get_actor_label():a for a in actors if a.get_actor_label() in specs}
assert set(reloaded)==set(specs)
for name,a in reloaded.items():
    c=a.get_component_by_class(unreal.StaticMeshComponent)
    assert a.hidden, name+' must be hidden in game'
    assert c.get_collision_enabled()==unreal.CollisionEnabled.QUERY_AND_PHYSICS
    assert c.get_collision_profile_name()=='BlockAll'
dojo=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard'][0]
assert dojo.get_component_by_class(unreal.StaticMeshComponent).static_mesh==mesh
assert dojo.get_actor_location()==loc and dojo.get_actor_rotation()==rot and dojo.get_actor_scale3d()==scale
bounds=mesh.get_bounds(); body=mesh.get_editor_property('body_setup')
final={'mesh':mesh.get_path_name(),'triangles_lod0':mesh.get_num_triangles(0),'bounds_origin_ue_cm':[bounds.origin.x,bounds.origin.y,bounds.origin.z],'bounds_extent_ue_cm':[bounds.box_extent.x,bounds.box_extent.y,bounds.box_extent.z],'collision_trace':str(body.get_editor_property('collision_trace_flag')),'dojo_transform':{'location':[loc.x,loc.y,loc.z],'yaw':rot.yaw,'scale':[scale.x,scale.y,scale.z]},'material_slots':[str(s.material_slot_name) for s in mesh.get_editor_property('static_materials')],'air_walls':report,'old_blockout_preserved':unreal.EditorAssetLibrary.does_asset_exist('/Game/dojo_tutorial/SM_Dojo_Courtyard'),'map_reloaded_verified':True}
(OUT/'import_and_map_report.json').write_text(json.dumps(final,indent=2),encoding='utf-8')
print('DOJO_MAP_REPORT='+json.dumps(final))
unreal.log('DOJO_MAP_OK')
