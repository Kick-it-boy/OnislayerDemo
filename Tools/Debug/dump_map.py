"""dump_map.py - print what a saved level really contains (class, label, location, mobility, key light settings).

  ue-run-python.ps1 -Project X.uproject -Script dump_map.py -ScriptArgs /Game/Maps/Main
  On macOS / Linux run it as a commandlet: -run=pythonscript -script="<this file> <args>"
  (unreal-game-from-scratch/references/engine-commands.md, "Python stages").

Use it when a screenshot is black/empty: it shows whether the lights/sky/meshes you think you placed are in the file.
Lines start with "DUMP:".
"""
import sys
import unreal

path = sys.argv[1] if len(sys.argv) > 1 else "/Game/Maps/Main"
unreal.EditorLoadingAndSavingUtils.load_map(path)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
print("DUMP: %s -> %d actors" % (path, len(actors)))
for a in actors:
    loc = a.get_actor_location()
    line = "DUMP: %-28s %-34s (%.0f, %.0f, %.0f)" % (a.get_class().get_name(), a.get_actor_label(), loc.x, loc.y, loc.z)
    try:
        root = a.get_editor_property("root_component")
        line += " mobility=%s" % root.get_editor_property("mobility").name
    except Exception:
        pass
    for comp_cls in (unreal.LightComponent, unreal.SkyLightComponent):
        c = a.get_component_by_class(comp_cls)
        if c:
            try:
                line += " intensity=%s" % c.get_editor_property("intensity")
            except Exception:
                pass
    if isinstance(a, unreal.StaticMeshActor):
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        sm = c.get_editor_property("static_mesh")
        line += " mesh=%s mat0=%s" % (sm.get_path_name() if sm else None, (c.get_material(0).get_path_name() if c.get_material(0) else None))
    print(line)
try:
    ws = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_world_settings()
    print("DUMP: game mode override = %s" % ws.get_editor_property("default_game_mode"))
except Exception as e:
    print("DUMP: world settings not readable: %s" % e)
