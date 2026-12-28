"""Weight against a feather | stage, mechanics and choreography • 24 fps, Blender 4.5.

import base as B. B.SHOT is already known inside a region's build().
All physical animation takes STORY SECONDS since frame 1. T(film) accepts
a fractional global film frame. story(sid, local) and now(local) do the
same conversion from shot-local frames.
"""
import math, sys, os, bisect, functools
from math import sqrt, sin, cos, atan2, radians as rad, pi
import bpy
from mathutils import Vector as V, Matrix, Quaternion as Q

FPS=24
MASTER=(3840,2160)
SAFE=(3840,1920)
TRIM=(MASTER[1]-SAFE[1])//2
GATE=36.
CROP_NDC=(0,TRIM/MASTER[1],1,1-TRIM/MASTER[1])

LENGTHS={'S1':50,'S2':60,'S3':155,'S4':33,'S5':134,'S6':220,'S7':68}
START={'S1':1,'S2':51,'S3':111,'S4':266,'S5':299,'S6':433,'S7':653}
SHOTS={s:(f,f+LENGTHS[s]-1) for s,f in START.items()}
def _request():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--shot' in args:
        return args[args.index('--shot')+1].upper()
    return 'S3'
SHOT=_request()
N=LENGTHS[SHOT]
def film(sid,f): return START[sid]+f-1
def sat(x): return min(1.,max(0.,x))
def smooth(x):
    a=sat(x)
    return a*a*(3-2*a)
def ramp(t,a,b): return smooth((t-a)/(b-a))
def mix(x,y,w): return x+(y-x)*w
def _ease_integral(x,a,b):
    if x<=a: return 0.
    if x>=b: return x-(a+b)*.5
    u=(x-a)/(b-a)
    return (b-a)*u**3*(1-.5*u)

# Film clock. The two shots overlap by design. Integrate the speed,
# never remap the position of a single actor or effect.
SLOW=5.5
T5=298/FPS
HIT=425
INSERT=457
PICKUP=554
GROUND=641
REPLAY=(INSERT,HIT)
SMASH=T5+(HIT-START['S5'])/(FPS*SLOW)
RAMPS=((.15,490,530),(.30,554,618),(.50,609,619))
def _t6(f):
    return SMASH+(.05*(f-INSERT)+sum(delta*_ease_integral(f,l,r)
                       for delta,l,r in RAMPS))/FPS
SAVE=_t6(PICKUP)
LAND=_t6(GROUND)
def story(sid,f):
    g=film(sid,f)
    if sid=='S5':return T5+(g-299)/(FPS*SLOW)
    if sid in ('S6','S7'):return _t6(g)
    return (g-1)/FPS
def T(f):
    if f<299:return (f-1)/FPS
    if f<433:return T5+(f-299)/(FPS*SLOW)
    return _t6(f)
def speed(sid,f):
    if sid=='S5':return 1/SLOW
    if sid!='S6':return 1.
    return .05+sum(d*ramp(film(sid,f),l,r) for d,l,r in RAMPS)
def now(f):return story(SHOT,f)
def frames(step=1):
    """Yield local frame, story seconds with shutter handles."""
    for f in range(0,N+1,step):yield f,now(f)
    yield N+1,now(N+1)
def local(sid,t):
    if sid=='S5':return 1+(t-T5)*FPS*SLOW
    if sid not in ('S6','S7'):return t*FPS+2-START[sid]
    lo,hi=390.,800.
    for _ in range(42):
        m=.5*(lo+hi)
        if _t6(m)<t:lo=m
        else:hi=m
    return round((lo+hi)*.5-START[sid]+1,9)
def replay_frame(t):return 432+local('S6',t)

# Model space in metres, origin on varnish under the lowest point of the net.
FLOOR_Z=0.
XW=14.3
BACK=-16.
FAR=13.
PIERS=(-8.7,-2.9,2.9,8.7)
PIER_Y=10.                  # court face, depth 0.86
PIER_W=1.2
PIER_D=.86
PIER_TOP=3.06
HEADER=(0.,10.4,9.16)
HEADER_SIZE=(28.60,1.,1.)
FORK_Z=2.5
FORK_TOP=8.72               # pairs meet at X midway between stems
GALLERY=(11.35,3.2,4.6)    # front y, bottom & top z
PLINTH_Y=9.83
PLINTH=(1.60,1.20,.50)     # front y 9.83
DOOR=(0.,12.6,0.)          # centre of threshold
DOOR_SIZE=(3.,.10,2.7)
BANNER=(0.,9.70,7.85)      # rod centre
BANNER_W=2.
BANNER_TIP=3.4
EMBLEM='split tulip with three ascending feathers'
BANNER_MARKS='⋮  E   /  ∙  S'  # broken strokes only
BAY_NUMBER='04'
BLEACHERS=((-7.88,-3.72),(3.72,7.88))
ROWS=tuple((10.61+.49*i,.4+.445*i) for i in range(5))
STAIR_X=-4.08
STAIR_W=.66
ROW_DEPTH=.45
LOCKER_SIZE=(1.,.54,1.80)
RECESS_X=-7.18
LOCKER=(-7.705,12.35,0.)   # omit last 2 tiers for X < -7.18
CRATES=(2.89,9.34,0.)
BOX_P1=(-2.53,9.98,1.54)
BOX_SIZE=(.30,.226,.35)
BAY_STENCIL=(PIERS[2],PIER_Y-.003,2.60)
OPAL_SIZE=(.095,.255,.158)
WALL_LIGHTS=((-14.15,3.76,1.15),(-14.15,-1.96,1.687),
             (14.15,4.14,1.933),(14.15,9.71,1.819))
# Clear centre bay to accommodate the physically solved lift.
ROOF_Z=11.35
HIGH_Z=13.35
HIGH_Y=(-3.65,3.46)
SKYLIGHT=(2.22,13.02,3.55,10.75)  # xmin,xmax,ymin,ymax
GRID=(9,6)
PANE=1.20
SUN_TO=(.752,.632,1.)      # divide by length for unit direction TOWARD sun
SUN_ANGLE=.60              # apparent diameter degrees
# Transmission at pane centres in order of increasing Y, then X.
# Clear panes group around the two head marks, the net and lunge patches.
PANES=((.12,.08,.12,.09,.10,.32,.15,.13,.04),
       (.58,.95,.92,.14,.65,.79,.09,.12,.12),
       (.11,.92,.97,.38,.78,.88,.69,.84,.16),
       (.24,.68,.96,.13,.59,.95,.56,.98,.8),
       (.04,.18,.06,.13,.21,.25,.16,.69,.42),
       (.05,.04,.11,.16,.15,.08,.07,.06,.15))
def roof_hit(p):
    return tuple(p[i]+SUN_TO[i]*(ROOF_Z-p[2]) for i in (0,1))

COURT=(6.70,3.05)          # outer half extents
SINGLES=2.59
SHORT=1.98
LONG=5.94
STRIPE=.040
PAINT_X=((1.98,2.02),(5.90,5.94),(6.66,6.70))  # mirror in X
PAINT_Y=((2.55,2.59),(3.01,3.05))
GREEN=(-7.36,7.36,-3.35,4.05)
ARC=(-5.18,-.80,4.46,.050) # cx,cy,r,width, clip to green in RED half
BOARD=.095
POST_Y=3.05
NET_H=1.55
SAG=.425
BAND=.080
MESH_DROP=.760
MESH_PITCH=.019
def net_z(y):
    a=11.014
    return NET_H-SAG+SAG*(math.cosh(y/a)-1)/(math.cosh(POST_Y/a)-1)

# Shared neutral cut sheet. +X out of face, +Y own left, Z up.
# Dimensions in XYZ order.
RED,TEAL='RED','TEAL'
ACTORS=(RED,TEAL)
HEIGHT={RED:2.05,TEAL:1.85}
MASS={RED:200,TEAL:70}
HEAD_SIZE={RED:(.30,.34,.26),TEAL:(.26,.22,.22)}
CHEST_SIZE={RED:(.36,.54,.40),TEAL:(.24,.42,.30)}
PELVIS_SIZE={RED:(.236,.36,.18),TEAL:(.192,.28,.14)}
BOOT_SIZE={RED:(.33,.14,.12),TEAL:(.30,.12,.11)}
HIP={RED:.162,TEAL:.127}   # half separation
ANKLE={RED:.115,TEAL:.10}
THIGH={RED:.42,TEAL:.42}
SHIN={RED:.42,TEAL:.40}
UPPER={RED:.32,TEAL:.30}
FORE={RED:.34,TEAL:.30}
PALM={RED:.080,TEAL:.073}  # wrist centre to grip, or to free tool centre
CHEST_Z={RED:.45,TEAL:.421} # relative to pelvis in extended pose
SHOULDER={RED:(0,.414,.077),TEAL:(0,.266,.052)} # relative to chest, left
NECK={RED:(0.,0.,.265),TEAL:(0.,0.,.151)}         # turntable centre
HEAD={RED:(.025,0.,.515),TEAL:(.050,0.,.399)}    # head centre wrt chest
HEAD_PIVOT=(-.024,0,-.055)  # pitch hinge relative to HEAD
ANKLE_BACK=.031
PACK_SIZE=(.18,.40,.42)
LEAF_SIZE=(.042,.258,.371)
LEAF_TRAVEL=.061
BACKPACK=(-.27,0,.018)
EXHAUST=(-.365,.106,.145)   # lip on rear of pack wrt chest
SPARK=(.081,.228,.233)      # collar terminal
RACKET_HAND={RED:'R',TEAL:'L'}
FREE_HAND={RED:'L',TEAL:'R'}
PALETTE={RED:('B8232A','7E161C','D8CDB0','2A2C2E','FF8A3C'),
         TEAL:('2FA08C','1F5F6E','CFC6A8','3A3D40','4FE0C0')}
RACKET_LEN=.675
HOOP=(.23,.29)
HANDLE=.160
GRIP_R=.0146
BUTT=.054                   # grip pivot 54 mm up a 160 mm handle
BED=RACKET_LEN-BUTT-HOOP[1]/2
DENT=.007
FLEX=.005
SHUTTLE_LEN=.085
SKIRT_R=.0325
CORK_R=.013
CORK_H=.025
TIES=(.011,.021)            # up from the leather shoulder
FEATHERS=16
COM=.0314                   # mass centre measured back from cork nose
JAW_CLOSED=.0305
JAW_TRAVEL=.014
PINCH=.048                  # height in shuttle axes where jaws touch
BIRD_MASS=.005
G=9.81
VT=6.8
RELEASE=144
# Global frame of the principal view, hitter, stroke, shuttle mass centre.
STROKES=(
 (147,TEAL,'serve',(2.735,1.030,1.062)),
 (179,RED,'drive',(-2.814,-.925,1.41)),
 (205,TEAL,'drive',(2.221,.435,1.69)),
 (229,RED,'push',(-2.39,-.43,1.659)),
 (253,TEAL,'lift',(2.005,.29,1.33)),
 (HIT,RED,'smash',(-1.535,-.783,2.9424)),
 (PICKUP,TEAL,'save',(1.026,-.055,.132)))
DROP=(-3.70,-2.32,.031252)
CONTACT_TIMES=tuple(T(s[0]) for s in STROKES)
CONTACTS={f:p for f,_,_,p in STROKES}
CONTACTS[INSERT]=CONTACTS[HIT]
TOFF=343
# Touchdown is in the replay only. Index in S6, on the original film clock.
TOUCHDOWN=506
JUMP2=590
TOUCH2=616
SPLIT=517
BRAKE=547
SLIDE_END=563
VENT=414
WISP=664
SALUTE=(0.,-.299,2.307)  # rim tangent at f703
DUST_EVENTS=((246,TEAL,'L'),(340,RED,'L'),(343,RED,'R'),
             (TOUCHDOWN,RED,'R'),(SPLIT,TEAL,'R'),(SPLIT,TEAL,'L'),
             (BRAKE,TEAL,'L'),(JUMP2,RED,'R'),(TOUCH2,RED,'L'))
X,Y,Z=map(V,((1,0,0),(0,1,0),(0,0,1)))
def unit(v,alt=Z): return v.normalized() if v.length_squared>1e-12 else alt.copy()
def orient(x,y,z):
    return Matrix((x,y,z)).transposed().to_quaternion()
def basis(z,x):
    """Make a frame with given z direction and projected x direction."""
    z=unit(V(z)); y=unit(z.cross(V(x)),Y)
    return orient(y.cross(z),y,z)
def rot(yaw=0,pitch=0,roll=0):
    return Q(Z,rad(yaw)) @ Q(Y,rad(pitch)) @ Q(X,rad(roll))
def pchip(table,t):
    """Monotone Hermite interpolation of columns following first coordinate."""
    if t<=table[0][0]: return table[0][1:]
    if t>=table[-1][0]: return table[-1][1:]
    i=bisect.bisect_right(table,(t,math.inf))-1
    a,b=table[i:i+2]
    h=b[0]-a[0]; u=(t-a[0])/h
    def slope(k,j):
        if k==0 or k==len(table)-1:return 0.
        aa,bb,cc=table[k-1:k+2]
        d1=bb[0]-aa[0]; d2=cc[0]-bb[0]
        l=(bb[j]-aa[j])/d1; r=(cc[j]-bb[j])/d2
        if l*r<=0:return 0.
        return 3*(d1+d2)/((2*d2+d1)/l+(2*d1+d2)/r)
    return tuple(mix(a[j],b[j],smooth(u)) + h*u*(1-u)*((1-u)*slope(i,j)-u*slope(i+1,j))
                 for j in range(1,len(a)))
def track(table,t):
    return pchip(_seconds(table),t)
@functools.lru_cache(None)
def _seconds(table):
    return sorted((T(r[0]),*r[1:]) for r in table)
def curve(t,*pairs):
    return track(pairs,t)[0]

# Quadratic-drag shooting in the vertical plane through each pair of contacts.
# Midpoint solve followed by 2 kHz integration. No sampling by film FPS here.
def _integrate(v,w,duration,n,points=None):
    h=duration/n; k=G/(VT*VT)
    x=z=0.
    for j in range(n):
        if points is not None:points.append((x,z,v,w))
        a=k*math.hypot(v,w)
        vm=v-h*.5*a*v; wm=w-h*.5*(a*w+G)
        x+=h*vm; z+=h*wm
        b=k*math.hypot(vm,wm)
        v-=h*b*vm; w-=h*(b*wm+G)
    if points is not None:points.append((x,z,v,w))
    return x,z
def _arc(p,q,dt):
    delta=q-p
    x=math.hypot(delta.x,delta.y); z=delta.z
    v=x/dt*2; w=z/dt+G*dt
    for n in (300,math.ceil(dt*2000)):
        for _ in range(12):
            u,s=_integrate(v,w,dt,n)
            if math.hypot(x-u,z-s)<1.e-10:break
            a,b=_integrate(v+.001,w,dt,n)
            c,d=_integrate(v,w+.001,dt,n)
            a,b,c,d=a-u,b-s,c-u,d-s
            j=a*d-b*c
            v+=.001*((x-u)*d-(z-s)*c)/j
            w+=.001*((z-s)*a-(x-u)*b)/j
    points=[]
    _integrate(v,w,dt,n,points)
    axis=unit(V((delta.x,delta.y,0)))
    def sample(t):
        f=sat(t/dt)*n; i=min(int(f),n-1)
        xx,zz,vv,ww=[mix(a,b,f-i) for a,b in zip(points[i],points[i+1])]
        return p+axis*xx+Z*zz,axis*vv+Z*ww
    return sample
def _solve():
    pt=[V(r[3]) for r in STROKES]+[V(DROP)]
    times=CONTACT_TIMES+(LAND,)
    return [_arc(pt[i],pt[i+1],times[i+1]-times[i]) for i in range(len(STROKES))]
_ARCS=_solve()
def flight(i,t):
    """(mass centre, velocity) of arc i, zero-based, at absolute story time t."""
    return _ARCS[i](t-CONTACT_TIMES[i])

# Right clamp pinches the last 6mm of the skirt. Drop with measured downward
# feed over the last three service frames, gravity and drag take it to the bed.
_FEED=1.32
def _fall(t):
    dt=max(0.,t-T(RELEASE))
    a=math.atanh(_FEED/VT)
    b=a+dt*G/VT
    return VT*VT/G*math.log(math.cosh(b)/math.cosh(a)), -VT*math.tanh(b)
_FEED_H=STROKES[0][3][2]+_fall(T(147))[0]
_PRESENT=((1,2.901,1.17,1.29,0,-5),(73,2.920,1.18,1.30,0,-5),
          (77,2.872,1.187,1.417,0,-7),(84,2.791,1.201,1.690,-10,10),
          (88,2.779,1.21,1.68,-11,11),(101,2.77,1.216,1.681,-10,10),
          (105,2.788,1.185,1.624,-9,9),(110,2.74,1.057,1.403,0,4),
          (132,2.736,1.034,1.4,0,3),(140,2.735,1.03,1.379,0,1),
          (143,2.735,1.03,_FEED_H+.051,0,0),(144,2.735,1.03,_FEED_H,0,0),
          (145,2.735,1.03,_FEED_H-.059,0,0))
def held(t):
    if t<T(RELEASE):
        x,y,z,p,r=track(_PRESENT,t)
        hold=ramp(t,T(82),T(88))*(1-ramp(t,T(99),T(104)))
        z+=.0012*hold*sin(39*t)
        # Roll the offered skirt toward camera, easing back to the serve axis.
        show=ramp(t,T(74),T(84))*(1-ramp(t,T(100),T(111)))
        return V((x,y,z)),rot(-13*show,p+12*show,r+17*show)
    d,_=_fall(t)
    return V((2.735,1.03,_FEED_H-d)),Q()
def incoming(i):
    if i==0:return Z.copy()
    return -unit(flight(i-1,CONTACT_TIMES[i])[1])
def shuttle(t):
    """Return mass centre and world quaternion. Local +Z from cork to feathers.
    Turn at the COM. Parallel transport transverse axis within each flight."""
    if t<T(147): return held(t)
    if t>=LAND:return _rest(t)
    i=bisect.bisect_right(CONTACT_TIMES,t)-1
    p,v=flight(i,t)
    init=incoming(i); target=-unit(v)
    age=t-CONTACT_TIMES[i]
    turn=min(1.,age/.025)
    w=smooth(turn)
    if age>.025:
        w+=.125*math.sin((age-.025)*74)*math.exp(-(age-.025)*26)
    q=init.rotation_difference(target)
    z=unit(Q(q.axis,q.angle*w) @ init)
    # The horizontal normal to the plane of flight stays fixed through apex.
    across=unit(v.cross(Z),Y)
    ref=unit(across.cross(z),X)
    return p,basis(z,ref) @ Q(Z,2*pi*(t-T(147))*3.3+_roll(i))
@functools.lru_cache(None)
def _roll(i):
    tt=CONTACT_TIMES[i]
    if i==0: old=Q()
    else: old=shuttle(tt-1.e-7)[1] @ Q(Z,-2*pi*(tt-T(147))*3.3)
    v=flight(i,tt)[1]; z=incoming(i)
    x=unit(unit(v.cross(Z),Y).cross(z),X)
    return atan2((old@X).dot(z.cross(x)),(old@X).dot(x))
def _rest(t):
    a=t-LAND
    p,v=flight(6,LAND); initial=-unit(v)
    side=unit(V((.86,-.51,0)))
    h=SHUTTLE_LEN-CORK_R
    angle=atan2(SKIRT_R,h)-math.asin(CORK_R/math.hypot(h,SKIRT_R))
    end=side*math.cos(angle)+Z*math.sin(angle)
    # One ballistic cork rebound, then rim taps and rocks about a grounded cork.
    tip=pchip(((0.,0.),(.087,.28),(.169,.73),(.217,1.),(.266,.927),
               (.303,1.),(.339,.981),(.373,1.)),a)[0]
    d=initial.rotation_difference(end); axis=Q(d.axis,d.angle*tip) @ initial
    bounce=max(0.,.84*a-G*.5*a*a)
    if .1713<a<.216: bounce=.5*G*(a-.1713)*(.216-a)
    pivot=p-initial*(COM-CORK_R)
    pivot.z=CORK_R+bounce
    pivot+=V((-.058,-.029,0))*smooth(a/.22)
    q0=shuttle(LAND-1.e-6)[1]
    return pivot+axis*(COM-CORK_R), initial.rotation_difference(axis) @ q0 @ Q(Z,.85*smooth(a/.20))

# Racket faces. Normal points out of local +X, +Z from butt to crown.
# At contact apply 5mm shaft lag then 7mm string indentation along -local X.
_NORMALS=((-1,-.26,.57),(1,.20,.38),(-1,-.18,.34),(1,.15,.29),
          (-.33,-.3,1.),(1,.417,.465),(-.26,-.14,1.))
_SHAFTS=((-.13,.96,.23),(.4,-.5,.87),(-.32,-.55,.84),(.2,-.18,1.),
         (-.7,.78,.32),(.08,-.366,1.),(-1,-.10,-.25))
def contact(i):
    n=unit(V(_NORMALS[i]))
    z=unit(V(_SHAFTS[i])-n*V(_SHAFTS[i]).dot(n))
    q=basis(z,n)
    p=V(STROKES[i][3])-incoming(i)*(COM-CORK_R)-n*CORK_R
    g=p+n*(DENT+FLEX)-z*BED
    return g,q,p
def give(actor,t):
    """World clock to metres of shaft lag and string indentation."""
    a=min((t-ti for ti,s in zip(CONTACT_TIMES,STROKES) if s[1]==actor),key=abs)
    lag=pchip(((-.07,0.),(-.03,.002),(-.009,.008),(0.,FLEX),(.014,-.003),
               (.031,.0018),(.05,-.0007),(.065,0.)),a)[0]
    return lag,DENT*(1-smooth(abs(a)/(.00155 if a<0 else .00245)))
def flare(t):
    a=min(abs(t-tc) for tc in CONTACT_TIMES)
    return pchip(((0.,1.19),(.002,1.05),(.003,1.10),(.005,1.),(.007,1.02),(.009,1.)),a)[0]

# Blocking. Each row starts with a global film marker but is interpolated
# in seconds. Pose data in the replay comes from the exact same function.
# Pelvis x,y,z, yaw. Upper carriage yaw, lean forward, left-side lift,
# compression of waist (metres). During flights z is set ballistically.
ROOTS={
RED:(
 (1,-3.74,-.67,.884,0,3,6,0,0),
 (52,-3.74,-.67,.884,0,3,6,0,0),
 (111,-3.735,-.67,.878,-8,3,10,1,.01),
 (122,-3.694,-.658,.85,-9,-1,12,-1,.017),
 (135,-3.733,-.672,.883,-8,5,9,0,.008),
 (148,-3.75,-.69,.824,-12,0,15,0,.022),
 (155,-3.715,-.69,.863,-11,-5,12,-3,.008),
 (162,-3.644,-.652,.833,-15,-16,13,-5,.013),
 (170,-3.61,-.63,.849,-13,-32,13,-2,.013),
 (175,-3.596,-.61,.798,-3,-17,14,0,.027),
 (179,-3.463,-.553,.85,8,20,19,3,.005),
 (183,-3.427,-.515,.882,20,43,19,6,.004),
 (188,-3.451,-.493,.839,18,31,14,3,.021),
 (197,-3.49,-.385,.864,1,4,9,0,.006),
 (205,-3.476,-.325,.82,0,4,10,1,.016),
 (212,-3.468,-.27,.875,-5,-13,-3,-3,.008),
 (219,-3.47,-.232,.907,-8,-26,-14,-4,0),
 (224,-3.421,-.203,.86,1,-12,-5,-3,.01),
 (229,-3.245,-.137,.86,17,34,22,3,.007),
 (233,-3.189,-.116,.835,22,47,23,5,.024),
 (240,-3.215,-.107,.85,8,22,15,1,.015),
 (251,-3.276,-.044,.858,2,7,11,0,.01),
 (261,-3.282,-.024,.89,1,4,5,0,.004),
 (266,-3.28,-.01,.909,-3,1,0,0,0),
 (279,-3.265,-.012,.915,-5,2,-3,0,.006),
 (286,-3.258,-.028,.914,-8,1,-3,0,.001),
 (292,-3.221,-.086,.866,-25,-9,-4,0,.011),
 (296,-3.027,-.187,.843,-48,-36,-6,-4,.009),
 (299,-2.858,-0.247,0.776,-67,-61,-8,-10,0.016),
 (310,-2.808,-.262,.78,-75,-73,1,-3,.024),
 (321,-2.78,-.254,.691,-79,-81,9,-4,.042),
 (327,-2.77,-.26,.688,-77,-83,8,-6,.045),
 (335,-2.763,-.267,.739,-74,-87,2,-6,.028),
 (343,-2.70,-.292,.90,-72,-86,-10,-4,0),
 (371,-2.423,-.31,1.42,-56,-78,-16,-6,0),
 (391,-2.25,-.331,1.54,-39,-60,-14,-9,.005),
 (408,-2.10,-.33,1.46,-9,-22,-8,-9,.006),
 (418,-2.02,-.328,1.38,2,10,1,-12,.003),
 (425,-1.95,-.322,1.27,6,21,7,-12,0),
 (432,-1.882,-.317,1.09,11,33,16,-7,.012),
 (506,-1.79,-.31,.90,14,39,21,2,.016),
 (530,-1.72,-.30,.712,15,35,22,4,.051),
 (538,-1.653,-.283,.748,11,17,17,3,.035),
 (543,-1.578,-.21,.83,12,9,14,2,.015),
 (554,-1.484,-.08,.801,21,20,19,1,.025),
 (566,-1.313,.106,.839,32,29,14,-4,.019),
 (580,-1.113,.372,.829,27,12,1,-6,.022),
 (586,-.994,.478,.72,12,-6,-4,-4,.042),
 (590,-.918,.533,.891,9,-8,-10,-4,0),
 (599,-.846,.611,1.2,6,8,-12,-9,.0),
 (606,-.788,.674,1.21,8,12,-8,-9,0),
 (616,-.712,.768,.89,11,16,-2,-7,.007),
 (619,-.704,.772,.726,12,21,10,-4,.044),
 (623,-.718,.773,.876,10,16,4,-6,.015),
 (627,-.743,.763,.918,8,12,-4,-4,.005),
 (632,-.746,.76,.894,7,7,-3,-3,.009),
 (655,-.746,.76,.898,7,7,-2,-3,.006),
 (663,-.763,.725,.887,6,5,0,-2,.008),
 (676,-.904,.428,.823,-21,-25,12,1,.015),
 (683,-1.112,.257,.857,-23,-34,12,2,.024),
 (691,-1.236,.067,.85,-14,-10,11,1,.019),
 (695,-1.241,.035,.834,-3,3,12,-1,.014),
 (703,-1.179,.017,.901,8,24,10,-8,.001),
 (707,-1.219,.013,.879,9,17,7,-6,.013),
 (716,-1.22,.013,.888,8,18,7,-6,.009),
 (720,-1.221,.013,.886,8,18,7,-6,.011)),
TEAL:(
 (1,3.306,1.004,.882,177,180,0,0,.004),
 (52,3.306,1.004,.882,177,180,0,0,.004),
 (77,3.304,1.004,.878,177,179,1,0,.005),
 (86,3.286,.998,.888,178,183,2,1,.001),
 (105,3.287,.995,.883,178,182,2,0,.002),
 (115,3.28,.99,.873,177,180,4,-1,.007),
 (126,3.301,1.022,.855,181,182,6,1,.013),
 (137,3.283,.99,.877,178,177,4,0,.004),
 (143,3.284,.986,.845,170,164,9,-1,.016),
 (147,3.243,.982,.863,166,154,10,2,.002),
 (155,3.209,.97,.878,165,152,9,-1,.005),
 (163,3.234,.914,.827,176,175,11,1,.019),
 (169,3.185,.863,.878,182,183,10,0,.006),
 (177,3.116,.839,.784,180,186,14,-2,.023),
 (183,3.123,.832,.878,185,193,11,1,.005),
 (189,3.10,.837,.827,193,211,14,0,.016),
 (198,3.084,.825,.804,191,207,14,-3,.022),
 (203,3.01,.819,.827,174,169,12,0,.013),
 (205,2.937,.799,.864,161,144,15,-1,.0),
 (209,2.847,.789,.896,150,132,19,-3,.012),
 (216,2.848,.784,.837,151,143,14,0,.019),
 (222,2.93,.737,.854,168,172,10,0,.005),
 (229,2.982,.697,.793,181,184,12,0,.024),
 (234,2.937,.649,.854,192,210,9,-3,.006),
 (242,2.828,.57,.824,197,216,18,-3,.014),
 (247,2.743,.53,.724,188,199,19,0,.018),
 (251,2.669,.514,.687,177,174,23,-3,.022),
 (253,2.632,.488,.735,171,159,14,5,.004),
 (258,2.613,.479,.822,164,145,-3,7,.003),
 (264,2.664,.517,.808,167,153,-7,3,.012),
 (280,2.858,.731,.86,183,184,1,-2,.01),
 (299,2.805,.706,.84,177,180,11,1,.013),
 (378,2.787,.642,.804,182,183,14,0,.016),
 (416,2.748,.61,.766,181,189,18,0,.023),
 (425,2.725,.582,.803,180,187,14,0,.016),
 (429,2.671,.534,.822,179,182,12,-2,.008),
 (517,2.649,.481,.802,176,175,19,-1,.015),
 (526,2.569,.448,.695,171,166,28,3,.032),
 (533,2.485,.405,.66,167,161,34,5,.021),
 (539,2.408,0.34,0.673,167,159,46,7,0.012),
 (547,2.289,0.269,0.652,174,170,64,3,0.019),
 (554,2.174,0.23,0.594,181,179,71,-0.5,0.021),
 (563,2.038,0.202,0.508,183,188,72,-4,0.031),
 (569,1.961,0.204,0.536,184,196,64,-3,0.02),
 (579,1.916,.276,.686,179,182,37,0,.012),
 (587,1.947,.398,.773,174,176,16,1,.008),
 (597,2.195,.617,.808,185,186,5,0,.012),
 (607,2.372,.806,.858,190,195,3,1,.01),
 (623,2.532,0.956,0.748,188,190,19,2,0.027),
 (654,2.543,0.952,0.751,188,192,18,2,0.023),
 (666,2.491,.91,.812,192,195,12,0,.013),
 (675,2.254,.718,.793,201,208,15,-1,.014),
 (681,1.937,.504,.84,208,215,10,-2,.008),
 (686,1.658,.306,.809,206,210,14,-2,.018),
 (692,1.37,.119,.839,191,193,9,1,.011),
 (696,1.181,.038,.782,181,177,12,2,.017),
 (703,.922,-.049,.862,161,140,13,12,.001),
 (708,1.056,.007,.845,166,156,9,7,.008),
 (715,1.058,.009,.855,167,155,9,8,.004),
 (720,1.062,.009,.85,167,155,9,8,.006))}

# Steps keyed from first toe release to heel strike. A gap means plank lock.
# start, finish, new sole centre XY, yaw, arch height. TEAL slide has arch=0.
STEPS={
(RED,'R'):((1,1,-3.873,-.911,-12,0),(158,165,-3.70,-.81,-6,.078),
 (188,196,-3.49,-.625,4,.06),(211,218,-3.485,-0.436,-8,0.048),
 (235,242,-3.460,-.278,-2,.073),(287,294,-3.095,-0.272,-63,0.11),
 (343,506,-1.565,-.51,17,.74),(556,576,-0.765,0.198,22,0.181),
 (590,617,-.566,.48,2,.46),(663,676,-1.173,.022,-28,.134),
 (686,695,-1.057,-.26,-6,.12)),
(RED,'L'):((1,1,-3.56,-.435,12,0),(171,177,-3.261,-.284,23,.095),
 (199,205,-3.301,-.083,14,.068),(220,228,-3.004,.124,22,.126),
 (248,254,-3.126,.246,8,.069),(294,304,-2.453,-0.288,-26,0.084),
 (340,524,-2.021,-.093,33,.87),(532,556,-1.446,.288,49,.146),
 (576,586,-1.153,0.704,29,0.08),(590,616,-.937,1.023,14,.44),
 (676,686,-1.411,0.257,3,0.152)),
(TEAL,'L'):((1,1,3.184,.781,186,0),(160,165,3.018,.638,182,.066),
 (181,187,2.94,.57,191,.055),(197,204,2.745,.528,197,.118),
 (226,232,2.767,.37,189,.053),(236,246,2.348,.254,191,.136),
 (265,274,2.643,.542,193,.106),(428,517,2.366,.172,203,.096),
 (526,547,1.891,0.243,187,0.132),(547,563,1.540,0.231,187,0),
 (584,593,2.046,0.452,193,0.104),(598,605,2.287,0.584,193,0.105),
 (673,680,1.753,0.215,207,0.142),(688,696,0.915,-0.208,186,0.123)),
(TEAL,'R'):((1,1,3.461,1.2,166,0),(165,173,3.286,1.068,173,.106),
 (188,193,3.271,1.018,173,.068),(204,224,3.114,.964,142,.34),
 (232,236,3.025,0.738,177,0.066),(256,265,2.944,0.887,166,0.12),
 (429,517,2.749,.762,156,.103),(539,584,2.339,.639,151,.49),
 (593,598,2.535,0.935,155,0.114),(605,615,2.696,1.156,176,0.07),
 (665,673,2.202,0.748,203,0.106),(680,688,1.437,0.413,199,0.119),
 (696,700,1.102,0.144,171,0.069))}
# t, airborne sole clearance, yaw-independent toe-down pitch
AIR={(RED,'R'):((343,0,0),(359,.39,37),(382,.947,61),(401,.855,52),
                (419,.47,21),(430,.157,4),(506,0,0)),
     (RED,'L'):((340,0,0),(356,.467,21),(369,.826,43),(386,.604,27),
                (407,.683,49),(430,.359,39),(506,.092,11),(524,0,0)),
     (TEAL,'R'):((539,0,0),(547,.135,37),(554,.42,68),(564,.53,72),
                 (573,.247,32),(584,0,0))}
def foot(actor,side,t):
    rows=STEPS[actor,side]
    x,y,yaw=rows[0][2:5]
    h=tilt=0.
    for a,b,xx,yy,rr,lift in rows[1:]:
        if t<T(a): break
        if t>=T(b):
            x,y,yaw=xx,yy,rr
            continue
        u=sat((t-T(a))/(T(b)-T(a)))
        w=smooth(u) if lift else 1-(1-u)**1.65
        x,y,yaw=mix(x,xx,w),mix(y,yy,w),mix(yaw,rr,w)
        h=lift*4*u*(1-u)
        tilt=lift*110*sin(2*pi*u)
        if (actor,side) in AIR and a in (340,343,539):
            h,tilt=track(AIR[actor,side],t)
            if actor==RED:
                x+=(-.19 if side=='R' else .224)*sin(2*pi*u)
            else:
                trail=ramp(t,T(539),T(552))*(1-ramp(t,T(562),T(584)))
                x+=.361*trail
                y-=.15*trail
        elif a==590:
            tilt=20*sin(pi*u)
        if actor==TEAL and side=='L' and a==526:
            tilt=track(((526,0),(532,11),(539,-21),(542,-23),(547,0)),t)[0]
        break
    q=rot(yaw,tilt)
    height=h+abs(sin(rad(tilt)))*BOOT_SIZE[actor][0]*.5
    return V((x,y,height)),q
def jump_z(t,a,b,z0=.900):
    return z0+.5*G*(t-T(a))*(T(b)-t)
HOPS={RED:((TOFF,TOUCHDOWN),(JUMP2,TOUCH2)),TEAL:((429,SPLIT),(539,BRAKE))}
@functools.lru_cache(None)
def _transitions(actor):
    """Correct the end tangents of stance splines to the launch and return
    velocities of each ballistic section. Same position and first derivative
    at contact, loads are absorbed by the next stretch of cylinder travel."""
    spans=[]
    rows=_seconds(ROOTS[actor])
    for a,b in HOPS[actor]:
        lo,hi=T(a),T(b)
        def pos(t): return V(pchip(rows,t)[:3])
        def tangent(t,d):
            p,q=pchip(rows,t),pchip(rows,t+d)
            return V((b-a)/d for a,b in zip(p[:3],q[:3]))
        h=.00001
        v=(pos(hi)-pos(lo))/(hi-lo)
        up=Z*(.5*G*(hi-lo))
        i=bisect.bisect_right(rows,(lo,math.inf))-1
        j=bisect.bisect_right(rows,(hi,math.inf))-1
        spans.append((rows[i-1][0],lo,False,v+up-tangent(lo,-h)))
        spans.append((hi,rows[j+1][0],True,v-up-tangent(hi,h)))
    return spans
def place(actor,t):
    x,y,z,yaw,turn,pitch,lean,sink=track(ROOTS[actor],t)
    feet={s:foot(actor,s,t) for s in 'RL'}
    qp,q=rot(yaw),rot(turn,pitch,lean)
    air=False
    for start,finish,after_landing,dv in _transitions(actor):
        if start<t<finish:
            u=(t-start)/(finish-start)
            scale=u*(1-u)*(finish-start)*((1-u) if after_landing else -u)
            x,y,z=V((x,y,z))+dv*scale
    for a,b in HOPS[actor]:
        if T(a)<=t<=T(b):
            air=True
            u=(t-T(a))/(T(b)-T(a))
            ra,rb=track(ROOTS[actor],T(a)),track(ROOTS[actor],T(b))
            x,y,z=(mix(aa,bb,u) for aa,bb in zip(ra[:3],rb[:3]))
            z=jump_z(t,a,b,z)
    # Preserve ground contacts, compress the stance where the legs demand it.
    for s,sign in [('R',-1),('L',1)]:
        pt,r=feet[s]
        ankle=pt+r@V((-ANKLE_BACK,0,ANKLE[actor]))
        hip=V((x,y,z))+qp@V((0,sign*HIP[actor],0))
        length=THIGH[actor]+SHIN[actor]-.001
        v=hip-ankle
        if v.length>length:
            if air or pt.z>.0001:
                pt+=v*(1-length/v.length)
            else:
                z=min(z,ankle.z+sqrt(max(.001,length**2-v.x**2-v.y**2)))
    p=V((x,y,z))
    # Bend at belt, not hip centre.
    c=p+Z*.098+q@V((0,0,CHEST_Z[actor]-.098-sink))
    return p,qp,c,q,feet

# Head animation. Yaw, pitch (negative up), bank relative to torso.
LOOK={
RED:((1,5,59,-7),(21,5,59,-7),(23,5,58,-7),(26,2,26,-4),(29,-7,-10,-2),
     (32,-6,-5,0),(37,-5,-7,0),(50,-3,-5,2),
     (111,9,-5,2),(122,13,-9,-1),(132,6,-6,1),(144,12,-8,1),(158,23,-29,3),(170,40,-30,3),
     (175,3,-24,1),(179,-52,7,0),(184,-46,-29,0),(196,3,-17,0),(204,3,-10,1),
     (212,16,-23,0),(221,21,-12,-5),(229,-56,-6,1),(235,-45,-27,3),
     (246,-18,-17,0),(252,-4,-11,-2),(264,1,-7,1),(267,2,-10,3),
     (277,4,-28,14),(286,6,-29,12),(293,12,-28,9),(299,57,-25,6),
     (327,80,-30,3),(359,75,-30,1),(388,28,-30,1),(410,-35,-30,-7),
     (425,-65,-30,-9),(432,-67,-27,-10),(506,-59,-18,-5),
     (535,-21,0,1),(551,-16,9,1),(564,-32,-4,0),
     (580,-43,-27,0),(595,-77,-30,-5),(606,-109,-27,-5),(616,-135,-17,-6),
     (627,-151,-12,-1),(639,-150,14,3),(645,-148,22,5),
     (657,-149,18,3),(666,-143,8,0),(677,-24,-4,0),
     (685,32,-6,0),(695,1,-7,1),(703,-40,-25,-6),(708,-30,-15,-2),(714,-24,1,0),(720,-24,-1,0)),
TEAL:((1,-19,3,-5),(52,-19,3,-5),(62,-7,7,-8),(71,12,7,3),
      (74,10,6,4),(83,6,4,9),(86,4,7,7),(101,3,7,6),(109,4,14,3),
      (141,6,18,2),(147,23,21,1),(154,42,-30,-2),(171,15,-22,1),
      (179,1,-14,1),(192,-18,-32,0),(202,16,-21,0),(205,56,-8,1),
      (215,42,-28,3),(230,11,-14,1),(241,-26,-34,-2),
      (250,19,-23,-4),(253,48,2,-4),(258,56,-41,-7),(269,34,-39,-4),
      (305,0,-40,-2),(414,-2,-32,-1),(430,12,-27,-4),(517,23,-21,1),
      (534,23,-16,-5),(547,18,-29,-7),(554,18,-21,-4),(560,12,-42,-4),
      (578,11,-42,0),(603,19,-31,3),(630,9,-32,5),(644,18,0,0),
      (676,-14,-13,0),(685,-21,-14,0),(693,0,-12,-2),(703,58,-30,-4),(708,42,-22,-2),(714,37,-10,2),(720,36,-10,2))}
def head(actor,t,c,q):
    yaw,angle,roll=track(LOOK[actor],t)
    # Neck turntable, then pitch about a transverse trunnion just below centre.
    neck=c+q@V(NECK[actor]); nq=q @ rot(yaw)
    hq=nq @ rot(0,angle,roll)
    hc=V(HEAD[actor])-V(NECK[actor])
    pivot=neck+nq@(hc+V(HEAD_PIVOT))
    hp=pivot-hq@V(HEAD_PIVOT)
    if actor==RED:
        hp+=V((0,.012*ramp(t,T(30),T(50))*(1-ramp(t,T(52),T(90))),0))
    return (neck,nq),(hp,hq)

# Racket control keys. Handle midpoint XYZ, shaft up, face normal in world axes.
# A one-item row gets the exact instant of impact from the drag calculation.
_SWINGS={
RED:(
 (1,(-3.30,-1.21,1.01),(.54,-.2,.82),(.64,-1,.24)),
 (60,(-3.29,-1.206,1.014),(.55,-.2,.81),(.53,-1,.2)),
 (107,(-3.10,-1.14,1.444),(.501,.1,.889),(.8,-1,.1)),
 (122,(-3.041,-1.117,1.517),(.412,.21,.884),(.769,-1,.16)),
 (144,(-3.092,-1.118,1.401),(.46,.04,.88),(.54,-1,.12)),
 (157,(-3.16,-1.081,1.38),(.65,.08,.83),(.56,-.86,.13)),
 (171,(-3.54,-1.26,1.173),(-.39,-.67,.91),(.96,-.42,.10)),
 (176,(-3.155,-1.194,1.168),(-.82,-.64,.71),(1,-.12,.4)),
 (178,(-2.864,-.879,1.115),(-.38,-.86,.72),(1,.07,.3)),
 (179,),
 (180,(-2.68485,-0.3851,1.17251),(0.03175,-0.51658,0.85565),(0.97059,0.22034,0.09701)),
 (184,(-2.72,-.125,1.402),(.73,.56,.294),(.7,.51,-1)),
 (190,(-2.75,-.249,1.314),(.724,.09,.46),(.56,-.48,-.87)),
 (201,(-2.878,-.763,1.38),(.56,0,.875),(.69,-1,.0)),
 (211,(-2.966,-.837,1.384),(.31,-.12,.932),(.77,-1,.02)),
 (220,(-3.264,-.803,1.646),(-.534,-.152,.831),(.87,-.49,.35)),
 (225,(-2.991,-.715,1.602),(-.8,-.286,.524),(.76,-.31,.87)),
 (228,(-2.391,-.488,1.401),(-.632,-.488,.706),(1,-.11,.6)),
 (229,),
 (230,(-2.27091,-0.22293,1.15307),(0.04348,-0.16026,0.98612),(0.98262,0.18513,-0.01324)),
 (234,(-2.328,-.075,1.105),(.943,.36,-.252),(.05,.24,-1)),
 (243,(-2.638,-.435,1.137),(.85,-.19,-.29),(.4,-.42,-1)),
 (255,(-2.728,-.66,1.162),(.6,.055,.81),(.85,-.43,-.44)),
 (266,(-2.876,-.732,1.31),(.22,.51,.90),(.56,-.72,.28)),
 (277,(-2.914,-.977,1.152),(.24,.063,.97),(.72,-.816,.2)),
 (290,(-3.09,-.993,1.121),(.19,-.151,.97),(.81,-.5,.2)),
 (299,(-3.67,-.814,1.17),(-.46,-.181,.861),(.31,-1,.25)),
 (326,(-3.71,-.508,1.072),(-.76,.07,.648),(.27,-1,.3)),
 (340,(-3.73,-.405,1.222),(-.91,.05,.495),(.204,-1,.26)),
 (359,(-3.462,-.392,1.85),(-.45,.11,.87),(.1,-1,.22)),
 (371,(-3.292,-.438,2.199),(-.08,.085,.992),(.29,-1,.2)),
 (391,(-3.069,-.593,2.403),(-.82,.225,.44),(.44,-1,.16)),
 (401,(-2.737,-.77,2.516),(-.98,.105,-.22),(.18,-1,.46)),
 (410,(-2.446,-.814,2.54),(-.977,-.06,-.405),(-.2,-.8,.81)),
 (414,(-2.22,-.883,2.58),(-.94,-.304,.093),(.27,-.46,.94)),
 (418,(-1.829,-.856,2.60),(-.737,-.289,.61),(.54,-.338,.91)),
 # Last sweep in metres relative to the solved contact. Rotation
 # about world Y opens the face and brings the head around the hand.
 (421, -.253,-.126,-.036,-11,-16,-4),
 (423, -.090,-.053,-.013,-6,-7,-1),
 (424, -.039,-.023,-.002,-3,-3,0),
 (425,),
 (426, .011,-.004,-.027, 2, 1,0),
 (428, .094,-.098,-.216, 4,17,5),
 (430, .319,-.182,-.536, 6,46,9),
 (432, .592,-.196,-.814, 7,76,11),
 (494,(-1.117,-.654,1.756),(.94,-.35,-.064),(.124,.439,-.755)),
 (506,(-1.029,-.496,1.487),(.938,.09,-.24),(-.294,.42,-.84)),
 (518,(-.991,-.203,1.114),(.64,.58,-.53),(-.68,.38,-.69)),
 (530,(-1.,-.193,.959),(.531,.33,-.85),(-.89,.42,-.49)),
 (548,(-.949,-.601,1.11),(.653,-.31,.734),(.21,-1,.12)),
 (563,(-.75,-.42,1.252),(.63,-.41,.723),(.2,-.98,.23)),
 (581,(-.60,-.188,1.445),(.39,-.5,.83),(.68,-.9,.0)),
 (587,(-.625,-.162,1.527),(.014,-.35,.938),(.85,-.75,.1)),
 (596,(-.737,-.024,2.303),(.19,-.345,.92),(.46,-.83,.07)),
 (603,(-.8,-.09,2.477),(-.16,-.29,.95),(.35,-.92,.1)),
 (611,(-.61,-.041,2.315),(.038,-.42,.886),(.32,-1.,.08)),
 (620,(-.36,.077,1.728),(.31,-.54,.793),(.6,-.88,-.1)),
 (628,(-.356,.001,1.916),(.442,-.39,.834),(.45,-1,.2)),
 (654,(-.336,-.009,1.832),(.421,-.492,.786),(.31,-1,.14)),
 (667,(-.433,-.187,1.578),(.515,-.24,.816),(.65,-1,0)),
 (679,(-.726,-.47,1.273),(.77,-.116,.55),(.76,-1,0)),
 (690,(-.704,-.521,1.398),(.715,-.19,.591),(.7,-1,.08)),
 (696,(-.609,-.435,1.551),(.76,-.11,.646),(.42,-1,.0))),
TEAL:(
 (1,(3.038,.594,1.04),(-.88,.15,-.412),(-.34,-.63,.8)),
 (110,(2.979,.619,.986),(-.93,.12,-.315),(-.24,-.703,.9)),
 (126,(2.911,.604,1.019),(-.913,.31,-.241),(-.143,-.47,.92)),
 (135,(2.899,.59,.973),(-.867,.29,-.422),(-.096,-.48,1)),
 (141,(2.842,0.413,0.908),(-0.386,0.884,-0.56),(-0.749,-0.01,0.7)),
 (145,(2.821,0.398,0.839),(0.058,0.836,-0.532),(-0.7,-0.05,0.804)),
 (147,),
 (148,(2.5939,0.6346,1.12086),(-0.69956,0.71245,-0.05501),(-0.57917,-0.52024,0.62763)),
 (154,(2.451,.794,1.455),(-.497,.535,.683),(-.925,-.42,-.46)),
 (164,(2.648,.485,1.235),(-.802,.02,.596),(-.74,-.843,-.1)),
 (179,(2.61,.397,1.024),(-.78,-.14,.786),(-.66,-.78,-.12)),
 (190,(2.782,.241,1.32),(-.46,-.42,.767),(-.91,-.62,-.02)),
 (199,(2.684,.113,1.264),(.715,-.63,.71),(-1,-.49,.15)),
 (204,(2.266,.454,1.243),(.806,-.54,.46),(-1,-.39,.75)),
 (205,),
 (206,(2.10869,0.8692,1.42326),(-0.2106,-0.18144,0.96059),(-0.93752,-0.2409,-0.25104)),
 (211,(2.16,1.111,1.449),(-.554,.658,.508),(-.4,.01,-1)),
 (218,(2.282,.674,1.215),(-.8,.19,.667),(-.547,-.69,-.81)),
 (229,(2.565,.287,1.128),(-.736,-.1,.694),(-.62,-.88,-.1)),
 (238,(2.831,.069,.887),(-.60,-.286,-.756),(-.68,-.807,.3)),
 (246,(2.956,-.015,.752),(.502,-.69,-.593),(-.71,-.544,.19)),
 (250,(2.6,-0.215,0.683),(0.204,0.674,-0.56),(-0.85,-0.19,0.78)),
 (252,(2.391,-0.206,0.896),(-0.538,0.5,-0.677),(-0.62,0.44,0.94)),
 (253,),
 (254,(2.107,.088,1.554),(-.66,.231,.719),(-.53,-.634,-.098)),
 (258,(2.247,.405,1.83),(-.072,.688,.68),(-.93,-.164,-.42)),
 (265,(2.548,.352,1.764),(.48,.621,.6),(-.88,-.315,.33)),
 (280,(2.477,.413,1.284),(-.806,.05,.731),(-.707,-.84,.12)),
 (378,(2.466,.258,.918),(-.662,-.24,.713),(-.4,-.95,.05)),
 (426,(2.459,.238,.914),(-.634,.182,.754),(-.66,-.82,.04)),
 (517,(2.100,.153,1.079),(-.834,.153,.568),(-.54,-.891,.22)),
 (534,(1.694,.055,.778),(-.755,.138,-.619),(-.203,-.89,.601)),
 (540,(1.600,-.049,.582),(-.811,.014,-.579),(-.415,-.58,.763)),
 (548,(1.536,-.099,.381),(-.905,.076,-.382),(-.365,-.26,.835)),
 (552,(1.488,-.040,.259),(-.953,-.085,-.248),(-.29,-.12,.94)),
 (554,),
 (556,(1.398,-.009,.299),(-.973,-.146,-.173),(-.2,-.126,.973)),
 (562,(1.143,-.14,.591),(-.81,-.137,.556),(.365,-.642,.835)),
 (570,(1.074,-.225,.805),(-.53,-.063,.821),(.416,-.957,.38)),
 (585,(1.421,-.028,.812),(-.85,-.09,.417),(-.353,-.985,.17)),
 (601,(1.998,.307,.859),(-.854,-.26,-.392),(-.446,-.86,.39)),
 (621,(2.267,.482,.858),(-.433,-.21,-.824),(-.45,-.85,.48)),
 (654,(2.191,.51,.947),(-.427,-.168,-.813),(-.529,-.88,.36)),
 (676,(1.927,.146,.896),(-.873,.054,-.401),(-.46,-.82,.34)),
 (686,(1.424,-.178,1.062),(-.986,-.212,.163),(-.43,-.824,.16)),
 (696,(.879,-.339,1.458),(-.804,-.12,.632),(-.435,-1,.0)))}
def salute(actor):
    # Extreme X of the oriented ellipse. Both hoops tangent at SALUTE.
    sign=1 if actor==RED else -1
    z=unit(V((sign*(.768 if sign==1 else .639),0,.65 if sign==1 else .769)))
    q=basis(z,-Y)
    rx,rz=HOOP[0]/2,HOOP[1]/2
    r=q@Y
    end=V(SALUTE)-sign*(r*r.x*rx**2+z*z.x*rz**2)/math.hypot(r.x*rx,z.x*rz)
    return end-z*BED,q
@functools.lru_cache(None)
def _hands(actor):
    seq=[]
    for row in _SWINGS[actor]:
        if len(row)==1: g,q,_=contact(next(i for i,r in enumerate(STROKES) if r[0]==row[0]))
        elif len(row)==7:
            _,dx,dy,dz,a,b,c=row
            ref,r,_=contact(5)
            q=rot(a,b,c)@r
            g=ref+V((dx,dy,dz))+(r@Z-q@Z)*BED
        else:
            q=basis(row[2],row[3])
            g=V(row[1])-(q@Z)*(.080-BUTT)
        seq.append((T(row[0]),g,q))
    g,q=salute(actor); d=1 if actor==RED else -1
    for f,dx,dz,dy,a in [(701,-.091,-.096,.009,-4),(703,0,0,0,0),(707,-.146,-.008,.025,-3),
                         (712,-.111,-.019,.016,-1),(720,-.124,-.028,.007,-2)]:
        seq.append((T(f),g+V((d*dx,dy,dz)),rot(0,d*a,0)@q))
    seq.sort(key=lambda r:r[0])
    for i in range(1,len(seq)):
        if seq[i][2].dot(seq[i-1][2])<0:seq[i][2].negate()
    return [(t,*g,*q) for t,g,q in seq]
def grip(actor,t):
    data=_hands(actor)
    m=pchip(data,t)
    q=Q(m[3:]).normalized()
    if actor==TEAL:
        # Last snap of the wrist into an open face. Derivative at contact
        # provides the string velocity required by the solved launch.
        for index,rate,tau in ((0,6.3,.031),(4,55.,.017),(6,17.4,.008)):
            dt=t-CONTACT_TIMES[index]
            if abs(dt)<4*tau:
                q=q@Q(Y,dt*rate*math.exp(-(dt/tau)**2))
    return V(m[:3]),q
# Free arm targets in body coordinates from shoulder, with a world-space
# exception for the pickup, display and release of the service shuttle.
_FREE={
RED:((1,.25,.22,-.55),(144,.38,.19,-.285),(165,.585,.182,-.096),
     (179,.13,.321,-.313),(187,-.21,.312,-.371),(201,.38,.212,-.272),
     (220,.572,.209,.004),(233,-.062,.304,-.348),(259,.26,.35,-.39),
     (269,.14,.42,-.51),(289,.126,.432,-.483),(299,.225,.481,-.305),
     (327,0.117,0.462,0.427),(354,0.1,0.413,0.543),(374,0.08,0.382,0.559),
     (392,.325,.213,.524),(410,.442,.202,.025),(425,.082,.281,-.43),
     (498,-.247,.404,-.35),(530,-.294,.338,-.415),(562,.375,.24,-.371),
     (590,.24,.44,-.13),(603,-.23,.562,-.21),(617,-.147,.593,-.26),
     (644,-.15,.515,-.356),(673,-.213,.315,-.485),(688,.216,.223,-.442),
     (703,-.181,.298,-.519),(720,-.203,.271,-.528)),
TEAL:((144,.54,-.2,.075),(151,.28,-.343,.193),(161,.202,-.272,-.12),
      (178,.217,-.295,-.236),(197,.425,-.202,-.153),(213,-.21,-.354,-.213),
      (231,.284,-.32,-.153),(245,.439,-.271,.14),(251,.17,-.43,-.314),(257,-.28,-.372,-.19),
      (280,.224,-.317,-.242),(400,.239,-.296,-.23),(517,.153,-.408,-.127),
      (539,-.379,-.389,-.14),(551,-0.365,-0.24,-0.507),(563,-0.33,-0.21,-0.554),
      (580,-.291,-.267,-.39),(608,.074,-.277,-.511),(655,-.08,-.277,-.476),
      (671,.269,-.212,-.321),(681,-.201,-.201,-.49),(695,.164,-.272,-.443),
      (703,-.294,-.356,-.267),(720,-.302,-.304,-.35))}
def free_hand(actor,t,shoulder,q):
    g=shoulder+q@V(track(_FREE[actor],t))
    if actor==TEAL and t<T(151):
        h,r=held(min(t,T(144)))
        p=h+r@V((0,0,PINCH))
        return p.lerp(g,ramp(t,T(144),T(151))),r@rot(180)
    return g,None

def ik(a,b,l1,l2,hint,leg):
    d=unit(b-a,-Z)
    dist=min(l1+l2-.0001,max(sqrt(l1*l1+l2*l2+2*l1*l2*cos(rad(139.7))),(b-a).length))
    x=(l1*l1-l2*l2+dist*dist)/(2*dist)
    bend=unit(hint-d*hint.dot(d),X)
    hinge=a+d*x+bend*sqrt(max(0.,l1*l1-x*x))
    end=a+d*dist
    axle=unit(bend.cross(d) if leg else d.cross(bend),Y)
    def chain(p,v):
        z=unit(p-v); return p,orient(axle.cross(z),axle,z)
    return chain(a,hinge),chain(hinge,end),end
def pose(actor,t):
    """Rigid mount -> (translation, quaternion). Distal along -Z for links."""
    p,qp,c,q,feet=place(actor,t)
    nq,hq=head(actor,t,c,q)
    out={'PELVIS':(p,qp),'CHEST':(c,q),'NECK':nq,'HEAD':hq}
    for s,sign in (('R',-1),('L',1)):
        foot_p,foot_q=feet[s]; ankle=foot_p+foot_q@V((-ANKLE_BACK,0,ANKLE[actor]))
        hip=p+qp@V((0,sign*HIP[actor],0))
        hint=qp@V((1,.34*sign,0))+.34*(foot_q@X)
        thigh,shin,end=ik(hip,ankle,THIGH[actor],SHIN[actor],hint,True)
        out['THIGH_'+s]=thigh
        out['SHIN_'+s]=shin
        out['BOOT_'+s]=foot_p,foot_q
        out['ANKLE_'+s]=ankle,foot_q
        off=V(SHOULDER[actor]);off.y*=sign
        shoulder=c+q@off
        racket=s==RACKET_HAND[actor]
        g,r=grip(actor,t) if racket else free_hand(actor,t,shoulder,q)
        pole=q@V((-.28,sign*.72,-.86))
        if not racket:
            local_vec=q.inverted()@(g-shoulder)
            pole=q@(Y.cross(local_vec)+sign*.19*Y)
        if actor==RED and racket:
            weight=ramp(t,T(296),T(359))*(1-ramp(t,T(491),T(545)))
            pole=pole.lerp(V((-.63,-1.,-.55)),weight)
        elif actor==TEAL and racket:
            weight=ramp(t,T(534),T(548))*(1-ramp(t,T(557),T(572)))
            pole=pole.lerp(V((-.83,-.82,.061)),weight)
        elif actor==TEAL and not racket:
            pole=V((.257,.74,-1.0)).lerp(pole,ramp(t,T(144),T(162)))
        up,fore,g0=ik(shoulder,g,UPPER[actor],FORE[actor]+PALM[actor],pole,False)
        wrist=fore[0]+fore[1]@V((0,0,-FORE[actor]))
        if r is None:
            # free tool +X projects forward along forearm
            r=fore[1]@rot(0,90,0)
        elif not racket:
            # The clamp has a rigid shank. Solve to the back of the shank,
            # not to the bird. The wrist sits safely behind the skirt.
            r=r.slerp(fore[1]@rot(0,90,0),ramp(t,T(145),T(151)))
            offset=(r@X)*PALM[actor]
            up,fore,wrist=ik(shoulder,g-offset,UPPER[actor],FORE[actor],pole,False)
            g0=wrist+offset
        out['UPPER_'+s]=up
        out['FORE_'+s]=fore
        out['WRIST_'+s]=wrist,fore[1]
        out['HAND_'+s]=g0,r
        if racket:out['GRIP']=g0,r
    return out
def point(actor,part,t,off=(0,0,0)):
    p,q=pose(actor,t)[part]
    return p+q@V(off)
def vent(t): return point(RED,'CHEST',t,EXHAUST)
def footmark(actor,side,t): return point(actor,'BOOT_'+side,t)
def dust_origins():
    """Fixed cue list, (film marker, seconds, actor, side, world sole).
    Use footmark(TEAL,'L',t) separately during BRAKE..SLIDE_END."""
    return [(f,T(f),a,s,footmark(a,s,T(f))) for f,a,s in DUST_EVENTS]

# Emission reference functions use the pose at birth. No parenting after
# release. A particle emitted before a cut can survive into the next take.
EXHALE=.17
SKID=(BRAKE,SLIDE_END)
SPIT=294
def exhaust(t,birth,light=False):
    """World centre of a plume element. birth and t in story seconds."""
    c,q=pose(RED,birth)['CHEST']
    a=max(0.,t-birth)
    step=.122*(1-math.exp(-a/.122))
    push=(q@V((-5.15,.43,2.85)) if not light else q@V((-1.56,.08,1.32)))
    return c+q@V(EXHAUST)+step*push+V((-.16*a,-.065*a,.51*a))
def skid_origin(t):
    """World toe travelling from the brake point up to the pinned left boot."""
    t=max(T(BRAKE),min(T(SLIDE_END),t))
    return point(TEAL,'BOOT_L',t,(.136,0,.009))
def spark(i,t):
    """World position and fraction of initial brightness, for 0 <= i < 7."""
    birth=T(SPIT+i*.45)
    p,q=pose(RED,birth)['CHEST']
    a=max(0.,t-birth)
    velocity=q@V((.28+.114*(i%3),.47+.175*(i%4),1.42-.229*i))
    return (p+q@V(SPARK)+velocity*a-Z*(G*.5*a*a),
            ramp(t,birth,birth+.002)*(1-ramp(a,.051,.113+.006*i)))
def door(t):
    """Displacement of one chest leaf in metres. One catch and rebound."""
    return curve(t,(277,0.),(285,.0627),(286.8,.0601),(289,LEAF_TRAVEL))
def fan(t):
    """Unwrapped rotor angle, radians. 660 rpm at full pressure."""
    return 2*pi*11*_ease_integral(t,T(277),T(289))
def eye(t):
    return .40+.60*ramp(t,T(28),T(45))
def jaws(t):
    """Half the gap between opposing pads, in metres."""
    return JAW_CLOSED+JAW_TRAVEL*ramp(t,T(RELEASE),T(RELEASE+.7))
def racket(actor,t):
    p,q=pose(actor,t)['GRIP']
    lag,dent=give(actor,t)
    return p+q@V((-lag-dent,0,BED)),q

# Camera keys in GLOBAL film frames. XYZ eye, XYZ aim, 36mm gate focal
# length, longitudinal focus in metres (automatic for portraits), f-stop, roll.
CAM_PATHS={
'S1':((1,-1.396,-1.134,1.972, -3.6,-.626,1.760, 89,1.7,4.3,-2.1),
      (23,-1.501,-1.113,1.963, -3.6,-.642,1.766, 89,1.7,4.2,-1.93),
      (31,-1.729,-1.058,1.95, -3.6,-.642,1.773, 89,1.65,4.,-1.56),
      (50,-1.857,-1.023,1.958, -3.6,-.637,1.790, 89,1.62,4.,-1.2)),
'S2':((51,1.051,.109,1.73, 3.22,1.153,1.627, 85,2,3.4,.3),
      (78,1.086,.138,1.733, 3.22,1.218,1.619, 85,2,2.7,.1),
      (96,1.131,.167,1.74, 3.22,1.237,1.630, 85,2,2.,0),
      (110,1.144,.169,1.754, 3.22,1.242,1.633, 85,2,3.1,-.1)),
'S3':((111,-3.41,-12.62,2.127, -.665,0,1.178,55,12.62,6.3,0.),
      (135,-2.573,-12.505,2.214, -.564,0,1.196,55,12.4,6.3,0.),
      (148,-2.102,-12.483,2.239, -.544,0,1.325,55,12.2,6.3,0.),
      (161,-1.611,-12.461,2.21, -.469,0,1.750,55,12.,6.3,0.),
      (180,-.925,-12.42,2.084, -.349,0,1.433,55,11.8,6.3,0.),
      (201,-.143,-12.257,2.051, -.143,0,1.425,55,11.74,6.3,0.),
      (217,.477,-12.098,2.022, -.135,0,1.356,55,11.5,6.3,0.),
      (226,.783,-11.898,1.971, -.175,0,1.227,55,11.23,6.3,.0),
      (231,.977,-11.562,1.929, .088,0,1.259,55,11.,6.3,.0),
      (240,1.461,-10.228,1.842, 1.129,0,1.323,55,10.,5.8,-.81),
      (251,2.068,-8.447,1.721, 1.886,0,1.095,55,8.93,5.6,-.43),
      (265,2.546,-7.636,1.668, 2.224,0,1.182,55,8.27,5.,.04)),
'S4':((266,-.445,-.317,1.084, -3.235,.067,1.61,50,2.73,4.,-1.),
      (279,-.496,-.306,1.069, -3.235,.055,1.631,50,2.66,4.,-.65),
      (290,-.543,-.302,1.066, -3.235,.031,1.647,50,2.60,4.,-.33),
      (298,-.57,-.296,1.051, -3.195,-.065,1.621,50,2.48,4.,-.1)),
'S5':((299,-2.054,-7.307,.895,-2.435,-.27,1.272,44,7.05,6.,-.42),
      (326,-1.939,-7.384,.921,-2.424,-.28,1.204,44,7.064,6.,1.),
      (343,-1.806,-7.476,.95,-2.346,-.28,1.318,44,7.133,6.,2.61),
      (366,-1.733,-7.655,1.029,-2.206,-.3,1.681,42,7.38,6.,3.36),
      (391,-1.664,-7.887,1.178,-2.124,-.31,1.917,40,7.55,6.,2.769),
      (411,-1.612,-8.131,1.327,-1.984,-.325,2.040,40,7.68,6.,1.13),
      (421,-1.584,-8.226,1.382,-1.882,-.361,2.005,41,7.69,6.,.5),
      (425,-1.565,-8.253,1.401,-1.826,-.367,1.824,42,7.71,6.,.4),
      (429,-1.543,-8.282,1.441,-1.762,-.38,1.308,43.5,7.77,6.,.2),
      (432,-1.512,-8.314,1.491,-1.729,-.38,.844,45,7.87,6.,-.12)),
'S6':((433,-2.048,-2.472,4.131,-1.594,-.755,2.927,45.2,2.26,3.2,4.2),
      (457,-1.805,-2.094,3.707,-1.512,-.777,2.861,46.75,2.18,2.85,3.36),
      (476,-1.604,-2.346,3.54,-1.299,-.699,2.609,46.1,2.216,3.2,1.95),
      (483,-1.551,-2.810,3.424,-1.131,-.56,2.415,44.7,2.438,4.5,.38),
      (489,-1.56,-3.306,3.261,-.835,-.405,2.259,41.8,3.141,5.4,-1.57),
      (498,-1.665,-4.185,2.821,0.609,-0.104,1.608,36.7,4.75,5.9,-3.55),
      (505,-1.01,-4.48,2.624,0.85,-0.021,1.479,35.5,5.236,6.0,-2.13),
      (512,-0.451,-4.556,2.448,0.974,0.053,1.295,35.3,5.21,6.0,-0.8),
      (520,0.25,-4.363,2.389,1.197,0.085,1.169,36.0,5.06,6.0,0.1),
      (538,0.535,-4.163,2.27,1.231,0.066,1.108,37.5,4.593,6.0,0.86),
      (548,0.656,-4.03,2.084,1.518,0.081,0.889,38.5,4.377,6.0,0.42),
      (554,0.585,-4.015,1.997,1.599,0.107,0.823,38.8,4.366,6.0,0.18),
      (561,0.352,-4.224,1.901,1.274,0.118,0.988,36.5,4.516,6.0,0.0),
      (574,-0.57,-4.845,1.652,0.359,0.035,1.76,31.6,4.868,6.3,1.15),
      (583,-1.556,-5.480,1.28,-0.194,-0.169,2.337,29.3,5.382,7.1,2.23),
      (592,-2.127,-6.565,0.863,-0.704,-0.39,2.775,26.6,5.95,7.1,3.46),
      (601,-3.122,-7.228,0.552,-1.123,-0.656,3.038,25.55,5.805,7.1,3.0),
      (611,-4.172,-7.625,0.306,-1.517,-1.0,3.05,25.45,5.456,7.1,1.31),
      (620,-4.724,-7.355,0.241,-1.846,-1.268,2.875,25.4,4.925,7.1,0.55),
      (628,-4.659,-6.436,0.22,-1.694,-0.88,2.592,25.5,4.437,8.0,0.33),
      (634,-4.352,-4.968,0.172,-1.268,-0.162,2.147,25.85,3.04,9.0,-0.64),
      (638,-4.116,-3.648,0.169,-0.918,0.429,1.571,26.0,1.765,10.0,-0.78),
      (640,-3.969,-3.205,0.079,-1.13,0.668,0.82,25.65,0.958,11.0,-0.86),
      (652,-3.933,-3.152,0.064,-1.101,0.717,0.81,25.65,0.91,11.0,-0.92)),
'S7':((653,-2.224,-3.406,1.58, -.651,.511,1.662,85,4.42,4.,1.2),
      (658,-2.102,-3.745,1.628, -.626,.515,1.639,85,4.65,4.,1.05),
      (665,-1.424,-6.851,1.954, -.366,.311,1.38,81,7.134,4.6,-.76),
      (673,.14,-11.846,2.402, .176,.127,1.137,78,12.05,5.6,-.6),
      (679,.748,-13.641,2.579, .192,.084,1.138,77,13.84,6.,.05),
      (695,.862,-13.752,2.61, .08,.021,1.16,77,13.944,6.,.02),
      (707,.896,-13.766,2.614, .02,0,1.183,77,13.87,6.,0),
      (720,.903,-13.769,2.615, .013,0,1.185,77,13.856,6.,0))}
SUBJECTS={'S1':(-3.52,-.663,1.83),'S2':(3.061,1.051,1.70),'S3':(.82,.04,1.51),
          'S4':(-3.24,0,1.53),'S5':(-2.09,-.33,1.4),'S6':(.03,.675,1.708),
          'S7':(-.763,.45,1.621)}
def camera(sid,f):
    """Local f -> world eye, rotation, focal length, focus distance, f-stop."""
    frame=film(sid,f)
    v=pchip(CAM_PATHS[sid],frame)
    pos,aim=V(v[:3]),V(v[3:6])
    lens,dist,stop,roll=v[6:]
    q=(aim-pos).to_track_quat('-Z','Y')@Q(Z,rad(roll))
    t=story(sid,f)
    def depth(pt):return max(.05,(pt-pos).dot(q@(-Z)))
    if sid in ('S1','S2','S4'):
        actor=TEAL if sid=='S2' else RED
        a=pose(actor,t)
        h,r=a['HEAD']
        if sid=='S1':
            w=ramp(t,T(22),T(29))
            dist=depth(h+r@V((.037+.107*w,0,.124*(1-w))))
        elif sid=='S2':
            w=ramp(t,T(80),T(88))*(1-ramp(t,T(101),T(108)))
            dist=mix(depth(h+r@V((.119,0,0))),depth(held(t)[0]),w)
        else:
            p,r2=a['CHEST']
            dist=mix(depth(h+r@V((.142,0,.013))),depth(p+r2@V((.143,0,.0))),.09+.805*ramp(t,T(275),T(283)))
    elif sid=='S6' and frame<485:
        w=1-ramp(t,T(468),T(485))
        dist=mix(dist,depth(shuttle(t)[0]),w)
    elif sid=='S6' and frame>636:
        dist=mix(dist,depth(shuttle(t)[0]),ramp(t,T(636),T(641)))
    return pos,q,lens,dist,stop
def ndc(sid,f,point):
    eye,q,mm,focus,stop=camera(sid,f)
    v=q.inverted()@(V(point)-eye)
    return (.5-mm*v.x/(GATE*v.z),.5+mm*v.y*MASTER[0]/(MASTER[1]*GATE*v.z),-v.z)
def compose(sid,f,point):
    """Shot-local projection in the 2:1 extraction. Upper left is 0,0."""
    x,y,z=ndc(sid,f,point)
    return x,(y*MASTER[1]-TRIM)/SAFE[1],z

# Scene assembly. All controls live outside disposable proxy collections.
IDS=('FLOOR','HALL','BAY','ROOF','NET','CORE','ARMS','RED','JADE','GRIP','TEAL','RACKET','BIRD','LIFE')
def collection(name):
    c=bpy.data.collections.get(name)
    if c is None:
        c=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c
def anchor(actor,part):
    return bpy.data.objects['RIG_'+actor+'_'+part]
def attach(obj,actor,part,location=None,rotation=None):
    """Keep local coordinates. Give optional local translation, rotation quaternion."""
    obj.parent=anchor(actor,part)
    obj.matrix_parent_inverse.identity()
    if location is not None:obj.location=location
    if rotation is not None:
        obj.rotation_mode='QUATERNION'
        obj.rotation_quaternion=rotation
    return obj
def linear(obj):
    ad=obj.animation_data
    if ad and ad.action:
        for layer in ad.action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    if bag.slot_handle==ad.action_slot.handle:
                        for curve in bag.fcurves:
                            for k in curve.keyframe_points:k.interpolation='LINEAR'
def keyposes(obj,poses):
    """Bake iterable of (local frame, translation, quaternion) with sign continuity."""
    obj.rotation_mode='QUATERNION'
    prev=None
    for f,p,q in poses:
        obj.location=p
        if prev is not None and prev.dot(q)<0:q=-q
        prev=q
        obj.rotation_quaternion=q
        obj.keyframe_insert('location',frame=f)
        obj.keyframe_insert('rotation_quaternion',frame=f)
    linear(obj)
def strut(obj,start,end):
    """Mount an axial part (local +Z runs from base to tip) to two pivot empties.
    Length stays fixed, so a cylinder and nested rod can point toward one another."""
    obj.parent=start
    obj.matrix_parent_inverse.identity()
    obj.location=(0,0,0)
    tr=obj.constraints.new('DAMPED_TRACK')
    tr.target=end
    tr.track_axis='TRACK_Z'
    return obj
def _empty(name):
    o=bpy.data.objects.new(name,None)
    collection('RIG').objects.link(o)
    o.empty_display_type='PLAIN_AXES'
    o.empty_display_size=.068
    return o
def _key_control(actor,k,poses):
    name='RIG_'+actor+'_'+k
    o=bpy.data.objects.get(name)
    if o is None:o=_empty(name)
    else:o.animation_data_clear()
    keyposes(o,poses)
def strike_frames():
    """(frame, t) samples for the rapid strikes, deformation and rebound."""
    samples=set(float(f) for f in range(N+2))
    for t in CONTACT_TIMES:
        f=local(SHOT,t)
        if -1<f<N+2 and abs(now(f)-t)<.00001:
            for j in range(-16,17):
                if j:samples.add(round(f+j*.125,5))
            for ms in (-9,-5,-3,-2,-1,-.5,.5,1,2,3,5,7,9,12,14,20,25,31):
                u=local(SHOT,t+ms*.001)
                if -1<u<N+2:samples.add(round(u,5))
    if SHOT=='S6':
        # Ground contacts and rocking extrema fall between 24 fps frames.
        samples.update(GROUND-432.+j/8 for j in range(-8,88))
        for dt in (.087,.169,.1713,.216,.217,.266,.303,.339,.373):
            samples.add(round(local(SHOT,LAND+dt),5))
    return [(f,now(f)) for f in _times(samples)]
def _times(samples):
    # Blender merges keys less than .01 frames apart, preserving the earlier
    # timestamp but replacing its value. Always preserve exact frame marks.
    clean=[]
    for f in sorted(samples):
        if abs(f-round(f))<.0102: f=float(round(f))
        if not clean or f-clean[-1]>.0101:clean.append(f)
    return clean
def rig_poses(actor):
    """Refine intervals until the rotating links at even shutter subframes
    keep their ends on the adjoining hinges. The screen-space trajectories
    of independently mounted pieces must describe the same rigid arc."""
    data={f:pose(actor,t) for f,t in strike_frames()}
    parts=[k+'_'+s for k in ('THIGH','SHIN','UPPER','FORE','HAND') for s in 'LR']+['HEAD','CHEST','PELVIS']
    # A 9 degree rotation describes a chord about 1.3 mm inside a 42 cm arc.
    # Halve to 5 degrees for less than half a millimetre of joint error.
    mindot=cos(rad(2.5))
    def refine(i,j):
        if j-i<.0204:return
        if any(abs(data[i][k][1].dot(data[j][k][1]))<mindot for k in parts):
            h=(i+j)*.5
            data[h]=pose(actor,now(h))
            refine(i,h)
            refine(h,j)
    times=sorted(data)
    for i,j in zip(times,times[1:]):refine(i,j)
    return dict(sorted(data.items()))
def _animate():
    for actor in ACTORS:
        data=rig_poses(actor)
        for k in data[0]:
            _key_control(actor,k,((f,*a[k]) for f,a in data.items()))
    samples=set(f for f,t in strike_frames())
    if SHOT in ('S1','S2','S3','S4','S6'):
        samples.update(f+.5 for f in range(N+1))
    _key_control('BIRD','COM',((f,*shuttle(now(f))) for f in _times(samples)))
    _proxy_keys()
def _cues():
    for f,t,a,s,p in dust_origins():
        back=-1 if a==RED else 1
        sign=-1 if s=='R' else 1
        yield 'Kick'+str(f)+s,t,p,V((back*.184,sign*.135,0.)),1. if a==RED else .7
    for i in range(2):
        t=mix(T(BRAKE),T(SLIDE_END),(.22,.79)[i])
        yield 'Skid'+str(i),t,skid_origin(t),V((-.18,-.137,0)),.83
    for g,w in [(VENT,1.),(WISP,.52)]:
        for i in range(4):
            yield 'Jet'+str(g)+'_'+str(i),T(g)+i*EXHALE/4,None,None,w
def _puff_mat(label,water):
    mat=bpy.data.materials.new('P_'+label)
    mat.use_nodes=True
    tree=mat.node_tree; nodes=tree.nodes; nodes.clear()
    def make(k,*args):
        n=nodes.new('ShaderNode'+k)
        for i,a in enumerate(args):
            if isinstance(a,bpy.types.NodeSocket):tree.links.new(a,n.inputs[i])
            elif a is not None:n.inputs[i].default_value=a
        return n
    coord=make('TexCoord').outputs[0]
    dist=make('VectorMath',coord,(.5,.5,.5)); dist.operation='DISTANCE'
    fade=make('Math',dist.outputs[1],-2.,1.);fade.operation='MULTIPLY_ADD';fade.use_clamp=True
    noise=make('TexNoise',coord);noise.inputs['Scale'].default_value=4.2
    k=make('Math',noise.outputs[0],fade.outputs[0]);k.operation='MULTIPLY'
    density=make('Math',k.outputs[0],0.)
    density.operation='MULTIPLY';density.name='Fade'
    vol=make('VolumeScatter',(.92,.97,1.,1.) if water else (.74,.612,.491,1.),density.outputs[0])
    make('OutputMaterial',None,vol.outputs[0])
    return mat
def _air_keys():
    for label,born,org,v,w in _cues():
        ob=bpy.data.objects.get('P_LIFE_'+label)
        if ob is None:continue
        ob.animation_data_clear()
        tree=ob.data.materials[0].node_tree;tree.animation_data_clear()
        val=tree.nodes['Fade'].inputs[1]
        start=local(SHOT,born)
        if start>N+1 or now(0)-born>1.65:
            ob.hide_render=True
            continue
        ob.hide_render=False
        keys={float(f) for f,t in frames()}
        keys.update(u for u in (start-1,start,start+.4,start+1) if 0.<u<N+1)
        last=Q()
        for f in _times(keys):
            t=now(f);a=sat((t-born)/1.65)*1.65
            if org is None:
                # Elongate along the changing emission path. Use an axial
                # slice centred between this birth and the next one.
                b=born+min(a,EXHALE/4)
                e0=exhaust(t,born,w<1);e1=exhaust(t,b,w<1)
                p=(e0+e1)*.5
                u=1-math.exp(-a*5.6)
                radius=(.028+.27*u)*w
                scale=V((2*radius,1.9*radius,max(2.4*radius,(e1-e0).length*1.79)))
                q=unit(e0-e1,-X).to_track_quat('Z','Y')
                if q.dot(last)<0:q=-q
                last=q
                ob.rotation_mode='QUATERNION'
                ob.rotation_quaternion=q
                ob.keyframe_insert('rotation_quaternion',frame=f)
                density=9*w*ramp(a,0,.019)*math.exp(-a*4.45)
            else:
                u=1-math.exp(-a*4.2)
                p=org+v*(1.6*u)
                p.z=.014+.131*u
                scale=V((.27+.75*u,.18+.66*u,.097+.26*u))*w
                density=18*w*ramp(a,0,.048)*math.exp(-a*3.4)
            ob.location=p;ob.scale=scale
            val.default_value=density*(1-ramp(a,1.1,1.65))
            val.keyframe_insert('default_value',frame=f)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('scale',frame=f)
        linear(ob);linear(tree)
def dish_factor(y,z,half_width=.111,half_length=.141):
    """Grip-local lateral Y, axial Z measured from grip, not from the bed.
    Centre takes the full dent and the boundary follows only shaft flex."""
    r2=(y/half_width)**2+((z-BED)/half_length)**2
    return max(0.,1.-r2)**2
def shaft_factor(z):
    u=sat((z-(HANDLE-BUTT))/(BED-.141-HANDLE+BUTT))
    return u*u*(3.-2.*u)
def _tension(actor,mat):
    # Two independent modes on a single proxy. The last section of the
    # shaft and all hoop attachments translate together at the throat.
    verts=[];faces=[];load=[]
    def rod(x0,y0,z0,dx,dy,dz,radius,kind):
        n=16; m=8 if kind==0 else 4
        first=len(verts)
        for i in range(n+1):
            t=i/n
            x=x0+t*dx; y=y0+t*dy; z=z0+t*dz
            for j in range(m):
                a=2*pi*j/m
                b=radius*cos(a); c=radius*sin(a)
                verts.append((x+b,y+c,z) if kind!=2 else (x+b,y,z+c))
                load.append((shaft_factor(z),0.) if kind==0 else (1.,dish_factor(y,z)))
            if i:
                for j in range(m):
                    p=first+(i-1)*m+j; q=first+(i-1)*m+(j+1)%m
                    poly=(p,q,q+m,p+m)
                    faces.append(poly if kind!=2 else tuple(reversed(poly)))
    rod(0,0,HANDLE-BUTT-.002,0,0,BED-.141-HANDLE+BUTT+.002,.0035,0)
    for i in range(-6,7):
        s=i/7; t=sqrt(1.-s*s)
        rod(-.00045,s*.111,BED-.141*t,0,0,.282*t,.00045,1)
        rod(-.00135,-.111*t,BED+s*.141,0,.222*t,0,.00045,2)
    obj=_mesh('RACKET','Bed'+actor,verts,faces,mat,(0,0,0),(actor,'GRIP'))
    obj.shape_key_add(name='Neutral')
    for j,(label,d) in enumerate((('Lag',FLEX),('Dish',DENT))):
        key=obj.shape_key_add(name=label,from_mix=False)
        key.slider_min=-2;key.slider_max=2
        for i,(v,w) in enumerate(zip(verts,load)):key.data[i].co.x=v[0]-d*w[j]
def _proxy_keys():
    _air_keys()
    # Simple diagnostic actions for the disposable proxy only.
    for actor in ACTORS:
        ob=bpy.data.objects.get('P_RACKET_LightFrame'+actor)
        net=bpy.data.objects.get('P_RACKET_Bed'+actor)
        if ob and net:
            ob.animation_data_clear()
            keys=net.data.shape_keys
            keys.animation_data_clear()
            for f,t in strike_frames():
                lag,dent=give(actor,t)
                ob.location.x=-lag
                ob.keyframe_insert('location',index=0,frame=f)
                for label,v in [('Lag',lag/FLEX),('Dish',dent/DENT)]:
                    key=keys.key_blocks[label]
                    key.value=v
                    key.keyframe_insert('value',frame=f)
            linear(ob)
            linear(keys)
    ob=bpy.data.objects.get('P_TEAL_Pupil')
    if ob:
        ob.animation_data_clear()
        for f,t in frames():
            w=1.16-.30*ramp(t,T(62),T(74))+.08*ramp(t,T(88),T(114))
            ob.scale=(w,w,1.)
            ob.keyframe_insert('scale',frame=f)
        linear(ob)
    for s,sign in (('A',1),('B',-1)):
        ob=bpy.data.objects.get('P_GRIP_Pincer'+s)
        if ob:
            ob.animation_data_clear()
            for f,t in frames():
                ob.location.y=sign*(.007+jaws(t))
                ob.keyframe_insert('location',index=1,frame=f)
            linear(ob)
    ob=bpy.data.objects.get('P_BIRD_Skirt')
    if ob:
        ob.animation_data_clear()
        for f,t in strike_frames():
            ob.scale=(flare(t),flare(t),1.)
            ob.keyframe_insert('scale',frame=f)
        linear(ob)
    ob=bpy.data.objects.get('P_CORE_Turbine')
    if ob:
        ob.animation_data_clear()
        for f,t in frames():
            ob.rotation_euler.x=fan(t)
            ob.keyframe_insert('rotation_euler',index=0,frame=f)
        linear(ob)
    for s,sign in [('L',1),('R',-1)]:
        ob=bpy.data.objects.get('P_CORE_Door'+s)
        if ob is None:continue
        ob.animation_data_clear()
        for f,t in frames():
            ob.location.y=sign*(.129+door(t))
            ob.keyframe_insert('location',index=1,frame=f)
        linear(ob)
    eye_mat=bpy.data.materials.get('P_Amber')
    if eye_mat:
        node=eye_mat.node_tree.nodes.get('Principled BSDF')
        val=node.inputs['Emission Strength']
        eye_mat.node_tree.animation_data_clear()
        for f,t in frames():
            val.default_value=6.1*eye(t)**2
            val.keyframe_insert('default_value',frame=f)
    for i in range(7):
        ob=bpy.data.objects.get('P_LIFE_Spark'+str(i))
        if ob:
            ob.animation_data_clear()
            if now(N+1)<T(SPIT) or now(0)>T(SPIT+4)+.2:
                ob.hide_render=True
                continue
            ob.hide_render=False
            for f,t in frames():
                p,k=spark(i,t)
                ob.scale=(max(k,.00001),)*3
                ob.location=p
                ob.keyframe_insert('location',frame=f)
                ob.keyframe_insert('scale',frame=f)
            linear(ob)
def _cameras():
    for sid,n in LENGTHS.items():
        name='CAM_'+sid
        data=bpy.data.cameras.new(name)
        o=bpy.data.objects.new(name,data)
        collection('CAMERAS').objects.link(o)
        data.sensor_width=GATE
        data.sensor_fit='HORIZONTAL'
        data.clip_start=.018
        data.clip_end=90
        data.dof.use_dof=True
        data.dof.aperture_blades=9
        samples=[]
        for f in range(n+2):
            p,q,l,d,stop=camera(sid,f)
            samples.append((f,p,q))
            data.lens=l
            data.dof.focus_distance=d
            data.dof.aperture_fstop=stop
            data.keyframe_insert('lens',frame=f)
            data.dof.keyframe_insert('focus_distance',frame=f)
            data.dof.keyframe_insert('aperture_fstop',frame=f)
        keyposes(o,samples);linear(data)

# Replaceable colour and silhouette study. None of this geometry is a mount.
def _mat(label,h,rough=.52,metal=.0,emission=0.):
    m=bpy.data.materials.new('P_'+label);m.use_nodes=True
    rgb=tuple(((int(h[j:j+2],16)/255+.055)/1.055)**2.4 for j in (0,2,4))+(1.,)
    m.diffuse_color=rgb
    b=m.node_tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',rgb),('Roughness',rough),('Metallic',metal),
                ('Emission Color',rgb),('Emission Strength',emission)]:
        b.inputs[k].default_value=v
    return m
def _mesh(id,n,v,faces,mat,p,parent=None,q=None,bevel=0):
    name='P_'+id+'_'+n
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(v,[],faces); mesh.update()
    o=bpy.data.objects.new(name,mesh)
    collection('PROXY_'+id).objects.link(o)
    mesh.materials.append(mat)
    if parent:attach(o,*parent)
    o.location=p
    if q is not None:
        o.rotation_mode='QUATERNION';o.rotation_quaternion=q
    if bevel:
        mod=o.modifiers.new('Break','BEVEL')
        mod.width=bevel;mod.segments=2
        mod.harden_normals=True
    return o
def _box(id,n,p,d,mat,parent=None,q=None,b=0.):
    a,c,h=(v/2 for v in d)
    v=[(x,y,z) for z in (-h,h) for x,y in [(-a,-c),(a,-c),(a,c),(-a,c)]]
    faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    return _mesh(id,n,v,faces,mat,p,parent,q,b)
def _disc(id,n,p,r,h,mat,parent=None,q=None,r2=None,N=20):
    v=[(rr*cos(i*2*pi/N),rr*sin(i*2*pi/N),z) for z,rr in ((-h/2,r),(h/2,r if r2 is None else r2)) for i in range(N)]
    f=[tuple(reversed(range(N))),tuple(range(N,2*N))]
    f+=[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    return _mesh(id,n,v,f,mat,p,parent,q)
def _line(id,n,a,b,w,mat,parent=None):
    a,b=V(a),V(b)
    return _box(id,n,(a+b)/2,(*w,(a-b).length),mat,parent,(b-a).to_track_quat('Z','Y'))
def _proxy():
    for id in IDS:collection('PROXY_'+id)
    red=_mat('Oxide','B8232A',.49,.28)
    teal=_mat('Lagoon','2FA08C',.34,.31)
    blue=_mat('Petrol','1F5F6E',.34,.35)
    pale=_mat('Bone','DFD6BA',.36,.21)
    black=_mat('Steel','262A29',.36,.42)
    white=_mat('Feather','F6F3E7')
    bright=_mat('Chrome','8B9597',.28,.67)
    amber=_mat('Amber','FF872B',.26,0,5)
    mint=_mat('Mint','38E5AF',.24,0,3)
    heat=_mat('Turbine','FF8C28',.28,0,5)
    hot=_mat('Pilot','FFB66E',.25,0,9)
    brass=_mat('Binding','B49A6A')
    floor=_mat('Court','356F51',.305)
    wood=_mat('Runoff','47382C',.46)
    end=_mat('End','253E43')
    shade=_mat('Bay','293431')
    cement=_mat('Cement','65716D')
    plank=_mat('Plank','756958')
    flag=_mat('Flag','702A25')
    def box(n,p,d,m,q=None):return _box(pkg,n,p,d,m,q=q)
    def joint(label,actor,k,p=(0.,0.,0.)):
        ob=bpy.data.objects.new('P_'+pkg+'_'+label,None)
        collection('PROXY_'+pkg).objects.link(ob)
        ob.empty_display_size=.04
        return attach(ob,actor,k,p)
    def stencil(text,p,x,y,scale,m,parent=None):
        # A few simple strips marking the plate sizes and reading direction.
        p=V(p)
        seg=((0,1,1,0),(.5,.5,0,1),(.5,-.5,0,1),
             (0,-1,1,0),(-.5,-.5,0,1),(-.5,.5,0,1),(0,0,1,0))
        for i,digit in enumerate(text):
            for j in {'0':(0,1,2,3,4,5),'9':(0,1,2,3,5,6),'4':(1,2,5,6)}[digit]:
                a,b,c,d=seg[j]
                loc=p+scale*((a+(i-.5)*1.68)*x+b*y)
                size=tuple(scale*(abs(u)*(c+.20)+abs(v)*(d+.20)+.022) for u,v in zip(x,y))
                _box(pkg,'Plate',loc,size,m,parent)
    pkg='FLOOR'
    box('Planks',(0,(BACK+FAR)/2,-.086),(XW*2+.013,FAR-BACK+.015,.162),wood)
    x0,x1,y0,y1=GREEN
    box('Field',(0,(y1+y0)/2,-.003),(x1-x0,y1-y0,.006),floor)
    for s in (1,-1):
        for l,r in PAINT_X:
            box('Cross',(s*(l+r)/2,0,.0002),(STRIPE,6.10,.0004),pale)
        for l,r in PAINT_Y:
            box('Long',(0,s*(l+r)/2,.00051),(13.40,STRIPE,.00038),pale)
        box('Centre',(s*4.34,0,.00048),(4.72,.04,.0002),pale)
    for i in range(50):
        def arcpt(j):
            a=-.60+1.67*j/50
            return ARC[0]+ARC[2]*cos(a),ARC[1]+ARC[2]*sin(a),.0009
        _line(pkg,'Arc',arcpt(i),arcpt(i+1),(.051,.00035),shade)
    pkg='HALL'
    for s in (-1,1):
        box('End',(s*(XW+.14),-1.5,HIGH_Z/2),(.28,29.1,HIGH_Z+.12),end)
        for j in range(41):
            box('Rib',(s*(XW-.049),BACK+.7*j,5.65),(.10,.117,11.3),shade)
    for y in (BACK-.15,FAR+.15):
        box('Wall',(0,y,HIGH_Z/2),(XW*2+.02,.30,HIGH_Z+.12),shade)
    for xyz in WALL_LIGHTS:box('Sconce',xyz,OPAL_SIZE,hot)
    for x in PIERS:
        box('Stem',(x,PIER_Y+PIER_D/2,PIER_TOP/2),(PIER_W,PIER_D,PIER_TOP),cement)
        box('Foot',(x,PLINTH_Y+PLINTH[1]/2,PLINTH[2]/2),PLINTH,cement)
        for d in (-1,1):
            _line(pkg,'Fork',(x,10.43,2.35),(x+d*2.9,10.43,FORK_TOP),(.84,.95),cement)
    box('Gallery',(0,11.55,3.9),(28.6,.4,1.4),cement)
    box('Beam',HEADER,HEADER_SIZE,cement)
    box('Supply',BOX_P1,BOX_SIZE,bright)
    stencil(BAY_NUMBER,BAY_STENCIL,X,Z,.195,shade)
    pkg='BAY'
    box('Door',V(DOOR)+Z*(DOOR_SIZE[2]/2),DOOR_SIZE,black)
    for s in (-1,1):box('DoorGrip',(s*.139,12.49,1.22),(.049,.066,.744),bright)
    box('Locker',V(LOCKER)+Z*(LOCKER_SIZE[2]/2),LOCKER_SIZE,bright)
    for i,(y,z) in enumerate(ROWS):
        for a,b in BLEACHERS:
            if a<0:b-=.71
            if a<0 and i>2:a=RECESS_X
            box('Seat',((a+b)/2,y,z),(b-a,ROW_DEPTH,.108),plank)
            for x in (a+.17,b-.16):box('Leg',(x,y,z/2),(.08,.10,z),black)
        box('Step',(STAIR_X,10.43+.243*i,.21+i*.215),(STAIR_W,.26,.06),plank)
        box('Case',(2.62+.544*(i%2),9.33,.156+.31*(i//2)),(.54,.51,.31),end,rot(i*6-9))
    tip=BANNER_TIP
    _mesh(pkg,'Banner',[(-1,0,7.85),(-1,0,4.04),(0,0,tip),(1,0,4.04),(1,0,7.85)],[(0,1,2,3,4)],flag,(0,9.70,0))
    for x in (-.48,0,.48):_line(pkg,'Mark',(0,9.67,4.91),(x,9.67,5.55),(.12,.02),brass)
    pkg='ROOF'
    x0,x1,y0,y1=SKYLIGHT
    def lid(xa,xb,ya,yb,z):box('Deck',((xa+xb)/2,(ya+yb)/2,z+.105),(xb-xa,yb-ya,.21),shade)
    lid(-XW,XW,BACK,HIGH_Y[0],ROOF_Z);lid(-XW,XW,*HIGH_Y,HIGH_Z)
    lid(-XW,XW,HIGH_Y[1],y0,ROOF_Z)
    lid(-XW,XW,y1,FAR,ROOF_Z)
    lid(-XW,x0,y0,y1,ROOF_Z);lid(x1,XW,y0,y1,ROOF_Z)
    for y in HIGH_Y:
        box('Rise',(0,y,(HIGH_Z+ROOF_Z)/2),(XW*2,.10,HIGH_Z-ROOF_Z),shade)
    for j in range(GRID[0]+1):
        box('Rafter',(x0+j*PANE,(y0+y1)/2,ROOF_Z),(.081,y1-y0,.105),black)
    for j in range(GRID[1]+1):
        box('Cross',((x0+x1)/2,y0+j*PANE,ROOF_Z),(x1-x0,.081,.09),black)
    for j,row in enumerate(PANES):
        for i,r in enumerate(row):
            pane=bpy.data.materials.new('P_Pane_%d_%d'%(i,j))
            pane.use_nodes=True
            nodes=pane.node_tree.nodes
            tr=nodes.new('ShaderNodeBsdfTransparent')
            tr.inputs[0].default_value=(r,r,r,1.)
            pane.node_tree.links.new(tr.outputs[0],nodes.get('Material Output').inputs[0])
            h=PANE/2
            _mesh(pkg,'Pane',[(-h,-h,0),(h,-h,0),(h,h,0),(-h,h,0)],[(0,1,2,3)],pane,
                  (x0+(i+.5)*PANE,y0+(j+.5)*PANE,ROOF_Z+.036))
    pkg='NET'
    for s in (-1,1):
        _disc(pkg,'Post',(0,s*POST_Y,NET_H/2),.02,NET_H,black)
        _disc(pkg,'Base',(0,s*POST_Y,.012),.102,.024,black)
    for j in range(48):
        y=-POST_Y*(1-2*j/48); yy=y+POST_Y/24
        for k in range(12):
            h=BAND/2 if k==0 else BAND+k*.061
            _line(pkg,'Band' if not k else 'Mesh',(0,y,net_z(y)-h),(0,yy,net_z(yy)-h),
                  (.011 if not k else .003,BAND if not k else .005),brass if not k else black)
    for i in range(99):
        y=POST_Y*(i/49-1)
        box('Vertical',(0,y,net_z(y)-.38),(.002,.004,.76),black)
    for actor,coat,body,arms in ((RED,red,'CORE','ARMS'),(TEAL,teal,'JADE','GRIP')):
        big=actor==RED
        def part(k,n,p,d,m,q=None,b=.008):
            return _box(pkg,n,p,d,m,(actor,k),q,b)
        def disc(k,n,p,r,h,m,q=None,N=16):
            return _disc(pkg,n,p,r,h,m,(actor,k),q,N=N)
        pkg=body
        part('PELVIS','Pelvis',(0,0,0),PELVIS_SIZE[actor],coat,b=.033)
        part('CHEST','Torso',(-.036,0,0) if big else (0,0,0),(.269,.535,.386) if big else CHEST_SIZE[actor],black if big else coat,b=.035)
        part('CHEST','Waist',(0,0,-.246),(.113,.134,.201),black)
        for sg in (-1,1):
            _disc(pkg,'Jack',(0,sg*.061,.119),.023,.177,bright,(actor,'PELVIS'))
        disc('PELVIS','Belt',(0,0,.085),.088,.088,black)
        if big:
            disc('CHEST','Fan',(.115,0,.014),.12,.018,heat,rot(0,90),32)
            rotor=joint('Turbine',actor,'CHEST',(.13,0,.014))
            for j in range(10):
                tilt=Q(X,j*2*pi/10)
                blade=_box(pkg,'Vane',tilt@V((0,0,.07)),(.008,.027,.09),black,q=tilt@Q(X,.32))
                blade.parent=rotor
            disc('CHEST','Hub',(.135,0,.014),.035,.015,red,rot(0,90))
            part('CHEST','Pack',BACKPACK,PACK_SIZE,black,b=.04)
            part('CHEST','Radiator',(-.365,0,.038),(.03,.3,.26),red)
            stencil('09',(-.381,0,.046),-Y,Z,.056,pale,(actor,'CHEST'))
            part('CHEST','Collar',(0,0,.226),(.217,.44,.078),bright)
            for side,sgn in (('R',-1),('L',1)):
                door=part('CHEST','Door'+side,(.165,.129*sgn,0),LEAF_SIZE,red,b=.017)
                if side=='R':
                    rib=_box(pkg,'Stripe',(.022,0,-.01),(.002,.242,.034),pale,q=Q(X,-.65))
                else:
                    rib=_box(pkg,'Slot',(.022,.009,-.045),(.002,.136,.02),black)
                rib.parent=door
                part('CHEST','Pod',(.033,.185*sgn,.256),(.173,.074,.134),black)
                for k in range(4):
                    disc('CHEST','Tube',(.11-k*.048,.185*sgn,.325),.021,.087,pale)
                    disc('CHEST','Core',(.11-k*.048,.185*sgn,.372),.015,.008,red)
        else:
            part('CHEST','Back',(-.155,0,.03),(.15,.291,.224),blue,b=.02)
            for k in range(5):part('CHEST','Quill',(-.239,.046*(k-2),.118),(.02,.021,.206),black,rot(0,-47))
        for side,sgn in (('R',-1),('L',1)):
            d=.145 if big else .101
            for k,h in (('THIGH',THIGH[actor]),('SHIN',SHIN[actor])):
                part(k+'_'+side,k,(0,0,-h*.5),(d,d,.313),coat,b=.031)
                disc(k+'_'+side,k+'Pin',(0,0,0),d*.535,d*1.33,black,rot(0,0,90))
                disc(k+'_'+side,'Hub',(0,sgn*d*.67,0),d*.36,.025,pale if big else brass,rot(0,0,90))
            x,y,z=BOOT_SIZE[actor]
            part('BOOT_'+side,'Sole',(0,0,.019),(x,y,.038),pale)
            part('BOOT_'+side,'Boot',(-.015,0,.079),(x*.88,y*.96,z-.018),coat,b=.021)
        pkg=arms
        for side,sgn in (('R',-1),('L',1)):
            k='UPPER_'+side;f='FORE_'+side;h='HAND_'+side
            off=V(SHOULDER[actor]);off.y*=sgn
            disc('CHEST','Bridge',(0,off.y*.755,off.z),.069 if big else .049,.219 if big else .143,black,rot(0,0,90))
            d=.168 if big else .103
            disc(k,'Shoulder',(0,0,0),d*.73,d*1.3,bright,rot(0,0,90))
            part(k,'Cowl',(0,0,-.049),(.289,.256,.212) if big else (.123,.148,.123),coat,b=.042 if big else .02)
            part(k,'Humerus',(0,0,-UPPER[actor]/2),(d*.775,d*.738,UPPER[actor]),black if big else teal,b=.024)
            disc(f,'Elbow',(0,0,0),d*.51,d,bright,rot(0,0,90))
            part(f,'Forearm',(0,0,-FORE[actor]*.53),(d,d*.863,FORE[actor]*.75),coat,b=.026)
            disc(f,'Wrist',(0,0,-FORE[actor]),.044 if big else .029,.109,black)
            if side==RACKET_HAND[actor]:
                part(h,'Grasp',(0,0,0),(d*.811,d*.84,d*.78),coat,b=.029)
            elif big:
                part(h,'Claw',(0,0,0),(.102,.125,.095),black)
                for j in range(3):part(h,'Talon',(.077,.043*(j-1),0),(.112,.025,.043),pale)
            else:
                part(h,'Clamp',(-.059,0,.009),(.046,.099,.041),teal)
                for k,u in (('A',1),('B',-1)):
                    part(h,'Pincer'+k,(-.018,u*.0375,.001),(.085,.014,.012),bright,b=.003)
        pkg=actor
        disc('NECK','Turret',(0,0,.077),.067 if big else .042,.185,black)
        if big:
            part('HEAD','Head',(0,0,0),HEAD_SIZE[actor],coat,b=.046)
            part('HEAD','Front',(.139,0,-.012),(.033,.319,.142),black,b=.015)
            part('HEAD','Brow',(.148,0,.061),(.044,.334,.09),pale,b=.017)
            part('HEAD','Chin',(.146,0,-.087),(.042,.111,.071),coat)
            for i in range(8):part('HEAD','Vent',(-.088+i*.009,0,.131),(.0056,.135+.004*i,.004),black,b=.001)
            stencil('09',(.038,0,.131),Y,-X,.035,pale,(actor,'HEAD'))
            for s in (-1,1):
                part('HEAD','Lamp',(.158,.064*s,-.012),(.012,.086,.037),amber,b=.005)
                for i in range(-2,3):
                    part('HEAD','Grid',(.165,.064*s+i*.015,-.012),(.0016,.0015,.038),black,b=0)
                part('HEAD','Bar',(.165,.064*s,-.011),(.0015,.086,.0017),black,b=0)
                disc('HEAD','Hinge',(0,.171*s,.014),.078,.024,black,rot(0,0,90))
                points=[(-.087,.127*s,.1),(.072,.134*s,.096),(-.106,.208*s,.208)]
                for i,a in enumerate(points):_line(pkg,'Ear',a,points[(i+1)%3],(.019,.021),pale,(actor,'HEAD'))
        else:
            for p,r,h,m,n in ((-.012,.128,.226,teal,6),(.09,.11,.09,black,32),(.133,.094,.01,brass,32),(.139,.078,.007,mint,32),(.144,.031,.01,black,32)):
                disc('HEAD','Pupil' if p==.144 else 'Lens',(p,0,0),r,h,m,rot(0,90),n)
            for s in (-1,1):
                _line(pkg,'Prong',(-.092,0,.091),(-.20,.048*s,.305),(.012,.012),pale if s>0 else teal,(actor,'HEAD'))
        pkg='RACKET'
        rim=pale if big else _mat('SilverEdge','D1DFDC',.40,.30)
        disc('GRIP','Handle',(0,0,HANDLE*.5-BUTT),GRIP_R,HANDLE,black)
        _tension(actor,rim)
        hoop=joint('LightFrame'+actor,actor,'GRIP')
        for j in range(30):
            def ring(i):return (0,.111*sin(2*pi*i/30),BED+.141*cos(2*pi*i/30))
            _line(pkg,'Hoop',ring(j),ring(j+1),(.009,.009),rim).parent=hoop
    # Rounded cork to judge the actual point of support in the floor shot.
    n=24
    profile=[(CORK_R*cos(i*pi/12),CORK_R*(1+sin(i*pi/12))) for i in range(-5,1)]
    profile+=[(CORK_R,CORK_H)]
    v=[(0,0,-COM)]+[(r*cos(2*pi*i/n),r*sin(2*pi*i/n),h-COM)
                     for r,h in profile for i in range(n)]
    faces=[(0,1+(i+1)%n,1+i) for i in range(n)]
    for j in range(len(profile)-1):
        for i in range(n):
            a=1+n*j+i
            b=1+n*j+(i+1)%n
            faces.append((a,b,b+n,a+n))
    faces.append(tuple(range(len(v)-n,len(v))))
    _mesh('BIRD','Cork',v,faces,pale,(0,0,0),('BIRD','COM'))
    _disc('BIRD','Tape',(0,0,.023-COM),.01314,.0045,floor,('BIRD','COM'))
    _disc('BIRD','Skirt',(0,0,.055-COM),.011,.060,white,('BIRD','COM'),r2=SKIRT_R,N=32)
    for i in range(7):
        _box('LIFE','Spark'+str(i),SPARK,(.003,.003,.012),hot)
    for name,birth,p,d,w in _cues():
        _box('LIFE',name,(0,0,0),(1,1,1),_puff_mat(name,p is None))

def setup_shot(shot_id):
    global SHOT,N
    sc=bpy.context.scene
    if SHOT!=shot_id:
        SHOT=shot_id;N=LENGTHS[SHOT]
        _animate()
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start=1;sc.frame_end=LENGTHS[shot_id]
    sc['shot_id']=shot_id
    sc.frame_set(1)
def build_base():
    global SHOT,N
    SHOT=_request();N=LENGTHS[SHOT]
    sc=bpy.context.scene
    sc.render.engine='CYCLES'
    import cuda_setup
    cuda_setup.enable_cuda(sc)
    sc.render.resolution_x,sc.render.resolution_y=MASTER
    sc.render.pixel_aspect_x=sc.render.pixel_aspect_y=1.0
    sc.render.resolution_percentage=100
    sc.render.fps=24;sc.render.fps_base=1
    sc.render.compositor_device='CPU'
    sc.render.use_motion_blur=True
    sc.render.motion_blur_shutter=.5
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.026
    sc.cycles.max_bounces=6
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.volume_bounces=0
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('BASE_Sky')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes['Background']
    bg.inputs[0].default_value=(.64,.792,1.,1.)
    bg.inputs[1].default_value=2.42
    sc.view_settings.exposure=.65
    sun=bpy.data.lights.new('BASE_Sun','SUN')
    sun.energy=6.2;sun.color=(1.,.829,.636);sun.angle=rad(SUN_ANGLE)
    lamp=bpy.data.objects.new('BASE_Sun',sun)
    lamp.location=(8,7,15);lamp.rotation_euler=V(SUN_TO).to_track_quat('Z','Y').to_euler()
    collection('BASE').objects.link(lamp)
    # Big reflected skylight approximating the bounce off the rear wall for
    # ungraded assembly tests. Lighting owns and may replace BASE_* sources.
    bounce=bpy.data.lights.new('BASE_Bounce','AREA')
    bounce.shape='RECTANGLE';bounce.size=13.;bounce.size_y=7.
    bounce.energy=1325;bounce.color=(.669,.831,1.)
    bounce_obj=bpy.data.objects.new('BASE_Bounce',bounce)
    bounce_obj.location=(-1,-6.,5.3)
    bounce_obj.rotation_euler=(V((0,2.,1.4))-bounce_obj.location).to_track_quat('-Z','Y').to_euler()
    collection('BASE').objects.link(bounce_obj)
    _cameras()
    _animate()
    _proxy()
    _proxy_keys()
    setup_shot(SHOT)
