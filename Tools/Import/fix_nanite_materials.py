import unreal, json
from pathlib import Path
# Keep high-poly hero Nanite, restore the verified non-Nanite dojo render collision.
paths=['/Game/dojo_tutorial/SM_Dojo_Courtyard_Refined','/Game/hero/SM_HeroBody_Cel']
report={}
for path in paths:
    mesh=unreal.EditorAssetLibrary.load_asset(path)
    assert isinstance(mesh,unreal.StaticMesh)
    ns=mesh.get_editor_property('nanite_settings')
    ns.enabled=(path.endswith('SM_HeroBody_Cel'))
    mesh.set_editor_property('nanite_settings',ns)
    assert unreal.EditorAssetLibrary.save_asset(path,only_if_is_dirty=False)
    report[path]={'nanite':mesh.get_editor_property('nanite_settings').enabled,'collision':str(mesh.get_editor_property('body_setup').get_editor_property('collision_trace_flag'))}
# Explicitly allow the hero's cel materials on Nanite, and future-proof dojo materials.
for directory in ['/Game/hero/CelMaterials','/Game/dojo_tutorial/RefinedMaterials']:
    for path in unreal.EditorAssetLibrary.list_assets(directory,recursive=False,include_folder=False):
        if path.split('.')[0]==path: continue
        asset=unreal.EditorAssetLibrary.load_asset(path.split('.')[0])
        if isinstance(asset,unreal.Material):
            asset.set_editor_property('used_with_nanite',True)
            assert unreal.EditorAssetLibrary.save_asset(path.split('.')[0],only_if_is_dirty=False)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)
out=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\dojo-refined\nanite_fix.json')
out.write_text(json.dumps(report,indent=2),encoding='utf-8')
print('NANITE_FIX='+json.dumps(report))
