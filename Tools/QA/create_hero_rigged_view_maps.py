"""Create isolated, live-input front/side maps for the real animated player pawn."""
import unreal

EAL = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
HERO_CLASS = unreal.EditorAssetLibrary.load_blueprint_class("/Game/OniHeroCharacter") if unreal.EditorAssetLibrary.does_asset_exist("/Game/OniHeroCharacter") else None
if HERO_CLASS is None:
    HERO_CLASS = unreal.load_class(None, "/Script/GameRepository.OniHeroCharacter")


def begin_map():
    if not unreal.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Templates/Template_Default"):
        raise RuntimeError("Could not open template")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for actor in EAS.get_all_level_actors():
        if isinstance(actor, unreal.PlayerStart):
            actor.set_actor_location(unreal.Vector(0, 100000, 5000), False, False)
    world.get_world_settings().set_editor_property("default_game_mode", unreal.GameModeBase)
    hero = EAS.spawn_actor_from_class(HERO_CLASS, unreal.Vector(0, 0, 100), unreal.Rotator(roll=0, pitch=0, yaw=-90))
    hero.set_editor_property("auto_possess_player", unreal.AutoReceiveInput.PLAYER0)
    hero.set_actor_label("QA_Live_Animated_Hero")
    return world


def camera(location, yaw):
    actor = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*location), unreal.Rotator(roll=0, pitch=-9, yaw=yaw))
    actor.camera_component.set_editor_property("field_of_view", 50)
    actor.set_editor_property("auto_activate_for_player", unreal.AutoReceiveInput.PLAYER0)
    actor.set_actor_label("QA_Fixed_View_Camera")


world = begin_map()
camera((0, -650, 220), 90)
if not unreal.EditorLoadingAndSavingUtils.save_map(world, "/Game/QA/HeroRiggedFront"):
    raise RuntimeError("Could not save front QA map")
world = begin_map()
camera((650, 0, 220), 180)
if not unreal.EditorLoadingAndSavingUtils.save_map(world, "/Game/QA/HeroRiggedSide"):
    raise RuntimeError("Could not save side QA map")
print("HERO_RIGGED_QA_MAPS_OK")
