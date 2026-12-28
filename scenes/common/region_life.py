"""LIFE | Weight against a feather. Units are metres and physical seconds.

Everything in here is evaluated at build time. The same releases and phases
land on different local frames of S5 and S6. Batch solids as absolute shape
keys. Only the local clouds are volumes, in tightly fitted moving boxes.
For another light setup adjust DUST_GAIN, JET_GAIN and WISP_GAIN first.
WAKE_STROKES indexes B.STROKES. KICK_COUNTS follows B.dust_origins().
Particle motion, valve animation and material controls are all keyframed.
"""
from math import atan, pi, sin, cos, exp, sqrt, floor, ceil
from random import Random
import numpy as np
import bpy
from mathutils import Vector as V, Quaternion as Q
import base as B

MOTE_SEED, GRIT_SEED, BARB_SEED = 26307, 1187, 223
COURT_COUNT = 306
WIND_HZ = 48
SCUFF_HZ = 144
KNOT_COUNTS = (13, 7, 11, 5)
# Small pockets rolling over at the edge of a shaft. The two nearest
# the net lie above the tape, safely outside the macro focus plane.
SHAFTS = (((-1.08,1.09,2.38),18), ((-1.46,2.33,2.76),11),
          ((1.10,1.11,2.07),14), ((2.09,2.34,3.14),7),
          ((-3.08,.96,1.16),13))
PORTRAIT_COUNTS = (14, 15)
# Lint hanging on both sides of the faces at rest, positioned in world
# space. The camera move and rack bring different distances into focus.
PAIRS = {
    B.RED: ((.207,-.277,.034),(-.478,-.301,-.107),(.521,.102,-.021),
            (.055,.234,-.160),(.269,-.239,-.036)),
    B.TEAL: ((-.587,.261,-.183),(-.666,-.118,.046),(.059,.344,-.174),
             (-.235,.429,-.063)),
}
# Larger but thin, slowly rolling fibres. Head-relative offsets are
# initial conditions only. Use a mix of near- and far-side air so the
# optical defocus changes as the eye and then the shuttle come sharp.
# Last column is half-width in mm.
SOFT = {
    B.RED: ((.745,-.357,.097,1.13),(.652,-.299,.076,.376),
            (.585,-.315,-.077,.71),(-.887,-.278,-.045,1.04),
            (.662,.098,.088,.72),(.848,.051,-.039,1.01),
            (.354,.209,-.074,.313)),
    B.TEAL: ((.003,.745,-.079,1.21),(-.054,.203,-.003,.590),
             (-.163,.423,.079,.396),(.321,.812,.053,.811),
             (-1.182,-.389,-.048,1.021),(.155,-.196,-.149,.845),
             (-.176,-.268,-.128,.277),(.416,-.047,.071,1.116))
}
WAKE_STROKES = (1, 4, 5)   # indices into B.STROKES
WAKE_COUNTS = (15, 14, 13)
KICK_COUNTS = (201, 269, 418, 153, 136, 183, 194, 127, 246)
SKID_COUNT = 396
HEAVY_KICKS = (2, 8)
SKIPS = (0, 2, 5, 6, 8)
HEEL_KNOTS = (.051, .334, .571, .766, .993)
LIFT_PLANT = B.DUST_EVENTS[0][0]
BARB_STRANDS, BARB_BRANCHES = 9, 26
SPARK_COUNT = 7
SPLINTERS = (0, 2, 4)
# Local m/s relative to the shared launch. Clear the turning collar
# before the last droplets cool. Strength is at peak incandescence.
SPARK_PEAK = (14.7, 11., 13.5, 11.5, 8., 13., 9.)
SPARK_SCATTER = ((.155,.102,.282),(-.06,.374,-.273),(.241,.274,-.444),
                 (.061,.426,.566),(.23,1.084,-.213),(.509,1.123,.728),
                 (.257,1.145,-.269))
# Distribution by grain. Paint chips, oxidised varnish and floor dirt
# make up most of the scatter. Only the palest grains are chalk.
GRIT_RAMP = ((.0,(.032,.024,.018)),(.123,(.082,.044,.029)),
             (.177,(.041,.09,.049)),(.281,(.106,.142,.084)),
             (.407,(.36,.218,.129)),(.593,(.643,.524,.372)),
             (.849,(.92,.873,.783)),(1.,(.991,.942,.857)))
JET_SEGMENTS = 4
JET_PHASE = 1.81
# Offset from the late valve cue in seconds, duration and curl phase.
WHISPERS = ((0., .493, 2.4), (.893, 1.452, 4.3))
DUST_GAIN = 1.43
JET_GAIN = .88
WISP_GAIN = 1.57
X,Y,Z = B.X,B.Y,B.Z
SUN = V(B.SUN_TO)
TAU = pi*2
TAG = 'LIFE_'
# Share a key at every exposure centre in the overlapping story interval.
# This lets the faster angle retain even the short turn of the rim wake.
def replay_keys():
    first,last=B.T(B.START['S6']),B.T(B.SHOTS['S5'][1])
    return tuple(sorted({B.SMASH,first,last} | {
        B.story(sid,f)
        for sid in ('S5','S6') for f in range(1,B.LENGTHS[sid]+1)
        if first <= B.story(sid,f) <= last}))


OVERLAP = replay_keys()


# ----- baking utilities ---------------------------------------------------

def active(start, end):
    return start <= B.now(B.N+1) and end >= B.now(0)


def samples(start, end, step=1, extra=()):
    """Inclusive local times with explicit subframes at physical events."""
    if not active(start,end):
        return []
    lo = max(0, floor(B.local(B.SHOT, start))-1) if start>B.now(0) else 0
    hi = min(B.N+1, ceil(B.local(B.SHOT,end))+1) if end<B.now(B.N+1) else B.N+1
    keys = set(range(lo,hi+1,step))
    keys.add(hi)
    for t in (*extra, start, end, *OVERLAP):
        if B.now(lo)<=t<=B.now(hi):
            keys.add(round(B.local(B.SHOT,t),5))
    return [(f,B.now(f)) for f in B._times(keys)]


def mesh(label, verts, polys, mat):
    data = bpy.data.meshes.new(TAG+label)
    data.from_pydata(verts, [], polys)
    data.update()
    ob = bpy.data.objects.new(TAG+label, data)
    B.collection('LIFE').objects.link(ob)
    data.materials.append(mat)
    return ob


def key(socket, f, value):
    socket.default_value = value
    socket.keyframe_insert('default_value',frame=f)


def shader(label):
    mat = bpy.data.materials.new(TAG+label)
    mat.use_nodes=True
    mat.cycles.emission_sampling='NONE'
    mat.node_tree.nodes.clear()
    return mat


class Graph:
    """Small socket helpers. Lay out independent branches on successive rows."""
    def __init__(self, mat):
        self.tree=mat.node_tree
        self.rows={}
    def make(self, kind, *args, op=None, label='', **named):
        node=self.tree.nodes.new('ShaderNode'+kind)
        if op: node.operation=op
        if label: node.label=node.name=label
        x=-1800
        for k,v in (*enumerate(args), *named.items()):
            if v is None: continue
            if isinstance(v,bpy.types.NodeSocket):
                self.tree.links.new(v,node.inputs[k])
                x=max(x,240+v.node.location.x)
            else: node.inputs[k].default_value=v
        row=self.rows.get(x,0)
        node.location=(x,row)
        self.rows[x]=row-(615 if kind=='TexNoise' else 290)
        return node
    def math(self, op, *vals, clamp=False):
        n=self.make('Math',*vals,op=op)
        n.use_clamp=clamp
        return n.outputs[0]
    def vec(self, op, *vals, **named):
        n=self.make('VectorMath',*vals,op=op,**named)
        return n.outputs[1 if op in ('LENGTH','DOT_PRODUCT','DISTANCE') else 0]
    def out(self, surface=None, volume=None):
        self.make('OutputMaterial',surface,volume)
    def noise(self, coords, scale, detail, roughness):
        return self.make('TexNoise',coords,Scale=scale,Detail=detail,Roughness=roughness)


def flake_material(label, dark, pale, transmitted=.75, palette=None):
    """These specks can only reflect and transmit incident light."""
    mat=shader(label)
    g=Graph(mat)
    var=g.make('NewGeometry').outputs['Random Per Island']
    if palette:
        ramp=g.make('ValToRGB',var)
        ramp.color_ramp.interpolation='EASE'
        for j,(x,c) in enumerate(palette):
            if j==0: point=ramp.color_ramp.elements[0]
            elif j==len(palette)-1: point=ramp.color_ramp.elements[-1]
            else: point=ramp.color_ramp.elements.new(x)
            point.color=(*c,1.)
        col=ramp.outputs[0]
    else:
        col=g.make('MixRGB',var,(*dark,1),(*pale,1)).outputs[0]
    back=g.make('BsdfTranslucent',col).outputs[0]
    front=g.make('BsdfDiffuse',col,.72).outputs[0]
    flake=g.make('MixShader',transmitted,front,back).outputs[0]
    if palette:
        # Lighter, thinner fragments of old varnish transmit some of
        # the key to their back face. A few catch a moving reflection.
        reflection=g.make('BsdfAnisotropic',Color=(.8,.71,.55,1),Roughness=.34).outputs[0]
        worn=g.math('MULTIPLY',var,.149)
        flake=g.make('MixShader',worn,flake,reflection).outputs[0]
        shade=g.make('LightPath').outputs['Is Shadow Ray']
        film=g.make('BsdfTransparent',col).outputs[0]
        flake=g.make('MixShader',g.math('MULTIPLY',shade,.77),flake,film).outputs[0]
    g.out(flake)
    return mat


# A small asymmetric flake. Two sloping ends and a thin edge, not a sprite.
_CHIP = np.array([(0,0,-1),(.85,0,-.43),(.1,.96,-.28),(-1,.02,-.34),
                  (.02,-.98,-.24),(.65,.18,.55),(-.14,.83,.48),(-.86,.1,.58),
                  (-.16,-.8,.43),(-.23,.04,1.)])
_FACES = ([(0,i%4+1,i) for i in range(1,5)] +
          [(i,i%4+1,i%4+5,i+4) for i in range(1,5)] +
          [(9,i+4,i%4+5) for i in range(1,5)])


def flakes(label, mat, timeline, sizes, angles, spin, solver, seed):
    """One single mesh per cloud, stable vertex ids through the shutter."""
    rng=np.random.default_rng(seed)
    n=len(sizes)
    local=np.asarray(sizes)[:,None,:]*_CHIP[None,:,:]*rng.uniform(.81,1.15,(n,len(_CHIP),3))
    spin=np.asarray(spin)
    angles=np.asarray(angles)
    faces=[tuple(i*len(_CHIP)+a for a in face) for i in range(n) for face in _FACES]
    ob=None
    for frame,t in timeline:
        pos, amount, *local_clock = solver(t)
        # Tumble independently. Coarse fragments stop turning when they land.
        clock = local_clock[0][:,None] if local_clock else t
        a,b=(angles+clock*spin).T
        c,s=np.cos(a)[:,None],np.sin(a)[:,None]
        x,y,z=local.transpose(2,0,1)
        xx=c*x+s*z
        zz=c*z-s*x
        c,s=np.cos(b)[:,None],np.sin(b)[:,None]
        v=np.stack((xx*c-y*s,xx*s+y*c,zz),axis=2)
        v=pos[:,None,:]+v*amount[:,None,None]
        floor_gap=B.FLOOR_Z+.00014-v[:,:,2].min(axis=1)
        v[:,:,2]+=np.maximum(floor_gap,0)[:,None]
        v=np.ascontiguousarray(v.reshape((-1,3)),dtype='f')
        if ob is None:
            ob=mesh(label,v.tolist(),faces,mat)
            k=ob.shape_key_add(name='Basis',from_mix=False)
            keys=ob.data.shape_keys
            keys.name=TAG+label+' travel'
            keys.use_relative=False
            ob.visible_shadow="grit" in label.lower()
        else:
            k=ob.shape_key_add(name='t%.5f'%t,from_mix=False)
            k.data.foreach_set('co',v.ravel())
        k.interpolation='KEY_LINEAR'
        keys.eval_time=k.frame
        keys.keyframe_insert('eval_time',frame=frame)
    B.linear(keys)
    return ob


# ----- drifting material in the light ------------------------------------

def aperture(p):
    """Angular penumbra at mullions, plus the measured pane transmission."""
    u,v=B.roof_hit(p)
    x=(u-B.SKYLIGHT[0])/B.PANE
    y=(v-B.SKYLIGHT[2])/B.PANE
    i,j=floor(x),floor(y)
    if not (0<=i<B.GRID[0] and 0<=j<B.GRID[1]): return 0.
    d=min(x-i,1-x+i,y-j,1-y+j)*B.PANE
    edge=(B.ROOF_Z-p[2])*B.rad(B.SUN_ANGLE)*SUN.length*.5
    return B.ramp(d,.017,.067+edge)*B.ramp(B.PANES[j][i],.16,.66)


def court(rng):
    # Scatter from the roof towards the boards. A number of short tangles
    # hang together in recirculating pockets of warm air.
    spots=[]
    while len(spots)<COURT_COUNT:
        z=.41+4.18*rng.random()**1.38
        x=rng.uniform(B.SKYLIGHT[0],B.SKYLIGHT[1])-SUN.x*(B.ROOF_Z-z)
        y=rng.uniform(B.SKYLIGHT[2],B.SKYLIGHT[3])-SUN.y*(B.ROOF_Z-z)
        p=V((x,y,z))
        if x<6.18 and y<6.1 and aperture(p)>.08: spots.append(p)
    for i,n in enumerate(KNOT_COUNTS):
        origin=spots[(57*i+3)%COURT_COUNT]
        for _ in range(n):
            spots.append(origin+V((rng.gauss(0,.18),rng.gauss(0,.11),rng.gauss(0,.093))))
    return spots


def lint():
    """Old cotton fibres hanging in pockets of rising warm air.
    Each knot has a loose core and a longer descending tail."""
    rng=Random(43189)
    knots=[]
    for p,n in SHAFTS:
        for j in range(n):
            for _ in range(40):
                r=rng.uniform(.27,1.4)
                dz=rng.gauss(-.09,.403)*r
                pos=V(p)+V((.62*dz+rng.gauss(0,.239)*r,
                            .21*dz+rng.gauss(0,.31)*r,dz))
                if aperture(pos)>.49: break
            knots.append(pos)
    return knots


def portrait(rng, actor, count, t):
    center=B.point(actor,'HEAD',t)
    spots=[]
    while len(spots)<count:
        dx=rng.uniform(-.75,.76)
        dy=rng.choice((-1,1))*rng.uniform(.21,.54)
        p=center+V((dx,dy,rng.uniform(-.23,.24)))
        if aperture(p)>.24: spots.append(p)
    return spots+[center+V(off) for off in PAIRS[actor]]


def slipstream(rng, i, count):
    """A pocket straddling the rim, rolled by the passing string bed.
    Some fine lint is further down-sun of the loft, where the next clear
    pane catches the feather side of the wake."""
    t=B.CONTACT_TIMES[i]
    actor=B.STROKES[i][1]
    p,q=B.racket(actor,t)
    v=(B.racket(actor,t+.012)[0]-B.racket(actor,t-.018)[0])/.03
    pts=[]
    for k in range(count):
        for _ in range(96):
            angle=rng.uniform(0,TAU)
            radial=q@V((0,.141*sin(angle),.17*cos(angle)))
            point=p+radial*rng.uniform(.84,1.97)+B.unit(v)*rng.uniform(-.14,.19)
            if i==5: point.y+=.095
            if aperture(point)>.38 or (k%3==0 and i!=5): break
        pts.append(point)
    return pts,v


def moving_surfaces(t):
    """A few centres of displaced air around the moving machinery. The
    last marker follows the racket, not the grip. Two offset markers at
    the jaw and the brow give the head turns a rotational current too."""
    row=[]
    for a in B.ACTORS:
        pose=B.pose(a,t)
        for mount,offset,radius,gain in (
            ('CHEST',(.06,0,.02),.64,.25),
            ('UPPER_R',(0,0,-.093),.37,.18),
            ('UPPER_L',(0,0,-.093),.37,.18),
            ('HEAD',(.126,0,-.067),.355,.35),
            ('HEAD',(.059,.074,.13),.33,.3),
            ('HAND_R',(0,0,0),.245,.14),
            ('HAND_L',(0,0,0),.245,.14),
            ('GRIP',(0,0,B.BED),.286,.16)):
            p,q=pose[mount]
            size=.82 if a==B.TEAL and mount!='GRIP' else 1.
            row.append((*tuple(p+q@V(offset)),radius*size,gain))
    return np.array(row)


def displacement(free):
    """Integrate the wake of nearby metal at a fixed PHYSICAL cadence.
    Accelerate towards the surface velocity, displace outwards around
    the edges and let the impulse die over ~100 ms. The upstream quiet
    particles keep just their normal air drift. Cache is build-only."""
    dt=1./WIND_HZ
    t0=-2*dt
    stop=B.now(B.N+1)
    xyz=free(t0)
    offset=np.zeros_like(xyz)
    carry=np.zeros_like(xyz)
    history=[offset.copy()]
    pre=moving_surfaces(t0)
    for k in range(1,ceil((stop-t0)*WIND_HZ)+2):
        t=t0+k*dt
        nxt=moving_surfaces(t)
        move=nxt[:,:3]-pre[:,:3]
        length2=(move*move).sum(axis=1)
        active=length2>1.e-9
        if np.any(active):
            # Only points in reach of the court machinery are candidates.
            r=pre[active,3,None]
            vector=move[active,None,:]
            weight=pre[active,4,None]
            off=free(t-.5*dt)+offset
            inds=np.where((off[:,2]<3.86) & (off[:,1]<2.58) & (off[:,1]>-2.35) &
                          (off[:,0]<5.1) & (off[:,0]>-5.4))[0]
            delta=off[inds][None,:,:]-pre[active,None,:3]
            dist2=length2[active,None]
            along=np.clip(np.einsum('ijk,ik->ij',delta,move[active])/dist2,0.,1.)
            delta-=vector*along[:,:,None]
            ri,rj=np.where(np.einsum('ijk,ijk->ij',delta,delta)<r*r)
            if len(ri):
                radial=delta[ri,rj]/r[ri]
                falloff=1.-(radial*radial).sum(axis=1,keepdims=True)
                gain=weight[ri]*falloff**2
                burst=(move[active][ri]+radial*np.sqrt(dist2[ri])*.62+
                       .47*np.cross(move[active][ri],radial))*gain
                np.add.at(offset,inds[rj],.43*burst)
                np.add.at(carry,inds[rj],.57*burst)
        decay=exp(-dt/.098)
        offset+=(1-decay)*carry
        carry*=decay
        history.append(offset.copy())
        pre=nxt
    def advected(t):
        i,u=divmod(max(0.,(t-t0)*WIND_HZ),1.)
        j=min(len(history)-2,int(i))
        return history[j]*(1-u)+history[j+1]*u
    return advected


def motes():
    rng=Random(MOTE_SEED)
    mat=flake_material('Floating lint',(.368,.302,.223),(1.24,1.121,.954),.60)
    small=flake_material('Loose fibres',(.119,.096,.078),(.546,.433,.31),.65)
    batches=[('Court',court(rng),B.T(209),None,1.29)]
    for a,n,f in zip(B.ACTORS,PORTRAIT_COUNTS,(25,83)):
        batches.append(('Portrait '+a,portrait(rng,a,n,B.T(f)),B.T(f),None,.50))
    for i,n in zip(WAKE_STROKES,WAKE_COUNTS):
        pts,velocity=slipstream(rng,i,n)
        batches.append(('Wake '+str(i),pts,B.CONTACT_TIMES[i],velocity,.4 if i==5 else .77))
    anchors={a:B.point(a,'HEAD',B.T(f)) for a,f in zip(B.ACTORS,(25,83))}
    for a,f in zip(B.ACTORS,(25,83)):
        pts=[anchors[a]+V(x[:3]) for x in SOFT[a]]
        batches.append(('Husk '+a,pts,B.T(f),None,1.))
    batches.append(('Draught',lint(),B.T(188),None,1.))
    sizes=[]
    angles=[]
    spins=[]
    phases=[]
    rates=[]
    wind=[]
    origin=[]
    epochs=[]
    slices=[]
    vortices=[]
    for bi,(name,pts,ref,velocity,weight) in enumerate(batches):
        n=len(pts)
        select=slice(len(origin),len(origin)+n)
        slices.append((name,select))
        rand=np.random.default_rng(MOTE_SEED+bi)
        uni=rand.uniform
        radius=weight*(.00056+.00148*uni(0,1,n)**1.66)
        if bi==0:
            # Finer material along the service marks, nearest the eyes.
            near=[min((p-head).length for head in anchors.values()) for p in pts]
            radius*=np.interp(near,(.63,1.43),(1/weight,1.))
        # Keep the few warm motes near the strings finer than the
        # detached white barb, through the swing and replay alike.
        if name=='Wake 5':
            radius=np.minimum(radius,.000323)
        if bi in (1,2):
            pin=(.000406,.00079,.000658,.000359,.000294) if bi==1 else (.00071,.000624,.00084,.000272)
            radius[-len(pin):]=pin
        husk=name.startswith('Husk ')
        if husk:
            radius=.001*np.array([x[-1] for x in SOFT[name[5:]]])
        if name=='Draught':
            radius=.00126+.00157*uni(0,1,n)**.82
        dims=radius[:,None]*uni((.54,.38,1.),(1.04,.73,1.85),(n,3))
        if husk:
            dims*=np.array((.92,.51,1.32))
        sizes.extend(dims)
        angles.extend(uni(0,TAU,(n,2)))
        spin=uni(-2.2,2.2,(n,2))
        if husk:spin*=.57
        spins.extend(spin)
        phases.extend(uni(0,TAU,(n,3)))
        rates.extend(uni(.74,2.9,(n,3)))
        air=uni((-.039,-.025,-.018),(-.009,.015,.006),(n,3))
        if name=='Draught':
            # Convection in the lit stream counters the fall of the
            # lightest tangles. Heavier fragments drift through them.
            air[:,2]+=np.interp(radius,(.00126,.00283),(.032,-.014))
        wind.extend(air)
        origin.extend(pts)
        epochs.extend([ref]*n)
        if velocity is not None:
            # Sample a curling trailing pair behind the upper and lower
            # rim. Activation ripples through the pocket as the bed passes.
            direction=np.asarray(B.unit(velocity))
            indices=WAKE_STROKES[bi-3]
            offsets=np.asarray(pts)-np.asarray(B.STROKES[indices][3])
            along=(offsets@direction)[:,None]
            radial=offsets-along*direction
            vortex=np.cross(radial,direction)*uni(.10,.76,(n,1))
            shove=direction[None,:]*uni(.10,.27,(n,1))
            onset=ref+(along-.09)/max(3.8,velocity.length)
            vortices.append((select,onset,vortex,shove))
    origin=np.array(origin)
    epochs=np.array(epochs)[:,None]
    wind=np.array(wind)
    phases,rates=np.array(phases),np.array(rates)
    def free(t):
        p=origin+(t-epochs)*wind+.009*np.sin(phases+t*rates)
        for s,onset,turn,flow in vortices:
            age=np.maximum(0.,t-onset)
            u=1-np.exp(-age*9.6)
            p[s]+=flow*u+turn*np.sin(2.1*u)
        return p
    drift=displacement(free)
    extra=[B.T(f) for f in (23,26,28,30,56,58,65,79,90)]
    for i in WAKE_STROKES:
        extra.extend(B.CONTACT_TIMES[i]+dt for dt in (-.04,-.023,-.01,0,.012,.025,.05,.09,.13,.23,.36))
    timeline=samples(B.now(0),B.now(B.N+1),step=2 if B.SHOT in ('S1','S2','S3','S7') else 3,extra=extra)
    # Stable world positions and ids even when a mote passes behind a bar.
    for bi,(name,select) in enumerate(slices):
        def field(t):
            c=(free(t)+drift(t))[select]
            a=np.array([aperture(p) for p in c])
            return c,a
        flakes('Motes '+name,small if name=='Wake 5' else mat,timeline,sizes[select],angles[select],spins[select],field,MOTE_SEED+bi)


# ----- crushed chalk, sand and small chips of finish -----------------------

def scuff(event):
    f,t,a,s,p=event
    q=B.pose(a,t)['BOOT_'+s][1]
    outward=(q@Y)*(-1 if s=='R' else 1)
    # Fan out from tread, with RED's trailing boot raking hard to camera left.
    push=V((-.80,-.54,0)) if a==B.RED else V((.58,-.42,0))
    if f==B.BRAKE: push=V((.96,-.54,0))
    return q@X, outward, B.unit(.58*outward+push)


def sole_wake(actor, side, start, duration, free):
    """Integrate displacement by the boot at fixed steps in story time.
    A tread returning through old powder parts it. The deflection remains
    after it passes. Project into the floor plane to keep vertical skips."""
    initial=free(start)[0]
    offset=np.zeros_like(initial)
    trail=[offset.copy()]
    impulses=set()
    sx,sy,sz=np.array(B.BOOT_SIZE[actor])*.5
    half_size=np.array((sx,sy,sz))
    for k in range(1,ceil(duration*SCUFF_HZ)+1):
        t=start+k/SCUFF_HZ
        # The leg solver can pull an airborne foot in to stay within
        # reach. Use the same solved sole as the boot mesh and footmark.
        p,q=B.place(actor,t)[4][side]
        if p.z<.40:
            xyz,w,_=free(t)
            rotation=np.array(q.to_matrix())
            v=(xyz+offset-p[:])@rotation
            v[:,2]-=sz
            edge=np.abs(v)-half_size
            # Air is squeezed laterally under a descending sole as well.
            edge[:,2]-=.015
            ids=np.where((edge.max(axis=1)<.008)&(w>.001))[0]
            if len(ids):
                # Push past the nearest side. A grain under a rising toe
                # only meets this boundary if it reaches the tread.
                a=edge[ids,:2].argmax(axis=1)
                delta=.008-edge[ids,a]
                if delta.max()>.00065:
                    impulses.update((t-1/SCUFF_HZ,t))
                outward=rotation[:2,a].T*np.sign(v[ids,a])[:,None]
                h2=(outward**2).sum(axis=1)
                motion=outward*(delta/np.maximum(.28,h2))[:,None]
                offset[ids,:2]+=motion
                # When a sole comes down on a previous puff, the air
                # beneath it moves ahead of the surface. Ease the rare
                # large lateral transfers over the approach to contact.
                if delta.max()>.016 and k>8:
                    fast=delta>.016
                    frames=min(7,ceil(float(delta.max())/.010))
                    for j in range(1,frames+1):
                        trail[-j][ids[fast],:2]+=motion[fast]*B.smooth(1.-j/(frames+1))
                        impulses.add(t-j/SCUFF_HZ)
        trail.append(offset.copy())

    def path(t):
        xyz,w,clock=free(t)
        u=np.clip((t-start)*SCUFF_HZ,0,len(trail)-1.)
        j=min(int(u),len(trail)-2)
        return xyz+B.mix(trail[j],trail[j+1],u-j),w,clock
    return path,impulses


def grit(event, index, mat, sliding=False):
    f,start,actor,side,origin=event
    release=B.T(B.SLIDE_END)-start if sliding else .032
    duration=1.62
    if not active(start,start+duration+release): return
    seed=GRIT_SEED+index+(109 if sliding else 0)
    rng=np.random.default_rng(seed)
    uni=rng.uniform
    n=SKID_COUNT if sliding else KICK_COUNTS[index]
    fore,outer,push=scuff(event)
    heavy=index in HEAVY_KICKS
    strength=1 if actor==B.RED else .77
    a=uni(0,1,n)
    delay=release*(a if sliding else a*a)
    delay[0]=0.
    # Tread gaps: flights come from the perimeter rather than emerging
    # through the sole. The trailing corner is especially dirty.
    half=B.BOOT_SIZE[actor][1]*.5
    lateral=uni(half+.007,half+.014,n)*np.where(uni(0,1,n)>.16,1.,-1.)
    longitudinal=rng.choice((-.114,-.078,.011,.116),n)+rng.normal(0,.017,n)
    if sliding:
        delay[-1]=release
        feet=np.array([B.skid_origin(start+dt) for dt in delay])
        # Both corners at the heel and the outside toe scrape the varnish.
        longitudinal=uni(-.286,-.006,n)
        longitudinal[::2]=uni(-.297,-.264,len(longitudinal[::2]))
    elif f==B.BRAKE:
        # The source has advanced several tread lengths by the time
        # the last chips release, even this early in the slide.
        feet=np.array([B.footmark(actor,side,start+dt) for dt in delay])
    else:
        feet=np.repeat(np.array(origin)[None,:],n,axis=0)
    p=feet+longitudinal[:,None]*np.array(fore)+lateral[:,None]*np.array(outer)
    p[:,2]=.002
    # Distinct fans. Hook the faster, lower grains out from the leading
    # corner. Resuspended lint stays closer to the mass of the cloud.
    angle=uni(-1.4,1.5,n)
    if heavy: angle[:n//6]*=.18
    if sliding: angle*=.74
    distance=uni(.043,.445,n)*strength
    direction=np.array([(cos(x)*push.x-sin(x)*push.y,
                          sin(x)*push.x+cos(x)*push.y,0) for x in angle])
    normal=np.sign(lateral[:,None])*np.asarray(outer)
    away=(direction*normal).sum(axis=1,keepdims=True)
    direction+=normal*np.maximum(.18-away,0.)
    direction/=np.linalg.norm(direction,axis=1,keepdims=True)
    planar=direction*distance[:,None]
    h=(.036+uni(0,1,n)**1.54*.242)*strength
    decay=uni(5.,13.,n)
    life=uni(.68,duration,n)
    count=n//(3 if heavy else 4)
    # Coarser pieces take a parabola, and have lost most of their energy
    # after the first skip. Fine ones are caught and held in the curl.
    speed=uni(.71,1.92 if heavy else 1.68,count)
    bounce=uni(.19,.39,count)
    if index in SKIPS and not sliding:
        speed[0],bounce[0]=1.76,.51
    # Coherent spray from grit lodged in adjacent gaps of the rear
    # tread. It separates into several short ballistic fans in flight.
    if heavy:
        for j,d in enumerate((.111,-.074,.018)):
            ids=slice(1+7*j,8+7*j)
            p[ids]=np.array(origin+fore*d+outer*.084)+rng.normal(0,(.008,.006,.0004),(7,3))
            p[ids,2]=.002
            speed[ids]=rng.normal((1.76,1.33,1.01)[j],.093,7)
            delay[ids]=uni(.002,.009,7)+.006*j
            planar[ids]=np.array(push*(.32-.093*j)+fore*(.142-.13*j))+rng.normal(0,(.032,.022,.0),(7,3))
    touch=2*speed/B.G
    settle=touch*(1+bounce)
    life[:count]=settle+uni(.08,.245,count)
    radius=(.00043+.00133*uni(0,1,n)**1.54)
    radius[:count]*=uni(1.22,2.05,count)
    if actor==B.TEAL: radius*=.94
    if sliding: radius*=.92
    if index in SKIPS: radius[0]=.00304
    sizes=radius[:,None]*uni((.65,.38,.8),(1.1,.84,1.49),(n,3))
    # Raised edges of the finish come away as thin flakes with an
    # elongated profile. Let them flash as they turn edge-on.
    sizes[2:count:4]*=(1.26,.38,1.27)
    sizes[:count]=np.minimum(sizes[:count],(.0032,.0023,.00461))
    angles=uni(0,TAU,(n,2))
    spin=uni(-7,7,(n,2))
    spin[:count]*=2.6
    carried=(23 if heavy else 12) if index in (1,2) else 0
    if carried:
        # The sole tears away from a worn patch. A few flattened fibres
        # ride up under the outer blocks before losing the last contact.
        # Start them below the real rotating foot, with part of its speed.
        for j in range(n-carried,n):
            dt=delay[j]=round(uni(.011,.031)*500)*.002
            t=start+dt
            off=(uni(-.105,.124),(-1 if side=='R' else 1)*uni(half+.007,half+.014),-.004)
            def contact(when):
                return np.array(B.point(actor,'BOOT_'+side,when,off))
            p[j]=contact(t)
            v=(contact(t+.001)-contact(t-.001))/.002
            decay[j]=uni(15.,21.)
            h[j]=min(.294-p[j,2],max(.078,v[2]*uni(.67,.96)/decay[j]))
            planar[j,:2]=(.97*v[:2]+np.array(outer)[:2]*uni(.51,.94))/decay[j]
            sizes[j]=np.array((.00143,.00063,.00246))*uni(.77,1.32,3)
            life[j]=uni(.45,1.04)
    def trajectory(t):
        age=np.maximum(0.,t-start-delay)
        amount=np.clip(age/.012,0,1)*np.clip((life-age)/(.29*life),0,1)
        curve=1-np.exp(-decay*age)
        travel=curve.copy()
        travel[:count]=np.minimum(age[:count],touch)*3.95 + np.clip(age[:count]-touch,0,settle-touch)*1.8
        pos=p+planar*travel[:,None]
        pos[:,2]+=(h*curve*(1-.38*age))
        # The raised fibres clear the low counter-current at the tread.
        fine=slice(count,n-carried)
        pos[fine,1]+=.042*curve[fine]*np.sin(4*age[fine]+angle[fine])
        if heavy:
            # Counter-current over the seam of the accelerating sole.
            phi=angle[fine]*.91+8.3*age[fine]
            d=curve[fine]*np.exp(-age[fine]*2.9)
            pos[fine,:2]-=(.093*np.sin(phi)*d)[:,None]*np.array(push)[:2]
            pos[fine,2]+=.046*d*(1-np.cos(phi))
        if sliding:
            # Paired rotation in the tip vortex behind the tread. Held
            # grains move back and down towards the thinning dusty tail.
            turn=8.2*age[fine]+angle[fine]*.38
            pos[fine,1]-=curve[fine]*.068*np.sign(lateral[fine])
            pos[fine,0]+=.097*np.sin(turn)*curve[fine]
            pos[fine,2]-=h[fine]*.32*curve[fine]*np.cos(turn)
        age1=np.clip(age[:count],0,touch)
        age2=np.clip(age[:count]-touch,0,settle-touch)
        pos[:count,2]=.00019+age1*(speed-.5*B.G*age1)+age2*(speed*bounce-.5*B.G*age2)
        age[:count]=np.minimum(age[:count],settle)
        return pos,amount,age
    extra=[start+dt for dt in (.006,.013,.025,.043,release,release+.01,release+.04)]
    if carried: extra.extend(start+j*.002 for j in range(5,23))
    extra.extend(start+t for t in (touch[0],settle[0]))
    if sliding: extra.extend(B.T(i) for i in range(B.BRAKE,B.SLIDE_END+1))
    path,impulses=sole_wake(actor,side,start,release+duration,trajectory)
    # The trailing boot recovers through the old split-step plume.
    if f==B.SPLIT:
        path,cross=sole_wake(actor,'R' if side=='L' else 'L',start,release+duration,path)
        impulses.update(cross)
    timeline=samples(start,start+duration+release,step=1 if B.SHOT=='S3' else 2,extra=extra+sorted(impulses))
    label='Skid grit' if sliding else 'Grit %d %s'%(f,side)
    flakes(label,mat,timeline,sizes,angles,spin,path,seed)


# ----- locally scattered light, no general medium -------------------------

_CORNERS=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
          (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
_QUADS=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]


def bound(label, mat):
    o=mesh(label,_CORNERS,_QUADS,mat)
    o.display_type='WIRE'
    return o


def envelope(o, f, lo, hi):
    o.location=(hi+lo)*.5
    o.scale=(hi-lo)*.5
    o.keyframe_insert('location',frame=f)
    o.keyframe_insert('scale',frame=f)


def stow(o, times):
    """Shrink empty bounds outside the release, clear of shutter handles.
    Avoid a long volume march through an old cloud at the floor camera."""
    if times[0][0]>0:
        o.scale=(.0001,)*3
        o.keyframe_insert('scale',frame=times[0][0]-1)
    if times[-1][0]<B.N+1:
        o.scale=(.0001,)*3
        o.keyframe_insert('scale',frame=times[-1][0]+1)


def dust_lobe(event, sliding, offset=0):
    """Origin fixed at the tread at the release time. Some of the finest
    material rolls back on itself as the displaced air passes overhead."""
    f,t,a,s,p=event
    toe,out,push=scuff(event)
    size=1 if a==B.RED else .82
    weight=1.0 if a==B.RED else .88
    if sliding:
        t=B.mix(t,B.T(B.SLIDE_END),offset)
        p=B.skid_origin(t)
        p+=out*(.069+.021*offset)-toe*(.284-.017*offset)
        size=.753
        weight=1.75-.68*offset
    else:
        p=p+out*.066
        if a==B.RED: weight=.95 if s=='L' else .82
        if f==B.TOFF:
            p-=toe*.062
            weight=1.09
        if f==B.SPLIT: weight=1.19 if s=='L' else 1.00
        if f==LIFT_PLANT:
            p-=toe*.059
            weight=1.19
        if f==B.BRAKE:
            p-=toe*.132
            weight=1.62
    def sample(now):
        age=max(0,min(1.55,now-t))
        u=1-exp(-7.18*age)
        center=p+push*((.177*u+.041*age)*size)
        center.z=.016+(.112*u-.027*age)*size
        r=V((.143+.214*u+.084*age,.077+.157*u+.079*age,.032+.12*u+.038*age))*size
        if sliding:
            # Roll back into the slipstream, with stronger circulation
            # on the first scrape when the foot is still travelling fast.
            phi=age*12+offset*1.21
            center.y-=u*(.061+.041*offset)
            center.x+=.071*sin(phi)*u
            center.z+=.031*(1-cos(phi))*u
            r.y*=.694
            r.x*=.74
            r.z*=.9+.43*sin(phi)
        if f==B.TOFF: center.x-=.104*u
        if f==LIFT_PLANT:
            center+=push*.074*u
            r.x*=1.16
        if f==B.BRAKE: r.z*=1.2
        decay=2.73 if f==B.TOUCH2 else 3.78
        gain=9.4*weight*B.ramp(age,0,.024)*exp(-decay*age)*(1-B.ramp(age,1.05,1.55))
        return center,r,gain
    return t,sample


def tread_jet(event):
    """A plug of powder squeezed out at one edge of the footprint.
    The rising boot pulls a fraction upwards before the cloud loses
    momentum. The harder trailing boot sheds its plug on the outside."""
    f,t,a,s,sole=event
    toe,out,push=scuff(event)
    rear=f==B.TOFF
    heavy=a==B.RED
    origin=sole+out*(.078 if heavy else .069)+toe*(.096 if rear else -.109)
    travel=push*(.29 if rear else .176)+toe*(.056 if s=='L' else -.023)
    heat=(1.37 if rear else .82) if heavy else (.96 if s=='L' else .77)
    def sample(now):
        age=max(0,min(1.55,now-t))
        u=1-exp(-10.3*age)
        turn=9.1*age
        p=origin+travel*u+out*(.071*u*sin(turn))-.097*push*u*(1-cos(turn))
        p.z=.012+u*(.142+.035*sin(turn*.72))*(1-.31*age)*heat**.54
        radii=V((.053+.097*u+.136*age,.048+.067*u+.103*age,.020+.081*u+.114*age))
        pressure=11.3*heat*B.ramp(age,0,.027)*exp(-5.29*age)*(1-B.ramp(age,.64,1.04))
        return p,radii,pressure
    return t,sample


def heel_shear(event):
    """Narrow entrainment layer directly at the grinding edge. Stop
    feeding it as the heel decelerates. The older knots rise separately."""
    _,start,_,_,_=event
    stop=B.T(B.SLIDE_END)
    toe,out,push=scuff(event)
    def sample(t):
        release=min(stop,max(start,t))
        age=min(1.,max(t-stop,0.))
        pressure=1-.62*B.ramp(t,start+.061,stop+.011)
        u=1-exp(-age*12.)
        p=B.skid_origin(release)-toe*(.286+.028*pressure)+out*.056+push*(.073*u)
        p.z=.023+.012*pressure+.066*u
        r=V((.096+.049*pressure,.067+.031*pressure,.048+.029*pressure))+V((.134,.092,.069))*u
        w=27.*pressure*B.ramp(t,start,start+.009)*(1-B.ramp(age,.048,.26))
        return p,r,w
    return start,sample


def chalk_volume(label, lobes, seed):
    """Sum of soft ellipsoids in one local box. All controls are in world
    metres. Off-centre advection and high-frequency breakup are shared by
    adjacent impacts, allowing two jets of powder to meet in one wake."""
    lobes=[(b,l) for b,l in lobes if active(b,b+1.55)]
    if not lobes: return
    initial=min(b for b,_ in lobes)
    end=max(b for b,_ in lobes)+1.55
    mat=shader(label+' suspension')
    # At board height the grains supply the finest spatial detail.
    # March the softer density field at a slightly coarser interval.
    mat.cycles.volume_step_rate=1.42
    g=Graph(mat)
    vm,m=g.vec,g.math
    co=g.make('NewGeometry').outputs['Position']
    flow=g.make('VectorMath',co,(0,0,0),op='ADD',label='Powder advection')
    drift=flow.inputs[1]
    billow=g.noise(flow.outputs[0],7.9,2.,.56)
    eddy=vm('SUBTRACT',billow.outputs['Color'],(.5,.5,.5))
    warped=vm('ADD',co,vm('MULTIPLY',eddy,(.226,.136,.113)))
    total=None
    params=[]
    for j,(birth,lobe) in enumerate(lobes):
        off=g.make('VectorMath',warped,(0,0,0),op='SUBTRACT',label='Scuff %d'%j)
        axis=g.make('VectorMath',off.outputs[0],(1,1,1),op='MULTIPLY')
        rr=vm('DOT_PRODUCT',axis.outputs[0],axis.outputs[0])
        base=m('SUBTRACT',1.,rr,clamp=True)
        dot=g.make('Math',m('MULTIPLY',base,base),0.,op='MULTIPLY')
        params.append((off.inputs[1],axis.inputs[1],dot.inputs[1]))
        total=dot.outputs[0] if total is None else m('ADD',total,dot.outputs[0])
    small=g.noise(vm('ADD',flow.outputs[0],vm('SCALE',eddy,Scale=.191)),20.4,2.,.565)
    holes=m('MULTIPLY_ADD',billow.outputs[0],7.78,-3.23,clamp=True)
    flecks=m('MULTIPLY_ADD',small.outputs[0],8.73,-3.81,clamp=True)
    # Keep translucent structure in shadow as well as in direct sun.
    grain=m('MULTIPLY_ADD',holes,flecks,.122)
    raw=m('MULTIPLY',grain,total)
    powder=m('DIVIDE',raw,m('MULTIPLY_ADD',raw,.039,1.))
    vol=g.make('VolumeScatter',(.91,.839,.735,1),powder,.34)
    g.out(volume=vol.outputs[0])
    o=bound(label,mat)
    times=samples(initial,end,2,[b+dt for b,_ in lobes for dt in (0,.01,.022,.033,.05,.081,1.55)])
    for f,t in times:
        lo,hi=V((100,100,100)),V((-100,-100,-100))
        for (birth,lobe),(center,inv,scale) in zip(lobes,params):
            p,r,w=lobe(t)
            key(center,f,p)
            key(inv,f,tuple(1/x for x in r))
            key(scale,f,w*DUST_GAIN)
            # Enclose only the drifting puffs alive at this moment. Include
            # a guard either side for the animated bounds and the shutter.
            if t<birth-.045 or t>birth+1.60: continue
            for j in range(3):
                lo[j]=min(lo[j],p[j]-r[j]-.07)
                hi[j]=max(hi[j],p[j]+r[j]+.07)
        if hi.z < lo.z:
            lo,hi=p-V((.001,)*3),p+V((.001,)*3)
        lo.z=.0003
        envelope(o,f,lo,hi)
        age=t-initial
        # Large curls entrain the powder away from the net. In the slide
        # follow the advancing eddies up after the new impulse at BRAKE.
        shift=.126*(1-exp(-age*6.9))
        if label=='Dust Skid':
            shift+=.11*(1-exp(-max(0,t-B.T(B.BRAKE))*8.6))
        sign=-1 if label in ('Dust Lift','Dust Skid') else 1
        key(drift,f,(seed+sign*(.105*age+.69*shift),.074*age+.51*shift,-shift-.04*age))
    stow(o,times)
    B.linear(mat.node_tree)
    B.linear(o)


def footsteps():
    events=B.dust_origins()
    if not any(active(b,b+1.85) for _,b,*_ in events): return
    mat=flake_material('Fragments of varnish and chalk',None,None,.36,GRIT_RAMP)
    groups=[[],[],[],[]]
    for index,event in enumerate(events):
        grit(event,index,mat)
        f=event[0]
        zone=0 if index==0 else 1 if index<4 else 2 if index<7 else 3
        groups[zone].append(dust_lobe(event,False))
        if f in (LIFT_PLANT,B.TOFF-3,B.TOFF,B.SPLIT,B.TOUCH2):
            groups[zone].append(tread_jet(event))
        if f==B.BRAKE:
            grit(event,index,mat,True)
            groups[zone].append(heel_shear(event))
            groups[zone].extend(dust_lobe(event,True,u) for u in HEEL_KNOTS)
    for i,(label,group) in enumerate(zip(('Lift','Launch','Skid','Recovery'),groups)):
        chalk_volume('Dust '+label,group,18.13*i)

# ----- steam from the return valve ---------------------------------------

def valve(birth, duration, light, phase, nu):
    """Parcel at fraction nu from current tail back towards leading edge."""
    def evaluator(t):
        # Freshest point at lip while the valve is open. Each released
        # parcel uses the pack transform at the instant it cleared the lip.
        t=max(birth,t)
        left=min(duration,t-birth)
        b=birth+left*(1-nu)
        p=B.exhaust(t,b,light)
        age=max(0,t-b)
        u=1-exp(-age*(6.4 if light else 10.8))
        if age<1e-7: p=B.vent(b)
        w=phase+nu*5.5+age*3.6
        p+=V((.034*cos(w),.088*sin(w),.049*sin(w-1.23)))*u
        if light:
            # The slow bleed bends across the last bay in a side draft.
            # Keep the first 5 cm in line with the brass outlet, then let
            # the drifting upper folds separate sideways from the jet.
            p.x-=(.143+.049*sin(4.19*age+phase))*u*u
            p.y+=.038*sin(9.2*age-phase)*u
            r=.014+.043*u+.054*age
            pressure=.54+.46*cos(4.97*nu+phase)**2
            pressure*=1+.39*exp(-age*6.3)
            # Slow pressure bleed into the final hold. The escaping vapour
            # breaks into wisps as RED advances under the older cloud.
            pressure*=1-.63*B.ramp(b,birth+.91*duration,birth+duration)
        else:
            # Most of the condensation forms as the jet rolls over at
            # its leading edge. Leave the core quite transparent there.
            r=.019+.115*u+.105*age
            pressure=(1.37-.83*u)*(1-.73*B.ramp(nu,.49,1.))
            pressure*=1-.47*B.ramp(b,birth+duration*.82,birth+duration)
        efflux=pressure*B.ramp(t,birth,birth+.012)*(1-B.ramp(age,1.12,1.85))
        efflux*=exp(-age*(2.49 if light else 3.26))
        return p,r,efflux
    return evaluator


def roll(g, co, total, birth):
    """Asymmetric rolling front where the first burst entrains cooler air.
    A warped annulus with much softer, patchier flanks than the fresh jet.
    Its axis straightens as the eddy loses momentum and rises."""
    vm,m=g.vec,g.math
    c=g.make('VectorMath',co,(0,0,0),op='SUBTRACT',label='Starting vortex')
    z=g.make('VectorMath',c.outputs[0],(0,0,1),op='DOT_PRODUCT')
    proj=g.make('VectorMath',(0,0,1),op='SCALE',Scale=z.outputs[1])
    radial=vm('SUBTRACT',c.outputs[0],proj.outputs[0])
    r=vm('LENGTH',radial)
    dr=g.make('Math',r,0.,op='SUBTRACT')
    radius=m('MULTIPLY',dr.outputs[0],dr.outputs[0])
    rr=m('MULTIPLY_ADD',z.outputs[1],z.outputs[1],radius)
    fall=g.make('Math',rr,-1.,1.,op='MULTIPLY_ADD')
    fall.use_clamp=True
    # The grille upstream from the lip leaves more momentum in the
    # upper stream. The bottom of the starting vortex opens first.
    vertical=g.make('SeparateXYZ',radial).outputs['Z']
    broken=m('MULTIPLY_ADD',vertical,3.96,.793,clamp=True)
    vortex=g.make('Math',m('MULTIPLY',fall.outputs[0],broken),0.,op='MULTIPLY')
    # Reverse the flow tangent to the ring's cross section. At the outer
    # edge vapour folds towards the exhaust. In the centre it goes forward.
    # Soft core and circulation falloff keep the folds from tearing. Use
    # this inverse displacement to advect the finer density field only.
    along=g.make('VectorMath',(0,0,1),op='SCALE',Scale=m('MULTIPLY',r,dr.outputs[0]))
    tangent=vm('SUBTRACT',along.outputs[0],vm('SCALE',radial,Scale=z.outputs[1]))
    decay=g.make('Math',rr,0.,1.,op='MULTIPLY_ADD')
    fade=m('MULTIPLY',decay.outputs[0],m('ADD',r,.031))
    turn=g.make('Math',0.,fade,op='DIVIDE',label='Circulation')
    backtrack=vm('SCALE',tangent,Scale=turn.outputs[0])
    axis=B.unit(B.pose(B.RED,birth)['CHEST'][1]@V((-5.15,.43,2.85))+.51*Z)
    def update(f,t,p):
        age=t-birth
        u=1-exp(-age*13.)
        n=B.unit(axis+V((.085*u,.54*u,1.13*(1-exp(-1.3*age)))))
        center=p+n*(.018*u)+V((-.021*u,-.039*u,.063*u))
        radius=.011+.144*u+.081*age
        thick=.022+.051*u+.123*age
        gain=JET_GAIN*21.5*B.ramp(age,0,.026)*exp(-age*5.8)*(1-B.ramp(age,.52,.95))
        for socket,value in ((c.inputs[1],center),(z.inputs[1],n),(proj.inputs[0],n),
                             (along.inputs[0],n),(turn.inputs[0],2.39*(1-exp(-8*age))),
                             (decay.inputs[1],.57/(thick**2)),
                             (dr.inputs[1],radius),(fall.inputs[1],-1/(thick**2)),
                             (vortex.inputs[1],gain)):
            key(socket,f,value)
        return center,radius+thick
    return m('ADD',total,vortex.outputs[0]),backtrack,update


def steam(label, birth, duration, light=False, phase=0):
    if not active(birth,birth+duration+1.85): return
    mat=shader(label+' condensation')
    g=Graph(mat)
    vm,m=g.vec,g.math
    # World-space field, so pressure changes never rescale the eddies.
    co=g.make('NewGeometry').outputs['Position']
    source=g.make('VectorMath',co,(0,0,0),op='SUBTRACT',label='Advection')
    advect=source.inputs[1]
    fld=source.outputs[0]
    puff=g.noise(fld,10.4 if light else 5.8,2.25,.52)
    curl=vm('SUBTRACT',puff.outputs['Color'],(.5,.5,.5))
    # Attenuate displacement close to the outlet, pin the narrow tongue
    # of vapour to the lip whilst allowing a substantial older circulation.
    lip=g.make('VectorMath',co,(0,0,0),op='DISTANCE',label='Mouth')
    rolloff=m('MULTIPLY',lip.outputs[1],2.5 if not light else 4.1,clamp=True)
    shift=g.make('Math',rolloff,.2,op='MULTIPLY',label='Entrained air')
    warp=vm('ADD',co,vm('SCALE',curl,Scale=shift.outputs[0]))
    # Project to the independent pieces of the curved axis. Smooth radial
    # falloff and a shared velocity field across their join.
    n=JET_SEGMENTS if not light else (6 if duration>.8 else 4)
    taps=[]
    total=None
    for j in range(n):
        local=g.make('VectorMath',warp,(0,0,0),op='SUBTRACT',label='Parcel %02d'%j)
        along=g.make('VectorMath',local.outputs[0],(0,0,1),op='DOT_PRODUCT')
        u=m('MULTIPLY',along.outputs[1],1.,clamp=True)
        path=g.make('VectorMath',(1,0,0),op='SCALE',Scale=u)
        radius=g.make('Math',u,.1,.1,op='MULTIPLY_ADD')
        strength=g.make('Math',u,0.,0.,op='MULTIPLY_ADD')
        d=vm('DISTANCE',path.outputs[0],local.outputs[0])
        q=m('DIVIDE',d,radius.outputs[0])
        core=m('SUBTRACT',1.,m('MULTIPLY',q,q),clamp=True)
        body=m('MULTIPLY',core,strength.outputs[0])
        total=body if total is None else m('MAXIMUM',total,body)
        taps.append((local.inputs[1],along.inputs[1],path.inputs[0],
                     radius.inputs[1],radius.inputs[2],strength.inputs[1],strength.inputs[2]))
    folds=vm('ADD',fld,vm('SCALE',curl,Scale=.235))
    if not light:
        total,backtrack,swirl=roll(g,warp,total,birth)
        folds=vm('ADD',folds,backtrack)
    # Steam forms sheets around pockets of entrained air. The ridged
    # field leaves thin translucent folds through the volume.
    grain=g.noise(folds,16 if light else 10.3,3.45,.56)
    level=m('ABSOLUTE',m('SUBTRACT',grain.outputs[0],.523))
    fine=m('MULTIPLY_ADD',level,-16.9,1.,clamp=True)
    ridge=m('MULTIPLY_ADD',fine,fine,.038)
    breakup=m('MULTIPLY_ADD',puff.outputs[0],5.9,-2.22,clamp=True)
    haze=m('MULTIPLY',ridge,breakup)
    # Saturated vapour near the valve condenses quickly. Keep a fine
    # tongue at the source, fading before the leading eddy breaks up.
    throat=m('MULTIPLY_ADD',rolloff,-.29,.301)
    throat=m('MULTIPLY',throat,m('MULTIPLY_ADD',rolloff,-.79,1.32))
    density=m('MULTIPLY',m('ADD',haze,throat),total)
    scatter=g.make('VolumeScatter',(.813,.907,.998,1),density,.44)
    g.out(volume=scatter.outputs[0])
    ob=bound(label,mat)
    ob.visible_shadow=False
    parcels=[valve(birth,duration,light,phase,(j/n)**(1.66 if light else 1.)) for j in range(n+1)]
    extra=[birth+d for d in (.003,.009,.021,duration)]
    times=samples(birth,birth+duration+1.85,1,extra)
    for f,t in times:
        t=min(birth+duration+1.85,max(birth,t))
        age=t-birth
        knots=[fn(t) for fn in parcels]
        center,radius,_=knots[-1]
        flow=V((phase,0,.16*age))
        if not light:
            # Shear the large folds past the rolling front as the initial
            # high pressure wave relaxes. Drift at the same speed later.
            flow+=V((.08,.13,.15))*(1-exp(-6.6*age))
        key(advect,f,center+flow)
        spread=(.139 if light else .331)*(1-exp(-13*age))+.024
        key(shift.inputs[1],f,spread)
        key(lip.inputs[1],f,knots[0][0])
        lo,hi=V((100,100,100)),V((-100,-100,-100))
        extents=knots[:]
        if not light:
            front,r=swirl(f,t,center)
            if age<1.: extents.append((front,r,1))
        for p,r,w in extents:
            for j in range(3):
                lo[j]=min(lo[j],p[j]-r-spread*.43)
                hi[j]=max(hi[j],p[j]+r+spread*.43)
        envelope(ob,f,lo,hi)
        intensity=(10*WISP_GAIN if light else 19.5*JET_GAIN)
        for i,slots in enumerate(taps):
            p,r,w=knots[i]
            p1,r1,w1=knots[i+1]
            delta=p1-p
            nrm=delta/max(1e-8,delta.length_squared)
            values=(p,nrm,delta,r1-r,r,(w1-w)*intensity,w*intensity)
            for sock,v in zip(slots,values): key(sock,f,v)
    stow(ob,times)
    B.linear(ob)
    B.linear(mat.node_tree)


def exhaust():
    steam('Steam valve',B.T(B.VENT),B.EXHALE,phase=JET_PHASE)
    for label,(delay,duration,phase) in zip('AB',WHISPERS):
        steam('Steam whisper '+label,B.T(B.WISP)+delay,duration,True,phase)

# ----- hot fragments at a faulty terminal --------------------------------

def filament(verts,faces,pts,widths,sides,aspect=1):
    base=len(verts)
    for i,(p,r) in enumerate(zip(pts,widths)):
        axis=B.unit(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)])
        u=B.unit(axis.cross(Y),X)
        v=B.unit(axis.cross(u))
        for j in range(sides):
            angle=TAU*j/sides
            verts.append(p+(u*cos(angle)+v*(aspect*sin(angle)))*r)
    faces.append(tuple(reversed(range(base,base+sides))))
    for i in range(len(pts)-1):
        for j in range(sides):
            a=base+i*sides+j
            b=base+i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.append(tuple(range(len(verts)-sides,len(verts))))


def sparks():
    if B.SHOT!='S4': return
    for i in range(SPARK_COUNT):
        spit(i)
        if i in SPLINTERS: spit(i,True)


def spit(i, split=False):
    """Seven drops plus the short-lived chips that break off three of them.
    Actual shutter blur draws most of the streak. Colour cools at the tip."""
    born=B.T(B.SPIT+.45*i)
    end=min(B.T(B.SPIT+4.74),born+.113+.006*i)
    label='Spark %02d'%i
    peak=SPARK_PEAK[i]
    length=(.0072,.0045,.0053,.0075,.0032,.0057,.0039)[i]
    width=(.00113,.00081,.00093,.00105,.00066,.00094,.00069)[i]
    start=born
    if split:
        j=SPLINTERS.index(i)
        start+= (.023,.031,.024)[j]
        end=start+(.036,.042,.048)[j]
        drift=V(((.11,.34,-.75),(.11,.19,-.62),(.06,.15,-.73))[j])
        label='Cinder %02d'%i
        peak=7.3
        length*=.62
        width*=.64
    if not active(start,end): return
    mat=shader('EMIT_'+label)
    g=Graph(mat)
    uv=g.make('TexCoord').outputs['Generated']
    u=g.make('SeparateXYZ',uv).outputs['Z']
    hot=g.make('MixRGB',u,(.366,.013,.0007,1),(1.,.33,.042,1))
    em=g.make('Emission',hot.outputs[0],peak)
    g.out(surface=em.outputs[0])
    v,fa=[],[]
    # Molten bead with a tapered, cooling tail and a brighter leading
    # face. The shutter turns its uneven burn into a varying trace.
    pts=[Z*(z*length)+X*(k*width) for z,k in
         ((-.85,.21),(-.53,.09),(-.14,0),(-.02,0),(.06,.01),(.13,.03))]
    filament(v,fa,pts,[width*k for k in (.025,.28,.58,1.,.91,.28)],8,.91)
    ob=mesh(label,v,fa,mat)
    ob.visible_shadow=False
    ob.visible_diffuse=False
    ob.cycles.motion_steps=4
    ob.rotation_mode='QUATERNION'
    # Arc catches at the contact itself. A shutter centred on the first
    # ignition sees the start of the launch, then the hot tip clears.
    extra=[start+d*.001 for d in range(0,155,4)]+[start-.00091,start+.002]
    last=Q()
    scatter=B.pose(B.RED,born)['CHEST'][1]@V(SPARK_SCATTER[i])
    oxidize=(.026,.039,.033,.017,.025,.044,.034)[i]
    tint=(1.,.68,.91,1.18,.72,1.09,.81)[i]
    for f,t in samples(start,end,1,extra):
        p,coef=B.spark(i,t)
        # Initial tangent also on the pre-roll key, to avoid a sharp
        # turn as the fragment acquires its physical width.
        t0=max(t,born+.00081)
        velocity=(B.spark(i,t0+.0008)[0]-B.spark(i,t0-.0008)[0])/.0016+scatter
        age=max(0.,t-born)
        p+=scatter*age
        if abs(t-born)<2e-6 and not split:
            coef=.47
        if split:
            p+=drift*max(0,t-start)
            velocity+=drift
            coef*=B.ramp(t,start,start+.002)*(1-B.ramp(t,start+.011,end))
        coef*=1-B.ramp(t,B.T(B.SPIT+3.18),B.T(B.SPIT+4.74))
        if t<=born: p=B.point(B.RED,'CHEST',born,B.SPARK)
        q=B.unit(velocity).to_track_quat('Z','Y')
        if last.dot(q)<0: q=-q
        last=q
        # The flight path stays ballistic. First a small flash at the
        # pin, then a second flare as oxide spits away from the drop.
        flare=exp(-((age-oxidize)/.0054)**2)
        flame=.82+.62*flare+.73*exp(-age*174.)
        if split:
            flame=1.04-.33*B.ramp(t,start,end)
        radius=sqrt(coef)*flame
        # Extend the tail only after the tip has left the terminal.
        stretch=sqrt(coef)*(.97+.41*flare)*B.ramp(t,start-.00008,start+.0067)
        ob.location=p
        ob.scale=radius,radius,stretch
        ob.rotation_quaternion=q
        for k in ('location','rotation_quaternion','scale'): ob.keyframe_insert(k,frame=f)
        key(em.inputs['Strength'],f,peak*(coef**.38))
        temp=tint*coef*(1-.32*B.ramp(age,.024,.12))
        if split:temp*=.68
        key(hot.inputs[2],f,(1.,.063+.332*temp,.002+.071*temp**2,1.))
    B.linear(mat.node_tree)
    B.linear(ob)


# ----- single piece shed from the skirt at full compression ---------------

def keratin():
    return flake_material('Goose down',(.82,.76,.654),(.947,.913,.84),.38)


def quiver(ob,verts):
    """Bend the filament into an arc around its centre. The cross
    sections turn with the arc so the broken end keeps its thickness."""
    ob.shape_key_add(name='Basis',from_mix=False)
    ob.data.shape_keys.name=TAG+'Barb recoil'
    bent=ob.shape_key_add(name='Elastic return',from_mix=False)
    bent.slider_min=-1.
    fan=ob.shape_key_add(name='Unzipped vanules',from_mix=False)
    fan.slider_min=-1.
    held=ob.shape_key_add(name='Nested in feather',from_mix=False)
    radius=.0107
    for i,(x,y,z) in enumerate(verts):
        # Feather vanes are thin in the radial direction. While caught
        # in the skirt the barbs are pressed flush against their neighbours.
        held.data[i].co=(.108*x,y,z)
        a=z/radius
        bent.data[i].co=(x,(radius+y)*cos(a)-radius,(radius+y)*sin(a))
        s=B.ramp(z,.0004,.0064)
        # The unhooked tips separate first while the root stays bound.
        fan.data[i].co=(x*(1+.68*s),y+1.24*x*s,z-.39*abs(x)*s)
    def update(f,t):
        age=max(0,t-B.SMASH)
        spring=exp(-age*81.)*sin(410*age)
        bent.value=.87*spring+.165*(1-exp(-age*135))
        fan.value=(.55+.35*exp(-age*64.)*sin(320*age))*B.ramp(age,0,.0034)
        held.value=1-B.ramp(age,.00145,.00348)
        for k in (bent,fan,held):
            k.keyframe_insert('value',frame=f)
    return update


def split_seat():
    """Local base and travel of the torn corner on the second vane.
    The survey positions are independent of BIRD's topology, so the
    isolated build has the same motion. Snap to the exact web corner
    when present. Never attach to the bird after the break."""
    closed=V((.025626,.017150,.047400))
    opened=V((.029398,.019352,.045335))
    vane=bpy.data.objects.get('BIRD_Flight feathers')
    if vane is not None and vane.type=='MESH':
        data=vane.data
        keys=data.shape_keys
        full=keys and keys.key_blocks.get('BIRD_Open')
        if full and len(data.vertices):
            vertices=np.empty(len(data.vertices)*3,dtype='f')
            data.vertices.foreach_get('co',vertices)
            dist2=np.sum((vertices.reshape(-1,3)-np.asarray(closed))**2,axis=1)
            idx=int(dist2.argmin())
            if dist2[idx]<.00039**2 and (full.data[idx].co-opened).length<.00045:
                closed=data.vertices[idx].co.copy()
                opened=full.data[idx].co.copy()
    return closed,opened-closed


def barb():
    birth=B.SMASH
    if B.SHOT not in ('S5','S6'): return
    rng=Random(BARB_SEED)
    # Supply recorded no CC0 feather atlas. Keep the fallback procedural.
    import supplied, assets
    mat=supplied.take('LIFE',lambda name:assets.atlas(name)[0],keratin)
    verts,faces=[],[]
    # A 10 mm split fragment. Fan out the separated threads, leave the
    # torn vanules hooked together near the base and fray the free ends.
    def spline(u):
        return V((.00026*u*u,.00086*sin(pi*u)-.00069*u*u,.0104*(u-.45)))
    filament(verts,faces,[spline(j/18) for j in range(19)],
             [.000172*(1-(j/18)**1.7)+.000021 for j in range(19)],8,.69)
    for j in range(BARB_STRANDS):
        weight=2*j/(BARB_STRANDS-1)-1
        s=rng.uniform(.80,1.07)
        twist=rng.uniform(-.00096,.00127)
        w=rng.uniform(.000064,.000123)
        path=[]
        sizes=[]
        for k in range(12):
            u=k/11
            fray=max(0,u-.58)**1.6
            # Keep the tips asymmetric, but gather the roots into
            # the same fibre so no loose threads precede the impact.
            gather=.03+.97*B.ramp(u,0.,.26)
            path.append(spline(u*s)+V((weight*(.00039+.0047*fray),
                                         twist*(.16+u*u),.0007*sin(3*u+j)))*gather)
            sizes.append(w*(1-.88*u*u))
        filament(verts,faces,path,sizes,5,.72)
    for i in range(BARB_BRANCHES):
        u=rng.uniform(.06,.78)
        sign=1 if i%3 else -1
        split=1.83 if (i%7==0 or i==2) else .72
        vec=V((sign*.00092,rng.uniform(-.00052,.00052),rng.uniform(.00097,.00244)))*split
        p=spline(u)
        mid=p+vec*.49+X*sign*.00017
        hook=p+vec*.94-X*sign*.00007
        tip=hook+Z*.00019-X*sign*.000117
        filament(verts,faces,[p,mid,hook,tip],
                 [.000068,.000046,.000024,.000006],5,.59)
    ob=mesh('Barb torn tip',verts,faces,mat)
    for p in ob.data.polygons: p.use_smooth=True

    flex=quiver(ob,verts)
    base,travel=split_seat()
    maximum=B.flare(birth)-1.
    azimuth=Q(Z,.5898)

    def attached(t):
        center,q=B.shuttle(t)
        stretch=(B.flare(t)-1.)/maximum
        edge=base+travel*stretch
        r=azimuth@Q(Y,atan(.533+.311*stretch))@Q(X,-.699)
        return center+q@(edge-r@spline(0)),q@r
    root,qi=attached(birth)
    outward=(B.shuttle(birth)[1]@azimuth)@X
    velocity=B.flight(5,birth)[1]
    velocity=V((velocity.x*.63,velocity.y*.84,velocity.z*.235))+B.unit(root-B.shuttle(birth)[0])*.61
    poses=[]
    # Protect exposure centres in both angles. A refinement just before
    # one could displace it when Blender merges keys within 0.01 frames.
    keys={round(B.local(B.SHOT,t),5) for t in OVERLAP}
    for f in [f for f,_ in B.strike_frames()]+[
            round(B.local(B.SHOT,birth+j*.000125),5) for j in range(-74,49)]:
        if all(abs(f-tick)>.0102 for tick in keys):
            keys.add(f)
    for f in B._times(keys):
        t=B.now(f)
        if t<=birth:
            p,q=attached(t)
        else:
            age=t-birth
            # Very rapid drag on the bare feather. Unload torsion then
            # flutter in the slower current the string bed has left behind.
            drag=1-exp(-age/.024)
            flutter=.19*age+.023*sin(7.6*age)
            # A short kick normal to the flare breaks the remaining bond.
            peel=.00368*(1-exp(-age/.000305))
            p=root+outward*peel+.024*drag*velocity+V((flutter,-.032*age,-.157*age))
            p+=V((.013*sin(13*age),.014*sin(7*age),.026*sin(5*age)))*drag
            q=Q(Y,-.916*drag+4.23*age)@Q(X,-.64*drag+5.92*age)@qi
            q=q@Q(X,-.115*(1-exp(-age*279))*exp(-age*19.))@Q(Z,.89*drag+9.17*age)
        flex(f,t)
        poses.append((f,p,q))
        w=1-B.ramp(t,birth+2.4,birth+2.82)
        ob.scale=(w,)*3
        ob.keyframe_insert('scale',frame=f)
    B.linear(ob.data.shape_keys)
    B.keyposes(ob,poses)


def build():
    B.collection('LIFE')
    motes()
    footsteps()
    exhaust()
    sparks()
    barb()
