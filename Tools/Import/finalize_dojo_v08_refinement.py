"""Finalize the second-pass dojo grade and verify the saved Tutorial map."""
from pathlib import Path
import json
import unreal

ROOT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
OUT = ROOT / "Saved" / "QA" / "dojo-refine-v08"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "/Game/dojo_tutorial"
MAP = "/Game/Tutorial"
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
actors = sub.get_all_level_actors()

# Bring the independent Kyoto backdrop into the same restrained material grade.
city_actor = [a for a in actors if a.get_actor_label() == "Kyoto_Machiya_Backdrop"][0]
city_comp = city_actor.get_component_by_class(unreal.StaticMeshComponent)
city = city_comp.static_mesh
for i, slot in enumerate(city.get_editor_property("static_materials")):
    name = str(slot.material_slot_name)
    mat = unreal.EditorAssetLibrary.load_asset(BASE + "/RefinementMaterials/M_" + name + "_v08")
    if not isinstance(mat, unreal.Material):
        raise RuntimeError("Missing graded backdrop material: " + name)
    city.set_material(i, mat)
if not unreal.EditorAssetLibrary.save_asset(BASE + "/SM_Kyoto_Machiya_Backdrop", only_if_is_dirty=False):
    raise RuntimeError("Could not save graded backdrop")

for label, cls, intensity in [("DirLight", unreal.DirectionalLightComponent, 6.5), ("SkyLight", unreal.SkyLightComponent, .85)]:
    actor = [a for a in actors if a.get_actor_label() == label][0]
    actor.get_component_by_class(cls).set_intensity(intensity)

pp = [a for a in actors if a.get_actor_label() == "Dojo_Global_Grade"][0]
pp.set_editor_property("unbound", True)
settings = pp.get_editor_property("settings")
settings.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
settings.set_editor_property("auto_exposure_bias", 0.0)
settings.set_editor_property("color_saturation", unreal.Vector4(.94, .94, .94, 1))
settings.set_editor_property("color_contrast", unreal.Vector4(1.04, 1.04, 1.04, 1))
settings.set_editor_property("color_gain", unreal.Vector4(.82, .82, .82, 1))
for name in ["auto_exposure_method", "auto_exposure_bias", "color_saturation", "color_contrast", "color_gain"]:
    settings.set_editor_property("override_" + name, True)
pp.set_editor_property("settings", settings)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP):
    raise RuntimeError("Map save failed")

# Reacquire all actors after reload; previous component instances are stale.
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
actors = sub.get_all_level_actors()
dojo_actor = [a for a in actors if a.get_actor_label() == "SM_Dojo_Courtyard"][0]
dojo_comp = dojo_actor.get_component_by_class(unreal.StaticMeshComponent)
dojo = dojo_comp.static_mesh
overlay_actor = [a for a in actors if a.get_actor_label() == "Dojo_Surface_Details_v08"][0]
overlay_comp = overlay_actor.get_component_by_class(unreal.StaticMeshComponent)
overlay = overlay_comp.static_mesh
city_actor = [a for a in actors if a.get_actor_label() == "Kyoto_Machiya_Backdrop"][0]
city_comp = city_actor.get_component_by_class(unreal.StaticMeshComponent)
pp = [a for a in actors if a.get_actor_label() == "Dojo_Global_Grade"][0]
settings = pp.get_editor_property("settings")
walls = {}
for name in ["AirWall_North", "AirWall_South", "AirWall_West", "AirWall_East"]:
    found = [a for a in actors if a.get_actor_label() == name]
    if len(found) != 1:
        raise RuntimeError("Missing or duplicated wall: " + name)
    actor = found[0]
    comp = actor.get_component_by_class(unreal.StaticMeshComponent)
    walls[name] = {
        "location": [actor.get_actor_location().x, actor.get_actor_location().y, actor.get_actor_location().z],
        "scale": [actor.get_actor_scale3d().x, actor.get_actor_scale3d().y, actor.get_actor_scale3d().z],
        "profile": comp.get_collision_profile_name(),
        "collision": str(comp.get_collision_enabled()),
        "hidden": actor.hidden,
    }
report = {
    "dojo_mesh": dojo.get_path_name(),
    "dojo_triangles": dojo.get_num_triangles(0),
    "dojo_collision": str(dojo.get_editor_property("body_setup").get_editor_property("collision_trace_flag")),
    "dojo_transform": {"location": str(dojo_actor.get_actor_location()), "rotation": str(dojo_actor.get_actor_rotation()), "scale": str(dojo_actor.get_actor_scale3d())},
    "overlay_mesh": overlay.get_path_name(),
    "overlay_triangles": overlay.get_num_triangles(0),
    "overlay_collision": str(overlay_comp.get_collision_enabled()),
    "overlay_cast_shadow": overlay_comp.get_editor_property("cast_shadow"),
    "city_triangles": city_comp.static_mesh.get_num_triangles(0),
    "city_collision": str(city_comp.get_collision_enabled()),
    "lighting": {
        "DirLight": [a for a in actors if a.get_actor_label() == "DirLight"][0].get_component_by_class(unreal.DirectionalLightComponent).intensity,
        "SkyLight": [a for a in actors if a.get_actor_label() == "SkyLight"][0].get_component_by_class(unreal.SkyLightComponent).intensity,
    },
    "post_process": {"metering_mode": str(settings.get_editor_property("auto_exposure_method")), "exposure_bias": settings.get_editor_property("auto_exposure_bias"), "saturation": str(settings.get_editor_property("color_saturation")), "contrast": str(settings.get_editor_property("color_contrast")), "gain": str(settings.get_editor_property("color_gain")), "unbound": pp.get_editor_property("unbound")},
    "air_walls": walls,
    "old_v07_preserved": unreal.EditorAssetLibrary.does_asset_exist(BASE + "/SM_Dojo_Courtyard_Refined_v07"),
    "map_saved_and_reloaded": True,
}
(OUT / "dojo_v08_import_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
print("DOJO_V08_FINAL_REPORT=" + json.dumps(report, ensure_ascii=False, default=str))
unreal.log("DOJO_V08_FINALIZE_OK")
