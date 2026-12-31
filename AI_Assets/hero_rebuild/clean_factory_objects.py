"""Remove only the three factory-startup objects from the generated hero project."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "OniHero_Rebuilt_v01_final.blend"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
if bpy.data.objects.get("OniHero_Root") is None:
    raise RuntimeError("The expected hero root is absent; refusing cleanup")

expected = {"Cube": "MESH", "Light": "LIGHT", "Camera": "CAMERA"}
removed = []
for name, object_type in expected.items():
    obj = bpy.data.objects.get(name)
    if obj is None:
        continue
    if obj.type != object_type:
        raise RuntimeError(f"Unexpected type for {name}: {obj.type}")
    if name == "Cube" and (len(obj.data.vertices) != 8 or len(obj.data.polygons) != 6):
        raise RuntimeError("Cube is not the factory-startup cube; refusing removal")
    bpy.data.objects.remove(obj, do_unlink=True)
    removed.append(name)

bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
if not OUTPUT.is_file() or OUTPUT.stat().st_size <= 0:
    raise RuntimeError("Blender did not save the final project")
print("KIMI_BLENDER_RESULT=" + json.dumps({
    "removedFactoryObjects": removed,
    "remainingObjects": [{"name": obj.name, "type": obj.type} for obj in bpy.context.scene.objects],
    "savedBlend": str(OUTPUT),
}, ensure_ascii=False))
