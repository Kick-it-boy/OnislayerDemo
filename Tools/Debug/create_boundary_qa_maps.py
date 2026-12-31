"""Create disposable QA maps; production Tutorial is never modified."""
import unreal, json
from pathlib import Path
ROOT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT=ROOT/'Saved'/'QA'/'dojo-refined'/'boundary'
OUT.mkdir(parents=True,exist_ok=True)
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cube=unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube')
configs={
'North':{'spawn':(-100,700,220),'yaw':90,'key':'W','floor_z':95,'trace':((0,800,200),(0,900,200))},
'South':{'spawn':(0,-700,100),'yaw':90,'key':'S','floor_z':-25,'trace':((0,-800,100),(0,-900,100))},
'West':{'spawn':(-300,0,220),'yaw':90,'key':'D','floor_z':95,'trace':((-400,0,200),(-500,0,200))},
'East':{'spawn':(300,0,220),'yaw':90,'key':'A','floor_z':95,'trace':((400,0,200),(500,0,200))},
}
report={}
for side,cfg in configs.items():
    path=f'/Game/QA/DojoBoundary_{side}'
    duplicate=unreal.EditorAssetLibrary.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else unreal.EditorAssetLibrary.duplicate_asset('/Game/Tutorial',path)
    assert duplicate
    assert unreal.EditorLoadingAndSavingUtils.load_map(path)
    actors=sub.get_all_level_actors()
    dojo=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard'][0]
    # QA setup isolates the four explicit boundary walls from decorative collision.
    dojo.get_component_by_class(unreal.StaticMeshComponent).set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    starts=[a for a in actors if isinstance(a,unreal.PlayerStart)]
    assert len(starts)==1
    starts[0].set_actor_location(unreal.Vector(*cfg['spawn']),False,False)
    starts[0].set_actor_rotation(unreal.Rotator(pitch=0,yaw=cfg['yaw'],roll=0),False)
    floor=sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,cfg['floor_z']),unreal.Rotator())
    floor.set_actor_label('QA_Only_Floor'); floor.set_actor_scale3d(unreal.Vector(9,17,.5)); floor.set_actor_hidden_in_game(True)
    comp=floor.get_component_by_class(unreal.StaticMeshComponent); comp.set_static_mesh(cube)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS); comp.set_collision_profile_name('BlockAll')
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    trace=unreal.SystemLibrary.line_trace_single(world,unreal.Vector(*cfg['trace'][0]),unreal.Vector(*cfg['trace'][1]),unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[],unreal.DrawDebugTrace.NONE,True)
    assert unreal.EditorLoadingAndSavingUtils.save_map(world,path)
    report[side]={'map':path,'spawn':cfg['spawn'],'key':cfg['key'],'trace_result':str(trace)}
(OUT/'qa_maps.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('BOUNDARY_QA_MAPS='+json.dumps(report))
