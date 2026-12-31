"""Create disposable four-direction playtest maps from the saved production Tutorial."""
from pathlib import Path
import json
import unreal
ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT = ROOT / 'Saved' / 'QA' / 'dojo-refined' / 'kyoto-views'
OUT.mkdir(parents=True, exist_ok=True)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
report = {}
for direction, yaw in [('North', 90), ('East', 0), ('South', -90), ('West', 180)]:
    path = '/Game/QA/KyotoView_' + direction
    world_asset = (unreal.EditorAssetLibrary.load_asset(path)
                   if unreal.EditorAssetLibrary.does_asset_exist(path)
                   else unreal.EditorAssetLibrary.duplicate_asset('/Game/Tutorial', path))
    assert world_asset, path
    assert unreal.EditorLoadingAndSavingUtils.load_map(path)
    starts = [a for a in sub.get_all_level_actors() if isinstance(a, unreal.PlayerStart)]
    assert len(starts) == 1
    starts[0].set_actor_rotation(unreal.Rotator(pitch=0, yaw=yaw, roll=0), False)
    city = [a for a in sub.get_all_level_actors() if a.get_actor_label() == 'Kyoto_Machiya_Backdrop']
    assert len(city) == 1
    city[0].get_component_by_class(unreal.StaticMeshComponent).set_cast_shadow(False)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    assert unreal.EditorLoadingAndSavingUtils.save_map(world, path)
    report[direction] = {'map': path, 'yaw': yaw, 'city_present': True}
(OUT / 'view_maps.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('KYOTO_VIEW_MAPS_OK=' + json.dumps(report))
