"""Render unsaved region masks before adding secondary-motion weights."""
from pathlib import Path
from collections import deque
import json
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-secondary-v11"
OUT.mkdir(parents=True, exist_ok=True)
EXPECTED = (ROOT / "OniHero_Rebuilt_Armed_v10.blend").resolve()
if Path(bpy.data.filepath).resolve() != EXPECTED:
    raise RuntimeError("Explicitly load Armed v10")
body = bpy.data.objects["Hero_Surface"]
mesh = body.data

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
    center = sum(points, Vector((0, 0, 0))) / len(points)
    mins = [min(p[i] for p in points) for i in range(3)]
    maxs = [max(p[i] for p in points) for i in range(3)]
    weights = {}
    for index in indices:
        for group in mesh.vertices[index].groups:
            name = body.vertex_groups[group.group].name
            weights[name] = weights.get(name, 0.0) + group.weight / len(indices)
    components.append({"id": cid, "indices": indices, "center": center, "min": mins, "max": maxs, "weights": weights})

regions = {}
for c in components:
    x, y, z = c["center"]
    minz, maxz = c["min"][2], c["max"][2]
    width = c["max"][0] - c["min"][0]
    depth = c["max"][1] - c["min"][1]
    region = "body"
    if maxz > 1.60 and minz > 1.47 and abs(x) < 0.25 and -0.19 < y < 0.22:
        region = "hair_scalp"
    elif maxz > 1.36 and minz > 1.15 and y > 0.025 and abs(x) < 0.25:
        region = "hair_back"
    elif maxz > 1.38 and minz > 0.98 and -0.20 < y < -0.055 and 0.050 < abs(x) < 0.19 and width < 0.20 and depth < 0.20:
        region = "hair_front"
    elif 0.88 < maxz < 1.25 and 0.60 < minz < 0.91 and 0.105 < abs(x) < 0.33 and y < 0.075 and c["weights"].get("hand_l", 0) + c["weights"].get("hand_r", 0) < 0.48:
        region = "coat_hem"
    c["region"] = region
    regions.setdefault(region, []).append(c["id"])

colors = {
    "body": (0.20, 0.22, 0.25, 1),
    "hair_scalp": (0.12, 0.85, 0.25, 1),
    "hair_back": (0.02, 0.65, 0.95, 1),
    "hair_front": (0.80, 0.15, 0.90, 1),
    "coat_hem": (1.0, 0.38, 0.04, 1),
}
materials = {}
for region, color in colors.items():
    mat = bpy.data.materials.new("QA_" + region)
    mat.diffuse_color = color
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.8
    materials[region] = mat
body.data.materials.clear()
for region in colors:
    body.data.materials.append(materials[region])
region_names = list(colors)
for polygon in mesh.polygons:
    region = components[component_of[polygon.vertices[0]]]["region"]
    polygon.material_index = region_names.index(region)

for obj in bpy.context.scene.objects:
    if obj != body:
        obj.hide_render = True
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 700
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.film_transparent = False
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.055, 0.065, 0.085, 1)
background.inputs["Strength"].default_value = 0.5

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

def area(name, location, energy, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 1.0))

area("QA_Key", (-2.5, -3.5, 4), 650, 3)
area("QA_Fill", (3, -1, 2.5), 400, 2.5)
area("QA_Back", (0, 3.5, 3.5), 650, 2.5)
camera_data = bpy.data.cameras.new("QA_Region_Camera")
camera = bpy.data.objects.new("QA_Region_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = 2.12
for name, location, target in (
    ("front", (0, -5, 1.15), (0, 0, 0.97)),
    ("back", (0, 5, 1.15), (0, 0, 0.97)),
    ("side", (5, 0, 1.15), (0, 0, 0.97)),
):
    camera.location = location
    aim(camera, target)
    scene.render.filepath = str(OUT / f"regions_{name}.png")
    bpy.ops.render.render(write_still=True)

summary = {region: [{"id": c["id"], "vertices": len(c["indices"]), "center": list(c["center"]), "min": c["min"], "max": c["max"]} for c in components if c["region"] == region] for region in colors}
(OUT / "region_selection.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps({key: len(value) for key, value in regions.items()}, ensure_ascii=False))
