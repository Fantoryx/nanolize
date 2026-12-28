"""TEAL from the JADE turntable seat up. All tool dimensions are in mm.

B.NECK carries yaw. B.HEAD supplies the pitch and bank about B.HEAD_PIVOT.
Keep +X on the optical axis, +Y toward screen right in the close portrait.
Geometry is made once. The iris, objective, balance pad and aerial have local keys.
Use build.py with a shot selected to bake its interval, including handles.
"""
import os
from math import pi, sin, cos, sqrt, acos, radians as deg, tanh
from pathlib import Path
import random
import bpy
import bmesh
from mathutils import Vector as V, Quaternion as Q, geometry
import base as B

# Mechanical datums. Dimensions of the head exclude the aerial and its mount.
U = .001
TEAL = B.TEAL
X,Y,Z = B.X,B.Y,B.Z
DEPTH,WIDTH,HEIGHT = (1000*s for s in B.HEAD_SIZE[TEAL])
HINGE = V(B.HEAD_PIVOT)*1000
PITCH = (V(B.HEAD[TEAL])-V(B.NECK[TEAL]))*1000+HINGE
LOWER = V((28,0,59))
UPPER = V((-22,0,97))

# Optical cell, face hardware and stops.
LEAVES = 16
FASTENERS = 19
VENTS = 3
LATCH_ANGLES = (106,219,346)
BARREL_SEGMENTS = 160
COVER_R = 64.5
COVER_X = 115.7
RISE = 20.5
ASPHERE = .11
INNER_CURVE = .316
IRIS_WINDOW = (12,24)             # S2 local frames
IRIS_THROW = .159                 # pivot travel in radians
BACKLIGHT = 4.20
OPAL_FACE = 4.08
SIDE_RIM = 3.
CHIN = 2.

# One yoke carrying two unequal spring steel whips. The first 14 mm are
# crimped, the next 167 flex, the last 54 form a rigid sleeved resonator.
FORK = Z
FERRULE = V((-105.8,0,111.6))
YOKE_CANT = deg(-10.75)
WHIP_LENGTH = 235
HEEL = 14
SLEEVE = 54
FLEX = WHIP_LENGTH - HEEL - SLEEVE
N_WIRE = 16
WIRE_RATE = 192
TUNING = (3.90,4.21)
DAMPING = (6.86,7.24)
TIP_RADIUS = 4.37
ROD_RADIUS = 1.94

# Fixed series for the tools and for the wear pass. Each part has its own
# random stream so changing a scratch never moves the dust on the window.
SEED = 21573
GRIT = 305
DINGS = ((47.3,4.4,.89),(157.,2.51,.77),(292.8,5.5,.92))
M = {}
screw_total = 0

# Materials -----------------------------------------------------------------


def rgb(h):
    def lin(i):
        f=int(h[i:i+2],16)/255.
        return f/12.92 if f<=.04045 else ((f+.055)/1.055)**2.4
    return (lin(0),lin(2),lin(4),1)


def metal(name, h, r, m, power=0, coat=0):
    mat=bpy.data.materials.new('TEAL_'+('EMIT_' if power else '')+name)
    mat.use_nodes=True
    bs=mat.node_tree.nodes['Principled BSDF']
    def set_(k,v):
        bs.inputs[k].default_value=v
    mat.diffuse_color=rgb(h)
    set_('Base Color',rgb(h))
    set_('Roughness',r)
    set_('Metallic',m)
    set_('Coat Weight',coat)
    set_('Coat Roughness',min(.28,r))
    if power:
        set_('Emission Color',rgb(h))
        set_('Emission Strength',power)
    return mat


class Finish:
    """Shading node shorthand. Physical scales are in m except where marked."""
    def __init__(self,mat):
        self.mat=mat
        self.nt=mat.node_tree
        self.bs=self.nt.nodes.get('Principled BSDF')
        self.col={}
        self.xy=self.node('TexCoord',-2060).outputs['Object']
    def node(self,typ,x,tag=None):
        n=self.nt.nodes.new('ShaderNode'+typ)
        y=self.col.get(x,300)
        n.location=(x,y);self.col[x]=y-315
        if tag:n.label=tag
        return n
    def put(self,k,v):
        if isinstance(v,bpy.types.NodeSocket):self.nt.links.new(v,k)
        else:k.default_value=rgb(v) if isinstance(v,str) else v
    def feed(self,name,v):
        self.put(self.bs.inputs[name],v)
    def op(self,op,a,b,x=-880,c=None):
        n=self.node('Math',x)
        n.operation=op
        self.put(n.inputs[0],a);self.put(n.inputs[1],b)
        if c is not None:self.put(n.inputs[2],c)
        return n.outputs[0]
    def mul(self,a,b,x=-820):return self.op('MULTIPLY',a,b,x)
    def add(self,a,b,x=-820):return self.op('ADD',a,b,x)
    def vec(self,op,a,b=None,x=-1540):
        n=self.node('VectorMath',x);n.operation=op
        self.put(n.inputs[0],a)
        if b is not None:self.put(n.inputs[1],b)
        return n.outputs['Value' if op in ('LENGTH','DISTANCE','DOT_PRODUCT') else 'Vector']
    def mix(self,k,a,b,x=-510,op='MIX'):
        n=self.node('MixRGB',x);n.blend_type=op
        for s,v in zip(n.inputs,(k,a,b)):self.put(s,v)
        return n.outputs[0]
    def span(self,k,a,b,c=0.,d=1.,x=-650):
        n=self.node('MapRange',x)
        for s,v in zip(n.inputs,(k,a,b,c,d)):self.put(s,v)
        return n.outputs[0]
    def palette(self,k,colors,x=-650):
        n=self.node('ValToRGB',x)
        self.put(n.inputs[0],k)
        r=n.color_ramp
        r.elements.remove(r.elements[1])
        for i,(t,h) in enumerate(colors):
            el=r.elements.new(t) if i else r.elements[0]
            el.position=t;el.color=rgb(h) if isinstance(h,str) else (h,h,h,1.)
        return n.outputs[0]
    def noise(self,size_mm,detail=3,vec=None,x=-1400,rough=.58):
        n=self.node('TexNoise',x)
        self.put(n.inputs['Vector'],self.xy if vec is None else vec)
        n.inputs['Scale'].default_value=1000./size_mm
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]
    def bump(self,k,mm=.08,s=.4,x=-240,normal=None):
        n=self.node('Bump',x)
        self.put(n.inputs['Height'],k)
        self.put(n.inputs['Distance'],mm*U)
        self.put(n.inputs['Strength'],s)
        if normal:self.put(n.inputs['Normal'],normal)
        return n.outputs[0]
    def attrib(self,name,x=-1720):
        n=self.node('Attribute',x);n.attribute_name='TEAL_'+name
        return n.outputs['Fac']
    def radius(self,head=False):
        v=self.xy
        if head:
            n=self.node('TexCoord',-2040)
            n.object=B.anchor(TEAL,'HEAD')
            v=n.outputs['Object']
        return self.vec('LENGTH',self.vec('MULTIPLY',v,(0.,1.,1.),-1820),x=-1610)


def lamella():
    """Brushed spring stock with an opal light guide bonded to its face.
    The brush direction belongs to the moving leaf. Illumination from the
    stationary feed and shading from the hood belong to the optical cell.
    """
    m=metal('Opal','164B44',.295,.61,OPAL_FACE)
    g=Finish(m)
    r=g.radius(True)
    roll=g.node('ObjectInfo',-1910).outputs['Random']
    stock=g.vec('ADD',g.xy,g.mul(roll,.156,-1750))
    streak=g.noise(1.46,2,g.vec('MULTIPLY',stock,(.6,.7,.51)))
    wear=g.noise(.51,1.6,stock)
    brush=g.noise(.77,1.7,g.vec('MULTIPLY',stock,(1,1,.066)))
    rollmarks=g.noise(2.1,2,g.vec('MULTIPLY',stock,(1,.055,1)))
    edge=g.add(g.attrib('edge'),g.span(streak,.25,.75,-.039,.036))
    # Sub-mm rolled edge, then a little polished bevel. No inked outline.
    shine=g.span(edge,0,g.span(roll,0,1,12.,16.4))
    dye=g.palette(shine,[(0.,'134844'),(.013,'20625A'),(.023,'3BBFAD'),
        (.043,'61F8D1'),(.138,'48EEC5'),(.47,'28C5B1'),(.98,'187F81')],-1120)
    # The lamp sits beneath the outer third of the guide. The rolled edge
    # and internal reflections concentrate its light around the opening.
    grade=g.palette(r,[(0,'79E8CC'),(.025,'83FFE5'),(.032,'45D4C1'),
        (.039,'27AC9F'),(.047,'168881'),(.0545,'0E5858'),(.0605,'021B21'),
        (.065,'011417')],-1020)
    coord=g.node('TexCoord',-2120)
    coord.object=B.anchor(TEAL,'HEAD')
    yz=g.vec('MULTIPLY',coord.outputs['Object'],(0,1,1),-1870)
    cosphi=g.vec('DOT_PRODUCT',g.vec('NORMALIZE',yz),(.0,.68,-.733))
    cross=g.op('MULTIPLY',cosphi,cosphi)
    # The lower feed loses more light in the bend.
    up=g.vec('DOT_PRODUCT',yz,(0.,-.15,.99))
    efficiency=g.add(g.span(cross,0,1,.45,1.075),g.span(up,-.05,.05,-.117,.129))
    rate=g.mul(g.span(roll,0,1,.63,1.233),g.span(brush,.25,.75,.79,1.22),-560)
    satin=g.add(g.span(streak,.25,.75,.92,1.08),g.span(wear,.29,.73,-.131,.107))
    satin=g.mul(satin,g.span(rollmarks,.27,.72,.91,1.086))
    rate=g.mul(rate,g.mul(satin,efficiency))
    rate=g.op('MINIMUM',rate,6./OPAL_FACE,-363)
    # A narrow taper shifts from cool green to blue across rolled stock.
    pigment=g.mix(1.,dye,grade,-680,'MULTIPLY')
    face=g.node('NewGeometry',-1840).outputs['Backfacing']
    strength=g.mul(rate,g.span(face,0,1,1.,.042/OPAL_FACE),-320)
    g.feed('Emission Color',g.mix(1.,pigment,strength,-271,'MULTIPLY'))
    g.feed('Roughness',g.span(brush,.26,.72,.175,.42))
    g.feed('Normal',g.bump(g.add(brush,g.mul(streak,.21)),.017,.31))
    # Short-range illumination. The white skirt raised in front of the
    # objective needs less drive. Hand back to playing light as it drops.
    power=g.bs.inputs['Emission Strength']
    if B.SHOT=='S2':
        for f,t in B.frames():
            close=B.ramp(t,B.T(80),B.T(88))*(1.-B.ramp(t,B.T(101),B.T(109)))
            power.default_value=OPAL_FACE*(1-.25*close)
            power.keyframe_insert('default_value',frame=f)
        B.linear(g.nt)
        g.nt.animation_data.action.name='TEAL_Range compensation'
    m.cycles.emission_sampling='NONE'
    return m


def patch(g,loc,dims,tag=''):
    """Ellipsoidal centres of old knocks and corrosion runs in part space."""
    v=g.vec('SUBTRACT',g.xy,tuple(U*x for x in loc),-2600)
    v=g.vec('MULTIPLY',v,tuple(1000./a for a in dims),-2400)
    d=g.vec('LENGTH',v,x=-2200)
    w=g.span(d,0,1,1.,0.,-2000)
    if tag:w.node.label=tag
    return w


def spots(g,places):
    factors=[patch(g,*row) for row in places]
    while len(factors)>1:
        factors=[g.op('MAXIMUM',a,b,-1750) for a,b in zip(factors[::2],factors[1::2])]+(factors[-1:] if len(factors)%2 else [])
    return factors[0] if factors else 0.


def scoring(g,mm=267):
    """A few hairlines in the sealer, in addition to the larger gouges."""
    n=g.node('TexImage',-1610,'Dragged across the boards')
    n.image=SCRATCHES
    n.projection='BOX';n.projection_blend=.16
    offset=g.node('ObjectInfo',-2140).outputs['Random']
    v=g.vec('MULTIPLY',g.xy,(1000./mm,)*3,-1810)
    v=g.vec('ADD',v,g.mul(offset,.94),-1575)
    g.put(n.inputs['Vector'],v)
    return g.span(n.outputs[0],.027,.42,0,1,-1160)


def lathe_lines(g,radial=None):
    # Interrupted turning marks, about three tool passes per mm.
    v=radial if radial is not None else g.radius()
    wav=g.add(g.mul(v,17150),g.mul(g.noise(1.8,2),2.4))
    return g.op('SINE',wav,0,-730)


def abraded(mat,rough,polished=False,machine=False):
    g=Finish(mat)
    h=g.bs.inputs['Base Color'].default_value[:]
    grain=g.noise(.58,1)
    old=g.noise(7.4,5)
    base=g.span(old,.26,.74,.44,1.43,-1030)
    body=g.mix(1.,h,base,-560,'MULTIPLY')
    soil=g.span(g.add(grain,old),.72,1.36,0.,.31)
    g.feed('Base Color',g.mix(soil,body,'67554B' if polished else '504437',-300))
    scar=scoring(g) if machine else 0.
    cut=g.mul(g.add(grain,old),.5)
    if machine:
        cut=g.add(cut,g.mul(lathe_lines(g),.098))
        cut=g.add(cut,g.mul(scar,.32))
    g.feed('Roughness',g.span(cut,.24,.81,max(.135,rough-.143),rough+.18,-350))
    g.feed('Normal',g.bump(cut,.063 if polished else .13,.34))
    return mat


def zinc():
    """Mottled, cold-forged hardware. Wrenching took the passivation off
    patches of steel and drove grit into the base of the flanges.
    """
    mat=metal('Spanner marks','827771',.45,.84)
    g=Finish(mat)
    grains=g.noise(.29,1)
    file=g.noise(2.3,3.1)
    worn=g.add(g.mul(grains,.48),g.mul(file,.52))
    scuff=g.span(g.add(worn,g.mul(scoring(g),.335)),.612,.693)
    tint=g.palette(worn,[(.24,'3C3331'),(.43,'756F6A'),(.58,'918672'),(.75,'C3C0BD')])
    dirt=spots(g,[((133,-37,80),(7,6,5)),((134,76,-39),(8,7,5))])
    mask=g.span(g.add(dirt,file),.86,1.17)
    base=g.mix(mask,tint,'41251C')
    g.feed('Base Color',g.mix(scuff,base,'DBD4C5'))
    g.feed('Metallic',g.span(mask,0,1,.82,.16))
    rough=g.add(g.span(file,.28,.72,.32,.57),g.mul(scuff,-.174))
    g.feed('Roughness',g.add(rough,g.mul(mask,.15)))
    g.feed('Normal',g.bump(g.add(worn,g.mul(scuff,-.19)),.075,.43))
    return mat


def brightwork():
    """Thin chrome left on the shoulder of the steel rings. Oil breaks
    up the reflection, the last few sweeps of the cutting tool catch light.
    """
    m=metal('Turned land','ACA9A2',.2,.96)
    g=Finish(m)
    lathe=lathe_lines(g)
    scuff=scoring(g,228)
    oil=g.noise(8,3.4)
    dust=g.noise(.61,1.5)
    stain=g.span(g.add(oil,g.mul(dust,.27)),.646,.81)
    clear=g.mix(g.span(oil,.22,.71),'D7D6CF','736F66')
    g.feed('Base Color',g.mix(stain,clear,'665549'))
    g.feed('Metallic',g.span(stain,0,1,.97,.41))
    gloss=g.add(g.span(oil,.22,.67,.144,.263),g.mul(stain,.215))
    tool=g.add(g.mul(lathe,.039),g.mul(scuff,.25))
    g.feed('Roughness',g.add(gloss,tool))
    g.feed('Normal',g.bump(g.add(tool,g.mul(dust,.12)),.04,.38))
    return m


def bronze():
    mat=metal('Bronze','BB9865',.37,.84)
    g=Finish(mat)
    base=g.noise(14.,5)
    corrosion=spots(g,[((121,62,26),(7,8,15),'Verdigris A'),
                       ((121,-24,-63),(4,12,5),'Verdigris B')])
    pits=g.noise(1.9,4)
    grit=g.noise(.59,1)
    turned=lathe_lines(g)
    blue=g.span(g.add(corrosion,g.mul(pits,1.35)),1.17,1.29)
    shade=g.palette(base,[(.18,'322216'),(.43,'886233'),(.59,'D0A769'),(.84,'F3DEAD')])
    ox=g.palette(grit,[(.22,'132920'),(.53,'337661'),(.72,'72AD84')])
    g.feed('Base Color',g.mix(blue,shade,ox,-350))
    g.feed('Metallic',g.span(blue,0,1,.956,.23))
    g.feed('Roughness',g.add(g.span(pits,.27,.71,.132,.362),g.mul(blue,.31)))
    g.feed('Normal',g.bump(g.add(g.add(grit,g.mul(turned,.084)),blue),.028,.36))
    return mat


def blued_steel():
    """Irregular oxides below the old plating. Dark on the inside of the lip."""
    mat=metal('Blued iron','513F36',.48,.74)
    g=Finish(mat)
    rust=spots(g,[((121,-47,61),(10,16,24),'Stain under the ivory dog'),
                  ((120,-63,39),(13,7,28)),((121,-6,-77),(9,24,10)),
                  ((120,56,55),(15,27,21)),((115,80,-31),(18,12,24))])
    grain=g.noise(.58,1,rough=.62)
    terr=g.noise(4.6,5,rough=.71)
    freckle=g.noise(27.,4)
    f=g.add(g.add(g.mul(terr,.52),g.mul(freckle,.48)),g.mul(rust,.257))
    r=g.span(f,.567,.596,x=-500)
    line=lathe_lines(g)
    scrape=scoring(g)
    pit=g.add(g.mul(grain,.56),g.add(g.mul(terr,.33),g.mul(freckle,.11)))
    plain=g.palette(g.add(g.add(f,g.mul(line,.034)),g.mul(scrape,.21)),
                    [(.17,'332F2B'),(.41,'72685E'),(.53,'423632'),(.65,'9B9688'),(.84,'CEC3AF')])
    bloom=g.palette(pit,[(.17,'271F1C'),(.37,'46231C'),(.51,'723D2A'),(.62,'A15637'),(.78,'C19665')])
    scoured=g.span(g.add(g.mul(grain,.64),g.mul(scrape,.71)),.38,.92,0,.6)
    bright=g.mix(scoured,plain,'D3C6B0',-392)
    g.feed('Base Color',g.mix(r,bright,bloom,-320))
    g.feed('Metallic',g.span(r,0,1,.89,.19))
    g.feed('Roughness',g.add(g.span(grain,.15,.86,.149,.415),g.mul(r,.31)))
    rough=g.add(g.mul(pit,.41),g.mul(r,.45))
    rough=g.add(rough,g.add(g.mul(line,.024),g.mul(scrape,-.29)))
    g.feed('Normal',g.bump(rough,.13,.48))
    return mat

# Handling wears the edges through to the conversion layer.
# Local marks follow the tools, not the camera or the world.
HITS={
    'paint':[
        ((129,80,-27),(10,12,20),'Stubbed lower dog'),
        ((129,-66,-57),(12,26,9),'Palmed before a lens change'),
        ((129,-38,-80),(11,21,11)),
        ((50,65,107),(35,21,12),'Upper knock'),
        ((49,-69,97),(18,14,22)),
        ((-38,55,100),(25,21,14)),
        ((30,104,40),(18,11,17)),
        ((-39,87,67),(22,8,11)),
        ((-28,78,64),(23,9,7)),
        ((-10,109,-21),(53,7,9)),
        ((43,82,-73),(12,16,23)),
        ((-18,107,26),(9,6,11),'Bent cowl lip'),
        ((-21,109,-6),(17,6,12)),((14,99,-30),(6,5,8))],
    'pale':[
        ((130,-20,83),(8,14,21),'Iron seat bleeds into clip'),
        ((129,-52,68),(7,13,16)),
        ((128,-1,92),(11,19,12)),
        ((-98,82,13),(18,17,26),'Scoured along cap'),
        ((-106,74,46),(18,16,25)),
        ((-110,-37,91),(14,18,11))],
    'deep':[
        ((-33,110,18),(14,7,10)),((21,111,-19),(11,6,11)),
        ((-64,90,-44),(8,21,16))]
}

# Corrosion collects under washers and creeps from the through holes.
TARNISH={
    'paint':[
        ((129.5,84.2,-8.6),(6,17,17)),((129.5,-57.6,-62.1),(7,18,16)),
        ((129.5,75,-39),(7,8,16)),((130,-71,-45),(9,7,16)),
        ((51,76,60),(7,18,21)),((51,76,-60),(6,19,23)),
        ((51,78,46),(6,6,26)),((129.,-59,-68),(8,9,18)),
        ((19,102,33),(24,6,15)),((12,101,-28),(24,6,14)),
        ((10,100,-42),(9,7,30)),((-16,108,24),(9,6,35)),
        ((-96,85,34),(17,6,14)),((-96,85,7),(13,5,15)),
        ((-35,112,22),(12,7,32)),((-10,107,32),(18,7,8)),
        ((-96,83,-3),(6,7,17)),((51,59,104),(6,12,12))],
    'pale':[
        ((129,-35,77),(9,17,18)),((129,-34,70),(7,8,19)),
        ((128,-5,83),(9,17,7)),((-98,80,42),(15,21,31)),
        ((-86,78,12),(22,8,48)),((130,-36,78),(11,25,21))]
}


# The three clips share the press tooling but have had different lives.
# Record distance from the actual blank edges, key and washer in mm. Store
# the expensive distance fields once as a packed linear mask, leaving the
# paint, fine grain and metallic response to the same shaders as the body.
BLANK=[(-37,14),(-35,-6),(-27,-13),(16,-13),(36,-9),(36,3),
       (26,5),(21,16),(-16,17)]
SHORT=[(-36,14),(-35,-6),(-28,-13),(17,-13),(34,-8),(34,4),
       (25,8),(19,17),(-14,17),(-21,10)]
BLANKS=(BLANK,SHORT,BLANK)


def contact_map():
    import numpy as np
    n=640
    y,x=np.mgrid[:n//2,:n].astype('f')
    x=(x+.5)*80/n-40
    y=(y+.5)*80/n-20
    data=np.ones((3,n//2,n,4),'f')
    def distance(p,q):
        dx,dy=q[0]-p[0],q[1]-p[1]
        t=np.clip(((x-p[0])*dx+(y-p[1])*dy)/(dx*dx+dy*dy),0,1)
        return np.hypot((x-p[0])-t*dx,(y-p[1])-t*dy)
    def brush(u,v,a,b):
        return np.exp(-((x-u)/a)**2-((y-v)/b)**2)
    def taper(d,w):
        return np.exp(-np.maximum(d,0)/w)
    slot=distance((12,-1),(26,-1))-3.2
    washer=np.hypot(x+12,y-1.8)-8.41
    for i,line in enumerate(BLANKS):
        edge=np.minimum.reduce([distance(p,q) for p,q in zip(line,line[1:]+line[:1])])
        # The head with the slotted screw was repaired with a smaller washer.
        # Left behind it, an off-centre arc in the previously protected paint.
        touch=brush(*[(-32,-4,11,12),(-28,10,15,16),(30,-9,11,12)][i])
        knock=brush(*[(21,14,11,8),(14,-12,14,5),(-35,12,15,9)][i])
        pressure=taper(edge,.65+3.5*touch+3*knock)*(.73+.53*touch+.45*knock)
        pressure+=.89*taper(slot,(1.05,1.8,1.38)[i])
        pressure+=.64*brush(*[(12,-3,4,4),(25,2,7,4),(27,-2,6,5)][i])
        pressure+=taper(washer,(1.6,2.6,1.25)[i])*(.51+brush(
                    *[(-18,-5,6,4),(-20,5,7,6),(-5,5,6,4)][i]))
        if i==0:
            bloom=brush(-16,-7,10,6)+brush(-34,-3,7,12)+brush(12,2,4,6)*.42
            # Two runoff tracks aligned with gravity in the home position.
            bleed=taper(distance((-15,-4),(-18,-14)),1.8)
            bleed+=taper(distance((-20,1),(-23,-10)),.84)
            pressure+=.63*bloom+.28*bleed
        elif i==1:
            bloom=.3*brush(-29,11,9,7)+.42*brush(32,-9,6,4)
            bleed=.53*brush(2,12,16,4)
            score=np.abs(np.hypot(x+12.7,y-2.2)-10.06)
            pressure+=.86*taper(score,.37)*brush(-12,12,13,7)
        else:
            bloom=.87*brush(34,-8,7,7)+.34*brush(12,2,7,5)
            bleed=.7*brush(25,3,12,3)
            pressure+=.43*bloom
        dirt=taper(washer,2.7)*.99+taper(slot,2.3)*.84+.63*bleed+.22*bloom
        # Interrupted drags of hard grit along the two lower dogs.
        for j,(start,stop) in enumerate([
                [((-32,7),(-19,6)),((11,1),(8,7))],
                [((-31,10),(-25,-4)),((-29,9),(-24,-2)),((11,-12),(18,-6))],
                [((32,-8),(25,-4)),((-31,-6),(-19,-9)),((-31,-7),(-24,-9))]
                ][i]):
            pressure+=taper(distance(start,stop),.25+.064*j)
        data[i,:,:,0]=np.clip(pressure,0,1)
        data[i,:,:,1]=np.clip(bloom+.38*bleed,0,1)
        data[i,:,:,2]=np.clip(dirt,0,1)
    img=bpy.data.images.new('TEAL_Key and washer contact',width=n,height=n//2*3,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(data.ravel())
    img.update();img.pack()
    return img


def contact(g,i):
    a=deg(LATCH_ANGLES[i]);n=R(a);u=R(a-pi/2)
    x=g.vec('DOT_PRODUCT',g.xy,tuple(u),-2040)
    y=g.vec('DOT_PRODUCT',g.xy,tuple(n),-2040)
    uv=g.node('CombineXYZ',-1650)
    g.put(uv.inputs[0],g.span(x,-.04,.04,x=-1860))
    g.put(uv.inputs[1],g.span(y,.062,.102,i/3,(i+1)/3,x=-1860))
    field=g.node('TexImage',-1450,'Clamping and key pressure')
    field.image=CONTACT
    g.put(field.inputs[0],uv.outputs[0])
    rgb=g.node('SeparateColor',-1230)
    g.put(rgb.inputs[0],field.outputs[0])
    return tuple(rgb.outputs[j] for j in range(3))


def enamel(key,name,h,rough,dog=None):
    mat=metal(name,h,rough,.26,coat=.19)
    g=Finish(mat)
    duff=g.node('TexImage',-1640,'Oily cleaning rag')
    duff.image=WIPE;duff.projection='BOX';duff.projection_blend=.19
    g.put(duff.inputs['Vector'],g.vec('MULTIPLY',g.xy,(4.9,5.3,5.7),-1900))
    streak=g.span(duff.outputs[0],.06,.43,x=-1190)
    rub=g.attrib('bevel')
    if dog is not None:
        nick,bloom,dirt=contact(g,dog)
    else:
        nick=spots(g,HITS.get(key,[]))
        dirt=spots(g,TARNISH.get(key,[]))
    scuff=scoring(g,209.)
    chips=g.noise(4.8,5,rough=.67)
    grain=g.noise(.51,1.6)
    mill=g.noise(22.,5,rough=.61)
    wash=g.noise(63.,4)
    raw=g.add(g.mul(chips,.60),g.mul(mill,.4))
    wash_marks=g.add(g.mul(streak,.31),g.mul(wash,.65))
    edge=g.mul(rub,g.span(mill,.35,.64,.018,.127) if dog is not None else g.span(mill,.35,.64,.04,.145))
    # Tarnish rises around screw seats, with elongated traces of rusty water.
    trace=g.mul(dirt,g.span(g.add(streak,chips),.35,.87,.14,.93))
    # Grit bound in a film of gear oil. Dry haze breaks up where a tool
    # leaves a wiping mark. Slightly raised specks snag the rim light.
    loam=g.span(g.add(raw,g.mul(trace,.20)),.538,.688)
    cake=g.mul(g.span(dirt,.12,.64),g.add(g.mul(loam,.54),g.mul(trace,.93)))
    old_coat=g.span(g.add(streak,g.mul(grain,.41)),.09,.79,.051,.33)
    bite=.326 if dog is None else .287
    old=g.add(g.add(raw,edge),g.add(g.mul(nick,bite),g.mul(scuff,.171)))
    base=g.span(g.add(wash,g.mul(grain,.24)),.39,.84,.56,1.24)
    tint=g.mix(1.,h,base,-790,'MULTIPLY')
    chalk=g.add(g.span(wash_marks,.16,.68,.014,.113),old_coat)
    if dog is not None:chalk=g.mul(chalk,(.87,.81,.46)[dog])
    tint=g.mix(chalk,tint,'8E8979' if key!='deep' else '686863')
    tint=g.mix(g.span(trace,0,1,0,.644),tint,'36281E')
    tint=g.mix(g.mul(cake,.605),tint,'352A25')
    lift=g.span(old,.615,.679)
    pad=g.span(old,.668,.686)
    ferric=g.span(g.add(g.add(g.mul(nick,.27),grain),g.mul(rub,-.152)),.58,.62)
    if dog is not None:
        ferric=g.span(g.add(g.add(g.mul(bloom,.57),grain),g.mul(rub,-.119)),.718,.8)
    scrape=g.span(g.add(g.mul(scuff,.56),rub),.33,.86)
    bare=g.palette(mill,[(.21,'514640'),(.44,'746860'),(.54,'A1998C'),(.78,'D1BFB3')])
    oxide=g.palette(g.add(g.mul(grain,.56),g.mul(chips,.44)),[(.21,'2B1D1B'),(.48,'5F3025'),(.62,'964926'),(.78,'C27839')])
    primer=g.mix(lift,tint,'897A6A' if key=='pale' else '96A198',-520)
    if dog is not None:
        bare=g.mix(g.mul(scrape,.72),bare,'D2C9BB')
    g.feed('Base Color',g.mix(pad,primer,g.mix(ferric,bare,oxide),-290))
    g.feed('Metallic',g.add(.19,g.mul(pad,g.span(ferric,0,1,.68,-.03))))
    g.feed('Coat Weight',g.span(g.add(lift,cake),0,1,.22,.01))
    abrade=g.add(g.mul(pad,g.add(g.mul(ferric,.43),-.11)),g.mul(scrape,-.07))
    abrade=g.add(abrade,g.add(g.mul(streak,.118),g.mul(cake,.131)))
    g.feed('Roughness',g.add(g.span(raw,.34,.68,rough-.16,rough+.143),abrade))
    peel=g.add(g.mul(pad,-.69),g.add(g.mul(scuff,-.27),g.mul(chips,.16)))
    grit=g.mul(grain,g.add(.089,g.mul(ferric,.192)))
    peel=g.add(peel,g.add(g.mul(streak,.061),g.mul(cake,.263)))
    g.feed('Normal',g.bump(g.add(peel,grit),.31,.61))
    return mat


def smoked_glass():
    """Dark flint over a light trap. Pale neutral first reflection,
    colder, much weaker returns from the rear surface of the element.
    """
    m=metal('Pupil','151622',.056,0.,coat=.11)
    glass=m.node_tree.nodes['Principled BSDF']
    glass.inputs['Transmission Weight'].default_value=.988
    glass.inputs['IOR'].default_value=1.7
    glass.inputs['Coat IOR'].default_value=1.51
    glass.inputs['Specular Tint'].default_value=(1.,.79,.95,1.)
    return m


def coating():
    """Borosilicate meniscus, polished in the centre. Two tinted returns.
    The anti-reflection finish is colder on the air side. A fraction of the
    light scatters on the dirt that a wipe pushed up against the cell.
    """
    m=metal('Meniscus','918979',.63,.08)
    g=Finish(m)
    radius=g.radius()
    haze=g.node('TexImage',-1430,'Wipe drag')
    haze.image=WIPE
    # Nearly straight sweeps. Texture XY follows a cloth drawn in an arc
    # about the wiper's wrist. The angle is short enough to avoid a seam.
    delta=g.vec('SUBTRACT',g.xy,(0,-.155,.20),-1830)
    c=g.node('SeparateXYZ',-1650);g.put(c.inputs[0],delta)
    arc=g.op('ARCTAN2',c.outputs['Z'],c.outputs['Y'],-1400)
    length=g.vec('LENGTH',g.vec('MULTIPLY',delta,(0.,1.,1.),-1590),x=-1420)
    uv=g.node('CombineXYZ',-1200)
    g.put(uv.inputs[0],g.mul(length,6.1));g.put(uv.inputs[1],g.mul(arc,1.40))
    g.put(haze.inputs['Vector'],uv.outputs[0])
    soil=haze.outputs[0]
    tex=g.noise(.73,2)
    dust=g.span(g.add(radius,g.mul(g.noise(4.5),.014)),.057,.071)
    scuff=g.add(g.mul(dust,g.add(soil,.21)),g.mul(soil,.51))
    dirt=g.mul(g.span(tex,.37,.76,.081,.66),scuff)
    gloss=g.add(.019,g.mul(scuff,.277))
    g.feed('Roughness',g.span(soil,.0,.44,.38,.73))
    g.feed('Normal',g.bump(tex,.059,.32))
    refl=g.node('BsdfAnisotropic',-460,'Thin-film return')
    side=g.node('NewGeometry',-1180).outputs['Backfacing']
    # Suppressed warm wavelengths at normal incidence, a slightly
    # bluer return further out. Only the light reflected from the hall
    # sees this tint, the transmission path stays nearly neutral.
    geo=g.node('NewGeometry',-1600)
    angle=g.vec('DOT_PRODUCT',geo.outputs['Normal'],geo.outputs['Incoming'],-1390)
    fres_tint=g.palette(angle,[(0.,'9E87C5'),(.67,'9670EC'),(.862,'50A8FC'),
                               (.93,'48F7EA'),(1.,'96FABB')],-1100)
    back=g.palette(angle,[(0.,'C23BFA'),(.94,'BF5DFF'),(1.,'7D7FFC')],-1100)
    g.put(refl.inputs['Color'],g.mix(side,fres_tint,back))
    g.put(refl.inputs['Roughness'],g.add(gloss,g.mul(side,.034)))
    fres=g.node('Fresnel',-450)
    fres.inputs[0].default_value=1.506
    glass=g.node('BsdfRefraction',-420)
    glass.inputs['Color'].default_value=(.972,.995,.996,1.)
    glass.inputs['Roughness'].default_value=.009
    glass.inputs['IOR'].default_value=1.506
    through=g.node('BsdfTransparent',-340)
    def mix(a,b,w,x):
        n=g.node('MixShader',x)
        for i,v in enumerate((w,a,b)):g.put(n.inputs[i],v)
        return n.outputs[0]
    fade=g.span(side,0,1,1.33,.84)
    result=mix(glass.outputs[0],refl.outputs[0],g.mul(fres.outputs[0],fade),80)
    result=mix(result,g.bs.outputs[0],dirt,320)
    shadow=g.node('LightPath',140).outputs['Is Shadow Ray']
    result=mix(result,through.outputs[0],shadow,560)
    out=g.nt.nodes['Material Output'];out.location.x=765
    g.put(out.inputs['Surface'],result)
    return m


def lightpipe(name,h,power):
    m=metal(name,h,.38,.12,power)
    g=Finish(m)
    mottled=g.noise(2.8,4)
    scuff=scoring(g)
    wear=g.span(g.add(mottled,g.mul(scuff,.82)),.28,.82,.055,.68)
    g.feed('Base Color',g.mix(wear,'214D42','373329'))
    g.feed('Emission Color',g.mix(wear,h,'154332'))
    g.feed('Normal',g.bump(scuff,.038,.46))
    return m


def materials():
    import supplied, assets
    m,blue,cap,steel,light=B.PALETTE[TEAL]
    global SCRATCHES,WIPE,CONTACT
    CONTACT=contact_map()
    WIPE=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    WIPE.name='TEAL_Wipe'
    WIPE.colorspace_settings.name='Non-Color'
    SCRATCHES=bpy.data.images.load(assets.path('acg_scratches003','opacity'),check_existing=False)
    SCRATCHES.name='TEAL_Abrasion'
    SCRATCHES.colorspace_settings.name='Non-Color'
    M.clear()
    M.update(key0=enamel('pale','First clip',cap,.36,0),
             key1=enamel('paint','Serviced clip','459E90',.35,1),
             key2=enamel('paint','Keeper','2B8F80',.31,2))
    M.update(paint=enamel('paint','Sea green',m,.34),
             deep=enamel('deep','Underwing',blue,.38),
             pale=enamel('pale','Bone',cap,.39),
             mach=metal('Manganese',steel,.31,.80),
             lip=metal('Black lacquer','282930',.32,.72),
             edge=metal('Stainless','ABA59D',.24,.9),
             nickel=metal('Drawn nickel','999895',.27,.72),
             iron=metal('Brushed steel','706761',.34,.88),
             brass=bronze(),chrome=brightwork(),
             bearing=abraded(metal('Graphited bronze','795431',.476,.64),.476,True),
             gunmetal=abraded(metal('Oxidised steel','51565B',.404,.78),.404,True),
             zinc=zinc(),
             seal=metal('Rubbed elastomer','222123',.56,.04),
             black=metal('Flock','111315',.75,.02),
             oxide=metal('Oxide','793C24',.69,.18),
             glass=coating(),
             dome=smoked_glass(),
             mint=metal('Backlight',light,.31,.24,BACKLIGHT),
             guide=lightpipe('Transfer',light,SIDE_RIM),
             chin=lightpipe('Lower lightpipe',light,CHIN),
             leaf=lamella(),
             vein=metal('Feather edge','537B70',.215,.86))
    for name in ('mach','iron','lip','seal','edge','nickel','oxide'):
        abraded(M[name], M[name].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value,
                name in ('mach','edge','lip'),name in ('lip','mach'))
    if Path(os.environ['FILM_ROOT']).joinpath('assets/supply/TEAL.json').exists():
        M['rust']=supplied.take('TEAL',lambda name: assets.pbr('TEAL_Ferrous', name),blued_steel)
    else:
        M['rust']=blued_steel()

# Mesh tools ----------------------------------------------------------------


def axes(n):
    n=V(n).normalized()
    u=(Z.cross(n) if abs(n.z)<.995 else Y.cross(n)).normalized()
    return n,u,n.cross(u)


def R(a):
    return cos(a)*Y+sin(a)*Z


def spline(points,steps=6):
    ps=list(map(V,points))
    for i,(a,b) in enumerate(zip(ps,ps[1:])):
        m0=.5*(b-ps[max(0,i-1)])
        m1=.5*(ps[min(len(ps)-1,i+2)]-a)
        for j in range(steps):
            t=j/steps
            yield a+(b-a)*(t*t*(3-2*t))+(t*(1-t))*((1-t)*m0-t*m1)
    yield ps[-1]


class Tool:
    """Batch the pieces of one rigid assembly. Indices remain local to it."""
    def __init__(self,name,parent='HEAD'):
        self.name='TEAL_'+name
        self.parent=parent
        self.vert=[];self.faces=[];self.mi=[];self.mats=[];self.knocks=[]
    def add(self,p):
        self.vert.append(tuple(V(p)*U))
        return len(self.vert)-1
    def face(self,idx,m):
        if m not in self.mats:self.mats.append(m)
        self.faces.append(tuple(idx));self.mi.append(self.mats.index(m))
    def join(self,a,b,m,wrap=True):
        for i in range(0 if wrap else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),m)
    def turn(self,m,c,n,profile,N=40,hole=False,span=None,uv=None):
        # profile is [(axial distance from c, radius)] back to front on outside,
        # returning along the bore if hole=True.
        c=V(c)
        n,u,v=axes(n) if uv is None else (n,*uv)
        a,b=(0,2*pi) if span is None else span
        ray=[u*cos(a+(b-a)*i/N)+v*sin(a+(b-a)*i/N) for i in range(N+(span is not None))]
        loops=[]
        for d,r in profile:
            loops.append([self.add(c+d*n+r*w) for w in ray])
        for i in range(0 if hole else 1,len(loops)):
            self.join(loops[i-1],loops[i],m[i] if isinstance(m,list) else m,span is None)
        if not hole:
            self.face(loops[0][::-1],m);self.face(loops[-1],m)
        if span:
            if isinstance(m,list):m=m[0]
            self.face([p[0] for p in loops],m)
            self.face([p[-1] for p in loops][::-1],m)
    def milled(self,c,n,N,profile,span=None):
        self.turn([m for x,r,m in profile],c,n,[(x,r) for x,r,m in profile],N,True,span)
    def disc(self,m,c,n,r,h,b=.3,N=36):
        d=h*.5;b=min(d*.89,b,r*.35)
        p=[(-d,r-b),(-d+b,r),(d-b,r),(d,r-b)] if b else [(-d,r),(d,r)]
        self.turn(m,c,n,p,N)
    def ring(self,m,c,n,r,ri,h,b=.3,N=40,span=None):
        d=h*.5;b=min(d*.88,b,(r-ri)*.38)
        p=[(-d,r-b),(-d+b,r),(d-b,r),(d,r-b),(d,ri+b),(d-b,ri),(-d+b,ri),(-d,ri+b)] if b else [(-d,r),(d,r),(d,ri),(-d,ri)]
        self.turn(m,c,n,p,N,True,span)
    def tube(self,m,points,r,N=10):
        ps=list(map(V,points))
        u=axes(ps[1]-ps[0])[1];prev=None
        for i,p in enumerate(ps):
            z=(ps[min(i+1,len(ps)-1)]-ps[max(i-1,0)]).normalized()
            v=z.cross(u).normalized();u=v.cross(z)
            rad=r(i/(len(ps)-1)) if callable(r) else r
            loop=[self.add(p+rad*(u*cos(j*2*pi/N)+v*sin(j*2*pi/N))) for j in range(N)]
            if prev is not None:self.join(prev,loop,m)
            else:self.face(loop[::-1],m)
            prev=loop
        self.face(prev,m)
    def plate(self,m,c,u,v,h,outline,holes=()):
        c=V(c);n=u.cross(v).normalized()
        rings=[]
        for i,p in enumerate((outline,*holes)):
            if (sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1]))<0)!=(i>0):
                p=p[::-1]
            rings.append([V(t) for t in p])
        points=[];front=[];back=[]
        for loop in rings:
            vs=[c+x*u+y*v for x,y in loop]
            a=[self.add(p-.5*h*n) for p in vs]
            b=[self.add(p+.5*h*n) for p in vs]
            self.join(a,b,m)
            points.extend(loop);front.extend(b);back.extend(a)
        if not holes:
            self.face(front,m);self.face(back[::-1],m)
        else:
            for i,j,k in geometry.tessellate_polygon(rings):
                if (points[j]-points[i]).cross(points[k]-points[i])<0:j,k=k,j
                self.face([front[i],front[j],front[k]],m)
                self.face([back[k],back[j],back[i]],m)
    def box(self,m,c,d,u=Y,v=Z):
        x,y,h=d[1]*.5,d[2]*.5,d[0]
        self.plate(m,c,u,v,h,[(-x,-y),(x,-y),(x,y),(-x,y)])
    def file_back(self,p,n,depth,metal='zinc'):
        # Skids leave a flat through the pre-existing radius. Work in local
        # millimetres and break the plane into a few small, unequal facets.
        n=V(n).normalized()
        if metal not in self.mats:self.mats.append(metal)
        self.knocks.append(((V(p)-n*depth)*U,n,self.mats.index(metal)))
    def expose_metal(self,bm,surface):
        for point,n,idx in self.knocks:
            op=bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                         dist=1.e-7,plane_co=point,plane_no=n,clear_outer=True)
            edges=[e for e in op['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and e.is_boundary]
            if not edges:continue
            caps=bmesh.ops.holes_fill(bm,edges=edges,sides=0)
            for f in caps['faces']:
                f.material_index=idx
                f[surface]=1.
            bm.normal_update()
    def make(self,bevel=0,translate=None,sharp=39):
        name=self.name
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.vert,[],self.faces)
        for m in self.mats:me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.mi)
        if bevel:
            bm=bmesh.new();bm.from_mesh(me)
            bmesh.ops.dissolve_limit(bm,angle_limit=.006,verts=list(bm.verts),edges=list(bm.edges))
            bm.normal_update()
            layer=bm.faces.layers.float.new('TEAL_bevel')
            edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.29]
            out=bmesh.ops.bevel(bm,geom=edges+list(bm.verts),offset=bevel*U,segments=3,material=-1,profile=.52,affect='EDGES',clamp_overlap=True, harden_normals=False)
            for f in out['faces']:f[layer]=1.
            self.expose_metal(bm,layer)
            bm.to_mesh(me);bm.free()
        me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
        me.set_sharp_from_angle(angle=deg(sharp))
        me.update()
        ob=bpy.data.objects.new(name,me)
        B.collection(TEAL).objects.link(ob)
        if isinstance(self.parent,str):
            B.attach(ob,TEAL,self.parent)
        else:ob.parent=self.parent
        if translate is not None:ob.location=V(translate)*U
        # All parts of the cartridge, including the window, set to one
        # depth in the shroud. Registration is at the vertex of the cover.
        if name.startswith('TEAL_Lens'):
            ob.location.x+=(.5*DEPTH-COVER_X-RISE)*U
        if bevel:
            mod=ob.modifiers.new('TEAL_Die normals','WEIGHTED_NORMAL')
            mod.keep_sharp=True;mod.weight=54
        return ob


def slot(cx,cy,r,half,N=7):
    return [(cx+s*half+s*r*cos(pi*(i/N-.5)),cy+s*r*sin(pi*(i/N-.5)))
            for s in (1,-1) for i in range(N+1)]

# Optical cartridge ---------------------------------------------------------


def sag(x,power=ASPHERE):
    return (1-power)*x*x+power*x**7


def slope(x):
    return (2*(1-ASPHERE)*x+7*ASPHERE*x**6)*RISE/COVER_R


def front(r):
    return COVER_X+RISE*(1.-sag(r/COVER_R))


def dome(tool,m,r,base,rise):
    R0=(r*r+rise*rise)/(2*rise)
    angle=acos((R0-rise)/R0)
    if m!='glass':
        profile=[(base+rise-R0*(1-cos(a)),R0*sin(a)) for a in (angle*k/23 for k in range(23,0,-1))]
        tool.turn(m,(0,0,0),X,profile,112)
        return
    # A 4.67 mm crown. Flatter back throws a separate, violet return.
    def arc(height,count,power=ASPHERE):
        return [(height*(1-sag(x,power)),r*x) for x in (1.-(1-j/count)**1.32 for j in range(1,count+1))]
    rear=[(base-2.12+d,y) for d,y in arc(rise-2.55,32,INNER_CURVE)]
    outer=[(base+d,y) for d,y in arc(rise,35)]
    tool.turn(m,(0,0,0),X,rear+outer[::-1],BARREL_SEGMENTS)


def barrel():
    b=Tool('Lens_Barrel')
    o=V((0,0,0))
    N=BARREL_SEGMENTS
    b.turn('mach',o,X,[(28,73),(31,82),(54,88),(61,94),(73,94),(74,93),(75,88),(84,88),(85,94),(93,94),(94,93),(94,81),(91,80),(86,80),(86,67),(80,63),(72,63),(69,42),(60,42),(60,28),(28,28)],N,True)
    b.ring('seal',X*79,X,89,80,6,1,N)
    b.ring('deep',X*66,X,96,92,7,1,N)
    b.ring('brass',X*83,X,90,87,1.6,.25,N)
    b.ring('lip',X*95,X,92,83,5,.6,N)
    b.ring('guide',X*98.2,X,90.56,82,3.86,.64,N)
    b.ring('mach',X*102,X,90,81,5,.5,N)
    b.ring('mint',X*103.35,X,78,44,2.1,.3,N)
    b.ring('black',X*100,X,43.95,36,9,.3,128)
    b.ring('lip',X*104.6,X,45,41.5,1,.2,120)
    # A short flocked cone prevents the guide from shining into the
    # objective. The knife edge sits behind the moving diaphragm.
    b.turn('black',o,X,[(94,36.8),(104.8,36.22),(108.24,34.84),
                         (108.31,34.49),(108.12,34.13),(105.7,34.19),
                         (105.3,35.26),(104.15,34.43),(103.7,35.42),
                         (102.68,34.84),(102.31,35.41),(94,35.8)],120,True)
    # Fixed sleeve and fibre-lined seat. The lens cell runs inside the
    # sleeve with 0.15 mm radial clearance.
    b.ring('black',X*90,X,38,32.50,7,.8,100)
    b.ring('mach',X*85,X,34.27,32.41,19.,.25,100)
    b.ring('chin',X*91,X,96,93,5,1,56,(deg(232),deg(311)))
    b.make()
    b=Tool('Lens_Rear carrier')
    b.turn('mach',(0,0,0),X,[(87,78),(88,81.5),(91,81.5),(92,79),(92,37),(87,37)],84,True)
    b.make()
    b=Tool('Lens_Pupil')
    # Inner lens and nested knife-edge stops. Keep the back wall black
    # even when a lamp comes over the shoulder into the acceptance cone.
    dome(b,'dome',28.62,92.74,15.38)
    b.disc('black',X*72,X,19.6,3.82,.46,72)
    b.turn('black',(0,0,0),X,[(71.45,29.4),(92.68,29.4),(92.68,26.6),
            (91.4,25.9),(90.,27.7),(87.9,23.45),(87.4,23.45),
            (86.52,25.95),(84.2,19.8),(83.4,19.8),(82.71,24.9),
            (80.9,16.7),(79.8,16.7),(78.,19.9),(75.,14.2),(71.45,14.2)],96,True)
    b.turn('black',(0,0,0),X,[(78,31.94),(78.5,32.26),(95.62,32.26),(95.82,32.),
              (96.8,31.1),(96.1,30.7),(96.85,29.55),(96,28.3),
              (95.25,27.1),(94.35,27.39),(92.72,28.83),(92.5,29.36),(78,29.36)],100,True)
    lens=b.make()
    focus_pull(lens)
    b=Tool('Lens_Window')
    dome(b,'glass',COVER_R,COVER_X,RISE)
    b.make()


def focus_pull(lens):
    # Following the shuttle up from the hand requires a few mm of travel.
    # Measure from the centre of the group. The near-focus servo hands
    # back to the far stop as the shuttle leaves the hand at service.
    home=lens.location.x
    if B.SHOT not in ('S2','S3'):return
    focal=.033
    for f,t in B.frames():
        near=B.ramp(t,B.T(77),B.T(85))*(1-B.ramp(t,B.T(143),B.T(151)))
        shift=0.
        if near:
            d=(B.point(TEAL,'HEAD',t,(.085,0,0))-B.shuttle(t)[0]).length
            shift=near*focal*focal/(max(.355,d)-focal)
        lens.location.x=home+shift
        lens.keyframe_insert('location',index=0,frame=f)
    B.linear(lens)


def diaphragm():
    # Sixteen sprung leaves. The leading edge is a circular arc, tangent
    # at the minimum aperture. Each blade climbs above the next one.
    start,end=(B.story('S2',frame) for frame in IRIS_WINDOW)
    # The indexing spring takes up its last fraction of a millimetre
    # of lash after the pinion brakes. End to end remains half a second.
    brake=end-2./B.FPS
    def stop(t):
        return 1.028*B.ramp(t,start,brake)-.028*B.ramp(t,brake,end)
    travel=[(.5*k,-IRIS_THROW*stop(B.now(.5*k))) for k in range(2*B.N+3)]
    for j in range(LEAVES):
        theta=2*pi*j/LEAVES
        b=Tool('Lens_Vane %02d'%(j+1))
        origin=70*Y
        prev=None; distance=[]
        for i in range(57):
            a=-1.23*(i/56)**1.52
            ang=a+.770
            r=104.5*cos(ang)-sqrt(73**2-(104.5*sin(ang))**2)
            w=min(43.,68.30+7.2*B.ramp(a,-.33,-.03)-r)
            # A conical stack of rolled 0.20 mm blades. Parameterise the
            # bright fillet in millimetres normal to the curved cutting edge.
            x=a*.92
            t=sqrt(1-(104.5*sin(ang)/73)**2)
            t=max(.24,t)
            loop=[b.add(X*(x+z)+R(a)*(r+d)-origin) for z,d in
                  [(.015,0),(.093,.068/t),(.11,.135/t),(.11,w),
                   (.022,w+.08),(-.09,w),(-.09,0)]]
            distance += [0,.068,.135,w*t,w*t,w*t,0]
            if prev:
                for k in range(7):
                    b.face((loop[k-1],loop[k],prev[k],prev[k-1]),'leaf' if k in (3,4) else 'vein')
            else:b.face(loop,'leaf')
            prev=loop
        b.face(prev[::-1],'vein')
        # A thin brazed bearing receives the front pivot.
        b.ring('iron',X*.231,X,2.16,1.145,.281,.037,18)
        distance.extend([0]*(len(b.vert)-len(distance)))
        ob=b.make(translate=110*X+70*R(theta))
        field=ob.data.attributes.new('TEAL_edge','FLOAT','POINT')
        field.data.foreach_set('value',distance)
        if B.SHOT=='S2':
            for f,angle in travel:
                ob.rotation_euler.x=theta+angle
                ob.keyframe_insert('rotation_euler',index=0,frame=f)
            B.linear(ob)
        else:
            ob.rotation_euler.x=theta+travel[0][1]


def bezel():
    # A turned retaining ring with pairs of opposed spanner slots. The ring
    # beneath shows through the empty keyways. No opaque face across the bore.
    b=Tool('Lens_Retainer')
    n=BARREL_SEGMENTS
    o=V((0,0,0))
    # A softly crowned face between two proud, polished shoulders. The same
    # reflection breaks over the chamfer, bright land, channel and inner lip.
    b.milled(o,X,n,[
        (101,88,'mach'),(102,89,'rust'),(114,89,'rust'),(118.5,87,'rust'),
        (119.98,86.04,'mach'),(120.65,85.46,'rust'),(120.98,84.86,'chrome'),
        (121.05,84.46,'chrome'),(121.05,82.85,'rust'),(120.94,82.55,'rust'),
        (120.53,82.43,'mach'),(119.18,82.43,'black'),(119.18,79.22,'black'),
        (120.33,79.22,'lip'),(120.7,79.08,'chrome'),(120.88,78.77,'chrome'),
        (121.0,78.24,'chrome'),(121.08,77.42,'rust'),(121.11,76.66,'rust'),
        (121.06,75.17,'rust'),(120.92,74.1,'rust'),(120.72,73.5,'rust'),
        (120.5,73.12,'chrome'),(120.27,72.92,'lip'),(120.26,72.05,'lip'),
        (120.13,71.81,'iron'),(119.88,71.69,'iron'),(118.92,71.69,'lip'),
        (118.92,68.6,'lip'),(118.6,68.3,'mach'),(115,68.3,'mach'),
        (115,79,'mach'),(101,79,'mach')])
    b.ring('black',119.3*X,X,82.42,79.25,.45,.07,n)
    b.ring('lip',119.17*X,X,71.69,68.54,.73,.1,n)
    b.turn('brass',o,X,[(114.6,67.83),(115.,68.51),(120.19,68.51),
            (120.97,68.37),(121.41,68.03),(121.62,67.42),(121.55,66.89),
            (121.14,65.4),(120.8,64.86),(120.25,64.53),(119.46,64.4),
            (115.05,64.4),(114.6,64.86)],n,True)
    b.ring('seal',X*116,X,65.35,63.45,6,.45,n)
    b.ring('mach',X*113.1,X,64.42,62.45,3.,.51,n)
    b.ring('black',X*112,X,78,62,3,.45,n)
    b.ring('iron',X*115.35,X,63.41,62.6,.41,.098,n)
    b.ring('brass',X*121.08,X,84.2,83.91,.29,.04,n)
    b.make()
    b=Tool('Lens_Keyways')
    angles=sorted([deg(12+i*60+j*3.4) for i in range(6) for j in range(3)])
    for a,d in zip(angles,angles[1:]+[angles[0]+2*pi]):
        b.milled(o,X,max(4,int((d-a)*28)),[
               (119.48,82.28,'lip'),(120.47,82.28,'lip'),(120.78,82.09,'iron'),
               (120.91,81.84,'iron'),(120.98,81.52,'lip'),(120.95,81.14,'lip'),
               (120.66,79.83,'lip'),(120.52,79.52,'chrome'),
               (120.35,79.35,'mach'),(119.48,79.35,'lip')],(a+.010,d-.010))
    # A slightly proud interrupted gasket, visible even in profile.
    for i in range(6):
        a=deg(12+i*60)
        b.ring('seal',X*112.8,X,89.94,88.66,3.39,.39,28,(a+.01,a+deg(59)))
        b.ring('lip',X*98.43,X,91.28,87.2,3.8,.3,6,(a-.027,a+.027))
    b.make()


def reticle():
    """The pressure spring holds the pivot saddles down. A relieved lip
    leaves only the curled ends tucked inside the outer shadow of the bore.
    """
    b=Tool('Lens_Fingers')
    for i in range(LEAVES):
        a=2*pi*i/LEAVES
        u=R(a);v=X.cross(u)
        outline=[(59.4,-.88),(59.9,-1.52),(61.6,-2.25),(63.8,-3.27),
                 (65.,-3.3),(65.,3.3),(63.8,3.27),(61.6,2.25),
                 (59.9,1.52),(59.4,.88)]
        b.plate('mach',X*112.30,u,v,.61,outline)
    b.make(.15)
    b=Tool('Lens_Spider')
    b.turn('lip',(0,0,0),X,[(112.66,63),(113.4,63),(113.56,62.5),
           (113.56,60.9),(113.44,60.64),(112.85,60.64),(112.66,60.9)],160,True)
    for i in range(LEAVES):
        a=2*pi*i/LEAVES
        pos=R(a)*61.28+X*113.49
        b.disc('iron',pos,X,.62,.33,.09,12)
        b.disc('black',pos+X*.184,X,.31,.16,.04,8)
    b.make()


def journals():
    b=Tool('Lens_Trunnions')
    rng=random.Random(SEED+11)
    for j in range(LEAVES):
        p=70*R(2*pi*j/LEAVES)
        b.turn('mach',p,X,[(110.21,1.1),(119.4,1.1),(119.92,1.49),
               (120.37,1.48),(120.62,1.26)],18)
        r=rng.uniform(.81,.97)
        b.disc('brass' if j%5 else 'iron',p+X*120.59,X,r,.45,.11,16)
        b.disc('black',p+X*120.826,X,.44,.13,.035,10)
    b.make()


# Castings, louvers and counterweight ---------------------------------------


def shroud():
    """Short flared mask, a backbone with an open throat, and vented cheeks."""
    # Front casting, notched along the top under the brow. A smaller nested
    # plate registers it to the body and leaves a sliver of exposed seal.
    w=WIDTH/2;h=HEIGHT/2
    profile=[(-w,8),(-99,35),(-59,h-5),(-43,h-5),(-37,h),(36,h),
             (41,h-5),(58,h-5),(103,35),(w,14),(w,-15),(59,-h),
             (-57,-h),(-w,-17)]
    b=Tool('Escutcheon')
    b.plate('paint',X*46,Y,Z,11,profile)
    b.plate('deep',X*33,Y,Z,11,[(y*.973,z*.97) for y,z in profile])
    b.file_back((51.5,58,105),(1.,.406,.37),1.78)
    b.file_back((51.5,58,105),(.38,.59,.60),1.65,'iron')
    b.file_back((51.5,-59,105),(1.,-.63,.51),1.52)
    b.file_back((51.5,36,110),(1.,.22,1.18),1.06,'edge')
    b.make(1.54)
    b=Tool('Spacer')
    b.plate('seal',X*39,Y,Z,4,[(y*.967,z*.962) for y,z in profile])
    b.make(.48)
    b=Tool('Cowl')
    # The rear cant is important on the return glance. Open under the trunnion.
    b.plate('deep',Z*1,-X,Z,106,[(-31,96),(21,96),(46,79),(67,69),(67,-17),
                                (17,-24),(5,-37),(-11,-70),(-31,-77)])
    b.plate('paint',Z*1,-X,Z,118,[(-30,101),(36,101),(47,92),(47,86),(-30,86)])
    b.make(1.65)
    b=Tool('Bell')
    b.turn('mach',(0,0,0),X,[(2,54),(4,72),(10,81),(14,84),(26,88),(34,88)],96)
    b.turn('lip',(0,0,17),X,[(-85,44),(-78,52),(-65,54),(-39,51),(-26,50),(15,57)],72)
    b.ring('iron',X*22,X,87,83,3.5,.67,80)
    b.ring('lip',X*14,X,86,82,4,.72,80)
    b.make()
    # A pair of folded tool cheeks and shutter vents, biased to the lit side.
    for sign in (1,-1):
        cheek(sign)
    balance()


def cheek(sign):
    b=Tool('Casing '+('Port' if sign>0 else 'Starboard'))
    p=V((-2,sign*72,0))
    outline=[(-33,57),(-17,72),(21,70),(54,46),(60,19),(45,-18),(13,-39),
             (1,-58),(-14,-71),(-34,-72)]
    b.plate('mach',p,-X,Z,23,outline)
    b.make(2.1)
    b=Tool('Cheek')
    # Chamfered silhouette narrows towards the counterweight.
    profile=[(-37,62),(-23,80),(7,76),(26,64),(50,35),(50,1),
             (10,-47),(-7,-74),(-36,-78)]
    b.plate('paint',V((0,sign*83,1)),-X,Z,9,profile)
    b.make(1.85)
    b=Tool('Fins')
    for k in range(4):
        p=V((-43-4*k,0,11+k*2))
        b.ring('mach' if k!=2 else 'iron',p,X,78-k*2,55,2.5,.46,48,
               (deg(-23 if sign>0 else 112),deg(67 if sign>0 else 202)))
    b.make()
    # A dark, triangular inlet narrowing downwards. Blades sit behind the
    # front plate so there is still a depth cue at the grazing angle of S6.
    uv=V((-.971,sign*.239,0)).normalized()
    n=uv.cross(Z)*sign
    p=V((4,sign*99,2))
    outline=[(-34,-54),(-32,-66),(-20,-68),(-8,-55),(30,-7),(30,24),
             (22,41),(-11,66),(-32,64),(-35,41)]
    slit=[(-21,24),(-15,30),(15,30),(22,23),(22,11),(6,-17),(-10,-32),(-18,-29),(-21,-20)]
    b=Tool('Inlet')
    holes=[slit] if sign>0 else []
    b.plate('paint',p,uv,Z,7.4,outline,holes)
    b.make(1.53)
    b=Tool('Recess')
    b.plate('black',p-10*n,uv,Z,3.,[(x*1.13,y*1.24) for x,y in slit])
    if sign>0:
        louvers(b,p,uv,n,slit)
    else:
        b.disc('deep',p+n*3.5,n,19,6,1,52)
        b.ring('iron',p+n*6.7,n,14,10,2,.41,46)
    b.make(.24)


def louvers(b,p,u,n,slit):
    """An expanded steel filter behind three folded steel vanes.
    Each open port has its own rolled lip. The bottom one seats in the sill.
    """
    # Return the liner up to the inside of the cut-out. Buttress on one side.
    duct=Tool('Duct')
    for q,r in zip(slit,slit[1:]+slit[:1]):
        center=((q[0]+r[0])*u+(q[1]+r[1])*Z)*.5
        d=(q[0]-r[0])*u+(q[1]-r[1])*Z
        across=n.cross(d).normalized()
        duct.box('mach',p+center-n*3.,(10.2,d.length+.4,.81),
                 d.normalized(),across)
    duct.make(.21)
    sill=[(-21,-14),(-19,-29),(-10,-33),(7,-16),(9,-10),(-21,-10)]
    b.plate('lip',p-3.8*n,u,Z,6.1,sill)
    for i in range(VENTS):
        width=(45,40,32)[i];v=(17.6,3,-11.4)[i];x=(.4,-2,-5.6)[i]
        slant=deg((19,22,18)[i])
        up=Z*cos(slant)+n*sin(slant)
        q=p+v*Z+u*x-n*3.4
        b.box('lip',q,(8.1,width,1.54),u,up)
        lip=q+(n*cos(slant)-Z*sin(slant))*3.79
        b.box('iron',lip,(1.43,width,1.5),u,up)
        # Dark heads of the lips wear to nickel where they are wiped.
        b.box('iron' if i else 'edge',lip+n*.55+up*.51,(.56,width,.57),u,up)
    # Extruded diamond strand, clipped against the metal throat.
    def clipped(x,y,dx,dy):
        bounds=(-65.,65.)
        for q,r in zip(slit,slit[1:]+slit[:1]):
            tx=r[0]-q[0];ty=r[1]-q[1]
            m=ty*dx-tx*dy
            h=ty*(x-q[0])-tx*(y-q[1])
            if abs(m)<1.e-5:
                if h<0:return
                continue
            if m>0:bounds=(max(bounds[0],-h/m),bounds[1])
            else:bounds=(bounds[0],min(bounds[1],-h/m))
        if bounds[0]+.28>bounds[1]:return
        return bounds
    b=Tool('Lattice')
    for sign in (1,-1):
        for i in range(-17,19):
            x=i*3.3
            bounds=clipped(x,0.,sign*.51,1.)
            if not bounds:continue
            low,high=bounds
            count=int((high-low)/2.4)+2
            points=[]
            for j in range(count+1):
                z=B.mix(low,high,j/count)
                t=x+z*sign*.51
                w=p+u*t+Z*z-n*(7.79+sign*.11)
                points.append(w)
            b.tube('mach' if i%4 else 'lip',points,.34,4)
    b.make()


def balance():
    # Short tapered rear weight sliding inside a fixed cover.
    p=Z*17
    b=Tool('Isolator')
    b.turn('seal',p,X,[(-96,55),(-88,60),(-85,65),(-81,65),(-77,57),
                       (-64,57),(-59,62),(-56,62),(-52,55),(-48,55)],68)
    b.ring('iron',p-X*76,X,68,58,4.8,.8,68)
    b.ring('deep',p-X*64,X,67,55,5,.72,72)
    b.make()
    profile=[(-81,16),(-58,61),(-25,73),(38,73),(57,64),(83,19),(83,-11),
             (67,-42),(47,-67),(-43,-67),(-69,-39),(-81,-19)]
    b=Tool('Slipper')
    # Back cover has a full-depth counterbore. A stationary rubber skirt
    # closes the slit around the sprung mass through its ±1.35 mm stroke.
    bore=[(62.5*cos(i*pi/48),62.5*sin(i*pi/48)) for i in range(96)]
    b.plate('pale',p-X*99,Y,Z,33,profile,[bore])
    b.plate('deep',p-X*79,Y,Z,6,[(y*.98,z*.965) for y,z in profile])
    b.make(2.28)
    b=Tool('Pocket')
    b.ring('seal',p-X*112.4,X,63.4,61.7,6.27,.36,104)
    b.disc('iron',p-X*97.6,X,63.7,22.7,1.,92)
    b.disc('seal',p-X*109.36,X,61.7,1.25,.34,92)
    b.make()
    b=Tool('Counterweight')
    b.turn('mach',p,X,[(-DEPTH*.5,35),(-127,41),(-125,50),(-120,57),(-110,57)],84)
    b.ring('pale',p-X*121,X,58,43,9.3,1.3,80)
    b.ring('iron',p-X*126,X,43,39,3,.54,60)
    b.ring('seal',p-X*116,X,60,56,2.5,.46,70)
    b.make()
    b=Tool('Balance rail')
    for s in (1,-1):
        v=V((-96,s*81,20))
        b.plate('paint',v,-X,Z,7,[(-17,-21),(-12,-32),(1,-37),(16,-21),(16,17),
                                          (5,31),(-17,24)])
    b.make(1.3)
    # The locking carrier is rigid. Compliant rear pad translates under
    # acceleration, just enough to let the sprung mass catch up at a stop.
    pad=bpy.data.objects['TEAL_Counterweight']
    follow=0.;speed=0.;k=34.**2
    vals=[]
    rate=120;start=int(B.now(0)*rate)-rate;end=int(B.now(B.N+1)*rate)+2
    for j in range(start,end):
        t=j/rate
        a=B.track(B.LOOK[TEAL],t-1/rate)[1]
        c=B.track(B.LOOK[TEAL],t)[1]
        e=B.track(B.LOOK[TEAL],t+1/rate)[1]
        accel=deg(a+e-2*c)*rate*rate
        speed+=(-accel*.075-k*follow-20*speed)/rate
        follow+=speed/rate
        vals.append(.00135*tanh(follow/.00135))
    for f,t in B.frames():
        u=t*rate-start;i=int(u)
        pad.location.z=B.mix(vals[i],vals[i+1],u-i)
        pad.keyframe_insert('location',index=2,frame=f)
    B.linear(pad)


# Fasteners and lens clamps -------------------------------------------------


def hexbolt(b,p,n,r,basis):
    """Old zinc-plated flange screw. The cap has three forged head marks
    and a knocked corner. The circular die cut becomes hex at full height.
    """
    u,v=basis
    prof=[]
    # 12 vertices/corner sector. Small radiused flats near the vertices.
    count=12
    fillet=.034
    for k in range(6):
        a=pi*k/3
        for j in range(count):
            d=(j-count*.5)/count
            a0=a+d*pi/3
            normal=cos(a0)*u+sin(a0)*v
            radius=cos(pi/6)/cos((.5-abs(d))*pi/3)
            if not j:radius-=fillet
            if k==1 and j<=2:radius-=.046*(3-j)/3
            prof.append((normal,radius))
    prev=None
    for offset,rim,fac in [(.27,.76,0),(.286,1.078,0),(.338,1.11,0),(.407,1.11,0),
                           (.445,1.04,0),(.47,1.055,1),(.781,1.055,1),(.826,1.,1.),
                           (.848,.927,1.),(.85,.873,.88)]:
        now=[b.add(p+r*(offset*n+ray*rim*(1.+fac*(s-1)))) for ray,s in prof]
        if prev:
            for k in range(len(now)):
                # A spanner slips over the first few degrees of the flat,
                # cutting through the dulled passivation on two corners.
                side=k//count
                exposed=(side in (1,4) and (k%count)<=3 and .46<offset<.84)
                if .78<offset<.83 and side==2:exposed=True
                b.face((prev[k-1],prev[k],now[k],now[k-1]),'chrome' if exposed else 'zinc')
        else:b.face(now[::-1],'zinc')
        prev=now
    b.face(prev,'zinc')
    for j in range(3):
        a=pi*j*(2/3)+.46
        rad=cos(a)*u+sin(a)*v
        # Forged in during heading. Partly knocked off by the socket.
        b.tube('zinc',[p+.849*r*n+r*k*rad for k in (.256,.31,.549,.606)],
               lambda t:.021*r*(.2+sin(t*pi)),6)


def socket(b,p,n,r,basis):
    # A round cap and a real socket. A single darker ring at the broach.
    u,v=basis
    count=24
    profile=[]
    for i in range(count):
        a=2*pi*i/count
        rr=cos(pi/6)/cos((.5-(i%4)/4)*pi/3)
        profile.append((u*cos(a)+v*sin(a),rr))
    first=prev=None
    for x,rad,fac,mat in [(.272,.91,0,'mach'),(.344,.964,0,'iron'),
            (.699,.964,0,'iron'),(.789,.914,0,'iron'),(.824,.831,0,'iron'),
            (.825,.524,1,'iron'),(.761,.435,1,'zinc'),(.34,.435,1,'lip')]:
        now=[b.add(p+r*(n*x+w*rad*(1+fac*(rho-1)))) for w,rho in profile]
        if prev:b.join(prev,now,mat)
        else:first=now
        prev=now
    b.face(first[::-1],'mach')
    b.face(now,'black')


def screw(b,p,n,r=5,replaced=False,flange=False):
    global screw_total
    n,u,v=axes(n)
    theta=deg((13.07+screw_total*22.93)%60)
    basis=(u*cos(theta)+v*sin(theta),v*cos(theta)-u*sin(theta))
    screw_total+=1
    b.disc('seal',p+n*(.087*r),n,r*1.38,.19*r,.055*r,24)
    b.ring('iron',p+n*(.2*r),n,r*1.24,r*.69,.19*r,.036*r,28)
    if replaced:
        b.disc('edge',p+n*(.472*r),n,r*.975,.49*r,.087*r,36)
        s=Tool('Lens_Replacement')
        outline=[(r*.94*cos(k*pi/18),r*.94*sin(k*pi/18)) for k in range(36)]
        s.plate('edge',p+n*.787*r,*basis,.237*r,outline,[slot(0,0,.151*r,r*.633)])
        s.make(.19)
        b.box('mach',p+n*.713*r,(.08,1.62*r,.34*r),*basis)
        # Rolled burr on opposite flanks of the slot where a screwdriver
        # backed the screw out. Leave one side almost clean.
        u,v=basis
        for sign in (1,-1):
            seats=[p+n*(.896*r)+sign*r*(u*a+v*d)
                   for a,d in ((.09,.19),(.29,.182),(.43,.178),(.6,.176))]
            b.tube('chrome',seats,lambda t:.058+(.168 if sign>0 else .104)*sin(t*pi),7)
            b.tube('iron',[seats[2],seats[2]+sign*r*(u*.18+v*.16),
                          seats[2]+sign*r*(u*.29+v*.23)],lambda t:.1-.05*t,6)
    elif flange:hexbolt(b,p,n,r,basis)
    else:socket(b,p,n,r,basis)


def locks():
    studs=Tool('Lens_Fixings')
    for i,angle in enumerate(LATCH_ANGLES):
        a=deg(angle)
        n=R(a);u=R(a-pi/2)
        c=X*125.3+n*82
        b=Tool('Lens_Bayonet %d'%i)
        b.plate('key'+str(i),c,u,n,8.5,BLANKS[i],[slot(19,-1,3.2,7.)])
        hit=((21,16),(19,17),(-37,14))[i]
        q=c+4.25*X+hit[0]*u+hit[1]*n
        b.file_back(q,X+(.26,.4,-.46)[i]*u+.56*n,(1.02,1.36,1.11)[i])
        if i==1:b.file_back(q,.34*X+.49*u+.62*n,1.05,'iron')
        # Below half of the shortest arc segment on the through-slot,
        # leaving a narrow web for the bevel instead of merging corners.
        b.make(.665)
        screw(studs,c+X*4.25-u*12+n*1.8,X,6.1,i==1,True)
        studs.disc('iron',c-X*15-u*12,X,5.2,24,.36,18)
        # Captive peen and the base of a worn parallel key inside its slot.
        key=c-X*5+u*19-n
        studs.box('seal',key,(1.1,21,6.4),u,n)
        studs.disc('mach',key-u*(4.2 if i==0 else -5.5),X,2.7,4.1,.42,18)
        studs.disc(('iron','zinc','key2')[i],c+X*4.2+u*1.5+n*(3+i),X,2.35,1.1,.2,20)
        studs.disc('mach',c+X*4.79+u*1.5+n*(3+i),X,.76,.12,.03,12)
        studs.box('mach',c-X*11+n*10-u*9,(22,9,5),u,n)
    studs.make()
    studs=Tool('Casing screws')
    for sign in (-1,1):
        for j in (-1,1):
            screw(studs,V((51.5,sign*76,j*60)),X,5.4)
            screw(studs,V((-96,sign*84.5,20+j*14)),Y*sign,4.6)
    studs.make()

# Neck and harness ----------------------------------------------------------


def collar():
    b=Tool('Yaw','NECK')
    b.turn('mach',(0,0,0),Z,[(-1,46),(0,48),(7,48),(8,46),(10,46),(13,40),(16,38),(17,33),(22,27)],68)
    b.ring('brass',Z*11,Z,45,38,1.6,.32,64)
    b.ring('seal',Z*4,Z,48.5,46,3,.49,64)
    b.ring('iron',Z*14.2,Z,40.1,38,1.6,.3,58)
    b.turn('lip',(0,0,0),Z,[(17,32),(18,32),(20,30),(22,27),(23,25),(24,21)],56)
    b.ring('deep',Z*6.7,Z,48.52,47,2.2,.3,64)
    for i in range(13):
        a=2*pi*i/13
        b.box('lip',V((cos(a),sin(a),0))*47.65+Z*6.,(2.,5,8.),V((-sin(a),cos(a),0)),Z)
    b.make()


def bridges():
    # A fork saddle below, short torsion link between shafts, a curved upper
    # saddle running up to the captive pitch bearing in the underside.
    b=Tool('Gooseneck','NECK')
    lower=[(-8,0,15),(5,0,30),(17,0,43),LOWER]
    b.tube('mach',spline(lower),13,24)
    b.tube('mach',[LOWER,UPPER],16,24)
    b.tube('iron',spline([UPPER,(-21,0,119),(4,0,141),PITCH]),12.6,24)
    b.make()
    brace=Tool('Chassis','NECK')
    for s in (-1,1):
        brace.plate('paint',Y*s*11,X,Z,6,[(-12,19),(-11,24),(-5,28),(1,32),(6,42),
                                          (17,43),(20,35),(14,26),(5,22),(3,19)])
        brace.plate('paint',Y*s*10,X,Z,7.2,[(-32,114),(-28,127),(-24,134),
                        (-15,141),(-4,148),(6,158),(12,175),(28,171),(22,148),
                        (12,135),(-4,128),(-7,115)])
        brace.plate('deep',Y*s*12,X,Z,9,[(-23,80),(-8,107),(24,78),(14,54)])
    brace.make(1.35)
    b=Tool('Stanchion','NECK')
    b.disc('lip',PITCH,Y,17.1,48,1,48)
    # Both pin ends and both cups are concentric with HEAD_PIVOT. This
    # spherical seat accepts the additional bank angle on the pitch hub.
    def spherical(radius,outer,count):
        return [(sqrt(radius*radius-r*r),r)
                for r in (outer*i/count for i in range(1,count+1))]
    pin=spherical(44.,14.9,14)
    b.turn('iron',PITCH,Y,[(-d,r) for d,r in pin]+pin[::-1],48)
    b.ring('seal',PITCH-Z*30,(.38,0,.93),16.1,7,13,1,36)
    b.make()
    # The outboard rubber seats keep most of the sliding surface covered.
    b=Tool('Pitch')
    for s in (1,-1):
        n=s*Y
        cup=spherical(44.20,22.,18)
        b.turn('seal',HINGE,n,cup+[(29,22.),(28,22.5),(28,24.2),
                    (29.35,25.6),(46,25.6),(48,23.6)],48)
        b.disc('deep',HINGE+50*n,n,23.3,6,1.1,44)
        b.disc('iron',HINGE+54*n,n,20,3,.54,40)
        b.ring('lip',HINGE+56*n,n,18.2,9,3,.66,36)
        b.disc('brass',HINGE+56*n,n,8,3.2,.51,32)
    b.make()


def servos():
    b=Tool('Servo','NECK')
    f=Tool('Captive','NECK')
    for j,(p,n) in enumerate(((LOWER,X),(UPPER,Y))):
        n,u,v=axes(n)
        b.turn('deep',p,n,[(-23,24),(-19,27),(-12,27),(-11,26),(12,26),(13,27),(21,27),(23,25)],56)
        for s in (1,-1):
            w=s*n
            b.disc('iron',p+24*w,w,28,5.8,.67,52)
            b.ring('seal',p+26*w,w,28.4,25.,2,.35,48)
            b.disc('lip',p+28*w,w,25,5,.88,48)
            b.ring('iron',p+29*w,w,25.6,23.4,2.55,.45,46)
            # The front seal is a dished spring washer. It picks up one
            # broken highlight as the lower motor turns towards the sun.
            if j==0 and s>0:
                b.milled(p,w,64,[(29.25,16.9,'mach'),(29.54,17.2,'gunmetal'),
                      (30.67,17.2,'gunmetal'),(30.83,16.94,'iron'),
                      (31.28,14.92,'gunmetal'),(31.23,14.68,'iron'),
                      (31.04,14.5,'gunmetal'),(29.34,14.5,'gunmetal')])
            else:
                b.ring('edge',p+30*w,w,17.2,14.5,2.55,.47,48)
            b.disc('mach',p+31*w,w,13.6,5,.6,36)
            if j==0 and s>0:
                # Slit bronze thrust bush. The oil around it is dark, even
                # if the lower servo is looking directly into the return.
                b.turn('bearing',p,w,[(32.4,9.7),(32.76,10),(33.73,10),
                       (34.14,9.56),(34.28,9.17),(33.91,6.53),(33.65,6.1),
                       (32.4,6.1)],52,True,(deg(313),deg(667)))
                for theta in (deg(47),deg(224)):
                    d=cos(theta)*u+sin(theta)*v
                    b.disc('seal',p+34.09*w+8.23*d,w,1.,.28,.06,14)
            else:
                b.ring('brass' if not j else 'iron',p+33*w,w,10,6,2,.45,36)
            b.turn('mach',p,w,[(32,6.1),(35,6.1),(35.5,5.6),(35.5,3.9),(33,3.9)],32,True)
            b.disc('black',p+33.64*w,w,3.4,1,.2,6)
        for i in range(4):
            a=deg((26 if j==0 else 14)+i*90)
            pt=p+30.48*n+(u*cos(a)+v*sin(a))*20.4
            screw(f,pt,n,2.74)
        # Dissimilar castings and the rear thrust washers.
        b.ring('iron',p-n*30,n,21,18,1.92,.34,44)
        b.ring('brass',p-6*n,n,26.4,25,1.32,.26,44)
        if j: b.ring('mach',p+7*n,n,26.7,25.5,2.,.25,44)
    b.make();f.make()


def braid_section(b,m,ps,r):
    # Alternating over and under over a dark, flexible nylon core.
    s=0.;prev=ps[0]
    frames=[];u=Y.copy()
    for i,p in enumerate(ps):
        tangent=(ps[min(i+1,len(ps)-1)]-ps[max(i-1,0)]).normalized()
        v=tangent.cross(u).normalized();u=v.cross(tangent)
        s+=(p-prev).length;prev=p
        frames.append((p,u,v,s))
    for handed in (-1,1):
        for j in range(5):
            tr=[]
            for p,u,v,s in frames:
                a=(j+handed*s/5.8)*2*pi/5
                rr=r+handed*.24*sin(s/5.8*2*pi+.35)
                tr.append(p+rr*(u*cos(a)+v*sin(a)))
            b.tube('iron' if j==0 and handed==1 else m,tr,.56,5)


def pigtail():
    b=Tool('Pigtail','NECK')
    curve=[(-4,20,16),(4,27,30),(17,31,42),(20,33.5,57),(20,32,70),
           (16,27,85),(12.6,24,99),(9,21,114),(7,19.5,124),(15,19.2,137),
           (26,17.5,151),(27,14,167)]
    path=list(spline(curve,12))
    b.tube('seal',path,3.85,12)
    braid_section(b,'mach',path,3.67)
    # Small signal return and a brake supply, dressed around the opposite
    # side. Stay off the moving trunnion and outside both servo housings.
    b.tube('seal',spline([(-4,-17,18),(-12,-22,39),(-34,-17,58),
                  (-52,-14,77),(-54.6,-12,100),(-43,-15,123),
                  (-22,-18,136),(-5,-18,143),(4,-11,145)]),3.1,10)
    b.tube('oxide',spline([(-5,-13,19),(-13,-18,39),(-35,-12,58),
                  (-52,-8,77),(-55,-6,100),(-42,-9,123),
                  (-22,-12,141),(-5,-13,148),(4,-8,149)]),1.54,9)
    for ix in (6,-9):
        tangent=path[ix+1]-path[ix-1]
        b.disc('iron',path[ix],tangent,5.7,8.5,.8,20)
        b.disc('seal',path[ix]+tangent.normalized()*4.3,tangent,5.41,3,.6,20)
    b.make()
    b=Tool('Loom clip','NECK')
    b.plate('paint',Z*125,X,Y,8,[(-7,10),(-7,24),(-3,27),(14,27),
              (19,23),(19,18),(17.6,15.),(15.8,16.),(16,22),(13,24),
              (-2,24),(-4,22),(-4,10)])
    b.file_back((14,27,129),(.55,.86,.46),1.17,'edge')
    b.file_back((14,27,129),(.4,.68,.97),.88,'zinc')
    b.make(.52)
    b=Tool('Crimp','NECK')
    b.disc('iron',V((.3,27.1,125)),Y,2.23,1.6,.36,16)
    b.plate('iron',V((0,27.04,0)),X,Z,.12,[(7,128.6),(9.4,128.4),(10,128.64),
                 (11.1,127.97),(11.4,126),(9.5,127.12),(7.8,127.25)])
    b.make()


def neck():
    collar()
    bridges()
    servos()
    pigtail()


# Antenna -------------------------------------------------------------------


def rake(t):
    # A transverse joint cams the aerial back on the waking turn, releasing it
    # to playing trim before the serve. The free ends flex past both stops.
    # It relaxes towards upright as the head comes up for the salute.
    a=B.curve(t,(51,24),(55,24),(62,64),(70,88.4),(73,87.9),(87,94),
              (101,93.9),(105,96.1),(110,99.8),(126,35),(131,38),(147,36),
              (B.GROUND,36),(676,36),(690,28),(704,13),(708,15),
              (714,25),(719,24))
    return Q(Z,YOKE_CANT) @ Q(Y,-deg(a))


def aerial_mount():
    global trunnion
    trunnion=bpy.data.objects.new('TEAL_Hinge',None)
    B.collection(TEAL).objects.link(trunnion)
    B.attach(trunnion,TEAL,'HEAD')
    trunnion.empty_display_size=.009
    B.keyposes(trunnion,((f,FERRULE*U,rake(t)) for f,t in B.frames()))
    socket=Tool('Foot')
    # A little fork with two cheek plates. Room for the rubber skirt to
    # sweep through horizontal, even when the aerial is fully laid down.
    a=Q(Z,YOKE_CANT)@Y
    f=Q(Z,YOKE_CANT)@X
    socket.disc('brass',FERRULE-21*Z,Z,14.4,3.,.56,44)
    socket.box('mach',FERRULE-18.95*Z,(4.48,21.8,37.5),f,a)
    socket.disc('edge',FERRULE,a,4.,33.,.23,32)
    for side in (-1,1):
        c=FERRULE+side*16.2*a
        socket.plate('mach',c,f,Z,4.41,[(-9,-18),(10,-18),(9,3),(4,8),(-6,7),(-8,3)])
        socket.disc('deep',c,a,10.4,4.45,1.1,36)
        socket.disc('iron',FERRULE+side*19.2*a,a,6.6,2,.62,24)
        socket.disc('lip',FERRULE+side*20.28*a,a,3.7,1.2,.4,6)
    socket.make(.39)
    base=Tool('Flexure',trunnion)
    p=V((0,0,0)); n=FORK
    base.ring('seal',p,Y,10.93,4.78,26.8,1.1,40)
    base.ring('brass',p,Y,5.21,4.18,27.8,.19,36)
    base.turn('seal',p,n,[(7,10),(11,11.65),(12,11.8),(13,12),(13.8,13),
             (15,13.5),(16,13.5),(17,13),(18,12),(19,13),(20,13),
             (21,11),(22,10),(23,11.5),(24,11.5),(25,10),(26,9),(32,9)],40)
    base.disc('iron',p+27.2*n,n,11,4.1,.6,42)
    base.disc('paint',p+34*n,n,10.8,9.6,.65,36)
    base.disc('seal',p+39*n,n,9.1,1.85,.4,28)
    b=Tool('Terminals',trunnion)
    roots=[]
    for s in (-1,1):
        side=(Y-Y.dot(n)*n).normalized()
        ray=(n+s*(side*.10-X*.075)).normalized()
        q=p+38*n+side*4.4*s
        b.turn('edge',q,ray,[(-1,3.75),(4.4,3.85),(5.2,3.46),(6.3,3.46),
                (7,3.8),(11.7,3.8),(13.4,3),(13.9,3)],22)
        b.disc('seal',q+ray*HEEL,ray,2.75,1.2,.25,20)
        b.ring('iron',q+5.7*ray,ray,3.55,2,1.2,.21,20)
        roots.append((q,ray))
    b.make();base.make()
    return roots


def springs(roots):
    """Drive the first bending mode with inertial force at the weighted end.
    D'' + 2 gamma D' + (omega^2 + gamma^2) D = -P'', P = undeflected tip.
    Work at uniform story samples anchored to frame one. Warm up before each
    cut so the two views of the smash retain the same phase to sub-pixel error.
    """
    rate=WIRE_RATE
    first=int(B.now(0)*rate)-rate*2
    last=int(B.now(B.N+1)*rate)+4
    rest=[]
    for i in range(first-1,last+2):
        t=i/rate
        _,_,c,q,_=B.place(TEAL,t)
        p,h=B.head(TEAL,t,c,q)[1]
        p+=h@(FERRULE*U)
        h=h@rake(t)
        rest.append((h,[p+h@((foot+WHIP_LENGTH*ray)*U) for foot,ray in roots]))
    for j,(q,ray) in enumerate(roots):
        d=V((0,0,0));vel=d.copy()
        gamma=DAMPING[j]
        stiffness=(2*pi*TUNING[j])**2+gamma**2
        drifts=[]
        for k in range(1,len(rest)-1):
            h,tips=rest[k]
            # Relative displacement in world space. An axial drive goes through
            # the heel into the boot and does not contribute to transverse bend.
            axis=h@ray
            acc=(rest[k-1][1][j]+rest[k+1][1][j]-tips[j]*2)*(rate**2)
            force= -acc - 1.7*Z
            force-=axis*axis.dot(force)
            vel+=(force-d*stiffness-vel*(2*gamma))/rate
            d+=vel/rate
            d-=axis*d.dot(axis)
            # A progressive spring at large excursions limits the strain.
            dl=d.length
            response=d*(.098*tanh(dl/.098)/max(dl,1.e-9))
            drifts.append(h.inverted()@response*1000)
        yield drifts,first


def whip_tip(j):
    b=Tool('Receiver '+('Bone','Green')[j],trunnion)
    ink='paint' if j else 'pale'
    b.turn('seal',(0,0,0),Z,[(-2,2.1),(.4,3.3),(6,3.3),(7,3.6)],20)
    b.turn(ink,(0,0,0),Z,[(5,3.25),(9,4.34),(44,TIP_RADIUS),(45,3.96),(48,3.96),
                         (49,4.34),(52,4.2),(53.1,3.9),(SLEEVE,2.3)],24)
    b.disc('brass' if j else 'deep',Z*46.5,Z,4.14,2.3,.15,24)
    b.disc('iron',Z*6,Z,3.65,1.7,.18,20)
    if j:
        # A bare sliver of the ferrule shows through the split top sleeve.
        b.ring('edge',43.2*Z,Z,4.46,4.16,4,.05,9,(1.05,2.03))
        b.ring('oxide',41.3*Z,Z,4.44,4.15,1.8,.05,9,(1.58,2.3))
    return b.make()


def spring_wire(j,q,axis,response):
    name='TEAL_Whip '+('Near','Far')[j]
    cr=bpy.data.curves.new(name,'CURVE')
    cr.dimensions='3D';cr.resolution_u=1
    cr.bevel_depth=ROD_RADIUS*U;cr.bevel_resolution=2
    cr.use_fill_caps=True
    cr.materials.append(M['edge'] if j==0 else M['nickel'])
    wire=bpy.data.objects.new(name,cr);B.collection(TEAL).objects.link(wire)
    wire.parent=trunnion
    pts=cr.splines.new('POLY').points;pts.add(N_WIRE)
    tip=whip_tip(j)
    def poses():
        data,first=response
        for frame in range(2*(B.N+1)+1):
            f=.5*frame
            k=B.now(f)*WIRE_RATE-first;i=int(k)
            drift=data[i].lerp(data[i+1],k-i)
            p=q+HEEL*axis
            for a,point in enumerate(pts):
                if a:
                    t=(a-.5)/N_WIRE
                    slope=t*(2.-t)
                    tan=(axis+drift*(slope/(2.*FLEX/3+SLEEVE))).normalized()
                    p+=tan*(FLEX/N_WIRE)
                point.co=(*tuple(p*U),1.)
                if a:point.keyframe_insert('co',frame=f)
            yield f,p*U,Z.rotation_difference(tan)
    B.keyposes(tip,poses());B.linear(cr)
    cr.animation_data.action.name=name+' spring'
    tip.animation_data.action.name=tip.name+' follow'


def antenna():
    roots=aerial_mount()
    for j,(root,d) in enumerate(zip(roots,springs(roots))):
        spring_wire(j,*root,d)


# Physical wear -------------------------------------------------------------

# The dust on the front window is attached to the glass. Airborne dust
# belongs to LIFE. In this shot one pixel covers about a quarter mm.
def fleck(b,m,p,u,v,w,h,rng,depth=.04):
    """Small irregular flake or a grain caught against a turned edge."""
    n=u.cross(v).normalized()
    center=b.add(p+depth*n)
    sides=rng.randint(5,9);loop=[]
    for i in range(sides):
        a=(i+.14*rng.random())*2*pi/sides
        rr=rng.uniform(.61,1.2)
        loop.append(b.add(p+rr*(u*(w*cos(a))+v*(h*sin(a)))-n*.018))
    for i in range(sides):b.face((center,loop[i-1],loop[i]),m)
    b.face(loop[::-1],m)


def grime():
    b=Tool('Lens_Silt')
    rng=random.Random(SEED+21)
    def grain(t,r,k):
        normal=(X+slope(r/COVER_R)*R(t)).normalized()
        p=X*front(r)+r*R(t)+.014*normal
        u=R(t+pi*.5)
        m=rng.choice(('dust','dust','grit','sand','grit','glint'))
        fleck(b,m,p,u,normal.cross(u),k*rng.uniform(1.,1.85),k,rng,k*.32)
    for i in range(GRIT):
        a=rng.uniform(0,2*pi)
        if i%2==1: a=rng.gauss(4.62,.39)
        if i%11==2: a=rng.gauss(3.42,.16)
        r=61.41-(rng.random()**1.81)*rng.uniform(4,15)
        k=.05+(rng.random()**2)*.319
        grain(a,r,k)
        if rng.random()<.25:
            for j in range(3):grain(a+rng.gauss(0,.017),min(63.2,r+rng.gauss(0,.7)),k*.66)
    # A few specks have survived a hasty wipe.
    for i in range(20):grain(rng.random()*2*pi,rng.uniform(13.,51.),rng.uniform(.055,.21))
    b.make()


def crescent():
    b=Tool('Lens_Sleeks')
    rng=random.Random(SEED+23)
    def wipe(a,r,extent,d,k,m,offset):
        pts=[]
        count=int(extent*62)+2
        for j in range(count+1):
            t=j/count
            yz=R(a+t*extent)*(r+t*d+rng.uniform(-.032,.032))+offset
            pts.append(yz+X*(front(yz.length)+.025))
        # A shallow pair of chipped facets follows the actual glass surface.
        # The edge catching the light is narrower than the exposed backing.
        prev=None
        for j,p in enumerate(pts):
            t=j/count
            d=pts[min(j+1,count)]-pts[max(j-1,0)]
            yz=V((0.,p.y,p.z))
            n=(X+slope(yz.length/COVER_R)*yz.normalized()).normalized()
            side=n.cross(d).normalized()
            w=k*(.068+sin(t*pi)**.72)*rng.uniform(.61,1.22)
            strip=[b.add(p+side*(w*s)+n*(w*dz)) for s,dz in
                   ((-1.,.31),(-.42,0.),(1.,.097))]
            if prev:
                b.face((prev[0],strip[0],strip[1],prev[1]),'glint' if m=='haze' else m)
                b.face((prev[1],strip[1],strip[2],prev[2]),m)
            prev=strip
    # One long swipe through the AR layer, centred on the cloth rather
    # than the lens. It forks briefly and breaks up into sleeks at the toe.
    center=Y*15.8+Z*4.4
    for a,r,l,d,k,m in [(3.344,62.55,.471,-.3,.153,'haze'),
                        (3.599,62.26,.26,-.2,.094,'glint'),
                        (3.862,62.17,.091,-.04,.076,'sand'),
                        (3.974,62.09,.246,-.09,.111,'haze'),
                        (3.57,63.31,.51,-.77,.161,'swarf'),
                        (3.69,63.47,.225,-.32,.114,'glint'),
                        (3.948,63.02,.144,-.31,.052,'sand')]:
        wipe(a,r,l,d,k,m,center)
    for k in range(14):
        a=rng.uniform(3.48,4.47);r=62.3+rng.gauss(0.,1.17)
        wipe(a,r,rng.uniform(.058,.28),-.5,rng.uniform(.038,.093),
             rng.choice(('haze','haze','grit','iron','glint')),center)
    for i in range(11):
        wipe(rng.uniform(.51,1.1),rng.uniform(53.,61.),rng.uniform(.045,.205),
             rng.uniform(-1.2,.5),rng.uniform(.022,.073),'haze',V((0,0,0)))
    b.make()


def damaged_lip():
    """Three actual indentations and the nickel that peeks through on one side."""
    b=Tool('Lens_Mouth')
    rng=random.Random(SEED+3)
    positions=[i*2*pi/BARREL_SEGMENTS for i in range(BARREL_SEGMENTS)]
    zones=[]
    for t,w,d in DINGS:
        a=deg(t);half=w/180.
        zones.append((a,half,d))
        positions.extend(a+half*j/9 for j in range(-10,11))
    loops=[];severity=[]
    for t in sorted(positions):
        f=max(max(0.,1.-abs(t-a)/w)**.47*d for a,w,d in zones)
        k=f*rng.uniform(.6,1.2)
        u=R(t)
        profile=[(115,89.45),(115.55,90),(118.45-.84*k,90-.36*k),
                 (119.-k,89.45-.62*k),(119-.2*k,87.55),(118.45,87),
                 (115.55,87),(115,87.55)]
        loops.append([b.add(x*X+r*u) for x,r in profile]);severity.append(k)
    for i,c in enumerate(loops):
        before=loops[i-1]
        for j in range(len(c)):
            m='lip'
            if j in (2,3,4) and severity[i]>.18:
                m='edge' if (j==3 or (j==2 and rng.random()<.6)) else 'iron'
            b.face([before[j-1],c[j-1],c[j],before[j]],m)
    b.make()
    b=Tool('Lens_Witness')
    for t,w,_ in DINGS:
        for i in range(12):
            a=deg(t+rng.gauss(0,1.8))
            r=rng.uniform(83.1,84.94)
            fleck(b,'edge' if i%3 else 'grit',X*121.15+r*R(a),R(a),R(a+pi/2),
                  rng.uniform(.09,.49),rng.uniform(.23,.7),rng,.088)
    b.make()


def tab_scars():
    b=Tool('Lens_Touch')
    rng=random.Random(SEED+7)
    # Local mark locations on each bayonet. A dropped head skidded across
    # the low one. A wrench marred the edge of the upper screw.
    for i,angle in enumerate(LATCH_ANGLES):
        a=deg(angle);n=R(a);u=R(a-pi/2)
        c=129.56*X+n*82
        for px,pz,dx,dz in [[(-31,10,1.3,2.),(12,13,3.,1.2),(-3,4,2.,4.)],
                            [(-30,2,2.,4.),(-10,13,4.,1.2),(13,-10,5.,.73)],
                            [(12,13.6,4.,.8),(29,-5,2.9,.6),(-21,-8,4.,1.)]][i]:
            for j in range(23):
                p=c+u*(px+rng.uniform(-dx,dx))+n*(pz+rng.uniform(-dz,dz))
                m=rng.choice(('iron','grit','edge','oxide','edge','grit'))
                fleck(b,m,p,u,n,rng.uniform(.18,1.02),rng.uniform(.06,.46),rng)
        for j in range(5):
            px,pz=[(-25,9),(8,10),(-26,-4)][i]
            p=c+u*(px+rng.uniform(-3,3))+n*(pz+rng.uniform(-1.,1.))
            along=(u-.27*n)*rng.uniform(3,10)
            b.tube('grit' if j%3 else 'edge',[p,p+.14*along,p+.88*along,p+along],
                   lambda t:.024+.107*sin(pi*t),5)
        # Remnant of a paint witness across the head, washer and pad.
        if i==2:
            o=c-12*u+n*1.8
            ray=(u*.57+n*.822).normalized()
            plane=X.cross(ray)
            for x0,x1,y in [(2.7,4.56,5.23),(6.1,7.02,1.81),(7.52,8.21,1.1),(8.5,11.6,.045),(11.97,13.15,.045)]:
                for j in range(12):
                    p=o+y*X+ray*rng.uniform(x0,x1)+plane*rng.uniform(-.69,.68)
                    fleck(b,'witness',p,ray,plane,.34,.39,rng,.105)
    b.make()


def weather():
    M.update(dust=metal('Powder','988269',.86,.012),
             grit=metal('Silt','3D332F',.74,.05),
             sand=metal('Grain','D4CABB',.66,.1),
             witness=metal('Witness yellow','D6A64C',.46,.22),
             glint=metal('Silica','F1E9DE',.33,.22,coat=.12),
             swarf=metal('Set in grit','363837',.54,.41),
             haze=metal('Scuffed AR','9DAEB1',.255,.41))
    grime()
    crescent()
    damaged_lip()
    tab_scars()


def build():
    """Add only TEAL parts. Lighting and the two parent mounts stay external."""
    global screw_total
    screw_total=0
    materials()
    barrel()
    bezel()
    diaphragm()
    journals()
    reticle()
    shroud()
    locks()
    neck()
    antenna()
    weather()
    assert screw_total==FASTENERS
