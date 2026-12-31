"""Rebuild only strongly hand-weighted skin UVs; leave v06 head and clothing intact."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
SOURCE = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v06.png"
TARGET = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v07.png"
if TARGET.exists():
    raise RuntimeError(f"Refusing to overwrite: {TARGET}")
data = json.loads((OUT / "weighted_hand_uv_v05.json").read_text(encoding="utf-8"))
source_image = Image.open(SOURCE).convert("RGB")
W, H = source_image.size
source = np.asarray(source_image, dtype=np.float32)
result = source.copy()
overlay = source.copy()
report = []

def blur(array, radius):
    mode = "RGB" if array.ndim == 3 else "L"
    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), mode)
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)

for name in ("hand_l", "hand_r"):
    polygons = [
        p for p in data["polygons"]
        if p["region"] == name
        and p["mean_hand_weight"] >= 0.65
        and abs(p["center"][0]) > 0.27
        and 0.69 <= p["center"][2] <= 0.890
    ]
    if not polygons:
        raise RuntimeError(f"No strongly weighted hand polygons for {name}")
    mask_image = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask_image)
    for polygon in polygons:
        draw.polygon([(u * (W - 1), (1 - v) * (H - 1)) for u, v in polygon["uv"]], fill=255)
    mask = np.asarray(mask_image, dtype=np.float32) / 255.0
    r, g, b = source[..., 0], source[..., 1], source[..., 2]
    # Only reject the deeply saturated crimson fabric. Dark, desaturated skin
    # remains eligible; this is deliberately stricter than v06's cloth test.
    red_cloth = (r > g * 1.55) & (r > b * 1.50) & ((r - g) > 60) & (g < 130)
    mask[red_cloth] = 0
    healthy = (mask > 0) & (r > 170) & (r > g * 1.025) & (g > b * 1.015) & ((r - b) > 24)
    bright = healthy & (r > 195) & (g > 140)
    samples = source[bright] if np.any(bright) else source[healthy]
    if not len(samples):
        raise RuntimeError(f"No healthy skin samples for {name}")
    median = np.clip(np.median(samples, axis=0), [218, 175, 150], [235, 198, 176])
    # Preserve a little fine surface information without carrying over the
    # large near-black stains present in the source's low-frequency colours.
    detail = source - blur(source, 3)
    corrected = np.clip(median[None, None, :] + detail * 0.16, 0, 255)
    feather = np.asarray(mask_image.filter(ImageFilter.GaussianBlur(0.65)), dtype=np.float32) / 255.0
    feather[red_cloth] = 0
    alpha = feather * 0.985
    result = result * (1 - alpha[..., None]) + corrected * alpha[..., None]
    tint = np.array([255, 70, 70]) if name == "hand_l" else np.array([60, 130, 255])
    overlay = overlay * (1 - (mask * 0.42)[..., None]) + tint * (mask * 0.42)[..., None]
    report.append({
        "region": name,
        "polygons": len(polygons),
        "minimum_hand_weight": 0.65,
        "median_srgb": median.tolist(),
        "repaired_pixels": int(np.sum(alpha > 0.5)),
        "excluded_crimson_pixels": int(np.sum(red_cloth & (np.asarray(mask_image) > 0))),
    })

result_image = Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), "RGB")
result_image.save(TARGET, compress_level=6)
Image.fromarray(np.clip(overlay, 0, 255).astype(np.uint8), "RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT / "repair_mask_overlay_v07.jpg", quality=92)
result_image.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT / "texture_fixed_preview_v07.jpg", quality=94)
(OUT / "texture_repair_report_v07.json").write_text(json.dumps({"source": str(SOURCE), "target": str(TARGET), "regions": report}, indent=2), encoding="utf-8")
print("SKIN_TEXTURE_V07=" + json.dumps({"target": str(TARGET), "regions": report}, ensure_ascii=False))
