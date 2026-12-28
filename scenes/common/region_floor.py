"""Old district sports hall · floor from the wearing surface down.
All measurements in metres. One continuous material in hall coordinates,
so the playing marks, wear and grain occupy the same surface, even in S6.

Start at build(). CourseBatch builds closed staves from cross sections.
The three attributes at its end are the inputs to lacquer(). Non-repeating
marks use Plate with explicit widths and positions. Only rubber_trace()
has time-dependent behaviour. It bakes an animated socket on the node tree.
The mesh, wear, finish and pitch are identical in all seven builds.
"""
import os
import math
from math import pi, sin, cos, radians, hypot
from random import Random
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import numpy as np
import base as B
import assets, supplied

PREFIX = 'FLOOR_'
COURSES = 301
PHASE = -.019                     # cork and skirt on the broad part of a board
PERIMETER = .032
STOCK = .022
BATTEN_PITCH = .336
BATTEN_REF = B.DROP[1]+.001
SEED_BOARDS, SEED_TRAFFIC, SEED_MARGIN, SEED_EDGES = 84251, 61190, 5143, 742836
REPLACED = ((-5.27,1.3), (-3.94,-1.57), (-2.73,.80), (-.14,2.48),
            (1.82,-1.6), (4.04,.78), (4.16,.78))
N_PLUGS, N_GRIT, N_FLAKES, N_LEAVES = 10, 12, 24, 9
N_OIL, N_SCORES = 3, 6
N_STANCES, N_LUNGES, N_CHIPS = 2, 4, 17
N_PIVOTS, N_SKIDS, N_DULL, N_DENTS = 9, 5, 3, 4
N_BRAKES, N_TREADS, N_NICKS = 455, 110, 506   # placement trials, preserve clear areas
N_SCUFFS_APRON = 181
APRON_DUST = .47
REBATE = .0045
SEATS = (('west',-10.04),('west',-2.34),('west',3.27),('west',7.47),('east',-5.84),
         ('east',-3.74),('east',1.85),('east',8.85),('north',-12.02),('north',10.59),
         ('south',-5.26),('south',8.13))

# sRGB pigments and principal adjustments for the material pass. Keep
# corrections common to the whole floor, including the extreme close-up.
DEEP_GREEN, FIELD_GREEN, THIN_GREEN = '204537', '407454', '879F6D'
OLD_IVORY, ARC_INK = 'C7C0A7', '19352C'
UNDERPAINT, PALE_BEECH = '4E3720', '96805A'
APRON_DARK, APRON_LIGHT = '32231D', '694931'
COURT_ROUGH, APRON_ROUGH = .214, .462
LACQUER_IOR = 1.491
COAT_RESPONSE = .446               # multiplier on wood roughness
RELIEF = .77                       # bump strength, independent of lights
POLISHED_MINIMUM = .169
HEEL_TRANSFER = .847               # S6 slide
SCORE_OPACITY = .43                # S6 hairlines
FADE_LIMIT = .601                  # oldest intact ivory

# Old splinter losses on the three joints visible as the camera descends.
# Relative seam (0 = left of landing board), side of joint, mm along Y
# from DROP, half-length, and depth into the lip. Kept off both supports.
SPLINTERS = ((-1,1,106,10.2,1.2),(-1,1,31,26.,2.9),(-1,-1,-40,11.,1.2),
             (-1,-1,-194,17.2,2.1),(-1,1,-251,23.,2.7),
             (0,1,367,30.,2.3),(0,-1,158,15.,1.45),
             (0,1,-154,12.,1.3),(0,-1,-242,24.,2.3),(0,-1,-292,17.,1.13),
             (1,-1,72,15.,1.8),(1,1,-165,27.,2.45),(1,-1,-376,18.,2.8))


def losses():
    x,y,_=B.DROP
    mid=PHASE+B.BOARD*(board_number(x)-.5)
    for k,sign,v,l,d in SPLINTERS:
        yield mid+B.BOARD*k,sign,y+v*.001,l*.001,d*.001


def colour(code):
    def linear(n):
        s = int(n, 16) / 255.
        return s / 12.92 if s < .04045 else ((s+.055)/1.055)**2.4
    return tuple(linear(code[i:i+2]) for i in (0,2,4))+(1.,)


def solid(name, tone, rough=.7):
    mat = bpy.data.materials.new(PREFIX+name)
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = mat.diffuse_color = colour(tone)
    bs.inputs['Roughness'].default_value = rough
    return mat


def mesh(coll, label, vs, fs, mats):
    data = bpy.data.meshes.new(PREFIX+label)
    data.from_pydata(vs, [], fs)
    for mat in mats:
        data.materials.append(mat)
    data.update()
    obj = bpy.data.objects.new(PREFIX+label, data)
    coll.objects.link(obj)
    return obj


def slab(coll, name, x0,x1, y0,y1, z0,z1, mat):
    verts = [(x,y,z+B.FLOOR_Z) for z in (z0,z1) for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
    faces = [(3,2,1,0),(4,5,6,7)] + [(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    return mesh(coll,name,verts,faces,[mat])


def foundation(coll):
    black = solid('Bitumen bed','1B1412',.85)
    slab(coll,'Continuous sprung bed',-B.XW,B.XW,B.BACK,B.FAR,-.170,-STOCK-.031,black)
    cork = solid('Tarred cork','33251D',.81)
    for s, side in ((1,'east'),(-1,'west')):
        a,b = sorted((s*B.XW,s*(B.XW-PERIMETER)))
        slab(coll,'Expansion '+side,a,b,B.BACK,B.FAR,-STOCK-.031,-REBATE,cork)
    for s,y,side in ((1,B.BACK,'south'),(-1,B.FAR,'north')):
        a,b = sorted((y,y+s*PERIMETER))
        slab(coll,'Expansion '+side,PERIMETER-B.XW,B.XW-PERIMETER,a,b,-STOCK-.031,-REBATE,cork)


class Graph:
    """Small helpers for a single layered lacquer shader."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.bs = self.tree.nodes.get('Principled BSDF')
        self.p = self.node('NewGeometry','Hall metres').outputs['Position']
        self.x,self.y,self.z = self.xyz(self.p)

    def node(self,kind,label=''):
        n = self.tree.nodes.new('ShaderNode'+kind)
        if label:
            n.label = label
        return n

    def plug(self,n,k,v):
        if isinstance(v,bpy.types.NodeSocket):
            self.tree.links.new(v,n.inputs[k])
        else:
            n.inputs[k].default_value = colour(v) if isinstance(v,str) else v
        return n

    def math(self,op,*args,clamp=False):
        n = self.node('Math')
        n.operation = op
        n.use_clamp = clamp
        for i,a in enumerate(args):
            self.plug(n,i,a)
        return n.outputs[0]

    def mad(self,a,b,c,clip=False):
        return self.math('MULTIPLY_ADD',a,b,c,clamp=clip)

    def add(self,a,b): return self.math('ADD',a,b)
    def mul(self,a,b): return self.math('MULTIPLY',a,b)
    def sub(self,a,b): return self.math('SUBTRACT',a,b)
    def mag(self,a): return self.math('ABSOLUTE',a)

    def extreme(self,op,terms):
        while len(terms)>1:
            terms = [self.math(op,terms[i],terms[i+1]) if i+1<len(terms) else terms[i]
                     for i in range(0,len(terms),2)]
        return terms[0]

    def low(self,*a): return self.extreme('MINIMUM',a)
    def high(self,*a): return self.extreme('MAXIMUM',a)

    def vec(self,op,a,b,c=None):
        n = self.node('VectorMath')
        n.operation = op
        self.plug(n,0,a)
        self.plug(n,1,b)
        if c is not None:
            self.plug(n,2,c)
        return n.outputs['Value' if op=='DISTANCE' else 'Vector']

    def xyz(self,a):
        n = self.node('SeparateXYZ')
        self.plug(n,0,a)
        return tuple(n.outputs)

    def attr(self,name):
        n = self.node('Attribute',name)
        n.attribute_name = PREFIX+name
        return n.outputs['Vector']

    def noise(self,p,scale,octaves,label=''):
        n = self.node('TexNoise',label)
        self.plug(n,'Vector',p)
        self.plug(n,'Scale',scale)
        self.plug(n,'Detail',octaves)
        self.plug(n,'Roughness',.604)
        return n.outputs[0]

    def blend(self,a,b,w,op='MIX',label=''):
        n = self.node('MixRGB',label)
        n.blend_type = op
        for i,k in enumerate((w,a,b)):
            self.plug(n,i,k)
        return n.outputs[0]

    def sample(self,img,p,label='',repeat=True):
        n = self.node('TexImage',label)
        n.image = img
        if not repeat:
            n.extension = 'CLIP'
        self.plug(n,'Vector',p)
        return n.outputs[0]

    def layout(self):
        # Keep the shader editable in a saved shot.
        depths, upstream = {}, {}
        # Walk the links once. Socket.links scans the entire shader per input.
        for link in self.tree.links:
            upstream.setdefault(link.to_node,[]).append(link.from_node)
        def visit(n,depth):
            if depths.get(n,-1)>=depth: return
            depths[n]=depth
            for parent in upstream.get(n,()):
                visit(parent,depth+1)
        visit(self.tree.nodes.get('Material Output'),0)
        levels = {}
        for n,d in depths.items():
            if n.type in ('MATH','VECT_MATH','SEPXYZ','COMBXYZ'): n.hide=True
            n.location=(-365*d,levels.get(d,0))
            levels[d]=n.location.y-(100 if n.hide else 510)


def photograph(name,key):
    path = assets.path(name,key)
    img = bpy.data.images.load(path,check_existing=False)
    img.name = PREFIX+name+'_'+key
    img.colorspace_settings.name = 'Non-Color'
    return img


def paint_grain():
    return photograph('oak_veneer_01','color')


def wood_scan():
    if (Path(os.environ['FILM_ROOT'])/'assets/supply/FLOOR.json').is_file():
        return supplied.take('FLOOR',lambda name: photograph(name,'color'),paint_grain)
    return paint_grain()


def regulation(g):
    """Signed distances to paint, negative inside. min() is a flush union."""
    x,y = g.mag(g.x),g.mag(g.y)
    w = B.STRIPE/2
    def seg(v,a,b):
        return g.sub(g.mag(g.sub(v,(a+b)/2)),(b-a)/2)
    x0,x1,y0,y1 = B.GREEN
    green = g.high(seg(g.x,x0,x1),seg(g.y,y0,y1))
    cx,cy,r,th = B.ARC
    arc = g.vec('DISTANCE',g.p,(cx,cy,B.FLOOR_Z))
    arc = g.sub(g.mag(g.sub(arc,r)),th*.5)
    end,side = B.COURT
    cross = g.high(g.low(*(seg(x,a,b) for a,b in B.PAINT_X)),g.sub(y,side))
    long = g.high(g.low(*(seg(y,a,b) for a,b in B.PAINT_Y)),g.sub(x,end))
    centre = g.high(g.sub(y,w),g.sub(B.SHORT,x),g.sub(x,end))
    field = g.low(cross,long,centre)
    # Speed check squares at the right singles line, seen from each end.
    ticks = g.high(g.low(*(seg(x,end-d-B.STRIPE,end-d) for d in (.530,.950))),
                   seg(y,B.PAINT_Y[0][0]-B.STRIPE,B.PAINT_Y[0][0]),
                   g.mul(-1,g.mul(g.x,g.y)))
    return green,field,arc,ticks


class Plate:
    """Locally rasterise paths on a metre grid. A channel is a cause of
    wear, indexed independently of lighting and albedo. Packed on the mesh side of the
    floor shader so individual passes and their edges can still be adjusted.
    """
    def __init__(self, name, centre, span, resolution):
        self.name = name
        self.cx,self.cy = centre
        w,h = span
        self.nx,self.ny = resolution
        self.dx,self.dy = w/self.nx,h/self.ny
        self.scale = (1/w,1/h,1)
        self.offset = (.5-self.cx/w,.5-self.cy/h,0)
        self.xmin,self.ymin = self.cx-w/2,self.cy-h/2
        self.levels = np.zeros((self.ny,self.nx,4), dtype=np.float32)

    def mark(self,ch,x,y,rx,ry,deg,amount=.5,shape=1.,mode='high',bend=0.,cut=0.):
        """Tapered buff, with optional bend across width in local metres."""
        a = radians(deg)
        c,s = cos(a),sin(a)
        bx = abs(c)*rx+abs(s)*(ry+abs(bend))
        by = abs(s)*rx+abs(c)*(ry+abs(bend))
        x0,x1 = max(0,int((x-self.xmin-bx)/self.dx)),min(self.nx,int((x-self.xmin+bx)/self.dx)+1)
        y0,y1 = max(0,int((y-self.ymin-by)/self.dy)),min(self.ny,int((y-self.ymin+by)/self.dy)+1)
        if x1<=x0 or y1<=y0: return
        u = (np.arange(x0,x1,dtype='f')+.5)*self.dx+(self.xmin-x)
        v = ((np.arange(y0,y1,dtype='f')+.5)*self.dy+(self.ymin-y))[:,None]
        along = (u*c+v*s)/rx
        across = (v*c-u*s-bend*along**2)/ry
        dab = np.clip(1.-along**2-across**2,0.,1.)
        if shape!=1.: dab **= shape
        if cut: dab = np.minimum(dab,(1.-dab)*cut)
        slot = self.levels[y0:y1,x0:x1,ch]
        if mode=='sum': slot += dab*amount
        elif mode=='wipe': slot *= 1.-dab*amount
        else: np.maximum(slot,dab*amount,out=slot)

    def read(self,g,jitter=None):
        image = bpy.data.images.new(PREFIX+self.name,width=self.nx,height=self.ny,
                                    alpha=False,float_buffer=False,is_data=True)
        image.colorspace_settings.name = 'Non-Color'
        image.alpha_mode = 'NONE'
        self.levels[:,:,3]=1.
        np.clip(self.levels,0.,1.,out=self.levels)
        image.pixels.foreach_set(self.levels.reshape(-1))
        image.update()
        image.pack()
        p = g.vec('MULTIPLY_ADD',g.p if jitter is None else jitter,self.scale,self.offset)
        return g.xyz(g.sample(image,p,self.name,False))


def sole(actor,side,frame):
    # Refer to a planted step on the shared clock. The marks are from
    # years of points in the same lanes.
    rows=B.STEPS[actor,side]
    return [r[2:5] for r in rows if r[1]<=frame][-1]


def stances(p):
    """Full reach buffs in broken arcs, leaving islands at ready position."""
    rng=Random(SEED_TRAFFIC)
    actors=((-1,B.RED),(1,B.TEAL))
    for sign,actor in actors[:N_STANCES]:
        _,a,b,*_ = B.ROOTS[actor][0]
        cx,cy = a-.02*sign,.39*b
        # More travel toward the net and across the forehand.
        for i in range(78):
            t = radians(35+4.12*i)+(0 if sign<0 else pi)
            reach = 1+.18*sin(3*t+.54)+.08*sin(7*t+.9)
            x = cx + .84*reach*cos(t)
            y = cy + (1.01 if sign<0 else 1.13)*reach*sin(t)
            w = .64 + .29*sin(3*t+sign*1.48)+.15*cos(5*t)
            p.mark(0,x,y,.64,.53,t*180/pi,.042*w,1.7,mode='sum')
            for j in range(5):
                dx,dy=rng.gauss(0,.19),rng.gauss(0,.155)
                p.mark(0,x+dx,y+dy,rng.uniform(.065,.325),rng.uniform(.024,.12),
                       rng.uniform(-40,40)-sign*25,.117*w,mode='sum')
        # Older deep drag, compacted near short service.
        p.mark(0,cx-sign*1.04,cy-.18,.59,.46,16*sign,.18,mode='sum')
        # Interrupted crescents left where pad edges scrubbed the finish
        # sideways. Leave short splinters of paint inside the barer patches.
        turns=Random(SEED_TRAFFIC+331+sign)
        for i in range(71):
            a=turns.uniform(-pi,pi)
            u=cx+turns.gauss(.88,.16)*cos(a)
            v=cy+turns.gauss(1.,.22)*sin(a)
            t=turns.uniform(-81,78)
            L=turns.uniform(.053,.19)
            bend=turns.uniform(-.24,.27)*L
            keep=turns.random()<.55
            mode='wipe' if keep else 'sum'
            for j in range(turns.randrange(3,10)):
                x=u+turns.gauss(0.,.018)
                y=v+turns.gauss(0.,.02)
                p.mark(0,x,y,L*turns.uniform(.54,1.1),turns.uniform(.003,.021),
                       t+turns.gauss(0.,2.3),turns.uniform(.15,.47) if keep else turns.uniform(.06,.20),
                       .61,mode=mode,bend=bend)
        for side in ('R','L'):
            for _,f,x,y,yaw,_ in B.STEPS[actor,side]:
                if 0.68<abs(x)<1.37 and actor==B.TEAL: continue
                factor=1.35 if f in (B.TOUCHDOWN,B.BRAKE,B.TOUCH2,294,304) else 1.
                p.mark(0,x,y,.39,.19,yaw,.074*factor,mode='sum')
                p.mark(0,x+.09*cos(radians(yaw)),y+.09*sin(radians(yaw)),.175,.128,
                       yaw,.12*factor,mode='sum')


def lunge_scars(p):
    rng=Random(SEED_TRAFFIC+2)
    scars=((-2.14,-.55,13,.81),(-3.39,-1.18,33,.49),(3.26,-.56,-36,.56),(1.92,.25,2,.75))
    for x,y,w,L in scars[:N_LUNGES]:
        age=.56 if abs(x-1.92)<.01 else .88
        p.mark(0,x,y,.62*L,.126,w,.23*age,mode='sum')
        for i in range(25):
            d=rng.gauss(0,.043)
            a=radians(w)
            dx=rng.uniform(-.135,.135)
            p.mark(0,x+dx*cos(a)-d*sin(a),y+dx*sin(a)+d*cos(a),
                   rng.uniform(.081,.45)*L,rng.uniform(.0035,.022),w+rng.gauss(0,1.5),
                   rng.uniform(.08,.39)*age,.59,mode='sum',bend=rng.gauss(0,.003))


def heel_pivots(p):
    # A pivot grinds concentric fragments at one edge of the rubber pad.
    rng=Random(SEED_TRAFFIC+4)
    anchors=((B.RED,'R',1),(B.RED,'L',177),(B.RED,'R',294),
             (B.RED,'R',B.TOUCHDOWN),(B.RED,'L',B.TOUCH2),
             (B.TEAL,'L',165),(B.TEAL,'R',224),(B.TEAL,'R',236),(B.TEAL,'R',B.SPLIT))
    for actor,side,frame in anchors[:N_PIVOTS]:
        x,y,t=sole(actor,side,frame)
        a=radians(t)
        x-=.092*cos(a)
        y-=.092*sin(a)
        sense=1 if side=='L' else -1
        t+=rng.uniform(-30,30)
        for j in range(13):
            d=.096+rng.uniform(-.027,.028)
            for k in range(rng.randint(2,6)):
                s=t+sense*rng.uniform(91,211)
                r=radians(s)
                w=rng.uniform(.014,.043)
                p.mark(1,x+d*cos(r),y+d*sin(r),w,rng.uniform(.0027,.009),s+90,
                       rng.uniform(.24,.71),.7,bend=.5*w*w/d)
        p.mark(2,x,y,.16,.134,t,.34,mode='sum')


def skid_clusters(p):
    rng=Random(SEED_TRAFFIC+5)
    lane = sole(B.TEAL,'L',B.BRAKE)
    skid = sole(B.TEAL,'L',B.SLIDE_END)
    clusters = [(-3.41,-.65,13,.25),(-2.66,-.369,-33,.295),(-1.39,-.398,25,.243),
                (3.379,.962,156,.393),((lane[0]+skid[0])/2,(lane[1]+skid[1])/2,2,.37)]
    for x,y,t,L in clusters[:N_SKIDS]:
        for j in range(3):
            dx=rng.uniform(-.054,.054)
            dy=rng.uniform(-.046,.046)
            for k in range(8):
                v=dy+rng.gauss(0,.005)
                u=dx+rng.uniform(-.032,.032)
                a=radians(t)
                p.mark(1,x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),
                       L*rng.uniform(.14,.51),rng.uniform(.0024,.0067),
                       t+rng.gauss(0,.83),rng.uniform(.28,.83),.48,bend=.0028)


def old_lines(p):
    rng=Random(SEED_TRAFFIC+7)
    # Dicing at taped edges in running lanes and the hard turn by the posts.
    chips = ((-4.26,-3.05,0),(-2.72,-2.55,0),(-3.39,-2.59,0),(-.13,-3.01,0),
             (2.58,-2.59,0),(1.19,-3.01,0),(-3.10,.02,0),(-2.36,-.02,0),
             (-1.98,-.93,90),(-2.02,1.721,90),(-2.02,-.394,90),
             (2.02,.167,90),(1.98,-1.04,90),(2.02,.59,90),
             (2.95,-.02,0),(4.28,.02,0),(4.72,2.59,0))
    for x,y,t in chips[:N_CHIPS]:
        a=radians(t)
        for j in range(15):
            v=rng.gauss(0,.009)
            u=rng.gauss(0,.041)
            p.mark(0,x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),
                   rng.uniform(.007,.045),rng.uniform(.004,.019),t+rng.gauss(0,15),
                   rng.uniform(.39,.89),.51)
    # Dragged equipment cutting lengthwise through the near sideline.
    for j in range(24):
        p.mark(0,-1.66+rng.gauss(0,.17),-2.573+rng.gauss(0,.004),
               rng.uniform(.045,.247),rng.uniform(.002,.008),.6,
               rng.uniform(.34,.85),.57)


def dull_islands(p):
    rng=Random(SEED_TRAFFIC+9)
    islands=((-1.126,-1.53,-31),(-4.68,.92,69),(3.04,-1.628,-21))
    for x,y,a in islands[:N_DULL]:
        p.mark(2,x,y,.8,.61,a,.24,mode='sum')
        for j in range(44):
            p.mark(2,x+rng.gauss(0,.27),y+rng.gauss(0,.18),rng.uniform(.1,.51),rng.uniform(.035,.17),
                   a+rng.gauss(0,17),rng.uniform(.079,.246),mode='sum')


def impact_dents(p):
    impacts=(('R',294),('R',B.TOUCHDOWN),('L',524),('L',B.TOUCH2))
    for side,frame in impacts[:N_DENTS]:
        x,y,yaw=sole(B.RED,side,frame)
        a=radians(yaw)
        x-=.124*cos(a)
        y-=.124*sin(a)
        p.mark(2,x,y,.042,.066,yaw,.94,.76)
        p.mark(1,x,y,.038,.054,yaw,.51,.73,cut=2.3)
        p.mark(0,x+.006,y,.035,.054,yaw,.65,.78)


def oil(g):
    """Three old gear-oil freckles and the faint nap of a wiping rag.
    Packed locally so the thin rims don't dissolve into the traffic map.
    """
    cx,cy=-3.838,-1.474
    p=Plate('Gear oil • wick, edge, wipe',(cx,-1.445),(.224,.524),(448,1024))
    rng=Random(SEED_TRAFFIC+57)
    drops=((-3.839,-1.548,.021),(-3.815,-1.49,.012),(-3.861,-1.402,.014))
    for x,y,r in drops[:N_OIL]:
        p.mark(0,x,y,r*1.27,r*1.47,-22,.73,.41)
        p.mark(0,x,y,r*.92,r*1.06,-22,.931,.21)
        p.mark(1,x,y,r,r*1.09,-22,.87,.37,cut=3.31)
        p.mark(1,x,y,r*.887,r,-22,.88,.31,mode='wipe')
        # Oil follows the fibres farther along the board than across it.
        for _ in range(47):
            d=rng.uniform(-r,r)
            v=rng.uniform(-r,r)
            p.mark(0,x+d,y+v,rng.uniform(.0004,.0023),r*rng.uniform(.47,1.58),
                   rng.gauss(0,4.6),rng.uniform(.11,.61),.47)
        for _ in range(19):
            a=rng.uniform(-pi,pi)
            p.mark(1,x+r*.89*cos(a),y+r*.99*sin(a),rng.uniform(.0008,.0027),
                   rng.uniform(.0004,.0012),a*180/pi+90,rng.uniform(.25,.57),.48)
    seam=PHASE+(board_number(drops[-1][0])-.5)*B.BOARD
    p.mark(0,seam,drops[-1][1],.0047,.072,-.82,.55,.74)
    for i in range(33):
        # Across the first two spots. The last has bled into a joint.
        x=rng.gauss(cx+.007,.013)
        w=rng.uniform(.00041,.0024)
        for j in (0,1):
            p.mark(j,x,cy,rng.uniform(.111,.163),w,88,rng.uniform(.36,.91),
                   .85,mode='wipe',bend=-.011)
        p.mark(2,x-.006,cy+.025,rng.uniform(.131,.215),w,88,rng.uniform(.13,.59),
               .67,bend=-.021)
    return p.read(g)


def broken_scuffs(p,seed):
    # Scuffs are swept paths with a pressure falloff and a few side
    # streaks. They point across the wood grain.
    rng=Random(seed)
    steps=[row for key in B.STEPS for row in B.STEPS[key]]
    save=B.CONTACTS[B.PICKUP]
    for i in range(N_BRAKES):
        if rng.random()<.48:
            step=rng.choice(steps)
            x,y=rng.gauss(step[2],.47),rng.gauss(step[3],.71)
            a=step[4]+rng.gauss(0,41)
        else:
            x,y=rng.uniform(-5.,5.),rng.uniform(-2.96,3.)
            a=rng.uniform(0,180)
        r=rng.uniform(.065,.285)
        a+=12.
        wide=rng.choice((True,False,False))
        proximity=min(hypot(x-B.DROP[0],y-B.DROP[1]),hypot(x-save[0],y-save[1]))
        if proximity < .30+r: continue
        if abs(x)<.23 and rng.random()<.73: continue
        w=rng.uniform(.004,.018) if wide else rng.uniform(.0014,.0058)
        pressure=rng.uniform(.17,.77)
        arc=rng.gauss(0,.062)*r
        p.mark(0,x,y,r,w,a,pressure,.84,bend=arc)
        for k in range(rng.randrange(2,5)):
            u,v=rng.uniform(-r*.18,r*.18),rng.gauss(0,.011)
            t=radians(a)
            p.mark(0,x+u*cos(t)-v*sin(t),y+u*sin(t)+v*cos(t),
                   r*rng.uniform(.49,1.03),rng.uniform(.0015,.0048),a+rng.gauss(0,1.26),
                   pressure*rng.uniform(.45,1.),.75,bend=arc*rng.uniform(.3,1.))


def heel_fans(p,seed):
    rng=Random(seed)
    for i in range(N_TREADS):
        x=rng.choice((-1,1))*rng.triangular(.44,4.75,3.1)
        y=rng.gauss(.2,.957)
        if abs(y)>2.50: continue
        r=rng.uniform(.064,.138)
        a=rng.uniform(-180,180)
        angle=rng.uniform(24,130)
        for j in range(rng.randrange(5,18)):
            d=r+rng.gauss(0,.011)
            s=a+rng.uniform(-angle,angle)
            t=radians(s)
            w=rng.uniform(.009,.041)
            p.mark(1,x+d*cos(t),y+d*sin(t),w,rng.uniform(.0015,.006),s+90,
                   rng.uniform(.11,.42),.6,bend=.5*w*w/d)


def crosscuts(p):
    """Interlocked clusters of narrow curved sole scuffs. A dragged sole
    frosts the topcoat. Only the jammed inside corner leaves black rubber.
    Long scuffs break into thin ribs in the direction of the slide.
    """
    rng=Random(SEED_TRAFFIC+718)
    rescue=B.CONTACTS[B.PICKUP]
    groups=((-1.16,-.66,9),(-.83,.28,4),(-1.62,-1.93,7),(-.27,-1.47,3),
            (-2.49,.32,10),(-2.27,-.874,8),(-2.84,-1.59,12),(-3.51,-1.16,10),
            (-4.63,.048,8),(-4.07,.934,9),(-3.35,.86,4),(-3.91,-.578,7),
            (-5.51,-1.2,4),(-3.47,-2.14,5),(1.69,.095,5),(1.65,-1.3,6),
            (2.9,.522,6),(.75,1.31,6),(.37,-.69,4),(1.3,1.93,6),(2.18,-.65,10),
            (3.48,1.69,5),(3.32,-1.17,11),(3.81,.06,9),(2.47,1.35,12),
            (4.13,-.39,6),(4.6,.322,8),(5.4,-.94,5))
    for cx,cy,n in groups:
        for j in range(n):
            x,y=rng.gauss(cx,.166),rng.gauss(cy,.143)
            angle=rng.uniform(-79,93)
            a=radians(angle)
            L=rng.triangular(.058,.28,.131)
            if hypot(x-rescue[0],y-rescue[1])<.27+L or hypot(x-B.DROP[0],y-B.DROP[1])<.36+L:
                continue
            bend=rng.triangular(-.34,.34,0)*L
            power=rng.uniform(.34,.96)
            width=rng.triangular(.00175,.012,.004)
            # A feathered outside border and a much narrower cutting edge.
            p.mark(0,x,y,L,width*1.83,angle,power*.29,1.51,bend=bend)
            p.mark(0,x,y,L,width*.67,angle,power,.47,bend=bend)
            for k in range(rng.randrange(1,6)):
                offset=rng.gauss(0,width*1.69)
                length=L*rng.uniform(.58,1.04)
                f=rng.uniform(-.12,.12)
                u=x+cos(a)*f*L-sin(a)*offset
                v=y+sin(a)*f*L+cos(a)*offset
                p.mark(0,u,v,length,rng.uniform(.00165,.00461),
                       angle+math.degrees(2.*bend*f/L)+rng.gauss(0,.65),
                       power*rng.uniform(.33,.93),.71,bend=bend*(length/L)**2)
            if rng.random()<.17:
                s=rng.choice((-1,1))
                t=angle+rng.gauss(0,8)
                p.mark(1,x-s*sin(a)*.022,y+s*cos(a)*.022,L*.68,
                       rng.uniform(.005,.016),t,power,.46,bend=.52*bend)


def flecked_seams(p,seed):
    # A small burr can lift paint right back to the primer. Long direction
    # follows a course. Concentrate along the lines where a second coat chips.
    rng=Random(seed)
    for i in range(N_NICKS):
        x=PHASE+(rng.randrange(-55,56)+.5)*B.BOARD
        y=rng.uniform(-3.05,3.05)
        if i%3==0: y=rng.choice((-1,1))*rng.choice(B.PAINT_Y)[0]+rng.gauss(0,.021)
        if hypot(x-B.DROP[0],y-B.DROP[1])<.19: continue
        if i%4==1 and abs(x)>B.SHORT: y=rng.gauss(0,.03)
        d=rng.choice((-1.,1.))
        size=rng.triangular(.004,.025,.008)
        for j in range(rng.randint(3,9)):
            v=y+rng.gauss(0,size)
            u=x+d*rng.uniform(-.0007,.0041)
            p.mark(2,u,v,rng.uniform(.0015,.006),rng.uniform(.0025,size),
                   rng.gauss(0,10.),rng.uniform(.25,.79),.69)


def overpaint(g):
    p=Plate('Fine wear • scuff, pivot trace, nick',(0.,0.),(10.8,6.48),(4096,2458))
    broken_scuffs(p,SEED_TRAFFIC+25)
    heel_fans(p,SEED_TRAFFIC+26)
    crosscuts(p)
    flecked_seams(p,SEED_TRAFFIC+27)
    return p.read(g)


def post_wear(p):
    """A little iron leaching and rubbed paint at the seat of each post.
    The post, base, fasteners and their actual contact shadows are NET's.
    """
    rng=Random(SEED_MARGIN+32)
    for s in (-1,1):
        y=s*B.POST_Y
        for i in range(61):
            a=rng.uniform(0,2*pi)
            r=rng.uniform(.089,.119)
            u,v=r*cos(a),r*sin(a)
            p.mark(0,u,y+v,.028,.013,90+a*180/pi,rng.uniform(.18,.77),.77)
            p.mark(1,u,y+v,.018,.009,90+a*180/pi,rng.uniform(.19,.59),.52)
            p.mark(2,u,y+v,.052,.031,90+a*180/pi,rng.uniform(.14,.62),.91)
        for i in range(6):
            a=rng.uniform(.14,2.93)
            d=rng.uniform(.064,.136)
            p.mark(0,d*cos(a),y+s*d*sin(a),.023,.122,rng.gauss(0,4),.33)
        # A scar where the heavy plate was dragged into place.
        for k in range(12):
            x=s*.083+rng.gauss(0,.028)
            p.mark(0,x,y+s*.12,rng.uniform(.046,.14),rng.uniform(.002,.007),
                   52+3*sin(k),rng.uniform(.31,.67),.49)


def lift_tape(p,dx,dy):
    """Dulls the line a few mm back from board edges. Only the upper
    coat lifts for most of these marks. The undercoat is still green.
    """
    rng=Random(SEED_TRAFFIC+11)
    y=-B.PAINT_Y[0][0]
    x=PHASE+(board_number(dx)-.5)*B.BOARD
    for j in range(-6,7):
        u=x+j*B.BOARD
        d=rng.choice((1,-1))
        v=y-rng.uniform(.007,.034)
        for _ in range(rng.randrange(13,28)):
            a=rng.gauss(.003,.0023)
            b=rng.gauss(v,.011)
            if b>y+.003 or b<y-B.STRIPE-.004: continue
            p.mark(2,u+a*d,b,rng.uniform(.0006,.0024),rng.uniform(.00086,.0051),
                   rng.gauss(0,12),rng.uniform(.41,.85),.35)
    for _ in range(39):
        u=dx+rng.uniform(-.612,.612)
        v=y-rng.choice((B.STRIPE,0.))
        for j in range(rng.randrange(6,21)):
            a=rng.gauss(0,.0087)
            b=rng.gauss(0,.0021)
            p.mark(2,u+a,v+b,rng.uniform(.00086,.003),rng.uniform(.00034,.0028),
                   rng.gauss(0,17),rng.uniform(.36,.87),.39)
    # Traces of the brush in the direction of the stripe.
    for _ in range(21):
        u=dx+rng.uniform(-.53,.53)
        v=y-rng.uniform(.003,.037)
        p.mark(2,u,v,rng.uniform(.008,.064),rng.uniform(.00035,.0011),
               rng.gauss(0,.8),rng.uniform(.104,.32),.53)


def rubber_trace(g):
    """Toe buffs dust off the finish before the divided heel deposits gum.
    Sample the actual contact path in *story* seconds, never the cut index.
    Both pads travel 351 mm. The camera looks well across the heel path.
    """
    start,finish=map(B.T,B.SKID)
    sole_length=B.BOOT_SIZE[B.TEAL][0]
    def heel(t):
        co,q=B.foot(B.TEAL,'L',min(finish,max(start,t)))
        return co+q@B.X*(-sole_length*.36)
    a,b=heel(start),heel(finish)
    # The boot retains its planted 187-degree yaw throughout the slide.
    front=B.foot(B.TEAL,'L',start)[1]@B.X*(sole_length*.676)
    cx,cy=(a.x+b.x)/2,(a.y+b.y)/2
    length=hypot(b.x-a.x,b.y-a.y)
    angle=math.degrees(math.atan2(a.y-b.y,a.x-b.x))
    p=Plate('Heel • skip, wipe and edge',(cx+front.x*.5,cy),(.66,.215),(1152,320))
    rng=Random(SEED_TRAFFIC+84)
    # The heel lugs are divided by a central channel. Narrow lines of
    # embedded grime cut through the larger, softer wipe from each block.
    for d in (-.042,-.029,-.015,.009,.032,.045):
        y=cy+d
        r=rng.uniform(.0072,.014)
        p.mark(0,cx,y,length*.499,r,angle,rng.uniform(.48,.85),.49)
        for _ in range(18):
            dx=rng.gauss(0,.054)
            dx=max(-length*.3,min(dx,length*.3))
            k=rng.uniform(.03,.13)
            p.mark(0,cx+dx,y+rng.gauss(0,.0038)+dx*.034,
                   min(k,length*.5-abs(dx)),rng.uniform(.00061,.0033),
                   angle+rng.gauss(0,.24),rng.uniform(.49,.98),.42)
    for s in (-1,1):
        for i in range(9):
            offset=s*rng.uniform(.014,.043)
            p.mark(1,cx+front.x,cy+front.y+offset,.49*length,rng.uniform(.004,.016),
                   angle+rng.gauss(0.,.31),rng.uniform(.56,1.),.475)
    for i in range(29):
        dx=rng.uniform(-.13,.13)
        p.mark(1,cx+front.x+dx,cy+front.y+rng.uniform(-.04,.04)+dx*.034,
               min(.078,length*.49-abs(dx)),rng.uniform(.00075,.0031),
               angle+rng.gauss(0.,.42),rng.uniform(.11,.58),.41,mode='wipe')
    for i in range(17):
        dx=rng.uniform(-.12,.12)
        p.mark(2,cx+dx,cy+rng.gauss(-.049,.003)+dx*.034,min(length*.5-abs(dx),.094),
               rng.uniform(.0008,.0035),angle+rng.gauss(0.,.54),rng.uniform(.46,1.),.47)
    black,polish,edge=p.read(g)
    # The reveal stays under the heel. The mark is already set for the salute.
    v=g.node('Value','Sliding heel • X in metres')
    v.name=PREFIX+'Heel track'
    x=v.outputs[0]
    x.default_value=heel(B.now(1)).x
    if B.now(0)<finish and B.now(B.N+1)>start:
        for f,t in B.frames():
            if start<=t<=finish:
                x.default_value=heel(t).x
                x.keyframe_insert(data_path='default_value',frame=f)
        B.linear(g.tree)
        g.tree.animation_data.action.name=PREFIX+'Rubber • left heel'
    distance=g.sub(g.x,x)
    passed=g.mad(distance,148.,0.,True)
    toe=g.mad(distance,116.,-116.*front.x,True)
    return g.mul(passed,black),g.mul(toe,polish),g.mul(passed,edge)


def skirt_wear(p):
    """The flexing lip of court paint outside the taped lines. A little
    dust gathers through the week where the push broom turns round.
    """
    rng=Random(SEED_MARGIN+6)
    x0,x1,y0,y1=B.GREEN
    for j,v in enumerate((y0,y1,x0,x1)):
        a,b=(x0,x1) if j<2 else (y0,y1)
        for i in range(round((b-a)*3.15)):
            center=rng.uniform(a+.19,b-.19)
            along=0 if j<2 else 90
            width=rng.uniform(.061,.268)
            n=rng.randint(6,18)
            for _ in range(n):
                w=rng.gauss(center,width*.42)
                u=rng.gauss(v,.019)
                x,y=(w,u) if j<2 else (u,w)
                p.mark(0,x,y,rng.uniform(.006,.041),rng.uniform(.003,.017),
                       along+rng.gauss(0,15),rng.uniform(.27,.79),rng.uniform(.45,1.3))
                p.mark(2,x,y,width*.71,rng.uniform(.012,.084),
                       along+rng.gauss(0,14),rng.uniform(.12,.41),.761)
        # Long broom strokes run parallel to, then across, the edge.
        for _ in range(round((b-a)*2.35)):
            w=rng.uniform(a+.08,b-.08)
            u=v+(-1)**(j+1)*rng.uniform(.011,.32)
            x,y=(w,u) if j<2 else (u,w)
            p.mark(2,x,y,rng.uniform(.12,.63),rng.uniform(.017,.072),
                   along+rng.gauss(0,10),rng.uniform(.15,.49),1.49,bend=rng.uniform(-.031,.031))


def traffic(g):
    p = Plate('Traffic • exposure, rubber, dry varnish',(0,.25),(16,9),(4096,2304))
    stances(p)
    lunge_scars(p)
    heel_pivots(p)
    skid_clusters(p)
    old_lines(p)
    dull_islands(p)
    impact_dents(p)
    post_wear(p)
    skirt_wear(p)
    return p.read(g)


def plug_centres():
    """Tight timber buttons over repair screws, two on each batten."""
    rng=Random(SEED_MARGIN+23)
    cx=PHASE+B.BOARD*board_number(REPLACED[1][0])
    for i in range(N_PLUGS):
        x=cx+(-1)**i*.029+rng.uniform(-.002,.002)
        y=BATTEN_REF+BATTEN_PITCH*(i//2-2)+rng.uniform(-.003,.003)
        r=rng.uniform(.002,.003)
        yield x,y,r


def score_and_plug(g):
    """Sub-millimetre insert for the metre of varnish around the drop."""
    dx,dy,_=B.DROP
    p=Plate('Insert • score, plugs, compression',(dx,dy),(1.28,1.5),(2560,2048))
    lift_tape(p,dx,dy)
    # One old cross-grain stroke and a family of finer ones following it.
    scores = ((.131,-.109,14,.129,.00116,.006),(.146,-.113,14,.114,.00056,.006),
              (-.165,.046,71,.087,.00076,-.004),(.061,.107,85,.144,.00067,.001),
              (.069,.126,84,.066,.00059,-.001),(-.112,-.091,151,.121,.00076,-.004))
    # Broken pressure where the paired scratches tail off. A continuous
    # bright stroke here made a false tangent to the cork at first contact.
    for i,(x,y,a,r,w,curve) in enumerate(scores[:N_SCORES]):
        power=(.96,.84,.93,.74,.56,.95)[i]
        p.mark(0,dx+x,dy+y,r,w,a,power,.49,bend=curve)
        if i in (3,4):
            for f,lift in ((.445,.72),(.27,.39),(-.19,.61)):
                u,v=f*r,curve*f*f
                t=radians(a)
                p.mark(0,dx+x+u*cos(t)-v*sin(t),dy+y+u*sin(t)+v*cos(t),
                       r*.114,w*3.,a,lift,.68,mode='wipe')
    for x,y,r in plug_centres():
        p.mark(1,x,y,r,r,0,1.,.091)
        p.mark(2,x,y,r*1.4,r*1.4,0,1.,.31,cut=3.8)
    return p.read(g)


def close_wear(g):
    """The last metre on RED's side. Three types of trace at 0.25 mm
    across the grain: opened paint, dirt in checks, rubbed varnish.
    They run to the actual cut edges. Nothing loose on the playing area.
    """
    dx,dy,_=B.DROP
    p=Plate('Alleys • chips, dark checks, burnishing',(dx+.061,dy),
            (.64,1.22),(2560,2048))
    rng=Random(SEED_EDGES+83)
    # Three splintered seams. Some ends have trapped black wax. The
    # other ends have opened recently and show the pale core of the stave.
    for jnt,(x,s,y,L,d) in enumerate(losses()):
        r=x+s*.0012
        aged=jnt in (0,2,3,5,7,9,10,12)
        p.mark(1,r,y,d*(3.15 if aged else 2.14),L*1.59,0,.94,.56)
        p.mark(0,r,y,d*1.31,L*1.12,0,.22 if aged else .86,.38)
        for j in range(49):
            v=rng.gauss(0.,L*.76)
            u=r+s*abs(rng.gauss(.83,.91))*d
            c=int(j%4==1)
            p.mark(c,u,y+v,rng.uniform(.00022,.00138),rng.uniform(.001,L*.74),
                   rng.gauss(0.,2.6),rng.uniform(.39,1.)*(.62 if aged and c==0 else 1.),rng.uniform(.19,.71))
    # Fibres tear parallel to the cut. The break in the paint is wider
    # at the end which took the knock. Stagger the tips along each edge.
    splints=Random(SEED_EDGES+709)
    centre_joint=PHASE+B.BOARD*(board_number(dx)-.5)
    for k,v,sign,span,tint in ((-1,46,1,8.2,.67),(0,151,-1,5.8,.75),
                               (0,-242,-1,6.3,.46),(1,-174,1,4.1,.61)):
        for j in range(45):
            a=splints.uniform(0,1.)
            x=centre_joint+k*B.BOARD+sign*(1.47+a*span)*.001
            y=dy+(v+sign*(a*20+splints.gauss(0,4.2)))*.001
            w=splints.uniform(.00021,.00102)
            L=splints.uniform(.005,.029)*(1.-.72*a)
            ang=splints.gauss(1.9,2.9)
            p.mark(1,x+sign*w*.8,y-.001,w*1.63,L*1.37,ang,.95,.25)
            p.mark(0,x,y,w,L,ang,tint*splints.uniform(.3,1.),.18)
    # Friction leaves polished dark threads beside areas of whitening.
    # The ends skip when the heel lifts. Keep clear of the little shadow.
    for u,v,a,Lmm,b in ((-133,-68,35,47,8),(-100,-151,-29,36,-4),
                         (-105,123,27,37,9),(80,-36,-18,57,-13)):
        t=radians(a)
        for j in range(14):
            ofs=splints.gauss(0.,4.9)
            r=splints.uniform(.36,.94)
            h=splints.uniform(r-1.,1.-r)
            x=dx+(u+Lmm*h*cos(t)-ofs*sin(t))*.001
            y=dy+(v+Lmm*h*sin(t)+ofs*cos(t))*.001
            angle=a+math.degrees(2*b*h/Lmm)+splints.gauss(.0,1.1)
            p.mark(1,x,y,r*Lmm*.001,splints.uniform(.00022,.00091),
                   angle,splints.uniform(.27,.8),.64,bend=r*r*b*.001)
    # Broken, shallow checks parallel to the wood, and old tiny pinholes
    # that retain the oil-darkened wax even after a new coat.
    for k in range(-2,5):
        x0=PHASE+B.BOARD*(board_number(dx)+k-.5)
        for i in range(31):
            s=rng.choice((-1.,1.))
            x=x0+s*rng.triangular(.0008,.017,.001)
            y=dy+rng.uniform(-.552,.552)
            r=rng.uniform(.004,.031)
            power=rng.uniform(.3,.83)
            p.mark(1,x,y,rng.uniform(.00019,.00076),r,rng.gauss(0,1.6),power,.63)
            if i%3==0:
                p.mark(0,x+s*.00065,y-.003,.00042,.65*r,0,power*.87,.33)
        for i in range(44):
            x,y=x0+rng.uniform(.005,.089),dy+rng.uniform(-.48,.549)
            r=rng.triangular(.00031,.00182,.00051)
            p.mark(1,x,y,r,r*rng.uniform(.91,2.28),rng.uniform(-20,20),rng.uniform(.44,1.),.38)
            if i%5==0:
                for j in range(7):
                    p.mark(rng.choice((0,1,1)),x+rng.gauss(0,.0018),y+rng.gauss(0,.004),
                           r*.55,r*rng.uniform(.81,3.42),rng.uniform(-11,11),rng.uniform(.28,.85),.4)
    # Lamellae left by the last sanding. Streaks of old brown polish in
    # a few narrow channels. Thin bright fibres at the opposite rim;
    # each line skips sections as it runs into harder grain.
    grain=Random(SEED_EDGES+181)
    for j in range(184):
        x=dx+grain.uniform(-.224,.323)
        y=dy+grain.uniform(-.503,.493)
        L=grain.uniform(.011,.092)
        a=grain.gauss(.0,2.02)
        m=grain.triangular(.13,.89,.24)
        gap=grain.uniform(.0006,.0029)
        for k in range(grain.randint(2,7)):
            w=grain.uniform(.00022,.0009)
            xp=x+gap*k
            r=grain.uniform(.41,1.)*L
            c=grain.choice((1,1,2))
            yp=y+grain.gauss(0,.008)
            p.mark(c,xp,yp,w,r,a,m,.68)
            if k%2: p.mark(2,xp+.00068,yp,w*.81,r*.87,a,m*.51,.48)
            for _ in range(grain.randrange(1,4)):
                t=grain.uniform(-.9,.9)
                p.mark(c,xp-t*r*sin(radians(a)),yp+t*r,w*1.65,r*grain.uniform(.095,.43),
                       a,grain.uniform(.49,.97),.48,mode='wipe')
    # Tiny wedge-shaped pressure dents with the edges of their varnish
    # knocked off. Local groupings rather than a dust scatter on top.
    for u,v,rx,ry in ((-151,46,17,53),(-101,-152,21,36),(21,-88,33,15),
                      (128,74,24,65),(215,-318,110,61),(80,270,76,61),
                      (-39,-356,21,48),(110,-210,18,35)):
        for _ in range(grain.randrange(13,36)):
            x,y=dx+grain.gauss(u,rx)*.001,dy+grain.gauss(v,ry)*.001
            w=grain.triangular(.00031,.00161,.0006)
            r=w*grain.uniform(1.3,3.9)
            theta=grain.gauss(0,23)
            p.mark(1,x,y,w,r,theta,grain.uniform(.72,1.),.25)
            p.mark(0,x+w,y+.00052,.54*w,r*.93,theta,grain.uniform(.23,.89),.36)
    # Brushed abrasion, both old and recent. Short drag marks skip along
    # the arc as the load rolls off a boot. Distinct ribs in the tail.
    rubs=((-117,134,31,73,-11),(-137,-76,66,53,-6),(-93,-321,58,128,21),
          (-42,-214,28,94,8),(44,-56,-41,63,-10),(105,180,76,76,18),
          (238,-335,51,101,-5),(171,-149,-36,144,20),(31,362,66,104,9),
          (259,239,21,91,-19),(262,-42,30,76,4),(-101,268,-35,134,14))
    for idx,(u,v,theta,r,bend) in enumerate(rubs):
        x,y,L,b=dx+u*.001,dy+v*.001,r*.001,bend*.001
        a=radians(theta)
        scale=rng.uniform(.003,.014)
        p.mark(2,x,y,L,scale*2.,theta,.18,1.55,bend=b)
        for i in range(rng.randrange(11,33)):
            off=rng.gauss(.0,scale*.74)
            t=rng.uniform(-.68,.68)
            ell=L*rng.uniform(.21,.52)
            ex,ey=t*L,off+b*t*t
            cx,cy=x+cos(a)*ex-sin(a)*ey,y+sin(a)*ex+cos(a)*ey
            w=rng.triangular(.00021,.00128,.00041)
            angle=theta+math.degrees(2*b*t/L)+rng.gauss(0,1.4)
            p.mark(2,cx,cy,ell,w,angle,rng.uniform(.17,.98),.56,bend=b*(ell/L)**2)
            if i%6==2:
                c=0 if idx in (0,2,4,7,11) else 1
                p.mark(c,cx,cy,ell*.63,w*.76,angle,rng.uniform(.42,.82),.52,
                       bend=b*(ell*.63/L)**2)
    # Local failure of the old singles stripe, strongest at the catch
    # on its inside edge. Most of the line is still sound enamel.
    for i in range(26):
        x=dx+rng.uniform(-.206,.308)
        y=-rng.choice(B.PAINT_Y[0])
        for j in range(16):
            p.mark(rng.choice((0,1,1,2)),x+rng.gauss(0,.006),y+rng.gauss(0,.004),
                   rng.uniform(.00032,.0016),rng.uniform(.00071,.0034),
                   rng.gauss(0,23),rng.uniform(.32,.94),.42)
    # A few little hollows at the old tape line hold grime. Flakes
    # detach in angular bunches where the tape snagged a fibre.
    for u,side in ((-166,0),(-126,1),(-94,1),(-72,0),(-46,1),(32,0),(58,1)):
        x=dx+u*.001
        y=-B.PAINT_Y[0][side]
        radius=splints.uniform(.003,.009)
        for j in range(38):
            xx=x+splints.gauss(0.,radius)
            yy=y+splints.gauss(0.,radius*.69)
            p.mark(splints.choice((0,1,1,1,2)),xx,yy,splints.uniform(.00034,.0014),
                   splints.uniform(.001,.006),splints.gauss(0.,19.),splints.uniform(.45,1.),.28)
    return p.read(g)


def raking(g,span):
    """Variation between and across staves. Millimetres to metres."""
    u,v,h = span
    from_side = g.sub(B.BOARD*.5,g.mag(u))
    from_end = g.sub(h,g.mag(v))
    dist = g.low(from_side,from_end)
    edge = g.mad(dist,-296.,1.06,True)
    # Two years of water collected round the exposed apron. Staining is
    # longest along the two courses by the ends, where water follows grain.
    water = g.mad(g.mag(g.x),6.,-6.*(B.XW-.24),True)
    deep = g.mul(water,g.mad(dist,-31.,1.37,True))
    # Crosscuts drink up the sealer. Let the little fibres go matte
    # faster than the lacquer on the uninterrupted long edge.
    butt = g.mad(from_end,-207.,1.137,True)
    return butt,edge,deep


def witness_line(g):
    # A previous masking at RED's short line, surviving as a thin grey-green step.
    ghost = g.mag(g.add(g.x,B.SHORT+B.STRIPE/2+.021))
    ghost = g.mad(ghost,-720.,.5+720*B.STRIPE*.5,True)
    return g.mul(ghost,g.mad(g.mag(g.add(g.y,.8)),-1.21,1.74,True))


def grain_and_wax(g,cut):
    """Independent lengths of timber and one buffed surface above them."""
    timber = g.sample(wood_scan(),cut,'Tight sawn grain')
    # This weathered scan runs crosswise. Break it into lengths along
    # each course with independent offsets, as if from different trees.
    u,v,_ = g.xyz(cut)
    n=g.node('CombineXYZ','Turn the timber upright')
    g.plug(n,0,g.mul(v,.76))
    g.plug(n,1,g.mul(u,1.07))
    pores = g.sample(photograph('acg_paintedwood008c','color'),n.outputs[0],'Open grain, pigment in pores')
    # The photographed bare/paint boundary is a mask for powdering and
    # fine splitting within the worn finish. No holes through the board.
    split=g.sample(photograph('wood_peeling_paint_weathered','opacity'),
                   g.vec('MULTIPLY',n.outputs[0],(2.23,2.31,1)),'Fractured film')
    checks=g.sub(1.,split)
    oxide = g.mad(pores,1.,-.304)
    patches = g.node('TexNoise','Old mop overlaps')
    g.plug(patches,'Vector',g.p)
    g.plug(patches,'Scale',.436)
    g.plug(patches,'Detail',2.9)
    off=g.vec('MULTIPLY_ADD',patches.outputs[1],(1.28,1.13,0.),g.p)
    speck = g.sample(photograph('acg_surfaceimperfections014','opacity'),
                     g.vec('MULTIPLY',off,(.55,.51,1)),'Fine dust caught in finish')
    granule=g.sub(speck,.284)
    streak = g.sample(photograph('acg_surfaceimperfections003','opacity'),
                      g.vec('MULTIPLY',cut,(2.45,1.05,1)),'Residue in long pores')
    wax=photograph('acg_surfaceimperfections008','opacity')
    overlaps = g.sample(wax,g.vec('MULTIPLY',off,(.95,.81,1)),'Lapped wax')
    # A second, oblique pass prevents a telltale repeated wipe pattern.
    turn=g.node('VectorRotate','Buff across the boards')
    turn.rotation_type='Z_AXIS'
    g.plug(turn,'Vector',g.p)
    g.plug(turn,'Angle',.82)
    swirls=g.sample(wax,g.vec('MULTIPLY',turn.outputs[0],(.469,.517,1)),'Buff marks')
    rub=g.mad(overlaps,.631,g.mul(swirls,.369))
    scratch = g.sample(photograph('acg_scratches005','opacity'),
                       g.vec('MULTIPLY',g.p,(.91,1.02,1)),'Cross grain')
    mottling = g.noise(g.p,3.6,3,'Oxidation')
    tooth = g.noise(g.p,179.,2,'Flakes')
    pore = g.noise(g.vec('MULTIPLY',cut,(1,.084,1)),585.,1.5,'Fibre')
    return timber,oxide,granule,streak,rub,scratch,mottling,tooth,pore,checks


def apron_wear(g):
    """Ground-in lime and the remains of the route from the doors to
    the two stands. No unattached bits of grit in the run-off.
    """
    rng=Random(SEED_MARGIN+139)
    y0=B.GREEN[3]
    y1=B.FAR
    p=Plate('Apron • powder, worn path, drag',(0.,(y0+y1)/2.),
            (20.,y1-y0+.02),(2304,1024))
    # Footing edges catch lime. Fine dust is worked into the wax below
    # the risers and disturbed in rounder patches farther across the wood.
    for x in B.PIERS:
        for _ in range(44):
            u=rng.gauss(x,.52)
            v=B.PLINTH_Y-abs(rng.gauss(.19,.47))
            p.mark(0,u,v,rng.uniform(.081,.64),rng.uniform(.052,.23),
                   rng.gauss(0.,34.),rng.uniform(.13,.46),1.21,mode='sum')
            p.mark(2,u,v,rng.uniform(.018,.15),rng.uniform(.011,.077),
                   rng.gauss(91.,11.),rng.uniform(.16,.55),.59)
    for lo,hi in B.BLEACHERS:
        for i in range(154):
            x=rng.uniform(lo-.33,hi+.33)
            y=rng.gauss(B.ROWS[0][0]-.62,.82)
            p.mark(0,x,y,rng.uniform(.123,.54),rng.uniform(.038,.25),
                   rng.gauss(5.,21.),rng.uniform(.09,.36),.841,mode='sum')
    # Scuffed routes fan left and right from the door and cross at the
    # foot of the stair. They break up in the direction of travel.
    x,y,_=B.DOOR
    for u,v in ((x+.217,y-.92),(B.STAIR_X,B.ROWS[0][0]-.46),(B.CRATES[0]-.63,B.CRATES[1]-.74)):
        p.mark(1,u,v,.718,.91,19,.551,1.2)
    for i in range(116):
        u=rng.uniform(-6.28,5.43)
        v=rng.gauss(7.53+.063*abs(u),.427)
        p.mark(1,u,v,rng.uniform(.318,1.11),rng.uniform(.089,.24),
               rng.gauss(-3.,13.),rng.uniform(.14,.48),1.46,mode='sum')
    for i in range(86):
        u=rng.gauss(x-.237,.493)
        v=rng.uniform(y-4.69,y)
        p.mark(1,u,v,rng.uniform(.242,.931),rng.uniform(.111,.262),
               rng.gauss(84.,13.),rng.uniform(.11,.37),1.6,mode='sum')
    for i in range(N_SCUFFS_APRON):
        if rng.random()<.42:
            u,v=rng.gauss(x,.722),rng.uniform(y-5.26,y)
            angle=rng.gauss(78,14.)
        else:
            u,v=rng.uniform(-8.85,8.85),rng.gauss(7.47,.985)
            angle=rng.gauss(3,27.)
        r=rng.uniform(.048,.251)
        for j in range(4):
            p.mark(2,u+rng.gauss(0,.017),v+rng.gauss(0,.027),r*rng.uniform(.65,1.),
                   rng.uniform(.0061,.016),angle+rng.gauss(0.,2.5),rng.uniform(.24,.8),
                   .74,bend=rng.gauss(0,.005))
    # One sweeping return a metre outside the field where a broad dry
    # mop stops and turns. Keep the centre aisle clear and low in value.
    for _ in range(65):
        u=rng.uniform(-8.85,8.85)
        v=rng.uniform(y0+.42,y0+2.1)
        p.mark(0,u,v,rng.uniform(.41,1.17),rng.uniform(.076,.34),rng.gauss(0.,12.),
               rng.uniform(.14,.5),1.24,bend=rng.uniform(-.09,.09))
    return p.read(g)


def lacquer():
    """Single BSDF for court and apron. Each layer is a visible physical
    change to the same wood. Every reflection is a Cycles reflection.
    """
    mat = solid('Hall lacquer','326C4A',.312)
    g = Graph(mat)
    cut = g.attr('Veneer')
    value,polish,bow = g.xyz(g.attr('Batch'))
    span = g.xyz(g.attr('Span'))
    butt,edge,wet = raking(g,span)
    timber,oxide,granule,streak,rub,scratch,mottling,tooth,pore,checks=grain_and_wax(g,cut)

    # Maps of wear and fresh material at their actual positions.
    wear,black,dry = traffic(g)
    score,plug,rim = score_and_plug(g)
    open_wood,patina,scrub=close_wear(g)
    drop,residue,cloth = oil(g)
    scuff,transfer,nick = overpaint(g)
    track,wipe,heel_edge = rubber_trace(g)
    lime,path,dragged = apron_wear(g)
    drag = g.mad(track,g.mad(granule,1.48,1.28),0.,True)
    black=g.high(black,transfer)

    # Regulation paint and irregular losses along the edges.
    green,field,arc,ticks = regulation(g)
    rag = g.mad(tooth,.009,-.0045)
    rag = g.mad(streak,.005,g.mad(granule,.002,g.sub(rag,.00059)))
    def mask(d):
        return g.mad(g.add(d,rag),-1400,.5,True)
    coat=mask(green)
    margin=g.mad(g.mag(green),-5.34,1.,True)
    wear=g.mad(margin,g.mad(streak,.56,.103),wear)
    white = g.high(mask(field),g.mul(.42,mask(ticks)))
    # Broad shapes from concentrated foot traffic, broken up at every
    # scale by residue in the surface and the soft grain between fibres.
    chalk = g.mad(mottling,.98,g.mad(rub,1.09,-.90))
    loss = g.mad(tooth,.92,g.mad(streak,.32,g.mad(chalk,.32,-.545)))
    loss = g.add(loss,g.mad(edge,.136,g.mad(pore,.27,-.135)))
    # A deep drag will split first where pores and old varnish align.
    # Even on the busiest lane some flecks of green have stayed intact.
    force=g.mul(g.low(wear,.838),g.mad(streak,.64,g.mad(rub,.78,.63)))
    force=g.mul(force,g.mad(checks,.224,.916))
    worn = g.add(loss,g.high(nick,force))
    worn = g.mad(granule,.32,g.mad(oxide,-.65,worn))
    scorelines=scratch
    scratch = g.mul(scratch,g.mad(wear,.65,g.mad(chalk,1.56,.199,True)))
    worn = g.mad(worn,1.,g.mad(scratch,.44,0.,True))
    bare = g.mad(worn,12.2,-6.117,True)
    open_wood = g.mul(open_wood,g.mad(granule,1.73,g.mad(checks,.32,.74),True))
    slit = g.mad(edge,.29,g.mad(streak,.87,g.mad(tooth,.64,-.29)),True)
    white = g.mul(white,g.mad(slit,-.48,g.mad(worn,-.28,.938,True),True))
    faded = g.mad(worn,1.66,-.284,True)
    # Old white paint has flaked away from the brush ridges.
    white = g.mul(white,g.mad(rim,-2.1,1.,True))
    # The last 4 mm at the old tape edge start coming off in short
    # flakes. Much older, washed-out lime remains inside this break.
    fringe=g.mad(field,221.,1.04,True)
    brittle=g.mad(pore,.63,g.mad(tooth,1.19,g.mad(streak,1.30,-1.242)))
    brittle=g.mad(edge,.19,g.mad(fringe,.148,g.mad(rub,.266,brittle)))
    peel=g.mad(brittle,4.74,-.29,True)
    white=g.mul(white,g.mad(peel,-.858,1.))
    soak=g.high(FADE_LIMIT,g.mad(chalk,-.81,g.mad(polish,2.68,.814),True))
    white=g.mul(white,g.mul(soak,g.mad(patina,-1.6,1.,True)))

    # Thin rubbed paint first shows a pale
    # green. Then old warm lacquer, then beech. Remaining stripes go grey.
    # Sheltered band outside the swept court, from dark dry boards to
    # a quiet, grey dusting at the foot of the stands and walls.
    outer=g.mad(green,.182,-.048,True)
    stain=g.mad(g.mag(g.x),-.32,.63,True)
    outer=g.mad(stain,-.35,outer,True)
    outside=g.mul(outer,g.mad(chalk,2.15,.466,True))
    wood = g.blend(APRON_DARK,APRON_LIGHT,timber,label='Timber beyond the court')
    wood = g.blend(wood,'726B58',g.mul(.79,outside))
    wood = g.blend(wood,'332319',g.mul(outer,g.mad(granule,1.79,edge,True)))
    # Quiet apron in the lee of the gallery. Pale powder settles partly
    # into the gaps and has been polished off the old route to the door.
    grit=g.mad(granule,2.15,g.mad(rub,.68,g.mad(chalk,.87,.242)),True)
    powderbed=g.mul(lime,g.mad(path,-.768,1.))
    wash=g.mul(powderbed,g.mad(grit,.82,.18))
    wood=g.blend(wood,'4B4541',g.mul(path,.347),label='Boot traffic')
    wood=g.blend(wood,'827E70',g.mul(wash,APRON_DUST),label='Trapped lime')
    wood=g.blend(wood,'211C19',g.mul(dragged,.68),label='Wear along the aisle')
    flakes = g.blend(UNDERPAINT,PALE_BEECH,g.mad(rub,1.26,g.mad(wear,.49,-.067),True),label='Broken edges')
    ground = g.blend(DEEP_GREEN,FIELD_GREEN,g.mad(chalk,.62,.41,True),label='Court pigment')
    ground = g.blend(ground,THIN_GREEN,g.mul(faded,.354),label='Fading')
    ground = g.blend(ground,'ADBE98',g.mul(.32,g.mul(rub,witness_line(g))))
    ground = g.blend(ground,ARC_INK,g.mul(mask(arc),g.mad(chalk,.52,.835,True)),label='Old arc')
    ground = g.blend(ground,OLD_IVORY,g.mul(white,g.mad(faded,-.48,.964)),label='Ivory paint')
    ground = g.blend(ground,flakes,bare,label='Exposed wood')
    wood = g.blend(wood,'6E604F',g.mul(dry,.69))
    col = g.blend(wood,ground,coat,label='Painted field')
    powder = g.mul(margin,g.mad(chalk,1.44,g.mad(dry,.63,.11),True))
    col = g.blend(col,'897B5F',g.mul(powder,.58))
    texture = g.mad(timber,1.67,.162)
    texture = g.mad(oxide,g.mad(bare,1.85,1.19),texture)
    texture = g.high(.194,g.mad(granule,-.287,texture))
    col = g.blend(col,texture,1.,'MULTIPLY')
    # Old paint bridges some joint lips. At others the darker line of
    # exposed edge reappears where the coating has shrunk into the wood.
    edge_tone=g.mad(checks,-.19,g.mad(rub,-.38,-.028))
    col = g.blend(col,g.mul(g.mad(edge,edge_tone,value),g.mad(streak,-.44,1.049)),1.,'MULTIPLY')
    # Dust and darkened sealer are held on the actual slopes of the
    # groove, with a minute ink line where each shaft of white ends.
    valley=g.mad(g.sub(B.FLOOR_Z,g.z),2960.,0.,True)
    col = g.blend(col,'251F16',g.mul(patina,.833),label='Sealer caught in checks')
    endtone=g.mad(oxide,3.99,g.mad(timber,2.3,g.mad(checks,.28,-.74)),True)
    fibre=g.blend('48331D','A78155',endtone)
    col = g.blend(col,fibre,open_wood,label='Unsealed fibres')
    col = g.blend(col,'251D14',g.mul(valley,.794))
    col = g.blend(col,'917155',plug,label='Repair plugs')
    col = g.blend(col,'181912',g.high(g.mul(black,g.mad(rub,.77,.53)),g.mul(wet,.83),g.mul(rim,.374)))
    stain=g.high(drop,g.mul(residue,.82),g.mul(cloth,.51))
    col=g.blend(col,'261C0E',g.mul(stain,g.mad(granule,1.42,.87,True)))
    fresh = g.mad(score,SCORE_OPACITY,g.mul(scratch,.23),True)
    fresh = g.mul(fresh,g.mad(pore,3.82,-1.35,True))
    matted = g.mul(scuff,g.mad(chalk,.52,g.mad(tooth,1.84,-.11),True))
    col = g.blend(col,'B4C69F',g.mul(matted,.255))
    col = g.blend(col,'A8B69A',g.mul(scrub,.10))
    col = g.blend(col,'CBB886',fresh,label='Raked scratches')
    col = g.blend(col,(.626,.639,.584,1.),wipe,'MULTIPLY',label='Toe polish')
    col = g.blend(col,'211B14',g.mul(drag,HEEL_TRANSFER),label='Heel transfer')
    col = g.blend(col,'C8B182',g.mul(heel_edge,.425))
    g.plug(g.bs,'Base Color',col)

    # One clear polyurethane coat over the entire job, even at the
    # intersections. Transferred rubber sits on top and kills the sheen.
    base_r = g.mad(coat,COURT_ROUGH-APRON_ROUGH,APRON_ROUGH)
    rough = g.add(base_r,g.add(polish,g.mad(rub,.232,-.085)))
    rough = g.mad(streak,.138,g.mad(wear,-.046,rough))
    rough = g.mad(g.high(bare,black,dry,wet),.211,rough)
    # The long corners at grazing angles are sometimes polished smooth
    # and sometimes full of rubbed powder. Vary gloss with the grain
    # so a row of seams cannot read as further painted lines.
    lips = g.mad(streak,.58,g.mad(rub,.57,-.283),True)
    rough = g.mad(edge,lips,g.mad(fresh,.254,rough))
    rough = g.mad(matted,.142,g.mad(valley,.381,rough))
    rough = g.mad(timber,-.299,g.add(.146,rough))
    rough = g.mad(checks,.024,g.sub(rough,.007))
    rough = g.mad(g.high(open_wood,patina),.205,g.mad(scrub,.152,rough))
    rough = g.mad(granule,.137,g.mad(oxide,-.318,rough))
    rough = g.mad(powder,.136,g.mad(outside,.21,rough))
    rough = g.mad(drag,.122,g.mad(wipe,-.091,rough))
    rough = g.mad(butt,.049,rough)
    rough = g.mad(wash,.181,g.mad(path,-.144,rough))
    rough = g.mad(drop,-.081,g.mad(residue,.092,g.mad(cloth,-.066,rough)))
    # Slightly directional undercoat. The final topcoat is isotropic.
    # The grain is parallel to the long axis of each stave.
    direction = g.mad(streak,.326,g.mad(bare,.217,.196),True)
    direction = g.mul(direction,g.mad(black,-1.,1.))
    g.plug(g.bs,'Anisotropic',direction)
    g.plug(g.bs,'Tangent',(0.,1.,0.))
    g.plug(g.bs,'Roughness',g.high(POLISHED_MINIMUM,rough))
    g.plug(g.bs,'IOR',1.413)
    varnish = g.mad(rough,-2.34,1.161,True)
    g.plug(g.bs,'Coat Weight',varnish)
    g.plug(g.bs,'Coat Roughness',g.high(.082,g.mul(rough,COAT_RESPONSE)))
    g.plug(g.bs,'Coat IOR',LACQUER_IOR)

    # Read bump in metres. Keep the supporting geometry at z=0. Use
    # independent physical height sources, so the differential pass
    # need not evaluate the full albedo and wear tree two more times.
    crown = g.mul(g.mul(span[0],span[0]),bow)
    height = g.mad(crown,-.121,g.mad(pore,.000132,g.mul(timber,.00033)))
    height = g.mad(dry,-.00032,g.mad(score,-.000126,height))
    height = g.mad(wear,-.000152,g.mad(scorelines,-.000056,height))
    height = g.mad(g.mad(field,-590.,.5,True),.000047,g.mad(rim,-.000122,height))
    height = g.mad(scuff,-.000091,height)
    # Quiet the transverse tool chatter in grazing reflections. Leave
    # cross-grain scores and broken longitudinal fibres sharp.
    height = g.mad(streak,-.000073,g.mad(oxide,.000208,height))
    height = g.mad(patina,-.000202,height)
    height = g.mad(scrub,-.000083,height)
    bump=g.node('Bump','Lacquer and worn fibres')
    g.plug(bump,'Height',height)
    g.plug(bump,'Distance',1.)
    g.plug(bump,'Strength',RELIEF)
    g.plug(g.bs,'Normal',bump.outputs[0])
    g.plug(g.bs,'Coat Normal',bump.outputs[0])
    g.layout()
    return mat


# Loose material is confined to the low cork channels where the sweeper
# misses it. This keeps the top of the entire package at or below FLOOR_Z.


def channel(side,u,v):
    if side=='west': return -B.XW+PERIMETER*.5+v,u
    if side=='east': return B.XW-PERIMETER*.5+v,u
    if side=='north': return u,B.FAR-PERIMETER*.5+v
    return u,B.BACK+PERIMETER*.5+v


class ScatterBatch:
    def __init__(self):
        self.v,self.f,self.m=[],[],[]

    def face(self,ids,slot):
        self.f.append(tuple(ids))
        self.m.append(slot)

    def build(self,coll,name,mats):
        piece=mesh(coll,name,self.v,self.f,mats)
        piece.data.polygons.foreach_set('material_index',np.array(self.m,dtype=np.int32))
        return piece

    def chip(self,side,x,y,length,width,h,angle,rng,tone,base,n=6):
        """Irregular trapezoidal little flakes with fresh crystal edges."""
        k=len(self.v)
        z=B.FLOOR_Z-REBATE
        a=radians(angle)
        ca,sa=cos(a),sin(a)
        for i in range(n):
            t=(i+rng.uniform(-.22,.22))*2*pi/n
            u,v=cos(t)*length*rng.uniform(.66,1.),sin(t)*width*rng.uniform(.56,1.)
            dx,dy=ca*u-sa*v,sa*u+ca*v
            f=rng.uniform(.59,.94)
            self.v.append((*channel(side,x+dx,y+dy),z))
            self.v.append((*channel(side,x+f*dx,y+f*dy),z+h*rng.uniform(.44,.94)))
        for i in range(n):
            j,l=k+i*2,k+((i+1)%n)*2
            self.face((j,l,l+1,j+1),base)
        self.v.append((*channel(side,x,y),z+h))
        for i in range(n):
            self.face((k+1+i*2,k+1+((i+1)%n)*2,k+2*n),tone)
        self.face(tuple(k+i*2 for i in range(n-1,-1,-1)),base)
        if side in ('east','west'):
            for idx in range(len(self.f)-2*n-1,len(self.f)):
                self.f[idx]=self.f[idx][::-1]


class Sweepings:
    """Place larger flakes first. Keep a narrow gap between fragments.
    All scatter coordinates are local to one of the four cork channels.
    """
    def __init__(self):
        self.rng=Random(SEED_MARGIN+129)
        self.taken={k:[] for k in ('east','west','north','south')}

    def fit(self,side,u,v,hx,hy):
        room=PERIMETER/2-hy-.00029
        x,y=u,max(-room,min(room,v))
        used=self.taken[side]
        for trial in range(600):
            if not any(abs(x-a)<hx+w and abs(y-b)<hy+d for a,b,w,d in used):
                used.append((x,y,hx+.00011,hy+.00011))
                return x,y
            x=u+self.rng.gauss(0.,.018+.0014*trial)
            y=self.rng.uniform(-room,room)
        raise ValueError("No free seat on "+side+" cork joint")


def grit(coll,space):
    rng=Random(SEED_MARGIN)
    d=ScatterBatch()
    mats=[solid('Grit '+str(i),c) for i,c in enumerate(('56453C','826D57','3D352C','8A8072','2B261F'))]
    for j,(side,u) in enumerate(SEATS[:N_GRIT]):
        n=rng.randint(10,51)
        for i in range(n):
            x=u+rng.gauss(0,.086)
            y=rng.uniform(-.011,.011)
            span=.00042+.00294*rng.random()**2
            x,y=space.fit(side,x,y,span,span)
            d.chip(side,x,y,span,span*rng.uniform(.33,.88),span*rng.uniform(.39,.95),
                   rng.uniform(-180,180),rng,rng.randrange(4),4,rng.randint(3,6))
    d.build(coll,'Sweepings in expansion gaps',mats)


def plaster(coll,space):
    rng=Random(SEED_MARGIN+1)
    d=ScatterBatch()
    mats=[solid('Scale of lime '+str(i),c) for i,c in enumerate(('A69D88','776D60','746354','5F5344'))]
    for i in range(N_FLAKES):
        side,u=SEATS[rng.randrange(N_GRIT)]
        x=u+rng.gauss(0,.21)
        y=rng.uniform(-.003,.003)
        r=rng.uniform(.003,.014)
        x,y=space.fit(side,x,y,r,r*.737)
        d.chip(side,x,y,r,.56*r,rng.uniform(.001,.0031),
               rng.uniform(-22,22),rng,rng.randrange(3),3,rng.randint(4,8))
    d.build(coll,'Scales of loose lime',mats)


def leaf_scraps(coll,space):
    rng=Random(SEED_MARGIN+2)
    d=ScatterBatch()
    mats=[solid('Leaf '+str(i),c,.79) for i,c in enumerate(('624029','7C5128','4B341F','382E1E'))]
    for i in range(N_LEAVES):
        side,u=SEATS[(0,1,1,2,3,4,6,7,7)[i]]
        x=u+rng.gauss(.145,.262)
        v=rng.uniform(-.003,.003)
        tint=rng.randrange(3)
        k=len(d.v)
        length=rng.uniform(.018,.052)
        w=rng.uniform(.004,.0105)
        curl=rng.uniform(.0006,.0024)
        x,v=space.fit(side,x+length*.5,v,length*.5+.00087,w+.0021)
        x-=length*.5
        for j in range(7):
            t=j/6
            width=w*sin((.062+.922*t)*pi)**.8
            h=B.FLOOR_Z-REBATE+curl*(t*2-1)**2
            y=v+.002*sin(t*6)
            for sign in (-1,0,1):
                s=x+length*t+rng.uniform(-.00069,.00069)*min(.98,2.7*t,2.7*(1-t))
                a=y+sign*width*rng.uniform(.7,1.)
                d.v.append((*channel(side,s,a),h+abs(sign)*rng.uniform(.00021,.00125)))
            if j:
                for m in range(2):
                    idx=k+3*(j-1)+m
                    d.face((idx,idx+1,idx+4),tint if m==0 else tint+1)
                    d.face((idx,idx+4,idx+3),tint if m==0 else tint+1)
        # The leaf curls up from a short midrib resting on the cork.
        vertices=d.v[k:]
        lower=k+len(vertices)
        d.v.extend(vertices)
        for j,(x1,y1,z) in enumerate(vertices):
            d.v[k+j]=(x1,y1,z+.000124)
        upper=d.f[-24:]
        for face in upper:
            d.face(tuple(a+lower-k for a in face[::-1]),3)
        boundary=[k+q for q in [0,1,2,5,8,11,14,17,20,19,18,15,12,9,6,3]]
        for a,b in zip(boundary,boundary[1:]+boundary[:1]):
            d.face((b,a,a+lower-k,b+lower-k),3)
    d.build(coll,'Curled leaf tips at the ends',mats)


def spring_battens(coll):
    joists=solid('Batten','563926',.84)
    sponge=solid('Butyl','1E211E',.75)
    d=ScatterBatch()
    start=BATTEN_REF-BATTEN_PITCH*int((BATTEN_REF-B.BACK-PERIMETER-.027)/BATTEN_PITCH)
    for j in range(int((B.FAR-start-.048)/BATTEN_PITCH)+1):
        y=start+BATTEN_PITCH*j
        for s,(a,b,r) in enumerate(((-STOCK-.028,-STOCK,.0225),
                                      (-STOCK-.031,-STOCK-.028,.020))):
            k=len(d.v)
            d.v.extend((x,v,z+B.FLOOR_Z) for z in (a,b) for x,v in ((-B.XW+PERIMETER,y-r),
                       (B.XW-PERIMETER,y-r),(B.XW-PERIMETER,y+r),(-B.XW+PERIMETER,y+r)))
            for f in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
                d.face([k+i for i in f],s)
    d.build(coll,'Resilient bearers • 336 centres',[joists,sponge])


def board_number(x):
    return round((x-PHASE)/B.BOARD)


class CourseBatch:
    def __init__(self):
        self.v,self.f,self.index = [],[],[]
        self.count=0
        self.buttons=0
        self.attributes = {'Batch':[], 'Veneer':[], 'Span':[]}

    @staticmethod
    def rows(x,y0,y1,rng):
        # The smoothed outer sports edge runs straight. Inside the court
        # vary the width of the worn bevel along a length of wood. Sample
        # it more closely where it is seen nearly tangent to the ground.
        yield y0
        if abs(x)<5.28:
            a,b=max(y0+.014,B.GREEN[2]),min(y1-.014,B.GREEN[3])
            y=a+rng.uniform(.04,.17)
            while y<b:
                yield y
                near=abs(y-B.DROP[1])
                if abs(x-B.DROP[0])<.53 and near<.61:
                    pitch=.011
                elif B.DROP[0]-.69<x<B.DROP[0]+2.56 and near<.86:
                    pitch=.034
                else:
                    pitch=.274
                y+=pitch*rng.uniform(.69,1.35)
        yield y1

    @staticmethod
    def joint_fit(x,y):
        """Patchy build-up of the finish along neighbouring lips.
        Evaluate both sides on the same axis, even across staggered ends.
        Use the chipped profile at the splintered landing joints.
        """
        if abs(x)>5.29 or not B.GREEN[2]<y<B.GREEN[3]: return 1.
        if abs(x-B.DROP[0])<.33 and abs(y-B.DROP[1])<.76: return 1.
        seam=round((x-PHASE)/B.BOARD+.5)
        k=y/.335
        i=math.floor(k)
        rng=Random(SEED_EDGES+seam*509)
        f=rng.uniform(.19,.84)
        def sample(n):
            r=Random(SEED_EDGES+seam*4373+n*241).random()
            return f+.76*r**2
        return B.mix(sample(i),sample(i+1),B.smooth(k-i))

    @staticmethod
    def arris(rng,radius,offset,split):
        # Dimensioned inwards from the edge of the stave.
        w=radius*rng.uniform(.86,1.20)
        first = w*.64*rng.uniform(.19,.77)
        inset = w*rng.uniform(.18,.41)
        second = w*rng.uniform(.91,1.64)
        # An occasional raised splinter has been swept out. Nothing
        # projects above the level at which the cork and the soles sit.
        return ((w+offset+split,0.),(inset+offset+split*.68,-first-split*.19),
                (offset,-second-.44*split),(.00021,-STOCK))

    @staticmethod
    def end_samples(x,y):
        """Spacing for the knocked-back fibres across a crosscut. Reserve
        the fine profile for the near field in the camera at floor level.
        """
        if abs(x-B.DROP[0])<.86 and abs(y-B.DROP[1])<1.15: return 23
        if B.DROP[0]-.86<x<-.8 and abs(y-B.DROP[1])<1.55: return 13
        if abs(x)<4.77 and -3.52<y<2.13: return 5
        if abs(x)<B.GREEN[1]+.2 and B.GREEN[2]-.16<y<B.GREEN[3]+.1: return 2
        return 0

    def endgrain(self,k,x,y,direction,b):
        """Weather at a butt joint. Carry the real arris across the width
        in short connected facets. Share the top and underside boundaries
        with the skin so the board remains one watertight solid.
        """
        count=self.end_samples(x,y)
        rng=Random(SEED_EDGES+round((x+16)*2000)*47981+round((y+16)*2000))
        left=[k+(-j)%8 for j in range(4)]
        right=[k+1+j for j in range(4)]
        rows=[[i] for i in left]
        radius=b*rng.uniform(.82,1.22)
        drift=split=0.
        for i in range(1,count+1):
            t=(i+rng.uniform(-.25,.25))/(count+1)
            drift=drift*.61+rng.uniform(-.000058,.000081)
            split=rng.uniform(.00038,.00181) if rng.random()<.083 else split*.24
            profile=self.arris(rng,radius,drift,split)
            for j,(u,z) in enumerate(profile):
                x0=self.v[left[j]][0]
                x1=self.v[right[j]][0]
                rows[j].append(len(self.v))
                self.v.append((x0+(x1-x0)*t,y+direction*u,z+B.FLOOR_Z))
        for row,idx in zip(rows,right):
            row.append(idx)
        for j in range(3):
            a,c=rows[j],rows[j+1]
            for i in range(count+1):
                face=(a[i],c[i],c[i+1],a[i+1])
                self.f.append(face if direction==1 else face[::-1])
                self.index.append(int(j==2))
        return rows[0][1:-1],rows[3][-2:0:-1]

    def cut_buttons(self,corners,plugs):
        """Triangulate a piece of the top around both auger holes. Inner
        rings are clockwise. Fill them back to z=0 via an inset dark lip.
        """
        loops=[corners]
        n=20
        for x,y,r in plugs:
            prev=None
            for rad,z in ((r+.00044,0.),(r+.00013,-.000109),
                          (r,-.000302),(r-.00011,-.000151),(r-.00037,0.)):
                loop=list(range(len(self.v),len(self.v)+n))
                for i in range(n):
                    a=-2*pi*i/n
                    self.v.append((x+rad*cos(a),y+rad*sin(a),B.FLOOR_Z+z))
                if prev is None:
                    loops.append(loop)
                else:
                    for i in range(n):
                        self.f.append((prev[i],prev[i-1],loop[i-1],loop[i]))
                        self.index.append(int(z<-.00028))
                prev=loop
            self.f.append(tuple(prev[::-1]))
            self.index.append(0)
        xy=[[Vector(self.v[k]) for k in loop] for loop in loops]
        ids=[i for loop in loops for i in loop]
        for tri in tessellate_polygon(xy):
            self.f.append(tuple(ids[j] for j in tri))
            self.index.append(0)
        self.buttons+=len(plugs)

    def stave(self,x0,x1,y0,y1,grade,rng):
        self.count+=1
        a = len(self.v)
        b = rng.uniform(.00043,.00107)
        rolls=Random(SEED_EDGES+round((x0+16)*1000)*110951+round((y0+16)*1000))
        radii=[b*rolls.uniform(.76,1.27) for _ in range(2)]
        drifts=[0.,0.]
        splits=[0.,0.]
        previous=None
        cross_sections=list(self.rows((x0+x1)*.5,y0,y1,rolls))
        plugs=()
        if grade[2] and abs((x0+x1)*.5-REPLACED[1][0])<B.BOARD/2:
            plugs=tuple(t for t in plug_centres() if y0+.009<t[1]<y1-.009)
        if plugs:
            # Leave a continuous strip either side of each repair pair.
            refs=[BATTEN_REF+j*BATTEN_PITCH for j in range(-2,3)]
            cross_sections=[y for y in cross_sections if all(abs(y-p)>.02 for p in refs)]
            for p in refs:
                if y0+.02<p<y1-.02:
                    cross_sections.extend((p-.010,p+.010))
            cross_sections.sort()
        # Extra stations along the actual fractures. A short break through
        # the film at one end tapers into the direction of the fibres.
        scars=[]
        if abs(x0-B.DROP[0])<.36 and y0<B.DROP[1]+.54 and y1>B.DROP[1]-.54:
            for x,sign,v,length,depth in losses():
                if abs((x0 if sign>0 else x1)-x)>.002: continue
                if not y0+.014+length<v<y1-.014-length: continue
                scars.append((sign,v,length,depth))
                for f in (-1.,-.82,-.71,-.68,-.45,-.33,-.09,.10,.38,.51,.92,1.):
                    yp=v+sign*f*length
                    if all(abs(yp-u)>.00023 for u in cross_sections):
                        cross_sections.append(yp)
            cross_sections.sort()
        for y in cross_sections:
            sides=[]
            for i,side in enumerate((1,-1)):
                drifts[i]=drifts[i]*.56+rolls.uniform(-.000064,.000093)
                if y!=y0 and y!=y1 and rolls.random()<.053:
                    splits[i]=rolls.triangular(.00014,.00336,.00051)
                else:
                    splits[i]*=.26
                split=splits[i]
                for sign,v,length,depth in scars:
                    t=sign*(y-v)/length
                    if side==sign and -1.<t<1.:
                        broken=min((1.-t)*.71, (1.+t)*3.54)
                        split=max(split*.31,depth*broken*rolls.uniform(.71,1.17))
                fit=self.joint_fit(x0 if i==0 else x1,y)
                offset=max(-.000134,drifts[i]+.00034*(fit-1))
                section=self.arris(rolls,radii[i]*fit,offset,split)
                vertices=[]
                for u,z in section:
                    ty=y
                    if y==y0: ty+=u
                    if y==y1: ty-=u
                    vertices.append(((x0 if i==0 else x1)+side*u,ty,z+B.FLOOR_Z))
                sides.append(vertices)
            k=len(self.v)
            self.v.extend([sides[0][0]]+sides[1]+sides[0][:0:-1])
            if y==y0:
                head=self.endgrain(k,(x0+x1)/2,y,1,b)
            if previous is not None:
                if y==y1:
                    tail=self.endgrain(k,(x0+x1)/2,y,-1,b)
                for i in range(8):
                    j=(i+1)%8
                    face=[previous+i,previous+j,k+j,k+i]
                    if i==0 or i==4:
                        if y==y1: face[3:3]=tail[i//4][::-1]
                        if previous==a: face[1:1]=head[i//4]
                    if i==0 and plugs:
                        buttons=[t for t in plugs if self.v[previous][1]<t[1]<y]
                        if buttons:
                            self.cut_buttons(face,buttons)
                            continue
                    self.f.append(tuple(face))
                    self.index.append(int(3<=i<=5))
            previous=k
        u,v = rng.random(),rng.random()
        su,sv = rng.choice((-1,1))*rng.uniform(1.15,1.75),rng.uniform(.68,.99)
        # Give each stave its own gentle crown. A few cut the other
        # way or cupped when wet. The physical support remains flat.
        bow=rolls.triangular(.13,1.71,.84)
        if rolls.random()<.14: bow*=-.79
        if grade[2]: bow*=.55
        grade=(grade[0],grade[1],bow)
        for x,y,z in self.v[a:]:
            self.attributes['Veneer'].append((u+(x-x0)*su,v+(y-y0)*sv,0))
            self.attributes['Span'].append((x-(x0+x1)/2,y-(y0+y1)/2,(y1-y0)/2))
            self.attributes['Batch'].append(grade)

    def finish(self,coll,label,mats):
        obj = mesh(coll,label,self.v,self.f,mats)
        data = obj.data
        data.polygons.foreach_set('material_index',np.array(self.index,dtype=np.int32))
        for key,points in self.attributes.items():
            at = data.attributes.new(PREFIX+key,'FLOAT_VECTOR','POINT')
            at.data.foreach_set('vector',np.asarray(points,dtype='f').reshape(-1))
        data.update()
        obj['staves']=self.count
        if self.buttons:
            obj['flush buttons']=self.buttons
        return obj


def courses(coll,mat):
    rng = Random(SEED_BOARDS)
    joint = solid('Groove and end grain','301D14',.81)
    blocks = {key: CourseBatch() for key in ('Field • cork','Field • RED','Field • TEAL',
                                          'Apron • north','Apron • south','Apron • ends')}
    for i in range(-(COURSES//2),COURSES//2+1):
        center = i*B.BOARD+PHASE
        x0=max(-B.XW+PERIMETER,center-B.BOARD/2+rng.uniform(.00018,.00068))
        x1=min( B.XW-PERIMETER,center+B.BOARD/2-rng.uniform(.00018,.00068))
        y = B.BACK+PERIMETER
        end = B.FAR-PERIMETER
        length = rng.uniform(.73,3.44)
        while y<end:
            yt = min(y+length,end)
            if end-yt<.73: yt=end
            if abs(center-B.DROP[0])<.12 and abs(yt-B.DROP[1])<.32:
                yt=B.DROP[1]+.33
            new = any(i==board_number(a) and y<=b<yt for a,b in REPLACED)
            grade = (rng.uniform(.94,1.06)*(.779 if new else 1),
                     rng.uniform(-.019,.026)-(.012 if new else 0),float(new))
            if abs(center)>B.GREEN[1]+.05: key='Apron • ends'
            elif y>B.GREEN[3]: key='Apron • north'
            elif yt<B.GREEN[2]: key='Apron • south'
            elif abs(center-B.DROP[0])<1.01 and y<B.DROP[1]+1. and yt>B.DROP[1]-.63:
                key='Field • cork'
            else: key='Field • RED' if center<0 else 'Field • TEAL'
            blocks[key].stave(x0,x1,y+.00024,yt-.00025,grade,rng)
            y=yt
            length=rng.uniform(2.14,3.68)
    for key,batch in blocks.items():
        batch.finish(coll,key,[mat,joint])


def build():
    """Public entry point for build.py. All objects share this collection."""
    coll=bpy.data.collections.new('FLOOR')
    bpy.context.scene.collection.children.link(coll)
    foundation(coll)
    spring_battens(coll)
    courses(coll,lacquer())
    space=Sweepings()
    leaf_scraps(coll,space)
    plaster(coll,space)
    grit(coll,space)
