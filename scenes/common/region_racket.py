"""The two match rackets for Weight against a feather.

Dimensions below are in MILLIMETRES in the GRIP frame, until Batch.finish.
Clock angle a = 0 at crown, increasing towards +Y, pi at the T.  Depth d is
inwards from the outer ellipse along its normal.  This lets the rail, its
trough and both lips of every eyelet use the same drilling coordinates.
"""
import os
from math import pi, tau, ceil, sin, cos, atan2, sqrt, hypot, radians, log1p
from random import Random
import bpy
from mathutils import Vector as V
import numpy as np
import base as B

MM = .001
W, H = (r / (2 * MM) for r in B.HOOP)
BED = B.BED / MM
BOTTOM = -B.BUTT / MM
TOP = (B.HANDLE - B.BUTT) / MM
TIP = (B.RACKET_LEN - B.BUTT) / MM
R = B.GRIP_R / MM
NECK = BED-H
X, Y, Z = B.X, B.Y, B.Z
N_MAIN, N_CROSS, N_HOLES = 22, 21, 76
GRID_Y = 8.69
GRID_Z = (10.82,11.54)    # string pitches towards T and crown
NYLON = .35                # radius of a single nylon
DEPTH, TROUGH = 8.5, 2.10
N_DRILL = 12
N_LIP = 18
SCUFFED = {B.RED:(23,42), B.TEAL:(22,41)}
N_STRING = 10
SETTLE_STEP = .00185       # seconds, upper bound over the rebound
WEAR_SPOTS = 54
CUTS_PER_SCAR = 19
TAPE_CUTS = 25
EDGE_CHIPS = 13
GUM_FLECKS = 7
WRAP_SIZE = (3584,128)
PORES_PER_ROW = 25
STAIN_PEAK = {B.RED:.715, B.TEAL:.21}
SEED = {B.RED: 7357, B.TEAL: 3641}
REPAIRS = ((115.44,126.22), (174.86,185.30), (233.97,244.74))
XGRID = tuple((i - .5*(N_MAIN-1))*GRID_Y for i in range(N_MAIN))
ZGRID = tuple(BED+j*GRID_Z[j>0] for j in range(-N_CROSS//2+1, N_CROSS//2+1))
# Handle dimensions are still in GRIP-local millimetres. The cores under
# the polyurethane are octagonal, but the overgrip softens the corners.
TURNS=7
AROUND=56
FERRULE=36.35
GRIP_LOW=BOTTOM+6.695
GRIP_HIGH=TOP-7.
PITCH=(GRIP_HIGH-GRIP_LOW)/TURNS

THROAT_RIGHT=12
THROAT_LEFT=3-THROAT_RIGHT

# Each line is pulled to the next in a single continuous sweep.  The main
# runs start and finish at the lower end. The cross runs enter left low,
# and leave right high. Four of the single sleeves also take a tied end.
TIES = {
    (0,0,-1):        (1,5,-1),
    (0,N_MAIN-1,-1): (1,5,1),
    (1,0,-1):        (0,4,-1),
    (1,N_CROSS-1,1): (0,N_MAIN-6,1),
}
LANE=(.44,-.44)
DIRTY=(8,6)

# Dressing points in mm about the standing part (radial, transverse, axial).
# Relaxed for minimum length with 0.724 mm cord clearance, rounded to 1 µm.
KNOT=(
    (0.909, -0.451, 0.283),(1.114, -0.72, 0.588),(1.214, -0.825, 0.968),
    (1.176, -0.757, 1.352),(1.018, -0.555, 1.636),(0.836, -0.283, 1.765),
    (0.743, 0.044, 1.72),(0.61, 0.459, 1.614),(0.162, 0.739, 1.552),
    (-0.35, 0.671, 1.477),(-0.71, 0.272, 1.398),(-0.705, -0.286, 1.313),
    (-0.3, -0.703, 1.222),(0.333, -0.704, 1.115),(0.709, -0.288, 1.017),
    (1.098, -0.02, 1.075),(1.411, 0.148, 1.413),(1.465, 0.279, 1.835),
    (1.421, 0.407, 2.279),(1.313, 0.541, 2.724),(0.917, 0.592, 3.047),
    (0.413, 0.677, 3.069),(-0.121, 0.751, 2.97),(-0.591, 0.478, 2.886),
    (-0.759, -0.056, 2.8),(-0.51, -0.566, 2.714),(0.031, -0.762, 2.627),
    (0.556, -0.521, 2.543),(0.76, -0.008, 2.472),(0.634, 0.59, 2.333),
    (0.737, 1.162, 2.466),(0.855, 1.713, 2.727),
)
TAIL=((1.04,2.26,3.21),(1.61,3.10,3.55),(2.42,3.72,4.09))
# Hold two equal-radius landing rails, one on each side of the recessed run.
# Three intervals across each flat form the two drill faces.
FLAT = ((-1.86,TROUGH),(-.62,TROUGH),(.62,TROUGH),(1.86,TROUGH))
EDGE = ((2.11,1.97),(2.28,1.64),(2.42,.54),(2.62,.13),(2.88,0),
        (3.19,.055),(3.74,.30),(4.57,1.02),(5.14,2.19),(5.38,3.52),
        (5.32,4.87),(5.02,6.27),(4.43,7.30),(3.40,8.08),(2.60,8.40))
INNER = tuple((-x,DEPTH) for x,d in FLAT)
PROFILE = FLAT + EDGE + INNER + tuple((-x,d) for x,d in EDGE[::-1])
HALF = len(PROFILE)//2

# TEAL carries a visibly lighter, asymmetric aero section on either side
# of the crown. Keep the trough and all drills where they are. Slim down
# the leading face between 2 and 3 (and 9 and 10) so the skirt of the
# flipping shuttle clears the shoulder on the fast forehand drive.
AERO_FACE=(1.94,1.98,2.00,2.06,2.14,2.21,2.29,2.35,2.39,2.39,2.36,2.30,2.25,2.15,2.04)
def section_x(a,j,x):
    theta=min(a,tau-a)
    w=B.ramp(theta,radians(43.7),radians(53.0))*(1-B.ramp(theta,radians(68.),radians(105.)))
    if 4<=j<HALF:
        return B.mix(x,AERO_FACE[j-4],w)
    if j>=HALF+4:
        return x+.52*w*B.smooth((-x-2.60)/2.83)
    return x

def srgb(h):
    def chan(c):
        v=int(c,16)/255
        return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    return tuple(chan(h[i:i+2]) for i in (0,2,4))+(1.,)

def finish_mat(name, color, rough=.36, metal=.0, coat=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    m.diffuse_color=p.inputs['Base Color'].default_value=srgb(color)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.22
    return m

# Thin paint layers on the section. Use a packed, non-colour mask so every
# mark stays on the same part even as the flexible frame changes shape.
LENGTH = pi*(3*(W+H)-sqrt((3*W+H)*(W+3*H)))
SECTION = np.array(PROFILE)
DS = np.linalg.norm(np.roll(SECTION,-1,axis=0)-SECTION,axis=1)
PERIM = DS.sum()
ARC = np.cumsum(np.r_[0,DS[:-1]]) + PROFILE[0][0]
MASK_SIZE = (4096,192)
# location in degrees, section arc in mm (+ on the striking face), semi-axes
# in mm, angle of the drag.  Long marks travel with a sliding racket.
SCARS = {
 B.RED: ((358,-5.6,8.9,1.28,.115), (7.2,4.7,3.4,.44,-.20),
         (76.8,-11.95,8.25,1.48,.22), (257.6,-7.15,8.6,1.22,-.13),
         (186.4,-13.5,2.46,1.20,-.47)),
 B.TEAL: ((5.5,5.1,5.9,.85,-.087),(307.8,6.42,10.6,1.16,.134))}

def surface_map(actor,holes):
    """The masks carry embedded dirt, cut-throughs, and roughness respectively.
    Grooves in the wear mask take paint off much faster at the crest than in the
    cord channel. The field is periodic across both UV seams."""
    w,h=MASK_SIZE
    gen=np.random.default_rng(SEED[actor])
    scale= w/LENGTH
    def field(nx,ny):
        noise=gen.normal(0,1,(ny,nx)).astype('f')
        x=np.arange(w,dtype='f')*nx/w
        y=np.arange(h,dtype='f')*ny/h
        i,j=x.astype('i'),y.astype('i')
        x=x-i.astype('f'); y=(y-j.astype('f'))[:,None]
        a=noise[:,i]*(1-x)+noise[:,(i+1)%nx]*x
        return a[j]*(1-y)+a[(j+1)%ny]*y
    fine=field(w,h)
    mid=field(w//4,h//4)
    cloud=field(80,7)
    grit=fine*.55+mid*.79+field(300,18)*.45
    v=(np.arange(h,dtype='f')[:,None]+.5)/h
    section_arc=((v+.5)%1-.5)*PERIM
    edge=np.abs(section_arc)
    dirt=.075+.038*cloud+.034*mid+.019*fine
    dirt+=np.exp(-((edge-2.32)/.9)**2)*(.19+.062*mid)
    dirt+=np.exp(-((edge-13.1)/2.70)**2)*(.041+.025*mid)
    grain=.39+.135*cloud+.125*mid+.104*fine+.105*field(262,58)
    cut=np.zeros_like(grain)
    def patch(dest,a,arc,rx,ry,alpha,opacity,decay=1.,tooth=.17):
        # Work on just the affected rectangle, periodically indexed.
        x=a*w/360
        y=arc*h/PERIM
        dx=int(scale*(1.7*rx+ry)+3)
        dy=int(h/PERIM*(abs(rx*alpha)*2+1.7*ry)+4)
        ii=np.arange(int(x)-dx,int(x)+dx); jj=np.arange(int(y)-dy,int(y)+dy)
        u=(ii[None,:]+.5-x)/scale
        v=(jj[:,None]+.5-y)*PERIM/h
        idx=np.ix_(jj%h,ii%w)
        d=((u+v*alpha)/rx)**2+((v-u*alpha)/ry)**2
        m=np.clip((1-d+tooth*grit[idx])*decay,0,1)
        dest[idx]=np.maximum(dest[idx],m*opacity)
    for a,dual in holes:
        r=3.12 if dual else 2.88
        for arc in (0,.5*PERIM):
            patch(dirt,a*360/tau,arc,r,r*.84,.0,gen.uniform(.31,.70),1.35,.14)
    if actor==B.RED:
        # Transfer of black shoe rubber. A thumbnail-width drag at nine.
        patch(dirt,264.2,-7.1,9.3,2.02,.23,.97,1.25,.31)
        for s,e in REPAIRS:
            for a in (s,e):
                for arc in (9.2,-8.96):
                    patch(dirt,a,arc,1.0,7.5,-.08,.49,1.51,.27)
        patch(dirt,113.9,-8.9,5.2,2.4,-.34,.69,1.,.39)
    for a,arc,rx,ry,tilt in SCARS[actor]:
        patch(dirt,a,arc,rx*1.51,ry*1.6,tilt,.40,.9,.3)
        patch(cut,a,arc,rx,ry,tilt,.98,1.9,.6)
        for i in range(CUTS_PER_SCAR):
            u=gen.normal(0,.86)*rx
            s=arc+u*tilt+gen.normal(0,.93)*ry
            patch(cut,a+u*360/LENGTH,s,rx*gen.uniform(.14,.72),
                  gen.uniform(.085,.34),tilt+gen.normal(0,.064),gen.uniform(.37,1.),2.,.37)
    # Random little missed strokes. These cluster high on the outside of
    # the head and tails sit along the edges of the repairs.
    for i in range(WEAR_SPOTS):
        deg=gen.normal(0,48) if i%3 else gen.uniform(0,360)
        arc=gen.choice((-1,1))*gen.uniform(4.28,11.6)
        patch(cut,deg,arc,gen.uniform(.38,4.4),gen.uniform(.084,.39),
              gen.normal(0,.28),gen.uniform(.29,.89),1.59,.48)
    if actor==B.RED:
        for i in range(TAPE_CUTS):
            patch(cut,gen.choice((120.1,239.34))+gen.normal(0,2.6),
                  gen.choice((-1,1))*gen.uniform(6.4,12.7),gen.uniform(.52,1.7),
                  gen.uniform(.12,.67),gen.normal(0,.25),.68,1.65,.3)
    if actor==B.RED:
        # The striking face has caught the floor twice on pickups. Keep
        # the broad middle of the cream rail clean. Drag marks fan out
        # on the lacquer immediately beside the battered outer ridge.
        for a,u,drift in ((342.7,6.8,-.17),(28.4,8.7,.12)):
            patch(dirt,a,u,8.1,1.2,drift,.41,1.06,.42)
            for j in range(EDGE_CHIPS):
                shift=gen.normal(0,3.18)
                y=u+drift*shift+gen.normal(0,.54)
                patch(cut,a+shift*360/LENGTH,y,
                      gen.uniform(.48,3.7),gen.uniform(.14,.46),
                      drift+gen.normal(0,.055),gen.uniform(.48,.96),1.8,.40)
        # Chips of old adhesive trap dust beyond the new repair edge.
        for start,end in REPAIRS:
            for a,sign in ((start,-1),(end,1)):
                for j in range(GUM_FLECKS):
                    s0=gen.choice((-1.,1.))*gen.uniform(6.8,12.)
                    angle=a+sign*gen.uniform(.08,1.24)
                    patch(dirt,angle,s0,gen.uniform(.54,1.89),
                          gen.uniform(.22,.74),gen.uniform(-.55,.55),.74,1.86,.49)
    # Spent oil and grit wick out of the press-fit collars. They collect
    # chiefly where the returning cord bears against the rubber. The
    # line on the inside lip is a narrow roll of foil under the lacquer.
    rng=np.random.default_rng(SEED[actor]+288)
    for i,(a,shared) in enumerate(holes):
        phi=a*360/tau
        wick=rng.uniform(-.44,.44)
        L=rng.uniform(2.51,3.97)+.52*shared
        for section in (0,.5*PERIM):
            patch(dirt,phi+.21*wick,section+wick,L,L*.80,wick,
                  rng.uniform(.54,.92),1.27,.19)
        if i in SCUFFED[actor]:
            patch(cut,phi-.12,PERIM*.5+1.41,2.43,.6,-.28,.80,2.32,.7)
            patch(dirt,phi,PERIM*.5+2.02,3.3,1.6,-.15,.70,1.4,.56)
        if i%4==1:
            patch(dirt,phi+.33,2.40,2.4,.47,.07,.78,1.64,.51)
    # The old lacquer has yellowed on the exposed rails. In the
    # protected trough it retained the colour it had when new.
    bloom=field(19,3)
    dirt+=np.maximum(0,bloom+.48)*.106
    dirt+=np.exp(-((edge-14.7)/.74)**2)*(.14+.048*grit)
    if actor==B.RED:
        # Uncovered urethane has gone amber down the narrow ridges on
        # either side of the string track. Leave the rounded backs clean.
        dirt+=np.exp(-((edge-5.7)/1.92)**2)*(.224+.055*cloud+.061*grit)
        # Gum on the torn edges of the three strips. The breaks do not
        # cross the entire tape, even where the cloth underlay does.
        for j,(start,end) in enumerate(REPAIRS):
            for deg,sn in ((start,1.),(end,-1.)):
                for section in (-14.,-8.5,8.5,14.):
                    pos=deg+sn*rng.uniform(.05,.51)
                    patch(dirt,deg-sn*.24,section,1.3,4.21,.02,rng.uniform(.56,.84),1.61,.31)
                    for n in range(4):
                        patch(cut,pos,section+rng.normal(0,.81),rng.uniform(.24,.65),
                              rng.uniform(.64,2.53),.0,rng.uniform(.4,.99),1.75,.64)
            for n in range(8):
                sec=rng.choice((-1,1))*rng.uniform(9.,15.)
                patch(cut,rng.uniform(start,end),sec,rng.uniform(.43,1.73),
                      rng.uniform(.18,.71),rng.uniform(.1,.46),.93,1.74,.46)
            patch(dirt,(start+end)*.5,-14.,9.4,6.4,.11,.29 if j==0 else .17,1.,.26)
        for da,k in ((-.52,1),(1.62,-1)):
            patch(dirt,264.1+da,-8.73,7.8,1.02,.22,.93,1.82,.36)
            for n in range(10):
                patch(cut,264.1+da+rng.normal(0,1.51),-8.2+rng.normal(0,1.14),
                      rng.uniform(.51,3.4),rng.uniform(.12,.35),.23+.037*k,.84,1.47,.34)
        # Fine black scuffs and the white scratch tails of a long slide.
        for a,u,tilt in ((346.,-5.83,.11),(79.,-12.46,.21),(258.,-6.2,-.10)):
            for n in range(16):
                shift=rng.normal(0,6.4)
                p=u+tilt*shift+rng.normal(0,1.27)
                patch(cut,a+shift*360/LENGTH,p,rng.uniform(2.,7.4),
                      rng.uniform(.12,.38),tilt+rng.normal(0,.07),.98,2.3,.52)
        # Nicks near the T and leading-edge pecks down to graphite.
        for angle,arc,rad in ((186.2,-14.5,3.8),(146.,-13.2,1.7),
                              (154.,16.3,1.4),(88.,-15.1,1.65),(212.,-15.2,1.9),
                              (313.,-5.7,1.5),(319.,4.5,1.4),(303.,5.,1.15)):
            patch(cut,angle,arc,rad,.79,-.24,.95,2.3,.66)
            for i in range(7):
                patch(cut,angle+rng.normal(0,1.05),arc+rng.normal(0,1.21),
                      rng.uniform(.4,1.9),rng.uniform(.1,.55),-.18,.95,2.4,.70)
    image=bpy.data.images.new('RACKET_'+actor[0]+'_Rail_wear',width=w,height=h,alpha=False)
    image.colorspace_settings.name='Non-Color'
    rgba=np.stack([dirt,cut,grain,np.ones_like(dirt)],axis=2)
    image.pixels.foreach_set(np.clip(rgba,0.,1.).astype('f').ravel())
    image.update()
    image.pack()
    return image

def abrasions():
    """The optional CC0 scratch sheet only breaks up the top resin film."""
    from pathlib import Path
    if not (Path(os.environ['FILM_ROOT'])/'assets'/'supply'/'RACKET.json').exists():return None
    import assets,supplied
    def load_map(name):
        tex=assets.image(assets.info(name)['files']['opacity'],'Non-Color')
        if tex.users==0:tex.name='RACKET_R_Clearcoat_hairlines'
        return tex
    def etched_fallback():
        return None
    return supplied.take('RACKET',load_map,etched_fallback)

class Surface:
    """Small shader helpers. All spatial variation is in the rest mesh."""
    def __init__(self,m):
        self.tree=m.node_tree
        self.shader=self.tree.nodes.get('Principled BSDF')
    def node(self,kind):
        return self.tree.nodes.new('ShaderNode'+kind)
    def layout(self):
        # Trace upstream so the saved graph is editable, including on
        # materials where the CC0 map has been replaced by the fallback.
        upstream={n:[] for n in self.tree.nodes}
        for link in self.tree.links:
            upstream[link.to_node].append(link.from_node)
        depths={}
        def visit(n,depth):
            if depths.get(n,-1)>=depth:return
            depths[n]=depth
            for source in upstream[n]:visit(source,depth+1)
        self.shader.location=(0,300)
        self.tree.nodes.get('Material Output').location=(350,300)
        visit(self.shader,0)
        columns={}
        for n,d in depths.items():
            if d>0:columns.setdefault(d,[]).append(n)
        heights={'TEX_IMAGE':375,'TEX_NOISE':490,'TEX_COORD':302,
                 'ATTRIBUTE':297,'MIX_RGB':239,'VECT_MATH':355}
        for d,column in columns.items():
            sizes=[heights.get(n.type,260) for n in column]
            y=sum(sizes)/2
            for n,h in zip(column,sizes):
                n.location=(-320*d,y)
                y-=h
    def set(self,dest,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,dest)
        else:dest.default_value=value
    def put(self,key,value):
        self.set(self.shader.inputs[key],value)
    def calc(self,op,a,b,c=None):
        n=self.node('Math')
        n.operation=op
        self.set(n.inputs[0],a)
        self.set(n.inputs[1],b)
        if c is not None:self.set(n.inputs[2],c)
        return n.outputs[0]
    def madd(self,a,b,c):
        return self.calc('MULTIPLY_ADD',a,b,c)
    def mix(self,t,a,b):
        n=self.node('MixRGB')
        for j,val in enumerate((t,a,b)):
            self.set(n.inputs[j],srgb(val) if isinstance(val,str) else val)
        return n.outputs[0]
    def noise(self,coord,scale,detail=2.5):
        n=self.node('TexNoise')
        self.set(n.inputs['Vector'],coord)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.61
        return n.outputs[0]
    def multiply(self,coord,vec):
        n=self.node('VectorMath')
        n.operation='MULTIPLY'
        self.set(n.inputs[0],coord)
        self.set(n.inputs[1],vec)
        return n.outputs[0]
    def map(self,coord,image):
        n=self.node('TexImage')
        n.image=image
        self.set(n.inputs[0],coord)
        return n.outputs[0]
    def bump(self,height,dist,strength=.42):
        n=self.node('Bump')
        self.set(n.inputs['Height'],height)
        n.inputs['Strength'].default_value=strength
        n.inputs['Distance'].default_value=dist*MM
        self.put('Normal',n.outputs[0])
        self.put('Coat Normal',n.outputs[0])

def varnish(mat,mask,scratches,actor,kind):
    graph=Surface(mat)
    uv=graph.node('TexCoord').outputs['UV']
    mapped=graph.map(uv,mask)
    color=graph.node('SeparateColor')
    graph.set(color.inputs[0],mapped)
    soil,chip,pits=color.outputs[:3]
    coord=graph.multiply(uv,(LENGTH*.001,PERIM*.001,1.0))
    # Mask from a 0.5 m library patch. Follow the local direction of wear.
    if scratches:
        s=graph.map(graph.multiply(coord,(2,2,1)),scratches)
    else:
        fine=graph.noise(graph.multiply(coord,(.08,1,1)),5530)
        s=graph.calc('MAXIMUM',0,graph.madd(fine,3.7,-2.22))
    cut=graph.madd(s,.44,chip)
    soil_gain=.60 if kind=='trough' else (.62 if kind=='edge' and actor==B.TEAL else 1.08)
    dust=graph.madd(soil,soil_gain,0.)
    base=tuple(mat.diffuse_color)
    paint=graph.mix(dust,base,'674526' if actor==B.RED else '303638')
    below='332F2D' if kind!='band' else 'DBC7A6'
    graph.put('Base Color',graph.mix(cut,paint,below))
    rough=graph.madd(pits,.235,graph.shader.inputs['Roughness'].default_value-.104)
    rough=graph.madd(soil,.17,rough)
    graph.put('Roughness',graph.madd(cut,.18,rough))
    graph.put('Coat Roughness',graph.madd(cut,.42,graph.madd(pits,.212,.054)))
    coat=graph.shader.inputs['Coat Weight'].default_value
    graph.put('Coat Weight',graph.madd(cut,-coat*.89,coat))
    graph.bump(graph.madd(pits,.11,graph.madd(cut,-1,0.)),.146,.72)
    if actor==B.TEAL and kind in ('resin','edge'):
        # Satin silver brushed along the rim, under a clear top coat.
        # The tangent is continuous even around the turned shoulder.
        tangent=graph.node('Tangent')
        tangent.direction_type='UV_MAP'
        tangent.uv_map='RACKET_rail'
        graph.put('Tangent',tangent.outputs[0])
        graph.put('Anisotropic',.63)
    color.label='Dirt / chips / grain'
    graph.layout()

def wrap_map(actor):
    """Staggered perforations, handling grime and spots burnished smooth
    by the thumb. UVs run along the entire unwound length of one tape."""
    w,h=WRAP_SIZE
    red=actor==B.RED
    gen=np.random.default_rng(SEED[actor]+54)
    u=(np.arange(w,dtype='f')[None,:]+.5)/w*(TURNS+1)
    f=(np.arange(h,dtype='f')[:,None]+.5)/h
    a=u*tau*(1 if red else -1)+(.72 if red else 2.10)
    v=(np.maximum(0,u-1)*(1-f)+np.minimum(u,TURNS)*f)*PITCH+GRIP_LOW
    rand=gen.normal(0,1,(h,w)).astype('f')
    def smear(x,y,noise):
        out=np.zeros_like(rand)
        for i in range(1,6):
            out+=np.roll(noise,(i*x,i*y),(0,1))
        return out/2.24
    rag=.36*smear(0,1,rand)+.43*smear(1,1,rand)+.31*rand
    # The finger shines the middle of one turn across the spiral.
    thumb=1.94 if red else -1.7
    side=np.sin(.5*(a-thumb))*2*R
    distance=(side/10.)**2+((v-(37 if red else 31)-.46*side)/16.4)**2
    polish=np.clip(1.65-1.02*distance+.13*rag,0.,1.)
    pores=np.zeros_like(rand)
    for j in range(5):
        dx=(np.mod(u*PORES_PER_ROW+j*.47+.23,1)-.5)*(tau*R/PORES_PER_ROW)
        dy=(f-.5)*PITCH-(j-2)*3.06
        d=((dx+.19*dy)**2+dy**2)**.5
        pores+=np.clip((.66-d)*3.87+.049*rag,0.,1.)
    # Fills of greasy dust are confined to the hand and overlapped edges.
    pores*=np.clip(1.-.37*polish+.07*rag,0.,1.)
    dirt=.07+.32*polish+.065*rag+np.maximum(.29-v*.002,0)*(.54+.4*np.cos(a-1.94))
    dirt+=.27*np.exp(-((f-.025)/.092)**2)+.19*np.exp(-((f-.970)/.12)**2)
    dirt+=np.maximum(0,1.-np.abs((v-76)/4.0))*.12
    dirt*=1+.28*np.cos(v*.39-.47*np.cos(a))
    rgba=np.stack((dirt,pores,polish,np.ones_like(rand)),axis=2)
    image=bpy.data.images.new('RACKET_'+actor[0]+'_Overgrip_wear',width=w,height=h,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(np.clip(rgba,0.,1.).astype('f').ravel())
    image.update()
    image.pack()
    return image

def leather(mat,actor):
    g=Surface(mat)
    uv=g.node('TexCoord').outputs['UV']
    m=g.map(uv,wrap_map(actor))
    sep=g.node('SeparateColor')
    g.set(sep.inputs[0],m)
    dirt,pore,polish=sep.outputs[:3]
    grain=g.noise(g.multiply(uv,(tau*R*(TURNS+1),PITCH,1.)),2.7)
    color=g.mix(dirt,tuple(mat.diffuse_color),'241F1D' if actor==B.RED else '695F50')
    g.put('Base Color',g.mix(pore,color,'120F0D' if actor==B.RED else '574A3F'))
    rough=g.madd(grain,.265,.449)
    g.put('Roughness',g.madd(polish,-.33,rough))
    g.put('Coat Weight',g.madd(polish,.34,.036))
    g.put('Coat Roughness',g.madd(grain,.19,.15))
    g.bump(g.madd(pore,-1,g.madd(grain,.31,.22)),.39,.78)
    sep.label='Grime / perforations / polish'
    g.layout()

def small_finish(mat,kind):
    """Differentiate compressed tape, moulded polymer, painted stem,
    and spun metal, even when they are directly adjacent."""
    g=Surface(mat)
    rest=g.node('Attribute')
    rest.attribute_name='RACKET_Stock'
    coords=rest.outputs['Vector']
    grain=g.noise(coords,4.8 if kind in ('eyelet','rubbed','rim') else 2.36)
    smudge=g.noise(coords,.29)
    c=tuple(mat.diffuse_color)
    substrate='695E50' if kind in ('resin','edge','ring') else '3D3835'
    if kind in ('eyelet','rubbed','rim'):
        dirt=g.node('NewGeometry').outputs['Random Per Island']
        rough=g.madd(dirt,.15,g.shader.inputs['Roughness'].default_value-.08)
        g.put('Roughness',g.madd(grain,.23,rough))
        g.put('Base Color',g.mix(g.madd(dirt,.51,-.15),c,'877159'))
    else:
        rough=g.shader.inputs['Roughness'].default_value
        g.put('Roughness',g.madd(smudge,.353,rough-.1765))
        paint=g.mix(g.madd(smudge,.77,-.289),c,substrate)
        if kind in ('resin','edge','band','ring'):
            # Breaks of polish on the thin clear coat, drawn out along the
            # grain by a hand slipping between ferrule and lower handle.
            streak=g.noise(g.multiply(coords,(1.,1.,.091)),2.65,2.1)
            gouge=g.calc('MAXIMUM',0.,g.madd(streak,5.7,-3.94))
            grain=g.madd(gouge,-1.7,grain)
            paint=g.mix(g.madd(gouge,.80,0.),paint,'564D43')
        g.put('Base Color',paint)
        g.put('Coat Roughness',g.madd(grain,.21,.139))
    g.bump(grain,.043)
    g.layout()

def nylon(mat,actor,axis):
    """Waxy polyamide with a braided skin. The orientation map follows the
    turns over the return lips as well as each crimp.  Slightly duller at
    the heart of the bed, where the coating has worn through."""
    g=Surface(mat)
    attr=g.node('Attribute')
    attr.attribute_name='RACKET_Braid'
    coords=attr.outputs['Vector']
    split=g.node('SeparateXYZ')
    g.set(split.inputs[0],coords)
    length,around,stain=split.outputs[:3]
    # Counterwind two fine bundles. Their ridges die almost entirely
    # into the clear nylon coating.
    s=g.madd(length,11.72 if axis==0 else 12.31,0)
    first=g.calc('SINE',g.madd(around,4.,s),0)
    other=g.calc('SINE',g.madd(around,-4.,s),0)
    braid=g.madd(first,.5,g.madd(other,.5,0))
    fine=g.noise(coords,.73,2.3)
    haze=g.noise(coords,.048,1.6)
    g.put('Roughness',g.madd(fine,.202,g.madd(stain,.129,.147)))
    g.put('IOR',1.53)
    shade=g.madd(stain,1.00,g.madd(haze,.403,-.169))
    patina='544538' if actor==B.RED else '58584B'
    g.put('Base Color',g.mix(shade,tuple(mat.diffuse_color),patina))
    g.put('Coat Weight',g.madd(haze,.38,.232))
    g.put('Coat Roughness',g.madd(braid,.042,.145))
    g.bump(g.madd(braid,.48,fine),.033,.32)
    split.label='Length / phase / wear'
    g.layout()

def palette(actor,holes,scratches):
    red=actor==B.RED
    prefix='RACKET_'+actor[0]+'_'
    desc=dict(
        resin=('E4D5B8',.215,.113,.90) if red else ('C9CBC9',.29,.37,.75),
        edge=('EEE1C2',.191,.21,.90) if red else ('EBF0ED',.247,.30,.84),
        trough=('DED0B6',.39,.10,.24) if red else ('8F9799',.44,.45,.27),
        foil=('BA925A',.216,.62,.58) if red else ('828887',.26,.64,.53),
        band=('C52327',.29,.03,.30),
        eyelet=('272829',.43), rim=('393838',.32),
        rubbed=('635A50',.55), carbon=('343437',.42,.18),
        strings=('E6DDCB' if red else 'C9C9C2',.38,.01,.12),
        cross=('CEC9BE' if red else 'C6C6BF',.36,.01,.12),
        ties=('B38C56',.46),
        grip=('35312F' if red else 'D9D5C9',.66),
        grip_seam=('242220' if red else 'B6AB98',.58),
        tape=('242426',.235,.06,.27), cap=('2F2D2A',.54),
        ring=('C9C7BC',.29,.65,.20))
    mats={k:finish_mat(prefix+k,*v) for k,v in desc.items()
          if k not in ('trough','foil') and (red or k not in ('band','ties'))}
    for k in ('tape','cap','ring','resin','edge','eyelet','rubbed','rim'):
        small_finish(mats[k],k)
    if red:small_finish(mats['band'],'band')
    leather(mats['grip'],actor)
    for axis,key in enumerate(('strings','cross')):nylon(mats[key],actor,axis)
    if red:nylon(mats['ties'],actor,1)
    mask=surface_map(actor,holes)
    rail=dict(mats,stem=mats['resin'],seat=mats['edge'],collar=mats.get('band',mats['resin']))
    for k in ('resin','edge','trough','foil','band') if red else ('resin','edge','trough','foil'):
        m=finish_mat(prefix+'Rail_'+k,*desc[k])
        varnish(m,mask,scratches,actor,k)
        rail[k]=m
    return mats,rail

def lag_samples(actor,samples):
    """Keep every shared sample and resolve the extrema of the rebound
    even when they fall between whole frames at normal speed."""
    yield samples[0]
    for a,b in zip(samples,samples[1:]):
        dt=B.now(b[0])-B.now(a[0])
        if dt>SETTLE_STEP and (a[1] or b[1]):
            count=ceil(dt/SETTLE_STEP)
            for i in range(1,count):
                f=B.mix(a[0],b[0],i/count)
                yield (f,*B.give(actor,B.now(f)))
        yield b

def pocket_samples(actor,samples):
    """Retain every strike sample. Refine only intervals where B.give
    first engages or releases the bed between adjacent shutter samples.
    Otherwise a chord between samples can dent it nearly a mm too early."""
    refined=[samples[0]]
    for a,b in zip(samples,samples[1:]):
        if bool(a[2])!=bool(b[2]):
            off,on=(a[0],b[0]) if b[2] else (b[0],a[0])
            for _ in range(20):
                f=(on+off)*.5
                if B.give(actor,B.now(f))[1]:on=f
                else:off=f
            if a[0]+.0103<off<b[0]-.0103:
                refined.append((off,*B.give(actor,B.now(off))))
        refined.append(b)
    return refined

# A pulse travels across a tensioned bed in a few tenths of a millisecond.
# Relative to the middle, an annulus first takes less of the load, and is
# then a little slower to recover. The returning pulse rings down in the
# outer mesh. These are offsets in mm, indexed in ms from the same hit.
RING=((-1.55,0.),(-.82,-.59),(0.,0.),(.58,.28),(1.23,.47),(1.92,.285),
      (2.45,0.),(2.91,-.53),(3.41,.38),(3.91,-.265),(4.46,.19),(5.,-.129),
      (5.58,.089),(6.11,-.055),(6.63,.032),(7.08,-.015),(7.58,0.))

def nearest_strike(actor,t):
    return min((tt for tt,s in zip(B.CONTACT_TIMES,B.STROKES) if s[1]==actor),
               key=lambda tt:abs(tt-t))

def ring_value(actor,t):
    dt=(t-nearest_strike(actor,t))*1000.
    return B.pchip(RING,dt)[0]

def ring_samples(actor,samples):
    # Subdivide in story seconds on either side of the common strike
    # sample. Avoid merging keys across the 0.01-frame Blender threshold.
    fs={s[0] for s in samples if s[0]==round(s[0])}
    for f,lag,depth in samples:
        if depth<B.DENT-.0000001:continue
        tc=nearest_strike(actor,B.now(f))
        for offset,_ in RING:
            stamp=B.local(B.SHOT,tc+offset*.001)
            if min(abs(v-stamp) for v in fs)>.0104:
                fs.add(stamp)
    extrema=tuple(fs)
    fs.update(f for f,lag,depth in samples if all(abs(v-f)>.0104 for v in extrema))
    for f in sorted(fs):
        yield f,ring_value(actor,B.now(f))

def bow_value(actor,t):
    # The centre of the shaft unbends a few ms before the mass at the
    # far end. Express the resulting curvature as a difference of lags.
    return .84*(B.give(actor,t+.0032)[0]-B.give(actor,t)[0])

def flex_curves(keys,actor):
    """Match the physical tangent in story time. Use native Bezier handles
    so the snap is the same at both replay speeds, including subframes."""
    if not keys.animation_data or not keys.animation_data.action:return
    action=keys.animation_data.action
    for curve in action.fcurves:
        if 'Ring' in curve.data_path:
            value=ring_value
            scale=1.
        elif 'Bow' in curve.data_path:
            value=bow_value
            scale=.002
        else:
            axis=1 if 'Pocket' in curve.data_path else 0
            scale=(B.FLEX,B.DENT)[axis]
            value=lambda a,t:B.give(a,t)[axis]
        points=curve.keyframe_points
        coords=[tuple(p.co) for p in points]
        for i,key in enumerate(points):
            x,y=coords[i]
            left=coords[max(0,i-1)]
            right=coords[min(len(coords)-1,i+1)]
            if left[1]==y==right[1]:continue
            t=B.now(x)
            dt=.000001
            derivative=(value(actor,t+dt)-value(actor,t-dt))/(2*dt)
            slope=derivative*B.speed(B.SHOT,x)/(B.FPS*scale)
            def handle(k,v):
                h=(k-x)/3
                # Respect turnarounds and sections at rest.
                return x+h, max(min(y,v),min(max(y,v),y+h*slope))
            key.interpolation='BEZIER'
            key.handle_left_type=key.handle_right_type='FREE'
            key.handle_left=handle(*left)
            key.handle_right=handle(*right)
        curve.update()

def pocket_weight(y,z):
    """Finite patch load on a tensioned bed. Match B.dish_factor at the
    centre and support. Inside, the local response is approximately log
    in radius. Round the patch where two mains cradle the leather nose.
    All dimensions here are in mm in the rest configuration."""
    wide=B.dish_factor(y*MM,z*MM)
    if not wide:return 0.
    rr=y*y+(z-BED)**2
    r2=(y/(W-DEPTH))**2+((z-BED)/(H-DEPTH))**2
    if r2>=.986:return 0.
    # Within a few mesh spacings the load is circular. Away from the
    # contact patch the boundary condition is the inner ellipse.
    q=B.mix(rr/116**2,r2,B.ramp(rr,15**2,76**2))
    local=1.-log1p(350*q)/log1p(350.)
    w=B.mix(wide,local,.91)
    # Apply the same shear to both strands of each crossing. The
    # centre cross is already crimped slightly towards the cork.
    shoulder=max(0.,rr-1)*(.0098+.00065*rr)
    return max(w,1.-shoulder/(B.DENT/MM))*B.sat((.986-r2)*12)

def flex(obj,actor,verts,mode):
    """Separate shaft and bed responses on the shared clock."""
    if mode=='grip':return
    obj.shape_key_add(name='Rest')
    keys=obj.data.shape_keys
    keys.name=obj.name+'_Flex'
    xyz=np.array(verts,dtype=np.float32)*MM
    weights=np.ones(len(xyz),dtype=np.float32)
    if mode=='shaft':
        weights[:]=[B.shaft_factor(z*MM) for x,y,z in verts]
    if mode=='frame':
        # The integrated socket blends smoothly into a rigidly translating rail.
        weights[:]=[B.mix(B.shaft_factor(z*MM),1.,B.ramp(z,NECK-15,NECK-7))
                    for x,y,z in verts]
    samples=[(f,*B.give(actor,t)) for f,t in B.strike_frames()]
    def mode_key(label,w,d):
        k=obj.shape_key_add(name=label,from_mix=False)
        k.slider_min=-2
        k.slider_max=2
        moved=xyz.copy()
        moved[:,0]-=w*d
        k.data.foreach_set('co',moved.ravel())
        return k
    def shape(label,w,d,j):
        k=mode_key(label,w,d)
        if any(s[j] for s in samples):
            for s in (pocket_samples if j==2 else lag_samples)(actor,samples):
                k.value=s[j]/d
                k.keyframe_insert(data_path='value',frame=s[0])
    shape('Shaft',weights,B.FLEX,1)
    if mode=='frame' and any(s[1] for s in samples):
        # Both derivatives vanish at the ends of the working length.
        u=np.clip((xyz[:,2]/MM-TOP-FERRULE)/(NECK-16.-TOP-FERRULE),0.,1.)
        k=mode_key('Bow',16*(u*(1-u))**2,.002)
        for f,lag,dent in lag_samples(actor,samples):
            k.value=bow_value(actor,B.now(f))/.002
            k.keyframe_insert(data_path='value',frame=f)
    if mode=='bed':
        # The nominal weighting radius sits midway through the section.
        # Clamp the final millimetres right up against the liner to zero.
        weights[:]=[pocket_weight(y,z) for x,y,z in verts]
        shape('Pocket',weights,B.DENT,2)
        if any(s[2] for s in samples):
            # No residual motion at the cork or inside the grommets.
            k=mode_key('Ring',4*weights*(1-weights),MM)
            for f,v in ring_samples(actor,samples):
                k.value=v
                k.keyframe_insert(data_path='value',frame=f)
    B.linear(keys)
    flex_curves(keys,actor)
    if keys.animation_data and keys.animation_data.action:
        keys.animation_data.action.name=obj.name+'_Impact'

class Batch:
    """Join small details by kind while authoring, with material per face."""
    def __init__(self):
        self.v=[]; self.f=[]; self.ids=[]
        self.mat={}
        self.uv=[]
        self.braid=[]
    def point(self,p):
        self.v.append(tuple(p))
        return len(self.v)-1
    def row(self,points):
        return [self.point(p) for p in points]
    def face(self,f,mat):
        self.f.append(tuple(f))
        self.ids.append(self.mat.setdefault(mat,len(self.mat)))
    def strip(self,one,two,mat,closed=True):
        n=len(one)
        for j in range(n if closed else n-1):
            k=(j+1)%n
            self.face((one[j],one[k],two[k],two[j]),mat)
    def clear_drill_cores(self):
        # Discard construction points inside the sleeve and socket cuts.
        ids=sorted({v for f in self.f for v in f})
        remap={v:q for q,v in enumerate(ids)}
        self.v=[self.v[i] for i in ids]
        self.uv=[self.uv[i] for i in ids]
        self.f=[tuple(remap[v] for v in face) for face in self.f]
    def finish(self,actor,kind,mats,mode='hoop'):
        if not self.f:return
        name='RACKET_'+actor[0]+'_'+kind
        data=bpy.data.meshes.new(name)
        data.from_pydata((np.asarray(self.v)*MM).tolist(),[],self.f,shade_flat=False)
        for mat in self.mat:data.materials.append(mats[mat])
        data.polygons.foreach_set('material_index',np.asarray(self.ids,dtype=np.int32))
        if self.braid:
            attr=data.attributes.new('RACKET_Braid','FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',np.asarray(self.braid,dtype='f').ravel())
        elif kind!='Overgrip':
            # Rest millimetres. Generated coordinates would change size on
            # the stem because it shares a bounding box with the whole head.
            attr=data.attributes.new('RACKET_Stock','FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',np.asarray(self.v,dtype='f').ravel())
        if kind=='Overgrip':
            uv=data.uv_layers.new(name='RACKET_Wrap')
            points=np.ascontiguousarray(self.uv,dtype='f')
            refs=np.empty(len(data.loops),dtype='i')
            data.loops.foreach_get('vertex_index',refs)
            uv.data.foreach_set('uv',points[refs].ravel())
        elif self.uv:
            # Unwrap UVs per face over both seams without duplicating vertices.
            uv=data.uv_layers.new(name='RACKET_rail')
            coords=np.array(self.uv,dtype='f')%1.
            loops=np.empty(len(data.loops),dtype='i')
            data.loops.foreach_get('vertex_index',loops)
            counts=np.asarray([len(f) for f in self.f],dtype='i')
            starts=np.cumsum(counts)-counts
            tc=coords[loops]
            tc-=np.rint(tc-tc[np.repeat(starts,counts)])
            uv.data.foreach_set('uv',tc.ravel())
        data.update()
        obj=bpy.data.objects.new(name,data)
        B.collection('RACKET').objects.link(obj)
        B.attach(obj,actor,'GRIP')
        flex(obj,actor,self.v,mode)
        return obj

def polar(a):
    s,c=sin(a),cos(a)
    p=V((0,W*s,BED+H*c))
    t=V((0,W*c,-H*s)).normalized()
    return p,t,X.cross(t)

def section(a,x,d):
    p,t,n=polar(a)
    return p+X*x-n*d

def speed(a):
    return hypot(W*cos(a),H*sin(a))

def rim_tangent(actor):
    g,q=B.salute(actor)
    v=q.inverted() @ (V(B.SALUTE)-g)
    return atan2(v.y*H,(v.z-B.BED)*W)%tau

def drill_plan():
    """Intersect each real chord with the inside. Share a dual ferrule
    where a main and a cross would require overlapping drill holes."""
    ends=[]
    for axis,grid in enumerate((XGRID,ZGRID)):
        for i,p in enumerate(grid):
            u=p if not axis else p-BED
            lo,hi=0.,pi/2
            for j in range(32):
                mid=(lo+hi)/2
                v=section(mid,0,DEPTH)
                if (abs(v[axis+1]-axis*BED)<abs(u))!=bool(axis):lo=mid
                else:hi=mid
            for side in (-1,1):
                y,z=(u,side) if not axis else (side,u)
                a=mid if z>0 else pi-mid
                ends.append((a%tau if y>=0 else (-a)%tau,(axis,i,side)))
    groups=[]
    for a,key in sorted(ends):
        if groups and (a-groups[-1][-1][0])*speed(a)<1.9:
            groups[-1].append((a,key))
        else:groups.append([(a,key)])
    assert len(groups)==N_HOLES, len(groups)
    angles={}
    holes=[]
    for group in groups:
        angle=sum(v for v,k in group)/len(group)
        holes.append((angle,len(group)>1 or any(key in TIES.values() for _,key in group)))
        for v,key in group:angles[key]=angle
    return holes,angles

def lathe(batch,profile,n=40,factor=None,closed=True,offset=(0,0,0)):
    """Profile samples (z,r,material to next). Bottom to top on outside."""
    prev=None
    for i,(z,r,m) in enumerate(profile):
        ring=[]
        for j in range(n):
            a=tau*j/n
            h=r*(factor(a,z) if factor else 1)
            ring.append(batch.point((h*cos(a)+offset[0],h*sin(a)+offset[1],z+offset[2])))
        if i:batch.strip(prev,ring,col)
        elif closed:batch.face(ring[::-1],m)
        prev,col=ring,m
    if closed:batch.face(ring,col)

def repair(actor,a):
    if actor==B.RED:
        for i,(start,end) in enumerate(REPAIRS):
            if radians(start)<=a<radians(end):
                return i
    return None

def frame_mat(actor,a,j):
    if repair(actor,a)!=None:return 'band'
    if j<3:return 'trough'
    if j in (17,23):return 'foil'
    if actor==B.RED and j in (9,31):return 'foil'
    # TEAL's satin silver is exposed on both turned shoulders, above
    # the outer returns and on the narrow round next to the black liners.
    if actor==B.TEAL and j in (10,11,12,15,16,24,25,26,27,28,32):return 'edge'
    if j in (7,8,9,31,30,29):return 'edge'
    return 'resin'

def drill_hole(batch,a,rows,opening,actor):
    """A pair of annuli cut into the flats, connected by the actual bore."""
    p,t,n=polar(a)
    rings=[]
    for ib,d in ((0,TROUGH),(HALF,DEPTH)):
        # The rim of the second patch runs in the opposite direction in X.
        edge=[rows[k][ib+j] for k,j in (
            (0,0),(0,1),(0,2),(0,3),(1,3),(2,3),
            (3,3),(3,2),(3,1),(3,0),(2,0),(1,0))]
        ring=[]
        for index in range(len(edge)):
            phi=tau*index/N_DRILL-3*pi/4
            w=X*cos(phi)*(-1 if ib else 1)+t*sin(phi)
            ring.append(batch.point(p+w*opening-n*d))
            u=a+w.dot(t)*opening/speed(a)
            v=w.x*opening
            batch.uv.append((u/tau,.5-v/PERIM if ib else v/PERIM))
        batch.strip(edge,ring,frame_mat(actor,a,ib))
        rings.append(ring)
    r,s=rings
    batch.strip(r,[s[(3-j)%N_DRILL] for j in range(N_DRILL)],'carbon')

def cross_norm(j):
    """Outward vector in section coordinates."""
    verts=len(PROFILE)
    dx,dd=V(PROFILE[(j+1)%verts])-V(PROFILE[j-1])
    return V((dd,-dx)).normalized()

def hoop(actor,holes):
    rail=Batch()
    samples=[]
    for a,shared in holes:
        da=2.24/speed(a)
        samples.extend((a+d*da,'start' if d==-1 else 'hole',shared) for d in (-1,-1/3,1/3,1))
    # Four rows per drill. Join patches across short stretches of moulding.
    # A repair edge gets extra rows for the raised lip and overlap.
    edges=[radians(x) for span in REPAIRS for x in span] if actor==B.RED else []
    for j,(a,shared) in enumerate(holes):
        b=holes[(j+1)%len(holes)][0]
        if b<a:b+=tau
        l=a+2.24/speed(a); h=b-2.24/speed(b)
        seams=[s for s in edges if l<s<h]
        if seams:
            for s in seams:
                for offset in (-1.23,-.72,-.35,-.12,0.,.12,.35,.72,1.23):
                    samples.append((s+offset/speed(s),'plain',False))
        elif l<pi<h or l<tau<h:
            m=pi if l<pi<h else tau
            for v in (-1.25,0,1.25):samples.append(((m+v/speed(m))%tau,'plain',False))
        else:
            num=int((h-l)*speed(a)/3.1)
            for i in range(num):samples.append((l+(h-l)*(i+1)/(num+1),'plain',False))
    samples.sort()
    opening=next(i for i,q in enumerate(samples) if q[0]==pi)-2
    # Pin the outer rails on both faces at the exact salute angle, including
    # when the point lies longitudinally between two drill vertices.
    land={min(range(len(samples)),key=lambda i:abs(samples[i][0]-aq)):aq
          for aq in (rim_tangent(actor),pi/2,3*pi/2)}
    rows=[]
    normals=[cross_norm(j) for j in range(len(PROFILE))]
    for i,(a,k,shared) in enumerate(samples):
        row=[]
        e=min(edges,key=lambda ed:abs(a-ed)) if edges else -1
        gap=abs(a-e)*speed(a)
        on=repair(actor,a)!=None
        for j,(x,d) in enumerate(PROFILE):
            angle=a
            if actor==B.TEAL:x=section_x(angle,j,x)
            # Outer rails flare down beside the two centre main exits to
            # fair into the socket without blocking the string paths.
            y0=W*sin(a)
            if abs(a-pi)<.23 and j%HALF>3 and d<5:
                d-=12.0*max(0,1-hypot(y0,3.2)/18.4)**2.62*B.smooth((abs(x)-1.86)/1.27)*B.smooth(1-d/6.5)
            if i in land and j%HALF>3:
                angle=B.mix(a,land[i],B.smooth((abs(x)-1.86)/.93))
            if on or gap<1.6:
                band=B.smooth((abs(x)-1.86)/1.)
                lift=(.26+.044*sin(106*a+1.25*j)+.034*cos(63*a-.5*j))
                # Thickened and slightly curled at the ends. Keep the
                # rubber liners seated on the original flat drill faces.
                theta=tau*j/len(PROFILE)
                overlap=.5+.5*cos(theta+8.7*e)
                lift+=B.ramp(gap,1.19,.22)*(.122+.281*overlap)
                lift*=band*B.ramp(gap,-.098,.18) if on else 0.
                lean=.66*sin(theta+e)+.123*sin(j*3.7+e*21)
                # Fade the skew before the nearest drilling at the T.
                angle+=band*lean*B.ramp(gap,1.54,.08)/speed(a)
                x+=lift*normals[j].x
                d+=lift*normals[j].y
            row.append(rail.point(section(angle,x,d)))
            rail.uv.append((angle/tau,ARC[j]/PERIM))
        rows.append(row)
    for i,(a,k,shared) in enumerate(samples):
        ii=(i+1)%len(samples)
        end=samples[ii][0] if ii else tau
        if k=='start':
            drill_hole(rail,(a+samples[i+3][0])/2,rows[i:i+4],1.38 if shared else 1.18,actor)
        cut=k=='start' or (k=='hole' and samples[ii][1]=='hole')
        for j in range(len(PROFILE)):
            if cut and (j%HALF)<3:continue
            if opening<=i<opening+4 and (j<THROAT_RIGHT or j>=len(PROFILE)+THROAT_LEFT):
                continue
            b=(j+1)%len(PROFILE)
            rail.face((rows[i][j],rows[i][b],rows[ii][b],rows[ii][j]),frame_mat(actor,.5*(a+end),j))
    join_socket(rail,rows,opening,actor)
    rail.clear_drill_cores()
    return rail

def eyelets(holes,actor):
    """The liner is open all the way through. The loose barrel has a
    running clearance in the drilled carbon, with two rolled-in ends."""
    batch=Batch()
    rng=Random(SEED[actor]+347)
    for i,(a,shared) in enumerate(holes):
        p,t,n=polar(a)
        r=1.30 if shared else 1.10
        bore=1.02 if shared else .85
        rub=i in SCUFFED[actor]
        turn=rng.uniform(.0,tau)
        high=rng.uniform(-.044,.040)-(.076 if i in (26,49) else 0.)
        dia=rng.uniform(-.02,.02)
        # Depth from the rail, radius normal to the bore, material out.
        profile=((9.21,bore+.04,'eyelet'),(9.32,bore+.126,'rim'),
                 (9.34,r+.112,'rim'),(9.22,r+.23,'eyelet'),
                 (9.02,r+.299,'eyelet'),(8.60,r+.342,'eyelet'),
                 (8.518,r+.31,'eyelet'),(8.51,r,'eyelet'),
                 (2.0998,r,'eyelet'),(2.099,r+.322,'eyelet'),
                 (2.02,r+.378,'eyelet'),(1.71,r+.367,'rim'),
                 (1.50,r+.254,'rim'),(1.438,r+.079,'eyelet'),
                 (1.52,bore+.09,'eyelet'),(1.90,bore,'eyelet'),
                 (8.96,bore,'eyelet'))
        for j,(d,r0,mat) in enumerate(profile):
            ring=[]
            for k in range(N_LIP):
                ang=tau*k/N_LIP
                scuff=max(0.,cos(ang-turn))**3 if rub else 0.
                blend=B.ramp(d,8.6,9.2)
                open_edge=B.ramp(d,2.05,1.5)
                wear=blend*scuff
                depth=d+high*blend-.202*wear+.018*open_edge*sin(3*ang+turn)
                radius=r0+dia*blend-.113*wear*B.ramp(r0,bore,bore+.32)
                ring.append(batch.point(p-n*depth+(X*cos(ang)+t*sin(ang))*radius))
            if not j:first=ring
            elif rub and j in (1,2,3,4,5,12,13):
                for k in range(N_LIP):
                    l=(k+1)%N_LIP
                    pale=cos(tau*(k+.5)/N_LIP-turn)>.44
                    batch.face((prev[k],prev[l],ring[l],ring[k]),'rubbed' if pale else last)
            else:batch.strip(prev,ring,last)
            prev,last=ring,mat
        batch.strip(prev,first,last)
    return batch

def thread_x(i,j,axis):
    # 0.7 mm round cord. On the centre cross the crown of the braid is
    # tangent to the sphere of the cork, not its centreline.
    sign=(-1 if (i+j+axis)%2 else 1)
    return -.398+sign*(NYLON+.002)

def grid_sites(actor,angles):
    # One shared spatial crossing for the two systems. Allow sub-millimetre
    # pull from the perfect grid in picked over areas of the bed.
    sites={}
    rng=Random(SEED[actor]+1)
    yoff=[rng.uniform(-.16,.16) for i in XGRID]
    zoff=[rng.uniform(-.14,.14) for z in ZGRID]
    for i,y in enumerate(XGRID):
        for j,z in enumerate(ZGRID):
            a=angles[0,i,1 if z>BED else -1]
            b=angles[1,j,1 if y>0 else -1]
            if a==b:continue
            if abs(z-BED)>abs(section(a,0,9.47).z-BED)-1:continue
            if abs(y)>abs(section(b,0,9.47).y)-1:continue
            r=hypot(y,(z-BED)*.8)
            w=B.ramp(r,8,35)*(1-B.ramp(r,76,103))
            # The last restring has been nudged sideways a little.
            oy=yoff[i]*(1+.6*sin(j*.37))
            oz=zoff[j]*(1+.6*cos(i*.29))
            if actor==B.RED:
                if i==6:oy+=1.19*max(0,1-abs(j-10)/7)
                if j==5:oz-=1.15*max(0,1-abs(i-12)/9)
                if i==13:oy-=1.02*max(0,1-abs(j-13)/6)
                if j==13:oz+=.85*max(0,1-abs(i-10)/6)
            else:
                if j==16:oz+=.48*max(0,1-abs(i-9)/7)
            sites[i,j]=(y+w*oy,z+w*oz)
    return sites

def chord(axis,i,angles,sites):
    """Free span, including both stretches sleeved through the frame."""
    a,b=(angles[axis,i,s] for s in (-1,1))
    def lead(a):
        return [section(a,LANE[axis],d) for d in (2.48,6.20,8.90,9.46)]
    head,tail=lead(a),lead(b)
    knots=[head[-1]]
    for (m,c),(y,z) in sites.items():
        if i==(m,c)[axis]:
            knots.append(V((thread_x(m,c,axis),y,z)))
    knots.append(tail[-1])
    path=head[:]
    for k,(start,stop) in enumerate(zip(knots,knots[1:])):
        sweet=(axis==1 and i==N_CROSS//2 and start.y<0<stop.y)
        if sweet:
            # Flatten against the leather for the centre millimetre.
            for x,y in ((-.684,-3.68),(-.493,-2.14),(-.354,-.89),
                        (-.350,0.),(-.346,.89),(-.25,2.14),(-.098,3.68)):
                path.append(V((x,y,BED)))
        else:
            # Taut side between two small localized kinks at the crosses.
            for f in (.085,.5,.915):
                p=start.lerp(stop,f)
                p.x=B.mix(start.x,stop.x, (.039 if f<.5 else .961 if f>.5 else .5))
                path.append(p)
        path.append(stop)
    path.extend(tail[-2::-1])
    return path

def return_loop(a,b,axis):
    """Bend over a pair of rounded lips in one of two independent lanes."""
    b=a+(b-a+pi)%tau-pi
    sign=1 if b>a else -1
    def elbow(q,sign):
        return [section(q+sign*step/speed(q),LANE[axis],depth) for step,depth in (
            (.015,2.10),(.082,1.74),(.19,1.46),(.36,1.25),(.59,1.10),(.87,1.04),(1.38,1.03))]
    entry,exit=elbow(a,sign),elbow(b,-sign)
    count=max(1,int(abs(b-a)*speed(a)/2.7))
    for j in range(1,count):
        f=B.mix(1.45/abs((b-a)*speed(a)),1-1.45/abs((b-a)*speed(b)),j/count)
        entry.append(section(B.mix(a,b,f),LANE[axis],1.025))
    return entry+exit[::-1]

def hitch(src,angles,chords):
    """Double half hitch wound on a neighbour, with a trimmed or long tail."""
    axis=src[0]
    host=TIES[src]
    h,k,side=host
    anchor=chords[h,k][::-side]
    # Begin on the exposed run of the host nylon, after the second lip.
    c=anchor[3]
    t=(anchor[5]-c).normalized()
    v=t.cross(X).normalized()
    u=v.cross(t)
    if axis:u=-u
    v=t.cross(u)
    a=angles[host]
    b=angles[src]
    result=return_loop(b,a,axis)
    result.extend(section(a,LANE[axis],d) for d in (2.48,7.2,8.96,9.49))
    # The two half hitches form a clove hitch on the host. Route the
    # long diagonal over both legs and tuck the cut end back underneath.
    # Mirror its winding to tuck the first loop away from the inner lip.
    if v.dot(polar(a)[2]) < 0:v=-v
    curve=[result[-1]]+[c+x*u+y*v+z*t for x,y,z in KNOT]
    if src in ((0,0,-1),(1,N_CROSS-1,1)):
        curve.extend(c+x*u+y*v+z*t for x,y,z in TAIL)
    # Smooth the dressing points while preserving the tucks.
    # The straight lengths retain the measured control points only.
    for i in range(len(curve)-1):
        p,q=curve[i:i+2]
        u0=p-curve[i-1] if i else q-p
        u1=curve[i+2]-q if i+2<len(curve) else q-p
        if i not in (5,6,17,18,29,30,31,32,33):
            result.append((p+q)*.5+(u0-u1)*.0625)
        result.append(q)
    return result

def lifted_braid(b,start,segment,pointing,axial,lift,curl,width):
    """Pull a split bundle straight from one face of the nylon. The
    root shares its edges with the host and deforms with that cord."""
    first=start+1+N_STRING*segment
    def get(i):
        v=[V(b.v[p]) for p in b.f[i]]
        c=sum(v,V())*.25
        a=(v[1]-v[0]).normalized()
        n=a.cross(v[3]-v[0]).normalized()
        return n.dot(pointing),c,n,a,n.cross(a)
    ix=max(range(first,first+N_STRING),key=lambda j:get(j)[0])
    _,c,n,side,along=get(ix)
    prev=b.f[ix]
    arc=b.braid[prev[0]][0]
    phase=((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))
    for i in range(10):
        t=i/9.
        root=(.12*t+lift*t*(1.73-.73*t))
        center=c+along*(axial*t*t)+n*root+side*(curl*t*t*t)
        tang=(along*(2*axial*t)+n*(.12+lift*(1.73-1.46*t))+side*(curl*3*t*t)).normalized()
        w=width*(1-.49*t**3)
        v=tang.cross(side).normalized()
        u=v.cross(tang)
        ring=b.row(center+w*(u*x+v*y) for x,y in phase)
        b.braid.extend((arc+abs(axial)*t,x*2.6,.45-.42*t) for x,y in phase)
        if i==0:
            # Replace the original quad with its four margins.
            b.f[ix]=(prev[0],prev[1],ring[1],ring[0])
            for k in (1,2,3):
                j=(k+1)%4
                b.face((prev[k],prev[j],ring[j],ring[k]),'strings')
        else:b.strip(prev,ring,'strings')
        prev=ring
    b.face(prev,'strings')

def string_tube(b,pts,axis,actor,knot_ends):
    """Swept normal sections. Keep the lead rib towards X through the
    long courses so the two cords actually touch at their crossings."""
    n=N_STRING
    start=len(b.f)
    prev=None
    first,last=knot_ends
    rho=NYLON
    length=0.
    for j,p in enumerate(pts):
        t=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
        if not j:u=X
        if first<=j<=last and abs(t.x)<.40:
            # Match the closest rib to X without twisting the tube at the
            # transition to the turns of the knot.
            z=t.cross(X).normalized()
            y=z.cross(t)
            phi=round(n*atan2(u.dot(z),u.dot(y))/tau)*tau/n
            u=cos(phi)*y+sin(phi)*z
        if abs(u.dot(t))>.999:u=Z if abs(t.z)<.75 else Y
        v=t.cross(u).normalized()
        u=v.cross(t)
        mat='strings' if axis==0 else 'cross'
        if actor==B.RED and axis==0 and j<first:mat='ties'
        if j:length+=(p-pts[j-1]).length
        r=hypot(p.y,.78*(p.z-BED))
        # The flattened fibres at a crossing catch chalk, especially on
        # the well-used centre of the bed. Age the fibres, never the air.
        # Leather and old court grime on the most worked strings.
        # Impact points cluster just tipward, along the long axis.
        side=p.y+.12*(p.z-BED)
        drift=.034*cos(.105*p.z+.059*p.y)+.023*sin(.038*p.y-.129*p.z)
        load=1-B.ramp(hypot(side,.72*(p.z-BED-8)),6,82)
        stain=STAIN_PEAK[actor]*load+.19*B.ramp(r,89,107)*(1.-B.ramp(r,108,112))
        stain+=drift+.039*cos(.0141*length)+.017*sin(.021*length)
        if actor==B.RED:
            stain+=.052*cos((p.y if not axis else p.z-BED)*.34+axis*.57)
            if axis==1:stain+=.069*(1-load)
        rub=B.ramp(abs(p.x+.398),.21,.35)
        if 3.<r<98. and first<j<last:
            # Distinguish the dull notches from the curved, rubbed tops.
            face=B.ramp(p.x,-.75,-.046)
            stain+=rub*(.021+.145*face+.062*cos(p.y*.265+p.z*.663))*(1-.34*load)
        if actor==B.RED:
            d=hypot(p.y-XGRID[DIRTY[0]],p.z-ZGRID[DIRTY[1]])
            stain+=.82*(1-B.ramp(d,1.24,4.71))
        # Components of the second coordinate are a local-angle sine.
        # Keep the phase continuous under interpolation across a seam.
        b.braid.extend((length,sin(tau*k/n)*pi,stain) for k in range(n))
        ring=b.row(p+rho*(u*cos(tau*k/n)+v*sin(tau*k/n)) for k in range(n))
        if prev:b.strip(prev,ring,mat)
        else:b.face(ring[::-1],mat)
        prev=ring
    b.face(ring,mat)
    if actor==B.RED:
        if axis==0:
            # A pair of short split ends on the old, amber tie.
            lifted_braid(b,start,0,-X+Z*.32,-1.78,.59,-.47,.101)
            lifted_braid(b,start,0,-X-Z*.86,-1.32,.81,.25,.081)
        else:
            # One picked cross under the sweet spot. Two lifted yarns
            # turn towards the throat. A third only just stands proud.
            m,j=DIRTY
            p=V((thread_x(m,j,axis),XGRID[m],ZGRID[j]))
            k=min(range(first,last),key=lambda q:(pts[q]-p).length_squared)
            lifted_braid(b,start,k,-X+Z*.74,3.01,.86,.81,.116)
            lifted_braid(b,start,k,-X-Z*.91,2.21,.47,-.37,.096)
            lifted_braid(b,start,k-1,-X,-1.56,.67,.51,.135)

def weave(angles,actor):
    """Two-piece stringing. No free edges at the grommets, including the
    four returns through occupied holes to make the end ties."""
    bed=Batch()
    sites=grid_sites(actor,angles)
    chords={(a,i):chord(a,i,angles,sites) for a,n in enumerate((N_MAIN,N_CROSS)) for i in range(n)}
    for axis,n in enumerate((N_MAIN,N_CROSS)):
        pts=hitch((axis,0,-1),angles,chords)[::-1]
        first=len(pts)
        for i in range(n):
            side=1 if i%2==0 else -1
            pts.extend(chords[axis,i][::side])
            if i+1<n:pts.extend(return_loop(angles[axis,i,side],angles[axis,i+1,side],axis))
        last=len(pts)
        pts.extend(hitch((axis,n-1,side),angles,chords))
        string_tube(bed,pts,axis,actor,(first,last))
    return bed


def join_socket(batch,rows,idx,actor):
    """One continuous shell. Transition the last 16 mm of shaft into
    the rim BETWEEN the two central main sleeves, allowing two clear
    troughs and the neighbouring outside return links through the T."""
    lo,hi=THROAT_LEFT,THROAT_RIGHT
    border=[rows[idx][k] for k in range(hi,lo,-1)]
    border+=[rows[i][lo] for i in range(idx,idx+4)]
    border+=[rows[idx+4][k] for k in range(lo,hi)]
    border+=[rows[i][hi] for i in range(idx+4,idx,-1)]
    n=len(border)
    start=TOP+FERRULE
    profiles=[(start+j*(NECK-24-start)/38,3.5,'stem') for j in range(38)]
    profiles.extend((NECK+z,r,m) for z,r,m in (
        (-24.,3.50,'ring'),(-22.65,3.55,'carbon'),(-21.42,3.57,'seat'),
        (-20.,3.59,'stem'),(-18.,3.64,'stem'),(-16.,3.73,'stem')))
    for i,(z,r,mat) in enumerate(profiles):
        ring=[]
        for j in range(n):
            theta=tau*(j+2)/n
            ring.append(batch.point((r*cos(theta),r*sin(theta),z)))
            batch.uv.append((.5,j/n))
        if i:batch.strip(prev,ring,last)
        else:batch.face(ring[::-1],mat)
        prev,last=ring,mat
    # A narrow returned lip where the repair wraps the socket.
    for s in (.18,.4,.65,.845,.956,1.,1.047,1.12,1.30,1.42,1.57,1.7,1.83,1.92,1.975):
        ring=[]
        for j,k in enumerate(border):
            theta=tau*(j+2)/n
            tx,ty,tz=batch.v[k]
            lip=(.148 if actor==B.RED else 0.)
            edge=NECK-9.32+lip*(1.42*sin(theta)+.30*cos(7*theta))
            z=B.mix(NECK-16,edge,s) if s<=1 else B.mix(edge,tz,s-1)
            f=(z-NECK+16.)/(tz-NECK+16.)
            rise=lip*B.ramp(s,.96,1.05)*(1-B.ramp(s,1.52,2.))
            x=B.mix((3.73+.62*f)*cos(theta),tx,f*f)+rise*cos(theta)
            y=B.mix((3.73+1.46*f)*sin(theta),ty,B.ramp(f,.42,1))+rise*sin(theta)
            ring.append(batch.point((x,y,z)))
            batch.uv.append(batch.uv[k])
        batch.strip(prev,ring,'stem' if s<1 or actor==B.TEAL else 'collar')
        prev=ring
    batch.strip(prev,border,'collar' if actor==B.RED else 'stem')

def octagon(a,z):
    # Lightly rounded flats stay within the GRIP_R of the contracted hand.
    q=(a%(pi/4))-pi/8
    return 1-.21*(1-cos(pi/8)/cos(q))

def flare(z):
    return 1.64*max(0,1-(z-GRIP_LOW)/8.35)**1.6

def grip_shape(a,z):
    # A broad soft taper puts the top turns under compression, so the
    # finishing tape can sit proud without widening the handle.
    press=1.16*B.ramp(z,TOP-26.,TOP-1.5)
    return (R+flare(z))*octagon(a,z)-press

def handle_core():
    b=Batch()
    inner=[GRIP_LOW+z for z in (0.,1.8,4.,6.,8.,10.8,13.)]
    inner.extend(TOP-z for z in (26.,23.,20.,17.,14.,11.,8.,6.1))
    # The core rises to fill the space inside the black binding after
    # the last taper of the grip. Both ends butt up against mating caps.
    rings=[(z,1.,'grip_seam') for z in inner]
    rings.extend((TOP+z,r,'tape') for z,r in (
        (-5.8,12.87),(-5.58,13.15),(-5.51,13.24),(-4.,13.22),
        (-1.,13.15),(-.003,13.19)))
    def radius(a,z):
        # Recess the shoulder of the core under the two tapering laps.
        # The helical leather spanning them follows a shallower curve.
        if z>inner[-1]:return 1.
        relief=.142*(1.-B.ramp(z,GRIP_LOW+6.,GRIP_LOW+14.))
        relief+=.141*B.ramp(z,TOP-27.,TOP-20.)*(1.-B.ramp(z,TOP-15.,TOP-6.))
        return grip_shape(a,z)-.796-relief
    lathe(b,rings,AROUND,radius)
    return b

def butt(actor):
    b=Batch()
    # A returned edge folded around a recessed end plug. Both crown
    # and lip terminate exactly on BOTTOM, even in the hollow palm.
    lathe(b,[(BOTTOM+z,r,m) for z,r,m in (
        (.95,7.45,'cap'),(.93,10.28,'cap'),(.86,10.46,'ring'),
        (.39,10.72,'ring'),(.32,11.31,'cap'),(.55,11.42,'cap'),
        (.54,12.41,'cap'),(.12,12.64,'cap'),(0,13.18,'cap'),(0,14.62,'cap'),
        (.25,15.69,'cap'),(.74,16.27,'cap'),(1.51,16.54,'cap'),
        (2.33,16.55,'cap'),(2.68,16.33,'ring'),(2.89,16.35,'ring'),
        (3.21,16.54,'cap'),(3.74,16.68,'cap'),(4.85,16.69,'cap'),
        (5.72,16.55,'cap'),(6.23,16.36,'cap'),(6.54,16.09,'cap'),
        (6.69,15.57,'cap'))],AROUND)
    return b

def overgrip(actor):
    """A continuous full-thickness ribbon. The first and last lap taper
    into the finishing tape. The handedness is that of the racket hand."""
    b=Batch()
    hand=1 if actor==B.RED else -1
    origin=.72 if hand==1 else 2.10
    # Tumbled upper edge, leather crown, compressed lower edge, backing.
    profile=((.999,-.53),(.997,-.25),(.984,-.086),(.963,-.046),
             (.913,-.033),(.73,-.015),(.52,-.014),(.28,-.031),
             (.14,-.04),(.079,-.026),(.042,0),(.025,-.020),
             (.011,-.084),(.003,-.27),(.001,-.51),(.007,-.668),
             (.345,-.668),(.675,-.668),(.994,-.668))
    for step in range((TURNS+1)*AROUND+1):
        u=min(TURNS+.988,max(.012,step/AROUND))
        a=u*tau*hand+origin
        lo=GRIP_LOW+max(0,u-1)*PITCH
        hi=GRIP_LOW+min(u,TURNS)*PITCH
        # A right-handed pull and a left-handed pull leave different laps.
        wobble=.31*sin(a-1.36)+.098*cos(4*a)+.05*sin(7*a)
        lo+=wobble*B.ramp(lo,GRIP_LOW,GRIP_LOW+12)
        hi+=wobble*B.ramp(hi,GRIP_LOW,GRIP_LOW+12)
        row=[]
        for f,offset in profile:
            z=B.mix(lo,hi,f)
            # The small lip visible at the partial wrap never extends
            # past the butt. The last turn feathers into the tape.
            r=grip_shape(a,z)+offset
            # Pressure on the leather flattens the eight high points.
            # TEAL's finger seals are set slightly deeper in the palm.
            # The pressed leather stays inside the curved pad faces.
            squeeze=B.ramp(z,-44.,-39.4)*(1.-B.ramp(z,50.,70.))
            if squeeze and offset>-.24:
                limit=R-(.068 if actor==B.TEAL else .0065)
                h=min(limit,r+.046)
                r=B.mix(r,h,squeeze)
            row.append(b.point((r*cos(a),r*sin(a),z)))
            b.uv.append((u/(TURNS+1),f))
        if hand==-1:row.reverse()
        if step==0:b.face(row[::-1],'grip_seam')
        else:
            for j in range(len(row)):
                k=(j+1)%len(row)
                seg=j if hand==1 else (len(row)-j-2)%len(row)
                mat='grip' if 1<=seg<=11 else 'grip_seam'
                b.face((prev[j],prev[k],row[k],row[j]),mat)
        prev=row
    b.face(row,'grip_seam')
    return b

def finishing_tape(actor):
    """Slightly crooked first edge and the raised end of a second lap."""
    b=Batch()
    phi=1.18 if actor==B.RED else -1.94
    # Distances from the wrapped stock. The last four rows run back
    # down the inside, leaving a few hundredths under the squeezed lip.
    profile=((.0,.131),(.007,.235),(.03,.279),(.092,.303),(.19,.285),
        (.29,.296),(.62,.287),(.87,.264),(.985,.224),(1,.132),
        (.997,.056),(.76,.041),(.51,.041),(.24,.052),(.004,.066))
    # The terminal seam is the tiny step in the wrap height.
    rings=[]
    for j in range(100):
        a=(j/100)*tau+phi
        offset=.69*cos(a)+.23*sin(3*a+.14)+.12*cos(7*a)
        d=.204*max(0,1-j/14.)**.7
        vs=[]
        for k,(f,r) in enumerate(profile):
            z=B.mix(TOP-10.93+offset,TOP-.004,f)
            ripple=.028*cos(8*a+5*f)+.014*sin(5*a-1.6*f)
            base=grip_shape(a,z)
            base=B.mix(base,13.364,B.ramp(z,GRIP_HIGH+.15,TOP-.48))
            h=base+r+(ripple+d*(.7+.15*cos(f*8)) if k<10 else 0)
            vs.append(b.point((h*cos(a),h*sin(a),z)))
        rings.append(vs[::-1])
    for j,ring in enumerate(rings):
        b.strip(ring,rings[(j+1)%len(rings)],'tape')
    return b

def cone(actor):
    b=Batch()
    red=actor==B.RED
    row=[(0,13.39,'tape'),(.32,13.54,'tape'),(.82,13.58,'tape'),
         (1.28,13.51,'carbon'),(1.49,13.32,'resin'),(1.87,13.28,'resin'),
         (2.25,13.24,'resin'),(4.18,12.69,'band' if red else 'edge'),
         (9.12,11.24,'resin'),(10.45,10.83,'edge'),(11.06,10.64,'resin'),
         (23.7,6.59,'resin'),(26.15,5.86,'resin'),(28.44,5.25,'resin'),
         (30.46,4.83,'resin'),(31.67,4.67,'edge'),(32.16,4.67,'edge'),
         (32.59,4.57,'ring'),(32.88,4.31,'carbon'),(33.27,4.31,'ring'),
         (33.45,4.41,'ring'),(34.91,4.37,'edge'),(35.36,4.22,'edge'),
         (35.87,3.96,'ring'),(FERRULE,3.50,'ring')]
    lathe(b,[(TOP+z,r,m) for z,r,m in row],50)
    return b

def build():
    holes,angles=drill_plan()
    scratches=abrasions()
    for actor in B.ACTORS:
        mats,rail=palette(actor,holes,scratches)
        handle_core().finish(actor,'Handle',mats,'grip')
        butt(actor).finish(actor,'Butt',mats,'grip')
        finishing_tape(actor).finish(actor,'Binding',mats,'grip')
        overgrip(actor).finish(actor,'Overgrip',mats,'grip')
        cone(actor).finish(actor,'Cone',mats,'shaft')
        hoop(actor,holes).finish(actor,'Graphite',rail,'frame')
        eyelets(holes,actor).finish(actor,'Grommets',mats)
        weave(angles,actor).finish(actor,'Nylon',mats,'bed')
