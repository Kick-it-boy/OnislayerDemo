"""Repair only the outer bare-hand volume with whole-body UV protection."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
SOURCE = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v06.png"
TARGET = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v10.png"
if TARGET.exists():
    raise RuntimeError(f"Refusing to overwrite: {TARGET}")
data = json.loads((OUT / "all_body_uv_ownership_v09.json").read_text(encoding="utf-8"))
source_image = Image.open(SOURCE).convert("RGB")
W, H = source_image.size
source = np.asarray(source_image, dtype=np.float32)

def rasterize(polygons):
    image = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(image)
    for polygon in polygons:
        draw.polygon([(u * (W - 1), (1 - v) * (H - 1)) for u, v in polygon["uv"]], fill=255)
    return image

def blur(array, radius):
    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), "RGB" if array.ndim == 3 else "L")
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)

selected = []
for p in data["polygons"]:
    x, y, z = p["center"]
    hand_weight = p["hand_l"] if x > 0 else p["hand_r"]
    if abs(x) >= 0.31 and 0.69 <= z <= 0.96 and hand_weight >= 0.35:
        selected.append(p)
selected_ids = {p["index"] for p in selected}
protected_polygons = [p for p in data["polygons"] if p["index"] not in selected_ids]
selected_image = rasterize(selected)
protected = np.asarray(rasterize(protected_polygons)) > 0
r, g, b = source[..., 0], source[..., 1], source[..., 2]
red_cloth = (r > g * 1.24) & (r > b * 1.24) & ((r - g) > 34) & (g < 135) & (g < b * 1.18)
safe = (np.asarray(selected_image) > 0) & ~protected & ~red_cloth
safe_image = Image.fromarray((safe * 255).astype(np.uint8), "L")
healthy = safe & (r > 170) & (r > g * 1.025) & (g > b * 1.015) & ((r - b) > 24)
bright = healthy & (r > 195) & (g > 140)
samples = source[bright] if np.any(bright) else source[healthy]
if not len(samples):
    raise RuntimeError("No healthy hand-skin samples")
median = np.clip(np.median(samples, axis=0), [218, 175, 150], [235, 198, 176])
corrected = np.clip(median[None, None, :] + (source - blur(source, 3)) * 0.16, 0, 255)
alpha = np.asarray(safe_image.filter(ImageFilter.GaussianBlur(0.55)), dtype=np.float32) / 255.0
alpha[protected | red_cloth] = 0
alpha *= 0.995
result = source * (1 - alpha[..., None]) + corrected * alpha[..., None]
result_image = Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), "RGB")
result_image.save(TARGET, compress_level=6)
result_image.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT / "texture_fixed_preview_v10.jpg", quality=94)
report = {"source": str(SOURCE), "target": str(TARGET), "selected_hand_polygons": len(selected), "protected_polygons": len(protected_polygons), "median_srgb": median.tolist(), "repaired_pixels": int(np.sum(alpha > 0.5)), "shared_texels_protected": int(np.sum(protected & (np.asarray(selected_image) > 0)))}
(OUT / "texture_repair_report_v10.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("SKIN_TEXTURE_V10=" + json.dumps(report, ensure_ascii=False))
