"""DESERT / The limestone shelf. S1, metres, Z up, in the survey frame.

region_desert_ground owns the control stations, the stitched dry grade and
mineral fields. Here we dress them with sand, wind ribs and fallen limestone
around the southeast foot. The only animation is the progressive loading
of fresh hoof and sandal impressions on the crest.
"""
from os import environ as _film_env
import sys
import random
from math import pi, sin, cos, radians, hypot
import numpy as np
import bpy
from mathutils import Vector, Euler
from mathutils.bvhtree import BVHTree
import base as B
import region_desert_ground as G
from region_desert_surface import sand,stone,SOIL,BED,RELIEF,TRAIL
from region_desert_tracks import trample
from region_desert_lag import deposits

SEED = G.SEED
BLOCKS = 80
SUNK = 23
CHIPS = 217       # upper number of chips in each subcluster
LAG = 163         # candidate density, eroded desert pavement
RAVELS = 368      # scatter along the grade. One third reach the active shelf
VEINS = 52        # denser wind-swept beds of broken chert
DRAINS = 112       # short spills of fine wind-sorted grain
LINES = 251       # loose wind-sorted lines
VARIANTS = 26
CHIP_FORMS = 24
PREFIX='DESERT_'
KIT=(_film_env["FILM_ROOT"] + "/kit")
if KIT not in sys.path:sys.path.insert(0,KIT)

def mesh(name,verts,faces,mat,col,smooth=False):
    me=bpy.data.meshes.new(PREFIX+name)
    me.from_pydata(verts,[],faces,shade_flat=not smooth)
    if mat is not None:me.materials.append(mat)
    me.update()
    obj=bpy.data.objects.new(me.name,me)
    col.objects.link(obj)
    return obj

def vfield(me,name,data):
    a=me.attributes.new(name,'FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',np.ascontiguousarray(data,'f').ravel())

def fragment(col,mat,j,rng):
    """Oblique breaks in bedded limestone, old rind, chips in several arrises."""
    N=rng.randint(6,10)
    power=rng.uniform(.52,1.26)
    def boxiness(x):return np.sign(x)*abs(x)**power
    a=rng.uniform(-.28,.25)
    b=rng.uniform(-.2,.28)
    def ring_point(i):
        u=(i+rng.uniform(-.31,.31))*2*pi/N
        l=rng.uniform(.38,.55)
        x,y=boxiness(cos(u))*l,boxiness(sin(u))*l
        return (x,y,.55*x*a+.7*y*b)
    section=[ring_point(i) for i in range(N)]
    v=[]
    f=[]
    for k,(z,l) in enumerate([(-.35,.76),(-.18,.95),(.16,1.),(.32,.88),(.39,.59)]):
        for i,(x,y,tilt) in enumerate(section):
            w=l*rng.uniform(.86,1.13)
            v.append((x*w+z*a,y*w+z*b,z+tilt+rng.uniform(-.058,.055)))
            if k:
                u=(k-1)*N+i
                t=(k-1)*N+(i+1)%N
                f.append((u,t,t+N,u+N))
    f.extend((tuple(range(N-1,-1,-1)),tuple(range(4*N,5*N))))
    return mesh('Shatter_%02d'%j,v,f,mat,col)

def place(col,variants,name,marks):
    """Small real mesh supports a sparse set of geometry nodes instances."""
    points,scales,angles=zip(*marks)
    o=mesh(name,points,[],None,col)
    vfield(o.data,'DESERT_size',scales)
    vfield(o.data,'DESERT_lie',angles)
    ng=bpy.data.node_groups.new(PREFIX+name,'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    N,L=ng.nodes,ng.links.new
    ip=N.new('NodeGroupInput');ip.location=(-630,200)
    op=N.new('NodeGroupOutput');op.location=(180,200)
    ci=N.new('GeometryNodeCollectionInfo');ci.location=(-630,0)
    ci.inputs['Collection'].default_value=variants
    ci.inputs['Separate Children'].default_value=True
    ci.inputs['Reset Children'].default_value=True
    inst=N.new('GeometryNodeInstanceOnPoints');inst.location=(-80,210)
    inst.inputs['Pick Instance'].default_value=True
    L(ip.outputs[0],inst.inputs['Points']);L(ci.outputs[0],inst.inputs['Instance'])
    for i,(attr,sock) in enumerate([('DESERT_lie','Rotation'),('DESERT_size','Scale')]):
        n=N.new('GeometryNodeInputNamedAttribute')
        n.location=(-355,-40-180*i);n.data_type='FLOAT_VECTOR'
        n.inputs['Name'].default_value=attr
        L(n.outputs[0],inst.inputs[sock])
    L(inst.outputs[0],op.inputs[0])
    o.modifiers.new(PREFIX+name,'NODES').node_group=ng
    return o


def chip_sources(rng):
    """Angular ochre nodules and grey flints on a separate scatter palette.
    Some are thin flakes. Small chips, unlike the crown stones, can present
    fresh conchoidal fracture and the old black desert varnish side by side."""
    from region_desert_surface import chips_material
    bank=bpy.data.collections.new(PREFIX+'Lag library')
    mat=chips_material()
    sources=[]
    for j in range(CHIP_FORMS):
        n=rng.randint(5,8)
        ax,ay=rng.uniform(-.27,.27),rng.uniform(-.26,.26)
        pts=[]
        crown=[]
        for i in range(n):
            r=rng.uniform(.29,.56)
            phase=2*pi*(i+rng.uniform(-.27,.25))/n
            u,v=cos(phase)*r,sin(phase)*r
            pts.append((u,v,-.24+.05*rng.random()))
            k=rng.uniform(.59,1.17)
            crown.append((u*k+.13*ax,v*k+.13*ay,.22+ax*u+ay*v+.052*rng.uniform(-1,1)))
        verts=pts+crown+[(ax,ay,rng.uniform(.28,.46))]
        faces=[tuple(range(n-1,-1,-1))]
        for i in range(n):
            t=(i+1)%n
            faces.extend([(i,t,t+n,i+n),(i+n,t+n,2*n)])
        o=mesh('Chert_%02d'%j,verts,faces,mat,bank)
        sources.append(o)
    return bank,sources

def distribute(col,bank,source,name,positions):
    """Each source is one of the actual fragments on the ground, also
    linked into the unparented instance collection."""
    for obj,(pos,sc,rot) in zip(source,positions):
        col.objects.link(obj)
        obj.location=pos;obj.scale=sc;obj.rotation_euler=rot
    if len(positions)>len(source):
        place(col,bank,name,positions[len(source):])

def sheltered(x,y,extra=.1):
    if (x>B.seam_x(y)-1.85 or max(abs(x-B.P1[0]),abs(y-B.P1[1]))<B.P1_BASE*.5+extra
        or (max(abs(x-B.P2[0]),abs(y-B.P2[1]))<B.P2_BASE*.5+extra)
        or (max(abs(x-B.P3[0]),abs(y-B.P3[1]))<B.P3_BASE*.5+extra)
        or (abs(x-B.KNEEL[0])<3.5 and abs(y-B.KNEEL[1])<3.6)):
        return True
    if 129.<x<183. and -186<y<-134 and abs(x+y-sum(B.CARAVAN[:2]))<6.31:return True
    for px,py,_,w,h,_ in (B.STEP,B.RUBBLE,*B.TWINS,*B.MASTABAS,B.SHRINE):
        if abs(x-px)<w*.5+extra and abs(y-py)<h*.5+extra:return True
    return False

def rockfall_sites():
    """Pick the big blocks first. The depositional terrain model uses their
    centres, then the scatter pass seats the blocks on that actual ground."""
    rng=random.Random(SEED+1)
    out=[]
    while len(out)<BLOCKS:
        a,b,w,h=G.POCKETS[rng.choice((0,1,2,2,3,3,4,5,6,7,8))]
        x=rng.gauss(a,w)
        y=rng.gauss(b,h)
        size=.354+.646*rng.random()**1.63
        if (sheltered(x,y,size*.48) or x>133 or y< -135 or
            any(hypot(x-u,y-v)<(size+s)*.46 for u,v,s,_ in out)):continue
        bury=rng.uniform(-.28,-.15) if len(out)<SUNK else rng.uniform(-.08,.048)
        out.append((x,y,size,bury))
    return out

class Scatter:
    """Place against the actual triangulated surface, with normals and soil."""
    def __init__(self,surface,faces,soil,rgb):
        self.surface=surface
        self.soil=soil
        self.fields=rgb
        self.face=faces[:,0]
        self.random=random.Random(SEED+43)
    def seat(self,x,y,size,bury,kind='block',align=False):
        rng=self.random
        uni=rng.uniform
        loc,n,f,_=self.surface.ray_cast((x,y,40.),(0,0,-1))
        if loc is None or n.z<.26:return None
        i=self.face[f]
        reg,ribs,track=self.soil[i]
        rim,wash=self.fields[i][3:5]
        if kind=='lag' and rng.random()>.018+reg*.93+rim*.69+wash*.24:return None
        if kind=='scree' and (rng.random()>.17+wash*.85 or loc.z<-24.9):return None
        if kind=='trace' and ribs>.27:return None
        if track>.18 and size>.15 and kind!='block':return None
        if kind in ('scree','bed'):
            # Bed is almost horizontal. Freshly broken slabs protrude from
            # the slope differently to loose scree at its foot.
            n=n.lerp(Vector((.061,-.052,.997)),.92).normalized()
            bank=.22
            sy=uni(.39,.85)
            sz=uni(.22,.59)
            if kind=='bed':
                bank=.154
                sy=uni(.4,.96)
                sz=uni(.27,.65)
        else:
            bank=.59 if kind=='lag' else .35
            sy=uni(.44,1.11)
            sz=uni(.26,1.05)
        if kind in ('lag','trace'):bury=max(-.154,bury)
        if kind=='scree':bury=max(-.218,bury)
        loc+=n*size*sz*bury
        angle=uni(1.17,1.82) if align else uni(0,2*pi)
        q=Vector((0,0,1)).rotation_difference(n)@Euler((uni(-bank,bank),uni(-bank,bank)*.51,angle)).to_quaternion()
        return tuple(loc),(size,sy*size,sz*size),tuple(q.to_euler())
    def pockets(self,big):
        rng=random.Random(SEED+8)
        out=[]
        for a,b,w,h in G.POCKETS:
            for _ in range(rng.randint(4,9)):
                px=rng.gauss(a,w*.8)
                py=rng.gauss(b,h*.79)
                sc=rng.uniform(.18,.66)
                for k in range(rng.randint(15,CHIPS)):
                    d=sc*(.45+rng.random()**2.51*1.55)
                    x=rng.gauss(px,w*d)
                    y=rng.gauss(py,h*d)
                    size=.041+.027*rng.random()+.227*rng.random()**2.8
                    if sheltered(x,y,size*.42):continue
                    p=self.seat(x,y,size,rng.uniform(-.15,.018))
                    if p:out.append(p)
        # Little aprons of splinters, close to larger fallen blocks.
        for ((a,b,_),(w,h,_),_) in big:
            for k in range(rng.randint(16,46)):
                theta=rng.uniform(-pi,pi)
                d=rng.uniform(.54,1.92)
                x=a+d*w*cos(theta)
                y=b+d*h*sin(theta)
                if sheltered(x,y):continue
                p=self.seat(x,y,rng.uniform(.032,.138),rng.uniform(-.17,.028))
                if p:out.append(p)
        return out
    def reg(self):
        # Finer clasts travel farther in short rains. Scatter a denser basal
        # lag in the low places. Leave the bleached route clear between them.
        rng=random.Random(SEED+17)
        out=[]
        for a,b,w,h,ang,_ in G.REG:
            c,s=cos(radians(ang)),sin(radians(ang))
            for j in range(19 if a>20 else 8):
                t=rng.gauss(0,.58)
                v=rng.gauss(0,.58)
                p0=a+w*t*c-h*v*s
                p1=b+w*t*s+h*v*c
                extent=rng.uniform(1.45,7.)
                upper=rng.uniform(.16,.52)
                for i in range(rng.randint(57,LAG)):
                    dx=rng.gauss(0,extent)
                    dy=rng.gauss(0,.49*extent)
                    x=p0+c*dx-s*dy
                    y=p1+s*dx+c*dy
                    if sheltered(x,y,.37):continue
                    size=(.057+upper*rng.random()**2.84)*(1. if x>-25 else 1.68)
                    p=self.seat(x,y,size,rng.uniform(-.26,.02),'lag')
                    if p:out.append(p)
        return out
    def veins(self):
        # Dry streamers of coarse lag downwind of the varnish islands.
        # Tiny fragments at the centre, the odd dark nodule beyond.
        rng=random.Random(SEED+807)
        pick=[]
        for i in range(VEINS):
            a,b,w,h,theta,_=G.REG[i%G.DARK_BREAKS]
            t=rng.uniform(-.66,.66)
            v=rng.gauss(0,.43)
            x0=a+w*t*cos(radians(theta))-h*v*sin(radians(theta))
            y0=b+h*v*cos(radians(theta))+w*t*sin(radians(theta))
            run=rng.uniform(2.,6.12)
            width=rng.uniform(.2,.97)
            bias=rng.uniform(-.7,.07)
            upper=rng.uniform(.12,.52)
            for j in range(rng.randint(115,312)):
                d=rng.gauss(0,run)
                frac=rng.uniform(.73,1.04)
                x=x0+bias*d+rng.gauss(0.,width*(1+.13*d*d/run**2))
                y=y0+d
                if sheltered(x,y,.69):continue
                if 51<x<115 and -229<y<-143:continue
                size=(.064+upper*rng.random()**3.1)*frac*(1 if x>20 else 1.55)
                p=self.seat(x,y,size,rng.uniform(-.27,.013),'lag',True)
                if p:pick.append(p)
        return pick
    def scours(self):
        rng=random.Random(SEED+71)
        pieces=[]
        slabs=[]
        for i in range(RAVELS):
            # Choose a streak on the exposed shoulder. Most wash is down
            # dip, a few veins of hard rock run across it.
            y0=rng.uniform(-421,-51)
            _,cut,_,top=B.section(y0)
            a=.88 if i%7==2 else rng.uniform(.08,.78)
            x0=top+(cut-top)*a
            high=rng.random()**2
            sa=rng.uniform(-.61,.14)
            parallel=i%4!=0
            extent=rng.uniform(1.6,9.7)
            count=rng.randint(28,116)
            for j in range(count):
                run=rng.gauss(0,extent)
                fall=rng.gauss(0,extent*.24)
                x=x0+(run if parallel else fall)
                y=y0+(run*sa+fall if parallel else run)
                if sheltered(x,y,.55) or x>188 or (139<x and -182<y<-141):continue
                if j<9*high:
                    size=rng.uniform(.46,1.67)
                    p=self.seat(x,y,size,rng.uniform(-.38,-.081),'scree',True)
                    if p:slabs.append(p)
                else:
                    size=.068+rng.random()**3*(.16+high*.49)
                    p=self.seat(x,y,size,rng.uniform(-.23,.03),'lag')
                    if p:pieces.append(p)
        return slabs,pieces
    def fines(self):
        # A sprinkling of surface gravel in old, partially buried deposits.
        # Prefer thin tendrils on mantled slopes. Never carpet a sand sea.
        rng=random.Random(SEED+45)
        marks=[]
        for j in range(DRAINS):
            if j%4==1:
                a=rng.uniform(96.,136.)
                b=rng.uniform(-144.,-106.)
            elif j%4==2:
                a=rng.uniform(135.,181.)
                b=rng.uniform(-188.,-137.)
            elif j%4==3:
                b=rng.uniform(-316.,-233.)
                a=B.section(b)[3]+rng.uniform(-5.,36.)
            else:
                a=rng.uniform(63.,113.)
                b=rng.uniform(-144.,-117.)
            spread=rng.uniform(1.1,5.7)
            grain=rng.uniform(.046,.16)
            align=rng.gauss(-1.38,.42)
            for k in range(rng.randint(89,332)):
                d=rng.gauss(0.,spread)
                e=rng.gauss(0.,spread*.37)
                x=a+d*cos(align)-e*sin(align)
                y=b+d*sin(align)+e*cos(align)
                if sheltered(x,y,.8) or abs(x+y-sum(B.CARAVAN[:2]))<9.2 and x>120:continue
                size=rng.uniform(.042,.077)+grain*rng.random()**3
                p=self.seat(x,y,size,rng.uniform(-.295,-.04),'trace')
                if p:marks.append(p)
        return marks
    def windrows(self):
        # Occasional nondescript, flatter flint trails. Sparse at the two
        # dune crests. Streaks lengthen behind the resisting projections.
        rng=random.Random(SEED+31)
        marks=[]
        for i in range(LINES):
            x0=rng.uniform(47,166)
            y0=rng.uniform(-266,-101)
            if sheltered(x0,y0,3.):continue
            if abs(x0+y0+8)<12.5 and x0>106:continue
            extent=rng.uniform(1.45,5.8)
            width=rng.uniform(.12,.75)
            angle=rng.uniform(-1.94,-.85)
            for j in range(rng.randint(8,41)):
                d=rng.gauss(0.,.68*extent)
                x=x0+cos(angle)*d+rng.gauss(0.,width)
                y=y0+sin(angle)*d+rng.gauss(0.,width)
                if sheltered(x,y,.68):continue
                p=self.seat(x,y,.043+rng.random()**2.5*.144,rng.uniform(-.29,-.036),'trace')
                if p:marks.append(p)
        return marks

    def colluvium(self):
        """Fallen stone, graded by distance and gathered at knuckles of
        the slope. Break up the edge where a strand of path crosses it.
        Keep the mouths on the east faces open all the way to the tread."""
        rng=random.Random(SEED+753)
        u=rng.uniform
        big,small=[],[]
        for a,b,az,run,w,count in G.SPALLS:
            c,s=cos(radians(az)),sin(radians(az))
            twist=u(-.47,.48)*w
            tongues=[(u(.08,1),u(-.63,.63)) for _ in range(rng.randint(4,8))]
            occupied=[]
            for j in range(count):
                if rng.random()<.48:
                    t,h=rng.choice(tongues)
                    t=abs(rng.gauss(t,.126))
                    v=rng.gauss(h,.18)
                else:
                    t=rng.random()**1.82*1.24
                    v=rng.gauss(0,.47)
                across=(.57+.65*t)*w*v+twist*sin(t*4.9)
                x=a+c*run*t-s*across
                y=b+s*run*t+c*across
                if x>41 and abs(y+215.36)<1.57+.055*(x-41):continue
                if x>44 and x<49 and y>-224 and y<-184 and rng.random()<.79:continue
                size=(.125+.29*rng.random()**2+.63*rng.random()**5)*max(.24,1.12-.85*t)
                if j>=count*.21:size*=u(.35,.76)
                if size<.079 or sheltered(x,y,size*.48):continue
                if size>.36:
                    if any((x-i)**2+(y-k)**2<(.43*(size+l))**2 for i,k,l in occupied):continue
                    occupied.append((x,y,size))
                p=self.seat(x,y,size,u(-.225,.024),'fallen')
                if p:(big if size>.32 else small).append(p)
        return big,small

def rocks(col,surface,faces,soil,fields,sites):
    rng=random.Random(SEED+6)
    bedrock=bpy.data.collections.new(PREFIX+'Mineral library')
    rock=stone()
    protos=[fragment(bedrock,rock,j,rng) for j in range(VARIANTS)]
    flint,shards=chip_sources(rng)
    scatter=Scatter(surface,faces,soil,fields)
    blocks=[scatter.seat(*site) for site in sites]
    assert all(blocks)
    chips=scatter.pockets(blocks)
    lag=scatter.reg()
    slabs,wash=scatter.scours()
    flot=scatter.windrows()
    veins=scatter.veins()
    print("DESERT chert streamers",len(veins))
    lag.extend(veins)
    fines=scatter.fines()
    print("DESERT fine spills",len(fines))
    spalls,gravel=scatter.colluvium()
    print("DESERT broken skirts",len(spalls),len(gravel))
    place(col,bedrock,'Detached spalls',spalls)
    place(col,flint,'Mastaba shingle',gravel)
    pan,fragments=deposits(scatter,sheltered,SEED)
    print("DESERT limestone lenses",len(pan),len(fragments))
    place(col,bedrock,'Resistant plates',pan)
    place(col,flint,'Lens gravels',fragments)
    distribute(col,bedrock,protos,'Rockfall',blocks)
    distribute(col,flint,shards,'Talus',chips)
    place(col,flint,'Lag',lag)
    place(col,bedrock,'Bedded debris',slabs)
    place(col,flint,'Runoff',wash)
    place(col,flint,'Windrows',flot)
    place(col,flint,'Spills',fines)
    print('DESERT block, pocket, reg, slab, fan, wind counts',len(blocks),len(chips),len(lag),len(slabs),len(wash),len(flot))

def build():
    # All of DESERT is world-space. No frame-dependent evaluation or
    # look pass is needed for either the grade or the instances.
    col=bpy.data.collections.new('DESERT')
    bpy.context.scene.collection.children.link(col)
    sites=rockfall_sites()
    v,f,soil,rgb=G.sweep(trample,sites)
    m=mesh('Shelf',v.tolist(),f,sand(),col,True)
    # Last quads are the buried skirt. Their vertical normals must not
    # make a bright rolled edge on the bank shared with BANKS.
    for face in m.data.polygons[-(len(B.SEAM_YS)-1):]:
        face.use_smooth=False
    vfield(m.data,BED,rgb[:,:3])
    vfield(m.data,RELIEF,rgb[:,3:6])
    vfield(m.data,TRAIL,rgb[:,6:9])
    vfield(m.data,'DESERT_pressure',rgb[:,9:12])
    vfield(m.data,SOIL,soil)
    # Use exactly Blender's loop triangles to seat the fragments. Splitting
    # a twisted quad the other way can put small gravel in mid-air.
    m.data.calc_loop_triangles()
    tri=np.empty(3*len(m.data.loop_triangles),dtype='i')
    m.data.loop_triangles.foreach_get('vertices',tri)
    tri=tri.reshape(-1,3)
    bvh=BVHTree.FromPolygons(v.tolist(),tri.tolist(),all_triangles=True)
    rocks(col,bvh,tri,soil,rgb,sites)
    print('DESERT • terrain faces',len(f),'stations',len(B.SEAM_YS))
