"""Verify real-input boundary runs from the game's own HERO_POS telemetry."""
from pathlib import Path
import json
import re
ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT = ROOT / 'Saved' / 'QA' / 'dojo-refined' / 'boundary'
expected = {
    'North': {'axis': 'Y', 'value': 816.0, 'other_axis': 'X', 'other_value': -100.0},
    'South': {'axis': 'Y', 'value': -816.0, 'other_axis': 'X', 'other_value': 0.0},
    'West': {'axis': 'X', 'value': -416.0, 'other_axis': 'Y', 'other_value': 0.0},
    'East': {'axis': 'X', 'value': 416.0, 'other_axis': 'Y', 'other_value': 0.0},
}
report = {}
for side, target in expected.items():
    log = OUT / side / 'game.log'
    text = log.read_text(encoding='utf-8', errors='replace')
    matches = re.findall(r'TEL HERO_POS X=(-?[\d.]+) Y=(-?[\d.]+) Z=(-?[\d.]+)', text)
    assert matches, f'{side}: no hero telemetry'
    position = dict(zip(('X', 'Y', 'Z'), map(float, matches[-1])))
    axis = target['axis']
    assert abs(position[axis] - target['value']) <= 0.05, (side, position)
    assert abs(position[target['other_axis']] - target['other_value']) <= 0.05, (side, position)
    assert -416.05 <= position['X'] <= 416.05
    assert -816.05 <= position['Y'] <= 816.05
    report[side] = {'last_position': position, 'target': target, 'samples': len(matches), 'passed': True}
(OUT / 'results.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('BOUNDARY_REAL_INPUT_OK=' + json.dumps(report))
