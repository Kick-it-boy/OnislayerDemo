"""Export the hero with verified external texture paths; do not save over the Blend."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "OniHero_Rebuilt_v01_Game_Smooth.fbx"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
paths = {
    "Color_": ROOT / "textures" / "T_Hero_Rebuilt_BaseColor.jpg",
    "NormalGL_": ROOT / "textures" / "T_Hero_Rebuilt_NormalGL.png",
    "ORM_": ROOT / "textures" / "T_Hero_Rebuilt_ORM.jpg",
}
relinked = []
for prefix, path in paths.items():
    if not path.is_file():
        raise RuntimeError(f"Missing extracted texture: {path}")
    matches = [image for image in bpy.data.images if image.name.startswith(prefix)]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one image for {prefix}")
    image = matches[0]
    image.filepath = str(path)
    if image.packed_file:
        image.unpack(method="REMOVE")
    image.reload()
    if list(image.size) != [4096, 4096]:
        raise RuntimeError(f"Texture reload failed for {image.name}: {list(image.size)}")
    relinked.append({"image": image.name, "path": image.filepath, "size": list(image.size), "colorspace": image.colorspace_settings.name})

names = ["OniHero_Root", "node_4444cb2c-cd26-460c-ab9b-a29ab3c7abd5"]
objects = [bpy.data.objects[name] for name in names]
bpy.ops.object.select_all(action="DESELECT")
for obj in objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = objects[-1]
bpy.ops.export_scene.fbx(filepath=str(OUTPUT), use_selection=True, path_mode="RELATIVE", mesh_smooth_type="FACE")
if not OUTPUT.is_file() or OUTPUT.stat().st_size <= 0:
    raise RuntimeError("FBX export did not produce a non-empty file")
print("KIMI_BLENDER_RESULT=" + json.dumps({"path": str(OUTPUT), "bytes": OUTPUT.stat().st_size, "textures": relinked}, ensure_ascii=False))
