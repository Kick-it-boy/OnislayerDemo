"""Build a readable before/after sheet from the three matching Blender views."""
from pathlib import Path
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[2]
QA = ROOT/"Saved/QA/hero-skin-fix-v04"
canvas = Image.new("RGB", (1800, 1900), (24, 27, 32))
draw = ImageDraw.Draw(canvas)
for row, (label, stem) in enumerate((("HEAD", "head"), ("LEFT HAND", "hand_l"), ("RIGHT HAND", "hand_r"))):
    y = 50+row*620
    draw.text((440, 12+row*620), label+" - BEFORE", fill=(235, 235, 235))
    draw.text((1340, 12+row*620), label+" - AFTER", fill=(235, 235, 235))
    for column, suffix in enumerate(("before", "final")):
        image = Image.open(QA/f"{stem}_{suffix}.png").convert("RGB").resize((580, 580), Image.Resampling.LANCZOS)
        canvas.paste(image, (20+column*900, y))
canvas.save(QA/"skin_before_after.jpg", quality=94)
print(QA/"skin_before_after.jpg")
