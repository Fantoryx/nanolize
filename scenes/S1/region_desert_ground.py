"""Dry topography of S1. Pure Python + numpy, distances in metres.
The horizontal survey is the datum. Finer relief is extinguished on the seats.
"""
from math import sin, cos, radians, hypot, ceil
from collections import defaultdict
from bisect import bisect_right, bisect_left
import numpy as np
import base as B
from region_desert_lag import hard_ground

SEED = 486520
SCOUR_COUNT = 6
DARK_BREAKS = 8
# Each rectangle specifies its LEFT edge, pitch E-W and pitch N-S. Last
# rectangle runs to the shared shore. Keep those last steps at 10 or 1 m.
SOUTH, NORTH = B.SEAM_YS[0], B.SEAM_YS[-1]
WEST = -12000.
TILES = [
 (SOUTH,NORTH, [(WEST,222,187),(-7650,84,88),(-4500,62,68)], -1950),
 (SOUTH,-2210,[(-1950,81,83)],-940),
 (-2210,-1560,[(-1950,41,43)],-940),
 (-1560,570,[(-1950,27,26),(-1337,18.5,18)],-940),
 (570,NORTH,[(-1950,100,105)],-940),
 (SOUTH,-2230, [(-940,82,78),(-160,29,10)], None),
 (-2230,-1430, [(-940,37,37),(-171,18,10)], None),
 (-1430,-900, [(-940,16,17),(-163,13,10)], None),
 (500,1140, [(-940,34,27),(-39,28,10)], None),
 (1140,NORTH, [(-940,102,126),(-35,74,10)], None),
 (-900,500, [(-940,12,12)], -476),
 (-900,-552, [(-476,7,8)], -282),
 (-552,-410, [(-476,7,8)], -362),
 (-410,500, [(-476,7,8)], -282),
 (-900,-552,[(-282,24,17),(-54,8,1)],None),
 (-552,-410,[(-362,4.,2.9),(-282,2.1,1.76),(55,1.28,1.64),(72,.598,.71)],88),
 (-552,-512,[(88,1.5,1)],None),
 (-512,-484,[(88,.31,.23),(106,.68,1)],None),
 (-484,-410,[(88,1.3,1)],None),
 (-410,-286,[(-282,5,4),(-83,3.,3),(46,.62,.5),(108,1,1)],None),
 (-286,-246,[(-282,6,5),(-84,3,3),(50,.81,.5),(128,.9,1)],None),
 (-246,-225,[(-282,5,4),(-84,2,2),(45,.445,.44),(125,.7,.5),(148,.5,1)],None),
 (-225,-185,[(-282,5,4),(-84,1.6,1.4),(45,.6,.5),(113,.7,.5),(144,.5,.5),(178,.6,1)],None),
 (-185,-145,[(-282,4,4),(-84,1.7,1.65),(45,.6,.5),(131,.5,.5),(140,.2,.2),(176,.5,.5),(184,.6,1)],None),
 (-145,-108,[(-282,4,4),(-84,1.8,1.8),(45,.75,.75),(97,.5,.5),(106,.335,.335),(126,.5,.5),(180,1,1)],None),
 (-108,-65,[(-282,6,5),(-84,3,3),(50,1.75,2),(115,.5,.5),(125,1,1)],None),
 (-65,130,[(-282,7,7),(-80,7,7),(122,4.7,1)],None),
 (130,500,[(-282,16,15),(72,20,1)],None),
]
# Hardpan lenses across the shelf. Half axes, mathematical heading in degrees,
# and concentration. First eight are dark chert-rich breaks.
REG = [
 (143,-75,28,11,-22,.98), (76,-127,22,7,19,.98), (66,-236,39,15,-20,1.1),
 (22,-173,30,9,-12,.88),(-106,-248,51,24,19,.97),(-150,-175,33,15,26,1.0),
 (-160,-400,45,13,-17,.99),(24,-307,33,20,12,.95),
 (93,-250,13,6,-49,.73), (121,-204,21,7,45,.61), (128,-101,15,5,54,.76),
 (2,-264,23,12,16,.71),(-118,-304,38,12,-35,.67),(-180,-107,47,24,32,.74),
 (-75,-141,20,7,-20,.72),(-224,-482,42,21,-9,.83),(-476,-210,37,16,57,.76),
 (-548,-410,43,24,-35,.65)]
# Wind lines, broken by eroded saddles and traffic, sizes as above.
RIBS = [(103,-180,21,13,41),(78,-205,19,11,12),(108,-139,23,10,15),
        (140,-152,10,6,35),(148,-173,15,11,50),(131,-191,12,6,72),
        (166,-96,14,7,40),(125,-247,32,13,20),(44,-276,23,15,-18),
        (162,-151,13,7,-23),(159,-160,6,4,18),(142,-161,8,6,42),
        (91,-149,11,6,-23),(67,-180,14,9,-18),(53,-199,8,6,48)]
GAPS = [(99,-176,9,4,7),(107,-183,6,3,60),(75,-200,7,2,38),
        (88,-213,7,3,45),(111,-136,6,3,-20),(104,-144,8,3,44),
        (145,-150,4,2,23),(149,-171,4,2,0),(132,-193,5,2,72),
        (164,-99,4,3,30),(127,-244,15,4,-21),(42,-281,7,5,32)]
# Five shallow fans open to the east. Three chalky ravels in their floors.
FANS = [(-64,-14,5.7,True),(-158,11,4.2,False),(-254,15,6.,True),
        (-291,-14,7.1,True),(-362,13,9.,False)]
TRACKS = [
 B.DUNE_TRACK,
 ((-164,-323),(-136,-274),(-100,-231),(-86,-214),(-82,-184),(-64,-160),(-43,-143),(-8,-124)),
 ((-54,-141),(-20,-157),(7,-169),(37,-178),(46,-189),(47,-215),(35,-233),(-22,-245),(-67,-236),(-100,-231))]
# Grouping of the limestone fragments, ellipse radii in the ground plane.
POCKETS = [(116.8,-107,1.9,5),(118,-93,1,4),(118.6,-114.8,3.1,3.6),
 (113,-117,5,1.8),(98,-117,4,1.7),(87,-117,3,1.5),(68,-117,6,1.5),
 (126,-127,2,5),(128,-104,2,5),(132,-139,3,2.5),(147,-143,5,1.6),
 (130,-183,3,6),(104,-212,7,3),(72,-139,8,3),(139,-84,7,6)]

# Fans of fractured limestone at the feet of the tombs, keyed to the
# actual gaps in the walls and the ends seen in the hook. Each fan starts
# clear of the wall. Direction of fall, run, half-width and load follow.
SPALLS = [
    (41.66,-222.2, -25, 8.9,3.1,670), (41.91,-219.4,  11,4.4,1.3,210),
    (39.7,-225.57, -70, 6.2,2.3,336), (32.81,-225.78,-121,7.2,2.9,424),
    (41.76,-210.1,  12, 3.7,1.6,173), (41.79,-199.7, -37,6.6,2.2,264),
    (41.4,-190.6,   54, 5.3,1.5,238), (29.15,-184.24,97,8.7,3.3,329),
    (20.3,-226.52, -36, 9.8,2.5,352), (10.33,-226.81,-97,5.2,1.7,192),
    (1.58,-186.28,  29, 6.6,2.7,242), (-10.34,-225.83,-121,8.1,3.7,306),
    (-19.23,-186.4, 60, 7.1,3.1,255), (-27.3,-227.62,-118,5.9,1.9,179),
    (-75.67,-225.53,-129,9.7,3.6,291),(-63.19,-193.3,9,5.6,1.9,182)]

def skirts(x,y,grain,wind):
    out=np.zeros_like(x)
    near=(x>-100)&(x<60)&(y>-244)&(y<-168)
    spread=[]
    for a,b,az,run,width,count in SPALLS:
        dx,dy=cos(radians(az)),sin(radians(az))
        spread.append((a+.26*run*dx,b+.26*run*dy,.89*run,1.31*width,az))
    out[near]=spots(x[near]+grain[near],y[near]+wind[near],spread)
    return out

def sat(t): return np.clip(t,0.,1.)
def s(t):
    t=sat(t)
    return t*t*(3.-2.*t)

# Repeatable, band-limited value noise. The cubic kernel vanishes in slope
# at the endpoints. Rotating between octaves keeps it off the survey grid.
rand = np.random.default_rng(SEED).uniform(-1,1,512*512)
def noise(x,y,scale,k=0):
    u=(.8660254*x+.5*y)/scale+41.7*k
    v=(-.5*x+.8660254*y)/scale-83.4*k
    i,j=np.floor(u).astype('int32'),np.floor(v).astype('int32')
    a,b=u-i,v-j
    a=a*a*(3-2*a)
    b=b*b*(3-2*b)
    t=(i+512*j)&262143
    return ((1-b)*((1-a)*rand[t]+a*rand[(t+1)&262143])+
               b*((1-a)*rand[(t+512)&262143]+a*rand[(t+513)&262143]))

def field(x,y,period,k):
    return (noise(x,y,period,k)+.54*noise(y,-x,period*.47,k+1)
            +.26*noise(.8*x+.6*y,.8*y-.6*x,period*.212,k+2))

def spots(x,y,rows):
    out=np.zeros_like(x)
    for a,b,w,h,r,*val in rows:
        f=(np.abs(x-a)<w+h)&(np.abs(y-b)<w+h)
        co,si=cos(radians(r)),sin(radians(r))
        dx,dy=x[f]-a,y[f]-b
        p=((dx*co+dy*si)/w)**2+((dx*si-dy*co)/h)**2
        out[f]=np.maximum(out[f],s(1-p)*(val[0] if val else 1.))
    return out

def paths(x,y):
    """Signed distances across, rather than a path painted on the triangles.
    Wind-blown breaks are metres long. A route may split, fade, rejoin, and
    cross an older way. Keep all three traces legible through the turn."""
    bell=np.zeros_like(x)
    weight=np.zeros_like(x)
    offset=np.full_like(x,11.)
    split=np.zeros_like(x)
    near=(x>-192)&(y>-357)&(y<-91)
    xx,yy=x[near],y[near]
    curl=field(xx,yy,17.,36)
    for j,route in enumerate(TRACKS):
        ts=np.r_[0,np.cumsum([hypot(c-a,d-b) for (a,b),(c,d) in zip(route,route[1:])])]
        curve=B.spline([(t,a,b) for t,(a,b) in zip(ts,route)])
        waypoints=[curve(t) for t in np.linspace(0.,ts[-1],1+int(ts[-1]/5.7))]
        sq=np.full_like(xx,900.)
        cross=np.full_like(xx,0.)
        at=np.zeros_like(xx)
        run=0
        for (a,b),(c,d) in zip(waypoints,waypoints[1:]):
            dx,dy=c-a,d-b
            l=hypot(dx,dy)
            f=(np.abs(xx-a)<19)&(np.abs(yy-b)<19)
            u,v=xx[f]-a,yy[f]-b
            t=sat((u*dx+v*dy)/(l*l))
            r=(u-dx*t)**2+(v-dy*t)**2
            win=r<sq[f]
            at[f]=np.where(win,run+t*l,at[f])
            sq[f]=np.minimum(sq[f],r)
            cross[f]=np.where(win,(dx*v-dy*u)/l,cross[f])
            run+=l
        # Unroll around the course. Fade at both drift-swallowed ends, vary
        # the actual abrasion in longer stretches than the broken edge.
        xoff=np.copysign(np.sqrt(sq),cross)+.69*curl
        splay=1.92*field(xx,yy,18.,57+j)
        force=s(at/12.)*s((run-at)/17.)*(.12+.88*s(.68+1.16*noise(xx,yy,14,j+2)))
        if j==0:
            # The moving lip has swallowed part of the worn line here.
            force*=1.-.81*s(1.-((xx-86.+3.8*curl)/17.)**2)
        if j==2:
            force*=s(at/33.)
        cover=s((6.6-abs(xoff))/2.35)*force
        m=(np.abs(xoff)<np.abs(offset[near]))&(cover>.02)
        offset[near]=np.where(m,xoff,offset[near])
        split[near]=np.where(m,splay,split[near])
        weight[near]=np.where(m,cover,weight[near])
        bell[near]=np.maximum(bell[near],force*s((2.1-abs(xoff))/1.45))
    # Let the cross coordinate go to zero where the matching envelope dies.
    # Do not interpolate through a sign flip at a distant control vertex.
    offset[weight==0.]=0.
    return bell,np.column_stack((offset,split,weight))

def pads(x,y,edge):
    """Three monument foundations, all the tombs, low wall seats, cliff,
    and a buffered strip swept by LIFE including the leaders of the caravan."""
    safe=s((edge-x-1.4)/5.2)
    for pt,w in ((B.P1,B.P1_BASE),(B.P2,B.P2_BASE),(B.P3,B.P3_BASE)):
        safe*=s((np.maximum(abs(x-pt[0]),abs(y-pt[1]))-w*.5-.6)/4.7)
    for px,py,z,w,h,_ in (B.STEP,B.RUBBLE,*B.TWINS,*B.MASTABAS,B.SHRINE):
        safe*=s((np.maximum(abs(x-px)-w*.5,abs(y-py)-h*.5)-.95)/4.85)
    cx,cy,_=B.CARAVAN
    a,b=(x-cx-y+cy)*.70710678,(x-cx+y-cy)*.70710678
    safe*=s(np.sqrt(np.maximum(np.maximum(-a-24.6,a-14.13),0)**2+b*b)/5.-.75)
    safe*=s((np.hypot(x-B.KNEEL[0],y-B.KNEEL[1])-3.7)/5.)
    safe*=1.-s((27-abs(y-B.scarp_y(x)))/12)*s((x+301)/36)
    safe*=1.-s((y+565)/25)*s((-403-y)/22)*s((x-45)/25)
    return safe

# Tile the whole dry survey with successively finer rows. Adjacent tiles may
# have different counts on any edge. Stitch at the UNION of the edge stations,
# splitting only the outside row into triangles. No seam hiding by overlap.
BED_X=sorted(set(pt[0]+side*w*.5 for pt,w in ((B.P1,B.P1_BASE),(B.P2,B.P2_BASE),(B.P3,B.P3_BASE),(B.SHRINE,B.SHRINE[3])) for side in (-1,1)))
BED_Y=sorted(set(pt[1]+side*w*.5 for pt,w in ((B.P1,B.P1_BASE),(B.P2,B.P2_BASE),(B.P3,B.P3_BASE),(B.SHRINE,B.SHRINE[4])) for side in (-1,1)))

def quarry(x,y):
    # Redistribute grid lines in the north-south direction. This gives the
    # oblique 5 m lip at least 17 samples without adding distant polygons.
    near=(y>-552)&(y<-410)&(x>-362)&(x<88)
    v=y[near]
    u=x[near]
    lip=np.minimum(-424.,B.scarp_y(u))
    # Piecewise linear maps, monotone at each abscissa.
    target=np.where(v<-511,-552+(v+552)*(lip+552.6)/41,
           np.where(v<-470,lip+.6+(v+511)*.15,
                    lip+6.75+(v+470)*(-416.75-lip)/60))
    feel=s((u+362)/71)*s((88-u)/15.)
    y[near]+=feel*(target-v)
    return y

def slip_stations(x,y):
    """Put more rows on the narrow lee side of each crest. Pull the
    entire neighbouring grid in the direction normal to the wind front,
    preserving order along each section and the tiling at the margins."""
    for j,(a,b,l,h) in enumerate(B.DUNES):
        f=(abs(x-a)<l)&(abs(y-b)<l)
        dx,dy=x[f]-a,y[f]-b
        u=(dx+dy)*.7071/(.56*l)
        v=(dx-dy)*.7071
        r,c,m=CURVE[j]
        w=v+h*(r*u*u+.23*u**3+c*u+m*np.sin(6.1*u))
        core=s((.85-abs(u))/.28)*s((14.-abs(w))/7.)
        shift=1.48*core*np.tanh((w+.84)*.32)*.7071
        x[f]-=shift
        y[f]+=shift

def grid(prints=None):
    tiles=[]
    X,Y=defaultdict(set),defaultdict(set)
    verts=[]
    shared={}
    shore=[]
    pressed={}
    def vertex(x,y):
        key=round(x,5),round(y,5)
        if key not in shared:
            shared[key]=len(verts)
            verts.append((x,y))
        return shared[key]
    for low,high,cols,end in TILES:
        for (a,sx,sy),b in zip(cols,[q[0] for q in cols[1:]]+[end]):
            if b is None:
                ys=np.array([y for y in B.SEAM_YS if low<=y<=high],dtype=float)
                endx=np.array([B.seam_x(y) for y in ys])
            else:
                ys=np.linspace(low,high,1+ceil((high-low)/sy))
                endx=np.full_like(ys,b)
            # The narrowest cell next to a ruin remains at the sub-metre pitch.
            n=max(2,ceil((np.mean(endx)-a)/sx)+1)
            x=a+np.linspace(0,1,n)[None,:]*(endx[:,None]-a)
            x[:,-1]=endx
            if b is not None:
                # Align grid lines to hard foundation seats wherever possible.
                def insert(v,k):
                    for q in k:
                        if min(q-v[0],v[-1]-q)>.16:
                            v=np.sort(np.append(v[abs(v-q)>.16],q))
                    return np.sort(v)
                cols_x=insert(x[0],BED_X)
                ys=insert(ys,BED_Y)
                if a==72 and b==88:
                    # Let the fine rows by HEAD reach the oblique lip.
                    ys=np.r_[ys[ys<-510.1],np.linspace(-510,-470,136),ys[ys>-469.9]]
                x=np.tile(cols_x,(len(ys),1))
                n=len(cols_x)
            elif low>=-246 and high<=-145:
                # The last two metres transition to level in the base survey.
                # Give its shoulder and toe their own strip, also at the narrows.
                last=np.minimum(2.,(endx-a)*.81)
                x=np.column_stack((a+np.linspace(0.,1.,n)[None,:]*(endx-last-a)[:,None],
                    endx[:,None]+last[:,None]*np.linspace(-.875,0,8)[None,:]))
            Y[low].update(np.round(x[0],5));Y[high].update(np.round(x[-1],5))
            X[a].update(np.round(ys,5))
            if b is not None:X[b].update(np.round(ys,5))
            tiles.append((a,b,ys,x))
    X={k:sorted(v) for k,v in X.items()}
    Y={k:sorted(v) for k,v in Y.items()}
    faces=[]
    for a,b,ys,x in tiles:
        m,n=x.shape
        ids=np.zeros(x.shape,dtype='int32')
        valid=np.zeros(x.shape,dtype=bool)
        valid[1:-1,1:-1]=True
        trampled=(a==140 and b==176 and prints is not None)
        if trampled:valid[2:-2,2:-2]=False
        core=np.column_stack((x[valid],np.broadcast_to(ys[:,None],x.shape)[valid]))
        ids[valid]=np.arange(len(verts),len(verts)+len(core))
        verts.extend(core.tolist())
        for i in [0,-1]:
            for j in range(n):ids[i,j]=vertex(x[i,j],ys[i])
        for j in [0,-1]:
            for i in range(1,m-1):ids[i,j]=vertex(x[i,j],ys[i])
        if b is None:shore.extend(ids[:,-1].tolist())
        # Interior, uniform quads.
        if trampled:pressed.update(prints(verts,faces,x,ys,ids))
        else:faces.extend(np.stack((ids[1:-2,1:-2],ids[1:-2,2:-1],ids[2:-1,2:-1],ids[2:-1,1:-2]),axis=-1).reshape(-1,4).tolist())
        def between(arr,lo,hi):
            return arr[bisect_right(arr,round(lo,5)):bisect_left(arr,round(hi,5))]
        for i in range(m-1):
            for j in (range(n-1) if i in (0,m-2) else (0,n-2)):
                poly=[int(ids[i,j])]
                if i==0:
                    poly.extend(vertex(u,ys[0]) for u in between(Y[ys[0]],x[0,j],x[0,j+1]))
                poly.append(int(ids[i,j+1]))
                if j==n-2 and b is not None:
                    poly.extend(vertex(b,v) for v in between(X[b],ys[i],ys[i+1]))
                poly.append(int(ids[i+1,j+1]))
                if i==m-2:
                    poly.extend(vertex(u,ys[-1]) for u in reversed(between(Y[ys[-1]],x[-1,j],x[-1,j+1])))
                poly.append(int(ids[i+1,j]))
                if j==0:
                    poly.extend(vertex(a,v) for v in reversed(between(X[a],ys[i],ys[i+1])))
                if len(poly)==4:faces.append(poly)
                else:
                    mid=len(verts)
                    verts.append(((x[i,j]+x[i,j+1]+x[i+1,j]+x[i+1,j+1])*.25,(ys[i]+ys[i+1])*.5))
                    faces.extend((p,q,mid) for p,q in zip(poly,poly[1:]+poly[:1]))
    shore=sorted(set(shore),key=lambda i:verts[i][1])
    assert len(shore)==len(B.SEAM_YS)
    x,y=np.array(verts).T.copy()
    y=quarry(x,y)
    slip_stations(x,y)
    return (x,y),faces,shore,pressed

CURVE=((2.34,.19,-.042),(2.17,.36,.013))

def crescents(x,y):
    """Reprofile the design humps at the angle of repose. Crest falls
    towards both horns. Smooth out the toe of each short slip into the pan."""
    dz=np.zeros_like(x)
    dune=np.zeros_like(x)
    polish=np.zeros_like(x)
    for j,(a,b,l,h) in enumerate(B.DUNES):
        on=(np.abs(x-a)<l*1.3)&(np.abs(y-b)<l*1.3)
        dx=x[on]-a
        dy=y[on]-b
        u=(dx+dy)*.7071/(.56*l)
        v=(dx-dy)*.7071
        d=v+h*1.65*u*u
        design=h*np.exp(-(d/(h*np.where(d<0,1.45,3.4)))**2)*s(1-u*u)
        design*=((abs(dx)<l)&(abs(dy)<l))
        # Add a slight wind curl and erosion fingers. The lee face receives
        # far less east light by geometry alone.
        # Each crest varies in radius, orientation and degree of deflation
        # on its southern tip. Keep the highest point on the survey.
        strength,slant,flute=CURVE[j]
        bend=strength*u*u+.23*u**3+slant*u+flute*np.sin(6.1*u)
        # The edge of a fresh slip breaks in strips. Curl these out over
        # the older sheet at different distances along each horn. Some
        # strips have already fallen and left a wider bank of loose sand.
        along=u*l*.56
        blown=field(along,.19*v,5.7,31+j)
        lip=field(along+.066*v,v*.41,2.31,83+j)
        slump=s(.37+.55*blown+.22*lip)
        w=v+h*bend+.316*blown+.083*lip+.092*field(dx,dy,3.6,61+j)
        fall=s(1.-abs(u)**2.13)
        top=h*fall*(1+.028*noise(dx,dy,9,22))
        top-=fall*slump*(.075+.041*j)
        # Insert a slip face in the wind-polished dune. The sand here
        # stands at ~33 degrees. Compare local rise along the curved lip
        # with rise up its flank and solve for the slope in the v direction.
        tilt=(h/(.56*l))*(2*strength*u+.69*u*u+slant+6.1*flute*np.cos(6.1*u))
        p=sat(abs(u)**2.13)
        grade=-(h/(.56*l))*12.78*u*(abs(u)**.13)*p*(1-p)
        rate=(np.sqrt((1+tilt*tilt)*.647**2-grade*grade)-tilt*grade)/(1+tilt*tilt)
        if j==0:
            lean=.304*(.57+.5*s((u+.63)/.68))
            lean*=1.-.19*np.exp(-((u-.33)/.13)**2)
        else:
            # The old, shorter horn is being buried. Its remaining slip
            # hooks into the wind, clear of the saddle between the two.
            lean=.083+.245*s((u+.39)/.66)*s((.87-u)/.35)
            w+=.38*np.exp(-((u-.16)/.25)**2)-.51*np.exp(-((u-.5)/.19)**2)
            rate=rate*(1.-.22*s((u-.42)/.31))
        lean*=1.01-.17*slump
        flank=top*lean*(.95+.12*np.cos(u*3.3)+.041*noise(dx,dy,3.95,j))
        bench=(top-flank)*np.exp(-(np.minimum(w+flank*1.51,0.)/(h*3.1))**2)
        ramp=np.maximum(0.,flank+rate*w)
        edge=.158
        ramp=np.where((ramp<edge),ramp*ramp/(2*edge),ramp-edge/2)
        stoss=top*np.exp(-(np.maximum(0,w+.55)/(h*3.8))**1.57)
        ramp+=bench
        diff=stoss-ramp
        roll=.48+.115*noise(dx,dy,6.72,71+j)+.265*slump
        if j:
            roll+=.35*s((.03-u)*3.1)+.35*s((u-.39)*3.6)
            # A former slip has spilled over the toe of this one. Round
            # the short section seen in profile when flying above the bluff.
            old=np.exp(-((u-.175)/.164)**2)
            roll+=.51*old
            w-=.33*old
        crest=np.minimum(stoss,ramp)-np.maximum(0,roll-abs(diff))**2/(4*roll)
        # Below each slide, grain piles up in a short, broad tongue.
        sandfall=np.exp(-((w+flank*1.58+1.22)/(1.46+.74*slump))**2)*slump*fall
        crest+=.105*sandfall
        if j:
            crest+=.091*old*np.exp(-((w+.74)/2.47)**2)
        crest=np.maximum(0,crest)*s((1.3*l-np.maximum(abs(dx),abs(dy)))/(.35*l))
        for side in (1,-1):
            r=side*u-(.91+.034*side+.031*j)
            load=(.139 if side==2*j-1 else .19)+.032*side
            tongue=load*h*np.exp(-(r/.22)**2 - ((w-.95+side*.7)/(h*.81))**2)
            tongue*=.82+.30*noise(dx,dy,4,1+j)
            crest+=tongue
        # Thin, long tongues of coarser rust-coloured grains give way to
        # light fines in lee of each crest. The streaks follow old transport.
        a0=u*l+.06*w+.77*field(dx,dy,6.,39)
        furrow=field(a0,.28*w,3.2,21)+.53*field(a0,.19*w,1.74,15)
        jet=field(a0+.16*furrow,.155*w,1.72,57)
        tip=np.exp(-((w-.68)/(.47+.14*h))**2)*fall
        fan=s(crest/.8)
        tail=s(w*.33)*fan
        skirt=np.exp(-((w+flank*1.61+.79)/(1.16+.48*top))**2)*fall
        polish[on]+=.225*tip+.212*tail*furrow+.11*tail*jet+.13*sandfall
        polish[on]+=.073*fan*field(dx,dy,7.32,84)-.078*skirt
        crest+=.057*tail*furrow+.024*tail*jet
        dz[on]+=crest-design
        dune[on]=np.maximum(dune[on],s(crest/.82))
    return dz,dune,polish

def washes(x,y,edge):
    channels=np.zeros_like(x)
    chalk=np.zeros_like(x)
    for b,tilt,width,pale in FANS:
        f=(abs(y-b)<width*3+abs(tilt))&(x>32)&(edge-x<93)
        t=1.-(edge[f]-x[f])/63.
        v=y[f]-b-tilt*t-.93*field(x[f],y[f],11,58)
        w=width*(.18+.83*sat(t))
        taper=s((t+.35)/.39)*s((1-t)/.27)
        z=(.69*np.exp(-(v/w)**2)+.52*np.exp(-((v+1.73*w)/(w*.39))**2)
           +.25*np.exp(-((v-1.88*w)/(w*.19))**2))*taper
        channels[f]+=z
        if pale:chalk[f]+=z
    return channels,chalk

def saddle(x,y):
    """Silica-rich sand carried over the exposed track. Gentle flutes
    turn down the two sides of the ridge. The smooth, abraded crown and
    the feet stay at design grade, including on the kneeling camel's side.
    """
    live=(x>124.)&(x<187.)&(y>-186.)&(y<-138.)
    dx=x[live]-B.CARAVAN[0]
    dy=y[live]-B.CARAVAN[1]
    a=(dx-dy)*.7071
    b=(dx+dy)*.7071
    blanket=s((21.-abs(b))/8.)*s((a+25.)/8.)*s((22.-a)/8.)
    edge=s((abs(b)-2.1)/5.8)
    curve=a+.069*b*b-.29*b+.68*field(a,b,4.6,65)
    folds=field(curve,.28*b,3.3,14)
    ridge=field(curve+.26*folds,.17*b,1.1,27)
    drift=field(a,b,7.25,18)
    bed=field(a*.53,b,4.71,32)
    ripple=s((.4+drift+.39*ridge+.14*bed)*1.8)
    # A little dark varnish in intermittent forks. Catch the long pale
    # side of the dune in a wavering ribbon above the more angular rock.
    stripe=s((1.27-abs(b-5.9+.59*bed+1.07*drift))*.85)
    tail=s((1.4-abs(b+7.3+.81*folds+.87*bed))*.8)
    relief,sand,grain=[np.zeros_like(x) for i in range(3)]
    relief[live]=blanket*edge*(.092*folds+.04*ridge+.119*drift+.17*stripe-.093*tail)
    sand[live]=blanket*(edge*(.145*folds+.077*ridge+.1*bed+.228*stripe-.138*tail)+.047*drift)
    grain[live]=blanket*edge*ripple
    return relief,sand,grain

def soften_pads(x,y,z,edge):
    safe=pads(x,y,edge+20.)
    # At a pad centreline, the west and east feather widths in the survey
    # differ. Fit a smooth crossing to the two branches OUTSIDE the seats.
    for px,py,_,w,h,_ in (B.RUBBLE,*B.TWINS):
        radius=3.45 if px<165 else 2.95
        f=(abs(x-px)<radius)&(abs(y-py)<h/2+22)&(abs(y-py)>h/2+1)&(safe>.001)&(edge>px)
        a=x[f]-px
        yy=y[f]
        if not a.size:continue
        jump=np.array([B.desert_z(px+.0001,b)-B.desert_z(px-.0001,b) for b in yy])
        jump/=np.maximum(.14,s((edge[f]-px)*.5))
        z[f]+=jump*(s(.5+.5*a/radius)-(a>=0))*s(safe[f]*6.)*s((edge[f]-x[f])*.5)
    return z

def shoulder(x,y,z,edge,calm):
    """The mantle of the eastern bench, above the silt. Erosion fingers
    widen into fans, exposing irregular bands of shell and hardpan. The
    quarry proper and the headland are left untouched for BLUFF."""
    f=(y>-453)&(y<136)&(edge-x<103)
    m=x[f]
    n=y[f]
    # Horizontal distance down the grade. The lithological height uses the
    # geologic dip from FACTS, not the surface normal.
    shoulder=np.array([B.section(v)[3] for v in n])
    run=(m-shoulder)/(edge[f]-shoulder)
    az=s((n+448)/44)*s((126-n)/92)
    base=az*s((run+.32)/.5)*s((1.-run)/.25)*(1.-.82*calm[f])
    dx=m+.45*field(m,n,3.6,10)
    dy=n+.98*field(m,n,5.1,2)
    # Rills with long, dissimilar profiles. The main channel also receives
    # fines from short branching tributaries, which die toward the toe.
    nw=m*.24+n+field(dx,dy,21,24)*3.2
    valleys=field(dx*.39,nw,9.6,82)
    spine=field(dx*.51,nw,3.8,46)
    crag=field(dx,dy,2.1,24)
    ch=s((.21-abs(valleys-.27+.17*spine))/.24)*(.36+.55*run)
    beds=field(dx,dy,16.5,9)
    drift=field(dx,nw,28.,17)
    scour=s((beds+.43*drift+.26*valleys+.31*spine+.22*crag+.31)*1.65)
    # Irregular hard layers interrupt the older fan, roughly parallel to the
    # bedrock. Their scatter tapers into gentler, newly drifted pale sand.
    datum=z[f]+.068*(m-88)-.064*(n+305)+.27*spine
    lamina=field(m*.22+n*.09,datum*2.9,4.6,19)
    scree=s((.53*scour+.55*lamina+.33*crag+.15*spine-.09)*1.4)
    erode=(.57+1.22*scour)*valleys+(1.12*drift+.58*beds)
    erode+=.38*spine-1.20*ch-.19+.38*scree*crag+.54*scour*lamina
    offset=np.zeros_like(x)
    reg=np.zeros_like(x)
    wash=np.zeros_like(x)
    texture=np.zeros_like(x)
    offset[f]=base*erode
    reg[f]=base*sat(.22*scour+.83*scree-.47*ch+.14*crag)
    wash[f]=base*(.35*ch+.43*lamina+.57*spine+.23*crag)
    texture[f]=base*sat(.48+.53*scour-.31*ch+.33*spine)
    return offset,reg,wash,texture

def spurs(x,y):
    """Ribbed shoulders on the four shared spines. A narrow pale layer
    dips below the resistant top. Rills are nearly parallel near the lip
    and open into broad scoops downslope, exposing the weaker layer."""
    attitude=np.zeros_like(x)
    chalk=np.zeros_like(x)
    dark=np.zeros_like(x)
    for j,(a,b,c,d,w,peak) in enumerate(B.DISTANT_RIDGES):
        L=hypot(c-a,d-b)
        f=((x>min(a,c)-1.8*w)&(x<max(a,c)+1.8*w)&
           (y>min(b,d)-1.8*w)&(y<max(b,d)+1.8*w))
        xx,yy=x[f]-a,y[f]-b
        along=(xx*(c-a)+yy*(d-b))/L
        off=(xx*(b-d)+yy*(c-a))/L
        t=sat(along/L)
        width=w*(.67+.21*np.sin(9*t)+.12*np.sin(32*t))
        u=np.hypot(off,along-L*t)/width
        strength=(.75+.14*np.cos(17*t)+.08*np.sin(37*t)+.05*np.sin(79*t))
        raw=peak*strength*s(1.-u)
        edge=field(xx,yy,179.,3+j)
        rills=field(along+.19*off+31.*edge,off*.36,106.,33+j)
        hollow=s((.45-abs(rills-.1-.27*edge))*2.53)
        curve=u-.145*edge+.092*hollow
        bench=s((.54-curve)*6.8)
        lower=s((.94-curve)*4.12)
        fan=s((1.46-curve)*1.84)
        uplift=peak*strength*(.53*bench+.236*lower+.231*fan)
        furrows=hollow*s(curve/.69)*fan
        tilt=peak*(.108*rills*lower+.073*edge-.19*furrows)
        pale=s(1.-abs(curve-.708)/.225)*(.57+.45*hollow)
        attitude[f]+=uplift+.64*tilt*fan-raw
        chalk[f]+=pale+.58*furrows
        dark[f]+=s(1-abs(curve-.39)/.205)*(1-.54*hollow)
    return attitude,chalk,dark

def hinterland(x,y,z,edge,far,ridge,wrinkle,bed):
    """Long, low tilted benches in the distant dry country. The four
    massifs stay where they are in ridge_z. Shorter chalk gullies cut
    transversely into their flanks. Weathering occurs at construction."""
    from region_desert_drainage import erode
    f=far*s((edge-x-21.)/149.)
    wear=field(.52*x+.19*y,y+43.*wrinkle,99.,84)
    folds=field(.58*x-.29*y,y+34.*bed,67.,24)
    line=s((.44-.85*abs(wear+.13*folds-.28))*2.6)
    mesa=s((bed+.62*wrinkle+.087*wear+.18)*2.2)
    high=s(ridge/13.)
    drift=(5.8*bed+2.4*wrinkle+1.63*folds+8.55*mesa)*(1-.69*high)
    remnant,band,crust=spurs(x,y)
    mass=ridge*(.13*wrinkle+.064*wear+.081*folds)+.83*remnant
    delta=mass+.78*drift-(2.41+5.8*high)*line
    away,tail=erode(x,y,z+delta*f,3,28.,(-5070,-4950,75,1930),.66,.41)
    relief=f*(delta-4.73*away-2.44*tail)
    pale=f*(.36*line+.71*s(away+.42*tail)+.87*band-.63*crust)
    return relief,pale

def southern_bank(x,y,edge):
    """Continue the dry finger valleys along the flood arm below the bluff.
    The station at the toe, the first two metres above it and the high plain
    stay on the survey. Vary the widths of the bare slope between fans.
    """
    bank=np.zeros_like(x)
    gravel=np.zeros_like(x)
    dust=np.zeros_like(x)
    near=(y<-557.)&(edge-x<166.)&(edge-x>2.)
    xx,yy=x[near],y[near]
    survey=np.array([B.section(a) for a in yy])
    top=survey[:,3]
    width=edge[near]-top
    run=sat((xx-top)/width)
    wash=s((-yy-557.)/100.)*s((edge[near]-xx-2.)/15.)
    meander=field(xx,yy,81.,15)
    bend=yy+.29*xx+15.2*field(xx,yy,130.,22)
    bow=field(xx*.48,bend,115.,43)
    flutes=field(xx*.57,bend+.4*xx,42.,29)
    gorge=s(1.18-abs(bow-.26+.34*flutes)*3.21)
    # Oblique younger rills enter the broad hollows and lose definition
    # below them. Keep the average elevation at the old shoulder.
    high=np.tanh(1.23*bow+.35*meander+.46*flutes-.82*gorge+.13)
    delta=run*(1.-run)*(.72*high+.24*flutes)
    bank[near]=survey[:,2]*wash*(s(run-delta)-s(run))
    drifts=wash*s(run/.23)*s((1.-run)/.52)
    gravel[near]=drifts*s(.53-.68*high+.48*meander+.38*flutes)
    dust[near]=drifts*(.31*flutes+.27*meander-.19*gorge)
    return bank,gravel,dust

def tableland(x,y,edge,far):
    """Broad flats with scattered low hard remnants and softer aeolian
    tails. Keep a very shallow shelf near the seats of the pyramids."""
    dst=np.hypot(x+54,y+216)
    mask=s((dst-150.)/209.)*s((edge-x-70.)/86.)
    sizes=field(x+.21*y,y,138.,49)
    lobe=field(x,y,62.,63)
    fine=field(x,y,13.6,24)
    drift=s((sizes+.29*lobe+.11*fine-.06)*2.6)
    wear=s((.4*lobe+.47*field(x+.47*y,y*1.8,31.,21)+.3*fine+.45)*1.25)
    # Across the dry flats, older resistant beds share a strike. Grain
    # thins on the high side and gathers in the sheltered channels.
    axis=y+.31*x+16.3*lobe+21.7*sizes
    trough=field(x*.217,axis,29.,56)
    rake=field(x*.29,axis+.13*x+2.7*fine,15.3,81)
    lines=s(1.2-2.9*abs(trough-.31+rake*.21))
    bank=s((trough+.52*rake+.17)*1.59)
    mesa=(drift*(1.8+wear*1.7)+1.1*lobe+fine*.28)
    mesa+=.98*bank+.68*trough-.84*lines
    # Keep the far forms low. The upper ridges are the four shared spines.
    amp=mask*(.63+.8*far)
    return mesa*amp,(drift*.57+.64*lines)*mask,(.62*wear+.38*bank)*mask

def weather(x,y,z,edge,safe,dune,far):
    from region_desert_drainage import erode
    upland,bright,patina=tableland(x,y,edge,far)
    z+=upland*safe
    draw,outwash=erode(x,y,z,1,4.2,(-920,-790,60,337),.49,.095)
    finger,apron=erode(x,y,z,2,.535,(17,-443,189,-196),.52,.021)
    # No runoff on the two wind slip surfaces. Keep the step down into
    # BLUFF's quarry and the masonry seats on the survey.
    pure=s((np.hypot(x-95,y+163)-65.)/64.)*(1.-dune)
    pit=s((edge-x)/9.)*s((x-25.)/34.)*s((y+437.)/45.)*s((-y-205.)/37.)
    swale=draw*pure
    # The upper courses of the rills are cut into loose slope wash. Limit
    # the incision where a deep channel's sides would have fallen in and
    # put the broken material back on the shoulder below each pinch.
    flow=np.zeros_like(x)
    fan=np.zeros_like(x)
    use=pit>0
    xx,yy=x[use],y[use]
    lip=field(xx,yy,7.71,39)
    shale=field(xx+.4*yy,yy,2.43,12)
    floor=finger[use]
    banks=apron[use]
    cut=.87+.48*lip+.16*shale
    flow[use]=(.59*np.tanh(floor*1.27)+.55*np.tanh(banks))*cut
    fan[use]=s((.75*banks+.33*floor-.08)*2.1)*s((.54+.64*shale+.39*lip)*1.5)
    rill=pit*flow
    lag=pit*fan
    z+=safe*(-.91*swale-.32*outwash*pure-.92*rill+.104*lag)
    pale=s(.69*swale+.94*rill)+.11*bright
    reg=s((.81*patina+.24*bright+.32*outwash*pure)*1.14)
    return pale,np.maximum(reg,.68*lag),lag


def varnish(x,y,broad,grain,grit,wind,far,wrinkle,bed):
    """Exposed desert pavement. Grit catches in isolated patches of
    deflation hollow. Thin sand streamers cut into the margins, leaving
    dark rakes and bleached lines like the terrace in the plateau plates."""
    pockets=spots(x+4.75*broad+2.5*grain,y+3.77*grain+4.68*wind,REG)
    pressure=pockets+.125*grain+.11*wind+.17*grit
    stain=field(x*.89+.39*y, .31*y+grain, 2.13, 44)
    scar=noise(x+.41*y, y+grain, .94, 72)
    chert=s((pressure+.16*stain+.078*scar-.086)*1.29)
    chert=np.maximum(chert,s((broad+.34*grain+.35*wrinkle-.55)*1.9)*.81)
    chert=chert*(1.-far)+far*s((wrinkle+.43*bed+.21*grain+.46)*.95)
    dust=s((pockets+.13*grain+.15*wind)*1.85)*s((stain+.21*scar+.28)*1.14)
    return chert*(1-.78*dust),dust

def geology(x,y):
    """Return elevation and point data. Soil contains reg, wind ribs and
    traffic. The next nine channels are RGB bed colour, scour/scree/range,
    and signed route offset, branch spacing and surviving abrasion."""
    z=np.array([B.desert_z(float(a),float(b)) for a,b in zip(x,y)])
    edge=np.array([B.seam_x(b) for b in y])
    safe=pads(x,y,edge)
    z=soften_pads(x,y,z,edge)
    far=s((np.hypot(x+130,y+218)-400.)/1330.)
    ridge=np.maximum(0.,z)*s((-x-830.)/300.)
    wrinkle=field(x,y,151.,3)
    bed=field(x,y,481.,56)
    relief,loess=hinterland(x,y,z,edge,far,ridge,wrinkle,bed)
    bank,riverstone,fluting=southern_bank(x,y,edge)
    z+=(relief+bank)*safe
    # Interrupted veneers of coarser gravel and chert on the hard flats.
    broad=field(x,y,43,9)
    grain=field(x,y,9,27)
    grit=field(x,y,3.4,12)
    wind=field(x+.29*y,y*2.6,18,77)
    chert,dust=varnish(x,y,broad,grain,grit,wind,far,wrinkle,bed)
    chert=np.maximum(chert,riverstone)
    ripples=spots(x+grain,y+1.1*grain,RIBS)
    flutes,polished,texture=saddle(x,y)
    ripples=np.maximum(ripples,texture*.93)
    ripples*=1.-spots(x+.7*grit,y+grit,GAPS)
    d,dune,polish=crescents(x,y)
    polish+=polished
    ch,chalk=washes(x,y,edge)
    tracks,traces=paths(x,y)
    # Keep the travellers, their morning shadows and the bird's field clear.
    calm=spots(x,y,[(158,-167,31,22,-36),(153,-132,25,22,0),
                     (91,-245,58,42,-45),(125,-148,37,27,0)])
    breach=spots(x+1.1*grain,y+3.4*wind,[(69,-220,30,19,-46),(61,-204,21,15,-7)])
    calm=np.maximum(calm,breach)
    erosion,pavement,reveal,raked=shoulder(x,y,z,edge,calm)
    chert=np.maximum(chert,pavement)
    debris=skirts(x,y,grain,wind)
    chert=np.maximum(chert,debris*.82)
    knobs,shell,rim=hard_ground(x,y,dune,tracks,calm)
    # Angular gravel collects at old footings and in patches of wind scour.
    ledge=np.maximum(abs(x-B.P1[0]),abs(y-B.P1[1]))-B.P1_BASE*.5
    margin=s((5.7-ledge+2.7*wind+1.8*grain)/4.1)
    for px,py,_,w,h,_ in (B.STEP,B.RUBBLE,*B.TWINS,B.SHRINE,*B.MASTABAS):
        wall=np.maximum(abs(x-px)-w*.5,abs(y-py)-h*.5)
        margin=np.maximum(margin,s((4.-wall+1.3*wind+grain)/3.))
    scour=spots(x+.23*grain,y+.57*grit,
               [(a+1,b,w+1.8,h+1.6,-80+j*17) for j,(a,b,w,h) in enumerate(POCKETS[:SCOUR_COUNT])])
    margin=sat(margin*(.73+.27*grain+.19*grit)+.8*scour)
    chert=np.maximum(chert,margin*.45)
    chert*=1.-.94*calm
    chert*=1.-.94*dune
    chert*=1.-.77*tracks
    chert=np.maximum(chert,shell)
    apron=s((x+160)/300.)*s((y+398)/72.)*s((66-y)/90.)
    small=(.38*broad+.184*wind+.10*grain+.035*grit)*(.88-.57*dune)
    small+=.26*chert*(.75+.33*grit+.21*wind)+.085*dust
    # Land rises in low drifts between the dry channels that rake the edge.
    small+=erosion-1.68*ch*(1.-.87*calm)-.057*tracks+.31*debris+knobs+flutes
    z+=safe*(d+small*(1.-far))
    incision,reg,alluvium=weather(x,y,z,edge,safe,dune,far)
    chert=np.maximum(chert,.88*reg)
    # Reflectances are linear. The low floodplain contact carries a darker band.
    toe=1.-s((edge-x)/np.maximum(1.35,6.25+3.58*wind+1.86*grain+1.46*grit))
    hi=s(.44+.33*broad+.13*grain+.26*wind+.21*wrinkle)
    # Alternating chalk-rich and rustier dune sand. Exposure to wind
    # pales a crest, iron concentrates downwind and in rills.
    oxide=s(.39+.64*field(x,y,33.,71)+.24*grit)
    c=np.column_stack((.44+.104*hi+.009*oxide,.281+.106*hi-.028*oxide,
                       .142+.086*hi-.035*oxide))
    lith=np.column_stack((.331+.072*hi,.244+.061*hi,.162+.047*hi))
    c=c+(lith-c)*chert[:,None]
    # The distant flats are scoured to a more uniform veneer than the
    # exposed stones on the shelf. Keep the azimuthal relief readable.
    clear=s((np.hypot(x+130,y+218)-357.)/660.)
    c+=(np.array((.445,.327,.216))-c)*(.685*clear[:,None])
    c+=(.192*loess+.157*incision+dune*.026+chalk*.096+.08*breach+.069*dust*(1.-calm))[:,None]*np.array((1.,.98,.84))
    c*=1+polish[:,None]-.17*alluvium[:,None]-.19*debris[:,None]+.124*rim[:,None]
    c*=1.+(fluting-.14*riverstone)[:,None]
    c*=1.+((.082*grain+.044*grit)*(1.-.51*dune-.66*clear)+.053*bed+.18*reveal-.084*margin)[:,None]
    # Darker silt where the sandy apron meets the low ground. Trace
    # the actual cut, with little wind-turned spits of sand on its margin.
    silt=np.array((.17,.121,.072))*(1.+.16*grit+.103*grain)[:,None]
    # Darkest right by the silt. A weak transition at the last station
    # keeps grazing sun on the lip from drawing a bright contour line.
    silt*=1.-.166*(1.-s((edge-x)/.74))[:,None]
    c+=(silt-c)*toe[:,None]
    relief=np.column_stack((scour+margin*.55,sat(.84*raked+.91*margin+.28*chert+.62*alluvium),s((np.hypot(x+130.,y+218.)-274.)/613.)))
    return np.maximum(-27.54,z),np.column_stack((chert,ripples*(1.-.89*tracks),tracks)),np.column_stack((c,relief,traces))

def windshadows(x,y,z,soil,color,sites):
    """Below a dropped block the flow bends around its flanks, removing
    fines near the foot and laying a little spit of pale sand to leeward."""
    near=(x>49.)&(x<138.)&(y>-141.)&(y<-67.)
    a=x[near]; b=y[near]
    wind_x,wind_y,_=B.WIND
    speed=hypot(wind_x,wind_y)
    rim=np.zeros_like(a)
    lee=np.zeros_like(a)
    for u,v,scale,bury in sites:
        f=(abs(a-u)<5.*scale)&(abs(b-v)<5.*scale)
        # Along the lee. Slight differences in alignment are the result
        # of older winds and the orientation of each block.
        run=((a[f]-u)*wind_x+(b[f]-v)*wind_y)/(speed*scale)
        cross=((a[f]-u)*wind_y-(b[f]-v)*wind_x)/(speed*scale)
        cross+=.13*run*sin(11.*scale+u)
        weight=(1.+1.34*bury)*scale
        hollow=np.exp(-((np.hypot(.85*run+.22,cross)-.58)/.38)**2)
        rim[f]+=weight*hollow*(1.-s((run+.22)/1.35))
        tail=np.exp(-((run-.68)/2.22)**2-(cross/(.31+.34*s(1.-run*.35)))**2)
        lee[f]+=weight*tail*s((run+.27)/.97)
    # Keep the course bed and the step independent of fragment dressing.
    foot=np.maximum(abs(a-B.P1[0]),abs(b-B.P1[1]))-B.P1_BASE*.5
    keep=s((foot-.11)/.59)
    keep*=s((B.STEP[0]-.5*B.STEP[3]-a-1.)/3.)
    rim=sat(rim)*keep
    lee=sat(lee)*keep
    z[near]+=.093*lee-.072*rim
    color[near,:3]*=1.+(.286*lee-.271*rim)[:,None]
    color[near,3]=np.minimum(1.45,color[near,3]+.64*rim)
    color[near,4]*=(1.-.51*lee)
    soil[near,0]=sat(soil[near,0]-.53*lee+.21*rim)

def sweep(prints=None,sites=None):
    (x,y),faces,shore,pressed=grid(prints)
    z,soil,colors=geology(x,y)
    if sites:windshadows(x,y,z,soil,colors,sites)
    contacts=np.zeros((len(z),3),dtype=np.float32)
    for i,(height,albedo,strike) in pressed.items():
        z[i]+=height
        colors[i,:3]*=albedo
        if strike:contacts[i]=strike
    colors=np.column_stack((colors,contacts))
    z[shore]=np.array([B.seam_z(k) for k in B.SEAM_YS])
    v=np.column_stack((x,y,z))
    buried=v[shore].copy()
    buried[:,2]-=2.1
    n=len(v)
    for i,(a,b) in enumerate(zip(shore,shore[1:])):
        faces.append((b,a,n+i,n+i+1))
    return (np.vstack((v,buried)),faces,np.vstack((soil,soil[shore])),np.vstack((colors,colors[shore])))
