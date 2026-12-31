"""Download small, local-only preview images for Kyoto backdrop source selection."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
import json
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT = ROOT / 'Reference' / 'Kyoto'
OUT.mkdir(parents=True, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (Kimi-Work asset selection)'}
assets = [
    ('machiya_reference', 'Wikipedia / Machiya', 'https://en.wikipedia.org/wiki/Machiya', 'reference only'),
    ('weathered_planks', 'Poly Haven', 'https://polyhaven.com/a/weathered_planks', 'CC0'),
    ('medieval_wood', 'Poly Haven', 'https://polyhaven.com/a/medieval_wood', 'CC0'),
    ('painted_plaster_wall', 'Poly Haven', 'https://polyhaven.com/a/painted_plaster_wall', 'CC0'),
    ('clay_plaster', 'Poly Haven', 'https://polyhaven.com/a/clay_plaster', 'CC0'),
    ('cobblestone_floor_01', 'Poly Haven', 'https://polyhaven.com/a/cobblestone_floor_01', 'CC0'),
    ('cobblestone_01', 'Poly Haven', 'https://polyhaven.com/a/cobblestone_01', 'CC0'),
    ('forest_ground_04', 'Poly Haven', 'https://polyhaven.com/a/forest_ground_04', 'CC0'),
    ('Plaster007', 'ambientCG', 'https://ambientcg.com/a/Plaster007', 'CC0'),
]
records = []
for asset_id, source, page, license_name in assets:
    if asset_id == 'machiya_reference':
        url = 'https://thumb.wikimedia.org/wikipedia/commons/thumb/9/90/%E6%9D%B1%E6%9D%BE%E5%AE%B6%E4%BD%8F%E5%AE%85_%282%29.jpg/960px-%E6%9D%B1%E6%9D%BE%E5%AE%B6%E4%BD%8F%E5%AE%85_%282%29.jpg'
        ext = '.jpg'
    elif source == 'ambientCG':
        url = f'https://acg-media.struffelproductions.com/file/ambientCG-Web/media/thumbnail/512-PNG/{asset_id}.png'
        ext = '.png'
    else:
        url = f'https://cdn.polyhaven.com/asset_img/primary/{asset_id}.png?height=512'
        ext = '.png'
    dest = OUT / (asset_id + ext)
    with urlopen(Request(url, headers=UA), timeout=90) as response:
        dest.write_bytes(response.read())
    records.append({'id': asset_id, 'source': source, 'page': page, 'license': license_name, 'preview_url': url, 'local_preview': str(dest)})
    print(f'PREVIEW {asset_id}: {dest.stat().st_size} bytes')

thumb_w, thumb_h, label_h = 360, 270, 54
sheet = Image.new('RGB', (thumb_w * 3, (thumb_h + label_h) * 3), '#20242a')
draw = ImageDraw.Draw(sheet)
font = ImageFont.truetype(r'C:\Windows\Fonts\segoeui.ttf', 19)
for i, record in enumerate(records):
    image = Image.open(record['local_preview']).convert('RGB')
    image.thumbnail((thumb_w - 12, thumb_h - 12))
    x = (i % 3) * thumb_w
    y = (i // 3) * (thumb_h + label_h)
    sheet.paste(image, (x + (thumb_w-image.width)//2, y + (thumb_h-image.height)//2))
    draw.text((x + 12, y + thumb_h + 8), f"{record['id']}  |  {record['license']}", font=font, fill='#f2f2f2')
sheet_path = OUT / 'candidate_sheet.jpg'
sheet.save(sheet_path, quality=92)
(OUT / 'candidates.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'SHEET {sheet_path} | {sheet_path.stat().st_size} bytes')
