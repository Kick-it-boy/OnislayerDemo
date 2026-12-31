"""Build a compact visual QA sheet from rendered hair and coat motion phases."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent
qa = root.parent.parent / "Saved" / "QA" / "hero-secondary-v11"
frames = (1, 7, 13, 19)
thumb = 420
label_h = 42
header_h = 58
sheet = Image.new("RGB", (thumb * 4, header_h + (thumb + label_h) * 2), (20, 24, 31))
draw = ImageDraw.Draw(sheet)
font = ImageFont.load_default(size=22)
small = ImageFont.load_default(size=18)
draw.text((18, 16), "Secondary motion | run cycle phase comparison", font=font, fill=(235, 238, 244))
for row, (region, title) in enumerate((("back", "Back hair"), ("coat", "Coat hem"))):
    for col, frame in enumerate(frames):
        image = Image.open(qa / f"run_{region}_f{frame:03d}.png").convert("RGB")
        image = image.resize((thumb, thumb), Image.Resampling.LANCZOS)
        x = col * thumb
        y = header_h + row * (thumb + label_h)
        sheet.paste(image, (x, y))
        draw.text((x + 12, y + thumb + 9), f"{title}  |  frame {frame:03d}", font=small, fill=(220, 226, 236))
path = qa / "secondary_motion_sheet.jpg"
sheet.save(path, quality=92, subsampling=0)
print(path)
