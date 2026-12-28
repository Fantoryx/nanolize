"""Dorsal and palmar surfaces, thumb web, keratin and short arm hairs.

The atlas uses a wrist-centred frame on each arm. Both sides of a hand
have their own projection, plus a small strip for the side of the thumb.
The joints in the atlas are looked up from the rig's real bone positions.
"""
import bpy, math, numpy as np
import humankit as hk, assets
from region_bald_tailor import attr,feed,source,rgb,scalar
from region_bald_weather import Field,E,gauss
SEED=11250
ARM_HAIRS=2650
# Wrist to knuckle is positive along X, thumb side positive Y.
MARKS={'L':[(26,20,2.2,1.7),(58,-4,1.46,1.9),(79,9,2.,2.4)],
       'R':[(39,24,2.1,1.67),(18.6,39.8,1.85,2.21)]}

def arm_planes(d,elbow,side):
    # Rest-space section about the line from olecranon to carpus.
    # u advances along the forearm. v is positive on the radial side.
    axis=hk._unit(-elbow)
    radial=hk._unit(np.array([0,1.,0])-axis*axis[1])
    across=hk._unit(np.cross(axis,radial))
    u,v,t=((d-elbow)@np.stack([axis,radial,across]).T).T
    u+=.016*t if side=='R' else -.025*t
    az=np.arctan2(t,v)
    arm=E(109,56,np.hypot(v,t))*E(-86,-44,u)*E(265,222,u)
    def mound(x,s,a,h):
        return gauss(u-x,s)*np.exp((np.cos(az-a)-1)*2/h**2)
    # Extensors, brachioradialis, and flexor/pronator mass. Leave a
    # channel on either side of the subcutaneous edge of the ulna.
    long=3.9*mound(64,75,-.52+.004*u,.57)-2.5*mound(74,74,-1.21+.004*u,.30)
    long+=2.8*mound(76,72,-1.56+.003*u,.40)-2.8*mound(102,89,-2.32+.002*u,.37)
    long+=2.7*mound(123,89,-2.68+.0016*u,.29)
    long+=3.5*mound(68,59,1.03-.0025*u,.61)-2.3*mound(87,64,.43-.0047*u,.33)
    long+=2.4*mound(100,64,1.93-.002*u,.52)-2.7*mound(142,89,2.74,.45)
    long-=1.48*mound(171,51,-.6,.46)
    # Bone tips, triceps tendon, soft underside and crease of elbow.
    bone=5.7*mound(-2,19,3.12,.60)+3.6*mound(-5,16,-1.67,.53)+3.9*mound(-9,16,1.9,.54)
    bone-=3.*mound(12,13,0,.93)+2.9*mound(13,14,-1.95,.51)
    bone+=2.6*mound(-32,25,-2.65,.42)-1.9*mound(-18,13,-2.26,.44)
    warm=.75*gauss(u,38)+.4*mound(7,44,2.88,1.2)+.17*mound(97,58,1.9,1.)
    return arm*(long*.82+bone),arm*warm,arm*long

def complexion(body,heat,oxide,high):
    # Preserve the photographic variation within each zone. The elbow
    # takes more sun, the knuckles are dry, the heel of the palm pink.
    m=body.data
    nt=m.materials[0].node_tree
    p=hk._principled(m.materials[0])
    def patch(name,values):
        k='BALD_'+name
        scalar(m,k,np.clip(values,0.,1.))
        return attr(nt,k)
    pink=patch('Warm joints',heat)
    tan=patch('Farmers tan',oxide)
    ridge=patch('Stretched skin',high)
    col=p.inputs['Base Color']
    skin=assets._mix(nt,'MULTIPLY',tan,source(col),(.84,.77,.70))
    skin=assets._mix(nt,'MULTIPLY',pink,skin,(1.028,.65,.626))
    feed(nt,col,skin)
    r=p.inputs['Roughness']
    rough=assets._math(nt,'MULTIPLY_ADD',pink,.063,c=source(r))
    feed(nt,r,assets._math(nt,'MULTIPLY_ADD',ridge,-.094,c=rough))

VEINS=[
 [(-206,21),(-185,15),(-168,13),(-152,16),(-132,15),(-123,17),(-110,21),(-85,24),(-70,22.5),(-51,17),
  (-38,13),(-26,14),(-17,17),(6,12),(14,7),(32,6),(41,6),(53,12),(69,17),(83,16)],
 [(-184,-7),(-126,-12),(-99,-7),(-80,-7),(-70,-10),(-45,-12),(-21,-7),(-9,-6),(4,-7),
  (17,-11),(32,-10),(47,-14),(60,-13),(70,-11),(79,-10)]]
RAMI=[
 [(-99,23),(-79,30),(-66,32),(-53,29),(-32,29),(-12,25),(4,27),(24,20),(38,21),(51,17)],
 [(32,6),(48,3),(56,-3),(69,-5),(79,-10)],
 [(-44,-12),(-33,-12),(-20,-17),(-4,-19),(19,-21),(29,-24),(45,-24),(62,-30)],
 [(22,-11),(35,-14),(46,-22),(60,-25),(69,-33)],
 [(1,12),(10,9),(17,9),(30,18),(45,20)],
 [(-129,23),(-110,16),(-82,14),(-55,3),(-40,7),(-27,14)]]
def populate(field,side,rng,dorsal,palm,joints):
    f=field
    D=lambda path:[(a,dorsal+b) for a,b in path]
    P=lambda path:[(a,palm+b) for a,b in path]
    # Arteries are deep, the veins branch just under the skin.
    for i,path in enumerate(VEINS+RAMI):
        main=i<2
        points=[(x,y+rng.normal(0,.68)) for x,y in path]
        w=rng.uniform(2.55,3.18) if main else rng.uniform(1.,1.95)
        f.line(D(points),w,.75 if main else .37,.014,.025,.29 if main else .185,curl=.34,lift=-.061)
        f.line(D(points),w*.52,.08,.01,0,.036,curl=.32)
    # Shorter merging segments with a softer colour than the two trunks.
    for path in [[(-189,34),(-172,31),(-157,22),(-143,16)],
                 [(-173,14),(-158,10),(-143,4),(-119,1),(-105,-7)],
                 [(-98,-8),(-73,3),(-52,2),(-28,14)],
                 [(-231,-23),(-205,-17),(-156,-11),(-147,-13)]]:
        f.line(D(path),2.15,.34,.013,0,.156,curl=.37)
    # Tendons fan out from under the transverse retinaculum.
    for z,t in [(16,28),(5,0),(-3,-19),(-15,-36)]:
        f.line(D([(-63,z*.64),(-9,z*.86),(14,z),(48,t*.93),(85,t)]),3.5,.76,.01,lift=-.26)
    for j in range(500):
        u=rng.uniform(-249,112);v=rng.uniform(-57,56)
        r=min(1.56,.23+rng.exponential(.44))
        f.mark(u,dorsal+v,r,r*rng.uniform(.72,1.32),rng.uniform(.21,.58))
    for x,y,a,b in MARKS[side]:
        f.mark(x,dorsal+y,a,b,.8,.15,.15,.17)
        f.mark(x-1.3,dorsal+y+1.4,a*.53,b*.88,.55,.26,.09,.03)
    # Radial side of the wrist. The line forks at the base of the thumb
    # and rejoins the dorsal network on the index side of the web.
    f.line(D([(-75,41),(-52,37),(-29,37),(-11,34),(3,37),(13,34),
              (24,31),(47,30),(57,34)]),1.75,.43,.023,.019,.25,curl=.48,lift=-.095)
    f.line(D([(-26,37),(-9,43),(3,43),(16,47),(21,50)]),
           1.39,.31,.016,.007,.21,curl=.42,lift=-.055)
    if side=='R':
        for u,v,h,w in [(-31,51,.76,1.04),(-27,48,1.29,1.82),(-11,52,.92,.71),
                        (14.7,37.9,.91,.79),(22.4,40.3,.72,.87),(26,42,.48,.62)]:
            f.mark(u,dorsal+v,w,h,.48,.25,.061,.095)
    # Small islands of ochre pigmentation in the exposed skin. These
    # break up the fields between the longer tendons on the radial side.
    for u,v,w,h in [(-29,28,1.81,1.37),(-22,24,.85,.72),(68,31,1.39,1.78),
                    (64,28,1.07,.89),(78,32,.96,.67),(96,22,.71,1.04),
                    (85,24,1.21,1.27),(44,29,.91,1.28),(43,34,1.02,.78)]:
        if side=='L':u+=6.8;v-=6.
        f.mark(u,dorsal+v,w,h,.68,.23,.056,.095)
    # Wrist crease running obliquely. Broken palmar creases across the
    # metacarpal pads and up around the ball of the thumb.
    for l,(a,strength,w) in enumerate([(-13.,.26,.39),(-8.5,.72,.61),(-5.8,.39,.47),(-1.8,.91,.55),(5.,.31,.39)]):
        xs=[a+rng.uniform(-.72,.72) for _ in range(7)]
        span=[22.,31.,18.,34.,25.][l]
        f.line(P([(x-.22*y+.002*(l-2)*y*y,y) for x,y in zip(xs,np.linspace(-span,span*.89,7))]),w,-.39*strength,.25*strength,.046,axis=1,curl=.33,lift=.12*strength)
        f.line(D([(x+.05*y+.004*(l-2.5)*y*y,y) for x,y in zip(xs,np.linspace(-span*.85,span,7))]),w,-.28*strength,.18*strength,.05,axis=1,curl=.37,lift=.09*strength)
    for path in [
      [(87,30),(83,20),(73,11),(65,4),(54,-1),(43,-2),(28,2),(19,10),(14,17)],
      [(57,-41),(64,-28),(72,-19),(82,-4),(83,15),(85,21)],
      [(68,-39),(73,-28),(80,-17),(89,-11),(90,-6)],
      [(43,-34),(48,-22),(51,-15),(54,-11),(66,-5),(70,5)]]:
        f.line(P(path),.68,-.58,.42,.26,axis=1,curl=.44,lift=.33)
        f.line(P([(u-2.4,v) for u,v in path]),.41,-.24,.29,.12,axis=1,curl=.46)
    for i in range(26):
        u,v=rng.uniform(18,76),rng.uniform(-28,32)
        f.line(P([(u-4,v-5),(u,v),(u+1.,v+3.)]),.31,-.29,.34,.24,axis=1,curl=.19)
    # Heel of the palm and thumb pad. A few shorter, finer folds
    # cross the main crease where the skin bunches at the wrist.
    f.mark(26,palm-21,18,15,.042,.13,0,.24)
    f.mark(43,palm+21,21,13,.051,.17,0,.29)
    for v,u,l in [(1,25,10),(6,30,16),(8,39,15),(15,48,11),(13,50,6),
                  (-23,14,9),(-20,17,14),(-16,18,10)]:
        f.line(P([(u,v),(u+l*.46,v+3.8),(u+l,v+5.3)]),.44,-.23,.193,.081,curl=.21,lift=.12)
    # Palm-pad reddening and a fan of short stacked wrinkles at each joint.
    for nm,chain in joints.items():
        if nm=='thumb':continue
        for k,(u,v,z) in enumerate(chain[:3]):
            w=[10.,8.,6.7][k]
            f.mark(u,dorsal+v,w,w*.8,.095,.06,0,.64)
            f.mark(u,palm+v,w,w*.75,.113,.06,0,.76)
            sl=-.012*(v-6)
            for j in range(6):
                width=rng.uniform(.58,1.1)*w
                xs=(np.linspace(-1,1,9)*width)
                centre=u+(j-2.8)*1.4
                line=[(centre+x*sl+(.42-.2*j)*x*x*.051+rng.normal(0,.23),v+x) for x in xs]
                f.line(D(line),rng.uniform(.31,.58),-.42,.48,.11,axis=1,curl=.18,lift=.23)
                if j in (1,2,4):f.line(P(line),.57,-.54,.34,.14,axis=1,curl=.18,lift=.28)
        u,v,z=chain[-1]
        f.mark(u-6,dorsal+v,9,7,.16,.1,.05,.52)
        f.mark(u-6,palm+v,9,7,.064,.1,0,.36)
    # The radial edge of the index is exposed in the offer. Short side
    # folds there wrap round to the middle joint, fanning into the bent web.
    for u,v,w in ((96,29,11),(128,33,8),(148,34,6)):
        f.mark(u+1,v+dorsal+2,w,w,.08,.28,0,.31)
        for j,(side_angle,amp) in enumerate([(-.314,.41),(-.22,.64),(-.02,.82),(.24,.52),(.29,.24)]):
            h=u+(j-2)*1.83+.42*math.cos(u*.49+j*4.)
            f.line(D([(h-.74,v-3),(h,v+1),(h+.35+side_angle*3,v+5),
                      (h+side_angle*7,v+9),(h-.47+side_angle*8,v+12)]),
                   .46,-.25*amp,.37*amp,.042,axis=1,curl=.24,lift=.11*amp)
    f.line(D([(84,39),(95,35),(103,33),(114,33),(123,34)]),1.35,.32,.018,.02,.21,curl=.26)
    # This strip projects across the dorsal thumb along its long bone.
    b=palm+88
    for k,(u,h) in enumerate([(29,11.),(64,9.7)]):
        f.mark(u,b,h,10,.12,.12,.06,.69)
        for j in range(8):
            w=h*rng.uniform(.66,1.25)
            xs=np.linspace(-w,w,9)+.98*math.sin(j*2.46)
            path=[(u+(j-3)*1.36+(.13-.041*j)*x*x*.22+rng.normal(0,.245),b+x) for x in xs]
            depth=(.41,.66,.47,.77,.68,.34,.74,.43)[j]
            f.line(path,.46,-.36*depth,.47*depth,.126,axis=1,curl=.25,lift=.198*depth)
    f.line([(5,b-4),(19,b-6),(31,b-2),(41,b),(53,b+2)],1.43,.42,.049,.09,.32,curl=.48)
    for u in [56,60,63,82,84]:
        f.mark(u,b+rng.uniform(-9.,9.),.55,1.,.43)
    f.mark(73,b+6,1.36,1.03,.71)
    f.mark(15,b-3,1.65,1.18,.79,.31,.08,.09)
    f.mark(18,b-3,.58,.74,.64)
    f.mark(49,b+1,.58,.74,.79)
    f.mark(16.9,b+7.7,1.33,1.01,.59,.28,.055,.06)
    f.mark(20.4,b+7.9,.71,.69,.38,.21,.04,.075)
    # Curved fold of the cuticle, short radial wrinkles from the
    # flexing thumb web and a break by the base of the metacarpal.
    f.line([(81,b-7),(78,b-5),(77,b-1),(77.5,b+3),(79,b+6)],.7,-.38,.63,.18,axis=1,curl=.18,lift=.22)
    for j in range(4):
        f.line([(8+j,b-17),(16+j,b-13-j*.9),(26+j*1.9,b-9-j*.87),(38,b-11-j*1.1)],
               .43,-.19,.18,.035,curl=.29,lift=.081)
    f.line(D([(41,46),(58,39),(68,36),(82,34),(96,30)]),1.48,.55,.012,.03,.24,curl=.26)
    f.line(D([(-35,30),(-16,29),(-8,27),(14,24),(25,27),(42,28)]),1.37,.49,.04,.018,.195,curl=.29)

def strain(body,side,points,nrm,tendons,flush):
    """Small contraction over the extensor group, pale skin over the
    knuckles where they press. Keep fingertip contact geometry fixed."""
    import base as B
    key=body.shape_key_add(name='BALD_Grip.'+side,from_mix=False)
    key.data.foreach_set('co',(points+.001*nrm*tendons[:,None]).astype('f').ravel())
    m=body.data.materials[0];nt=m.node_tree
    name='BALD_Pads.'+side
    body.data.attributes.new(name,'FLOAT','POINT').data.foreach_set('value',np.clip(flush,0,1).astype('f'))
    clamp=nt.nodes.new('ShaderNodeValue')
    clamp.label=key.name
    fac=assets._math(nt,'MULTIPLY',attr(nt,name),clamp.outputs[0])
    p=hk._principled(m)
    col=p.inputs['Base Color']
    pressure=assets._mix(nt,'MULTIPLY',fac,source(col),(1.095,1.37,1.49))
    feed(nt,col,pressure)
    L=side=='L'
    if B.STATE=='C':
        tr=[(137,.54),(173,.62),(186,.87),(195,.8 if L else .53),
            (203,1 if L else .14),(210,.73 if L else .91),(215,.28 if L else .98),
            (221,.77),(224,1),(229,.53),(236,.21)]
    else:
        take,release,_=B.HOLD['M_BALD',side]
        tr=[(237,.12),(272,.26),(318,.11),(520,.17),(545,.14),
            (take-5,.28),(take,.57),(take+5,.79),(589,.91),(600,.75),(607,.9),
            (617,.94 if L else .61),(623,.99 if L else .33),(631,.81),
            (635,.89),(638,.72 if L else .84),
            (release-2,.36),(release+1,.13),(release+7,.045),(721,.1)]
    for f,g in B.frames():
        key.value=B.at(tr,g)[0]
        key.keyframe_insert('value',frame=f)
        clamp.outputs[0].default_value=B.at(tr,g-.67)[0]
        clamp.outputs[0].keyframe_insert('default_value',frame=f)

def detail(arm,body):
    rig=hk._rig(arm)
    surf=hk._Surface(body);m=body.data
    P=surf.co;normal=surf.nrm
    rng=np.random.default_rng(SEED)
    # A single image, each arm has a separate 360 mm section.
    cloth=Field((-292,-88),(212,632),4.)
    count=len(P)
    main=np.zeros((count,2));inside=main.copy();web=main.copy()
    main_weight=np.zeros(count);palm_weight=main_weight.copy();tip_weight=main_weight.copy()
    mask=np.zeros(count)
    heat=mask.copy();oxide=mask.copy();high=mask.copy()
    sculpt=np.zeros_like(P)
    nails=np.zeros_like(P)
    nailverts=np.array(sorted(set(i for f in m.polygons if f.material_index==2 for i in f.vertices)))
    for i,side in enumerate('LR'):
        H=rig.hand[side];centre=np.array(H['W0'])
        frame=np.array([H['f0'],H['a0'],H['pn0']])
        off=P-centre
        d=off@frame.T*1000.
        x,y,z=d.T
        n=normal@frame.T
        elbow=(np.array(rig.arms[side]['b0'])-centre)@frame.T*1000
        contour,pink,ridge=arm_planes(d,elbow,side)
        mask+=contour
        heat+=pink
        high+=np.maximum(0,ridge)*.25
        region=np.hypot(y,z)
        limb=E(95,56,region)*E(-283,-236,x)*E(205,181,x)
        sel=limb>.001
        dorsal=360*i;palm=dorsal+147
        flexor=gauss(x+108,65)*gauss(y+7,27)*(2.04+.89*np.cos(.15*y-.032*x))
        chords=np.zeros_like(flexor)
        flush=np.zeros_like(flexor)
        fingers=rig.fingers[side]
        jts={k:(np.array([rig.head[b] for b in v]+[rig.tail[v[-1]]])-centre)@frame.T*1000 for k,v in fingers.items()}
        populate(cloth,side,rng,dorsal,palm,jts)
        wt=hk._vgroups(body,fingers['thumb'])
        thumb=np.clip(sum(wt.values()),0,1)
        # Avoid a seam down either edge of the hand.
        back=E(.75,-.66,n[:,2])
        back=np.clip(back+.38*E(.7,1,n[:,1]),0,1)
        oxide+=E(97,51,region)*E(-323,-265,x)*E(-6,-127,x)*(.33+.59*back)
        heat+=limb*(gauss(x-42,27)*gauss(y-25,21)*(.16+.5*(1-back))+
                    .32*gauss(x-68,29)*gauss(y+29,23)*(1-back))
        # Unroll the two flanks onto the back chart. Flat projection
        # alone stretches a freckle into a stripe near either silhouette.
        v=y-elbow[1]*x/elbow[0]
        t=z-elbow[2]*x/elbow[0]
        width=np.maximum(14.,np.hypot(v,t))
        wrap=E(37.,3.,x)*E(-287.,-200.,x)
        arc=y+.53*wrap*v*(1+t/width)
        # Continue around the side of the index to its last joint.
        plane=np.interp(x,(0,48,96,128,150,168),(1,3,3,13,25,39))
        arc+=E(18.,32.,y)*E(32.,83.,x)*.60*(z-plane)
        main[sel]=np.c_[x,dorsal+np.clip(arc,-76.,71.)][sel];inside[sel]=np.c_[x,palm+y][sel]
        main_weight+=limb*back*(1-thumb)
        palm_weight+=limb*(1-back)*(1-thumb)
        # Carpal heads, raised ligaments and the slight hollow at the
        # thumb base. Keep gripping surfaces independent of these offsets.
        def bump(u,v,w,h):return gauss(x-u,w)*gauss(y-v,h)
        radius=3.65*bump(-9,23,14,12)+3.12*bump(-6,-23,11,9)-1.94*bump(15,23,12,7)
        wrist=1.2*gauss(x+30,18)-.5*gauss(x+8,4)
        bellies=(2.7*np.cos(.104*y+.013*x)+1.68*np.sin(.079*y-.019*x))*gauss(x+143,75)
        mask+=(radius+wrist+bellies)*back*limb
        for nm,chain in jts.items():
            bones=fingers[nm]
            tip=chain[-1]
            dorsal_n=np.array(H['dorsal'][nm])@frame.T
            # Nail coordinates and lunula follow the final phalanx.
            along=hk._unit(tip-chain[2])
            across=hk._unit(np.cross(along,dorsal_n))
            nail_top=hk._unit(np.cross(across,along))
            local=(d-tip)@np.stack((along,across,nail_top)).T
            ids=nailverts[np.linalg.norm(d[nailverts]-tip,axis=1)<22]
            fwd,cross,dep=local.T
            def norm(q):
                h=q[ids];return (q-h.min())/(h.max()-h.min()+1.e-6)
            vicinity=np.linalg.norm(d-tip,axis=1)<17
            nails[vicinity]=np.c_[norm(fwd),norm(cross),np.ones(count)][vicinity]
            # Broaden the square shoulders at the root of each nail.
            # Reshape the neighbouring skin with it, leaving the pulp alone.
            wide=1. if nm=='thumb' else .52
            here=E(15.,9.,np.abs(cross))*E(-21.,-13.,fwd)*E(4.,0.,fwd)
            here*=E(-4.,1.,dep)*E(12.,6.,dep)
            foot=gauss(fwd+11.9,3.6)
            belly=gauss(fwd+5.7,5.8)
            lateral=here*cross*wide*(.092+.095*foot)
            proximal=-1.66*wide*here*foot
            arch=here*wide*(.61*belly*gauss(cross,6.1)-.23*foot)
            sculpt+=np.stack((lateral,proximal,arch),1)@np.stack((across,along,nail_top))@frame
            heat+=.27*here*foot
            # The two knuckles stand proud when the finger curls.
            for j,c in enumerate(chain[:-1]):
                if nm=='thumb' and j==0:continue
                dist=(d-c)@along
                guard=E(-.73,.47,n@dorsal_n)*E(19,12,np.linalg.norm(d-c,axis=1))
                amt=[2.04,1.29,1.08][j]
                flush+=guard*gauss(dist,[9.,5.,4.][j])
                if j==0:
                    chords+=.54*guard*gauss(dist,10.)
                if j==2:
                    flush+=.72*gauss(np.linalg.norm(d-tip,axis=1),10.)
                if nm=='thumb':amt*=1.28
                wt=(gauss(dist,[9.,5.6,4.1][j])-.31*gauss(dist+10,5.2))
                mask+=amt*guard*wt
            if nm=='thumb':
                long=hk._unit(tip-chain[0]);across=hk._unit(np.cross(long,dorsal_n))
                a0=(d-chain[0])@long
                b0=(d-chain[0])@across
                yc=np.interp(a0,(chain-chain[0])@long,(chain-chain[0])@across)
                # In the neutral pose the last phalanx sits outside the
                # forearm cylinder. Use bone weights all the way to the nail.
                on_thumb=sel|(thumb>.0001)
                web[on_thumb]=np.c_[a0,b0-yc+palm+88][on_thumb]
                tip_weight+=thumb*E(-.8,.3,n@dorsal_n)*E(19,12,np.abs(b0-yc))
                # Raise the two bony planes adjoining the distal crease
                # and fill the muscle either side of the web, clear of
                # the bearing surface of the pad.
                rise=1.36*gauss(a0-47,14)+.78*gauss(a0-64,6)-.32*gauss(a0-72,3)
                mask+=rise*thumb*limb*E(-.6,.34,n@dorsal_n)
                mask+=1.9*bump(45,32,24,18)*limb*back
                mask-=1.19*bump(72,24,11,10)*limb*back
            else:
                ty=chain[0,1]*np.clip(.6+x*.004,0.,1.)
                cords=gauss(x-54,36)*gauss(y-ty,5.7)*back*limb
                mask+=.83*cords
                chords+=.77*cords
        # The thumb abductor is prominent at the loaded wrist.
        tendon=.92*gauss(y-23+.26*x,5.4)*gauss(x+17,47)*back
        active=(flexor*back+chords+tendon)*limb
        heat+=limb*flush*.28
        high+=limb*(.30*chords+.5*tendon)
        strain(body,side,P,normal,active+.24*ridge,flush*limb)
    complexion(body,heat,oxide,high)
    # Extra relief lives in a permanent additive key. The colour map and
    # low-frequency shape are separate so the fingers remain articulated.
    key=body.shape_key_add(name='BALD_Hand anatomy',from_mix=False)
    key.data.foreach_set('co',(P+.001*(normal*mask[:,None]+sculpt)).astype('f').ravel())
    key.value=1.
    na=m.attributes.new('BALD_nail','FLOAT_VECTOR','POINT')
    na.data.foreach_set('vector',nails.astype('f').ravel())
    keratin(m.materials[2])
    im,link=cloth.apply(m,'Extensors',main,main_weight)
    maps=[(im,link)]
    for title,coord,w in [('Grip lines',inside,palm_weight),('Thumb',web,tip_weight)]:
        att=m.attributes.new('BALD_'+title,'FLOAT_VECTOR','POINT')
        uv=np.c_[np.clip((coord-cloth.lo)/cloth.size,0,1),w]
        att.data.foreach_set('vector',uv.astype('f').ravel())
        maps.append((im,att.name))
    arm_hair(surf,rig,rng)
    return maps

def keratin(mat):
    nt=mat.node_tree;p=hk._principled(mat)
    vec=attr(nt,'BALD_nail','Vector')
    s=nt.nodes.new('ShaderNodeSeparateXYZ');feed(nt,s.inputs[0],vec)
    u,v,w=s.outputs
    def op(m,*a,**kw):return assets._math(nt,m,*a,**kw)
    def mix(mode,*a):return assets._mix(nt,mode,*a)
    def edge(x,q,k=17):return op('MULTIPLY_ADD',x,k,c=-q*k,clamp=True)
    axial=assets._vmath(nt,'MULTIPLY',vec,(2,43,2)).outputs[0]
    ridges=assets._noise(nt,axial,1.,2.6).outputs[0]
    lat=op('SUBTRACT',v,.5)
    bow=op('MULTIPLY',lat,lat)
    tip=op('MULTIPLY_ADD',bow,.71,c=u)
    tip=op('MULTIPLY_ADD',ridges,.054,c=tip)
    half=op('MULTIPLY_ADD',bow,2.5,c=u)
    cc=p.inputs['Base Color']
    nail=mix('MIX',.73,source(cc),rgb('BE806D'))
    nail=mix('MIX',op('MULTIPLY',edge(half,.35,-8),.57),nail,rgb('DCC3AC'))
    nail=mix('MIX',edge(half,.167,-6),nail,rgb('A97158'))
    nail=mix('MIX',op('MULTIPLY',edge(tip,.836),.82),nail,rgb('E5CAAA'))
    nail=mix('MIX',op('MULTIPLY',edge(tip,1.038),.73),nail,rgb('73513C'))
    nail=mix('MULTIPLY',ridges,nail,(.85,.83,.81))
    feed(nt,cc,nail);p.inputs['Subsurface Weight'].default_value=.36
    feed(nt,p.inputs['Roughness'],op('MULTIPLY_ADD',ridges,.23,c=.155))
    p.inputs['Coat Roughness'].default_value=.16
    p.inputs['Coat Weight'].default_value=.31
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.47;b.inputs['Distance'].default_value=.00029
    feed(nt,b.inputs['Height'],ridges);feed(nt,b.inputs['Normal'],source(p.inputs['Normal']))
    feed(nt,p.inputs['Normal'],b.outputs[0])

def arm_hair(surf,rig,rng):
    """A sparse nap at the wrists, short lay on the backs of the hands."""
    c=surf.co[surf.tv].mean(1)
    nm=surf.nrm[surf.tv].mean(1)
    count=0
    groups=[]
    for side in 'LR':
        h=rig.hand[side]
        axis=np.array(h['f0']);palmar=np.array(h['pn0'])
        off=c-np.array(h['W0'])
        d=off@axis
        valid=E(.09,.067,np.linalg.norm(off-np.outer(d,axis),axis=1))*surf.body_tri
        wt=valid*E(-.32,-.258,d)*E(.106,.061,d)*E(.52,-.65,nm@palmar)
        wt*=.24+.76*E(.035,-.055,d)
        P,n,uv,t,bc=surf.sample(wt,ARM_HAIRS,rng)
        n=len(P)
        distances=(P-np.array(h['W0']))@axis
        norm=hk._unit(surf.nrm[surf.tv[t]][:,0]+surf.nrm[surf.tv[t]][:,1]+surf.nrm[surf.tv[t]][:,2])
        forward=hk._unit(axis-norm*(norm@axis)[:,None])
        sidevec=np.cross(forward,norm)
        flank=(P-np.array(h['W0']))@np.array(h['a0'])
        swerve=np.sin(flank*66+distances*34)*.42+rng.normal(0,.43,n)
        direction=hk._unit(forward+sidevec*swerve[:,None])
        length=rng.uniform(.005,.013,n)*(1-.53*E(-.042,.09,distances))
        lift=rng.uniform(.09,.37,n)
        f=np.linspace(0.,1.,5)[None,:,None]
        bend=rng.normal(.0,.15,n)[:,None,None]*sidevec[:,None,:]
        q=f*direction[:,None,:]+f*f*bend
        q+=(f*lift[:,None,None]+.15*np.sin(2.61*f))*norm[:,None,:]
        pts=P[:,None,:]+q*length[:,None,None]
        groups.append((pts,uv,rng.uniform(.69,1.4,n)))
        count+=n
    mat=hk._hair_material('BALD_Arm hair','brown',.135,.47)
    pts,uv,width=[np.concatenate(q,axis=0) for q in zip(*groups)]
    ob=hk._curves_object('BALD_Wrist hair',surf.base,pts,uv,.000035,.000005,mat,width)
    dest=surf.base.users_collection[0]
    if dest not in ob.users_collection:dest.objects.link(ob)
    if bpy.context.scene.collection in ob.users_collection:bpy.context.scene.collection.objects.unlink(ob)
    return count
