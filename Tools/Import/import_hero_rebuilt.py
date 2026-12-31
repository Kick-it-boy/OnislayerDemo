"""Import the rebuilt hero as a new UE asset and apply a textured three-band cel material."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
FBX = PROJECT / "AI_Assets" / "hero_rebuild" / "OniHero_Rebuilt_v01_Game.fbx"
BASE_COLOR = PROJECT / "AI_Assets" / "hero_rebuild" / "textures" / "T_Hero_Rebuilt_BaseColor.jpg"
OUT = PROJECT / "Saved" / "QA" / "hero-rebuilt"
OUT.mkdir(parents=True, exist_ok=True)
MESH_DIR = "/Game/hero"
TEXTURE_DIR = "/Game/hero/RebuiltTextures"
MATERIAL_DIR = "/Game/hero/RebuiltMaterials"
MESH_NAME = "SM_HeroBody_Rebuilt"
TEXTURE_NAME = "T_Hero_Rebuilt_BaseColor"
MATERIAL_NAME = "M_HeroRebuilt_ThreeBand"
MESH_PATH = MESH_DIR + "/" + MESH_NAME
TEXTURE_PATH = TEXTURE_DIR + "/" + TEXTURE_NAME
MATERIAL_PATH = MATERIAL_DIR + "/" + MATERIAL_NAME

for source in (FBX, BASE_COLOR):
    if not source.is_file():
        raise RuntimeError("Missing import source: " + str(source))
for asset_path in (MESH_PATH, TEXTURE_PATH, MATERIAL_PATH):
    if unreal.EditorAssetLibrary.does_asset_exist(asset_path):
        raise RuntimeError("Refusing to overwrite an existing asset: " + asset_path)

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def import_task(source, directory, name, options=None):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(source))
    task.set_editor_property("destination_path", directory)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", False)
    task.set_editor_property("save", True)
    if options is not None:
        task.set_editor_property("options", options)
    asset_tools.import_asset_tasks([task])


options = unreal.FbxImportUI()
options.set_editor_property("import_mesh", True)
options.set_editor_property("import_as_skeletal", False)
options.set_editor_property("import_animations", False)
options.set_editor_property("import_materials", False)
options.set_editor_property("import_textures", False)
static_data = options.get_editor_property("static_mesh_import_data")
static_data.set_editor_property("combine_meshes", True)
static_data.set_editor_property("convert_scene", True)
static_data.set_editor_property("convert_scene_unit", True)
static_data.set_editor_property("force_front_x_axis", True)
static_data.set_editor_property("import_uniform_scale", 1.0)
static_data.set_editor_property("auto_generate_collision", False)
static_data.set_editor_property("build_nanite", False)
options.set_editor_property("static_mesh_import_data", static_data)
import_task(FBX, MESH_DIR, MESH_NAME, options)
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
if not isinstance(mesh, unreal.StaticMesh):
    raise RuntimeError("FBX import failed: " + MESH_PATH)
unreal.log("HERO_REBUILT_IMPORT: mesh loaded")

import_task(BASE_COLOR, TEXTURE_DIR, TEXTURE_NAME)
texture = unreal.EditorAssetLibrary.load_asset(TEXTURE_PATH)
if not isinstance(texture, unreal.Texture2D):
    raise RuntimeError("Base color import failed: " + TEXTURE_PATH)
texture.set_editor_property("srgb", True)
unreal.EditorAssetLibrary.save_asset(TEXTURE_PATH, only_if_is_dirty=False)

material = asset_tools.create_asset(MATERIAL_NAME, MATERIAL_DIR, unreal.Material, unreal.MaterialFactoryNew())
if material is None:
    raise RuntimeError("Could not create material: " + MATERIAL_PATH)
material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
material.set_editor_property("two_sided", True)


def expression(cls):
    return unreal.MaterialEditingLibrary.create_material_expression(material, cls, 0, 0)


def connect(source, target, input_name="", output_name=""):
    unreal.MaterialEditingLibrary.connect_material_expressions(source, output_name, target, input_name)


def scalar(value):
    node = expression(unreal.MaterialExpressionConstant)
    node.set_editor_property("r", value)
    return node


normal = expression(unreal.MaterialExpressionVertexNormalWS)
light = expression(unreal.MaterialExpressionConstant3Vector)
light.set_editor_property("constant", unreal.LinearColor(-0.45, -0.35, 0.82, 1.0))
light_normalized = expression(unreal.MaterialExpressionNormalize)
connect(light, light_normalized)
dot = expression(unreal.MaterialExpressionDotProduct)
connect(normal, dot, "A")
connect(light_normalized, dot, "B")
clamp = expression(unreal.MaterialExpressionClamp)
clamp.set_editor_property("min_default", 0.0)
clamp.set_editor_property("max_default", 1.0)
connect(dot, clamp)

steps = []
for threshold in (0.30, 0.70):
    step = expression(unreal.MaterialExpressionStep)
    connect(scalar(threshold), step, "A")
    connect(clamp, step, "B")
    steps.append(step)
mid = expression(unreal.MaterialExpressionMultiply)
connect(steps[0], mid, "A")
connect(scalar(0.18), mid, "B")
high = expression(unreal.MaterialExpressionMultiply)
connect(steps[1], high, "A")
connect(scalar(0.14), high, "B")
add_mid = expression(unreal.MaterialExpressionAdd)
connect(scalar(0.68), add_mid, "A")
connect(mid, add_mid, "B")
band = expression(unreal.MaterialExpressionAdd)
connect(add_mid, band, "A")
connect(high, band, "B")

color = expression(unreal.MaterialExpressionTextureSample)
color.set_editor_property("texture", texture)
shaded = expression(unreal.MaterialExpressionMultiply)
connect(color, shaded, "A", "RGB")
connect(band, shaded, "B")
unreal.MaterialEditingLibrary.connect_material_property(shaded, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

slots = mesh.get_editor_property("static_materials")
if not slots:
    raise RuntimeError("Imported mesh has no material slots")
for index in range(len(slots)):
    mesh.set_material(index, material)

for asset_path in (MESH_PATH, MATERIAL_PATH):
    if not unreal.EditorAssetLibrary.save_asset(asset_path, only_if_is_dirty=False):
        raise RuntimeError("Failed to save: " + asset_path)

bounds = mesh.get_bounds()
triangles = mesh.get_num_triangles(0)
if not 7000 <= triangles <= 30000:
    raise RuntimeError(f"Triangle budget failed after UE import: {triangles}")
report = {
    "mesh": MESH_PATH,
    "triangles_lod0": triangles,
    "vertices_lod0": mesh.get_num_vertices(0),
    "bounds_origin_ue_cm": [bounds.origin.x, bounds.origin.y, bounds.origin.z],
    "bounds_extent_ue_cm": [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
    "material_slots": [str(slot.material_slot_name) for slot in mesh.get_editor_property("static_materials")],
    "assigned_material": MATERIAL_PATH,
    "base_color_texture": TEXTURE_PATH,
    "base_color_size": [texture.get_size().x, texture.get_size().y],
    "shading": "unlit base-color texture multiplied by three normal-dependent bands",
    "source_fbx": str(FBX),
    "source_front_axis_blender": "-Y",
    "force_front_x_axis": True,
    "legacy_mesh_preserved": "/Game/hero/SM_HeroBody_Cel",
}
(OUT / "import_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_REBUILT_IMPORT_REPORT=" + json.dumps(report))
unreal.log("HERO_REBUILT_IMPORT_OK")
