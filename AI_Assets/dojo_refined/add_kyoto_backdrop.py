"""Load v06, repair its hill winding, and add a low-cost Kyoto machiya backdrop as v07."""
import bpy
import bmesh
import math
import random
import json
from pathlib import Path
from mathutils import Vector

ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT = ROOT / 'AI_Assets' / 'dojo_refined'
TEX = ROOT / 'SourceAssets' / 'KyotoBackdrop'
OLD_TEX = ROOT / 'SourceAssets' / 'DojoRefined'
assert Path(bpy.data.filepath) == OUT / 'Dojo_Refined_v06.blend', 'This edit must start from Dojo_Refined_v06.blend'
assert 'KYOTO_BACKDROP' not in bpy.data.collections, 'Refuse to duplicate an existing backdrop'
scene = bpy.context.scene
random.seed(1603)

# The source ring had downward-facing quads. Repair only that named, single-user mesh.
hill = bpy.data.objects['Distant_Hill_Ring']
assert hill.type == 'MESH' and hill.data.users == 1
bm = bmesh.new()
bm.from_mesh(hill.data)
bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
bm.to_mesh(hill.data)
bm.free()
hill.data.update()

# New editable collection; the dojo and all of its existing objects remain in place.
backdrop = bpy.data.collections.new('KYOTO_BACKDROP')
scene.collection.children.link(backdrop)
COLS = {}
for name in ['10_Machiya_Near', '11_Machiya_Far', '12_Kyoto_Street']:
    coll = bpy.data.collections.new(name)
    backdrop.children.link(coll)
    COLS[name] = coll


def material(name, color, asset=None, tint=None, rough=.8, old=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    bsdf = next((node for node in nodes if node.bl_idname == 'ShaderNodeBsdfPrincipled'), None)
    output = next((node for node in nodes if node.bl_idname == 'ShaderNodeOutputMaterial'), None)
    if bsdf is None:
        bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    if output is None:
        output = nodes.new('ShaderNodeOutputMaterial')
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = rough
    if asset:
        folder = OLD_TEX if old else TEX
        diffuse = next((folder / asset).glob('*_diff_1k.png'))
        normal = next((folder / asset).glob('*_nor_1k.png'))
        tex = nodes.new('ShaderNodeTexImage')
        tex.name = 'Base Color'
        tex.image = bpy.data.images.load(str(diffuse), check_existing=True)
        tex.image.pack()
        if tint:
            mix = nodes.new('ShaderNodeMixRGB')
            mix.blend_type = 'MULTIPLY'
            mix.inputs[0].default_value = 1
            mix.inputs[2].default_value = (*tint, 1)
            links.new(tex.outputs['Color'], mix.inputs[1])
            links.new(mix.outputs[0], bsdf.inputs['Base Color'])
        else:
            links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
        nt = nodes.new('ShaderNodeTexImage')
        nt.name = 'Normal'
        nt.image = bpy.data.images.load(str(normal), check_existing=True)
        nt.image.colorspace_settings.name = 'Non-Color'
        nt.image.pack()
        nm = nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = .42
        links.new(nt.outputs['Color'], nm.inputs['Color'])
        links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m


M = {
    'wood': material('Kyoto_WeatheredCedar', (.20, .13, .075), 'weathered_planks', (.48, .34, .22), .82),
    'dark': material('Kyoto_DarkCedar', (.075, .048, .030), 'weathered_planks', (.22, .16, .11), .78),
    'plaster': material('Kyoto_LimePlaster', (.72, .67, .54), 'painted_plaster_wall', (1.0, .91, .72), .94),
    'clay': material('Kyoto_ClayWall', (.42, .32, .20), 'clay_plaster', (.90, .80, .65), .97),
    'street': material('Kyoto_Cobblestone', (.38, .36, .31), 'cobblestone_floor_01', (.83, .82, .75), .92),
    'forest': material('Kyoto_ForestGround', (.19, .24, .12), 'forest_ground_04', (.55, .72, .40), .98),
    'shadow': material('Kyoto_WindowShadow', (.022, .026, .024), None, None, .91),
    'noren': material('Kyoto_NorenIndigo', (.035, .075, .12), None, None, .93),
    'mark': material('Kyoto_ShopMark', (.72, .65, .46), None, None, .86),
    'roof': bpy.data.materials['Dojo_CeramicGrey'],
    'stone': bpy.data.materials['Dojo_CutStone'],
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

    def face(self, indices, mat):
        self.f.append(tuple(indices))
        self.mi.append(MI[mat])

    def box(self, loc, size, mat):
        x, y, z = loc
        a, b, c = [v / 2 for v in size]
        start = len(self.v)
        for px, py, pz in [(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]:
            self.v.append((x + px, y + py, z + pz))
        for face in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            self.face([start + i for i in face], mat)

    def cyl(self, a, b, radius, mat, sides=6):
        a, b = Vector(a), Vector(b)
        axis = (b - a).normalized()
        ref = Vector((0,0,1)) if abs(axis.z) < .95 else Vector((1,0,0))
        u = axis.cross(ref).normalized()
        v = axis.cross(u).normalized()
        start = len(self.v)
        for point in [a, b]:
            for i in range(sides):
                angle = 2 * math.pi * i / sides
                self.v.append(tuple(point + radius * (u * math.cos(angle) + v * math.sin(angle))))
        self.face([start + i for i in reversed(range(sides))], mat)
        self.face([start + sides + i for i in range(sides)], mat)
        for i in range(sides):
            j = (i + 1) % sides
            self.face((start+i,start+j,start+sides+j,start+sides+i), mat)

    def roof(self, width, depth, eave, rise, detailed):
        # Textured double pitch with real thickness at the eaves and a raised ridge.
        w = width / 2 + .34
        d = depth / 2 + .44
        start = len(self.v)
        verts = [(-w,-d,eave),(w,-d,eave),(-w,0,eave+rise),(w,0,eave+rise),(-w,d,eave),(w,d,eave)]
        self.v.extend(verts)
        self.face((start,start+1,start+3,start+2), 'roof')
        self.face((start+2,start+3,start+5,start+4), 'roof')
        self.box((0,0,eave-.07),(width+.58,depth+.68,.12),'dark')
        self.cyl((-w-.05,0,eave+rise+.055),(w+.05,0,eave+rise+.055),.105,'roof',8)
        self.box((0,-d,eave-.025),(width+.76,.12,.18),'roof')
        self.box((0,d,eave-.025),(width+.76,.12,.18),'roof')
        if detailed:
            count = max(10, int(width / .32))
            for i in range(count + 1):
                x = -w + .09 + (2*w-.18) * i / count
                for side in [-1, 1]:
                    self.cyl((x,side*d,eave+.035),(x,0,eave+rise+.035),.034,'roof',4)

    def finish(self, location, rotation=0):
        mesh = bpy.data.meshes.new(self.name + '_Mesh')
        mesh.from_pydata(self.v, [], self.f)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        COLS[self.coll].objects.link(obj)
        obj.location = location
        obj.rotation_euler.z = rotation
        for mat in MATS:
            mesh.materials.append(mat)
        for polygon, index in zip(mesh.polygons, self.mi):
            polygon.material_index = index
        uv = mesh.uv_layers.new(name='UVMap')
        for polygon in mesh.polygons:
            normal = polygon.normal
            axis = max(range(3), key=lambda i: abs(normal[i]))
            axes = [i for i in range(3) if i != axis]
            key = list(M)[polygon.material_index]
            scale = .40 if key == 'street' else .035 if key == 'forest' else .60 if key in ['wood','dark','roof'] else .72
            for loop_index in polygon.loop_indices:
                co = mesh.vertices[mesh.loops[loop_index].vertex_index].co
                uv.data[loop_index].uv = (co[axes[0]] * scale + .17, co[axes[1]] * scale + .11)
        obj['front_direction_local'] = '-Y'
        obj['detail_level'] = 'near' if self.coll == '10_Machiya_Near' else 'far'
        return obj


def machiya(name, x, y, width, depth, eave, rotation, detailed, variant):
    coll = '10_Machiya_Near' if detailed else '11_Machiya_Far'
    b = Builder(name, coll)
    front = -depth / 2 - .035
    rise = .85 + .12 * (variant % 3)
    upper_mat = 'plaster' if variant % 3 == 0 else 'wood'
    b.box((0,0,.13),(width+.10,depth+.08,.26),'stone')
    b.box((0,0,1.47),(width,depth,2.55),'clay' if variant % 2 else 'wood')
    b.box((0,0,(eave+2.75)/2),(width,depth,eave-2.75),upper_mat)
    # Structural posts and beams give the street facade its characteristic rhythm.
    for px in [-width/2+.10, 0, width/2-.10]:
        b.box((px,front, eave/2),(.14,.16,eave),'dark')
    for z in [.35,2.65,2.87,eave-.10]:
        b.box((0,front,z),(width+.08,.16,.14),'dark')
    # Upper projecting lattice or a smaller plaster-framed mushiko window.
    window_width = width * (.74 if variant % 3 != 2 else .48)
    window_z = 3.80 if eave > 5.6 else 3.55
    window_h = 1.12 if detailed else .90
    b.box((0,front-.045,window_z),(window_width+.20,.09,window_h+.20),'dark')
    b.box((0,front-.10,window_z),(window_width,.035,window_h),'shadow')
    bar_count = max(5, int(window_width / (.15 if detailed else .38)))
    for i in range(bar_count + 1):
        px = -window_width/2 + window_width * i / bar_count
        b.box((px,front-.14,window_z),(.038,.055,window_h+.04),'wood')
    if detailed:
        for z in [window_z-window_h/2,window_z+window_h/2]:
            b.box((0,front-.15,z),(window_width+.16,.07,.075),'dark')
    # Ground-floor shopfront, entrance and two lattice bays.
    bay = (width - 1.12) / 2
    for side in [-1,1]:
        cx = side * (.56 + bay/2)
        b.box((cx,front-.06,1.47),(bay*.90,.07,1.50),'shadow')
        count = max(4,int(bay/(.17 if detailed else .42)))
        for i in range(count+1):
            px = cx-bay*.45 + bay*.90*i/count
            b.box((px,front-.13,1.47),(.035,.06,1.52),'wood')
        b.box((cx,front-.15,.70),(bay,.07,.10),'dark')
    b.box((0,front-.08,1.35),(.94,.09,2.05),'dark')
    b.box((.27,front-.14,1.35),(.06,.045,1.88),'wood')
    if detailed:
        # A small tiled hisashi roof and split indigo noren; no modern signage.
        roof_y = front - .48
        b.box((0,roof_y,2.54),(width+.30,1.04,.12),'roof')
        b.box((0,front-.90,2.46),(width+.36,.10,.14),'dark')
        for i in range(3):
            b.box((-.36+i*.36,front-.20,2.12),(.33,.025,.65),'noren')
        b.cyl((-.58,front-.22,2.48),(.58,front-.22,2.48),.025,'dark',6)
        # Fictional circular shop mon, deliberately no real-world brand or text.
        b.box((width*.36,front-.23,2.22),(.43,.10,.54),'dark')
        b.cyl((width*.36,front-.30,2.22),(width*.36,front-.35,2.22),.13,'mark',12)
    b.roof(width, depth, eave, rise, detailed)
    obj = b.finish((x,y,-.02),rotation)
    obj['machiya_width_m'] = width
    obj['machiya_depth_m'] = depth
    obj['roof_eave_m'] = eave
    return obj


placements = []
# Near ring: complete fronts, real eaves and readable lattices.
for row, y, rot in [('North',16.8,0),('South',-16.2,math.pi)]:
    for i in range(7):
        x = (i-3)*4.85
        placements.append((f'Machiya_{row}_{i+1:02d}',x,y,4.55,5.0,5.45+(i%3)*.32,rot,True,i))
for side, x, rot in [('West',-14.0,math.pi/2),('East',14.0,-math.pi/2)]:
    for i in range(5):
        y = -9.0+i*5.0
        placements.append((f'Machiya_{side}_{i+1:02d}',x,y,4.65,5.0,5.55+(i%2)*.40,rot,True,i+7))
# Far ring: the same street vocabulary with fewer bars and no individual tile rolls.
for row, y, rot in [('NorthFar',28.0,0),('SouthFar',-27.5,math.pi)]:
    for i in range(9):
        x = (i-4)*5.45
        placements.append((f'Machiya_{row}_{i+1:02d}',x,y,5.15,5.5,5.75+(i%4)*.34,rot,False,i+11))
for side, x, rot in [('WestFar',-25.0,math.pi/2),('EastFar',25.0,-math.pi/2)]:
    for i in range(7):
        y = -18.0+i*5.7
        placements.append((f'Machiya_{side}_{i+1:02d}',x,y,5.35,5.4,5.8+(i%3)*.38,rot,False,i+19))
for args in placements:
    machiya(*args)

# Street surfaces sit just above the existing inaccessible ground, leaving the dojo untouched.
b = Builder('Kyoto_Cobblestone_Streets','12_Kyoto_Street')
for cx,cy,sx,sy in [(0,26,72,30),(0,-26,72,30),(24,0,30,78),(-24,0,30,78)]:
    b.box((cx,cy,-.088),(sx,sy,.026),'street')
street = b.finish((0,0,0))
street['collision_policy'] = 'No collision in Unreal; outside four solid air walls'

# Apply the new textured material only to the repaired hill ring.
hill.data.materials.clear()
hill.data.materials.append(M['forest'])
for polygon in hill.data.polygons:
    polygon.material_index = 0

# Dedicated source previews, kept in PREVIEW_STUDIO and never exported.
studio = bpy.data.collections['PREVIEW_STUDIO']
def camera(name, loc, target, ortho=None, lens=28):
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name,data)
    studio.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    if ortho:
        data.type = 'ORTHO'
        data.ortho_scale = ortho
    else:
        data.type = 'PERSP'
        data.lens = lens
    return obj

city_cam = camera('CAM_KyotoOverview',(38,-47,35),(0,3,1),67)
player_cam = camera('CAM_KyotoPlayer',(0,-6.8,2.15),(0,12,3.1),None,24)
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100

blend = OUT / 'Dojo_Refined_v07.blend'
dojo_fbx = OUT / 'Dojo_Refined_v07.fbx'
city_fbx = OUT / 'Kyoto_Machiya_Backdrop_v01.fbx'
scene.camera = city_cam
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
pre = OUT / 'previews_v07'
pre.mkdir(exist_ok=True)
for name, cam in [('Overview',city_cam),('Player',player_cam)]:
    scene.camera = cam
    scene.render.filepath = str(pre / (name+'.png'))
    bpy.ops.render.render(write_still=True)
scene.camera = city_cam
bpy.ops.wm.save_as_mainfile(filepath=str(blend))


def export_collection(collection, path):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in collection.all_objects:
        if obj.type == 'MESH':
            obj.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',bake_anim=False,add_leaf_bones=False)

export_collection(backdrop,city_fbx)
export_collection(bpy.data.collections['DOJO_MODEL'],dojo_fbx)
triangles = 0
for obj in backdrop.all_objects:
    if obj.type == 'MESH':
        obj.data.calc_loop_triangles()
        triangles += len(obj.data.loop_triangles)
report = {
    'input_blend': str(OUT/'Dojo_Refined_v06.blend'),
    'blend': str(blend),
    'dojo_fbx': str(dojo_fbx),
    'backdrop_fbx': str(city_fbx),
    'machiya_count': len(placements),
    'near_machiya': sum(p[7] for p in placements),
    'far_machiya': sum(not p[7] for p in placements),
    'backdrop_mesh_objects': sum(o.type=='MESH' for o in backdrop.all_objects),
    'backdrop_triangles': triangles,
    'hill_faces_reversed': len(hill.data.polygons),
    'hill_material': hill.data.materials[0].name,
    'materials': [m.name for m in MATS],
    'budget_under_50000': triangles < 50000,
}
assert triangles < 50000, f'Backdrop triangle budget exceeded: {triangles}'
(OUT/'kyoto_backdrop_build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('KYOTO_BACKDROP_BUILD='+json.dumps(report,ensure_ascii=False))
