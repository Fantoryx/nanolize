"""The hall's roof, in metres. Installed once per assembly, no render hooks.

The glazing grid is set out on the underside of the low roof.
X increases along a row, Y runs away from the main camera. One layer of
glass in each light, its edges buried in putty. PANES is indexed [y][x].
Build order follows the parts list at the end. Keep the light path single
through each pane. The packed atlas holds visible density in RGB and direct
transmission, relative to each pane’s measured value, in alpha.
In S6 the high point of the save reads against the renewed gutter sheets
to the west of the opening. Keep that run quiet at local 164 to 188.

Check haze volume normals when adding atmospheric scattering.
"""
from math import pi, cos, sin, ceil, tan, radians
from pathlib import Path
import os
import random
import numpy as np
import bpy
from mathutils import Vector, Quaternion
import base as B

# Set-out, in metres. F and A are the near and far sills of the opening.
W, BACK, FAR = B.XW, B.BACK, B.FAR
LOW, HIGH = B.ROOF_Z, B.HIGH_Z
RISE0, RISE1 = B.HIGH_Y
L, R, F, A = B.SKYLIGHT
NX, NY = B.GRID
STEP = B.PANE
X, Y, Z = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))

# Local seeds. No build-order dependence on the other packages.
SEED = 711043
SHEET_SEED = SEED + 201
MILL_SEED = SEED + 223
OXIDE_SEED = SEED + 314
WATER_SEED = SEED + 319
CORD_SEED = SEED + 381

# Deck, two rows of old soot, four trusses and their wind bracing.
SOOT = (F+1.79, F+4.69)
CASSETTE_M = 1.165
FLUTES = 3
REPAINTED = 2  # last two sheets at the repaired west gutter
WEST_RAILS = (-12.91, -9.11, -5.19, -1.34, -.055)
SPANS = ((BACK+4.1,LOW), (RISE0+.25,HIGH), (RISE1-.25,HIGH), (A+.12,LOW))
BRACES = 18
TIE_DROPS = (.198, .276)
BAY = B.PIERS[1] - B.PIERS[0]
HEADER_TOP = B.HEADER[2] + B.HEADER_SIZE[2]/2
PLATE = .012
TRUSS_D = 1.44
BEARING_X = 2*BAY
PANEL_NODES = tuple(max(-W+.195,min(W-.195,k*BAY/4)) for k in range(-10,11))
CLAMPS = (-1.25*BAY, .75*BAY, 1.75*BAY)

# Per-pane atlas. The square mineral sample is assumed to cover half a metre.
TEXELS = 256
SCALE_M = .50
BITE = .016
GLASS_W = STEP - 2*BITE
GLASS_Z = LOW + .0106
# Radius of the sun disc projected to the roof from a floor meter, along
# its long axis. Round up to cm and allow 20 mm for the width of the meter.
SUN_Z = Vector(B.SUN_TO).normalized().z
METER_RADIUS = .02 + .01*ceil(100*GLASS_Z*tan(radians(B.SUN_ANGLE/2))/SUN_Z**2)
WIRE_PITCH = .026
METAL_TEXELS = 1024
# Zero-based (i,j) for pane i along X, j along Y. Pane centres are
# surveyed. Do not move the bars or replace the PANES table to dress a shot.
DARK = {(1,0), (8,0), (6,1), (0,4), (2,4), (0,5), (1,5), (5,5), (7,5)}
ROLLER_X = {(0,5), (8,0), (2,4), (6,1)}
LIFTED = {(0,4):(.95,.015,.257), (1,0):(.01,.14,.178), (5,5):(.89,1.09,.269)}
FRESH = {(1,1), (2,2), (5,3), (7,3)}
WIRED = {(0,1), (0,2), (1,2), (2,1), (2,3), (6,2)}
POOL = {(0,2), (1,4), (3,1), (3,3), (6,4), (7,1)}
FRACTURE_ORIGINS = {(2,3):(.30,.62,.14), (6,2):(.74,.34,.25)}

# Glazing bars, expansion joints, flashing, catch channels and slipped cap.
LOAD_BARS = (0, 3, 5, 7, NX)
PRIMARY_HALF = .041
TEE_HALF = .0285
SPLICES = ((3,2.05), (5,4.31), (7,3.72))
CAULK_RUNS = 3   # lengths per side
CHANNEL_FALL = .038
DROP_R = .036
ELBOW_R = .105
STRIP = (5, NY-.16)
CAP_LENGTH = 1.125

# Abandoned court lighting. The rigging tuples give drop, yaw, pitch, roll.
TROUGHS = ((-7.88,6.48), (-4.08,6.48), (-4.28,-6.35), (4.62,-6.35))
RIGGING = ((1.254,-.011,.012,.021), (1.586,.035,-.049,-.066),
           (1.283,.007,.009,.003), (1.318,-.016,-.006,.002))
OPEN_TROUGH = 1
CLIP_SAG = (.039, .054, .031, .072)
LOOP_SAG = (.490, .285)


def colour(hex_code):
    return tuple((int(hex_code[i:i+2],16)/255.)**2.2 for i in (0,2,4))+(1.,)


def paint(name, col, rough=.61, metal=.16):
    mat=bpy.data.materials.new('ROOF_'+name)
    mat.diffuse_color=colour(col)
    mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=mat.diffuse_color
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    return mat


def steel_photo(asset,label):
    # Use colour only at this distance. A 1.5 m patch subtends about
    # 200 pixels here. Derive corrosion relief and gloss locally.
    import assets
    path=assets.path(asset,'color')
    im=bpy.data.images.load(path,check_existing=False)
    im.name='ROOF_'+label
    im.colorspace_settings.name='sRGB'
    # An original 4K plate averages many texels per pixel in this shot.
    # Filter in memory and pack as part of this scene.
    if min(im.size)>METAL_TEXELS:
        im.scale(METAL_TEXELS,METAL_TEXELS)
        im.pack()
    return im


class Surface:
    """Shader wiring for the lining, weathered enamel and exposed steel."""
    def __init__(self,mat):
        self.mat=mat
        tree=mat.node_tree
        self.nodes=tree.nodes
        self.link=tree.links.new
        self.bs=self.nodes.get('Principled BSDF')
        self.bs.location=1050,100
        self.nodes.get('Material Output').location=1410,100
        geo=self.node('NewGeometry',-1410,390,'Hall space')
        self.loc=geo.outputs['Position']
        self.variation=geo.outputs['Random Per Island']

    def node(self,kind,x,y,label=''):
        n=self.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        n.label=label
        return n

    def connect(self,a,socket):
        if isinstance(a,bpy.types.NodeSocket):self.link(a,socket)
        else:socket.default_value=a

    def op(self,kind,op,a,b,x,y):
        n=self.node(kind,x,y)
        n.operation=op
        self.connect(a,n.inputs[0])
        if b is not None:self.connect(b,n.inputs[1])
        return n.outputs[0]

    def num(self,op,a,b,x,y):
        return self.op('Math',op,a,b,x,y)

    def vec(self,op,a,b,x,y):
        return self.op('VectorMath',op,a,b,x,y)

    def mix(self,a,b,f,x,y,mode='MIX'):
        n=self.node('MixRGB',x,y)
        n.blend_type=mode
        for i,v in enumerate((f,a,b)):self.connect(v,n.inputs[i])
        return n.outputs[0]

    def range(self,a,lo,hi,u,v,x,y):
        n=self.node('MapRange',x,y)
        n.clamp=True
        for i,h in enumerate((a,lo,hi,u,v)):self.connect(h,n.inputs[i])
        return n.outputs[0]

    def noise(self,p,scale,detail,x,y,label):
        n=self.node('TexNoise',x,y,label)
        self.link(p,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.59
        return n

    def soot(self,p,smoke):
        # The disused light rails trapped warm dust along two cross purlins.
        coord=self.node('SeparateXYZ',-740,-470,'Distance to rib')
        self.link(p,coord.inputs[0])
        a,b=[self.num('SUBTRACT',coord.outputs[1],y,-565,-440-160*k)
             for k,y in enumerate(SOOT)]
        a=self.num('ABSOLUTE',a,None,-395,-440)
        b=self.num('ABSOLUTE',b,None,-395,-600)
        d=self.num('MINIMUM',a,b,-230,-440)
        d=self.num('MAXIMUM',d,coord.outputs[0],-60,-440)
        w=self.range(smoke,.23,.8,.21,.86,-226,-920)
        return self.range(d,.07,w,.32,1.,138,-447)

    def make(self,image=None,sooted=False,tile=1.5):
        p=self.loc
        wear=self.noise(p,1.62,4.4,-1170,30,'Mill scale and water marks')
        grit=self.noise(p,39,2.6,-1170,-390,'Pitted paint')
        offset=self.vec('MULTIPLY',self.variation,(7.134,3.937,1.205),-1160,540)
        q=self.vec('ADD',p,offset,-955,540)
        bend=self.vec('MULTIPLY',wear.outputs['Color'],(.216,.142,.129),-962,60)
        q=self.vec('ADD',q,bend,-741,430)
        tone=self.mat.diffuse_color[:]
        patina=wear.outputs[0]
        height=grit.outputs[0]
        if image:
            coords=self.vec('MULTIPLY',q,(1/tile,)*3,-564,440)
            tex=self.node('TexImage',-366,475,'Paint losses')
            tex.image=image
            tex.projection='BOX'
            tex.projection_blend=.18
            self.link(coords,tex.inputs[0])
            if sooted:
                # The last coat is weathered through in islands on the lining.
                damage=self.mix(patina,self.variation,.23,-404,767)
                thin=self.range(damage,.31,.727,.043,.65,-78,741)
                zinc=self.mix((.69,.73,.727,1.),tex.outputs[0],1.,-41,496,'MULTIPLY')
                col=self.mix(tone,zinc,thin,161,515)
            else:
                col=self.mix(tone,tex.outputs[0],1.,-44,492,'MULTIPLY')
                erosion=self.range(patina,.28,.66,.12,.94,-77,731)
                col=self.mix(colour('4C5250'),col,erosion,149,499)
            height=self.mix(tex.outputs[0],height,.49,270,-66)
        else:
            col=tone
        delta=self.mix(patina,self.variation,.31,155,179)
        pat=self.range(delta,.17,.874,.43,1.44,364,182)
        col=self.mix(col,pat,1.,563,339,'MULTIPLY')
        if sooted:
            soot=self.soot(p,patina)
            col=self.mix(col,soot,1.,779,329,'MULTIPLY')
        self.link(col,self.bs.inputs['Base Color'])
        rough=self.bs.inputs['Roughness']
        r=rough.default_value
        self.link(self.range(delta,.27,.76,min(r+.22,.95),r-.16,568,61),rough)
        bump=self.node('Bump',759,-227,'Fine corrosion')
        self.link(height,bump.inputs['Height'])
        bump.inputs['Strength'].default_value=.32
        bump.inputs['Distance'].default_value=.0028
        self.link(bump.outputs[0],self.bs.inputs['Normal'])


def spent_lamp(mat,glass):
    """Chalky enamel. On the tube, an uneven collar of cathode deposits."""
    s=Surface(mat)
    loc=s.node('TexCoord',-1035,518,'Lamp axes').outputs['Object']
    split=s.node('SeparateXYZ',-832,518,'Lamp axes')
    s.link(loc,split.inputs[0])
    dust=s.noise(loc,13.,4.,-821,100,'Dust under the open guard')
    a=s.num('ABSOLUTE',split.outputs[0],None,-620,498)
    burn=s.range(dust.outputs[0],.21,.75,-.038,.046,-610,99)
    x=s.num('ADD',a,burn,-412,450)
    if glass:
        # The two electrodes have blackened differently.
        dirty=s.range(split.outputs[0],-.55,.42,.011,-.028,-436,76)
        x=s.num('ADD',x,dirty,-242,464)
        warm=s.range(x,.437,.577,0.,1.,-16,519)
        dark=s.range(x,.523,.621,0.,1.,-13,207)
    else:
        warm=s.range(x,.239,.589,0.,.73,-128,490)
        dark=s.range(x,.580,.692,0.,.54,-141,186)
    pigment=s.mix(mat.diffuse_color[:],colour('958163'),warm,234,473)
    pigment=s.mix(pigment,colour('423935'),dark,442,422)
    dirt=s.range(dust.outputs[0],.23,.71,.59,1.12,33,-141)
    pigment=s.mix(pigment,dirt,1.,690,279,'MULTIPLY')
    s.link(pigment,s.bs.inputs['Base Color'])
    if glass:
        s.bs.inputs['Coat Weight'].default_value=.33
        s.bs.inputs['Coat Roughness'].default_value=.17
    else:
        scratch=s.noise(loc,74.,2.,-827,-261,'Blistered paint')
        p=s.node('Bump',401,-173,'Pitted enamel')
        p.inputs['Distance'].default_value=.0014
        p.inputs['Strength'].default_value=.27
        s.link(scratch.outputs[0],p.inputs['Height'])
        s.link(p.outputs[0],s.bs.inputs['Normal'])


def materials():
    m=dict(deck=paint('Lining','4B4C43',.77,.11),
           infill=paint('Apron renewal','434742',.70,.17),
           steel=paint('Iron','919E9B',.58,.27),
           edge=paint('Rolled lip','676654',.45,.45),
           black=paint('Pitch','252725',.86,.01),rust=paint('Oxide','774536',.81,.02),
           zinc=paint('Galvanised','797C75',.43,.65),cord=paint('Chalked rubber','524E47',.57,.02),
           tarnish=paint('Dried oxide','59392A',.91,.03),ochre=paint('Rust core','A96235',.74,.04),
           bulb=paint('Spent T12','A8A697',.32,.03),
           bowl=paint('Reflector','878774',.50,.09),
           tin=paint('Enamel','797668',.56,.08),milk=paint('Old opal','AAA288',.63,.02))
    spent_lamp(m['bulb'],True)
    spent_lamp(m['bowl'],False)
    photo=steel_photo('acg_paintedmetal014','Old galvanised sheet')
    undercoat=steel_photo('rusty_metal_04','Deck substrate')
    Surface(m['steel']).make(image=photo)
    Surface(m['deck']).make(image=undercoat,sooted=True,tile=2.0)
    Surface(m['infill']).make()
    for key in ('edge','tin','rust','milk','zinc'):
        Surface(m[key]).make()
    return m


class Batch:
    """One rigid assembly, several finishes. All dimensions are full size."""
    def __init__(self,name):
        self.name='ROOF_'+name
        self.verts=[]
        self.faces=[]
        self.indices=[]
        self.rounded=[]
        self.mats=[]

    def add(self,verts,faces,mat):
        if mat not in self.mats: self.mats.append(mat)
        n=len(self.verts)
        self.verts.extend(verts)
        self.faces.extend([tuple(n+i for i in face) for face in faces])
        self.indices.extend([self.mats.index(mat)]*(len(self.faces)-len(self.indices)))

    def box(self,p,size,mat,q=None):
        a,b,c=(v*.5 for v in size)
        points=[Vector((u,v,w)) for w in (-c,c) for u,v in ((-a,-b),(a,-b),(a,b),(-a,b))]
        p=Vector(p)
        self.add([(p+v if q is None else p+q@v) for v in points],
                 [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)

    def bar(self,a,b,w,d,mat):
        a,b=Vector(a),Vector(b)
        self.box(.5*(a+b),(w,d,(b-a).length),mat,(b-a).to_track_quat('Z','Y'))

    def rod(self,a,b,r,mat,n=8):
        """Round the longer barrels. Keep the pressed caps and nuts flat."""
        a,b=Vector(a),Vector(b)
        q=(b-a).to_track_quat('Z','Y')
        ring=[q@(X*(r*cos(i*2*pi/n))+Y*(r*sin(i*2*pi/n))) for i in range(n)]
        if n>=10:self.rounded.extend(range(len(self.faces),len(self.faces)+n))
        self.add([p+v for p in (a,b) for v in ring],
                 [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
                 +[tuple(reversed(range(n))),tuple(range(n,2*n))],mat)

    def sweep(self,rings,mat):
        """Roll a profile along a bent centreline. Ring normals face forward."""
        n=len(rings[0])
        faces=[tuple(reversed(range(n))),tuple(range((len(rings)-1)*n,len(rings)*n))]
        for i in range(len(rings)-1):
            for j in range(n):
                a=i*n+j
                b=i*n+(j+1)%n
                faces.append((a,b,b+n,a+n))
        self.add([pt for ring in rings for pt in ring],faces,mat)

    def profile(self,p,axis,length,section,mat):
        """Extrude a horizontal rolled section. Cross section is (across, up)."""
        p=Vector(p)
        side=Z.cross(axis)
        verts=[p+axis*t+side*x+Z*z for t in (0,length) for x,z in section]
        n=len(section)
        ring=list(range(n))
        if sum(section[i][0]*section[(i+1)%n][1]-section[(i+1)%n][0]*section[i][1] for i in range(n))<0:
            ring.reverse()
        faces=[tuple(reversed(ring)),tuple(i+n for i in ring)]
        faces.extend((k,l,l+n,k+n) for k,l in zip(ring,ring[1:]+ring[:1]))
        self.add(verts,faces,mat)

    def bolt(self,p,normal,r,mat,washer=None):
        # Head size is its circumscribed radius. Sink the shank into the seam.
        p=Vector(p)
        if washer:
            self.rod(p-normal*r*.1,p+normal*r*.22,r*1.33,washer,10)
        self.rod(p-normal*r*.05,p+normal*r*.76,r,mat,6)

    def link(self,bevel=0):
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.verts,[],self.faces)
        for m in self.mats:mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',self.indices)
        if self.rounded:
            smooth=np.zeros(len(self.faces),np.bool_)
            smooth[self.rounded]=True
            mesh.polygons.foreach_set('use_smooth',smooth)
        mesh.update()
        ob=bpy.data.objects.new(self.name,mesh)
        B.collection('ROOF').objects.link(ob)
        if bevel:
            mod=ob.modifiers.new('ROOF_Rolled edges','BEVEL')
            mod.width=bevel
            mod.segments=1
            mod.harden_normals=True
        return ob


# Half-century-old ribbed lining. Keep the undersides at the two specified
# heights. A continuous waterproof layer above also seals the folded joints.
def roll_pan(lining,section,x,y0,y1,z,pitch,material,rng):
    """Thin folded sheet. The broad pans oil-can between the fixing rows.

    Keep the bearing lines and roof datum fixed. The unbroken membrane
    above overlaps the tops of all the receding folds.
    """
    sec=[]
    for i,(u,w) in enumerate(section):
        if i and w==0 and section[i-1][1]==0:
            a=section[i-1][0]
            for t in (.23,.45,.72):
                sec.append((a+(u-a)*t,0.,sin(pi*t)))
        sec.append((u,w,0.))
    supports=[y0,*SOOT,y1]
    # Mild random set in each flute, stretching toward the next support.
    set_mm=[rng.uniform(.3,3.3) for k in range(FLUTES)]
    twist=[rng.uniform(.29,.85) for k in range(FLUTES)]
    rings=[]
    for start,end in zip(supports,supports[1:]):
        depth=[rng.uniform(-1.4,6.3) for k in range(FLUTES)]
        for t in ([0] if start==y0 else [])+[.22,.54,.79,1.]:
            ring=[]
            for u,w,factor in sec:
                k=min(FLUTES-1,int(u*FLUTES/pitch))
                v=twist[k]*sin(2*pi*(t+u/pitch))
                bow=set_mm[k]+sin(pi*t)*(v+depth[k])
                ring.append((x-u,start+(end-start)*t,z+w+factor*.001*max(bow,0.)))
            rings.append(ring)
    lining.sweep(rings,material)


def stitch_pans(b,m,x,z,pitch,rng):
    """Worn pan screws. Two are held by newer oversized ferrules."""
    for row,y in enumerate(SOOT):
        y+=.135 if row else -.134
        for groove in (0,FLUTES-1):
            xx=x-(groove+.21)*pitch/FLUTES
            if xx>-.39:continue
            # Outside the rail flange so the washers remain just visible.
            pt=Vector((xx,y+rng.uniform(-.014,.01),z))
            replacement= (-7.34<xx<-6.15 and row==0)
            if replacement:
                b.rod(pt+.009*Z,pt-.002*Z,.037,m['steel'],12)
            else:
                b.rod(pt+.008*Z,pt-.002*Z,.022,m['black'],10)
            b.bolt(pt-.002*Z,-Z,.013,m['edge'] if replacement else m['steel'])


def roof_deck(m):
    lid=Batch('Deck')
    joints=Batch('Perimeter closures')
    rng=random.Random(SHEET_SEED)
    mill=random.Random(MILL_SEED)
    rivet=Batch('Pan stitches')
    def skin(idx,x0,x1,y0,y1,z):
        lining=Batch('Sheeting_%d'%idx)
        lid.box(((x0+x1)/2,(y0+y1)/2,z+.131),(x1-x0,y1-y0,.182),m['deck'])
        count=max(1,round((x1-x0)/CASSETTE_M))
        pitch=(x1-x0)/count
        for i in range(count):
            sec=[(.0,.042),(.0,.023),(.006,.023),(.011,.009),(.026,.009),(.032,0)]
            # Broad flat pans between the folds, with a double return on the
            # standing seam. Deliberately more subdued than the painted steel.
            for k in range(1,FLUTES):
                c=pitch*k/FLUTES
                sec.extend([(c-.039,0),(c-.031,.003),(c-.017,.028),
                            (c-.014,.030),(c+.014,.030),(c+.017,.028),
                            (c+.031,.003),(c+.039,0)])
            sec.extend([(pitch-.027,0),(pitch-.022,.004),(pitch-.017,.018),
                        (pitch-.006,.018),(pitch-.006,.023),(pitch,.023),(pitch,.042)])
            off=rng.uniform(0,.002)
            x=x1-pitch*i
            if idx in (3,4):
                repainted=(idx==3 and i<REPAINTED)
                finish=m['infill'] if repainted else m['deck']
                roll_pan(lining,sec,x,y0,y1,z+off,pitch,finish,mill)
                if idx==3:stitch_pans(rivet,m,x,z+off,pitch,mill)
            else:
                lining.profile((x,y0,z+off),Y,y1-y0,sec,m['deck'])
        lining.link()
        for y in (y0+.005,y1-.005):
            joints.box(((x0+x1)/2,y,z+.021),(x1-x0,.010,.048),m['black'])
    skin(0,-W,W,BACK,RISE0,LOW)
    skin(1,-W,W,RISE0,RISE1,HIGH)
    skin(2,-W,W,RISE1,F,LOW)
    skin(3,-W,L,F,A,LOW)
    skin(4,R,W,F,A,LOW)
    skin(5,-W,W,A,FAR,LOW)
    for x in (L-.012,R+.012):
        joints.box((x,(F+A)/2,LOW+.021),(.023,A-F,.047),m['steel'])
    # Close off the ends of the sheet corrugations. The opaque perimeter
    # laps the upper face of the hall at every change of height.
    for side in (-1,1):
        for y0,y1,z in ((BACK,RISE0,LOW),(RISE0,RISE1,HIGH),(RISE1,FAR,LOW)):
            joints.box((side*(W-.026),(y0+y1)/2,z+.005),(.052,y1-y0,.112),m['steel'])
    lid.link()
    joints.link()
    rivet.link()
    for j,y in enumerate((RISE0,RISE1)):
        b=Batch('Upstand_%d'%j)
        s=1-2*j
        h=HIGH-LOW
        b.box((0,y+s*.044,(HIGH+LOW)/2+.02),(2*W,.088,h+.04),m['deck'])
        b.box((0,y+s*.115,LOW+.041),(2*W,.064,.112),m['steel'])
        b.box((0,y+s*.115,HIGH-.042),(2*W,.064,.131),m['steel'])
        # Pressed rib cappings in the shadow of the raised girders.
        for k in range(-11,12):
            x=k*STEP
            b.box((x,y+s*.093,(HIGH+LOW)/2),(.062,.032,h-.144),m['steel'])
            b.box((x-.021,y+s*.112,(HIGH+LOW)/2),(.012,.007,h-.149),m['edge'])
        b.link(.002)
    purlins(m)


def purlins(m):
    # Supporting infill around the open well. Longitudinal angles span
    # between the transverse steel. The western purlins are the old lamp row.
    p=Batch('Purlins')
    sec=[(-.068,.004),(-.068,-.012),(-.015,-.012),(-.009,-.021),
         (-.009,-.117),(-.016,-.124),(-.068,-.124),(-.068,-.14),
         (.068,-.14),(.068,-.124),(.016,-.124),(.009,-.117),(.009,-.021),
         (.015,-.012),(.068,-.012),(.068,.004)]
    rails=WEST_RAILS
    for x in (*rails,R+.96):
        p.profile((x,RISE1+.098,LOW+.002),Y,A-RISE1-.098,sec,m['steel'])
    # Cope the ends to the continuous beams to prevent coincident flanges.
    for y in SOOT:
        for x0,x1 in zip((-W-.068,*rails),rails):
            p.profile((x0+.068,y,LOW+.003),X,x1-x0-.136,sec,m['steel'])
            for x,s in ((x0,1),(x1,-1)):
                if x<-W:continue
                p.box((x+s*.039,y,LOW-.069),(.071,.020,.099),m['steel'])
                p.box((x+s*.087,y,LOW-.142),(.174,.107,.011),m['edge'])
                p.bolt((x+s*.114,y,LOW-.148),-Z,.014,m['edge'])
    for y in (BACK+.16,RISE0-.16,RISE1+.03,FAR-.13):
        p.profile((-W,y,LOW),X,2*W,sec,m['steel'])
    for y in (BACK+1.96,BACK+6.14,BACK+8.16,RISE0-1.85):
        p.profile((-W,y,LOW),X,2*W,sec,m['steel'])
    # Shallow steelwork on the high deck stays over the exclusion volume.
    for x in (-12.1,-8.55,-5.13,-1.71,1.71,5.13,8.55,12.1):
        p.profile((x,RISE0+.111,HIGH),Y,RISE1-RISE0-.222,sec,m['steel'])
    p.link()


# Each light covers about 90-205 pixels at delivery. Bake sediment once at
# 4.6 mm per texel instead of evaluating noise for every ray through the roof.
def mineral_fallback():
    """Small dried drops with broken, crusted rims. Same 0.5 m scale as source."""
    rng=np.random.default_rng(WATER_SEED)
    n=384
    out=np.zeros((n,n),np.float32)
    for _ in range(390):
        x,y=rng.integers(0,n,2)
        d=int(2+rng.exponential(2.9))
        u,v=np.mgrid[-d:d+1,-d:d+1]
        r=np.sqrt((u*rng.uniform(.8,1.7))**2+v*v)/d
        stain=np.clip(1.-r,0,1)*.45+.5*np.exp(-((r-.78)/.13)**2)
        out[(y+v)%n,(x+u)%n]+=stain*rng.uniform(.24,.9)
    return np.clip(out,0,1)


def mineral_source(item):
    """Box-filter the library opacity map for a 4K wide shot."""
    import assets
    im=bpy.data.images.load(assets.path(item,'opacity'),check_existing=False)
    try:
        im.name='ROOF_Dried minerals'
        im.colorspace_settings.name='Non-Color'
        w,h=im.size
        a=np.empty(w*h*4,np.float32)
        im.pixels.foreach_get(a)
        # Keep a moderately oversampled master for the oblique lookups.
        return a.reshape(h//4,4,w//4,4,4)[:,:,:,:,0].mean((1,3))
    finally:
        bpy.data.images.remove(im)


def minerals():
    receipt=Path(os.environ['FILM_ROOT'])/'assets/supply/ROOF.json'
    if receipt.exists() and os.environ.get('C2V_ASSETS_ALLOWED')=='1':
        import supplied
        return supplied.take('ROOF',mineral_source,mineral_fallback)
    return mineral_fallback()


def mottling(rng,width,height=None):
    """A coarse lattice with cubic interpolation in both directions."""
    height=height or width
    def samples(n):
        l=np.arange(TEXELS,dtype=np.float32)*n/TEXELS
        i=l.astype(np.int32)
        l%=1
        return i,l*l*(3-2*l)
    ix,wx=samples(width)
    iy,wy=samples(height)
    g=rng.standard_normal((height+1,width+1),dtype=np.float32)
    g=g[:,ix]*(1-wx)+g[:,ix+1]*wx
    return g[iy,:]*(1-wy[:,None])+g[iy+1,:]*wy[:,None]


def wired(u,v,patch,rng):
    """Galvanised reinforcement inside the older safety panes.

    About 0.8 mm wire. Integrate over a texture sample to avoid drawing
    an impossibly black, aliasing line at the far end of the hall.
    """
    pitch=WIRE_PITCH
    spread=1.24*GLASS_W/TEXELS
    def run(x):
        distance=np.abs((x+rng.random()*pitch)%pitch-.5*pitch)
        return np.exp(-(distance/spread)**2)
    yaw=rng.uniform(-.018,.018)
    muslin=run(u+yaw*v+.0011*patch)+run(v-yaw*u+.0007*patch)
    return 1.-.095*muslin


def blackout(sheet,cell,u,v,drip,patch,cloud,grain,rng):
    """A brush lap in the old wash. Irregular bare edges erode first."""
    if cell in ROLLER_X:
        # A few replacement coatings went on across the roof.
        drag,run=drip.T,u
        cross=v
        tint=(.849,.878,.855)
    else:
        drag,run=drip,v
        cross=u
        tint=(.67,.83,.89)
    sheet*=np.array(tint,np.float32)
    lap=rng.uniform(.135,.21)
    d=(cross+.009*patch+.004*cloud+run*rng.uniform(-.023,.036))%lap
    stroke=1.-.22*np.clip((.021-d)*133.,0,1)
    stroke+=.066*drag
    sheet*=stroke[:,:,None]
    if cell in LIFTED:
        # One zone of lifted paint. The centre is still coated.
        a,b,radius=LIFTED[cell]
        depth=radius-((u-a)**2+.9*(v-b)**2)**.5
        wash=depth+.064*patch+.057*cloud+.031*grain+.022*drag
        peeled=np.clip(wash*32.,0,1)
        skin=np.exp(-(wash/.022)**2)
        sheet*=1.-skin[:,:,None]*.33
        sheet+=(.109+.041*cloud[:,:,None])*peeled[:,:,None]
    return sheet


def wipe(u,v,rng,drip,grain):
    """Circular cleaning swaths on the recently bedded lights."""
    a=rng.choice([-.24,GLASS_W+.21])
    b=rng.uniform(.25,.85)
    dist=np.sqrt((u-a)**2+(v-b)**2)+.0023*grain
    radius=rng.uniform(.556,.996)
    haze=np.exp(-((dist-radius)/.133)**2)
    border=np.exp(-((dist-radius-.122)/.019)**2)
    fibre=np.clip(.62+.34*drip+.15*grain,0,1)
    return fibre*(.081*haze-.257*border)


def opal(i,j,t,source):
    """Local transmittance of the ground glass as seen from below.

    Runoff collects at the base of each light. Gaskets trap soot,
    well rinsed strips sit alongside them. A blocked rebate holds a shallow
    pool with a jagged drying line. Some of the old blackout wash remains.
    """
    rng=np.random.default_rng(SEED+317*i+233*j)
    dark=(i,j) in DARK
    new=(i,j) in FRESH
    pooled=(i,j) in POOL
    age=.43 if new else rng.uniform(.76,1.25)
    def noise(n,h=None):return mottling(rng,n,h)
    def clip(x):return x.clip(0,1)
    x=(np.arange(TEXELS,dtype=np.float32)+.5)*(GLASS_W/TEXELS)
    u=x[None,:]
    v=x[:,None]
    cloud=.51*noise(5)+.33*noise(10)+.25*noise(23)+.12*noise(61)+.061*noise(127)
    patch=noise(4,3)
    drip=.6*noise(31,4)+.23*noise(82,6)+.12*noise(175,12)
    grain=noise(155)
    grit=rng.standard_normal(cloud.shape,dtype=np.float32)
    # Rain spots in physical units. Cropped, turned and offset separately.
    w,h=source.shape
    theta=rng.uniform(-pi,pi)
    stain=source[((u*sin(theta)+v*cos(theta)+rng.random()+.032*cloud)
                  *(h/SCALE_M)).astype(int)%h,
                 ((u*cos(theta)-v*sin(theta)+rng.random()+.025*patch)
                  *(w/SCALE_M)).astype(int)%w]
    # Old glass is never quite homogeneous. A few failed painted lights
    # have vertical brush marks, others are simply fogged with deposits.
    load=age*(.24*cloud+.104*patch+.042*drip+.045*grain+.032*grit-.32*stain)
    load-=age*.15*clip((-cloud-.51+.26*patch)*3)
    if dark:
        load+=.164*(drip.T if (i,j) in ROLLER_X else drip)+.21*patch
    mx=np.minimum(u,GLASS_W-u)
    my=np.minimum(v,GLASS_W-v)
    dist=np.minimum(mx,my)-.011
    # Gasket shadows, broken grey deposits then a thin, bright swept margin.
    scale=rng.uniform(.75,1.5)
    edge=clip(1-(dist+.027*cloud+.009*grain)/(.103*scale))
    load-=edge*(.40+.08*grain)*age
    margin=clip(1-np.abs(dist-.046*scale+.011*cloud+.003*grain)/.019)
    if pooled:
        height=rng.uniform(.16,.31)
        depth=height*(1-.68*u if i%2 else .23+.68*u)
        tide=v-depth+.033*cloud+.032*patch+.008*drip+.004*grain
        pond=clip(-tide*59)
        salt=np.exp(-(tide/.012)**2)
        load-=.43*pond+.37*salt
        load-=.18*clip(-drip*1.7)*pond
        load+=.16*np.exp(-((tide-.024)/.016)**2)
    # Washout through thin spots in the old coating. No emission anywhere.
    clear=clip(t*np.maximum(.113,1+load))
    clear+=margin*(.048+.21*(1-t))*clip(.30+.63*cloud+.51*patch+.13*drip)*age
    clear+=clip((-patch+cloud-1.26)*1.65)*(.076 if dark else .021)*age
    tint=np.array((.89,.997,.965) if new else
                  (rng.uniform(.93,1.04),1.,rng.uniform(.85,.99)),np.float32)
    dirt=clip(edge+.77*stain+.11*cloud)
    sheet=clear[:,:,None]*tint
    sheet[:,:,2]*=1.-.19*dirt*age
    sheet[:,:,1]*=1.-.06*dirt*age
    if pooled:
        sheet[:,:,2]*=1.-.31*pond-.1*salt
        sheet[:,:,1]*=1.-.16*pond
    if dark:
        sheet=blackout(sheet,(i,j),u,v,drip,patch,cloud,grain,rng)
    if new:
        # Re-bedded sheets trap strings of dust in the soft perimeter compound.
        # Short runs of squeezed putty spread past the dry line at the sill.
        ridge=dist-.013*cloud-.008*grain-.011*drip
        squeeze=clip((.039-ridge)*84)*clip(.59+.53*patch+.22*grain)
        seal=clip(.28+.72*clip(.88-v)) * squeeze
        cloth=wipe(u,v,rng,drip,grain)
        if i in (2,7):
            # Two panes retain a fainter mark from the opposite side.
            cloth=cloth[::-1,::-1]*.63
            sheet[:,:,0]*=1.034
            sheet[:,:,2]*=.953
        sheet*=1.+cloth[:,:,None]
        sheet*=1.-seal[:,:,None]*np.array((.51,.59,.66),np.float32)
    if (i,j) in WIRED:
        sheet*=wired(u,v,patch,rng)[:,:,None]
    return clip(sheet)


def attenuation(sheet,t):
    """A small amount of the permanent dirt also attenuates the shafts.

    At the measured centre B.PANES is exact across the whole solar disc.
    Away from it, allow some variation with the surface. Conserve the
    average of a pane and never transmit more than the unobstructed sky.
    A linear channel encoded at 128 for unity survives 8-bit packing.
    """
    x=(np.arange(TEXELS,dtype=np.float32)+.5)*(GLASS_W/TEXELS)-GLASS_W*.5
    reach=np.sqrt(x[:,None]**2+x[None,:]**2)
    fade=np.clip((reach-METER_RADIUS)/.19,0,1)
    fade=fade*fade*(3.-2.*fade)
    stain=sheet[:,:,1]/t
    hi=min(int(128./t),253)
    adj=.49*(stain-np.mean(stain))
    # Near-clear glass needs more small corrections as the cleanest
    # patches saturate and can no longer offset dark spots.
    for _ in range(10 if t>.94 else 4):
        gain=np.clip(1.+fade*adj,.52,hi/128.)
        adj+=(1.-np.mean(gain))*(1.14 if t<.90 else 1.8)
    return np.round(gain*128.)/255.


def ground_glass():
    source=minerals()
    w,h=NX*TEXELS,NY*TEXELS
    pixels=np.ones((h,w,4),np.float32)
    for j,row in enumerate(B.PANES):
        for i,t in enumerate(row):
            a,b=i*TEXELS,j*TEXELS
            sheet=opal(i,j,t,source)
            pixels[b:b+TEXELS,a:a+TEXELS,:3]=sheet
            pixels[b:b+TEXELS,a:a+TEXELS,3]=attenuation(sheet,t)
    im=bpy.data.images.new('ROOF_Weathered ground glass',width=w,height=h,alpha=True)
    im.alpha_mode='CHANNEL_PACKED'
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im


def pane(name,i,j,t,atlas):
    """Thin shadow membrane, rough diffuse transmission visible to the lens.

    The light and atmosphere crews meter the sunside by B.PANES through one
    surface. Keep those 54 direct transmission values independent of viewing
    angle. Use real illumination on the frosted surface, including on the
    part of a light shaded by the cap or the sky curb.
    """
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    nt.nodes.clear()
    def node(kind,x,y,label):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        n.label=label
        return n
    link=nt.links.new
    tex=node('TexImage',-900,150,'Fouling and tide marks')
    tex.image=atlas
    clear=node('BsdfTransparent',-520,-280,'Measured direct transmission')
    clear.inputs[0].default_value=(t,t,t,1)
    normalised=node('Math',-895,-219,'Unity at the measured centre')
    normalised.operation='MULTIPLY'
    normalised.inputs[1].default_value=255./128.
    link(tex.outputs[1],normalised.inputs[0])
    trans=node('VectorMath',-704,-251,'Transmission')
    trans.operation='SCALE'
    trans.inputs[0].default_value=(t,t,t)
    link(normalised.outputs[0],trans.inputs['Scale'])
    link(trans.outputs[0],clear.inputs[0])
    clear_view=node('BsdfTransparent',-520,190,'Sky through clear grains')
    cloud=node('BsdfTranslucent',-520,30,'Frosted glass')
    link(tex.outputs[0],clear_view.inputs[0])
    link(tex.outputs[0],cloud.inputs[0])
    view=node('MixShader',-250,120,'Diffusion')
    view.inputs[0].default_value=.81 if (i,j) in FRESH else .977
    link(clear_view.outputs[0],view.inputs[1])
    link(cloud.outputs[0],view.inputs[2])
    path=node('LightPath',-510,590,'')
    indirect=node('Math',-230,510,'Eye and reflections')
    indirect.operation='MAXIMUM'
    link(path.outputs['Is Camera Ray'],indirect.inputs[0])
    link(path.outputs['Is Glossy Ray'],indirect.inputs[1])
    mix=node('MixShader',40,170,'Single pane')
    link(indirect.outputs[0],mix.inputs[0])
    link(clear.outputs[0],mix.inputs[1])
    glare=node('BsdfAnisotropic',-200,-307,'Soft internal glint')
    glare.inputs['Roughness'].default_value=.28 if (i,j) in FRESH else .49
    fresnel=node('Fresnel',-186,-521,'Film')
    fresnel.inputs['IOR'].default_value=1.44
    coat=node('MixShader',46,-99,'Room reflected by the underside')
    link(fresnel.outputs[0],coat.inputs[0])
    link(view.outputs[0],coat.inputs[1])
    link(glare.outputs[0],coat.inputs[2])
    link(coat.outputs[0],mix.inputs[2])
    out=node('OutputMaterial',280,170,'')
    link(mix.outputs[0],out.inputs[0])
    mat.diffuse_color=(t,t,t,1)
    mat['transmission']=t
    return mat


def glazing(m):
    atlas=ground_glass()
    for j,row in enumerate(B.PANES):
        for i,t in enumerate(row):
            b=Batch('Pane_%d_%d'%(i,j))
            mat=pane(b.name,i,j,t,atlas)
            h=GLASS_W/2
            b.add([(-h,-h,0),(h,-h,0),(h,h,0),(-h,h,0)],[(3,2,1,0)],mat)
            ob=b.link()
            ob.location=(L+(i+.5)*STEP,F+(j+.5)*STEP,GLASS_Z)
            ob['transmission']=t
            uv=ob.data.uv_layers.new(name='ROOF_Lights')
            for loop,(x,y) in zip(uv.data,((0,1),(1,1),(1,0),(0,0))):
                loop.uv=((i+x)/NX,(j+y)/NY)


# The three intermediate deep rails sit at expansion joints. Avoid a broad
# bearing flange on line 6, which would shade the pickup at 554.
def rafter(m,i):
    x=L+i*STEP
    p=Vector((x,F,LOW))
    main=i in LOAD_BARS
    beam=Batch('Main_%02d'%i)
    a=PRIMARY_HALF if main else TEE_HALF
    depth=.171 if main else .032
    w=.013 if main else .006
    flange=.015 if main else .007
    # Broad, radiused sole on the deep carriers. Old gaskets are tucked
    # between the glass and the horizontal bed. The lower web is exposed.
    b=a if main else w+.003
    stem=[(-a,.004),(-a,-.004),(-a+.003,-.008),(-w-.003,-.008),
          (-w,-.012),(-w,-depth+flange),(-b,-depth+flange),
          (-b,-depth+.003),(-b+.003,-depth),(b-.003,-depth),
          (b,-depth+.003),(b,-depth+flange),(w,-depth+flange),
          (w,-.012),(w+.003,-.008),(a-.003,-.008),(a,-.004),(a,.004)]
    beam.profile(p,Y,A-F,stem,m['steel'])
    beam.profile(p,Y,A-F,[(-a-.0015,.004),(-a-.0015,.009),(-a,.011),(a,.011),
                         (a+.0015,.009),(a+.0015,.004)],m['black'])
    beam.profile(p,Y,A-F,[(-a,.011),(-a+.006,.024),(-.009,.031),(.009,.031),
                           (a-.006,.024),(a,.011)],m['edge'])
    beam.link()
    if main:
        fast=Batch('Sole fastenings_%02d'%i)
        for j in range(NY):
            for k in (.17,.79):
                pt=p+Y*((j+k)*STEP)-Z*depth
                fast.bolt(pt,-Z,.012,m['edge'] if (i+j)%4 else m['rust'],m['black'])
        for rail,j in SPLICES:
            if i==rail:
                q=p+Y*(j*STEP)-Z*depth
                fast.box(q-.005*Z,(.089,.313,.013),m['edge'])
                for s in (-1,1):
                    for t in (-1,1):
                        fast.bolt(q+s*.019*X+t*.109*Y-.011*Z,-Z,.013,m['zinc'],m['steel'])
                fast.box(q-.0115*Z,(.09,.007,.003),m['black'])
        fast.link()


def transom(m,j):
    # Lighter rolled tees are tenoned into the rails. Clamp plates are
    # proud only where the cross bars make a joint with a carrying rail.
    y=F+j*STEP
    bar=Batch('Transom_%02d'%j)
    for i in range(NX):
        x=L+i*STEP
        l=PRIMARY_HALF if i in LOAD_BARS else TEE_HALF
        r=PRIMARY_HALF if i+1 in LOAD_BARS else TEE_HALF
        p=Vector((x+l,y,LOW))
        length=STEP-l-r
        bar.profile(p,X,length,[(-.028,.006),(-.028,-.002),(-.025,-.005),
                    (-.009,-.005),(-.007,-.009),(-.007,-.019),(-.009,-.022),
                    (-.009,-.026),(-.006,-.029),(.006,-.029),(.009,-.026),
                    (.009,-.022),(.007,-.019),(.007,-.009),(.009,-.005),
                    (.025,-.005),(.028,-.002),(.028,.006)],m['steel'])
        bar.profile(p,X,length,[(-.03,.006),(-.03,.011),(.03,.011),(.03,.006)],m['black'])
        bar.profile(p,X,length,[(-.027,.011),(-.023,.021),(.011,.026),
                                     (.024,.02),(.027,.011)],m['edge'])
        for k,rail in ((0,i),(1,i+1)):
            sign=1 if k==0 else -1
            plate=p+length*k*X
            if rail in LOAD_BARS:
                bar.box(plate+sign*.015*X-.023*Z,(.083,.031,.033),m['steel'])
                bar.bolt(plate+sign*.036*X-.039*Z,-Z,.010,m['edge'])
            else:
                bar.box(plate-sign*.012*X-.022*Z,(.039,.014,.012),m['steel'])
    bar.link()


def flashing(m):
    # Folded inward returns, with the three original runs of bitumen caulk
    # still visible at the laps on each side of the opening.
    seal=Batch('Mastic')
    for idx,(start,axis,run) in enumerate((((L,F,LOW),X,R-L),((R,F,LOW),Y,A-F),
                                         ((R,A,LOW),-X,R-L),((L,A,LOW),-Y,A-F))):
        b=Batch('Apron_%d'%idx)
        p=Vector(start)
        side=Z.cross(axis)
        b.profile(p,axis,run,[(-.128,.001),(-.128,-.014),(-.076,-.014),
                    (-.076,-.155),(-.072,-.175),(-.064,-.184),(.004,-.184),
                    (.011,-.174),(.011,-.158),(-.035,-.158),(-.035,.001)],m['steel'])
        b.profile(p,axis,run,[(-.078,-.011),(-.083,-.029),
                    (-.068,-.038),(-.049,-.024),(-.026,-.003)],m['edge'])
        b.profile(p,axis,run,[(-.075,-.141),(-.075,-.151),(-.068,-.155),
                    (-.059,-.155),(-.059,-.141)],m['edge'])
        for k in range(CAULK_RUNS):
            seal.rod(p+axis*(run*k/CAULK_RUNS)-.088*side-.013*Z,
                     p+axis*(run*(k+1)/CAULK_RUNS)-.088*side-.013*Z,.009,m['black'])
        for k in range(round(run/.59)):
            t=(k+.5)*run/round(run/.59)
            b.bolt(p+axis*t-.035*side-.184*Z,-Z,.011,m['edge'])
        b.link()
    seal.link()


def repairs(m):
    """Exterior replacement panes have new clips under the old rebates.

    Bent steel tags with cotters. A strip of oxidised old putty remains
    under the replacement. More recent repairs got a grey mastic fillet.
    """
    for i,j in sorted(FRESH):
        rng=random.Random(SEED+213*i+j*5)
        b=Batch('Patch_%d_%d'%(i,j))
        p=Vector((L+STEP*(i+.5),F+STEP*(j+.5),LOW))
        seal=m['edge'] if i in (2,5) else m['tin']
        for s in (-1,1):
            # Clip bases live on the underside of the secondary tees.
            for a in (-.31,.31):
                x=a+rng.uniform(-.072,.054)
                q=p+x*X+s*STEP*.5*Y
                b.box(q-.033*Z,(.041,.043,.009),m['edge'])
                b.box(q-Y*s*.037-Z*.022,(.041,.062,.007),m['zinc'],
                      Quaternion(X,-s*.42))
                b.bolt(q-.038*Z,-Z,.009,m['zinc'],m['edge'])
                b.box(q-Y*s*.070,(.040,.025,.022),m['black'])
            # The sealant tapers off in three short sections across the joint.
            if s<0 or i in (1,5):
                q=p+Y*s*(STEP/2-.032)+.005*Z
                for a in range(3):
                    start=-.551+a*.366
                    b.rod(q+X*start,q+X*(start+.369),rng.uniform(.006,.010),seal,7)
        b.link()


def framework(m):
    for i in range(NX+1):rafter(m,i)
    for j in range(NY+1):transom(m,j)
    flashing(m)
    repairs(m)


# Shop-built trusses with paired angles. The lower joints line up with
# the common heads of HALL's forks, on multiples of the pier pitch.
def chords(g,m,y,z):
    for sign in (-1,1):
        # Mirrored angles, open to the centre of the truss.
        for h,turn in ((z+.006,-1),(z-TRUSS_D-.094,1)):
            sec=[(u*sign,v*turn) for u,v in (
                    (.027,.002),(.133,.002),(.133,.016),(.103,.016),(.098,.023),
                    (.098,.144),(.093,.150),(.064,.150),(.064,.138),(.082,.133),
                    (.082,.023),(.078,.017),(.027,.017))]
            g.profile((-W,y,h),X,W*2,sec,m['steel'])
    # Field splice straps at the third points. Rolled joins retain their lip.
    for x in (-1.25*BAY,1.25*BAY):
        for side in (-1,1):
            g.box((x,y+.106*side,z-.077),(.53,.019,.116),m['edge'])
            g.box((x,y+.106*side,z-TRUSS_D-.013),(.53,.019,.116),m['steel'])
            # Bottom chord joins between the webs. The top splice also
            # carries the large panel-point gusset, using those same bolts.
            face=Vector((x,y+.115*side,z-TRUSS_D-.013))
            for offset in (-.204,-.094,.094,.204):
                g.bolt(face+X*offset,Y*side,.021,m['edge'],m['steel'])
            for sign in (-1,1):
                g.bolt((x+.232*sign,y+.115*side,z-.07),Y*side,.014,m['edge'])
    for i,x in enumerate(PANEL_NODES):
        a=z-TRUSS_D-.079 if i%2==0 else z-.024
        g.box((x,y,a),(.271,.189,.021),m['steel'])


def panel_points(g,m,n,y,z):
    """Truncated gussets on both cheeks and tubes ending inside the plates."""
    bolts=Batch('Rivets_%d'%n)
    for i,x in enumerate(PANEL_NODES):
        upper=i%2
        h=z-.085 if upper else z-TRUSS_D
        flip=1 if upper else -1
        # Truncate corners of the web plates clear of the drain outlets.
        width=.167 if i in (0,len(PANEL_NODES)-1) else (.246 if i%4==2 else .214)
        face=[(a,b*flip) for a,b in ((-width,.062),(width,.062),(width,-.071),
            (.107,-.201),(.078,-.225),(-.078,-.225),(-.107,-.201),(-width,-.071))]
        for s in (-1,1):
            p=Vector((x,y+s*.0975,h))
            g.profile(p,Y*s,PLATE,face,m['steel'] if i%7 else m['edge'])
            if s>0 and n!=1:continue
            for k in (-1,1):
                bolts.bolt(p+Y*s*PLATE+X*k*(width-.060)-Z*.006*flip,
                           Y*s,.016,m['edge'] if (k+i)%5 else m['rust'])
            bolts.bolt(p+Y*s*PLATE-.145*flip*Z,Y*s,.015,m['steel'])
        if i+1<len(PANEL_NODES):
            next_x=PANEL_NODES[i+1]
            next_z=z-TRUSS_D if upper else z-.085
            a,b=Vector((x,y,h)),Vector((next_x,y,next_z))
            # Tube ends are cropped square inside the riveted shoes.
            direction=(b-a).normalized()
            g.rod(a+.094*direction,b-.094*direction,.046 if i%5 else .052,m['steel'],10)
            for pt,dd in ((a,direction),(b,-direction)):
                g.rod(pt+.083*dd,pt+.175*dd,.057,m['edge'],8)
                g.rod(pt+.166*dd,pt+.186*dd,.059,m['steel'],8)
                pin=pt+.129*dd
                g.rod(pin-.112*Y,pin+.112*Y,.020,m['steel'],8)
                bolts.bolt(pin-.110*Y,-Y,.017,m['edge'])
        if i%4==2 or i in (0,len(PANEL_NODES)-1):
            g.box((x,y,z-TRUSS_D/2),(.096,.133,TRUSS_D-.101),m['steel'])
    bolts.link()


def bearing(n,s,m):
    """The far truss bears on the concrete work. The others use end corbels."""
    b=Batch('Bearing_%d_%s'%(n,'W' if s<0 else 'E'))
    y,z=SPANS[n]
    h=z-TRUSS_D-.092
    if n==len(SPANS)-1:
        x=s*BEARING_X
        # Step the bearing forward on the header. Keep the seat just inside
        # the rear skin of the concrete, with the cap cantilevering over.
        y0=B.HEADER[1]+B.HEADER_SIZE[1]*.5-.226
        p=Vector((x,y0,HEADER_TOP))
        b.box(p+Z*.018,(.645,.449,.036),m['steel'])
        b.box(p+Z*.056,(.476,.358,.042),m['black'])
        b.box(p+Z*.091,(.444,.334,.039),m['edge'])
        b.box((x,y-.108,h-.024),(.63,.532,.048),m['steel'])
        for side in (-1,1):
            b.box((x+.172*side,y-.176,h-.066),(.05,.333,.045),m['steel'])
            for side2 in (-1,1):
                b.bolt(p+.267*side*X+.154*side2*Y+.035*Z,Z,.024,m['rust'],m['edge'])
    else:
        x=s*(W-.246)
        # End shoe pitched into a wall cleat.
        # Short cleats at the high shoulders fit just clear of the return.
        width=.313 if n in (1,2) else .482
        b.box((x,y,h-.038),(.492,width,.076),m['tin'])
        b.box((s*(W-.027),y,h-.202),(.054,width-.009,.412),m['steel'])
        b.box((x,y,h-.09),(.39,width-.031,.033),m['black'])
        for sy in (-1,1):
            lip=y+sy*(width*.5-.048)
            b.profile((s*(W-.051),lip-.0125,h-.106),Y,.025,
                      [(0,0),(s*.37,0),(s*.37,-.036),(s*.052,-.29),(0,-.29)],m['steel'])
            a=Vector((s*(W-.415),lip,h-.136))
            c=Vector((s*(W-.098),lip,h-.387))
            b.bar(a,c,.044,.020,m['zinc'])
            b.bolt((s*(W-.054),y+sy*.066,h-.34),-s*X,.024,m['edge'],m['rust'])
            b.bolt((x-s*.215,lip,h-.076),-Z,.018,m['edge'],m['steel'])
            b.bolt((x-s*.246,y+sy*.076,h-.039),-s*X,.015,m['zinc'],m['edge'])
    b.link()


def trusses(m):
    for n,(y,z) in enumerate(SPANS):
        g=Batch('Lattice_%d'%n)
        chords(g,m,y,z)
        panel_points(g,m,n,y,z)
        g.link()
        for s in (-1,1):bearing(n,s,m)


def tension_head(b,m,q,d):
    # Forged ferrule and collar cinched onto the swaged end of each rod.
    b.rod(q,q+d*.114,.028,m['steel'],10)
    b.rod(q+d*.107,q+d*.125,.031,m['edge'],10)


def tie_anchor(b,m,x,y,z):
    # One plate can take the ends of two wind ties at different levels.
    pt=Vector((x,y,z))
    b.box(pt-.004*Z,(.238,.102,.024),m['steel'])
    b.profile(pt-.018*Y,Y,.036,[(-.087,-.012),(-.083,-.179),
              (-.051,-.314),(-.035,-.324),(.035,-.324),(.051,-.314),
              (.083,-.179),(.087,-.012)],m['steel'])
    for s in (-1,1):
        b.bolt(pt+s*.101*X-.015*Z,-Z,.012,m['edge'])


def coupling(b,m,p,d):
    # Two lengths of rod meet inside the open-sided turnbuckle.
    side=Z.cross(d)
    for s in (-1,1):
        # Keep the barrel corners and hex locknuts sharp.
        b.rod(p+s*.119*d,p+s*.184*d,.037,m['steel'],8)
        b.rod(p+s*.176*d,p+s*.204*d,.032,m['edge'],6)
        b.rod(p+s*.201*d,p+s*.245*d,.018,m['zinc'],10)
        b.rod(p+s*.025*side-.133*d,p+s*.025*side+.133*d,.012,m['edge'],6)
        b.rod(p+s*.088*d,p+s*.123*d,.015,m['rust'],8)


def bracing(m):
    """The low rails clear the ties. High ties stay above the lift."""
    spans=[(BACK+.16,SPANS[0][0]-.10,LOW,(-13.87,-1.,8.32,13.98)),
           (SPANS[0][0]+.10,RISE0-.16,LOW,(-13.87,-4.02,3.38,13.98)),
           (SPANS[1][0]+.10,SPANS[2][0]-.10,HIGH,(-13.87,-4.77,4.77,13.98))]
    total=0
    for n,(ya,yb,z,ends) in enumerate(spans):
        pair=Batch('Wind ties_%d'%n)
        for x in ends:
            for y in (ya,yb):tie_anchor(pair,m,x,y,z)
        for left,right in zip(ends,ends[1:]):
            for k in (0,1):
                a=Vector((left if not k else right,ya,z-TIE_DROPS[k]))
                b=Vector((right if not k else left,yb,a.z))
                d=(b-a).normalized()
                tension_head(pair,m,a,d)
                tension_head(pair,m,b,-d)
                mid=a.lerp(b,.20+k*.148)
                coupling(pair,m,mid,d)
                pair.rod(a+d*.098,mid-d*.218,.016,m['edge'],10)
                pair.rod(mid+d*.218,b-d*.098,.016,m['edge'],10)
                total+=1
        pair.link()
    assert total==BRACES


# These condensate gutters are seen on edge between the roof and the pane.
# The two outlets fall toward the back wall through the open truss.
def drain(m,x,index,seat):
    b=Batch('Leader_%d'%index)
    # Swept elbows. Keep the straight runs continuous under each socket.
    pos=Vector((x,A-.227,LOW-(.54 if index else .448)))
    pin=pos+ELBOW_R*Z
    neck=Vector((pos.x,pos.y,seat))
    end=Vector((pos.x,FAR,pos.z-.019))
    toe=pos+ELBOW_R*Y
    b.rod(neck+.008*Z,pin,DROP_R,m['steel'],12)
    b.rod(neck+.009*Z,neck-.02*Z,.072,m['edge'],12)
    b.rod(neck-.017*Z,neck-.071*Z,.045,m['steel'],12)
    for s in (-1,1):
        b.bolt(neck+s*.055*X-.02*Z,-Z,.008,m['zinc'])
    elbow=[]
    for k in range(9):
        angle=pi*k/16.
        side=cos(angle)*Y+sin(angle)*Z
        p=pos+(Y+Z-side)*ELBOW_R
        elbow.append([p+DROP_R*(cos(a*pi/6)*X-sin(a*pi/6)*side) for a in range(12)])
    b.sweep(elbow,m['edge'])
    b.rod(pin-.011*Z,pin+.024*Z,DROP_R+.006,m['steel'],12)
    b.rod(toe-.024*Y,toe+.032*Y,DROP_R+.006,m['steel'],12)
    b.rod(toe,end-.012*Y,DROP_R,m['steel'],12)
    b.rod(end-.036*Y,end,.096,m['edge'],12)
    b.rod(end-.088*Y,end-.031*Y,.049,m['zinc'],12)
    # Two band hangers and their threaded tails.
    for u in (.31,.83):
        pt=toe.lerp(end,u)
        top=Vector((x,pt.y,LOW))
        b.rod(pt-Y*.018,pt+Y*.018,.044,m['steel'],12)
        b.box(pt+.041*Z,(.069,.036,.019),m['edge'])
        b.rod(pt+Z*.042,top+Z*.009,.008,m['edge'])
        b.box(top-Z*.009,(.108,.084,.022),m['steel'])
        for s in (-1,1):b.bolt(top+s*.038*X-.02*Z,-Z,.009,m['edge'])
    b.link()


def cap_strip(m):
    """The cover of the bottom flange slipped loose at its middle screw."""
    i,j=STRIP
    cap=Batch('Sprung cover')
    p=Vector((L+i*STEP,F+j*STEP,LOW-.173))
    # The two folded lips catch a little of the light leaking round the web.
    sec=[(-.026,.002),(-.026,-.005),(-.023,-.008),(-.016,-.008),
         (-.016,-.005),(.016,-.005),(.016,-.008),(.023,-.008),
         (.026,-.005),(.026,.002),(.023,.002),(.023,-.002),
         (-.023,-.002),(-.023,.002)]
    rings=[]
    for k in range(25):
        t=k/24.
        pt=p-X*(.064*t**3)-Y*(CAP_LENGTH*t)-Z*(.142*t*t)
        q=Quaternion(Z,-.17*t*t)@Quaternion(X,.248*t)@Quaternion(Y,.22*t*t)
        rings.append([pt+q@(x*X+z*Z) for x,z in sec])
    cap.sweep(rings,m['edge'])
    for t in (.013,.067):
        cap.bolt(p-t*Y-Z*.005,-Z,.011,m['rust'],m['zinc'])
    cap.link()


def rain_channels(m):
    for i,x in enumerate((L-.193,R+.193)):
        b=Batch('Channel_%d'%i)
        z=LOW-.202
        length=A-F
        p=Vector((x,F,z))
        sec=[(-.099,.125),(-.108,.114),(-.105,.100),(-.09,.095),
             (-.071,.009),(-.062,.0),(.062,.0),(.071,.009),(.09,.095),
             (.105,.100),(.108,.114),(.099,.125),(.086,.125),(.084,.103),
             (.064,.015),(.059,.007),(-.059,.007),(-.064,.015),
             (-.084,.103),(-.086,.125)]
        run=Y*length-Z*CHANNEL_FALL
        b.sweep([[o-u*X+v*Z for u,v in sec] for o in (p,p+run)],m['steel'])
        # Two soldered joints in each old catch tray. Pressed straps bridge
        # the joints and take the weight at the low edge.
        for j in (2,4):
            q=p+run*(j/NY)
            b.box(q-.002*Z,(.142,.119,.007),m['edge'])
            for s in (-1,1):
                line=q+s*.069*X
                b.bar(line-.002*Z,line+s*.019*X+.092*Z,.117,.011,m['steel'])
                for h in (-1,1):
                    b.bolt(q+s*.051*X+h*.041*Y-.005*Z,-Z,.008,m['zinc'])
        for j in range(NY+1):
            q=p+run*(j/NY)
            b.box(q-.006*Z,(.181,.034,.014),m['steel'])
            for s in (-1,1):
                b.bar(q+.084*s*X,q+.120*s*X+.10*Z,.033,.012,m['edge'])
                top=Vector((x+.120*s,q.y,LOW+.007))
                b.bar(q+.120*s*X+.096*Z,top,.015,.032,m['edge'])
                b.box(top-.012*Z,(.054,.053,.015),m['steel'])
                b.bolt(q+.062*s*X-.013*Z,-Z,.011,m['zinc'])
            if j in (0,NY):b.box(q+.063*Z,(.189,.009,.127),m['edge'])
        b.link()
        drain(m,x,i,z-CHANNEL_FALL*(1-.227/length))
    cap_strip(m)


# Hoisted old sports fittings. Drops from the underside, yaw, cable imbalance
# and roll. One lens never made it back after the last tube replacement.
def fixture_pose(k):
    x,y=TROUGHS[k]
    drop,rz,ry,rx=RIGGING[k]
    q=Quaternion(Z,rz)@Quaternion(Y,ry)@Quaternion(X,rx)
    return Vector((x,y,LOW-drop)),q


def hoist(m,k,origin,q):
    x,y=TROUGHS[k]
    rail=Batch('Carrier_%d'%k)
    c=Vector((x,y,LOW))
    rail.profile(c-X*.944,X,1.888,[(-.049,.004),(-.049,-.107),(.049,-.107),
            (.049,-.075),(.039,-.075),(.039,-.095),(-.037,-.095),
            (-.037,.004)],m['steel'])
    for s in (-1,1):
        # Hoist assembly bolted through a plate bridging two folds.
        top=c+X*(s*.574)
        rail.box(top+Z*.001,(.296,.247,.022),m['steel'])
        for v in (-1,1):
            rail.bolt(top+X*(.103*v)-Y*.086-Z*.01,-Z,.01,m['zinc'])
        pivot=top-Z*.141-X*.047
        rail.rod(pivot-.052*Y,pivot+.052*Y,.061,m['steel'],14)
        rail.rod(pivot-.065*Y,pivot+.065*Y,.042,m['edge'],12)
        rail.rod(pivot-.079*Y,pivot+.079*Y,.017,m['zinc'],6)
        for v in (-.053,.053):
            rail.box(top+Y*v-Z*.116-X*.047,(.057,.009,.121),m['edge'])
        a=top-Z*.144
        seat=origin+q@(X*(s*.574)+Z*.049)
        rail.rod(a,seat,.0049,m['zinc'])
        rail.rod(a,top-.224*Z,.011,m['edge'])
        rail.rod(seat-Z*.013,seat+.061*Z,.012,m['edge'])
        rail.bolt(seat-.012*Y,-Y,.012,m['rust'])
    rail.link()


def diffuser(b,m):
    # Yellowed moulding, with a shallow prismatic face and stainless catches.
    profile=[(-.14,-.102),(-.134,-.152),(-.124,-.167),(-.09,-.177),
             (.09,-.177),(.124,-.167),(.134,-.152),(.14,-.102)]
    b.profile((-.759,0,0),X,1.518,profile,m['tin'])
    for i in range(37):
        x=(i-18)*.040
        b.box((x,0,-.178),(.010,.198,.005),m['milk'])
    for s in (-1,1):
        for v in (-1,1):
            at=Vector((s*.561,.151*v,-.118))
            b.box(at,(.049,.014,.081),m['zinc'])
            b.bolt(at+Z*.013+Y*v*.006,v*Y,.009,m['edge'])


def exposed(b,m):
    # Open reflector. Blackened glass at the ends of the old T12. The
    # adjacent tube was pulled, leaving empty, chalked lampholders.
    b.profile((-.741,0,0),X,1.482,[
        (-.128,-.087),(-.117,-.087),(-.087,-.062),(-.036,-.057),
        (-.015,-.067),(.015,-.067),(.036,-.057),(.087,-.062),
        (.117,-.087),(.128,-.087),(.097,-.045),(.036,-.039),
        (-.036,-.039),(-.097,-.045)],m['bowl'])
    for x in (-.58,-.34,.19,.585):
        b.bolt((x,0,-.065),-Z,.008,m['rust'],m['steel'])
    for sign in (-1,1):
        for sy in (-1,1):
            p=Vector((.702*sign,sy*.058,-.086))
            b.box(p,(.038,.054,.084),m['milk'])
            b.rod(p-X*sign*.026,p+X*sign*.026,.024,m['tin'],10)
            b.rod(p-X*sign*.03,p+X*sign*.029,.013,m['black'],8)
            if sy<0:
                # Score in the open socket, and two tiny brass contacts.
                b.box(p-X*(sign*.026)-Z*.008,(.006,.007,.032),m['black'])
                for i in (-1,1):
                    b.box(p-X*(sign*.030)+Y*(.007*i),(.003,.003,.013),m['ochre'])
        collar=Vector((sign*.664,.058,-.094))
        b.rod(collar-X*.022,collar+X*.022,.021,m['edge'],10)
        b.rod(collar-sign*X*.058,collar-sign*X*.021,.020,m['tin'],16)
        b.rod(collar-sign*X*.061,collar-sign*X*.055,.021,m['zinc'],16)
        b.rod((sign*.729,-.075,-.098),(sign*.706,-.053,-.058),.006,m['cord'])
    b.rod((-.607,.058,-.094),(.607,.058,-.094),.0192,m['bulb'],24)


def guard(b,m,k):
    # Wire ball guards. On the open light only two broken stubs survive.
    if k==OPEN_TROUGH:
        for x in (-.665,.665):
            b.rod((x,-.139,-.104),(x-.034,-.124,-.171),.006,m['edge'])
        return
    for j,x in enumerate((-.697,-.362,.003,.36,.697)):
        t=.025 if k==0 and j==3 else 0.
        pts=[(x,-.146,-.09),(x,-.151,-.16),(x+t,-.102,-.2-t),
             (x+t,.102,-.20),(x,.151,-.16),(x,.146,-.09)]
        for a,c in zip(pts,pts[1:]):b.rod(a,c,.005,m['steel'],6)
    for y in (-.094,.0,.094):
        b.rod((-.704,y,-.201),(.704,y,-.201),.0045,m['steel'],6)


def fixtures(m):
    for k in range(len(TROUGHS)):
        p,q=fixture_pose(k)
        hoist(m,k,p,q)
        b=Batch('Trough_%d'%k)
        b.profile((-.781,0,0),X,1.562,[
            (-.083,.001),(-.092,-.004),(-.149,-.080),(-.149,-.114),
            (-.133,-.114),(-.133,-.086),(-.081,-.025),
            (.081,-.025),(.133,-.086),(.133,-.114),(.149,-.114),
            (.149,-.080),(.092,-.004),(.083,.001)],m['steel'])
        b.box((-.026,0,-.021),(1.426,.17,.04),m['steel'])
        for s in (-1,1):
            b.profile((s*.767-.0055,0,0),X,.011,[
                (-.143,-.12),(.143,-.12),(.143,-.08),(.09,0),(-.09,0),(-.143,-.08)],m['edge'])
            b.box((0,s*.15,-.103),(1.57,.009,.024),m['edge'])
            b.box((s*.574,0,.017),(.062,.051,.034),m['edge'])
            b.rod((s*.574,0,.022),(s*.574,0,.059),.014,m['steel'])
            for v in (-1,1):
                b.bolt((s*.707,.154*v,-.101),v*Y,.009,m['zinc'])
        # A row of old cooling slots, with an opaque backing.
        for n in range(6):
            b.box((-.28+n*.049,-.116,-.035),(.028,.003,.041),
                  m['black'],Quaternion(X,-.6435))
        b.box((.356,0,.024),(.128,.121,.059),m['steel'])
        b.rod((.368,-.021,.045),(.368,-.021,.082),.019,m['black'])
        if k==OPEN_TROUGH:exposed(b,m)
        else:diffuser(b,m)
        guard(b,m,k)
        # The folded reflector has a return to the frame on each side.
        for sign in (-1,1):
            for ex in (-.54,.51):
                b.box((ex,sign*.144,-.083),(.034,.023,.022),m['tin'])
                b.bolt((ex,sign*.155,-.083),sign*Y,.009,m['edge'])
        ob=b.link()
        ob.location=p
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=q


def swing(cable):
    """Small movement of residual slack in a still hall. Solve a damped
    pendulum with weak, irregular air forcing on a uniform story clock.
    The catenary pivots about its own two endpoints. No runtime physics."""
    from mathutils.noise import noise
    dt=1./120.
    angle=rate=0.
    vals=[]
    times=np.arange(-4.,B.T(720)+1.,dt)
    restoring=B.G/.54
    for t in times:
        draft=noise(Vector((float(t)*.93,71.83,11.2)),noise_basis='PERLIN_NEW')
        rate+=dt*(restoring*(.029*draft-angle)-1.0*rate)
        angle+=dt*rate
        vals.append(angle)
    cable.rotation_mode='QUATERNION'
    pivot=cable.rotation_quaternion.copy()
    for f,t in B.frames():
        cable.rotation_quaternion=pivot@Quaternion(X,float(np.interp(t,times,vals)))
        cable.keyframe_insert('rotation_quaternion',frame=f)
    cable.animation_data.action.name='ROOF_Service loop sway'
    B.linear(cable)


def wires(m):
    import sim
    def hang(label,start,end,sag,seed,radius=.008):
        cable=sim.hang('ROOF_'+label,start,end,sag=sag,radius=radius,
                       kink=.004,seed=CORD_SEED+seed,material=m['cord'],
                       collection=B.collection('ROOF'))
        cable.data.bevel_resolution=1
        return cable

    for row in range(len(LOOP_SAG)):
        b=Batch('Conduit_%d'%row)
        x0,y=TROUGHS[row*2]
        x1,_=TROUGHS[row*2+1]
        pts=[]
        for k,x in enumerate((x0+.77,(x0+x1)*.5,x1-.77)):
            p=Vector((x,y-.094,LOW-.161))
            b.box(p+Z*.080,(.039,.076,.174),m['edge'])
            b.box(p-Y*.008,(.062,.11,.061),m['steel'])
            b.bolt(p-.062*Y,-Y,.013,m['edge'])
            pts.append(p)
        for k,(u,v) in enumerate(zip(pts,pts[1:])):
            hang('Cable_%d_%d'%(row,k),u,v,CLIP_SAG[2*row+k],row*9+k,.009)
        # Loop behind the suspension wires, and a separate flex to the box.
        hook=Vector((x1+.276,y-.094,LOW-.161))
        b.box(hook+Z*.045,(.091,.126,.117),m['edge'])
        cable=hang('Service loop_%d'%row,pts[-1],hook,LOOP_SAG[row],row+17,.009)
        if row==0:swing(cable)
        for lamp,start in enumerate((pts[0],hook)):
            p,q=fixture_pose(2*row+lamp)
            end=p+q@Vector((.368,-.021,.080))
            hang('Drop_%d_%d'%(row,lamp),start,end,.085,63+3*row+lamp)
        b.link(.003)


# Radial shattering stays in the tough wire bed. Unlit surfaces on the
# camera side of the film make the hairlines dark against transmitted sky.
def hairline(b,start,angle,length,w,rng,mat,fork=True):
    n=max(3,int(length/.033))
    q=start
    az=angle
    for k in range(n):
        az=angle+.73*(az-angle)+rng.uniform(-.20,.20)
        p=q+Vector((cos(az),sin(az),0))*(length/n)
        delta=(p-q).normalized()
        width=w*(1-.68*k/n)
        b.bar(q-delta*.0005,p+delta*.0006,width,.0013,mat)
        if fork and k>1 and rng.random()<.20:
            hairline(b,p,az+rng.choice((-1,1))*rng.uniform(.23,.98),
                     rng.uniform(.028,.086),width*.73,rng,mat,False)
        q=p


def fractures(m):
    for i,j in sorted(FRACTURE_ORIGINS):
        b=Batch('Fracture_%d_%d'%(i,j))
        u,v,rotation=FRACTURE_ORIGINS[(i,j)]
        p=Vector((L+STEP*(i+u),F+STEP*(j+v),GLASS_Z-.00058))
        rng=random.Random(SEED+23*i+j)
        n=8 if i==2 else 6
        spoke=[]
        for k in range(n):
            angle=(k+rng.uniform(-.35,.33))*2*pi/n+rotation
            d=Vector((cos(angle),sin(angle),0))
            # Long tears follow two principal directions.
            length=rng.uniform(.084,.19)
            if k in (0,3,n-2):length+=rng.uniform(.12,.24)
            rad=min((u,1-u)[d.x>0]*STEP/max(.01,abs(d.x)),
                    (v,1-v)[d.y>0]*STEP/max(.01,abs(d.y)))
            length=min(length,rad-.112)
            if d.dot(Vector((.5-u,.5-v,0)).normalized())>.71:
                length=min(length,.106)
            hairline(b,p,angle,length,rng.uniform(.0041,.0073),rng,m['black'])
            spoke.append(p+d*rng.uniform(.041,.081))
        for k in range(n):
            if rng.random()<.67:
                b.bar(spoke[k-1],spoke[k],.0026,.0012,m['steel'])
        b.rod(p-.0011*Z,p+.0005*Z,.013 if n==8 else .009,m['edge'],7)
        b.link()


def streak(b,m,p,span,rng):
    """Washes that start at one fixing. Fine split ends, drying front, core."""
    drift=rng.uniform(-.014,.019)
    n=18
    for nlayer,(width,fall,shade) in enumerate(((.045,1.,'tarnish'),(.031,.92,'rust'),
                                               (.010,.87,'ochre'),(.006,1.12,'tarnish'))):
        line=[]
        for k in range(n+1):
            t=k/n
            x=drift*t + (.024 if nlayer==3 else 0) +rng.uniform(-.004,.004)
            w=width*(1-t)**.77*rng.uniform(.52,1.29)+.0008
            q=p+X*x-Z*(t*fall*span)-Y*(.00045+nlayer*.00045)
            line.extend([q-X*w,q+X*w])
        b.add(line,[(2*k,2*k+2,2*k+3,2*k+1) for k in range(n)],m[shade])


def flake(b,p,rng,mat,rad):
    # A torn edge exposes the old undercoat.
    pts=[p]
    n=24
    for k in range(n):
        a=2*pi*k/n
        pts.append(p+Vector((cos(a),0,sin(a)*.76))*rad*rng.uniform(.53,1.35))
    b.add(pts,[(0,k+1,(k+1)%n+1) for k in range(n)],mat)


def clamps(m):
    # Reinforcement plates riveted over three of the far web nodes.
    rng=random.Random(OXIDE_SEED)
    y,z=SPANS[-1]
    for i,x in enumerate(CLAMPS):
        b=Batch('Splice plate_%d'%i)
        p=Vector((x,y-.127,z-.085))
        b.profile(p,Y,.018,[(-.165,.041),(-.165,-.112),(-.121,-.282),
                     (-.085,-.329),(.085,-.329),(.121,-.282),
                     (.165,-.112),(.165,.041)],m['edge'])
        for sign in (-1,1):
            q=p+.083*X*sign-.027*Z
            b.bolt(q,-Y,.024,m['rust'] if sign==-1 else m['steel'],m['zinc'])
        b.bolt(p-.194*Z,-Y,.016,m['steel'])
        worn=p+X*(.091 if i==1 else -.075)-.034*Z
        flake(b,worn-.0003*Y,rng,m['zinc'],.056)
        flake(b,worn-.0006*Y,rng,m['tarnish'],.041)
        streak(b,m,worn-.001*Y,(.184,.220,.162)[i],rng)
        b.link()


def build():
    """Install the roof. B.SHOT sets the story clock for the service loop."""
    B.collection('ROOF')
    m=materials()
    roof_deck(m)
    glazing(m)
    framework(m)
    trusses(m)
    bracing(m)
    rain_channels(m)
    fixtures(m)
    wires(m)
    fractures(m)
    clamps(m)
