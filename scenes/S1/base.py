"""The Horizon of Khufu • S1.  All dimensions in m, angles in degrees.
East X, north Y, height Z. Time arguments are film FRAMES (1-based, fractional OK).
The survey and tracks work also in plain Python. No package should read the proxies.
"""
from os import environ as _film_env
from math import sin, cos, tan, sqrt, pi, radians, degrees, atan2, hypot, exp
from bisect import bisect_right
from functools import lru_cache

FPS, FRAMES = 24, 696
RES = (3840,2160)
PIXEL_ASPECT = (1,1)
SENSOR_WIDTH = 36.
GATE_H = SENSOR_WIDTH*RES[1]/RES[0]  # 20.25 mm full raster
CROP = (0,120,3840,2040)              # pixel edges in full raster, origin top left
ACTIVE_H = CROP[3]-CROP[1]
SCOPE_H = SENSOR_WIDTH*ACTIVE_H/RES[0] # 18 mm inside the central 2:1 protection
LENS_MM, SHUTTER = 17.8, .28
WATER_Z = -28.0
SUN_AZ, SUN_EL, SUN_DIAMETER = 95.,25.,.53
SUN_DIR = (cos(radians(SUN_EL))*sin(radians(SUN_AZ)),
           cos(radians(SUN_EL))*cos(radians(SUN_AZ)), sin(radians(SUN_EL)))  # TO source
WIND = (0.,-3.4,0.)    # at masthead
CURRENT = (0.,.18,0.)  # sheltered side channel
BEATS = ((1,36),(37,80),(81,108),(109,140),(141,172),(173,208),(209,240),(241,276),
         (277,324),(325,352),(353,388),(389,416),(417,480),(481,520),(521,564),(565,608),
         (609,644),(645,696))
PACKAGES = ('DESERT','BLUFF','RIDGE','SUMMIT','FAR','RUINS','BANKS','VILLAGE',
            'PALMS','RIVER','SAIL','LIFE','EGRET','FALCON')

def sec(f): return (f-1)/FPS
def frame(t): return min(FRAMES,1+round(t*FPS))
def clamp(t): return min(1.,max(0.,t))
def ease(t):
    t=clamp(t)
    return t*t*(3.-2.*t)
def mix(a,b,t): return a+(b-a)*t
def plus(p,q): return tuple(a+b for a,b in zip(p,q))
def minus(p,q): return tuple(a-b for a,b in zip(p,q))
def scaled(p,t): return tuple(a*t for a in p)
def dot(p,q): return sum(a*b for a,b in zip(p,q))
def norm(p): return sqrt(dot(p,p))
def unit(p): return scaled(p,1/max(1.e-9,norm(p)))
def bearing(az,el=0.):
    h,p=radians(az),radians(el)
    return sin(h)*cos(p),cos(h)*cos(p),sin(p)
def basis(az,pitch=0.,roll=0.):
    """World unit vectors right, up, forward. Positive roll lowers the right wing."""
    r,u,f=bearing(az+90),bearing(az,pitch+90),bearing(az,pitch)
    a=radians(roll)
    return (minus(scaled(r,cos(a)),scaled(u,sin(a))),
            plus(scaled(u,cos(a)),scaled(r,sin(a))), f)

def spline(rows):
    """Nonuniform natural cubic interpolant. Each row is (frame, value, ...)."""
    x=[r[0] for r in rows]
    widths=[b-a for a,b in zip(x,x[1:])]
    n=len(x)
    assert min(widths)>0
    values=[tuple(r[1:]) for r in rows]
    zero=scaled(values[0],0.)
    m=[zero]*n
    c=[0.]*n
    for i in range(1,n-1):
        a,b=widths[i-1:i+1]
        d=2*(a+b)-a*c[i-1]
        c[i]=b/d
        d0=scaled(minus(values[i],values[i-1]),1/a)
        d1=scaled(minus(values[i+1],values[i]),1/b)
        m[i]=scaled(minus(scaled(minus(d1,d0),6.),scaled(m[i-1],a)),1/d)
    for i in range(n-2,0,-1):
        m[i]=minus(m[i],scaled(m[i+1],c[i]))
    def at(t):
        i=max(0,min(bisect_right(x,t)-1,n-2))
        h=widths[i]
        v=(t-x[i])/h
        u=1-v
        s=(u**3-u)*h*h/6
        q=(v**3-v)*h*h/6
        return tuple(u*a+v*b+s*j+q*k for a,b,j,k in zip(values[i],values[i+1],m[i],m[i+1]))
    return at

def smooth_path(rows,sigma):
    # Smooth acceleration around closely spaced survey points without easing to rest.
    path=spline(rows)
    taps=range(-round(3*sigma),round(3*sigma)+1)
    w=[exp(-.5*(i/sigma)**2) for i in taps]
    weights=[k/sum(w) for k in w]
    @lru_cache(8192)
    def smoothed(f):
        cols=zip(*(path(f+i) for i in taps))
        return tuple(dot(col,weights) for col in cols)
    return smoothed

# B01 through B18. The timed survey of BREAKDOWN 3d, before fitting for clearance.
# (seconds, frame, east, north, height, azimuth, pitch, bank, nominal m/s)
SURVEY = (
 (0,1,58,6,156,232,-26,-17,10),(1.5,37,43,4,153,238,-24,-13,10),
 (3.33,81,25,3,148.5,252,-9,-5,10),(4.5,109,13,1,145,256,-20,-5,10),
 (4.9,119,9,0,144,254,-25,-12,11),(5.5,133,2,-4,142.3,242,-30,-20,13),
 (5.83,141,-.5,-7,142,226,-32,-25,13),(6.5,157,-3,-15.5,138,192,-36,-28,15),
 (7.17,173,-1,-24,131,158,-46,-15,22),(8,193,18,-34,114,141,-50,-3,34),
 (9,217,45,-48,95,138,-50,0,36),(9.4,227,56,-54,87,137,-49,0,36),
 (10,241,72,-63,75,138,-46,0,36),(10.5,253,86,-70,65,139,-43,0,36),
 (11,265,99,-77,55,142,-38,0,35),(11.5,277,118,-86,47,148,-32,1,34),
 (12,289,128,-100,40,156,-27,2,32),(13,313,141,-127,36,166,-11,-8,28),
 (13.5,325,147,-140,34,185,-4,-6,24),(14.5,349,157,-162,29,222,-3,-3,24),
 (15.5,373,167,-183,23,212,-2,-3,24),(16.5,397,177,-205,16,158,-7,0,24),
 (17.3,416,185,-222,6,136,-11,5,23),(18,433,195.5,-234,-2,121,-13,11,22),
 (19,457,212,-251,-10,127,-20,11,24),(20,481,229,-269.5,-18,134,-21,6,25),
 (21,505,247,-288.5,-24,134,-14,4,26),(21.2,510,250,-292,-24.5,134,-13,6,25),
 (21.5,517,255,-297,-25,133,-9,10,24),(22.4,539,265,-314,-26,146,0,15,22),
 (23.2,558,268,-331,-26,176,3,22,21),(24.1,579,265,-348.5,-26,205,9,22,19),
 (24.8,596,259,-360,-25.8,233,6,20,18),(25.4,611,252,-368.5,-25,253,3,15,17),
 (26.5,637,241,-378,-23,301,3,5,10),(27.3,656,235.5,-383.5,-21.5,316,4,1,8),
 (29,696,226.5,-391.5,-20,314,-2,-1,5))

# Locked pilot controls, not a second coordinate system. The camera tracks the
# corner more closely at the skim. At the boat, look left before the water skid.
# (frame, x, y, z, yaw, pitch, roll)
WAYPOINTS = (
 (1,58,11.9,156,231,-26,-14),(37,42.8,8.7,150.55,235.5,-23,-11.5),
 (61,32.2,7.65,146.1,242,-17.8,-8),(81,22.8,6.12,143.2,246,-13.5,-5),
 (98,15.27,6.28,141.85,247.5,-14,-4),(109,10.85,5.15,141.79,248,-19,-6),
 (119,7.46,3.05,141.95,247,-24,-12),(133,2.5,-2.4,142.24,237,-31,-25),
 (141,.15,-6.25,141.72,224,-33,-32),(157,-.6,-13.7,138.1,192,-40,-37),
 (173,5.85,-20,131,158,-45,-20),(193,23.3,-28,115.25,151,-48.8,-5),
 (217,44.4,-46.45,92.35,141,-47.55,-1),(227,53.2,-54.1,81.35,138,-46.35,0),
 (241,64.2,-65.3,67.22,136,-45.5,1),(249,71.55,-71.3,59.62,137.5,-45,1),
 (265,89.95,-82.15,49.25,144,-40,2),(277,104.7,-91.5,43,151,-34,3),
 (289,118.7,-102,39.1,155,-29,2),(300,129,-113.2,37.3,156,-25.3,-3),
 (313,138.8,-126.3,35.5,162,-18.8,-7),(325,145.7,-138.8,34,179,-11.8,-6),
 (349,155.9,-161,29,200,-4.3,-3),(361,161.1,-172,26.1,201,-3.3,-3),
 (373,166.6,-183,23,198,-3.7,-3),(397,177.2,-205,15,162,-9,0),
 (416,185.5,-221.8,6.7,136,-12,5),(433,192.7,-232,-4.7,127,-12,10),
 (457,207.9,-246.7,-14.2,129,-12.3,11),(481,227.25,-263.5,-20.05,131,-10.8,8),
 (505,246.6,-282.7,-24.4,128,-8.6,4.75),(510,250,-287.45,-25.13,130,-9.25,5.75),
 (517,254.5,-294.2,-25.93,133.5,-10,7),(528,260.6,-304.7,-26,144,-11.7,10),
 (539,265,-314.5,-26,153,-4.4,15),(549,267.2,-323.1,-26,162,1.1,19),(558,268,-331,-26,175,2.4,21),
 (579,265,-348.5,-26,202,5.8,20),(596,259,-360,-26,230.5,5.1,19),
 (608,253.5,-367,-26,248,4,16),(620,247.5,-372.6,-24.9,270,2.9,10),
 (637,241,-378,-23,298,3.5,5),(656,235.5,-383.5,-21.5,314.5,5.9,1),
 (667,232.7,-386.2,-20.8,317.3,4.75,0),(696,226.5,-391.5,-20,316.35,.5,-1))
_fit = smooth_path(WAYPOINTS,3.6)
def _water_join(at,fixed):
    # Quintic matching height, slope and curvature to the fitted dive and
    # climb. At the other end it meets the exact two-metre glide tangentially.
    length=at-fixed
    h=_fit(at)[2]-(WATER_Z+2)
    dt=.05
    v=(_fit(at+dt)[2]-_fit(at-dt)[2])*.5/dt*length
    a=(_fit(at+dt)[2]+_fit(at-dt)[2]-2*_fit(at)[2])*(length/dt)**2
    c,d,e=10*h-4*v+.5*a,-15*h+7*v-a,6*h-3*v+.5*a
    def evaluate(f):
        u=(f-fixed)/length
        return WATER_Z+2+u**3*(c+u*(d+e*u))
    return evaluate
_swoop=_water_join(501,521)
_lift=_water_join(628,608)
def camera_pose(f):
    """x,y,z, compass azimuth, pitch (+ up), bank (+ right down), before pilot tremor."""
    x,y,z,h,p,b=_fit(f)
    if 521<=f<=608:z=WATER_Z+2
    elif 501<f<521:z=_swoop(f)
    elif 608<f<628:z=_lift(f)
    return x,y,z,h,p,b
def camera_pos(f): return camera_pose(f)[:3]
def camera_axes(f): return basis(*camera_pose(f)[3:])
def camera_point(f,right,up,forward):
    r,u,d=camera_axes(f)
    return plus(camera_pos(f),plus(scaled(r,right),plus(scaled(u,up),scaled(d,forward))))
def camera_space(f,p):
    v=minus(p,camera_pos(f))
    return tuple(dot(v,a) for a in camera_axes(f))
def crop_to_full(y):
    """Y fraction in the reference or centre extraction to Y in the full raster."""
    return (CROP[1]+ACTIVE_H*y)/RES[1]
def full_to_crop(y):
    return (y*RES[1]-CROP[1])/ACTIVE_H
def project(f,p):
    """Square-pixel 3840x2160 action model, (x,y from upper left, signed forward metres).
    For exact results with pilot tremor, use camlike.to_view in the built scene."""
    x,y,z=camera_space(f,p)
    a=hypot(x,y)
    t=atan2(a,z)
    rr=LENS_MM*(.65*t+.35*tan(min(t,1.56)))/max(1.e-9,a)
    return .5+rr*x/SENSOR_WIDTH,.5-rr*y/GATE_H,z
def project_crop(f,p):
    """Same ray in the 3840 by 1920 reference extraction. No change in field width."""
    x,y,z=project(f,p)
    return x,full_to_crop(y),z
def velocity(fn,f,dt=.2):
    return scaled(minus(fn(f+dt),fn(f-dt)),FPS/(2*dt))

# All three monuments: lower centre, base side, height.
P1=(0.,0.,0.)
P2=(-340.,-300.,4.)
P3=(-545.,-728.,0.)
P1_BASE,P1_H,DECK=230.,138.8,12.
P2_BASE,P2_H,P2_CAP=215.,143.,38.
P3_BASE,P3_H=105.,65.
SE_CORNER=(115.,-115.,0.)
APEX_1,APEX_2=(P1[0],P1[1],P1[2]+P1_H),(P2[0],P2[1],P2[2]+P2_H)
def mirror_hit(f,point):
    """Surface hit on the flat Nile for the ray to a landmark reflected in it."""
    eye=camera_pos(f)
    t=(eye[2]-WATER_Z)/(eye[2]+point[2]-2*WATER_Z)
    return mix(eye[0],point[0],t),mix(eye[1],point[1],t),WATER_Z
def glitter_hit(f):
    """Centre of a perfectly still water sun reflection, where unobstructed."""
    eye=camera_pos(f)
    dx,dy,_=scaled(SUN_DIR,(eye[2]-WATER_Z)/SUN_DIR[2])
    return eye[0]+dx,eye[1]+dy,WATER_Z
SUMMIT_Z=135.0
# Petrie's NE rhythm, limited to the .50..1.00 range and
# normalised to our fitted truncated envelope. Last three beds are exceptional.
_RISE_MM=(
1488,1248,1224,1117,1022,965,995,961,924,914,856,755,757,747,744,734,711,790,968,597,
604,876,839,823,820,782,755,741,714,716,707,668,668,665,1265,1044,970,922,861,811,
784,712,845,1044,963,693,905,901,793,711,676,668,650,653,642,630,572,726,729,714,
665,620,661,650,665,602,889,777,823,707,731,655,643,772,737,599,648,602,587,612,
589,592,574,706,582,668,556,587,576,978,871,841,747,663,650,584,661,952,973,904,
851,696,744,668,671,635,630,744,676,589,582,612,589,584,562,688,569,904,808,757,
739,660,671,617,630,584,574,579,562,675,633,589,546,579,539,602,566,653,648,551,
533,587,531,790,615,607,561,556,551,676,620,584,564,554,520,541,539,548,524,546,
525,605,561,656,543,539,523,508,521,528,500,539,528,501,515,521,515,511,523,673,
628,592,571,564,526,536,500,531,521,518,538,511,523,526,503,607,597,561,549,579,564)
def _courses():
    h=[min(x/1000,.98) for x in _RISE_MM[:198]]
    s=(SUMMIT_Z-99)/(sum(h)-99)
    h=[.5+(v-.5)*s for v in h]
    z=[0.]+[sum(h[:i]) for i in range(1,198)]+[SUMMIT_Z,136.24,137.53,P1_H]
    # half-width at bottom of each riser, final top is exactly 12 across
    return tuple((i+1,z[i],z[i+1],115.-109.*z[i]/z[200]) for i in range(201))
COURSES=_courses()   # (1-based number, bottom Z, top Z, outside half-width)
RIDGE_R=COURSES[197][3]
def pyramid_z(x,y):
    r=max(abs(x),abs(y))
    i=bisect_right(_INWARD,-r)
    return COURSES[i-1][2] if i else 0.
_INWARD=tuple(-r[3] for r in COURSES)
SHRINE=(-180,-330,0,60,40,3.6)
MASTABAS=tuple((x,y,0,12,40,h) for x,y,h in
              [(-25,-207,3.8),(-5,-205,3.3),(15,-206,3.5),(35,-205,3.9),(-70,-205,3.3)])
STEP=(150,-125,-2,28,28,8.5)
RUBBLE=(168,-192,-10,22,16,2.8)
TWINS=((153.5,-215,-16,14,12,2.5),(170.5,-215,-16,14,12,2.3))
DUNES=((95,-170,40,4.9),(70,-200,30,3.6))
HEAD=(97,-499,-3)
HEAD_SIZE=(10,9,17)
SCARP=((-250,-430),(97,-499))
def scarp_y(x): return -499+(97-x)*69/347

# W bank hydrographic cross-sections, S to N. Columns are Y, water X,
# cultivated outer seam X, height there, plateau shoulder X.
SECTIONS=(
 (-6200,135,96,-26,5),(-2200,10,-30,-26,-125),(-1100,75,31,-26,-48),
 (-800,34,2,-25,-76),(-640,90,56,-26,-35),(-540,118,103,-26,67),
 (-510,122,113,-26,101),(-490,125,118,-26,104),(-467,137,123,-26,100),
 (-440,150,129,-26,88),(-395,170,129,-25.5,72),(-378,193,124,-25,68),
 (-362,203,117,-25,64),(-348,191,115,-25,62),(-335,170,114,-25,61),
 (-317,174,114,-25,60),(-305,178,115,-25,60),(-298,202,122,-25,63),
 (-290,215,130,-25,72),(-278,208,141,-25,84),(-262,188,151,-25.5,96),
 (-245,185,159,-26,106),(-222,185,181.8,-26,118),(-200,190,184,-26,130),
 (-168,198,189,-26,145),(-125,209,198,-26,148),(-100,215,201,-26,135),
 (-40,221,196,-26,125),(60,230,197,-26,124),(190,272,220,-26,112),
 (430,230,185,-26,100),(1400,304,253,-26,142),(6200,180,134,-26,53))
# Smooth Hermite segments that preserve the extrema of a surveyed shore.
def _profile(rows):
    xs=[r[0] for r in rows]
    def slopes(ys):
        a=[(y2-y1)/(x2-x1) for x1,x2,y1,y2 in zip(xs,xs[1:],ys,ys[1:])]
        return [a[0]]+[2*p*q/(p+q) if p*q>0 else 0 for p,q in zip(a,a[1:])]+[a[-1]]
    tangents=list(zip(*(slopes(ys) for ys in list(zip(*rows))[1:])))
    @lru_cache(8192)
    def at(x):
        i=max(0,min(bisect_right(xs,x)-1,len(xs)-2))
        dx=xs[i+1]-xs[i]
        v=clamp((x-xs[i])/dx)
        u=v*v*(3-2*v)
        return tuple(mix(a,b,u)+dx*v*(1-v)*((1-v)*m-v*n) for a,b,m,n in
                     zip(rows[i][1:],rows[i+1][1:],tangents[i],tangents[i+1]))
    return at
section=_profile(SECTIONS)
def bank_x(y): return section(y)[0] + .65*sin(y*.31)*sin(y*.13)+.29*sin(y*.83)
def seam_x(y): return section(y)[1]
def seam_z(y): return section(y)[2]
def _pad(x,y,p,w):
    # footprint of a sunk foundation, 1 m shoulder beyond its walls
    return ease(1-max(abs(x-p[0])-.5*p[3]-1,abs(y-p[1])-.5*p[4]-1)/w)

# Distant desert spurs in plan. Each row gives the ends of the spine,
# nominal half-width and relief. These never reach a foundation or the seam.
DISTANT_RIDGES=((-3750,-870,-1270,-2180,355,37),
                (-4540,-2600,-1480,-4150,610,84),
                (-2670,-790,-3890,1820,420,53),
                (-6300,-3400,-7020,2880,990,108))
def ridge_z(x,y):
    if x>-850:return 0.
    h=0.
    for a,b,c,d,w,z in DISTANT_RIDGES:
        if not min(a,c)-w<x<max(a,c)+w or not min(b,d)-w<y<max(b,d)+w:continue
        u,v=c-a,d-b
        t=clamp(((x-a)*u+(y-b)*v)/(u*u+v*v))
        width=w*(.67+.21*sin(9*t)+.12*sin(32*t))
        dist=hypot(x-a-t*u,y-b-t*v)
        h+=z*ease(1-dist/width)*(.75+.14*cos(17*t)+.08*sin(37*t)+.05*sin(79*t))
    return h

def desert_z(x,y):
    """Design ground for DESERT (x <= seam_x). Fixed at masonry pads, caravan
    route, BLUFF, and the joining edge. Fine geology and dunes belong to DESERT."""
    if x < -290:
        return P2[2]*_pad(x,y,(*P2,P2_BASE,P2_BASE),20)+ridge_z(x,y)
    shore,cut,grade,top=section(y)
    t=clamp((x-top)/(cut-top))
    z=grade*ease(t)
    # Quarry opens toward the camera. The far lip rises 9 m from its trough.
    d=y-scarp_y(x)
    wt=ease((x+290)/40)*ease((110-x)/12)
    z-=wt*(9*ease((d-1)/5)*(1-ease((d-8)/88))+3*ease((x-45)/38)*ease(1-abs(y+499)/85))*(1-ease(t))
    for a,b,l,h in DUNES:
        if abs(x-a)<l and abs(y-b)<l:
            # Crescent bows SE. A short steep slip on the NW, long SE ramp.
            u=(x-a+y-b)*.7071/(.56*l)
            v=(x-a-y+b)*.7071+h*1.65*u*u
            z+=h*exp(-(v/(h*(1.45 if v<0 else 3.4)))**2)*ease(1-abs(u)**2)
    if 105<x<210 and -252<y<-82:
        # Oblique wind crest. A broad level path under the caravan's feet.
        u,v=x-160,y+168
        a,b=(u-v)*.7071,(u+v)*.7071
        apron=-4+.052*b-.016*b*b+.14*sin(a*.23)
        z=mix(z,apron,ease((34-abs(a))/14)*ease((23-abs(b))/18))
        # Long slopes into the pads. Preserve the headland all the way out
        # to the water cut on the east, where the weaker beds have broken.
        for p in (STEP,RUBBLE,*TWINS):
            if abs(x-p[0])<42 and abs(y-p[1])<42:
                w=20. if x<p[0] or p==STEP else 12.
                z=mix(z,p[2],_pad(x,y,p,w))
        z=mix(z,apron,ease((26-abs(a))/7)*ease((11-abs(b))/7))
        for p in (STEP,RUBBLE,*TWINS):
            z=mix(z,p[2],_pad(x,y,p,3.))
    z=mix(mix(z,grade,ease((x-cut+2)/2)),P2[2],_pad(x,y,(*P2,P2_BASE,P2_BASE),20))
    return mix(z,0.,_pad(x,y,SHRINE,5.0)) if -225<x<-140 else z

# Localities, with nominal elevations. Use land_z at individual seats and
# water level at the wet tips. PALM_SITES includes exact ground heights.
GROVE=(195,-290,-26)
VILLAGE_A=(150,-317,-24)
REED_POINT=(203,-362,-27)
BLUFF_PALMS=(143,-445,-27)
ISLET=(252,-251,-27.4)
EGRET_ISLAND=(365,-410,-27)
VILLAGE_ISLAND=(420,-200,-27)
VILLAGE_B=(398,-531,-26)
VILLAGE_C=(420,-200,-26)
MINARET=(398,-540,-26)
MINARET_H=22
# y, west and east limits of the low islands. The narrow reed spur projecting
# from the west side of B lets the first flush fly to the lens at 9-10 m/s.
ISLANDS={
 'B':((-570,406,406),(-561,394,419),(-545,375,430),(-528,362,436),
      (-492,345,430),(-439,331,421),(-410,325,414),(-400,292,409),(-388,273,402),
      (-381,269,401),(-375,273,399),(-364,277,395),(-352,280,393),
      (-345,283,392),(-339,302,389),(-328,310,387),(-303,308,378),
      (-272,314,360),(-257,320,347),(-250,323,323)),
 'C':((-275,433,433),(-265,410,448),(-245,393,460),(-209,380,459),
      (-170,381,449),(-144,392,432),(-125,405,405)),
 'I':((-261,253,253),(-257,245,260),(-251,242,262),(-245,244,259),(-241,251,251))}
_island_fn={k:_profile(rows) for k,rows in ISLANDS.items()}
def island_edges(k,y): return _island_fn[k](y)
def island_inset(k,x,y):
    rows=ISLANDS[k]
    l,r=island_edges(k,y)
    return min(x-l,r-x,y-rows[0][0],rows[-1][0]-y)
def island_z(k,x,y):
    d=island_inset(k,x,y)
    if d<0: return WATER_Z+max(-2.2,d*.28)
    if k=='I': return WATER_Z+.6*ease(d/6)
    v=WATER_Z+(1+.18*cos(.18*y+.13*x))*ease(d/6)
    if k=='B':
        v=mix(v,-26.,ease((-y-490)/20)*ease(d/9))
    else:
        v=mix(v,-26.,ease((40-abs(y+200))/12)*ease(d/9))
    return v
def bank_z(x,y):
    """BANKS mainland strip seam_x to bank_x. Land side at Z >= WATER_Z."""
    if x<seam_x(y): return desert_z(x,y)
    d=bank_x(y)-x
    if d<=0:return WATER_Z+max(-2.2,d*.35)
    u=clamp((x-seam_x(y))/(bank_x(y)-seam_x(y)))
    z=mix(seam_z(y),-26.9,ease(u))+.15*sin(y*.41)*sin(x*.24)*ease((x-seam_x(y))/6)
    z=mix(z,-24.,_pad(x,y,(*VILLAGE_A,41,26),8)*ease((x-seam_x(y))/4))
    return mix(WATER_Z,z,ease(d/min(6.,bank_x(y)-seam_x(y))))
def land_z(x,y):
    if x<=bank_x(y): return bank_z(x,y)
    for k in ISLANDS:
        if island_inset(k,x,y)>=0:return island_z(k,x,y)
    return WATER_Z

# House pads x,y,width,depth,height,plan CCW degrees. village A faces its cove.
HOUSES={
 'A':((132,-307,7,7,4.8,5),(140,-307,7,8,3.3,-3),(151,-307,8,7,3.5,-4),
      (162,-307,8,7,4.8,-6),(132,-317,8,9,3.4,1),(143,-317,8,6,5.9,5),
      (160,-317,8,7,3.4,-6),(133,-327,7,8,3,6),(142,-327,8,7,4,4),
      (153,-327,6,6,3.4,-4),(161,-327,8,7,3.7,0)),
 'B':((377,-519,9,6,3,8),(388,-519,10,6,3.3,6),(400,-520,10,7,4,4),
      (413,-519,8,8,3,-5),(378,-529,8,8,4.7,1),(389,-529,9,7,3.4,6),
      (405,-531,8,7,4.3,-4),(416,-531,9,8,3,-8),(385,-539,8,7,3,-3),
      (408,-542,9,7,4.1,1),(392,-548,7,6,3.6,2),(403,-551,8,6,3.2,-8)),
 'C':((405,-183,8,8,4,6),(416,-184,10,7,3,-7),(429,-187,9,8,4,2),
      (405,-195,7,10,3,10),(416,-202,8,8,5.6,2),(430,-203,10,8,3.4,2),
      (406,-215,9,8,3.6,-4),(422,-217,10,7,3,0))}
DOME=(132,-307)
def house_clear(x,y,extra=0):
    return hypot(x-MINARET[0],y-MINARET[1])>4+extra and all(
       abs(x-a)>w/2+1+extra or abs(y-b)>d/2+1+extra
       for pads in HOUSES.values() for a,b,w,d,*_ in pads)
def mirror_clear(x,y,margin=4):
    """True where tall trees will clear BOTH apex sightlines over the final drift."""
    for f in (641,660,678,696):
        for p in (P1,P2):
            cx,cy,cz=camera_pos(f)
            a,b=unit((p[0]-cx,p[1]-cy))
            if abs((x-cx)*b-(y-cy)*a)<margin:return False
    return True

BOAT_AT_PASS=(267.5,-291.7,WATER_Z)
BOAT_TIME=21.2
BOAT_AZ,BOAT_SPEED=195.,2.
BOAT_LENGTH,BOAT_BEAM,FREEBOARD,DRAFT=11.,2.8,.9,.66
MAST_H,YARD_LENGTH,PEAK_H=7.,15.,10.
# SAIL starting marks at the local deck. RIVER tracks the blade centre.
CREW_STATIONS=((.94,-4),(.65,-1),(-.73,-.5),(.60,2.))
OAR_BLADE=(1.19,-6.6,0.)
OAR_HANDLE=(1.12,-3.64,1.88)
def boat_pos(f): return plus(BOAT_AT_PASS,scaled(bearing(BOAT_AZ),BOAT_SPEED*(sec(f)-BOAT_TIME)))
def boat_point(f,right=0.,forward=0.,above=0.):
    return plus(boat_pos(f),plus((0,0,above),plus(scaled(bearing(BOAT_AZ+90),right),scaled(bearing(BOAT_AZ),forward))))
SKIFFS=((365,-235,WATER_Z),(454,-338,WATER_Z),(478,-450,WATER_Z))
SKIFF_AZ=(322.,174.,57.)
SKIFF_SPEED=(.66,.45,.59)
SKIFF_LENGTH,SKIFF_BEAM=5.,1.3
def skiff_pos(i,f):
    return plus(SKIFFS[i],scaled(bearing(SKIFF_AZ[i]),SKIFF_SPEED[i]*(f-411)/FPS))
def oar_tip(f):
    """Centre of the steering blade on the starboard quarter, at water level."""
    return boat_point(f,*OAR_BLADE)
CARAVAN=(160,-168,-4)
CARAVAN_AZ=315.
def camel_pos(f):
    x,y,z=plus(CARAVAN,scaled(bearing(CARAVAN_AZ),1.12*(sec(f)-12.6)))
    return x,y,desert_z(x,y)
KNEEL=(161.2,-174.75)
# Herd centres at last frame, azimuth and speed. Z=bed. Shared with ripple solver.
HERD=((201.1,-391.1,29,.38),(205.3,-387.45,19,.47),(204.2,-384.3,25,.42),
      (208.6,-381.8,32,.46),(201.5,-378.6,18,.38))
def bed_z(x,y):
    """Nominal river floor at contacts. RIVER may sculpt elsewhere."""
    if 179<x<228 and -421<y<-359:
        return WATER_Z-mix(1.65,.62+.12*sin(.49*x+.17*y)+.075*cos(y*.75),
                ease((24-abs(x-202))/10)*ease((31-abs(y+390))/10))
    return WATER_Z-1.65
def buffalo_pos(i,f):
    x,y,h,s=HERD[i]
    x,y,_=plus((x,y,0),scaled(bearing(h),s*(f-FRAMES)/FPS))
    return x,y,bed_z(x,y)
# Frames and sites of the first toe skims. Shoreward side of B, just over water.
TOE_FRAMES=(537,539,541,544,544,545)
FLOCK_SIZE=132
EGRET_LENGTH,EGRET_SPAN=.50,.90
FALCON_BEATS=(24,212,374,379,384,390)
HEAD_TURN=(359,361,371,373)
BLINK=367

# Bird centre = between the shoulders. These are framing marks in camera metres
# (frame, right, up, forward). Convert to the *world* before fitting the path.
SPAN,LENGTH,TAIL=1.05,.45,.18
LEADER_MARKS=(
 (1,2.8436,-1.126,5.1288),(24,1.8863,-0.8762,4.8531),(37,1.1649,-0.6629,4.5271),
 (51,-0.5885,-0.5377,4.5885),(61,-2.4253,-0.9212,4.5772),(73,-4.7772,-1.4223,4.3672),
 (78,-5.8495,-1.0207,4.2541),(181,0.0801,1.9597,3.5),(193,0.8801,0.9604,3.2399),
 (209,-0.0507,0.2316,3.1098),(217,-0.9905,0.0169,3.1105),(226,-1.6375,-0.4294,3.1293),
 (234,-1.3505,-0.7193,3.1002),(241,-0.801,-0.8301,3.0402),(249,-0.1102,-0.7401,2.8296),
 (257,0.3495,-0.2497,2.5496),(265,0.6811,0.4199,2.3218),(277,1.3088,1.4806,2.2273),
 (329,2.0196,0.4701,1.5002),(337,0.8605,0.11,1.3897),(349,0.2627,-0.044,1.1052),
 (358,0.182,-0.008,1.028),(366,0.169,0.004,0.997),(373,0.221,0.01,1.075),
 (381,0.4199,0.038,1.15),(388,0.8601,-0.1202,1.3606),(394,1.8398,-0.2398,1.469),
 (637,6.6846,9.3664,17.9262),(649,-0.6503,4.8212,19.1289),(665,-9.64,5.2107,21.3063),
 (681,-15.7961,8.4122,24.7044),(696,-18.8724,10.8948,29.6491),)
# Unseen arcs, world xyz. The first loop climbs back east of the lens to cast
# the cross on the deck. The second long excursion returns high over the channel.
LEADER_ARCS=(
 (89,19.3652,-2.6391,142.6439),(101,15.1502,-0.3868,143.8812),(113,10.3482,1.8667,143.3921),
 (125,6.1708,-0.6575,142.2044),(136,3.3926,-5.4677,142.0262),(146,1.1274,-9.6574,141.0959),
 (158,1.8323,-15.6854,137.9723),(170,7.0592,-21.4848,131.938),(291,119.2731,-107.186,41.3447),
 (306,131.507,-121.9282,39.0381),(318,139.2452,-133.7505,36.4853),(403,177.0055,-212.5716,12.5041),
 (422,180.2198,-231.3382,7.3684),(459,180.0322,-269.1399,5.6813),(499,178.3399,-307.3896,9.8469),
 (548,198.7887,-340.9723,11.3544),(582,219.5724,-347.2495,6.8161),(604,228.9369,-350.251,0.1524),
 (621,231.9832,-355.5143,-6.8611),)
LEADER_PATH=tuple(sorted([(f,*camera_point(f,x,y,z)) for f,x,y,z in LEADER_MARKS]+list(LEADER_ARCS)))
leader_pos=smooth_path(LEADER_PATH,2.35)
def shadow_on(f,z=P1_H):
    p=leader_pos(f)
    return minus(p,scaled(SUN_DIR,(p[2]-z)/SUN_DIR[2]))
def track_angles(fn,f):
    x,y,z=velocity(fn,f)
    return degrees(atan2(x,y))%360,degrees(atan2(z,hypot(x,y)))
# Bank follows lateral loading in the loops. The visible shoulder roll
# into the stoop and the low asymmetric skim are active manoeuvres.
LEADER_BANK=((1,0),(18,4),(26,0),(33,-13),(43,-34),(51,-31),(61,-17),(74,-9),(80,1),
             (90,73),(96,57),(103,-18),(112,-62),(119,-47),(125,-22),(133,-3),
             (140,-22),(150,-71),(159,-75),(167,-50),(176,47),(182,85),(189,84),
             (193,79),(201,58),(210,0),(217,15),(226,40),(232,27),(238,2),
             (248,-12),(257,-7),(267,10),(278,12),(294,54),(305,39),(320,12),
             (329,7),(338,12),(351,-5),(370,-3),(377,5),(385,15),(398,8),(414,19),
             (433,13),(454,10),(468,0),(497,-42),(525,-45),(549,-51),(566,-33),
             (579,3),(598,65),(608,69),(621,50),(636,26),(650,18),(665,17),
             (680,32),(692,15),(696,7))
def leader_angles(f):
    h,p=track_angles(leader_pos,f)
    # In formation it crabs slightly toward the lens, levelling out to meet our eye.
    encounter=ease((f-323)/26)*ease((398-f)/18)
    return h-14.5*encounter,p+4.+5.8*encounter,_bank(f)[0]
_bank=spline(LEADER_BANK)
# Pose beats for judging the silhouettes in the pilot. Use full anatomy in FALCON.
def look_weight(f):
    a,b,c,d=HEAD_TURN
    return ease((f-a)/(b-a))*ease((d-f)/(d-c))

HEAD_PIVOT=(0.,.13,.061)  # local right, forward, above shoulder centre
def leader_head(f):
    """World azimuth, pitch & bank of head, including real line of sight to camera."""
    h,p,b=leader_angles(f)
    w=look_weight(f)
    v=minus(camera_pos(f),leader_pos(f))
    if w:
        r,u,d=basis(h,p,b)
        v=minus(minus(v,scaled(d,HEAD_PIVOT[1])),scaled(u,HEAD_PIVOT[2]))
        h0=degrees(atan2(v[0],v[1]))
        h+=w*((h0-h+180)%360-180)
        p=mix(p*.65,degrees(atan2(v[2],hypot(*v[:2]))),w)
    else:p*=.65
    return h,p,.1*b*(1.-w)

def glide_pose(f,side):
    """Upper wing elevation, wrist elevation relative to arm, sweep, tail spread.
    Local side = -1 for left. Timing guides only. Powered flight rate in Hz."""
    stoop=ease((f-144)/27)*ease((210-f)/13)
    low=ease((f-229)/9)*ease((261-f)/9)
    pull=ease((f-249)/14)*ease((300-f)/17)
    meet=ease((f-318)/20)*ease((376-f)/5)
    # A held glide is free of strokes. The forearm leads the hand on recovery.
    a,b,c=0.,0.,0.
    for start,stop in ((22,27.45),(81,107.67),(210,215.33),(372,393.33),(450,482),(495,537.67),(636,712)):
        if start<f<stop:
            t=(f-start)/(stop-start)
            n=round((stop-start)*4.5/24)
            phase=2*pi*n*t
            weight=ease(t*n*4)*ease((1-t)*n*4)
            height=27. if start==210 else 54.
            a=height*sin(phase+.32)*weight
            b=height*(sin(phase-.37)-sin(phase+.32))*weight
            c=12*(1+cos(phase))*weight
    return (4.+a-26*stoop-6*low+8*pull-(16 if side==-1 else 8)*meet,
            -11.+b+22*stoop-7*low+10*pull-3*meet,
            10.+c+48*stoop+9*low-13*pull+34*meet, .14+.04*low+.80*pull+.20*meet)

# Wingman formation. The two side changes take place behind the lens.
WING_MARKS=(
 (1,-.573,-.129,.218),(13,-.591,-.157,.22),(24,-.645,-.204,.24),(36,-.727,-.257,.26),
 (62,-.77,-.32,-.14),(110,-.68,.047,-.48),(127,-.62,.31,-.47),(164,-.1,.26,-.84),
 (233,.33,.18,-.74),(299,.62,.16,-.46),(325,.77,.26,-.13),
 (344,.665,.493,.335),(356,.489,.465,.362),(368,.465,.453,.365),
 (380,.492,.475,.393),(390,.75,.313,.082),(411,.73,.31,-.28),
 (494,.34,.05,-.78),(565,.32,.14,-.77),(615,.7,-.14,-.43),
 (643,.708,-.314,.06),(655,.548,-.248,.164),(671,.53,-.185,.185),
 (688,.487,-.139,.181),(696,.489,-.111,.183))
_wing=spline(WING_MARKS)
def wingman_pos(f):return camera_point(f,*_wing(f))
def wingman_angles(f):
    h,p=track_angles(wingman_pos,f)
    dh,b=_wing_angle(f)
    a=ease((48-f)/24)
    # Establish the feather plane in the opening two beats.
    return mix(h+dh,camera_pose(f)[3]+4.,a),p+4,camera_pose(f)[5]*.66+b

_wing_angle=spline(((1,0,-6),(20,0,-6),(38,-16,-4),(60,0,1),(99,0,-3),(119,0,-28),(128,0,-33),(145,0,-18),(180,0,0),(305,0,0),
                    (345,-6,6),(366,-18,36),(380,-7,21),(390,0,3),(420,0,0),(540,0,1),
                    (625,0,1),(654,-9,4),(682,-16,-9),(696,-17,-13)))
def wingman_twist(f):
    """Local pitch of the hand (degrees), at the wrist of the companion."""
    return 7*ease((58-f)/36)+20*ease((f-625)/44)
def wingman_pose(f,side):
    """Elevation forearm, offset hand elevation, forward reach of wrist in degrees."""
    first=ease((54-f)/29)
    look=ease((f-328)/25)*ease((394-f)/14)
    end=ease((f-625)/35)
    tucked=ease((f-92)/18)*ease((153-f)/17)
    return (3+first*17+look*3+end*8-tucked*20,-13-first*1.5-look*6-end*9+20*tucked,first*14+look*25+end*6-53*tucked)
# B has a quiet wet toe below a fringe of shrubs. The first nine tracks cross
# the camera corridor individually. The tenth is the late bird over the lens.
# (launch frame, shore Y, pass frame, world offset at pass)
PASSES=((531,-351.8,577,1.2,-.6,1.36),(533,-354.8,581,-1.9,0,-.84),
        (535,-356.8,581,.09,-2.03,1.46),(538,-359.1,583,-1.52,-2.52,-.24),
        (538,-362.1,590,-1.75,-.8,.28),(539,-365.1,593,-1.35,.4,2.0),
        (540,-367.5,594,-.93,-2.34,.96),(542,-371.5,599,-2.64,-.8,-.7),
        (546,-373.,597,-1.64,-2.70,.32),(551,-378,616,-3.28,-.61,1.26))
# Secondary tracks fitted in groups, checked at half-frame intervals for
# wing spacing, camera clearance and the thinning tail of the flock. Each
# row gives frame, Y, inset from western edge, vx,vy,vz, turn delay, deg/s.
_DEPARTURES=(
 (538, -379.9162, 1.5195, -9.8862, -0.5606, 0.3257, 2.573, 28.65),
 (538, -377.0164, 3.2679, -9.7851, -0.4484, 0.4814, 3.237, 32.98),
 (538, -380.318, 4.2142, -9.7626, -0.1464, 0.4255, 2.511, 29.63),
 (537, -384.2344, 3.612, -9.3881, -0.0759, 0.7188, 3.056, 38.45),
 (539, -383.6297, 4.3805, -9.7449, -0.8602, 0.5794, 2.887, 38.51),
 (538, -381.9757, 4.2936, -9.9385, -0.1076, 0.5825, 3.247, 25.81),
 (539, -380.9552, 2.0166, -9.838, -1.3896, 0.0849, 2.832, 31.75),
 (537, -382.4595, 1.904, -9.8052, -0.5147, 0.7738, 2.665, 39.29),
 (532, -353.2576, 1.8366, -7.2776, 2.5503, 6.0942, 3.681, 29.77),
 (532, -350.5904, 1.6784, -7.3583, 0.2762, 6.6168, 3.632, 34.56),
 (533, -351.6315, 2.2364, -6.9821, 0.1204, 6.2773, 3.333, 26.38),
 (532, -354.6487, 3.3362, -6.8756, 1.2856, 7.1252, 3.339, 31.41),
 (533, -353.4154, 4.2171, -7.2909, 1.6369, 6.4816, 3.198, 25.47),
 (533, -351.094, 3.1041, -6.8443, 0.5832, 6.1285, 3.755, 27.06),
 (537, -348.7135, 1.0975, -6.2202, 1.0609, 6.3743, 3.501, 27.6),
 (534, -354.4632, 1.9534, -7.2209, 1.0238, 6.4742, 3.758, 33.52),
 (536, -368.9726, 1.3963, -7.1746, 1.2064, 6.6227, 3.074, 35.38),
 (535, -358.8418, 2.349, -7.8535, -0.5618, 5.9063, 3.311, 36.72),
 (537, -366.4089, 1.2052, -7.6753, -0.2622, 5.5595, 3.051, 30.22),
 (538, -360.0543, 2.7759, -6.8411, 0.268, 6.0438, 3.587, 31.71),
 (536, -363.4167, 1.0435, -7.3038, 0.5046, 5.439, 3.156, 31.37),
 (538, -361.5854, 1.2075, -6.5082, -0.5835, 6.425, 3.563, 30.66),
 (537, -359.7159, 1.1765, -7.8685, 0.7538, 4.2929, 2.659, 32.47),
 (536, -364.8036, 1.1935, -7.1376, 1.1711, 6.7643, 2.701, 28.66),
 (537, -357.3042, 2.1629, -7.0133, 1.0836, 5.9854, 3.075, 29.9),
 (549, -371.1003, 1.103, -6.9375, 1.54, 6.347, 3.524, 23.13),
 (548, -374.9647, 2.5946, -7.3296, 0.2868, 6.7358, 3.027, 32.48),
 (548, -373.8493, 4.0043, -6.5798, 1.444, 6.7062, 2.904, 23.14),
 (548, -379.3472, 2.7341, -7.4788, 0.3916, 6.2265, 3.592, 29.72),
 (549, -378.5097, 1.2387, -7.1015, 1.9867, 5.8045, 3.158, 23.59),
 (549, -376.2124, 1.6927, -7.9396, 2.5644, 5.4477, 3.733, 24.18),
 (549, -378.8077, 4.2523, -8.3109, -0.8535, 5.432, 3.317, 35.95),
 (549, -373.1407, 1.325, -7.3447, 2.3144, 5.3293, 3.078, 29.35),
 (550, -378.2625, 2.5763, -7.3868, 0.8167, 6.3718, 3.459, 33.3),
 (550, -379.7311, 5.2402, -7.7276, 0.4262, 5.8123, 3.344, 36.53),
 (550, -372.4304, 1.9195, -8.034, 0.0604, 5.8546, 3.494, 36.21),
 (547, -348.0883, 5.9154, -6.8522, -0.0576, 5.3109, 3.448, 30.13),
 (548, -346.402, 4.3943, -7.244, 1.6008, 6.2667, 3.262, 24.02),
 (548, -349.1609, 4.9582, -7.8184, 2.3613, 5.4121, 3.174, 36.83),
 (548, -346.4572, 6.3449, -7.629, 3.3153, 3.7271, 2.677, 29.08),
 (548, -347.3142, 3.547, -7.7269, 1.0564, 3.742, 2.781, 28.03),
 (548, -348.931, 2.8413, -7.6471, -0.0318, 4.3153, 3.094, 35.04),
 (548, -345.6766, 2.4051, -7.3453, 1.5663, 3.5582, 2.729, 24.18),
 (548, -351.3996, 5.0126, -7.931, -0.6548, 4.9863, 3.262, 25.99),
 (548, -352.739, 6.0904, -7.8186, -1.2896, 3.7612, 3.227, 26.68),
 (548, -355.1124, 6.3902, -7.3131, -0.4188, 4.3709, 3.164, 35.1),
 (549, -355.6807, 1.9345, -6.4917, 2.9827, 5.3186, 3.342, 27.83),
 (549, -347.6527, 2.1867, -7.4253, 1.594, 3.828, 2.758, 31.49),
 (549, -357.3634, 5.6931, -8.125, 1.273, 4.8848, 2.54, 32.32),
 (550, -356.2263, 3.7138, -6.8273, 1.4262, 4.948, 3.45, 22.33),
 (550, -359.0687, 4.0549, -8.2131, 3.0728, 4.7226, 2.826, 34.41),
 (550, -361.0018, 5.215, -7.0301, 1.7297, 5.1389, 2.813, 30.45),
 (551, -349.6234, 6.3802, -8.2353, 0.5209, 5.6262, 2.927, 25.3),
 (551, -357.9153, 1.1028, -7.5579, 1.4087, 3.7203, 2.558, 26.82),
 (551, -362.8149, 4.078, -7.1091, 2.6478, 3.7668, 2.696, 36.53),
 (551, -358.7864, 6.072, -6.2327, 1.9234, 5.2166, 2.846, 36.56),
 (551, -361.706, 2.7684, -7.9363, 2.5337, 4.1827, 2.462, 36.0),
 (552, -364.9342, 5.0639, -6.8153, 2.493, 5.4997, 3.311, 36.34),
 (553, -364.1639, 3.4213, -7.5735, 1.7455, 5.5632, 2.8, 25.86),
 (553, -366.234, 3.9894, -6.2285, 2.0788, 5.1105, 2.437, 32.43),
 (553, -363.0698, 5.7711, -8.1212, 1.6973, 4.5606, 2.968, 36.45),
 (553, -367.6989, 4.4896, -7.3779, 0.4089, 3.8582, 2.419, 33.04),
 (553, -366.1457, 6.1849, -7.0199, 2.0278, 4.637, 2.964, 29.14),
 (554, -360.1083, 5.7917, -7.6065, -0.2202, 5.9053, 3.251, 26.86),
 (554, -368.5347, 6.0926, -7.7891, 0.0451, 5.9082, 2.72, 29.29),
 (554, -368.3186, 2.6649, -7.6969, 1.1177, 5.2292, 3.53, 29.67),
 (554, -364.2526, 6.4967, -7.6634, 2.1543, 3.6264, 2.884, 25.78),
 (555, -367.4929, 6.474, -7.413, 1.9267, 3.4865, 2.736, 23.86),
 (555, -357.4972, 3.5474, -7.4386, -0.605, 4.6522, 3.245, 28.78),
 (555, -365.9182, 2.3605, -8.1779, 1.7664, 5.3274, 2.393, 24.5),
 (555, -370.9332, 4.3002, -8.4179, 0.2093, 5.0881, 3.64, 22.5),
 (556, -369.6723, 4.0456, -8.4301, 1.8554, 4.1524, 3.186, 23.32),
 (556, -366.6505, 5.0832, -7.1394, 1.0155, 5.7545, 2.655, 22.54),
 (556, -367.5506, 1.2031, -8.1226, 0.8068, 5.28, 2.846, 27.93),
 (556, -362.964, 2.203, -7.8123, 2.4276, 4.0547, 2.431, 34.08),
 (557, -370.845, 2.379, -7.8856, -0.4684, 3.6934, 2.788, 22.02),
 (557, -370.13, 5.5478, -7.0724, 0.1094, 4.8906, 3.156, 34.34),
 (557, -375.0503, 5.5193, -7.0908, -1.9501, 5.6477, 3.386, 35.37),
 (557, -373.2857, 5.9666, -6.8558, -0.5571, 6.1237, 2.76, 33.88),
 (558, -371.3072, 5.8228, -8.1026, -0.9169, 3.7508, 2.756, 22.27),
 (559, -372.1648, 4.3769, -7.0631, 0.5743, 5.3976, 3.399, 24.72),
 (559, -366.8646, 3.1376, -7.3076, 3.2794, 4.0806, 3.525, 22.42),
 (559, -376.2274, 3.8572, -7.7768, 1.7939, 4.3123, 3.127, 26.66),
 (559, -377.5074, 5.6186, -6.836, 2.3608, 5.6585, 2.537, 26.45),
 (560, -376.9339, 6.3175, -7.8833, -1.3959, 5.0335, 3.135, 26.98),
 (560, -370.0862, 3.057, -8.895, 0.2258, 4.143, 3.155, 26.94),
 (560, -384.6224, 6.2964, -7.6841, 2.7759, 4.248, 3.351, 31.77),
 (560, -378.7704, 5.8295, -7.0128, 0.1535, 6.486, 3.02, 27.65),
 (560, -381.4448, 5.5891, -6.6221, -0.2365, 5.7164, 2.922, 28.23),
 (560, -375.0655, 1.5095, -8.0138, 1.0186, 5.8441, 3.352, 27.12),
 (560, -373.2471, 2.5181, -6.8016, 0.5285, 5.3792, 3.651, 36.52),
 (561, -388.2785, 2.8634, -5.5398, 3.497, 5.175, 2.645, 30.66),
 (561, -375.8207, 4.8763, -5.8401, 2.3536, 5.5555, 2.653, 23.85),
 (561, -385.96, 4.1141, -5.716, 2.6922, 5.4476, 2.749, 24.53),
 (562, -389.67, 6.0751, -7.9811, 1.7497, 4.0275, 2.598, 29.56),
 (562, -385.6674, 1.7727, -6.769, 2.4454, 4.2261, 2.402, 30.25),
 (562, -382.5612, 5.3068, -7.6115, 0.0229, 5.4242, 2.669, 27.97),
 (562, -385.1161, 3.8196, -6.8567, 2.2297, 4.7348, 3.084, 35.09),
 (562, -387.7325, 6.0334, -6.8683, 2.2696, 4.9196, 3.068, 26.88),
 (562, -386.704, 2.423, -8.4331, 2.545, 4.6604, 2.526, 25.48),
 (562, -383.5343, 5.8258, -7.7445, 3.4347, 4.0218, 3.511, 24.57),
 (563, -391.0162, 4.5697, -7.2202, 1.1408, 5.298, 3.319, 36.05),
 (563, -387.8142, 1.9323, -7.773, 2.5504, 4.7166, 2.39, 27.71),
 (563, -377.5562, 4.5246, -7.7043, 1.0084, 5.7767, 3.029, 27.19),
 (563, -387.5131, 4.7694, -7.7126, -0.0666, 3.8385, 3.445, 29.58),
 (563, -386.0306, 6.321, -7.2081, -0.2831, 5.3105, 3.175, 22.62),
 (563, -389.5079, 1.9801, -7.8345, 1.6269, 4.9351, 3.351, 30.45),
 (563, -389.4286, 4.1352, -6.78, 1.6462, 5.4678, 3.114, 26.09),
 (564, -391.1351, 5.6734, -6.705, 2.6422, 4.8402, 2.878, 30.5),
 (564, -390.8364, 1.9578, -7.2638, 0.9177, 6.1317, 3.135, 26.48),
 (564, -390.4503, 3.9328, -7.6019, 0.3061, 3.6817, 3.054, 31.45),
 (565, -392.6171, 2.6522, -6.7134, 0.9725, 5.4061, 2.552, 28.1),
 (565, -385.5729, 5.3279, -6.2849, 2.4352, 6.1729, 3.054, 23.64),
 (565, -383.6905, 1.4008, -7.6086, 0.8038, 4.0333, 3.406, 27.52),
 (566, -392.6575, 5.5291, -8.1322, 1.82, 4.9051, 3.237, 35.56),
 (566, -392.6255, 1.1043, -7.2552, 0.5609, 6.0946, 3.278, 29.54),
 (566, -382.24, 6.483, -7.1058, 2.8862, 4.8397, 3.4, 36.19),
 (566, -388.4607, 6.0035, -7.6202, 2.904, 3.9861, 2.808, 26.07),
 (567, -386.6486, 4.2063, -7.3567, 2.1898, 4.0844, 2.851, 34.93),
 (567, -392.53, 4.0296, -8.1317, 1.3589, 4.8782, 3.417, 35.52),
 (567, -391.5625, 2.2763, -7.7953, -0.2486, 3.6919, 3.168, 22.72),
 (567, -388.3117, 4.5179, -8.3185, 0.1451, 5.2132, 2.84, 24.21),
)

def _flush():
    birds=[]
    for i,(f,y,f1,dx,dy,dz) in enumerate(PASSES):
        x=island_edges('B',y)[0]+.18
        z=WATER_Z+.45
        end=plus(camera_pos(f1),(dx,dy,dz))
        v=scaled(minus(end,(x,y,z)),1/((f1-f)/FPS-.14))
        birds.append((f,(x,y,z),v,(f1-f)/FPS+(-.24 if i==9 else .08),54. if i==9 else 26.))
    for f,y,d,xv,yv,zv,t,r in _DEPARTURES:
        x=island_edges('B',y)[0]+d
        birds.append((f,(x,y,roost_z(x,y)),(xv,yv,zv),t,r))
    return tuple(birds)
def roost_z(x,y):
    # A few taller willow forks over the up-channel end. Staggered crowns
    # climb inland to leave room for the lower birds at the water's edge.
    d=island_inset('B',x,y)
    up=ease((y+373)/14.)
    return island_z('B',x,y)+.94+.22*cos(.71*y+.46*x)+up*(.72+.42*ease((d-.8)/3.5))
ROOST=_flush()  # launch frame, resting breast xyz, velocity, turn time, turn rate
# BANKS supplies precisely these perches. First ten low root tussocks, then
# branch forks. Offset from breast centre accommodates bent legs at rest.
ROOST_FEET=tuple((x,y,z-(.24 if i<10 else .18))
                 for i,(_, (x,y,z), *_) in enumerate(ROOST))
def egret_flap(i,f):
    """Flight-cycle timing. 1 at top, -1 at bottom. Hold folded before launch."""
    age=(f-ROOST[i][0])/FPS
    if age<0:return 0.
    # The leading edge clears the head at the closest readable pass, f590.
    if i==4:return sin(2*pi*age*3.32+i*.76)
    if i==9:return cos(2*pi*3.18*(f-617)/FPS)
    return sin(2*pi*age*(3.+(i%9)/17.)+i*.76)

def egret_curve(i,f,row):
    start,p,v,t0,rate=row
    age=(f-start)/FPS
    if age<0:return p
    t=age*age/.56 if age<.28 else age-.14
    t1=max(t-t0,0.)
    a=radians(rate)
    duration=(110 if i==9 else 75)/rate
    turn=min(t1,duration)
    extra=t1-turn
    s,c=sin(turn*a),cos(turn*a)
    dx,dy=min(t,t0)+s/a+extra*c,(1-c)/a+extra*s
    z=v[2]*(min(t,t0)+1-exp(-t1))
    if i<6:
        # The first step falls to the surface before they gather height.
        b=(TOE_FRAMES[i]-start)/FPS
        z-=(.14+v[2]*b*b/.56)*ease(age/b)*ease((.82-age)/(.82-b))
    return plus(p,(v[0]*dx+v[1]*dy,v[1]*dx-v[0]*dy,z))

def egret_pos(i,f):
    """Blocking guide to flush and launch wave. EGRET refines flock spacing and poses."""
    return egret_curve(i,f,ROOST[i])

EGRET_TOUCH=tuple((f,*egret_pos(i,f)[:2]) for i,f in enumerate(TOE_FRAMES))

# Extra direction marks shared by living and static packages.
ROOST_STRIP=(-393,-345,1,6.5)  # y min,max; inward min,max from B west wet edge
TREE_GROUPS=(('spit',27),('point',11),('bluff',9),('cove',12),('islet',3),
             ('egret',52),('village',28),('banks',58),('flats',100))
FLOOD_BOUNDS=(115,5300,-5100,4400)
def _fields():
    # Exposed islands of tilth separated by open floodwater. Interiors of the
    # first 50 support palms. Tuple format x,y,flat z,width,depth,CCW degrees.
    import random
    r=random.Random(342)
    # A reach has a common orientation, with a different row length and
    # depth on every parcel. Reject crossed margins using separating axes.
    a=[]
    def pad(x,y,w,d,deg):
        c,s=cos(radians(deg)),sin(radians(deg))
        return (x,y),((c,s),(-s,c)),(w/2+4,d/2+4)
    def separate(p,q):
        pa,ua,ha=p
        pb,ub,hb=q
        v=minus(pb,pa)
        if dot(v,v)>570**2:return True
        for u in ua+ub:
            w=sum(abs(dot(u,b))*h for b,h in zip(ua+ub,ha+hb))
            if abs(dot(u,v))>w:return True
        return False
    pads=[]
    for i in range(96):
        for t in range(500):
            x=r.uniform(544,1410) if i<53 and t<150 else r.uniform(620,2480)
            y=r.uniform(-1310,525) if i<53 and t<150 else r.uniform(-2070,860)
            w=r.triangular(51,151,94)
            d=r.triangular(74,232,165)
            deg=22*sin(.005*x+.0021*y)+r.uniform(-13,15)
            if r.random()<.21:deg+=90
            current=pad(x,y,w,d,deg)
            if x-sum(h*abs(b[0]) for b,h in zip(*current[1:]))<502:continue
            if not all(separate(current,b) for b in pads):continue
            pads.append(current)
            a.append((x,y,WATER_Z+r.uniform(.36,1.28),w,d,deg))
            break
        else:raise ValueError('Flood plain packing')
    r.shuffle(a)
    # Long silt bars behind the islands, including the southward sightline
    # at the profile. A braid has common curvature but gaps between bars.
    # Use the same six columns. No palms or buildings stand on these bars.
    bars=[]
    for reach,x0 in enumerate((229,403,705,962,1260,1560,1910,2330,2810,3240,3810,4450,4940)):
        start=r.uniform(-4910,-4050)
        stop=(-750 if reach<2 else r.uniform(2540,4280))
        next_y=start
        while next_y<stop:
            y=next_y
            w=r.uniform(35,92) if reach<2 else r.triangular(48,217,108)
            d=r.uniform(104,265) if reach<2 else r.triangular(108,435,265)
            swing=(40 if reach<2 else 104)
            t=y/513+reach*.7
            x=x0+swing*sin(t)+r.uniform(-.3,.3)*w
            deg=-degrees(atan2(swing*cos(t),513))+r.uniform(-9,9)
            current=pad(x,y,w,d,deg)
            next_y=y+d*r.uniform(.88,1.7)
            hx,hy=(sum(h*abs(b[k]) for b,h in zip(*current[1:])) for k in (0,1))
            if x-hx<115 or x+hx>5300 or y+hy>4400 or y-hy<-5100:continue
            if reach<2 and y+hy>-664:continue
            if not all(separate(current,b) for b in pads):continue
            pads.append(current)
            bars.append((*current[0],WATER_Z+r.uniform(.24,1.05),w,d,deg))
    return tuple(a),tuple(bars)
FLOOD_PLOTS,SILT_BARS=_fields()
def field_point(i,u,v):
    """Point on raised field i, coordinates u,v from -.5 to .5 across the flat top."""
    x,y,z,w,d,a=FLOOD_PLOTS[i]
    s,c=sin(radians(a)),cos(radians(a))
    return (x+u*w*c-v*d*s,y+u*w*s+v*d*c,z)
ISLET_TREES=((252,-251,12),(247,-252,6),(257,-255,5))
# Both banks and desert use these vertices at their ONLY terrestrial join.
SEAM_YS=tuple(sorted(set(range(-6200,6201,10))|set(range(-900,501))))

DUNE_TRACK=((-136,-130),(-43,-143),(52,-135),(125,-151),(153,-162),(176,-182))
EDGE_PATH=((183.5,-224),(175.5,-239),(166,-256),(163,-282),(168,-297),
           (171,-305),(169.5,-313),(168.5,-319),(168,-325),(167.2,-330),
           (166,-333),(155,-338),(148,-342),(152,-371))

def path_distance(x,y,path=EDGE_PATH):
    """Horizontal distance from a route centreline."""
    out=1.e5
    for (a,b),(c,d) in zip(path,path[1:]):
        u,v=c-a,d-b
        t=clamp(((x-a)*u+(y-b)*v)/(u*u+v*v))
        out=min(out,hypot(x-a-u*t,y-b-v*t))
    return out

def _groves():
    # Same roots for the ground, the palms and the pilot. Semi-axes of clusters
    # are independent of the shore. Reject water, roofs, tracks and sightlines.
    import random
    r=random.Random(109)
    sites=[]
    clusters=(
        ('spit',27,195,-289,24,16),('point',11,149,-363,18,15),
        ('bluff',9,143,-445,17,16),('cove',12,148,-321,31,26),
        ('egret',10,302,-365,18,29),('egret',7,334,-300,16,26),
        ('egret',15,353,-447,29,38),('egret',12,395,-524,39,33),
        ('egret',8,398,-396,18,36),('village',16,405,-190,25,38),
        ('village',12,425,-217,30,33),
        ('banks',11,174,-249,10,18),('banks',9,166,-273,21,15),
        ('banks',12,146,-398,21,20),('banks',9,206,-71,14,42),
        ('banks',10,85,-616,18,32),('banks',7,36,-820,20,42))
    for group,n,x,y,dx,dy in clusters:
        island={'egret':'B','village':'C'}.get(group)
        for i in range(n):
            for _ in range(1200):
                t=r.random()*2*pi
                radius=sqrt(r.random())
                a,b=x+dx*radius*cos(t),y+dy*radius*sin(t)
                if island:
                    if island_inset(island,a,b)<3.8:continue
                    if island=='B':
                        if -401<b<-340 and a-island_edges('B',b)[0]<11:continue
                        if min(path_distance(a,b,(camera_pos(f)[:2],MINARET[:2])) for f in (430,486,528,555))<2.9:continue
                elif not (seam_x(b)+1.2<a<bank_x(b)-3.8) or path_distance(a,b)<2.5:continue
                if not house_clear(a,b,1.25) or not mirror_clear(a,b,6):continue
                if any(hypot(a-u,b-v)<3.25 for _,u,v,*_ in sites):continue
                sites.append((group,a,b,land_z(a,b),r.triangular(8,17.9,11.2)))
                break
            else:raise ValueError('Palm pad capacity '+group+' at '+str((x,y)))
    for x,y,h in ISLET_TREES:
        sites.append(('islet',x,y,land_z(x,y),h))
    for i in range(50):
        u,v=r.uniform(-.27,.27),r.uniform(-.27,.27)
        for j in (-1,1):
            sites.append(('flats',*field_point(i,u+.10*j,v+.08*j),r.uniform(9,16)))
    return tuple(sites)

PALM_SITES=_groves() # group, x, y, root Z, total height (including crown)

# BLOCKOUT. The only Blender-dependent code. Each package owns exactly the
# contents of one PROXY collection. All shapes here are disposable survey aids.
def _make_camera(scene):
    import bpy, sys
    if (_film_env["FILM_ROOT"] + "/kit") not in sys.path:sys.path.insert(0,(_film_env["FILM_ROOT"] + "/kit"))
    import camlike, tremble
    from mathutils import Matrix
    data=bpy.data.cameras.new('CAM_S1')
    cam=bpy.data.objects.new('CAM_S1',data)
    scene.collection.objects.link(cam)
    scene.camera=cam
    data.lens=LENS_MM
    data.sensor_width=SENSOR_WIDTH
    data.sensor_height=GATE_H
    data.sensor_fit='HORIZONTAL'
    data.clip_start=.018
    data.show_passepartout=True
    data.show_safe_areas=True
    scene.safe_areas.action=(0.,1.-ACTIVE_H/RES[1])
    scene.safe_areas.title=(0.,1.-ACTIVE_H/RES[1])
    data.clip_end=20000
    data.display_size=.15
    cam.rotation_mode='QUATERNION'
    cam.cycles.motion_steps=3
    prev=None
    for f in range(0,FRAMES+2):
        r,u,d=camera_axes(f)
        q=Matrix((r,u,scaled(d,-1))).transposed().to_quaternion()
        if prev and prev.dot(q)<0:q.negate()
        prev=q
        cam.location=camera_pos(f)
        cam.rotation_quaternion=q
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_quaternion',frame=f)
    # Correct view is available DURING the builds for shot-aware placement.
    camlike.preview_lens(scene,dict(shots=[dict(id='S1',camera_kind='action',lens_mm=LENS_MM)]),'S1')
    got=tremble.bake(cam,FRAMES,seed=426,preset='mount',peak_px=10,location=False)
    print('BASE pilot',got['say'])

def _settings(scene):
    import bpy
    r=scene.render
    r.engine='CYCLES'
    r.resolution_x,r.resolution_y=RES
    r.resolution_percentage=100
    r.pixel_aspect_x,r.pixel_aspect_y=PIXEL_ASPECT
    r.compositor_device='CPU'
    r.fps=FPS
    r.fps_base=1
    r.use_motion_blur=True
    r.motion_blur_shutter=SHUTTER
    r.image_settings.file_format='PNG'
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=1
    scene.frame_start,scene.frame_end=1,FRAMES
    r.use_border=r.use_crop_to_border=False
    scene.view_settings.view_transform='AgX'
    c=scene.cycles
    c.samples=128
    c.use_denoising=True
    c.use_adaptive_sampling=True
    c.adaptive_threshold=.025
    # A mirror-bright sun grazing the edge can flood the action camera's
    # wide glare filter for one frame. Keep headroom above diffuse white.
    c.sample_clamp_direct=36.
    c.max_bounces=6
    c.diffuse_bounces=2
    c.glossy_bounces=3
    c.transmission_bounces=4
    c.volume_bounces=1
    c.transparent_max_bounces=8
    c.use_auto_tile=False
    c.device='GPU'

def _daylight(scene):
    import bpy
    from mathutils import Vector
    w=bpy.data.worlds.new('BASE_air')
    scene.world=w
    w.use_nodes=True
    n=w.node_tree.nodes
    link=w.node_tree.links.new
    tc=n.new('ShaderNodeTexCoord')
    sep=n.new('ShaderNodeSeparateXYZ')
    link(tc.outputs['Normal'],sep.inputs[0])
    elev=n.new('ShaderNodeMath')
    elev.operation='MULTIPLY'
    elev.inputs[1].default_value=-1
    link(sep.outputs['Z'],elev.inputs[0])
    ramp=n.new('ShaderNodeValToRGB')
    lo,hi=ramp.color_ramp.elements
    lo.color=(.92,.96,1.,1)
    hi.color=(.12,.32,.64,1)
    hi.position=.7
    link(elev.outputs[0],ramp.inputs[0])
    bg=n.get('Background')
    link(ramp.outputs[0],bg.inputs[0])
    bg.inputs[1].default_value=.62
    lamp=bpy.data.lights.new('BASE_LAMP_Morning','SUN')
    lamp.angle=radians(SUN_DIAMETER)
    lamp.energy=4.7
    lamp.color=(1,.86,.695)
    ob=bpy.data.objects.new(lamp.name,lamp)
    scene.collection.objects.link(ob)
    ob.location=scaled(SUN_DIR,380)
    ob.rotation_euler=(-Vector(SUN_DIR)).to_track_quat('-Z','Y').to_euler()

def _blockout(scene):
    import bpy,random
    from mathutils import Matrix
    rng=random.Random(305)
    collections={}
    for id in PACKAGES:
        c=bpy.data.collections.new('PROXY_'+id)
        scene.collection.children.link(c)
        collections[id]=c
    palette={
      'sand':(.515,.337,.184),'stone':(.604,.443,.27),'dust':(.475,.316,.19),
      'tomb':(.20,.145,.103),'clay':(.303,.18,.096),'sandstone':(.365,.265,.166),
      'lime':(.71,.59,.41),'silt':(.16,.117,.068),'crop':(.147,.246,.054),
      'leaf':(.064,.143,.055),'reed':(.078,.183,.038),'bark':(.136,.09,.042),
      'cotton':(.81,.75,.62),'tar':(.047,.026,.02),'linen':(.76,.633,.44),'white':(.8,.81,.77),
      'cattle':(.036,.031,.027),'teal':(.035,.235,.266),'red':(.39,.044,.018),
      'wing':(.056,.047,.041),'slate':(.088,.085,.086),'rufous':(.369,.128,.054),
      'bill':(.75,.373,.044),'pool':(.023,.069,.078)}
    mats={}
    def mat(name):
        if name not in mats:
            m=bpy.data.materials.new('BLOCK_'+name)
            m.diffuse_color=(*palette[name],1)
            m.use_nodes=True
            bs=m.node_tree.nodes.get('Principled BSDF')
            bs.inputs['Base Color'].default_value=m.diffuse_color
            bs.inputs['Roughness'].default_value=.78 if name!='pool' else .019
            if name=='pool':
                # A simple break from ruffled open water to the sheltered
                # mirror to judge the spread of the glint in the pilot.
                bs.inputs['IOR'].default_value=1.34
                nt=m.node_tree
                xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
                nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
                minimum=nt.nodes.new('ShaderNodeMath')
                minimum.operation='MINIMUM'
                for i,limits in enumerate(((-352,-304,.018,.209),(-218,-100,.209,.136))):
                    roll=nt.nodes.new('ShaderNodeMapRange')
                    for t,v in zip(('From Min','From Max','To Min','To Max'),limits):
                        roll.inputs[t].default_value=v
                    nt.links.new(xyz.outputs['Y'],roll.inputs['Value'])
                    nt.links.new(roll.outputs[0],minimum.inputs[i])
                nt.links.new(minimum.outputs[0],bs.inputs['Roughness'])
            if name=='cotton':
                nt=m.node_tree
                back=nt.nodes.new('ShaderNodeBsdfTranslucent')
                back.inputs[0].default_value=m.diffuse_color
                split=nt.nodes.new('ShaderNodeMixShader')
                split.inputs[0].default_value=.48
                nt.links.new(bs.outputs[0],split.inputs[1])
                nt.links.new(back.outputs[0],split.inputs[2])
                nt.links.new(split.outputs[0],nt.nodes['Material Output'].inputs[0])
            mats[name]=m
        return mats[name]
    def mesh(ID,tag,verts,faces,names):
        n='BLOCK_'+ID+'_'+tag
        me=bpy.data.meshes.new(n)
        me.from_pydata(verts,[],faces)
        if isinstance(names,str): names=[names]
        ids={k:i for i,k in enumerate(dict.fromkeys(names))}
        for k in ids:me.materials.append(mat(k))
        if len(ids)>1: me.polygons.foreach_set('material_index',[ids[k] for k in names])
        ob=bpy.data.objects.new(n,me)
        collections[ID].objects.link(ob)
        return ob
    class Blocks:
        def __init__(self):
            self.verts,self.faces,self.colors=[],[],[]
        def prism(self,lower,upper,color):
            n=len(self.verts)
            self.verts.extend(lower)
            self.verts.extend(upper)
            for face in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
                self.faces.append(tuple(i+n for i in face))
                self.colors.append(color)
        def box(self,x,y,z,w,d,h,color,angle=0,taper=1):
            # footprint centre and *bottom* z, full extents, mathematical degrees
            c,s=cos(radians(angle)),sin(radians(angle))
            p=[(.5*a*w*c-.5*b*d*s,.5*a*w*s+.5*b*d*c) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
            self.prism([(x+a,y+b,z) for a,b in p],[(x+a*taper,y+b*taper,z+h) for a,b in p],color)
        def bar(self,a,b,width,height,color):
            from mathutils import Vector
            v=(Vector(b)-Vector(a)).normalized()
            u=v.orthogonal().normalized()
            w=v.cross(u)
            off=[u*(i*width*.5)+w*(j*height*.5) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
            self.prism([tuple(Vector(a)+o)for o in off],[tuple(Vector(b)+o)for o in off],color)
        def finish(self,ID,tag):return mesh(ID,tag,self.verts,self.faces,self.colors)
    def grid(ID,tag,row,ys,n,color):
        v=[row(y,i/n) for y in ys for i in range(n+1)]
        faces=[(k,k+1,k+n+2,k+n+1) for j in range(len(ys)-1) for i in range(n) for k in [i+j*(n+1)]]
        return mesh(ID,tag,v,faces,color)
    # Land sections and seabed overlap under water, never at the dry edge.
    ys=sorted(set(range(-6200,6201,50))|set(range(-900,451,6))|set(range(-560,0,2))|{450,500})
    def west(y,t):
        x=seam_x(y)-330+326*t
        return (x,y,desert_z(x,y))
    def bank(y,t):
        x=mix(seam_x(y),bank_x(y)+2,t)
        return (x,y,bank_z(x,y))
    def far(y,t):
        x=seam_x(y)-330-11500*(1-t)**3
        return (x,y,desert_z(x,y))
    grid('DESERT','apron',west,ys,110,'sand')
    grid('DESERT','shelf',far,ys,155,'sand')
    # A narrow transition from the coarse dry stand-in grid to every
    # agreed border vertex prevents a gap with just one builder present.
    def join(y,t):
        if t:return seam_x(y),y,seam_z(y)
        j=max(0,min(len(ys)-2,bisect_right(ys,y)-1))
        a,b=ys[j:j+2]
        u=(y-a)/(b-a)
        return tuple(mix(m,n,u) for m,n in zip(west(a,1),west(b,1)))
    grid('DESERT','join',join,SEAM_YS,1,'sand')
    grid('BANKS','bank',bank,SEAM_YS,20,'silt')
    for k,rows in ISLANDS.items():
        def isle(y,t):
            a,b=island_edges(k,y)
            x=mix(a-1,b+1,t)
            return (x,y,island_z(k,x,y))
        grid('BANKS','island_'+k,isle,range(rows[0][0],rows[-1][0]+1),19,'crop')
    box=Blocks()
    box.box(5900,0,WATER_Z-.5,12000,12400,.5,'pool')
    box.finish('RIVER','Nile')
    b=Blocks()
    # Simple blocks along the visible arris give a scale for the speed,
    # optical flow and motion blur at skimming altitude. Each bed joins
    # one corner stone to runs on both sides, alternating the return.
    stones=random.Random(200)
    for i,z,h,r in COURSES[:198]:
        w=1.15
        b.box(-w/2,w/2,z-.02,2*r-w,2*r-w,h-z+.02,'stone')
        b.box(0,0,z-.035,2*r-.26,2*r-.26,h-z-.053,'sandstone')
        for south in (True,False):
            u=0 if south==(i%2==0) else w
            while u<2*r-.02:
                m=stones.uniform(.94,1.68)
                if u>17 and (south or r>26):m=2*r-u
                if u+m>2*r-.74:m=2*r-u
                c=stones.choices(['lime','stone','dust'],weights=[1,8,2])[0]
                a,d=r-u-m*.5,r-w*.5+stones.uniform(-.055,.045)
                b.box(a if south else d, -d if south else -a, z-.031,
                      m-.036 if south else w,w if south else m-.036,
                      h-z+.028+stones.uniform(-.05,.009),c)
                u+=m
    b.finish('RIDGE','P1')
    b=Blocks()
    for i,z,h,r in COURSES[198:]:
        for j in range(9):
            for l in range(8):
                if i==201 and (j,l) in ((2,4),(5,6),(7,2),(4,1),(0,6),(8,7),(1,1)):continue
                b.box(r*((j+.5)/4.5-1),r*((l+.5)/4-1),z-.16*(i>199),2*r/9-.04,r/4-.04,h-z+.16*(i>199)-rng.uniform(.01,.15),rng.choice(['lime','stone','stone']),rng.uniform(-1,1))
    b.finish('SUMMIT','crown')
    for name,(x,y,z),w,h,cap,n in [('P2',P2,P2_BASE,P2_H,P2_CAP,115),('P3',P3,P3_BASE,P3_H,0,68)]:
        b=Blocks()
        for i in range(n):
            a=w*(1-(h-cap)*i/n/h)
            b.box(x,y,z+(h-cap)*i/n-(1.0 if i==0 else 0),a,a,(h-cap)/n+(1.0 if i==0 else 0),'dust')
        if cap:b.box(x,y,z+h-cap,w*cap/h,w*cap/h,cap,'lime',taper=.035)
        b.finish('FAR',name)
    b=Blocks()
    for x,y,z,w,d,h in MASTABAS:b.box(x,y,z-.14,w,d,h+.14,'sandstone',taper=.85)
    for x,y,z,w,d,h in [SHRINE,RUBBLE,*TWINS]:
        for t in (-1,1):
            b.box(x+t*(w-1)/2,y,z-.5,1,d,h+.5,'tomb')
            b.box(x,y+t*(d-1)/2,z-.5,w-2,1,h+.5,'tomb')
    for i in range(6):b.box(-180+i*7-18,-330,0,1,25,2.8,'dust')
    b.finish('RUINS','cemetery')
    b=Blocks()
    x,y,z,w,d,h=STEP
    for i in range(4):b.box(x,y,z+h*i/4-.5,w-4*i,d-4*i,h/4+.5,'tomb',taper=.95)
    b.finish('RUINS','stump')
    b=Blocks()
    for i in range(18):
        x=87-19*i
        b.box(x,scarp_y(x)+2,desert_z(x,scarp_y(x))-9,19,5,9,'stone',-11)
    x,y,z=HEAD
    b.box(x-6,y,z-1,23,12,7,'stone',taper=.67)
    b.box(x,y,z+6,6.7,6.9,5,'sandstone')
    b.box(x+.2,y,z+10,10,9,7,'dust',taper=.78)
    b.finish('BLUFF','sentinel')
    for k,pads in HOUSES.items():
        b=Blocks()
        for x,y,w,d,h,a in pads:
            z=land_z(x,y)
            b.box(x,y,z-1.2,w,d,h+1.2,'clay',a)
            if (x,y)==DOME:b.box(x,y,z+h,4,4,2,'lime',taper=.5)
            b.box(x+w*.25,y-d/2,z,1.6,.25,2.2,'tar',a)
        if k=='B':
            x,y,z=MINARET
            b.box(x,y,z-.2,4,4,16.2,'lime',taper=.7)
            b.box(x,y,z+15,4.7,4.7,1,'stone')
            b.box(x,y,z+16,2.6,2.6,3,'lime')
            b.box(x,y,z+19,3.1,3.1,3,'sandstone',taper=.01)
        b.finish('VILLAGE',k)
    b=Blocks()
    def palm(x,y,h,z=None):
        if z is None:z=land_z(x,y)
        b.box(x,y,z-.75,.54,.54,h-1.45,'bark')
        for a in (13,96):
            b.box(x,y,z+h-3,6,2,2.9,'leaf',a,.43)
    for tag,x,y,z,h in PALM_SITES:palm(x,y,h,z)
    b.finish('PALMS','crowns')
    b=Blocks()
    for j in range(11):
        y=-375+2.4*j
        for i in range(14):
            x=133+5.55*i+rng.uniform(-1.1,1.1)
            if x>bank_x(y)-2 or path_distance(x,y)<2.4 or i<3 and j in (0,1,10):continue
            z=bank_z(x,y)
            b.box(x,y,z-1.35,6,2.95,1.95+rng.uniform(-.35,.62),rng.choice(['crop','crop','reed']),rng.uniform(-18,16),.9)
        x=bank_x(y)-1.62
        b.box(x,y,-28.3,3.4,3,rng.uniform(1.6,2.7),'reed',rng.uniform(-12,18),.77)
    for y in range(-393,-344):
        for a in (1.65,3.8,6.1):
            x=island_edges('B',y)[0]+a
            b.box(x,y,-28.4,2.35,1.32,roost_z(x,y)+28.04,'reed',rng.uniform(-11,11),.94)
    for i,(x,y,z) in enumerate(ROOST_FEET):
        l=.32 if i<10 else .69
        b.box(x,y,-28.3,l,l,z+28.3,'silt' if i<10 else 'leaf',rng.uniform(0,45),.85)
    for x,y,z,w,d,a in FLOOD_PLOTS:
        b.box(x,y,-29,w,d,z+29,rng.choice(['reed','crop','silt']),a)
    for x,y,z,w,d,a in SILT_BARS:
        b.box(x,y,-29,w,d,z+29,rng.choice(['leaf','reed','crop','silt']),a,.94)
    b.finish('BANKS','alluvium')

    def keypos(ob,fn,frames):
        for f in frames:
            ob.location=fn(f)
            ob.keyframe_insert('location',frame=f)
    def animate(ob,pos,ang,frames):
        ob.rotation_mode='QUATERNION'
        prev=None
        for f in frames:
            r,u,d=basis(*ang(f))
            q=Matrix((r,d,u)).transposed().to_quaternion()
            if prev and prev.dot(q)<0:q.negate()
            prev=q
            ob.location=pos(f)
            ob.rotation_quaternion=q
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_quaternion',frame=f)
    b=Blocks()
    b.box(0,0,-DRAFT,BOAT_BEAM,BOAT_LENGTH,DRAFT+FREEBOARD,'tar',taper=1.14)
    b.box(0,1,0,.19,.19,MAST_H,'bark')
    b.bar((-1.12,-6,10),(.98,5.8,1.6),.103,.107,'bark')
    b.bar((0,1,MAST_H),(.1,1,5.0),.022,.022,'bark')
    # A single thin stand-in for the cotton, so even distant lighting pilots
    # see the lit sail edge against water rather than an opaque dark triangle.
    j=len(b.verts)
    b.verts.extend([(-1.4,-5,1.76),(.98,5.8,1.6),(-1.12,-6,10)])
    b.faces.append((j,j+1,j+2))
    b.colors.append('cotton')
    for i,(x,y) in enumerate(CREW_STATIONS):
        b.box(x,y,.87,.47,.47,[1.7,.9,.9,1.72][i],['white','clay','dust','teal'][i])
    b.bar(OAR_HANDLE,OAR_BLADE,.082,.082,'sandstone')
    b.bar(OAR_BLADE,(1.2,-7.04,-.28),.061,.29,'bark')
    ob=b.finish('SAIL','lateen')
    ob.rotation_euler.z=-radians(BOAT_AZ)
    keypos(ob,boat_pos,(0,FRAMES+1))
    for fc in ob.animation_data.action.fcurves:
        for kf in fc.keyframe_points:kf.interpolation='LINEAR'
    for i in range(len(SKIFFS)):
        b=Blocks()
        b.box(0,0,-.22,SKIFF_BEAM,SKIFF_LENGTH,.61,'tar')
        if not i:b.box(0,0,.3,.42,.36,1.66,'linen')
        ob=b.finish('LIFE','skiff')
        ob.rotation_euler.z=-radians(SKIFF_AZ[i])
        keypos(ob,lambda f:skiff_pos(i,f),range(0,710,10))
    for i in range(5):
        b=Blocks()
        for x in (-.32,.32):
            for y in (-.85,.85):b.box(x,y,0,.15,.17,.7,'cattle')
        b.box(0,0,.55,.9,2.35,.87,'cattle')
        b.box(0,1.22,1.41,1.18,.26,.125,'cattle')
        b.box(0,1.3,.91,.61,.73,.58,'cattle')
        if i==2:b.box(0,0,1.36,.52,.46,1.,'white')
        ob=b.finish('LIFE','wader')
        ob.rotation_euler.z=-radians(HERD[i][2])
        keypos(ob,lambda f:buffalo_pos(i,f),range(0,705,16))
    b=Blocks()
    b.box(0,0,1,.7,2.2,.88,'clay')
    b.box(0,1.31,1.1,.37,.56,1.24,'clay')
    b.box(0,0,1.37,.86,1.47,.72,'red')
    for x in (-.22,.22):
        for y in (-.72,.72):b.box(x,y,0,.17,.19,1,'clay')
    for x,m in [(-1,'teal'),(1,'tar')]:
        b.box(x,3.5,.12,.53,.5,1.52,m)
        b.box(x,3.5,1.64,.31,.3,.17,'white')
    ob=b.finish('LIFE','caravan')
    ob.rotation_euler.z=-radians(CARAVAN_AZ)
    keypos(ob,camel_pos,range(0,705,16))
    b=Blocks()
    b.box(*KNEEL,desert_z(*KNEEL),.78,2.6,1.12,'tomb',36)
    b.finish('LIFE','couched')
    # Disposable articulated boxes. Check silhouette, turn, gaze, shade and overlap.
    for lead in (True,False):
        tag='leader' if lead else 'wingman'
        centre=leader_pos if lead else wingman_pos
        angles=leader_angles if lead else wingman_angles
        b=Blocks()
        b.box(0,-.012,-.057,.117,.242,.106,'slate',taper=.78)
        b.box(0,.045,-.065,.097,.123,.062,'linen',taper=1.17)
        b.box(0,-.115,-.032,.103,.11,.062,'wing',taper=.68)
        b.box(0,.101,-.023,.095,.085,.08,'linen',taper=.75)
        ob=b.finish('FALCON',tag)
        allframes=range(0,FRAMES+2)
        animate(ob,centre,angles,allframes)
        b=Blocks()
        b.box(0,-.005,-.034,.096,.087,.084,'rufous',taper=.8)
        b.box(0,.017,-.039,.093,.062,.059,'linen',taper=.96)
        b.box(0,.056,-.018,.034,.024,.026,'bill')
        b.box(0,.069,-.031,.025,.016,.027,'wing',taper=1.09)
        for t in (-1,1):
            b.box(t*.046,.02,-.002,.007,.031,.022,'wing')
            b.box(t*.036,.039,.003,.023,.017,.012,'wing')
            b.box(t*.043,.031,-.022,.01,.011,.023,'wing')
        head=b.finish('FALCON',tag+'Face')
        def neck(f):
            _,u,d=basis(*angles(f))
            return plus(centre(f),plus(scaled(d,HEAD_PIVOT[1]),scaled(u,HEAD_PIVOT[2])))
        if lead:animate(head,neck,leader_head,allframes)
        else:
            head.parent=ob
            head.location=(0,.105,.03)
        b=Blocks()
        b.box(0,-.078,-.032,.083,.18,.024,'wing')
        for j in range(4):
            b.box(0,-.053-j*.033,-.009,.081,.008,.002,'dust')
        tail=b.finish('FALCON',tag+'Tail')
        tail.parent=ob
        tail.location=(0,-.082,0)
        if lead:
            for f in allframes:
                tail.scale.x=.89+1.47*glide_pose(f,1)[3]
                tail.keyframe_insert('scale',index=0,frame=f)
        for t in (-1,1):
            def panel(name,length,d0,d1,aft,color):
                b=Blocks()
                vs=[(0,-d0/2,0),(t*length,aft-d1/2,0),(t*length,aft+d1/2,0),(0,d0/2,0)]
                if t<0:vs.reverse()
                b.prism(vs,[(x,y,z+.013) for x,y,z in vs],color)
                return b.finish('FALCON',tag+name)
            arm=panel('Arm',.204,.157,.138,.01,'slate')
            arm.parent=ob
            arm.location=(t*.036,0,.016)
            # The five outer primary blocks are individual so a cropped
            # wing still reads as the companion's wing at each edge.
            if lead:hand=panel('Tip',.285,.14,.012,-.064,'wing')
            else:
                b=Blocks()
                for j in range(5):
                    a=j*.027-.06
                    c=-.15+.047*j
                    length=(.196,.236,.267,.282,.271)[j]
                    vs=[(0,a-.024,0),(t*length,c-.005,0),(t*length,c+.011,0),(0,a+.027,0)]
                    if t<0:vs.reverse()
                    b.prism([(x,y,.0015*j) for x,y,_ in vs],[(x,y,.004+.0015*j) for x,y,_ in vs],'slate' if j%2 else 'wing')
                hand=b.finish('FALCON',tag+'Tip')
            hand.parent=arm
            hand.location=(t*.204,.01,0)
            if lead:
                for f in allframes:
                    lift,wrist,sweep,_=glide_pose(f,t)
                    arm.rotation_euler=(0,-t*radians(lift),-t*radians((sweep-10)*.6))
                    hand.rotation_euler=(0,-t*radians(wrist),-t*radians((sweep-10)*.56))
                    arm.keyframe_insert('rotation_euler',index=1,frame=f)
                    arm.keyframe_insert('rotation_euler',index=2,frame=f)
                    hand.keyframe_insert('rotation_euler',index=1,frame=f)
                    hand.keyframe_insert('rotation_euler',index=2,frame=f)
            else:
                for f in allframes:
                    lift,wrist,forward=wingman_pose(f,t)
                    arm.rotation_euler=(0,-t*radians(lift),t*radians(forward))
                    hand.rotation_euler=(radians(wingman_twist(f)),-t*radians(wrist),0)
                    hand.keyframe_insert('rotation_euler',index=0,frame=f)
                    arm.keyframe_insert('rotation_euler',index=1,frame=f)
                    arm.keyframe_insert('rotation_euler',index=2,frame=f)
                    hand.keyframe_insert('rotation_euler',index=1,frame=f)
    b=Blocks()
    b.box(0,0,-.055,.148,.333,.148,'white')
    b.box(0,.16,.08,.09,.13,.09,'white')
    b.box(0,.24,.09,.023,.1,.032,'bill')
    b.box(0,-.22,.03,.04,.16,.033,'cattle')
    body=b.finish('EGRET','breast')
    b=Blocks()
    b.box(0,0,0,.442,.124,.026,'white')
    feather=b.finish('EGRET','pinion')
    for i,(f0,p,v,*_) in enumerate(ROOST):
        if i:
            ob=bpy.data.objects.new('BLOCK_EGRET_flight',body.data)
            collections['EGRET'].objects.link(ob)
        else:ob=body
        frames=[f0-2,f0,f0+2]+list(range(f0+4,704,2 if i<10 else 5))
        keypos(ob,lambda f:egret_pos(i,f),frames)
        prev=None
        for f in frames:
            vx,vy,vz=velocity(lambda u:egret_pos(i,u),max(f0+2,f))
            a=-atan2(vx,vy)
            if prev is not None:a+=2*pi*round((prev-a)/(2*pi))
            ob.rotation_euler.z=prev=a
            ob.keyframe_insert('rotation_euler',frame=f)
        for t in (-1,1):
            if not i and t==-1:wing=feather
            else:
                wing=bpy.data.objects.new('BLOCK_EGRET_wing',feather.data)
                collections['EGRET'].objects.link(wing)
            wing.parent=ob
            wing.location=(0.,0.,.09)
            for f in [f0-3]+list(range(f0-1,700,1 if i<10 else 2)):
                a=radians(41)*egret_flap(i,f)
                wing.scale.x=.17+.83*ease((f-f0+2)/5)
                l=.221*wing.scale.x
                wing.location=(t*l*cos(a),0,.062+l*sin(a))
                wing.rotation_euler.y=-t*a
                wing.keyframe_insert('location',frame=f)
                wing.keyframe_insert('scale',index=0,frame=f)
                wing.keyframe_insert('rotation_euler',index=1,frame=f)
    scene.frame_set(1)

def build_base():
    import bpy
    scene=bpy.context.scene
    _settings(scene)
    _daylight(scene)
    _make_camera(scene)
    _blockout(scene)
    setup_shot('S1')

def setup_shot(shot_id):
    import bpy
    assert shot_id.upper()=='S1'
    scene=bpy.context.scene
    scene.camera=bpy.data.objects['CAM_S1']
    scene.frame_start=1
    scene.frame_end=FRAMES
    scene.frame_set(1)
