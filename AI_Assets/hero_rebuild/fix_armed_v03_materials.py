"""Repair the active localized Blender material nodes in the generated v03."""
import bpy

specs = {
    "M_Katana_Steel": ((0.34, 0.39, 0.43, 1), 0.82, 0.28),
    "M_Katana_Edge": ((0.62, 0.67, 0.69, 1), 0.92, 0.19),
    "M_Katana_OldGold": ((0.29, 0.17, 0.055, 1), 0.72, 0.31),
    "M_Katana_DarkIron": ((0.027, 0.031, 0.036, 1), 0.72, 0.34),
    "M_Katana_WineLacquer": ((0.105, 0.012, 0.024, 1), 0.28, 0.25),
    "M_Katana_BlackWrap": ((0.014, 0.012, 0.016, 1), 0.0, 0.83),
    "M_Katana_WineWrap": ((0.082, 0.009, 0.019, 1), 0.0, 0.76),
    "M_Katana_Sageo": ((0.048, 0.008, 0.015, 1), 0.0, 0.88),
}
for name, (color, metallic, roughness) in specs.items():
    material = bpy.data.materials[name]
    material.diffuse_color = color
    nodes = material.node_tree.nodes
    principled = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    output = next(n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    for node in list(nodes):
        if node not in (principled, output):
            nodes.remove(node)
    principled.inputs["Base Color"].default_value = color
    principled.inputs["Metallic"].default_value = metallic
    principled.inputs["Roughness"].default_value = roughness
    material.node_tree.links.new(principled.outputs["BSDF"], output.inputs["Surface"])
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print("KIMI_MATERIALS_REPAIRED=" + str(len(specs)))
