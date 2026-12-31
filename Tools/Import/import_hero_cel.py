"""Import the cel hero and build native Unreal three-band unlit materials."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
FBX = PROJECT / 'AI_Assets' / 'hero_cel_v02' / 'OniHero_Cel_v03.fbx'
OUT = PROJECT / 'Saved' / 'QA' / 'hero-cel-final'
OUT.mkdir(parents=True, exist_ok=True)
ASSET_DIR = '/Game/hero'
MAT_DIR = '/Game/hero/CelMaterials'
MESH_NAME = 'SM_HeroBody_Cel'
MESH_PATH = ASSET_DIR + '/' + MESH_NAME

mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH) if unreal.EditorAssetLibrary.does_asset_exist(MESH_PATH) else None
if mesh is None:
    options = unreal.FbxImportUI()
    options.set_editor_property('import_mesh', True)
    options.set_editor_property('import_as_skeletal', False)
    options.set_editor_property('import_animations', False)
    options.set_editor_property('import_materials', False)
    options.set_editor_property('import_textures', False)
    static_data = options.get_editor_property('static_mesh_import_data')
    static_data.set_editor_property('combine_meshes', True)
    static_data.set_editor_property('convert_scene', True)
    static_data.set_editor_property('convert_scene_unit', True)
    static_data.set_editor_property('force_front_x_axis', True)
    static_data.set_editor_property('import_uniform_scale', 1.0)
    static_data.set_editor_property('auto_generate_collision', False)
    static_data.set_editor_property('build_nanite', False)
    options.set_editor_property('static_mesh_import_data', static_data)

    task = unreal.AssetImportTask()
    task.set_editor_property('filename', str(FBX))
    task.set_editor_property('destination_path', ASSET_DIR)
    task.set_editor_property('destination_name', MESH_NAME)
    task.set_editor_property('automated', True)
    task.set_editor_property('replace_existing', False)
    task.set_editor_property('save', True)
    task.set_editor_property('options', options)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
else:
    unreal.log('HERO_IMPORT: reusing the successfully imported mesh after the material-only interruption')
if not isinstance(mesh, unreal.StaticMesh):
    raise RuntimeError('FBX import failed: ' + MESH_PATH)
unreal.log('HERO_IMPORT: mesh loaded')

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()


def create_asset(name, cls, factory):
    path = MAT_DIR + '/' + name
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError('Refusing to overwrite material: ' + path)
    asset = asset_tools.create_asset(name, MAT_DIR, cls, factory)
    if asset is None:
        raise RuntimeError('Could not create material asset: ' + path)
    return asset


def expression(material, cls):
    return unreal.MaterialEditingLibrary.create_material_expression(material, cls, 0, 0)


def connect(a, b, input_name=''):
    unreal.MaterialEditingLibrary.connect_material_expressions(a, '', b, input_name)


def scalar(material, value):
    node = expression(material, unreal.MaterialExpressionConstant)
    node.set_editor_property('r', value)
    return node


base = create_asset('M_HeroCel_ThreeBand', unreal.Material, unreal.MaterialFactoryNew())
base.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
base.set_editor_property('two_sided', False)
normal = expression(base, unreal.MaterialExpressionVertexNormalWS)
light = expression(base, unreal.MaterialExpressionConstant3Vector)
light.set_editor_property('constant', unreal.LinearColor(-0.45, -0.35, 0.82, 1.0))
light_norm = expression(base, unreal.MaterialExpressionNormalize)
connect(light, light_norm)
dot = expression(base, unreal.MaterialExpressionDotProduct)
connect(normal, dot, 'A')
connect(light_norm, dot, 'B')
clamp = expression(base, unreal.MaterialExpressionClamp)
clamp.set_editor_property('min_default', 0.0)
clamp.set_editor_property('max_default', 1.0)
connect(dot, clamp)

steps = []
for threshold in (0.38, 0.72):
    step = expression(base, unreal.MaterialExpressionStep)
    connect(scalar(base, threshold), step, 'A')
    connect(clamp, step, 'B')
    steps.append(step)
mid = expression(base, unreal.MaterialExpressionMultiply)
connect(steps[0], mid, 'A')
connect(scalar(base, 0.34), mid, 'B')
high = expression(base, unreal.MaterialExpressionMultiply)
connect(steps[1], high, 'A')
connect(scalar(base, 0.30), high, 'B')
add_mid = expression(base, unreal.MaterialExpressionAdd)
connect(scalar(base, 0.36), add_mid, 'A')
connect(mid, add_mid, 'B')
band = expression(base, unreal.MaterialExpressionAdd)
connect(add_mid, band, 'A')
connect(high, band, 'B')
color = expression(base, unreal.MaterialExpressionVectorParameter)
color.set_editor_property('parameter_name', 'BaseColor')
color.set_editor_property('default_value', unreal.LinearColor(1, 1, 1, 1))
shaded = expression(base, unreal.MaterialExpressionMultiply)
connect(color, shaded, 'A')
connect(band, shaded, 'B')
unreal.MaterialEditingLibrary.connect_material_property(shaded, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)

outline = create_asset('M_HeroCel_Outline', unreal.Material, unreal.MaterialFactoryNew())
outline.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
outline.set_editor_property('two_sided', False)
ink = expression(outline, unreal.MaterialExpressionConstant3Vector)
ink.set_editor_property('constant', unreal.LinearColor(0.0035, 0.0030, 0.0050, 1.0))
unreal.MaterialEditingLibrary.connect_material_property(ink, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)


def linear_channel(v):
    v = v / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def rgba(hex_color):
    h = hex_color.lstrip('#')
    return unreal.LinearColor(*(linear_channel(int(h[i:i + 2], 16)) for i in (0, 2, 4)), 1.0)


colors = {
    'T_Skin_WarmTan': '#C88F70', 'T_Skin_Shadow': '#9A5E4C',
    'T_Haori_Burgundy': '#521522', 'T_Haori_Folds': '#310C16',
    'T_Kimono_Charcoal': '#202127', 'T_Hakama_Ink': '#191A20',
    'T_Forearm_Wraps': '#27282D', 'T_Boots_DarkLeather': '#2B211F',
    'T_Boot_Seams': '#171417', 'T_Hair_BlueBlack': '#17151D',
    'T_Hair_Highlight': '#2B2731', 'T_Antique_Gold': '#C89B4D',
    'T_Hair_Cord_Red': '#6A1826', 'T_Undercollar_Ivory': '#DDD6C6',
    'T_Eye_White': '#D8D1C4', 'T_Iris_Amber': '#6B3C24',
    'T_Pupil': '#100E13', 'T_Face_Lines': '#623B38',
    'T_Buckle_AntiqueSilver': '#9E9487', 'T_Outline_Ink': '#0C0B10',
}
instances = {}
for material_name, hex_color in colors.items():
    if material_name == 'T_Outline_Ink':
        instances[material_name] = outline
        continue
    instance_name = 'MI_Hero_' + material_name[2:]
    instance = create_asset(instance_name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    unreal.MaterialEditingLibrary.set_material_instance_parent(instance, base)
    unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(instance, 'BaseColor', rgba(hex_color))
    unreal.MaterialEditingLibrary.update_material_instance(instance)
    instances[material_name] = instance

slots = mesh.get_editor_property('static_materials')
unreal.log('HERO_IMPORT: slots=' + str([str(s.material_slot_name) for s in slots]))
for index, slot in enumerate(slots):
    name = str(slot.material_slot_name)
    if name not in instances:
        raise RuntimeError('Unexpected material slot %d: %s' % (index, name))
    mesh.set_material(index, instances[name])

assets_to_save = [mesh, base, outline] + [a for a in instances.values() if a != outline]
for asset in assets_to_save:
    package_path = asset.get_path_name().split('.')[0]
    if not unreal.EditorAssetLibrary.save_asset(package_path, only_if_is_dirty=False):
        raise RuntimeError('Failed to save: ' + package_path)

bounds = mesh.get_bounds()
report = {
    'mesh': MESH_PATH,
    'triangles_lod0': mesh.get_num_triangles(0),
    'vertices_lod0': mesh.get_num_vertices(0),
    'bounds_origin_ue_cm': [bounds.origin.x, bounds.origin.y, bounds.origin.z],
    'bounds_extent_ue_cm': [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
    'material_slots': [str(s.material_slot_name) for s in mesh.get_editor_property('static_materials')],
    'native_three_band_material': base.get_path_name(),
    'outline_material': outline.get_path_name(),
    'force_front_x_axis': True,
    'source_fbx': str(FBX),
}
(OUT / 'import_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
unreal.log('HERO_IMPORT_REPORT=' + json.dumps(report))
unreal.log('HERO_IMPORT_OK')
