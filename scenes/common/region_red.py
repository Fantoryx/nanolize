"""RED | 09. Shop-made components in millimetres, +X forward, +Y own left.
To change the wear, see region_red_finish, the panel and turning tools are
in region_red_geo. The clock, all hard points and the pitch live in base.
"""
import math, random
from math import pi, sin, cos, radians
from mathutils import Vector as V
import base as B
import region_red_damage as D
import region_red_service as service
from region_red_stencil import digits, label
from region_red_geo import (Unit, empty, X,Y,Z,F,S,T, rect, roundrect,
                            offset, circle, mirror, ccw, orient)
from region_red_finish import materials

SEED=94209
SLOTS=8
PLENUM_SPLINES=19
CONTOURS=5
LATCH_TURNS=7
TOOTH_COUNT=6
GRID=(7,3)
EYE_SPACING=109
PIVOT=V(B.HEAD_PIVOT)*1000
AXLE=(V(B.HEAD[B.RED])-V(B.NECK[B.RED]))*1000+PIVOT
DEPTH,WIDTH,HEIGHT=(v*500 for v in B.HEAD_SIZE[B.RED])

def pin(g,p,n,r=4,m='steel',slot=True):
    """Flanged retaining pin. Recessed six-flat drive and oil at the base.
    Turn the socket relative to the washer. Hex bolts get a stamped shoulder.
    """
    p=V(p)
    angle=randoms.uniform(0.,pi)
    # Use fewer lathe points for the small side and turret sockets.
    small=r<=2.76 and g.name not in ('RED_Face_Brow','RED_Face_Mandible')
    ns=12 if small else 20
    g.cyl(p,n,r*1.29,-.5,r*.12+.48,'black',.22,ns)
    g.lathe(p,n,[(0,1.12*r,.31),(.11*r,1.19*r,.48),(.18*r,1.12*r,.47),
                 (.19*r,.96*r,.64),(.15*r,.78*r)],m,ns)
    if slot:
        u,v,w=orient(n)
        # Rolled edge and the tiny turned line around the socket.
        # Use concentric rings, sampling each flat at four points.
        prof=[(.1,.86),(.23,.964),(.35,.96),(.48,.84),(.54,.77),(.54,.65),
              (.53,.63),(.545,.60),(.545,.55),(.49,.495),(.18,.485)]
        prev=None
        for i,(z,radius) in enumerate(prof):
            pts=[]
            for k in range(0,24,2 if small else 1):
                a=angle+k*pi/12
                profile=radius if i<8 else radius*cos(pi/6)/cos((k%4-2)*pi/12)
                pt=p+w*z*r+(u*cos(a)+v*sin(a))*profile*r
                pts.append(g.vert(pt,.85 if i in (2,3,8) else 0))
            if prev:g.join(prev,pts,m if i<10 else 'gun',smooth=i in (1,2,3,4))
            else:g.face(pts[::-1],m)
            prev=pts
        g.face(pts,'black')
    else:
        g.cyl(p,n,r,r*.17,r*.68,m,r*.132,6,angle)
        g.cyl(p,n,r*.68,r*.84,r*.025,m,.012*r,18)

# Shop section of each half of the head case, from the undercut back out
# toward the dust seal. (height, inset, enamel exposure, surface).
PANS=(
    ((44,5.1,0),(44.4,3.32,.51),(45.7,1.75,.92),(48,.36,.49),
     (50,0,.09),(54,0,0),(58,0,0),(63,0,0),(68,0,0),(71,0,.12),
     (74,.25,.45),(76,1.21,.89),(77.44,3.47,.48),(78,5.6,0)),
    ((82,5.2,0),(82.36,3.9,.56),(83.35,2.91,.81),(85,2.44,.55),
     (89,2.65,.12),(91,3.24,.03),(95,5.5,.04),(98,7.25,.14),
     (101,9.14,.29),(103.5,11.3,.61),(105.3,13.67,.74),(106,16.2,0))
)

def radius(path,spans,setback):
    """Roll each change of heading as well as the turn of the lip."""
    pts=[V(p) for p in path]
    for i,b in enumerate(pts):
        a,c=pts[i-1],pts[(i+1)%len(pts)]
        axis=(b-a).normalized()
        p,q,r=a+setback*axis,b-setback*axis,b+setback*(c-b).normalized()
        for n in range(spans[i]):yield p.lerp(q,n/spans[i])
        for n in range(5):
            t=n/5.
            yield q.lerp(b,t).lerp(b.lerp(r,t),t)

def die(g,shell,block):
    """Pressed, rolled return around the top and bottom of the case.
    Pick up the casting at one corner. Keep most of the field still.
    The bead sits in a different plane from the visible enamel skin.
    """
    poly=ccw(shell)
    spans=[math.ceil(math.dist(poly[i-1],p)/3.95) for i,p in enumerate(poly)]
    last=None
    for j,(z,inset,edge) in enumerate(PANS[block]):
        path=offset(poly,inset)
        ring=[]
        for u0,v0 in radius(path,spans,2.92):
            x,y=-v0,u0
            k=D.spot(x,y,117,-144,29,27)*D.bell((z-66)*.054)
            bruise=D.spot(x,y,111,148,24,32)*D.bell((z-92)*.058)
            scuff=D.spot(x,y,-69,168,19,12)*D.bell((z-56)*.082)
            score=D.spot(x,y,-83,-164,23,13)*D.bell((z-50)*.094)
            shift=k*3.9+bruise*2.1+scuff*1.3+score*2.9
            hot=max(.95*k,bruise*.94,.73*scuff,score*.86)
            # A pair of shallow rubs back to steel on one arris.
            if y>0:
                h=z-.23*(x+71)
                hot=max(hot,1.15*D.spot(x,h,-58,55,24,2.2),
                          .82*D.spot(x,h,-74,61,22,1.84))
            else:
                h=z-.38*(x-92)
                hot=max(hot,1.17*D.spot(x,h,96,51,26,2.92),
                           .88*D.spot(x,h,107,57,22,2.44))
            point=(x*(1-shift/192),y*(1-shift/192),z)
            # Leave a long, quieter run along the top-front edge.
            level=edge*(.38+.66*D.bell((abs(y)-129.)/65.)+.21*D.bell((x+62.)/38))
            idx=g.vert(point,level,hot)
            film=.51*D.bell((z-80)/7.4)+.53*D.bell((z-46)/4.1)
            film+=.55*D.spot(x,z,-71,72,28,12)
            g.custom[idx]=(0,film,-50.)
            ring.append(idx)
        if last:
            g.join(last,ring,'case',smooth=True)
        else:g.face(ring[::-1],'case')
        last=ring
    g.face(ring,'case')

def seat(g,belly):
    # The moving casting straddles the pitch shaft. Machine a pocket across
    # the whole sweep of the drum and the two hex caps, including head roll.
    # An extra 28 mm aft clears the fork at full extension (S4 and S5).
    hole=rect(0,38,136,116,11)
    g.plate(T,belly,-46,69,'gun',3.1,[hole],side='black')
    g.plate(T,offset(hole,-1.6),5,65,'black',1.5)
    # Retaining ring around the output socket. The joint behind its leather
    # boot allows the small lateral displacement as 09 fixes his gaze.
    axis=(-24,0,0)
    g.cyl(axis,-Z,24,-8,8,'steel',1.,36,hole=13)
    g.cyl(axis,-Z,19,-2,6,'gun',.65,34,hole=12)
    g.cyl(axis,-Z,15,3,3,'silk',.75,32,hole=10.8)
    g.cyl(axis,-Z,12.2,4.5,2.2,'steel',.33,30,hole=10.55)
    # Lapped reinforcement around the forward rebate. Leave the sides clear
    # for the eye studs. A black rubber wiper stops dust entering the cavity.
    g.plate(T,rect(0,-34,136,20,5),-49,-44,'black',.96)
    g.plate(T,rect(0,-34,126,15,5),-50,-48,'steel',.69)
    for s in (-1,1):
        pin(g,(34,s*53,-49.85),-Z,3.1,'gun')
    g.plate(T,rect(0,109,140,15,5),-49,-45,'silk',.66)
    g.plate(T,rect(0,109,124,10,4),-50,-48,'dark',.69)

def spindle(mat,neck,h):
    # The short drive pin comes from the middle of the servo drum. Its
    # top is captive inside the socket, including roll and the final gaze.
    a=empty('Turret_Stub',neck,AXLE)
    b=empty('Turret_Socket',h,(-24,0,4))
    link=Unit('Turret_Output',a)
    link.lathe((0,0,0),Z,[(29.5,10),(34,10,.28),(36,9.3,.64),
               (36,7.4,0,'black'),(57,7.4,0,'bright'),(59,5,.19)],'steel',28)
    link.cyl((0,0,0),Z,7.98,38,1.9,'oil',.35,26)
    B.strut(link.spawn(mat),a,b)

def casting(g):
    # 3 deep-drawn pans sandwich a dark strip of glazing rubber.
    belly=[(-155,-76),(-119,-129),(98,-129),(144,-89),(144,107),
           (111,127),(-111,127),(-155,85)]
    seat(g,belly)
    shell=[(-WIDTH,-76),(-114,-DEPTH),(108,-DEPTH),(WIDTH,-93),
           (WIDTH,115),(125,139),(-125,139),(-WIDTH,109)]
    die(g,shell,0)
    g.plate(T,offset(shell,3),77,83,'silk',1.2)
    die(g,shell,1)
    k=len(g.v)
    g.plate(T,sample_edges(offset(shell,16.3),5.2),105.5,112,'dark',1.63)
    for j in range(k,len(g.v)):
        x,y,z=(v*1000 for v in g.v[j])
        hit=max(D.spot(x,y,132,-79,14,15),D.spot(x,y,131,71,13,9),
                D.spot(x,y,-93,151,24,12),D.spot(x,y,-52,-151,19,9))
        g.lip[j]*=.41+.37*hit+.13*D.bell((y+8.)/17)
        g.attr[j]=hit*(.55+.33*D.bell((z-106.3)/.94))
    # Canted bottom edges, kept back of the chin, with room for the C-clevis.
    cheek=[(84,-84),(115,-62),(150,-18),(146,26),(108,25),(85,-22)]
    for s in (-1,1):
        g.plate(F,mirror(cheek,s),-89,72,'gun',4)
        g.plate(S,[(-131,-20),(-92,-63),(6,-82),(43,-53),(65,8),(53,34),(-110,34),(-131,22)],
                *(-s*143,-s*161),'dark',3)
    g.plate(F,rect(0,21,270,151,16),94,119,'black',4)
    g.plate(F,rect(0,42,276,122,19),87,121,'gun',4)
    g.plate(F,rect(0,5,241,95,12),111,126,'black',3)

def crown(g):
    base_panel=rect(0,1,217,246,32)
    panel=list(radius(base_panel,[math.ceil(math.dist(p,base_panel[k-1])/3.85)
                                  for k,p in enumerate(base_panel)],2.8))
    # Keep a little red clear of the vent and the numbers. Radius on the
    # four outer shoulders wears by catching on the ground in a fall.
    hole=[(-86,12),(86,12),(89,18),(87,52),(55,96),(-55,96),(-87,52),(-89,18)]
    g.plate(T,base_panel,108,115,'silk',1)
    bores=[circle(py*s,-px,5.7,24) for px,py in ((96,77),(-99,67)) for s in (-1,1)]
    start=len(g.v)
    g.press(T,panel,114,HEIGHT,'lid',2.1,[hole,*bores],D.top_form,D.top,
            [(-110,110,-125,125,2.34),(-52,52,-74,-10,1.13)],
            digits(0,-39,61)+label('FC TRENS',0,109,5.5)+
            [rect(-26,109,1.1,12),rect(21,109,2,4.21),rect(27,109,3.4,4)],
            SEED+23,D.LID_CUTS)
    for j in range(start,len(g.v)):
        x,u,z=(v*1000 for v in g.v[j])
        if x<99:continue
        early=D.spot(u,x,-62,122,9,8)
        late=D.spot(u,x,52,122,21,7)
        # Scraped front corner of the stamping curls over on itself.
        z-=early*2.04*D.bell((z-130)/6.3)
        x-=early*(1.14+.56*D.bell((z-126)*.81))+late*.68
        g.v[j]=(x*.001,u*.001,z*.001)
        rough,dust,ink=g.custom[j]
        rasp=early*D.bell((z-125)/4.1)+.88*late*D.bell((z-121.3+.18*(u-53))/1.55)
        g.custom[j]=(max(rough,1.21*rasp),dust+.41*early+.36*late,ink)
        g.attr[j]=max(g.attr[j],.59*rasp)
        g.lip[j]*=.57+.36*D.bell((u+63)/14.)+.23*D.bell((u-75)/19.)
    vent(g,hole)
    for s in (-1,1):
        for px,py in ((96,77),(-99,67)):
            g.cyl((px,s*py,116),Z,5.63,-1,10.9,'black',.4)
            pin(g,(px,s*py,126.9),Z,3.9,'gun')
    release(g)

def vent(g,hole):
    g.plate(T,offset(hole,.6),115,117,'black',.8)
    # Shallow crown to the grillage. The formed lips push a soft reflected
    # line back at the lens. Vanes inside pitch down into the plenum.
    vents=[]
    for i in range(SLOTS):
        y=20+i*9.73
        width=min(159,154-1.47*(y-49))
        path=roundrect(0,y,width,6.75,3.19,5)
        # Split the two long sides, keeping the short end radii intact.
        with_mid=[]
        for j,(u,v) in enumerate(path):
            if abs(path[j-1][0]-u)>27:
                u0=path[j-1][0]
                with_mid.extend((u0+(u-u0)*k/20,v) for k in range(1,20))
            with_mid.append((u,v))
        vents.append(with_mid)
        for k in (-1,1):
            g.box((-y+k*2.6,0,118.3),(1.25,width-2,2.8),'gun',.25)
    for i in range(PLENUM_SPLINES):
        u=(i-(PLENUM_SPLINES-1)*.5)*7.9
        g.rod((-16,u,120.9),(-min(94,127-abs(u)*.94),u,120.42),.39,'steel',8)
    start=len(g.v)
    # Return lips on the shadow side of each slot. They catch a fine line
    # of sky and stop the openings reading as black paint in the bow.
    for i in range(SLOTS):
        y=20+i*9.73
        width=min(159,154-1.47*(y-49))-5.6
        g.plate(T,sample_edges(rect(0,y+2.9,width,1.22,.49),6.5),
                123.72,125.44,'gun',.24,side='black')
    face=len(g.v)
    g.plate(T,sample_edges(offset(hole,2.6),10),119,128.94,'vent',.87,vents,side='black')
    for j in range(start,len(g.v)):
        x,u,z=[k*1000 for k in g.v[j]]
        v=-x
        # One blocked fin turned this lower corner darker.
        hot=1.47*D.spot(u,v,48,25,33,6.4)+.38*D.spot(u,v,-31,81,36,16)
        g.attr[j]=hot
        if j>=face:
            # The leading side of each aperture rolls down into the duct.
            # The other lip catches a broken line, except across a dent.
            phase=sin(2*pi*(v-20)/9.73)
            g.lip[j]*=(.68+.29*phase+.15*sin(u*.161+v*.05))
            z-=D.clamp((z-125)/3)*(.27+.26*phase)
            z-=.43*D.spot(u,v,-34,43,20,5)
        v+=1.65*(1-(u/83)**2)-.44*hot
        z-=1.36*(u/83)**2+.63*hot
        g.v[j]=(-v*.001,u*.001,z*.001)

def release(g):
    # Stamped release latch, back set under a working finger recess.
    boss=[(-38,-81),(-34,-76),(34,-76),(38,-81),(38,-104),(19,-123),(-19,-123),(-38,-104)]
    opening=roundrect(0,-89,33,12,4.4)
    g.plate(T,offset(ccw(boss),-.85),129.4,131.13,'silk',.34)
    g.plate(T,offset(ccw(boss),-1.23),131.13,132,'steel',.35)
    g.press(T,boss,131.8,136.7,'release',.94,[opening],D.flat,D.release,
            [(-38,38,-124,-76,1.55)],label('LATCH',0,-104,5.36),
            SEED+417,D.KEY_CUTS)
    g.plate(T,opening,131.7,132.2,'black',.18)
    # Return spindle seen through ends of the aperture, cut steel knurl.
    g.rod((89,-17,133.15),(89,17,133.15),.91,'steel')
    g.plate(T,rect(0,-89,25,7.2,1.7),132.15,136.39,'steel',.71)
    g.plate(T,rect(0,-89,20,4.5,1.45),136.35,136.7,'gun',.16)
    for k in range(-5,6):
        g.plate(T,rect(k*1.56,-89,.63,3.44,.24),136.6,137.11,'zinc',.19)
    for s in (-1,1):
        pin(g,(89,29*s,136.7),Z,2.3,'steel')
    tongue=[(-20,-122),(20,-122),(15,-130),(-15,-130)]
    g.plate(T,tongue,123.85,135.2,'dark',.85)
    g.plate(F,rect(0,128.4,23,4.1,1),129.8,130.42,'steel',.19)

def brow(g):
    # Raised ridge and a low central peak cast a long shadow between the slits.
    edge=[(-118,18),(-104,19),(-89,19),(-48,15),(-6,5),(6,5),(48,15),
         (89,19),(113,18),(121,22),(121,81),(116,91),(56,91),(46,98),
         (-46,98),(-56,91),(-116,91),(-121,81),(-121,23)]
    # The troughed rim of the punched plate has a small broken tooth where
    # the gouge exits. Stay shy of the gasket and expose the steel below.
    edge=[(x*.908,y) for x,y in edge]
    casting_edge=offset(ccw(edge),-5)
    g.plate(F,casting_edge,113,142.28,'black',1.5)
    # Slot for the upper return of the two shutter blades, 2.1 mm wide.
    g.plate(F,casting_edge,144.4,148,'black',1.1)
    g.plate(F,rect(0,59,220,68,6),142,145,'black',.49)
    g.plate(F,offset(ccw(edge),-2),147,153,'steel',1.2)
    holes=[circle(s*87,72,5,32) for s in (-1,1)]
    # An old puncture with two folded flanks. The bottom of the slot
    # exposes carbon on the backing, never an opening into empty space.
    tear=[(-3.05,-3.4),(-1.6,-5.1),(.12,-6.4),(1.15,-4.3),(2.63,-2.7),
          (2.45,.06),(3.09,2.4),(2.1,5.5),(-.46,7.6),(-1.88,4.95),(-2.7,1.2)]
    holes.append([(-49+.824*q+.567*t,49+.567*q-.824*t) for q,t in tear])
    g.plate(F,circle(-49,49,9.2,21),152.8,153.35,'black',.12)
    service.split(g)
    badge=[(-30,95),(30,95),(22,53),(0,22),(-22,53)]
    stripe=[(-106,75.5),(106,74.75),(106,76.35),(-106,77)]
    start=len(g.v)
    # Sample the rolled rim around the damaged lip. Preserve the return
    # sheet below it, so the broken edge silhouettes over the unbent strip.
    bent=edge[:3]+sample_open(edge[3:5],.89)+edge[5:]
    g.press(F,bent,153,166,'visor',1.86,holes,D.dent,D.visor,
            [(-110,110,5,98,1.36),(-72,-22,16,72,.88)], [badge,stripe]+
            label('FCS',39.4,54,9.2,8.2)+label('/',55.6,54,9.)+
            digits(72.1,54,9.3)+label('A14 - 11C',46.6,42.5,4.1),SEED+11,D.VISOR_CUTS)
    for j in range(start,len(g.v)):
        x,y,z=g.v[j]
        if -.049<y<-.006 and z<.042:
            g.v[j]=(x,y,z+.001*D.bite(y*1000,z*1000))
    for s in (-1,1):
        g.cyl((152,87*s,72),X,4.96,0,5,'black',.3,24)
        pin(g,(156.5,87*s,72),X,3.74,'steel')

def window(g,s,y,z):
    # Slightly drawn pocket in borosilicate. The retained edge is thicker
    # than the optical flat. Fine baked-on dust creeps in at the gasket.
    rim=sample_edges(rect(0,0,97.,46.,9.),3.5)
    last=None
    for sc,x in ((.06,145.68),(.41,145.52),(.72,145.17),(.93,144.84),(1.,144.67),
                 (1.,146.10),(.973,146.38),(.937,146.57),(.882,146.69),(.77,146.87),
                 (.63,147.05),(.48,147.14),(.31,147.24),(.16,147.28),(.06,147.29)):
        current=[]
        for u,v in rim:
            a,b=u*sc,v*sc
            # Soiling clusters on the lower outboard corner, and immediately
            # behind the upper rim on the side which carries the burn.
            dirt=.34*D.bell((sc-1.)/.106)
            if s<0:
                dirt+=.77*D.spot(a,b,-29,-19,10,4.3)+.58*D.spot(a,b,29,20,11,5)
                dirt+=.36*D.spot(a,b,-45,3,6,12)
            else:
                dirt+=.71*D.spot(a,b,34,-16,7,4)+.64*D.spot(a,b,42,13,10,6)
                dirt+=.54*D.spot(a,b,-14,-22,11,3)
            bow=.11*D.spot(a,b,23*s,5,14,13)-.085*D.spot(a,b,-31*s,-1,8,10)
            current.append(g.vert((x+bow,y+a,z+b),float(x>146),dirt))
        if last is None:g.face(current[::-1],'glass')
        else:g.join(last,current,'glass',True)
        last=current
    g.face(last,'glass',True)

def shutters(mat):
    """Two thin, blued steel light traps immediately behind the panes.
    Draw up as the grids warm, seat on the second detent in the brow."""
    for s in (-1,1):
        y=EYE_SPACING/2*s
        plate=Unit('Face_Shutter.'+('R' if s<0 else 'L'))
        shape=[(-41,0),(-32,-.12),(25,.18),(41,.1),(41,18),(-41,18)]
        plate.plate(F,shape,142.55,143.27,'gun',.22)
        plate.plate(F,rect(0,.73,81.8,1.23,.33),143.19,143.65,'recess',.18)
        for u in (-39,39):
            plate.cyl((143.6,u,1.86),X,.84,-.45,.54,'steel',.13,9)
        blade=plate.spawn(mat)
        blade.location.y=.001*y
        for k in range(4*(B.N+1)+1):
            frame=k*.25
            t=B.now(frame)
            travel=B.curve(t,(29.6+.52*s,0.),(32.8+.5*s,2.31),(40.5+.22*s,9.56),
                           (44.4+.29*s,10.95),(45.6+.19*s,10.37),(47.2,10.51))
            blade.location.z=.001*(-5.18+.16*s+travel)
            blade.keyframe_insert('location',index=2,frame=frame)
        B.linear(blade)

def light_trap(g,s,y):
    # Rolled front of a sill. The upper facets see the filament through
    # the pane at grazing incidence, the lower fold sees the floor.
    lip=[(150.32,-39.78),(150.32,-36.51),(151.16,-35.86),(152.91,-36.2),
         (154.52,-36.9),(155.36,-37.52),(157.62,-40.59),(158.01,-41.85),
         (157.66,-42.23),(156.,-42.29),(154.08,-41.36),(153.,-40.8)]
    first=None
    for i in range(23):
        u=(i-11)*4.18
        ring=[]
        # The brake was set off square, especially at the crushed end.
        d=D.bell((u-30)/7.2) if s<0 else D.bell((u+19)/5.7)*.15
        for x,z in lip:
            end=D.clamp((abs(u)-40)/6)
            ring.append(g.vert((x-.29*d-1.6*end,y+u,z-.47*d-.77*end+.091*sin(u*.196+s)),
                               0,D.bell((u+4*s)/30)))
        if first is None:
            first=ring
            g.face(first[::-1],'recess')
        else:
            for j in range(len(ring)):
                g.face((prev[j-1],prev[j],ring[j],ring[j-1]),
                       'lip' if 3<=j<=8 else 'recess',3<=j<=8)
        prev=ring
    g.face(prev,'recess')

def lamp(g,s):
    y=EYE_SPACING/2*s
    z=-13
    outer=rect(y,z,108.4,58,12)
    inner=rect(y,z,99,48,10)
    # Two independent black castings, each with its own channel section and gauze.
    g.plate(F,outer,123,142.36,'gun',1.0,[inner],side='black')
    g.plate(F,outer,144.39,147.3,'gun',.85,[inner],side='black')
    # Leave a slot across the roof for the shutter cassette.
    collar=[*outer[:5],(y+41.8,z+29),(y+41.8,z+21.7),*inner[3::-1],
            inner[7],(-49.5+y,z+14),(-41.8+y,z+21.7),(-41.8+y,z+29),*outer[5:]]
    g.plate(F,collar,142.26,144.51,'black',.095)
    g.plate(F,offset(outer,.45),147.3,151,'steel',.82,[offset(inner,-.45)],side='gun')
    g.plate(F,offset(inner,-.35),146,148,'copper',.35,[offset(inner,1.8)])
    g.plate(F,inner,123,126,'copper',1)
    g.plate(F,offset(inner,1.5),126,127,'reflector',.43)
    for k in range(3):
        g.plate(F,offset(inner,1.4+k*1.6),126.9+(2-k)*.86,128.3+(2-k)*.86,
                'reflector',.18,[offset(inner,3.1+k*1.6)])
    # Warm cathode contours in front of the reflector, with a far brighter
    # discharge crossing the middle. Their small offset is visible on the turn.
    winding=len(g.v)
    for i in range(CONTOURS):
        a,b=44-i*3.35,21.25-i*3.42
        path=[]
        n=62
        for j in range(n):
            v=2*pi*j/n
            path.append((131.6+i*.405+.47*cos(2*v),y+a*cos(v)+.19*sin(v*3),
                         z+b*sin(v)+.31*cos(v*3)+.11*sin(5*v+.8*i)+s*.14*cos(v)))
        start=len(g.v)
        g.wire(path,.54+.058*i,'amber',7,True)
        for j in range(start,len(g.v)):
            x,u,h=(coord*1000 for coord in g.v[j])
            # Cooler windings around the perimeter and at the contact welds.
            g.attr[j]=(.14,.26,.54,.76,.91)[i]*(1-.79*((u-y)/a)**2)
        # A pair of cold leads supports each contour on the rear reflector.
        for k in (-1,1):
            p=V((127,y+a*k,z))
            g.cyl(p,X,.81,-.2,2.95,'black',.18,8)
            g.cyl(p,X,.51,2.7,2.4+i*.405,'copper',.18,8)
    # A shallow cant in the ceramic socket pair gives each optic a
    # downward slope towards the bridge. Keep the outer ferrule below
    # the shutter even at the shut stop.
    def incline(first,angle,drop):
        a=s*radians(angle)
        for j in range(first,len(g.v)):
            x,u,h=(value*1000 for value in g.v[j])
            b=u-y
            c=h-z
            g.v[j]=(x*.001,(y+cos(a)*b-sin(a)*c)*.001,
                    (z+sin(a)*b+cos(a)*c-drop)*.001)
    incline(winding,2.3,.24)
    start=len(g.v)
    g.lathe((139.5,y,z),Y,[(-39,3.73),(-36.5,4.13),(-29,4.32),(-14,4.37),
                          (14,4.37),(29,4.32),(36.5,4.13),(39,3.73)],'bar',32)
    for j in range(start,len(g.v)):
        u=1000*g.v[j][1]-y
        g.attr[j]=.94*(abs(u)/39.)**4+.11*D.bell((u+7*s)/10)
    for a in (-1,1):
        axis=Y*a
        contact=(139.5,y+38*a,z)
        g.cyl(contact,axis,5.5,-.55,6,'black',.73,22)
        g.cyl(contact,axis,5.7,.85,.7,'copper',.16,22)
        g.cyl(contact,axis,4.2,5.4,4.7,'steel',.31,16)
        for v in (-1,1):
            g.rod((128.5,y+a*42,z+v*8),(138,y+a*42,z+v*3),1,'copper',8)
    incline(start,3.43,.95)
    light_trap(g,s,y)
    window(g,s,y,z)
    # Mild forming errors left by tensioning and resistance welding.
    # One bent pick is tucked under the run-out of the visor gouge.
    rng=random.Random(15847+s)
    for i in range(1,GRID[0]):
        off=99*(i/GRID[0]-.5)+rng.uniform(-.32,.32)
        h=24-max(0,abs(off)-39)
        bent=(s<0 and i==6)
        bow=rng.uniform(-.42,.42)
        g.wire([(148.55,y+off,z-h-1.4),(149.09,y+off+.4*bow,z-h*.51),
                (149.37,y+off+bow,z),(149.24,y+off+bow*.65,z+8),
                (148.81,y+off+(-1.94 if bent else .25*bow),z+15),
                (148.6,y+off,z+h+1.5)],.56,'wire',10)
        for k in (-1,1):
            g.cyl((148.66,y+off,z+h*k),Z*k,.95,-1.7,2.4,'wire',.19,10)
    for j in range(1,GRID[1]):
        off=48*(j/GRID[1]-.5)
        path=[(149.8,y-51,z+off)]
        for i in range(1,GRID[0]):
            u=99*(i/GRID[0]-.5)
            point=(150.21-.29*(u/42)**2,y+u,z+off+rng.uniform(-.21,.23)+.20*(1-(u/40)**2))
            path.append(point)
            # Tiny puddle of old brazing on the rear of each joint.
            g.cyl(point,X,rng.uniform(.72,.97),-.83,.62,'copper',.17,8)
        path.append((149.8,y+51,z+off))
        g.wire(path,.54,'wire',10)

def catch(g,s):
    # Replaced upper keeper is blued on the near side.
    y=s*122
    g.plate(F,rect(y,32,29,119,7),107,145,'gun',2.6)
    for z in (-29,94):
        upper=(z==94)
        colour='red' if s<0 else 'steel'
        k=len(g.v)
        g.plate(F,sample_edges(rect(y,z,27,16,3),2.4),113,162,colour,1.37,heat=.21 if s>0 and not upper else 0)
        if s<0:
            for j in range(k,len(g.v)):
                x,u,v=(c*1000 for c in g.v[j])
                a,b=u-y,v-z
                smear=max(D.spot(a,b,-11,4,4.2,4.61),D.spot(a,b,6,-7,5.6,2.4)) if upper else \
                       max(D.spot(a,b,-8,-6.7,4.3,3.3),D.spot(a,b,11,5.7,3.04,4.37))
                g.attr[j]=.68*smear*D.bell((x-160)/9.8)
        m='zinc' if upper and s>0 else 'steel'
        pin(g,(162,y,z),X,5.46,m,slot=upper and s>0)
        if not upper:service.stake(g,y,z,162,5.46,s*1.34)
        # A retaining rivet, and the rubbed remains of a second locking mark.
        g.cyl((162,y+8.91*s,z+1.14),X,1.73,-.35,1.09,'gun',.26,16)
        g.cyl((162,y+8.91*s,z+1.14),X,1.35,.7,.38,m,.11,16)
    # Crooked stripe of cream torque seal. Straddles the nut and its flange.
    if s<0:
        for a,b,depth in ((-.63,3.77,166.79),(4.94,6.35,162.93),(7.11,11.08,162.04)):
            xoff=1.36 if a>6 else 0.
            pigment=[(0,.49),(.09,.18),(.27,-.14),(.32,-.23),(.41,.16),
                      (.77,-.04),(.94,.07),(1.,.47),(.928,.83),(.92,1.23),
                      (.81,1.11),(.63,1.32),(.53,1.1),(.33,1.27),(.095,1.12)]
            line=[(y+a+u*(b-a),94+.36*(a+u*(b-a))+v-xoff) for u,v in pigment]
            g.plate(F,line,depth-.38,depth+.091,'witness',.032)
        for u,v,r in ((-1.16,.12,.31),(10.4,3.92,.22),(11.62,2.9,.19)):
            x=166.74 if u<0 else 162.
            g.cyl((x,y+u,94+v),X,r,-.12,.29,'witness',.1,9)
    service.gland(g,y,s)
    for z in (20,52):
        g.cyl((153,y,z),Z,10.72,-2,11,'steel',.98)
        g.cyl((153,y,z),Z,10.82,.8,1.1,'gun',.23)
        g.cyl((153,y,z),Z,10.96,2.6,.87,'black',.14)
    # Scraper and old oil line on the lower guide.
    g.cyl((153,y,15),Z,8.26,0,3.1,'black',.5,24,hole=6.33)
    g.cyl((153,y,14),Z,6.47,0,1.4,'oil',.16,24,hole=6.13)
    g.cyl((153,y,-21),Z,7.54,-1,2.2,'gun',.3,24,hole=6.33)
    g.plate(F,rect(y,39,26,29,6),145,165,'steel',1.3)
    g.plate(F,rect(95*s,42,23,34,5),160,164,'silk',1.16)
    g.plate(F,rect(95*s,42,21,33,4),163,170,'link',1.5)
    g.cyl((164,y,38),X,9.3,0,4,'black',.6,26)
    g.cyl((168,y,38),X,8.4,0,2.3,'steel',.22,22)
    for a in (-1,1):
        pin(g,(165,y+6*s,39+a*9),X,2.65,'gun')
    link=mirror([(86,46),(91,52),(100,52),(115,43),(130,43),(130,33),
                 (115,33),(100,42),(90,42)],s)
    g.plate(F,link,170,175,'link',.62,[roundrect(96*s,47,10.5,4,1.8)])
    g.cyl((170,98*s,47),X,1.7,0,5.5,'gun',.26,14)
    pin(g,(175,y,38),X,6.2,'steel',False)
    pin(g,(170,95*s,31),X,2.7)
    service.dog(g,s,y)
    # Closed spring ends bear on a steel seat and a protective shim.
    seat=85.8
    g.cyl((153,y,seat),Z,10.,-2,2.6,'gun',.52,27)
    g.cyl((153,y,62.5),Z,10.,-.5,2.1,'black',.32,27)
    # Squared ends. One replacement spring has its free end facing aft.
    path=[]
    for i in range(28*LATCH_TURNS+1):
        t=i/28.
        phase=2*pi*t+(.45 if s<0 else 2.3)
        z=64.55+(83.4-64.55)*t/LATCH_TURNS
        z+=.34*(D.bell(t/.54)-D.bell((LATCH_TURNS-t)/.54))+.21*s*D.bell((t-4.3)/.8)
        path.append((153+8.42*cos(phase),y+8.42*sin(phase),z))
    g.wire(path,1.10,'steel' if s>0 else 'link',10)

def chin(g):
    # A channeled folded sill under the mask. Rebated ends sit on the cheeks.
    profile=[(-131,-43),(-126,-39),(126,-39),(131,-43),(130,-51),
             (125,-55),(102,-55),(97,-52),(-97,-52),(-102,-55),(-125,-55),(-130,-51)]
    g.plate(F,profile,93,154.5,'link',1.62,side='gun')
    g.plate(F,rect(0,-44.6,232,6.7,2.),154,155,'gun',.45)
    service.sill(g)
    # Rebated shadow line is glazing rubber, the vent covers are screwed into
    # a plinth behind the sill. Leave shadow below and between the teeth.
    g.plate(F,rect(0,-55,242,12,4.4),94,136,'silk',2)
    g.plate(F,rect(0,-65,134,33,12),93,129,'gun',3)
    mandible=[(-54,-111),(-36,-129),(36,-129),(54,-111),(39,-69),(17,-53),(-17,-53),(-39,-69)]
    start=len(g.v)
    g.plate(F,sample_edges(mandible,3.7),127,148,'red',2.2)
    for j in range(start,len(g.v)):
        x,u,v=(coord*1000 for coord in g.v[j])
        dent=D.spot(u,v,24,-127,8,9)+.56*D.spot(u,v,-41,-121,5,7)
        g.attr[j]=dent*D.bell((x-146)/4)
        g.v[j]=(x*.001,u*.001,(v+1.18*dent)*.001)
    g.plate(F,offset(ccw(mandible),3),147,149,'dark',.55)
    g.press(F,offset(ccw(mandible),4),148.7,153,'chin',1.21,[],
            D.chin_form,D.chin,[(-51,51,-125,-56,1.42)],
            digits(-2,-113,11.85),SEED+81,D.CHIN_CUTS)
    pin(g,(153,0,-67),X,4)
    for s in (-1,1):
        arrow=mirror([(18.6,-98),(19.4,-99),(38.91,-99),(39.9,-98.1),(39,-91),
                      (32.64,-75),(31.4,-74.79),(24,-81)],s)
        g.plate(F,arrow,150.5,154,'black',.69)
        hole=mirror([(25,-92),(34,-92),(30,-84)],s)
        # Rebate a thin burnished rim under the black phosphate.
        g.plate(F,arrow,153.3,157.18,'link',.56,[hole],side='black')
        g.plate(F,offset(ccw(arrow),.39),156.97,158,'gun',.39,
                [offset(ccw(hole),-.51)],side='recess')
        pin(g,(158,32*s,-96),X,2)
        pin(g,(158,31*s,-80.2),X,1.54,'steel',False)
        outline=mirror([(43,-70),(54,-56),(130,-56),(132,-65),(84,-111),(61,-111)],s)
        outline=sample_edges(outline,4.5)
        vents=[]
        for i in range(TOOTH_COUNT):
            a=55+i*10.45
            h=36-i*4.8
            hole=roundrect(0,0,5.17,h,1.24,3)
            loop=[]
            for u,v in sample_edges(hole,5):
                t=h*.5-v
                loop.append((s*(a+2.5+u+13*t/38),-62-t))
            vents.append(loop)
        g.plate(F,outline,109,131,'black',2)
        # Inner mesh and the lower edge of a filter carrier in the dark.
        for i in range(8):
            z=-63-4.69*i
            g.rod((135,54*s,z),(135,(121-5.6*i)*s,z),.44,'recess' if i%4 else 'steel',7)
        for i in range(6):
            a=57.5+i*10.45
            h=37-i*4.8
            g.rod((134.46,a*s,-61),(134.46,(a+13*h/38)*s,-61-h),.39,'gun',7)
        strikes=[]
        if s<0:
            strikes=[(-69,-80,-93,-77,.47,1.34,.05),(-71,-78,-96,-74,.36,.99,.01),
                     (-68,-81,-91,-78,.76,1.15,.2),(-74,-83,-93,-81,.42,1.06,.12)]
        first=len(g.v)
        g.press(F,outline,130,146,'jaw',1.12,vents,D.flat,D.jaw,
                [(min(43*s,132*s),max(43*s,132*s),-110,-54,1.86)],[],SEED+94+s,strikes)
        # Steel guard wires flattened where the grille took a blow.
        for z in (-70,-78):
            path=[]
            stop=(118 if z==-70 else 107)
            start=50.5 if z==-70 else 53.
            for i in range(23):
                v=i/22.
                a=start+(stop-start)*v
                nick=D.spot(a,z,81,-77,9,5) if s<0 else 0
                path.append((145.3+min(1,v*11,(1-v)*11)*2.54-.81*nick,
                             a*s,z+.46*sin(pi*v)+1.17*nick))
            g.wire(path,.72,'zinc' if s>0 else 'steel',9)
            for u in (start,stop):
                g.cyl((145.8,u*s,z),X,1.79,0,.82,'recess',.23,12)
                g.cyl((146.31,u*s,z),X,1.27,0,.49,'link',.18,12)
        pin(g,(146,74*s,-102),X,2.75)
        pin(g,(146,122*s,-62.5),X,3.41,'steel',False)
        # A slight crown to each pressing. Take the guard, fasteners and
        # channel walls along with it. Leave the reverse edge seated.
        for j in range(first,len(g.v)):
            x,u,v=(coord*1000 for coord in g.v[j])
            a=abs(u)
            bow=1.86*D.spot(a,v,81,-77,27,27)-.37*D.bell((v+58)/4)
            if s<0:
                nick=D.spot(a,v-.14*(a-79),79,-79,10,4)
                bow-=1.08*nick
                u+=.71*nick
            g.v[j]=((x+bow*D.clamp((x-131)/11))*.001,u*.001,v*.001)
    # The cheeks slope back under the jaw to clear the tube banks in a bow.
    g.v=[(x+.73*min(0,z+.053),y,z) for x,y,z in g.v]

def marker(g,s):
    """Small witness behind a fluted cover. End screws retain the whole
    strip and a short lip hoods the top of the window."""
    n=Y*s
    g.plate(S,rect(62,26,68,27,6),-s*145,-s*176,'gun',1.9)
    for y in (163,171):
        g.plate(S,rect(62,26,68.7,27.8,6),-s*y,-s*(y+1.28),'black',.38)
    g.plate(S,rect(62,26,49,17,4),-s*176,-s*178,'steel',.8)
    g.plate(S,rect(62,26,47,16,4),-s*178,-s*179.2,'black',.46)
    g.plate(S,rect(62,26,42,12,3),-s*179,-s*179.44,'copper',.14)
    g.plate(S,rect(62,26,35.5,7.6,2.2),-s*179.42,-s*180,'marker',.25)
    g.plate(S,rect(62,26,43,13,3),-s*179,-s*181.5,'gun',.37,
            [rect(62,26,39,10.3,2.2)])
    # Rounded glass interrupted by narrow moulded ribs toward both ends.
    prev=None
    for q in range(55):
        t=(q/54.-.5)*38.1
        h=4.97-max(0.,abs(t)-16.96)
        h*=1.-.11*(t/19.)**4
        depth=1.66-.38*(t/19)**2-.18*(q%2)*(abs(t)/19.)
        uv=[(-h,0.),(h,0.),(h,depth-.5),(.81*h,depth-.08),
             (.48*h,depth+.25),(0.,depth+.37),(-.48*h,depth+.25),
             (-.81*h,depth-.08),(-h,depth-.5)]
        ring=[g.vert((62.-s*t,(180.28+y)*s,26.+v)) for v,y in uv]
        if prev:g.join(prev,ring,'glass',True)
        else:g.face(ring[::-1],'glass')
        prev=ring
    g.face(ring,'glass')
    for i in (-1,1):
        pin(g,(62+28*i,176*s,26),n,2.75,'steel')

def disc(g,s):
    # Vent in the motor cap, protected by the rim of the coupler. Sample
    # outwards, so the slots have return lips on both sides of the head.
    slots=[]
    for i in range(-2,3):
        h=45-3.55*i*i
        slots.append(roundrect(13*s+8*i,-28,4.6,h,2.22))
    def wear(u,v,rim):
        x=-s*u
        k=D.spot(x,v,-33,-38,7.5,9.8)
        j=D.spot(x,v,3,-42,6.3,7.8)
        return (k*.59 if s>0 else .46*j,
                max(.95*k,.53*j) if s>0 else max(.89*j,.73*D.spot(x,v,-24,-5,9,4)),
                .38*D.bell(rim/2.8)+.66*D.spot(abs(x+13),v,25,-28,6.7,8.7))
    cuts=[(s*38,-42,s*17,-32,.79,1.25,.36),(s*39,-44,s*26,-37,.39,1.09,.29),
          (s*8,-42,-s*9,-49,.69,.98,.36)]
    g.press((-s*X,Z,s*Y),circle(13*s,-28,32,56),182,189,'cap',1.12,
            slots,D.flat,wear,[(13*s-32,13*s+32,-60,4,2.74)],[],SEED+934+s,cuts)
    for xx in (-38.,12.):
        pin(g,(xx,189*s,-28.),Y*s,1.85,'steel')

def escutcheon(g,s):
    # A partly lost painted identification patch. Centred on the strap,
    # around the rear head of a screw that gets removed frequently.
    n=Y*s
    flange=[(-124,13),(-103,23),(-42,23),(-57,4),(-69,-25),(-69,-49),
            (-85,-56),(-113,-33),(-124,-22)]
    tab=[(-123,13),(-107,20),(-85,20),(-100,-35),(-121,-21)]
    def scar(u,v,edge):
        x=-s*u
        k=D.spot(x,v,-116,-18,6,11)
        bolt=D.spot(x,v,-111,5,5.2,6.4)
        chip=.89*D.spot(x,v,-90,18,8,4)
        if s>0:chip=max(chip,.97*D.spot(x,v,-82,-39,11,10))
        else:chip=max(chip,.86*D.spot(x,v,-103,-28,10,5))
        oil=.58*D.bell(edge/4.)+.81*bolt+.62*D.spot(x,v,-110,-.5,2.8,8)
        return .85*k+.47*bolt,max(k,chip),oil,4*k+1.36*chip
    cuts=[(118*s,-20,98*s,-10,.56,1.14,.5),(117*s,-17,94*s,-8,.43,1.18,.38),
          (82*s,-37,108*s,-21,.78,1.25,.2),(78*s,-36,94*s,-25,.37,.8,.26)]
    g.press((-s*X,Z,n),mirror(flange,-s),159,164,'stripe',1.13,[],
            D.flat,scar,[(82*s-43,82*s+43,-56,23,2.94)],
            [mirror(tab,-s)],SEED+215+s,cuts)
    pin(g,(-111,164*s,5),n,3.3,'steel')
    pin(g,(-85,164*s,-39),n,3.,'gun')

def return_panel(g,s):
    # Louvred access hatch. The liners bridge the offset between the
    # broad back of the die casting and the narrower lens mechanism.
    n=Y*s
    # Keep the front corner behind X=78 mm for the nearest collar tube at
    # full bow. The opening stays aft of the relieved corner, too.
    tower=[(44,11),(70,11),(77,3),(77,-25),(66,-36),(45,-32)]
    g.plate(S,tower,-s*137,-s*160,'black',1.66)
    profile=offset(ccw(tower),1.92)
    slots=[roundrect(59,z,17,2.45,1.17) for z in (-6,-1,4)]
    g.plate(S,rect(59,-1,20,14,1.3),-s*160.6,-s*161.86,'black',.25)
    g.plate(S,sample_edges(profile,6.8),-s*159.9,-s*163.6,'gun',.73,slots,side='black')
    # Slotted hex inspection plug with a rusty seat and washer.
    p=V((61,s*163.55,-20.7))
    g.lathe(p,n,[(-.6,10.4),(.36,10.4,.3),(.64,10.18,.83),
               (.64,9.1),(.99,8.83,0,'gun'),(1.14,8.7,.35,'steel'),
               (1.14,5.85,.14,'steel')],'dark',24)
    pin(g,p+n*1.1,n,5.4,'zinc',False)

def temple(g,s):
    # Slotted driver cover. Two lips of the labyrinth seal stay dark between
    # the pressed outer plate, the spring clip and the boot of the earpiece.
    p=V((-13,s*154,-28))
    n=Y*s
    g.lathe(p,n,[(-8,48),(-6,52,1),(5,52),(7,50,1),(8,47),(8,45),
                 (10,45,0,'silk'),(10,47,0,'gun'),(12,48,.86,'gun'),
                 (17,48,0,'gun'),(18,47,.51,'gun'),(18,43.5,.31,'gun'),
                 (20.1,43.5,0,'silk'),(20.1,46,.12,'steel'),(21.8,46.4,.8,'steel'),
                 (23,45.7,.5,'steel'),(23,42,.5,'steel'),(24,42,.51,'gun'),
                 (25,41,.63,'gun'),(25,37,0,'gun'),(26,37,0,'black')],'red',64)
    g.cyl(p,n,35,26,2,'black',.36,54)
    g.cyl(p,n,34.6,28,.62,'gun',.23,50,hole=33.4)
    for i in range(6):
        a=(i+.23)*pi/3
        pos=p+V((cos(a)*39,s*25,sin(a)*39))
        pin(g,pos,n,2.1,'steel')
    disc(g,s)
    escutcheon(g,s)
    marker(g,s)
    return_panel(g,s)

def sample_edges(poly,step):
    pts=[]
    for i,(x,y) in enumerate(poly):
        a,b=poly[i-1]
        num=math.ceil(math.hypot(x-a,y-b)/step)
        pts.extend((a+(x-a)*j/num,b+(y-b)*j/num) for j in range(num))
    return pts

def sample_open(line,step):
    (x,y),(a,b)=line
    count=math.ceil(math.hypot(x-a,y-b)/step)
    return [(x+(a-x)*i/count,y+(b-y)*i/count) for i in range(count+1)]

def ears(g,s,mat):
    """Twin pressed-steel aerials fold out on split, rubber-damped barrels."""
    side='R' if s<0 else 'L'
    origin=V((-6,127*s,123))
    # A pocket in the foot leaves room for the moving barrel and both
    # protective glands at the extremes of the rubber stop.
    g.plate(T,rect(s*127,6,37,176,9),108,113.17,'silk',1.2)
    g.plate(T,rect(s*127,6,34,174,8),113,118,'steel',1.08,
            [rect(s*127,6,20.45,84,1.7)],side='gun')
    g.plate(T,rect(s*127,6,29,149,4),117.9,119,'gun',.5,
            [rect(s*127,6,21,85,1.5)])
    for a in (-1,1):
        pin(g,origin+X*(77*a)-Z*5,Z,3)
        # Fixed outside cheeks hold the pintle, leaving the bore free.
        p=origin+X*a*54
        g.plate(T,rect(s*127,-p.x,25,19,3),118,124,'dark',.77)
        g.cyl(origin,X*a,9.2,44,21,'red',.95,32,hole=4.55)
        g.cyl(origin,X*a,7.,64.9,2.4,'gun',.24,24,hole=4.05)
        g.cyl(origin,X*a,5.9,67.3,3.1,'zinc',.42,24)
        g.cyl(origin,X*a,7.7,42.4,1.6,'black',.21,20,hole=4.1)
        g.cyl(origin,X*a,8.24,40.7,1.7,'bright',.19,24,hole=4.25)
    g.cyl(origin,X,4,-70,140,'bright',.5,20)
    hinge=empty('Crown_Hinge.'+side,g.parent,origin)
    e=Unit('Crown_Loop.'+side,hinge)
    # Slot and tapered webs. Two softened corners, one clipped and bent.
    outer=[(-70,11),(64,11),(64,14),(56,22),(-82,100),(-97,100),
           (-104,93),(-102,81),(-82,17)]
    inner=[(-67,24),(20,24),(-78,79),(-84,77)]
    # Web, folded-over safety beads and tip eyelet.
    strap=(X,Z,-Y)
    start=len(e.v)
    e.plate(strap,sample_edges(outer,2),-5.4,5.4,'hem',1.46,
            [sample_edges(inner,2)],side='oil',hem=True)
    # Wrap knocks round the edge, different on the two loops.
    for j in range(start,len(e.v)):
        u,w,v=(1000*k for k in e.v[j])
        d=D.spot(u,v,-99,97,9,11)*(.96 if s<0 else .79)
        d=max(d,.79*D.spot(u,v,-98,78,6,6),.58*D.spot(u,v,31,33,17,4))
        if s<0:d=max(d,.84*D.spot(u,v,-89,48,11,10),.63*D.spot(u,v,-32,68,7,9))
        else:d=max(d,.65*D.spot(u,v,-61,80,10,8),.57*D.spot(u,v,50,13,10,8))
        if s<0:
            d=max(d,.91*D.spot(u,v,-89,46,8,11),.75*D.spot(u,v,-93,73,8,5))
        else:
            d=max(d,.84*D.spot(u,v,-15,54,6,9),.79*D.spot(u,v,-81,29,6,15))
        # Sweat the old grease from the eye and drag a couple of little
        # scores around the edge where the real loads are taken.
        eye=math.hypot(u+91,v-90)
        scald=D.bell((eye-7.4)/2.7)
        stain=.58*scald+.42*D.spot(u,v,-90,82,9.5,18.)
        stain+=.41*D.bell(w/.93)+.39*D.spot(u,v,-8,14,60,13)
        if s<0:
            d=max(d,.88*D.spot(u,w-.33*(v-62),-96,0,6.5,1.1)*D.bell((v-62)/14))
            d=max(d,.94*D.spot(u,w+.19*(v-38),-87,-2,8.5,1.04)*D.bell((v-38)/8))
            stain+=.85*D.spot(u,v,-89,46,8,19)
        else:
            d=max(d,.93*D.spot(u,v,-8,52,11,6.3),.94*D.spot(u,v,-23,61,4.2,9.8))
            stain+=.71*D.spot(u,v,-18,58,26,11)+.72*D.spot(u,v,-86,39,6,17)
        e.attr[j]=max(.17*scald,.86*d)
        e.custom[j]=(.42*d,stain,-50.)
        # Wipe through the paint on the exposed lip beside a nick.
        if d>.41:
            u-=randoms.uniform(-.085,.09)*d
            v+=randoms.uniform(-.14,.13)*d
            e.v[j]=(u*.001,w*.001,v*.001)
    # The fixed ends clear the moving tongue at maximum deflection.
    e.cyl((0,0,0),X,8.8,-40.4,80.8,'steel',1,32,hole=4.4)
    for i in (-1,1):
        e.cyl((0,0,0),X*i,9.,28,2.2,'gun',.22,24,hole=8.46)
        e.cyl((0,0,0),X*i,9.,33,1.2,'dark',.15,24,hole=8.46)
    tab=[(-39,5.1),(39,5.1),(40,12),(31,21),(-31,21),(-40,12)]
    e.plate(S,tab,-5.9,5.9,'red',.8)
    for a in (-1,1):
        n=Y*a
        # Flattened end, insulator sleeve and swaged zinc eye.
        p=V((-91,5.4*a,90))
        e.cyl(p,n,7.,0,.84,'black',.25,24)
        e.cyl(p,n,6.31,.8,1.63,'steel',.44,24,hole=3.51)
        e.cyl(p,n,3.48,.68,1.52,'black',.12,20)
        e.cyl(p,n,2.92,2.2,.4,'copper',.13,20,hole=1.6)
        pin(e,(-27,a*5.9,14),n,2.75)
        pin(e,(25,a*5.9,14),n,2.75)
    # Slight set to one tip after a strike. The eyelet and its collar
    # follow the bend in the sheet.
    if s<0:
        for j,(x,y,z) in enumerate(e.v):
            e.v[j]=(x,y-.00152*D.clamp((z-.064)/.029)**2,z)
    e.spawn(mat)
    ear_keys(hinge,s)

def ear_keys(hinge,s):
    """Baked rubber-bushed hinge compliance in physical time.
    Slow the pitch input over a little over two frames, then allow a
    damped return. Accelerations after touchdown excite the same spring.
    The simulation uses fixed story ticks independent of replay rate.
    """
    look=B.LOOK[B.RED]
    events=[(B.T(343),-37.),(B.T(506),119.),(B.T(524),47.),
            (B.T(590),-62.),(B.T(616),147.)]
    hz=300.
    dt=1./hz
    rate=(34.4 if s<0 else 37.5)
    damping=.33 if s<0 else .39
    clearance=44. if s<0 else 34.5
    start=math.floor((B.now(0)-1.3)*hz)
    end=math.ceil(B.now(B.N+1)*hz)+2
    position,velocity=0.,0.
    samples=[]
    for i in range(start,end+1):
        t=i*dt
        head=B.track(look,t)
        last=B.track(look,t-.093)
        torque=.24*(last[1]-head[1])+s*.084*(head[0]-last[0])
        for event,jolt in events:
            if 0<=t-event<dt:velocity+=jolt
        velocity+=dt*(rate*rate*(torque-position)-2*damping*rate*velocity)
        position+=dt*velocity
        samples.append(position)
    for k in range(4*(B.N+1)+1):
        frame=k*.25
        x=B.now(frame)*hz-start
        u=int(x)
        v=samples[u]+(samples[u+1]-samples[u])*(x-u)
        hinge.rotation_euler.x=-s*radians(clearance+v)
        hinge.keyframe_insert('rotation_euler',index=0,frame=frame)
    B.linear(hinge)

def harness(g):
    """Rearward service bend runs inside the fork, with both ferrules
    anchored in the turret. The loom enters the trunnion through its axis."""
    # End blocks physically clamp the braid. The fore lash is replaced.
    g.box((-37,0,36),(30,46,15),'gun',1.9)
    g.cyl((-44,0,130),Y,13.5,-25,50,'black',1.5,36)
    for s in (-1,1):
        x=-36
        y=s*8.2
        g.cyl((x,y,41),Z,8.35,0,9,'zinc',.65,6)
        g.cyl((x,y,48),Z,6.75,0,10,'gun',.83,18)
        for k in range(3):
            g.cyl((x,y,49.4+k*2.7),Z,7.24,0,1.48,'steel',.27,18)
        pts=[]
        for j in range(45):
            t=j/44.
            pts.append(V((x-10*sin(t*pi)+9.7*t*t,y+s*2*sin(pi*2*t),54+110*t)))
        g.wire(pts,5.58,'silk',16)
        # Entry into the transverse loom socket.
        g.rod(pts[-1],(-16,y,177),5.5,'silk',16)
        for k in range(3,41):
            p=pts[k]
            axis=(pts[k+1]-pts[k-1]).normalized()
            cover=(s==-1 and 10<=k<=19)
            g.cyl(p,axis,6.8 if cover else 6.12,-1.53 if cover else -.57,2.85 if cover else 1.45,
                  'tape' if cover else 'black',.41,14)
        if s==-1:
            for k in (10,19):
                axis=(pts[k+1]-pts[k-1]).normalized()
                g.cyl(pts[k],axis,7.4,-1.64,3.28,'silk',.31,18)
    g.plate(S,[(-41,146),(-20,137),(-5,168),(-9,187),(-27,174)],-20,20,'gun',2)
    # A narrow cross clamp with two pins, between the plates.
    g.box((-32,0,114),(6,41,11),'steel',1.1)
    for s in (-1,1):
        pin(g,(-29,s*15,114),X,2.1,'zinc')

def motor(g):
    """Flush bearing cover on the front of the C. The output itself lies
    across the fork. The cover conceals where the two lines enter from aft.
    """
    p=V((-33,0,119))
    for s in (-1,1):
        g.box((-30,26*s,119),(12,12,38),'gun',2.2)
    g.lathe(p,X,[(-1,30),(.5,32,.31),(3,33,.68),(6,33),
                 (7,31,.34),(14,31,0,'gun'),(14,32,.52,'gun'),
                 (16,32,.26,'steel'),(16,31,0,'steel'),
                 (17.6,31,0,'black'),(17.6,33,.18,'gun'),
                 (19.6,34,.74,'gun'),(28.6,34,.25,'gun'),
                 (29.6,33,.68,'steel'),(29.6,31,.55,'steel'),
                 (30.4,30.5,.36,'gun'),(30.4,23,0,'gun'),(29,21,.38,'gun'),
                 (29,18,0,'black')],'dark',48)
    g.cyl(p,X,18.7,28.9,2.25,'zinc',.55,44,hole=14)
    g.cyl(p,X,16.91,31.09,.36,'bright',.13,48,hole=16.18)
    g.cyl(p,X,14.9,28.6,1.73,'black',.38,40)
    g.cyl(p,X,12.6,29,1.96,'gun',.43,36)
    pin(g,p+X*30.93,X,5.2,'zinc')
    for i in range(6):
        a=(i+.48)*pi/3
        pin(g,p+X*30.4+Y*(26.9*cos(a))+Z*(26.9*sin(a)),X,2.34,'steel',False)

def sleeve(tube,shaft,s):
    # The exposed rod is longer than the visible stroke. Even at full pitch
    # its tip remains behind the inner guide. All dimensions in mm.
    centre=(0,0,0)
    profile=[(8,8.2),(13,9.6,.47),(15.25,9.6,.11),(19,9.6,.52),(20.2,8.9,.66)]
    profile.extend((z,8.9) for z in range(22,74,3))
    profile.extend([(74.7,8.9,.42),(75.9,9.1,.47),(78,9.1,.47),
                    (78,5.9),(19,5.9,0,'black')])
    tube.lathe(centre,Z,profile,'case',28,closed=True)
    for j,p in enumerate(tube.v):
        x,y,z=(v*1000 for v in p)
        # A marked service rub on the right, an old keeper scar on the left.
        scar=D.spot(y,z-.55*y,-2,58,4,3) if s<0 else D.spot(y,z,1.2,36,2,9)
        tube.attr[j]=max(.77*scar*D.bell((x-7)/6),.57*D.spot(x,z,6.1,21,5,6))
        # Powder builds up on escaping oil below the glands. One scored
        # line runs underneath the old strap clamp.
        dirt=.21+.66*D.bell((z-71)/12)+.28*D.bell((z-23)/8)
        dirt+=.45*D.spot(y,z,-2,65,3.4,14)
        abrasion=.72*D.bell((z+s*.44*y-48)/1.64)*D.bell((x-6.8)/4.1)
        tube.custom[j]=(abrasion,dirt,-50.)
    # Stepped gland, machined chamfer and an expanded lip wiping the chrome.
    tube.lathe(centre,Z,[(75,8.98),(76.2,9.92,.7),(78.8,9.92,.1),(79.2,9.66,.28),
                         (79.2,9,.22),(80.6,9,0,'black'),(80.6,10.2,.47,'gun'),
                         (81,10.4,.28),(83,10.4,.12),(84.8,9.3,.48,'bright'),
                         (84.8,5.83),(75,5.83)],'zinc',32,closed=True)
    tube.cyl(centre,Z,10.23,79.5,.83,'gun',.13,30,hole=9)
    tube.cyl(centre,Z,7.2,84.75,2,'silk',.4,24,hole=5.27)
    tube.cyl(centre,Z,9.87,16.7,1.6,'steel',.2,24,hole=8.82)
    tube.cyl(centre,Z,9.08,72.85,1.61,'dark',.29,27,hole=8.2)
    tube.cyl(centre,Z,5.88,86.4,.49,'oil',.11,26,hole=5.25)
    shaft.lathe(centre,Z,[(4,4.83),(4.4,5.2),(22.3,5.2),(22.3,5.24,.28),
                          (23.7,5.24,0,'oil'),(23.7,5.2),(97.6,5.2),(98,4.8)],'bright',30)
    shaft.cyl(centre,Z,7.3,11,8,'steel',.44,6)
    shaft.cyl(centre,Z,5.65,19,1.5,'black',.35,22)

def turret(mat):
    neck=B.anchor(B.RED,'NECK')
    h=B.anchor(B.RED,'HEAD')
    g=Unit('Turret_Yaw',neck)
    # Turning tread stands above the fixed tube collar. A retaining groove,
    # powdered oxide on the leading bead and a shallow oil shadow above it.
    centre=(0,0,0)
    g.lathe(centre,Z,[(0,71),(1.2,73,1),(5.7,73,.16),(7.2,71.5,.88),
                    (7.2,68),(8.5,67.4,0,'black'),(8.5,63),(10.6,63,0,'bright'),
                    (10.6,63.52,0,'oil'),(11.33,63.52,0,'oil'),(11.33,63),
                    (12.5,63,0,'bright'),(12.5,65.5),(13.48,66.35,.53,'red'),
                    (17,66.35,.09,'red'),(18.21,66.35,.21,'red'),
                    (19.1,65.3,.53,'red'),(19.1,63.33,0,'red'),(19.84,63.33,0,'black'),
                    (19.84,64.66,0,'red'),(21.6,64.66,.69,'red'),(22,63.6,.14,'red'),
                    (22,62.5,0,'red'),(24,62.5,0,'gun'),(25,61.2,.5,'gun'),
                    (25,55),(29.5,55,0,'steel'),(31,53,.7,'steel')],'gun',76)
    for j,p in enumerate(g.v):
        x,y,z=(v*1000 for v in p)
        damage=.86*D.spot(x,y,57,-31,12,9)+.56*D.spot(x,y,14,64,11,7)
        g.attr[j]=damage*D.bell((z-16)/4.5)

    g.cyl(centre,Z,43,30,4,'dark',1,60)
    for k in range(10):
        a=(k+.5)*pi/5
        if cos(a)>-.35:
            pin(g,(48*cos(a),48*sin(a),31),Z,3.46,'steel',False)
    # Short C-shaped fork, pitched servo and guarded service elbow.
    for s in (-1,1):
        c=[(-44,27),(-9,27),(-12,38),(-30,58),(-32,103),(-27,137),
           (-2,173),(14,186),(14,204),(-21,205),(-60,149),(-63,64)]
        first=len(g.v)
        g.plate(S,sample_edges(c,5),-s*19,-s*35,'case',2.6)
        g.plate(S,sample_edges(offset(ccw(c),6),5),-s*35,-s*37,'dark',.77)
        for j in range(first,len(g.v)):
            x,y,z=(v*1000 for v in g.v[j])
            g.attr[j]=.84*D.spot(x,z,-59,88,7,13)+.46*D.spot(x,z,-33,55,8,6)
            g.custom[j]=(0,.3+.41*D.spot(x,z,-46,111,20,27),-50.)
        g.cyl(AXLE,Y*s,31,22,17,'gun',1,40)
        g.cyl(AXLE,Y*s,24,39,4,'steel',1,40)
        g.cyl(AXLE,Y*s,18,43,2,'black',.8,36)
        pin(g,AXLE+Y*s*45,Y*s,7,'bright',False)
        g.cyl((-44,0,130),Y*s,20,30,10,'dark',1.5,40)
        g.cyl((-44,0,130),Y*s,15,40,1,'black',.28,28)
        pin(g,(-44,s*41,130),Y*s,6,'zinc',False)
    g.cyl(AXLE,Y,33,-29,58,'steel',2,44)
    for s in (-1,1):
        g.cyl(AXLE,Y*s,34,15,3,'black',.45,42)
        g.cyl(AXLE,Y*s,33.76,11.5,2.8,'bright',.4,42)
    harness(g)
    motor(g)
    g.spawn(mat)
    spindle(mat,neck,h)
    top=Unit('Turret_RodEyes',h)
    foot=Unit('Turret_Clevis',neck)
    for s in (-1,1):
        a=(-26,s*52,27)
        b=(-15,s*75,-87)
        p=empty('Turret_Heel',neck,a)
        q=empty('Turret_Eye',h,b)
        foot.cyl(a,Y,13,-11,22,'red',1.3)
        top.cyl(b,Y,13,-10,21,'dark',1.5)
        top.box((-15,s*75,-64),(24,18,44),'gun',2.5)
        for obj,pt in ((foot,V(a)),(top,V(b))):
            pin(obj,pt+Y*s*10.4,Y*s,5.8,'steel',False)
        tube=Unit('Turret_TieBar',p)
        shaft=Unit('Turret_Rod',q)
        sleeve(tube,shaft,s)
        B.strut(tube.spawn(mat),p,q)
        B.strut(shaft.spawn(mat),q,p)
    top.spawn(mat)
    foot.spawn(mat)

def build():
    global randoms
    randoms=random.Random(SEED)
    mat=materials()
    housing=Unit('Face_Housing')
    casting(housing)
    for s in (-1,1):temple(housing,s)
    housing.spawn(mat)
    lid=Unit('Crown_Service')
    crown(lid)
    for s in (-1,1):ears(lid,s,mat)
    lid.spawn(mat)
    visor=Unit('Face_Brow')
    brow(visor)
    for s in (-1,1):catch(visor,s)
    visor.spawn(mat)
    eyes=Unit('Face_Grilles')
    for s in (-1,1):lamp(eyes,s)
    eyes.spawn(mat)
    shutters(mat)
    jaw=Unit('Face_Mandible')
    chin(jaw)
    jaw.spawn(mat)
    turret(mat)
