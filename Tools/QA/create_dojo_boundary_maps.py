"""Rebuild isolated real-input boundary QA maps from the current production Tutorial."""
from pathlib import Path
import json
import unreal
ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT = ROOT / 'Saved' / 'QA' / 'dojo-refined' / 'boundary'
OUT.mkdir(parents=True, exist_ok=True)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
cube = unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube')
configs = {
    'North': {'spawn': (-100, 700, 220), 'yaw': 90, 'floor_z': 95},
    'South': {'spawn': (0, -700, 100), 'yaw': 90, 'floor_z': -25},
    'West': {'spawn': (-300, 0, 220), 'yaw': 90, 'floor_z': 95},
    'East': {'spawn': (300, 0, 220), 'yaw': 90, 'floor_z': 95},
}
report = {}
for side, cfg in configs.items():
    path = '/Game/QA/KyotoBoundary_' + side
    assert unreal.EditorAssetLibrary.duplicate_asset('/Game/Tutorial', path)
    assert unreal.EditorLoadingAndSavingUtils.load_map(path)
    actors = sub.get_all_level_actors()
    starts = [a for a in actors if isinstance(a, unreal.PlayerStart)]
    assert len(starts) == 1, (side, len(starts))
    starts[0].set_actor_location(unreal.Vector(*cfg['spawn']), False, False)
    starts[0].set_actor_rotation(unreal.Rotator(pitch=0, yaw=cfg['yaw'], roll=0), False)
    # Only the explicit invisible boundary walls and a simple test floor may collide.
    for actor in actors:
        if isinstance(actor, unreal.StaticMeshActor):
            label = actor.get_actor_label()
            comp = actor.get_component_by_class(unreal.StaticMeshComponent)
            if label.startswith('AirWall_'):
                comp.set_collision_profile_name('BlockAll')
                comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
            else:
                comp.set_collision_profile_name('NoCollision')
                comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    floor = sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, cfg['floor_z']), unreal.Rotator())
    floor.set_actor_label('QA_Only_Floor')
    floor.set_actor_scale3d(unreal.Vector(9, 17, .5))
    floor.set_actor_hidden_in_game(True)
    comp = floor.get_component_by_class(unreal.StaticMeshComponent)
    comp.set_static_mesh(cube)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_profile_name('BlockAll')
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    assert unreal.EditorLoadingAndSavingUtils.save_map(world, path)
    report[side] = {'map': path, 'spawn': cfg['spawn'], 'isolated_to_air_walls_and_floor': True}
(OUT / 'kyoto_qa_maps.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('KYOTO_BOUNDARY_MAPS_OK=' + json.dumps(report))
