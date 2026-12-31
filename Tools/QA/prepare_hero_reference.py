"""Split the supplied character sheet into single-view references without altering the source."""
from pathlib import Path
from PIL import Image
ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
source = ROOT / 'Reference' / 'PlayerCharacter' / 'character_reference.png'
out = ROOT / 'AI_Assets' / 'hero_rebuild' / 'references'
out.mkdir(parents=True, exist_ok=True)
image = Image.open(source).convert('RGB')
crops = {
    'front': (0, 0, 445, 887),
    'left': (875, 0, 1265, 887),
    'back': (1265, 0, 1774, 887),
}
for name, box in crops.items():
    view = image.crop(box)
    path = out / f'hero_{name}.png'
    view.save(path)
    print(f'{name}: {path} {view.size} {path.stat().st_size} bytes')
