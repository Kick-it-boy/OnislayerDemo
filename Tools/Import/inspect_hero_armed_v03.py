"""Inspect UE 5.9 skeletal and socket APIs on the imported armed asset."""
from pathlib import Path
import json
import unreal
OUT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\hero-armed-v03")
mesh = unreal.EditorAssetLibrary.load_asset("/Game/hero/SK_HeroBody_Armed_v03")
skeleton = mesh.get_editor_property("skeleton")
report = {
    "mesh_methods": {key: [n for n in dir(mesh) if key in n.lower()] for key in ("num", "triangle", "vertex", "socket", "bone", "material")},
    "skeleton_methods": {key: [n for n in dir(skeleton) if key in n.lower()] for key in ("num", "socket", "bone", "reference")},
    "mesh_add_socket_doc": str(getattr(mesh, "add_socket", None).__doc__) if hasattr(mesh, "add_socket") else "",
    "skeleton_add_socket_doc": str(getattr(skeleton, "add_socket", None).__doc__) if hasattr(skeleton, "add_socket") else "",
    "slots": [{"name": str(s.get_editor_property("material_slot_name")), "material": s.get_editor_property("material_interface").get_path_name()} for s in mesh.get_editor_property("materials")],
    "animations": {name: unreal.EditorAssetLibrary.load_asset("/Game/hero/Animations/Armed_v03/" + name).get_play_length() for name in ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")},
}
(OUT / "ue_native_api_inspection.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_ARMED_V03_API_INSPECTED")
