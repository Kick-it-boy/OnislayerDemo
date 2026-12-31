"""Targeted v05 skin repair using exact hand-bone weights and facial detail preservation."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-skin-fix-v04"
SOURCE = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor.jpg"
TARGET = ROOT / "textures" / "T_Hero_Rebuilt_BaseColor_SkinFixed_v05.png"
if TARGET.exists():
    raise RuntimeError(f"Refusing to overwrite: {TARGET}")
head_data = json.loads((OUT / "skin_uv_polygons.json").read_text(encoding="utf-8"))
hand_data = json.loads((OUT / "weighted_hand_uv_v05.json").read_text(encoding="utf-8"))
source_image = Image.open(SOURCE).convert("RGB")
W, H = source_image.size
source = np.asarray(source_image, dtype=np.float32)


def draw_mask(polys):
    image = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(image)
    for poly in polys:
        draw.polygon([(u*(W-1), (1-v)*(H-1)) for u, v in poly["uv"]], fill=255)
    return image


def blur(array, radius):
    image = Image.fromarray(np.clip(array, 0, 255).astype(np.uint8), "RGB" if array.ndim == 3 else "L")
    return np.asarray(image.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)


def bounds(mask, padding=50):
    box = mask.getbbox()
    if box is None:
        raise RuntimeError("Empty repair mask")
    return max(0, box[0]-padding), max(0, box[1]-padding), min(W, box[2]+padding), min(H, box[3]+padding)


result = source.copy()
overlay = source.copy()
report = []
regions = []
head_polys = [p for p in head_data["polygons"] if p["region"] == "head" and 1.50 <= p["center"][2] <= 1.74 and abs(p["center"][0]) <= 0.13 and p["center"][1] < -0.040 and p["normal"][1] < -0.05]
regions.append(("head", draw_mask(head_polys), len(head_polys)))
for name in ("hand_l", "hand_r"):
    polys = [p for p in hand_data["polygons"] if p["region"] == name]
    regions.append((name, draw_mask(polys), len(polys)))
for region, mask_image, polygon_count in regions:
    box = bounds(mask_image)
    x0, y0, x1, y1 = box
    geom = np.asarray(mask_image.crop(box), dtype=np.float32)/255.0
    pixels = source[y0:y1, x0:x1].copy()
    r, g, b = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    healthy = ((r > 125) & (r > g*1.025) & (g > b*1.015) & ((r-b) > 22) & (geom > 0)).astype(np.float32)
    healthy_image = Image.fromarray((healthy*255).astype(np.uint8), "L")
    if region == "head":
        repair_mask = np.asarray(healthy_image.filter(ImageFilter.MaxFilter(61)).filter(ImageFilter.MinFilter(61)), dtype=np.float32)/255.0
        repair_mask *= geom
        weights = np.asarray(healthy_image.filter(ImageFilter.GaussianBlur(30)), dtype=np.float32)/255.0
        local = blur(pixels*healthy[..., None], 30)/np.maximum(weights[..., None], 0.002)
        median = np.median(pixels[healthy > 0], axis=0)
        local[weights < 0.015] = median
        target = local
        detail = pixels-blur(pixels, 7)
        corrected = np.clip(target+detail*0.72, 0, 255)
        target_luma = target[..., 0]*0.299+target[..., 1]*0.587+target[..., 2]*0.114
        source_luma = pixels[..., 0]*0.299+pixels[..., 1]*0.587+pixels[..., 2]*0.114
        alpha = np.clip((target_luma-source_luma-4)/48, 0, 1)*repair_mask
    else:
        repair_mask = geom
        bright = healthy * (r > 195) * (g > 140)
        sample = pixels[bright > 0] if np.any(bright > 0) else pixels[healthy > 0]
        median = np.median(sample, axis=0)
        median = np.clip(median, [208, 163, 138], [242, 211, 190])
        weights = np.asarray(healthy_image.filter(ImageFilter.GaussianBlur(24)), dtype=np.float32)/255.0
        local = blur(pixels*healthy[..., None], 24)/np.maximum(weights[..., None], 0.002)
        local[weights < 0.02] = median
        target = np.clip(0.20*local+0.80*median, 0, 255)
        detail = pixels-blur(pixels, 5)
        corrected = np.clip(target+detail*0.28, 0, 255)
        alpha = repair_mask*0.97
    feather = np.asarray(Image.fromarray((repair_mask*255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32)/255.0
    alpha = alpha*feather
    result[y0:y1, x0:x1] = pixels*(1-alpha[..., None])+corrected*alpha[..., None]
    tint = {"head": np.array([50, 255, 80]), "hand_l": np.array([255, 70, 70]), "hand_r": np.array([60, 130, 255])}[region]
    overlay[y0:y1, x0:x1] = overlay[y0:y1, x0:x1]*(1-(repair_mask*0.40)[..., None])+tint*(repair_mask*0.40)[..., None]
    report.append({"region": region, "polygons": polygon_count, "crop": box, "median_srgb": median.tolist(), "mean_alpha": float(alpha.mean()), "max_alpha": float(alpha.max())})

result_image = Image.fromarray(np.clip(result, 0, 255).astype(np.uint8), "RGB")
result_image.save(TARGET, compress_level=6)
Image.fromarray(np.clip(overlay, 0, 255).astype(np.uint8), "RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT/"repair_mask_overlay_v05.jpg", quality=92)
result_image.resize((1024, 1024), Image.Resampling.LANCZOS).save(OUT/"texture_fixed_preview_v05.jpg", quality=94)
(OUT/"texture_repair_report_v05.json").write_text(json.dumps({"source": str(SOURCE), "target": str(TARGET), "regions": report}, indent=2), encoding="utf-8")
print("SKIN_TEXTURE_V05=" + json.dumps({"target": str(TARGET), "regions": report}, ensure_ascii=False))
