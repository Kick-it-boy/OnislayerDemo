"""Read world-space hero proportions for placing the humanoid rig."""
import json
import bpy
import numpy as np

mesh = next(obj for obj in bpy.context.scene.objects if obj.type == "MESH" and obj.name.startswith("node_"))
world = mesh.matrix_world
points = np.array([tuple(world @ vertex.co) for vertex in mesh.data.vertices], dtype=float)
bands = [
    (1.72, 1.90, "crown"),
    (1.55, 1.72, "head"),
    (1.40, 1.55, "shoulders"),
    (1.20, 1.40, "upper_arms_chest"),
    (1.05, 1.20, "elbows"),
    (0.88, 1.05, "waist_wrists"),
    (0.70, 0.88, "hands_coathem"),
    (0.48, 0.70, "knees"),
    (0.10, 0.30, "lower_legs"),
    (0.00, 0.12, "feet"),
]
report = []
for low, high, name in bands:
    selected = points[(points[:, 2] >= low) & (points[:, 2] < high)]
    if not len(selected):
        continue
    entry = {"band": name, "z": [low, high], "vertices": len(selected)}
    for axis, label in enumerate("xyz"):
        entry[label] = {
            "min": float(selected[:, axis].min()),
            "p05": float(np.percentile(selected[:, axis], 5)),
            "p50": float(np.percentile(selected[:, axis], 50)),
            "p95": float(np.percentile(selected[:, axis], 95)),
            "max": float(selected[:, axis].max()),
        }
    report.append(entry)
print("HERO_LANDMARKS=" + json.dumps(report))
