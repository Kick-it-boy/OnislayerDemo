"""Apply a measured one-pass linear-color reduction to only the v08 materials."""
from pathlib import Path
import json
import unreal

ROOT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
OUT = ROOT / "Saved" / "QA" / "dojo-refine-v08"
OUT.mkdir(parents=True, exist_ok=True)
DIRECTORY = "/Game/dojo_tutorial/RefinementMaterials"
# Restore the original v08 tints after the two exposure diagnosis passes.
FACTOR = 1.0 / (.82 * .85)
registry = unreal.AssetRegistryHelpers.get_asset_registry()
assets = registry.get_assets_by_path(DIRECTORY, recursive=False, include_only_on_disk_assets=False)
changes = []
materials = []
for data in assets:
    if data.asset_class_path.asset_name != "Material":
        continue
    mat = unreal.EditorAssetLibrary.load_asset(str(data.package_name))
    if not isinstance(mat, unreal.Material):
        continue
    nodes = unreal.MaterialEditingLibrary.get_material_expressions(mat)
    node_changes = []
    for node in nodes:
        if not isinstance(node, unreal.MaterialExpressionConstant3Vector):
            continue
        old = node.get_editor_property("constant")
        before = [old.r, old.g, old.b, old.a]
        new = unreal.LinearColor(r=before[0] * FACTOR, g=before[1] * FACTOR, b=before[2] * FACTOR, a=before[3])
        node.set_editor_property("constant", new)
        actual = node.get_editor_property("constant")
        node_changes.append({"before": before, "after": [actual.r, actual.g, actual.b, actual.a]})
    if node_changes:
        changes.append({"material": str(data.package_name), "constant_colors": node_changes})
        materials.append(mat)

for mat in materials:
    path = mat.get_path_name().split(".")[0]
    if not unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False):
        raise RuntimeError("Material save failed: " + path)
report = {"factor": FACTOR, "scope": "v08 materials only", "material_count": len(materials), "changes": changes}
(OUT / "material_darkening_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("DOJO_V08_MATERIAL_DARKENING_OK count=" + str(len(materials)) + " factor=" + str(FACTOR))
