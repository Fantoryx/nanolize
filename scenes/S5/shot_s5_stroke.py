"""RED • one return, measured in metres and story seconds on the film clock.

The fixed-length links are solved before the packages bake their actuators.
The controls at the cut are ordinary samples of this same swing. No frame
handlers or dependence on adjacent shots.
"""
import bisect
import importlib
import json
import math
from pathlib import Path
import sys
import types

import bpy
from mathutils import Vector, Quaternion
import numpy as np

SPAN = (333,481)
MISS, TOUCH = 416,457
# The strike point is a real weave crossing, two mains to the far side
# of the original centre splice. Five crosses tipward puts it 59 mm out.
SEAT_Y, SEAT_Z = -1.5*8.69, 5*11.54  # mm in the frame of the string bed
MAX_REACH = .720
SEAM = {
    'pelvis':((-1.9529338, -0.335, 0.7710657),(0.4036426, 0.0, -1.4711617)),
    'chest':((-1.8944457, -0.2369122, 1.177315),(0.6749629, -0.2501011, -1.964569)),
    'head':((-1.7570086, -0.1200564, 1.6526266),(1.810789, -0.7249712, -2.3756025)),
    'hand':((-1.1672828, -0.7809036, 1.4712909),(-0.3569126, -1.0534524, -2.0747182)),
    'bed':((-0.8997569, -0.6266484, 1.10906),(0.6566047, -0.2241134, -0.9729862)),
    'shaft':((0.5620292, 0.3240656, -0.7609893),(2.1289585, 1.7423033, 2.3140905)),
    'face':((0.8116787, -0.039159, 0.5827901),(-1.4381407, -2.4759619, 1.8367766)),
    'cork':((-0.6010575, -0.6139555, 1.7607746),(-1.6798972, 0.1140833, -5.3768153)),
}
_CLOCK = ((299,1/3.5),(337,1/3.5),(339,1/2.7),(349,1/2.7),(360,.125),
          (490,.125),(500,.22),(544,.22),(554,.20))
# Keep the established eases and their integrals from the save onwards.
_TAIL = ((.30,554,618),(.50,609,619))


def rate(film):
    if film < 299:
        return 1.
    for (a,r),(b,s) in zip(_CLOCK,_CLOCK[1:]):
        if film<b:
            return r+(s-r)*(film-a)/(b-a)
    r=.20
    for delta,a,b in _TAIL:
        u=min(1.,max(0.,(film-a)/(b-a)))
        r+=delta*u*u*(3-2*u)
    return r


def story(film):
    if film<299:
        return (film-1)/24.
    ticks=298.
    for (a,r),(b,s) in zip(_CLOCK,_CLOCK[1:]):
        h=min(film,b)-a
        ticks+=h*(r+.5*(s-r)*h/(b-a))
        if film<=b:
            return ticks/24.
    ticks+=.20*(film-554)
    for delta,a,b in _TAIL:
        if film<=a:
            break
        u=min(1.,(film-a)/(b-a))
        ticks+=delta*((b-a)*u**3*(1-.5*u)+max(0.,film-b))
    return ticks/24.


_BREAKS=tuple(story(f) for f,_ in _CLOCK)


def _film(t):
    if t<_BREAKS[0]:
        return t*24+1
    i=bisect.bisect_right(_BREAKS,t)-1
    if i<len(_CLOCK)-1:
        a,r=_CLOCK[i]
        b,s=_CLOCK[i+1]
        h=24*(t-_BREAKS[i])
        return a+2*h/(r+math.sqrt(r*r+2*(s-r)*h/(b-a)))
    if t>=story(619):
        return 619+(t-story(619))*24
    a,b=554.,619.
    for _ in range(44):
        m=(a+b)*.5
        if story(m)<t:a=m
        else:b=m
    return (a+b)*.5


# Evaluated before the tables of contact times and the package defaults.
_TIMING = """T5=298/FPS
HIT=INSERT=457
PICKUP=554
GROUND=641
SMASH=T(HIT)
SAVE=T(PICKUP)
LAND=T(GROUND)
def story(sid,f): return T(film(sid,f))
def speed(sid,f): return _rate(film(sid,f))
def local(sid,t): return round(_film(t)-START[sid]+1,9)
def now(f): return story(SHOT,f)
def frames(step=1):
    for f in range(0,N+1,step): yield f,now(f)
    yield N+1,now(N+1)
"""

# The gathering steps and draw of the bow.
ROOTS = (
    (296, -2.93, -0.22, 0.835, -30, -34, 2, -6, 0.009),
    (299, -2.8, -0.26, 0.81, -22, -42, 18, -14, 0.012),
    (304, -2.755, -0.275, 0.765, -20, -46, 20, -16, 0.02),
    (309, -2.725, -0.285, 0.695, -20, -48, 20, -17, 0.03),
    (313, -2.7, -0.29, 0.66, -20, -48, 20, -18, 0.035),
    (317, -2.668, -0.295, 0.645, -20, -47, 20, -17, 0.035),
    (321, -2.63, -0.3, 0.66, -20, -46, 18, -15, 0.03),
    (325, -2.588, -0.303, 0.705, -19, -45, 13, -11, 0.02),
    (329, -2.54, -0.306, 0.78, -18, -44, 6, -6, 0.012),
    (333, -2.488, -0.31, 0.884, -17, -45, -2, -2, 0.005),
    (337, -2.435, -0.313, 1.02, -16, -46, -8, 0, 0),
    (349, -2.3, -0.32, 1.35, -14, -48, -5, 1, 0),
    (363, -2.17, -0.325, 1.5, -12, -44, -1, 0, 0),
    (383,-2.154,-.329,1.37,-10,-32,6,-5,.003),
    (397,-2.104,-.33,1.261,-4,-13,10,-10,.004),
    (404,-2.069,-.333,1.18,0,-3,12,-11,.004),
    (412,-2.041,-.335,1.067,5,15,15,-13,.003),
    (416,-2.027,-.335,1.013,8,23,17,-13,.001),
    (420,-2.012,-.335,.955,10,27,16.4,-13,0),
    (425,-1.976,-.335,.87,13,31,16,-12,0),
    (432,-1.954,-.335,.775,16,36,18.7,-8,.022),
    (438,-1.944,-.335,.740,17,38,20,-6,.035),
    (445,-1.939,-.335,.72,17.5,39,21,-5,.042),
    (457,-1.936,-.334,.715,18,40,21,-3,.048),
    (469,-1.934,-.332,.725,18,40,19,-1.8,.042),
    (481,-1.930,-.33,.740,17,39,17,-1,.031),
    (495,-1.912,-.324,.762,16,38,16,0,.026),
    (505,-1.863,-.318,.765,15,37,17,1,.028),
)

SWING = (
    (299, (-3.577, -0.6, 1.241), (-0.5, 0.0, 0.866), (0.15, -1, 0.1)),
    (304, (-3.531, -0.61, 1.125), (-0.788, 0.0, 0.616), (0.12, -1, 0.25)),
    (310, (-3.488, -0.6, 0.953), (-0.994, -0.017, 0.105), (0.08, -0.75, 0.65)),
    (316, (-3.432, -0.609, 0.883), (-0.987, -0.034, -0.156), (0.05, -0.55, 0.83)),
    (322, (-3.402, -0.615, 0.979), (-0.99, 0.0, 0.139), (0.08, -0.8, 0.6)),
    (328, (-3.363, -0.607, 1.195), (-0.848, 0.0, 0.53), (0.12, -1, 0.25)),
    (334, (-3.318, -0.574, 1.431), (-0.629, 0.0, 0.777), (0.15, -1, 0.1)),
    (341, (-3.181, -0.56, 1.839), (-0.342, 0.0, 0.94), (0.18, -1, 0.05)),
    (349, (-2.962, -0.574, 2.177), (-0.104, 0.004, 0.995), (0.2, -1, 0.0)),
    (358, (-2.716, -0.604, 2.33), (-0.53, 0.0, 0.848), (0.35, -0.75, 0.5)),
    (367, (-2.592, -0.624, 2.36), (-0.891, 0.0, 0.454), (0.45, -0.35, 0.82)),
    (376, (-2.461, -0.651, 2.359), (-1.0, 0.0, 0.0), (0.0, -0.55, 0.83)),
)

FREE = (
    (299, 0.433, 0.259, -0.36),
    (306, 0.445, 0.331, -0.228),
    (313, 0.41, 0.343, -0.127),
    (319, 0.39, 0.344, -0.0),
    (325, 0.379, 0.365, 0.16),
    (330, 0.388, 0.369, 0.313),
    (336, 0.432, 0.393, 0.349),
    (349, 0.397, 0.406, 0.41),
    (361, 0.478, 0.401, 0.317),
    (373, 0.568, 0.357, 0.2),
    (385,.605,.25,.118), (391,.621,.175,.051),
    (396,.499,.145,-.144), (400,.303,.165,-.329),
    (405,-.072,.247,-.442), (409,-.384,.352,-.353),
    (414,-.576,.378,-.189), (420,-.584,.406,-.103),
    (426,-.573,.43,-.068), (432,-.551,.461,-.049),
    (442,-.496,.51,-.055),
    (457,-.448,.508,-.114), (481,-.420,.448,-.226), (505,-.337,.37,-.318),
)
LOOK = (
    (299,47,-34,-4), (310,54,-34,-3), (330,43,-34,1), (355,33,-34,2),
    (370,24,-34,0), (384,14,-30,5), (396,-6,-28,10), (404,-21,-23,13),
    (412,-42,-17,15), (419,-53,-11,15), (425,-57,-7,15),
    (432,-60,-6,14), (440,-62,0,12), (447,-61,6,10), (454,-59,15,9),
    (459,-58,17,8), (469,-55,9,6), (481,-51,5,3), (505,-43,2,1),
)
# Take up the shoulder guard rotation over a longer arc than the wrist.
# Its inertia keeps the cuff clear of the rising edge through the roll.
SHELL = (
    (299,17),(325,2),(341,6),(349,64),(356,97),(365,105),(375,96),(384,89),
    (390,98),(395,122),(404,170),(411,201),(416,220),(422,243),(428,267),
    (432,285),(438,312),(448,349),(470,410),(495,408),
)
# Open the free shoulder cover around its bearing as the elbow lifts.
COVER = (
    (299,94), (307,136), (316,172), (320,168), (325,135), (330,111),
)

# Heel up on approach. Film frame, x, z, degrees toe down.
STRIDE = (
    (296,-3.012,.218,34), (299,-3,.197,28), (301,-2.989,.182,24),
    (303,-2.943,.156,20), (305,-2.896,.121,15), (307,-2.850,.078,10),
    (309,-2.816,.029,4), (310,-2.815,0,0),
)
# Sole offsets relative to the moving pelvis, in the sagittal plane.
AIR_L = (
    (329,.27,-.69,35), (334,.20,-.64,48), (341,-.125,-.52,80),
    (349,-.43,-.29,109), (357,-.504,-.12,128), (367,-.58,-.02,138),
    (383,-.71,-.184,115), (395,-.775,-.343,85),
    (405,-.744,-.463,64), (417,-.713,-.543,48),
    (425,-.702,-.537,36), (432,-.645,-.527,27),
    (440,-.5,-.584,20), (448,-.294,-.683,17),
)
AIR_R = (
    (337,-.33,-.88,60), (343,-.30,-.86,62), (349,-.15,-.83,58),
    (357,-.02,-.80,58), (367,.10,-.77,54),
    (383,.276,-.78,36), (393,.355,-.814,26),
    (404,.372,-.861,10), (412,.388,-.87,-3),
    (419,.404,-.865,-9), (425,.419,-.843,-10),
)

def _copy(name, path, edits, initial=None):
    text = Path(path).read_text(encoding='utf-8')
    for old,new in edits:
        if text.count(old)!=1:
            raise ValueError('Expected one %r in %s' % (old,name))
        text = text.replace(old,new)
    mod = types.ModuleType(name)
    if initial: mod.__dict__.update(initial)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(text,str(path),'exec'), mod.__dict__)
    return mod


def _take(rows, first, last, new):
    return tuple(sorted([r for r in rows if not first<=r[0]<=last]+list(new)))


_PATCH=(
    ('    SHOT=_request();N=LENGTHS[SHOT]', '    SHOT=_request();N=max(LENGTHS[SHOT],482-START[SHOT])'),
    ("TOFF=343", "TOFF=337"),
    ("TOUCHDOWN=506", "TOUCHDOWN=425"),
    ("a in (340,343,539)", "a in (329,337,539)"),
    ("(340,RED,'L'),(343,RED,'R')", "(329,RED,'L'),(337,RED,'R')"),
    ("(HIT,RED,'smash',(-1.535,-.783,2.9424))","(HIT,RED,'push',(-.792,-.601,1.080))"),
    # Soften the travel limit as the long leg extends in the air.
    # The tilted pelvis otherwise forces a snap to straight at the stop.
    ("        v=hip-ankle\n        if v.length>length:", """        v=hip-ankle
        if actor==RED and s=='R' and air and T(355)<t<T(425):
            radius=.838
            excess=v.length-(radius-.014)
            if excess>0:
                length=radius-.014*math.exp(-excess/.014)
        if v.length>length:"""),
    # Solve the airborne soles from the same launch parabola as the hips.
    ("    feet={s:foot(actor,s,t) for s in 'RL'}", ""),
    ("    qp,q=rot(yaw),rot(turn,pitch,lean)", """    if actor==RED:
        arch=_arch(t)
        turn,pitch,lean=turn+10*arch,pitch+4*arch,lean+10*arch
    qp,q=rot(yaw),rot(turn,pitch,lean)"""),
    ("    # Preserve ground contacts,", """    if actor==RED:
        qp=_pelvis(t,yaw,pitch,lean)
    feet={s:foot(actor,s,t) for s in 'RL'}
    # Preserve ground contacts,"""),
    # Open the supporting knee over its toe as the ankle extends.
    # Then send the folded knee clear of the long leg in profile.
    ("        thigh,shin,end=ik(", """        if actor==RED and s=='L':
            hint=Q(unit(ankle-hip),rad(-31*_fold(t)))@hint
        elif actor==RED:
            push=ramp(t,T(327),T(338))*(1-ramp(t,T(338),T(345)))
            hint=Q(unit(ankle-hip),rad(26*push))@hint
        thigh,shin,end=ik("""),
    # The pitch hinge travels with the neck. Counter-rotate the head
    # at that hinge to keep the bank and line of sight from LOOK.
    ("    hc=V(HEAD[actor])-V(NECK[actor])", """    if actor==RED:
        advance=20*ramp(track(ROOTS[actor],t)[5],12,19)*(1-ramp(t,T(379),T(409)))
        advance+=19*ramp(t,T(418),T(441))*(1-ramp(t,T(459),T(493)))
        pin=V((-.026,0,.027))
        fork=nq@rot(0,advance)
        neck+=nq@pin-fork@pin
        nq=fork
    hc=V(HEAD[actor])-V(NECK[actor])"""),
    ("            pole=pole.lerp(V((-.63,-1.,-.55)),weight)", """            pole=pole.lerp(V((-.63,-1.,-.55)),weight)
            open_elbow = 16*ramp(t,T(415),T(422))*(1-ramp(t,T(424),T(434)))
            pole=Q(unit(g-shoulder),rad(open_elbow))@pole"""),
    # Lead the lift with the free elbow, then turn the forearm up.
    ("            pole=q@(Y.cross(local_vec)+sign*.19*Y)", """            pole=q@(Y.cross(local_vec)+sign*.19*Y)
            if actor==RED:
                load=(92+26*ramp(t,T(298),T(312)))*(1-ramp(t,T(315),T(338)))
                pole=Q(unit(g-shoulder),rad(load))@pole"""),
)


def _counterweight(B):
    T,ramp = B.T,B.ramp
    reach = B.free_hand
    grip = B.grip

    def racket_hand(actor,t):
        p,q = grip(actor,t)
        if actor==B.RED and T(365)<t<T(381):
            # Show the bed as the wrist rolls back past horizontal.
            q = q@B.rot(B.curve(t,(365,0),(378,-21),(381,0)))
        return p,q

    def free_hand(actor,t,shoulder,q):
        g,r = reach(actor,t,shoulder,q)
        if actor==B.RED:
            g.z += (.063+.053*ramp(t,T(299),T(316)))*(1-ramp(t,T(318),T(352)))
            reach_up = ramp(t,T(328),T(343))*(1-ramp(t,T(349),T(361)))
            g = shoulder+B.rot(0,5*(B._arch(t)-reach_up))@(g-shoulder)
            # The claw crosses the folded leg on the far side. Keep the
            # horizontal and vertical marks, arc out in depth to clear it.
            g.y += .066*ramp(t,T(394),T(401))*(1-ramp(t,T(402),T(410)))
        return g,r

    B.free_hand = free_hand
    B.grip = racket_hand


def _stance(B):
    T, ramp = B.T, B.ramp
    old_foot = B.foot
    low, high = T(B.TOFF), T(B.TOUCHDOWN)
    root = B.ROOTS[B.RED]

    # Pelvis follows the opening shoulders as the legs pass.
    def arch(t):
        return ramp(t,T(328),T(349))*(1-ramp(t,T(367),T(395)))

    def fold(t):
        return ramp(t,T(341),T(365))*(1-ramp(t,T(370),T(395)))

    def pelvis(t,yaw,pitch,lean):
        # Right hip low during the incoming step. The left side then
        # unloads and both are free once the right toe leaves the boards.
        single = (1-ramp(t,T(306),T(311))) - ramp(t,T(326),T(332))*(1-ramp(t,T(333),T(337)))
        lean_in=.45*(1-ramp(t,T(481),T(510)))
        return B.rot(yaw+7*fold(t), lean_in*pitch, lean_in*lean + 4*single)

    def centre(t):
        x,_,z = B.track(root,t)[:3]
        if low<=t<=high:
            u = (t-low)/(high-low)
            x = B.mix(-2.435,-1.976,u)
            z = B.jump_z(t,B.TOFF,B.TOUCHDOWN,B.mix(1.02,.87,u))
        else:
            for a,b,landing,dv in B._transitions(B.RED):
                if a<t<b and not landing:
                    u = (t-a)/(b-a)
                    d = -u*u*(1-u)*(b-a)
                    x,z = x+d*dv.x, z+d*dv.z
        return x,z

    # The chevron on the wearing surface ends a little short of the
    # 165 mm casting. Pivot on rubber and keep the toe fixed in world space.
    flat = {'R':(STRIDE[-1][1],-.43,-28),'L':(-2.30,-.16,-6)}
    rises = ((322,0),(324,7),(326,17),(328,29),(329,35),(330,40))
    def rock(side,angle):
        x,y,yaw = flat[side]
        q = B.rot(yaw,angle)
        # Two facets of the actual beveled tread. Transfer support at the
        # angle where both touch without slipping either point on the floor.
        toe = Vector((.153765 if side=='R' else .153855,0,0))
        p = Vector((x,y,0)) + B.rot(yaw)@toe - q@toe
        if angle>22.5:
            edge = Vector((.0016263,0,.0006737))
            p += B.rot(yaw,22.5)@edge - q@edge
        return p,q

    def lift(side,t):
        if side=='L':
            return rock(side,B.track(rises,t)[0])
        return rock(side,60*B.sat((t-T(328.5))/(low-T(328.5)))**1.40)

    flight={}
    for side,marks in (('L',AIR_L),('R',AIR_R)):
        first,_,_,angle=marks[0]
        t=T(first)
        x,z=centre(t)
        p,q=lift(side,t)
        flight[side]=t,((first,p.x-x,p.z-z,angle),)+marks[1:],p.y

    # Roll in place about the first tread block to meet the floor.
    def plant(side,angle):
        x,y,yaw,edge = (-1.554,-.45,11,-.15491) if side=='R' else (-2.25,-.12,30,.153855)
        q=B.rot(yaw,angle)
        r=Vector((edge,0,0))
        return Vector((x,y,0)) + B.rot(yaw)@r - q@r,q

    def foot(actor,side,t):
        if actor!=B.RED or t<T(296) or t>=T(453):
            return old_foot(actor,side,t)
        if side=='R':
            if t<T(310):
                x,z,angle=B.track(STRIDE,t)
                return Vector((x,-.43,z)),B.rot(-28,angle)
            if t>=high:
                u=B.sat((t-high)/(T(428)-high))
                return plant('R',-10*(1-u)*(1-.27*u))
        elif t>=T(448):
            return plant('L',17*(1-ramp(t,T(448),T(453))))
        off,air,y0=flight[side]
        if t<=off:
            return lift(side,t)
        dx,dz,angle=B.track(air,t)
        x,z=centre(t)
        k=fold(t)
        if side=='R':
            y=B.mix(y0,-.43,ramp(t,off,T(347)))-.02*ramp(t,T(375),T(416))
            yaw=B.mix(-28,11,ramp(t,off,T(417)))-16*k
        else:
            dx-=.013*k
            y=B.mix(y0,-.12,ramp(t,T(415),T(448)))-.145*k
            yaw=B.mix(-6,12,ramp(t,off,T(425)))+18*ramp(t,T(425),T(448))+18*k
        span=T(341.5 if side=='R' else 334)-off
        u=B.sat((t-off)/span)
        tail=u*(1-u)**2*span
        if side=='R':
            angle+=790*tail
            dz-=.05*tail
        else:
            angle+=480*tail
            dx-=.055*tail
            dz-=.43*tail
        p=Vector((x+dx,y,z+dz))
        if side=='R' and t>T(416):
            heel,_=plant(side,angle)
            # Don't ease the boot to a hover. Keep the vertical speed
            # of the falling pelvis right up to first rubber contact.
            w=ramp(t,T(416),high)
            p.x=B.mix(p.x,heel.x,w)
            p.z=B.mix(p.z,z-.87+heel.z,w)
        if side=='L' and t>T(425):
            toe,_=plant(side,angle)
            w=ramp(t,T(432),T(448))
            p.x=B.mix(p.x,toe.x,w)
            p.z=B.mix(p.z,toe.z+2.50*(T(448)-t),w)
        return p,B.rot(yaw,angle)

    B._pelvis=pelvis
    B._arch=arch
    B._fold=fold
    B.foot=foot


def _spline(rows):
    # Natural cubic. The derivatives of the wrist, shaft and face are
    # continuous across 432, also where the shaft goes through level.
    a=np.array(rows,dtype=float)
    t=np.array([story(f) for f in a[:,0]])
    y=a[:,1:]
    h=np.diff(t)
    m=np.eye(len(t))
    i=np.arange(1,len(t)-1)
    m[i,i-1],m[i,i],m[i,i+1]=h[:-1],2*(h[:-1]+h[1:]),h[1:]
    r=np.zeros_like(y)
    r[1:-1]=np.diff(np.diff(y,axis=0)/h[:,None],axis=0)
    d=np.linalg.solve(m,r)
    def at(x):
        k=min(len(h)-1,max(0,bisect.bisect_right(t,x)-1))
        v=(x-t[k])/h[k]
        u=1-v
        return u*y[k]+v*y[k+1]+h[k]**2*((u**3-u)*d[k]+(v**3-v)*d[k+1])
    return at


def _bird(B):
    # The measured approach spans 1.35 s ending at contact on film frame 457.
    # Store the time origin with that arc, so incoming(), contact() and
    # the sampled pose all see the same terminal velocity.
    c=Vector(B.STROKES[5][3])
    approach=B._arc(Vector((3.32,-.88,3.29)),c,1.35)
    offset=1.35-(B.SMASH-B.CONTACT_TIMES[4])
    B._ARCS[4]=lambda dt:approach(dt+offset)
    B._ARCS[5]=B._arc(c,Vector(B.STROKES[6][3]),B.SAVE-B.SMASH)
    shuttle=B.shuttle
    inc=B.incoming(5)
    # Parallel transport of the upright feather cone after the soft lift.
    # Rotate the long way past horizontal in the court plane, keeping
    # spin independent of the slow pitch-over. No recoil or overshoot.
    start=shuttle(B.SMASH-1.e-7)[1]
    a0=math.atan2(inc.x,inc.z)
    def turn(t):
        if not B.SMASH<=t<B.SAVE:
            return shuttle(t)
        p,v=B.flight(5,t)
        target=-v.normalized()
        dt=t-B.SMASH
        u=(t-B.SMASH)/(B.T(497)-B.SMASH)
        w=B.smooth(u+.845*u*u*(1-u)) if u<1 else 1.
        if w<1:
            a1=math.atan2(target.x,target.z)
            a=B.mix(a0,a1,w)
            y=B.mix(inc.y,target.y,w)
            r=math.sqrt(1-y*y)
            z=Vector((r*math.sin(a),y,r*math.cos(a)))
        else:
            z=target
        return p,inc.rotation_difference(z)@start@Quaternion(B.Z,2*math.pi*3.3*dt)
    B.shuttle=turn
    B._roll.cache_clear()
    # The cap slides onto the last few crosses of the mesh. Flex follows
    # the pressure pulse, with a small and slower elastic recovery.
    give,flare=B.give,B.flare
    def yield_at(actor,t):
        if actor==B.RED and abs(t-B.SMASH)<.15:
            a=(t-B.SMASH)*1000.
            lag=B.pchip(((-4.,0.),(-1.4,.00039),(0.,.0011),(2.,.00127),
                         (12.,-.00031),(26.,.00008),(38.,0.)),a)[0]
            return lag,.0022*(1.-B.smooth(abs(a)/(1.42 if a<0 else 2.25)))
        return give(actor,t)
    B.give=yield_at
    B.flare=lambda t:1.+(flare(t)-1.)*(.049 if abs(t-B.SMASH)<.1 else 1.)
    contact=B.contact
    def touch(i):
        if i!=5:return contact(i)
        q=B.basis((.66,.44,-.61),(.67,.061,.742))
        n=q@B.X
        centre=c-inc*(B.COM-1.4*B.CORK_R)
        # Aim halfway across a splice. Account for the NYLON radius,
        # the round leather off axis, and the elastic seating of each.
        hit=centre-n*(B.CORK_R*1.4+.0003025-.00048)
        grip=hit+n*sum(yield_at(B.RED,B.SMASH))-q@Vector((0,SEAT_Y*.001,B.BED+SEAT_Z*.001))
        return grip,q,hit
    B.contact=touch


def _sweep(B):
    # Grip point, shaft and continuous up-face. Use a single turn, long
    # through the miss. Recover a few centimetres from the low point.
    g,q,_=B.contact(5)
    rows=(
        (367,-2.569,-.624,2.348,-.891,0,.454,.45,-.35,.82),
        (376,-2.493,-.651,2.375,-.97,-.103,-.072,0,-.88,.45),
        (383,-2.521,-.682,2.375,-.88,-.276,-.384,.094,-.97,.23),
        (389,-2.500,-.684,2.384,-.843,-.408,-.391,.344,-.926,-.066),
        (394,-2.394,-.67,2.45,-.78,-.578,-.206,.518,-.828,-.24),
        (398,-2.239,-.643,2.508,-.72,-.666,.185,.394,-.595,-.667),
        (402,-1.97,-.622,2.49,-.474,-.683,.557,-.211,-.539,-.815),
        (406,-1.69,-.63,2.41,-.02,-.55,.835,-.77,-.486,-.445),
        (410,-1.43,-.661,2.28,.495,-.324,.824,-.819,-.561,.282),
        (414,-1.222,-.669,2.09,.856,-.129,.515,-.437,-.559,.698),
        (418,-1.1,-.704,1.871,1.,.085,-.022,.063,-.556,.824),
        (422,-1.087,-.731,1.68,.84,.19,-.51,.54,-.38,.75),
        # The head comes round under the cork. A short constant-speed
        # portion of this turn straddles the cut, with no hold at either end.
        (426,-1.1214,-.7511,1.5611,.6235,.2511,-.7374,.79,-.148,.61),
        (429,-1.1503,-.7647,1.5105,.5482,.2889,-.7791,.83,-.034,.564),
        (431,-1.1628,-.7733,1.4876,.5453,.3085,-.7715,.826,-.024,.57),
        (434,-1.1690,-.7897,1.4555,.5824,.3400,-.7452,.805,-.057,.59),
        (436,-1.1692,-.8021,1.4378,.6011,.3602,-.7190,.79,-.083,.61),
        (439,-1.1647,-.8159,1.4266,.6126,.3804,-.7008,.78,-.105,.62),
        (444,-1.15182,-.83347,1.42886,.603,.40,-.688,.758,-.12292,.641),
        (448,-1.14569,-.84843,1.42094,.612,.421,-.67,.749,-.10208,.664),
        (452,-1.16008,-.85430,1.38781,.633,.446,-.645,.718,-.01524,.695),
        (455,g.x-.011,g.y+.002,g.z-.003,.647,.451,-.622,.693,.04112,.729),
        (457,*g,*(q@B.Z),*(q@B.X)),
        (460,g.x+.014,g.y-.012,g.z+.002,.684,.428,-.590,.64,.06844,.767),
        (464,-1.13861,-.86919,1.37442,.75,.381,-.541,.58,.04664,.81),
        (469,-1.13940,-.86521,1.36170,.80,.35,-.486,.53,-.06028,.85),
        (475,-1.125,-.862,1.332,.825,.35,-.428,.476,-.04,.88),
        (481,-1.14,-.87,1.295,.82,.39,-.42,.46,-.02,.89),
        (489,-1.165,-.87,1.261,.84,.38,-.38,.45,-.08,.89),
        (497,-1.178,-.838,1.220,.84,.38,-.404,.47,-.11,.89),
        (505,-1.172,-.764,1.135,.79,.36,-.515,.57,-.14,.81),
        (513,-1.073,-.575,1.063,.68,.32,-.66,.71,-.11,.70),
        (522,-1.028,-.311,1.0,.60,.32,-.75,.77,-.10,.64))
    path=_spline(rows)
    # The stock control rows have their origin at the middle of the
    # handle, 26 mm beyond this hand's centre of rotation.
    marks=[(r[0],tuple(Vector(r[1:4])+(.080-B.BUTT)*Vector(r[4:7]).normalized()),
            r[4:7],r[7:10]) for r in rows if r[0]>376]
    B._SWINGS[B.RED]=_take(B._SWINGS[B.RED],296,524,SWING+tuple(marks))
    original=B.grip
    def grip(actor,t):
        if actor!=B.RED or not B.T(299)<=t<B.T(522):
            return original(actor,t)
        if t<=B.T(369):
            # Keep the gathering steps. The same physical extension
            # stop also takes up the last two mm of the crouch.
            g,q=original(actor,t)
        else:
            v=path(t)
            g=Vector(v[:3]); q=B.basis(v[3:6],v[6:9])
            w=B.ramp(t,B.T(369),B.T(379))*(1-B.ramp(t,B.T(505),B.T(522)))
            if w<1.:
                p,r=original(actor,t)
                g=p.lerp(g,w)
                q=r.slerp(q,w)
        _,_,c,r,_=B.place(actor,t)
        s=c+r@Vector((0,-B.SHOULDER[actor][1],B.SHOULDER[actor][2]))
        d=g-s
        limit=MAX_REACH-.00005
        # Ease into the extension stop. The hinge takes up load as the
        # racket passes below the cork, with a wider release than attack.
        margin=.002+.005*B.ramp(t,B.T(369),B.T(393))+.010*B.ramp(t,B.T(415),B.T(420))
        if d.length>limit-margin:
            length=limit-margin*math.exp((limit-margin-d.length)/margin)
            g=s+d.normalized()*length
        return g,q
    B.grip=grip


def edit(base):
    code=Path(base.__file__).read_text()
    timing=code[code.index('# Film clock.'):code.index('# Model space')]
    B=_copy('base',base.__file__,((timing,_TIMING+'\n'),)+_PATCH,
            dict(T=story,_rate=rate,_film=_film))
    red=B.RED
    B.ROOTS[red]=_take(B.ROOTS[red],296,506,ROOTS)
    B.STEPS[red,'R']=_take(B.STEPS[red,'R'],343,343,(
        (299,310,STRIDE[-1][1],-.43,-28,.13),(337,428,-1.554,-.45,11,.74)))
    B.STEPS[red,'L']=_take(B.STEPS[red,'L'],294,340,(
        (291,298,-2.30,-.16,-6,.08),(329,453,-2.25,-.12,30,.87)))
    B._FREE[red]=_take(B._FREE[red],296,505,FREE)
    B.LOOK[red]=_take(B.LOOK[red],296,506,LOOK)
    _stance(B)
    _counterweight(B)
    _bird(B)
    _sweep(B)
    return B


def _drop(name):
    col=bpy.data.collections.get(name)
    if col is not None:
        for ob in list(col.all_objects):
            bpy.data.objects.remove(ob,do_unlink=True)
        for c in list(col.children_recursive):
            bpy.data.collections.remove(c)
        bpy.data.collections.remove(col)


def _pressure(y,z):
    # The working patch is five crosses tipward of the geometric centre.
    # Move both strands together, feathering out into the grommet channel.
    r2=(y/106.5)**2+((z-476)/136.5)**2
    if r2>=1.:return 0.
    rr=(y-SEAT_Y)**2+(z-476-SEAT_Z)**2
    origin=(SEAT_Y/106.5)**2+(SEAT_Z/136.5)**2
    return math.log1p(43*(1-r2)**2/(rr+43)*240)/math.log1p(240*(1-origin)**2) if rr>8 else 1.


def _armour(mod,B):
    later=tuple((f,v+360 if f>496 else v) for f,v in mod.ROLL_R)
    mod.ROLL_R=_take(later,301,496,SHELL)
    mod.ROLL_L=_take(mod.ROLL_L,299,330,COVER)


def rebuild(base,sid,more=None):
    """Load the independent take in memory and let the packages bake normally.
    Extra samples after the wide's out point give a checkable overlap without
    changing the film range, shutter, or the active camera.
    """
    here=Path(base.__file__).parent
    for name in list(sys.modules):
        if name.startswith('region_') or name in ('finish','motion','surface','look'):
            del sys.modules[name]
    B=edit(base)
    B._request=lambda:sid
    if more is not None:more(B)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B.build_base()
    for r in json.loads((here/'regions.json').read_text()):
        key=r['id'].upper()
        name='region_'+key.lower()
        path=here/(name+'.py')
        if key=='RED':
            mod=_copy(name,path,(('B.T(343)','B.T(337)'),('B.T(506)','B.T(425)'),
                                 ('B.T(524)','B.T(448)'),
                ("    # Short C-shaped fork, pitched servo and guarded service elbow.",'''    # The yoke takes the shock. The flat yaw bearing stays
    # seated on top of the pack throughout the dip.
    plate=g.spawn(mat)
    plate.parent=B.anchor(B.RED,'CHEST')
    B.keyposes(plate,[(f,V(B.NECK[B.RED]),B.rot(B.track(B.LOOK[B.RED],t)[0]))
                      for f,t in B.frames()])
    g=Unit('Turret_Fork',neck)'''),
                ("foot=Unit('Turret_Clevis',neck)","foot=Unit('Turret_Clevis',plate)"),
                ("empty('Turret_Heel',neck,a)","empty('Turret_Heel',plate,a)")))
        elif key=='ARMS':
            mod=_copy(name,path,(
                ('rx(B.track(CLAW_ROLL,t)[0])',
                 'rx(B.track(CLAW_ROLL,t)[0]+B.curve(t,(321,0),(335,-16),(347,-25),(365,-42),(376,-44),(384,-32),(395,0)))'),
                ('return -.32*(g@Y).x*(1.-B.ramp(flex.z,.22,.55))',
                 '''u=B.now(f)
            turn=B.curve(u,(403,0),(415,0),(418,2),(430,27),(449,17),(470,14),(500,0))
            return -.32*(g@Y).x*(1.-B.ramp(flex.z,.22,.55))-rad(turn)''')))
            _armour(mod,B)
        elif key=='BIRD':
            mod=_copy(name,path,(
                ('OPEN = B.flare(B.SMASH)-1.', 'OPEN = .19'),
                ('result+=pulse(t-ti)','result+=pulse(t-ti)*(.09 if ti==B.SMASH else 1.)')))
        elif key=='RACKET':
            mod=_copy(name,path,(
                ('[pocket_weight(y,z) for x,y,z in verts]',
                 '[(soft_weight if actor==B.RED else pocket_weight)(y,z) for x,y,z in verts]'),
                ('return B.pchip(RING,dt)[0]','return B.pchip(RING,dt)[0]*(.14 if abs(t-B.SMASH)<.1 else 1.)')),
                dict(soft_weight=_pressure))
        else:
            mod=importlib.import_module(name)
        if key=='LIFE':
            mod.WAKE_STROKES=(1,4)
            mod.WAKE_COUNTS=(15,14)
            mod.barb=lambda:None
        if hasattr(B,'before_package'):
            B.before_package(key,mod,B)
        mod.build()
        _drop('PROXY_'+key)
    for name,fn in (('finish','finish'),('surface','apply'),('motion','apply'),('look','apply')):
        if (here/(name+'.py')).exists() and '--no-'+name not in sys.argv:
            getattr(importlib.import_module(name),fn)()
    B.N=B.LENGTHS[sid]
    B.setup_shot(sid)
    return B


def dress(B,scene,true_from=None):
    """Enlarge about the leather pole so the rotation, COM and nose stay put."""
    root=B.anchor('BIRD','COM')
    for o in root.children:
        p=o.location.copy()
        s=o.scale.copy()
        def scale(k):
            o.location=p*k+Vector((0,0,(k-1.)*B.COM))
            o.scale=s*k
        if true_from is None:
            scale(1.4)
        else:
            a,b=true_from
            # The optional transition is indexed like SPAN, on film time.
            for film in range(a,b+1):
                scale(1.4-.4*B.ramp(story(film),story(a),story(b)))
                for field in ('location','scale'):
                    o.keyframe_insert(field,frame=film-B.START[B.SHOT]+1)
            B.linear(o)
    # Tiny leather compression over a few lines of nylon. Only the part
    # around the actual tangency responds, never the feathers or the skirt.
    normal=B.shuttle(B.SMASH)[1].inverted()@(B.contact(5)[1]@B.X)
    for name in ('BIRD_Cork','BIRD_Cotton deck and sockets'):
        o=scene.objects[name]
        xyz=np.empty(len(o.data.vertices)*3,dtype='f')
        o.data.vertices.foreach_get('co',xyz)
        xyz=xyz.reshape((-1,3))
        delta=(xyz+np.array((0.,0.,B.COM-B.CORK_R)))*1400
        axial=-(delta@np.array(normal))
        r=np.linalg.norm(delta+axial[:,None]*np.array(normal),axis=1)
        w=np.clip((7.-r)/5.4,0,1)
        w=w*w*(3.-2*w)*np.clip((axial-9.)/6.,0,1)
        o.shape_key_add(name='Rest')
        k=o.shape_key_add(name='Leather seat',from_mix=False)
        k.data.foreach_set('co',(xyz+w[:,None]*np.array(normal)*(.00048/1.4)).astype('f').ravel())
        for ms,v in ((-1.,0.),(-.36,.26),(0.,1.),(.46,.74),(1.65,0.)):
            k.value=v
            k.keyframe_insert('value',frame=B.local(B.SHOT,B.SMASH+ms*.001))
        B.linear(o.data.shape_keys)


def _points(B,rig,bird,lag,pocket):
    g,q=rig['GRIP']
    p,r=bird
    shaft=q@B.Z
    face=q@B.X
    bed=g+shaft*B.BED-face*(lag+_pressure(0,476)*pocket)
    return dict(pelvis=rig['PELVIS'][0],chest=rig['CHEST'][0],head=rig['HEAD'][0],
                hand=g,bed=bed,shaft=shaft,face=face,cork=p-(r@B.Z)*B.COM)


def _positions(B,t):
    return _points(B,B.pose(B.RED,t),B.shuttle(t),*B.give(B.RED,t))


def state(B,film):
    """name -> (xyz, d(xyz)/d(story seconds)). Axes are unit vectors."""
    t=story(film)
    dt=.00025
    p=_positions(B,t)
    lo,hi=_positions(B,t-dt),_positions(B,t+dt)
    return {k:(p[k],(hi[k]-lo[k])/(2*dt)) for k in p}


def _clearance(B,rig,bird,t):
    # Continuous geometric envelope, also usable beyond a shot's keys.
    # Centre of the rounded leather tip, enlarged about the cork pole.
    g,q=rig['GRIP']
    p,r=bird
    radius=B.CORK_R*1.4
    b=q.inverted()@(p-(r@B.Z)*(B.COM-radius)-g)
    x,y,z=b
    lag,pocket=B.give(B.RED,t)
    z-=B.BED
    # Outer rail and the throat/shaft. Minimise distance on the ellipse,
    # starting on the radial line. Keep finite rail width in both axes.
    a,h=.11075,.14075
    angle=math.atan2(y*h,z*a)
    for _ in range(5):
        c,s=math.cos(angle),math.sin(angle)
        d=(a*a-h*h)*(c*c-s*s)+a*y*s+h*z*c
        if abs(d)<1e-9:break
        angle-=((a*a-h*h)*s*c-a*y*c+h*z*s)/d
    rail=math.sqrt((x+lag)**2+(y-a*math.sin(angle))**2+(z-h*math.cos(angle))**2)-.0048
    stem=math.sqrt(x*x+y*y+(z-min(-.14,max(z,-B.BED)))**2)-.004
    wire=1e3
    if (y/.111)**2+(z/.141)**2 < 1.:
        wire=abs(x+lag+_pressure(1000*y,1000*(z+B.BED))*pocket)-.00062
    return min(rail,stem,wire)-radius


def _read(o):
    m=o.matrix_world
    return m.translation.copy(),m.to_quaternion()


def _mesh_gap(B,scene,cache):
    """Read the evaluated meshes, including the nylon weave and leather seat.
    Work in the unscaled racket frame. Use the cap centre only as a broad
    phase. Project the nearest cap vertices onto the actual rail or yarn,
    then iterate face-to-face to capture tangencies between vertices.
    """
    from mathutils.bvhtree import BVHTree
    deps=bpy.context.evaluated_depsgraph_get()
    cap=scene.objects['BIRD_Cork']

    def surfaces(o):
        key=tuple(k.value for k in o.data.shape_keys.key_blocks)
        if o.name not in cache or cache[o.name][0]!=key:
            tree=BVHTree.FromObject(o,deps)
            vertices=None
            if o==cap:
                data=o.evaluated_get(deps).data
                vertices=np.empty(3*len(data.vertices),dtype='f')
                data.vertices.foreach_get('co',vertices)
                vertices=vertices.reshape(-1,3)
            cache[o.name]=key,tree,vertices
        return cache[o.name][1:]

    shell,xyz=surfaces(cap)
    crown=Vector((0.,0.,B.CORK_R-B.COM))
    bound=np.linalg.norm(xyz-np.asarray(crown),axis=1).max()*cap.matrix_world.to_scale().x
    best=1.e3
    for name in ('Graphite','Grommets','Nylon','Cone'):
        o=scene.objects['RACKET_R_'+name]
        tree,_=surfaces(o)
        m=o.matrix_world.inverted()@cap.matrix_world
        corner,_,_,distance=tree.find_nearest(m@crown)
        if distance-bound>best:continue
        n=np.asarray(m)
        pts=xyz@n[:3,:3].T+n[:3,3]
        dist=np.linalg.norm(pts-np.asarray(corner),axis=1)
        near=pts[dist<min(dist.min()+.012,best+.002)]
        if not len(near):continue
        nearest=min((tree.find_nearest(p) for p in near),key=lambda hit:hit[3])
        to_local=m.inverted()
        for _ in range(5):
            point=shell.find_nearest(to_local@nearest[0])[0]
            nearest=tree.find_nearest(m@point)
        if nearest[3]<.0001:
            # A woven pair can just touch between two of the sampled
            # points. Intersect the live triangles, down to the grain.
            data=cap.evaluated_get(deps).data
            faces=np.empty(3*len(data.loop_triangles),dtype='i')
            data.loop_triangles.foreach_get('vertices',faces)
            leather=BVHTree.FromPolygons(pts.tolist(),faces.reshape(-1,3).tolist(),
                                         all_triangles=True)
            if tree.overlap(leather):
                return 0.
        best=min(best,nearest[3])
    return best


def check(B,sid):
    """Compare *baked* mounts with the solver and with the frozen seam.
    Print world-space measurements read back from the scene, in metres.
    """
    sc=bpy.context.scene
    first=B.START[sid]
    last=max(first+B.N-1,SPAN[1])
    old=sc.frame_current
    cache={}
    names=list(B.pose(B.RED,story(432)))
    mounts={k:B.anchor(B.RED,k) for k in names}
    shuttle=B.anchor('BIRD','COM')
    keys=sc.objects['RACKET_R_Nylon'].data.shape_keys.key_blocks
    worst=0.
    lines=['film | cork nose | string bed centre | up-face | wrist | elbow | shoulder | front sole | clearance (m)']
    samples={}
    for f in range(max(SPAN[0],first-1),min(last,SPAN[1])+1):
        sc.frame_set(f-first+1)
        t=story(f)
        rig={k:_read(o) for k,o in mounts.items()}
        reach=(rig['GRIP'][0]-rig['UPPER_R'][0]).length
        if reach>MAX_REACH:raise ValueError(('overextended arm',f,reach))
        bird=_read(shuttle)
        expected=B.pose(B.RED,t)
        for k,(p,q) in dict(rig,bird=bird).items():
            goal,r=expected[k] if k!='bird' else B.shuttle(t)
            err=max((p-goal).length,((q@B.X)-(r@B.X)).length,((q@B.Z)-(r@B.Z)).length)
            worst=max(worst,err)
            if err>.001:raise ValueError(('mount',k,f,err))
        points=_points(B,rig,bird,keys['Shaft'].value*B.FLEX,keys['Pocket'].value*B.DENT)
        for k,v in _positions(B,t).items():
            if (points[k]-v).length>.001:raise ValueError(('state',k,f,points[k],v))
        if 410<=f<=469:
            gap=_mesh_gap(B,sc,cache)
            samples[f]=(points,gap)
            row=[points['cork'],points['bed'],points['face']]+[rig[k][0] for k in ('WRIST_R','FORE_R','UPPER_R','BOOT_R')]
            lines.append('%d | '%f+' | '.join(' '.join('%.5f'%x for x in p) for p in row)+' | %.6f'%gap)
    sc.frame_set(old)
    print('STROKE READBACK\n'+'\n'.join(lines)+'\nEND READBACK')
    for k,(p,v) in state(B,432.5).items():
        a,b=SEAM[k]
        if (p-Vector(a)).length>.001 or (v-Vector(b)).length>.02*v.length+1.e-6:
            raise ValueError(('seam',k,tuple(p),tuple(v)))
    closest=(1.e6,0)
    intervals=[]
    for i in range(SPAN[0]*16,SPAN[1]*16+1):
        f=i/16
        t=story(f)
        gap=_clearance(B,B.pose(B.RED,t),B.shuttle(t),t)
        if f<450:
            closest=min(closest,(gap,f))
            if gap<.10:raise ValueError(('early touch',f,gap))
        if gap<=0:
            if not intervals or f-intervals[-1][1]>.063:
                intervals.append([f,f])
            intervals[-1][1]=f
    if len(intervals)!=1 or max(abs(f-TOUCH) for f in intervals[0])>.3:
        raise ValueError(('touch',intervals))
    for f,(p,gap) in samples.items():
        if f<450 and gap<.10:raise ValueError(('mesh gap',f,gap))
        if (gap<.0001)!=(f==TOUCH):raise ValueError(('mesh touch',f,gap))
    print('STROKE continuous clearance',closest,'touch',intervals,'max mount error',worst)
    return lines
