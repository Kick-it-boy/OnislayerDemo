"""Import v07 dojo and the independent, non-collidable Kyoto machiya backdrop."""
from pathlib import Path
import json
import unreal

ROOT=Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT=ROOT/'Saved'/'QA'/'dojo-refined'
OUT.mkdir(parents=True,exist_ok=True)
ASSET_DIR='/Game/dojo_tutorial'
TEX_DIR=ASSET_DIR+'/KyotoTextures'
MAT_DIR=ASSET_DIR+'/KyotoMaterials'
DOJO_PATH=ASSET_DIR+'/SM_Dojo_Courtyard_Refined_v07'
CITY_PATH=ASSET_DIR+'/SM_Kyoto_Machiya_Backdrop'
TEX=ROOT/'SourceAssets'/'KyotoBackdrop'

unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True,True)

def save(asset):
    path=asset.get_path_name().split('.')[0]
    if not unreal.EditorAssetLibrary.save_asset(path,only_if_is_dirty=False):
        raise RuntimeError('Save failed: '+path)

def import_mesh(fbx,name,replace):
    options=unreal.FbxImportUI()
    options.set_editor_property('import_mesh',True)
    options.set_editor_property('import_as_skeletal',False)
    options.set_editor_property('import_animations',False)
    options.set_editor_property('import_materials',False)
    options.set_editor_property('import_textures',False)
    data=options.get_editor_property('static_mesh_import_data')
    data.set_editor_property('combine_meshes',True)
    data.set_editor_property('convert_scene',True)
    data.set_editor_property('convert_scene_unit',True)
    data.set_editor_property('force_front_x_axis',False)
    data.set_editor_property('import_uniform_scale',1.0)
    data.set_editor_property('auto_generate_collision',False)
    data.set_editor_property('build_nanite',False)
    options.set_editor_property('static_mesh_import_data',data)
    task=unreal.AssetImportTask()
    task.set_editor_property('filename',str(fbx))
    task.set_editor_property('destination_path',ASSET_DIR)
    task.set_editor_property('destination_name',name)
    task.set_editor_property('automated',True)
    task.set_editor_property('replace_existing',replace)
    task.set_editor_property('save',True)
    task.set_editor_property('options',options)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh=unreal.EditorAssetLibrary.load_asset(ASSET_DIR+'/'+name)
    if not isinstance(mesh,unreal.StaticMesh):
        raise RuntimeError('Mesh import failed: '+name)
    return mesh

# Five small CC0 PBR sets. Only color, normal and roughness enter the game.
texture_assets={}
for asset in ['weathered_planks','painted_plaster_wall','clay_plaster','cobblestone_floor_01','forest_ground_04']:
    for suffix in ['diff','nor','rough']:
        src=next((TEX/asset).glob(f'*_{suffix}_1k.png'))
        name=f'T_Kyoto_{asset}_{suffix}'
        task=unreal.AssetImportTask()
        task.set_editor_property('filename',str(src))
        task.set_editor_property('destination_path',TEX_DIR)
        task.set_editor_property('destination_name',name)
        task.set_editor_property('automated',True)
        task.set_editor_property('replace_existing',False)
        task.set_editor_property('save',False)
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        texture=unreal.EditorAssetLibrary.load_asset(TEX_DIR+'/'+name)
        if not isinstance(texture,unreal.Texture2D):
            raise RuntimeError('Texture import failed: '+name)
        if suffix=='nor':
            texture.set_editor_property('srgb',False)
            texture.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_NORMALMAP)
            texture.set_editor_property('flip_green_channel',True)
        elif suffix=='rough':
            texture.set_editor_property('srgb',False)
            texture.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_MASKS)
        save(texture)
        texture_assets[(asset,suffix)]=texture

asset_tools=unreal.AssetToolsHelpers.get_asset_tools()
def expr(mat,cls): return unreal.MaterialEditingLibrary.create_material_expression(mat,cls,0,0)
def connect(a,b,prop=''): unreal.MaterialEditingLibrary.connect_material_expressions(a,'',b,prop)
def const(mat,v):
    node=expr(mat,unreal.MaterialExpressionConstant)
    node.set_editor_property('r',v)
    return node
def color(mat,c):
    node=expr(mat,unreal.MaterialExpressionConstant3Vector)
    node.set_editor_property('constant',unreal.LinearColor(*c,1))
    return node

def native_material(name,tint,asset=None,rough=.9):
    mat=asset_tools.create_asset('M_'+name,MAT_DIR,unreal.Material,unreal.MaterialFactoryNew())
    if mat is None: raise RuntimeError('Material create failed: '+name)
    mat.set_editor_property('used_with_nanite',True)
    base=color(mat,tint)
    if asset:
        tex=expr(mat,unreal.MaterialExpressionTextureSample)
        tex.set_editor_property('texture',texture_assets[(asset,'diff')])
        mul=expr(mat,unreal.MaterialExpressionMultiply)
        connect(tex,mul,'A')
        connect(color(mat,tint),mul,'B')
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
    'Kyoto_WeatheredCedar':((.48,.34,.22),'weathered_planks',.82),
    'Kyoto_DarkCedar':((.22,.16,.11),'weathered_planks',.78),
    'Kyoto_LimePlaster':((1.0,.91,.72),'painted_plaster_wall',.94),
    'Kyoto_ClayWall':((.90,.80,.65),'clay_plaster',.97),
    'Kyoto_Cobblestone':((.83,.82,.75),'cobblestone_floor_01',.92),
    'Kyoto_ForestGround':((.55,.72,.40),'forest_ground_04',.98),
    'Kyoto_WindowShadow':((.022,.026,.024),None,.91),
    'Kyoto_NorenIndigo':((.035,.075,.12),None,.93),
    'Kyoto_ShopMark':((.72,.65,.46),None,.86),
}
materials={name:native_material(name,tint,asset,rough) for name,(tint,asset,rough) in specs.items()}
for name in ['Dojo_CeramicGrey','Dojo_CutStone']:
    materials[name]=unreal.EditorAssetLibrary.load_asset(ASSET_DIR+'/RefinedMaterials/M_'+name)
    if not isinstance(materials[name],unreal.Material): raise RuntimeError('Missing reused material: '+name)

city=import_mesh(ROOT/'AI_Assets'/'dojo_refined'/'Kyoto_Machiya_Backdrop_v01.fbx','SM_Kyoto_Machiya_Backdrop',False)
for i,slot in enumerate(city.get_editor_property('static_materials')):
    name=str(slot.material_slot_name)
    if name not in materials: raise RuntimeError('Unexpected city material slot: '+name)
    city.set_material(i,materials[name])
city_ns=city.get_editor_property('nanite_settings')
city_ns.enabled=False
city.set_editor_property('nanite_settings',city_ns)
save(city)

# Reimport only our generated dojo. Existing native material assignments are restored by slot name.
dojo=import_mesh(ROOT/'AI_Assets'/'dojo_refined'/'Dojo_Refined_v07.fbx','SM_Dojo_Courtyard_Refined_v07',True)
for i,slot in enumerate(dojo.get_editor_property('static_materials')):
    name=str(slot.material_slot_name)
    if name.startswith('Kyoto_'):
        mat=materials[name]
    else:
        mat=unreal.EditorAssetLibrary.load_asset(ASSET_DIR+'/RefinedMaterials/M_'+name)
    if not isinstance(mat,unreal.Material): raise RuntimeError('Missing dojo material: '+name)
    dojo.set_material(i,mat)
dojo.get_editor_property('body_setup').set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
dojo_ns=dojo.get_editor_property('nanite_settings')
dojo_ns.enabled=False
dojo.set_editor_property('nanite_settings',dojo_ns)
save(dojo)

MAP='/Game/Tutorial'
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors=sub.get_all_level_actors()
dojos=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard']
if len(dojos)!=1: raise RuntimeError('Expected one dojo actor')
dojo_actor=dojos[0]
dojo_actor.get_component_by_class(unreal.StaticMeshComponent).set_static_mesh(dojo)
dojo_actor.set_actor_rotation(unreal.Rotator(pitch=0,yaw=180,roll=0),False)

existing=[a for a in actors if a.get_actor_label()=='Kyoto_Machiya_Backdrop']
if len(existing)>1: raise RuntimeError('Duplicate Kyoto backdrop actors')
city_actor=existing[0] if existing else sub.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,0),unreal.Rotator())
city_actor.set_actor_label('Kyoto_Machiya_Backdrop')
city_actor.set_actor_location(unreal.Vector(0,0,0),False,False)
city_actor.set_actor_rotation(unreal.Rotator(pitch=0,yaw=180,roll=0),False)
city_actor.set_actor_scale3d(unreal.Vector(1,1,1))
city_comp=city_actor.get_component_by_class(unreal.StaticMeshComponent)
city_comp.set_static_mesh(city)
city_comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
city_comp.set_collision_profile_name('NoCollision')
city_comp.set_editor_property('generate_overlap_events',False)
city_actor.set_actor_hidden_in_game(False)

world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if not unreal.EditorLoadingAndSavingUtils.save_map(world,MAP): raise RuntimeError('Map save failed')
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
actors=sub.get_all_level_actors()
city_actor=[a for a in actors if a.get_actor_label()=='Kyoto_Machiya_Backdrop'][0]
city_comp=city_actor.get_component_by_class(unreal.StaticMeshComponent)
dojo_actor=[a for a in actors if a.get_actor_label()=='SM_Dojo_Courtyard'][0]
report={
    'dojo_mesh':DOJO_PATH,
    'dojo_triangles':dojo.get_num_triangles(0),
    'dojo_nanite':dojo.get_editor_property('nanite_settings').enabled,
    'dojo_collision':str(dojo.get_editor_property('body_setup').get_editor_property('collision_trace_flag')),
    'city_mesh':CITY_PATH,
    'city_triangles':city.get_num_triangles(0),
    'city_material_slots':[str(s.material_slot_name) for s in city.get_editor_property('static_materials')],
    'city_actor':{'location':[city_actor.get_actor_location().x,city_actor.get_actor_location().y,city_actor.get_actor_location().z],'yaw':city_actor.get_actor_rotation().yaw,'collision_enabled':str(city_comp.get_collision_enabled()),'profile':city_comp.get_collision_profile_name(),'hidden_in_game':city_actor.hidden},
    'dojo_actor_yaw':dojo_actor.get_actor_rotation().yaw,
    'map_saved_and_reloaded':True,
    'old_blockout_preserved':unreal.EditorAssetLibrary.does_asset_exist(ASSET_DIR+'/SM_Dojo_Courtyard'),
    'texture_sets':sorted({key[0] for key in texture_assets}),
}
(OUT/'kyoto_import_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('KYOTO_IMPORT_REPORT='+json.dumps(report,ensure_ascii=False))
unreal.log('KYOTO_IMPORT_OK')
