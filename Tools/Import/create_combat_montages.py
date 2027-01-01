"""Create one-slot preview montages directly from the retargeted community clips."""
from pathlib import Path
import json
import unreal

DEST = '/Game/hero/CombatPreview/Montages'
CLIPS = {
    'AM_Combat_LightCombo': 'Sword_Regular_Combo',
    'AM_Combat_HeavyCombo': 'Sword_Heavy_Combo',
    'AM_Combat_Dash': 'Sword_Dash',
    'AM_Combat_SingleA': 'Sword_Regular_A',
    'AM_Combat_SingleB': 'Sword_Regular_B',
    'AM_Combat_SingleC': 'Sword_Regular_C',
    'AM_Combat_Block': 'Sword_Block',
}
BASE = '/Game/hero/CombatPreview/Animations/SKM_Quaternius_UAL2Armature_'
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
tools = unreal.AssetToolsHelpers.get_asset_tools()
report = {}
for name, clip_name in CLIPS.items():
    path = DEST + '/' + name
    clip = unreal.load_asset(BASE + clip_name)
    if not isinstance(clip, unreal.AnimSequence):
        raise RuntimeError('Missing retargeted clip ' + clip_name)
    montage = unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None
    if montage is None:
        factory = unreal.AnimMontageFactory()
        factory.set_editor_property('target_skeleton', clip.get_editor_property('skeleton'))
        factory.set_editor_property('source_animation', clip)
        montage = tools.create_asset(name, DEST, unreal.AnimMontage, factory)
    if not isinstance(montage, unreal.AnimMontage) or montage.get_play_length() <= 0.0:
        raise RuntimeError('Could not create a playable montage ' + name)
    # Combat clips contain full-body footwork and must use the ABP's full-body slot.
    # Do not split them at spine_01: pelvis, legs and coat bones belong to the attack pose.
    tracks = montage.get_editor_property('slot_anim_tracks')
    for index, track in enumerate(tracks):
        tracks[index] = unreal.SlotAnimationTrack(
            slot_name='DefaultSlot', anim_track=track.get_editor_property('anim_track'))
    montage.set_editor_property('slot_anim_tracks', tracks)
    blend_in = montage.get_editor_property('blend_in')
    blend_in.set_editor_property('blend_time', 0.14)
    montage.set_editor_property('blend_in', blend_in)
    blend_out = montage.get_editor_property('blend_out')
    blend_out.set_editor_property('blend_time', 0.20)
    montage.set_editor_property('blend_out', blend_out)
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)
    report[name] = {'path': path, 'clip': clip.get_path_name(), 'seconds': montage.get_play_length()}
Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\combat-preview\montages.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
report
