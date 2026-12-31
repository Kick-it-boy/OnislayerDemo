"""Label candidate mesh islands in unsaved close-up QA renders."""
from pathlib import Path
from collections import deque
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-secondary-v11"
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
    components.append({"id": cid, "indices": indices, "center": sum(points, Vector()) / len(points), "min": [min(p[i] for p in points) for i in range(3)], "max": [max(p[i] for p in points) for i in range(3)]})

front = []
back = []
for c in components:
    x, y, z = c["center"]
    minz, maxz = c["min"][2], c["max"][2]
    width = c["max"][0] - c["min"][0]
    depth = c["max"][1] - c["min"][1]
    c["region"] = "body"
    if maxz > 1.38 and minz > 0.98 and -0.21 < y < -0.045 and 0.045 < abs(x) < 0.27 and width < 0.22 and depth < 0.22:
        c["region"] = "front"
        front.append(c)
    elif maxz > 1.30 and minz > 1.12 and y > 0.015 and abs(x) < 0.27 and minz < 1.46:
        c["region"] = "back"
        back.append(c)

colors = {"body": (0.16, 0.18, 0.21, 1), "front": (0.85, 0.22, 0.75, 1), "back": (0.03, 0.65, 0.90, 1)}
body.data.materials.clear()
for region, color in colors.items():
    mat = bpy.data.materials.new("QA_label_" + region)
    mat.diffuse_color = color
    mat.use_nodes = True
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = color
    body.data.materials.append(mat)
for polygon in mesh.polygons:
    polygon.material_index = 1 if components[component_of[polygon.vertices[0]]]["region"] == "front" else 2 if components[component_of[polygon.vertices[0]]]["region"] == "back" else 0
for obj in bpy.context.scene.objects:
    if obj != body:
        obj.hide_render = True
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1100
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.04, 0.05, 0.07, 1)
bg.inputs["Strength"].default_value = 0.55

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

def area(name, location, energy):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = 2.5
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 1.45))
area("Key", (-2, -3, 3), 500)
area("Fill", (2, 3, 3), 500)
cam_data = bpy.data.cameras.new("Camera")
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
cam_data.type = "ORTHO"
cam_data.ortho_scale = 0.93
label_mat = bpy.data.materials.new("QA_label_text")
label_mat.use_nodes = True
nodes = label_mat.node_tree.nodes
nodes.clear()
emission = nodes.new("ShaderNodeEmission")
emission.inputs["Color"].default_value = (1, 1, 1, 1)
emission.inputs["Strength"].default_value = 1
out = nodes.new("ShaderNodeOutputMaterial")
label_mat.node_tree.links.new(emission.outputs[0], out.inputs["Surface"])
for view, location, target, candidates in (
    ("front", (0, -5, 1.50), (0, -0.03, 1.47), front),
    ("back", (0, 5, 1.50), (0, 0.03, 1.47), back),
):
    cam.location = location
    aim(cam, target)
    for c in candidates:
        curve = bpy.data.curves.new(f"ID_{c['id']}", "FONT")
        curve.body = str(c["id"])
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.026
        curve.materials.append(label_mat)
        text = bpy.data.objects.new(f"ID_{c['id']}", curve)
        scene.collection.objects.link(text)
        p = c["center"].copy()
        p.y = -0.245 if view == "front" else 0.245
        text.location = p
        text.rotation_euler = cam.rotation_euler
    scene.render.filepath = str(OUT / f"labels_{view}.png")
    bpy.ops.render.render(write_still=True)
    for c in candidates:
        obj = bpy.data.objects.get(f"ID_{c['id']}")
        if obj:
            bpy.data.objects.remove(obj, do_unlink=True)
print("KIMI_BLENDER_RESULT=label previews rendered")
