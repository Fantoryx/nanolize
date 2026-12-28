"""Salvo and Luca. Re-solve the original skeletons at the end of the table."""
import bpy
import math, random
from math import degrees,atan2,radians as rad,sin,cos
from mathutils import Vector as V,Quaternion,Matrix
import numpy as np
from region_boy_cast import hk
from region_boy_play import transition, ground
import region_boy_grip as fits
import region_bald_act as sal
import base as B
from shot_s8_stage import PASS,val,xyz,at,ease,heading,board,UP,axis,pt,tr,rot,flat,slice_contact,ROLL_KEYS

def lift(f,i,j,k):return ease(f,i,j)-ease(f,j,k)
def relaxed(f,i,j,m,n):return ease(f,i,j)-ease(f,m,n)
def noise(seed):
    # Unevenly spaced, low-amplitude, smooth variations between the poses.
    rng=random.Random(seed)
    knots=[]
    x=-4.
    while x<128:
        knots.append((x,rng.gauss(0,.57)))
        x+=rng.uniform(5.5,13.4)
    return lambda f:val(knots,f)
breath,tilt,flutter=noise(3481),noise(3482),noise(3787)

def smile(f):
    return val([(0,.18),(10,.31),(15,.55),(21,.755),(25,.814),(29,.769),
        (34,.57),(41,.50),(53,.495),(60,.538),(68,.565),(82,.51),(89,.525),
        (96,.608),(101,.58),(106,.618),(113,.66),(118,.657)],f)

def part_lips(f):
    return val([(101.,0.),(102.,.055),(103.,.18),(105.,.53),(107.,.79),
                (110.,.965),(112.,1.),(116.,.978),(118.,.97)],f)

def thumb_base(body,hand):
    # The thenar mound firms up as the thumb opposes the two fingertips.
    # Let the soft-contact field make the flat on the underside of the pad.
    from region_boy_tools import shape
    from region_boy_skin import soft
    rig=hk._rig(body.parent)
    bones=rig.fingers[hand]['thumb']
    joints=np.array([rig.head[b] for b in bones]+[rig.tail[bones[-1]]])*1000.
    p=hk._np_co(body.data)*1000.
    weights=hk._vgroups(body,bones)
    pad=soft(sum(weights.values())/.76)
    tip=np.linalg.norm(p-joints[-1],axis=1)
    delta=p-joints[0]
    n=(joints[-1]-joints[0]);n/=np.linalg.norm(n)
    side=delta-(delta@n)[:,None]*n
    r=np.linalg.norm(side,axis=1)
    width=soft((tip+4.)/26.)*pad*soft((r-1.)/4.)
    cushion=np.exp(-((delta@n-17)/18)**2)
    shift=(1.27+.72*cushion)*width/np.maximum(1.,r)
    # Keep some roundness in the pulp underneath the much flatter nail.
    # Measure along the distal phalanx, so the fold travels with the thumb.
    axis=joints[-1]-joints[-2]
    axis/=np.linalg.norm(axis)
    back=np.array(rig.hand[hand]['dorsal']['thumb'])
    u=(p-joints[-1])@axis
    depth=(p-joints[-1])@back
    pulp=soft((1.-depth)/4.)*np.exp(-((u+4.3)/6.7)**2)*soft(weights[bones[-1]]/.65)
    if hand=='L':
        # The underside of his near palm still carries the board.
        # Protect the pad's flat where it rests on the glazed lip.
        offset=side*(shift*soft((tip-4.)/19.))[:,None]
        k=shape(body,'S8_thumb on rim',.001*offset)
        timing=[(1,.28),(20,.32),(31,.94),(56,1.),(65,.86),(117,.76)]
    else:
        k=shape(body,'S8_thumb opposition',.001*(side*shift[:,None]+pulp[:,None]*(1.65*axis-1.8*back)))
        timing=[(1,0.),(78,0.),(86,.8),(94,1.),(117,1.)]
    for f,v in timing:
        k.value=v
        k.keyframe_insert('value',frame=f)

def finger_pressure(body):
    # Leave room between the index pad and the last middle-finger joint.
    # Compress both sides, transferring the contact as his wrist turns.
    # Coordinates are in the same rest space as the thumb pads, in mm.
    from region_boy_tools import shape
    from region_boy_skin import soft
    digits=hk._rig(body.parent).fingers['R']
    rest=hk._np_co(body.data)*1000.
    def side(name,spot,n):
        d=(rest-spot)/[7.7,9.5,8.6]
        w=hk._vgroups(body,digits[name])
        weight=soft(sum(w.values())/.73)*np.exp(-np.sum(d*d,axis=1))
        return weight[:,None]*n
    start=side('index',[-368.,-250.9,728.5],[.37,-.39,.85])
    start+=side('middle',[-379.7,-234.8,722.4],[-.44,.68,-.60])
    end=side('index',[-368.8,-252.8,728.7],[.76,-.2,.63])
    end+=side('middle',[-377.9,-235.1,720.5],[-.76,.6,-.23])
    a=shape(body,'S8_Pinch sides',.0019*start)
    b=shape(body,'S8_Sides on rise',.00165*end)
    for f in np.arange(81.,106.5,.5):
        weight=val([(82,0.),(83,.30),(84,.66),(85,.79),(87,.80),
                    (89,.89),(90,.97),(91,1.),(93,.73),(97,.73),
                    (99,.68),(101,.48),(103,.17),(104,.055),(105,0.)],f)
        c=ease(f,88.5,93)
        a.value=weight*(1-c)
        b.value=weight*c
        for k in (a,b):
            k.keyframe_insert('value',frame=f)

def smile_fold(body):
    # Cheek mass piles up above each mouth corner.
    for hand in 'LR':thumb_base(body,hand)
    finger_pressure(body)
    from region_boy_tools import shape
    from region_boy_skin import soft
    x,y,z=(hk._np_co(body.data)*1000).T
    def g(cx,cz,sx,sz):
        return np.exp(-((np.abs(x)-cx)/sx)**2-((z-cz)/sz)**2)*soft((-y-77)/30)
    bow=g(21,1146,11.8,11)
    crease=g(26,1151,4,7)
    pad=g(34,1162,16,17)
    carry=g(40,1178,19,10)
    near=soft((x+10)/20)
    dx=np.sign(x)*(1.29*bow+.62*pad)
    # As the corners separate, let the centre of the upper lip lie back
    # against the teeth. Keep the two margins moving together at the seam.
    upper=g(3,1150.5,13.8,5.4)
    edge=g(3,1144.4,10.,4.2)
    dy=.54*bow+.74*crease-1.16*pad-.47*carry+2.47*upper-.35*edge
    dz=(3.18+.65*near)*bow+1.77*pad+.95*carry-1.09*upper+.75*edge
    k=shape(body,'S8_corner and cheek',np.array([dx,dy,dz]).T*.001)
    for f in range(0,119):
        k.value=min(1.,1.21*smile(f-.35))
        k.keyframe_insert('value',frame=f)
    _corners(body)

def _corners(body):
    # Release the closed lip contact as the cheeks lift. Tuck the corners
    # into the cheek, with a soft mound just beyond each commissure.
    from region_boy_tools import shape
    from region_boy_skin import soft
    xyz=hk._np_co(body.data)*1000.
    x,y,z=xyz.T
    jaw=np.empty(xyz.shape,'f')
    body.data.shape_keys.key_blocks['jawOpen'].data.foreach_get('co',jaw.ravel())
    lower=soft((z-jaw[:,2]*1000-9.)/17.)
    a=abs(x)
    u=z-1145.
    front=soft((-y-106.)/18.)
    def pad(cx,width):
        return front*np.exp(-((x-cx)/width)**2-(u/8.)**2)
    end=front*np.exp(-((a-20.)/8.5)**2-(u/10.)**2)
    sides=front*np.exp(-((a-22.2)/11.2)**2-(u/12.)**2)
    tuck=front*np.exp(-((a-24.+.24*u)/3.9)**2-((u-2.)/6.8)**2)
    fold=front*np.exp(-((a-23.6+.45*u)/4.4)**2-((u-2.2)/9.)**2)
    apple=front*np.exp(-((a-30.)/8.8)**2-((u-7.)/10.)**2)
    lip=front*np.exp(-((a-6.)/10.5)**2-(u/6.8)**2)
    # Let the far lip seal against the lateral incisor. The central
    # incisors finish at different heights under the bow.
    far,near=pad(-14.,5.3),pad(15.5,4.8)
    edge=lower*(pad(4.5,5.4)+.35*pad(-6.,3.6))
    bow=(1.-lower)*(-.40*pad(0.,5.)+.14*pad(6.,4.)+.08*pad(-5.,4.))
    bow+=(1.-lower)*(.47*pad(7.,4.)+.34*pad(-5.,3.8)-.11*pad(.4,3.1)-.18*pad(-10.,3.5))
    # Gather the corners into the lifted cheeks as he opens his lips.
    dx=np.sign(x)*(.78*end-2.42*sides-.07*apple)+.58*far
    dy=1.02*tuck+.74*fold-1.51*apple-(.32+.74*lower)*lip
    dy+=.36*pad(22,4)+.13*edge-lower*(1.36*far+.28*near+.26*pad(18.,5.))
    dz=1.1*apple-(.29+.16*u)*end-(.37*lower+.22)*lip
    dz+=.4*pad(24,5)+(3.07*lower-.94)*far+(1.19*lower-.46)*near-.27*edge+bow
    dz+=.18*pad(-19.,4.)-.34*pad(18.,7.)
    # The wet margin of the lower lip follows the uneven incisal edges.
    dz+=lower*(.24*pad(-12.,4.3)+.09*pad(-1.4,3.8)+.19*pad(7.8,3.6)
               -.18*pad(3.,3.4)-.26*pad(13.,4.))

    # As the lips part, spread the tension across the smile instead of
    # pulling both ends up into the cheeks. All distances here are mm.
    # These two sides of the seam are identified by their response to
    # the jaw. Do not separate them at the commissure.
    low=soft((z-1000.*jaw[:,2]-10.)/7.)
    def bell(c,w):
        return np.exp(-(c/w)**2)
    line=soft((-y-108.)/16.)
    lips=line*bell(u,10)
    centre=bell(x,10.)
    cheek=soft((-y-73.)/30.)
    fold=cheek*bell(a-24.8+.29*u+.006*u*u,3.65)*bell(u-5.,9.)
    outside=cheek*bell(a-30,10)*bell(u-11.,14.)
    lift=cheek*bell(a-39.,18)*bell(u-30.,13.)
    pull=bell(a-19,11)*lips
    end=lips*bell(a-21,9.5)
    full=bell(a-9,9.3)*line*bell(u-5,4.4)
    side=lips*bell(a-13.,4.6)
    curl=bell(a-18.,5.1)*line*bell(u-.5,5.)
    bow=bell(a-5.,4.8)*line*bell(u-2.,4.1)
    dx+=np.sign(x)*(1.8*pull-.74*fold-.45*outside+.46*curl)
    dy+=2.49*fold+.12*end-1.12*outside-1.42*lift-.95*full+.54*curl
    dy-=.67*lips*low
    dz+=.75*centre*lips*low-1.49*end-1.29*side*low-.39*bow
    dz+=.77*full+2.20*lift+.84*outside+.32*curl*soft((x+15)/29.)
    # Roll both lips out. A hairline shadow beneath the central
    # incisors lets the lower lip move free, with the corners sealed.
    wet=bell(x,15.)*line*bell(u,7.4)
    arc=(bell(a-7.,5.6)*.75+.53)*wet
    dy-=.56*arc*(1-low)+.52*low*wet
    dz-=1.24*wet*low+1.14*arc*(1.-low)
    dz+=.47*pull*np.tanh(x/9.)
    # The apple rises out of the lower cheek into the eyelid.
    malar=cheek*bell(a-38.,19.)*bell(u-34.,10.)
    hollow=cheek*bell(a-48.,18.)*bell(u-1.,21.)
    corner=cheek*bell(a-24.,3.4)*bell(u-.3,4.5)
    wing=cheek*bell(a-16.,4.)*bell(u-18.,7.)
    dx+=np.sign(x)*(-1.74*hollow+.30*malar+.27*wing)
    dy+=1.25*hollow-.87*malar+.71*corner+1.33*wing
    dz+=1.41*hollow+1.22*malar+.36*wing
    k=shape(body,'S8_Lips part',np.stack([dx,dy,dz],1)*.001)
    for f in range(101,119):
        k.value=part_lips(f)
        k.keyframe_insert('value',frame=f)

def expression(f):
    s=smile(f)
    early=lift(f,14,21,32)
    reply=lift(f,101,107,115)
    lower=val([(14,0),(20,.055),(28,.141),(31,.186),(35,.22),(49,.205),(64,.211),(83,.197),
              (89,.188),(95,.19),(101,.16),(104,0)],f)
    blink=max(lower,val([(30,0),(31,.54),(32,1),(33,.51),(35,0),
                          (94,0),(96,.57),(97,1),(100,1),(101,.42),(103,0)],f))
    # The lower lids follow the small extra lift in the cheeks.
    # The small brow lift leads the cheek contraction, then releases.
    rise=ease(f,101.6,109.7)
    accent=lift(f,102.,106.,113.)
    open_=part_lips(f)
    c=.68*smile(f-.6)+.052*open_
    lid=(s*(.39-.13*ease(f,100,109))+.11*open_)*(1-blink)
    return dict(jawOpen=.175*open_,mouthUpperUpLeft=.125*open_,mouthUpperUpRight=.125*open_,
        mouthSmileLeft=s*.98+.034*early+.045*reply,mouthSmileRight=smile(f-.86)*.965,
        mouthDimpleLeft=.22*s,mouthDimpleRight=.196*s,
        cheekSquintLeft=c+.108*rise,cheekSquintRight=c*.955+.097*rise,
        eyeSquintLeft=lid+.225*rise,eyeSquintRight=lid*.94+.182*rise,blink=blink,
        browOuterUpLeft=.062*reply+.19*rise+.08*accent,
        browOuterUpRight=.054*early+.16*rise+.12*accent,
        browInnerUp=.10*accent+.06*rise,
        cheekPuff=.032*s)

def stepping(f,start,steps):
    x,y,d=start
    for a,b,u,v,w,h in steps:
        if f<=a:break
        if f>=b:
            x,y,d=u,v,w
            continue
        t=(f-a)/(b-a)
        r=ease(t,.09,.91)
        return dict(at=(x+(u-x)*r,y+(v-y)*r,h*lift(t,.015,.46,.98)),
                    dir=90-d+(d-w)*r,heel=13*lift(t,0,.21,.65),toe=4*lift(t,.49,.78,1))
    return dict(at=(x,y,0),dir=90-d,heel=0,toe=0)

def boy_foot(f,s):
    if s=='L':return stepping(f,(-7.55,-1.93,65),[(11,23,-7.413,-1.544,56,.035)])
    return stepping(f,(-7.46,-2.111,90),[(21,32,-7.492,-1.829,93,.038)])

def boy_hold(f,s):
    # Hinge down from the shoulders. Thumb over, four pads cupped below.
    # Each hand occupies a different arc on the west half of the rim.
    m=board(f)
    r=s=='R'
    a=rad((220-149.3 if r else 139-149.3))
    o=axis(m,(cos(a),sin(a),0))
    up=axis(m,UP)
    t=up.cross(o)*(1 if r else -1)
    contact=pt(m)+B.BOARD_R*o
    shape=fits.LATE_R if r else fits.LATE_L
    if r:
        el=xyz([(24,-7.30,-1.993,.956),(43,-7.33,-2.009,.899),(61,-7.335,-1.994,.797),
                (74,-7.323,-1.997,.805)],f)
    else:
        el=xyz([(27,-7.32,-1.361,.913),(37,-7.336,-1.343,.924),(52,-7.37,-1.33,.822),
                (63,-7.36,-1.315,.782),(79,-7.371,-1.326,.811),(92,-7.37,-1.347,.813),
                (116,-7.43,-1.368,.836)],f)
    return fits.grasp(shape,contact,-o,t,up,el)

# The thumb rolls from the lower flank to the middle of the peel.
# Index and middle press in from the flat, the shorter fingers stay free.
PICK=np.array([-65.1089,-17.7923,-45.4732,49.4906,-4.8301,39.4075,
               6.843,19.3457,4.4227,0.1848,30.3115,
               57.2144,61.2509,-3.0516,-15.038,85.0491,29.4785,-3.0168,-5.7995,
               38.0,48.0,21.0,-5.0,34.5,50.0,20.0,-6.5])
HOLD=np.array([-85.5605,-1.8839,-23.6546,30.1059,9.2972,53.5186,
               25.9826,14.4972,20.8181,-5.1743,21.1035,
               51.2144,71.0592,-1.0953,-0.9533,63.1118,53.9229,-3.2447,0.1025,
               36.0,50.0,23.0,2.0,37.0,57.0,29.0,-3.5])
SHOW=np.array([-105.1753,13.039,18.4649,16.3487,37.828,53.0828,
               22.3282,32.3334,33.059,2.1368,-9.9301,
               11.0694,77.2209,0.1108,-5.4276,35.6385,52.3397,-1.4688,-0.8675,
               38.5,46.0,17.0,-4.5,30.0,41.0,15.0,-15.5])
# Additional joint angles halfway through each roll of the wrist.
CURL=np.array([-0.3056,-3.4215,2.3356,3.7395,2.7918,1.8793,
               5.2685,-4.582,-3.4546,-2.5186,1.1414,
               4.3316,-4.604,-0.9425,-1.9701,7.4718,-8.0991,1.2728,4.0357,
               0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0])
OPEN=np.array([-0.6361,-3.0202,0.5438,2.2322,3.4941,0.9742,
               5.3729,-1.7643,0.7715,-1.0743,1.4867,
               1.9031,-0.0425,1.1172,3.4146,2.8614,-0.2316,2.4132,-5.9156,
               0.0,0.0,0.0,0.0,0.0,0.0,0.0,0.0])

def grip_shape(f):
    t=ease(f,86,93)
    u=ease(f,97,112)
    return (PICK*(1-t)+HOLD*(t-u)+SHOW*u
            +4*t*(1-t)*CURL+4*u*(1-u)*OPEN)

def pinch(f):
    m=slice_contact(f)
    along=axis(m,(0,0,1)); inward=axis(m,(-1,0,0)); side=axis(m,(0,-1,0))
    elbow=xyz([(85,-7.081,-1.873,1.045),(87,-7.061,-1.87,1.020),
       (88,-7.074,-1.853,.99),(91,-7.08,-1.86,.881),(93,-7.203,-1.875,.785),
       (96,-7.365,-1.962,.754),(100,-7.359,-1.971,.763),
       (108,-7.287,-1.880,.762),(118,-7.278,-1.884,.754)],f)
    p=grip_shape(f)
    return fits.grasp(p,pt(m,(0,0,-.016)),along,side,inward,elbow)

def reach(f,s,station,az):
    r=s=='R'
    direction=heading(az)
    outside=heading(az+90)*(1 if r else -1)
    rest=dict(at=station+outside*.204+direction*.057+UP*.691,part='wrist',
              fingers=direction*.24-UP,palm=-outside-direction*.16,
              elbow=station+outside*.225-direction*.1+UP*.837),'relaxed'
    # The second palm seats just before the weight comes across at 31.
    t=25 if r else 29
    if f<t:
        close=boy_hold(t,s)
        elbow=close[0]['elbow']
        hand=dict(at=xyz([(9,-7.34,-2.104,.793),(13,-7.229,-2.018,.947),
                (18,-7.121,-1.962,1.023),(23,-7.118,-1.917,1.052)],f) if r else
             xyz([(15,-7.41,-1.61,.738),(21,-7.308,-1.504,.857),(25,-7.244,-1.48,.988),
                (28,-7.208,-1.484,1.006)],f),part='wrist',
                fingers=V((1,.17 if r else -.42,.30 if r else .05)),
                palm=V((-.21,.04 if r else -.07,1)),elbow=station+outside*.29-direction*.08+UP*.818),dict(pose='open',curl=.11,spread=4.7)
        before=transition(rest,hand,ease(f,6 if r else 15,15 if r else 25))
        h,d=transition(before,close,ease(f,18 if r else 24,t))
        # Come up outside the corner of the door, then reach across it.
        if r:
            h['at']+=V((-.012,-.09,.039))*lift(f,5,10.65,18.2)
        else:
            h['at']+=V((-.054,0.,.046))*lift(f,14,20.3,27.8)
            h['at']+=V((-.009,.007,0))*lift(f,26,27.7,29)
        h['at'].z-=.017*lift(f,t-5,t-2,t)
        return h,d
    if not r or f<=73:return boy_hold(f,s)
    if f>=85:return pinch(f)
    start=boy_hold(73,s); end=pinch(85)
    over=dict(at=V((-7.126,-1.814,1.013)),part='wrist',fingers=V((1,.52,-.33)),
        palm=V((-.41,.42,-1.)),elbow=V((-7.31,-2.014,.820))),dict(pose='relaxed',curl=.19)
    h,d=transition(transition(start,over,ease(f,73.8,81)),end,ease(f,79,85))
    # Slip the fingers off the underside before turning the palm down.
    # Ease to a brief reach above the cheek, then close the last centimetre.
    h['at']=xyz([(73,*start[0]['at']),(74,-7.221,-1.820,.841),
       (75,-7.230,-1.861,.849),(77,-7.197,-1.891,.939),
       (79,-7.122,-1.814,1.013),(81,-7.057,-1.687,1.022),
       (83,-7.021,-1.563,.981),(84,-7.011,-1.531,.947),
       (85,*end[0]['at']),(86,*end[0]['at'])],f)
    # Open the thumb as it passes the thick edge, before opposing it
    # to the two pads on the flat at 85.
    if f>80:
        spread=relaxed(f,80,84,84.32,85)
        d['thumb']=(np.array(d['thumb'])+spread*np.array([-8.,0.,0.,-3.5,-5.])).tolist()
    return h,d

def boy_goals(f,inv):
    # Hip centre, compass, forward bends, side, twist, load.
    x,y,az,b,l,side,t,d=at([
      (0,-7.506,-2.028,70,2,2,1,-4,-.009),
      (11,-7.493,-2.031,74,3,3,-1,-7,-.019),
      (16,-7.479,-1.932,76,4,4,-1,-8,-.023),
      (21,-7.453,-1.793,78,6,6,0,-8,-.017),
      (26,-7.441,-1.714,79,8,7,1,-8,-.024),
      (31,-7.442,-1.680,80,7,7,1,-7,-.019),
      (38,-7.459,-1.673,76,6,6,-2,-4,-.036),
      (44,-7.468,-1.675,74,5,5,-3,-3,-.038),
      (55,-7.477,-1.667,72,5,5,-3,-2,-.043),
      (63,-7.474,-1.657,73,7,6,-2,-3,-.054),
      (70,-7.48,-1.669,75,6,5,-2,-2,-.043),
      (77,-7.479,-1.688,76,6,6,1,0,-.035),
      (85,-7.452,-1.698,77,10,9,2,8,-.033),
      (88,-7.45,-1.702,78,10,9,1,9,-.032),
      (94,-7.475,-1.718,79,4,4,0,4,-.023),
      (99,-7.481,-1.731,79,3,4,0,3,-.02),
      (104,-7.487,-1.738,78,2,3,-1,2,-.013),
      (112,-7.491,-1.75,76,1,2,-1,3,-.009),
      (119,-7.49,-1.757,75,1,2,-2,3,-.011)],f)
    v=relaxed(f,12,23,74,85)
    b-=2.2*v
    l-=3*v
    d+=.021*v
    x-=.023*relaxed(f,27,39,75,86)
    approach=relaxed(f,76,84,88,93)
    y+=.031*approach
    t+=4*approach
    station=V((x,y,0)); pos=inv@station
    l+=.39*breath(f)
    yaw,pitch,roll=at([
        (0,80,6,-3),(11,87,6,-3),(16,90,5,-4),
        (20,87,-5,-2),(24,82,-10,-1),(31,81,-12,-2),
        (36,80,-15,-2),(45,79,-20,-2),(58,77,-26,-2),(66,78,-30,-3.6),
        (76,78,-30,-4),(86,75,-29,1),(90,76,-26,1),
        (94,77,-14,2),(99,74,-12,1),(102,66,-10,0),
        (107,44,-1,-3),(113,40,2,-5),(118,39,3,-5)],f)
    roll+=tilt(f)*.54
    eyes=station+UP*1.15+heading(yaw)*.16
    old=xyz([(10,-5.824,-2.427,1.56),(20,-6.28,-2.32,1.49)],f)
    pear=pt(board(f)).lerp(pt(flat(f)),ease(f,50,71))
    # Follow the near rim at the hand-off, then look into the platter.
    pear.y+=.114*relaxed(f,15,22,34,63)
    pear.z-=.028*relaxed(f,17,22,41,52)
    target=old.lerp(pear,ease(f,16,21))
    target+=(target-eyes)*(.34*relaxed(f,20,32,85,94))
    target=target.lerp(eyes+heading(76)*.59-UP*.382,ease(f,86,95))
    target=target.lerp(eyes+heading(46)*2.34+UP*.379,ease(f,100.45,104.8))
    v=dict(hips=(pos.x,-pos.y,d),turn=55-az,bow=b,lean=l,side=side,twist=t,
       head=(az-t-yaw,pitch+b+l,roll),look_head=0,look=target,face=expression(f))
    for s in 'LR':
        v['foot_'+s]=boy_foot(f,s)
        v['hand_'+s],v['fingers_'+s]=reach(f,s,station,az)
    # Ease the elbow down just enough to stay below the shoulder as
    # his fingertips settle. Only the IK pole moves, not the target.
    if 79<f<91:
        v['hand_R']['elbow'].z-=val([(79,0.),(81,.016),(83.4,.061),
                                     (85,.049),(87.6,.031),(89,.008),(91,0.)],f)
    return v

def older_feet(f,s,orig):
    if f<=1:return orig
    if s=='L':return stepping(f,(-5.553,-2.657,-11),[
        (9,21,-6.411,-2.464,-56,.086),(27,37,-6.706,-2.452,-44,.046),
        (60,74,-6.03,-2.75,-32,.062),(75,89,-5.704,-2.73,-23,.059)])
    q=stepping(f,(-5.1954,-2.6112,-16),[
        (1,10,-5.715,-2.344,-35,.063),(18,29,-6.256,-2.312,-31,.067),
        (46,60,-5.82,-2.399,-52,.061),(68,81,-5.49,-2.52,-30,.043)])
    if f<6:
        x,y,z=q['at']
        q['at']=(x,y,z+.0371*(1.-ease(f,1,6)))
    return q

def old_goals(f,inv):
    g=604+f
    v=sal.goals(g)
    v['face']=dict(smile_closed=.355+.161*lift(f,2,16,31),squint=.23,
        blink=.18*relaxed(f,17,24,50,59),mouthDimpleRight=.064)
    if f<=1:return v
    x,y,az,b,l,side,t,d=at([
        (1,-5.4257,-2.5865,9.2916,3,3.551,1,0,-.0542),
        (4,-5.479,-2.558,2,3,4,1,-1,-.046),
        (8,-5.657,-2.498,-6,3,4,2,-1,-.04),
        (12,-5.865,-2.44,-13,4,5,2,-1,-.047),
        (18,-6.144,-2.392,-20,5,6,1,1,-.055),
        (23,-6.342,-2.354,-29,7,7,-2,4,-.069),
        (28,-6.43,-2.337,-36,9,8,-1,5,-.069),
        (34,-6.478,-2.344,-38,11,9,0,5,-.068),
        (41,-6.514,-2.348,-39,12,9,1,4,-.076),
        (46,-6.511,-2.351,-40,12,9,1,3,-.083),
        (53,-6.423,-2.397,-42,8,7,2,4,-.064),
        (62,-6.222,-2.46,-39,4,4,0,3,-.053),
        (75,-5.88,-2.613,-36,2,3,-2,4,-.038),
        (84,-5.681,-2.621,-27,2,2,-1,3,-.021),
        (119,-5.633,-2.588,-21,2,3,0,2,-.019)],f)
    x+=val([(9,0),(21,.078),(29,.085),(44,.021),(47,.018),(62,.12),(78,.053)],f)
    y+=.028*relaxed(f,25,41,49,67)
    base=V((x,y,0)); p=inv@base
    a,pitch,roll=at([(1,-56.115,-13.61,.929),(7,-66,-15,3),(14,-69,-18,3.3),
        (19,-67,-21,2),(23,-53,-31,1),(29,-43,-36,.5),(40,-38,-38,1),
        (50,-37,-39,2),(61,-41,-24,2),(71,-52,-17,2)],f)
    child=xyz([(8,-7.357,-2.03,1.181),(23,-7.27,-1.731,1.177),(45,-7.314,-1.665,1.176)],f)
    dest=child.lerp(pt(board(f)),relaxed(f,18,21,49,60))
    dest=V(v['look']).lerp(dest,ease(f,1,6))
    v.update(hips=(p.x,-p.y,d),turn=-az,bow=b,lean=l,side=side,twist=t,
             head=(az-t-a,pitch+b+l,roll),look=dest)
    for s in 'LR':
        v['foot_'+s]=older_feet(f,s,v['foot_'+s])
        # Preserve the track through the foot-to-rim change. Slip the
        # disc in the giving palm as the other hand takes its weight.
        L=s=='L'
        expire=41 if L else 45
        k=min(f,expire+.5)
        g0=k+604
        ref=sal.goals(g0)
        old=ref['hand_'+s]
        off=at([(1,0),(12,0),(19,2 if L else -2),(26,1 if L else -4),(42,3 if L else -2)],k)[0]
        turn=B.at(B.BOARD_PATH,g0)[3]+55-360
        azref=val([(1,41.8743),(7,75),(13,100),(19,113),(25,117),
                (33,118),(42,121),(48,124)],k) if L else turn-5*ease(k,13,25)
        change=board(k)@rot('Z',azref+off-val([(u,row[3]) for u,*row in PASS],k))@B.board(g0).inverted()
        w=change@V(old['at'])
        R=change.to_3x3()
        elbow=xyz([(1,*sal.goals(605)['hand_'+s]['elbow']),
            (9,-6.018,-2.50,1.17),(19,-6.594,-2.29,1.18),
            (27,-6.758,-2.268,1.108),(46,-6.844,-2.23,1.05)],
            f) if L else xyz([(1,*sal.goals(605)['hand_'+s]['elbow']),
            (9,-5.45,-2.394,1.07),(19,-5.961,-2.035,1.1),
            (27,-6.12,-1.985,1.052),(46,-6.184,-1.99,1.016)],f)
        h=dict(at=w,part='wrist',palm=R@V(old['palm']),fingers=R@V(old['fingers']),elbow=elbow)
        hand=h,ref['fingers_'+s]
        if f>expire:
            # Let the fingers slide clear and show the emptied palm for a beat.
            k=f-expire
            h['at']+=V((.06,-.097 if L else .014,-.042))*ease(k,0,5)
            part=dict(at=base+(V((-.390,.242,1.016)) if L else V((.048,.48,.978))),
                palm=V((.56,.56,.82)) if L else V((-.19,-.01,1)),part='wrist',
                fingers=V((-.67,.695,-.22)) if L else V((-.67,.66,-.12)),
                elbow=base+(V((-.325,.02,1.049)) if L else V((.247,.059,1.071)))),sal.empty_palm(g,L)
            free=sal.rest(g,s,base,az)
            freehand=dict(at=free[0],palm=free[1]@UP,part='wrist',fingers=free[1]@V((1,0,0)),
                elbow=base+heading(az-90)*(.33 if L else -.33)+UP*1.132),free[2]
            hand=transition(transition(hand,part,ease(k,.75,11)),freehand,ease(k,13 if L else 11,29 if L else 27))
        h,joints=hand
        h['swivel']=old.get('swivel',0)*(1-ease(f,1,13))
        v['hand_'+s]=h;v['fingers_'+s]=joints
    return v

def roll_forearm(pose,a,R):
    # Spread the turn from ulna to radius and into the palm. Keep the
    # small rest kink between the two bones in the contact calculation.
    rig=pose.rig
    lower,outer=a['lower'],a['lower_tw']
    fore=a['c0']-a['b0']
    ax=fore.normalized()
    before=pose.delta(lower)
    arm=before@fore
    align=(R@fore).rotation_difference(arm).to_matrix()@R
    offset=(before.transposed()@align).to_quaternion()
    theta=2*atan2(ax.dot(V((offset.x,offset.y,offset.z))),offset.w)
    theta=(theta+math.pi)%(2*math.pi)-math.pi
    first=before@Quaternion(ax,.265*theta).to_matrix()
    second=before@Quaternion(ax,.812*theta).to_matrix()
    link=rig.head[outer]-rig.head[lower]
    actual=first@link+second@(fore-link)
    settle=actual.rotation_difference(arm).to_matrix()
    for bone,M in [(lower,settle@first),(outer,settle@second),(a['hand'],R)]:
        pose.orient(bone,M@rig.rest3[bone])

def bake(arm,boy,debug=False):
    hk.clear_goals(arm)
    r=hk._rig(arm)
    G=hk._goals(arm)
    mw=arm.matrix_world.copy()
    inv=mw.inverted()
    sched=sorted(list(range(118))+([f+.5 for f in range(20,47)]+[f+.5 for f in range(72,109)]+ROLL_KEYS if boy else [f+.5 for f in range(53)]))
    metrics={}
    for f in sched:
        goals=boy_goals(f,inv) if boy else old_goals(f,inv)
        hk.key(arm,f,ease='linear',**goals)
    with hk._Quiet():
      for n,f in enumerate(sched):
        pose,shp,info=hk._solve(arm,r,G,f,24)
        if boy:
            for k in shp:
                if k.startswith('eyeLook'):shp[k]*=1.-shp.get('eyeBlinkLeft',0.)**2
            ground(pose,r,G,n,inv)
        values={}
        for s in 'LR':
            h=G['ch']['hand_'+s][n][1]
            a=r.arms[s]
            wrist=a['hand']
            target=inv@V(h['at'])
            if boy:
                R=pose.delta(wrist)
                guide=inv@h['elbow']-pose.pos(a['upper'])
                guess=target.copy()
                roll_forearm(pose,a,R)
                for i in range(10):
                    residual=target-pose.pos(wrist)
                    if residual.length<.000008:break
                    guess+=residual
                    hk._arm_apply(pose,s,guess,R,guide)
                    roll_forearm(pose,a,R)
            else:sal.arm_ik(pose,s,h,inv)
            A,E,W=[mw@pose.pos(a[k]) for k in ('upper','lower','hand')]
            F=(mw.to_3x3()@pose.delta(wrist))@r.hand[s]['f0']
            ang=degrees((W-E).angle(F))
            values[s]=dict(shoulder=A,elbow=E,wrist=W,angle=ang,miss=(target-pose.pos(wrist)).length*1e3)
        values['E']=mw@((pose.pos(r.eyes[0])+pose.pos(r.eyes[1]))*.5)
        values['F']=mw.to_3x3()@pose.delta(r.neck[-1])@V((0,-1,0))
        if boy:values['lip']=mw@pose.point(r.neck[-1],V((.0,-.138,1.146)))
        metrics[f]=values
        hk._write(arm,r,G,pose,shp,f,hk.FACE_UNITS)
        if not boy:sal.key_radius(arm,f,pose,G['lastq'])
        G['baked'][f]=info
    B.linear(arm)
    for s in 'LR':
        if boy:
            ranges=[(29,116)] if s=='L' else [(25,73),(85,116)]
        else:ranges=[(1,41 if s=='L' else 45)]
        for a,b in ranges:
            peak=max((q[s]['miss'],f) for f,q in metrics.items() if a<=f<=b)
            print('S8 grip',arm.name,s,a,b,'max wrist miss %.4f mm at %s'%peak,flush=True)
    if debug:
        def pretty(x):return ' '.join('%6.3f'%a for a in x)
        for f,m in metrics.items():
            if int(f)!=f:continue
            F=m['F']
            print('Act',arm.name,f,pretty(m['E']),round(degrees(atan2(F.x,F.y))),round(degrees(math.asin(F.z))),pretty(m.get('lip',[])),
                  *['%s %4.1f %3.0f  '%(s,m[s]['miss'],m[s]['angle'])+'  '.join(pretty(m[s][k]) for k in ['shoulder','elbow','wrist']) for s in 'RL'])
    return metrics
