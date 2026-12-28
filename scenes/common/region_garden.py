"""Five terrace beds over one growing season, in metres.

build() is at the end. B denotes the base module. S1/S2/W1/W2/F1
inside this file are bed marks. All animation is stored in local shot time
using global performance samples and shutter handles on both ends.

For the planting action see brush(), Terrain, rootball(), shedding() and
young_motion(). For composition at dinner adjust CROWNS, preserving the
surveyed positions and heights from B.SAPLINGS. The shot boundaries and the
contact tracks all come from base. No render-time callbacks.
"""
from math import sin, cos, pi, tau, sqrt, atan2, exp, radians, floor, hypot
from random import Random
import bpy
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
import base as B
import assets, supplied

PREFIX = 'GARDEN_'
SEED = 44889
BEDS = tuple(B.BEDS)
PLANKS_PER_WALL = 3
FOOT_H = .060
STRAP_W = .050
# Construction. Opposite returns differ on the wall side.
TIES = {
    'S':{'N':4,'S':4,'E':1,'W':1},
    'W':{'N':2,'S':2,'E':3,'W':0},
    'F':{'N':2,'S':2,'E':0,'W':0},
}
BOLT_Z = (.139,.473)
GRAINS_AT_FOOT = 19
POT_SEED, POT_MIX_SEED = 448187, 29297
POT_STONES, POT_BANK = 53, 36
# Azimuth in glass space, depth below the meniscus and radius (mm).
WATER_BEADS=((44,5,.52),(49,7,.44),(47,9,1.17),(50,10,.32),(64,14,.63),
             (86,5,.47),(91,4,.97),(94,3.5,.46),(95,5,.36),(101,7,.26),
             (116,24,.51),(114,22,.83),(128,18,.37),(136,8,.91),(147,5,.34),
             (216,13,.74),(219,11,.55),(227,15,.44),(266,7,.72))

# Planting mix, nursery plug and the shoot. Each component has its own
# deterministic random stream, based on SEED plus a local offset.
SOIL_WIDTH = 1.28  # Finer tilth than the furrows in the 2 m scan.
FINE_COUNT, FINE_PATCHES, FIBRES = 4096, 75, 144
PLUG_SEGMENTS, PLUG_GRAINS, BARK_CHIPS = 110, 721, 185
ROOT_LEADERS = 13
BANK_GRAINS = 351
SEEDLING_SEED = 125
EAST_SEED, WEST_SEED = 141, 153
BURST = (99,101,102,102,103,104,106,109,109,110,110,111,112,113)
CHIVE_COUNT = 46
CHARD_GRID = (16,42)
ATLAS = 'acg_leafset024'
SPROUT_GRAINS, TRICHOMES = 66, 231
STEM_MARKS = 35
SNARL_SIZE = 53
LIGHT_HAY_M2 = 1190

CLODS, PEBBLES, CRUMBS = 85, 34, 14
GREENS_PER_BED = 14
# Size varies along each row with maturity, shelter, recent picking.
WEST_GROWTH = {
    'W1':(.258,.291, .250,.224, .222,.215, .269,.245, .275,.305, .261,.256, .231,.283),
    'W2':(.272,.235, .229,.220, .243,.267, .300,.289, .219,.262, .278,.229, .233,.257),
}
WEST_VARIANTS = {
    'W1':(1,0,1,3,3,4,0,1,0,0,0,1,0,0),
    'W2':(0,0,3,8,0,0,0,0,1,0,0,0,0,0),
}
C_GRIT = {'S1':710,'S2':465,'W1':184,'W2':233,'F1':1160}
C_CLODS = {'S1':71,'S2':65,'W1':30,'W2':30,'F1':56}
C_GRID = {'S1':.019,'S2':.022,'W1':.028,'W2':.028,'F1':.0097}
LEAVES = 9
SUMMER_LEAVES = (31, 38, 28, 33, 26, 32)
HAY_M2 = 3640
SOIL = B.BED_SOIL
PX, PY, _ = B.PLANT
UP = V((0,0,1))
O = (0,0,0)
T = B.BED_T
M = {}
C = None

# ---------------- geometry and animation helpers ----------------
def obj(name,data=None,at=O,parent=None):
    ob = bpy.data.objects.new(PREFIX+name, data)
    C.objects.link(ob)
    if parent is not None: ob.parent = parent
    ob.location = at
    return ob

def key(o, prop, g, val):
    setattr(o,prop,val)
    o.keyframe_insert(data_path=prop,frame=B.lf(g))

def attr(o,name,values):
    a=o.data.attributes.new(name,'FLOAT','POINT')
    a.data.foreach_set('value',np.asarray(values,dtype='f').ravel())

def aim(angle):
    return V((cos(angle),sin(angle),0))

def ring(n):
    return [(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]

class Mesh:
    def __init__(self):
        self.v, self.f, self.i, self.m, self.uv = [], [], [], [], []

    def face(self,vs,m):
        if m not in self.m: self.m.append(m)
        self.i.append(self.m.index(m))
        self.f.append(vs)

    def join(self,q,n,m):
        for i in range(n):
            j=(i+1)%n
            self.face((q+i,q+j,q+j+n,q+i+n),m)

    def box(self,p,s,m):
        x,y,z = p
        a,b,c = (u*.5 for u in s)
        q=len(self.v)
        self.v.extend((x+i*a,y+j*b,z+k*c) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1)))
        self.join(q,4,m)
        self.face((q+3,q+2,q+1,q),m)
        self.face((q+4,q+5,q+6,q+7),m)

    def lathe(self,profile,n,m,centre=O,axis=UP):
        p=V(centre)
        u=axis.orthogonal().normalized()
        v=axis.cross(u)
        xy=[x*u+y*v for x,y in ring(n)]
        q=len(self.v)
        for j,(r,z) in enumerate(profile):
            self.v.extend(p+r*d+z*axis for d in xy)
            if j: self.join(len(self.v)-2*n,n,m)
        self.face(tuple(reversed(range(q,q+n))),m)
        self.face(tuple(range(len(self.v)-n,len(self.v))),m)

    def tube(self,pts,radii,m,n=6,cap=True):
        pts=list(map(V,pts))
        if isinstance(radii,(float,int)): radii=[radii]*len(pts)
        circle=ring(n)
        q=len(self.v)
        for i,(p,r) in enumerate(zip(pts,radii)):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            if not i: u=t.orthogonal().normalized()
            v=t.cross(u).normalized()
            u=v.cross(t)
            self.v.extend(p+(u*x+v*y)*r for x,y in circle)
            if i: self.join(len(self.v)-2*n,n,m)
        if cap:
            self.face(tuple(reversed(range(q,q+n))),m)
            self.face(tuple(range(len(self.v)-n,len(self.v))),m)

    def rock(self,rng,p,r,m,n=6,aspect=None):
        p=V(p)
        a,b,c=aspect or (1.,rng.uniform(.62,1.04),rng.uniform(.5,.94))
        twist=rng.random()*pi
        q=len(self.v)
        for j,(z,w) in enumerate(((-.74,.52),(-.12,1.),(.62,.74),(.91,.34))):
            for i in range(n):
                d=twist+tau*(i+rng.uniform(-.22,.22))/n
                l=w*rng.uniform(.78,1.23)*r
                self.v.append(p+V((a*l*cos(d),b*l*sin(d),c*r*(z+rng.uniform(-.13,.13)))))
            if j: self.join(len(self.v)-2*n,n,m)
        self.face(tuple(reversed(range(q,q+n))),m)
        self.face(tuple(range(len(self.v)-n,len(self.v))),m)

    def emit(self,name,at=O,parent=None,smooth=True,bevel=0):
        if not self.v: return
        d=bpy.data.meshes.new(PREFIX+name)
        d.from_pydata(self.v,[],self.f)
        for m in self.m: d.materials.append(M[m])
        if len(self.m)>1: d.polygons.foreach_set('material_index',np.asarray(self.i,dtype='i'))
        if self.uv:
            uv=d.uv_layers.new()
            idx=np.empty(len(d.loops),dtype='i')
            d.loops.foreach_get('vertex_index',idx)
            uv.data.foreach_set('uv',np.array(self.uv,dtype='f')[idx].ravel())
        if smooth: d.polygons.foreach_set('use_smooth',np.ones(len(d.polygons),bool))
        d.update()
        o=obj(name,d,at,parent)
        if bevel:
            b=o.modifiers.new('Edges','BEVEL')
            b.width=bevel
            b.segments=2
            b.harden_normals=True
        return o

def flex(ob,name,delta,keys):
    if ob.data.shape_keys is None:
        ob.shape_key_add(name='Basis',from_mix=False)
        ob.data.shape_keys.name=ob.name+'_motion'
    k=ob.shape_key_add(name=name,from_mix=False)
    k.slider_min=-3
    k.slider_max=3
    xyz=np.empty(3*len(k.data),dtype='f')
    k.data.foreach_get('co',xyz)
    k.data.foreach_set('co',xyz+np.asarray(delta,dtype='f').ravel())
    for g,v in keys: key(k,'value',g,v)
    act=ob.data.shape_keys.animation_data.action
    act.name=ob.name+'_flex'

def air(g,seed,period=14):
    # Smooth a reproducible wind field in absolute time. Sample across joins.
    t=(g+17.23)/period
    k=floor(t)
    a=Random(17407*seed+k).uniform(-1,1)
    b=Random(17407*seed+k+1).uniform(-1,1)
    return a+(b-a)*B.ease(t,k,k+1)

def breeze(ob,seed,size):
    for f,g in B.frames(2):
        s=size*(1+1.6*B.ease(g,147,153)*(1-B.ease(g,163,174)))
        key(ob,'rotation_euler',g,(s*.69*air(g,seed,17),s*(air(g+seed%9,5,18)+.46*air(g,seed+73,8)),0))
    B.linear(ob)

# ---------------- surfaces ----------------
def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)

def bs(m):
    return next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')

def mat(name,col,rough=.64,metal=0.,transmission=0.,ior=1.46):
    m=bpy.data.materials.new(PREFIX+name)
    m.use_nodes=True
    m.diffuse_color=rgb(col)
    b=bs(m).inputs
    b['Base Color'].default_value=rgb(col)
    b['Roughness'].default_value=rough
    b['Metallic'].default_value=metal
    b['Transmission Weight'].default_value=transmission
    b['IOR'].default_value=ior
    M[name]=m
    return m

def noise_surface(m,a,b,scale,bump,detail=4):
    nt=m.node_tree
    nu=nt.nodes.new('ShaderNodeTexNoise')
    nu.inputs['Scale'].default_value=scale
    nu.inputs['Detail'].default_value=detail
    nu.inputs['Roughness'].default_value=.7
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],nu.inputs[0])
    r=nt.nodes.new('ShaderNodeValToRGB')
    for e,c,x in zip(r.color_ramp.elements,[a,b],[.3,.7]):
        e.color=rgb(c)
        e.position=x
    nt.links.new(nu.outputs[0],r.inputs[0])
    nt.links.new(r.outputs[0],bs(m).inputs['Base Color'])
    bp=nt.nodes.new('ShaderNodeBump')
    bp.inputs['Distance'].default_value=bump
    nt.links.new(nu.outputs[0],bp.inputs['Height'])
    nt.links.new(bp.outputs[0],bs(m).inputs['Normal'])
    return m

HEIGHT_MAP = None
def humus():
    m=noise_surface(mat('loam','3e2e24',.83),'1f1510','634736',116,.004)
    s=Shader(m)
    grain=s.noise(476,3)
    s.bump(grain,.0014)
    s.put('Base Color',s.mix(1,s.get('Base Color'),s.remap(grain,.22,.78,.58,1.64),'MULTIPLY'))
    M['bedface']=m
    return m

def photographed_soil(name):
    # Bed surface uses fixed coordinates so the scan moves with each rake.
    m=assets.pbr(PREFIX+'tilth',name,mapping='uv',scale_m=SOIL_WIDTH,
                 variation=0.,per_object=False,break_tiling=0,saturation=.84,
                 value=1.18,ao=.66,rough_scale=.95,bump_strength=1.4)
    s=Shader(m)
    uv=s.new('TexCoord').outputs['UV']
    powder=s.noise(611,2,.65,uv)
    damp=s.noise(3.2,3,.52,uv)
    crumb=s.noise(167,3,.69,uv)
    rough=s.fx('MULTIPLY',s.remap(powder,.26,.72,.70,1.39),s.remap(crumb,.25,.72,.62,1.39))
    wet=s.remap(damp,.26,.72,.53,1.24)
    c=s.mix(1,s.get('Base Color'),rough,'MULTIPLY')
    c=s.mix(1,c,wet,'MULTIPLY')
    c=s.mix(s.remap(crumb,.728,.855,0,.65),c,'cab49a')
    s.put('Base Color',s.mix(s.line('fresh'),c,'563722','MULTIPLY'))
    # No continuous wet film between aggregates. Only the local footprint
    # of the dripping bottle and the turned bank show a broken reflection.
    s.put('Roughness',s.remap(crumb,.33,.64,.67,.94))
    s.put('Specular IOR Level',s.remap(s.line('seep'),.0,1.,.128,.295))
    s.put('Base Color',s.mix(1,s.get('Base Color'),(1.17,.99,.85,1.),'MULTIPLY'))
    # Only the small area in contact with the porous watering pot stays wet.
    wetness=s.line('seep')
    dark=s.fx('MULTIPLY',wetness,s.remap(crumb,.28,.62,.34,.92))
    s.put('Base Color',s.mix(dark,s.get('Base Color'),'64452e','MULTIPLY'))
    s.put('Roughness',s.mix(dark,s.get('Roughness'),s.remap(powder,.2,.7,.38,.65)))
    s.bump(s.fx('ADD',crumb,powder),.00145,.69)
    M['bedface']=m
    clumps=assets.pbr(PREFIX+'loam',name,scale_m=.40,relief_mm=6.1,variation=.37,
        saturation=.86,value=.94,rough_scale=.79,ao=.71)
    t=Shader(clumps)
    noise=t.noise(436,4)
    c=t.mix(1,t.get('Base Color'),t.remap(noise,.23,.74,.37,1.58),'MULTIPLY')
    t.put('Base Color',t.mix(t.remap(noise,.68,.79,0,.74),c,'a89166'))
    t.put('Specular IOR Level',.21)
    t.put('Roughness',t.remap(noise,.34,.73,.53,.87))
    t.bump(noise,.0018,.84)
    return clumps

def relief(u,v,idx):
    global HEIGHT_MAP
    u=u/SOIL_WIDTH
    v=v/SOIL_WIDTH
    # Long, unevenly worked patches. Jitter the sampling to break echoes
    # of the same clod from one end to the other.
    a=.944*u-.33*v+idx*.367+.071*field(u,v,3,125)
    b=.944*v+.33*u+.061*field(u,v,3.7,455)
    a+=.014*field(u,v,9.3,781)
    b+=.014*field(u,v,9.1,637)
    if M['bedface'].get('asset_set') and HEIGHT_MAP is None:
        im=M['bedface'].node_tree.nodes['ASSET_disp'].image
        ar=np.empty(im.size[0]*im.size[1]*im.channels,dtype='f')
        im.pixels.foreach_get(ar)
        HEIGHT_MAP=ar.reshape(im.size[1],im.size[0],im.channels)[:,:,0].copy()
    if HEIGHT_MAP is not None:
        h,w=HEIGHT_MAP.shape
        disp=HEIGHT_MAP[(b%1*h).astype(int)%h,(a%1*w).astype(int)%w]-.45
    else: disp=field(u,v,45,7231)*.18
    return a,b,disp*(.030 if B.STATE=='B' else .036)

def materials():
    M.clear()
    M['loam']=supplied.take('GARDEN',photographed_soil,humus)
    timber_materials()
    zinc_materials()
    for name,col,dark,light,scale,bump,rough in [
       ('clay','aa593b','793621','cd8059',67,.0007,.8),
       ('stone','978779','4c463e','b39d80',125,.0005,.83),
       ('rock','51402c','21160f','674632',197,.002,.79)]:
        noise_surface(mat(name,col,rough),dark,light,scale,bump)
    for n,c in [('terracotta_chip','a95839'),('drain','412b20'),('pitch','251b14')]:
        mat(n,c)
    if B.STATE in ('B','C'):
        pl=Shader(mat('perlite','c0b9a8',.82))
        pitting=pl.noise(639,2,.69)
        pl.put('Base Color',pl.mix(pl.remap(pitting,.27,.58),'746045','d7d2b7'))
        pl.bump(pitting,.00104,.83)
    if B.STATE=='B':
        for n,c in [('root','d8cdb8'),('root2','a88a63'),('twig','766243')]:
            mat(n,c)
        mat('scar','b38340',.68)
        s=Shader(mat('down','c1c68e',.73))
        s.put('Subsurface Weight',.19)
        s.put('Subsurface Scale',.00024)
        s=Shader(mat('young','8abb4d',.37))
        cover=s.mix(s.remap(s.noise(491,3),.29,.7),'69962f','cfe666')
        s.put('Base Color',cover)
        t=s.new('BsdfTranslucent',cover)
        wet=s.new('MixShader',.32,s.b.outputs[0],t.outputs[0])
        s.input(s.nt.nodes.get('Material Output').inputs[0],wet.outputs[0])
    if B.STATE=='D':
        for i,c in enumerate(('a38a63','c7b48b','88734e','685335')):
            mat('straw'+str(i),c)
    mat('glass','7db391',.105,0,1.,1.49)
    mat('water','e6f7ee',.023,0,1.,1.333)

# ---------------- raised beds ----------------
# Additional shader controls, kept generic because the planting soil
# needs the same four operations as the striations in the pine.
class Shader:
    def __init__(self,m):
        self.m=m
        self.nt=m.node_tree
        self.b=bs(m)
        self.pos=self.new('TexCoord').outputs['Object']

    def input(self,sk,v):
        if isinstance(v,bpy.types.NodeSocket): self.nt.links.new(v,sk)
        elif isinstance(v,str): sk.default_value=rgb(v)
        else: sk.default_value=v

    def put(self,name,value): self.input(self.b.inputs[name],value)

    def get(self,name):
        s=self.b.inputs[name]
        if s.is_linked: return s.links[0].from_socket
        return s.default_value

    def new(self,kind,*values):
        n=self.nt.nodes.new('ShaderNode'+kind)
        for i,v in enumerate(values):
            if v is not None: self.input(n.inputs[i],v)
        return n

    def fx(self,op,*v):
        t=self.new('Math',*v)
        t.operation=op
        return t.outputs[0]

    def vector(self,op,*v):
        t=self.new('VectorMath',*v)
        t.operation=op
        return t.outputs[0]

    def line(self,name):
        a=self.new('Attribute')
        a.attribute_name=name
        return a.outputs['Fac']

    def remap(self,a,l,h,u=0,v=1): return self.new('MapRange',a,l,h,u,v).outputs[0]

    def noise(self,scale,detail=3,rough=.62,xyz=None,warp=0,color=False):
        n=self.new('TexNoise')
        self.input(n.inputs['Vector'],self.pos if xyz is None else xyz)
        for k,v in zip(('Scale','Detail','Roughness','Distortion'),(scale,detail,rough,warp)): self.input(n.inputs[k],v)
        return n.outputs[int(color)]

    def mix(self,f,a,b,mode='MIX'):
        t=self.new('MixRGB',f,a,b)
        t.blend_type=mode
        return t.outputs[0]

    def bump(self,height,dist,strength=.55):
        t=self.new('Bump')
        self.input(t.inputs['Height'],height)
        self.input(t.inputs['Distance'],dist)
        self.input(t.inputs['Strength'],strength)
        if self.b.inputs['Normal'].is_linked: self.input(t.inputs['Normal'],self.get('Normal'))
        self.put('Normal',t.outputs[0])
        return t.outputs[0]

def zinc_materials():
    for name in ('iron','bloom','chrome','rust','ring'):
        bloom=name=='bloom'
        bolt=name in ('rust','chrome')
        m=mat(name,'9ba3a5',.39,.83)
        s=Shader(m)
        rand=s.new('ObjectInfo').outputs['Random']
        # Battered edge, spangled zinc with a partial film of white corrosion.
        pos=s.vector('ADD',s.pos,s.vector('MULTIPLY',rand,(5.2,3.34,2.62)))
        sparkle=s.new('TexVoronoi')
        s.input(sparkle.inputs['Vector'],pos)
        sparkle.inputs['Scale'].default_value=362 if not bolt else 478
        cells=sparkle.outputs['Color']
        mono=s.new('RGBToBW',cells).outputs[0]
        flake=s.noise(340,3,.68,pos)
        age=s.noise(24,3,.60,pos,warp=.31)
        tone=s.mix(mono,'79868e','abb9bc')
        shade=s.remap(age,.21,.79,.68,1.08)
        c=s.mix(1,tone,shade,'MULTIPLY')
        cloud=s.fx('ADD',s.fx('MULTIPLY',s.noise(83,4,.72,pos,.18),.38),age)
        x,y,z=s.new('SeparateXYZ',s.pos).outputs[:3]
        if not bolt:
            lower=s.remap(z,.19,.083,.0,.14)
            limit=s.fx('ADD',cloud,lower)
            if bloom:
                salt=s.remap(limit,.715,.872,.0,.88)
                c=s.mix(salt,c,'d0d7c8')
            else:
                salt=s.remap(limit,.917,.995,.0,.37)
                c=s.mix(salt,c,'bec4be')
            # Oxidation beneath the washer. Slight trail along a soaked cut.
            d=s.fx('ABSOLUTE',s.fx('ADD',x,s.remap(age,.34,.69,-.005,.005)))
            trail=s.fx('MULTIPLY',s.remap(d,.0008,.014,.94,0),s.remap(z,.34,.46))
            trail=s.fx('MULTIPLY',trail,s.remap(z,.476,.464))
            edge=s.remap(s.fx('ABSOLUTE',x),.022,.025,0,.64)
            pitting=s.fx('MULTIPLY',s.remap(flake,.47,.71),s.fx('ADD',edge,trail))
            c=s.mix(pitting,c,'784632' if bloom else '54473c')
            if bloom:
                # Washed-down oxide between the washer and the chalky
                # spangles, tapering to a crooked line after a few cm.
                halo=s.fx('MULTIPLY',trail,s.remap(cloud,.48,.83,.21,.8))
                c=s.mix(halo,c,'713213')
            c=s.mix(s.remap(z,.083,.112,.49,0.),c,'402d23','MULTIPLY')
            if name=='ring': c=s.mix(.82,c,'3c3835')
            rust=s.fx('MULTIPLY',pitting,.86)
        else:
            # Some of the old galvanising survives on the crown.
            weather=s.fx('ADD',cloud,s.remap(flake,.29,.65,-.12,.093))
            rust=s.remap(weather,.529 if name=='rust' else .968,.683 if name=='rust' else 1.072)
            oxide=s.mix(s.remap(flake,.25,.73),'4e2e1e','bb642d')
            c=s.mix(rust,c,oxide)
        s.put('Metallic',s.remap(rust,0,1,.83,.18))
        base=s.remap(flake,.29,.7,.18 if bolt else .241,.46 if bolt else .58)
        s.put('Roughness',s.fx('ADD',base,s.fx('MULTIPLY',rust,.25)))
        s.put('Base Color',c)
        s.bump(s.fx('ADD',s.fx('MULTIPLY',mono,.12),flake),.00038,.52)

def vary_scan(s):
    # Blend two offset strips of the *same* scan along the board. Changing
    # the strip does not rotate the fibres or detach their normal map.
    vec=s.nt.nodes['ASSET_mapping'].outputs[0]
    along=s.new('SeparateXYZ',vec).outputs[1]
    slow=s.noise(2.6,2,xyz=s.vector('MULTIPLY',s.pos,(1.,.3,.6)))
    alpha=s.fx('SINE',s.fx('MULTIPLY',along,pi))
    alpha=s.remap(s.fx('ADD',alpha,slow),.07,.97)
    alt=s.vector('ADD',s.vector('MULTIPLY',vec,(.981,.87,1.)),(.432,.391,0.))
    for suffix in ('color','rough','normal','ao'):
        sample=s.nt.nodes.get('ASSET_'+suffix)
        if sample is None: continue
        targets=[l.to_socket for l in sample.outputs['Color'].links]
        b=s.new('TexImage',alt)
        b.image=sample.image
        mixed=s.mix(alpha,sample.outputs[0],b.outputs[0])
        for socket in targets: s.input(socket,mixed)

def weathered_wood(s):
    """Fine checking and uneven bleaching strongest on the handled arris.
    Below an outlet, a short runnel and its mineral margin follow gravity."""
    island=s.new('ObjectInfo').outputs['Random']
    pos=s.vector('ADD',s.pos,s.vector('MULTIPLY',island,(3.56,.832,2.91)))
    rim=s.line('edge')
    coarse=s.noise(18,4,.64,pos,warp=.12)
    fib=s.vector('MULTIPLY',pos,(.072,.91,1.))
    split=s.noise(524,3,.64,fib,.24)
    bleach=s.noise(114,3,.68,s.vector('MULTIPLY',pos,(.22,1.,1.)),.12)
    stripe=s.fx('ADD',bleach,s.fx('MULTIPLY',coarse,.46))
    light=s.fx('MULTIPLY',s.remap(stripe,.56,.916,.015,.65),rim)
    # The brightest fibres are dry and no longer take up stain.
    c=s.get('Base Color')
    grey=s.new('RGBToBW',c).outputs[0]
    ashen=s.mix(1,grey,(.17,.177,.168,1.),'SCREEN')
    c=s.mix(light,c,ashen)
    check=s.remap(split,.623,.736,0,.86)
    check=s.fx('MULTIPLY',check,s.remap(coarse,.21,.76,.43,.94))
    c=s.mix(check,c,'28190e','MULTIPLY')
    flecks=s.noise(306,4,.73,pos)
    pits=s.fx('MULTIPLY',s.remap(flecks,.587,.727),rim)
    c=s.mix(pits,c,'1d1916','MULTIPLY')
    # One drain mark per bed. The coordinates are local to that board.
    x=s.line('to_outlet')
    z=s.new('SeparateXYZ',s.pos).outputs[2]
    warp=s.remap(coarse,.26,.74,-.009,.009)
    height=s.fx('ADD',z,s.remap(flecks,.25,.65,-.005,.005))
    drop=s.fx('ABSOLUTE',s.fx('ADD',x,warp))
    wet=s.fx('MULTIPLY',s.remap(drop,.007,.027,1,0),s.remap(height,-.028,-.044))
    mineral=s.fx('MULTIPLY',s.remap(flecks,.37,.75,.05,.68),
                 s.fx('MULTIPLY',s.remap(drop,.014,.020),s.remap(drop,.022,.026,1.,0.)))
    c=s.mix(wet,c,'302114','MULTIPLY')
    c=s.mix(s.fx('MULTIPLY',wet,mineral),c,'aaa484')
    # Damp compost wiped across the narrow upper edge. The dense part of
    # the stain stays on the inside. Broken streaks reach the sun-bleached lip.
    y=s.new('SeparateXYZ',s.pos).outputs[1]
    top=s.fx('MULTIPLY',s.remap(rim,.23,.61),s.remap(z,.064,.079))
    wipe=s.noise(162,3,.58,s.vector('MULTIPLY',pos,(1.,.33,.76)),.39)
    rubbed=s.fx('ADD',coarse,s.fx('MULTIPLY',wipe,.29))
    rubbed=s.fx('ADD',rubbed,s.fx('MULTIPLY',flecks,.32))
    rubbed=s.fx('ADD',rubbed,s.remap(y,-.016,.020,.118,-.056))
    # Long exposed earlywood gutters with ridges of raised, silver fibre.
    # Vary the depth across the top and allow a few runs over the front.
    end=s.vector('MULTIPLY',pos,(.054,1.,.96))
    spring=s.noise(183,3,.57,end,.107)
    rain=s.noise(6.7,3,.53,pos,.11)
    trough=s.fx('ADD',spring,s.fx('MULTIPLY',rain,.34))
    cut=s.remap(trough,.645,.819,0,.92)
    c=s.mix(s.fx('MULTIPLY',top,cut),c,'513c28','MULTIPLY')
    crest=s.fx('MULTIPLY',s.remap(trough,.714,.503,0.,.60),top)
    c=s.mix(crest,c,'d7cab7','SCREEN')
    s.bump(s.fx('SUBTRACT',1,s.fx('MULTIPLY',top,cut)),.00121,.66)
    rubbed=s.fx('ADD',rubbed,s.remap(rain,.25,.75,-.16,.17))
    stain=s.fx('MULTIPLY',top,s.remap(rubbed,.874,1.01,0.,.91))
    smear=s.fx('MULTIPLY',s.remap(s.line('mud'),.042,.586),s.remap(wipe,.30,.61,.53,1.))
    stain=s.fx('MAXIMUM',stain,smear)
    c=s.mix(stain,c,'37291e')
    lift=s.fx('MULTIPLY',s.line('heartwood'),s.remap(spring,.22,.68,.14,.83))
    c=s.mix(lift,c,s.mix(bleach,'644021','c4a47a'))
    wet=s.fx('MAXIMUM',wet,stain)
    s.bump(stain,.00048,.53)
    s.put('Base Color',c)
    # Matt, weathered open-pore timber has very little sky reflection.
    gloss=s.remap(top,.0,.97,.35,.235)
    s.put('Specular IOR Level',s.mix(stain,gloss,(.112,.112,.112,1.)))
    worn=s.fx('MULTIPLY',s.get('Roughness'),s.remap(wet,0,1.,1.,.82))
    s.put('Roughness',s.mix(top,worn,s.remap(spring,.3,.72,.68,.87)))
    s.bump(s.fx('SUBTRACT',1,s.fx('ADD',check,pits)),.00079,.74)

def timber_materials():
    # Crosscut end, then the checked long grain. One photographic patch runs
    # round all four long faces. The UV seam is hidden inside the soil.
    mat('end','967969')
    s=Shader(M['end'])
    v=s.vector('ADD',s.pos,(0,.115,.015))
    v=s.vector('MULTIPLY',v,(.0001,1.,.79))
    v=s.vector('ADD',v,s.vector('MULTIPLY',s.noise(16,3,color=True),(.001,.008,.009)))
    rings=s.new('TexWave')
    rings.wave_type='RINGS'
    rings.rings_direction='X'
    s.input(rings.inputs[0],v)
    rings.inputs['Scale'].default_value=74
    rings.inputs['Distortion'].default_value=1.2
    broad=s.mix(s.noise(22,4),'70452f','dcb69b')
    grain=s.mix(s.remap(rings.outputs[0],.47,1),broad,'664834','MULTIPLY')
    s.put('Base Color',s.mix(.55,broad,grain))
    s.bump(s.fx('ADD',s.noise(520,2),rings.outputs[0]),.00036)
    # Endgrain dries rapidly. Short pencil-thin fissures join the checks.
    pattern=s.new('TexVoronoi')
    pattern.feature='DISTANCE_TO_EDGE'
    s.input(pattern.inputs['Vector'],s.vector('MULTIPLY',v,(.5,1.,.34)))
    pattern.inputs['Scale'].default_value=74
    crack=s.remap(pattern.outputs['Distance'],.003,.035,.92,.0)
    spot=s.noise(37,3,.68)
    crack=s.fx('MULTIPLY',crack,s.remap(spot,.35,.69))
    cut=s.mix(crack,s.get('Base Color'),'261c12','MULTIPLY')
    s.put('Base Color',s.mix(s.remap(spot,.32,.71,.19,.62),cut,'705f4e','MULTIPLY'))
    s.bump(s.fx('SUBTRACT',1,crack),.0011)
    M['wood']=assets.pbr(PREFIX+'pine','rough_wood',mapping='uv',per_object=False,
        scale_m=.5,tint=(1.19,.98,.80),variation=0,bump_strength=.88,ao=.45)
    s=Shader(M['wood'])
    vary_scan(s)
    slow=s.noise(6,3)
    grain_pos=s.vector('MULTIPLY',s.pos,(.06,1.,1.))
    fuzz=s.noise(323,3,.63,grain_pos,.28)
    shade=s.fx('MULTIPLY',s.remap(fuzz,.24,.79,.75,1.18),s.remap(slow,.22,.78,.76,1.23))
    shade=s.fx('MULTIPLY',shade,s.line('saw_tone'))
    fade=s.fx('MULTIPLY',s.line('edge'),s.remap(slow,.33,.67,.04,.42))
    c=s.mix(1,s.get('Base Color'),shade,'MULTIPLY')
    c=s.mix(fade,c,'b9b3a5','SCREEN')
    fleck=s.noise(45,5,.71)
    silt=s.fx('MULTIPLY',s.line('silt'),s.remap(fleck,.28,.66,.2,1.3))
    s.put('Base Color',s.mix(silt,c,'372715','MULTIPLY'))
    s.put('Roughness',s.fx('MULTIPLY',s.get('Roughness'),s.remap(fleck,.27,.68,1.14,.83)))
    s.bump(fuzz,.0012,.58)
    weathered_wood(s)
    M['foot']=assets.pbr(PREFIX+'foot','rough_wood',scale_m=.48,relief_mm=2.6,value=.7,variation=.24)

# Approximate strap stations, counted once per tie, exclusive of the corner returns.
# West beds are against the parapet. Put their ties on the three accessible faces.
def tie_u(k,side,L):
    n=TIES[k[0]][side]
    return [0. if n==1 else (L-.127)*(j/(n-1)-.5)+(.017*(-1)**j if 0<j<n-1 else 0)
            for j in range(n)]

# Scars on the long working edge. x from the centre of the board, radius,
# depth, edge (+ towards camera). The door bears on the intervening wood.
RIM_LOSSES=(
    (-1.47,.044,.004,-1),(-1.24,.072,.007,1),(-.855,.022,.004,-1),
    (-.625,.042,.005,-1),(-.367,.057,.009,1),(-.051,.081,.005,-1),
    (.273,.021,.006,1),(.707,.064,.006,1),(.878,.026,.004,-1),
    (1.036,.058,.008,-1),(1.235,.049,.009,1),(1.383,.022,.005,-1),
    (1.527,.054,.006,-1))

def rim_soil(board,mesh,sites):
    # Squeezed crumbs along the inside of the rim where soil has been
    # tipped in. Raycast onto the warped, chipped face, including at ends.
    surface=BVHTree.FromPolygons(mesh.v,mesh.f)
    cake=Mesh()
    r=Random(SEED+999)
    for x,w in sites:
        for i in range(r.randint(8,21)):
            xx=r.gauss(x,w*.38)
            y=max(-.018,min(.015,r.gauss(-.012,.0058)))
            p,n,_,_=surface.ray_cast(V((xx,y,.13)),-UP)
            if p is None: continue
            size=(.0011+.0062*r.random()**1.58)
            colour=r.choice(('humus_wet','rock','loam','humus','humus','cork'))
            grain(cake,r,p,size,colour,True)
    ob=cake.emit('S1_soil_on_rim',parent=board,smooth=False)
    ob['crumbs']=len(cake.f)//8

def rail(k,side,row,p,angle,L,stations,rng):
    # A soft arris rubbed clean on top, short saw marks, two shadows at board
    # joints. Nonuniform cross section avoids mechanically straight highlights.
    step=(B.BED_H-FOOT_H)/PLANKS_PER_WALL
    zc=FOOT_H+(row+.5)*step
    near=(side in ('E','N') or row==2) and k=='S1'
    split=(side==('E' if k.startswith('W') else 'N') and row==2)
    fresh=k=='S1' and side=='E' and row==1
    h=(step-rng.uniform(.0018,.0031))*.5
    s=T*.5
    bl=rng.uniform(.00125,.0037)
    u,v=rng.uniform(-1.,1.),rng.uniform(-1.,1.)
    tone=(1.52 if fresh else rng.uniform(.89,1.11))
    m=Mesh()
    # Ordered from the inner face, around bottom, front, then across the rim.
    profile=[(-s,0)]
    for i,(y,z) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1))):
        for j in range(3):
            a=pi+i*pi/2+pi*j/4
            profile.append((y*(s-bl)+bl*cos(a),z*(h-bl)+bl*sin(a)))
        if i==1:
            profile.extend([(s,-h*.79),(s,-h*.45),(s,.002)])
            cut=len(profile)
            if split:
                profile.extend([(s,.029),(s,.031),(s,.03125),(s,.03155),(s,.034)])
            profile.extend([(s,h*.60),(s,h*.83)])
        if i==2: profile.extend([(s*.72,h),(-s*.3,h),(-s*.83,h)])
    profile+= [profile[0]]
    arc=[0]
    for a,b in zip(profile,profile[1:]): arc.append(arc[-1]+hypot(a[0]-b[0],a[1]-b[1]))
    n=len(profile)
    length=L-rng.uniform(.0005,.0021)
    # Widths/twist are millimetric. Keep the plank top at the far hand at z=.55.
    shift=rng.uniform(.0,5)
    wetspot=rng.uniform(.17,.40)
    hscale=rng.uniform(.957,1.269)
    scan_width=rng.uniform(.45,.565)
    crop=1 if rng.random()<.5 else -1
    crack_end=-1 if BEDS.index(k)%2 else 1
    checks=rng.uniform(.093,.21)
    joints=[0,.0015,.0055,.013]
    steps=max(4,int(length/(.073 if near else .137)))
    mids=set(joints+[length-x for x in joints]+[length*j/steps for j in range(1,steps)])
    for station in stations:
        xx=station+L/2
        mids.update(xx+u for u in (-.041,-.019,.002,.023,.043) if near)
    if split:
        mids.update(.017*j if crack_end==-1 else length-.017*j for j in range(1,14))
    if side=='N' or side=='E':
        mids.update([length*wetspot+.01*j for j in range(-6,7)])
    # Cull unnecessary narrow cells in the long faces.
    xs=[]
    for val in sorted(mids):
        if not xs or val-xs[-1]>.0012: xs.append(val)
    losses=RIM_LOSSES if k=='S1' and side=='N' and row==2 else ()
    sites=((-1.23,.056),(-.637,.085),(-.18,.116),(.024,.048),
           (.573,.09),(.878,.057),(1.038,.094),(1.183,.042),(1.411,.053)) if losses else ()
    # Retain the original cross sections exactly at the red door contact.
    existing=set(xs)
    chip_rng=Random(17580)
    for x,w,hole,sgn in losses:
        for f in (-1.,-.45,-.37,-.24,.12,.44,1.):
            val=length/2+x+f*w
            if min(abs(t-val) for t in xs)>.0016: xs.append(val)
    xs.sort()
    weep=row==0 and side==('E' if k.startswith('W') else 'N')
    tones,edge,dirt,weep_x=[],[],[],[]
    mud,exposed=[],[]
    # A little crown to the two long rails where the weight rests. These
    # exact same deviations are present in spring and throughout summer.
    red_x=B.pt(B.door(180,'red'),(-B.BED_H,-B.DOOR_SIZE[1]*.5,0.)).x
    for i,xx in enumerate(xs):
        r=rng if xx in existing else chip_rng
        x=xx-length/2
        d=min(xx,length-xx)
        chip=B.clamp(1-d/.002)
        bow=.00043*sin(10*x+shift)+.00025*sin(6*x+shift*2)+r.uniform(-.00032,.00032)
        warp=.00057*sin(4*x+shift)+.00055*sin(2*x+shift*3)+r.uniform(-.00028,.00028)
        arris=r.uniform(.0000,.0013)+.00035*sin(42*x)
        distance=length-xx if crack_end>0 else xx
        depth=(B.clamp(1-distance/checks)**.68 if split else 0)
        split_wobble=depth*(.002*sin(181*x)+.002*sin(84*x)+.005*sin(38*x))
        gap=depth*r.uniform(.63,1.25)
        breaks=[(sgn,d*B.at([(-1,0),(-.45,.31),(-.37,.94),(-.24,.81),
                           (.12,1.),(.44,.43),(1.,0)],(x-xx0)/w)[0])
                    for xx0,w,d,sgn in losses if abs(x-xx0)<w]
        smear=sum(exp(-((x-u)/w)**2) for u,w in sites)
        at_staple=min((abs(x-a) for a in stations),default=4)
        for j,(y,z) in enumerate(profile):
            patina=B.clamp((abs(z)-h+.013)*80)
            split_vertex=split and cut<=j<cut+5
            back=(j-cut==2 and split_vertex)
            yy,zz=y,z
            if split_vertex:
                zz+=split_wobble+gap*(j-cut-2)*.00118
                if back: yy-=.0098*depth
            xx2=x
            if j==n-1:
                m.v.append(m.v[-n+1])
            else:
                if chip:
                    yy-=chip*(y/s)*.0016*(.65+rng.random()*.70)
                    zz-=chip*(z/h)*.0014*(.6+rng.random()*.8)
                    xx2-=(-1 if x<0 else 1)*rng.random()*.0016
                rubbed=arris*patina
                yy+=bow+(.00044*sin(z*39+shift))*y/s-rubbed*y/s
                zz+=warp+(.00032*sin(y*77+shift))*z/h-rubbed*z/h
                if y>0 and z>0 and arris>.00133:
                    zz-=.0009*patina
                if k=='S1' and row==2:
                    if side=='N': yy+=.00101*exp(-((p[0]+x-red_x)/.117)**2)*B.ease(z,.038,.071)
                    if side=='S': zz+=.00153*exp(-((p[0]-x+1.27)/.115)**2)*B.ease(z,.048,.075)
                for sign,loss in breaks:
                    bite=loss*B.ease(z,h-.017,h)*B.ease(sign*y,-.009,.018)
                    zz-=bite
                    yy-=sign*.48*bite
                # Preserve daylight at the joints even where both planks twist.
                zz=max(zz,-step*.50+.00031)
                zz=min(zz,step*.50-(.00031 if row<2 else 0.))
                m.v.append((xx2,yy,zz))
            m.uv.append((u+arc[j]/scan_width+.018*sin(2.3*x+shift)+.004*sin(14*x+shift),v+crop*x/hscale))
            tones.append(tone*(1-.89*depth if back else 1)*(.84 if z<-.069 and row else 1.))
            edge.append(.06+.65*patina*(.23 if row<2 or z<0 else 1.))
            weep_x.append(x-length*(wetspot-.5) if weep else 2.)
            stains=.17*exp(-d/.05)+.13*exp(-at_staple/.03)
            if row==2:
                inside=B.clamp((-y+.009)/.026)
                stains+=inside*(.11+.55*B.clamp((h-z)/.036))+.15*(1-inside)*patina
            if row==0: stains+=.22*(.5-z/(2*h))
            dirt.append(min(.88,stains))
            mud.append(min(.98,smear*(.85-.32*y/s)*B.ease(z,.051,.079)))
            exposed.append(max((B.ease(z,h-.016,h-.003)*B.ease(sign*y,.007,.019)*B.clamp(loss/.004)
                                for sign,loss in breaks),default=0.))
        if i:
            for j in range(n-1):
                a=(i-1)*n+j
                m.face((a,a+1,a+1+n,a+n),'wood')
    # Last vertex of every loop is coincident, solely for the UV seam.
    m.face(tuple(range(n-2,-1,-1)),'end')
    m.face(tuple(range(len(m.v)-n,len(m.v)-1)),'end')
    ob=m.emit(f'{k}_{side}_rail_{row}',(*p,zc))
    ob.rotation_euler.z=angle
    attr(ob,'saw_tone',tones)
    attr(ob,'edge',edge)
    attr(ob,'silt',dirt)
    attr(ob,'mud',mud)
    attr(ob,'heartwood',exposed)
    attr(ob,'to_outlet',weep_x)
    if sites and B.STATE=='B': rim_soil(ob,m,sites)
    # Sharp shading along endgrain.
    ob.data.polygons[-1].use_smooth=ob.data.polygons[-2].use_smooth=False
    if split: ob['split']=checks
    if fresh: ob['replacement']=1
    return ob, (wetspot-.5)*length

def beds(k):
    x,X,y,Y=B.BEDS[k]
    r=Random(SEED+BEDS.index(k))
    b=Mesh()
    for i in (x+.073,X-.073):
        for j in (y+.068,Y-.068):
            b.box((i,j,FOOT_H/2+.003),(.119,.108,FOOT_H-.004),'foot')
            b.box((i,j,.003),(.117,.104,.006),'pitch')
    b.emit(k+'_feet',smooth=False,bevel=.0016)
    # Long rails run through. Flush end boards fit between them.
    for side,p,angle,L in [
        ('N',((x+X)/2,Y-T/2),0,X-x),
        ('S',((x+X)/2,y+T/2),pi,X-x),
        ('E',(X-T/2,(y+Y)/2),-pi/2,Y-y-2*T),
        ('W',(x+T/2,(y+Y)/2),pi/2,Y-y-2*T)]:
        if side=='W' and k.startswith('W'): p=(p[0]+.0018,p[1])
        stations=tie_u(k,side,L)
        for i in range(PLANKS_PER_WALL):
            ob,u=rail(k,side,i,p,angle,L,stations,r)
            if i==0 and side==('E' if k[0]=='W' else 'N'):
                drain(ob,u)
        for j,u in enumerate(stations):
            o=aim(angle)
            pos=V((*p,0))+o*u+UP.cross(o)*(T/2+.0014)
            strap(k,side,j,pos,angle)

def drain(parent,x):
    # Shadow inside the drill hole and a short ferrule in the low board.
    b=Mesh()
    p=V((x,0,-.042))
    d=V((0,1,0))
    b.lathe([(.009,.018),(.009,.0220),(.0083,.0229),(.007,.0229),(.0068,.0206)],14,'drain',p,d)
    b.lathe([(.007,.0197),(.0069,.0213)],14,'pitch',p,d)
    b.emit('weep',parent=parent)

def strap(k,side,j,p,angle):
    # Formed zinc, eased corners. Two dished steel washers around the domed
    # coach bolt heads. The northern tie between the chives and tip is skew.
    m=Mesh()
    odd=side=='N' and j==1
    ident=k+'_'+side+str(j)
    material='bloom' if odd and k!='F1' else 'iron'
    half=STRAP_W/2
    radius=.0045
    outline=[]
    for a,(x,z) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for b in range(5):
            theta=(a+b/4)*pi/2
            outline.append((x*(half-radius)+radius*cos(theta),.307+z*(.2235-radius)+radius*sin(theta)))
    n=len(outline)
    for y in (-.00193,.00208):
        for x,z in outline: m.v.append((x,y,z))
    # The outline is CCW in xz, so its normal is -Y.
    for t in range(n):
        h=(t+1)%n
        m.face((t,t+n,h+n,h),material)
    m.face(tuple(range(n)),material)
    m.face(tuple(range(2*n-1,n-1,-1)),material)
    ob=m.emit(ident+'_tie',p,smooth=False,bevel=.00073)
    ob.rotation_euler=(0,.037 if k=='S1' and odd else 0,angle)
    if ob.rotation_euler.y: ob.location-=aim(angle)*.011
    bolts=Mesh()
    sidewall=V((0,1,0))
    rnd=Random(SEED+74*BEDS.index(k)+3*j+ord(side))
    for i,z in enumerate(BOLT_Z):
        old=(i==1 and j==1 and side=='N') or (i==0 and side=='S' and j==0 and k in ('S1','W1','F1'))
        point=(rnd.uniform(-.00078,.00078),0,z+rnd.uniform(-.0025,.0025))
        n=19 if k=='S1' or side=='N' else 12
        bolts.lathe([(.014,.0017),(.01475,.0022),(.0144,.0028)],n,'ring',point,sidewall)
        bolts.lathe([(.0136,.0027),(.0143,.0032),(.0141,.0042),(.0127,.0046),
                     (.0109,.00455),(.0104,.00405)],n,'iron',point,sidewall)
        bolts.lathe([(.0102,.0039),(.0107,.0047),(.0102,.00617),(.0091,.00761),
                     (.0067,.00956),(.0038,.01061),(.0018,.01098)],n,
                    'rust' if old else 'chrome',point,sidewall)
    bolts.emit(ident+'_heads',parent=ob)

def spills(k):
    # A little of the same mix dropped under a single foot of each box.
    # No trail across the walking surface or in the rear passage.
    r=Random(SEED+83*BEDS.index(k))
    x,X,y,Y=B.BEDS[k]
    m=Mesh()
    px,py=(x+.073,Y-.049) if not k.startswith('W') else (X-.061,y+.062)
    for j in range(GRAINS_AT_FOOT):
        sx,sy=(px+r.uniform(.044,.17),py+r.uniform(-.03,.065)) if k.startswith('W') else (px+r.uniform(-.054,.123),py+r.uniform(.031,.138))
        if k.startswith('W'): sx=max(X-.003,sx)
        else: sy=max(Y-.003,sy)
        grain(m,r,(sx,sy,.0011),r.uniform(.0019,.0061),r.choice(('rock','humus','loam','dust')),True)
    for p in m.v:
        # Flatten the buried part of the tip on the tile, at z = 0.
        p.z=max(0.,p.z)
    m.emit(k+'_foot_grit',smooth=False)

# ---------------- waterer ----------------
def vessel_materials():
    # A darker salt band up from the soil, wiped rim and pale mineral scale.
    s=Shader(M['clay'])
    h=s.new('SeparateXYZ',s.pos).outputs[2]
    pat=s.noise(35,5,.69,warp=.4)
    dusty=s.noise(290,4,.66)
    grain=s.noise(1100,2,.67)
    rim=s.remap(h,.069,.092)
    z=s.fx('ADD',h,s.fx('MULTIPLY',pat,.013))
    eff=s.remap(z,.07,.078)
    eff=s.fx('SUBTRACT',eff,s.remap(z,.079,.092))
    salt=s.fx('MULTIPLY',s.remap(pat,.46,.72,.012,.74),s.fx('ADD',eff,.42))
    damp=s.remap(z,.036,.012)
    c=s.mix(s.remap(pat,.25,.78),'903c28','d98558')
    c=s.mix(damp,c,'5e3024','MULTIPLY')
    c=s.mix(salt,c,'f1d9af')
    c=s.mix(s.fx('MULTIPLY',rim,.25),c,'de9974')
    c=s.mix(1,c,s.remap(dusty,.3,.68,.64,1.23),'MULTIPLY')
    s.put('Base Color',c)
    s.put('Roughness',s.remap(dusty,.23,.65,.72,.91))
    s.bump(grain,.00063)
    # Faint throwing lines survive on the body. Deposit minerals on the
    # shoulder and a thin, broken tide line at the porous foot.
    t=s.fx('ADD',h,s.fx('MULTIPLY',pat,.00073))
    score=s.fx('SINE',s.fx('MULTIPLY',t,2796.))
    tide=s.fx('ADD',h,s.fx('MULTIPLY',pat,.009))
    line=s.fx('SUBTRACT',s.remap(tide,.028,.031),s.remap(tide,.032,.0365))
    lime=s.fx('MULTIPLY',line,s.remap(dusty,.32,.72,0,.74))
    c=s.mix(lime,c,'e8cba0')
    s.put('Base Color',s.mix(1,c,s.remap(score,-1,1,.94,1.039),'MULTIPLY'))
    s.bump(score,.000109,.42)
    fresh=Shader(mat('fracture','d58a5f',.9))
    pores=fresh.noise(773,3)
    fresh.put('Base Color',fresh.mix(fresh.remap(pores,.32,.67),'a75d38','ffcb97'))
    fresh.bump(pores,.00046)
    mat('fissure','492617',.88)

    mat('glasswet','d9f4e0',.018,0,1.,1.492/1.333)
    mat('glassdry','d6f1d9',.034,0,1.,1.492)
    s=Shader(M['glass'])
    s.put('IOR',1.492)
    haze=s.noise(31,3,.7,warp=.16)
    smears=s.noise(248,4,.62)
    mask=s.remap(s.fx('ADD',haze,s.fx('MULTIPLY',smears,.55)),.778,1.088)
    frost=s.noise(648,2)
    s.put('Base Color',s.mix(mask,'addbbd','dfebcf'))
    s.put('Roughness',s.remap(mask,0,1,.035,.375))
    s.put('Transmission Weight',s.remap(mask,0,1,1.,.791))
    s.bump(haze,.00041,.24)
    s.bump(frost,.00009,.17)
    # Worn at the standing ring, with a little calcium dried about the
    # neck. Height is vertical so the old tide mark reads horizontally.
    h=s.new('SeparateXYZ',s.pos).outputs[2]
    old=s.fx('ADD',h,s.fx('MULTIPLY',haze,.014))
    neck=s.fx('MULTIPLY',s.remap(old,.122,.081),s.remap(smears,.45,.72))
    heel=s.fx('MULTIPLY',s.remap(h,.273,.297),s.remap(frost,.45,.682))
    scar=s.fx('ADD',s.fx('MULTIPLY',neck,.41),s.fx('MULTIPLY',heel,.31))
    s.put('Base Color',s.mix(scar,s.get('Base Color'),'eef1d2'))
    s.put('Roughness',s.fx('ADD',s.get('Roughness'),scar))
    s.put('Transmission Weight',s.fx('MULTIPLY',s.get('Transmission Weight'),s.fx('SUBTRACT',1,scar)))
    s=Shader(M['water'])
    s.put('Base Color',rgb('eefaf2'))

def spike_pot():
    m=Mesh()
    rim=[(.034,.000),(.037,.0006),(.038,.002),(.038,.004),(.0372,.0057),(.038,.0075),
         (.048,.055),(.0495,.064),(.050,.066),(.0515,.067),(.054,.067),(.055,.068),
         (.056,.072),(.058,.0855),(.0578,.0884),(.056,.090),(.052,.090),
         (.050,.0898),(.049,.0883),(.048,.072),(.035,.012),(.033,.0103)]
    # Extra rings only around the missing flake. The break is asymmetric
    # across the edge and widens towards the outside of the lip.
    profile=[(2.015,0),(2.042,.11),(2.105,.14),(2.126,.20),(2.182,.35),(2.208,.77),
             (2.239,.81),(2.246,1.),(2.278,.945),(2.321,.789),(2.366,.784),
             (2.376,.595),(2.398,.55),(2.405,.29),(2.457,.26),(2.49,.00)]
    angles=sorted([tau*i/80 for i in range(80) if not 2.012<tau*i/80<2.491]+[a for a,c in profile])
    n=len(angles)
    r=Random(POT_SEED)
    for j,(radius,z) in enumerate(rim):
        for a in angles:
            chip=B.at(profile,a)[0]
            w=B.clamp((z-.069)/.0165)
            wear=chip*w
            # Wide outer facet and a narrower piece broken from the inside.
            penetration=.0109 if j<=13 else (.0096 if j<=15 else (.0074 if j<=16 else .0053))
            dz=.00056*sin(4*a+.83)*z/.09-wear*(penetration+r.uniform(-.00031,.00031))
            d=radius+.0003*sin(a*7+.1)+.0006*sin(2*a+.4)
            d+=.00018*cos(5*a+z*126.)
            d-=(.00306 if 13<=j<=15 else (.00065 if j<13 else -.00053))*wear
            m.v.append((d*cos(a),d*sin(a),z+dz))
        if j:
            q=len(m.v)-2*n
            for i,a in enumerate(angles):
                i2=(i+1)%n
                # The fracture travels a short way down the exposed side,
                # laterally offset from the deepest point through the lip.
                broken=(2.036<a<2.481 and 14<=j<=17) or (j==13 and 2.205<a<2.39)
                m.face((q+i,q+i2,q+i2+n,q+i+n),'fracture' if broken else 'clay')
    m.face(tuple(range(n-1,-1,-1)),'clay')
    m.face(tuple(range(len(m.v)-n,len(m.v))),'clay')
    # A short hairline crack running off the deepest point of the break.
    skin=BVHTree.FromPolygons(m.v,m.f)
    crack=[(.0804,2.25),(.0789,2.259),(.077,2.289),(.072,2.308),(.071,2.327),
           (.0698,2.33),(.0684,2.342),(.0675,2.335),(.067,2.348),(.0661,2.359),
           (.0642,2.389),(.0628,2.401),(.061,2.435),(.0574,2.449),(.055,2.500)]
    points=[]
    for h,a in crack:
        direction=aim(a)
        p,normal,_,_=skin.ray_cast(.083*direction+h*UP,-direction)
        if p is not None: points.append(p+normal*.00003)
    m.tube(points,[.00053*(1-j/len(points))**.56 for j in range(len(points))],'fissure',5)
    # Damp mix and aggregate entering the neck.
    m.lathe([(.043,.049),(.048,.063),(.046,.065)],34,'loam')
    r=Random(POT_MIX_SEED)
    for j in range(POT_STONES):
        p=aim(r.random()*tau)*r.uniform(.018,.041)+UP*.065
        m.rock(r,p,r.uniform(.0015,.006),'terracotta_chip' if j%13==1 else ('stone' if j%5==1 else 'loam'),5)
    pot=m.emit('terracotta',B.BOTTLE)
    for f in pot.data.polygons:
        if f.material_index==pot.data.materials.find(M['fracture'].name): f.use_smooth=False
    # Packed bank at the foot. The earth tapers below the uneven bed surface.
    m=Mesh()
    for j,(radius,z) in enumerate(((.028,.003),(.049,.005),(.060,.002),(.071,0),(.102,-.007),(.121,-.029))):
        for x,y in ring(38):
            rd=radius*r.uniform(.965,1.035)
            m.v.append((x*rd,-y*rd,z+r.uniform(-.001,.003)))
        if j: m.join(len(m.v)-76,38,'loam')
    for j in range(POT_BANK):
        m.rock(r,aim(r.random()*tau)*r.uniform(.040,.069)+UP*.003,r.uniform(.0017,.0067),'loam',5)
    m.emit('packed_around_pot',B.BOTTLE)

def water_beads(origin,rz,surface,angles):
    """Tiny trapped air beads on the wet inside of the shoulder. Leave a
    film of water between each one and the glass. Keep the meniscus clear."""
    m=Mesh()
    for az,drop,size in WATER_BEADS:
        a=radians(az)
        u=rz@aim(a)
        # Use the actual inner wall, including the tiny facets at the seams.
        a0=max(t for t in angles if t<=a)
        a1=min(t for t in angles+[tau] if t>a)
        radius=.035*cos((a1-a0)*.5)/cos(a-(a1+a0)*.5)
        inward=-(rz@aim(.5*(a0+a1)))
        p=radius*u
        p+=(surface-drop*.001-p.z)/rz[2][2]*(rz@UP)
        p+=inward*.000028
        profile=[(size*r*.001,size*h*.001) for r,h in
                 ((.28,.00),(.68,.115),(.94,.43),(1.,.75),(.92,1.11),
                  (.67,1.45),(.39,1.61),(.16,1.68))]
        m.lathe(profile,12 if size>.75 else 8,'water',p,inward)
    # Normals from water to air, as on the upper surface.
    m.f=[tuple(reversed(f)) for f in m.f]
    m.emit('caught_air',origin)

def waterer():
    spike_pot()
    # 30 cm unlabelled green wine bottle. A single boundary for each
    # glass/air, glass/water, water/air interface, normals point out of
    # denser medium. Meniscus is horizontal even though the bottle leans.
    origin=V(B.BOTTLE)+.027*UP
    rz=Matrix.Rotation(radians(-4.6),3,'Y') @ Matrix.Rotation(radians(2.6),3,'X')
    # Two hairline mould seams on the exterior. The refraction through
    # the clear centre of the cylinder stays undisturbed.
    seams=(tau*31/64,tau*63/64)
    angles=sorted([tau*i/64 for i in range(64)]+[a+b for a in seams for b in (-.013,.013)])
    n=len(angles)
    outside=[(.009,.000),(.013,.000),(.0147,.001),(.0151,.0035),(.0151,.0076),(.0147,.009),
             (.012,.010),(.012,.013),(.013,.014),(.013,.017),(.012,.019),(.0125,.052),
             (.013,.060),(.0135,.065),(.015,.071),(.018,.078),(.024,.085),(.029,.090),(.034,.098),
             (.036,.103),(.0376,.111),(.038,.12),(.038,.270),(.0382,.277),(.0382,.287),
             (.038,.293),(.0375,.296),(.036,.2985),(.034,.300),(.032,.300),(.030,.299),
             (.028,.297),(.026,.296),(.021,.291),(.014,.287),(.008,.285),(.003,.284)]
    wet=[(.009,.000),(.009,.046),(.010,.064),(.012,.071),(.015,.079),(.020,.086),(.027,.092),
         (.031,.098),(.033,.102),(.034,.108),(.035,.115)]
    dry=[(.035,.288),(.034,.291),(.031,.292),(.025,.290),(.019,.285),(.011,.281),(.004,.279)]
    # Integral of the interior cross section along the bottle axis.
    def frustum(points):
        return pi*sum((a*a+a*b+b*b)*(z1-z0)/3 for (a,z0),(b,z1) in zip(points,points[1:]))
    vol=frustum(wet+dry)
    level=wet[-1][1]+(vol/3-frustum(wet))/(pi*.035**2)
    m=Mesh()
    def loop(r,z,mt=None,plane=False,reverse=False):
        for a in angles:
            seam=.000178 if a in seams and mt=="glass" and .019<z<.294 else 0.
            radial=aim(a)*(r+seam)
            p=rz@radial
            if plane:
                p+=(z-p.z)/rz[2][2]*(rz@UP)
            else: p+=rz@(UP*z)
            m.v.append(p)
        if mt:
            q=len(m.v)-2*n
            for i in range(n):
                j=(i+1)%n
                f=(q+i,q+j,q+j+n,q+i+n)
                m.face(f[::-1] if reverse else f,mt)
    for j,(rad,z) in enumerate(outside): loop(rad,z,'glass' if j else None)
    m.face(tuple(range(len(m.v)-n,len(m.v))),'glass')
    for j,(rad,z) in enumerate(wet):
        loop(rad,z,'glasswet' if j else None,reverse=True)
    surface=level*rz[2][2]
    loop(.035,surface+.0014,'glasswet',True,True)
    for rad,z in dry: loop(rad,z,'glassdry',reverse=True)
    m.face(tuple(reversed(range(len(m.v)-n,len(m.v)))),'glassdry')
    bottle=m.emit('demijohn',origin)
    bottle['capacity_l']=round(1000*vol,3)
    m=Mesh()
    for j,(rad,z) in enumerate([(.035,.0014),(.0345,.00063),(.033,.00013),(.031,.000),(.025,0)]):
        loop(rad,surface+z,'water' if j else None,True)
    m.face(tuple(range(len(m.v)-n,len(m.v))),'water')
    m.emit('third_fill',origin)
    water_beads(origin,rz,surface,angles)

# ---------------- tilth and finger work ----------------
PATCHES = [(-2.33,-3.73,.120,.014),(-1.84,-3.69,.124,.020),(-2.21,-3.48,.14,.015),
           (-1.60,-3.45,.14,.009),(-2.84,-3.68,.125,.018),(-3.42,-3.41,.18,.013),(-.90,-3.76,.145,.011)]
def field(x,y,scale,seed):
    # Smooth, non-periodic two-dimensional value noise
    r=np.random.default_rng(seed)
    x,y=(x-x.min())*scale,(y-y.min())*scale
    a,b=x.astype(int),y.astype(int)
    grid=r.uniform(-1,1,(a.max()+2,b.max()+2))
    h=x-a
    v=y-b
    h,v=h*h*(3-2*h),v*v*(3-2*v)
    return (grid[a,b]*(1-h)+grid[a+1,b]*h)*(1-v)+(grid[a,b+1]*(1-h)+grid[a+1,b+1]*h)*v

# Marks of the pads against the finished cast. The final sweep is a little
# shorter than the palm movement. All timings in this section are global.
RAKING_HAND = [(115,-1.806,-3.779),(116,-1.829,-3.756),(117,-1.850,-3.740),
               (118,-1.864,-3.727),(119,-1.885,-3.718),(120,-1.911,-3.706),
               (121,-1.929,-3.700)]
RAKE = [(114,0),(116,.067),(118,.456),(120,.89),(121.5,1)]
FILL = [(117,0),(120,.79),(121,1)]
PRESS = [(119,0),(120,.09),(121,.46),(122,1),(124,.829),(126,1.024),(129,.94),(133,.90)]
EARLY_PALM = [(118,0),(119,.09),(120,.40),(121,.79),(122,1),(124,.829),(126,1.024),(129,.94),(133,.9)]
PAT = [(123,0),(124,.38),(125,1),(126.6,.846),(128,1.028),(131,.935),(134,.974)]
SCOOP = [(87,0),(90,.34),(94,.84),(99,1),(103,.76)]
BRACE = [(84,.96),(113,1),(115,.85)]

def ceiling(x,y,boxes):
    """Height of the soft contact envelope in stem coordinates. Millimetres.
    Each lenticular pad blends into the surrounding undisturbed soil."""
    surface=np.full_like(x,100.)
    for cx,cy,w,h,z in boxes:
        edge=np.maximum(0,np.abs(x*1000-cx)-w)**2+np.maximum(0,np.abs(y*1000-cy)-h)**2
        np.minimum(surface,z+.061*edge,out=surface)
    return SOIL+surface*.001

# Two combs of fingertips just beyond the stem. The thumb pads meet near
# the back of the plug. Keep a soft raised seam between the two impressions.
FIRM_LEFT=((-104,-87,55,44,-4),(-138,-100,21,25,-8),(-158,-110,12,24,-7),
           (-54,-110,36,9,-6),(-23,-56,10,13,-10),(-39,-20,9,22,-5),
           (-68,-4,12,25,-5),(-95,1,12,25,-5),(-120,-15,12,22,-4))
FIRM_RIGHT=((60,-88,45,44,-4),(55,-118,26,34,-8),(63,-154,14,11,-12),(95,-79,10,21,-6),
            (53,67,14,7,18), # small bank settling just ahead of the index finger
            (1,-75,11,15,-6),(17,-97,17,14,-6),(48,-5,8,17,-5),(68,0,11,25,-5),
            (93,0,11,22,-5),(114,-14,11,25,-5))
PAT_PAD=((270,-106,41,29,-4),(337,-103,31,18,4),(390,-94,14,20,16),
         (190,-33,31,10,-3),(242,-55,30,21,1),(184,-73,39,12,0),(179,-108,29,9,-2),
         (213,-157,20,20,-5),(246,-135,18,22,-4))

def brush(points,overburden=0):
    """Press in a bed of loose material. Work in stem space. Use the same
    fields at the centres of surface particles so they ride the displaced earth.
    Limit compaction by the contact height of a closed hand. That limit includes
    the exposed height of the particles, so a clod sinks as the hand presses."""
    x,y,z=points.T
    a,b=x-PX,y-PY
    zero=np.zeros_like(x)
    q=np.hypot(a,b)
    fd=lambda u,v,s,t:np.exp(-((a-u)/s)**2-((b-v)/t)**2)
    # Earlier shallow scoop before shifting weight onto the plank.
    surface=np.clip((z-.425)/.062,0,1)
    thumb=ceiling(a,b,((344,-95,22,25,-9),(315,-126,13,22,-2),
                       (377,-114,14,26,-6),(398,-157,14,13,1)))
    swept=fd(.34,-.092,.061,.047)*surface
    scoop=(np.minimum(0,thumb-z-overburden)*surface+.006*fd(.310,-.049,.063,.018))
    yield 'First scoop',np.column_stack((-.006*swept,.014*swept,scoop)),SCOOP
    brace=ceiling(a,b,((830,-256,50,21,1),(337,-257,46,14,2)))
    pressed=np.minimum(0,brace-z-overburden)*surface
    yield 'Brace',np.column_stack((zero,zero,pressed)),BRACE
    z=z+scoop*.76+pressed*.85
    # Four shallow furrows in the wake of the fingertips.
    soil_front=np.clip((q-.082)/.086,0,1)
    rake=fd(.227,-.078,.104,.070)*surface*soil_front**2*(3-2*soil_front)
    wake=fd(.133,-.036,.064,.071)*surface
    lateral=.42*(a-.227)+b+.078
    tracks=0.
    for n in (-.036,-.012,.009,.036):
        tracks+=np.exp(-((lateral-n-.003*np.sin(57*a))/.008)**2)*.007
    shift=rake*(.79+tracks*13.)
    dx,dy,dz=-.062*shift,.026*shift,wake*.007-rake*(.010+tracks)
    yield 'Rake',np.column_stack((dx,dy,dz)),RAKE
    # Material coordinates. First rake, then gather the rim of the
    # off-centre, oval hole. Map each radial cross section into a narrower
    # wedge, matching the taper on the *side* of the plug. Distribute the
    # shortening all the way down to the floor instead of folding a lip over.
    a,b=a-.006*swept*.76,b+.014*swept*.76
    ax,by=a+dx,b+dy
    dist=np.maximum(1.e-7,np.hypot(ax,by))
    elliptical=np.hypot(.965*ax,.90*(by+.009))
    foot=B.PLUG_D*.5*.737
    shoulder=B.PLUG_D*.5*1.026
    radius=foot+(elliptical-.05)*((shoulder-foot)/.05)
    blend=np.clip((dist-.018)/.033,0,1)
    inner=.78*dist
    radius=inner+(radius-inner)*blend**2*(3.-2.*blend)
    blend=np.clip((elliptical-.1)/.111,0,1)
    radius=radius+(dist-radius)*blend**2*(3.-2.*blend)
    ax,by=ax*radius/dist,by*radius/dist
    neck=np.hypot(ax,by)
    bank=np.exp(-((neck-.079)/.064)**2)*surface
    low=np.clip((.419-z)/.024,0,1)
    fill=bank*(.523-z-dz)*.68-low*.0015
    yield 'Backfill',np.column_stack((ax-a-dx,by-b-dy,fill)),FILL
    # Pads seat to the grade specified in the shared performance. Individual
    # clods retain a few mm of relief. The two presses settle by about a cm.
    band=.0012*np.sin(174*ax+41*by)*np.sin(113*by+71*ax)
    left=ceiling(ax,by,FIRM_LEFT)
    right=ceiling(ax,by,FIRM_RIGHT)
    firm=-np.maximum(0,z+dz+fill+overburden-np.minimum(left,right)+band)*surface
    blend=np.clip((.014-ax)/.034,0,1)
    yield 'Firm left',np.column_stack((zero,zero,firm*blend)),EARLY_PALM
    yield 'Firm right',np.column_stack((zero,zero,firm*(1-blend))),PRESS
    hit=-np.maximum(0,z+dz+fill+firm+overburden-ceiling(ax,by,PAT_PAD)+band)*surface
    yield 'Pat',np.column_stack((zero,zero,hit)),PAT
    # A temporary depression travels with the raking hand. Four furrows
    # remain in the Rake key. A ridge runs just ahead of the fingertips.
    for g in range(115,122):
        u,v=B.at(RAKING_HAND,g)
        drag,banked,weight=(B.at(keys,g)[0] for keys in (RAKE,FILL,PRESS))
        xw=a+PX+dx*drag+(ax-a-dx)*banked-u
        yw=b+PY+dy*drag+(by-b-dy)*banked-v
        zw=z+dz*drag+fill*banked+firm*weight
        along=.91*xw-.41*yw
        across=.41*xw+.91*yw
        marks=sum(np.exp(-((xw-p)/.010)**2) for p in (-.03,0.,.032,.065))
        ridge=.0052*np.exp(-((along+.078)/.018)**2-(across/.057)**4)*surface
        limit=ceiling(xw,yw,((-25,-18,13,15,-1),(0,0,15,15,-6),
                          (34,2,14,15,-4),(64,-12,12,16,0),(88,-73,11,10,10)))
        sink=np.maximum(0,zw+overburden-limit+.001*marks-(.009 if g==115 else 0))*surface
        delta=np.column_stack((zero,zero,ridge-sink))
        yield 'Fingers %03d'%g,delta,[(g-1,0),(g,1),(g+1,0)]

def earth_times(keys):
    # Half-frame offsets keep soil and debris together under motion blur.
    return [(i*.5,B.at(keys,i*.5)[0]) for i in range(int(2*keys[0][0]),int(2*keys[-1][0])+1)]

class Terrain:
    def __init__(self,k):
        self.bed=k
        self.dig=B.STATE=='B'
        x,X,y,Y=B.BEDS[k]
        cell=.0072 if self.dig else C_GRID[k] if B.STATE=='C' else .046
        u=np.linspace(x+T-.002,X-T+.002,int((X-x-2*T)/cell)+2)
        v=np.linspace(y+T-.002,Y-T+.002,int((Y-y-2*T)/cell)+2)
        self.u=u
        self.v=v
        a,b=np.meshgrid(u,v)
        self.uvx,self.uvy,disp=relief(a,b,BEDS.index(k))
        z=np.full_like(a,SOIL-.0025)+disp
        self.fresh=np.zeros_like(a)
        seed=SEED+BEDS.index(k)
        for j,(scale,amp) in enumerate(((4,.005),(14,.004),(41,.003),(98,.0027))):
            z+=amp*field(a,b,scale,seed+77*j)
        if k=='S1':
            for px,py,w,h in PATCHES: z+=h*np.exp(-((a-px)**2+(b-py)**2)/w**2)
            z-=.004*np.exp(-((a-B.BOTTLE[0])**2+(b-B.BOTTLE[1])**2)/.013)
        if self.dig:
            rad=np.sqrt(((a-PX)*.965)**2+((b-PY+.009)*.90)**2)+field(a,b,32,552)*.005
            self.fresh=np.clip((.163-rad)*7+.16*field(a,b,14,909),0,.68)
            z+=.009*np.exp(-((rad-.126)/.046)**2)
            ridge=np.exp(-((a-PX-.217)/.146)**2-((b-PY+.077)/.067)**2)
            z+=.003*ridge
            z=np.minimum(z,B.BED_H-.01)
            fac=np.clip((rad-.050)/.050,0,1)
            z=(SOIL-B.PLUG_H+.0018+.0028*field(a,b,37,44))*(1-fac**2*(3-2*fac))+z*(fac**2*(3-2*fac))
        self.z=z
        self.emit(a,b)

    def support(self,x,y):
        """Height and unit normal of the triangle below a falling clod."""
        a,b=(x-self.u[0])/(self.u[1]-self.u[0]),(y-self.v[0])/(self.v[1]-self.v[0])
        i,j=min(max(0,int(a)),len(self.u)-2),min(max(0,int(b)),len(self.v)-2)
        s,t=a-i,b-j
        z=self.z
        p=z[j,i]
        q=z[j+1,i+1]
        if s>t: dx,dy=z[j,i+1]-p,q-z[j,i+1]
        else: dx,dy=q-z[j+1,i],z[j+1,i]-p
        return p+s*dx+t*dy, V((-dx/(self.u[1]-self.u[0]),-dy/(self.v[1]-self.v[0]),1.)).normalized()

    def sample(self,x,y): return self.support(x,y)[0]

    def carried(self,centres):
        """Bind the centre of each loose grain by barycentric weights. The
        binding is on the *undeformed* grid, including inside the cavity."""
        x,y=centres[:,0],centres[:,1]
        a=np.clip((x-self.u[0])/(self.u[1]-self.u[0]),0,len(self.u)-1.00001)
        b=np.clip((y-self.v[0])/(self.v[1]-self.v[0]),0,len(self.v)-1.00001)
        i,j=a.astype(int),b.astype(int)
        s,t=a-i,b-j
        n=len(self.u)
        q=i+n*j
        index=np.column_stack((q,q+np.where(s>t,1,n),q+n+1))
        w=np.column_stack((1.-np.maximum(s,t),np.abs(t-s),np.minimum(s,t)))
        for name,motion,timing in self.motion:
            yield name,np.einsum('ijk,ij->ik',motion[index],w),timing

    def emit(self,x,y):
        m=Mesh()
        m.v=list(zip(x.ravel(),y.ravel(),self.z.ravel()))
        m.uv=list(zip(self.uvx.ravel(),self.uvy.ravel()))
        m.m=['bedface']
        rows,cols=x.shape
        # On near-vertical parts of the dug bank a top-down scan stretches.
        # Use clod-scale box mapping there and beneath the opening instead.
        steep=self.z<SOIL-.03
        if self.dig:
            slope=np.hypot(*np.gradient(self.z,self.v,self.u))
            steep|=(slope>.746)&(np.hypot(x-PX,y-PY)<.12)
        for j in range(rows-1):
            for i in range(cols-1):
                q=j*cols+i
                m.face((q,q+1,q+cols+1,q+cols),'loam' if steep[j,i] else 'bedface')
        ids=np.arange(len(m.v)).reshape(x.shape)
        rim=np.concatenate((ids[0,:-1],ids[:-1,-1],ids[-1,:0:-1],ids[:0:-1,0]))
        q=len(m.v)
        for a in rim:
            m.v.append((*m.v[a][:2],FOOT_H))
            m.uv.append((m.uv[a][0],m.uv[a][1]-.42))
        for i,a in enumerate(rim):
            j=(i+1)%len(rim)
            m.face((a,q+i,q+j,rim[j]),'loam')
        m.face(tuple(reversed(range(q,len(m.v)))),'loam')
        ob=m.emit(self.bed+'_soil')
        attr(ob,'fresh',np.r_[self.fresh.ravel(),np.full(len(rim),.61)])
        if self.bed=='S1':
            px,py,_=B.BOTTLE
            r=np.hypot(x-px,(y-py)*.92)+field(x,y,28,2247)*.020
            patch=np.clip((.136-r)/.075,0.,1.)
            attr(ob,'seep',np.r_[patch.ravel(),np.zeros(len(rim))])
        if self.dig:
            self.motion=list(brush(np.array(m.v)))
            for name,delta,timing in self.motion: flex(ob,name,delta,earth_times(timing))
            B.linear(ob.data.shape_keys)

# ---------------- inclusions in the planting mix ----------------
CHIP_COLOURS=[
    ('shale','777568','38372d','958970'),
    ('pumice','b59e7b','715139','b69973'),
    ('brick','a85c3d','662913','e47a40'),
    ('lime','b5b09d','907c65','dfd7ba'),
    ('cork','806145','462a1b','a6835d'),
    ('humus','5c4136','2a1b11','75513e'),
    ('humus_wet','211810','100b09','513b28'),
    ('dust','8b6249','4d3527','b49672')]

def inclusions():
    for n,c,lo,hi in CHIP_COLOURS:
        if B.STATE=='D' and n not in ('humus','dust'): continue
        m=noise_surface(mat(n,c,.76),lo,hi,223,.001)
        s=Shader(m)
        var=s.new('NewGeometry').outputs['Random Per Island']
        s.put('Base Color',s.mix(1,s.get('Base Color'),s.remap(var,0,1,.62,1.43),'MULTIPLY'))
        patina=s.noise(152,3)
        s.put('Roughness',s.remap(patina,.2,.75,.54,.92))
        if n in ('brick','lime','pumice','shale'):
            # The first fraction of a millimetre of dust lodges in pits.
            s.put('Base Color',s.mix(s.remap(patina,.30,.53,.82,.0),s.get('Base Color'),'4b3526'))
            s.put('Specular IOR Level',.32)
            s.bump(patina,.00125,.75)
    s=Shader(M['rock'])
    s.bump(s.noise(675,3),.0015,.79)

def grain(m,r,p,size,stuff,pointed=False):
    # Irregular chips with a broken underside. One dark, buried side.
    n=4 if pointed else 5
    q=len(m.v)
    a=r.random()*tau
    u,v=aim(a),aim(a+pi/2)*r.uniform(.35,.92)
    h=r.uniform(.33,.81)
    p=V(p)
    for i in range(n):
        t=(i+r.uniform(-.19,.19))*tau/n
        m.v.append(p+size*((cos(t)*u+sin(t)*v)*r.uniform(.61,1.19)+UP*r.uniform(-.27,.14)))
    m.v.append(p+size*(UP*h+r.uniform(-.42,.37)*u+r.uniform(-.35,.4)*v))
    m.v.append(p+size*(-UP*(h+.15)+r.uniform(-.32,.29)*u+r.uniform(-.17,.28)*v))
    for j in range(n):
        l=(j+1)%n
        m.face((q+j,q+l,q+n),stuff)
        m.face((q+j,q+n+1,q+l),stuff)

def shape_earth(m,t,anchors,turns=None,label='grit',smooth=True):
    ob=m.emit(t.bed+'_'+label,smooth=smooth)
    if not t.dig: return ob
    # Derive displacement from the soil immediately underneath. Larger
    # grains roll as the fingers pull them out of their pockets.
    a=np.array(anchors)
    delta=np.array(m.v)-a
    idx=np.flatnonzero(np.r_[True,np.any(np.diff(a,axis=0)!=0,axis=1)])
    top=np.maximum(.0,np.maximum.reduceat(delta[:,2],idx))
    count=np.diff(np.r_[idx,len(delta)])
    # The contact limit includes each pebble's proud height, so its cap
    # stays at palm level while loose mix squeezes up between its neighbours.
    base=a[idx]
    # On the steep edge of a contact patch a large clod can roll proud
    # of its own centre. Allow for the exposed shoulder as well as the cap.
    compact={name:value for name,value,keys in brush(base,top*1.037)}
    extra={name:compact[name]-value for name,value,keys in brush(base) if name not in ('Rake','Backfill')}
    for name,move,timing in t.carried(base):
        if name in extra: move+=extra[name]
        move=np.repeat(move,count,axis=0)
        if turns is not None and name=='Rake':
            change=np.array(turns)*np.clip(-move[:,0]/.052,0,1)
            # The top rolls under the fingertips in the direction of travel.
            axis=np.array([-.385,-.923,0.])
            move+=np.cross(axis,delta)*np.sin(change)[:,None]+np.cross(axis,np.cross(axis,delta))*(1-np.cos(change))[:,None]
            # Small grains turn in the bed. A larger clod rides up on its edge.
            lift=np.repeat(np.minimum(.0016,.36*top),count)
            move[:,2]+=lift*np.sin(change)
        flex(ob,name,move,earth_times(timing))
    B.linear(ob.data.shape_keys)
    return ob

def crust(m,first,face):
    # The smaller grains on a lump inherit its rocking and its motion as
    # a group. Cast from inside so the bright edges always meet the lump.
    hull=BVHTree.FromPolygons(m.v[first:],[tuple(i-first for i in f) for f in m.f[face:]])
    def seat(p,offset,size):
        hit,n,_,_=hull.ray_cast(p,offset.normalized())
        return hit+n*(.062*size) if hit is not None else p+offset*.56
    return seat

def clods(t):

    r=Random(SEED+400+BEDS.index(t.bed))
    m=Mesh()
    centres=[]
    turns=[]
    n=CLODS+PEBBLES if t.dig else C_CLODS[t.bed]
    used=[]
    for j in range(n):
        stone=j>=CLODS if t.dig else j%6==1
        rd=r.uniform(.006,.014) if stone else r.uniform(.0065,.021)
        for trial in range(40):
            if t.dig:
                x,y,w,h=r.choice(PATCHES[:3] if j%2 else PATCHES)
                x,y=r.gauss(x,w*.74),r.gauss(y,w*.67)
                if j<12:
                    theta=j*2.4
                    x=PX+cos(theta)*.125
                    y=PY+sin(theta)*.135
                if j in (12,13,14,85,86,87,88): x,y=r.gauss(-1.865,.042),r.gauss(-3.73,.041)
                if hypot(x-PX,y-PY)<.095 or hypot(x-B.BOTTLE[0],y-B.BOTTLE[1])<.080: continue
            else: x,y=r.uniform(t.u[0],t.u[-1]),r.uniform(t.v[0],t.v[-1])
            if min(x-t.u[0],t.u[-1]-x,y-t.v[0],t.v[-1]-y)<rd*1.25: continue
            if any(hypot(xx-x,yy-y)<.90*(rd+radius) for xx,yy,radius in used): continue
            break
        used.append((x,y,rd))
        z=t.sample(x,y)
        p=V((x,y,z+rd*r.uniform(-.07,.32)))
        q=len(m.v)
        matname=r.choice(('stone','shale','pumice','stone')) if stone else r.choice(('loam','loam','rock','humus'))
        face=len(m.f)
        m.rock(r,p,rd,matname,9 if t.dig else 6)
        if t.dig and not stone:
            on_crust=crust(m,q,face)
            for i in range(r.randint(3,9)):
                offset=aim(r.uniform(0,tau))*rd*r.uniform(.24,.89)
                offset.z=rd*r.uniform(.12,.56)
                size=r.uniform(.19,.55)*rd
                grain(m,r,on_crust(p,offset,size),size,r.choice((matname,'humus','loam','rock')))
        centres.extend([(x,y,z)]*(len(m.v)-q))
        turns.extend([r.uniform(.25,1.19)]*(len(m.v)-q))
    shape_earth(m,t,centres,turns,'clods')

def fines(t):
    # Broken cork and terracotta, pale perlite, flecks of dark wet humus.
    # Leave small packs of finer earth between the dug areas.
    r=Random(SEED+210+BEDS.index(t.bed))
    m=Mesh()
    centres=[]
    patches=[]
    for j in range(FINE_PATCHES):
        x,y=r.uniform(t.u[0],t.u[-1]),r.uniform(t.v[0],t.v[-1])
        patches.append((x,y,r.uniform(.012,.079),r.choice(('brick','lime','cork','pumice','loam','humus','rock','humus_wet'))))
    for j in range(FINE_COUNT if t.dig else C_GRIT[t.bed]):
        if j%5<2:
            a,b,w,d=r.choice(patches)
            x,y=r.gauss(a,w),r.gauss(b,w*.78)
        elif t.dig and j%5==2:
            a,b,w,h=r.choice(PATCHES[:3] if j%2 else PATCHES)
            x,y=r.gauss(a,w*.61),r.gauss(b,w*.53)
            d=r.choice(('humus','humus','rock','pumice','dust','shale','loam'))
        else:
            x,y=r.uniform(t.u[0],t.u[-1]),r.uniform(t.v[0],t.v[-1])
            d=r.choice(('cork','humus_wet','loam','dust','humus','humus','loam','loam','shale','pumice','lime','brick','rock'))
        if min(x-t.u[0],t.u[-1]-x,y-t.v[0],t.v[-1]-y)<.006: continue
        if t.dig and hypot(x-PX,y-PY)<.096: continue
        z,normal=t.support(x,y)
        radius=(.00125+.0074*r.random()**2)*(.75 if d=='lime' else 1.)
        q=len(m.v)
        grain(m,r,O,radius,d,j%3==0)
        # The fragment's broad face follows the local slope of the mix.
        # Small chips lodge in fissures while the larger, heavier fragments
        # have settled a little into the bed.
        turn=UP.rotation_difference(normal)
        centre=V((x,y,z))+normal*radius*(.205 if radius>.005 else .24)
        for k in range(q,len(m.v)): m.v[k]=centre+turn@m.v[k]
        centres.extend([(x,y,z)]*(len(m.v)-q))
    shape_earth(m,t,centres,None,'fines',False)

# Fragments of old pots, charcoal and pumice mixed into the raised bed.
# Marks are (centre, spread, number of fragments). Keep some dark earth
# between the hands and in front of the plant.
CROCKS = (
    (-.863,-3.779,.095,.080,106),
    (-1.118,-3.428,.116,.041,96),
    (-1.560,-3.482,.132,.068,144),
    (-1.934,-3.768,.108,.052,128),
    (-2.239,-3.546,.174,.094,133),
    (-2.532,-3.763,.092,.076,64),
    (-2.847,-3.582,.143,.103,149),
    (-3.118,-3.414,.106,.060,81),
    (-3.503,-3.784,.104,.059,68))

def hole_wall(t):
    """Newly exposed soil at the steep shoulder of the planting hole.
    The sides are picked up by the same backfill as the upper bed."""
    r=Random(SEED+117)
    m=Mesh()
    anchors=[]
    for j in range(BANK_GRAINS):
        # Good broken loam with two clusters of pale grit. The deeper,
        # nearly vertical area has roughly three times the surface area
        # one would estimate looking down on the hole from above.
        a=r.uniform(-pi,pi)
        if j%4==1: a=r.gauss(.67 if j%8==1 else 2.47,.23)
        radius=r.triangular(.056,.101,.087)
        x=PX+cos(a)*radius/.965
        y=PY-.009+sin(a)*radius/.90
        z,normal=t.support(x,y)
        p=V((x,y,z))
        size=r.uniform(.0015,.0058)
        colour=r.choice(('rock','shale','humus','loam','loam','cork','humus_wet','humus','dust'))
        if j%23==7: colour='pumice'
        q=len(m.v)
        if j%5: grain(m,r,p,size,colour,True)
        else: m.rock(r,p,size*1.24,colour,5)
        turn=UP.rotation_difference(normal)
        for k in range(q,len(m.v)):
            m.v[k]=p+turn@(m.v[k]-p)+normal*.061*size
        anchors.extend([p[:]]*(len(m.v)-q))
    shape_earth(m,t,anchors,label='bank',smooth=False)

def ceramic(m,r,p,L):
    # An angular shard with a hard dark outside and one fresh edge.
    angle=r.uniform(0,tau)
    u=aim(angle)
    v=UP.cross(u)*r.uniform(.32,.84)
    w=r.uniform(.17,.31)*L
    slope=r.uniform(-.19,.45)
    outline=[(-.98,-.37),(-.64,-.91),(.58,-.69),(1.1,.34),(-.17,1.01)]
    shape=[]
    for x,y in outline:
        a=x+r.uniform(-.17,.17)
        b=y+r.uniform(-.23,.14)
        shape.append((a,b))
    start=len(m.v)
    for z in (-1,1):
        for a,b in shape:
            pt=p+L*(u*a+v*b+UP*(a*slope+.122*b*b))
            pt+=UP*w*(z+r.uniform(-.16,.19))
            if z==1: pt+=u*.27*w
            m.v.append(pt)
    for j in range(5):
        a=start+j
        b=start+(j+1)%5
        m.face((a,b,b+5,a+5),'fracture' if j==2 else 'brick')
    m.face(tuple(range(start+4,start-1,-1)),'humus')
    m.face(tuple(range(start+5,start+10)),r.choice(('brick','terracotta_chip','brick','cork')))

def compost(t):
    r=Random(SEED+3336)
    m=Mesh()
    anchor=[]
    turns=[]
    large=[]
    for a,b,w,d,total in CROCKS:
        for j in range(total):
            x,y=r.gauss(a,w),r.gauss(b,d)
            if min(x-t.u[0],t.u[-1]-x,y-t.v[0],t.v[-1]-y)<.018: continue
            if hypot(x-PX,y-PY)<.116 or hypot(x-B.BOTTLE[0],y-B.BOTTLE[1])<.067: continue
            z=t.sample(x,y)
            before=len(m.v)
            p=V((x,y,z))
            if j%17==1:
                if any(hypot(x-i,y-k)<.023 for i,k in large): continue
                ceramic(m,r,p+UP*.0015,r.uniform(.0063,.0129))
                large.append((x,y))
            elif j%6==0:
                size=r.uniform(.0021,.0054)
                m.rock(r,p,size,r.choice(('lime','shale','rock','cork','humus_wet','loam')),5)
            else:
                material=r.choice(('perlite','perlite','lime','lime','shale','brick','rock','dust','humus','humus_wet'))
                size=.00127+r.random()**1.73*.00381
                grain(m,r,p+UP*size*.16,size,material,j%4==1)
            addition=len(m.v)-before
            anchor.extend([p[:]]*addition)
            turns.extend([r.uniform(.4,1.)]*addition)
    # Clay edges remain crisp, and are carried by the same grid as the
    # grains in front of the hand.
    ob=shape_earth(m,t,anchor,turns,'potting_fragments',False)
    ob['shards']=len(large)
    ob['particles']=len(turns) and sum(anchor[i]!=anchor[i-1] for i in range(len(anchor)))

def loose_mix(t):
    """Separate fragments in the compost. Split one small mesh of examples
    into instances, carried on vertices bound to the animated planting bed.
    Work at the local scale of the original scans, including in the shader."""
    r=Random(133891)
    if 'charcoal' not in M:
        c=Shader(mat('charcoal','2c211b',.84))
        line=c.noise(489,4,.68,c.vector('MULTIPLY',c.pos,(.17,.86,1.)),.29)
        c.put('Base Color',c.mix(c.remap(line,.32,.72),'1d1614','594136'))
        c.put('Specular IOR Level',.22)
        c.bump(line,.0019,.76)
    m=Mesh()
    groups=[]
    smooth=[]
    radii=[]
    # A handful of compressed clods, porous pale pumice, charcoal flakes
    # and angular old drainage crocks.
    crust_rng=Random(SEED+9058)
    families=((10,'clod',.012),(6,'char',.010),(6,'chip',.011),
              (6,'chalk',.005),(7,'grit',.006))
    recipe={}
    for count,kind,size in families:
        recipe[kind]=range(len(radii),len(radii)+count)
        for j in range(count):
            q,f=len(m.v),len(m.f)
            if kind=='chip':
                ceramic(m,r,V(O),size)
            elif kind=='clod':
                matname=('humus','loam','rock','humus_wet','loam')[j%5]
                m.rock(r,O,size,matname,6+(j%3))
                seat=crust(m,q,f)
                for k in range(6+j%4):
                    axis=aim(r.uniform(0,tau))
                    axis.z=r.uniform(-.29,1.7)
                    scale=size*r.uniform(.22,.56)
                    p=seat(V(O),axis,scale)
                    mt=r.choice(('loam','humus',matname,'humus_wet','rock'))
                    if k==0 and j%3==1: mt='dust'
                    grain(m,r,p,scale,mt,True)
            elif kind=='char':
                m.rock(r,O,size,('humus_wet','charcoal','cork')[j%3],5,
                       (1.,r.uniform(.42,.91),r.uniform(.34,.67)))
                for u in m.v[q:]:
                    u.z+=.22*u.x
            elif kind=='chalk':
                m.rock(r,O,size,('pumice','lime','perlite')[j%3],5)
            else:
                grain(m,r,O,size,r.choice(('rock','dust','loam','humus','shale','stone')))
            # Fine adherent grains interrupt the long rim of a sherd or
            # the even gloss of a lump. Keep the broad clay facets visible.
            if kind in ('clod','char','chip'):
                speckle=crust(m,q,f)
                for k in range((3 if kind=='char' else 5)+j%3):
                    ray=aim(crust_rng.uniform(0,tau))
                    ray.z=crust_rng.uniform(.12,1.03) if kind!='chip' else crust_rng.uniform(.03,.44)
                    rad=size*crust_rng.uniform(.085,.215)
                    foot=speckle(V(O),ray,rad)
                    colour=crust_rng.choice(('humus','dust','rock','humus_wet','loam','loam'))
                    grain(m,crust_rng,foot,rad,colour,True)
            groups.extend([len(radii)]*(len(m.v)-q))
            smooth.extend([(kind in ('clod','char','chalk') and j%4!=2)]*(len(m.f)-f))
            radii.append(size)
    count=len(m.v)
    scale=[]
    angles=[]
    up=[]
    points=[]
    rr=Random(SEED+3994+BEDS.index(t.bed))
    def within(x,y,sz):
        if min(x-t.u[0],t.u[-1]-x,y-t.v[0],t.v[-1]-y)<1.18*sz: return False
        if t.bed=='S1':
            if hypot(x-B.BOTTLE[0],y-B.BOTTLE[1])<.061+sz: return False
            if hypot(x-PX,y-PY)<.108+sz: return False
        return True
    taken={}
    def put(x,y,sz,kind):
        if not within(x,y,sz): return
        # Reject the largest overlaps. Allow little pieces in the shadows
        # of the big ones. The broad underside follows the actual triangle.
        ix,iy=floor(x*24),floor(y*24)
        for a in (ix-1,ix,ix+1):
            for b in (iy-1,iy,iy+1):
                for xx,yy,w in taken.get((a,b),()):
                    if hypot(x-xx,y-yy)<.75*(w+sz): return
        z,n=t.support(x,y)
        if n.z<.59: return
        taken.setdefault((ix,iy),[]).append((x,y,sz))
        h=rr.uniform(.12,.36) if kind!='chip' else rr.uniform(.033,.16)
        size=rr.uniform(.75,1.36)
        width=rr.uniform(.81,1.29)
        slope=rr.uniform(-.41,.41) if kind in ('char','chip') else rr.uniform(-.25,.25)
        tilt=UP.rotation_difference(UP.lerp(n,.65).normalized()).to_matrix()
        pose=tilt@Matrix.Rotation(rr.uniform(0,tau),3,'Z')@Matrix.Rotation(slope,3,'Y')
        index=rr.choice(recipe[kind])
        factor=sz/radii[index]
        groups.append(index)
        scale.append((factor,factor*width,factor*size))
        angles.append(pose.to_euler()[:])
        p=V((x,y,z))
        points.append(p[:])
        m.v.append(p+n*(sz*h))
        up.append(sz*(.73*size+h))
    # Partly buried masses, with the coarser fraction worked to the top in
    # a couple of places. The area below the right wrist is kept low.
    if t.dig:
        centres=[(-1.084,-3.56,.119,.14),(-1.315,-3.83,.144,.053),
                 (-.82,-3.80,.10,.070),(-1.436,-3.37,.14,.06),
                 (-1.798,-3.57,.084,.126),(-2.285,-3.59,.122,.156),
                 (-2.591,-3.66,.115,.131),(-3.455,-3.34,.157,.084)]
    else:
        centres=[(rr.uniform(t.u[0],t.u[-1]),rr.uniform(t.v[0],t.v[-1]),.083,.071)
                 for _ in range(5)]
    # Length in metres of one side of the square holding a loose group.
    groups_n=235 if t.dig else 59 if t.bed=='F1' else 75
    for j in range(groups_n):
        if j%2 and t.dig:
            x,y,u,v=rr.choice(centres)
            x,y=rr.gauss(x,u),rr.gauss(y,v)
        else:
            x=rr.uniform(t.u[0]+.019,t.u[-1]-.019)
            y=rr.uniform(t.v[0]+.019,t.v[-1]-.019)
        if not within(x,y,.013): continue
        size=rr.uniform(.008,.019)
        kind=rr.choice(('chip','char','clod','clod','clod','char','clod'))
        if kind in ('chip','char'): size*=.83
        if t.dig and hypot(x+1.9,y+3.73)<.192: size*=.71
        put(x,y,size,kind)
        spread=rr.uniform(.021,.057)
        # Very discontinuous scatter, bright particles mainly where a
        # pumice pocket or a single sherd has split.
        inclusions=rr.choice((('chalk','char','grit'),('grit','char','clod'),
                               ('grit','grit','chalk'),('chip','char','grit')))
        for k in range(rr.randint(5,19)):
            sub=rr.choice(inclusions)
            dx,dy=rr.gauss(.0,spread),rr.gauss(.0,spread*.63)
            radius=rr.uniform(.0022,.0067) if sub=='chalk' else rr.uniform(.003,.0107)
            put(x+dx,y+dy,radius,sub)
    if t.dig:
        # A finer grade caught between the large chips. In patches beside
        # the waterer it is mixed with the dark fines swept off the rim.
        for i in range(148):
            a,b,w,d=rr.choice(centres)
            x,y=rr.gauss(a,w*1.36),rr.gauss(b,d)
            kinds=rr.choice((('chalk','grit','grit'),('char','grit','chip'),('char','chalk','grit')))
            for j in range(rr.randint(3,15)):
                put(rr.gauss(x,.042),rr.gauss(y,.028),rr.uniform(.0016,.0046),rr.choice(kinds))
        # From about two pixels up in the near view. Crowded especially
        # where the old watering pot and its dressing disturbed the surface.
        for i in range(113):
            x,y=rr.gauss(-1.016,.214),rr.gauss(-3.619,.148)
            for j in range(rr.randint(4,14)):
                material=rr.choice(('grit','grit','clod','chalk','chalk','grit','chip'))
                put(rr.gauss(x,.023),rr.gauss(y,.017),rr.uniform(.00119,.00355),material)
    ob=m.emit(t.bed+'_loose_mix',smooth=False)
    ob.data.polygons.foreach_set('use_smooth',np.asarray(smooth,dtype=bool))
    ob['grains']=len(points)
    ob['variants']=len(radii)
    def field(name,typ,data):
        a=ob.data.attributes.new(PREFIX+name,typ,'POINT')
        vec=typ=='FLOAT_VECTOR'
        a.data.foreach_set('vector' if vec else 'value',np.asarray(data,
            dtype='f' if vec or typ=='FLOAT' else bool if typ=='BOOLEAN' else 'i').ravel())
    field('seat','BOOLEAN',np.arange(len(m.v))>=count)
    field('recipe','INT',groups)
    field('dimensions','FLOAT_VECTOR',[(1,1,1)]*count+scale)
    field('attitude','FLOAT_VECTOR',[O]*count+angles)
    if t.dig:
        # Rotation is driven by the distance travelled over the ground.
        # Compaction alone should push a clod down without spinning it.
        field('rest','FLOAT_VECTOR',m.v)
        field('roll','FLOAT',[0.]*count+[rr.uniform(8.5,20.)/(1+.041*h*1000) for h in up])
        # Same barycentric binding and compliance as the large clods.
        src=np.array(points)
        extra={name:d for name,d,_ in brush(src,np.array(up))}
        for name,d,_ in brush(src): extra[name]-=d
        delta=np.zeros((len(m.v),3))
        for name,move,keys in t.carried(src):
            delta[count:]=move+extra[name]
            flex(ob,name,delta,earth_times(keys))
        B.linear(ob.data.shape_keys)
    ng=bpy.data.node_groups.new(ob.name+'_instances','GeometryNodeTree')
    for k in ('INPUT','OUTPUT'): ng.interface.new_socket(name='Geometry',in_out=k,socket_type='NodeSocketGeometry')
    def node(name,x,y):
        n=ng.nodes.new(name)
        n.location=(x,y)
        return n
    def read(name,typ,x,y):
        a=node('GeometryNodeInputNamedAttribute',x,y)
        a.data_type=typ
        a.inputs['Name'].default_value=PREFIX+name
        return a.outputs[0]
    link=ng.links.new
    inp=node('NodeGroupInput',-980,300)
    out=node('NodeGroupOutput',300,290)
    sep=node('GeometryNodeSeparateGeometry',-700,260)
    split=node('GeometryNodeSplitToInstances',-418,140)
    place=node('GeometryNodeInstanceOnPoints',0,290)
    place.inputs['Pick Instance'].default_value=True
    link(inp.outputs[0],sep.inputs[0])
    link(read('seat','BOOLEAN',-980,69),sep.inputs[1])
    link(sep.outputs[0],place.inputs['Points'])
    link(sep.outputs[1],split.inputs['Geometry'])
    index=read('recipe','INT',-700,-152)
    link(index,split.inputs['Group ID'])
    link(index,place.inputs['Instance Index'])
    link(split.outputs[0],place.inputs['Instance'])
    link(read('dimensions','FLOAT_VECTOR',-259,-433),place.inputs['Scale'])
    turn=node('FunctionNodeEulerToRotation',-239,-256)
    link(read('attitude','FLOAT_VECTOR',-505,-320),turn.inputs[0])
    rotation=turn.outputs[0]
    if t.dig:
        off=node('ShaderNodeVectorMath',-1034,-520)
        off.operation='SUBTRACT'
        link(node('GeometryNodeInputPosition',-1265,-507).outputs[0],off.inputs[0])
        link(read('rest','FLOAT_VECTOR',-1265,-619),off.inputs[1])
        axis=node('ShaderNodeVectorMath',-832,-520)
        axis.operation='CROSS_PRODUCT'
        axis.inputs[0].default_value=UP
        link(off.outputs[0],axis.inputs[1])
        dist=node('ShaderNodeVectorMath',-632,-732)
        dist.operation='LENGTH'
        link(axis.outputs[0],dist.inputs[0])
        angle=node('ShaderNodeMath',-415,-748)
        angle.operation='MULTIPLY'
        angle.use_clamp=True
        link(dist.outputs['Value'],angle.inputs[0])
        link(read('roll','FLOAT',-632,-901),angle.inputs[1])
        spin=node('FunctionNodeAxisAngleToRotation',-207,-672)
        link(axis.outputs[0],spin.inputs['Axis'])
        link(angle.outputs[0],spin.inputs['Angle'])
        add=node('FunctionNodeRotateRotation',-13,-252)
        add.rotation_space='GLOBAL'
        link(rotation,add.inputs['Rotation'])
        link(spin.outputs[0],add.inputs['Rotate By'])
        rotation=add.outputs[0]
        place.location.x=220
        out.location.x=482
    link(rotation,place.inputs['Rotation'])
    link(place.outputs[0],out.inputs[0])
    ob.modifiers.new('Loose fragments','NODES').node_group=ng

def fibres(t):
    r=Random(SEED+719)
    m=Mesh()
    for i in range(FIBRES):
        p=V((r.uniform(t.u[0]+.027,t.u[-1]-.027),r.uniform(t.v[0]+.024,t.v[-1]-.024),0))
        if hypot(p.x-PX,p.y-PY)<.32 or hypot(p.x-PX-.235,p.y-PY+.09)<.162: continue
        p.z=t.sample(p.x,p.y)
        a=r.uniform(0,tau)
        length=r.uniform(.009,.049)
        rad=r.uniform(.00033,.00134)
        bend=r.uniform(-.7,.7)
        pts=[]
        for j in range(6):
            s=j/5-.5
            q=p+s*length*aim(a+s*bend)
            h=t.sample(q.x,q.y)
            q.z=h+.25*rad+r.uniform(-.001,.0006)
            pts.append(q)
        m.tube(pts,[rad*r.uniform(.5,1.22) for j in pts],r.choice(('root2','twig','humus','cork')),4)
    m.emit('spent_roots')

# ---------------- the plant in hand ----------------
ROOT_TRACE=(
    # Wrapped coordinate (mm from the near generator, depth mm).
    # Long feeder roots turning along the moulded surface of the nursery pot.
    [(-61,-5),(-60,18),(-49,31),(-47,42),(-36,53),(-36,59),(-27,68),(-22,76),(-23,95),(-12,109)],
    [(-35,-7),(-25,7),(-19,13),(-12,21),(10,26),(18,39),(15,45),(7,48),(2,54),(5,66),(16,76),(17,85),(25,98),(23,113)],
    [(37,-3),(35,15),(40,30),(51,38),(54,44),(52,48),(41,52),(35,60),(38,68),(57,73),(69,90)],
    [(-121,92),(-65,84),(-36,91),(-16,92),(-5,91),(8,96),(4,102),(-11,105),(-17,112),(-8,119)],
    [(-13,42),(-9,50),(-17,61),(-17,68),(-7,73),(3,72),(8,79),(6,88),(14,93)],
    [(81,65),(38,87),(35,100),(37,107),(27,114),(-17,117),(-34,111),(-53,113),(-90,117)]
)
def plug_skin(angle,depth):
    """One surface for the plug, fine roots and falling grain launch sites."""
    t=B.clamp(depth/B.PLUG_H)
    r=.5*B.PLUG_D*(1-.24*t)
    r-=.0032*B.ease(t,.91,1)+.0031*B.ease(t,.078,0)
    d=.0014*sin(angle*5+t*7)+.0011*sin(angle*8-14*t+2)+.00083*cos(20*t+angle*13)
    d+=.00075*sin(42*t+angle*19)*cos(angle*6-t*19)
    # A little compression under the opposing pads.
    d-=.00175*abs(cos(angle))**16
    return aim(angle)*(r+d)-UP*depth

def nursery_materials():
    # Richer, more fibrous mix in the nursery pot. The moist sides have been
    # squeezed against its wall. Small glazed spots occur between the fibres.
    m=M['nursery']=M['loam'].copy()
    m.name=PREFIX+'nursery'
    s=Shader(m)
    grain=s.noise(651,3,.67)
    patch=s.noise(56,4,.64,warp=.17)
    pulp=s.noise(298,3,.54,s.vector('MULTIPLY',s.pos,(1,1,.42)),.74)
    f=s.remap(patch,.244,.74,.13,.43)
    c=s.mix(f,s.get('Base Color'),s.mix(s.remap(pulp,.29,.71),'271915','63422c'))
    c=s.mix(s.remap(grain,.649,.782,0,.81),c,'9a856b')
    s.put('Base Color',s.mix(1,c,s.remap(pulp,.31,.65,.62,1.38),'MULTIPLY'))
    s.put('Roughness',s.remap(s.fx('ADD',patch,s.fx('MULTIPLY',grain,.5)),.45,.97,.31,.77))
    s.bump(pulp,.00117,.57)
    for key,dark,light in (('root','916744','eee0c5'),('root2','765632','d2af80')):
        s=Shader(M[key])
        dry=s.noise(85,4,.69,warp=.3)
        speck=s.noise(873,2,.67)
        c=s.mix(s.remap(dry,.19,.64),dark,light)
        c=s.mix(s.remap(speck,.58,.76),c,'483122','MULTIPLY')
        # Soil stains are stronger in the tightly wound lower mat.
        depth=s.new('SeparateXYZ',s.pos).outputs[2]
        lower=s.fx('MULTIPLY',s.remap(depth,-.046,-.111),s.remap(dry,.26,.68,.42,.086))
        c=s.mix(lower,c,'886239','MULTIPLY')
        s.put('Base Color',c)
        s.put('Roughness',s.remap(speck,.33,.65,.31,.61))
        s.put('Subsurface Weight',.11)
        s.put('Subsurface Scale',.00056)
        s.put('Subsurface Radius',(.90,.66,.33))
        s.bump(speck,.00027)


def rootball(o):
    nursery_materials()
    m=Mesh()
    n=PLUG_SEGMENTS
    r=Random(SEED+33)
    # Taper and rounded foot. Crown has its own topography, not a flat cap.
    for j in range(48):
        depth=B.PLUG_H*(1-j/47)
        for i in range(n):
            a=tau*(i+r.uniform(-.24,.24))/n
            p=plug_skin(a,depth)+aim(a)*r.uniform(-.00155,.00105)
            p.z+=r.uniform(-.0013,.0013)
            m.v.append(p)
        if j: m.join(len(m.v)-2*n,n,'nursery')
    for j in range(1,20):
        t=j/20
        for i in range(n):
            a=tau*(i+r.uniform(-.24,.24))/n
            p=plug_skin(a,0)*(1-t)
            p.z=.002*sin(t*4)+.0015*sin(a*7)*sin(pi*t)+r.uniform(-.002,.002)
            m.v.append(p)
        m.join(len(m.v)-2*n,n,'nursery')
    m.face(tuple(range(len(m.v)-n,len(m.v))),'nursery')
    for j in range(5):
        p=aim(tau*j/5)
        q=p*.007
        m.rock(r,q-UP*.118,.005,'nursery')
    # Add rings recessed between the foot and base (drainage lips of the pot).
    t=len(m.v)
    for j in range(5):
        for i in range(n):
            a=tau*i/n
            p=plug_skin(a,B.PLUG_H)*(.93-j*.205)
            p.z=-B.PLUG_H+r.uniform(.000,.0023)
            m.v.append(p)
        for i in range(n):
            a=t+(j-1)*n if j else 0
            h=(i+1)%n
            m.face((a+i,t+j*n+i,t+j*n+h,a+h),'nursery')
    m.face(tuple(reversed(range(len(m.v)-n,len(m.v)))),'nursery')
    skin=BVHTree.FromPolygons(m.v,m.f)
    m.emit('plug',parent=o)
    feeder_roots(o)
    m=Mesh()
    for j in range(PLUG_GRAINS):
        a=r.uniform(0,tau)
        if j%4:
            z=r.uniform(.001,B.PLUG_H-.001)
            p=plug_skin(a,z)
        else:
            p=aim(a)*sqrt(r.random())*.06
            p.z=.0021
        size=.00088+.00352*r.random()**2
        mt=r.choice(('perlite','cork','dust','humus','rock','loam','loam','rock','humus_wet','loam','humus','humus_wet'))
        if mt=='perlite': size*=.62
        # Stick grains to the actual triangulation, including grit on the
        # exposed upper face which otherwise hovers over the low troughs.
        if j%4:
            hit=skin.ray_cast(aim(a)*.080-z*UP,-aim(a))
        else:
            hit=skin.ray_cast(p+.016*UP,-UP)
        if hit[0] is None: continue
        p=hit[0]+hit[1]*size*.085
        if size>.0027: m.rock(r,p,size,mt,5)
        else: grain(m,r,p,size,mt)
    m.emit('plug_aggregate',parent=o)
    # Scattered pale inclusions and bits of bark trapped where roots emerge.
    m=Mesh()
    for j in range(BARK_CHIPS):
        a=r.uniform(.42,2.98)
        v=aim(a)
        d=r.uniform(.002,.116)
        p,norm,_,_=skin.ray_cast(v*.082-d*UP,-v)
        if p is None: continue
        if j%6:
            grain(m,r,p,r.uniform(.00048,.00127),
                  r.choice(('perlite','lime','pumice','dust','humus','cork')),True)
        else:
            t=UP.cross(v)*r.uniform(.0011,.0044)+UP*r.uniform(-.0031,.0039)
            m.tube([p-t,p+norm*.00044,p+t],[.00038,.00092,.00019],r.choice(('cork','twig','humus')),4)
    # The pot has pulled away a piece of the crust at the root mat. Rupture
    # is uneven, with a few larger lumps near the free, lower edge.
    for a,z in ((.48,.085),(1.47,.096),(2.10,.072),(1.91,.027),(.87,.059),(.79,.111)):
        for j in range(9):
            v=aim(a+r.gauss(0,.147))
            h=min(.117,max(.005,r.gauss(z,.007)))
            p,norm,_,_=skin.ray_cast(v*.085-h*UP,-v)
            if p is None: continue
            radius=r.uniform(.0014,.0052)
            grain(m,r,p+norm*radius*.22,radius,
                  r.choice(('cork','humus','rock','humus_wet','loam','loam','dust')))
    m.emit('plug_bark',parent=o,smooth=False)
    tail(o)
    press_plug(o)

def press_plug(o):
    # Use the same contact surface for clinging roots, crumbs, compost
    # and the newly filled bank. Keep the foot and stem anchor fixed.
    for ob in o.children:
        points=np.empty(len(ob.data.vertices)*3,dtype='f')
        ob.data.vertices.foreach_get('co',points)
        x,y,z=points.reshape(-1,3).T
        if z.max()<-.05: continue
        surface=np.clip((z+.037)/.037,0,1)
        u=(x-.016)/.012
        v=(y-.031)/.016
        tip=.0032*np.exp(-u*u-v*v)
        tip+=.0019*np.exp(-((x+.020)/.013)**2-((y-.012)/.013)**2)
        thumb=.0018*np.exp(-((x-.016)/.015)**2-((y+.060)/.014)**2-((z+.027)/.019)**2)
        delta=np.column_stack((np.zeros_like(y),thumb,-tip*surface))
        flex(ob,'Holding pads',delta,[(84,1),(116,1),(119,.73)])
        cap=np.minimum(ceiling(x,y,FIRM_LEFT),ceiling(x,y,FIRM_RIGHT))
        depth=np.maximum(.0,SOIL+.0042-cap)*surface
        depth+=np.maximum(.0,z-.0042)*np.clip((SOIL+.009-cap)/.005,0,1)
        delta=np.column_stack((np.zeros_like(x),np.zeros_like(y),-depth))
        flex(ob,'Seal at collar',delta,earth_times(EARLY_PALM))
        B.linear(ob.data.shape_keys)

def sample_path(points,n):
    # Catmull-Rom samples through a chain of bends in the root surface.
    points=list(map(V,points))
    pts=[]
    for j in range(len(points)-1):
        a,b,c,d=points[max(0,j-1)],points[j],points[j+1],points[min(j+2,len(points)-1)]
        for i in range(n):
            t=i/n
            pts.append(b+(c-a)*(.5*t)+(.5*(2*a-5*b+4*c-d))*t*t+(.5*(3*b-3*c+d-a))*t**3)
    return pts+[points[-1]]

def feeder_roots(parent):
    r=Random(SEED+1147)
    m=Mesh()
    def trace(line,rr,pigment,seed,density=5,n=5,attach=None):
        samples=sample_path(line,density)
        pts=[]
        radii=[]
        for j,p in enumerate(samples):
            t=j/(len(samples)-1)
            wobble=.006*sin(j*1.86+seed)+.019*sin(j*.58)
            a=1.76+p.x/57+wobble
            d=p.y*.001+.00066*cos(j*.87+seed)
            seat=.00016+.00078*sin(t*15+seed)+.00041*cos(t*51-seed)
            q=plug_skin(a,min(B.PLUG_H,d))+aim(a)*seat
            if d<.004:
                q-=aim(a)*(.010*B.ease(d,.004,-.006))
                q.z=min(.0002,q.z)
            if d>.112:
                q-=aim(a)*(.002*B.ease(d,.112,.120))
            pts.append(q)
            radii.append(rr*r.uniform(.84,1.12)*(1-.67*t**1.37))
        if attach is not None: pts[0]=attach
        m.tube(pts,radii,pigment,n)
        # Branch directly on the leader. The tips disappear back into the
        # wall. Keep a little daylight under the occasional arched root.
        if density!=8: return pts
        fine=Random(SEED+595*seed)
        for j in range(fine.randint(5,10),len(pts)-5,6):
            p=pts[j]
            a=atan2(p.y,p.x)
            z=-p.z
            if z<.005 or z>.113: continue
            side=fine.choice((-1,1))
            length=fine.uniform(.004,.016)
            hair=[p]
            rr=fine.uniform(.00018,.00035)
            for h in range(1,8):
                t=h/7.
                x=length*t
                u=a+(side*x+.0017*sin(5*t+j)*t)/max(.043,hypot(p.x,p.y))
                d=min(.119,z+x*(.81+.28*sin(t*4+j)))
                q=plug_skin(u,d)+aim(u)*(.00061*sin(t*3.9)-.00029*t)
                hair.append(p.lerp(q,min(1,t*2.8)))
            m.tube(hair,[rr*(1-t/8.32) for t in range(8)],
                   fine.choice(('root','root','root2')),4)
        return pts
    for j,line in enumerate(ROOT_TRACE):
        leader=trace(line,r.uniform(.00066,.00109),('root2','root','root','root2','root','root')[j],j+1,8)
        for idx in range(2,len(line)-2,2):
            x,y=line[idx]
            side=r.choice((-1,1))
            rr=r.uniform(.00026,.00046)
            trace([(x,y),(x+4*side,y+4),(x+9*side,y+7),(x+13*side,y+15),(x+19*side,y+18)],
                  rr,r.choice(('root2','root')),r.randrange(30),4,4,leader[idx*8])
    for j in range(ROOT_LEADERS):
        x=r.uniform(62,288)
        y=r.uniform(-8,43)
        line=[(x,y)]
        for k in range(9):
            x+=r.uniform(-13,14)
            y+=r.uniform(5,18)
            line.append((x,min(y,119)))
            if y>=117: break
        trace(line,r.uniform(.00041,.00087),r.choice(('root2','root')),23+j,5)
    # The strongest circling roots turn when they reach the foot of the
    # mould. Two finer forks across the face retreat behind the dark crumbs.
    for j,path in enumerate((
        [(-54,49),(-52,68),(-46,72),(-37,86),(-31,102),(-21,108),(1,114),(30,112),(52,104)],
        [(64,83),(50,92),(32,97),(20,106),(-4,110),(-33,108),(-45,103),(-56,99)],
        [(-28,4),(-32,21),(-27,28),(-25,40),(-19,46),(-23,63),(-15,70)],
        [(11,37),(21,39),(33,49),(25,58),(21,70),(18,79)])):
        trace(path,.00082 if j<2 else .00048,'root' if j!=3 else 'root2',92+j,8,4)
    m.emit('plug_radicles',parent=parent)

def tail(o):
    # A loose root under the thumb swings on lowering, then curls into the hole.
    m=Mesh()
    t=2.46
    p=plug_skin(t,.113)
    line=sample_path([p,p+V((.001,.001,-.006)),p+V((.003,.002,-.013)),
                      p+V((.009,.004,-.018)),p+V((.01,.002,-.025)),p+V((.008,-.003,-.032))],6)
    m.tube(line,[.00071-.00046*i/len(line) for i in range(len(line))],'root',5)
    # A finer second end at the exposed side of the root mass. Its two
    # short laterals still carry specks of the nursery compost.
    q=plug_skin(.91,.11)
    side=sample_path([q,q+V((.005,.003,-.007)),q+V((.005,.004,-.018)),
                      q+V((.001,.003,-.022)),q+V((.002,.002,-.029))],5)
    m.tube(side,[.00060-.00042*i/len(side) for i in range(len(side))],'root',5)
    for j in (7,12):
        e=side[j]
        m.tube([e,e+V((.003,.001,-.001)),e+V((.005,.0,-.006))],[.00028,.00018,.00007],'root2',4)
        grain(m,Random(919+j),e,.0016,'humus',True)
    root=m.emit('loose_radicle',parent=o)
    a=np.array(m.v)-np.array(p)
    f=np.clip(-a[:,2]/.032,0,1)
    shift=np.column_stack((f**2*.007,-f**1.5*.004,f**2*.0015))
    curl=np.column_stack((.008*f**2,-f**2*.018,np.clip((f-.165)*.033,0,.029)))
    flex(root,'Lag',shift,[(84,.1),(95,-.37),(102,.63),(106,-.79),(110,.45),(114,-.32),(117,0)])
    flex(root,'Fold',curl,[(116,0),(118,.48),(120,1.)])

def shedding(t):
    r=Random(SEED+199)
    # A few clusters, not an even stream. Shoot from the moving contour with
    # the current hand velocity, then collide with the actual scooped bed.
    for j in range(CRUMBS):
        m=Mesh()
        size=r.uniform(.00175,.00435) if j%3 else r.uniform(.0046,.0061)
        m.rock(r,O,size,'humus' if j%3==0 else 'loam',6)
        seat=crust(m,0,0)
        for k in range(3):
            v=aim(r.random()*tau)
            grain(m,r,seat(V(O),v,size*.51),size*.51,'humus')
        o=m.emit('crumb_%02d'%j)
        g0=BURST[j]
        theta=r.choice((.91,1.98,2.5))+r.uniform(-.45,.27)
        p=plug_skin(theta,r.uniform(.076,.118))
        # Stagger the sizes and launches. Several grains clear the rim of the
        # hole. The later ones bounce down the bank and get buried.
        d=r.uniform(.21,.46)+(.52 if j in (1,3,4,8) else .0)
        v=aim(theta)*d+(B.plug(g0+.5)-B.plug(g0-.5))*24
        spin=r.uniform(-28.,29.)
        q=B.plug(g0)+p
        for g in range(83,g0+1): key(o,'location',g,B.plug(g)+p)
        key(o,'rotation_euler',g0,O)
        g=g0
        dt=1/(8.*24)
        rot=0.
        def pose(k):
            # Deform the contact site with the soil as the last ones roll in.
            now=q.copy()
            if k>115:
                for _,delta,keys in t.carried(np.array([q[:]])):
                    now+=V(delta[0])*B.at(keys,k)[0]
            key(o,'location',k,now)
            key(o,'rotation_euler',k,(rot,rot*.26,-rot*.43))
        for step in range(120):
            g+=.125
            q+=v*dt-UP*(4.905*dt**2)
            v.z-=9.81*dt
            rot+=spin*dt
            z,normal=t.support(q.x,q.y)
            gap=(q.z-z)*normal.z-size*.31
            hit=gap<0
            if hit:
                q-=normal*gap
                speed=min(v.dot(normal),0.)
                slide=v-normal*speed
                # Wet soil has very low restitution and high dry friction.
                # Steep sides still allow a piece to slip to the bottom.
                slide*=max(.0,1.+.71*speed/max(slide.length,.0001))
                kick=-.12*speed if speed<-.54 else .0
                v=slide+normal*kick
                spin=.61*spin-.28*slide.dot(aim(theta))/size
                if normal.z>.745 and v.length<.064: break
            if hit or step%2: pose(g)
        pose(g)
        for k in range(int(max(115.,g)*2)+1,265): pose(k*.5)
        B.linear(o)

# ---------------- leaves, garden greens and summer stems ----------------
# The principal shoot has nine leaves. Angle around stem in degrees,
# fraction of stem, elevation, twist, length mm, atlas index. Stagger the two
# ranks to keep the strong side leaves in view as the lens rises.
VOLUNTEER = [
   (159,.188,   5, -41,  88, 5),
   ( 15,.299,  10,  27,  89, 7),
   (271,.358, -13, -22,  83, 2),
   (113,.474,   4,  13,  85, 3),
   (194,.520,  22, -35,  90, 4),
   (354,.696,  18,  41,  90, 6),
   (140,.754,  15, -34,  87, 0),
   (264,.843,  26, -18,  74, 1),
   ( 38,.940,  11,  21,  72, 8)]
BLADES=[]
def leaf_material():
    # Trace the scan to fit a cambered blade. Avoid alpha rectangles through
    # the stems. The scanned margin still supplies the fine edge serrations.
    BLADES.clear()
    if B.STATE=='B': mat('midrib','bbc875',.38)
    mat('vein','afbb60' if B.STATE!='D' else '798d44',.49)
    m,cards=assets.atlas(ATLAS,translucency=.30,material=PREFIX+'cuticle')
    M['blade']=m
    s=Shader(m)
    opacity=s.nt.nodes['ASSET_atlas_opacity']
    image=opacity.image
    w,h=image.size
    raw=np.empty(w*h*image.channels,dtype='f')
    image.pixels.foreach_get(raw)
    alpha=raw.reshape(h,w,image.channels)[:,:,0]
    for c in cards:
        u0,v0,u1,v1=c['uv']
        left,bot,right,top=int(u0*w),int(v0*h),int(u1*w),int(v1*h)
        patch=alpha[bot:top,left:right]>.55
        orig=(c['pivot'][0]-u0)/(u1-u0)
        first=np.argmax(patch,axis=1)/patch.shape[1]
        last=1-np.argmax(patch[:,::-1],axis=1)/patch.shape[1]
        useful=np.nonzero(last-first>.093)[0]
        BLADES.append((c,orig,first,last,useful[0],useful[-1]))
    del alpha,raw
    hsv=s.nt.nodes['ASSET_atlas_hsv']
    s.input(hsv.inputs['Value'],s.line('spring_value'))
    s.input(hsv.inputs['Hue'],s.line('green_hue'))
    hsv.inputs['Saturation'].default_value=1.025 if B.STATE!='D' else .865
    s.put('Roughness',s.remap(s.get('Roughness'),.20,.77,.34,.54))
    s.put('IOR',1.425)
    s.put('Coat Weight',.065)
    s.put('Coat Roughness',.28)
    s.nt.nodes['ASSET_atlas_normal_map'].inputs['Strength'].default_value=.76
    # A partly eaten margin is in the scan. Two small internal holes are
    # modelled separately, and speckled compost stays on the lowest leaf.
    dust=s.line('low_leaf')
    fibre=s.noise(534,3,.6,s.new('TexCoord').outputs['UV'])
    lump=s.noise(145,3,.68,s.new('TexCoord').outputs['UV'])
    specks=s.remap(s.fx('ADD',fibre,s.fx('MULTIPLY',lump,.43)),.798,.900)
    dirt=s.fx('MULTIPLY',dust,specks)
    c=hsv.outputs[0]
    if B.STATE!='D':
        # A pale central fold, narrowing towards the tip. Vascular tissue
        # follows the scan. The cuticle is thinner along the rolled edge.
        primary=s.line('new_growth')
        side=s.line('cross_leaf')
        span=s.fx('ABSOLUTE',side)
        stage=s.line('along_leaf')
        peak=s.remap(stage,.0,1.,.075,.026)
        rib=s.remap(span,.0,peak,.74,0.)
        thin=s.remap(span,.86,1.,0.,.32)
        col=s.nt.nodes['ASSET_atlas_color'].outputs[0]
        red,green,_=s.new('SeparateRGB',col).outputs
        vein=s.remap(s.fx('SUBTRACT',red,s.fx('MULTIPLY',green,.60)),.005,.063)
        bright=s.fx('MAXIMUM',rib,s.fx('MULTIPLY',.58,vein))
        tissue=s.noise(21,4,.64,s.new('TexCoord').outputs['UV'])
        mottled=s.mix(1.,c,s.remap(tissue,.32,.69,.58,1.35),'MULTIPLY')
        c=s.mix(bright,mottled,'c1c769')
        edge=s.fx('MULTIPLY',thin,s.remap(tissue,.26,.6,.21,1.))
        c=s.mix(edge,c,'ada64c')
        s.put('Roughness',s.mix(primary,s.get('Roughness'),s.remap(tissue,.31,.71,.32,.52)))
        s.put('Coat Weight',s.remap(primary,0.,1.,.045,.081))
        s.bump(bright,.00049,.76)
    c=s.mix(dirt,c,'2d2015')
    s.put('Base Color',c)
    s.input(s.nt.nodes['ASSET_atlas_through'].inputs[0],c)
    s.bump(dirt,.00065,.73)

# Find room for a blade by changing emergence angles, never its attachment.
# These small changes avoid sheets of foliage passing through their neighbours.
# Test seven pitches across the wind range including both extremes.
class GrowingRoom:
    def __init__(self):
        self.neighbours=[]

    def grow(self,m,start,faces,origin,axis,swing=0,twist=O,wall=-1.e6,rooted=False):
        # The last tube vertices belong to this shoot too (midrib and stalk).
        v=np.array(m.v[start:])
        p=np.array(origin)
        f=np.array(faces,dtype='i')-start
        n=int(f.max()+1)
        f=f.reshape(-1,4)
        if swing:
            f=np.vstack([f+n*i for i in range(7)])
        f=f.tolist()
        axis=axis.normalized()
        unit=Matrix.Identity(3)
        best=None
        d0=v-p
        for yaw,pitch,width,size in SPREAD:
            if not (yaw or pitch or width!=1 or size!=1):
                turn=unit
                side=axis
                points=d0
            else:
                turn=Matrix.Rotation(radians(yaw),3,'Z')@Matrix.Rotation(radians(pitch),3,axis)
                side=turn@axis
                turn=turn@Matrix.Scale(width,3,axis)
                points=d0@(np.array(turn)*size).T
            blade=points[:n]
            if swing:
                x=np.cross(np.array(side)+twist,blade)*swing
                blade=np.vstack((blade,blade-x,blade-.67*x,blade-.33*x,blade+.33*x,blade+.67*x,blade+x))
            blade=blade+p
            a,b=blade.min(axis=0),blade.max(axis=0)
            # Reject leaves aimed out of the terrace or down into the earth.
            if a[0]<wall or (not swing and a[2]<origin.z+(-.002 if rooted else .014)): continue
            tree=BVHTree.FromPolygons(blade,f,epsilon=.00049)
            hits=0
            for l,h,other in self.neighbours:
                if b[0]<l[0] or b[1]<l[1] or b[2]<l[2] or a[0]>h[0] or a[1]>h[1] or a[2]>h[2]:
                    continue
                hits+=len(tree.overlap(other))
                if best is not None and hits>=best[0]: break
            if best is None or hits<best[0]:
                best=(hits,points+p,side,(a,b,tree))
                if not hits: break
        if best is None:
            return axis
        _,points,side,record=best
        self.neighbours.append(record)
        m.v[start:]=list(map(V,points))
        return side

# Prefer separation by slight reorientation, then by reduced expansion
# of a crowded inner leaf. Same search order in every season and camera.
SPREAD=[(0,0,1.,1.)]
for _a in (7,15,24,35):
    for _yaw,_pitch in ((0,_a),(0,-_a),(_a,0),(-_a,0),(_a,_a//2),(-_a,_a//2),
                        (_a,-_a//2),(-_a,-_a//2)):
        SPREAD.append((_yaw,_pitch,1.,1.))
for _width,_length in ((.79,.975),(.61,.905),(.49,.82)):
    for _a in (0,22,-22,43,-43,71,-71):
        for _pitch in (0,13,-13):
            SPREAD.append((_a,_pitch,_width,_length))

for _width,_length in ((.75,.98),(.49,.87),(.40,.61)):
    for _a in (97,-97,133,-133,171,-171,0,-27,32):
        for _pitch in (3,25,-24,42):
            SPREAD.append((_a,_pitch,_width,_length))

class Foliage(Mesh):
    """One plant, all of its leaves. Each range can be bent about its own petiole."""
    def __init__(self):
        super().__init__()
        self.values, self.hues, self.low, self.organs=[],[],[],[]
        self.transverse,self.longitudinal=[],[]
        self.room=GrowingRoom()

    def emit(self,*args,**kwargs):
        ob=super().emit(*args,**kwargs)
        attr(ob,'spring_value',self.values)
        attr(ob,'green_hue',self.hues)
        attr(ob,'low_leaf',self.low)
        if B.STATE!='D':
            attr(ob,'cross_leaf',self.transverse)
            attr(ob,'along_leaf',self.longitudinal)
        return ob

    def eaten(self,quad,amount):
        # Cut an oval in one cell. Connect it to all four original edges,
        # retaining the original scan at the freshly exposed contour.
        start=len(self.v)
        n=16
        for j in range(n):
            th=2*pi*j/n+pi*1.25
            s=.50+amount*(.39*cos(th)+.041*sin(5*th))
            t=.47+amount*(.421*sin(th)+.029*sin(3*th))
            weights=((1-s)*(1-t),s*(1-t),s*t,(1-s)*t)
            self.v.append(sum((self.v[i]*v for i,v in zip(quad,weights)),V(O)))
            self.uv.append(tuple(sum(self.uv[i][ax]*v for i,v in zip(quad,weights)) for ax in (0,1)))
            self.values.append(self.values[quad[0]]*.89)
            self.hues.append(self.hues[quad[0]]-.056)
            for att in (self.transverse,self.longitudinal):
                att.append(sum(att[i]*v for i,v in zip(quad,weights)))
            self.low.append(0.)
        for j in range(4):
            p,q=quad[j],quad[(j+1)%4]
            for i in range(4):
                a=start+4*j+i
                b=start+((4*j+i+1)%n)
                if i<2: self.face((p,b,a),'blade')
                else: self.face((q,b,a),'blade')
            self.face((p,q,start+j*4+2),'blade')

    def spine(self,pts,rad,mt):
        q=len(self.v)
        self.tube(pts,[rad*(1-i/len(pts)) for i in range(len(pts))],mt,5)
        extra=len(self.v)-q
        self.values.extend([1.]*extra)
        self.low.extend([0.]*extra)
        self.hues.extend([.50]*extra)
        self.uv.extend([(0.,0.)]*extra)

    def low_flecks(self,source,cross):
        """Specks adhering to a real blade, in its own deformation range.
        Weigh three supporting vertices to seat each grain against the roll."""
        rng=Random(SEED+30)
        first=len(self.v)
        patches=[f for f in self.f if min(f)>=source and len(f)==4]
        skin=BVHTree.FromPolygons(self.v,patches)
        for cy,cx,n in ((9,3,11),(15,8,20),(16,4,9),(20,7,7)):
            for j in range(n):
                y=min(21,max(6,rng.gauss(cy,1.35)))
                x=min(cross-2.3,max(2.21,rng.gauss(cx,1.06)))
                p=source+int(y)*(cross+1)+int(x)
                u,v=x-int(x),y-int(y)
                a,b,c,d=[self.v[p+idx] for idx in (0,1,cross+2,cross+1)]
                if u<v:
                    point=a*(1-v)+d*(v-u)+c*u
                    normal=(c-d).cross(d-a).normalized()
                else:
                    point=a*(1-u)+b*(u-v)+c*v
                    normal=(b-a).cross(c-b).normalized()
                point=skin.find_nearest(point)[0]
                start=len(self.v)
                size=.00043+.00214*rng.random()**1.68
                colour=rng.choice(('humus','humus_wet','humus','rock','cork'))
                grain(self,rng,O,size,colour,True)
                turn=UP.rotation_difference(normal)
                for k in range(start,len(self.v)):
                    self.v[k].z*=.73
                    self.v[k]=point+turn@self.v[k]+normal*(.117*size)
        extra=len(self.v)-first
        self.values.extend([1.]*extra)
        self.low.extend([0.]*extra)
        self.hues.extend([.50]*extra)
        self.uv.extend([(0.,0.)]*extra)

    def add(self,p,angle,pitch,roll,length,width,index,r,*,detail=1,dust=False,bite=False,
            colour=1.,hue=.5,hang=.58):
        c,pivot,first,last,lo,hi=BLADES[index]
        u0,v0,u1,v1=c['uv']
        steps,cross=((8,4),(14,6),(28,12))[detail]
        a=aim(angle)
        right=a.cross(UP)
        forward=a*cos(pitch)+UP*sin(pitch)
        normal=UP*cos(pitch)-a*sin(pitch)
        bow=r.uniform(-.10,.10)
        twist=r.uniform(-.39,.40)
        curl=r.uniform(.15,.35)
        skew=r.uniform(-.3,.3)
        start=len(self.v)
        first_face=len(self.f)
        chips=[]
        marks=(((11,9),.74),((15,5),.94)) if index==4 else (((16,4),1.),((18,4),.46),((19,5),.63))
        perforation=dict(marks) if bite else {}
        spine=[]
        for i in range(steps+1):
            # More slices at the nose and heel, where the curvature changes fast
            t=.5-.5*cos(pi*i/steps)
            row=int(lo+(hi-lo)*t)
            v=v0+(v1-v0)*row/len(first)
            centre_u=pivot*(1-t)+t*.50
            centre_u=.58*centre_u+.42*(first[row]+last[row])*.5
            # Crop the width to the scanned edge plus a tiny bleed.
            margin=min(3,(hi-lo)//steps)
            row0=max(lo,row-margin)
            row1=min(hi,row+margin)+1
            l=first[row0:row1].min()-.012
            h=last[row0:row1].max()+.012
            l,h=max(0,min(centre_u-.004,l)),min(1,max(centre_u+.004,h))
            y0=length*t
            x0=length*(bow*t*t+skew*.07*t)
            z0=length*(hang*t*(.72-t)+.009*sin(14*t+angle)*t)
            centre=p+forward*y0+right*x0+normal*z0
            tilt=roll+twist*t
            b=right*cos(tilt)+normal*sin(tilt)
            n=normal*cos(tilt)-right*sin(tilt)
            for j in range(cross+1):
                s=j*2/cross-1
                u=centre_u+s*(h-centre_u if s>0 else centre_u-l)
                lateral=width*(u-centre_u)
                # Valleys between lateral veins, rolling edge, shallow central fold.
                dist=abs(lateral)*2/width
                relief=width*(.52*dist*curl-.17*dist**2+.021*sin(37*t-7*dist+skew)*dist+
                           .043*dist*dist*sin(17*t+angle+s)+.02*dist**.5)
                if B.STATE!='D':
                    # Firm V near the petiole with lank, asymmetrically
                    # rolled margins and a corrugated thinner last third.
                    relief+=width*(.118-.049*t)*dist*(1-.57*dist**2)
                    relief+=width*(.066*dist**3*sin(9*t+angle+2*s)+.019*dist*sin(39*t-7*dist+skew))
                else:
                    # Tougher, more cupped leaves later in summer. The
                    # thinnest edges turn back, not always the same side.
                    relief+=width*dist*(.079-.043*dist+.046*s*sin(10*t+angle))
                if j==cross//2 and t<(.865 if B.STATE!='D' else .65):
                    spine.append(centre+n*.00018)
                self.v.append(centre+b*lateral+n*relief)
                self.uv.append((u0+u*(u1-u0),v))
                self.transverse.append(s)
                self.longitudinal.append(t)
                shadow=1.+(.115*sin(angle*7)*s-.104*(1.-abs(s))**2) if B.STATE!='D' else 1.
                self.values.append(colour*(.81+.24*t+.072*abs(s))*shadow)
                self.hues.append(hue)
                self.low.append((.7+.50*t) if dust else 0)
                if i and j:
                    d=len(self.v)-1
                    quad=(d-cross-2,d-cross-1,d,d-1)
                    if (i,j) in perforation: chips.append((quad,perforation[(i,j)]))
                    else: self.face(quad,'blade')
        faces=self.f[first_face:]
        for quad,scale in chips: self.eaten(quad,scale)
        if detail:
            self.spine(spine,.00119 if B.STATE!='D' else .00072,'midrib' if detail==2 else 'vein')
        if dust: self.low_flecks(start,cross)
        for att in (self.longitudinal,self.transverse): att.extend([0.]*(len(self.v)-len(att)))
        if detail==1:
            j=len(self.organs)
            gust=B.STATE=='D'
            change=(.095*((j%4)-1),0,.32) if gust else O
            right=self.room.grow(self,start,faces,p,right,.208 if gust else .175,change)
        self.organs.append((start,len(self.v),p,right,length))

def sprout_stem(h,seed,hero):
    # Bend increases toward the light; nodes bulge under leaf junctions.
    r=Random(seed)
    phase=r.random()*tau
    def axis(t):
        x=(.075*sin(4*t+phase)+.02*sin(9*t))*t
        y=(.055*cos(5*t+phase)-.019)*t
        if hero:
            x=(.09*sin(4.7*t-1.15)+.150*t*t)*t
            y=.054*sin(7.2*t)*t-.012*t
        return V((x,y,t))*h
    return axis

def impact(g):
    # Each firming motion pushes soil sideways after a short delay.
    return B.at([(115,0.),(120,.0),(121.7,.37),(123,-.11),(125,.0),(126,.25),(127,-.08),(129,0.)],g)[0]

def response(freq,damping,vector,delay=0):
    # Base-excited damped oscillator. Input from the *actual* hand path;
    # output is relative tip displacement in metres, sampled every film frame.
    omega=tau*freq
    dt=1/(24*5)
    x,v=0.,0.
    out=[]
    for sub in range(80*5,139*5+1):
        g=sub/5
        t=g-delay
        a=(B.plug(t+.35)+B.plug(t-.35)-2*B.plug(t))*(24/.35)**2
        acc=-vector.dot(a)-2*damping*omega*v-omega*omega*x+impact(t)*3.1
        v+=dt*acc
        x+=dt*v
        if sub%5==0: out.append((g,x))
    return out

def carried_stalk(ob):
    """Bow of the shoot while it is held out over the bed.

    The gardener's grip at the collar must stay put. Start above her knuckles
    and let the head of the shoot trail off to the open side of the frame
    until her arms extend. The leaf and stalk meshes share local space.
    """
    co=np.asarray([v.co[:] for v in ob.data.vertices])
    x,y,z=co.T
    # A bend of constant radius followed by its tangent. This keeps the
    # lower stalk continuous and avoids a hinge at the first petiole.
    height=np.maximum(.0,z-.019)
    arc=np.minimum(height,.091)
    radius=.091/.316
    a=arc/radius
    side=(radius-x)*(1-np.cos(a))+(height-arc)*np.sin(a)
    drop=(radius-x)*np.sin(a)+(height-arc)*np.cos(a)-height
    path=[(82,.85),(91,1.),(95,.94),(99,.733),(103,.389),
          (107,.053),(109,-.036),(112,.0)]
    flex(ob,'Bow above grip',np.column_stack((side,np.zeros_like(x),drop)),earth_times(path))

def young_motion(stem,leaf,fol,h,seed):
    # Human tilt leads, then the hollow stalk yields and springs back.
    for f,g in B.frames(2):
        x,y=B.at([(82,.050,-.042),(98,.007,-.076),(103,.035,-.11),(108,.069,-.031),
                  (114,.067,.009),(117,.050,-.04),(120,.002,.007),(123,.012,-.004),(127,.0,.0)],g)
        key(stem,'rotation_euler',g,(x,y,.052*air(g,seed+21,15)))
    for ax in (0,1):
        d=V((int(ax==0),int(ax==1),.18 if ax else -.22))
        vals=[(g,shift/.016+air(g,seed+ax,14)*.13) for g,shift in response(2.28+ax*.48,.225,d)]
        for ob in (stem,leaf):
            co=np.array([v.co[:] for v in ob.data.vertices])
            k=np.clip(co[:,2]/h,0,1)
            delta=np.zeros_like(co)
            delta[:,ax]=.016*k**1.78
            delta[:,2]=-.029*k*co[:,ax]
            flex(ob,'Yield '+str(ax),delta,vals)
    co=np.array(fol.v)
    # Laminae have different mass and pitch and move independently.
    for i,(a,b,p,right,L) in enumerate(fol.organs):
        rel=co[a:b]-np.array(p)
        axis=np.array(right)
        rows=response(3.05+i*.224,.162+.011*(i%3),UP+.15*right,.24+i*.055)
        delta=np.zeros_like(co)
        delta[a:b]=np.cross(axis,rel)*.25
        vals=[(g,.85*x/(.25*L)+air(g+i,seed-i,6)*.165) for g,x in rows]
        flex(leaf,'Rebound %02d'%i,delta,vals)
    for ob in (stem,leaf):
        carried_stalk(ob)
        B.linear(ob.data.shape_keys)
    B.linear(stem)

def sprout_detail(m,axis,levels,start,rr,seed):
    """The collar and the apical bud of the transplanted shoot."""
    # A shallow spiral flute between the petiole attachments.
    count=16
    for j,t in enumerate(levels):
        p=axis(t)
        for k in range(count):
            n=start+j*count+k
            phase=k*tau/count
            scale=.996+.041*sin(5*t+phase*4)+.026*cos(t*17+phase*5)
            m.v[n]=p+(m.v[n]-p)*scale
    # Ray test against only the fluted stem, before adding the bud scales.
    # The stem bends between nodes, so a point at the nominal radius can
    # stand clear of it and swim along the silhouette in the close shot.
    sides=[f for f in m.f if f[0]>=start]
    stem=BVHTree.FromPolygons(m.v,sides)
    def on_stem(t,angle):
        return stem.ray_cast(axis(t),aim(angle))[:2]

    mix=Random(SEED+737)
    for j in range(SPROUT_GRAINS):
        a=mix.random()*tau
        t=.002+mix.random()**2*.052
        p,normal=on_stem(t,a)
        if p is None: continue
        q=len(m.v)
        size=mix.uniform(.00049,.00133)
        grain(m,mix,O,size,mix.choice(('humus_wet','cork','loam','humus','dust')),True)
        turn=UP.rotation_difference(normal)
        for k in range(q,len(m.v)):
            m.v[k]=p+turn@m.v[k]+normal*(.088*size)

    # Shallow crescents where the two seed leaves dropped away, one
    # held a little longer and left a dry ochre scar.
    for t,angle in ((.128,1.04),(.124,4.17)):
        crest=[]
        for j in range(-5,6):
            p,u=on_stem(t+.0031*(j/5)**2,angle+.104*j)
            if p is not None: crest.append(p+u*.00012)
        if len(crest)==11:
            m.tube(crest,[.00017+.00062*(1-(j/5)**2) for j in range(-5,6)],'young',6)
            m.tube([p-UP*.00028 for p in crest[2:-2]],
                   [.00008,.0003,.00047,.00055,.00043,.00032,.00011],'scar',5)
    # Very short hairs catch sky light at the edge of the tender stem.
    mix=Random(seed+273)
    for j in range(TRICHOMES):
        t=.04+.948*mix.random()**.67
        a=mix.uniform(0,tau)
        p,u=on_stem(t,a)
        if p is None: continue
        d=((u+UP*mix.uniform(-.4,.82))+UP.cross(u)*mix.uniform(-.5,.5)).normalized()
        L=.00039+mix.random()**2*.00115
        m.tube([p-u*.000059,p+d*L*.41,p+d*L+UP*.00017],
               [.000104,.000083,.000021],'down',3,False)

    # Furled growing point. Alternating sheaths close around a pale centre.
    origin=axis(.985)
    t=(axis(1.)-origin).normalized()
    u=t.orthogonal().normalized()
    v=t.cross(u)
    m.tube([origin,axis(1.),origin+t*.0113+v*.00089],[rr*.29,rr*.32,.00034],'young',9)
    for j in range(4):
        a=j*2.4+.71
        L=(.0149,.013,.0106,.0087)[j]
        for k in range(9):
            f=k/8
            width=.16+.99*sin(pi*f)**.83
            rad=.0014+.00049*j+sin(pi*f)*.00118
            q=len(m.v)
            for i in range(-3,4):
                theta=a+.58*f+(i/3)*width
                side=cos(theta)*u+sin(theta)*v
                lip=rad*(.59+.48*f-.21*(i/3)**2)
                m.v.append(origin+t*(L*f)+side*lip+v*(.00073*f*f))
            if k:
                for i in range(q,q+6):
                    m.face((i-7,i-6,i+1,i),'young' if j<3 else 'sprout')


def annual(name,base,h,seed,num,parent=None):

    hero=name=='seedling'
    r=Random(seed)
    leaves=Foliage()
    stems=Mesh()
    rr=.00562 if hero else h*.0145
    axis=sprout_stem(h,seed,hero)
    nodes=[]
    for i in range(num):
        if hero:
            a,t,pitch,roll,length,index=VOLUNTEER[i]
            a,pitch,roll,length= radians(a),radians(pitch),radians(roll),length*.001
        else:
            t=.216+.747*(i+r.uniform(-.17,.17))/(num-1)
            a=2.1+seed*.7+i*2.4+r.uniform(-.37,.37)
            l=min(.120,h*.335)
            length=l*r.uniform(.82,1.11)*(1-.41*B.clamp((t-.66)/.30))
            pitch=r.uniform(-.23,.48)+t*.42
            roll=r.uniform(-.84,.84)
            index=r.randrange(9)
            if index>6 and i!=3: index=(index+i+seed)%6
        nodes.append(t)
        p=axis(t)
        d=aim(a)
        q=p+length*(d*r.uniform(.187,.325)+UP*(.126+t*.142))
        thick=rr*(1-.48*t)*(.32 if hero else .31)
        stems.tube([p,p+(q-p)*.27-UP*.001,q*.36+p*.64-UP*.0018,
                    q*.84+p*.16-UP*.00033,q,q+d*.00084],
              [thick*1.84,thick*1.15,thick*1.11,thick,thick*.93,thick*.6],
              'sprout' if hero else 'stem',8 if hero else 5)
        if hero:
            size=rr*(1.-.54*t)
            lean=UP*(.008+t*.003)
            stems.tube([p+d*size*.43,p+d*size*.96+lean*.35,p+d*size*1.64+lean*.91],
                       [size*.36,size*.38,.00014],"young",7)
        elif name in ('little','tall') and i in (0,1,4,6,7,10):
            # Buds at the bases of the petioles, one or two already
            # starting to lean out of the leaf axil.
            radius=rr*(1.-.51*t)
            u=d*radius
            short=u+UP*radius
            dz=1.74+.64*cos(seed+i)
            stems.tube([p+.55*short,p+short,p+1.38*u+UP*(dz*radius),
                        p+1.63*u+UP*((dz+1.02)*radius)],
                       [radius*.38,radius*.43,radius*.31,.00015],'rib',6)
        tint=r.uniform(.92,1.13)*((1.33+1.39*t) if hero else .76+.29*t)
        hue=(.536-.051*t if hero else .54)+r.uniform(-.012,.009)
        span=r.uniform(.70,.837) if hero else r.uniform(.685,.826)
        if name=='little':
            # Broad front leaves of the younger seedling by the waterer.
            # A twist opens one face to the sky while the other stays dark.
            tint*=1.29+.32*t
            hue-=.024*t
            span*=1.116
            if i in (0,2,4,5,7,9):
                roll=.33*roll+(.73 if cos(a)>0 else -.73)
        elif name=='tall':
            roll+=.19*cos(a)
            tint*=1.+.15*t
        elif hero:
            tint*=.94
        elif name=='green_5':
            tint*=.81
        leaves.add(q,a,pitch,roll,length,length*span,index,r,detail=2 if hero else 1,
            dust=hero and i==0,bite=hero and i in (1,4),colour=tint,hue=hue,hang=r.uniform(.27,.74))
    levels=[-.05,0,1]
    for t in nodes: levels.extend([t-.012,t,t+.016])
    levels.sort()
    stem_start=len(stems.v)
    stems.tube([axis(t) for t in levels],
               [rr*(1-max(t,0)**1.58*.74)*(1+.13*(t in nodes)) for t in levels],
               'sprout' if hero else 'stem',16 if hero else 8)
    if hero:
        sprout_detail(stems,axis,levels,stem_start,rr,seed)
    else:
        if name in ('little','tall'):
            for j,t in enumerate(levels):
                p=axis(t)
                for k in range(8):
                    m=stem_start+j*8+k
                    # Run a slight flute into the swell of each node. A
                    # wider, woody collar anchors the plant among the clods.
                    n=.084*cos(3*k+11*t)+.053*sin(5*k+6*t)
                    stems.v[m]=p+(stems.v[m]-p)*(1+n+.36*exp(-(t/.060)**2))
        for j in range(3):
            point=axis(.988)
            d=aim(j*tau/3+seed)
            stems.tube([point,point+UP*.004+d*.001,axis(1.)+d*.0019+UP*(.006-.0011*j)],
                        [.00139,.00147,.00011],'stem',7)
        # Listed heights of the established plants include their upper leaf.
        factor=h/max(q.z for q in leaves.v)
        for q in stems.v+leaves.v: q.z*=factor
        for _,_,p,_,_ in leaves.organs: p.z*=factor
    stem=stems.emit(name+'_stem',base,parent)
    leaf=leaves.emit(name+'_leaves',parent=stem)
    if hero:
        attr(leaf,'new_growth',np.ones(len(leaves.v)))
        young_motion(stem,leaf,leaves,h,seed)
    else:
        breeze(stem,seed,.028)
        xyz=np.array(leaves.v)
        for part in range(3):
            delta=np.zeros_like(xyz)
            for a,b,p,ax,L in leaves.organs[part::3]:
                delta[a:b]=np.cross(np.array(ax),xyz[a:b]-np.array(p))*.17
            flex(leaf,'Catch air '+str(part),delta,pulse_keys(seed+part,5.3+part))
        B.linear(leaf.data.shape_keys)
# ---------------- kitchen greens ----------------
def kitchen_materials():
    # Translucent beet leaves have a waxy side, strong rib and inflated
    # sections between the veins. Older outer blades take a cooler tint.
    for n,a,b in [('chard_old','163824','468649'),('chard_tender','26532c','84b749'),
                  ('beet','20462b','5e9c40'),('kale','1e402f','558456')]:
        if B.STATE=='B' and n in ('beet','kale'): continue
        if B.STATE=='D' and n=='chard_old': continue
        m=mat(n,b,.355)
        s=Shader(m)
        q=s.noise(54,3,.63,warp=.31)
        island=s.new('NewGeometry').outputs['Random Per Island']
        c=s.mix(s.remap(q,.18,.79),a,b)
        c=s.mix(1,c,s.remap(island,.1,.88,.79,1.21),'MULTIPLY')
        # Keep the finer venation registered to the centre rib. The same
        # scan of a backlit blade is stretched into each beet leaf's lobes.
        nt=M['blade'].node_tree.nodes
        tx=s.new('TexImage')
        tx.image=nt['ASSET_atlas_color'].image
        nm=s.new('TexImage')
        nm.image=nt['ASSET_atlas_normal'].image
        nm_n=s.new('NormalMap')
        s.input(nm_n.inputs['Color'],nm.outputs[0])
        nm_n.inputs['Strength'].default_value=1.21
        s.put('Normal',nm_n.outputs[0])
        tone=s.new('RGBToBW',tx.outputs[0])
        c=s.mix(1,c,s.remap(tone.outputs[0],.071,.312,.62,1.57),'MULTIPLY')
        vor=s.new('TexVoronoi')
        vor.feature='DISTANCE_TO_EDGE'
        loc=s.vector('ADD',s.pos,s.vector('MULTIPLY',s.noise(34,3,color=True),(.015,.015,.015)))
        s.input(vor.inputs['Vector'],loc)
        vor.inputs['Scale'].default_value=203
        ridge=s.remap(vor.outputs['Distance'],.005,.048,.106,0)
        c=s.mix(ridge,c,'99b26a')
        if n.startswith('chard') and B.STATE!='D':
            # A little late-season drying on the most exposed parts.
            rim=s.line('thin_margin')
            speck=s.noise(119,3,.69)
            fleck=s.remap(speck,.51,.79,0.,.85)
            yellow=s.fx('MULTIPLY',rim,s.fx('ADD',fleck,.085))
            c=s.mix(yellow,c,'a69c33')
            c=s.mix(s.remap(speck,.752,.80,0,.70),c,'985715')
        s.put('Base Color',c)
        s.put('Roughness',s.remap(q,.26,.68,.25,.54))
        s.put('Coat Weight',.145)
        norm=s.bump(s.fx('ADD',q,s.fx('MULTIPLY',ridge,-.27)),.0019,.71)
        t=s.new('BsdfTranslucent')
        s.input(t.inputs[0],c)
        s.input(t.inputs['Normal'],norm)
        mx=s.new('MixShader',.295,s.b.outputs[0],t.outputs[0])
        s.input(s.nt.nodes.get('Material Output').inputs[0],mx.outputs[0])
    for n,a,b in [('chard','945a1b','dbae50'),('sprout','77a342','c7dd77'),('stem','546831','92a94f'),
                  ('grass','374e2b','859345'),('rib','639541','b1bb72'),('chives','878347','c3c689')]:
        if B.STATE=='D' and n!='rib': continue
        if B.STATE!='B' and n=='sprout': continue
        m=mat(n,b,.43)
        s=Shader(m)
        pos=s.vector('MULTIPLY',s.pos,(1,1,.082))
        fibre=s.noise(464,3,.57,pos,.14)
        c=s.mix(s.remap(fibre,.15,.84),a,b)
        h=s.new('SeparateXYZ',s.pos).outputs[2]
        s.put('Base Color',s.mix(s.remap(h,-.012,.049),s.mix(.51,c,'685131','MULTIPLY'),c))
        s.put('Roughness',s.remap(fibre,.27,.77,.39,.60))
        s.bump(fibre,.00046,.59)
        if n in ('grass','chard','chives','stem'):
            # Sun-stressed tips and cooler blades with different bloom.
            island=s.new('NewGeometry').outputs['Random Per Island']
            base=s.mix(1.,s.get('Base Color'),s.remap(island,0.,1.,.67,1.24),'MULTIPLY')
            if n in ('grass','chives'):
                dry=s.fx('MULTIPLY',s.remap(h,.077,.156),s.remap(island,.4,.83,.0,.91))
                base=s.mix(dry,base,'a09758')
            elif n=='stem':
                bark=s.mix(s.remap(fibre,.31,.73),'382a17','8a6632')
                base=s.mix(s.remap(s.fx('ADD',h,s.fx('MULTIPLY',fibre,.028)),.012,.067),
                           s.mix(.82,base,bark),base)
            s.put('Base Color',base)
        if n=='sprout':
            base=s.get('Base Color')
            wash=s.remap(s.fx('ADD',h,s.fx('MULTIPLY',fibre,.012)),.010,.028)
            base=s.mix(wash,s.mix(.68,base,'77632c','MULTIPLY'),base)
            freckles=s.remap(s.noise(621,2),.716,.762,0,.57)
            base=s.mix(freckles,base,'675122')
            s.put('Base Color',base)
            thin=s.new('BsdfTranslucent')
            s.input(thin.inputs[0],s.mix(.42,base,'cfe78a'))
            weight=s.remap(h,.018,.295,.068,.235)
            mx=s.new('MixShader',weight,s.b.outputs[0],thin.outputs[0])
            s.input(s.nt.nodes.get('Material Output').inputs[0],mx.outputs[0])

def brassica(m,p,h,r,room,detail=False,style=0,wall=-1.e6):
    # One upright crown, spreading outer rosette. All radiate from the root
    # collar; a curved stem tapers continuously into the embossed midrib.
    # Broad inner leaves have been picked out of a few plants. The
    # survivors drape over the bare soil, next to younger, tighter heads.
    n=r.randint(10,14) if detail else r.randint(8,15)
    picked=False if detail else r.random()<.235
    spread=1. if detail else r.uniform(.86,1.31) * (1.23 if picked else 1.)
    bloom=1. if detail else r.uniform(.81,1.24)
    deflected=V(O) if detail else aim(r.uniform(0,tau))*r.uniform(.01,.045)
    base=r.random()*tau
    nx,ny=CHARD_GRID if detail else (6,11)
    if detail: m.edge=[]
    for i in range(n):
        level=(i+.35)/n
        if picked and .56<level<.87: continue
        angle=base+i*2.39996+r.uniform(-.36,.36)
        forward=aim(angle)
        side=forward.cross(UP)
        # Peripheral stems bend farthest. Ease in from a near-vertical stalk.
        l=h*r.uniform(.87,1.07)*(1-.51*B.ease(level,.75,1.))
        if detail: l*=1.09
        a0=r.uniform(1.03,1.22)+.29*level
        arc=(1.78*(1-level)**.92+.25)*r.uniform(.86,1.13)
        if not detail:
            l*=1.03
            arc=min(2.28,arc*spread)
            a0+=.04 if not picked else -.024
        roll=r.uniform(-.55,.57)
        twist=r.uniform(-.95,.95)
        phi=r.random()*tau
        start=forward*h*(.092-.08*level)+p
        width=h*r.uniform(.376,.506)*bloom*(1-.51*B.ease(level,.65,1))
        pos=[]
        for j in range(ny+1):
            t=j/ny
            a=a0-arc*(t**1.29)
            if j==0: pos.append(start)
            else:
                mid=a+.46*arc/ny
                pos.append(pos[-1]+(forward*cos(mid)+UP*sin(mid))*l/ny)
        if not detail:
            for j in range(1,len(pos)): pos[j]+=deflected*(j/ny)**1.67
        veins=[]
        q0=11 if detail else 2
        at=len(m.v)
        fi=len(m.f)
        mt=('chard_tender' if level>.73 else 'chard_old') if detail else ('kale' if style==0 else ('beet' if level<.8 else 'chard_tender'))
        for j in range(q0,ny+1):
            t=j/ny
            u=(j-q0)/(ny-q0)
            w=width*(.022+.48*sin(pi*u)**.62)*(.82+.32*u)
            a=a0-arc*t**1.29
            top=UP*cos(a)-forward*sin(a)
            side_angle=roll+twist*u
            right=side*cos(side_angle)+top*sin(side_angle)
            normal=top*cos(side_angle)-side*sin(side_angle)
            row=[]
            card,pivot,left,edge,lo,hi=BLADES[i%6]
            u0,v0,u1,v1=card['uv']
            ix=int(lo+(hi-lo)*(.028+.941*u))
            mid=.45*(left[ix]+edge[ix])*.5+.55*(pivot*(1-u)+.50*u)
            for k in range(nx+1):
                v=k*2./nx-1.
                uleaf=mid+v*((edge[ix]-mid) if v>0 else (mid-left[ix]))*.965
                m.uv.append((u0+uleaf*(u1-u0),v0+ix/len(left)*(v1-v0)))
                # Lobes in the last third of the edge, riblets rising from the midline.
                wave=sin(u*32+3*v+phi)
                y=w*v*(1+.089*wave+.077*sin(u*19+8*v))
                z=w*(.30*abs(v)**.84+.078*v*v*wave+.145*v*v*sin(u*18+phi+v*2)+.063*abs(v)*sin(32*u-6*abs(v)+v))
                if detail:
                    # The fleshy blade puckers between branching ribs. A
                    # thinner, paler lip curls back on itself unevenly.
                    edge_zone=abs(v)**5
                    ripple=sin(69*u+v*2.4+phi)+.49*sin(108*u+v*6-phi)
                    y+=w*edge_zone*.024*ripple
                    z+=w*(.056*edge_zone*ripple+.027*v*v*sin(44*u-6*abs(v)+phi))
                    if v>0 and i in (1,4,8):
                        y-=w*edge_zone*.126*exp(-((u-.41-.043*i)/.044)**2)
                    m.edge.append(float((.14+.95*edge_zone)*(.55+.61*u)*(1.11-.52*level)))
                point=pos[j]+right*y+normal*z
                row.append(point)
                m.v.append(point)
                if j>q0 and k:
                    d=len(m.v)-1
                    m.face((d-nx-2,d-nx-1,d,d-1),mt)
            veins.append(row)
        faces=m.f[fi:]
        rib='chard' if detail else 'rib'
        if detail:
            # Secondary veins run out into the corrugations. Some fork
            # sooner and the two fans do not reach the margin together.
            for root in range(3,len(veins)-6,6):
                for sign in (-1,1):
                    j=root+int(sign==1)
                    stages=7+(i+root+sign)%3
                    points=[]
                    for k in range(stages):
                        idx=nx//2+sign*k
                        row=j+k-(1 if k>4 else 0)
                        if row>=len(veins): break
                        points.append(veins[row][idx]+UP*.00015)
                    sizes=[.00118*(1-k/len(points))**1.21 for k in range(len(points))]
                    m.tube(points,sizes,'rib',4)
                    if (i+root+sign)%4:
                        spur=[points[3],veins[j+5][nx//2+sign*4],veins[j+6][nx//2+sign*4]]
                        m.tube(spur,[.00055,.00038,.00009],'rib',4)
            m.tube(pos,[.00685*(1-j/ny)**1.37+.00053 for j in range(len(pos))],rib,8)
            m.edge.extend([0.]*(len(m.v)-len(m.edge)))
        else:
            m.tube(pos[:6],[.0047,.004,.0034,.0029,.002,.0012],rib,4)
        m.uv.extend([(0.,0.)]*(len(m.v)-len(m.uv)))
        # Give individual leaves a slightly crumpled margin. West boxes
        # grow up against the wall, limiting horizontal spread.
        limit=.199 if detail else .156
        for j in range(at,len(m.v)):
            v=m.v[j]-p
            span=hypot(v.x,v.y)
            if span>limit*.76:
                k=1-(.24*limit/(span-.52*limit))
                scale=(.76+.24*k)*limit/span
                m.v[j].x=p.x+v.x*scale
                m.v[j].y=p.y+v.y*scale
                m.v[j].z+=.045*k
        room.grow(m,at,faces,start,side,wall=wall)
    return m

def flutter_greens(ob,seed,amplitude,dense=False):
    xyz=np.array([v.co[:] for v in ob.data.vertices])
    influence=np.clip((xyz[:,2]-.018)/.20,0,1)**1.7
    for i in range(2):
        delta=np.zeros_like(xyz)
        delta[:,i]=influence*amplitude
        delta[:,2]=influence*(.6*amplitude)*np.sin(xyz[:,0]*25+xyz[:,1]*40+i*2)
        if dense:
            # In the tight rows the blades carry each other into the gust.
            delta[:,i]=xyz[:,2]*(amplitude/.205)
            delta[:,2]=xyz[:,2]*(amplitude*.39)
        vals=[(g,x*(1.+1.6*B.ease(g,147,153)*(1-B.ease(g,163,174))))
              for g,x in pulse_keys(seed+i*3,9+i*4)]
        flex(ob,'Breeze '+str(i),delta,vals)
    B.linear(ob.data.shape_keys)

def kitchen():
    m=Mesh()
    brassica(m,V(O),.262,Random(SEED+192),GrowingRoom(),True)
    for point in m.v: point.z*=1.093
    beets=m.emit('silverbeet',(-3.191,-3.449,SOIL-.018))
    attr(beets,'thin_margin',m.edge)
    flutter_greens(beets,117,.0073)
    r=Random(SEED+198)
    m=Mesh()
    room=GrowingRoom()
    for j in range(CHIVE_COUNT):
        a=j*2.399963+r.uniform(-.082,.082)
        dir=aim(a)
        distance=sqrt((j+.16)/CHIVE_COUNT)
        p=dir*distance*.036
        width=r.uniform(.0038,.0080)
        side=dir.cross(UP)
        straighten=1.-distance*.71-r.uniform(0,.28)
        L=r.uniform(.121,.180)
        curve=r.uniform(.56,2.31)*(1-straighten*.61)
        roll=r.uniform(-.14,.63)
        start=len(m.v)
        base=p.copy()
        fi=len(m.f)
        for k in range(14):
            t=k/13
            pitch=1.50-curve*(t**1.52)
            if k: p=p+(UP*sin(pitch)+dir*cos(pitch))*(L/13)
            top=UP*cos(pitch)-dir*sin(pitch)
            w=width*max(.01,1.-t**2.45)*.5
            cross=side*cos(roll-t)+top*sin(roll-t)
            m.v.extend([p-cross*w+top*(.36*w),p,p+cross*w+top*(.36*w)])
            if k:
                n=len(m.v)-6
                mt='chives' if k<3 or (j%8==0 and t>.87) else 'grass'
                for u in (n,n+1): m.face((u,u+1,u+4,u+3),mt)
        room.grow(m,start,m.f[fi:],base,side,rooted=True)
    for point in m.v: point.z*=1.057
    chives=m.emit('garlic_chives',(-2.70,-3.40,SOIL-.016))
    flutter_greens(chives,144,.012)

def west(k):
    r=Random(SEED+BEDS.index(k))
    x,X,y,Y=B.BEDS[k]
    m=Mesh()
    room=GrowingRoom()
    style=0 if k=='W1' else 1
    for i in range(GREENS_PER_BED):
        # The back line starts half a hand later. The middle pair overlap,
        # leaving a gap next to them. Keep the back line off the parapet.
        a,b=divmod(i,2)
        xx=x+.229+.331*b+r.uniform(-.036,.032)
        yy=y+.255+.317*a+(.038 if not b else -.04)+r.uniform(-.041,.042)
        yy=min(Y-.197,max(y+.198,yy))
        p=V((xx,yy,-.020))
        variant=Random(SEED+1300*style+77*i+WEST_VARIANTS[k][i])
        brassica(m,p,WEST_GROWTH[k][i],variant,room,style=style if i%5!=2 else 1-style,wall=x+.015)
    plant=m.emit(k+'_greens',(0,0,SOIL))
    flutter_greens(plant,214+style,.005,dense=True)
# A single leader with staggered side shoots. Last 3 values for each lateral:
# compass from +X in degrees, horizontal reach and rise in metres.
# Two open crowns on the west take the breeze to the east. This keeps
# the air around the catch, the elder's eyes and the child's cheek.
CROWNS=(
    ((-.025,-.005),[(.321,141,.157,.17),(.405,  9,.149,.19),(.502,223,.142,.129),
                     (.626,56,.181,.226),(.765,184,.114,.101)]),
    (( .049, .021),[(.304,298,.149,.18),(.38,155,.16,.224),(.485,47,.153,.132),
                     (.55,227,.198,.223),(.65,341,.18,.186),(.75,122,.147,.137)]),
    (( .217,-.047),[(.378,14,.129,.149),(.506,217,.13,.114),(.571,88,.12,.132),
                     (.672,306,.16,.147),(.745,142,.091,.088)]),
    (( .211,-.077),[(.300,196,.167,.17),(.394,74,.109,.142),(.475,244,.131,.123),
                     (.568,42,.122,.102),(.721,166,.110,.118)]),
    (( .187,-.038),[(.345,306,.154,.14),(.51,72,.112,.172),(.578,254,.078,.153),
                     (.666,7,.137,.173),(.75,107,.074,.105)]),
    ((-.072, .046),[(.315,221,.17,.124),(.41,23,.184,.135),(.469,145,.113,.137),
                     (.57,272,.119,.20),(.675,18,.134,.151),(.768,187,.092,.115)])
)

def woodlet_materials():
    mat('freckle','baa682',.73)
    mat('pruned','b29168',.73)
    for name,a,b in [('leader','483325','92865f'),('bud','713c25','b88743'),('shoot','46552d','91964f')]:
        m=mat(name,b,.59)
        s=Shader(m)
        pos=s.vector('MULTIPLY',s.pos,(1.05,1.05,.18))
        cut=s.noise(103,3,.63,pos,.13)
        c=s.mix(s.remap(cut,.27,.73),a,b)
        dots=s.noise(445,2,.65,s.vector('MULTIPLY',s.pos,(.45,.45,1.0)))
        s.put('Base Color',s.mix(s.remap(dots,.73,.80,0,.5),c,'d1b483'))
        s.bump(cut,.0012)
        s.bump(dots,.00042,.65)
        if name=='leader':
            # Fresh olive wood above the older tan bark. Darken the collar
            # and interruptions in the smooth outer cuticle.
            z=s.new('SeparateXYZ',s.pos).outputs[2]
            pockets=s.noise(24,3,.72,pos,.2)
            stem=s.get('Base Color')
            speck=s.remap(s.fx('ADD',pockets,s.fx('MULTIPLY',cut,.49)),.53,.96,.35,1.25)
            hue=s.mix(s.remap(z,.15,.91),'a48366','96c277')
            bark=s.mix(.44,stem,hue,'MULTIPLY')
            edge=s.remap(s.fx('ADD',z,s.fx('MULTIPLY',pockets,.056)),.055,.144,.18,1.)
            s.put('Base Color',s.mix(1,bark,s.fx('MULTIPLY',speck,edge),'MULTIPLY'))
            s.put('Roughness',s.remap(cut,.27,.69,.55,.78))
            s.put('Specular IOR Level',.29)

def pulse_keys(seed,period,magnitude=1,delay=0):
    return [(g,magnitude*air(g-delay,seed,period)) for f,g in B.frames(2)]

def canopy_wind(tree,fol,leaf,seed,height,lean):
    def field_keys(ax):
        for f,g in B.frames(2):
            gust=air(g+round(lean*3),761,18)
            l=air(g+ax*3,seed+14*ax,11)
            force=(.85*gust+.41*l+.2*air(g,seed+63,6)) if not ax else .61*l+.16*gust
            yield g,force
    # Bend both skins together about their base. Do not restart the wind
    # between shots. Oscillations of the individual blades lead the leader.
    for ob in (tree,leaf):
        xyz=np.array([v.co[:] for v in ob.data.vertices])
        mask=np.clip(xyz[:,2]/height,0,1)
        for ax in (0,1):
            delta=np.zeros_like(xyz)
            delta[:,ax]=.026*mask**1.79
            delta[:,2]=-.043*mask*(xyz[:,ax]-.45*lean*mask)
            flex(ob,'Leader '+str(ax),delta,field_keys(ax))
    xyz=np.array(fol.v)
    for j in range(4):
        delta=np.zeros_like(xyz)
        for index,(a,b,p,right,L) in enumerate(fol.organs):
            if index%4!=j: continue
            d=xyz[a:b]-np.array(p)
            phase=1 if index%3 else -.79
            twist=np.array(right)+np.array([.095*((index%4)-1),0,.32])
            delta[a:b]=np.cross(twist,d)*(.20*phase)
        keys=[(g,.75*air(g,seed+811+j,4+j*.91)+.25*air(g+j*2,761,18)) for f,g in B.frames(2)]
        flex(leaf,'Petiole %d'%j,delta,keys)
    for ob in (tree,leaf): B.linear(ob.data.shape_keys)

def growing_tip(m,p,t,phase):
    # Dormant scales clasp the paler wood at the tip of last year's growth.
    t.normalize()
    a=t.orthogonal().normalized()
    b=t.cross(a)
    m.tube([p,p+.005*t,p+.0092*t],[.0019,.00215,.00027],'shoot',7)
    for j in range(3):
        radial=a*cos(j*2.4+phase)+b*sin(j*2.4+phase)
        m.tube([p-t*.001,p+.003*t+.0016*radial,p+t*(.007-j*.0006)+radial*.00145],
               [.00114,.0011,.00015],'bud' if j==0 else 'shoot',5)

def lenticels(m,trunk,seed):
    """Break up the smooth juvenile bark with fine tapered pale marks."""
    skin=BVHTree.FromPolygons(m.v,m.f)
    rng=Random(seed+710)
    for j in range(STEM_MARKS):
        t=rng.uniform(.044,.60)
        a=rng.uniform(0,tau)
        half=rng.uniform(.00032,.00171)
        slope=rng.uniform(-.00036,.00035)
        axis=(trunk(t+.01)-trunk(t-.01)).normalized()
        side=axis.cross(aim(a)).normalized()
        p,n,_,_=skin.ray_cast(trunk(t),side.cross(axis))
        if p is None: continue
        across=axis.cross(n).normalized()
        m.tube([p-across*half,p+n*.00010,p+across*half+axis*slope],
               [.00014,.00046,.00019],'freckle',4)


def sapling(i):
    x,y,height=B.SAPLINGS[i]
    seed=SEED+166*i
    r=Random(seed)
    lean,branches=CROWNS[i]
    m=Mesh()
    fol=Foliage()
    # A basal crook made while the plant was still in the nursery pot.
    # The older wood does not move when the flexible upper leader bends.
    knee=(.107,.175,.125,.151,.084,.136)[i]
    off=(.011,-.016,-.018,.013,.015,.010)[i]
    def trunk(t):
        # Small crooks in an otherwise erect shoot.
        lateral=t**1.22 if t>0 else 0
        if i==2: lateral=lateral**.65 if lateral>0 else 0
        shift=off*(B.ease(t,.003,knee)-B.ease(t,knee+.008,knee+.142))
        return V((lean[0]*lateral+.015*t*sin(t*9+i)+.005*t*sin(t*26+i)+shift,
            lean[1]*lateral+.026*t*sin(6*t+2*i)+.005*t*sin(18*t+3*i)+shift*.43,t*height))
    def stalk_radius(t):
        flare=.0029*B.ease(t,.050,0)
        return flare+.00163+.0087*(1-min(t,1))**.92
    # Put a ring at each junction and through each crook. Roll the bark
    # back over the shoulder of a branch, instead of a sharp tube joint.
    htop=.961
    levels=[-.029,0,.037,.123,.201,.277,htop,.821,.877,.923]
    nodes=[a[0] for a in branches]
    for t in nodes: levels.extend([t-.016,t-.005,t,t+.012,t+.022])
    levels.sort()
    more=[]
    for a,b in zip(levels,levels[1:]):
        n=int((b-a)/.030)
        more.extend(a+(b-a)*j/(n+1) for j in range(1,n+1))
    levels=sorted(levels+more)
    radii=[]
    for t in levels:
        collar=max(exp(-((t-u-.0008)/.0125)**2) for u in nodes+[knee])
        base=exp(-(t/.028)**2)
        radii.append(stalk_radius(t)*(1+.24*collar+.28*base+.09*B.ease(t,.35,.05)))
    m.tube([trunk(t) for t in levels],radii,'leader',11)
    for j,t in enumerate(levels):
        p=trunk(t)
        for k in range(11):
            a=k*tau/11
            dx=.050*cos(3*a+t*8+i)+.032*sin(5*a+t*13)+.025*sin(3*a+50*t+i*4)
            m.v[11*j+k]=p+(m.v[11*j+k]-p)*(1.+dx)
    lenticels(m,trunk,seed)
    # Old branch cut with a rolled over collar and a sloping, dried end.
    cut=trunk(knee)
    away=aim((2.41,1.65,.33,.71,2.45,1.27)[i])
    stem_axis=(away+UP*(.73+.21*(i%4))).normalized()
    end=cut+stem_axis*(.029+.005*(i%3))
    m.tube([cut,cut+.009*stem_axis,cut+.016*stem_axis,end-.002*stem_axis,end],
           [.0082,.0075,.0052,.00425,.00378],'leader',9)
    m.tube([end-.0008*stem_axis,end+.0005*stem_axis],[.00378,.00342],'pruned',9)
    growing_tip(m,trunk(htop),trunk(htop)-trunk(htop-.032),i)
    # Flared union with the coarse anchoring roots.
    for j in range(5):
        rad=aim(j*2.4+seed)
        tangent=UP.cross(rad)
        m.tube([trunk(.064),trunk(.039)+rad*.006,trunk(.023)+rad*.010+tangent*.003,
                trunk(.004)+rad*.024+tangent*.002,trunk(-.009)+rad*.041],
               [.0041,.0054,.0051,.0032,.0017],'leader',6)
    for j in range(6):
        t=r.uniform(.11,.37)
        d=aim(r.random()*tau)
        rr=stalk_radius(t)
        p=trunk(t)+d*rr*.89
        m.tube([p,p+UP*.003+d*.002,p+UP*.007+d*.003],[.0023,.0017,.0003],'bud',4)
    num=SUMMER_LEAVES[i]
    leader_count=6 if i!=1 else 8
    desired=num-leader_count
    counts=[desired//len(branches)+(j<desired%len(branches)) for j in range(len(branches))]
    def leaf(p,a,h,terminal):
        pitch=r.uniform(-.31,.35)+.22*h+(.31 if terminal else 0)
        d=aim(a)
        size=r.uniform(.084,.138)*(.62 if terminal else 1.)*(.92 if i in (2,4) else 1.)
        width=size*r.uniform(.44,.71)
        L=r.uniform(.21,.375)*size
        q=p+d*L+UP*L*(.3+.55*h)
        q2=q+(d*cos(pitch)+UP*sin(pitch))*.00133
        m.tube([p,(p+q)*.5-UP*.003,q,q2],[.00165,.00135,.0011,.00047],'shoot',6)
        # A few yellow-green terminal blades amid the darker, larger older ones.
        hue=r.uniform(.515,.550)-(.034 if terminal else .0)
        tint=r.uniform(.77,1.07)*(.75+.5*h)*(1.12 if terminal else .935)
        if i in (2,3,4): tint*=.887
        fol.add(q,a,pitch,r.uniform(-.94,.86),size,width,r.randrange(9),r,detail=1,
                colour=tint,hue=hue,hang=r.uniform(.43,.90))
    for j,(t,az,lng,rise) in enumerate(branches):
        angle=radians(az)
        p=trunk(t)
        turn=r.uniform(-.35,.37)
        def branch(s):
            # Last season's bent wood and the much straighter tip.
            crook=sin(pi*s)*.067*sin(2.4*j+3*i+s*6)
            return p+aim(angle+turn*s+crook)*lng*s+UP*rise*(.5*s+.50*s*s+crook*.42)
        n=counts[j]
        intervals=[.18+.82*(k+r.uniform(-.08,.08))/(n-1) for k in range(n)]
        qs=sorted([0,.055,.112]+intervals+[(a+b)*.5 for a,b in zip(intervals,intervals[1:])])
        radius=[.00413*(1-s)+.00143+.00141*B.ease(s,.101,0) for s in qs]
        m.tube([branch(s) for s in qs],radius,'shoot',7)
        # Bark flows up from the angled branch collar and tapers into a live tip.
        m.tube([p-UP*.009,branch(.049),branch(.092),branch(.133)],
               [.00491,.00644,.00514,.00364],'leader',7)
        end=qs[-1]
        growing_tip(m,branch(end),branch(end)-branch(end-.072),i+j)
        for k,s in enumerate(intervals):
            a=angle+turn*s+(-1)**k*r.uniform(.64,1.68)
            if k==n-1: a=angle+turn*.55
            if i==3 and cos(a)<-.38 and t>.48: a=pi-a
            if i==4 and cos(a)<-.34: a=pi-a*.91
            leaf(branch(s),a,t+.17*s,k==n-1)
    for j in range(leader_count):
        t=.743+.218*(j+.5)/leader_count
        a=2.43*j+.77*i
        if i==3 and cos(a)<-.49: a=pi-a
        if i==4 and cos(a)<-.46: a=pi-a
        leaf(trunk(t),a,t,j>=leader_count-2)
    # A small surviving lateral breaks the bare lower stem of three trees.
    # Keep both stems behind the boy clear on their west side.
    if i in (0,2,5):
        t=(.204,.0,.172,.0,.0,.150)[i]
        angle={0:2.60,2:.36,5:1.11}[i]
        p=trunk(t)
        d=aim(angle)
        tip=p+d*.055+UP*.063
        nodes=[p,p+d*.016+UP*.012,p+d*.043+UP*.034,tip]
        m.tube(nodes,[.0042,.0033,.0022,.0011],'shoot',7)
        for j in (0,1):
            a=angle+(-.76 if not j else .36)
            q=nodes[j+2]+aim(a)*.013+UP*.008
            m.tube([nodes[j+2],q],[.0016,.0011],'shoot',5)
            fol.add(q,a,-.29 if not j else .11,(-.47 if i==0 else .49),
                    .065-.011*j,.039-.005*j,(i+2*j)%6,r,
                    colour=.625+.12*j,hue=.514,hang=.88)
    # The contract heights are inclusive of the highest leaf.
    factor=height/max(p[2] for p in fol.v)
    for p in m.v+fol.v: p.z*=factor
    for a,b,p,right,L in fol.organs: p.z*=factor
    tree=m.emit('sapling_%02d_stem'%i,(x,y,SOIL))
    blades=fol.emit('sapling_%02d_crown'%i,(x,y,SOIL))
    canopy_wind(tree,fol,blades,seed,height,lean[0])

# ---------------- summer mulch ----------------
SNARLS={'S1':[(-3.17,-3.57),(-2.26,-3.48),(-1.48,-3.73)],
        'S2':[(-6.93,-3.63),(-5.69,-3.48),(-5.18,-3.75)],
        'F1':[(-.31,-1.77)],'W1':[(-8.49,-3.16)],'W2':[(-8.68,-.39)]}

def straw_materials():
    # Random per shaft, not per face. A softer, duller hollow and sun-bleached edge.
    for i in range(4):
        c='straw'+str(i)
        s=Shader(M[c])
        material_value=s.new('NewGeometry').outputs['Random Per Island']
        v=s.remap(material_value,.0,1.,.67,1.12)
        v=s.fx('MULTIPLY',v,s.remap(s.noise(79,2),.27,.76,.73,1.25))
        s.put('Base Color',s.mix(1,s.get('Base Color'),v,'MULTIPLY'))
        s.put('Roughness',s.remap(material_value,0,1,.58,.87))
        s.put('Specular IOR Level',.25)
        s.put('IOR',1.39)
        s.bump(s.noise(595,2),.00044)
    # Compression of long broken fibres beneath the can, up to the north plank.
    s=Shader(mat('packed_hay','8b7347',.72))
    v=s.vector('MULTIPLY',s.pos,(1,.31,.5))
    h=s.noise(175,3,.68,v,.65)
    s.put('Base Color',s.mix(s.remap(h,.30,.74),'755a33','bba06a'))
    s.bump(h,.0022)

def can_seat():
    m=Mesh()
    m.lathe([(.107,.001),(.095,.022),(.089,.036),(.081,B.BED_H-SOIL),(.058,B.BED_H-SOIL)],32,'packed_hay')
    for j,p in enumerate(m.v):
        if p.y>.060: p.y=.060
    m.emit('packed_under_can',(B.CAN_HOME[0],B.CAN_HOME[1],SOIL))

def straw_depth(t,x,y):
    # The loose layer falls away at the necks of young trees and the olla.
    h=1.
    if t.bed=='S1':
        h=min(h,B.ease(hypot(x-B.BOTTLE[0],y-B.BOTTLE[1]),.048,.132))
    for a,b,c in B.SAPLINGS:
        if abs(x-a)>.13 or abs(y-b)>.13: continue
        h=min(h,.14+.86*B.ease(hypot(x-a,y-b),.016,.117))
    return h

class StrawSupport:
    """Lay a batch at a time. Project the actual centreline onto already
    laid shafts and the irregular surface, then keep only the result."""
    def __init__(self,t):
        rows,cols=t.z.shape
        self.bed=[(x,y,z) for y,row in zip(t.v,t.z) for x,z in zip(t.u,row)]
        self.base=[(q,q+1,q+cols+1,q+cols) for q in range((rows-1)*cols) if (q+1)%cols]
        self.record(None)

    def record(self,m):
        if m is None:
            self.tree=BVHTree.FromPolygons(self.bed,self.base)
        else:
            first=len(m.v)
            self.tree=BVHTree.FromPolygons(m.v+self.bed,m.f+[tuple(first+i for i in f) for f in self.base])

    def settle(self,m,start,stride,steps,motion):
        points=m.v
        clearance=.20
        fixed=0.
        down=(0.,0.,-1.)
        for j in range(steps+1):
            a=start+j*stride
            b=a+stride-1
            x,y,z=((points[a][k]+points[b][k])*.5 for k in (0,1,2))
            if not j: x0,y0,z0=x,y,z
            for r in ((.0,.25,.50,.75) if j else (0.,)):
                # Start just above the shaft. Ignore anything well above.
                h=z+r*(z0-z)
                p,_,_,_=self.tree.ray_cast((x+r*(x0-x),y+r*(y0-y),h+.0019),down)
                if p is not None and h-p.z<clearance:
                    clearance=h-p.z
                    fixed=(j-r)/steps
            x0,y0,z0=x,y,z
        if clearance>.16: return
        # The straw has a finite shell. A stalk that rests on a lower one
        # is held at the crossing. Either free end may flutter.
        lift=min(.0011,.00086-clearance)
        for j in range(len(points)-start):
            a=start+j
            x,y,z=points[a]
            points[a]=(x,y,z+lift)
            if motion is not None:
                t=(j//stride)/steps
                weight=B.ease(abs(t-fixed),.09,.87)
                motion[a]=tuple(q*weight for q in motion[a])
def mulch(t):
    support=StrawSupport(t)
    seed=SEED+5830+BEDS.index(t.bed)
    r=Random(seed)
    m=Mesh()
    exposed=Mesh()
    flutter=[]
    x0,x1=t.u[0]+.002,t.u[-1]-.002
    y0,y1=t.v[0]+.002,t.v[-1]-.002
    wide=t.bed.startswith('S')
    can=t.bed=='S2'
    if can: can_seat()
    # A small local height field follows the soil and the nine higher knots.
    p,q=np.meshgrid(t.u,t.v)
    field_z=field(p,q,6,seed)*.0055+field(p,q,14,seed+7)*.0052
    for a,b in SNARLS[t.bed]:
        field_z+=.011*np.exp(-((p-a)**2+(q-b)**2)/.012)
    heights=np.maximum(SOIL-.004,t.z*.41+SOIL*.59)+field_z
    du,dv=1/(t.u[1]-t.u[0]),1/(t.v[1]-t.v[0])
    def surface(x,y):
        i0,j0=(x-t.u[0])*du,(y-t.v[0])*dv
        i,j=min(int(i0),len(t.u)-2),min(int(j0),len(t.v)-2)
        s,u=i0-i,j0-j
        return (heights[j,i]*(1-s)+heights[j,i+1]*s)*(1-u)+(heights[j+1,i]*(1-s)+heights[j+1,i+1]*s)*u
    def lay(x,y,angle,layer,high=False):
        # Fibres overlap in two principal directions where a bundle broke.
        # Knotted stems bow up, fold inward at a kink and lie back down.
        length=r.uniform(.073,.23) if not high else r.uniform(.112,.218)
        ax,ay=cos(angle),sin(angle)
        half_width=r.uniform(.0011,.00255) if layer<.90 else r.uniform(.00061,.00188)
        steps=5 if high else (2 if layer<.68 else 3)
        ridge=high or layer>.96
        output=exposed if layer>.91 or high else m
        moving=output is exposed
        start=len(output.v)
        bend=r.uniform(-.015,.015)
        arch=r.uniform(-.005,.009) if not high else r.uniform(.013,.038)
        yaw=r.uniform(.17,.91)
        tilt=r.uniform(-.72,.72)
        slope=r.uniform(-.014,.014) if not high else r.uniform(-.045,.034)
        pigment=('straw0','straw0','straw2','straw3','straw1','straw0','straw2')[r.randrange(7)]
        if layer<.30 and not high: pigment=r.choice(('straw2','straw3'))
        if moving: phase=r.uniform(-1,1)
        for j in range(steps+1):
            u=j/steps
            s=u-.5
            d=bend*(1-abs(s*2))**1.3
            px=x+length*ax*s-ay*d
            py=y+length*ay*s+ax*d
            # Restrict by reducing length perpendicular to the planks.
            px=min(x1-.004,max(x0+.004,px))
            py=min(y1-.004,max(y0+.004,py))
            depth=straw_depth(t,px,py)
            offset=.003+.029*layer+arch*(1-4*s*s)+s*slope
            if high: offset=.018+arch*(1-4*s*s)+s*slope
            zz=surface(px,py)+depth*offset
            if can:
                gap=hypot(px-B.CAN_HOME[0],py-B.CAN_HOME[1])
                if gap<.131:
                    zz=min(zz,B.BED_H-.0038+.10*max(0,gap-.114))
                    zz+=B.clamp((.119-gap)/.028)*(B.BED_H-.00225-zz)
                    if gap<.116: zz-=.002*(1-layer)
            w=half_width*r.uniform(.78,1.1)*(1-u**3*(.61 if moving else .32))
            twist=tilt+yaw*s
            c=cos(twist)
            dx,dy,dz=-ay*w*c,ax*w*c,w*sin(twist)
            output.v.append((px-dx,py-dy,zz-dz))
            if ridge: output.v.append((px,py,zz+.66*w))
            output.v.append((px+dx,py+dy,zz+dz))
            stride=2+int(ridge)
            if j:
                v=start+(j-1)*stride
                for k in range(stride-1):
                    output.face((v+k,v+k+stride,v+1+k+stride,v+k+1),pigment)
            if moving:
                movement=r.uniform(.005,.0095)*(.0 if can and gap<.14 else 1.)
                flutter.extend([(movement*phase,.41*movement*phase,.72*movement)]*stride)
        if not can or hypot(x-B.CAN_HOME[0],y-B.CAN_HOME[1])>.265:
            support.settle(output,start,stride,steps,flutter if moving else None)
        elif moving:
            # The bed beneath the watering can is compressed to the lip.
            for j in range(start,len(flutter)):
                flutter[j]=tuple(v*((j-start)//stride/steps)**2 for v in flutter[j])
    n=int((HAY_M2 if wide else LIGHT_HAY_M2)*(x1-x0)*(y1-y0))
    for j in range(n):
        if (j>0 and j%(n//9)==0) or j==int(n*.91):
            support.record(m)
        layer=j/n
        x=r.uniform(x0,x1)
        y=r.uniform(y0,y1)
        angle=r.uniform(0,tau)
        if j%3:
            angle=sin(x*8)*.59+.54*cos(y*8)+r.gauss(.0,.49)+(j%2)*pi/2
        lay(x,y,angle,layer)
    for a,b in SNARLS[t.bed]:
        angle=r.uniform(0,tau)
        for j in range(SNARL_SIZE):
            lay(r.gauss(a,.037),r.gauss(b,.031),angle+r.gauss(0,.76),1.,True)
    m.emit(t.bed+'_mulch',smooth=False)
    tips=exposed.emit(t.bed+'_husk',smooth=False)
    arr=np.array(flutter)
    # The exposed ends take the same gust as the crowns. Four responses
    # are staggered by the position of each fragment across the bed.
    phase=np.divide(arr[:,0],arr[:,2],where=arr[:,2]!=0,out=np.zeros(len(arr)))
    for j in range(4):
        selection=np.clip((phase*1.425+2).astype(int),0,3)==j
        keys=[(g,.76*air(g,seed+j*19,5.7+.65*j)+.24*air(g-j,761,18)) for f,g in B.frames(2)]
        flex(tips,'Free ends '+str(j),arr*selection[:,None],keys)
    B.linear(tips.data.shape_keys)
def bind_texture_space():
    """Supply the material coordinates before deformation, in local metres.
    In particular, a pebble can shift by *many* diameters in the rake.
    Leave UV lookups, world reflections and texture normals alone."""
    meshes=[o.data for o in C.objects if o.type=='MESH']
    moving={m for d in meshes if d.shape_keys for m in d.materials}
    bound=set()
    name=PREFIX+'rest_m'
    for m in moving:
        nt=m.node_tree
        targets=[link.to_socket for link in nt.links
                 if link.from_node.type=='TEX_COORD' and link.from_socket.name=='Object'
                 and link.from_node.object is None]
        if not targets: continue
        tex=nt.nodes.new('ShaderNodeAttribute')
        tex.attribute_name=name
        tex.label='Before bending or pressing'
        for socket in targets: nt.links.new(tex.outputs['Vector'],socket)
        bound.add(m)
    # Also bind unanimated objects sharing one of these materials.
    for d in meshes:
        if not any(m in bound for m in d.materials): continue
        a=d.attributes.new(name,'FLOAT_VECTOR','POINT')
        xyz=np.empty(len(d.vertices)*3,dtype='f')
        d.vertices.foreach_get('co',xyz)
        a.data.foreach_set('vector',xyz)


def arrange_shaders():

    """Leave the material graphs legible for local edits after baking."""
    for m in dict.fromkeys(M.values()):
        if not m.users: continue
        nt=m.node_tree
        links={}
        for link in nt.links:
            links.setdefault(link.to_node,[]).append(link.from_node)
        # Align by distance to the output. Shared textures get a single
        # column to the left of all of their consumers.
        level={}
        def walk(node,i):
            if level.get(node,-1)>=i: return
            level[node]=i
            for source in links.get(node,()): walk(source,i+1)
        for node in nt.nodes:
            if node.type=='OUTPUT_MATERIAL': walk(node,0)
        if not level: continue
        x=490
        for i in range(max(level.values())+1):
            col=[n for n in level if level[n]==i]
            heights=[max(310,174+29*sum(s.enabled and not s.hide for s in n.inputs)) for n in col]
            y=sum(heights)/2
            for n,h in zip(col,heights):
                n.location=(x,y)
                y-=h
            x-=387
        for node in tuple(nt.nodes):
            if node not in level:
                # The elevation scan is also the source of the mesh relief.
                if node.name=='ASSET_disp' and m==M['bedface']:
                    node.location=(x,0)
                    node.label='Source of the baked soil relief'
                else: nt.nodes.remove(node)


# ---------------- assembly and shot state ----------------
def build():
    """Create the complete garden for the state selected by the lead."""
    global C, HEIGHT_MAP
    C=B.collection('GARDEN')
    if B.STATE=='A': return
    old_images=set(bpy.data.images)
    materials()
    vessel_materials()
    leaf_material()
    inclusions()
    kitchen_materials()
    if B.STATE=='D':
        woodlet_materials()
        straw_materials()
    for im in set(bpy.data.images)-old_images:
        im.name=PREFIX+im.filepath.split('/')[-2]+'_'+im.name
    terrain={}
    for k in BEDS:
        if B.STATE=='B' and k!='S1': continue
        beds(k)
        spills(k)
        t=terrain[k]=Terrain(k)
        if B.STATE=='D': mulch(t)
        else:
            clods(t)
            fines(t)
            if k in ('S1','F1'): loose_mix(t)
            if t.dig:
                hole_wall(t)
                fibres(t)
                compost(t)
        if k.startswith('W'): west(k)
    waterer()
    if B.STATE=='D':
        for j in range(len(B.SAPLINGS)): sapling(j)
    else:
        kitchen()
        annual('little',(-.710,-3.511,SOIL),.25,EAST_SEED,11)
        annual('tall',(-2.986,-3.71,SOIL),.50,WEST_SEED,16)
        if B.STATE=='B':
            root=obj('planting')
            B.bake(root,lambda g:B.tr(B.plug(g)))
            rootball(root)
            annual('seedling',O,B.SEEDLING_H,SEEDLING_SEED,LEAVES,root)
            shedding(terrain['S1'])
        else:
            annual('volunteer',B.PLANT,.447,SEEDLING_SEED,15)
            for j in (3,4,5):
                x,y,h=B.SAPLINGS[j]
                annual('green_'+str(j),(x,y,SOIL),.27 if j==5 else .38,118+j,12)

    bind_texture_space()
    arrange_shaders()
    HEIGHT_MAP=None
