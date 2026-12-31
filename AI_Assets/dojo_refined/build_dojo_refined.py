"""Build an independent, editable Japanese dojo courtyard in metres, Z-up, front=-Y."""
import bpy, bmesh, math, random, json
from pathlib import Path
from mathutils import Vector

ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT = ROOT / 'AI_Assets' / 'dojo_refined'
TEX = ROOT / 'SourceAssets' / 'DojoRefined'
random.seed(219)
# New scene only; this script never opens or clears the old blockout.
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for c in list(bpy.data.collections):
    if c.name != 'Collection': bpy.data.collections.remove(c)
base = bpy.data.collections.get('Collection')
if base: bpy.data.collections.remove(base)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c
COL = collection('DOJO_MODEL')
STUDIO = collection('PREVIEW_STUDIO')
COLS = {}
for name in ['01_Paving','02_RetainingWalls','03_Stairs','04_Torii','05_Gate','06_Props','07_Bamboo','08_Pines','09_Exterior']:
    c = bpy.data.collections.new(name)
    COL.children.link(c)
    COLS[name] = c

# Texture and colour management: representative FBX colours are set as diffuse_color.
def material(name, color, asset=None, tint=None, rough=.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    n = m.node_tree.nodes
    l = m.node_tree.links
    bs = n.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*color,1)
    bs.inputs['Roughness'].default_value = rough
    if asset:
        diffuse = list((TEX/asset).glob('*_diff_1k.png'))[0]
        normal = list((TEX/asset).glob('*_nor_1k.png'))[0]
        tex = n.new('ShaderNodeTexImage'); tex.name = 'Base Color'; tex.image = bpy.data.images.load(str(diffuse)); tex.image.pack()
        if tint:
            mix = n.new('ShaderNodeMixRGB'); mix.blend_type='MULTIPLY'; mix.inputs[0].default_value=1
            mix.inputs[2].default_value=(*tint,1)
            l.new(tex.outputs['Color'],mix.inputs[1]); l.new(mix.outputs[0],bs.inputs['Base Color'])
        else: l.new(tex.outputs['Color'],bs.inputs['Base Color'])
        nt = n.new('ShaderNodeTexImage'); nt.name='Normal'; nt.image=bpy.data.images.load(str(normal)); nt.image.colorspace_settings.name='Non-Color'; nt.image.pack()
        nm=n.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value=.55
        l.new(nt.outputs['Color'],nm.inputs['Color']); l.new(nm.outputs['Normal'],bs.inputs['Normal'])
    return m
M={}
M['floor']=material('Dojo_StoneFloor',(.49,.45,.36),'concrete_floor_02',(1.14,1.08,.92),.87)
M['wall']=material('Dojo_RetainingStone',(.38,.38,.34),'japanese_stone_wall',(.88,.91,.83),.91)
M['trim']=material('Dojo_CutStone',(.48,.47,.40),'japanese_stone_wall',(1.22,1.18,1.04),.78)
M['roof']=material('Dojo_CeramicGrey',(.18,.23,.27),'grey_roof_01',(.75,.85,.91),.64)
M['roofedge']=material('Dojo_RoofEdge',(.095,.13,.16),None,None,.59)
M['red']=material('Dojo_VermilionWood',(.49,.09,.035),'old_wooden_floor_01',(.76,.20,.105),.51)
M['wood']=material('Dojo_OiledCedar',(.25,.12,.047),'old_wooden_floor_01',(.61,.45,.25),.69)
M['darkwood']=material('Dojo_DarkTimber',(.095,.047,.025),'old_wooden_floor_01',(.30,.23,.17),.73)
M['bark']=material('Dojo_PineBark',(.17,.095,.046),'bark_brown_02',(.68,.53,.36),.95)
M['plaster']=material('Dojo_LimePlaster',(.72,.68,.54),None,None,.96)
M['bamboo']=material('Dojo_AgedBamboo',(.31,.34,.105),None,None,.67)
M['node']=material('Dojo_BambooNodes',(.18,.20,.060),None,None,.78)
M['rope']=material('Dojo_BlackPalmRope',(.045,.035,.025),None,None,.95)
M['pine']=material('Dojo_PineNeedles',(.065,.15,.09),None,None,.9)
M['pinelight']=material('Dojo_PineTips',(.13,.235,.105),None,None,.87)
M['earth']=material('Dojo_MossGround',(.17,.205,.09),'concrete_floor_02',(.34,.51,.23),1)
M['gravel']=material('Dojo_Gravel',(.34,.31,.24),'concrete_floor_02',(.85,.79,.65),1)
M['black']=material('Dojo_Iron',(.032,.039,.038),None,None,.48)
M['gold']=material('Dojo_LanternInterior',(.64,.34,.065),None,None,.5)
MATS=list(M.values())
MI={k:i for i,k in enumerate(M)}

class Builder:
    def __init__(self,name,coll):
        self.name=name; self.coll=coll; self.v=[]; self.f=[]; self.mi=[]
    def face(self,indices,mat): self.f.append(tuple(indices)); self.mi.append(MI[mat])
    def box(self,loc,size,mat,rot=0):
        x,y,z=loc; a,b,c=[s/2 for s in size]; co,si=math.cos(rot),math.sin(rot); start=len(self.v)
        for px,py,pz in [(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]:
            self.v.append((x+px*co-py*si,y+px*si+py*co,z+pz))
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]: self.face([start+i for i in f],mat)
    def cyl(self,a,b,r,mat,r2=None,n=12):
        a,b=Vector(a),Vector(b); axis=(b-a).normalized(); ref=Vector((0,0,1))
        if abs(axis.dot(ref))>.95: ref=Vector((1,0,0))
        u=axis.cross(ref).normalized(); v=axis.cross(u).normalized(); start=len(self.v); r2=r if r2 is None else r2
        for p,rad in [(a,r),(b,r2)]:
            for i in range(n):
                ang=2*math.pi*i/n; self.v.append(tuple(p+rad*(u*math.cos(ang)+v*math.sin(ang))))
        self.face([start+i for i in reversed(range(n))],mat)
        self.face([start+n+i for i in range(n)],mat)
        for i in range(n):
            j=(i+1)%n; self.face((start+i,start+j,start+n+j,start+n+i),mat)
    def ellipsoid(self,loc,scale,mat,n=12,rings=7,seed=0):
        rnd=random.Random(seed); start=len(self.v)
        for j in range(rings+1):
            th=math.pi*j/rings
            for i in range(n):
                ph=2*math.pi*i/n; jitter=1+rnd.uniform(-.08,.08)
                self.v.append((loc[0]+scale[0]*math.sin(th)*math.cos(ph)*jitter,loc[1]+scale[1]*math.sin(th)*math.sin(ph)*jitter,loc[2]+scale[2]*math.cos(th)*jitter))
        for j in range(rings):
            for i in range(n):
                k=(i+1)%n; self.face((start+j*n+i,start+(j+1)*n+i,start+(j+1)*n+k,start+j*n+k),mat)
    def roof(self,cx,cy,width,depth,eave,rise,mat='roof'):
        # Closed, gently concave double-pitch roof; solid eaves and ridge.
        seg=16; start=len(self.v); loop=[]
        for side in [-1,1]:
            values=range(seg+1) if side==-1 else range(seg,-1,-1)
            for i in values:
                t=i/seg; yy=side*depth/2*(1-t); zz=eave+rise*t*t
                loop.append((yy,zz))
        n=len(loop)
        for xx in [-width/2,width/2]:
            for yy,zz in loop: self.v.append((cx+xx,cy+yy,zz))
        for i in range(n):
            j=(i+1)%n; self.face((start+i,start+j,start+n+j,start+n+i),mat)
        self.face([start+i for i in reversed(range(n))],mat); self.face([start+n+i for i in range(n)],mat)
        # Roll tiles following the pitch, with raised overlaps and dark gable caps.
        for i in range(int(width/.21)+1):
            x=cx-width/2+.07+i*(width-.14)/int(width/.21)
            for side in [-1,1]:
                prev=None
                for k in range(9):
                    t=k/8; y=cy+side*depth/2*(1-t); z=eave+rise*t*t+.035
                    p=(x,y,z)
                    if prev: self.cyl(prev,p,.040,mat,n=8)
                    prev=p
        self.cyl((cx-width/2-.09,cy,eave+rise+.055),(cx+width/2+.09,cy,eave+rise+.055),.125,'roofedge',n=12)
        for side in [-1,1]:
            for i in range(12):
                t=i/11; y=cy+side*depth/2*(1-t); z=eave+rise*t*t+.022
                self.cyl((cx-width/2-.035,y,z),(cx+width/2+.035,y,z),.023,'roofedge',n=8)
    def finish(self,bevel=0):
        me=bpy.data.meshes.new(self.name+'_Mesh'); me.from_pydata(self.v,[],self.f); me.update()
        ob=bpy.data.objects.new(self.name,me); COLS[self.coll].objects.link(ob)
        for m in MATS: me.materials.append(m)
        for poly,idx in zip(me.polygons,self.mi): poly.material_index=idx
        uv=me.uv_layers.new(name='UVMap')
        for poly in me.polygons:
            normal=poly.normal; axis=max(range(3),key=lambda i:abs(normal[i])); axes=[i for i in range(3) if i!=axis]
            matname=list(M)[poly.material_index]
            scale=1.0 if matname in ['wall','trim'] else .60 if matname in ['floor','gravel','earth'] else .85
            for li in poly.loop_indices:
                co=me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv=(co[axes[0]]*scale+.13,co[axes[1]]*scale+.21)
        if bevel:
            mod=ob.modifiers.new('Small worn arrises','BEVEL'); mod.width=bevel; mod.segments=2
            mod.limit_method='ANGLE'; mod.angle_limit=.45
        return ob

# ---- 01: individual stone paving, exact walkable levels retained ----
b=Builder('Paving_LowerCourt','01_Paving')
for row in range(16):
    y=-8.5+(row+.5)*(7.15/16)
    for col in range(11):
        x=-4.5+(col+.5)*9/11
        b.box((x,y,-.075),(.806,.433,.15),'floor')
b.finish(.012)
b=Builder('Paving_UpperCourt','01_Paving')
for row in range(17):
    y=1.35+(row+.5)*7.15/17
    for col in range(11):
        x=-4.5+(col+.5)*9/11
        b.box((x,y,1.125),(.806,.408,.15),'floor')
b.finish(.011)
# Foundations leave no invisible collision differences at the two main floor levels.
b=Builder('Ground_Foundations','01_Paving')
b.box((0,-4.925,-.19),(10.6,7.15,.28),'wall')
b.box((0,5.125,.399),(10.6,7.55,1.298),'wall')
b.box((0,0,-.15),(10.6,2.7,.3),'gravel')
b.finish()
b=Builder('Training_Ring_Paving','01_Paving')
for i in range(36):
    a=2*math.pi*i/36; r=1.83
    b.box((r*math.cos(a),4.9+r*math.sin(a),1.207),(.36,.31,.022),'trim',a)
b.finish(.006)

# ---- 02: coursed retaining walls with copings ----
def wall_x(b,x,y0,y1,top,bottom=0):
    course=.34; rows=math.ceil((top-bottom)/course)
    for row in range(rows):
        z=bottom+(row+.5)*(top-bottom)/rows; length=.76; n=math.ceil((y1-y0)/length)
        for k in range(n):
            ya=y0+(y1-y0)*k/n; yb=y0+(y1-y0)*(k+1)/n
            b.box((x,(ya+yb)/2,z),(.78,(yb-ya)-.018,(top-bottom)/rows-.017),'wall')
    n=math.ceil((y1-y0)/.8)
    for k in range(n): b.box((x,y0+(k+.5)*(y1-y0)/n,top+.07),(.89,(y1-y0)/n-.018,.14),'trim')
def wall_y(b,y,x0,x1,top):
    rows=math.ceil(top/.34)
    for row in range(rows):
        n=math.ceil((x1-x0)/.75)
        for k in range(n):
            width=(x1-x0)/n
            b.box((x0+(k+.5)*width,y,(row+.5)*top/rows),(width-.018,.78,top/rows-.017),'wall')
    n=math.ceil((x1-x0)/.8)
    for k in range(n): b.box((x0+(k+.5)*(x1-x0)/n,y,top+.07),((x1-x0)/n-.018,.89,.14),'trim')
b=Builder('Walls_West','02_RetainingWalls'); wall_x(b,-4.9,-8.5,-1.35,2.2); wall_x(b,-4.9,-1.35,8.5,3.4); b.finish(.013)
b=Builder('Walls_East','02_RetainingWalls'); wall_x(b,4.9,-8.5,-1.35,2.2); wall_x(b,4.9,-1.35,8.5,3.4); b.finish(.013)
b=Builder('Walls_South','02_RetainingWalls'); wall_y(b,-8.9,-5.3,-1.50,2.2); wall_y(b,-8.9,1.50,5.3,2.2); b.finish(.014)
b=Builder('Walls_North','02_RetainingWalls'); wall_y(b,8.9,-5.3,5.3,3.4); b.finish(.014)
# Horizontal platform retaining faces beside the stairs.
b=Builder('Platform_Face_Stone','02_RetainingWalls')
for side in [-1,1]:
    for row in range(4):
        for i in range(3): b.box((side*(2.5+(i+.5)*.666),1.34,(row+.5)*.3),(.648,.20,.282),'wall')
b.finish(.012)

# ---- 03: exact original stair layout ----
b=Builder('Stairs_SixTreads','03_Stairs')
for k in range(6):
    y=-1.35+.45*(k+.5); top=.2*(k+1)
    b.box((0,y,top/2),(5,.45,top),'wall')
    b.box((0,y-.012,top-.006),(5.04,.43,.036),'trim')
    b.box((0,y-.225,top+.006),(5.05,.035,.022),'floor')
for side in [-1,1]:
    for k in range(6):
        top=.2*(k+1)+.15
        b.box((side*2.68,-1.35+.45*(k+.5),top/2),(.29,.45,top),'wall')
        b.box((side*2.68,-1.35+.45*(k+.5),top+.055),(.38,.45,.11),'trim')
b.finish(.009)

# ---- 04: torii, curved cap and stone feet ----
b=Builder('Torii_Vermilion','04_Torii')
for s in [-1,1]:
    b.cyl((s*1.6,-7.6,.18),(s*1.6,-7.6,3.36),.16,'red',.125,n=20)
    b.cyl((s*1.6,-7.6,.02),(s*1.6,-7.6,.23),.26,'trim',.22,n=8)
    b.cyl((s*1.6,-7.6,.22),(s*1.6,-7.6,.31),.185,'black',n=16)
b.box((0,-7.6,2.4),(3.95,.20,.21),'red')
b.box((0,-7.6,2.77),(.17,.21,.66),'red')
b.box((0,-7.6,2.87),(.40,.24,.36),'darkwood')
for i in range(18):
    x=-2.15+(i+.5)*4.3/18; z=3.45+.10*(abs(x)/2.15)**2
    b.box((x,-7.6,z),(4.3/18+.006,.38,.24),'red')
    b.box((x,-7.6,z+.16),(4.3/18+.008,.43,.09),'roofedge')
b.finish(.009)

# ---- 05: gatehouse, timber frame, doors and curved tile roof ----
b=Builder('Gate_StoneBase','05_Gate')
for row in range(2):
    for i in range(10): b.box((-3.3+(i+.5)*.66,8.0,1.2+(row+.5)*.15),(.642,2.5,.132),'wall')
for i in range(10): b.box((-3.3+(i+.5)*.66,8.0,1.53),(.647,2.55,.12),'trim')
b.finish(.015)
b=Builder('Gate_TimberFrame','05_Gate')
for x in [-3.02,-1.22,1.22,3.02]:
    for y in [7.18,8.82]:
        b.box((x,y,3.02),(.25,.25,2.94),'darkwood')
        b.box((x,y,1.66),(.34,.34,.20),'trim')
for y in [7.18,8.82]:
    for z in [1.73,3.38,4.02]: b.box((0,y,z),(6.35,.25,.20),'darkwood')
for x in [-3.02,3.02]:
    for z in [1.73,3.38,4.02]: b.box((x,8.0,z),(.22,1.8,.2),'darkwood')
b.finish(.012)
b=Builder('Gate_PlasterPanels','05_Gate')
for s in [-1,1]:
    for y in [7.25,8.75]: b.box((s*2.12,y,2.67),(1.52,.14,1.58),'plaster')
    b.box((s*3.0,8.0,2.67),(.12,1.42,1.58),'plaster')
b.finish(.007)
b=Builder('Gate_CedarDoors','05_Gate')
for s in [-1,1]:
    for i in range(8): b.box((s*(.065+(i+.5)*.135),8.08,2.58),(.125,.14,1.90),'wood')
    for z in [1.78,2.58,3.37]: b.box((s*.61,7.988,z),(1.16,.10,.085),'darkwood')
    for z in [1.93,3.2]:
        for x in [.15,.42,.70,.98]: b.ellipsoid((s*x,7.921,z),(.025,.012,.025),'black',n=8,rings=4)
    b.cyl((s*.15,7.89,2.54),(s*.15,7.89,2.67),.04,'black',n=10)
# Side timber lattice on front panels.
for s in [-1,1]:
    for i in range(5): b.box((s*(1.43+i*.33),7.151,2.64),(.035,.036,1.52),'wood')
    for z in [2.03,2.63,3.23]: b.box((s*2.12,7.14,z),(1.47,.045,.038),'wood')
b.finish(.005)
b=Builder('Gate_TiledRoof','05_Gate'); b.roof(0,8,7.0,3.45,4.02,.72); b.finish()
b=Builder('Gate_RidgeOrnaments','05_Gate')
for s in [-1,1]:
    b.ellipsoid((s*3.54,8,4.83),(.19,.18,.14),'roofedge')
    b.cyl((s*3.54,8,4.85),(s*3.70,8,5.02),.09,'roofedge',.035,n=10)
b.finish()

# ---- 06: stone lanterns, training posts and low rail ----
def lantern(b,x,y,z=0):
    b.box((x,y,z+.09),(.68,.68,.18),'trim')
    b.box((x,y,z+.21),(.52,.52,.10),'wall')
    b.cyl((x,y,z+.25),(x,y,z+.78),.13,'wall',.11,n=8)
    b.cyl((x,y,z+.75),(x,y,z+.87),.32,'trim',.28,n=8)
    b.box((x,y,z+.92),(.47,.47,.10),'trim')
    # Four corner posts leave a genuinely open light chamber.
    for sx in [-1,1]:
        for sy in [-1,1]: b.box((x+sx*.18,y+sy*.18,z+1.15),(.075,.075,.42),'wall')
    b.box((x,y,z+1.08),(.15,.15,.19),'gold')
    b.cyl((x,y,z+1.36),(x,y,z+1.43),.34,'trim',n=8)
    b.cyl((x,y,z+1.43),(x,y,z+1.70),.44,'trim',.16,n=4)
    b.cyl((x,y,z+1.70),(x,y,z+1.77),.15,'trim',.11,n=8)
    b.ellipsoid((x,y,z+1.83),(.09,.09,.115),'trim')
b=Builder('Stone_Lanterns','06_Props')
lantern(b,-2.9,-2.45); lantern(b,2.9,-2.45)
b.finish(.011)
b=Builder('Training_Makiwara','06_Props')
b.box((0,4.9,2.13),(.22,.22,1.86),'wood')
b.box((0,4.875,2.51),(.27,.09,.46),'rope')
for z in [2.31,2.38,2.65,2.72]: b.box((0,4.82,z),(.28,.028,.022),'bamboo')
for z in [1.92,2.18]:
    b.box((0,4.9,z),(.97,.12,.12),'wood')
    for s in [-1,1]: b.cyl((s*.34,4.9,1.24),(s*.34,4.9,z+.10),.055,'darkwood',n=10)
# Smaller practice posts along rear terrace.
for x in [-2.7,2.7]:
    b.cyl((x,6.1,1.2),(x,6.1,2.35),.105,'wood',n=12)
    b.box((x,6.1,2.02),(.75,.12,.11),'wood')
b.finish(.009)
b=Builder('Front_LowRails','06_Props')
for s in [-1,1]:
    for y in [-8.1,-7.1,-6.1,-5.1]:
        b.cyl((s*3.65,y,0),(s*3.65,y,.65),.065,'red',n=10)
    for z in [.30,.58]: b.cyl((s*3.65,-8.15,z),(s*3.65,-5.05,z),.048,'red',n=10)
b.finish()

# ---- 07: bamboo fencing with nodes and tied rails ----
for side in [-1,1]:
    b=Builder('BambooFence_'+('West' if side<0 else 'East'),'07_Bamboo')
    x=side*4.34
    for i in range(52):
        y=-8.15+i*.323; top=1.18 if y<-1.35 else 2.38; bottom=0 if y<-1.35 else 1.2
        b.cyl((x,y,bottom),(x,y,top),.032,'bamboo',n=8)
        for z in [bottom+.20, bottom+.56, bottom+.92,top-.03]:
            if z<top: b.cyl((x,y,z-.012),(x,y,z+.012),.038,'node',n=8)
    for zoff in [.36,.86]:
        # Fence rails are on the outer side, separated at the level change.
        for ya,yb,zbase in [(-8.2,-1.4,0),(-1.3,8.18,1.2)]:
            b.cyl((x+side*.055,ya,zbase+zoff),(x+side*.055,yb,zbase+zoff),.042,'bamboo',n=10)
    for y in [-8.1,-6.4,-4.7,-3,-1.4,.2,2,3.8,5.6,7.4]:
        bottom=0 if y<-1.35 else 1.2
        b.cyl((x+side*.04,y,bottom),(x+side*.04,y,bottom+1.02),.057,'bamboo',n=10)
        for zoff in [.36,.86]:
            b.cyl((x-side*.09,y,bottom+zoff),(x+side*.12,y,bottom+zoff),.068,'rope',n=8)
    b.finish()

# ---- 08: sculpted Japanese pines, branching and flattened foliage pads ----
def pine(b,x,y,z,scale=1,seed=0):
    def P(a,b,c): return (x+a*scale,y+b*scale,z+c*scale)
    pts=[P(0,0,0),P(.12,.02,.75),P(-.04,.10,1.42),P(.24,.06,2.12),P(.15,.02,2.8)]
    for i in range(len(pts)-1): b.cyl(pts[i],pts[i+1],(.19-i*.03)*scale,'bark',(.16-i*.03)*scale,n=12)
    pads=[(-.68,.03,1.20,.78),(.63,.13,1.63,.79),(-.55,.10,2.10,.73),(.46,-.02,2.56,.64),(.06,.04,2.90,.53)]
    for i,(px,py,pz,r) in enumerate(pads):
        start=P(.05,0,pz-.25); end=P(px,py,pz)
        b.cyl(start,end,.075*scale,'bark',.025*scale,n=10)
        b.ellipsoid(P(px,py,pz),(r*scale,r*.72*scale,.26*scale),'pine',n=16,rings=7,seed=seed+i)
        # Distinct overlapping tufts avoid a single smooth balloon silhouette.
        for j in range(5):
            a=2*math.pi*j/5+i*.4
            b.ellipsoid(P(px+math.cos(a)*r*.52,py+math.sin(a)*r*.39,pz+.09),(r*.46*scale,r*.34*scale,.18*scale),'pinelight' if j==0 else 'pine',n=10,rings=5,seed=seed+i*11+j)
    for i in range(5):
        a=i*2*math.pi/5
        b.cyl(P(0,0,.22),P(math.cos(a)*.44,math.sin(a)*.40,.025),.10*scale,'bark',.025*scale,n=9)
b=Builder('Pine_Courtyard_Northeast','08_Pines'); pine(b,3.60,6.85,1.2,1.08,11); b.finish()
b=Builder('Pine_Exterior_East','08_Pines'); pine(b,6.3,4.5,0,1.28,31); b.finish()
b=Builder('Pine_Exterior_West','08_Pines'); pine(b,-6.8,-.1,-.12,1.18,51); b.finish()

# ---- 09: inaccessible exterior ground, boulders and distant vegetation ----
b=Builder('Exterior_Ground','09_Exterior')
b.box((0,1,-.40),(44,42,.58),'earth')
# Gravel apron lies beneath the courtyard walls; outer scenery stays unreachable.
for s in [-1,1]: b.box((s*6.1,0,-.075),(1.0,18.7,.10),'gravel')
b.box((0,-9.8,-.075),(11.8,1.0,.10),'gravel')
b.finish()
b=Builder('Exterior_Rocks','09_Exterior')
spots=[(-5.9,-7.2,.45),(-6.3,-4.8,.6),(-6.0,2,.55),(-5.9,7.4,.55),(6.2,-5.5,.4),(6.5,1.8,.8),(6.1,7.8,.6),(-3.8,-10,.42),(4.0,-10,.55),(-8.5,8.5,1.2),(9,6,1.3)]
for i,(x,y,r) in enumerate(spots):
    b.ellipsoid((x,y,r*.24),(r*1.25,r,r*.7),'wall',n=9,rings=5,seed=100+i)
    if i<7: b.ellipsoid((x+r*.7,y+.15,.07),(r*.55,r*.44,r*.28),'trim',n=8,rings=4,seed=130+i)
b.finish()
b=Builder('Distant_Pine_Silhouettes','08_Pines')
for i,(x,y,sc) in enumerate([(-10,-5,1.65),(-9,7,1.5),(9,-2,1.5),(10,9,1.8),(-4,13,1.65),(5,14,1.5)]): pine(b,x,y,-.1,sc,170+i*20)
b.finish()

# ---- Preview studio (not exported) ----
world=bpy.data.worlds.new('Dojo Preview World'); world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.48,.61,.76,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.65
scene.world=world

def area(name,loc,power,size,color):
    data=bpy.data.lights.new(name,'AREA'); data.energy=power; data.shape='DISK'; data.size=size; data.color=color
    o=bpy.data.objects.new(name,data); STUDIO.objects.link(o); o.location=loc
    o.rotation_euler=(Vector((0,0,1))-o.location).to_track_quat('-Z','Y').to_euler()
area('Key_Softbox',(0,-7,13),2100,8,(1.0,.88,.68))
area('Fill_Sky',(-7,2,9),1450,9,(.65,.80,1))
area('Rim_Sun',(6,8,12),1800,7,(1,.92,.78))

def camera(name,loc,target,ortho):
    d=bpy.data.cameras.new(name); o=bpy.data.objects.new(name,d); STUDIO.objects.link(o); o.location=loc
    o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler(); d.type='ORTHO'; d.ortho_scale=ortho; d.lens=45
    return o
cameras=[('Overview',camera('CAM_Overview',(15,-19,19),(0,0,1),24)),('Front',camera('CAM_PlayerView',(7,-13,6.4),(0,2,1.8),17)),('GateDetail',camera('CAM_GateDetail',(7,-3,7),(0,6.6,2.8),11))]
scene.camera=cameras[0][1]
scene.render.engine='CYCLES'; scene.cycles.samples=32; scene.cycles.use_denoising=True
scene.render.resolution_x=1440; scene.render.resolution_y=1080; scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
# Save only the model plus the explicitly separated preview studio.
bpy.context.view_layer.objects.active=None
for o in bpy.context.selected_objects: o.select_set(False)
blend=OUT/'Dojo_Refined_v03.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
pre=OUT/'previews_v03'; pre.mkdir(exist_ok=True)
for name,cam in cameras:
    scene.camera=cam; scene.render.filepath=str(pre/(name+'.png')); bpy.ops.render.render(write_still=True)
scene.camera=cameras[0][1]
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
stats={'blend':str(blend),'mesh_objects':sum(o.type=='MESH' for o in COL.all_objects),'vertices':sum(len(o.data.vertices) for o in COL.all_objects if o.type=='MESH'),'polygons':sum(len(o.data.polygons) for o in COL.all_objects if o.type=='MESH'),'materials':[m.name for m in MATS]}
print('KIMI_DOJO_BUILD='+json.dumps(stats,ensure_ascii=False))
