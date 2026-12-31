# Export the dojo blockout to FBX for Unreal import (headless).
import bpy, os

SRC = r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_tutorial\dojo_tutorial_v01.blend"
DST = r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository\AI_Assets\dojo_tutorial\dojo_tutorial_v01.fbx"

bpy.ops.wm.open_mainfile(filepath=SRC, use_scripts=False)
for o in bpy.data.objects:
    o.select_set(o.type == 'MESH' and not o.hide_viewport and not o.hide_render)
bpy.ops.export_scene.fbx(
    filepath=DST,
    use_selection=True,
    object_types={'MESH'},
    apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_ALL',
    mesh_smooth_type='FACE',
    bake_anim=False,
    add_leaf_bones=False,
    path_mode='AUTO',
)
print("FBX_EXPORTED:", DST, os.path.getsize(DST))