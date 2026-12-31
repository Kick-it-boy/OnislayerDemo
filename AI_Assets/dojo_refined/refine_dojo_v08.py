"""Refine the existing v07 dojo as v08; preserve layout and all earlier assets."""
import bpy
import math
import random
import json
from pathlib import Path
from mathutils import Vector

ROOT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
OUT = ROOT / "AI_Assets" / "dojo_refined"
TEX = ROOT / "SourceAssets" / "DojoRefinement"
assert Path(bpy.data.filepath) == OUT / "Dojo_Refined_v07.blend", "Start from Dojo_Refined_v07.blend"
assert "13_Refinement_Details" not in bpy.data.collections
assert "DOJO_SURFACE_DETAILS" not in bpy.data.collections
random.seed(2608)
scene = bpy.context.scene

model = bpy.data.collections["DOJO_MODEL"]
detail = bpy.data.collections.new("13_Refinement_Details")
model.children.link(detail)
overlay = bpy.data.collections.new("DOJO_SURFACE_DETAILS")
scene.collection.children.link(overlay)


def textured_material(name, texture, color=(1, 1, 1), alpha=False, normal=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = next((node for node in nodes if node.bl_idname == "ShaderNodeBsdfPrincipled"), None) or nodes.new("ShaderNodeBsdfPrincipled")
    output = next((node for node in nodes if node.bl_idname == "ShaderNodeOutputMaterial"), None) or nodes.new("ShaderNodeOutputMaterial")
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = .92
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEX / texture), check_existing=True)
    tex.image.pack()
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = 'DITHERED'
    if normal:
        nt = nodes.new("ShaderNodeTexImage")
        nt.image = bpy.data.images.load(str(TEX / normal), check_existing=True)
        nt.image.colorspace_settings.name = 'Non-Color'
        nt.image.pack()
        nm = nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = .45
        links.new(nt.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def plain_material(name, color, rough=.9):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = next((node for node in nodes if node.bl_idname == "ShaderNodeBsdfPrincipled"), None) or nodes.new("ShaderNodeBsdfPrincipled")
    output = next((node for node in nodes if node.bl_idname == "ShaderNodeOutputMaterial"), None) or nodes.new("ShaderNodeOutputMaterial")
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    return mat


M = {
    "dark": bpy.data.materials["Dojo_DarkTimber"],
    "wood": bpy.data.materials["Dojo_OiledCedar"],
    "red": bpy.data.materials["Dojo_VermilionWood"],
    "roof": bpy.data.materials["Dojo_RoofEdge"],
    "iron": bpy.data.materials["Dojo_Iron"],
    "rope": bpy.data.materials["Dojo_BlackPalmRope"],
    "straw": textured_material("Dojo_WovenStraw", "T_Dojo_Straw.png", normal="T_Dojo_StrawNormal.png"),
    "needles": textured_material("Dojo_PineNeedleCard", "T_Dojo_PineNeedles.png", alpha=True),
    "stain": textured_material("Dojo_WallStain", "T_Dojo_WallStain.png", alpha=True),
    "scuff": textured_material("Dojo_Scuff", "T_Dojo_Scuff.png", alpha=True),
    "leaf": plain_material("Dojo_LeafOchre", (.24, .13, .035)),
    "leaf_dark": plain_material("Dojo_LeafBrown", (.11, .055, .018)),
    "exposed": plain_material("Dojo_ExposedCedar", (.19, .10, .045)),
    "crack": plain_material("Dojo_StoneCrack", (.055, .052, .042)),
}
MATS = list(M.values())
MI = {key: i for i, key in enumerate(M)}


class Builder:
    def __init__(self, name, coll):
        self.name = name
        self.coll = coll
        self.v = []
        self.f = []
        self.mi = []
        self.uv = []

    def face(self, indices, mat, uv=None):
        self.f.append(tuple(indices))
        self.mi.append(MI[mat])
        self.uv.append(uv)

    def quad(self, points, mat, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
        start = len(self.v)
        self.v.extend(points)
        self.face((start, start + 1, start + 2, start + 3), mat, uv)

    def box(self, loc, size, mat, rot=0):
        x, y, z = loc
        a, b, c = [v / 2 for v in size]
        co, si = math.cos(rot), math.sin(rot)
        start = len(self.v)
        for px, py, pz in [(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]:
            self.v.append((x + px * co - py * si, y + px * si + py * co, z + pz))
        for face in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            self.face([start + i for i in face], mat)

    def cyl(self, a, b, radius, mat, sides=10, r2=None):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        ref = Vector((0,0,1)) if abs(axis.z) < .95 else Vector((1,0,0))
        u = axis.cross(ref).normalized()
        v = axis.cross(u).normalized()
        start = len(self.v)
        r2 = radius if r2 is None else r2
        for point, rad in [(a, radius), (b, r2)]:
            for i in range(sides):
                angle = 2 * math.pi * i / sides
                self.v.append(tuple(point + rad * (u * math.cos(angle) + v * math.sin(angle))))
        self.face([start + i for i in reversed(range(sides))], mat)
        self.face([start + sides + i for i in range(sides)], mat)
        for i in range(sides):
            j = (i + 1) % sides
            self.face((start+i,start+j,start+sides+j,start+sides+i), mat)

    def finish(self, bevel=0):
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.v, [], self.f)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        self.coll.objects.link(obj)
        for mat in MATS:
            mesh.materials.append(mat)
        for polygon, index in zip(mesh.polygons, self.mi):
            polygon.material_index = index
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for polygon, custom in zip(mesh.polygons, self.uv):
            normal = polygon.normal
            axis = max(range(3), key=lambda i: abs(normal[i]))
            axes = [i for i in range(3) if i != axis]
            for order, loop_index in enumerate(polygon.loop_indices):
                co = mesh.vertices[mesh.loops[loop_index].vertex_index].co
                uv_layer.data[loop_index].uv = custom[order] if custom else (co[axes[0]] * 1.4 + .17, co[axes[1]] * 1.4 + .11)
        if bevel:
            mod = obj.modifiers.new("Worn detail edges", 'BEVEL')
            mod.width = bevel
            mod.segments = 2
        return obj


# Roof tile end caps, readable from the player's approach.
b = Builder("Gate_Roof_Tile_Endcaps", detail)
for i in range(34):
    x = -3.5 + .07 + i * 6.86 / 33
    for side in (-1, 1):
        b.cyl((x, 8 + side * 1.71, 4.055), (x, 8 + side * 1.785, 4.055), .056, "roof", 12)
b.finish()

# Iron shoes, straps and timber pegs give the gate a believable assembly.
b = Builder("Gate_Joinery_And_Straps", detail)
for x in [-3.02, -1.22, 1.22, 3.02]:
    for y in [7.18, 8.82]:
        for z in [1.86, 3.31]:
            b.box((x, y, z), (.274, .274, .052), "iron")
    for z in [2.10, 3.42]:
        b.cyl((x, 7.035, z), (x, 7.005, z), .025, "iron", 10)
b.finish(.004)

# Small irregular exposed-wood chips on the vermilion torii posts.
b = Builder("Torii_Lacquer_Wear", overlay)
for post_x in [-1.6, 1.6]:
    for i in range(12):
        z = random.uniform(.45, 2.65)
        radius = .16 - (z - .18) / 3.18 * .035
        width = random.uniform(.025, .065)
        height = random.uniform(.07, .19)
        x = post_x + random.uniform(-.07, .07)
        y = -7.6 - radius - .003
        b.quad([(x-width/2,y,z-height/2),(x+width/2,y,z-height*.38),(x+width*.36,y,z+height/2),(x-width*.42,y,z+height*.34)], "exposed")
b.finish()

# A compact bokken rack beside the gate, plus woven practice mats.
b = Builder("Training_Weapon_Rack", detail)
cx, cy, base = -2.02, 6.69, 1.20
for side in [-1, 1]:
    b.box((cx + side*.55, cy, base+.55), (.085,.11,1.10), "dark")
    b.box((cx + side*.55, cy-.02, base+.045), (.28,.42,.09), "dark")
b.box((cx,cy,base+.80),(1.24,.12,.10), "dark")
b.box((cx,cy,base+.26),(1.18,.10,.075), "wood")
for i in range(4):
    x = cx - .42 + i*.28
    a = (x,cy-.18,base+.08)
    tip = (x+.09,cy+.07,base+1.23)
    b.cyl(a,tip,.022,"wood",8,r2=.013)
    b.cyl((x,cy-.18,base+.08),(x+.018,cy-.13,base+.32),.028,"rope",8)
b.finish(.005)

b = Builder("Training_Woven_Mats", detail)
for x, y, angle in [(2.35,4.25,-.05),(2.55,2.30,.06)]:
    b.box((x,y,1.216),(.92,1.58,.026),"straw",angle)
    for side in [-1,1]:
        b.box((x+side*.45,y,1.232),(.025,1.59,.012),"rope",angle)
        b.box((x,y+side*.78,1.232),(.91,.026,.012),"rope",angle)
b.finish(.003)


def pine_cards(builder, x, y, z, scale, seed):
    rng = random.Random(seed)
    pads = [(-.68,.03,1.20,.78),(.63,.13,1.63,.79),(-.55,.10,2.10,.73),(.46,-.02,2.56,.64),(.06,.04,2.90,.53)]
    for px, py, pz, radius in pads:
        center = Vector((x+px*scale,y+py*scale,z+pz*scale))
        for j in range(10):
            angle = 2*math.pi*j/10 + rng.uniform(-.15,.15)
            radial = Vector((math.cos(angle),math.sin(angle),0))
            tangent = Vector((-math.sin(angle),math.cos(angle),0))
            pos = center + radial * radius * scale * rng.uniform(.30,.82)
            pos.z += rng.uniform(-.02,.20) * scale
            width = radius * scale * rng.uniform(.65,1.0)
            height = radius * scale * rng.uniform(.32,.52)
            tilt = rng.uniform(.40,.85)
            across = tangent * width * .5
            up = (radial * math.cos(tilt) + Vector((0,0,math.sin(tilt)))) * height * .5
            builder.quad([pos-across-up,pos+across-up,pos+across+up,pos-across+up],"needles")


b = Builder("Pine_Needle_Silhouettes", detail)
pine_cards(b,3.60,6.85,1.20,1.08,11)
pine_cards(b,6.30,4.50,0,1.28,31)
pine_cards(b,-6.80,-.10,-.12,1.18,51)
b.finish()
for name in ["Pine_Courtyard_Northeast","Pine_Exterior_East","Pine_Exterior_West"]:
    obj = bpy.data.objects.get(name)
    if obj and obj.type == 'MESH':
        for polygon in obj.data.polygons:
            polygon.use_smooth = True

# Root staining on the interior masonry faces; exported separately with no collision.
b = Builder("Masonry_Moss_And_Water_Stains", overlay)
for side in [-1,1]:
    x = side * 4.502
    for y in [-6.8,-4.0,1.0,4.0,7.0]:
        base = 0 if y < -1.35 else 1.2
        half = 1.15
        height = .68
        b.quad([(x,y-half,base+.015),(x,y+half,base+.015),(x,y+half,base+height),(x,y-half,base+height)],"stain",((0,1),(1,1),(1,0),(0,0)))
for y in [-8.502,8.502]:
    base = 0 if y < 0 else 1.2
    for x in [-3.8,3.8]:
        b.quad([(x-1.0,y,base+.015),(x+1.0,y,base+.015),(x+1.0,y,base+.65),(x-1.0,y,base+.65)],"stain",((0,1),(1,1),(1,0),(0,0)))
b.finish()

# Footwork and dragged practice marks, kept subtle and translucent in Unreal.
b = Builder("Training_Footwork_Scuffs", overlay)
for cx,cy,z,sx,sy,angle in [(0,4.9,1.214,4.8,4.8,.15),(0,-4.7,.014,4.5,3.8,-.22)]:
    co,si = math.cos(angle),math.sin(angle)
    points=[]
    for x,y in [(-sx/2,-sy/2),(sx/2,-sy/2),(sx/2,sy/2),(-sx/2,sy/2)]:
        points.append((cx+x*co-y*si,cy+x*si+y*co,z))
    b.quad(points,"scuff")
b.finish()

# Hairline stair cracks: short jagged strips just above the existing tread caps.
b = Builder("Stone_Step_Hairline_Cracks", overlay)
for k in range(6):
    y0 = -1.35 + .45*(k+.5)
    top = .2*(k+1) + .019
    for j in range(3):
        x = random.uniform(-2.25,2.25)
        y = y0 + random.uniform(-.13,.13)
        for segment in range(3):
            length = random.uniform(.035,.09)
            width = random.uniform(.003,.007)
            angle = random.uniform(-.7,.7)
            dx,dy = math.cos(angle)*length,math.sin(angle)*length
            b.quad([(x,y-width,top),(x+dx,y+dy-width,top),(x+dx,y+dy+width,top),(x,y+width,top)],"crack")
            x += dx
            y += dy
b.finish()

# Sparse curled leaves collect near the pine and fence, not across the main route.
b = Builder("Fallen_Pine_And_Garden_Leaves", overlay)
for i in range(95):
    if i < 58:
        angle = random.uniform(0,2*math.pi)
        radius = random.uniform(.30,1.45)
        x = 3.55 + math.cos(angle)*radius
        y = 6.65 + math.sin(angle)*radius
        z = 1.215
    else:
        x = random.choice([-1,1])*random.uniform(3.95,4.25)
        y = random.uniform(-7.8,7.8)
        z = .014 if y < -1.35 else 1.214
    angle = random.uniform(0,2*math.pi)
    length = random.uniform(.035,.085)
    width = length*random.uniform(.25,.45)
    u = Vector((math.cos(angle)*length,math.sin(angle)*length,0))
    v = Vector((-math.sin(angle)*width,math.cos(angle)*width,random.uniform(.001,.008)))
    p = Vector((x,y,z))
    b.quad([p-u,p+v,p+u,p-v],"leaf" if i%3 else "leaf_dark")
b.finish()

# Save and render the editable source before importing anything into UE.
scene.camera = bpy.data.objects.get("CAM_KyotoPlayer") or scene.camera
scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
blend = OUT / "Dojo_Refined_v08.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
pre = OUT / "previews_v08"
pre.mkdir(exist_ok=True)
for label, camera_name in [("Player","CAM_KyotoPlayer"),("GateDetail","CAM_GateDetail")]:
    camera = bpy.data.objects.get(camera_name)
    if camera:
        scene.camera = camera
        scene.render.filepath = str(pre / (label + ".png"))
        bpy.ops.render.render(write_still=True)
scene.camera = bpy.data.objects.get("CAM_KyotoPlayer") or scene.camera
bpy.ops.wm.save_as_mainfile(filepath=str(blend))


def export_collection(collection, path):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in collection.all_objects:
        if obj.type == 'MESH':
            obj.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',bake_anim=False,add_leaf_bones=False)


def triangle_count(collection):
    total = 0
    for obj in collection.all_objects:
        if obj.type == 'MESH':
            obj.data.calc_loop_triangles()
            total += len(obj.data.loop_triangles)
    return total


dojo_fbx = OUT / "Dojo_Refined_v08.fbx"
overlay_fbx = OUT / "Dojo_Surface_Details_v08.fbx"
export_collection(model,dojo_fbx)
export_collection(overlay,overlay_fbx)
new_triangles = triangle_count(detail)
overlay_triangles = triangle_count(overlay)
report = {
    "input_blend": str(OUT/"Dojo_Refined_v07.blend"),
    "blend": str(blend),
    "dojo_fbx": str(dojo_fbx),
    "overlay_fbx": str(overlay_fbx),
    "new_detail_triangles": new_triangles,
    "overlay_triangles_no_collision": overlay_triangles,
    "new_materials": [M[key].name for key in ["straw","needles","stain","scuff","leaf","leaf_dark","exposed","crack"]],
    "layout_changed": False,
    "old_versions_preserved": True,
}
assert new_triangles < 10000, new_triangles
(OUT/"dojo_v08_build_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("DOJO_V08_BUILD=" + json.dumps(report,ensure_ascii=False))
