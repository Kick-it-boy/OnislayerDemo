"""Apply only the v07 texture to a new armed character source."""
from pathlib import Path
import json
import bpy
ROOT = Path(__file__).resolve().parent
TEXTURE = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v07.png"
OUTPUT = ROOT / "OniHero_Rebuilt_Armed_v07.blend"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
images = [image for image in bpy.data.images if image.name.startswith("Color_")]
assert len(images) == 1 and images[0].filepath.endswith("T_Hero_Rebuilt_BaseColor_SkinFixed_v06.png")
image = images[0]
if image.packed_file:
    image.unpack(method="REMOVE")
image.filepath = str(TEXTURE)
image.reload()
image.colorspace_settings.name = "sRGB"
image.pack()
assert len(body.data.vertices) == 18834 and len(rig.data.bones) == 24
assert {a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")} == {"A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump"}
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
report = {"output": str(OUTPUT), "texture": str(TEXTURE), "image_size": list(image.size), "packed": bool(image.packed_file), "bone_count": len(rig.data.bones), "body_vertices": len(body.data.vertices)}
(ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04" / "blend_v07_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("SKIN_FIXED_BLEND_V07=" + json.dumps(report, ensure_ascii=False))
