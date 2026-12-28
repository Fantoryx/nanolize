"""Details of the serviceable locking hardware. All sizes are mm."""
from random import Random
from math import cos,sin,pi
from mathutils import Vector
from region_red_geo import X,Y,Z,F,S,rect,roundrect,circle

def split(g):
    """Flaps of the thin backing plate left inside the puncture.
    Radial coordinates measured on the axis of the long scoring mark.
    Closed folded sheet, black inside with a line of steel along the tear."""
    def p(d,q,t):
        return (d,-49+.824*q+.567*t,49+.567*q-.824*t)
    # Unequal deflections leave an aperture through to the burnt back.
    for side,stock in [(-1,[(-5,-1.8,154.5),(-3.14,-.92,155.73),
                           (-2.71,-1.14,156.43),(-1.04,-1.81,155.33),
                           (.35,-1.69,155.45),(2.9,-.84,156.18),(3.3,-1.86,154.7)]),
                       (1,[(-3.68,1.33,154.6),(-2.59,1.39,155.83),
                           (-1.12,.7,156.78),(-.47,1.77,156.05),
                           (2.01,1.26,155.65),(2.4,1.45,156.27),
                           (2.83,.65,156.81),(4.49,.85,156.53),(5.67,.37,154.72)])]:
        prev=None
        for i,(t,q,d) in enumerate(stock):
            # The root of the fold disappears under the unbroken plate.
            strip=[p(153.14,4.15*side,t),p(d-.75,2.54*side,t),
                   p(d,q,t),p(d-.24,q-.07*side,t),p(d-1.11,2.59*side,t),
                   p(152.82,4.1*side,t)]
            loop=[g.vert(pt) for pt in strip]
            if not prev:
                g.face(loop if side<0 else loop[::-1],'soot')
            else:
                for j,v in enumerate(loop):
                    ids=(prev[j-1],prev[j],v,loop[j-1])
                    m='steel' if j==3 and i in (2,4,6) else 'recess' if j==2 else 'soot'
                    g.face(ids if side>0 else ids[::-1],m)
            prev=loop
        g.face(prev[::-1] if side<0 else prev,'soot')

def grease(g,y,z,x,r,s):
    """Dirt pressed out at the thrust face. The joint on the replacement
    side has relatively little of the old graphite grease on it."""
    rng=Random(23868+s+int(z))
    runs=((-3.41,-2.36,.43),(-2.15,-.51,.77),(-.36,.1,.3),(.86,1.78,.3)) if s<0 else (
          (-2.96,-2.12,.34),(-1.14,-.54,.43),(.51,1.22,.26))
    for a,b,size in runs:
        path=[]
        n=max(7,int((b-a)*10.4))
        for i in range(n+1):
            k=i/n
            t=a+(b-a)*k
            rr=r+rng.uniform(-.26,-.044)
            v=rr*cos(t)
            h=rr*sin(t)
            x1=x+rng.uniform(-.08,.12)
            path.append((x1,y+v,z+h))
            if not i or i==n:continue
            # Abraded paint, dust and oil caught on the outer edge.
            for j in range(2 if s<0 else 1):
                r1=rr+rng.uniform(.01,.49)*size
                t1=t+rng.uniform(-.065,.064)
                c=(x-.18,y+r1*cos(t1),z+r1*sin(t1))
                m=rng.choice(('oil','oil','soot','soot','copper'))
                q=max(r1-r+.153,rng.uniform(.21,.84)*size)
                g.lathe(c,X,[(-.72,q*.88),(.24,q),(.23+q*.84,.43*q)],m,
                        6,rng.uniform(0,pi))
        g.wire(path,.51*size,'oil',7)


def stake(g,y,z,depth,r,clock,material='steel'):
    """Pressed radial marks in the faces of the high-tensile hexes."""
    x=depth+r*.862
    for i in range(3):
        a=clock+i*2*pi/3
        ray=Vector((0,cos(a),sin(a)))
        p=Vector((x,y,z))
        g.rod(p+ray*(r*.31),p+ray*(r*.594),.042*r,material,8)


def dog(g,s,y):
    # The link is retained by a small button head on a stepped pin. A
    # flattened steel clip locates it at one end of the slot. The left
    # clip is newer and still bright at the bend.
    u=98*s
    g.cyl((174.78,u,47),X,2.75,0,.91,'recess',.18,18,hole=1.57)
    g.cyl((175.4,u,47),X,1.66,0,1.13,'zinc',.33,18)
    g.cyl((176.46,u,47),X,.893,0,.093,'gun',.025,12)
    g.cyl((176.5,u,47),X,.64,0,.132,'steel',.031,12)
    # Split spring clip gripping the pin below its head, pinched at install.
    path=[]
    for i in range(21):
        a=(-.34+i*.083)*pi
        path.append((175.76+.10*cos(2*a),u+2.07*cos(a)*s,47+2.07*sin(a)))
    g.wire(path,.345,'copper' if s<0 else 'zinc',7)
    # A steel land on the link, burnished where a spanner has slipped.
    seam=[(s*101.8,50.9),(s*113.4,43.85),(s*116.4,43.21)]
    g.wire([(174.94,u,v) for u,v in seam],.17,'bright',7)
    stake(g,y,38,175,6.2,.19+s*.72,'zinc' if s>0 else 'steel')
    # Oily crescent of the thrust washer, just visible under the hex.
    g.cyl((174.76,y,38),X,8.17,0,.76,'oil',.21,32,hole=6.29)
    grease(g,y,38,175.05,8.17,s)
    grease(g,98*s,47,175.3,2.75,s)
    # A ground flat along one side of the pin head.
    if s<0:
        g.wire([(180.33,y-3.16,38.4),(180.39,y-3.18,37.71),
                (180.33,y-2.97,36.84)],.16,'lip',6)


def gland(g,y,s):
    # A short polished shaft visible between the oil scraper and lower stop.
    # The varnished oil band is left beyond the regular stroke.
    base=(153,y,0)
    g.lathe(base,Z,[(-22.,5.96),(-21.62,6.28),(-17.,6.28),(-15.9,6.29,0,'recess'),
                    (-14.6,6.29),(-13.9,6.31,0,'steel'),(-13.6,6.31,0,'oil'),
                    (-13.55,6.29),(10.9,6.29),(11.04,6.34,0,'steel'),
                    (11.41,6.36,0,'oil'),(12.8,6.34,0,'recess'),(13.23,6.32,0,'oil'),
                    (15.,6.27,0,'steel'),(88.,6.27,0,'steel')],'drawn',32)
    # Split collar on the stop and two flats for the adjustment wrench.
    g.cyl((153,y,-19.2),Z,8.04,0,1.82,'steel',.24,12,.1+s*.42,hole=6.36)
    g.cyl((153,y,-17.5),Z,7.28,0,.76,'black',.12,20,hole=6.29)
    g.cyl((153,y,13.64),Z,7.,0,.64,'gun',.16,22,hole=6.26)
    if s<0:
        # Seep from the old wiper, wetted only on one flank.
        g.wire([(159.0,y-1.87,13.97),(159.37,y-.32,13.47),(159.28,y+.43,12.84),
                (159.23,y+.81,11.09),(159.36,y+.67,10.12)],.27,'oil',7)


def sill(g):
    """Retain the bumper strip with a screw at each end and an overlap.
    A bent section extends from the damaged side of the eye to the slot."""
    for s in (-1,1):
        y=s*122
        g.cyl((154.23,y,-46.23),X,3.36,0,.83,'black',.17,18)
        g.cyl((154.87,y,-46.23),X,2.84,0,.66,'recess',.25,19)
        g.cyl((155.29,y,-46.23),X,2.31,0,1.04,'zinc' if s>0 else 'steel',.29,19)
        a=.51 if s<0 else -.84
        g.rod((156.28,y-1.83*cos(a),-46.23-1.83*sin(a)),
              (156.28,y+1.83*cos(a),-46.23+1.83*sin(a)),.31,'black',7)
    p=[(-112,-45),(-109,-45.1),(-55,-45.06),(-43.4,-45.13),(-40.1,-45.24),
       (-38.5,-45.6),(-36,-45.52),(-33,-45.14),(-29,-45.06),(65,-45.1)]
    g.wire([(155.1,u,v) for u,v in p],.56,'steel',9)
    g.wire([(155.1,65.57,-45.12),(155.32,74,-44.84),(155.05,112,-45.05)],.57,'recess',9)
    g.plate(F,rect(65.5,-45.07,6.2,3.17,.54),155,155.9,'steel',.26)
    g.plate(F,rect(65.5,-45.07,2.6,1.54,.23),155.77,156.05,'gun',.095)
