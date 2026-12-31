"""Unsaved color-coded inspection of mesh islands near the katana."""
from pathlib import Path
from collections import deque
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v18.blend"
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError("Load v18 explicitly")
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v18"
OUT.mkdir(parents=True, exist_ok=True)
body = bpy.data.objects["Hero_Surface"]
rig = bpy.data.objects["Hero_Rig"]
mesh = body.data
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
rig.animation_data.action_slot = rig.animation_data.action.slots[0]
bpy.context.scene.frame_set(1)
bpy.context.view_layer.update()
adjacency = [[] for _ in mesh.vertices]
for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(mesh.vertices)
cid = 0
for start in range(len(mesh.vertices)):
    if component_of[start] >= 0:
        continue
    queue = deque([start])
    component_of[start] = cid
    while queue:
        index = queue.popleft()
        for other in adjacency[index]:
            if component_of[other] < 0:
                component_of[other] = cid
                queue.append(other)
    cid += 1
colors = {
    11: (0.80, 0.10, 0.65, 1),
    46: (0.05, 0.85, 0.25, 1),
    62: (1.0, 0.48, 0.04, 1),
    24: (0.10, 0.60, 1.0, 1),
    69: (0.95, 0.85, 0.05, 1),
    79: (0.04, 0.85, 0.90, 1),
    122: (0.55, 0.20, 0.95, 1),
}
mesh.materials.clear()
def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    bsdf = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.7
    mesh.materials.append(mat)
    return len(mesh.materials) - 1
base = material("QA_Base", (0.18, 0.20, 0.24, 1))
slots = {cid: material(f"QA_Component_{cid}", color) for cid, color in colors.items()}
for polygon in mesh.polygons:
    polygon.material_index = slots.get(component_of[polygon.vertices[0]], base)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1100
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.05, 0.06, 0.08, 1)
background.inputs["Strength"].default_value = 0.5

def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()

def area(name, location, energy):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = 1.8
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0.22, 0.02, 1.02))
area("QA_Key", (1.8, -2.2, 2.8), 400)
area("QA_Fill", (1.5, 2.2, 2.4), 450)
camera_data = bpy.data.cameras.new("QA_Camera")
camera = bpy.data.objects.new("QA_Camera", camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = "ORTHO"
camera_data.ortho_scale = 0.94
for label, location in (("front_left", (2.3, -2.0, 1.45)), ("back_left", (2.0, 2.3, 1.45))):
    camera.location = location
    aim(camera, (0.23, 0.02, 1.02))
    scene.render.filepath = str(OUT / f"components_{label}.png")
    bpy.ops.render.render(write_still=True)
    print("KIMI_RENDER=" + scene.render.filepath)
