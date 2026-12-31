"""Create isolated rendered QA maps for the rebuilt hero's three views and face."""
import unreal

EAL = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
MESH = unreal.load_asset("/Game/hero/SM_HeroBody_Rebuilt_v02")
if MESH is None:
    raise RuntimeError("Rebuilt hero mesh is missing")


def begin_map():
    if not unreal.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Templates/Template_Default"):
        raise RuntimeError("Could not open the template map")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for actor in EAS.get_all_level_actors():
        if actor.get_class().get_name() == "PlayerStart":
            actor.set_actor_location(unreal.Vector(0, -100000, 5000), False, False)
    world.get_world_settings().set_editor_property("default_game_mode", unreal.GameModeBase)
    return world


def hero(location, yaw, label):
    actor = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*location))
    actor.static_mesh_component.set_static_mesh(MESH)
    actor.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), False)
    origin, extent = actor.get_actor_bounds(False)
    loc = actor.get_actor_location()
    actor.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z + extent.z - origin.z), False, False)
    actor.set_actor_label(label)
    return actor


def camera(location, yaw, pitch, fov):
    actor = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*location), unreal.Rotator(roll=0.0, pitch=pitch, yaw=yaw))
    actor.camera_component.set_editor_property("field_of_view", fov)
    actor.set_editor_property("auto_activate_for_player", unreal.AutoReceiveInput.PLAYER0)
    return actor


world = begin_map()
hero((-150, 600, 0), 180, "Hero_Front")
hero((0, 600, 0), 90, "Hero_Side")
hero((150, 600, 0), 0, "Hero_Back")
camera((0, 100, 110), 90, -3, 55)
if not unreal.EditorLoadingAndSavingUtils.save_map(world, "/Game/QA/HeroRebuiltViews"):
    raise RuntimeError("Could not save HeroRebuiltViews")

world = begin_map()
hero((0, 600, 0), 180, "Hero_Face_Front")
camera((0, 380, 150), 90, 0, 45)
if not unreal.EditorLoadingAndSavingUtils.save_map(world, "/Game/QA/HeroRebuiltFace"):
    raise RuntimeError("Could not save HeroRebuiltFace")
print("HERO_QA_MAPS_OK")
