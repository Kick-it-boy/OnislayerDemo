"""Create fixed-camera live-pawn maps for native UE head/hand material QA."""
import unreal
EAL = unreal.EditorAssetLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
HERO_CLASS = unreal.load_class(None, "/Script/GameRepository.OniHeroCharacter")

def make_map(path, camera_location, pitch, fov):
    if not unreal.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Templates/Template_Default"):
        raise RuntimeError("Could not open template")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    for actor in EAS.get_all_level_actors():
        if isinstance(actor, unreal.PlayerStart):
            actor.set_actor_location(unreal.Vector(0, 100000, 5000), False, False)
    world.get_world_settings().set_editor_property("default_game_mode", unreal.GameModeBase)
    hero = EAS.spawn_actor_from_class(HERO_CLASS, unreal.Vector(0, 0, 100), unreal.Rotator(roll=0, pitch=0, yaw=-90))
    hero.set_editor_property("auto_possess_player", unreal.AutoReceiveInput.PLAYER0)
    hero.set_actor_label("QA_Skin_Fixed_Hero")
    camera = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*camera_location), unreal.Rotator(roll=0, pitch=pitch, yaw=90))
    camera.camera_component.set_editor_property("field_of_view", fov)
    camera.set_editor_property("auto_activate_for_player", unreal.AutoReceiveInput.PLAYER0)
    camera.set_actor_label("QA_Skin_Closeup_Camera")
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, path):
        raise RuntimeError("Could not save " + path)

make_map("/Game/QA/HeroSkinHead", (0, -105, 176), 0, 34)
make_map("/Game/QA/HeroSkinHandL", (-38, -72, 100), -8, 32)
make_map("/Game/QA/HeroSkinHandR", (38, -72, 100), -8, 32)
print("HERO_SKIN_CLOSEUP_MAPS_OK")
