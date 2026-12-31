from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
source = ROOT / 'SourceAssets' / 'DojoRefined'
items = ['japanese_stone_wall', 'concrete_floor_02', 'grey_roof_01', 'old_wooden_floor_01', 'bark_brown_02']
out = ROOT / 'AI_Assets' / 'dojo_refined' / 'previews'
out.mkdir(parents=True, exist_ok=True)
canvas = Image.new('RGB', (1280, 610), '#25282b')
draw = ImageDraw.Draw(canvas)
for i, name in enumerate(items):
    matches = list((source / name).glob('*_diff_1k.png'))
    if not matches:
        raise RuntimeError(f'Missing diffuse: {name}')
    image = Image.open(matches[0]).convert('RGB')
    image.thumbnail((360, 260))
    x = 18 + (i % 3) * 420
    y = 16 + (i // 3) * 300
    canvas.paste(image, (x, y))
    draw.text((x, y + 264), name, fill='white')
canvas.save(out / 'material_candidates.jpg', quality=90)
print(out / 'material_candidates.jpg')
