"""Import the repaired skin texture, create a matching cel material, and assign only the body slot."""
from pathlib import Path
import json
import unreal
PROJECT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
SOURCE = PROJECT/"AI_Assets/hero_rebuild/textures/T_Hero_Rebuilt_BaseColor_SkinFixed_v10.png"
OUT = PROJECT/"Saved/QA/hero-skin-fix-v04"
TEXTURE_PATH = "/Game/hero/RebuiltTextures/T_Hero_Rebuilt_BaseColor_SkinFixed_v10"
MATERIAL_PATH = "/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand_SkinFixed_v10"
MESH_PATH = "/Game/hero/SK_HeroBody_Armed_v03"
for path in (TEXTURE_PATH, MATERIAL_PATH):
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError("Refusing to overwrite: "+path)
if not SOURCE.is_file():
    raise RuntimeError("Missing repaired skin texture")
task = unreal.AssetImportTask()
task.set_editor_property("filename", str(SOURCE))
task.set_editor_property("destination_path", "/Game/hero/RebuiltTextures")
task.set_editor_property("destination_name", "T_Hero_Rebuilt_BaseColor_SkinFixed_v10")
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", False)
task.set_editor_property("save", True)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture = unreal.EditorAssetLibrary.load_asset(TEXTURE_PATH)
if not isinstance(texture, unreal.Texture2D):
    raise RuntimeError("Texture import failed")
texture.set_editor_property("srgb", True)
unreal.EditorAssetLibrary.save_asset(TEXTURE_PATH, only_if_is_dirty=False)
material = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_HeroRebuilt_ThreeBand_SkinFixed_v10", "/Game/hero/RebuiltMaterials", unreal.Material, unreal.MaterialFactoryNew())
material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
material.set_editor_property("two_sided", True)
material.set_editor_property("used_with_skeletal_mesh", True)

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
unreal.EditorAssetLibrary.save_asset(MATERIAL_PATH, only_if_is_dirty=False)
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
slots = mesh.get_editor_property("materials")
changed = []
for index, slot in enumerate(slots):
    name = str(slot.get_editor_property("material_slot_name"))
    if name.startswith("material_"):
        old = slot.get_editor_property("material_interface").get_path_name().split(".")[0]
        slot.set_editor_property("material_interface", material)
        slots[index] = slot
        changed.append({"index": index, "slot": name, "old": old, "new": MATERIAL_PATH})
if not changed:
    raise RuntimeError("No body material slot found")
mesh.set_editor_property("materials", slots)
unreal.EditorAssetLibrary.save_asset(MESH_PATH, only_if_is_dirty=False)
report = {"mesh": MESH_PATH, "texture": TEXTURE_PATH, "material": MATERIAL_PATH, "changed_slots": changed, "source_png": str(SOURCE)}
(OUT/"ue_skin_fix_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_SKIN_FIXED_V10_NATIVE_OK")
