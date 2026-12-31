import unreal
mat = unreal.EditorAssetLibrary.load_asset('/Game/dojo_tutorial/RefinementMaterials/M_Dojo_StoneFloor_v08')
print('MATERIAL_EXPRESSION_APIS=' + str([n for n in dir(unreal.MaterialEditingLibrary) if 'expression' in n.lower()]))
print('MATERIAL_COLLECTION_APIS=' + str([n for n in dir(mat) if 'expression' in n.lower() or 'collection' in n.lower()]))
