"""Four forked castings, the shadow gallery and the walls of court 04.
Metres, unscaled in world space. P0 is on RED's side. The shuttering
follows the casts. Minerals, leaks and splash lines are in elevation.
"""
import math, random
from math import sin, cos, atan2, pi, radians as deg
import bpy
import numpy as np
from mathutils import Vector as V, Quaternion as Q
import base as B
import sim, supplied, assets

SEED = 7104
PITCH = B.PIERS[1]-B.PIERS[0]
BEARINGS = [x-PITCH/2 for x in B.PIERS]+[B.PIERS[-1]+PITCH/2]
WALL_T = .285
RIB_PITCH = .343
RIB_COUNT = int((B.FAR-B.BACK)/RIB_PITCH)
# Each repair picks one channel in one bay at a time.
REPAIRS = {(-1,43,0), (1,64,1), (1,74,0)}
BREAST = (1.435,2.348)
PANEL_COUNT = 24
END_STRAPS = ((-13.62,.55),(-7.84,.55),(-1.96,.669),(3.035,.68),(8.802,.63),(12.432,.49))
BRACED = (1.648,7.403)
LAMP_POWER = (6.12, 6.15, 6.55, 6.03)
# Tint density of the old diffusers in linear light. The two at the
# opposite end have darker tea-stained glass. Keep the eye brighter.
OPAL_TRANSMISSION = (.256,.268,.157,.164)
SOOT = {0,3}
HOOD_STRAPS = {0:(-.008,.017), 3:(.012,.015)}
CLIPS = ((2.042,2.871,4.09,5.395,6.84,8.24),(.788,1.906,3.202,4.455,5.787,7.04,8.31))
LOOSE = (0,2)
COUPLERS = ((3.374,6.138),(3.415,6.197),(2.292,5.033,7.891))
DRAINS = ((0,1),(3,-1))
STACK_Y = B.PLINTH_Y+B.PLINTH[1]+.113
# (edge, (height, half-extent, depth)) on each plinth, left or right.
FOOT_CUTS = (
    ((0,(.177,.113,.043)),(1,(.351,.096,.076)),(0,(.46,.037,.025))),
    ((0,(.103,.074,.067)),(1,(.257,.130,.051)),(1,(.47,.028,.019))),
    ((0,(.382,.103,.041)),(1,(.173,.124,.078)),(0,(.116,.035,.018))),
    ((0,(.233,.076,.023)),(1,(.317,.136,.082)),(1,(.095,.052,.034))))
SPALLS = (('Shaft',1,-.413,.815,.056,.119),
          ('Shaft',2,.409,1.466,.057,.137),
          ('Arm_L',2,-1.103,4.215,.101,.126))
FIXINGS = ((-.371,2.672),(-.117,2.678),(-.369,2.369),(-.114,2.375))
SERVICES = ((1,1,.309,.021),(1,1,.431,.024),(0,1,.412,.028))
RUNS = ((0,-1),(0,1),(1,-1),(1,1),(2,-1),(2,1),(3,-1))
VENT_SLATS = 12
LOUVRE_H = 1.385
LOUVRE_LEAVES = 4
MISSING_SLOTS = {(1,0,4),(3,2,8)}
TWISTED = {(0,3,1),(1,3,5),(3,2,7),(4,0,10)}
PARAPETS = 2*len(BEARINGS)
UPPER_GRILLES = PARAPETS
RETURN_W,RETURN_H = 1.055,.442
RETURN_Z = B.HEADER[2]+B.HEADER_SIZE[2]*.5+.846
TIE_ROWS = (-.282,.294)
RADIATORS = ((-1,2.36),(1,7.23))
GUARD_BARS = 38
COVER_ANGLE = deg(-1.92)
CABINET_J = (0,1)
PIPE_STOPS = (2.42,2.50,2.58,2.66,2.74,2.82,2.90,5.26,B.FORK_TOP)
LEDGE_Z = 5.184
CABLE_LEN = 1.66
CAST_PITCH = .10
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
FRONT = B.PIER_Y

def rgb(s):
    def lin(x):
        v=int(x,16)/255
        return v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4
    return tuple(lin(s[i:i+2]) for i in (0,2,4))+(1.,)

class Batch:
    """Join the parts that belong together, with vertices in real metres."""
    def __init__(self,name):
        self.name='HALL_'+name
        self.verts=[]
        self.faces=[]
        self.slots={}
        self.ids=[]
        self.smooth=[]
        self.shortest=1000.

    def add(self,v,f,m,smooth=False):
        i=len(self.verts)
        self.verts.extend(v)
        self.faces.extend(tuple(k+i for k in face) for face in f)
        self.ids.extend([self.slots.setdefault(m,len(self.slots))]*len(f))
        self.smooth.extend([smooth]*len(f))

    def block(self,c,size,m,r=None):
        self.shortest=min(self.shortest,*size)
        h,w,d=(v*.5 for v in size)
        x,y,z=c
        p=[(-h,-w,-d),(h,-w,-d),(h,w,-d),(-h,w,-d),
           (-h,-w,d),(h,-w,d),(h,w,d),(-h,w,d)]
        v=[(x+i,y+j,z+k) for i,j,k in p] if r is None else [V(c)+r@V(o) for o in p]
        self.add(v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)

    def prism(self,poly,delta,m):
        # Either winding, monotone extrusion. Caps face outwards.
        v=[V(a) for a in poly]
        d=V(delta)
        n=len(v)
        if sum(p.cross(v[(i+1)%n]).dot(d) for i,p in enumerate(v))<0:
            v.reverse()
        f=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        f.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        self.add(v+[p+d for p in v],f,m)

    def rod(self,a,b,r,m,n=12,smooth=True):
        a,b=V(a),V(b)
        d=(b-a).normalized()
        u=d.orthogonal().normalized()
        v=d.cross(u)
        ring=[(cos(2*pi*i/n)*u+sin(2*pi*i/n)*v)*r for i in range(n)]
        self.prism([a+p for p in ring],b-a,m)
        if smooth: self.smooth[-n:]=[True]*n

    def sweep(self,pts,r,m,n=12):
        # Parallel transport the hoop along the pipe, no twist at an elbow.
        v=[]
        pts=list(map(V,pts))
        u=(pts[1]-pts[0]).orthogonal().normalized()
        for j,p in enumerate(pts):
            # Equal weighting prevents a long straight run from flattening
            # the first ring of the adjoining elbow.
            a=(p-pts[max(0,j-1)]).normalized()
            b=(pts[min(len(pts)-1,j+1)]-p).normalized()
            axis=(a+b).normalized()
            w=axis.cross(u).normalized()
            u=w.cross(axis)
            v.extend(p+(cos(2*pi*i/n)*u+sin(2*pi*i/n)*w)*r for i in range(n))
        f=[tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))]
        f.extend((j+i,j+(i+1)%n,j+(i+1)%n+n,j+i+n)
                 for j in range(0,len(v)-n,n) for i in range(n))
        self.add(v,f,m,True)
        self.smooth[-len(f)]=self.smooth[1-len(f)]=False

    def wheel(self,centre,radius,tube,m,n=18,k=7):
        # Closed torus in the horizontal plane. No caps at the seam.
        v=[];f=[]
        for i in range(n):
            d=V((cos(2*pi*i/n),sin(2*pi*i/n),0))
            for j in range(k):
                p=centre+d*(radius+tube*cos(2*pi*j/k))+Z*(tube*sin(2*pi*j/k))
                v.append(p)
                a=i*k;b=((i+1)%n)*k
                j1=(j+1)%k
                f.append((a+j,b+j,b+j1,a+j1))
        self.add(v,f,m,True)

    def make(self,bevel=0,segments=1,origin=(0,0,0)):
        if not self.faces: return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.verts,[],self.faces)
        for mat in self.slots:me.materials.append(M[mat])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        o=bpy.data.objects.new(self.name,me)
        COLL.objects.link(o)
        o.location=origin
        if bevel:
            mod=o.modifiers.new('HALL_Arrises','BEVEL')
            mod.width=min(bevel,.437*self.shortest)
            mod.segments=segments
            mod.limit_method='ANGLE'
            mod.angle_limit=deg(29)
            mod.harden_normals=True
        return o

def box(name,c,size,m,bevel=.003,segments=1):
    s=Batch(name)
    s.block(c,size,m)
    return s.make(bevel,segments)

def surface(name,code,rough=.73,metal=0.):
    m=bpy.data.materials.new('HALL_'+name)
    m.use_nodes=True
    p=m.node_tree.nodes['Principled BSDF']
    m.diffuse_color=p.inputs['Base Color'].default_value=rgb(code)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return m

# Form skins are made at build time. Red carries the grain and pinhole
# density, green the relief, blue the variation in porosity from board to
# board. The weather atlas below is in elevation metres, one bay per strip.
def packed(name,array):
    h,w=array.shape[:2]
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=np.clip(array,0,1)
    img=bpy.data.images.new('HALL_'+name,width=w,height=h,alpha=False,float_buffer=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img

def value_noise(rng,W,H,nx,ny):
    """Periodic bilinear noise, variable physical frequency in each axis."""
    nx=int(nx); ny=int(ny)
    seed=rng.uniform(-1,1,size=(ny,nx)).astype('f')
    grid=lambda s,n: np.arange(s,dtype='f')*(n/s)
    x=grid(W,nx);y=grid(H,ny)
    a=x.astype('i');b=y.astype('i')
    x=(x-a).astype('f')
    y=(y-b).astype('f')[:,None]
    x=x*x*(3-2*x);y=y*y*(3-2*y)
    rows=seed[:,a]*(1-x)+seed[:,(a+1)%nx]*x
    return rows[b]*(1-y)+rows[(b+1)%ny]*y

def forms():
    W,H=24*48,1536
    a=np.empty((H,W,3),dtype='f')
    rng=np.random.default_rng(SEED)
    r=random.Random(SEED*3)
    w=48
    u=np.arange(w,dtype='f')[None,:]/w
    t=np.arange(H,dtype='f')[:,None]/H
    for j in range(24):
        strip=a[:,j*w:(j+1)*w]
        def n(nx,ny):return value_noise(rng,w,H,nx,ny)
        # Latewood ridges where grout took a good impression. A sawn knot
        # pulls some rings round it. Other boards have been oiled many times.
        warp=n(2,9)*.018+n(4,19)*.008+n(1,4)*.055
        if j%3:
            warp+=r.uniform(.04,.135)*np.exp(-((u-r.random())/.23)**2-((t-r.random())/.015)**2)
        grain=np.sin((u+warp)*r.uniform(36,83)+n(6,15)*.69)*r.uniform(.012,.096)
        # Rough-sawn boards caught ridges of cement. The tapering ridges
        # end separately and fade out on boards with heavy form oil.
        if j in (0,4,7,8,12,17,21):
            grain+=.14*(n(5,23)+.3)*np.sin(27*(u+2*warp)+1.13*n(5,9))
        bleed=np.clip(.78-n(1,11)*.43-n(4,101)*.18,.14,1.)*r.uniform(.28,1.0)
        seam=np.exp(-(np.minimum(u,1-u)*19)**2)*bleed
        stop=r.uniform(.13,.90)
        end=np.clip(1-abs(t-stop)*1020,0,1)
        cast=r.uniform(.443,.565)+(t<stop)*r.uniform(-.077,.08)
        grit=n(41,850)
        fibre=grain+n(9,25)*.068+grit*.065+n(4,173)*.04
        bubble=np.clip((n(23,720)-.74+seam*.35+n(4,26)*.20)*4.3,0,1)
        # Larger pockets collect in local swarms where the lift was
        # poorly vibrated, especially beside the ends of the planks.
        pocket=n(8,237)+.29*n(18,410)+.29*n(4,48)+.17*n(2,12)
        pits=np.clip((pocket-.968+.1*seam)*7.,0,1)
        strip[:,:,0]=cast+fibre-.241*seam-.246*end-.35*bubble-.6*pits
        strip[:,:,1]=.53+(cast-.5)*1.5+fibre-.45*seam-.3*end-.54*bubble-.72*pits
        strip[:,:,2]=.52+fibre*1.22+seam*.3+bubble*.17+pits*.41
    return packed('Sawn_fir_negative',a)

def weather_at_floor(i,x,z,runs,grit,wick,dark,rust,salt):
    """Damage on the lowest metre of each casting. Keep clear areas for
    the cable and the number and no lettering on any of these patches."""
    def sat(v):return np.clip(v,0,1)
    if i==0:
        # A flood from the obstructed drain soaked right through the plinth.
        # Powdery salts appear where water evaporates at the advancing edge.
        edge=.597+.18*runs+.087*grit+.57*wick+.101*np.cos((x-.243)*7.5)
        reach=sat(1.21-abs(x-.227)*1.54+grit*.25)
        damp=sat((edge-z)*8+grit*.31)*reach
        border=sat(.92-abs(z-edge)*11.5+.47*grit)
        dark+=damp*.24
        salt+=reach*sat((1.045-z)*6)*sat(border*.80+.39*damp+.42*grit)*sat(.45+wick*4.15)
        # Iron from a conduit sleeve at the top of the collar.
        rust+=sat(1-abs(x-.412+wick*.059)*11+runs*.39)*sat((.505-z)*61)*sat((z-.088)*2.6)*.82
    elif i==1:
        # Spilled oil at the front lip settled into three board joints.
        for centre,top in ((.392,.48),(.446,.45),(.531,.491)):
            reach=sat((top-z)*27+.14*grit)*sat(.605-(top-z)*1.967+.315*runs)
            dark+=reach*sat(1-abs(x-centre+wick*.034)*13+grit*.25)*.69
    elif i==2:
        # Scuffed at the returns just above the crates, old greenish stains
        # where edges struck. A shorter scrape continues down the plinth.
        for u,v,l,tilt in ((-.39,.706,.23,.071),(-.456,.748,.154,.063),(.581,.311,.202,-.121)):
            span=sat(1-abs(x-u)/l+.38*grit+.23*runs)
            depth=sat(1-abs(z-v-tilt*(x-u)+.043*wick)*72+grit*.20)
            dark+=depth*span*.91
            salt+=sat(1-abs(z-v-.024-tilt*(x-u)+.061*wick)*108)*span*.21
    elif i==3:
        # Two seasons of immersion. The high line is older and broken.
        edge=.391+.24*wick+.04*runs+.023*np.cos(x*12)
        reach=sat(.598-x*.328+.361*grit+.42*runs)
        dark+=sat((edge-z)*37)*reach*.32
        dark+=sat((.977-z)*2.81+.52*grit)*sat(.71-(x+.27)*1.1)*.176
        salt+=sat(1-abs(edge-z)*73)*.25*reach


def joint_history(i,x,z,dark,rust,salt,wick,drip,n):
    """Water finds a low point in a joint and fans out in a rough patch.
    Work in the existing 8 mm elevation map. Thin lime edges keep the
    older trails distinct from dark, recently soaked channels."""
    h,w=dark.shape
    def sat(x):return np.clip(x,0,1)
    def area(u,v,rx,rz):
        return (slice(max(0,int(h*(v-rz)/B.FORK_TOP)),int(h*(v+rz)/B.FORK_TOP)+1),
                slice(max(0,int(w*(.5+(u-rx)/PITCH))),int(w*(.5+(u+rx)/PITCH))+1))
    grain=n(427,634)
    fines=n(191,316)*.5+grain*.41+.25*n(79,124)
    water=n(319,25)*.42+n(228,52)*.16+.47*drip
    plaster=n(22,38)+.56*n(56,93)+fines*.6
    # Long stretches of clean cement between isolated groups of
    # detached limewash. The undercoat is exposed in broken peninsulas.
    def erosion(u,v,rx,rz,bleach=.55):
        s=area(u,v,2*rx,2*rz)
        f=fines[s]
        dx=(x[:,s[1]]-u)/rx
        dz=(z[s[0]]-v)/rz
        q=1.03-dx*dx-dz*dz+.72*plaster[s]+.55*f
        patch=sat((q-.23)*5.5)
        front=sat((q+.05)*5.5)-patch
        dark[s]+=front*.57+patch*sat(.22-.65*f)
        rust[s]+=patch*(1-bleach)*sat(.63+.39*f+.51*water[s])
        salt[s]+=patch*bleach*sat(.43+.56*f+.32*plaster[s])
    # High and low, mainly where the concrete was vulnerable at a stop,
    # or near the hinge of the old installation. Widths are half sizes.
    losses=(
        ((.759,3.83,.143,.315,.21),(-.983,4.706,.231,.146,.44),
         (.89,4.84,.25,.123,.41),(-.38,1.91,.247,.211,.15)),
        ((-.465,2.083,.171,.17,.39),(-.128,1.074,.185,.104,.58),
         (-1.11,4.259,.131,.267,.26),(-.59,3.104,.145,.107,.41),
         (.522,2.76,.129,.297,.23),(.73,3.80,.137,.226,.24)),
        ((-.375,2.08,.169,.164,.49),(.126,1.11,.29,.092,.12),
         (.442,1.45,.104,.198,.31),(-.416,1.558,.126,.22,.49),
         (-.649,3.254,.192,.223,.29),(.304,3.208,.117,.251,.64),
         (1.283,4.734,.253,.177,.42),(-.954,4.167,.156,.175,.20)),
        ((.242,1.11,.238,.151,.48),(-.523,2.03,.148,.258,.31),
         (-.31,.632,.314,.153,.61),(-.923,4.58,.225,.206,.34)))
    for params in losses[i]:erosion(*params)
    # Give the shallow groove in each lift a broken lip of exposed
    # cement. Seepage gets through here, even on the sheltered side.
    for level in (.50,1.044,2.117,B.PIER_TOP,4.808,6.656):
        s=area(0,level,2.93,.235)
        grit=fines[s]
        line=z[s[0]]-level
        dz=line+.023*wick[s]+.009*grit
        wet=sat(.42+.74*water[s]+.52*plaster[s])
        gouge=sat((.018-abs(dz)) * 129 + .67*grit)
        base=sat(1-abs(dz+.034)*16.1+.51*grit)
        layer=sat(.59+.67*plaster[s]+.65*grit)
        dark[s]+=wet*(.49*gouge+.30*base+.37*sat(1+dz*5)*sat(-60*dz))
        rust[s]+=.70*layer*sat(1-abs(dz+.022)*24.2+.11*grit)*wet
        salt[s]+=.44*layer*sat(1-abs(dz-.021)*59+.29*grit)
    # Width of each of the seven different arm leaks, the pitches of
    # their fingers and the depth to which the water courses travelled.
    # Leaks of quite different ages. A much older deposit has a wider,
    # lime-coloured halo on the right of the numbers, almost washed away.
    falls=((-.221,.122,.493,.53),(.479,.21,1.46,.87),
           (-.55,.135,.51,.88),(.313,.128,1.3,.64),
           (-.382,.137,1.51,.82),(.511,.163,.417,.36),
           (-.375,.225,1.15,.95))
    r=random.Random(3100+i)
    for (idx,side),(origin,breadth,drop,depth) in zip(RUNS,falls):
        if idx!=i:continue
        s=area(origin,B.PIER_TOP-.5*drop,breadth*2.5,drop*.78+.093)
        grains=fines[s]
        d=B.PIER_TOP-z[s[0]]
        # Run down the arris, spreading at a lower seam. Limit the
        # length of each finger separately instead of blurring the tail.
        drift=.69*np.exp(-((d-.942)/.088)**2)
        flow=x[:,s[1]]-origin+.115*wick[s]+.006*grains
        split=r.uniform(.18,.44)
        spread=np.exp(-((d-split)/.081)**2)
        striae=[(-.62,.47,.095),(-.31,.93,.124),(.12,.66,.065),(.49,1.,.156)]
        if depth<.55:striae=[(-.39,.97,.17),(.16,.49,.27),(.63,.77,.068)]
        if i==2 and side<0:
            striae=[(-.57,.41,.112),(-.17,1.,.181),(.18,.71,.065),(.6,.12,.16)]
            flow-=.042*np.tanh(d*2.86)
        for off,len0,radius in striae:
            off*=r.uniform(.89,1.25)
            len0*=r.uniform(.71,1.08)
            u=abs(flow+off*breadth*(1+drift+r.uniform(-.37,.56)*spread))
            w0=radius*breadth*(1.11+drift+.54*plaster[s]+.39*grains-.58*d/drop)
            ridge=(u-w0)*116.
            trace=sat(1.-ridge)*sat(1.18-ridge*.21)
            reach=sat(2.93*(len0-d/drop)+grains*.69+.63*water[s])*sat((d+.018)*76)
            wet=trace*reach
            dark[s]+=wet*r.uniform(.53,.96)*depth
            rust[s]+=wet*sat(.25+.41*water[s]+.36*grains)*r.uniform(.21,.67)*depth
            salt[s]+=sat(1.-abs(ridge-1.4))*sat(.45+.67*grains)*reach*(.33+.31*depth)
            if depth<.55:
                salt[s]+=sat(1.-abs(ridge-2.)*.22)*sat(.38+grains)*reach*.23
    # Softer scrubbed flood edge, and a few islands left by evaporation.
    s=area(0,.19,1.18,.24)
    rim=z[s[0]]-(.142,.201,.104,.245)[i]-.17*wick[s]-.026*plaster[s]
    rim+=.008*grain[s]
    salt[s]+=sat(1-abs(rim-.027)*45)*sat(.31+.45*plaster[s]+.44*fines[s])*.6
    dark[s]+=sat(-rim*31)*.11
    # A silted roof drain and a leaking sleeve distinguish the two
    # western branches. Keep the long shadows continuous through the V.
    if i==0:
        dark+=.13+.20*sat(x*5)*sat(z*.71-1.2)
        dark+=.23*sat(.53+.55*water)*sat(1-abs(x-.41)*5.84)
    if i==1:
        dark+=.29*sat((z-3.21)*.71)*sat((x-.33)*2.4)
        dark+=.09*sat((z-3.06)*1.61)


def wet_map():
    # R darkening, G rust transfer, B efflorescence. All in metres, so the
    # patches continue over a stop line and onto the foot beneath it.
    W=690;H=1040
    atlas=np.zeros((H,W*len(B.PIERS),3),dtype='f')
    for i in range(len(B.PIERS)):
        rng=np.random.default_rng(SEED+379*i)
        r=random.Random(SEED+42+i)
        def n(nx,ny):return value_noise(rng,W,H,nx,ny)
        def sat(x):return np.clip(x,0,1)
        x=((np.arange(W,dtype='f')+.5)/W-.5)[None,:]*PITCH
        z=((np.arange(H,dtype='f')+.5)/H*B.FORK_TOP)[:,None]
        dark,rust,salt=atlas[:,i*W:(i+1)*W].transpose(2,0,1)
        capillary=n(42,33)*.09+n(133,92)*.055+n(206,241)*.06+n(589,728)*.06
        rivulets=.55*n(178,9)+.33*n(86,6)+.24*n(320,22)
        dirt=n(32,48)+.53*n(93,154)+.38*n(313,501)
        # Form oil stain, shoe polish and the line where the plinth stood in water.
        tide=(.142,.201,.104,.245)[i]+capillary*.23+n(14,10)*.049+.014*rivulets
        if i==1:
            # This corner was washed more often. Capillary rise reaches
            # higher in two cracked boards, and runs low below the loop.
            tide+=.058*np.exp(-((x+.453)/.123)**2)-.052*np.exp(-((x-.035)/.231)**2)
            tide+=.046*np.exp(-((x-.553)/.086)**2)+.028*rivulets+.072*capillary
        dark+=.128+.082*dirt+.091*n(8,14)+.054*n(16,24)+.026*rivulets
        dark+=sat((tide-z)*18+.34)*.44+.24*sat(1-z/.14)
        salt+=sat(1-abs(z-tide)*51)*sat(.24+.21*dirt-.35*rivulets)
        dark+=sat((.88-z)*3.05+.4*dirt)*.31*sat((z-.49)*87)
        dark+=np.exp(-((z-.532)/.080)**2)*.135
        # Dust adhered to the old enamel below the second stop line.
        dark+=sat((2.12-z)*169+.3)*(.105+.108*rivulets)
        # Rain found the throat of the fork and travelled down the form lines.
        for index,side in RUNS:
            if index!=i: continue
            u=x-side*r.uniform(.265,.505)
            reach=r.uniform(.51,1.61)
            run=abs(u+capillary*.049+.007*dirt)/r.uniform(.175,.38)
            length=reach*sat(.58+rivulets*.84-run*.225+capillary*.53)
            trace=sat((z-3.065+length)*13)*sat((3.080-z)*88)
            damp=trace*sat((1-run)*1.13+dirt*.14)*sat(.75+.37*rivulets)*r.uniform(.61,1.07)
            dark+=damp*.36
            rust+=damp*sat(.29+dirt*.135+rivulets*.51)
            # The same leak darkens the elbow on both sides of the joint.
            dark+=sat(1-abs(z-3.06)*3.4)*sat(.7-run*.7+capillary)*.28
            # Rain from a higher segment, cut off at the outside corner.
            u=x-side*r.uniform(.963,1.208)
            run=np.abs(u+capillary*.082)/.31
            dark+=sat(.74-run+rivulets*.51+capillary)*sat((4.814-z)*47)*sat((z-3.60)*2.4)*.63
        if i==1:
            # A darker stop between lifts, where the upper joint leaked.
            patch=sat(1-abs(z-5.67)*.97+capillary*.81+.11*dirt)
            dark+=.334*patch*sat(1.63-abs(x-1.5)*1.48)
        # Later fixings released iron oxide in the direction of gravity.
        for x0,z0,width,height in [(.365,1.37,.148,.45),(.42,2.05,.061,.29),(.312,2.88,.065,.34)] if i==1 else ():
            thin=sat(1-abs(x-x0+capillary*.024)/width+.33*rivulets)
            leak=thin*sat((z0-z)*55)*sat(1-(z0-z)/height+.33*rivulets)
            dark+=leak*.45
            rust+=leak*.93
        if i==1:
            # Washed rectangle of paint protected for decades by a sign.
            u=x+.242
            v=z-2.523-u*.022
            old=sat((.158-abs(u))*250+capillary*3)*sat((.186-abs(v))*250+dirt*.41)
            salt+=old*sat(.184+.084*dirt-.108*rivulets)
            margin=sat((.171-abs(u))*250+capillary*2)*sat((.197-abs(v))*250)
            dark+=sat(margin-old)*sat(.246+.177*dirt)
            dark+=old*.048
            for fx,fz in FIXINGS:
                q=x-fx+capillary*.015
                run=sat(1-abs(q)*46+rivulets*.25)*sat((fz+.013-z)*160)*sat((z-fz+.12)*10+.22*dirt)
                dark+=run*.44
                rust+=run*.82
        k=int(H*1.16/B.FORK_TOP)
        weather_at_floor(i,x,z[:k],rivulets[:k],dirt[:k],capillary[:k],dark[:k],rust[:k],salt[:k])
        joint_history(i,x,z,dark,rust,salt,capillary,rivulets,n)
        dark[:]=sat(dark)
    return packed('Pour_history',atlas)

class Shader:
    """Small graph writer. Inputs may be Blender sockets or constants."""
    def __init__(self,m):
        self.nt=m.node_tree
        self.p=self.nt.nodes['Principled BSDF']
        self.p.location=(0,200)
        self.nt.nodes.get('Material Output').location=(340,200)
        self.at=[-1960,550]
    def set(self,n,i,v):
        if hasattr(v,'is_output'): self.nt.links.new(v,n.inputs[i])
        else:n.inputs[i].default_value=v
    def node(self,kind,inputs=(),**props):
        n=self.nt.nodes.new('ShaderNode'+kind)
        for k,v in props.items():setattr(n,k,v)
        for i,v in enumerate(inputs):
            if v is not None:self.set(n,i,v)
        n.location=self.at
        self.at[1]-=235
        if self.at[1]<-1050:self.at=[self.at[0]+216,550]
        return n
    def vec(self,op,a,b):
        return self.node('VectorMath',[a,b],operation=op).outputs[0]
    def math(self,op,a,b):
        return self.node('Math',[a,b],operation=op).outputs[0]
    def add(self,a,b):return self.math('ADD',a,b)
    def mul(self,a,b):return self.math('MULTIPLY',a,b)
    def blend(self,weight,a,b,mode='MIX'):
        return self.node('MixRGB',[weight,a,b],blend_type=mode).outputs[0]
    def tex(self,image,v,box=True):
        t=self.node('TexImage',[v],image=image)
        if box:
            t.projection='BOX'
            t.projection_blend=.14
        return t.outputs[0]
    def noise(self,p,scale,detail=3,rough=.63):
        n=self.node('TexNoise',[p])
        for i,val in [('Scale',scale),('Detail',detail),('Roughness',rough)]:
            self.set(n,i,val)
        return n.outputs[0]
    def remap(self,a,lo,hi,o=0.,p=1.):
        return self.node('MapRange',[a,lo,hi,o,p],clamp=True).outputs[0]
    def bump(self,h,dist,strength=.6):
        n=self.node('Bump')
        for inp,v in [('Height',h),('Distance',dist),('Strength',strength)]:self.set(n,inp,v)
        self.set(self.p,'Normal',n.outputs[0])
    def finish(self,c,rough):
        self.set(self.p,'Base Color',c)
        self.set(self.p,'Roughness',rough)
    def channels(self,vec):
        return self.node('SeparateXYZ',[vec]).outputs

def tex_file(set_id,role='color'):
    path=assets.path(set_id,role)
    new=assets.image(path,'sRGB' if role=='color' else 'Non-Color')
    if new.as_pointer() not in initial_images:
        new.name='HALL_'+set_id+'_'+role
    return new

def board_cast():
    # The photographed blotches are a subordinate layer. Shuttering,
    # pores, form joints, runoff and material response are our own.
    m=surface('Board_cast','80827D',.84)
    g=Shader(m)
    xyz=g.node('TexCoord').outputs['Object']
    form=g.tex(forms(),g.vec('MULTIPLY',xyz,(1/(24*CAST_PITCH),1/2.4,1/3.2)))
    grain,height,porosity=g.channels(form)
    p=g.vec('MULTIPLY',xyz,(1/(len(B.PIERS)*PITCH),1,1/B.FORK_TOP))
    p=g.vec('ADD',p,(.5,0,0))
    u,v,z=g.channels(p)
    # Continue the elevation around each return. A planar projection alone
    # smears the tide mark over the entire depth of a side face.
    side=g.channels(g.node('NewGeometry').outputs['True Normal'])[0]
    depth=g.math('MAXIMUM',g.add(v,-FRONT),0.)
    u=g.add(u,g.mul(g.mul(depth,side),1/(len(B.PIERS)*PITCH)))
    uv=g.node('CombineXYZ',[u,z,0.]).outputs[0]
    stain,rust,salt=g.channels(g.tex(wet_map(),uv,False))
    # Warp and offset the mineral bloom. Keep its relief faint, in contrast
    # with a visible lip and rougher cores at the missing stones.
    drift=g.node('TexNoise',[xyz])
    g.set(drift,'Scale',.69)
    wp=g.vec('ADD',xyz,g.vec('MULTIPLY',drift.outputs['Color'],(.56,.40,.48)))
    p=g.vec('MULTIPLY',wp,(.38,.38,.76))
    mineral=g.tex(tex_file('acg_concrete035'),p)
    base=g.blend(.62,rgb('828581'),mineral)
    layer=g.mul(g.remap(grain,0,1,.14,1.86),g.remap(stain,0,1,.925,.094))
    color=g.blend(1.,base,layer,'MULTIPLY')
    color=g.blend(g.mul(rust,.685),color,rgb('59321C'))
    color=g.blend(g.mul(salt,.89),color,rgb('ACA38C'))
    g.bump(g.add(height,g.add(g.mul(salt,.28),g.mul(rust,-.20))),.011,.72)
    g.finish(color,g.remap(porosity,0,1,.57,.95))
    return m

def adapt_cast(base,role):
    """Preserve board and leak relief at the repaint and on the feet."""
    m=base.copy()
    m.name='HALL_'+role
    g=Shader(m)
    src=g.p.inputs['Base Color'].links[0].from_socket
    if role=='Kicker':
        for node in g.nt.nodes:
            if node.bl_idname=='ShaderNodeTexImage' and 'Sawn_fir' in node.image.name:
                scale=node.inputs[0].links[0].from_socket.node
                scale.inputs[1].default_value=(1/3.01,1/3.01,1/3.09)
                break
        out=g.blend(1.,src,(.72,.683,.614,1.),'MULTIPLY')
    elif role=='Stencil':
        xyz=g.node('TexCoord').outputs['Object']
        dry=g.noise(xyz,14,4,.72)
        fine=g.noise(xyz,98,2,.69)
        age=g.add(g.mul(dry,.61),g.mul(fine,.39))
        cover=g.remap(age,.397,.554,.03,.82)
        pigment=g.blend(.33,rgb('BAB69B'),src,'ADD')
        out=g.blend(cover,src,pigment)
    else:
        xyz=g.node('TexCoord').outputs['Object']
        sand=g.noise(xyz,67,3,.73)
        fine=g.noise(xyz,155,2,.74)
        grit=g.add(g.mul(sand,.66),g.mul(fine,.34))
        warm=g.blend(.18,src,rgb('695643'))
        out=g.blend(1.,warm,g.remap(grit,.37,.63,.37,1.20),'MULTIPLY')
        g.bump(grit,.012,.82)
        g.set(g.p,'Roughness',g.remap(grit,.2,.8,.74,.94))
    g.set(g.p,'Base Color',out)
    return m

def fracture_colour(m):
    """An unformed core has no timber grain. Small pinholes absorb light,
    fine gravel merges into the matrix. Larger inclusions are geometry."""
    g=Shader(m)
    p=g.node('TexCoord').outputs['Object']
    grit=g.noise(p,159.,2,.69)
    sand=g.noise(p,66.,3,.77)
    cloud=g.noise(p,19.4,3,.75)
    porous=g.add(g.mul(grit,.46),g.mul(sand,.54))
    tone=g.remap(g.add(g.mul(cloud,.45),g.mul(porous,.55)),.39,.61,.37,1.37)
    void=g.remap(porous,.58,.659)
    stone=g.blend(g.remap(sand,.38,.54),rgb('8B7D6D'),rgb('76716B'))
    warm=g.blend(1.,stone,tone,'MULTIPLY')
    # Near the rough lip a band of dark exposed fracture faces looks
    # inward. Depth runs from the court face into the old paste.
    depth=g.channels(p)[1]
    lip=g.remap(depth,FRONT+.0051,FRONT+.0100,.24,1.)
    lip=g.blend(g.remap(cloud,.35,.63,.0,.76),lip,(1.,1.,1.,1.))
    base=g.blend(1.,warm,lip,'MULTIPLY')
    g.bump(g.add(porous,g.mul(void,-.71)),.017,.91)
    g.finish(g.blend(void,base,rgb('413D35')),g.remap(grit,.31,.74,.72,.98))


def end_history():
    """Map old blistered paint and overflows from the channels at the
    west end. At the east end a much lighter application in reverse.
    One texel spans a little under 12 mm in the camera-facing bays."""
    W,H=2552,1024
    y=(np.arange(W,dtype='f')[None,:]+.5)*(B.FAR-B.BACK)/W+B.BACK
    z=(np.arange(H,dtype='f')[:,None]+.5)*B.HIGH_Z/H
    rng=np.random.default_rng(SEED+394)
    def n(a,b):return value_noise(rng,W,H,a,b)
    def sat(x):return np.clip(x,0,1)
    fleck=n(775,341)+.77*n(1615,739)
    wave=n(41,22)+n(92,41)*.48+n(274,127)*.51+.48*fleck
    run=n(329,8)+.72*n(138,11)+.61*n(929,58)+.44*fleck
    low=n(17,7)+.63*n(43,18)
    coat=np.zeros((H,W,3),dtype='f')
    grime,flake,oxide=coat.transpose(2,0,1)
    grime[:]=.13+.21*low+.105*wave+.067*run
    # Projecting flanges protect a narrow strip. Water breaks at the
    # fasteners below the flange and exposes the old primer at its lip.
    for ledge,drop in [(1.435,.32),(2.348,.57),(3.677,.69),(5.026,.90),
                       (6.986,2.85),(9.975,2.06),(B.ROOF_Z,1.05)]:
        s=slice(int((ledge-drop*1.14)*H/B.HIGH_Z),int((ledge+.22)*H/B.HIGH_Z))
        f=wave[s]; d=ledge-z[s]
        wet=sat(.18+.37*run[s]+.26*low[s]+.16*f)
        if ledge in (3.677,5.026):
            wet*=sat((y-BRACED[0])*35)*sat((BRACED[1]-y)*35)
        edge=sat(.63+f*.8)*sat((.104-abs(d))*15+.25*fleck[s])
        flow=sat(1.24-d/drop+.24*f+.37*run[s])*sat(d*55)*wet
        grime[s]+=flow*.75
        flake[s]+=sat(2.8*(edge-.59))*wet
        oxide[s]+=sat((flow-.32)*1.6)*sat(.21-.61*f)
    # Local moisture events. Values are centre, reach, loss of outer
    # skin and rust colour. Leave the space behind the heads quiet.
    for centre,height,rx,rz,loss,iron in [
            (-.50,1.76,.34,.24,.66,.51),(.075,1.44,.28,.12,.63,.39),
            (-.21,.86,.36,.18,.34,.61),(-1.86,5.49,.32,.65,.54,.63),
            (-2.12,4.92,.25,.38,.72,.49),(-.43,2.78,.21,.29,.61,.37),
            (3.035,5.90,.34,.54,.72,.19),(4.52,5.05,.53,.22,.58,.37),
            (4.608,6.34,.134,.58,.65,.315),(4.845,6.772,.308,.106,.61,.21),
            (5.422,5.68,.16,.392,.66,.34),
            (5.36,5.16,.23,.46,.7,.72),(6.72,3.69,.49,.31,.61,.27),
            (4.58,3.65,.27,.42,.66,.7),(4.04,1.37,.24,.17,.56,.65),
            (8.46,3.15,.39,.51,.75,.2),(8.95,5.42,.21,.25,.51,.26)]:
        s=(slice(max(0,int((height-rz*2)*H/B.HIGH_Z)), int((height+rz*2)*H/B.HIGH_Z)),
           slice(int((centre-rx*2-B.BACK)*W/(B.FAR-B.BACK)),int((centre+rx*2-B.BACK)*W/(B.FAR-B.BACK))))
        depth=1-((y[:,s[1]]-centre)/rx)**2-((z[s[0]]-height)/rz)**2
        field=depth+.74*wave[s]+.33*fleck[s]
        flake[s]+=sat(field*2.45)*loss*sat(.71+.57*fleck[s])
        oxide[s]+=sat((field+.22)*4.)*iron*sat(.68-.38*fleck[s])
        grime[s]+=sat(1-abs(field+.31)*2.3)*.66
    return packed('End_history',coat)

def end_paint(g,m,xyz,cloud,color,relief,rough):
    _,y,z=g.channels(xyz)
    west=m.name in ('HALL_Cold','HALL_Dado_cold','HALL_End_cast','HALL_Rib_cold')
    if not west:y=g.add(5.2,g.mul(y,-1.))
    uv=g.node('CombineXYZ',[g.remap(y,B.BACK,B.FAR),g.mul(z,1/B.HIGH_Z),0.]).outputs[0]
    dirt,peel,oxide=g.channels(g.tex(bpy.data.images['HALL_End_history'],uv,False))
    # Slight differences even between channels installed in a single run.
    island=g.node('NewGeometry').outputs['Random Per Island']
    # The skin of each pressed channel has come away separately from the wall.
    paint=xyz
    if m.name.startswith('HALL_Rib'):
        paint=g.vec('ADD',xyz,g.vec('MULTIPLY',island,(0.,1.137,.781)))
    lift,rim=paint_losses(g,paint,cloud,(.30,.303,.339),(.31,.38,.23))
    tone=g.remap(island,0,1,.66 if west else .73,1.08)
    base=g.blend(1.,color,tone,'MULTIPLY')
    base=g.blend(g.mul(dirt,.83 if west else .56),base,(.135,.108,.073,1.),'MULTIPLY')
    base=g.blend(g.mul(oxide,.77),base,rgb('60412C'))
    base=g.blend(g.mul(rim,.66),base,rgb('362C24'))
    loss=g.add(g.mul(peel,.55),g.mul(lift,.45))
    color=g.blend(g.mul(loss,.62 if west else .36),base,rgb('989382'))
    g.bump(g.add(relief,g.mul(loss,-.65)),.007,.6)
    g.finish(color,g.add(rough,g.mul(loss,.15)))


def limewash(m,thickness=.48,vertical=True,lining=False,cast=False):
    # Mineral stains and layered winter grime in the passage. The contrast
    # is deliberately low. No painted light or ambient occlusion.
    g=Shader(m)
    xyz=g.node('TexCoord').outputs['Object']
    p=g.vec('MULTIPLY',xyz,(3.1,3.1,.53) if vertical else (.67,.78,2.2))
    q=g.noise(p,2.3,5,.68)
    n=g.noise(xyz,.548,3,.70)
    a=g.noise(xyz,39.6,2,.58)
    field=g.add(g.add(g.mul(q,.44),g.mul(a,.35)),g.mul(n,.21))
    base=tuple(m.diffuse_color)
    temper=g.remap(field,.315,.675,1.-thickness,1.+thickness)
    color=g.blend(1.,base,temper,'MULTIPLY')
    if m.name=='HALL_Cold_join':
        # Lime carried over parts of the pour joints interrupts the
        # dark horizontal seam. Keep the true recess catching light.
        fleck=g.add(g.mul(q,.53),g.mul(a,.26))
        bleed=g.remap(g.add(fleck,g.mul(n,.21)),.46,.59,0.,.75)
        color=g.blend(bleed,color,rgb('707068'))
    # Contact near floor, with an uneven splash boundary.
    z=g.channels(xyz)[2]
    band=g.remap(g.add(z,g.mul(n,-.35)),.0,.42,.54,1.)
    color=g.blend(1.,color,band,'MULTIPLY')
    if lining or cast:
        # Separate deposits from a leaky gutter, over metres,
        # from the local damage that stays near the kick rail.
        warp=g.vec('MULTIPLY',xyz,(.12,.92,.18))
        low=g.noise(warp,1.24,3,.68)
        wet=g.remap(g.add(g.mul(low,.71),g.mul(q,.29)),.445,.641,0.,1.)
        color=g.blend(g.mul(wet,.64),color,(.23,.193,.146,1.),'MULTIPLY')
        if cast:
            xyz1=g.vec('MULTIPLY',xyz,(1/2.39,1/2.31,1/3.34))
            grain,relief,pore=g.channels(g.tex(bpy.data.images['HALL_Sawn_fir_negative'],xyz1))
            plaster=g.tex(tex_file('acg_concrete035'),g.vec('MULTIPLY',xyz,(.47,.47,.94)))
            cloud=g.blend(.55,plaster,g.remap(grain,.19,.80,.12,.47))
            color=g.blend(.13 if cast=='End_cast_warm' else .195,color,cloud)
            color=g.blend(1.,color,g.remap(low,.24,.71,.55,1.27),'MULTIPLY')
            # Water travelling down from a segment joint darkens the pour.
            path=g.remap(z,LEDGE_Z-.654,LEDGE_Z+.014,0.,1.)
            joint=g.mul(g.remap(z,LEDGE_Z+.003,LEDGE_Z+.021,1.,0.),path)
            # The weathered construction joint belongs to the V alone.
            y=g.channels(xyz)[1]
            inside=g.mul(g.remap(y,BRACED[0]-.04,BRACED[0]+.04),
                         g.remap(y,BRACED[1]-.04,BRACED[1]+.04,1.,0.))
            if cast=='End_cast':
                # More of the original light cement is visible through the
                # thin wash on the two unpainted diagonal stiffeners.
                strength=g.remap(q,.28,.64,.075,.213)
                color=g.blend(g.mul(inside,strength),color,rgb('888D85'))
            joint=g.mul(joint,inside if cast=='End_cast' else 0.)
            color=g.blend(g.mul(joint,wet),color,(.20,.25,.28,1.),'MULTIPLY')

        else:
            # A frayed horizontal line at shoulder height behind the old
            # collision rail, and chafing right where a kick scuffs paint.
            fast=g.vec('MULTIPLY',xyz,(1.2,.31,2.34))
            rub=g.noise(fast,5.6,3,.62)
            lip=g.math('ABSOLUTE',g.add(z,-BREAST[0]-.061),0.)
            hit=g.remap(lip,0.,.20,1.,0.)
            lowline=g.remap(z,.46,.833,1.,0.)
            scuff=g.mul(g.remap(rub,.54,.69),g.add(hit,lowline))
            color=g.blend(g.mul(scuff,.34),color,rgb('695D48'))
            relief=a
        end_paint(g,m,xyz,n,color,relief,g.remap(q,.18,.83,.56,.87))
        return
    else:
        g.bump(a,.0032,.48)
    g.finish(color,g.remap(q,.18,.83,.67,.94))

def iron_finish(m):
    g=Shader(m)
    xyz=g.node('TexCoord').outputs['Object']
    steel=tuple(m.diffuse_color)
    p=g.vec('MULTIPLY',xyz,(1.1,1.1,.7))
    n=g.noise(p,7.6,4,.75)
    fine=g.noise(xyz,67,3,.67)
    tone=g.add(g.mul(n,.67),g.mul(fine,.33))
    varnish=g.blend(1.,steel,g.remap(tone,.3,.7,.52,1.2),'MULTIPLY')
    spot=g.remap(tone,.55,.667,0.,.90)
    rust=g.blend(g.remap(fine,.38,.62),rgb('523928'),rgb('804F31'))
    color=g.blend(spot,varnish,rust)
    g.bump(fine,.002,.45)
    g.set(g.p,'Metallic',g.mul(g.p.inputs['Metallic'].default_value,
                               g.remap(spot,0,1,1,.14)))
    rough=g.p.inputs['Roughness'].default_value
    g.finish(color,g.remap(tone,.30,.70,rough-.095,min(.97,rough+.32)))


def enamel_mask():
    """Millimetres around the crooked cabinet cover. R is rust creep
    from damaged edges, G scuffed enamel, B the repeated grab at the latch."""
    size=384
    d=np.arange(size,dtype='f')+.5-size/2
    cs=cos(COVER_ANGLE)
    sn=sin(COVER_ANGLE)
    u=cs*d[None,:]-sn*d[:,None]
    z=sn*d[None,:]+cs*d[:,None]
    rng=np.random.default_rng(SEED+12)
    def sat(x):return np.clip(x,0,1)
    def n(f,g):return value_noise(rng,size,size,f,g)
    fleck=n(49,71)+.54*n(97,133)+.64*n(219,308)
    chip=n(12,15)+.44*n(31,31)+.57*fleck
    drip=n(43,3)+.29*n(101,17)
    h=B.BOX_SIZE[2]*500
    w=B.BOX_SIZE[0]*500
    # A broken weather seal at the bottom. Two hinges and the fasteners
    # trapping the old inspection ticket feed narrow stains down the lid.
    edge=np.minimum(w-abs(u),h-abs(z))
    stain=sat(1-(z+h)/33+.47*chip+.5*drip)
    stain+=sat(1-edge/14+.25*chip+.23*fleck)
    for x0,z0,breadth,length in ((-117,71,23,82),(-121,-85,29,81),
                               (-79,82,12,70),(62,82,11,56),(122,-53,26,85)):
        wet=sat(1-abs(u-x0-1.4*fleck)/breadth+.23*drip)
        stain+=wet*sat(1-(z0-z)/length+.35*chip+.43*drip)*sat((z0-z)*.36+.54)
    stain+=.31*sat(1-abs(u+8)/91)*sat(1-abs(z-60)/28+.28*chip)
    # Water off the latch collects against the bottom return.
    bleed=sat(1-abs(u-119-.061*(z+56)+2*fleck)/22+.41*drip)
    stain+=bleed*sat((-49-z)*.23)*sat(1+(z+56)/124+.24*chip)*.87
    stain+=sat((.95-(z+h)/15)+.54*chip)*.42
    rust=sat((stain-.49+fleck*.27)*1.22)
    # Keys swing under the catch. Repeated arcs cut the surviving gloss.
    r=np.hypot(120-u,z+46)
    damage=sat((chip-.34)*1.72)*sat(1-edge/11+.13*fleck)
    for radius in (43,51,63,67,81):
        arch=sat(1-abs(r-radius+.56*fleck)/1.67)*sat((-57-z)/20)
        damage+=arch*sat(1.22-(120-u)/60+.23*chip)
    grip=sat(1-(abs(u-106)/66)**2-(abs(z+38)/79)**2+.10*chip)
    return packed('Enamel',np.stack([rust,damage,grip],axis=-1))

def cabinet_finish(m):
    g=Shader(m)
    x,y,z=g.channels(g.node('TexCoord').outputs['Object'])
    bx,_,bz=B.BOX_P1
    uv=g.node('CombineXYZ',[g.remap(x,bx-.192,bx+.192),
                            g.remap(z,bz-.192,bz+.192),0.]).outputs[0]
    rust,scratch,oil=g.channels(g.tex(enamel_mask(),uv,False))
    def src(key):return g.p.inputs[key].links[0].from_socket
    paint=g.blend(g.mul(oil,.57),src('Base Color'),(.61,.55,.51,1.),'MULTIPLY')
    tone=g.blend(rust,rgb('925833'),rgb('5D3B27'))
    paint=g.blend(rust,paint,tone)
    g.set(g.p,'Base Color',g.blend(scratch,paint,rgb('9E9A89')))
    g.set(g.p,'Roughness',g.add(src('Roughness'),g.add(g.mul(oil,-.225),g.mul(rust,.142))))
    g.set(g.p,'Metallic',g.add(src('Metallic'),g.mul(scratch,.68)))
    g.bump(g.add(g.mul(scratch,-.61),g.mul(rust,.38)),.0016,.71)


def register_range(j):
    edge=B.XW-.191
    return (max(-edge,(j-UPPER_GRILLES/2)*PITCH/2),
            min(edge,(j+1-UPPER_GRILLES/2)*PITCH/2))

def beam_weather():
    """The upper returns have metal sill pans with a low hem. Moisture
    collects at the corners, below tie cones and at the joints in the beam."""
    W,H=3456,336
    z0=B.HEADER[2]-B.HEADER_SIZE[2]/2
    z1=B.ROOF_Z
    x=((np.arange(W,dtype='f')+.5)/W-.5)[None,:]*2*B.XW
    z=((np.arange(H,dtype='f')+.5)/H*(z1-z0)+z0)[:,None]
    r=random.Random(SEED+93)
    rng=np.random.default_rng(SEED+335)
    def n(nx,ny):return value_noise(rng,W,H,nx,ny)
    salt=n(205,19)*.43+n(847,75)*.35+n(2673,251)*.38
    run=n(569,9)*.55+n(1460,28)*.53+n(172,5)*.28
    rust=n(61,5)*.38+n(503,39)*.34+n(2119,209)*.28
    base=n(23,2)*.22+n(76,14)*.24+run*.33+salt*.32
    a=np.zeros((H,W,3),dtype='f')
    a[:,:,0]=.12+base*.36
    def trace(x0,z0,width,length,oxide):
        # Restrict to the footprint of the drip before the texture noise.
        w=2*width+.05
        i=slice(max(0,int((x0-w+B.XW)*W/(2*B.XW))),int((x0+w+B.XW)*W/(2*B.XW)))
        def sat(x):return np.clip(x,0,1)
        f=run[:,i]
        grain=salt[:,i]
        u=(x[:,i]-x0+grain*.014)/width
        t=(z0-z)/length
        line=sat(1-abs(u)*.93+f*.71+grain*.49)
        wet=line*sat(1.01-t+.41*f+.38*grain)*sat((z0-z)*77+.14)
        a[:,i,0]+=wet*r.uniform(.40,.90)
        a[:,i,1]+=wet*oxide*sat(.64+1.34*rust[:,i])
        a[:,i,2]+=sat(.48-abs(wet-.47))*sat(.43+2.74*grain)*oxide
    for j in range(UPPER_GRILLES):
        mid=sum(register_range(j))*.5
        for side in (-1,1):
            trace(mid+side*RETURN_W*.46,RETURN_Z-RETURN_H*.5+.013,
                  r.uniform(.042,.183),r.uniform(.24,.93),r.uniform(.28,.99))
        if j in (1,6,7):
            trace(mid-.23,RETURN_Z-RETURN_H*.5,.34,.63,.48)
    for x0 in sorted(B.PIERS+tuple(BEARINGS)):
        trace(x0,B.HEADER[2]+B.HEADER_SIZE[2]*.5,.115,r.uniform(.4,1.4),r.uniform(.15,.55))
        for side in (-1,1):
            for dz in TIE_ROWS:
                if r.random()<.79:
                    trace(x0+side*.148,B.HEADER[2]+dz,.031,r.uniform(.09,.41),r.uniform(.21,.92))
    return packed('Sill_runs',a)


def paint_losses(g,xyz,cloud,scale,offset):
    """Use the red channel of chipped green paint as a loss mask. A low
    frequency change across the wall breaks up the photographed islands.
    All mineral and paint colours come from the building underneath."""
    jitter=g.vec('MULTIPLY',cloud,(.23,.315,.164))
    uv=g.vec('ADD',g.vec('MULTIPLY',xyz,scale),g.vec('ADD',jitter,offset))
    red=g.channels(g.tex(tex_file('painted_concrete'),uv))[0]
    patch=g.mul(red,g.remap(cloud,.32,.65,.43,1.37))
    lift=g.remap(patch,.058,.175)
    under=g.remap(patch,.030,.066)
    return lift,g.math('SUBTRACT',under,lift)

def slab_finish(m,z0,z1,amount,sill=None):
    """The same timber forms as the forks, with rain below overhanging
    ledges from a photographed opacity mask. Keep colour out of the bays."""
    g=Shader(m)
    xyz=g.node('TexCoord').outputs['Object']
    x,y,z=g.channels(xyz)
    damp=g.noise(xyz,.61,4,.72)
    # Use the slab height to preserve the physical aspect ratio.
    u=g.add(g.mul(x,.51/(z1-z0)),g.mul(damp,.117))
    v=g.remap(z,z0,z1,.011,.984)
    v=g.add(v,g.mul(damp,-.071))
    uv=g.node('CombineXYZ',[u,v,0.]).outputs[0]
    streak=g.tex(tex_file('acg_leaking001','opacity'),uv,False)
    streak=g.mul(streak,g.remap(damp,.31,.71,.26,1))
    streak=g.mul(streak,g.remap(z,z0,z1,0.,1.))
    # Leave the underside dry. The form negative wraps over edges.
    grain,relief,pore=g.channels(g.tex(bpy.data.images['HALL_Sawn_fir_negative'],
                              g.vec('MULTIPLY',xyz,(1/2.77,1/2.77,1/3.23))))
    tone=g.mul(g.remap(damp,.2,.84,.61,1.12),g.remap(grain,.1,.83,.57,1.22))
    base=g.blend(1.,tuple(m.diffuse_color),tone,'MULTIPLY')
    c=g.blend(g.mul(streak,amount),base,(.136,.131,.102,1.),'MULTIPLY')
    if sill is None:
        # Acid wash below the projecting coping and silt in the lower
        # rebate. The white skin has come away in patches with a dark
        # oxidised edge. Let each reveal follow the actual seam in plan.
        bay=g.math('FRACT',g.mul(x,2/PITCH),0.)
        stop=g.math('MINIMUM',bay,g.add(1.,g.mul(bay,-1.)))
        drip=g.remap(stop,.0,.115,1.,0.)
        val=g.remap(z,z1-.262,z1-.037,.0,.78)
        soot=g.add(g.mul(val,g.add(.46,g.mul(streak,1.18))),g.mul(drip,.46))
        c=g.blend(soot,c,(.065,.058,.051,1.),'MULTIPLY')
        lift,rim=paint_losses(g,xyz,damp,(.265,.356,.38),(.78,.0,.43))
        c=g.blend(g.mul(rim,.65),c,rgb('352D22'))
        c=g.blend(g.mul(lift,.54),c,rgb('AAA28A'))
        relief=g.add(relief,g.mul(rim,-.41))
    else:
        lower=B.HEADER[2]-B.HEADER_SIZE[2]*.5
        q=g.node('CombineXYZ',[g.remap(x,-B.XW,B.XW),g.remap(z,lower,B.ROOF_Z),0.]).outputs[0]
        stain,rust,salt=g.channels(g.tex(sill,q,False))
        c=g.blend(g.mul(stain,.74),c,(.12,.112,.103,1.),'MULTIPLY')
        c=g.blend(g.mul(rust,.58),c,rgb('5F3E26'))
        c=g.blend(g.mul(salt,.59),c,rgb('969080'))
    g.bump(relief,.007,.58)
    g.finish(c,g.remap(pore,0.,1.,.55,.92))

def layout_shaders(mats):
    """Make saved graphs easy to inspect. Group nodes by distance from
    the output. Give the generated masks a key in the editor."""
    labels={
        'Sawn_fir_negative':'R grain   G relief   B pores',
        'Pour_history':'R water   G rust   B salts',
        'End_history':'R grime   G peel   B oxide',
        'Sill_runs':'R water   G rust   B salts',
        'Enamel':'R rust   G scuffs   B oil'}
    for m in mats.values():
        nt=m.node_tree
        upstream={n:[] for n in nt.nodes}
        for link in nt.links:
            upstream[link.to_node].append(link.from_node)
        depth={}
        def visit(n,k):
            if depth.get(n,-1)>=k:return
            depth[n]=k
            for p in upstream[n]:visit(p,k+1)
        for n in nt.nodes:
            if n.type=='OUTPUT_MATERIAL':visit(n,0)
        columns={}
        for n in nt.nodes:
            if n.type=='TEX_IMAGE' and n.image:
                key=n.image.name.removeprefix('HALL_')
                if key in labels:n.label=labels[key]
                n.width=249
            columns.setdefault(depth.get(n,-1),[]).append(n)
        for col,items in columns.items():
            for j,n in enumerate(items):
                n.location=(680-col*332,(.5*(len(items)-1)-j)*489)
                n.select=False
        if 'Principled BSDF' in nt.nodes:
            nt.nodes.active=nt.nodes['Principled BSDF']


def materials():
    mats={k:surface(k,*a) for k,a in {
        'Cold_join':('4A4B43',.86), 'Lintel':('72736C',.8),
        'Footing':('605F5A',.84),'Upper':('5D5E57',.81),'Parapet':('767568',.78),
        'Coping':('837F72',.82),'Drip_edge':('71695C',.65,.38),
        'Fold':('626760',.64,.35),'Patina':('79776A',.61,.49),
        'Drain':('3E423B',.62,.41),
        'Cold':('394849',.71), 'Umber':('483E32',.77),
        'Dado_cold':('495D5E',.66),'Dado_warm':('5C5246',.69),
        'End_cast':('555F5D',.8),'End_cast_warm':('49443D',.78),
        'Rib_cold':('384748',.71),'Rib_warm':('4A4036',.74),
        'Wall':('383C39',.87), 'Shadow':('262C2B',.82), 'Surround':('313534',.82),
        'Core':('7E756A',.93),'Ochre':('8A7052',.75),
        'Spotted':('595348',.79),'Biscuit':('9C957F',.76),
        'Renewal':('54564B',.69),
        'Duct':('383E3B',.58,.34), 'Tar':('252423',.65,.1),
        'Iron':('484841',.53,.5), 'Lead':('686E68',.48,.51),
        'Zinc':('908D7F',.52,.63), 'Primer':('72482F',.74,.18),
        'Fuse':('858578',.51,.22), 'Cable':('292725',.51,.04),
        'Enamel':('616A63',.60,.31), 'Rim':('514B3D',.56,.44), 'Soot':('292626',.73,.33),
        'Void':('232624',.98), 'Brass':('736243',.42,.58), 'Slip':('B1A685',.85),
        'OldPlug':('575045',.87), 'Switch':('6E7067',.6,.4),
        'Riser':('4D504C',.6,.37),'Linen':('968465',.82)
    }.items()}
    # The receipt follows the package through the farm.
    mats['Cast']=supplied.take('HALL',lambda name: assets.pbr('HALL_Cast',name),board_cast)
    for k in ('Kicker','Stencil','Break'):
        mats[k]=adapt_cast(mats['Cast'],k)
    fracture_colour(mats['Core'])
    end_history()
    for k in ('Cold','Umber','Wall','Shadow','Renewal','OldPlug','Cold_join',
              'Dado_cold','Dado_warm','End_cast','End_cast_warm','Rib_cold','Rib_warm'):
        limewash(mats[k],.75 if k=='Cold' else .54,
                 lining=k.startswith(('Dado','Rib')) or k in ('Cold','Umber'),
                 cast=k if k.startswith('End_cast') else False)
    for k in ('Iron','Lead','Duct','Fuse','Zinc','Switch','Rim','Enamel','Brass',
              'Fold','Patina','Drip_edge','Drain','Riser'):
        iron_finish(mats[k])
    cabinet_finish(mats['Fuse'])
    mid=B.HEADER[2]
    half=B.HEADER_SIZE[2]/2
    sill=beam_weather()
    slab_finish(mats['Lintel'],mid-half,mid+half,.80,sill)
    slab_finish(mats['Upper'],mid+half,B.ROOF_Z,.74,sill)
    slab_finish(mats['Parapet'],B.GALLERY[1]+.36,B.GALLERY[2]-.08,.85)
    # No need to evaluate the full slab shader on the dark vertical jambs.
    # A single elevation sample picks up a few lime specks in the soot.
    jamb=Shader(mats['Surround'])
    x,_,z=jamb.channels(jamb.node('TexCoord').outputs['Object'])
    uv=jamb.node('CombineXYZ',[jamb.mul(x,.273),jamb.mul(z,.354),0.]).outputs[0]
    chip=jamb.channels(jamb.tex(tex_file('painted_concrete'),uv,False))[0]
    jamb.finish(jamb.blend(jamb.remap(chip,.026,.188),rgb('282D2C'),rgb('49483F')),.83)
    limewash(mats['Footing'])
    limewash(mats['Coping'],.93)
    for i,w in enumerate(LAMP_POWER):
        label='EMIT_Opal_%d'%i
        m=surface(label,'DBBA90',.31)
        opal_shader(m,i)
        mats[label]=m
    layout_shaders(mats)
    return mats

def envelope():
    h=B.ROOF_Z
    y0,y1=B.HIGH_Y
    for s,finish in ((-1,'Cold'),(1,'Umber')):
        w=Batch('End_wall_'+finish)
        w.block((s*(B.XW+WALL_T/2),(B.FAR+B.BACK)/2,h/2),
                (WALL_T,B.FAR-B.BACK,h),finish)
        w.block((s*(B.XW+WALL_T/2),(y1+y0)/2,(B.HIGH_Z+h)/2),
                (WALL_T,y1-y0,B.HIGH_Z-h),finish)
        w.make()
        end_ribs(s,finish)
    for label,y,finish in (('Rear',B.BACK-WALL_T/2,'Wall'),('Bay_backing',B.FAR+WALL_T/2,'Shadow')):
        box(label,(0,y,h/2),((B.XW+WALL_T)*2,WALL_T,h),finish,0)
    sk=Batch('Skirting')
    for s in (-1,1):
        sk.block((s*(B.XW-.042),(B.FAR+B.BACK)/2,.103),(.084,B.FAR-B.BACK,.206),'Tar')
    sk.block((0,B.FAR-.016,.088),(B.XW*2-.18,.032,.176),'Duct')
    sk.make(.006)
    base=Batch('Cove')
    base.block((0,B.FAR-.079,.012),(B.XW*2-.217,.162,.024),'Tar')
    for s in (-1,1):
        base.block((s*(B.XW-.088),(B.FAR+B.BACK)/2,.017),(.176,B.FAR-B.BACK,.034),'Tar')
    base.make(.001)

def buckled_vertical(batch,section,side,y,z0,z1,finish,key):
    """The flange stays in contact with the wall. A few of the pressed
    channel webs are partly stove in just above the collision rail."""
    r=random.Random(key)
    t=r.uniform(.07,.52)
    w=r.uniform(.021,.051)
    dent=r.uniform(.018,.049)
    skew=r.choice((-1,1))
    verts=[]; faces=[]
    steps=[(0.,0.),(t-w,0.),(t-.32*w,.36),(t,.96),(t+.34*w,.56),
           (t+w,.25),(t+1.68*w,.0),(1.,.0)]
    n=len(section)
    for j,(height,factor) in enumerate(steps):
        for k,(depth,v) in enumerate(section):
            q=factor if 2<k<7 else 0.
            u=depth-q*dent*(1+skew*v*5.3)
            pos=y+v+q*skew*.022
            verts.append((side*(B.XW-u),pos,B.mix(z0,z1,height)))
            if j:
                a=(j-1)*n+k
                b=(j-1)*n+(k+1)%n
                faces.append((a,b,b+n,a+n))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    if side==1:faces=[f[::-1] for f in faces]
    batch.add(verts,faces,finish)

def end_ribs(s,finish):
    """Repainted dado. Acoustic channels bolted in bays above and, on the
    north return, a pair of diagonal wind braces within the lining depth."""
    r=random.Random(SEED+s)
    cold=s<0
    panel='Dado_cold' if cold else 'Dado_warm'
    rib='Rib_cold' if cold else 'Rib_warm'
    pier='End_cast' if cold else 'End_cast_warm'
    lo,hi=BREAST
    beam=Batch('Transoms_'+finish)
    width=B.FAR-B.BACK
    yc=(B.FAR+B.BACK)/2
    dado=Batch('Kicklining_'+finish)
    flutes=Batch('Flutes_'+finish)
    feet=Batch('Clip_angles_'+finish)
    # The backing wall shows through the quirk between the kick panels.
    for k in range(PANEL_COUNT):
        w=width/PANEL_COUNT
        y=B.BACK+(k+.5)*w
        d=.050+r.uniform(-.002,.002)
        for a,b in ((.206,lo-.041),(lo+.040,hi-.022)):
            dado.block((s*(B.XW-d/2),y,(a+b)*.5),(d,w-.007,b-a),
                       panel if k%11!=2 else finish)
    dado.make(.003)
    # A hardwood collision rail, paint almost gone from the top edge.
    for z,d,h,m in ((lo,.098,.118,finish),(lo-.061,.065,.013,'Tar'),
                    (hi,.149,.188,finish),(hi+.115,.123,.034,'Duct'),
                    (6.986,.151,.223,finish),(9.975,.177,.224,finish)):
        beam.block((s*(B.XW-d/2),yc,z),(d,width,h),m)
    beam.make(.009)
    for j in range(RIB_COUNT):
        y=B.BACK+(j+.5)*width/RIB_COUNT+r.uniform(-.002,.002)
        if any(abs(y-p)<c/2+.078 for p,c in END_STRAPS):continue
        # The full backing wall touches the roof. The individual
        # pressed profiles finish just short of the soffit.
        high=B.HIGH_Y[0]+.155<y<B.HIGH_Y[1]-.155
        height=(B.HIGH_Z if high else B.ROOF_Z)-.020
        for k,(a,b) in enumerate(((hi+.13,6.89),(7.084,9.881),(10.079,height))):
            if cold and k==0 and BRACED[0]<y<BRACED[1]:continue
            # Trapezoidal pressed channel, wider foot scalloped either side.
            d=.091+r.uniform(-.003,.003)
            u=.049+r.uniform(-.002,.003)
            mat='Renewal' if (s,j,k) in REPAIRS else rib
            if mat=='Renewal': d+=.012
            profile=[(.0,-u-.032),(.014,-u-.032),(.016,-u-.018),(d-.004,-u),
                     (d,-u+.007),(d,u-.006),(d-.003,u),(d*.18,u+.018),
                     (.013,u+.033),(0,u+.033)]
            v=[(s*(B.XW-t),y+dy,a) for t,dy in profile]
            if k==0 and j in (37,40,46,55,63,69,75):
                buckled_vertical(flutes,profile,s,y,a,b,mat,SEED+j+137*s)
            else:
                lean=.0035*math.sin(j*49.+k*17.)
                flutes.prism(v,(0,lean,b-a),mat)
            if y<-4:continue
            # The sightline over the net runs across the worn lower shoes.
            for z in (a+.030,b-.031):
                feet.block((s*(B.XW-d*.53),y,z),(d+.024,.119,.048),'Duct')
                feet.rod((s*(B.XW-d-.010),y,z),(s*(B.XW-d-.025),y,z),.012,'Iron',7,False)
    flutes.make()
    feet.make()
    uprights=Batch('Deep_returns_'+finish)
    for i,(y,w) in enumerate(END_STRAPS):
        # End strips meet the raised roof at its two returns. Do not
        # extend into the skylight. Leave clearance under the four opals.
        top=B.ROOF_Z
        depth=.186
        inside=cold and BRACED[0]<y<BRACED[1]
        for a,b in ((.21,hi-.116),(hi-.104,6.95),(6.962,top)):
            if inside and a==hi-.104:continue
            d=.094 if a<2 else depth
            if a<2 and any((x*s>0 and abs(c-y)<w/2+.20) for x,c,z in B.WALL_LIGHTS):d=.086
            uprights.block((s*(B.XW-d/2),y,(a+b)/2),(d,w,b-a),pier)
        start=6.986 if inside else hi
        for edge in (-1,1):
            uprights.block((s*(B.XW-.083),y+edge*(w/2-.045),(top+start)/2),
                           (.175,.041,top-start),finish)
    uprights.make(.012,2)
    if cold: end_brace()


def brace_feed(x,a,b,f,g):
    # A short cast-in run between two inspection elbows. It stands off
    # the concrete on the far leg of the wind brace, clearing the web bolts.
    s=Batch('Wind_drop')
    axis=V((0,b-a,g-f)).normalized()
    width=axis.cross(X)
    centre=V((x+.345,a-.068,f))
    turn=Z.rotation_difference(axis)
    def at(z):return centre+axis*((z-f)/axis.z)
    first,last=at(f+.25),at(g-.182)
    # The conduit enters the beam on either side of a splice.
    s.sweep([first-X*.139,first-X*.046,first-X*.018+axis*.009,
             first-X*.006+axis*.023,first+axis*.048,last-axis*.048,
             last-X*.006-axis*.023,last-X*.018-axis*.009,last-X*.046,
             last-X*.139],.030,'Riser',16)
    for endpoint in [first,last]:
        s.rod(endpoint-X*.119,endpoint-X*.093,.082,'Iron',18)
        s.rod(endpoint-X*.098,endpoint-X*.063,.055,'Rim',10,False)
    for clip,z in enumerate([4.182,4.846,5.625,6.473]):
        pos=at(z)
        s.block(pos-X*.104,(.024,.174,.074),'Iron',turn)
        s.block(pos-X*.057,(.079,.046,.039),'Iron',turn)
        s.rod(pos-axis*.023,pos+axis*.023,.038,'Patina' if clip==1 else 'Iron')
        for side in [-1,1]:
            anchor_head(s,pos+width*(side*.065)-X*.094,X,.011,'Lead')
    p=at(5.91)
    s.rod(p-axis*.087,p+axis*.087,.044,'Iron',12)
    for side in [-1,1]:
        h=p+axis*(side*.077)
        s.rod(h-axis*.009,h+axis*.009,.052,'Rim',8,False)
    s.make()

def end_brace():
    """An old wind panel with the V of its stiffeners echoing the main row."""
    x=-B.XW
    left,right=BRACED
    shelf=Batch('End_shear_panel')
    y=(left+right)/2
    for z,d,h in ((3.536,.179,.19),(3.677,.168,.041),(5.026,.133,.111)):
        shelf.block((x+d/2,y,z),(d,right-left,h),'Cold')
    # The transom has a bottom return and a recessed gasket at panel
    # level. Stop the return behind both diagonals.
    shelf.block((x+.097,y,4.959),(.042,right-left,.037),'Tar')
    shelf.block((x+.115,y,4.976),(.034,right-left,.021),'Patina')
    shelf.block((x+.146,y,3.408),(.048,right-left,.065),'Duct')
    shelf.make(.005)
    lining=Batch('Wind_panel_sheets')
    clips=Batch('Wind_panel_clips')
    rng=random.Random(SEED-147)
    for k in range(5):
        length=(right-left)/5
        u=left+(k+.5)*length
        for low,high in ((2.471,3.444),(3.681,4.977),(5.076,6.89)):
            d=rng.uniform(.031,.046)
            lining.block((x+d/2,u,(low+high)/2),(d,length-.019,high-low),'Cold')
            for side in (-1,1):
                for at in (low+.09,high-.088):
                    if rng.random()<.10:continue
                    p=V((x+d,u+side*(.5*length-.087),at))
                    clips.rod(p-.002*X,p+.007*X,.024,rng.choice(['Iron','Duct','Rim']),9)
        if k>0:
            lining.block((x+.01,u-length*.5,4.66),(.019,.029,4.451),'Tar')
    lining.make(.004)
    clips.make()
    diag=Batch('Wall_diagonals')
    shoe=Batch('Wind_brace_fishplates')
    bolts=Batch('Wind_brace_rivets')
    for j,(a,b) in enumerate(((4.318,2.814),(4.806,5.977))):
        f=3.64; g=6.932
        slope=(b-a)/(g-f)
        if j==1:brace_feed(x,a,b,f,g)
        w=.524 if j==0 else .438
        for m,n in ((f,LEDGE_Z-.005),(LEDGE_Z+.006,g)):
            def pt(y,z):return (x+.119,y,z)
            l=a+slope*(m-f)
            h=a+slope*(n-f)
            p=[pt(l-w/2,m),pt(l+w/2,m),pt(h+w/2,n),pt(h-w/2,n)]
            diag.prism(p,(.114,0,0),'End_cast')
        # A web plate bridges the splice. Toe plates wrap to the return
        # behind it. Terminate each arm in a separate upper bearing.
        def web(v,dz,d=.232):
            return V((x+d,a+slope*(LEDGE_Z+dz-f)+v,LEDGE_Z+dz))
        for side in (-1,1):
            u=side*w*.5
            p=[web(u-.022,-.087,.108),web(u+.022,-.087,.108),
               web(u+.022,.091,.108),web(u-.022,.091,.108)]
            shoe.prism(p,X*.149,'Iron')
        w0=w/2+.032
        shoe.prism([web(-w0,-.071),web(w0,-.071),web(w0,.069),web(-w0,.069)],X*.031,'Drain')
        for lower,upper in [(-.128,-.064),(.063,.118)]:
            shoe.prism([web(-w0+.018,lower),web(w0-.018,lower),
                        web(w0-.018,upper),web(-w0+.018,upper)],X*.017,'Patina')
        for side in (-1,1):
            anchor_head(bolts,web((w*.5-.083)*side,0,.263),X,.031,'Zinc')
        shoe.block((x+.134,b,g-.041),(.264,w+.138,.108),'Duct')
        shoe.block((x+.138,b,g-.098),(.235,w+.063,.024),'Fold')
    diag.make(.011,2)
    shoe.make(.004)
    bolts.make()
    void=Batch('Clasp')
    void.block((x+.18,4.567,3.647),(.134,1.114,.104),'Duct')
    for a in range(5):
        anchor_head(void,(x+.247,4.15+a*.205,3.647),X,.024,'Iron')
    void.make()

def opal_shader(m,i):
    # Thick cream glass, dark at its rebate. The actual lamp is an emitter
    # behind a guard, not a point light. One warm patch survives defocus.
    g=Shader(m)
    tex=g.node('TexCoord')
    xyz=tex.outputs['Generated']
    p=g.vec('SUBTRACT',xyz,(.50,.475 if i%2 else .523,.47))
    p=g.vec('MULTIPLY',p,(.24,1.28,1.79))
    dist=g.node('VectorMath',[p],operation='LENGTH').outputs['Value']
    halo=g.remap(dist,.14,.87,1.,.14)
    dust=g.noise(tex.outputs['Object'],31,2,.69)
    a=g.mul(halo,g.remap(dust,.20,.8,.66,1.))
    core=('F9C086','FFD099','FACA93','F6C18C')[i]
    bulb=g.blend(a,rgb('814726'),rgb(core))
    tint=OPAL_TRANSMISSION[i]
    g.set(g.p,'Emission Color',g.blend(1.,bulb,(tint,tint,tint,1.),'MULTIPLY'))
    g.set(g.p,'Emission Strength',LAMP_POWER[i])
    g.bump(dust,.0007,.48)

def opals():
    for i,(x,y,z) in enumerate(B.WALL_LIGHTS):
        s=-1 if x<0 else 1
        t,w,h=B.OPAL_SIZE
        b=Batch('Lantern_%d'%i)
        # Compression gasket, flanged die-cast back tray and hood.
        hood='Soot' if i in SOOT else 'Rim'
        b.block((s*(B.XW-.051),y,z),(.103,w+.080,h+.066),'Iron')
        b.block((x+s*t*.45,y,z),(.034,w+.038,h+.034),'Rim')
        b.block((x+s*t*.31,y,z),(.013,w+.014,h+.013),'Cable')
        b.block((x-s*.024,y,z+h/2+.014),(.135,w+.061,.016),hood,Q(Y,deg(3*s)))
        for side in (-1,1):
            b.block((x-s*.004,y,z+side*h*.51),(.094,w+.040,.014),'Iron')
            b.block((x-s*.004,y+side*(w*.5+.002),z),(.088,.021,h+.014),'Rim')
        b.make(.004,2)
        box('Opal_%d'%i,(x,y,z),B.OPAL_SIZE,'EMIT_Opal_%d'%i,.017,4)
        guard=Batch('Guard_%d'%i)
        for side in (-1,1):
            # Worn through on edges where the guard was opened.
            for v in (-1,1):
                anchor_head(guard,(x-.040*s,y+side*.131,z+v*.075),-s*X,.007,'Lead',True)
            yy=y+side*.069
            p=[(x-s*.017,yy,z-.086),(x-s*.049,yy,z-.083),(x-s*.056,yy,z-.079),
               (x-s*.06,yy,z-.063),(x-s*.06,yy,z+.065),(x-s*.056,yy,z+.078),
               (x-s*.050,yy,z+.083),(x-s*.014,yy,z+.084)]
            guard.sweep(p,.0042,'Iron',8)
        guard.rod((x-s*.050,y-.14,z),(x-s*.050,y+.14,z),.0035,'Rim',10)
        # The two heat-darkened housings were secured with bent straps.
        # Their centres just separate the two lobes of light in S1.
        if i in HOOD_STRAPS:
            offset,width=HOOD_STRAPS[i]
            yy=y+offset
            lip=[(.016,-.087),(.054,-.087),(.063,-.079),(.063,.079),
                 (.054,.087),(.016,.087),(.016,.081),(.049,.081),
                 (.055,.075),(.055,-.075),(.049,-.081),(.016,-.081)]
            guard.prism([(x-s*u,yy-width*.5,z+v) for u,v in lip],Y*width,'Rim')
            for a in (-1,1):
                anchor_head(guard,(x-s*.063,yy,z+a*.073),-s*X,.0048,'Soot')
        guard.make()

def register(b,s,y):
    """Disused hot-water register under a weathered expanded guard.
    The two mains disappear into sleeved holes in the building fabric."""
    x=s*(B.XW-.178)
    r=.048
    w=1.263
    elevations=[.310+.132*k for k in range(5)]
    for i,z in enumerate(elevations):
        a=V((x,y-w,z))
        d=V((x,y+w,z))
        b.rod(a,d,r,'Enamel',14)
        for end in (-1,1):
            p=d if end>0 else a
            b.rod(p-.058*Y,p+.054*Y,r*1.132,'Iron',14)
            b.rod(p-.009*Y,p+.009*Y,r*1.23,'Primer',14)
        if i<4:
            sign=-1 if i%2 else 1
            p=(a if sign<0 else d)+Y*sign*.039
            elbow=[p+.066*(Y*sign*sin(j*pi/10)+Z*(1-cos(j*pi/10))) for j in range(11)]
            b.sweep(elbow,r-.005,'Iron',12)
    for sign in (-1,1):
        z=elevations[0 if sign<0 else -1]
        a=V((x,y+sign*(w+.036),z))
        p=V((x,y+sign*(w+.136),z))
        end=V((s*(B.XW+.009),p.y,z))
        b.sweep([a]+corner(a,p,end,.042)+[end],.029,'Iron',12)
        b.rod(end-s*X*.071,end,.069,'Duct')
        b.rod(a,a+sign*Y*.041,.041,'Lead',8,False)
    # Valve stem and wheel, one handwheel missing.
    p=V((x,y-w-.099,elevations[0]))
    b.rod(p,p+Z*.118,.012,'Lead',10)
    b.rod(p,p+Z*.057,.036,'Iron',8,False)
    if s>0:
        p+=Z*.107
        b.wheel(p,.057,.006,'Primer')
        for k in range(3):
            b.rod(p,p+.057*(X*sin(k*2*pi/3)+Y*cos(k*2*pi/3)),.005,'Primer',6)
    # Two substantial wall cleats with toes underneath the lowest pipe.
    for dy in (-.88,.88):
        b.block((s*(B.XW-.096),y+dy,.549),(.054,.061,.63),'Duct')
        b.block((s*(B.XW-.156),y+dy,.242),(.191,.067,.044),'Iron')

def guards():
    for s,y in RADIATORS:
        r=random.Random(SEED+102*s)
        name='West' if s<0 else 'East'
        g=Batch('Register_'+name)
        register(g,s,y)
        g.make()
        frame=Batch('Radiator_rails_'+name)
        panel=Batch('Radiator_guard_'+name)
        w=2.95
        x=s*(B.XW-.319)
        z=.556
        for dz in (-1,1):
            p=z+dz*.346
            # Return along the top and bottom, folded double at the front.
            frame.block((x+s*.118,y,p),(.226,w+.038,.023),'Iron')
            frame.block((x,y,p-dz*.012),(.034,w+.046,.043),'Enamel')
        for j in range(4):
            v=y+(j/3-.5)*w
            frame.block((x,v,z),(.038,.041,.68),'Iron')
            for dz in (-1,1):
                p=V((x,v,z+.286*dz))
                if j in (0,3):
                    frame.block(p+s*X*.134,(.269,.042,.029),'Iron')
                anchor_head(panel,p-X*.019*s,-X*s,.0103,'Lead')
        frame.make(.0025)
        # Front grille. A ball strike has bowed several slats on the East
        # side, the worst one slipped its foot and now sits inside the frame.
        for k in range(GUARD_BARS):
            yy=y+w*((k+.50)/GUARD_BARS-.5)
            if min(abs(yy-y-(j/3-.5)*w) for j in (1,2))<.039:continue
            dent=(.046*max(0,1-abs(k-13)/5)) if s>0 else .0
            slip=k==13 and s>0
            tilt=r.uniform(-.011,.011)
            shape=[]
            for t in (-1,-.38,-.16,.092,.38,1):
                d=dent*max(0,1-abs(t+.182)*1.35)
                d+=.035*max(0,-t) if slip else 0
                shape.append((x+s*(d+.011),yy+.025+tilt*t,z+.338*t+(.022 if slip and t==-1 else 0)))
            poly=shape+[(a+s*.009,b,c) for a,b,c in reversed(shape)]
            panel.prism(poly,(0,-.046,0),'Iron' if k%16!=2 else 'Enamel')
        panel.make()

def arm_boundary(z):
    """Widths in the XZ elevation from the centre of one stem.
    A horizontal crotch and two short splays buttress the inner returns.
    """
    root=B.PIER_TOP
    b=B.PIER_W*.5
    end=PITCH/2
    if z<=B.FORK_Z: return 0,b
    if z<=root: return 0,b+.265*(z-B.FORK_Z)/(root-B.FORK_Z)
    f=(z-root)/(B.FORK_TOP-root)
    lo=.173+(end-.586-.173)*f
    hi=b+.265+(end-.011-b-.265)*f
    return lo,hi

def breakout(r,holewidth):
    """Corner cuts in the plinths and stems. Millimetre nicks, occasionally
    a longer flake with one sloping lip. No loose scatter on the court."""
    zc,half,depth=holewidth
    count=r.randint(6,12)
    return [(zc+half*t,depth*max(.0,1-t*t)**.66*r.uniform(.87,1.11)*(1+.33*t))
            for t in [j/count*2-1 for j in range(count+1)]]

def casting(batch,bounds,y,depth,z0,z1,seams,m,damage,r,edge=.017):
    # Cast each part as a stack of closed sections. Recess the horizontal
    # stop joints, let the battered bevel vary along the front two arrises.
    profiles=[]
    # A broken arris exposes a ragged strip, widest around the impact.
    core_rng=random.Random(SEED+round(bounds(z0)[0]*1293+z1*10))
    lip_rng=random.Random(batch.name+' cold lift')
    # Small losses around the ends of stop boards. Some corners expose
    # the aggregate at the lift line, others retain the complete arris.
    scars=[[],[]]
    for stop in seams:
        edge_side=lip_rng.randrange(2)
        depth_cut=lip_rng.uniform(.014,.078)
        if batch.name in ('HALL_P2_Shaft','HALL_P0_Arm_R','HALL_P1_Shaft'):
            depth_cut=max(depth_cut,.052)
        scars[edge_side].append((stop+lip_rng.uniform(-.023,.023),
                                 lip_rng.uniform(.058,.14),depth_cut))
        if lip_rng.random()<.39:
            scars[1-edge_side].append((stop-.012,.062,.026))
    # Several independent fronts of laitance along each seam. Only the
    # seams need more sections across the face. The rows above and below
    # stay aligned so that a crack never opens a hole through the mesh.
    intervals=32 if z0<B.PIER_TOP else 22
    if not seams: intervals=1
    front=3+intervals
    recesses={}
    for joint in seams:
        cuts=[(lip_rng.uniform(-.03,1.03),lip_rng.uniform(.04,.182),
               lip_rng.uniform(.009,.033)) for _ in range(lip_rng.randint(2,5))]
        recesses[joint]=[
            max([.0]+[d*max(0.,1.-abs(j/intervals-u)/r) for u,r,d in cuts])
            *lip_rng.uniform(.55,1.31) for j in range(intervals+1)]
    zs={z0,z1}
    for k in range(2):
        paths=[breakout(r,params) for side,params in damage if side==k]
        paths.extend(breakout(lip_rng,params) for params in scars[k])
        profiles.append(paths)
        zs.update(z for keys in paths for z,d in keys if z0<z<z1)
    steps=math.ceil((z1-z0)/.109)
    for j in range(1,steps):
        zs.add(z0+(z1-z0)*(j+r.uniform(-.29,.29))/steps)
    if z0<B.FORK_Z<z1: zs.add(B.FORK_Z)
    for z in seams:
        zs.update([z-.037,z-.019,z-.009,z-.004,z+.002,z+.008,z+.023,z+.041])
    zs.update([z0+.008,z1-.014])
    last=None
    for z in sorted(zs):
        # maximum recess of 6 mm at successive pours
        dm,joint=min([(10,None)]+[(abs(z-k),k) for k in seams])
        recess=max(0,min(.007,(.0075-dm)*.72))
        if z in (z0,z1): recess=.005
        left,right=bounds(z)
        l=left+recess
        h=right-recess
        a=y+recess
        back=y+depth-recess
        row=[]
        for side in (0,1):
            t=0
            for path in profiles[side]:
                for q0,q1 in zip(path,path[1:]):
                    if q0[0]<=z<=q1[0]:
                        t=max(t,q0[1]+(q1[1]-q0[1])*(z-q0[0])/max(q1[0]-q0[0],.000001))
                        break
            e=edge+r.uniform(-.0046,.0046)
            d=e+t
            corners=[(d,0), (d*r.uniform(.59,.69),d*r.uniform(.183,.247)),
                     (d*r.uniform(.26,.344),d*r.uniform(.512,.60)), (0,e+t*.87)]
            if t>.009:
                for index in (1,2):
                    u,v=corners[index]
                    corners[index]=(u+t*core_rng.uniform(-.109,.11),
                                    v+t*core_rng.uniform(-.125,.118))
            if not side:
                row.extend((l+dx,a+dy,z) for dx,dy in reversed(corners))
            else:
                row.extend((h-dx,a+dy,z) for dx,dy in corners)
        if intervals>1:
            x0,x1=row[3][0],row[4][0]
            mid=[]
            for j in range(1,intervals):
                cut=0.
                if dm<.041:
                    dent=recesses[joint][j]
                    cut=max(0,dent-dm*lip_rng.uniform(.5,1.36))
                    cut+=max(0,.011-dm)*lip_rng.uniform(-.21,.52)
                mid.append((x0+(x1-x0)*j/intervals,a+cut,z))
            row[4:4]=mid
        row.extend([(h,back-edge,z),(h-edge,back,z),(l+edge,back,z),(l,back-edge,z)])
        count=len(row)
        start=len(batch.verts)
        batch.verts.extend(row)
        def face(f,mat):
            batch.faces.append(f)
            batch.ids.append(batch.slots.setdefault(mat,len(batch.slots)))
            batch.smooth.append(False)
        if last is None:
            face(tuple(reversed(range(start,start+count))),m)
        else:
            mat='Cold_join' if dm<.006 and last>z-.011 else m
            for i in range(count):
                a=start+i
                b=start+(i+1)%count
                chipped=(i in (0,1,2) and row[3][0]-l>edge+.013 or
                         front<=i<front+3 and h-row[front][0]>edge+.013)
                raw=chipped and (i in (1,front+1) or core_rng.random()<.46)
                surface='Break' if raw else mat
                if dm<.045 and 3<=i<front:
                    offset=max(row[i][1],row[i+1][1])-y
                    if offset>.012:
                        surface='Core' if dm>.007 or core_rng.random()<.35 else 'Cold_join'
                    elif dm<.009 and core_rng.random()<.32:
                        surface=m
                face((a-count,b-count,b,a),surface)
        last=z
    face(tuple(range(start,start+count)),m)

def plinth(i,x):
    a,d,h=B.PLINTH
    yf=B.PLINTH_Y
    b=Batch('P%d_Plinth'%i)
    r=random.Random(SEED+76*i)
    damage=FOOT_CUTS[i]
    casting(b,lambda z:(x-a*.5,x+a*.5),yf,d,0,h,(), 'Kicker',damage,r,.024)
    b.make()
    box('P%d_Grout'%i,(x,FRONT+B.PIER_D/2,h+.012),
        (B.PIER_W+.065,B.PIER_D+.065,.024),'OldPlug',.006)

def forks():
    for i,x in enumerate(B.PIERS):
        plinth(i,x)
        r=random.Random(SEED+19*i)
        damage=[(0,(r.uniform(.73,1.02),.145,.028)),
                (1,(r.uniform(1.15,1.54),.077,r.uniform(.017,.057))),
                (i%2,(r.uniform(1.71,2.14),.065,.029))]
        stem=Batch('P%d_Shaft'%i)
        casting(stem,lambda z:(x-arm_boundary(z)[1],x+arm_boundary(z)[1]),
                FRONT,B.PIER_D,B.PLINTH[2]+.024,B.PIER_TOP,
                (1.044,2.117),'Cast',damage,r)
        stem.make()
        for s in (-1,1):
            a=Batch('P%d_Arm_%s'%(i,'L' if s<0 else 'R'))
            damage=[(i%2,(r.uniform(3.55,5.15),.102,.033)),
                    (1-i%2,(r.uniform(5.76,7.29),.119,.031))]
            def bounds(z):
                left,right=arm_boundary(z)
                return (x+left,x+right) if s==1 else (x-right,x-left)
            casting(a,bounds,FRONT,B.PIER_D,B.PIER_TOP,B.FORK_TOP,
                    (4.808,6.656),'Cast',damage,r)
            a.make()
    header()

def header():
    hx,hy,hz=B.HEADER
    width,depth,height=B.HEADER_SIZE
    y=hy-depth/2
    z=hz-height/2
    box('Header',B.HEADER,B.HEADER_SIZE,'Lintel',.015,2)
    # One compression shoe at each of the five nodes. The middle three
    # straddle the 22 mm joints between pairs of neighbouring arms.
    for j,x in enumerate(BEARINGS):
        s=Batch('Bearing_%d'%j)
        c=Batch('Bearing_keys_%d'%j)
        s.block((x,hy,z-.079),(1.38,.941,.11),'Footing')
        s.block((x,hy,z-.018),(1.319,.922,.036),'Tar')
        s.block((x,hy,z-.137),(1.294,.916,.024),'Duct')
        s.make(.006)
        for a in (-1,1):
            for b in (-1,1):
                p=V((x+a*.551,hy+b*.374,z-.158))
                anchor_head(c,p+Z*.01,-Z,.021,'Iron')
        c.make()
    s=Batch('Beam_joints')
    # Pour lines at the half bays and the width of the old snap-tie cones.
    for x in sorted(B.PIERS+tuple(BEARINGS)):
        s.block((x,y-.00015,hz),(.012,.0011,height-.019),'Cold_join')
        s.block((x,hy,z-.00015),(.011,depth-.031,.0011),'Cold_join')
        for side in (-1,1):
            for dz in TIE_ROWS:
                a=V((x+side*.148,y,hz+dz))
                s.rod(a-Y*.002,a+Y*.001,.018,'Cold_join',10)
    s.make()
    return_slots()

def return_slots():
    # The clerestory is set back just beyond the last row of glass. It
    # cannot shorten the roof aperture or cast a third grid of shadows.
    y=B.SKYLIGHT[3]+.072
    lo=B.HEADER[2]+B.HEADER_SIZE[2]*.5
    hi=B.ROOF_Z
    z=RETURN_Z
    ht=RETURN_H
    wid=RETURN_W
    wall=Batch('Upper_closure')
    dress=Batch('Upper_returns')
    screws=Batch('Upper_dogs')
    face_depth=.152
    r=random.Random(SEED+893)
    def portion(x0,x1,a,b,m='Upper'):
        wall.block(((x0+x1)/2,y+face_depth/2,(a+b)/2),(x1-x0,face_depth,b-a),m)
    for j in range(UPPER_GRILLES):
        l,h=register_range(j)
        mid=(l+h)*.5
        near=mid-wid/2
        far=mid+wid/2
        for a,b in ((l+.005,near),(far,h-.005)):portion(a,b,lo,hi)
        portion(near,far,lo,z-ht/2)
        portion(near,far,z+ht/2,hi)
        if j:wall.block((l,y+.078,(lo+hi)/2),(.014,.142,hi-lo),'Cold_join')
        dress.block((mid,y+.153,z),(wid,.014,ht),'Void')
        # Rolled steel reveals, a projecting sill, a little flange at the
        # head and two dogs either side. One old vent is stuck half shut.
        for sign in (-1,1):
            p=mid+sign*(wid-.021)*.5
            dress.block((p,y+.061,z),(.030,.141,ht),'Iron')
            dress.block((mid,y+.042,z+sign*(ht/2-.009)),(wid,.128,.018),'Iron')
            for dz in (-.147,.147):
                a=V((p+sign*.027,y-.014,z+dz))
                screws.block(a,(.061,.013,.046),'Duct')
                screws.rod(a-Y*.016,a-Y*.005,.011,r.choice(['Iron','Duct','Lead']),6,False)
        dress.block((mid,y-.017,z+ht*.5),(wid+.05,.027,.037),'Iron')
        dress.block((mid,y-.017,z-ht*.5),(wid+.08,.098,.023),'Duct',Q(X,deg(4.3)))
        dress.block((mid,y-.061,z-ht*.5-.016),(wid+.08,.012,.022),'Iron')
        tilt=42 if j==6 else r.uniform(17,26)
        for n in (-1,0,1):
            rot=Q(X,deg(tilt+r.uniform(-1.7,1.7)))
            if j==3 and n==0:rot=Q(Y,deg(-1.9))@Q(X,deg(12))
            dress.block((mid,y+.060,z+n*.117),(wid-.036,.128,.017),
                        'Duct' if j!=2 else 'Iron',rot)
    wall.make(.007)
    dress.make(.0024)
    screws.make()


def gallery():
    """Monolithic deck below a two-step parapet. Five ventilation banks
    sit down the shadowed walk behind it, entirely above the BAY seating."""
    y,z,h=B.GALLERY
    outer=B.XW-.175
    d=B.FAR-y
    s=Batch('Gallery_slab')
    s.block((0,y+.5*d,z+.106),(outer*2,d,.212),'Footing')
    s.block((0,y+.5*d+.026,z+.255),(outer*2,d-.052,.087),'Shadow')
    s.block((0,y+.5*d+.006,z+.320),(outer*2,d-.012,.071),'Parapet')
    s.make(.01)
    rng=random.Random(SEED+13)
    slab=Batch('Parapet_panels')
    fixing=Batch('Parapet_plugs')
    coping=Batch('Gallery_drips')
    brackets=Batch('Gallery_dogs')
    patina=random.Random(SEED+1108)
    # Each pair of panel lengths bears back onto one way of the canopy.
    for j in range(PARAPETS):
        l=max(-outer,(j-PARAPETS/2)*PITCH/2)
        r=min(outer,(j+1-PARAPETS/2)*PITCH/2)
        x=(l+r)*.5
        q=y+.054+rng.uniform(-.003,.003)
        slab.block((x,q+.109,(h+z+.258)/2),(r-l-.013,.218,h-z-.425),'Parapet')
        slab.block((x,y+.142,h-.044),(r-l-.009,.284,.088),'Footing')
        # Inverted channel over the old cast-in ledge, a bit uneven at
        # the cleats. Its folded lip casts a real dark line back onto the
        # recess. Both drain stacks pass in front of the leading edge.
        width=r-l-.020
        cap=y-patina.uniform(.062,.082)
        c=x+patina.uniform(-.003,.003)
        coping.block((c,(cap+y)*.5+.003,h-.04),(width,y-cap+.006,.077),'Coping')
        coping.block((c,cap+.013,h-.092),(width,.027,.035),'Drip_edge')
        coping.block((c,(cap+y)*.5,h-.081),(width,y-cap,.009),'Tar')
        coping.block((c,y-.004,h-.119),(width,.027,.075),'Duct')
        # The lower ledge has lost its coating in places. Face it with
        # short return panels and let the shadow gap run behind them.
        coping.block((c,y-.030,z+.168),(width,.084,.084),'Parapet')
        coping.block((c,y-.057,z+.114),(width,.031,.030),'Cold_join')
        coping.block((c,y-.021,z+.096),(width,.045,.016),'Duct')
        for end in [-1,1]:
            u=x+end*(width/2-.082)
            brackets.block((u,cap+.008,h-.064),(.043,.035,.098),'Iron')
            anchor_head(brackets,(u,cap-.009,h-.042),-Y,.010,'Lead')
            brackets.block((u,y-.023,z+.259),(.072,.076,.118),'Duct')
            brackets.rod((u,y-.077,z+.251),(u,y-.060,z+.251),.012,'Lead',7,False)
        if j:
            slab.block((l,q+.137,(h+z+.26)/2),(.045,.131,h-z-.376),'Cold_join')
            # Black seal still present on some of the upstands.
            if j in (1,3,4,7,8):
                length=patina.uniform(.58,.91)
                slab.block((l,q+.005,h-.109-length/2),(.024,.023,length),'Tar')
        for u in (l+.148,r-.140):
            for v in (z+.54,h-.22):
                point=V((u,q,v))
                fixing.rod(point-Y*.002,point+Y*.001,.022,'Cold_join')
                if rng.random()<.83:
                    fixing.rod(point-Y*.003,point-Y*.001,.014,rng.choice(['OldPlug','Footing']))
    slab.make(.007)
    fixing.make()
    coping.make(.0034)
    brackets.make()
    plenum()

def plenum():
    yf=B.FAR-.585
    face=B.FAR-.387
    base=B.GALLERY[2]+.378
    top=base+LOUVRE_H
    w=PITCH-.771
    outer=B.XW-.178
    edge=B.HEADER[2]-B.HEADER_SIZE[2]/2
    m=Batch('Gallery_reveals')
    # A deep soffit and darker returns between the banks.
    m.block((0,(yf+B.FAR)/2,(top+edge)*.5),
            (outer*2,B.FAR-yf,edge-top),'Shadow')
    m.block((0,(yf+B.FAR)/2,(B.GALLERY[1]+base)*.5),
            (outer*2,B.FAR-yf,base-B.GALLERY[1]),'Shadow')
    m.block((0,(B.FAR+B.HEADER[1]+.5)/2,edge+.113),
            (outer*2,B.FAR-B.HEADER[1]-.50,.218),'Shadow')
    left=-outer
    for i,x in enumerate(BEARINGS):
        right=x-w/2
        m.block(((left+right)/2,(yf+B.FAR)/2,(top+base)*.5),
                (right-left,B.FAR-yf,top-base),'Surround')
        louvres(i,x,base,face,w)
        left=x+w/2
    m.block(((left+outer)/2,(yf+B.FAR)/2,(top+base)*.5),
            (outer-left,B.FAR-yf,top-base),'Surround')
    closed=m.make(.011)
    # Bore the two roof drains through the shallow soffit. Iron
    # rings cover the chases from below without blocking either pipe.
    bore=Batch('Stack_cut')
    cuffs=Batch('Stack_sleeves')
    for idx,s in DRAINS:
        point=V((B.PIERS[idx]+s*PITCH*.5,STACK_Y,edge))
        bore.rod(point-Z*.053,point+Z*.25,.115,'OldPlug',20)
        steps=20
        rings=[point+V((r*cos(2*pi*t/steps),r*sin(2*pi*t/steps),z))
               for r,z in ((.104,0),(.150,0),(.150,.012),(.104,.012))
               for t in range(steps)]
        quads=[]
        for j in range(4):
            k=(j+1)%4
            for i in range(steps):
                q=(i+1)%steps
                quads.append((j*steps+i,j*steps+q,k*steps+q,k*steps+i))
        cuffs.add(rings,quads,'Duct')
        for a in (0.,pi/2,pi,1.5*pi):
            p=point+.131*V((cos(a),sin(a),0))
            cuffs.rod(p-Z*.011,p+Z*.005,.009,'Iron',7,False)
    subtract(closed,bore.make())
    cuffs.make()

def louvres(i,x,z,y,w):
    rng=random.Random(SEED+75*i)
    g=Batch('Louvre_cases_%d'%i)
    dogs=Batch('Grille_stiles_%d'%i)
    h=LOUVRE_H
    g.block((x,B.FAR-.031,z+h/2),(w,.054,h),'Void')
    step=w/LOUVRE_LEAVES
    for j in range(LOUVRE_LEAVES+1):
        mid=x+(j/LOUVRE_LEAVES-.5)*w
        g.block((mid,y+.015,z+h*.5),(.043,.261,h),'Duct')
        g.block((mid,y-.116,z+h*.5),(.061,.023,h),'Fold')
        g.block((mid-.014,y-.136,z+h*.5),(.019,.022,h),'Iron')
        if i in (0,1,3):
            # Retaining ears on the ends of each channel. The screw
            # heads are set back from the lip and never float over it.
            for dz in (.083,h*.5,h-.083):
                dogs.block((mid,y-.146,z+dz),(.081,.024,.056),'Fold')
                dogs.rod((mid,y-.156,z+dz),(mid,y-.17,z+dz),.015,'Iron',6,False)
    for sign in (-1,1):
        g.block((x,y-.022,z+h/2+sign*(h/2-.018)),(w,.33,.037),'Iron')
        g.block((x,y-.165,z+h/2+sign*(h/2-.047)),(w,.025,.055),'Fold')
        # The end angle is screwed through the seal to the jamb. Its
        # folded edge projects in front of the blade ends.
        end=x+sign*w/2
        g.block((end,y-.155,z+h/2),(.026,.117,h-.097),'Iron')
        g.block((end+sign*.023,y-.209,z+h/2),(.082,.014,h-.048),'Fold')
        g.block((end+sign*.054,y-.195,z+h/2),(.026,.016,h-.063),'Tar')
        for rel in (.137,.638,h-.162):
            anchor_head(dogs,(end+sign*.036,y-.215,z+rel),-Y,.013,'Lead')
    g.make(.003)
    dogs.make()
    slats=Batch('Gallery_louvres_%d'%i)
    lips=Batch('Folded_edges_%d'%i)
    for k in range(LOUVRE_LEAVES):
        mid=x+(k+.5-LOUVRE_LEAVES/2)*step
        angle=rng.uniform(15,29)
        if (i,k) in ((0,2),(1,1),(3,0)):angle=13
        if (i,k) in ((0,1),(2,2),(3,1)):angle=34
        offset=rng.uniform(-.009,.007)
        folded=rng.choice(['Fold','Fold','Fold','Patina','Enamel'])
        for j in range(VENT_SLATS):
            z0=z+(j+.50)*h/VENT_SLATS
            if (i,k,j) in MISSING_SLOTS:continue
            # Downturned runoff lip, retained by a folded edge.
            r=Q(X,deg(angle+rng.uniform(-1.45,1.45)))
            if (i,k,j) in TWISTED:r=Q(Y,deg(-2.7))@Q(X,deg(6.5))
            centre=V((mid,y-.021+offset,z0))
            profile=[(-.103,-.031),(-.103,.004),(.098,.004),(.098,-.004),
                     (-.096,-.004),(-.096,-.031)]
            face='Duct' if rng.random()<.73 else 'Iron'
            hem=folded if rng.random()<.84 else rng.choice(['Iron','Rim','Patina'])
            # The damaged bay has a local crease through several leaves.
            # Keep the bent ends captured by the frame.
            bow={(0,3,4):.021,(0,3,5):.047,(0,3,6):.060,(0,3,7):.024}.get((i,k,j),0)
            if bow:
                def dent(f):
                    a=max(0.,1-abs(f-.636)*4.45)
                    return centre+r@V(((step-.042)*(f-.5),a*bow,-.41*a*bow))
                for a,b in zip((0.,.39,.574,.636,.87),(.39,.574,.636,.87,1.)):
                    pts=[dent(a)+r@V((0,u,v)) for u,v in profile]
                    slats.prism(pts,dent(b)-dent(a),face)
                    slats.ids[-6]=slats.slots.setdefault(hem,len(slats.slots))
            else:
                a=[centre+r@V((-step/2+.021,u,v)) for u,v in profile]
                slats.prism(a,r@V((step-.042,0,0)),face)
                # Broad dark blade, a rolled lip rubbed to lighter paint.
                # A few folds have opened, revealing a raw zinc end.
                lips.block(centre+r@V((0,-.106,-.009)),(step-.064,.009,.028),hem,r)
                if rng.random()<.16:
                    u=rng.choice((-1,1))*(step/2-.108)
                    lips.block(centre+r@V((u,-.112,-.013)),(.135,.005,.016),'Zinc',r)
    slats.make()
    lips.make()

def chipped_rim(a,phase):
    # A number of shallow losses coalesce along a line of the form.
    return 1+.25*sin(3*a+phase)+.175*cos(5*a+phase*.37)+.115*sin(11*a)

def spall_core(batch,x,z,w,h,r,phase):
    # A knocked-away flake with a partial undercut, then the coarse core.
    n=88
    rim=[]
    for k in range(n):
        a=2*pi*k/n
        q=chipped_rim(a,phase)+r.uniform(-.101,.091)
        rim.append((q*(cos(a)-.165*sin(a)),sin(a)*q))
    v=[]
    for radius,depth,jitter in ((1.01,-.014,0),(1,.0011,.00068),(1.028,.0047,.0017),
                                (.903,.0081,.0013),(.856,.0115,.00080)):
        for u,a in rim:
            v.append((x+u*w*radius,FRONT+depth+r.uniform(-jitter,jitter),z+a*h*radius))
    f=[tuple(range(n)),tuple(reversed(range(4*n,5*n)))]
    for j in range(4):
        for k in range(n):
            a=n*j+k
            b=n*j+(k+1)%n
            f.extend([(a,a+n,b+n),(a,b+n,b)])
    batch.add(v,f,'Core')


def subtract(casting,cutter):
    # Only the repair sockets, the cabinet and three broken faces use real
    # cuts. Freeze the result now. No live Boolean dependency at render time.
    mod=casting.modifiers.new('HALL_Cut','BOOLEAN')
    mod.operation='DIFFERENCE'
    mod.object=cutter
    mod.solver='EXACT'
    mod.material_mode='TRANSFER'
    deps=bpy.context.evaluated_depsgraph_get()
    old=casting.data
    result=bpy.data.meshes.new_from_object(casting.evaluated_get(deps),depsgraph=deps)
    casting.modifiers.clear()
    casting.data=result
    cu=cutter.data
    bpy.data.objects.remove(cutter,do_unlink=True)
    bpy.data.meshes.remove(cu)
    bpy.data.meshes.remove(old)
    result.name=casting.name

def pea_gravel(b,x,z,w,h,r,phase):
    # Rounded inclusions and tiny, darker empty seats in the matrix.
    centres=[]
    for i in range(630):
        u,q=r.uniform(-1.1,1.1),r.uniform(-1.1,1.1)
        if math.hypot(u,q)>.77*chipped_rim(atan2(q,u),phase):continue
        size=r.uniform(.0029,.0128)
        dx=(u-.165*q)*w;dz=q*h
        if any(math.hypot(dx-cx,dz-cz)<size+rad for cx,cz,rad in centres):continue
        centres.append((dx,dz,size))
        m=r.choice(['Biscuit','Ochre','Spotted','Biscuit','Core','OldPlug','Core','Core','Core'])
        stretch=r.uniform(.52,1.08)
        lift=r.uniform(.10,.66)
        pts=[]
        n=6
        turn=r.uniform(0,pi)
        for depth,scale in [(-lift,.38),(-.061,.89),(1.025,1.)]:
            for k in range(n):
                a=turn+2*pi*k/n
                d=scale*size*r.uniform(.79,1.13)
                pts.append((x+dx+cos(a)*d,FRONT+.01056+size*depth,z+dz+stretch*sin(a)*d))
        f=[tuple(range(n)),tuple(reversed(range(2*n,3*n)))]
        for band in range(2):
            for k in range(n):
                a=band*n+k;d=band*n+(k+1)%n
                f.append((a,a+n,d+n,d))
        b.add(pts,f,m)

def old_fixings(cut,remains,r):
    for j,(x,z) in enumerate(FIXINGS):
        cx=B.PIERS[1]+x
        stop=.029 if j!=1 else .008
        start=V((cx,FRONT-.024,z))
        centre=V((cx,FRONT+stop,z))
        cut.rod(start,centre,.012,'Break',9,False)
        remains.rod(centre-Y*.004,centre+Y*.003,.0115,'OldPlug' if j==1 else 'Void',11)
        if j==1:
            remains.rod(centre-Y*.014,centre,.006,'Primer',7)
        if j==2:
            remains.rod(centre-Y*.019,centre,.007,'Zinc',8)

def fissure():
    b=Batch('P2_Hairline')
    r=random.Random(SEED*2)
    def fracture(a,d,thick):
        path=[a,d]
        for j in range(5):
            mid=[]
            for (x,z),(u,v) in zip(path,path[1:]):
                mid.extend([(x,z),((x+u)*.5+(v-z)*r.uniform(-.21,.21),
                                  (z+v)*.5+(x-u)*r.uniform(-.285,.285))])
            path=mid+path[-1:]
        left=[];right=[]
        for j,(x,z) in enumerate(path):
            w=thick*r.uniform(.54,1.23)*(1-.71*j/len(path))
            left.append((x-w,FRONT-.00056,z))
            right.append((x+w,FRONT-.00056,z))
        # Serrated lip on a closed, sub-millimetre crack strip.
        b.prism(left+list(reversed(right)),(0,.00092,0),'Tar')
        return path
    x=B.PIERS[2]
    path=fracture((x+.426,1.514),(x+.234,2.114),.0026)
    fracture(path[11],(x+.209,1.945),.00198)
    fracture(path[18],(x+.445,2.073),.00156)
    b.make()

def damage():
    a=Batch('Stone_inclusions')
    for i,(label,idx,u,z,w,h) in enumerate(SPALLS):
        r=random.Random(SEED+i*123)
        x=B.PIERS[idx]+u
        cut=Batch('Former')
        spall_core(cut,x,z,w,h,r,1.36*i)
        pea_gravel(a,x,z,w,h,r,1.36*i)
        if i==0:
            old_fixings(cut,a,r)
            # BOX_P1 marks the centre of a partly buried cabinet.
            # Cut the chase to 100 mm, with a little fitting allowance.
            bx,by,bz=B.BOX_P1
            sx,sy,sz=B.BOX_SIZE
            cut.block((bx,by+.028,bz),(sx-.006,sy-.037,sz-.003),'OldPlug')
        subtract(COLL.objects['HALL_P%d_%s'%(idx,label)],cut.make())
    a.make()
    fissure()

def anchor_head(batch,point,axis,r,m='Zinc',slot=False):
    p=V(point)
    d=V(axis).normalized()
    batch.rod(p-d*.0005,p+d*r*.25,r*1.42,'Primer' if m=='OldPlug' else 'Iron',12)
    batch.rod(p+d*r*.21,p+d*r*.94,r,m,10 if slot else 6,slot)
    if slot:
        rot=Z.rotation_difference(d)@Q(Z,.96+(p.z*1234)%pi)
        batch.block(p+d*r*.937,(1.51*r,.24*r,.09*r),'Void',rot)

def saddle(batch,p,axis,r,loose=False,backing=.0):
    """Bent galvanised strip with feet fastened to the concrete."""
    u=Y.cross(axis).normalized()
    p=V(p)
    r+=.0007
    width=.039
    stand=FRONT-backing-p.y
    def local(x,y):
        return p+u*x+Y*y-axis*width/2
    # The right foot of one clamp has pulled away leaving one screw hole.
    pull=.058 if loose else 0.
    def trace(rr,edge):
        a=[(-r-.029,stand-edge),(-rr,stand-edge),(-rr,.001)]
        for j in range(1,12):
            t=j/11
            a.append((-rr*cos(pi*t)+pull*.28*(t**3),-.001-rr*sin(pi*t)-pull*t**4))
        a+= [(rr+pull*.29,stand-edge-pull*1.16),(r+.029+pull*.28,stand-edge-pull*1.25)]
        return [local(x,y) for x,y in a]
    outline=trace(r+.004,.004)+list(reversed(trace(r,0)))
    batch.prism(outline,axis*width,'Lead' if not loose else 'Primer')
    for s in (-1,1):
        pos=p+u*(s*(r+.016))+Y*(stand-.0038)
        if loose and s>0:
            batch.rod(pos+Y*.002,pos+Y*.005,.0085,'Void')
        else:
            anchor_head(batch,pos,-Y,.0075)

def reducer(batch,p,axis,r):
    # Screw-in ferrule. The nut and threaded tail shrink towards the line.
    p=V(p)
    for i,j,w,m,n in [(-.003,.008,1.43,'Iron',16),(.008,.021,1.32,'Zinc',6),
                       (.021,.033,1.23,'Primer',16),(.033,.050,1.18,'Lead',8),
                       (.05,.064,1.085,'Cable',16)]:
        batch.rod(p+i*axis,p+j*axis,r*w,m,n,n>8)
    for a in (.024,.028):
        batch.rod(p+a*axis,p+(a+.002)*axis,r*1.25,'Zinc',12)

def line_path(j,z):
    """Centre of a pipe. A parabolic 480 mm dogleg changes the riser
    from plumb to the slope of the fork, with tangent joins at each end."""
    idx,sign,off,r=SERVICES[j]
    t=max(0,min(1,(z-2.42)/.48))
    bend=.24*t*t+max(0,z-2.90)
    # Hug the inner arris. Leave unbroken cast behind the string bed in S5.
    offset=bend*.395 if idx==0 else bend*.3135+.068*max(0,z-5.26)
    return V((B.PIERS[idx]+sign*(off+offset),FRONT-r-.017,z))

def rail_frame(z):
    u,v=CABINET_J
    point=(line_path(u,z)+line_path(v,z))*.5
    point.y=FRONT-.005
    axis=(line_path(u,z+.01)-line_path(u,z-.01)).normalized()
    return point,axis

def conduits():
    for j,(idx,side,off,r) in enumerate(SERVICES):
        z0=B.BOX_P1[2]+B.BOX_SIZE[2]/2 if idx==1 else B.PLINTH[2]
        def pt(z):return line_path(j,z)
        c=Batch('P%d_Conduit_%d'%(idx,j))
        c.sweep([pt(z) for z in (z0,*PIPE_STOPS)],r,'Lead' if j==1 else 'Riser',16)
        reducer(c,pt(z0)-Z*.006,Z,r)
        for z in COUPLERS[j]:
            axis=(pt(z+.1)-pt(z-.1)).normalized()
            p=pt(z)
            c.rod(p-axis*.045,p+axis*.045,r+.005,'Iron',16)
            for a in (-.042,.042):
                c.rod(p+axis*(a-.003),p+axis*(a+.003),r+.007,'Lead',16)
            # Two repair sleeves still have their split flanges and pinch bolts.
            if (j,z) in ((2,5.033),(0,3.374)):
                u=Y.cross(axis).normalized()
                rot=Z.rotation_difference(axis)
                for side in (-1,1):
                    seat=p+side*u*(r+.010)
                    c.block(seat,(.022,.017,.074),'Primer' if side==1 else 'Iron',rot)
                    for end in (-1,1):
                        anchor_head(c,seat-Y*.008+end*axis*.023,-Y,.006,'Patina')
        c.make()
        clips=Batch('P%d_Saddles_%d'%(idx,j))
        for k,z in enumerate(CLIPS[int(j not in CABINET_J)]):
            shared=j in CABINET_J and k!=LOOSE[1]
            if shared:
                centre,axis=rail_frame(z)
                z+=(centre-pt(z)).dot(axis)*axis.z
            saddle(clips,pt(z),(pt(z+.01)-pt(z-.01)).normalized(),r,
                   loose=(j,k)==LOOSE,backing=.011 if shared else 0.)
        clips.make()

def corner(a,b,c,d):
    q=(a-b).normalized()*d
    v=(c-b).normalized()*d
    return [b+(1-t)**2*q+t*t*v for t in [j/8 for j in range(9)]]

def drains():
    # The two rain stacks are set behind the shoulders, ahead of the
    # gallery edge. Keep their feet outboard of the last tier.
    for idx,s in DRAINS:
        x=B.PIERS[idx]
        y=STACK_Y
        fall=x+s*PITCH*.5
        side=x+s*.139
        lower=2.33 if idx==0 else 2.61
        a=V((side,y,0))
        b=V((side,y,lower))
        c=V((fall,y,lower+abs(side-fall)*.972))
        d=V((fall,y,B.ROOF_Z))
        pts=[a]+corner(a,b,c,.30)+corner(b,c,d,.32)+[d]
        pipe=Batch('P%d_Rain_stack'%idx)
        pipe.sweep(pts,.078,'Duct',16)
        pipe.rod(a,a+Z*.22,.102,'Iron',16)
        pipe.rod(d-Z*.23,d,.123,'Iron',16)
        for p,axis in [(a+Z*.28,Z),(b-Z*.43,Z),((b+c)*.5,(c-b).normalized()),
                       (c+Z*.55,Z),(d-Z*2.606,Z),(d-Z*.282,Z)]:
            pipe.rod(p-.079*axis,p+.069*axis,.089,'Duct',16)
            pipe.rod(p+.058*axis,p+.078*axis,.100,'Iron',16)
            pipe.rod(p-axis*.073,p-axis*.058,.092,'Iron',16)
        pipe.make()
        # Split pipe straps on standoffs, bolted to casting and lintel.
        straps=Batch('P%d_Drain_lugs'%idx)
        standoff=y-(FRONT+B.PIER_D)+.003
        for i,(p,offset) in enumerate([(a+Z*.817,standoff),(b-Z*.315,standoff),
                                     ((b+c)*.5,-(B.GALLERY[0]-y)-.047),
                                     (V((fall,y,B.HEADER[2])),y-(B.HEADER[1]+B.HEADER_SIZE[1]/2)+.005)]):
            axis=(c-b).normalized() if i==2 else Z
            rot=Z.rotation_difference(axis)
            straps.rod(p-.028*axis,p+.028*axis,.087,'Iron',16)
            straps.block(p-offset*Y*.5,(.041,abs(offset),.054),'Iron',rot)
            straps.block(p-offset*Y,(.154,.012,.156),'Duct',rot)
            for sign in (-1,1):
                straps.block(p+rot@X*.091*sign,(.055,.026,.047),'Lead',rot)
                anchor_head(straps,p+rot@X*.100*sign-Y*.012,-Y,.011,'Lead')
        straps.make()

def card_holder(local,rot):
    # Old service card. A chipped mica front, an illegible black press
    # mark and bare brass at the rolled ends. No lettering or logo.
    p=Batch('P1_Inspection_slip')
    c=local(-.008,.084,-.0048)
    def rect(x,z,w,h,d,m,y=0):
        p.block(c+rot@V((x,y,z)),(w,d,h),m,rot)
    rect(0,0,.138,.054,.0031,'Tar',.001)
    rect(0,0,.131,.048,.0021,'Brass',-.0004)
    cut=[(-.061,-.020),(-.061,.020),(.057,.020),(.054,.017),(.057,.015),
         (.043,.009),(.038,.009),(.041,.005),(.027,-.004),(.031,-.007),
         (.009,-.015),(-.011,-.017),(-.014,-.020)]
    p.prism([c+rot@V((u,-.0027,v)) for u,v in cut],rot@Y*.0015,'Slip')
    rect(-.017,.010,.073,.003,.0009,'OldPlug',-.0028)
    rect(-.031,.003,.051,.003,.0009,'OldPlug',-.0028)
    rect(-.041,-.006,.025,.003,.0009,'OldPlug',-.0028)
    for k in (-1,1):
        rect(.063*k,0,.005,.051,.004,'Lead',-.0016)
    p.make(.00029)

def trunking():
    # A short channel stands the two clips off the wall on a single rail.
    # Two slots and a rusty bolt at each end. The loose saddle stands alone.
    b=Batch('P1_Pipe_rails')
    for i,z in enumerate(CLIPS[0]):
        if i==LOOSE[1]:continue
        centre,axis=rail_frame(z)
        rot=Q(Y,atan2(axis.x,axis.z))
        def local(u,v,a=0):return centre+rot@V((u,a,v))
        b.block(centre,(.324,.012,.053),'Iron',rot)
        for s in (-1,1):
            b.block(local(.130*s,0,-.006),(.034,.004,.018),'Tar',rot)
            anchor_head(b,local(.138*s,0,-.008),-Y,.0108,'Lead')
            b.block(local(0,.024*s,-.006),(.324,.010,.006),'Duct',rot)
    b.make()

def cabinet():
    """Part-recessed cabinet, crooked replacement lid and old switch knockout."""
    x,y,z=B.BOX_P1
    w,d,h=B.BOX_SIZE
    front=y-d/2
    b=Batch('P1_Fuse_body')
    b.block((x,y+.013,z),(w-.012,d-.026,h-.01),'Iron')
    b.block((x,front+.029,z),(w-.017,.012,h-.016),'Tar')
    b.block((x,FRONT-.002,z),(w+.016,.010,h+.022),'OldPlug')
    b.make(.004,2)
    lid=Batch('P1_Fuse_cover')
    frame=Batch('P1_Fuse_hardware')
    rot=Q(Y,COVER_ANGLE)
    def local(u,v,a=0):return V((x,front,z))+rot@V((u,a,v))
    def part(bt,u,v,size,m,a=0):bt.block(local(u,v,a),size,m,rot)
    part(lid,0,0,(w,.025,h),'Fuse',.0125)
    # A shallow stamped rim and a dark fibre gasket under the cover.
    for s in (-1,1):
        part(lid,0,s*(h/2-.009),(w-.018,.006,.013),'Switch',-.001)
        part(lid,s*(w/2-.009),0,(.013,.006,h-.018),'Switch',-.001)
    # Recess for the service card, nail pair and retaining lip.
    part(lid,-.008,.085,(.155,.003,.065),'Switch',-.0009)
    card_holder(local,rot)
    part(lid,-.008,.049,(.149,.009,.005),'Iron',-.004)
    # Flared lips stamped from the lid, with the vent slots facing down.
    for zlip in (-.054,-.079,-.104):
        p=local(-.073,zlip)
        lip=[p+rot@V((0,a,z)) for a,z in
             ((-.0004,.013),(-.009,.003),(-.009,-.004),(.002,-.004),(.002,.013))]
        lid.prism(lip,rot@(X*.126),'Switch')
        part(lid,-.010,zlip-.005,(.118,.008,.003),'Void',-.004)
    for s in (-1,1):
        anchor_head(frame,local(s*.070-.008,.085,-.003),-Y,.0045,'Zinc',True)
    lid.make(.0021,2)
    # Two captive hinge knuckles, dark oxides at the joint, bright pin ends.
    for offset in (-.089,.090):
        part(frame,-.127,offset,(.048,.006,.062),'Lead',-.004)
        part(frame,-.142,offset,(.023,.028,.037),'Iron',.011)
        for k in range(3):
            v=offset+(k-1)*.020
            frame.rod(local(-.148,v-.009),local(-.148,v+.009),.010,
                      'Primer' if k==1 else 'Lead')
        frame.rod(local(-.148,offset-.033),local(-.148,offset+.033),.0056,'Zinc')
        for k in (-1,1):
            anchor_head(frame,local(-.117,offset+k*.018,-.007),-Y,.005,'Zinc',True)
    # Folded over-centre latch, and two ears of an unused padlock hasp.
    part(frame,.117,-.008,(.047,.012,.091),'Iron',-.004)
    part(frame,.133,.037,(.041,.028,.024),'Primer',-.010)
    part(frame,.12,.019,(.046,.029,.021),'Lead',-.018)
    part(frame,.12,-.019,(.026,.011,.068),'Zinc',-.029)
    part(frame,.12,-.053,(.027,.009,.012),'Lead',-.034)
    for side in (-1,1):
        u=.12+side*.018
        part(frame,u,-.034,(.004,.018,.035),'Iron',-.014)
        frame.rod(local(u-.003,-.028,-.017),local(u+.003,-.028,-.017),.005,'Void')
    frame.rod(local(.09,.018,-.018),local(.148,.018,-.018),.005,'Zinc')
    # A pair of blind knockouts and one live gland at the bottom.
    for u in (.01,.098):
        frame.rod((x+u,front+.066,z-h*.50),(x+u,front+.066,z-h*.5+.007),.024,'Lead',14)
    a=V((x-.079,front+.071,z-h/2+.003))
    reducer(frame,a,-Z,.0136)
    frame.make()
    b=blank_plate()
    cable(b-.044*Z,a-.044*Z)

def blank_plate():
    x,y,z=B.BOX_P1
    x-=.584
    z-=.062
    b=Batch('P1_Blank')
    b.block((x,FRONT-.030,z),(.143,.064,.162),'Iron')
    b.block((x,FRONT-.064,z),(.139,.006,.153),'Cable')
    b.block((x,FRONT-.072,z),(.148,.011,.163),'Switch')
    b.block((x,FRONT-.079,z),(.109,.009,.118),'Lead')
    b.make(.004,2)
    a=V((x,FRONT-.033,z-.078))
    b=Batch('P1_Blank_fixings')
    # A spring cap keeps spray off the disused outlet. Its fibre seat peeps
    # out underneath and the plated pin has worn bright at both ends.
    p=V((x,FRONT-.083,z))
    for lo,hi,r,m in ((0,.013,.048,'Iron'),(.013,.017,.046,'Tar'),
                      (.017,.023,.047,'Zinc'),(.023,.028,.041,'Switch'),
                      (.028,.030,.032,'Patina')):
        b.rod(p-Y*lo,p-Y*hi,r,m,24)
    hinge=p+Z*.047-Y*.016
    b.rod(hinge-X*.041,hinge+X*.041,.0045,'Brass')
    for k in (-1,0,1):
        h=hinge+X*(k*.024)
        b.rod(h-X*.011,h+X*.011,.009,'Iron' if k else 'Zinc')
        b.block(h+Y*(.007 if k else -.003)-Z*.005,(.021,.011,.017),'Lead')
    b.block(p-Y*.025-Z*.045,(.032,.021,.009),'Brass',Q(X,deg(8)))
    for s in (-1,1):
        for t in (-1,1):
            anchor_head(b,(x+.060*s,FRONT-.077,z+.068*t),-Y,.0058,
                        'OldPlug' if s==1 and t<0 else 'Zinc',True)
    reducer(b,a,-Z,.0135)
    b.make()
    return a

def cable_motion(with_tape=False):
    """Wind and a faint vibration transmitted through the feet. Integrate a
    damped pendulum in story seconds once, sample that same curve in replay."""
    r=random.Random(SEED+60)
    dt=1/120
    impulse={}
    # A simultaneous split-step transfers a single impulse through
    # the slab. Its time and attenuation are common to all cameras.
    for when,who in dict.fromkeys((f,r) for f,r,_ in B.DUST_EVENTS):
        f=round((B.T(when)+.017)/dt)
        impulse[f]=(.026 if who==B.RED else .008)*r.choice([-1,1])
    sequence=[]
    theta=omega=wind=0
    angle=spin=twist=roll=0
    for step in range(-360,2+math.ceil(B.T(B.SHOTS['S7'][1]+1)/dt)):
        wind=.972*wind+r.uniform(-.076,.076)
        omega+=impulse.get(step,0)+dt*(wind-1.93*omega-23.7*theta)
        theta+=dt*omega
        # The loose end has much less mass and a shorter natural period.
        # Some torsion follows its swing, as the curled edge catches the air.
        spin+=dt*(54.*wind-5.9*spin-88.*angle)
        angle+=dt*spin
        roll+=dt*(12.*spin-6.8*roll-201.*twist)
        twist+=dt*roll
        sequence.append(np.array((theta,angle,twist)))
    for f,t in B.frames():
        i=t/dt+360
        lo=int(i)
        th,an,tw=B.mix(sequence[lo],sequence[lo+1],i-lo)
        if with_tape: yield f,th,an,tw
        else: yield f,th

def tape_end():
    """A frayed strip of cotton insulating tape delaminating from its wrap."""
    s=Batch('P1_Tape')
    v=[]
    # Uneven torn hem, half curl, old fold near the end.
    rings=((-2,7,0,0),(8,16,-3,-1),(37,16,-5,-3),(73,16,-6,1),
           (105,16,-3,4),(144,16,-2,9),(154,16,-1,10),(160,16,-3,8),
           (176,15,-6,6),(187,13,-7,4))
    for i,(z,h,front,curl) in enumerate(rings):
        for side,skin in [(-1,-1),(-1,1),(1,1),(1,-1)]:
            drop=side*5 if i==len(rings)-1 else 0
            v.append((h*side*.001,(front+curl*side+.7*skin)*.001,-(z+drop)*.001))
    f=[(3,2,1,0),tuple(range(len(v)-4,len(v)))]
    f.extend((j+i,j+(i+1)%4,j+(i+1)%4+4,j+i+4)
             for j in range(0,len(v)-4,4) for i in range(4))
    s.add(v,f,'Linen')
    # Remnant of an old ink band.
    s.ids[22:26]=[s.slots.setdefault('Rim',len(s.slots))]*4
    return s

def cable(a,b):
    a,b=V(a),V(b)
    u=V((b.x-a.x,b.y-a.y,0))
    pts=[]
    for t,z in sim._catenary(u.length,(b-a).z,CABLE_LEN,76):
        arc=t/u.length
        p=u.normalized()*t+Z*z
        # The core remembers a couple of old bends.
        p.y-=.030*sin(pi*arc)**2+.013*math.exp(-((arc-.324)/.091)**2)
        p.z+=.010*math.exp(-((arc-.72)/.067)**2)
        pts.append(p)
    s=Batch('P1_Cable')
    s.sweep(pts,.0135,'Cable')
    # A short patch of dull insulation tape and one overlapping turn.
    s.sweep(pts[53:59],.0149,'Tar')
    s.sweep(pts[55:57],.0155,'Iron')
    tie=pts[4]
    d=(pts[5]-pts[3]).normalized()
    s.rod(tie-.027*d,tie+.017*d,.0156,'Linen',16)
    s.rod(tie-.028*d,tie-.019*d,.0163,'Rim',16)
    o=s.make(origin=a)
    tape=tape_end().make(origin=tie-Y*.015)
    tape.parent=o
    tape.rotation_mode='QUATERNION'
    o.rotation_mode='QUATERNION'
    for f,theta,angle,twist in cable_motion(True):
        o.rotation_quaternion=Q((b-a).normalized(),theta)
        o.keyframe_insert('rotation_quaternion',frame=f)
        tape.rotation_quaternion=Q(X,-.24)@Q(Y,.20+angle)@Q(Z,twist)
        tape.keyframe_insert('rotation_quaternion',frame=f)
    o.animation_data.action.name='HALL_P1_cable_swing'
    tape.animation_data.action.name='HALL_P1_loose_end'
    B.linear(tape)
    B.linear(o)

def stencil():
    """Cut our own character masks. The bridge through the bowl of the
    four was bent outwards and has left a missing wedge on the paint."""
    assert B.BAY_NUMBER=='04'
    x,y,z=B.BAY_STENCIL
    b=Batch('P2_Stencil_'+B.BAY_NUMBER)
    r=random.Random(SEED+4)
    def ink(pts):
        pts=[(x+u-.012*v,y,z+v+.010*u) for u,v in pts]
        b.prism(pts,(0,FRONT-y+.0002,0),'Stencil')
    # Straight-sided zero with circular shoulders.
    for s in (-1,1):
        def p(u,v):
            return (-.126+s*u+r.uniform(-.0008,.0008),v+r.uniform(-.0008,.0008))
        pts=[p(.007,.148)]
        def radius(rad,v0,angles):
            return [p(.013+rad*cos(deg(f)),v0+rad*sin(deg(f))) for f in angles]
        pts+=radius(.083,.065,range(90,-1,-10))
        pts+=radius(.083,-.065,range(0,-91,-10))
        if s<0:
            pts+=[p(.007,-.148),p(.007,-.107)]
        else:
            pts+=[p(.007,-.148),p(.007,-.137),p(.018,-.129),p(.014,-.116),p(.012,-.107)]
        pts+=radius(.040,-.065,range(-90,1,10))
        pts+=radius(.040,.065,range(0,91,10))
        pts.append(p(.006,.105))
        ink(pts)
    # Narrow cut above the crossbar, wider crumbs off its bottom edge.
    ink([(.136,.147),(.185,.147),(.185,-.032),(.220,-.032),(.220,-.074),
         (.185,-.074),(.185,-.149),(.139,-.149),(.139,-.073),(.129,-.073),
         (.123,-.061),(.127,-.046),(.120,-.032),(.139,-.032),(.139,.078),
         (.114,.034),(.076,.052)])
    ink([(.068,.039),(.105,.021),(.072,-.032),(.106,-.032),(.107,-.055),
         (.105,-.063),(.108,-.075),(.023,-.075),(.023,-.035)])
    b.make()

def build():
    global COLL,M,initial_images
    initial_images={im.as_pointer() for im in bpy.data.images}
    COLL=B.collection('HALL')
    M=materials()
    envelope()
    opals()
    guards()
    forks()
    damage()
    gallery()
    conduits()
    drains()
    trunking()
    cabinet()
    stencil()
