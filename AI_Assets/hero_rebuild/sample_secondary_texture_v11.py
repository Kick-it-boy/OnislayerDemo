"""Sample existing base-color UVs to distinguish brown hair from red cloth."""
from pathlib import Path
from collections import deque
import json
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-secondary-v11"
body = bpy.data.objects["Hero_Surface"]
mesh = body.data
image = None
for slot in body.material_slots:
    if not slot.material or not slot.material.use_nodes:
        continue
    for node in slot.material.node_tree.nodes:
        if node.type == "TEX_IMAGE" and node.image and node.image.name.startswith("Color_"):
            image = node.image
            break
    if image:
        break
if image is None:
    raise RuntimeError("Base-color texture not found")
w, h = image.size
pixels = image.pixels[:]
uv_layer = mesh.uv_layers.active.data

def sample(uv):
    x = max(0, min(w - 1, int((uv.x % 1.0) * w)))
    y = max(0, min(h - 1, int((uv.y % 1.0) * h)))
    index = 4 * (y * w + x)
    return pixels[index:index + 3]

adjacency = [[] for _ in mesh.vertices]
for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(mesh.vertices)
components = []
for start in range(len(mesh.vertices)):
    if component_of[start] >= 0:
        continue
    cid = len(components)
    queue = deque([start])
    component_of[start] = cid
    indices = []
    while queue:
        index = queue.popleft()
        indices.append(index)
        for other in adjacency[index]:
            if component_of[other] < 0:
                component_of[other] = cid
                queue.append(other)
    points = [mesh.vertices[i].co for i in indices]
    components.append({"id": cid, "indices": indices, "center": sum(points, Vector()) / len(points), "min": [min(p[i] for p in points) for i in range(3)], "max": [max(p[i] for p in points) for i in range(3)], "rgb": [0.0, 0.0, 0.0], "samples": 0})
for polygon in mesh.polygons:
    c = components[component_of[polygon.vertices[0]]]
    for loop_index in polygon.loop_indices:
        rgb = sample(uv_layer[loop_index].uv)
        for channel in range(3):
            c["rgb"][channel] += rgb[channel]
        c["samples"] += 1
for c in components:
    c["rgb"] = [round(value / c["samples"], 5) for value in c["rgb"]]
    del c["indices"], c["samples"]
    c["center"] = [round(v, 5) for v in c["center"]]

selected = []
for c in components:
    x, y, z = c["center"]
    minz, maxz = c["min"][2], c["max"][2]
    if (maxz > 1.30 and minz > 0.95) or (0.60 < minz < 0.91 and 0.88 < maxz < 1.25):
        selected.append(c)
path = OUT / "component_texture_colors.json"
path.write_text(json.dumps(selected, indent=2), encoding="utf-8")
print("TEXTURE", image.name, w, h)
for c in selected:
    if c["id"] in {20, 32, 35, 75, 77, 78, 72, 92, 27, 31, 28, 21, 40, 91, 117}:
        print("KEY", json.dumps(c))
print("KIMI_BLENDER_RESULT=" + str(path))
