"""Back up the current combat retarget set, then retarget from forward-aligned UAL2."""
from pathlib import Path
import sys
import json
import unreal

SOURCE = '/Game/hero/CombatPreview/SourceAligned'
DEST = '/Game/hero/CombatPreview/Animations'
BACKUP = '/Game/hero/CombatPreview/BeforeSkeletonFix'
CLIPS = ['A_TPose', 'Sword_Regular_A', 'Sword_Regular_B', 'Sword_Regular_C',
         'Sword_Regular_Combo', 'Sword_Heavy_Combo', 'Sword_Dash', 'Sword_Block']
if not unreal.EditorAssetLibrary.does_directory_exist(BACKUP):
    backup_report = {}
    for path in unreal.EditorAssetLibrary.list_assets(DEST, recursive=False, include_folder=False):
        name = path.rsplit('/', 1)[-1]
        copied = unreal.EditorAssetLibrary.duplicate_asset(path, BACKUP + '/' + name)
        if copied is None:
            raise RuntimeError('Could not back up ' + path)
        backup_report[path] = copied.get_path_name()
    unreal.EditorAssetLibrary.save_directory(BACKUP, only_if_is_dirty=False, recursive=True)
else:
    backup_report = {p: BACKUP + '/' + p.rsplit('/', 1)[-1]
                     for p in unreal.EditorAssetLibrary.list_assets(DEST, recursive=False, include_folder=False)}
    print('Using the existing pre-fix backup; it will not be overwritten')
assets = [SOURCE + '/SKM_Quaternius_UAL2Armature_' + name for name in CLIPS]
sys.argv = ['retarget_anims.py', '/Game/hero/KatanaClear_v23/SK_HeroBody_KatanaClear_v23', DEST] + assets + ['source=' + SOURCE + '/SKM_Quaternius_UAL2']
script = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Tools\Import\retarget_anims.py')
exec(compile(script.read_text(encoding='utf-8'), str(script), 'exec'))
report_path = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\skeleton-audit\formal_retarget.json')
report_path.write_text(json.dumps({'backup': backup_report, 'aligned_source': SOURCE, 'clips': assets}, indent=2), encoding='utf-8')
print('FORMAL_ALIGNED_RETARGET_OK=' + str(report_path))
