# dojo_tutorial courtyard blockout — single source of truth.
# Layout: Z up, front (torii) = -Y, main gate = +Y. Metres.
import bpy, bmesh, math
import modelkit as mk

def closed_extrude(name, loop_yz, width, cname):
    """Closed (y,z) loop extruded along X, built deterministically with mesh_from_data."""
    w = width / 2.0
    n = len(loop_yz)
    verts = [(-w, y, z) for (y, z) in loop_yz] + [(w, y, z) for (y, z) in loop_yz]
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    faces.append(tuple(range(n - 1, -1, -1)))   # cap -X
    faces.append(tuple(range(n, 2 * n)))        # cap +X
    ob = mk.mesh_from_data(name, verts, faces)
    coll(cname).objects.link(ob)
    return ob

# ---- parameters (metres) ----
W_IN   = 4.5      # courtyard inner half-width (X)
WALL_T = 0.8
YF_IN  = -8.5     # front wall inner face
YB_IN  = 8.5      # back wall inner face
ZF     = 0.0       # front ground top
ZP     = 1.2       # platform top
Y_ST   = -1.35     # stair run start
STEP_D = 0.45
STEP_R = 0.2
NST    = 6
STAIR_W = 5.0
WALL_TOP_F = 2.2
WALL_TOP_R = 3.4
GATE_OPEN = 3.0    # front wall opening
TORII_Y = -7.6
TORII_HW = 1.6     # post centre offset
GATE_Y = 8.0
TRAIN_Y = 4.9
LANT_XY = 2.8
FENCE_X = 4.35
FENCE_Y0, FENCE_Y1 = -8.2, 8.2
PINE_NE = (3.7, 7.7, ZP)
PINE_E  = (6.3, 4.6, 0.0)
SHRINE  = (6.9, 6.9, 0.0)

def coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c

def bake_transform(o):
    """Apply object transform into mesh data; reset transform.

    Uses LocRotScale explicitly: o.matrix_world is NOT updated for objects
    that have not been through a depsgraph evaluation (reads as identity).
    """
    from mathutils import Matrix
    mw = Matrix.LocRotScale(o.location, o.rotation_euler, o.scale)
    o.data.transform(mw)
    o.location = (0, 0, 0)
    o.rotation_euler = (0, 0, 0)
    o.scale = (1, 1, 1)

def merge(name, objs, cname):
    """Join mesh objects into one object, baking world transforms."""
    bm = bmesh.new()
    for o in objs:
        bake_transform(o)
        bm.from_mesh(o.data)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.validate()
    ob = bpy.data.objects.new(name, me)
    coll(cname).objects.link(ob)
    for o in objs:
        data = o.data
        bpy.data.objects.remove(o)
        if data.users == 0:
            bpy.data.meshes.remove(data)
    return ob

def box(name, size, loc, cname, rot=(0, 0, 0)):
    o = mk.box(name, size, location=loc, rotation=rot)
    coll(cname).objects.link(o)
    return o

def cyl(name, r, d, loc, cname, rot=(0, 0, 0), seg=24, r_top=None):
    kw = {"radius_top": r_top} if r_top is not None else {}
    o = mk.cylinder(name, r, d, location=loc, rotation=rot, segments=seg, **kw)
    coll(cname).objects.link(o)
    return o

def sph(name, r, loc, cname, seg=16):
    o = mk.sphere(name, r, location=loc, segments=seg, rings=max(8, seg // 2))
    coll(cname).objects.link(o)
    return o

# ================= grounds =================
C = "Ground"
gf = box("Ground_Front", (10.6, 7.15, 0.3), (0, -4.925, -0.15), C)
gp = box("Ground_Platform", (10.6, 7.55, 1.5), (0, 5.125, 0.45), C)
gs = box("Ground_StairStrip", (10.6, 2.7, 0.3), (0, 0.0, -0.15), C)
ga = box("Ground_East_Apron", (2.9, 18.6, 0.3), (6.75, 0.0, -0.15), C)
# staircase: one extruded silhouette
prof = [(Y_ST, 0.0)]
for k in range(NST):
    y0 = Y_ST + STEP_D * k
    prof += [(y0, STEP_R * (k + 1)), (y0 + STEP_D, STEP_R * (k + 1))]
prof += [(Y_ST + NST * STEP_D, 0.0)]
st = mk.extrude_profile("Staircase", prof, STAIR_W, location=(-STAIR_W / 2, 0, 0),
                        rotation=(90, 0, 90))
bake_transform(st)
coll(C).objects.link(st)
ring = mk.lathe("RingPaving", [(1.5, 0), (2.2, 0), (2.2, 0.06), (1.5, 0.06), (1.5, 0)],
                location=(0, TRAIN_Y, ZP), segments=48)
coll(C).objects.link(ring)

# ================= walls =================
C = "Walls"
wl_f = box("Wall_W_F", (WALL_T, 7.15, WALL_TOP_F), (-4.9, -4.925, WALL_TOP_F / 2), C)
wl_r = box("Wall_W_R", (WALL_T, 9.85, WALL_TOP_R), (-4.9, 3.575, WALL_TOP_R / 2), C)
# east walls mirrored (named parts for the spec)
we_f = box("Wall_E_F", (WALL_T, 7.15, WALL_TOP_F), (4.9, -4.925, WALL_TOP_F / 2), C)
we_r = box("Wall_E_R", (WALL_T, 9.85, WALL_TOP_R), (4.9, 3.575, WALL_TOP_R / 2), C)
# front wall with central opening: two segments
seg_len = (10.6 - GATE_OPEN) / 2
wf_l = box("tmp", (seg_len, WALL_T, WALL_TOP_F), (-(GATE_OPEN / 2 + seg_len / 2), -8.9, WALL_TOP_F / 2), C)
wf_r = box("tmp", (seg_len, WALL_T, WALL_TOP_F), ((GATE_OPEN / 2 + seg_len / 2), -8.9, WALL_TOP_F / 2), C)
merge("Wall_S", [wf_l, wf_r], C)
wb = box("Wall_N", (10.6, WALL_T, WALL_TOP_R), (0, 8.9, WALL_TOP_R / 2), C)

# ================= torii =================
C = "Torii"
parts = []
for sx in (-1, 1):
    parts.append(cyl("tmp", 0.16, 3.2, (sx * TORII_HW, TORII_Y, 1.6), C))
parts.append(box("tmp", (4.3, 0.30, 0.25), (0, TORII_Y, 3.47), C))   # kasagi
parts.append(box("tmp", (3.9, 0.22, 0.18), (0, TORII_Y, 3.29), C))   # shimaki
parts.append(box("tmp", (3.9, 0.16, 0.20), (0, TORII_Y, 2.40), C))   # nuki
parts.append(box("tmp", (0.16, 0.16, 0.75), (0, TORII_Y, 2.80), C))  # gakuzuka
parts.append(box("tmp", (4.42, 0.34, 0.08), (0, TORII_Y, 3.63), C))  # kasagi cap
torii = merge("Torii", parts, C)

# ================= main gate =================
C = "Gate"
g = []
g.append(box("tmp", (6.6, 2.8, 0.4), (0, GATE_Y, 1.4), C))           # base
for sx in (-1, 1):
    for px in (1.2, 2.9):
        g.append(cyl("tmp", 0.16, 3.0, (sx * px, GATE_Y, 3.1), C))    # posts (top embeds in roof slab)
gate = merge("MainGate", g, C)
# plaster side panels + wood trim (separate object: plaster material)
gw = []
for sx in (-1, 1):
    gw.append(box("tmp", (1.38, 0.12, 2.0), (sx * 2.05, GATE_Y, 2.6), C))
    gw.append(box("tmp", (1.5, 0.16, 0.12), (sx * 2.05, GATE_Y, 3.62), C))
    gw.append(box("tmp", (1.5, 0.16, 0.12), (sx * 2.05, GATE_Y, 1.66), C))
gate_walls = merge("MainGate_walls", gw, C)
# curved roof: profile in (Y,Z), extruded along X
N = 8
rp = []
for i in range(N + 1):                       # left eave -> ridge (outer)
    y = (GATE_Y - 1.6) + 3.2 * (i / N)
    rp.append((y, 3.9 + 0.8 * (1 - abs(y - GATE_Y) / 1.6) ** 2))
for i in range(N, -1, -1):                    # ridge -> right eave (inner)
    y = (GATE_Y - 1.6) + 3.2 * (i / N)
    rp.append((y, 3.9 + 0.8 * (1 - abs(y - GATE_Y) / 1.6) ** 2 - 0.15))
roof = closed_extrude("tmp_roof", rp, 6.6, C)
ridge = box("tmp", (6.7, 0.35, 0.25), (0, GATE_Y, 4.72), C)
gate_roof = merge("MainGate_roof", [roof, ridge], C)

# ================= training post =================
C = "Props"
tp = [box("tmp", (0.18, 0.18, 1.9), (0, TRAIN_Y, ZP + 0.95), C)]
tp.append(box("tmp", (0.95, 0.10, 0.10), (0, TRAIN_Y, ZP + 0.9), C))
tp.append(box("tmp", (0.95, 0.10, 0.10), (0, TRAIN_Y, ZP + 1.5), C))
merge("TrainingPost", tp, C)

# ================= lanterns =================
def lantern(name, x, y):
    l = [box("tmp", (0.5, 0.5, 0.18), (x, y, 0.09), C)]
    l.append(cyl("tmp", 0.12, 0.5, (x, y, 0.43), C))
    l.append(cyl("tmp", 0.30, 0.10, (x, y, 0.73), C))
    l.append(box("tmp", (0.34, 0.34, 0.40), (x, y, 0.98), C))
    l.append(cyl("tmp", 0.36, 0.30, (x, y, 1.33), C, r_top=0.03))
    l.append(sph("tmp", 0.09, (x, y, 1.55), C))
    return merge(name, l, C)

lantern("Lantern_W", -LANT_XY, -2.4)
lantern("Lantern_E", LANT_XY, -2.4)

# ================= bamboo fences (bmesh, one object per side) =================
def fence(name, x):
    bm = bmesh.new()
    n = int((FENCE_Y1 - FENCE_Y0) / 0.55) + 1
    for i in range(n):
        y = FENCE_Y0 + 0.55 * i
        bmesh.ops.create_cube(bm, size=1.0)
        # last created geom: move/scale via matrix — use transform on new verts
        verts = bm.verts[:]
        # scale+translate the just-added cube: easier — build cube then transform its verts
        # (we added a unit cube at origin; transform its 8 verts)
        for v in verts[-8:]:
            v.co.x = x + v.co.x * 0.07
            v.co.y = y + v.co.y * 0.07
            v.co.z = 0.65 + v.co.z * 1.3
    for rz in (0.55, 1.05):
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts[-8:]:
            v.co.x = x + v.co.x * 0.05
            v.co.y = v.co.y * (FENCE_Y1 - FENCE_Y0)
            v.co.z = rz + v.co.z * 0.05
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free(); me.validate()
    ob = bpy.data.objects.new(name, me)
    coll(C).objects.link(ob)
    return ob

fence("BambooFence_W", -FENCE_X)
fence("BambooFence_E", FENCE_X)

# ================= pines =================
def pine(name, loc):
    trunk_pts = [(0, 0, 0), (0.15, 0.05, 0.9), (0.35, 0.1, 1.8), (0.3, 0.05, 3.1)]
    t = mk.tube("tmp", trunk_pts, 0.12)
    objs = [t]
    pads = [(0.0, 0.0, 1.4, 0.9), (0.45, 0.2, 1.95, 0.7), (-0.3, 0.3, 2.45, 0.6), (0.2, -0.2, 2.95, 0.5)]
    for (px, py, pz, r) in pads:
        s = sph("tmp", r, (px, py, pz), C, seg=12)
        s.scale = (1.15, 1.0, 0.42)
        objs.append(s)
    ob = merge(name, objs, C)
    ob.location = loc
    return ob

pine("Pine_NE", PINE_NE)
pine("Pine_E_out", PINE_E)

# ================= shrine =================
def shrine(name, loc):
    s = [box("tmp", (1.7, 1.5, 0.3), (0, 0, 0.15), C)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            s.append(cyl("tmp", 0.07, 1.2, (sx * 0.7, sy * 0.55, 0.9), C))
    s.append(box("tmp", (1.4, 0.1, 0.9), (0, 0.55, 0.75), C))     # back panel
    for sx in (-1, 1):
        s.append(box("tmp", (0.1, 1.1, 0.9), (sx * 0.7, 0, 0.75), C))
    rp2 = []
    for i in range(N + 1):
        y = -1.0 + 2.0 * (i / N)
        rp2.append((y, 1.5 + 0.6 * (1 - abs(y) / 1.0) ** 2))
    for i in range(N, -1, -1):
        y = -1.0 + 2.0 * (i / N)
        rp2.append((y, 1.5 + 0.6 * (1 - abs(y) / 1.0) ** 2 - 0.12))
    r = closed_extrude("tmp", rp2, 1.9, C)
    s.append(box("tmp", (2.0, 0.25, 0.18), (0, 0, 2.12), C))
    ob = merge(name, s, C)
    ob.location = loc
    roof_o = merge(name + "_roof", [r], C)
    roof_o.location = loc
    return ob

shrine("Shrine", SHRINE)

# ================= rocks =================
C = "Rocks"
rock_spots = [(-4.2, -6.5), (-4.3, 2.0), (4.3, -3.0), (4.2, 6.5), (-2.0, -8.2),
              (2.5, -8.3), (-4.3, -1.0), (6.0, 1.5), (6.4, 8.6), (-4.3, 7.5)]
rk = []
for i, (x, y) in enumerate(rock_spots):
    r = sph(f"tmp", 0.35 + 0.15 * ((i * 7) % 3), (x, y, 0.12), C, seg=10)
    r.scale = (1.0 + 0.3 * (i % 3), 0.85, 0.6)
    r.rotation_euler = (0, 0, i * 0.7)
    rk.append(r)
merge("Rocks", rk, C)

# ================= materials (blockout stage: flat placeholders) =================
C = "Materials"
mats = {}
def mat(name, color, **kw):
    if name not in mats:
        mats[name] = mk.material(name, color, **kw)
    return mats[name]

M_STONE = mat("Stone", (0.36, 0.34, 0.31), roughness=0.85, variation=0.3, bump=0.4)
M_VERM = mat("Vermilion", (0.62, 0.09, 0.06), roughness=0.45, variation=0.1, bump=0.1)
M_PLASTER = mat("Plaster", (0.74, 0.70, 0.62), roughness=0.8, variation=0.15, bump=0.2)
M_TILE = mat("Tile", (0.13, 0.15, 0.19), roughness=0.6, variation=0.15, bump=0.3)
M_WOOD = mat("Wood", (0.30, 0.17, 0.08), roughness=0.6, variation=0.2, bump=0.2)
M_BAMBOO = mat("Bamboo", (0.42, 0.40, 0.14), roughness=0.55, variation=0.15, bump=0.1)
M_PINE = mat("Pine", (0.08, 0.20, 0.09), roughness=0.7, variation=0.2, bump=0.3)
M_GRAVEL = mat("Gravel", (0.33, 0.30, 0.26), roughness=0.9, variation=0.3, bump=0.5)
M_ROCK = mat("Rock", (0.34, 0.33, 0.31), roughness=0.9, variation=0.35, bump=0.5)

def assign_all(names, m):
    for n in names:
        o = bpy.data.objects.get(n)
        if o:
            mk.assign(o, m)

assign_all(["Ground_Front", "Ground_Platform", "RingPaving", "Staircase"], M_GRAVEL)
assign_all(["Wall_W_F", "Wall_W_R", "Wall_S", "Wall_N"], M_STONE)
assign_all(["Rocks"], M_ROCK)
assign_all(["Torii", "Torii_cap"], M_VERM)
assign_all(["MainGate"], M_VERM)
assign_all(["MainGate_walls"], M_PLASTER)
assign_all(["MainGate_roof", "Shrine_roof"], M_TILE)
assign_all(["TrainingPost"], M_WOOD)
assign_all(["Lantern_W", "Lantern_E"], M_STONE)
assign_all(["BambooFence_W", "BambooFence_E"], M_BAMBOO)
assign_all(["Pine_NE", "Pine_E_out", "Shrine"], M_PINE)