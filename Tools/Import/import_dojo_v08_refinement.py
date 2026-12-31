"""Import dojo v08, author independent refinement materials, and grade Tutorial."""
from pathlib import Path
import json
import unreal

ROOT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
OUT = ROOT / "Saved" / "QA" / "dojo-refine-v01"
OUT.mkdir(parents=True, exist_ok=True)
ASSET_DIR = "/Game/dojo_tutorial"
TEX_DIR = ASSET_DIR + "/RefinementTextures"
MAT_DIR = ASSET_DIR + "/RefinementMaterials"
DOJO_PATH = ASSET_DIR + "/SM_Dojo_Courtyard_Refined_v08"
OVERLAY_PATH = ASSET_DIR + "/SM_Dojo_Surface_Details_v08"
MAP = "/Game/Tutorial"


def save(asset):
    path = asset.get_path_name().split(".")[0]
    if not unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False):
        raise RuntimeError("Save failed: " + path)


def import_mesh(filename, name):
    options = unreal.FbxImportUI()
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_animations", False)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    data = options.get_editor_property("static_mesh_import_data")
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("convert_scene", True)
    data.set_editor_property("convert_scene_unit", True)
    data.set_editor_property("force_front_x_axis", False)
    data.set_editor_property("import_uniform_scale", 1.0)
    data.set_editor_property("auto_generate_collision", False)
    data.set_editor_property("build_nanite", False)
    options.set_editor_property("static_mesh_import_data", data)
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(filename))
    task.set_editor_property("destination_path", ASSET_DIR)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    task.set_editor_property("options", options)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.EditorAssetLibrary.load_asset(ASSET_DIR + "/" + name)
    if not isinstance(mesh, unreal.StaticMesh):
        raise RuntimeError("Mesh import failed: " + name)
    return mesh


unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)

# Import all original refinement textures. Masks remain linear; only color uses sRGB.
textures = {}
for filename in [
    "T_Dojo_Grunge.png", "T_Dojo_WallStain.png", "T_Dojo_Scuff.png",
    "T_Dojo_PineNeedles.png", "T_Dojo_Straw.png", "T_Dojo_StrawNormal.png",
]:
    name = Path(filename).stem
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(ROOT / "SourceAssets" / "DojoRefinement" / filename))
    task.set_editor_property("destination_path", TEX_DIR)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = unreal.EditorAssetLibrary.load_asset(TEX_DIR + "/" + name)
    if not isinstance(texture, unreal.Texture2D):
        raise RuntimeError("Texture import failed: " + name)
    if name == "T_Dojo_StrawNormal":
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif name == "T_Dojo_Grunge":
        texture.set_editor_property("srgb", False)
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    save(texture)
    textures[name] = texture

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def expr(mat, cls, x=0, y=0):
    return unreal.MaterialEditingLibrary.create_material_expression(mat, cls, x, y)


def connect(source, target, prop=""):
    if not unreal.MaterialEditingLibrary.connect_material_expressions(source, "", target, prop):
        raise RuntimeError("Material node connection failed")


def const(mat, value):
    node = expr(mat, unreal.MaterialExpressionConstant, -500, 300)
    node.set_editor_property("r", value)
    return node


def color(mat, rgb):
    node = expr(mat, unreal.MaterialExpressionConstant3Vector, -500, 0)
    node.set_editor_property("constant", unreal.LinearColor(*rgb, 1))
    return node


def multiply(mat, a, b):
    node = expr(mat, unreal.MaterialExpressionMultiply, -180, 0)
    connect(a, node, "A")
    connect(b, node, "B")
    return node


def texture_node(mat, texture):
    node = expr(mat, unreal.MaterialExpressionTextureSample, -850, 0)
    node.set_editor_property("texture", texture)
    return node


def material_asset(name):
    path = MAT_DIR + "/M_" + name + "_v08"
    mat = unreal.EditorAssetLibrary.load_asset(path)
    if mat is None:
        mat = asset_tools.create_asset("M_" + name + "_v08", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    if not isinstance(mat, unreal.Material):
        raise RuntimeError("Material create failed: " + name)
    return mat


def grunge_node(mat):
    # Compress wear into a subtle 0.88..1.00 multiplier instead of darkening twice.
    sample = texture_node(mat, textures["T_Dojo_Grunge"])
    scaled = multiply(mat, sample, const(mat, .12))
    add = expr(mat, unreal.MaterialExpressionAdd, 0, 240)
    connect(scaled, add, "A")
    connect(const(mat, .88), add, "B")
    return add


def textured_material(name, tint, source=None, rough=.85, flat_factor=.94):
    mat = material_asset(name)
    mat.set_editor_property("two_sided", False)
    if source:
        base_texture = unreal.EditorAssetLibrary.load_asset(ASSET_DIR + "/RefinedTextures/T_Dojo_" + source + "_diff")
        normal_texture = unreal.EditorAssetLibrary.load_asset(ASSET_DIR + "/RefinedTextures/T_Dojo_" + source + "_nor")
        rough_texture = unreal.EditorAssetLibrary.load_asset(ASSET_DIR + "/RefinedTextures/T_Dojo_" + source + "_rough")
        if source.startswith("Kyoto_"):
            raise RuntimeError("Unexpected texture family")
        for texture in [base_texture, normal_texture, rough_texture]:
            if not isinstance(texture, unreal.Texture2D):
                raise RuntimeError("Missing original texture for " + name)
        base = multiply(mat, texture_node(mat, base_texture), color(mat, tint))
        unreal.MaterialEditingLibrary.connect_material_property(texture_node(mat, normal_texture), "", unreal.MaterialProperty.MP_NORMAL)
        unreal.MaterialEditingLibrary.connect_material_property(texture_node(mat, rough_texture), "", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        base = color(mat, tuple(c * flat_factor for c in tint))
        unreal.MaterialEditingLibrary.connect_material_property(const(mat, rough), "", unreal.MaterialProperty.MP_ROUGHNESS)
    base = multiply(mat, base, grunge_node(mat))
    unreal.MaterialEditingLibrary.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    save(mat)
    return mat


def kyoto_material(name, tint, source=None, rough=.9):
    mat = material_asset(name)
    if source:
        base_texture = unreal.EditorAssetLibrary.load_asset(ASSET_DIR + "/KyotoTextures/T_Kyoto_" + source + "_diff")
        normal_texture = unreal.EditorAssetLibrary.load_asset(ASSET_DIR + "/KyotoTextures/T_Kyoto_" + source + "_nor")
        rough_texture = unreal.EditorAssetLibrary.load_asset(ASSET_DIR + "/KyotoTextures/T_Kyoto_" + source + "_rough")
        for texture in [base_texture, normal_texture, rough_texture]:
            if not isinstance(texture, unreal.Texture2D):
                raise RuntimeError("Missing Kyoto texture for " + name)
        base = multiply(mat, texture_node(mat, base_texture), color(mat, tint))
        unreal.MaterialEditingLibrary.connect_material_property(texture_node(mat, normal_texture), "", unreal.MaterialProperty.MP_NORMAL)
        unreal.MaterialEditingLibrary.connect_material_property(texture_node(mat, rough_texture), "", unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        base = color(mat, tuple(c * .94 for c in tint))
        unreal.MaterialEditingLibrary.connect_material_property(const(mat, rough), "", unreal.MaterialProperty.MP_ROUGHNESS)
    unreal.MaterialEditingLibrary.connect_material_property(multiply(mat, base, grunge_node(mat)), "", unreal.MaterialProperty.MP_BASE_COLOR)
    save(mat)
    return mat


def rgba_material(name, texture_name, masked=False, opacity=1.0, tint=(1, 1, 1), normal=False):
    mat = material_asset(name)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if masked else unreal.BlendMode.BLEND_TRANSLUCENT)
    tex = texture_node(mat, textures[texture_name])
    unreal.MaterialEditingLibrary.connect_material_property(multiply(mat, tex, color(mat, tint)), "", unreal.MaterialProperty.MP_BASE_COLOR)
    alpha = tex
    alpha_output = "A"
    if opacity != 1.0:
        alpha = multiply(mat, tex, const(mat, opacity))
        alpha_output = ""
    unreal.MaterialEditingLibrary.connect_material_property(alpha, alpha_output, unreal.MaterialProperty.MP_OPACITY_MASK if masked else unreal.MaterialProperty.MP_OPACITY)
    unreal.MaterialEditingLibrary.connect_material_property(const(mat, .94), "", unreal.MaterialProperty.MP_ROUGHNESS)
    if normal:
        nt = texture_node(mat, textures["T_Dojo_StrawNormal"])
        unreal.MaterialEditingLibrary.connect_material_property(nt, "", unreal.MaterialProperty.MP_NORMAL)
    save(mat)
    return mat


def plain_material(name, rgb, rough=.9):
    mat = material_asset(name)
    unreal.MaterialEditingLibrary.connect_material_property(color(mat, rgb), "", unreal.MaterialProperty.MP_BASE_COLOR)
    unreal.MaterialEditingLibrary.connect_material_property(const(mat, rough), "", unreal.MaterialProperty.MP_ROUGHNESS)
    save(mat)
    return mat


# Match the established v07 palette, then add fine, low-contrast surface variation.
refined_specs = {
    "Dojo_StoneFloor": ((1.14, 1.08, .92), "concrete_floor_02", .87),
    "Dojo_RetainingStone": ((.88, .91, .83), "japanese_stone_wall", .91),
    "Dojo_CutStone": ((1.18, 1.14, 1.00), "japanese_stone_wall", .78),
    "Dojo_CeramicGrey": ((.75, .85, .91), "grey_roof_01", .64),
    "Dojo_RoofEdge": ((.095, .13, .16), None, .59),
    "Dojo_VermilionWood": ((.76, .20, .105), "old_wooden_floor_01", .51),
    "Dojo_OiledCedar": ((.61, .45, .25), "old_wooden_floor_01", .69),
    "Dojo_DarkTimber": ((.30, .23, .17), "old_wooden_floor_01", .73),
    "Dojo_PineBark": ((.68, .53, .36), "bark_brown_02", .95),
    "Dojo_LimePlaster": ((.72, .68, .54), None, .96),
    "Dojo_AgedBamboo": ((.31, .34, .105), None, .67),
    "Dojo_BambooNodes": ((.18, .20, .060), None, .78),
    "Dojo_BlackPalmRope": ((.045, .035, .025), None, .95),
    "Dojo_PineNeedles": ((.065, .15, .09), None, .90),
    "Dojo_PineTips": ((.13, .235, .105), None, .87),
    "Dojo_MossGround": ((.34, .51, .23), "concrete_floor_02", 1),
    "Dojo_Gravel": ((.85, .79, .65), "concrete_floor_02", 1),
    "Dojo_Iron": ((.032, .039, .038), None, .48),
    "Dojo_LanternInterior": ((.64, .34, .065), None, .50),
}
kyoto_specs = {
    "Kyoto_WeatheredCedar": ((.48, .34, .22), "weathered_planks", .82),
    "Kyoto_DarkCedar": ((.22, .16, .11), "weathered_planks", .78),
    "Kyoto_LimePlaster": ((1.0, .91, .72), "painted_plaster_wall", .94),
    "Kyoto_ClayWall": ((.90, .80, .65), "clay_plaster", .97),
    "Kyoto_Cobblestone": ((.83, .82, .75), "cobblestone_floor_01", .92),
    "Kyoto_ForestGround": ((.55, .72, .40), "forest_ground_04", .98),
    "Kyoto_WindowShadow": ((.022, .026, .024), None, .91),
    "Kyoto_NorenIndigo": ((.035, .075, .12), None, .93),
    "Kyoto_ShopMark": ((.72, .65, .46), None, .86),
}
materials = {}
for name, (tint, source, rough) in refined_specs.items():
    materials[name] = textured_material(name, tint, source, rough)
for name, (tint, source, rough) in kyoto_specs.items():
    materials[name] = kyoto_material(name, tint, source, rough)

materials["Dojo_WovenStraw"] = rgba_material("Dojo_WovenStraw", "T_Dojo_Straw", masked=True, opacity=.01, tint=(.90, .88, .82), normal=True)
# Straw is opaque: replace the temporary alpha-mask graph with a normal opaque material.
straw = materials["Dojo_WovenStraw"]
straw.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
straw.set_editor_property("two_sided", False)
save(straw)
materials["Dojo_PineNeedleCard"] = rgba_material("Dojo_PineNeedleCard", "T_Dojo_PineNeedles", masked=True, tint=(.86, .92, .80))
materials["Dojo_WallStain"] = rgba_material("Dojo_WallStain", "T_Dojo_WallStain", opacity=.85)
materials["Dojo_Scuff"] = rgba_material("Dojo_Scuff", "T_Dojo_Scuff", opacity=.80)
materials["Dojo_LeafOchre"] = plain_material("Dojo_LeafOchre", (.24, .13, .035))
materials["Dojo_LeafBrown"] = plain_material("Dojo_LeafBrown", (.11, .055, .018))
materials["Dojo_ExposedCedar"] = plain_material("Dojo_ExposedCedar", (.19, .10, .045))
materials["Dojo_StoneCrack"] = plain_material("Dojo_StoneCrack", (.055, .052, .042))

# Import the two meshes under new names, leaving v07 available for rollback.
dojo = import_mesh(ROOT / "AI_Assets" / "dojo_refined" / "Dojo_Refined_v08.fbx", "SM_Dojo_Courtyard_Refined_v08")
overlay = import_mesh(ROOT / "AI_Assets" / "dojo_refined" / "Dojo_Surface_Details_v08.fbx", "SM_Dojo_Surface_Details_v08")
for mesh in [dojo, overlay]:
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        name = str(slot.material_slot_name)
        if name not in materials:
            raise RuntimeError("Unexpected material slot: " + name)
        mesh.set_material(i, materials[name])
    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = False
    mesh.set_editor_property("nanite_settings", ns)

dojo.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
overlay.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
save(dojo)
save(overlay)

# Apply the refinement to the existing map while preserving layout and gameplay bounds.
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors = sub.get_all_level_actors()
dojo_matches = [a for a in actors if a.get_actor_label() == "SM_Dojo_Courtyard"]
if len(dojo_matches) != 1:
    raise RuntimeError("Expected exactly one dojo actor")
dojo_actor = dojo_matches[0]
original_transform = (dojo_actor.get_actor_location(), dojo_actor.get_actor_rotation(), dojo_actor.get_actor_scale3d())
dojo_actor.get_component_by_class(unreal.StaticMeshComponent).set_static_mesh(dojo)

overlay_matches = [a for a in actors if a.get_actor_label() == "Dojo_Surface_Details_v08"]
if len(overlay_matches) > 1:
    raise RuntimeError("Duplicate surface overlay actors")
overlay_actor = overlay_matches[0] if overlay_matches else sub.spawn_actor_from_class(unreal.StaticMeshActor, original_transform[0], original_transform[1])
overlay_actor.set_actor_label("Dojo_Surface_Details_v08")
overlay_actor.set_actor_location(original_transform[0], False, False)
overlay_actor.set_actor_rotation(original_transform[1], False)
overlay_actor.set_actor_scale3d(original_transform[2])
overlay_comp = overlay_actor.get_component_by_class(unreal.StaticMeshComponent)
overlay_comp.set_static_mesh(overlay)
overlay_comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
overlay_comp.set_collision_profile_name("NoCollision")
overlay_comp.set_editor_property("generate_overlap_events", False)
overlay_comp.set_cast_shadow(False)
overlay_actor.set_actor_hidden_in_game(False)

# Slightly darker day lighting, retaining enough fill for the entry and gate joinery.
light_report = {}
for label, cls, intensity in [("DirLight", unreal.DirectionalLightComponent, 7.0), ("SkyLight", unreal.SkyLightComponent, .9)]:
    found = [a for a in actors if a.get_actor_label() == label]
    if len(found) != 1:
        raise RuntimeError("Expected one light actor: " + label)
    component = found[0].get_component_by_class(cls)
    component.set_intensity(intensity)
    light_report[label] = intensity

pp_matches = [a for a in actors if a.get_actor_label() == "Dojo_Global_Grade"]
if len(pp_matches) > 1:
    raise RuntimeError("Duplicate global grade volumes")
pp = pp_matches[0] if pp_matches else sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), unreal.Rotator())
pp.set_actor_label("Dojo_Global_Grade")
pp.set_editor_property("unbound", True)
settings = pp.get_editor_property("settings")
settings.set_editor_property("auto_exposure_bias", -.10)
settings.set_editor_property("color_saturation", unreal.Vector4(.94, .94, .94, 1))
settings.set_editor_property("color_contrast", unreal.Vector4(1.04, 1.04, 1.04, 1))
pp.set_editor_property("settings", settings)

world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP):
    raise RuntimeError("Map save failed")
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
actors = sub.get_all_level_actors()
dojo_actor = [a for a in actors if a.get_actor_label() == "SM_Dojo_Courtyard"][0]
overlay_actor = [a for a in actors if a.get_actor_label() == "Dojo_Surface_Details_v08"][0]
overlay_comp = overlay_actor.get_component_by_class(unreal.StaticMeshComponent)
walls = {}
for name in ["AirWall_North", "AirWall_South", "AirWall_West", "AirWall_East"]:
    found = [a for a in actors if a.get_actor_label() == name]
    if len(found) != 1:
        raise RuntimeError("Missing or duplicated wall: " + name)
    actor = found[0]
    comp = actor.get_component_by_class(unreal.StaticMeshComponent)
    walls[name] = {
        "location": [actor.get_actor_location().x, actor.get_actor_location().y, actor.get_actor_location().z],
        "profile": comp.get_collision_profile_name(),
        "collision": str(comp.get_collision_enabled()),
        "hidden": actor.hidden,
    }
report = {
    "dojo_mesh": DOJO_PATH,
    "dojo_triangles": dojo.get_num_triangles(0),
    "overlay_mesh": OVERLAY_PATH,
    "overlay_triangles": overlay.get_num_triangles(0),
    "overlay_collision": str(overlay_comp.get_collision_enabled()),
    "overlay_cast_shadow": overlay_comp.get_editor_property("cast_shadow"),
    "dojo_transform_preserved": original_transform == (dojo_actor.get_actor_location(), dojo_actor.get_actor_rotation(), dojo_actor.get_actor_scale3d()),
    "dojo_materials": [str(s.material_slot_name) for s in dojo.get_editor_property("static_materials")],
    "lighting": light_report,
    "post_process": {"exposure_bias": -.10, "saturation": .94, "contrast": 1.04, "unbound": True},
    "air_walls": walls,
    "old_v07_preserved": unreal.EditorAssetLibrary.does_asset_exist(ASSET_DIR + "/SM_Dojo_Courtyard_Refined_v07"),
    "map_saved_and_reloaded": True,
}
(OUT / "dojo_v08_import_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("DOJO_V08_IMPORT_REPORT=" + json.dumps(report, ensure_ascii=False))
unreal.log("DOJO_V08_IMPORT_OK")
