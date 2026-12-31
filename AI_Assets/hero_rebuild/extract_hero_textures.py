"""Extract the generated hero's packed PNG textures without resampling them."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "textures"
OUTPUT.mkdir(exist_ok=True)
role_by_prefix = {
    "Color_": "T_Hero_Rebuilt_BaseColor",
    "NormalGL_": "T_Hero_Rebuilt_NormalGL",
    "ORM_": "T_Hero_Rebuilt_ORM",
}
report = []
for prefix, basename in role_by_prefix.items():
    matches = [image for image in bpy.data.images if image.name.startswith(prefix)]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one packed image starting with {prefix}, found {len(matches)}")
    image = matches[0]
    if not image.packed_file:
        raise RuntimeError(f"Image is not packed: {image.name}")
    data = image.packed_file.data
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = ".png"
    elif data.startswith(b"\xff\xd8\xff"):
        extension = ".jpg"
    else:
        raise RuntimeError(f"Expected PNG or JPEG data for {image.name}; magic={data[:12].hex()}")
    path = OUTPUT / (basename + extension)
    if path.exists():
        raise RuntimeError(f"Refusing to overwrite: {path}")
    path.write_bytes(data)
    report.append({"role": prefix.rstrip("_"), "sourceImage": image.name, "size": list(image.size), "path": str(path), "bytes": len(data), "colorspace": image.colorspace_settings.name})
(ROOT / "texture_extract_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps(report, ensure_ascii=False))
