import unreal

options = unreal.FbxImportUI()
print('FBX_UI_PROPERTIES', sorted(p for p in dir(options) if not p.startswith('_')))
static_data = options.get_editor_property('static_mesh_import_data')
print('FBX_STATIC_PROPERTIES', sorted(p for p in dir(static_data) if not p.startswith('_')))
print('STATIC_MESH_MATERIAL_METHODS', sorted(p for p in dir(unreal.StaticMesh) if 'material' in p.lower()))
print('MATERIAL_EDIT_METHODS', sorted(p for p in dir(unreal.MaterialEditingLibrary) if 'material' in p.lower()))
print('IMPORT_TASK_AVAILABLE', hasattr(unreal, 'AssetImportTask'))
print('HERO_API_PROBE_OK')
