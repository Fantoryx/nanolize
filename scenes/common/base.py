"""The pear tree on the roof. One coordinate system and a film clock.

build.py starts a fresh Blender per shot. Import base in a region, use SID, STATE,
START and N immediately, even before setup_shot(). Tracks here take GLOBAL frames.
For local f use g = gf(f). Matrices are rigid object-to-world, metres, Z up.
This file is also a usable reference rig when only one package is loaded.
"""
import math, sys
from math import pi, radians as rad, sin, cos, atan2, degrees
import bpy
from mathutils import Vector as V, Euler, Matrix

FPS = 24
SHOTS = { # first global frame, length, set, beats
 'S1':(1,84,'A','B01 B02 T01'), 'S2':(85,52,'B','T01 B03 T02'),
 'S3':(137,100,'C','T02 B04 T03 B05 T04'), 'S4':(237,42,'D','T04 B06 T05'),
 'S5':(279,58,'D','T05 B07 T06'), 'S6':(337,134,'D','T06 B08 B09 T07'),
 'S7':(471,134,'D','T07 B10 T08 B11 T09 B12 T10'), 'S8':(605,116,'D','T10 B13 B14')}
FRAMES = {s:v[1] for s,v in SHOTS.items()}
OFFSETS = {s:v[0]-1 for s,v in SHOTS.items()}
SID = sys.argv[sys.argv.index('--shot')+1].upper() if '--shot' in sys.argv else 'S1'
SHOT = SID
START,N,STATE,BEATS = SHOTS[SID]
END = START+N-1
def gf(f, sid=SID): return OFFSETS[sid]+f
def lf(g, sid=SID): return g-OFFSETS[sid]
def frames(pad=1):
    """Pairs (local,global) including one shutter handle each side."""
    return ((f,gf(f)) for f in range(1-pad, N+1+pad))
def clamp(x): return max(0., min(1., x))
def ease(g,a,b):
    t=clamp((g-a)/(b-a))
    return t*t*(3-2*t)
def at(keys,g):
    """Shape-preserving cubic Hermite. Rows (frame,x,y,...), returns tuple."""
    if g<=keys[0][0]: return tuple(keys[0][1:])
    if g>=keys[-1][0]: return tuple(keys[-1][1:])
    i=next(j for j in range(len(keys)-1) if keys[j+1][0]>=g)
    a,b=keys[i:i+2]
    h=b[0]-a[0]
    u=(g-a[0])/h
    def slope(k,j):
        p,q=keys[k:k+2]
        return (q[j]-p[j])/(q[0]-p[0])
    def vel(k,j):
        if k==0: return slope(0,j)
        if k==len(keys)-1: return slope(k-1,j)
        r,s=slope(k-1,j),slope(k,j)
        return 2*r*s/(r+s) if r*s>0 else 0.
    return tuple(a[j]+(b[j]-a[j])*u*u*(3-2*u)+h*u*(1-u)*((1-u)*vel(i,j)-u*vel(i+1,j)) for j in range(1,len(a)))
def tr(p): return Matrix.Translation(V(p))
def rot(axis,d): return Matrix.Rotation(rad(d),4,axis)
def pose(p,xyz=(0,0,0)): return tr(p) @ Euler(tuple(map(rad, xyz))).to_matrix().to_4x4()
def pt(m,p=(0,0,0)): return m @ V(p)
def axis(m,d): return m.to_3x3() @ V(d)
def heading(az): return V((sin(rad(az)),cos(rad(az)),0))
def bake(obj,track,pad=1):
    """For rigid roots with no parent. track(global frame)->Matrix. Keys include blur handles."""
    obj.rotation_mode='QUATERNION'
    prev=None
    for f,g in frames(pad):
        m=track(g)
        q=m.to_quaternion()
        if prev is not None and q.dot(prev)<0: q.negate()
        obj.location=m.translation
        obj.rotation_quaternion=q
        for p in ('location','rotation_quaternion'): obj.keyframe_insert(p,frame=f)
        prev=q
    linear(obj)
    return obj
def linear(ob):
    import craft
    if ob.animation_data and ob.animation_data.action:
        for fc in craft.curves(ob):
            for k in fc.keyframe_points: k.interpolation='LINEAR'
def collection(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

# Survey. x east, y north, +z up. Compass in degrees clockwise from north.
SUN = {'A':(150,50),'B':None,'C':(200,65),'D':(255,11)}
SKY = {'A':('B9CBD6','DCE3E4'),'B':('9AA5AE','C8D1D5'),
       'C':('A9C3D6','ECF0E8'),'D':('8E8FB5','F0C8A0')}
CLEARING = [(145,0),(149,.05),(152,.31),(153,.23),(155,.59),(156,.51),
            (158,.87),(159,.80),(162,.97),(166,1)]
def clearing(g): return at(CLEARING,g)[0]
# C builds the two green pears already at the end of B. Other C additions are
# below the upturned lens until the rack down. Hold B light through g145.
STATES = dict(A='blossom petals butterfly boy can water',
              B='young leaves S1 plug bottle two gardeners',
              C='summer leaf green pair small hook fruit all beds two men blue yellow four trestles red upright',
              D='full leaf single ripe pear all beds straw can three flat doors six trestles bench stool supper eight')
FLOOR=0.
ROOF=(-9.,6.,-5.,7.)   # xmin,xmax,ymin,ymax inside faces
TILE_ORIGIN=(-9.,-5.)
TILE=.42
GROUT=.008
WALL_H,WALL_T,CAP_L,CAP_H,CAP_LIP=1.,.25,.9,.05,.02  # cap included
SEA_Y,SEA_Z=-60.,-15.
DOME=(129.90381,-75.,28.)  # finial, bearing 120
DOME_D=14.
# Roof centres at WALKING surface and size XY for neighbours in TOWN
NEIGHBOURS={'laundry':((10.2,.1,-.8),(6.4,5.8)),
            'dark':((10.2,-6.9,.5),(6.,6.)),
            'pink':((-10.5,-16.5,-.24),(7.4,6.0)),
            'chimney':((-1.5,-17.,-.72),(8.,5.8)),
            'turquoise':((-17.,-3.55,1.20),(6.,6.)),
            'shutters':((20.,-.4,2.21),(7.,8.))}
TANKS={'dark':([(9.05,-6.45,.5),(10.28,-6.59,.5)],1.,1.2),
       'turquoise':([(-16.9,-4.55,1.2),(-17.1,-3.15,1.2)],1.1,1.3),
       'pink':([(-9.05,-15.7,-.24)],1.2,1.3)} # bases, diameter, height
HUT=((-11.76,-16.3,-.24),(3.,2.5,2.2))
CHIMNEY=(-3.51,-16.7,1.52) # top, pots add .35
LAUNDRY=((7.2,1.5,1.325),(8.5,-.5,1.367))
RIDGES=((85,138,4),(234,295,14)) # bearings, altitude. Leave saddle at 255 below 8 deg!
TREE=(0.,0.,0.)
RING_R,RING_T,RING_H,SOIL_Z=.90,.14,.55,.50
CROWN_W,TREE_H,FORK_Z=5.6,5.,2.30
def trunk(z): # Centre and nominal radius at height z. Through wipes keep solid r>=.198, <=.234.
    a=-.099*(z-.5)
    return (a,a,z),max(.19,.25-.04*(z-.5))
LIMBS=((2.69,.83,3.26),(.18,-.04,4.86),(-2.24,-2.13,2.63))
HOOK=(-2.35,-2.3,1.87) # twig/stem junction, see spur(g) for displacement
PAIR=((1.829,-1.13,2.23),(1.966,-1.065,2.19)) # body centres A,B, ordered in picture
PAIR_LENGTHS=((.04,.08),(.03,.055))
def green_pear(i,g):
    t=ease(g,145,168)
    p=V(PAIR[i])
    p+=V(at([(137,0,0,0),(146,.004,-.003,.001),(151,-.002,.005,.002),
             (157,-.006,.003,-.003),(164,.005,-.006,0),(172,.001,.003,.001),
             (182,-.003,.005,0)],g+3*i))
    a,b=PAIR_LENGTHS[i]
    return p,a+(b-a)*t

# Bed footprint x1,x2,y1,y2. Same timber #7E6650. Brass and clay contacts.
BEDS={'S1':(-3.8,-.6,-4.,-3.2),'S2':(-7.4,-4.6,-4.,-3.2),
      'W1':(-9.,-8.2,-4.6,-2.2),'W2':(-9.,-8.2,-1.6,.8),'F1':(-.75,.15,-2.45,-1.55)}
BED_H,BED_SOIL,BED_T=.55,.51,.04
BOTTLE=(-.90,-3.55,.51)
PLANT=(-2.10,-3.65,.51)
SAPLINGS=[(-1.3,-3.56,.96),(-2.10,-3.65,1.10),(-3.4,-3.49,.96),
          (-4.9,-3.61,.9),(-5.873,-3.745,.919),(-.3,-2.,.9)] # x,y,height above soil
PLUG_D,PLUG_H,SEEDLING_H=.13,.12,.35
PLUG_PATH=[(85,-2.23,-3.88,.91),(97,-2.175,-3.79,.87),(101,-2.14,-3.755,.844),
           (107,-2.113,-3.72,.722),(113,-2.106,-3.684,.636),(117,-2.1,-3.65,.549),
           (120,*PLANT)]
def plug(g): return V(at(PLUG_PATH,g)) # stem base at top face of root ball
CAN_HOME=(-7.20,-3.30,.55) # foot, rests on S2 north plank plus straw
CAN_D,CAN_H=.16,.17
# local +Y along spout, +X camera flank (boy's right), Z up, origin cylinder centre
CAN_TOP=(0.,.012,.146) # grip centre horizontal X bar, both grips D22 mm
CAN_REAR=(0.,-.137,.019) # grip centre rear loop, horizontal X bar
SPOUT=(0.,.068,-.046)
ROSE=(0.,.068+.25*cos(rad(35)),-.046+.25*sin(rad(35)))
CAN_PATH=[(1,.532,.942,.815,0),(25,.522,.94,.805,1),(31,.524,.926,.819,3),
          (36,.494,.895,.833,29),(40,.482,.874,.845,35),(50,.479,.867,.848,36),
          (57,.488,.871,.841,35),(64,.497,.886,.842,31),(72,.516,.924,.822,12),(82,.53,.944,.81,3)]
def can(g):
    if g>=237: return tr(V(CAN_HOME)+V((0,0,.085)))@rot('Z',73)
    x,y,z,d=at(CAN_PATH,g)
    return tr((x,y,z))@rot('Z',150)@rot('X',-d)
def rose(g): return pt(can(g),ROSE)
def can_grip(side,g): return pt(can(g),CAN_REAR if side=='R' else CAN_TOP)
WATER_ZONE=(.242,.424,.5) # centre wet soil
# Optional starting curves for LIFE. Launch is a GLOBAL frame, age in seconds.
# The two staggered rows leave from the front face of the rose. Each packet
# remembers the moving spout once, at emission, rather than following the can.
FLIGHT=[(1,3.77,2.95,2.19),(19,2.49,2.02,1.89),(30,1.869,1.576,1.466),
        (39,1.50,1.02,1.558),(44,1.377,.796,1.383),(50,1.326,.50,1.239),
        (55,1.21,.282,1.405),(58,1.244,.137,1.424),(61,1.33,.066,1.489),
        (67,1.373,-.301,1.72),(73,1.519,-.611,1.892),(85,1.81,-.914,2.46)]
def butterfly(g): return V(at(FLIGHT,g))
def jet(j,launch,age):
    """One ballistic point from fan j=0..9. Return world position, no ground clamp."""
    k=(j-4.5)/4.5
    up=.007 if j%2 else -.007
    m=can(launch) @ tr(ROSE) @ rot('X',35)
    origin=pt(m,(k*.017,.019,up))
    flow=1-.27*(1-ease(launch,35,39))-.46*ease(launch,58,69)
    velocity=axis(m,(.468*k,1.0+up*6,-.09+up*6))*flow
    return origin+velocity*age+V((0,0,-4.905*age*age))

# Doors. Local origin east/bottom short end underside, -X up panel to west,
# Y across (+ north), +Z out of painted face. No proud moulding on either face.
TABLE_Y,TOP,TRESTLE_H=-1.70,.80,.76
DOOR_SIZE=(2.,.80,.04)
EAST={'blue':-1.20,'yellow':-3.25,'red':-5.30}
TRESTLES=(-1.55,-2.85,-3.6,-4.9,-5.65,-6.95)
BEAM=(.09,.85,.07)
BLUE_KNOB=(-1.10,.344,.04) # local backplate centre
RED_KNOB=(-.79,-.345,.04)
RED_FOOT=(-1.,-2.800,0.)
STOOL=(-5.60,-.80,.45)
BENCH=(-4.20,-2.80,.45)
BENCH_SIZE=(1.4,.3)
DOOR_TILT=[(137,63),(181,62),(185,60),(197,50),(201,45),(205,35),
           (209,25),(213,15),(217,10),(221,1.45),(223,0),(224,.11),(226,0)]
def door(g,colour='blue'):
    if g<=236 and colour=='red':
        # bottom on tile, backed by S1 corner. Long edge toward z+, face ENE
        return tr(RED_FOOT)@rot('Z',17)@rot('Y',84)
    d=at(DOOR_TILT,g)[0] if colour=='blue' and g<=236 else 0
    # roll about east upper corner of beam so overhang clears, right to contact
    h=.305 if colour=='blue' else 0
    return tr((EAST[colour]-h,TABLE_Y,TRESTLE_H))@rot('Y',d)@tr((h,0,0))
def door_grip(who,side,g):
    u,y={'M_CHECK':({'R':1.10,'L':1.50},-.397),'M_BALD':({'L':1.20,'R':1.50},.397)}[who]
    return pt(door(g),(-u[side],y,.020))
# SUPPER centres at contact height. Feet on rails, centre stile or raised flats.
DISHES={'olives':(-1.768,-1.614,.794),'green':(-1.428,-1.693,.80),
        'teal':(-1.553,-1.432,.80),'roll':(-2.316,-1.941,.80),
        'loaf':(-2.668,-1.70,.80),'stack':(-2.974,-1.798,.80),
        'fork':(-2.807,-1.446,.80),'vase':(-4.334,-1.554,.794),
        'cup1':(-4.52,-1.76,.8),'cup2':(-3.69,-1.708,.80),
        'tomatoes':(-4.03,-1.53,.794),'plates':(-4.89,-1.782,.80)}
GREEN_CUP=(-3.83,-1.948,.80) # base, 76 mm diameter x 86 mm
def cup(g): # vessel centre, R, out of passing lane by g486
    return V(at([(237,-3.98,-2.473,1.09),(258,-4.07,-2.52,1.215),
      (284,-4.021,-2.564,1.194),(431,-4.02,-2.497,1.092),
      (470,-3.868,-2.172,.953),(486,GREEN_CUP[0],GREEN_CUP[1],.843)],g))
# Shared feast. Tracks take vessel body centre, not base. Glass D.07 x .11,
# pitcher D.15 x .22 with the shoulder at local z=.04. Tangent at g271.
def glass(g):
    return V(at([(237,-2.762,-2.259,1.216),(264,-2.795,-2.217,1.255),
        (267,-2.945,-1.871,1.347),(269,-3.026,-1.744,1.399),(271,-3.046,-1.699,1.414),
        (273,-3.03,-1.718,1.41),(283,-2.764,-2.174,1.262),
        (349,-2.74,-2.241,1.19),(459,-2.58,-2.20,1.283),(481,-2.464,-2.15,1.331),
        (489,-2.46,-2.17,1.316),(505,-2.306,-2.306,1.404),(524,-2.354,-2.327,1.384),
        (548,-2.566,-2.28,1.218),(573,-2.787,-2.19,1.20)],g))
def pitcher(g):
    return V(at([(237,-3.497,-1.30,1.195),(262,-3.462,-1.286,1.24),
         (267,-3.26,-1.525,1.34),(269,-3.174,-1.661,1.364),(271,-3.156,-1.699,1.374),(274,-3.198,-1.636,1.346),
         (286,-3.47,-1.26,1.19),(326,-3.47,-1.26,1.14),(421,-3.60,.69,1.185)],g))

PITCHER_R=(-.106,.044,.014) # handle, gripped across 22 mm strap
PITCHER_L=(.012,0,-.11)     # palm directly under foot
def pitcher_grip(side,g): return pitcher(g)+V(PITCHER_R if side=='R' else PITCHER_L)
# Fruit, knife and board. Coordinates of the serving deck (NOT the foot).
BOARD_R,DECK_H,DISC_T,RIM_W,RIM_H,FOOT_R=.175,.063,.018,.020,.012,.075
CUT_YAW=55. # local pear X and plane normal face NE, handle towards W_BLUE
CUT=(-2.,-1.79,TOP+DECK_H)
LAND=(-6.404,-1.925,TOP+DECK_H)
BOARD_PATH=[ # global, deck centre XYZ, yaw CCW, world X tilt (negative drops north)
    (237,*CUT,0,0),(456,*CUT,0,0),(460,-2.013,-1.828,.882,1,-.6),
    (465,-2.077,-1.943,.956,2,.4),(471,-2.207,-2.095,1.04,1,1),
    (475,-2.287,-2.155,1.078,0,.1),(481,-2.334,-2.192,1.09,0,.5),
    (486,-2.381,-2.196,1.077,0,-.6),(489,-2.439,-2.163,1.086,4,.1),
    (495,-2.724,-2.02,1.119,42,.8),(502,-3.06,-2.027,1.141,90,-1),
    (509,-3.279,-2.057,1.137,116,-2),(513,-3.352,-2.086,1.132,120,-4),
    (518,-3.425,-2.078,1.108,120,-15),(523,-3.477,-2.067,1.072,120,-23),
    (526,-3.505,-2.071,1.059,120,-21),(529,-3.547,-2.094,1.068,120,-10),
    (533,-3.624,-2.111,1.092,120,1.4),(537,-3.694,-2.108,1.089,120,0),
    (541,-3.778,-2.063,1.105,127,-.9),(548,-4.067,-2.014,1.15,178,.8),
    (556,-4.431,-2.049,1.194,238,-.4),(563,-4.64,-2.127,1.206,265,.7),
    (569,-4.715,-2.191,1.196,270,-.6),(580,-4.771,-2.227,1.189,270,.3),
    (587,-4.836,-2.217,1.18,270,.1),(591,-4.926,-2.164,1.169,272,-.8),
    (597,-5.152,-2.029,1.157,298,.4),(604,-5.399,-2.01,1.169,341,-1.15),
    (613,-5.572,-2.061,1.141,392,.1),(620,-5.719,-2.155,1.125,428,-.45),
    (628,-5.943,-2.213,1.058,451,.5),(635,-6.09,-2.238,.997,455,-.3),
    (641,-6.166,-2.226,.975,455,0),(648,-6.25,-2.19,.97,455,.8),
    (652,-6.326,-2.099,.963,471,-1.8),(659,-6.385,-1.974,.908,520,-5),
    (665,-6.403,-1.927,.86634,542,-2.6),(667,*LAND,543,0),
    (668,-6.404,-1.925,.864,543,.28),(669,*LAND,543,0)]
def board(g):
    x,y,z,a,b=at(BOARD_PATH,g)
    return tr((x,y,z))@rot('X',b)@rot('Z',a+CUT_YAW)
# Hand socket centres. RIM returns outer edge centre 3 mm below deck.
# For grip, thumb above (.165r,+.012z), fingers below (.142r,-.018z).
# Palm centre goes OUTSIDE that edge. FOOT returns centre of bottom contact.
PASS=((475,487),(527,537),(569,589),(635,649))
HOLD={('W_BLUE','R'):(452,480,345), ('W_BLUE','L'):(449,487,284),
      ('M_CHECK','L'):(475,537,211), ('W_GREEN','R'):(527,591,78),
      ('W_GREEN','L'):(533,584,18), ('M_BALD','L'):(569,645,235),
      ('M_BALD','R'):(581,649,283), ('BOY','R'):(635,677,100),
      ('BOY','L'):(637,720,46)}
HOLD={k:(a,b,(d-CUT_YAW)%360) for k,(a,b,d) in HOLD.items()}
def rim(g,angle,r=BOARD_R,z=-.003):
    return pt(board(g),(r*cos(rad(angle)),r*sin(rad(angle)),z))
def support(g,who,side):
    if (who,side)==('W_GREEN','L'): return ease(g,541,556)
    if (who,side)==('M_BALD','R'): return 1-ease(g,617,630)
    return 0.
def board_grip(who,side,g):
    a=HOLD[who,side][2]
    u=support(g,who,side)
    # During transfer under pedestal, give each supporting palm its own half.
    offset=(.038 if who=='W_GREEN' else -.038) if 573<=g<=593 else 0
    offset*=ease(g,573,580)*(1-ease(g,586,593))
    foot=pt(board(g)) + axis(board(g),(0,0,-DECK_H))+V((offset,0,0))
    if u>0 and u<1:
        p=rim(g,a)
        p.z-=.095*4*u*(1-u)
        return p.lerp(foot,u)
    return rim(g,a).lerp(foot,u)
def board_out(who,side,g): # world outward normal of that rim sector
    a=rad(HOLD[who,side][2])
    return axis(board(g),(cos(a),sin(a),0))
def board_up(g): return axis(board(g),(0,0,1))

PEAR_H,PEAR_D,STEM_H,STEM_D=.095,.065,.025,.003
CUT_X=.011 # planes at +.011 (A east) and -.011 (B west). Core in C.
PICK=314
# Pear local z=0 calyx end/standing plane, .095 body top, .120 tip of curved stem.
# Sun blush on local -X, slightly toward +Y. Whole roll returns blush to camera right.
def spur(g):
    if g<237:
        return V(HOOK)+V(at([(1,.01,.008,0),(21,-.027,.006,-.003),(42,.023,-.014,0),
            (59,-.019,.009,-.003),(84,.024,-.012,0),(174,-.005,.012,0),
            (202,.011,-.005,.002),(224,-.011,.006,0)],g))
    return V(HOOK)+V(at([(237,.006,.004,0),(257,-.008,.004,-.002),(274,.005,-.005,.001),
        (288,0,0,0),(298,-.006,.004,.007),(304,-.008,.008,-.004),
        (310,-.012,.017,-.05),(314,-.015,.019,-.055),(317,.006,-.006,.034),
        (320,-.005,.005,-.017),(323,.003,-.002,.009),(326,0,0,-.004),
        (329,0,0,.002),(333,0,0,0)],g))
def _hanging(g):
    tilt,yaw=at([(237,3,-8),(254,-2,-3),(274,2,-6),(289,0,0),
                 (294,4,5),(302,27,48),(310,39,83),(314,41,90)],g)
    return tr(spur(g))@rot('Y',tilt)@rot('Z',yaw)@tr((0,0,-.120))
PEAR_PATH=[(314,*pt(_hanging(314)),0,41,90),(317,-2.426,-2.254,1.648,-8,43,87),
           (320,-2.409,-2.223,1.673,-16,37,72),(325,-2.371,-2.176,1.584,-22,26,49),
           (330,-2.294,-2.096,1.433,-17,18,52),(337,-2.123,-1.913,1.143,-8,8,54),
           (343,-2.02,-1.815,.958,-3,4,55),(347,-2.002,-1.793,.876,0,1,55),(349,*CUT,0,0,55)]
def pear(g):
    if g<=314: return _hanging(g)
    if g>=349: return board(g)
    x,y,z,a,b,c=at(PEAR_PATH,g)
    return tr((x,y,z))@rot('X',a)@rot('Y',b)@rot('Z',c)
def belly(g): return pt(pear(g),(0,0,.038))
# Revolved section, calyx upwards. z, radius. Keep the support zone
# stable on the two cut faces. Millimetric asymmetry belongs to FRUIT.
PEAR_PROFILE=((0.,.011),(.002,.015),(.005,.019),(.012,.0235),(.019,.0265),
              (.026,.03),(.032,.0318),(.038,.0325),(.044,.0322),(.05,.0312),
              (.057,.029),(.063,.0256),(.071,.0196),(.076,.016),(.085,.012),
              (.089,.0101),(.093,.0075),(.095,.003))
# Frame of each cheek is centred on its plane, z at half length, +Z up
# the neck. Flesh normal -X for A and +X for B. Apply M @ tr((-i*.011,0,
# -.0475)) to vertices cut in whole-pear space. i is 1 for A, -1 for B.
CHEEK_A=( .065,-.001,.0215)
CHEEK_B=(-.059,-.001,.0215)
A_REST=( .070,-.1122,.0215)
B_REST=(-.054,-.1208,.0215)
B_MOUTH=(-6.539,-2.279,1.132) # actor mouth target, outside lips
B_PATH=[(690,*pt(board(690),B_REST),-90,-117),
        (692,-6.476,-1.844,.904,-83,-105),(695,-6.469,-2.015,.985,-54,-52),
        (698,-6.51,-2.205,1.082,-23,1),(700,-6.527,-2.274,1.106,-14,18),
        (702,-6.525,-2.27,1.104,-14,18),(705,-6.488,-2.174,1.071,-34,3),
        (711,-6.403,-2.122,1.079,-45,-13),(716,-6.388,-2.132,1.086,-49,-18),
        (720,-6.384,-2.15,1.087,-47,-16)]
def _cheek(g,i):
    f=g-(381 if i==1 else 417)
    if f<=0: return pear(g)@tr((i*CUT_X,0,.0475))
    # In-plane roll about the instantaneous low point on the skin.
    a=at([(0,0),(1,7),(2,25),(3,54),(4,86),(5,104),(8,82.2),
          (11,94),(14,88.5),(17,90.6),(20,90)],f)[0]
    u=at([(516,0),(518,.03),(521,.25),(523,.57),(525,.965),(526,1),
          (528,.972),(530,.998),(533,.992),(536,1)],g)[0]
    rock=at([(523,0),(526,-2),(529,1),(532,-.38),(535,0),
             (664,0),(667,1.3),(670,-.74),(673,.32),(676,0)],g)[0]
    a+=rock*i
    c=cos(rad(a))
    ss=sin(rad(a))
    x=i*(CUT_X+.0475*ss)
    z=max((r-CUT_X)*ss-(h-.0475)*c for h,r in PEAR_PROFILE if r>=CUT_X)
    p,q,d=(CHEEK_A,A_REST,8.) if i==1 else (CHEEK_B,B_REST,5.)
    x+=(p[0]-i*.0585)*ease(f,1,6)
    # Both cheeks travel towards the low edge, with a little take-up
    # as the shoulder of the skin meets the 12 mm high inner rim.
    x+=(q[0]-p[0])*u
    y=p[1]*ease(f,0,6)+(q[1]-p[1])*u
    return board(g)@tr((x,y,z))@rot('Z',d*u)@rot('Y',i*a)
def cheek_a(g): return _cheek(g,1)
def cheek_b(g):
    if g<=690: return _cheek(g,-1)
    x,y,z,r,yaw=at(B_PATH,g)
    return tr((x,y,z))@rot('Z',yaw)@rot('Y',r)
def core(g):
    if g<=419: return pear(g)
    # Whole-pear coordinates. Rest on bottom corner against cheek A,
    # then fall on the flat face when A slips away. Stem travels with it.
    a=at([(419,0),(425,17.4),(428,16.7),(431,17.4),(519,17.4),
          (521,20),(523,37),(525,73),(526,90),(528,86),(530,90),(532,89.4),(534,90)],g)[0]
    shift=ease(g,519,528)
    settle=ease(g,652,666)
    x=-.023*shift-.047*settle
    y=-.039*shift+.004*settle
    z=CUT_X*sin(rad(a))
    return board(g)@tr((x,y,z))@rot('Z',-5*shift+4*settle)@rot('Y',a)
def pinch(g): return pt(cheek_b(g),(-.009,0,-.016))

# Knife local origin centre of straight edge. +Y toward tip, +Z up spine.
# Edge from y=-.075 to +.075. Ferrule at heel, hand around handle .10 long.
KNIFE_HANDLE=(0,-.125,.027)
KNIFE_PATH=[ # edge centre xyz + Euler XYZ degrees
    (237,-1.653,-2.181,.927,-37,8,-16),(258,-1.62,-2.196,.932,-43,4,-25),
    (276,-1.642,-2.191,.919,-38,6,-17),(305,-1.64,-2.229,.917,-41,3,-11),
    (329,-1.664,-2.119,1.013,-46,0,0),(344,-1.718,-2.012,1.021,-47,3,1),
    (353,-1.802,-1.92,1.012,-25,2,-6),(359,-1.934,-1.847,1.015,-8,0,-3),
    (363,-1.989,-1.804,.981,0,0,0),(365,-1.989,-1.8,.951,0,0,0),
    (369,-1.989,-1.795,.929,0,0,0),(373,-1.989,-1.79,.908,0,0,0),
    (379,-1.989,-1.782,.871,0,0,0),(381,-1.989,-1.78,.863,0,0,0),
    (383,-1.989,-1.78,.863,0,0,0),(389,-1.989,-1.795,.993,0,0,0),
    (393,-2.,-1.799,1.005,0,0,0),(397,-2.011,-1.8,.98,0,0,0),
    (401,-2.011,-1.8,.951,0,0,0),(405,-2.011,-1.795,.93,0,0,0),
    (415,-2.011,-1.782,.87,0,0,0),(417,-2.011,-1.78,.863,0,0,0),
    (419,-2.011,-1.78,.863,0,0,0),(425,-2.011,-1.792,.994,0,0,0),
    (429,-1.9,-1.82,1.013,0,17,-16),(434,-1.696,-1.878,.9,2,68,-34),
    (438,-1.595,-1.907,.80661,0,90,-34),(441,-1.595,-1.907,.80661,0,90,-34)]
def knife(g):
    x,y,z,a,b,c=at(KNIFE_PATH,g)
    yaw=CUT_YAW*ease(g,345,363)*(1-ease(g,425,438))
    return tr(CUT)@rot('Z',yaw)@tr(-V(CUT))@tr((x,y,z))@rot('Z',c)@rot('X',-4.10*ease(g,432,438))@rot('Y',b)@rot('X',a)
def handle(g): return pt(knife(g),KNIFE_HANDLE)
CONTACTS=[(1,89,'BOY R rear L top'),(97,121,'W_GREEN plug'),(97,129,'W_YELLOW plank and soil'),
 (181,225,'M_CHECK M_BALD blue long edges'),(237,440,'W_BLUE R knife, down g438'),
 (271,271,'M_CHECK glass to M_JUG pitcher'),(289,314,'W_BLUE L pear still attached'),
 (314,353,'W_BLUE L carries, stands g349'),(365,381,'A blade to wood'),(401,417,'B blade to wood'),
 (449,487,'W_BLUE lift with both'),(475,487,'to M_CHECK'),(485,537,'M_CHECK weighted'),
 (527,537,'to W_GREEN'),(527,591,'W_GREEN weighted'),(569,589,'to M_BALD'),
 (569,649,'M_BALD carries'),(635,649,'to BOY'),(635,720,'BOY lowers g667, R leaves g677'),
 (689,720,'BOY R cheek B, bite g700, blink g701-704')]

# People. Floor marks x,y, compass facing of torso, nominal head height above
# floor (head CENTRE incl seat or bends). Adjust pose around these for the reach.
HEIGHT={'BOY':1.30,'W_BLUE':1.68,'M_CHECK':1.80,'W_GREEN':1.65,'W_YELLOW':1.66,
        'M_BALD':1.72,'M_JUG':1.90,'ELDER':1.55}
CAST={'A':['BOY'],'B':['W_GREEN','W_YELLOW'],'C':['M_CHECK','M_BALD'],'D':list(HEIGHT)}
OWNERS={'BOY':'BOY','W_BLUE':'TEAL','M_CHECK':'CHECK','W_GREEN':'GREEN','M_BALD':'BALD',
        'W_YELLOW':'GUESTS','M_JUG':'GUESTS','ELDER':'GUESTS'}
MARKS={
'BOY':[(1,.70,1.25,210,1.18),(60,.7,1.25,210,1.20),(89,.70,1.25,210,1.208),
       (237,-7.55,-2.50,65,1.19),(271,-7.55,-2.50,65,1.215),(380,-7.55,-2.50,65,1.19),
       (498,-7.35,-2.63,90,1.19),(553,-6.63,-2.55,71,1.19),
       (611,-6.60,-2.54,65,1.20),(636,-6.59,-2.48,56,1.18),(649,-6.612,-2.45,39,1.154),
       (667,-6.626,-2.386,11,1.124),(681,-6.626,-2.386,11,1.155),
       (700,-6.626,-2.386,11,1.183),(720,-6.626,-2.386,11,1.20)],
'W_YELLOW':[(85,-1.43,-4.34,-26,.952),(97,-1.43,-4.34,-26,.936),(109,-1.43,-4.34,-26,1.136),
            (119,-1.43,-4.34,-32,.93),(136,-1.43,-4.34,-32,.957),
            (237,-5.6,-.8,121,1.28),(406,-5.6,-.8,121,1.27),(441,-5.49,-.61,125,1.53),
            (498,-5.72,.82,152,1.54)],
'W_GREEN':[(85,-2.47,-4.29,22,1.306),(100,-2.47,-4.29,22,1.29),
           (119,-2.47,-4.29,23,1.093),(129,-2.47,-4.29,23,1.223),(136,-2.47,-4.29,23,1.23),
           (237,-3.80,-2.75,-63,1.246),(469,-3.8,-2.75,-61,1.244),
           (495,-3.8,-2.73,21,1.226),(505,-3.824,-2.62,32,1.275),
           (516,-3.86,-2.492,38,1.485),(525,-3.88,-2.503,31,1.406),
           (537,-3.892,-2.482,22,1.455),(550,-4.045,-2.39,-14,1.549),
           (563,-4.245,-2.405,-60,1.528),(581,-4.25,-2.405,-58,1.512),
           (598,-4.205,-2.41,-47,1.531)],
'M_CHECK':[(137,-2.235,-2.436,0,1.68),(187,-2.235,-2.436,0,1.677),
           (207,-2.364,-2.465,0,1.586),(223,-2.40,-2.45,0,1.396),(236,-2.40,-2.45,0,1.433),
           (237,-2.895,-2.515,-31,1.68),(271,-2.895,-2.442,-36,1.633),
           (286,-3.032,-2.552,-20,1.689),(315,-3.044,-2.565,-14,1.68),(442,-2.9,-2.576,8,1.683),
           (474,-2.739,-2.523,49,1.659),(485,-2.717,-2.50,53,1.658),
           (508,-2.975,-2.505,-31,1.697),(527,-3.015,-2.48,-49,1.616),
           (542,-3.015,-2.48,-52,1.662)],
'M_BALD':[(137,-2.20,-.968,180,1.613),(187,-2.218,-.968,180,1.60),
          (205,-2.34,-.95,180,1.478),(222,-2.41,-.95,180,1.297),(236,-2.41,-.95,180,1.337),
          (237,-5.241,-2.667,33,1.60),(275,-5.29,-2.663,36,1.597),
          (329,-5.51,-2.394,35,1.598),(479,-5.61,-2.379,34,1.604),(535,-5.521,-2.345,45,1.583),
          (559,-5.245,-2.535,59,1.604),(580,-5.235,-2.524,62,1.56),
          (603,-5.422,-2.545,8,1.568),(619,-5.657,-2.539,-45,1.585),
          (637,-5.758,-2.489,-62,1.472),(647,-5.758,-2.489,-62,1.453),
          (665,-5.547,-2.574,-57,1.586),(680,-5.306,-2.641,-48,1.612)],
'W_BLUE':[(237,-1.85,-2.565,-8,1.567),(289,-1.871,-2.536,-11,1.576),
          (316,-1.903,-2.499,-16,1.58),(345,-1.887,-2.344,-5,1.489),
          (410,-1.888,-2.344,-6,1.47),(453,-1.921,-2.344,-7,1.488),
          (478,-1.93,-2.512,-46,1.531),(493,-1.923,-2.555,-41,1.558)],
'M_JUG':[(237,-3.795,-.88,131,1.783),(271,-3.507,-1.04,137,1.731),
         (285,-3.55,-.974,131,1.779),(326,-3.55,-.974,131,1.782),(421,-3.71,1.07,158,1.78)],
'ELDER':[(237,-4.576,-2.866,47,1.187),(540,-4.576,-2.866,41,1.182),
         (562,-4.626,-2.895,24,1.167),(587,-4.62,-2.884,21,1.18),(600,-4.58,-2.866,26,1.19)]}
def mark(who,g): return at(MARKS[who],g)

# Absolute compass and chin pitch from level, for planning sightlines.
# Acting leads with the eyes. These head guides are approximate, not rigid contacts.
LOOKS={
 'BOY':[(1,213,-22),(34,216,-27),(51,218,-28),(57,222,-16),(64,229,15),(73,223,18),(84,216,19),
        (237,57,7),(267,75,6),(291,57,9),(458,96,-22),(546,66,10),(608,59,9),(619,62,16),
        (634,53,-7),(649,44,-18),(669,25,-25),(683,22,-29),(692,24,-25),(700,27,-6),(705,30,-4),
        (711,40,12),(716,45,16),(720,46,17)],
 'W_BLUE':[(237,-36,-5),(262,-56,1),(269,-60,3),(278,-42,13),(289,-37,14),(306,-39,9),
           (314,-40,8),(319,-38,9),(326,-33,1),(340,-16,-21),(356,-11,-30),(401,-13,-32),
           (429,-10,-31),(439,11,-34),(453,-9,-31),(471,-38,-25),(478,-51,-22),(484,-64,4),(498,-61,0)],
 'M_CHECK':[(137,0,-1),(184,-3,0),(207,-4,-22),(219,-2,-20),(227,1,-4),(236,1,8),
            (237,-34,3),(271,-24,9),(279,19,8),(337,43,-19),(452,44,-27),(474,50,-28),
            (481,57,-17),(489,9,-2),(501,-53,3),(508,-61,10),(515,-62,-4),(524,-50,-21),(535,-47,-26),
            (547,-63,1)],
 'W_GREEN':[(85,20,-22),(102,19,-28),(118,24,-35),(122,28,-28),(127,39,14),(136,44,16),
            (237,-74,1),(263,-87,-4),(414,-68,-7),(484,17,-22),(498,48,5),(508,54,12),(515,48,-7),
            (523,40,-26),(530,31,-32),(537,25,-28),(543,5,-5),(553,-46,5),(560,-61,3),
            (570,-63,-15),(581,-67,-18),(591,-71,8),(604,-55,4)],
 'M_BALD':[(137,176,3),(193,179,-16),(215,181,-23),(224,180,-15),(230,183,2),(236,180,6),
           (237,41,1),(272,45,4),(430,61,-6),(547,59,-12),(568,63,-19),(579,64,-24),
           (587,68,-9),(593,48,-1),(602,-15,-8),(614,-53,-13),(621,-64,-9),
           (633,-63,-19),(645,-62,-24),(654,-70,-13),(679,-65,-10)],
 'M_JUG':[(237,137,-9),(270,148,-6),(288,137,4),(421,160,-4)],
 'W_YELLOW':[(85,-21,-24),(102,-30,-29),(110,-47,1),(117,-36,-17),(126,-35,-26),(134,-32,-20),
             (237,105,2),(268,129,5),(439,121,2),(489,147,4)],
 'ELDER':[(237,66,3),(287,69,7),(504,65,1),(545,42,13),(562,26,12),(586,-18,11),(605,-34,2)]}
def gaze(who,g): return at(LOOKS[who],g)

# ONE operator track. Columns g, x y z, compass bearing (unwrapped on T02),
# pitch (+up), lens on 36mm horizontal gate, optical focus in metres, f-stop.
# Each camera samples the same spline including handles outside local time.
CAM_PATH=[
 (1,-3.57,5.81,2.296,146.4,-1.6,25.7,6.60,6.3),
 (9,-3.28,5.39,2.15,144.8,-2.5,26.2,5.89,6.0),
 (21,-2.523,3.38,1.595,132.5,-5.65,28.3,3.72,5.2),
 (31,-2.151,2.01,1.168,116.1,-5.24,31.5,2.75,4),
 (37,-1.94,1.62,1.003,109.35,-3.36,33.4,2.52,3.6),
 (49,-1.563,1.43,0.958,106.81,-2.47,36,2.099,3.4),
 (55,-1.391,1.38,0.952,106.4,-0.66,36.6,1.97,3.2),
 (62,-1.247,1.302,0.971,106.2,1.53,36.7,1.79,3.2),
 (68,-1.179,1.149,0.99,104.8,2.29,35.8,1.686,3),
 (73,-1.132,.927,1.034,99.4,3.18,33.8,1.613,3),
 (78,-1.05,.549,1.076,94.9,3.96,30.6,1.564,3),
 (80,-.871,.405,1.086,99.7,3.25,31.2,1.612,3),
 (82,-.515,.299,1.096,112.8,2,35.4,1.715,3),
 (83,-.335,.237,1.099,127.7,1.5,38.5,1.803,3),
 (84,-.219,.212,1.101,144.2,1,39.5,1.97,3),
 (85,-.143,.224,1.102,169.4,.5,39.7,2.22,3),
 (86,-.159,.246,1.101,178.8,0,39.8,2.55,3),
 (87,-.238,.277,1.098,184.4,-.12,40.1,2.868,3),
 (89,-.605,.27,1.076,193,-.49,40.9,3.32,3.2),
 (91,-1.207,.09,1.047,190.6,-.99,41.7,3.49,3.4),
 (94,-2.092,-.342,1.002,178.7,-1.35,42.2,3.50,3.6),
 (98,-2.478,-.613,0.979,171.38,-2.3,43.3,3.34,3.9),
 (107,-2.775,-.686,1.125,166,-5.26,44.5,3.31,4.2),
 (119,-3.20,-.775,1.59,159.48,-14.56,43.6,3.42,4.4),
 (126,-3.317,-.837,1.742,157.66,-16.39,42.5,3.49,4.5),
 (129,-3.339,-.937,1.771,155.6,-15.54,41.7,3.51,4.4),
 (132,-3.304,-1.431,1.709,145,-13.9,38.7,3.243,4),
 (134,-3.123,-2.112,1.592,129,-10.6,35,2.892,3.6),
 (136,-2.715,-2.858,1.557,94,-1.1,31,2.414,3.3),
 (137,-2.315,-2.814,1.625,61.45,7.4,30.5,2.148,3.1),
 (139,-.917,-2.035,1.874,6,11.5,32.7,1.47,3.0),
 (141,.944,-1.962,2.071,-37.11,4.5,36.7,.977,3.1),
 (143,2.185,-1.607,2.184,-54.3,-0.9,40.1,.702,3.6),
 (145,2.472,-1.419,2.181,-60.26,-1.88,42.6,0.651,4.25),
 (150,2.505,-1.349,2.163,-66.8,2.7,46,0.645,4.4),
 (157,2.532,-1.222,2.139,-78.09,5.32,49,0.641,4.8),
 (164,2.542,-1.082,2.117,-90.9,6.06,49,0.65,4.9),
 (169,2.596,-1.013,2.101,-99.11,5.15,46.4,0.685,4.6),
 (173,2.747,-1.13,2.007,-98,1.24,43,1.212,4.1),
 (178,2.973,-1.413,1.815,-91.13,-5.52,39.5,4.513,4.8),
 (183,3.,-1.376,1.763,-90.97,-6.17,40,5.094,5.6),
 (195,2.976,-1.22,1.813,-94.10,-7.14,41,5.129,5.6),
 (206,2.915,-.941,1.87,-98.18,-8.12,42,5.188,5.6),
 (218,2.773,-0.612,1.91,-103.05,-9.15,41.4,5.03,5.5),
 (222,2.427,-0.462,1.862,-105.24,-9.43,40.54,4.733,5.1),
 (226,1.859,-.058,1.765,-110.74,-9.2,39.3,4.338,4.6),
 (230,1.142,.147,1.666,-117,-6.6,37,3.91,4),
 (234,0.406,0.069,1.582,-125,-2.24,36,3.48,3.3),
 (236,0.137,0.08,1.551,-130.5,-.39,35.5,3.301,3.1),
 (237,0.078,0.105,1.531,-133.2,.06,35.1,3.224,3.1),
 (238,.017,.16,1.511,-135.48,0.46,34.53,3.171,3.2),
 (240,-0.173,0.315,1.473,-138.92,0.8,31.7,3.059,3.6),
 (246,-0.812,1.022,1.372,-139.56,0.9,25.36,3.46,4.8),
 (254,-0.925,0.879,1.323,-142.36,0.61,25.65,3.408,5.2),
 (264,-1.021,0.648,1.297,-144.1,0.34,26.15,3.28,5.4),
 (271,-1.133,0.433,1.276,-146.1,0.88,26.25,3.10,5.1),
 (274,-1.251,.308,1.276,-149.4,2.98,26.66,2.803,4.9),
 (278,-1.58,-0.361,1.135,-159,11.47,29.8,2.053,4.5),
 (281,-1.742,-0.956,1.026,-164,23.65,34.2,1.61,4.3),
 (285,-1.781,-1.295,0.995,-165.55,30.07,38.27,1.31,4.2),
 (295,-1.805,-1.354,0.976,-165.26,31.71,39.95,1.265,4.9),
 (307,-1.839,-1.389,0.968,-165.86,32.58,40.68,1.252,5),
 (315,-1.866,-1.398,0.972,-166.42,32.24,41.15,1.178,4.9),
 (321,-1.897,-1.388,0.998,-167.61,31.52,41.46,1.145,4.8),
 (327,-1.957,-1.36,1.054,-172.26,27.76,41.7,1.029,4.8),
 (331,-2.025,-1.318,1.098,-177.51,19.53,41.8,0.918,5.1),
 (336,-2.118,-1.212,1.108,-187.18,3.94,41.9,0.731,5.8),
 (337,-2.126,-1.196,1.105,-188.57,0.59,42.1,0.711,6),
 (341,-2.139,-1.132,1.07,-191,-6.3,42.3,0.686,6.4),
 (346,-2.153,-1.098,1.04,-192,-8.71,42.8,0.705,6.8),
 (352,-2.171,-1.112,1.056,-193.51,-9.8,44.5,0.716,7),
 (363,-2.21,-1.188,1.119,-199.6,-16.7,48.2,.654,7.6),
 (377,-2.314,-1.27,1.238,-210.5,-28.46,51.2,.683,8),
 (391,-2.399,-1.34,1.302,-220.1,-32.4,51.8,.716,8),
 (406,-2.461,-1.403,1.371,-228.9,-36.83,50,.766,8),
 (424,-2.54,-1.439,1.452,-235.82,-41.09,48.3,0.845,8),
 (433,-2.56,-1.427,1.443,-236.14,-40.06,47.4,0.85,7.8),
 (444,-2.567,-1.361,1.35,-232.1,-33.8,46.7,0.855,7.5),
 (455,-2.524,-1.269,1.206,-224.54,-22.34,45.7,0.812,7.2),
 (461,-2.46,-1.207,1.134,-216.9,-15.08,46,.758,6.7),
 (466,-2.412,-1.082,1.118,-201.38,-8.9,43.1,.951,5.7),
 (470,-2.335,-.884,1.224,-186.48,-4.75,39.3,1.31,5.4),
 (474,-2.282,-.718,1.314,-178.7,-.87,37.4,1.546,5.2),
 (481,-2.229,-0.665,1.321,-179,0.13,36,1.62,5.1),
 (488,-2.339,-0.681,1.343,-177.5,1.0,35.8,1.664,5),
 (494,-2.69,-0.728,1.356,-176.77,1.13,35.37,1.553,4.8),
 (501,-3.066,-0.779,1.355,-179.1,0.31,35.2,1.534,4.8),
 (508,-3.205,-0.821,1.352,-178.95,-0.94,35.4,1.499,5),
 (516,-3.357,-0.9,1.361,-179.55,-4.55,36.1,1.368,5.5),
 (524,-3.44,-0.894,1.383,-178.21,-7.18,36.8,1.281,6.8),
 (532,-3.542,-0.916,1.365,-179.5,-6.26,36.27,1.262,6.3),
 (540,-3.668,-0.99,1.33,-178.47,-3.32,35.5,1.28,5.3),
 (547,-4.047,-1.045,1.19,-178.57,4.98,34.5,1.223,5.2),
 (556,-4.552,-1.1,1.014,-177.3,14.72,34.3,1.212,5.1),
 (564,-4.621,-1.135,0.98,-177.78,16.22,34.2,1.217,5.2),
 (577,-4.681,-1.159,0.969,-178.22,16.56,34.5,1.204,5.4),
 (589,-4.785,-1.16,0.986,-178.82,15.56,35.1,1.182,5.3),
 (596,-4.94,-1.112,1.031,-176.38,13.76,36.4,1.221,5.1),
 (601,-5.166,-.992,1.104,-172.55,9.79,36.7,1.3,5.1),
 (605,-5.493,-0.808,1.178,-171.67,5.63,37.3,1.484,5.1),
 (611,-5.778,-0.68,1.23,-174.5,2.96,38,1.698,5.2),
 (618,-5.866,-0.69,1.247,-176.45,1.29,38.6,1.725,5.2),
 (629,-5.956,-0.772,1.284,-176.66,-3.8,40.4,1.603,5.1),
 (638,-6.036,-0.834,1.243,-177.85,-5.64,41.3,1.48,5.2),
 (650,-6.224,-0.89,1.151,-180.93,-5.1,42,1.262,5.25),
 (661,-6.415,-0.949,1.073,-181.98,-4.26,42.5,1.141,6),
 (669,-6.479,-0.994,1.043,-181.06,-3.29,43.6,1.085,6.6),
 (681,-6.496,-1.066,1.038,-180.57,-2.71,43.9,1.048,7.1),
 (689,-6.504,-1.112,1.035,-180.70,-2.16,44.2,0.961,7.4),
 (695,-6.514,-1.185,1.033,-181.36,0.71,46.5,1.003,6.5),
 (701,-6.521,-1.247,1.022,-181.93,4.03,48.3,1.064,5.4),
 (707,-6.527,-1.286,1.01,-182.14,6.24,49.3,1.034,4.8),
 (715,-6.531,-1.322,1.001,-182.65,8.18,49.9,1.027,4.3),
 (720,-6.532,-1.33,0.998,-182.86,8.67,50.16,1.018,4)]
def camera_at(g): return at(CAM_PATH,g)
def camera_matrix(g):
    x,y,z,a,e,*_=camera_at(g)
    return pose((x,y,z),(90+e,0,-a))
def frame_point(g,u,v,d):
    """World location at screen fraction (u,v from top left), optical depth d."""
    w=d*36/camera_at(g)[5]
    return pt(camera_matrix(g),((u-.5)*w,(.5-v)*w*9/16,-d))
def project(g,p):
    q=pt(camera_matrix(g).inverted(),p)
    w=-q.z*36/camera_at(g)[5]
    return (.5+q.x/w,.5-q.y*16/(9*w),-q.z)

def _cameras():
    coll=collection('BASE_Cameras')
    for sid,n in FRAMES.items():
        data=bpy.data.cameras.new('CAM_'+sid)
        cam=bpy.data.objects.new(data.name,data)
        coll.objects.link(cam)
        data.sensor_fit='HORIZONTAL'
        data.sensor_width=36
        data.clip_start=.008
        data.clip_end=25000
        data.dof.use_dof=True
        data.dof.aperture_blades=9
        for f in range(-1,n+3):
            x,y,z,b,p,l,d,a=camera_at(gf(f,sid))
            cam.location=x,y,z
            cam.rotation_euler=(rad(p+90),0,rad(-b))
            data.lens=l
            data.dof.focus_distance=d
            data.dof.aperture_fstop=a
            for prop in ['location','rotation_euler']: cam.keyframe_insert(prop,frame=f)
            for prop in ['lens','dof.focus_distance','dof.aperture_fstop']: data.keyframe_insert(prop,frame=f)
        linear(cam)
        linear(data)
# T02 is still late spring when the lens travels east through the empty
# aisle. The three doors and both men enter the set behind the lens, at
# g140. Bake that once here for the detailed packages and for their proxies.
SUMMER_ENTRY=140
def _summer_entry():
    for id in ('DOORS','CHECK','BALD'):
        for name in (id,'PROXY_'+id):
            c=bpy.data.collections.get(name)
            if not c: continue
            for o in c.all_objects:
                if o.type in {'ARMATURE','LIGHT','CAMERA'}: continue
                if o.type=='EMPTY' and not o.instance_collection: continue
                if o.get('BASE_entry') or not o.visible_camera or o.hide_render: continue
                o.visible_camera=False
                o.keyframe_insert('visible_camera',frame=lf(SUMMER_ENTRY-1,'S3'))
                o.visible_camera=True
                o.keyframe_insert('visible_camera',frame=lf(SUMMER_ENTRY,'S3'))
                o['BASE_entry']=SUMMER_ENTRY

def setup_shot(shot_id):
    s=bpy.context.scene
    if shot_id=='S3': _summer_entry()
    s.camera=bpy.data.objects['CAM_'+shot_id]
    s.frame_start=1
    s.frame_end=FRAMES[shot_id]
    s.frame_set(1)

# ------------------------------------------------------- Blockout only
# Stand-ins are deliberately simple, with enough articulation to check sight
# lines, grips and joints in time. No region may depend on a stand-in existing.
def _rgb(s):
    return tuple(((int(s[j:j+2],16)/255+.055)/1.055)**2.4 for j in (0,2,4))
def _mat(col):
    name='BLOCK_'+col
    m=bpy.data.materials.get(name)
    if not m:
        m=bpy.data.materials.new(name)
        m.diffuse_color=(*_rgb(col),1)
        m.use_nodes=True
        m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=m.diffuse_color
    return m
def _box(id,label,loc,size,col,parent=None,m=None,sides=4,b=.0):
    name='PROXY_'+id+'_'+label
    mesh=None
    if size:
        mesh=bpy.data.meshes.new(name)
        import bmesh
        bm=bmesh.new()
        if sides==4: bmesh.ops.create_cube(bm,size=1)
        else: bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=sides,radius1=.5,radius2=.5,depth=1)
        bmesh.ops.scale(bm,vec=V(size),verts=bm.verts[:])
        bm.normal_update()
        if b>0:
            edges=[e for e in bm.edges if sides==4 or abs(e.verts[0].co.z-e.verts[1].co.z)<1e-5]
            bmesh.ops.bevel(bm,geom=edges,offset=min(b,min(size)*.48),segments=2,affect='EDGES')
            bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(_mat(col))
    ob=bpy.data.objects.new(name,mesh)
    bpy.data.collections['PROXY_'+id].objects.link(ob)
    if parent: ob.parent=parent
    ob.matrix_basis=m if m is not None else tr(loc)
    return ob
def _root(id,name,track):
    o=_box(id,name,(0,0,0),None,None)
    return bake(o,track)
def _stick(id,label,a,b,width,col,parent=None):
    d=V(b)-V(a)
    m=tr((V(a)+V(b))*.5)@d.to_track_quat('Z','Y').to_matrix().to_4x4()
    return _box(id,label,None,(width,width,d.length),col,parent,m,sides=8)
def _street():
    r='ROOF'
    _box(r,'tiles',(-1.5,1,-.145),(15.5,12.5,.29),'BC8068')
    for i in range(1,36):
        _box(r,'joint',(TILE_ORIGIN[0]+TILE*i,1,.0001),(GROUT,12,.0002),'917461')
    for i in range(1,29):
        _box(r,'joint',(-1.5,TILE_ORIGIN[1]+TILE*i,.0001),(15,GROUT,.0002),'917461')
    for x,y,w,h in [(6.125,1,.25,12),(-9.125,1,.25,12),(-1.5,-5.125,15.5,.25),(-1.5,7.125,15.5,.25)]:
        _box(r,'lime',(x,y,.475),(w,h,.95),'C2B8A9')
        _box(r,'cap',(x,y,.975),(w+.04,h+.04,.05),'D1C8B9',b=.007)
    for i in range(12):
        a=i*30
        _box(r,'planter',None,(.14,.442,.55),'B86241',m=rot('Z',a)@tr((.83,0,.275)),b=.018)
    t='TOWN'
    _box(t,'bay',(0,-5500,SEA_Z-.1),(24000,10880,.2),'749AAB' if STATE!='D' else '9A93A9')
    for key,(p,d) in NEIGHBOURS.items():
        _box(t,key,V(p)-V((0,0,6)),(*d,12),'D49B86' if key=='shutters' else 'DBCDB8')
    for key,(ps,d,h) in TANKS.items():
        for p in ps:
            _box(t,'tank',V(p)+V((0,0,h/2)),(d,d,h),
                 {'dark':'434041','turquoise':'459B9C','pink':'E3D5B8'}[key],sides=14,b=.08)
    _box(t,'hut',V(HUT[0])+V((0,0,1.1)),HUT[1],'D39D8A')
    _box(t,'stack',V(CHIMNEY)-V((0,0,1.2)),(1,.6,2.4),'E0DBCC')
    for i in [-1,0,1]:
        _box(t,'pot',V(CHIMNEY)+V((i*.28,0,.175)),(.19,.19,.35),'B27D66',sides=8)
    _box(t,'dome_drum',V(DOME)-V((0,0,27)),(14,14,32),'C3AA8C',sides=24)
    _box(t,'dome',V(DOME)-V((0,0,8.1)),(14,14,8),'879497',sides=24,b=3.8)
    _box(t,'lantern',V(DOME)-V((0,0,2.1)),(2.5,2.5,4.2),'C8BC9C',sides=12)
    for k in range(13):
        z=1.3+((k*23+4)%7)*1.14
        _box(t,'quarter',(121.+k*.31,-44.-k*4.624,.5*z-8),(8,5.4,z+16),['C6BCAD','CFA997','D7CDCA','B08E75'][k%4])
    for k in range(23):
        for side in (-1,1):
            x,y=side*(26+3*(k%5)),(k-12)*4.63
            if side==-1 and y<-6: continue
            if side==1 and y<-9: continue
            z=1.7+(k*17%7)*.30
            _box(t,'roof',(x,y,z-6),(6,4.8,12),['C6BCAD','CFA997','D7CDCA','B08E75'][k%4])
    for i in range(18):
        # notch southwest on the ray to the evening sun
        y=40*i-373
        z=23+7*abs(i-6)+10*sin(i*.71)
        _box(t,'ridge',(-480+i%2*7,y,.5*z-32),(110,54,z+64),'AAB6C0',b=25)
def _tree():
    t='TREE'
    for a,b in zip([.49,.85,1.5,2.03],[.85,1.5,2.03,2.32]):
        x,r=trunk(a)
        y,_=trunk(b)
        _stick(t,'Bark',x,y,2*r,'483C32')
    for i,p in enumerate(LIMBS):
        q=V(trunk(2.3)[0])
        mid=q.lerp(V(p),.51)
        mid.z+=.30
        _stick(t,'major',q,mid,.246,'4A3D34')
        _stick(t,'branch',mid,p,.134,'4A3D34')
    for i,(x,y,z,w,h) in enumerate([(.16,0,4.23,2.2,1.4),(-1.62,-.45,3.7,1.72,1.53),
            (1.56,.40,3.56,2.18,1.15),(-1.97,-1.42,3.09,1.67,.85),(2.29,.27,3.05,1.03,.63),
            (1.31,-1.085,3.29,1.55,1.01),(-.09,1.48,3.865,1.82,1.33)]):
        _box(t,'blossom' if STATE=='A' else 'leaves',(x,y,z),(w,w*.85,h),
             ('F8F4E8','EDEACB','FFFAF0')[i%3] if STATE=='A' else ('568237','619336','426F2D')[i%3],sides=9,b=.21)
    s=_root(t,'spur',lambda g:tr(spur(g)))
    # A 20 cm hook in the XZ plane, open on the sky side.
    line=[(0,0,0),(0,0,.165)]
    for i in range(11):
        t0=rad(-90+i*20)
        line.append((-.013+.10*cos(t0),.008+.006*i,.289+.10*sin(t0)))
    line.extend([(-.084,.13,.512),(.13,.17,.78)])
    for a,b in zip(line,line[1:]):
        _stick(t,'hook',a,b,.009,'735334',s)
    for j in range(8):
        _box(t,'spurleaf',((-1)**j*.029,.012,.089+j*.024),(.066,.024,.025),'598B37',s,b=.009)
    if STATE=='C':
        _box(t,'unripe',(0,0,-.048),(.048,.048,.06),'ADC447',s,sides=12,b=.017)
    for k,p in enumerate(PAIR):
        _stick(t,'spray',(1.31,-.88,3.07),V(p)+V((0,0,.244)),.021,'5C4938')
        tip=V(p)+V((0,0,.244))
        if STATE!='C':
            _stick(t,'stalk',tip,V(p)+V((0,0,.011)),.004,'725442')
            continue
        o=_pear_block(None,None)
        stalk=_box(t,'stalk',(0,0,0),(.004,.004,1),'725442',sides=6)
        for f,g in frames():
            p1,h=green_pear(k,g)
            o.location=p1-V((0,0,h*.5))
            o.scale=(h/PEAR_H,)*3
            low=p1+V((0,0,h*.5-.001))
            stalk.location=(low+tip)*.5
            stalk.rotation_euler=(tip-low).to_track_quat('Z','Y').to_euler()
            stalk.scale.z=(tip-low).length
            for obj in (o,stalk):
                obj.keyframe_insert('location',frame=f)
                obj.keyframe_insert('scale',frame=f)
            stalk.keyframe_insert('rotation_euler',frame=f)
def _garden():
    t='GARDEN'
    if STATE=='A': return
    for k,(x,X,y,Y) in BEDS.items():
        if STATE=='B' and k!='S1': continue
        _box(t,k,((x+X)/2,(y+Y)/2,.2475),(X-x-.001,Y-y-.002,.495),'71503D')
        for j in range(3):
            _box(t,'plank',((x+X)/2,Y-.02,.096+.183*j),(X-x,.04,.175),'8B674C')
        _box(t,'dirt',((x+X)/2,(y+Y)/2,.50),(X-x-.07,Y-y-.07,.02),'B19862' if STATE=='D' else '49322B')
    _box(t,'waterer',V(BOTTLE)+V((0,0,.045)),(.12,.12,.09),'AA6048',sides=12,b=.007)
    _box(t,'bottleneck',V(BOTTLE)+V((0,0,.092)),(.026,.026,.092),'386947',sides=10)
    _box(t,'bottle',V(BOTTLE)+V((0,0,.236)),(.08,.08,.228),'376F4F',sides=10,b=.02)
    if STATE=='B':
        o=_root(t,'plug',lambda g:tr(plug(g)))
        _box(t,'roots',(0,0,-.06),(.13,.13,.12),'352920',o,sides=10)
        _stick(t,'stem',(0,0,0),(0,0,.346),.009,'659030',o)
        for j in range(9):
            _box(t,'leaf',(.037*(-1)**j,.024*sin(j*1.8),.11+j*.027),(.087,.046,.023),'629F23',o,b=.009)
    for x,y,h in SAPLINGS:
        if STATE=='B' and (x==-2.1 or x< -3.8 or x>-.6): continue
        if STATE!='D': h*=.41
        _stick(t,'tree',(x,y,.51),(x,y,.51+h),.019,'665035')
        _box(t,'green',(x,y,.51+.8*h),(.4*h,.4*h,.51*h),'477634',b=.073)
def _life():
    t='LIFE'
    _box(t,'soil',(0,0,.25),(1.53,1.53,.5),'493226',sides=32)
    for p in LAUNDRY:
        _stick(t,'post',(p[0],p[1],-.80),p,.03,'533932')
    _stick(t,'rope',*LAUNDRY,.009,'796F58')
    for i,(u,w,h,c) in enumerate([(.235,.9,.6,'F9F2D7'),(.57,.45,.45,'258885'),(.82,.45,.45,'D56632')]):
        p=V(LAUNDRY[0]).lerp(V(LAUNDRY[1]),u)
        _box(t,'cloth',None,(w,.02,h),c,m=pose(p-V((0,0,h/2)),(2,0,-57)))
    if STATE in ('A','D'):
        o=_root(t,'can',can)
        _box(t,'blue',(0,0,0),(.16,.16,.17),'2670B0',o,sides=16,b=.006)
        for p in (CAN_REAR,CAN_TOP):
            _stick(t,'grip',V(p)-V((.05,0,0)),V(p)+V((.05,0,0)),.022,'6E4926',o)
            for s in [-1,1]:
                _stick(t,'loop',V(p)+V((.05*s,0,0)),(.05*s,p[1]*.40,.058),.009,'3678A9',o)
        _stick(t,'spout',SPOUT,ROSE,.026,'2F6FB0',o)
        _box(t,'rose',None,(.053,.053,.04),'E6C270',o,m=tr(ROSE)@rot('X',-55),sides=12)
        if STATE=='A':
            wet=_box(t,'wet',V(WATER_ZONE)+V((0,0,.0006)),(.315,.266,.001),'211A16',sides=24)
            for f,u in [(39,.001),(41,.41),(55,.94),(73,1.)]:
                wet.scale=(u,u,1)
                wet.keyframe_insert('scale',frame=f)
            for j in range(10):
                stream=[_box(t,'jet',(0,0,0),(.004,.004,1),'BDEBF1',sides=6) for _ in range(5)]
                for w in stream: w.rotation_mode='QUATERNION'
                for f in range(34,78):
                    lo=max(0.,f-68.5-.125*(j%4))
                    hi=min(7.8,max(lo,f-34.35-.16*(j%5)))
                    a=jet(j,f-lo,lo/FPS)
                    for k,w in enumerate(stream):
                        age=lo+(hi-lo)*(k+1)*.2
                        b=jet(j,f-age,age/FPS)
                        if b.z<SOIL_Z<a.z:
                            b=a.lerp(b,(a.z-SOIL_Z)/(a.z-b.z))
                        d=b-a
                        u=(.56+.44*ease(f,34,40))*(1-.69*ease(f,61,72)) if a.z>SOIL_Z and d.length>.0005 else .0001
                        w.location=(a+b)*.5
                        w.scale=(u,u,max(.0001,d.length))
                        if u>.001: w.rotation_quaternion=d.to_track_quat('Z','Y')
                        for path in ('location','scale','rotation_quaternion'): w.keyframe_insert(path,frame=f)
                        a=b
                for w in stream: linear(w)
            bug=_root(t,'butterfly',lambda g:tr(butterfly(g))@rot('X',-25))
            _box(t,'thorax',(0,0,0),(.005,.018,.006),'733224',bug)
            for sign in (-1,1):
                wing=_box(t,'wing',(0,0,0),None,None,bug)
                for i in (0,1):
                    _box(t,'wing',(sign*(.010-i*.002),-.004+i*.009,0),
                         (.021-.006*i,.011,.0015),'E25518' if not i else 'BA4117',wing)
                for half in range(169):
                    flap=(half%7)/7
                    wing.rotation_euler.y=-sign*rad(28+51*cos(2*pi*flap))
                    wing.keyframe_insert('rotation_euler',frame=half/2)
                linear(wing)
            for j in range(34):
                hit=12+(j*7)%51
                p=frame_point(hit,.06+((j*37)%87)*.01,.11+((j*17)%81)*.01,.86+j*.115)
                petal=_box(t,'petal',p,(.012,.009,.002),'FAFAF2')
                for f in range(0,90,6):
                    dt=(f-hit)/FPS
                    q=p+dt*V((-.20,-.031,-.34-.045*(j%5)))
                    q.y+=.032*sin(6*dt+j)
                    q.z=max(.502 if q.xy.length<.76 else .003,q.z)
                    petal.location=q
                    petal.rotation_euler=(dt*5+j,.42*cos(9*dt+j),dt*2)
                    for path in ('location','rotation_euler'): petal.keyframe_insert(path,frame=f)
def _doors():
    t='DOORS'
    if STATE not in 'CD': return
    for x in TRESTLES[:6 if STATE=='D' else 4]:
        _box(t,'beam',(x,TABLE_Y,.725),BEAM,'755339')
        for y in [-2.02,-1.38]:
            for k in [-1,1]:
                _stick(t,'leg',(x+k*.215,y,.01),(x,y,.72),.076,'77583E')
    for name,c,d in [('blue','49A0C6','3888A1'),('yellow','DEC045','BC9928'),('red','BF3430','A12526')]:
        o=_root(t,name,lambda g:door(g,name))
        _box(t,'door',(-1,0,.017),(2,.8,.034),d,o)
        for a in (-.345,.345):
            _box(t,'stile',(-1,a,.037),(2,.11,.006),c,o)
        for x,w in [(-.55,.62),(-1.4,.72)]:
            _box(t,'muntin',(x,0,.037),(w,.072,.006),c,o)
        for x,w in [(-.12,.24),(-.95,.18),(-1.88,.24)]:
            _box(t,'rail',(x,0,.037),(w,.58,.006),c,o)
        if name!='yellow':
            _box(t,'knob',V(BLUE_KNOB if name=='blue' else RED_KNOB)+V((0,0,.036)),
                 (.055,.055,.062),'DBB86F' if name=='blue' else 'F5E8CA',o,sides=12,b=.02)
    if STATE!='D': return
    for k,p,d,c in [('bench',BENCH,BENCH_SIZE,'725039'),('stool',STOOL,(.32,.32),'439069')]:
        _box(t,k,(p[0],p[1],.42),(*d,.06),c)
        for u in [-1,1]:
            for v in [-1,1]:
                _box(t,'support',(p[0]+u*.35*d[0],p[1]+v*.35*d[1],.20),(.037,.037,.4),c)
    for (k,p),(w,h,col) in zip(DISHES.items(),[(.16,.04,'C9B79A'),(.16,.24,'417952'),(.074,.1,'5B948F'),(.17,.021,'7C8275'),
        (.22,.032,'839497'),(.16,.075,'7D8A98'),(.2,.023,'97A0AC'),(.098,.22,'6788AF'),(.068,.09,'E9E0CD'),
        (.08,.07,'C8CCC9'),(.18,.044,'B9483D'),(.145,.057,'8292A3')]):
        _box('SUPPER',k,V(p)+V((0,0,h/2)),(w,w,h),col,sides=16,b=.01)
    for k,h,w,c in [('roll',.06,.08,'6D4027'),('loaf',.085,.145,'A16936'),('olives',.04,.113,'838735')]:
        _box('SUPPER',k,V(DISHES[k])+V((0,0,.025+h*.5)),(w,w,h),c,sides=14,b=.02)
def _fruit():
    if STATE!='D': return
    t='FRUIT'
    a=_root(t,'board',board)
    _box(t,'foot',(0,0,-.0405),(.15,.15,.045),'8D6036',a,sides=32,b=.007)
    _box(t,'disc',(0,0,-.009),(.35,.35,.018),'A97449',a,sides=48,b=.004)
    for i in range(36):
        _box(t,'rim',None,(.020,.03,.017),'397F79',a,rot('Z',10*i)@tr((.165,0,.0035)))
    n=_root(t,'knife',knife)
    _box(t,'steel',(0,0,.02),(.0025,.15,.04),'787674',n)
    _box(t,'handle',KNIFE_HANDLE,(.024,.10,.026),'553122',n,b=.005)
    c=_root(t,'core',core)
    _pear_block(c,0)
    _box(t,'stem',(0,0,.105),(.003,.003,.03),'573A19',c)
    for i in [1,-1]:
        b=_root(t,'cheek'+('A' if i==1 else 'B'),cheek_a if i==1 else cheek_b)
        _pear_block(b,i)

def _pear_block(parent,side):
    # Faceted proxy, split in the actual cutting planes. The shared profile
    # lets the hand, knife and twig builders check their gaps at true size.
    import bmesh
    bm=bmesh.new()
    rings=[]
    for z,r in PEAR_PROFILE:
        rings.append([bm.verts.new((r*cos(j*pi/10),r*sin(j*pi/10),z)) for j in range(20)])
    for a,b in zip(rings,rings[1:]):
        for j in range(20):
            face=bm.faces.new((a[j-1],a[j],b[j],b[j-1]))
            if side is not None and 7<=j<=13: face.material_index=1
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    for sign in ([] if side is None else [side] if side else [-1,1]):
        result=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                     plane_co=(sign*CUT_X,0,0),plane_no=(sign,0,0),dist=1e-7,
                     clear_inner=bool(side),clear_outer=not side)
        rim=[e for e in result['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and e.is_boundary]
        for face in bmesh.ops.holes_fill(bm,edges=rim,sides=0)['faces']: face.material_index=2
    if side: bmesh.ops.translate(bm,verts=list(bm.verts),vec=(-side*CUT_X,0,-.0475))
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if side is None:
        ob=_box('TREE','growth',(0,0,0),(.05,.05,.05),'A4C936')
    else:
        ob=_box('FRUIT','profile',(0,0,0),(.05,.05,.05),'D3BE44',parent)
        for col in ('D8612D','F6E5B7'): ob.data.materials.append(_mat(col))
    bm.to_mesh(ob.data)
    bm.free()
    return ob

# Articulated boxes for contacts. The character modules replace the proxies.
def _actor(w):
    id=OWNERS[w]
    h=HEIGHT[w]
    col,hair,top,pants={
      'BOY':('E3AE8C','CB9D60','C8392B','314956'),
      'W_BLUE':('D69F7D','553626','246775','246775'),
      'M_CHECK':('905A38','2D211B','DFCEA5' if STATE=='C' else 'BD8743','5F6240'),
      'W_GREEN':('E9AD8E','C36732','BCCA92' if STATE=='B' else '799A43','5B3E25'),
      'W_YELLOW':('976344','241B1F','DF9E21','313E5B'),
      'M_BALD':('B9845F','CEC9B9','B84224' if STATE=='C' else '347F87','637132'),
      'ELDER':('76452E','DFD4C5','813831','653031'),
      'M_JUG':('573222','35211D','50282B','3D3226')}[w]
    # keyed upper body, head and props. Simple segment geometry for arms.
    child=w=='BOY'
    hh=.21 if child else .24
    width=.27 if child else (.455 if w=='M_JUG' else .366)
    def body(g):
        x,y,d,z=mark(w,g)
        off=.30 if STATE=='B' else (.20*ease(g,182,221) if STATE=='C' else .035)
        if STATE=='D' and w=='W_BLUE': off+=.165*(ease(g,322,349)-ease(g,456,476))
        if STATE=='D' and w=='BOY': off+=.079*(ease(g,629,666)-ease(g,688,699))
        if STATE=='D' and w=='W_GREEN': off+=.147*(ease(g,495,523)-ease(g,532,550))
        return tr((x,y,z))@rot('Z',-d)@tr((0,off,0))
    def head(g):
        az,pitch=gaze(w,g)
        p=pt(body(g))
        if child and STATE=='D':
            to=rot('Z',-az)@rot('X',pitch)
            p=p.lerp(V(B_MOUTH)-axis(to,(0,.093,-.041)),ease(g,692,700)*(1-ease(g,702,712)))
        return tr(p)@rot('Z',-az)@rot('X',pitch)
    o=_root(id,w+'Head',head)
    _box(id,'Face',(0,0,0),(.177,.187,hh),col,o,b=.047)
    _box(id,'nose',(0,.097,-.009),(.036,.027,.049),col,o,b=.01)
    # Small marks for the direction of the face and the three expression cues.
    for sign in [-1,1]:
        eye=_box(id,'eye',(.033*sign,.094,.007),(.021,.004,.009),'4D352E',o,b=.001)
        lip=_box(id,'mouth',(.013*sign,.094,-.047),(.028,.004,.004),'753D30',o)
        if w not in ['BOY','W_BLUE','W_GREEN','M_CHECK']: continue
        for f,g in frames():
            closed=0
            smile=0
            surprise=0
            if w=='BOY':
                closed=ease(g,700,701)-ease(g,704,705)
                smile=ease(g,56,65)-ease(g,90,100)+ease(g,604,615)-ease(g,622,635)+ease(g,706,717)
            if w=='W_BLUE':
                closed=ease(g,315,317)-ease(g,318,320)
                smile=ease(g,315,323)-ease(g,330,344)
            if w=='W_GREEN':
                surprise=ease(g,509,521)-ease(g,529,539)
                smile=ease(g,537,547)-ease(g,567,586)
            if w=='M_CHECK': smile=ease(g,481,501)-ease(g,508,520)
            eye.scale.z=1-.84*closed+.65*surprise
            lip.rotation_euler.y=-sign*rad(21*smile)
            lip.scale.z=1+1.5*smile+2.3*surprise
            lip.location.z=-.047+.004*smile-.004*surprise
            for obj,k in [(eye,'scale'),(lip,'rotation_euler'),(lip,'scale'),(lip,'location')]:
                obj.keyframe_insert(k,frame=f)
    if w not in ['M_BALD','M_JUG']:
        _box(id,'Hair',(0,-.019,.078),(.202,.211,.116),hair,o,b=.047)
        if w in ['W_YELLOW','W_BLUE']:
            _box(id,'bun',(0,-.085,.139),(.117,.108,.097),hair,o,b=.042)
        if w in ['W_GREEN','ELDER']:
            _box(id,'bob',(0,-.071,-.01),(.237,.158,.254),hair,o,b=.058)
    if w in ['M_CHECK','M_BALD']:
        _box(id,'moustache',(0,.092,-.047),(.107,.021,.028),hair,o,b=.009)
    o=_root(id,w,body)
    _box(id,'neck',(0,-.022,-.139),(.114,.10,.145),col,o,b=.02)
    _box(id,'shirt',(0,-.027,-h*.259),(width,h*.139,h*.31),top,o,b=.021 if child else .041)
    if child:
        for k in range(9):
            _box(id,'stripe',(0,-.027,-.176-k*.04),(.271,.182,.015),'EBD8BC',o,b=.003)
        _box(id,'pocket',(-.065,.066,-.266),(.081,.006,.087),'9C4B34',o,b=.002)
    if w=='W_BLUE':
        _box(id,'hem',(0,-.043,-.934),(.455,.322,.635),top,o,b=.061)
    if w=='M_CHECK':
        if STATE=='D':
            for k in range(8):
                _box(id,'weft',(0,.101,-.258-k*.056),(.342,.0036,.011),'CDA067',o)
        for k in range(7):
            _box(id,'stripe',(-.15+.05*k,.101,-.464),(.011,.003,.443),'E8D09D',o)
    # Seat and planted marks
    def leg(g,i):
        x,y,d,z=mark(w,g)
        return tr((x,y,.5*(z-.38*h)))@rot('Z',-d)@tr((i*width*.25,0,0))
    for j,(side,i) in enumerate([('R',1),('L',-1)]):
        legob=_box(id,w+'Bottom',None,(width*.42,.163,1),pants,m=leg(START,i),b=.023)
        for f,g in frames(0):
            mat=leg(g,i)
            legob.location=mat.translation
            legob.scale.z=2*mat.translation.z
            legob.rotation_euler.z=rad(-mark(w,g)[2])
            for k in ('location','scale','rotation_euler'): legob.keyframe_insert(k,frame=f)
        def target(g):
            if STATE=='A': return can_grip(side,g)
            if STATE=='B':
                if w=='W_GREEN':
                    delta=V((i*.058,0,(-.03 if i==1 else -.091)))
                    p=plug(g)+delta
                    p.z=max(.544,p.z)
                    return p+V((i*.019,0,.025))*(ease(g,115,118)-ease(g,120,122)+ease(g,122,124)-ease(g,124,126))
                if side=='R':
                    return V(at([(89,-1.27,-3.98,.584),(111,-1.27,-3.98,.579),(114,-1.324,-3.96,.662),
                        (122,-1.858,-3.751,.614),(125,-1.91,-3.71,.538),(126.6,-1.902,-3.712,.582),
                        (128,-1.911,-3.71,.538),(134,-1.914,-3.709,.548)],g))
                return V(at([(89,-1.715,-3.833,.56),(108,-1.779,-3.832,.548),
                           (116,-1.81,-3.77,.547),(121,-1.98,-3.69,.54),(125,-1.944,-3.839,.584)],g))
            if STATE=='C': return door_grip(w,side,g)
            default=pt(body(g),(i*width*.74,.19,-h*.418))
            if w=='M_CHECK' and side=='R': return glass(g)-V((0,.034,0))
            if w=='W_GREEN' and side=='R' and g<=507:
                return (cup(g)+V((0,-.035,0))).lerp(default,ease(g,487,507))
            if w=='M_JUG': return pitcher_grip(side,g)
            if w=='W_BLUE':
                if side=='R' and g<=451: return handle(g).lerp(board_grip(w,side,g),ease(g,441,452))
                if side=='L':
                    if g<288: return V(at([(237,-2.04,-2.165,1.139),(256,-2.066,-2.155,1.171),
                      (265,-2.185,-2.182,1.471),(273,-2.141,-2.142,1.306),(288,*belly(288))],g))
                    if g<=353: return belly(g)+V((-.027,-.026,0))
                    if g<449: return V(at([(353,*belly(g)),(358,-2.081,-1.86,1.026),(365,-2.065,-1.861,.919),
                       (376,-2.137,-1.849,1.022),(395,-2.077,-1.866,.919),
                       (411,-2.154,-1.838,1.043),(430,-2.18,-1.94,.892),(449,*board_grip(w,side,449))],g))
            if w=='BOY':
                if g<335:
                    wave=at([(238,-.15),(245,.105),(250,.172),(255,.068),(261,.184),(266,.105),
                        (270,.166),(281,-.11),(301,-.342),(335,-.5)],g+(1 if i==1 else -1))[0]
                    return pt(body(g),(i*.255,.142,wave)).lerp(default,ease(g,295,335))
                if side=='R' and g<635:
                    arrival=V(at([(614,-6.387,-2.604,.699),(622,-6.257,-2.441,.986),
                                  (628,-6.239,-2.343,1.018),(635,*board_grip(w,side,635))],g))
                    return default.lerp(arrival,ease(g,610,615))
                if side=='L' and g<637:
                    goal=board_grip(w,side,637)
                    return default.lerp(goal,ease(g,626,637))
                if side=='R' and g>677:
                    off=V((.017,-.025,.033-.055*ease(g,690,698)))
                    return V(at([(677,*board_grip(w,side,677)),(682,-6.37,-1.992,1.018),
                        (686,-6.409,-1.906,1.007),(690,*(pinch(690)+off))],g)) if g<690 else pinch(g)+off
            if (w,side) in HOLD:
                a,b,k=HOLD[w,side]
                u=ease(g,a-16,a)*(1-ease(g,b,b+10) if b<720 else 1)
                if w=='W_GREEN' and side=='R':
                    default=default.lerp(pt(body(g),(.196,.234,-.064)),ease(g,503,511)*(1-ease(g,517,527)))
                return default.lerp(board_grip(w,side,g),u)
            if side=='R' and w in ['ELDER','W_YELLOW']: return pt(body(g),(.192,.328,-.1+.084*cos(g*.37)))
            return default
        def joints(g):
            sh=pt(body(g),(i*width*.47,0,-.245 if not child else -.19))
            hand=target(g)
            # Bend elbows in the shoulder plane. Nominal two-link reach.
            length=(hand-sh).length
            A=h*.174
            B=h*.209
            delta=(hand-sh).normalized()
            pole=axis(body(g),(i*.5,-.63,-1))
            pole-=delta*pole.dot(delta)
            reach=max(abs(A-B)+.001,min(length,A+B-.001))
            slide=(reach*reach+A*A-B*B)/(2*reach)
            lever=max(.0001,A*A-slide*slide)**.5
            elbow=sh+delta*(slide*length/reach)+pole.normalized()*lever
            return sh,elbow,hand
        hand=_root(id,w+side,lambda g:tr(joints(g)[2]))
        s=.073 if child else .088
        _box(id,'hand',(0,0,0),(s,s*.74,s),col,hand,b=.019)
        if side=='R' and child:
            def wrist(g):
                a,b,c=joints(g)
                v=(b-c).normalized()
                return tr(c+v*.052)@v.to_track_quat('Z','Y').to_matrix().to_4x4()
            band=_root(id,'beads',wrist)
            _box(id,'cord',(0,0,0),(.093,.093,.009),'B64224',band,sides=10)
            _box(id,'bead',(0,.046,0),(.015,.015,.015),'359A9A',band,b=.006)
        if side=='R' and w=='W_YELLOW' and STATE=='D':
            _box(id,'drink',(0,.031,.028),(.065,.065,.08),'D9B23A',hand,sides=10)
        if side=='R' and w=='ELDER':
            _box(id,'fan',(0,.016,.128),(.216,.019,.211),'E0CBA6',hand,b=.008)
        for k in (0,1):
            arm=_box(id,'sleeve' if k==0 else 'forearm',(0,0,0),(s*1.15,s*1.03,1),top if k==0 else col,sides=8)
            arm.rotation_mode='QUATERNION'
            q0=None
            for f,g in frames(0):
                a,b=joints(g)[k:k+2]
                arm.location=(a+b)/2
                arm.scale.z=(b-a).length+s*.49
                q=(b-a).to_track_quat('Z','Y')
                if q0 and q.dot(q0)<0: q.negate()
                q0=q
                arm.rotation_quaternion=q
                for key in ['location','rotation_quaternion','scale']: arm.keyframe_insert(key,frame=f)
    if STATE=='D' and w=='W_GREEN':
        c=_root(id,'drink',lambda g:tr(cup(g)))
        _box(id,'vessel',(0,0,0),(.076,.076,.086),'F2E5CC',c,sides=10,b=.006)
    if STATE=='D' and w in ['M_CHECK','M_JUG']:
        check=w=='M_CHECK'
        p=_root(id,'drink',lambda g:tr(glass(g) if check else pitcher(g)))
        _box(id,'vessel',(0,0,0),(.07,.07,.11) if check else (.15,.15,.22),'4B9987' if check else 'A9BDC3',p,sides=14,b=.012)
        if not check: _box(id,'handle',PITCHER_R,(.023,.022,.111),'93B0B9',p,b=.01)
def _ambient(s):
    w=bpy.data.worlds.new('BASE_PlainSky')
    w.use_nodes=True
    s.world=w
    t=w.node_tree
    bg=t.nodes.get('Background')
    def node(k): return t.nodes.new('ShaderNode'+k)
    tc,sep,alt,mix=node('TexCoord'),node('SeparateXYZ'),node('MapRange'),node('MixRGB')
    t.links.new(tc.outputs['Generated'],sep.inputs[0])
    t.links.new(sep.outputs[2],alt.inputs[0])
    alt.inputs[1].default_value=0
    alt.inputs[2].default_value=.60
    t.links.new(alt.outputs[0],mix.inputs[0])
    t.links.new(mix.outputs[0],bg.inputs[0])
    for j in (0,1):
        mix.inputs[2-j].default_value=(*_rgb(SKY[STATE][j]),1)
    bg.inputs[1].default_value={'A':1.07,'B':1.05,'C':1.08,'D':.98}[STATE]
    if STATE=='B': return
    d=bpy.data.lights.new('BASE_Sun','SUN')
    o=bpy.data.objects.new('BASE_LAMP_Sun',d)
    s.collection.objects.link(o)
    az,el=SUN[STATE]
    o.rotation_euler=(rad(90-el),0,rad(180-az))
    d.angle=rad(.65)
    d.color=(1,.73,.465) if STATE=='D' else (1,.948,.874)
    d.energy=3.5 if STATE=='D' else 3.6
    if STATE=='C':
        for g,v in CLEARING:
            d.energy=3.6*v
            d.keyframe_insert('energy',frame=lf(g))
            bg.inputs[1].default_value=1.05+.03*v
            bg.inputs[1].keyframe_insert('default_value',frame=lf(g))
            for j in (0,1):
                rgb=V(_rgb(SKY['B'][j])).lerp(V(_rgb(SKY['C'][j])),v)
                mix.inputs[2-j].default_value=(*rgb,1.)
                mix.inputs[2-j].keyframe_insert('default_value',frame=lf(g))

def build_base():
    import cuda_setup
    s=bpy.context.scene
    r=s.render
    r.engine='CYCLES'
    cuda_setup.enable_cuda(s)
    r.fps,r.fps_base=FPS,1
    r.resolution_x,r.resolution_y,r.resolution_percentage=3840,2160,100
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    r.motion_blur_position='CENTER'
    s.cycles.samples=128
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.018
    s.cycles.use_denoising=True
    s.cycles.max_bounces=10
    s.cycles.transparent_max_bounces=24
    s.cycles_curves.shape='THICK'
    s.cycles_curves.subdivisions=2
    s.view_settings.view_transform='AgX'
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=1.
    s['sid']=SID
    s['state']=STATE
    s['global_start']=START
    _ambient(s)
    _cameras()
    for name in ('ROOF','TOWN','LIFE','TREE','GARDEN','DOORS','SUPPER','FRUIT','BOY','TEAL','CHECK','GREEN','BALD','GUESTS'):
        collection('PROXY_'+name)
    _street()
    _tree()
    _life()
    _garden()
    _doors()
    _fruit()
    for person in CAST[STATE]: _actor(person)
    setup_shot(SID)
