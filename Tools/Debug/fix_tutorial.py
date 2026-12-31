import unreal

MAP_PATH = '/Game/Tutorial'
unreal.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()

dojo = [a for a in actors if a.get_actor_label() == 'SM_Dojo_Courtyard']
starts = [a for a in actors if isinstance(a, unreal.PlayerStart)]
if len(dojo) != 1 or len(starts) != 1:
    raise RuntimeError('Expected one dojo and one PlayerStart; got %d and %d' % (len(dojo), len(starts)))

dojo = dojo[0]
start = starts[0]
print('FIX: dojo before location=%s rotation=%s' % (dojo.get_actor_location(), dojo.get_actor_rotation()))
dojo.set_actor_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
dojo.set_actor_rotation(unreal.Rotator(0.0, 0.0, 0.0), False)
dojo.set_actor_scale3d(unreal.Vector(1.0, 1.0, 1.0))
print('FIX: dojo after location=%s rotation=%s' % (dojo.get_actor_location(), dojo.get_actor_rotation()))

start.set_actor_location(unreal.Vector(0.0, -300.0, 200.0), False, False)
start.set_actor_rotation(unreal.Rotator(pitch=0.0, yaw=90.0, roll=0.0), False)
print('FIX: PlayerStart location=%s rotation=%s' % (start.get_actor_location(), start.get_actor_rotation()))

world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
if not unreal.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH):
    raise RuntimeError('Failed to save /Game/Tutorial')
print('FIX: saved /Game/Tutorial')
