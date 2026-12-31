"""Rebuild hand skin while protecting every UV texel also used by other surfaces."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
SOURCE = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v06.png"
TARGET = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v08.png"
if TARGET.exists():
    raise RuntimeError(f"Refusing to overwrite: {TARGET}")
data = json.loads((OUT / "weighted_hand_uv_v05.json").read_text(encoding="utf-8"))
source_image = Image.open(SOURCE).convert("RGB")
W, H = source_image.size
source = np.asarray(source_image, dtype=np.float32)
result = source.copy()
report = []

def blur(array, radius):
    mode = "RGB" if array.ndim == 3 else "L"
    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), mode)
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)

def rasterize(polygons):
    image = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(image)
    for polygon in polygons:
        draw.polygon([(u * (W - 1), (1 - v) * (H - 1)) for u, v in polygon["uv"]], fill=255)
    return image

for name in ("hand_l", "hand_r"):
    def in_hand_volume(p):
        return abs(p["center"][0]) > 0.27 and 0.69 <= p["center"][2] <= 0.915
    region = [p for p in data["polygons"] if p["region"] == name]
    polygons = [p for p in region if p["mean_hand_weight"] >= 0.65 and in_hand_volume(p)]
    # UV islands are reused by this asset. A selected skin island is unsafe if
    # any lower-weight or out-of-volume polygon samples the same texels.
    protected_polygons = [p for p in region if p["mean_hand_weight"] < 0.65 or not in_hand_volume(p)]
    selected_image = rasterize(polygons)
    protected = np.asarray(rasterize(protected_polygons)) > 0
    r, g, b = source[..., 0], source[..., 1], source[..., 2]
    red_cloth = (r > g * 1.55) & (r > b * 1.50) & ((r - g) > 60) & (g < 130)
    safe = (np.asarray(selected_image) > 0) & ~protected & ~red_cloth
    safe_image = Image.fromarray((safe * 255).astype(np.uint8), "L")
    mask = np.asarray(safe_image, dtype=np.float32) / 255.0
    healthy = safe & (r > 170) & (r > g * 1.025) & (g > b * 1.015) & ((r - b) > 24)
    bright = healthy & (r > 195) & (g > 140)
    samples = source[bright] if np.any(bright) else source[healthy]
    if not len(samples):
        raise RuntimeError(f"No healthy skin samples for {name}")
    median = np.clip(np.median(samples, axis=0), [218, 175, 150], [235, 198, 176])
    detail = source - blur(source, 3)
    corrected = np.clip(median[None, None, :] + detail * 0.16, 0, 255)
    alpha = np.asarray(safe_image.filter(ImageFilter.GaussianBlur(0.55)), dtype=np.float32) / 255.0
    alpha[protected | red_cloth] = 0
    alpha *= 0.99
    result = result * (1 - alpha[..., None]) + corrected * alpha[..., None]
    report.append({
        "region": name,
        "polygons": len(polygons),
        "protected_polygons": len(protected_polygons),
        "median_srgb": median.tolist(),
        "repaired_pixels": int(np.sum(alpha > 0.5)),
        "protected_pixels": int(np.sum(protected & (np.asarray(selected_image) > 0))),
    })

result_image = Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), "RGB")
result_image.save(TARGET, compress_level=6)
result_image.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT / "texture_fixed_preview_v08.jpg", quality=94)
(OUT / "texture_repair_report_v08.json").write_text(json.dumps({"source": str(SOURCE), "target": str(TARGET), "regions": report}, indent=2), encoding="utf-8")
print("SKIN_TEXTURE_V08=" + json.dumps({"target": str(TARGET), "regions": report}, ensure_ascii=False))
