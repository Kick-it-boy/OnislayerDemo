"""Import the independently refined dojo, native PBR materials, and four collision walls."""
from pathlib import Path
import json
import unreal

ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
FBX = ROOT/'AI_Assets'/'dojo_refined'/'Dojo_Refined_v03.fbx'
TEX = ROOT/'SourceAssets'/'DojoRefined'
OUT = ROOT/'Saved'/'QA'/'dojo-refined'
OUT.mkdir(parents=True, exist_ok=True)
ASSET_DIR='/Game/dojo_tutorial'
TEX_DIR=ASSET_DIR+'/RefinedTextures'
MAT_DIR=ASSET_DIR+'/RefinedMaterials'
MESH_NAME='SM_Dojo_Courtyard_Refined'
MESH_PATH=ASSET_DIR+'/'+MESH_NAME

def save(asset):
    path=asset.get_path_name().split('.')[0]
    if not unreal.EditorAssetLibrary.save_asset(path,only_if_is_dirty=False):
        raise RuntimeError('Save failed: '+path)

# Import the mesh without placeholder materials; native materials are authored below.
options=unreal.FbxImportUI()
options.set_editor_property('import_mesh',True)
options.set_editor_property('import_as_skeletal',False)
options.set_editor_property('import_animations',False)
options.set_editor_property('import_materials',False)
options.set_editor_property('import_textures',False)
s=options.get_editor_property('static_mesh_import_data')
s.set_editor_property('combine_meshes',True)
s.set_editor_property('convert_scene',True)
s.set_editor_property('convert_scene_unit',True)
s.set_editor_property('force_front_x_axis',False)
s.set_editor_property('import_uniform_scale',1.0)
s.set_editor_property('auto_generate_collision',False)
s.set_editor_property('build_nanite',False)
options.set_editor_property('static_mesh_import_data',s)
task=unreal.AssetImportTask()
task.set_editor_property('filename',str(FBX))
task.set_editor_property('destination_path',ASSET_DIR)
task.set_editor_property('destination_name',MESH_NAME)
task.set_editor_property('automated',True)
task.set_editor_property('replace_existing',False)
task.set_editor_property('save',True)
task.set_editor_property('options',options)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
mesh=unreal.EditorAssetLibrary.load_asset(MESH_PATH)
if not isinstance(mesh,unreal.StaticMesh): raise RuntimeError('Mesh import failed: '+MESH_PATH)
unreal.log('DOJO_IMPORT: mesh loaded '+MESH_PATH)

# Only diffuse, roughness and normal maps are needed for the real-time native PBR surface.
texture_assets={}
for asset in ['japanese_stone_wall','concrete_floor_02','grey_roof_01','old_wooden_floor_01','bark_brown_02']:
    for suffix in ['diff','nor','rough']:
        src=next((TEX/asset).glob(f'*_{suffix}_1k.png'))
        name=f'T_Dojo_{asset}_{suffix}'
        t=unreal.AssetImportTask()
        t.set_editor_property('filename',str(src))
        t.set_editor_property('destination_path',TEX_DIR)
        t.set_editor_property('destination_name',name)
        t.set_editor_property('automated',True)
        t.set_editor_property('replace_existing',False)
        t.set_editor_property('save',False)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        texture=unreal.EditorAssetLibrary.load_asset(TEX_DIR+'/'+name)
        if not isinstance(texture,unreal.Texture2D): raise RuntimeError('Texture import failed: '+name)
        if suffix=='nor':
            texture.set_editor_property('srgb',False)
            texture.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP)
        elif suffix=='rough':
            texture.set_editor_property('srgb',False)
            texture.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_MASKS)
        save(texture)
        texture_assets[(asset,suffix)]=texture

asset_tools=unreal.AssetToolsHelpers.get_asset_tools()
def expr(mat,cls): return unreal.MaterialEditingLibrary.create_material_expression(mat,cls,0,0)
def connect(a,b,prop=''): unreal.MaterialEditingLibrary.connect_material_expressions(a,'',b,prop)
def const(mat,v):
    n=expr(mat,unreal.MaterialExpressionConstant); n.set_editor_property('r',v); return n

def color_node(mat,c):
    n=expr(mat,unreal.MaterialExpressionConstant3Vector); n.set_editor_property('constant',unreal.LinearColor(*c,1)); return n

def native_material(name,color,asset=None,tint=None,rough=.8,two_sided=False):
    mat=asset_tools.create_asset('M_'+name,MAT_DIR,unreal.Material,unreal.MaterialFactoryNew())
    if mat is None: raise RuntimeError('Material create failed: '+name)
    mat.set_editor_property('two_sided',two_sided)
    base=color_node(mat,color)
    if asset:
        tex=expr(mat,unreal.MaterialExpressionTextureSample)
        tex.set_editor_property('texture',texture_assets[(asset,'diff')])
        mul=expr(mat,unreal.MaterialExpressionMultiply)
        connect(tex,mul,'A')
        connect(color_node(mat,tint or (1,1,1)),mul,'B')
        base=mul
        normal=expr(mat,unreal.MaterialExpressionTextureSample)
        normal.set_editor_property('texture',texture_assets[(asset,'nor')])
        unreal.MaterialEditingLibrary.connect_material_property(normal,'',unreal.MaterialProperty.MP_NORMAL)
        rt=expr(mat,unreal.MaterialExpressionTextureSample)
        rt.set_editor_property('texture',texture_assets[(asset,'rough')])
        unreal.MaterialEditingLibrary.connect_material_property(rt,'',unreal.MaterialProperty.MP_ROUGHNESS)
    else:
        unreal.MaterialEditingLibrary.connect_material_property(const(mat,rough),'',unreal.MaterialProperty.MP_ROUGHNESS)
    unreal.MaterialEditingLibrary.connect_material_property(base,'',unreal.MaterialProperty.MP_BASE_COLOR)
    save(mat)
    return mat

specs={
'Dojo_StoneFloor':((.49,.45,.36),'concrete_floor_02',(1.14,1.08,.92),.87),
'Dojo_RetainingStone':((.38,.38,.34),'japanese_stone_wall',(.88,.91,.83),.91),
'Dojo_CutStone':((.48,.47,.40),'japanese_stone_wall',(1.22,1.18,1.04),.78),
'Dojo_CeramicGrey':((.18,.23,.27),'grey_roof_01',(.75,.85,.91),.64),
'Dojo_RoofEdge':((.095,.13,.16),None,None,.59),
'Dojo_VermilionWood':((.49,.09,.035),'old_wooden_floor_01',(.76,.20,.105),.51),
'Dojo_OiledCedar':((.25,.12,.047),'old_wooden_floor_01',(.61,.45,.25),.69),
'Dojo_DarkTimber':((.095,.047,.025),'old_wooden_floor_01',(.30,.23,.17),.73),
'Dojo_PineBark':((.17,.095,.046),'bark_brown_02',(.68,.53,.36),.95),
'Dojo_LimePlaster':((.72,.68,.54),None,None,.96),
'Dojo_AgedBamboo':((.31,.34,.105),None,None,.67),
'Dojo_BambooNodes':((.18,.20,.060),None,None,.78),
'Dojo_BlackPalmRope':((.045,.035,.025),None,None,.95),
'Dojo_PineNeedles':((.065,.15,.09),None,None,.9),
'Dojo_PineTips':((.13,.235,.105),None,None,.87),
'Dojo_MossGround':((.17,.205,.09),'concrete_floor_02',(.34,.51,.23),1),
'Dojo_Gravel':((.34,.31,.24),'concrete_floor_02',(.85,.79,.65),1),
'Dojo_Iron':((.032,.039,.038),None,None,.48),
'Dojo_LanternInterior':((.64,.34,.065),None,None,.5),
}
materials={}
for name,(c,a,t,r) in specs.items():
    materials[name]=native_material(name,c,a,t,r,name.startswith('Dojo_Pine'))
slots=mesh.get_editor_property('static_materials')
slot_names=[str(v.material_slot_name) for v in slots]
if set(slot_names)!=set(specs): raise RuntimeError('Unexpected slot set: '+str(slot_names))
for i,name in enumerate(slot_names): mesh.set_material(i,materials[name])
body=mesh.get_editor_property('body_setup')
body.set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
save(mesh)

# Save a recovery point before level edits.
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)
MAP='/Game/Tutorial'
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
actor_sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors=actor_sub.get_all_level_actors()
dojo=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard']
if len(dojo)!=1: raise RuntimeError('Expected exactly one dojo actor')
dojo=dojo[0]
loc=dojo.get_actor_location(); rot=dojo.get_actor_rotation(); scale=dojo.get_actor_scale3d()
components=dojo.get_components_by_class(unreal.StaticMeshComponent)
if len(components)!=1: raise RuntimeError('Dojo actor must contain one StaticMeshComponent')
components[0].set_static_mesh(mesh)
if (dojo.get_actor_location(),dojo.get_actor_rotation(),dojo.get_actor_scale3d())!=(loc,rot,scale):
    raise RuntimeError('Dojo actor transform changed unexpectedly')
# Explicit solid boundary walls; their inner faces coincide with X +/-450 and Y +/-850 cm.
cube=unreal.EditorAssetLibrary.load_asset('/Engine/BasicShapes/Cube')
wall_specs={
'AirWall_West':((-465,0,250),(.30,18.2,6.0)),
'AirWall_East':((465,0,250),(.30,18.2,6.0)),
'AirWall_South':((0,-865,250),(9.6,.30,6.0)),
'AirWall_North':((0,865,250),(9.6,.30,6.0)),
}
wall_report={}
for name,(position,scaling) in wall_specs.items():
    wall=actor_sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(*position),unreal.Rotator())
    wall.set_actor_label(name)
    wall.set_actor_scale3d(unreal.Vector(*scaling))
    comp=wall.get_component_by_class(unreal.StaticMeshComponent)
    comp.set_static_mesh(cube)
    comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
    comp.set_collision_profile_name('BlockAll')
    wall.set_actor_hidden_in_game(True)
    wall_report[name]={'location':position,'scale':scaling,'hidden':wall.hidden,'collision_enabled':str(comp.get_collision_enabled()),'profile':str(comp.get_collision_profile_name())}
world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if not unreal.EditorLoadingAndSavingUtils.save_map(world,MAP): raise RuntimeError('Map save failed')
bounds=mesh.get_bounds()
report={'mesh':MESH_PATH,'triangles_lod0':mesh.get_num_triangles(0),'bounds_origin_ue_cm':[bounds.origin.x,bounds.origin.y,bounds.origin.z],'bounds_extent_ue_cm':[bounds.box_extent.x,bounds.box_extent.y,bounds.box_extent.z],'collision_trace':str(body.get_editor_property('collision_trace_flag')),'dojo_transform':{'location':[loc.x,loc.y,loc.z],'yaw':rot.yaw,'scale':[scale.x,scale.y,scale.z]},'material_slots':slot_names,'air_walls':wall_report,'old_blockout_preserved':unreal.EditorAssetLibrary.does_asset_exist(ASSET_DIR+'/SM_Dojo_Courtyard')}
(OUT/'import_and_map_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('DOJO_IMPORT_REPORT='+json.dumps(report))
unreal.log('DOJO_IMPORT_OK')
