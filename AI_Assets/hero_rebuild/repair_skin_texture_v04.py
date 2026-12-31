"""Repair baked dark blocks in head/hand skin UVs without flattening facial lines."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
SOURCE = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor.jpg"
TARGET = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v04.png"
if TARGET.exists():
    raise RuntimeError(f"Refusing to overwrite: {TARGET}")
data = json.loads((OUT / "skin_uv_polygons.json").read_text(encoding="utf-8"))
source_image = Image.open(SOURCE).convert("RGB")
W, H = source_image.size
source = np.asarray(source_image, dtype=np.float32)


def polygon_mask(region):
    mask = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask)
    count = 0
    for poly in data["polygons"]:
        c = poly["center"]
        n = poly["normal"]
        if poly["region"] == "head" and region == "head":
            selected = 1.50 <= c[2] <= 1.74 and abs(c[0]) <= 0.13 and c[1] < -0.040 and n[1] < -0.05
        elif poly["region"] == region:
            selected = 0.70 <= c[2] <= 0.900
        else:
            selected = False
        if not selected:
            continue
        points = [(u * (W - 1), (1.0 - v) * (H - 1)) for u, v in poly["uv"]]
        if not points:
            continue
        draw.polygon(points, fill=255)
        count += 1
    return mask, count


def blur_array(array, radius):
    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), "RGB" if array.ndim == 3 else "L")
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)


def crop_bounds(mask, padding=60):
    bbox = mask.getbbox()
    if bbox is None:
        raise RuntimeError("Empty UV mask")
    return (max(0, bbox[0]-padding), max(0, bbox[1]-padding), min(W, bbox[2]+padding), min(H, bbox[3]+padding))


result = source.copy()
report = []
mask_overlay = source.copy()
region_colors = {"head": np.array([50, 255, 80]), "hand_l": np.array([255, 80, 80]), "hand_r": np.array([60, 130, 255])}
for region in ("head", "hand_l", "hand_r"):
    geometry_mask, polygon_count = polygon_mask(region)
    bounds = crop_bounds(geometry_mask)
    x0, y0, x1, y1 = bounds
    geom = np.asarray(geometry_mask.crop(bounds), dtype=np.float32) / 255.0
    pixels = source[y0:y1, x0:x1].copy()
    r, g, b = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    healthy = ((r > 125) & (r > g * 1.025) & (g > b * 1.015) & ((r - b) > 22) & (geom > 0)).astype(np.float32)
    healthy_image = Image.fromarray((healthy * 255).astype(np.uint8), "L")
    if region == "head":
        # Close small dark holes in skin, not the larger surrounding hair mass.
        closed = healthy_image.filter(ImageFilter.MaxFilter(61)).filter(ImageFilter.MinFilter(61))
        repair_mask = np.asarray(closed, dtype=np.float32) / 255.0
        repair_mask *= geom
        low_radius, detail_radius, detail_strength = 30, 7, 0.72
    else:
        repair_mask = geom
        low_radius, detail_radius, detail_strength = 34, 5, 0.52
    # Normalized convolution estimates healthy local skin colour without
    # dragging dark baked bars into the repaired low-frequency tones.
    weights = np.asarray(healthy_image.filter(ImageFilter.GaussianBlur(low_radius)), dtype=np.float32) / 255.0
    healthy_pixels = pixels * healthy[..., None]
    numerator = blur_array(healthy_pixels, low_radius)
    target = numerator / np.maximum(weights[..., None], 0.002)
    valid_healthy = healthy > 0
    median = np.median(pixels[valid_healthy], axis=0) if np.any(valid_healthy) else np.array([225.0, 181.0, 157.0])
    fallback = weights < 0.015
    target[fallback] = median
    target = np.clip(target, 0, 255)
    detail = pixels - blur_array(pixels, detail_radius)
    corrected = np.clip(target + detail * detail_strength, 0, 255)
    target_luma = target[..., 0]*0.299 + target[..., 1]*0.587 + target[..., 2]*0.114
    source_luma = pixels[..., 0]*0.299 + pixels[..., 1]*0.587 + pixels[..., 2]*0.114
    badness = np.clip((target_luma - source_luma - 4.0) / 48.0, 0.0, 1.0)
    feather = np.asarray(Image.fromarray((repair_mask*255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(1.1)), dtype=np.float32) / 255.0
    alpha = (badness * feather)[..., None]
    result[y0:y1, x0:x1] = pixels*(1-alpha) + corrected*alpha
    overlay_alpha = (repair_mask * 0.42)[..., None]
    mask_overlay[y0:y1, x0:x1] = mask_overlay[y0:y1, x0:x1]*(1-overlay_alpha) + region_colors[region]*overlay_alpha
    report.append({"region": region, "polygons": polygon_count, "crop": bounds, "healthy_median_srgb": median.tolist(), "max_repair_alpha": float(alpha.max()), "mean_repair_alpha": float(alpha.mean())})

result_image = Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), "RGB")
result_image.save(TARGET, compress_level=6)
Image.fromarray(np.clip(mask_overlay, 0, 255).astype(np.uint8), "RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT / "repair_mask_overlay.jpg", quality=92)
# A side-by-side texture preview is diagnostic only; the full PNG is lossless.
comparison = Image.new("RGB", (1600, 800), (28, 30, 34))
for row, entry in enumerate(report):
    bounds = entry["crop"]
    before = source_image.crop(bounds)
    after = result_image.crop(bounds)
    before.thumbnail((520, 240), Image.Resampling.LANCZOS)
    after.thumbnail((520, 240), Image.Resampling.LANCZOS)
    comparison.paste(before, (20, 20 + row*260))
    comparison.paste(after, (560, 20 + row*260))
comparison.save(OUT / "texture_before_after.jpg", quality=94)
result_image.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT / "texture_fixed_preview.jpg", quality=94)
(OUT / "texture_repair_report.json").write_text(json.dumps({"source": str(SOURCE), "target": str(TARGET), "regions": report}, indent=2), encoding="utf-8")
print("SKIN_TEXTURE_REPAIRED=" + json.dumps({"target": str(TARGET), "regions": report}, ensure_ascii=False))
