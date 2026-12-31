import unreal

unreal.EditorLoadingAndSavingUtils.load_map('/Game/Tutorial')
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
for actor in actors:
    print('INSPECT: actor=%s class=%s location=%s rotation=%s scale=%s' % (
        actor.get_actor_label(), actor.get_class().get_name(),
        actor.get_actor_location(), actor.get_actor_rotation(), actor.get_actor_scale3d()))
    if isinstance(actor, unreal.StaticMeshActor):
        component = actor.get_component_by_class(unreal.StaticMeshComponent)
        mesh = component.get_editor_property('static_mesh')
        origin, extent = actor.get_actor_bounds(False)
        print('INSPECT: actor_bounds origin=%s extent=%s' % (origin, extent))
        if mesh:
            bounds = mesh.get_bounds()
            print('INSPECT: mesh=%s local_origin=%s local_extent=%s' % (
                mesh.get_path_name(), bounds.origin, bounds.box_extent))
        print('INSPECT: collision_enabled=%s profile=%s visible=%s hidden_in_game=%s' % (
            component.get_collision_enabled(), component.get_collision_profile_name(),
            component.is_visible(), actor.get_editor_property('hidden')))
        body = component.get_body_instance()
        print('INSPECT: body_collision_response=%s' % body.get_collision_response_to_channel(unreal.CollisionChannel.PAWN))
print('INSPECT: complete')
