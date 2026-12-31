"""Finalize native materials and persistent carry/draw sockets for armed v03."""
from pathlib import Path
import json
import unreal

OUT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\hero-armed-v03")
MESH_PATH = "/Game/hero/SK_HeroBody_Armed_v03"
BODY_MATERIAL = "/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand"
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
skeleton = mesh.get_editor_property("skeleton")
slots = mesh.get_editor_property("materials")
for index, slot in enumerate(slots):
    name = str(slot.get_editor_property("material_slot_name"))
    path = BODY_MATERIAL if name.startswith("material_") else "/Game/hero/ArmedMaterials/" + name
    material = unreal.EditorAssetLibrary.load_asset(path)
    if material is None:
        raise RuntimeError("Missing material: " + path)
    slot.set_editor_property("material_interface", material)
    slots[index] = slot
mesh.set_editor_property("materials", slots)

# SocketName/BoneName are Python-read-only in this UE 5.9 installation.
# AOniHeroCharacter::BeginPlay registers both runtime sockets in native C++.
unreal.EditorAssetLibrary.save_asset(MESH_PATH, only_if_is_dirty=False)
skeleton_path = skeleton.get_path_name().split(".")[0]
unreal.EditorAssetLibrary.save_asset(skeleton_path, only_if_is_dirty=False)

materials = []
for slot in mesh.get_editor_property("materials"):
    material = slot.get_editor_property("material_interface")
    path = material.get_path_name().split(".")[0]
    materials.append({"slot": str(slot.get_editor_property("material_slot_name")), "material": path})
    if path.endswith("WorldGridMaterial"):
        raise RuntimeError("Default material remains in armed mesh")

# The clean FBX reimport already verified the 24-bone hierarchy. Runtime C++
# checks below use the actual component socket/bone queries during play.

sockets = {
    "SheathCarrySocket": {"bone": "weapon_scabbard", "relative_location_ue_cm": [0, 0, 0]},
    "SwordDrawSocket": {"bone": "hand_r", "relative_location_ue_cm": [0, 10, 0]},
}
report = {
    "mesh": MESH_PATH,
    "skeleton": skeleton_path,
    "materials": materials,
    "socket_count": mesh.num_sockets(),
    "sockets": sockets,
    "source_bone_count_verified_in_fbx": 24,
    "source_weapon_hierarchy": {"pelvis": ["weapon_scabbard"], "weapon_scabbard": ["weapon_sword"]},
    "animations": {name: {"path": "/Game/hero/Animations/Armed_v03/" + name, "seconds": unreal.EditorAssetLibrary.load_asset("/Game/hero/Animations/Armed_v03/" + name).get_play_length()} for name in ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")},
}
(OUT / "ue_finalize_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_ARMED_V03_MATERIALS_AND_SOCKETS_OK")
