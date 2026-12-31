import unreal

ASSET_PATH = '/Game/dojo_tutorial/SM_Dojo_Courtyard'
mesh = unreal.EditorAssetLibrary.load_asset(ASSET_PATH)
if not isinstance(mesh, unreal.StaticMesh):
    raise RuntimeError('Static mesh not found: %s' % ASSET_PATH)
body = mesh.get_editor_property('body_setup')
if body is None:
    raise RuntimeError('Mesh has no BodySetup: %s' % ASSET_PATH)
print('COLLISION: before=%s' % body.get_editor_property('collision_trace_flag'))
body.set_editor_property('collision_trace_flag', unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
print('COLLISION: after=%s' % body.get_editor_property('collision_trace_flag'))
if not unreal.EditorAssetLibrary.save_loaded_asset(mesh, False):
    raise RuntimeError('Failed to save %s' % ASSET_PATH)
print('COLLISION: saved %s' % ASSET_PATH)
