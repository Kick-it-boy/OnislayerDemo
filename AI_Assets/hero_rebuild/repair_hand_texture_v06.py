"""Final hand pass: revert broad v05 hand edits, then repair only connected skin."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
ORIGINAL = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor.jpg"
V05 = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v05.png"
TARGET = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v06.png"
if TARGET.exists():
    raise RuntimeError(f"Refusing to overwrite: {TARGET}")
data = json.loads((OUT/"weighted_hand_uv_v05.json").read_text(encoding="utf-8"))
original_image = Image.open(ORIGINAL).convert("RGB")
base_image = Image.open(V05).convert("RGB")
W, H = original_image.size
original = np.asarray(original_image, dtype=np.float32)
base = np.asarray(base_image, dtype=np.float32).copy()

def mask_for(polys):
    image = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(image)
    for p in polys:
        draw.polygon([(u*(W-1), (1-v)*(H-1)) for u, v in p["uv"]], fill=255)
    return image

def blur(array, radius):
    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), "RGB" if array.ndim == 3 else "L")
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)

# Revert every broad hand-weight edit from v05. This also restores any sleeve
# or trouser polygons that had inherited a small amount of hand weight.
broad_masks = {}
for name in ("hand_l", "hand_r"):
    polys = [p for p in data["polygons"] if p["region"] == name]
    broad = mask_for(polys)
    broad_masks[name] = broad
    m = np.asarray(broad, dtype=np.float32)/255.0
    base = base*(1-m[..., None])+original*m[..., None]

result = base.copy()
overlay = base.copy()
report = []
for name in ("hand_l", "hand_r"):
    # Bone weight alone is insufficient: require the known bare-hand volume.
    polys = [p for p in data["polygons"] if p["region"] == name and abs(p["center"][0]) > 0.27 and 0.69 <= p["center"][2] <= 0.890]
    geometry_image = mask_for(polys)
    geometry = np.asarray(geometry_image, dtype=np.float32)/255.0
    pixels = original
    r, g, b = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    healthy = ((r > 150) & (r > g*1.025) & (g > b*1.015) & ((r-b) > 24) & (geometry > 0)).astype(np.float32)
    healthy_image = Image.fromarray((healthy*255).astype(np.uint8), "L")
    # Close dark gaps inside the skin islands; do not fill the surrounding cloth.
    # Equivalent 120px closure computed at quarter resolution; this avoids a
    # very expensive 121x121 rank filter on every one of 16.7M texels.
    small = healthy_image.resize((1024, 1024), Image.Resampling.NEAREST)
    closed = small.filter(ImageFilter.MaxFilter(31)).filter(ImageFilter.MinFilter(31)).resize((W, H), Image.Resampling.BILINEAR)
    repair = np.asarray(closed, dtype=np.float32)/255.0
    repair *= geometry
    red_cloth = (r > g*1.24) & (r > b*1.24) & ((r-g) > 34) & (g < 135)
    repair[red_cloth] = 0
    bright = healthy*(r > 195)*(g > 140)
    sample = pixels[bright > 0] if np.any(bright > 0) else pixels[healthy > 0]
    median = np.clip(np.median(sample, axis=0), [210, 165, 140], [240, 207, 184])
    weights = np.asarray(healthy_image.filter(ImageFilter.GaussianBlur(28)), dtype=np.float32)/255.0
    local = blur(pixels*healthy[..., None], 28)/np.maximum(weights[..., None], 0.002)
    local[weights < 0.02] = median
    target = np.clip(0.18*local+0.82*median, 0, 255)
    detail = pixels-blur(pixels, 5)
    corrected = np.clip(target+detail*0.30, 0, 255)
    feather = np.asarray(Image.fromarray((repair*255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32)/255.0
    target_luma = target[..., 0]*0.299+target[..., 1]*0.587+target[..., 2]*0.114
    source_luma = pixels[..., 0]*0.299+pixels[..., 1]*0.587+pixels[..., 2]*0.114
    badness = np.clip((target_luma-source_luma)/36, 0, 1)
    alpha = feather*np.maximum(badness, 0.72)*0.97
    result = result*(1-alpha[..., None])+corrected*alpha[..., None]
    tint = np.array([255, 70, 70]) if name == "hand_l" else np.array([60, 130, 255])
    overlay = overlay*(1-(repair*0.42)[..., None])+tint*(repair*0.42)[..., None]
    report.append({"region": name, "polygons": len(polys), "median_srgb": median.tolist(), "repaired_pixels": int(np.sum(alpha > 0.1)), "max_alpha": float(alpha.max())})

result_image = Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), "RGB")
result_image.save(TARGET, compress_level=6)
Image.fromarray(np.clip(overlay, 0, 255).astype(np.uint8), "RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT/"repair_mask_overlay_v06.jpg", quality=92)
result_image.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT/"texture_fixed_preview_v06.jpg", quality=94)
(OUT/"texture_repair_report_v06.json").write_text(json.dumps({"target": str(TARGET), "regions": report}, indent=2), encoding="utf-8")
print("SKIN_TEXTURE_V06=" + json.dumps({"target": str(TARGET), "regions": report}, ensure_ascii=False))
