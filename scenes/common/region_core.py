"""The boiler of 09. Rigid components in millimetres in RED's mount frames.

Geometry helpers and the paint bench are adjacent region_core_* modules.
No handlers. Rails and spindle use the show clock. Each actuator has opposed
rigid halves trained on one another. Shoulder axles and the head are separate.
"""
from math import pi, sin, cos, tau
import random
from mathutils import Vector as V
import base as B
from region_core_parts import Part, X,Y,Z, mm, rect, slot, ring2, round2, SIDES, basis
import region_core_finish as bench
import region_core_blower as turbine
import region_core_steel as steel
import region_core_seals as seals
from region_core_service import torque, pipe, chip

SEED=900267
BOLTS=[(31,77),(34,-102),(171,-160),(227,54),(33,145),(148,156)]
LATCH_INSET=22.
VANES, BANKS, PER_BANK, FINS=10,4,4,8
FAN_R,FAN_Z=120.,-10.
LEAF_W=1000*B.LEAF_SIZE[1]
LEAF_TOP=1000*B.LEAF_SIZE[2]/2
FRONT=1000*B.CHEST_SIZE['RED'][0]/2
DEPTH=B.LEAF_SIZE[0]*1000
DARK_GAP=1.5
TRAVEL=B.LEAF_TRAVEL*1000
TRACK_X=128.
TRACK_Z=(147.,-161.)
TRACK_RADIUS=5.2
BEARING_R=9.5
BEARING_HALF=13.5
SPIDER_ARMS=6

def slide(o,sg):
    # Sample between whole frames for the one rebound and for shutter blur.
    for j in range(4*(B.N+1)+1):
        f=j*.25
        o.location.y=sg*B.door(B.now(f))
        o.keyframe_insert('location',index=1,frame=f)
    B.linear(o)

def flanks(p,s):
    # shoulder casting to spine. Top lug and lower valve unit stay away from
    # shoulder bridge and doors. A wrinkle in the rubber protects the elbow.
    n=s*Y
    p.plate((-111,s*242,-10),n,[(-s*u,v) for u,v in [(-58,-105),(-58,116),(-29,157),(19,157),
            (48,124),(44,-68),(12,-118),(-34,-118)]],40,'dark',4,8)
    p.plate((-120,s*263,-7),n,rect(54,178,18),8,'iron',2,3)
    p.plate((-119,s*267,-8),n,rect(41,132,8),6,'ruby',1.35,3,
            holes=[slot(19,6,0,11*k,5) for k in range(-3,4)])
    for j in [-1,1]:
        p.screw((-119,s*270,-8+52*j),n,4.2,'zn',True)
        p.screw((-120,s*266,-6+73*j),n,3.5,'old_nut')
    # Shielded return pipe with a pinned field repair on the right side
    p.box((-149,239*s,-103),(31,46,34),'iron',2,c=6)
    p.box((-149,239*s,127),(31,46,34),'iron',2,c=6)
    for zz in (-89,110):
        p.cyl((-152,255*s,zz),Z,8.68,16,'zn',1.,6)
    p.tube([(-152,s*255,-87),(-158,s*259,-54),(-158,s*260,13),(-160,s*259,62),
            (-152,s*255,111)],5.39,'rubber',10,4)
    if s<0:
        p.cyl((-158,s*260,5),Z,6.57,57,'ox',1.,16)
        for z in (30,-19):
            p.cyl((-158,s*260,z),Z,7.19,5,'zinc',.51,20)
            p.box((-153,s*265,z),(5,6,6),'iron',.45)
            p.screw((-153,s*267,z),n,2,'zn')
        p.cyl((-158,s*260,2),Z,6.97,4,'transfer',.21,16)
    # Ribbed electric feedthroughs on the lower casting
    p.box((-23,s*247,-123),(164,33,108),'oil',3,axis=Y,c=20,r=4)
    for j in range(7):
        z=-150+11.4*j
        p.box((-22,s*265,z),(143,9,6.74),'iron',1.35,c=2)
        if j%3==0:p.rod((-90,s*268,z),(44,s*268,z),1.4,'dark',.23,8)
    p.box((-23,s*261,-118),(116,10,86),'dark',2.1,axis=Y,c=7)
    for xx in (-97,54):
        p.box((xx,s*266,-113),(15,8,71),'ox',1,axis=Y,c=5)
        for z in [-140,-87]:p.screw((xx,s*270,z),n,3.4,'zinc')
    # Narrow enamel inventory tab
    if s<0:p.badge((-119,s*262,126),n,47,18,'transfer',1)

def guide(p,sg,zz):
    # The cylindrical rail attaches to the cabinet on flanged end stops.
    # Sleeve wall 3.88 mm. The OD clears the back of the door by 0.5 mm.
    last=141+BEARING_HALF+TRAVEL+2.
    assert last+1.4 < 233.7-14.25
    p.box((115.25,sg*123,zz),(3.5,243,33),'iron',.87,axis=X,c=6)
    p.box((117.18,sg*123,zz),(.64,239,18),'oil',.18,axis=X,c=4)
    p.cyl((TRACK_X,sg*124,zz),Y,TRACK_RADIUS,224,'rod',.38,32)
    # The bright stroke of the rod is interrupted by grease at the ends.
    for yc in [32,86,149,214]:
        p.cyl((TRACK_X,sg*yc,zz),Y,TRACK_RADIUS+.079,1.23,'grease',.17,28)
    for k in [13.4,233.7]:
        pt=V((TRACK_X,sg*k,zz))
        p.box(pt-X*2.3,(19.4,19.8,25),'drawn' if zz*sg>0 else 'plate',2.4,axis=X,c=4)
        p.cyl(pt+X*7.3,X,5.24,.83,'iron',.25,16)
        p.screw(pt+X*7.7,X,3.31,'iron')
        for dis in (-8.75,8.75):
            p.screw(pt+X*7.4+Z*dis,X,1.88,'zn')
        tip=(1 if k<30 else -1)*sg*Y
        for off,l,r,m in [(10,2.87,8.66,'iron'),(12.1,1.5,8.16,'grease'),(13.47,1.48,7.21,'cu')]:
            p.cyl(pt+tip*off,Y,r,l,m,.35,28,5.32)
    steel.slide_seat(p,sg,TRACK_X,zz,False)
    for yy in [36,115,205]:
        for d in (-13.,13.):
            p.screw((117,yy*sg,zz+d),X,2.43,'iron')

def carriage(p,sg,zz):
    steel.slide_seat(p,sg,TRACK_X,zz,True)
    for u in (60,141):
        mid=V((TRACK_X,sg*u,zz))
        p.cyl(mid,Y,BEARING_R,BEARING_HALF*2,'iron',1.,32,5.62)
        for d in [-1,1]:
            p.cyl(mid+Y*d*12,Y,BEARING_R+.12,1.86,'zinc',.38,32,5.88)
            p.cyl(mid+Y*d*13.6,Y,7.08,1.23,'grease',.32,32,5.48)
            p.bead(mid+Y*d*14.12,Y,6.39,.61,'iron',28,6)
        p.box(mid+X*10.,(6.,19.,12.36),'iron',1,axis=Y,c=2)
    p.box((141,sg*102,zz),(6.6,114,31),'dark',1.6,axis=X,c=5)
    for d in [-1.,1.]:
        p.rod((137.8,sg*47,zz+d*12),(137.8,sg*145,zz+d*12),1.15,'iron',.12,9)

def frame():
    x,y,z=mm(B.CHEST_SIZE['RED'])
    p=Part('Chest_Box','CHEST')
    p.plate((-52,0,1),X,rect(y-12,z-9,52),x-114,'dark',6,11)
    p.plate((76,0,-2),X,rect(y-22,z-7,46),19,'iron',2.4,6)
    p.plate((99,0,-1),X,rect(y-34,z-15,40),30,'dark',2.6,4,
            holes=[ring2(126,64,(0,FAN_Z))])
    # Recessed side pad and outboard welded shoulder boss stop at 270.
    for side,sg in SIDES:
        ax=sg*Y
        p.cyl((0,sg*(y/2-12),B.SHOULDER['RED'][2]*1000),ax,91,22,'iron',3,36)
        p.cyl((0,sg*(y/2-4),77),ax,78,8,'zinc',1,36,62)
        for a in range(8):
            t=tau*(a+.5)/8
            p.screw((85*cos(t),sg*(y/2-2),77+85*sin(t)),ax,5)
        p.box((-135,sg*245,-26),(42,36,256),'ox',3,c=8,r=3)
        p.box((93,sg*222,-21),(51,47,260),'iron',5,c=6)
        flanks(p,sg)
        for zz in TRACK_Z:guide(p,sg,zz)
        for yy,zz in [(169,139),(185,-144)]:
            p.screw((115,sg*yy,zz),X,6,'zinc',True)
    p.finish()

def fasteners(sg):
    # A blind keep under the replacement wing sits inboard of its original
    # bolt line. The slotted door across from it still has the old placement.
    return [((193 if sg<0 and j==3 else u),v) for j,(u,v) in enumerate(BOLTS)]

def panel_profile(sg=1):
    w=LEAF_W; d=DARK_GAP
    body=[(d,94),(12,105),(43,105),(59,118),(186,118),(222,133),
          (w,86),(w,-27),(210,-LEAF_TOP),(49,-LEAF_TOP),(d,-143)]
    brow=[(d+3,114),(8,LEAF_TOP),(169,LEAF_TOP),(213,140),(185,126),
          (62,126),(45,113),(11,113)]
    if sg<0:
        # The lower corner holds full width. The relieved shoulder at the
        # other end of this edge fits behind the moving upper-arm cowl.
        body[6:7]=[(233,85),(233,44),(235,24),(242,9),(w,-20)]
    return body,brow

def key_cover(p,s):
    # A quarter-turn latch housed in a stamped double-thick wing bracket.
    # Outside bolts show one complete washer and one side of the next layer.
    def mir(loop):return [(s*u,z) for u,z in loop]
    badge=[(201,84),(240,99),(255,78),(255,-20),(201,-33)]
    key=mir(slot(26,59,227,31,12))
    for x,t,mat in [(180.2,1,'oil'),(182.2,3.1,'iron')]:
        p.plate((x,0,0),X,mir(badge),t,mat,.51,2.8,holes=[key])
    p.plate((181,0,0),X,key,1.75,'dark',.43)
    # Recessed keyhole with a plug in the opening.
    plug=[(223,13),(231,13),(231,30),(233,33),(234,37),(233.1,41.5),
          (231,44),(227,45),(223,44),(221,41.5),(220,37),(221,33),(223,30)]
    p.plate((183,0,0),X,mir(slot(23,56,227,31,12)),3.7,'transfer' if s<0 else 'ox',.71,
            holes=[mir(round2(plug,1.1,3))],side='zinc',wear=1.18)
    p.plate((182,0,0),X,mir(plug),.52,'oil',.18)
    steel.keybarrel(p,s)
    p.rod((182.5,s*227,15),(182.5,s*227,32),1.38,'zinc',.22,12)
    for z in [73,-11]:
        p.cyl((184.24,s*227,z),X,8.61,1.58,'grit' if z<0 else 'dark',.46,28)
        p.screw((184.6,s*227,z),X,5.7,'zn',True)
    # Two restrained connecting rivets and folded return
    p.rod((183.3,s*251,-5),(183.3,s*251,71),1.7,'iron')
    for z in (-5,71):
        p.cyl((183.4,s*251,z),X,3.3,2.3,'zinc',.51,12)

def ragged_slot():
    # Punch distorted the long axis, a subsequent impact dented the lower lip.
    outline=slot(127,32,81,29,17)
    pts=[]
    rand=random.Random(SEED+821)
    for (u,v),(x,y) in zip(outline,outline[1:]+outline[:1]):
        n=max(1,int(abs(u-x)/2.24))
        for k in range(n):
            a=u+(x-u)*(k/n);b=v+(y-v)*(k/n)
            crush=max(0,1-abs(a-84)/15) if b<25 else 0
            pts.append((a+.37*rand.uniform(-1,1),b-.143*(a-81)-crush*2.75+rand.uniform(-.51,.51)))
    return pts

def torn_rim(p,slotpts):
    rng=random.Random(SEED+182)
    # The lip is flared metal rolled onto the surface. The flattened part
    # below the opening exposes a few sharp slivers of the steel core.
    rows=[[],[],[],[]]
    for u,v in slotpts:
        vec=V((u-min(128.5,max(33.5,u)),v-29+.143*(u-81))).normalized()
        extent=.85+(.44 if v>30 else .78)*rng.uniform(.23,2.67)
        lift=rng.uniform(.15,1.55) if v<30 else rng.uniform(.02,.67)
        for row,(xx,k) in zip(rows,[(176.,-.1),(FRONT+lift,.69),(FRONT+lift*.65,extent),(FRONT-.55,extent+1.27)]):
            row.append((xx,u+vec[0]*k,v+vec[1]*k))
    last=None
    for j,row in enumerate(rows):
        cur=p.verts(row)
        if last:
            for k in range(len(row)):
                u,v=slotpts[k]
                if j==1:m='park' if v>30 else 'drawn'
                elif j==2:
                    m=('rubbed' if 39<u<94 and v<23 and rng.random()<.7 else
                       'tin' if 72<u<118 and v>30 else rng.choice(('gash','plate','park')))
                else:m='grit'
                p.face([last[k-1],cur[k-1],cur[k],last[k]],m,j==2)
        last=cur
    # Bent reinforcing bars and the dark baffled well are below the cut.
    p.plate((150,0,0),X,slotpts,5,'oil',.5)
    for i,u in enumerate((35,63,95,124)):
        delta=.143*(u-81)
        p.tube([(154,u,8-delta),(157,u+(i==1)*3,22-delta),(159,u+2,42-delta),(158,u,52-delta)],
               2.06 if i==1 else 1.74,('iron','zn','old_nut','zinc')[i])
    # Narrow braided runs are visible behind the torn perforation. Protect
    # the leads with a dull keeper band. None run across the fan.
    for j in range(2):
        p.tube([(153.1,17,41-6*j),(154.6,43,38-6*j),(154.5,75,32-6*j),
            (154.24,98,26-6*j),(154.44,127,25-6*j),(154.55,146,19-6*j)],
            2.1,'rubber' if j else 'gunblue',10,3)
    p.plate((156.68,108,22),X,rect(4.93,14,1.16),2.2,'park',.61)
    p.screw((157.67,108,27),X,1.52,'plate')
    p.rod((155,19,18),(154,140,3),1,'cu')

def heat_seal(p,s):
    # A soft, captive weatherstrip in the seam of the armoured trim.
    def mir(loop):return [(s*u,z) for u,z in loop]
    seam=[(8,102),(44,102),(62,115),(183,115),(210,129),(212,142),
          (182,130),(67,130),(46,116),(8,116)]
    p.plate((161,0,0),X,mir(seam),17,'seal',.82,2)
    p.rod((157,s*5,-137),(157,s*5,94),3.25,'seal')
    for z in (-108,-75,-42,61):
        p.box((152,s*8.7,z),(26,13,13),'iron',1.25,c=3)
        p.screw((151,s*2.2,z),-s*Y,3.3,'zinc')
    # Lower corners take the impact load on steel pins.
    p.box((143,s*183,-157),(10,49,27),'zinc',2,axis=X,c=3)
    p.rod((143,s*148,-168),(143,s*211,-168),5.1,'iron')

def leaf(side,sg):
    p=Part('Chest_Leaf_'+side,'CHEST')
    body,cap=panel_profile(sg)
    def mir(loop):return [(sg*u,v) for u,v in loop]
    # Hinged service patch at outer edge. These bolt patterns also feed the enamel masks.
    big=fasteners(sg)
    eye=[ring2(7.1 if (sg<0 and j==3) else 11.9,24,(u,v)) for j,(u,v) in enumerate(big)]
    gash=ragged_slot()
    def relief(u,z,depth):
        # Mill away the rear of the flange. Keep the cap and bolt seats
        # square, with the full original width at the lower knuckle.
        if -u<224 or z>105:return (u,z)
        h=min(1.,max(0.,((DEPTH-10)*.5-3.1-depth)/25.8))
        sweep=min(1.,max(0.,(24-z)/44))
        return (u+h*(25.+19*sweep),z)
    def bolted(contour,holes):
        steel.rolled_blank(p,mir(contour),[mir(h) for h in holes],FRONT,DEPTH-10,
            sg,contour is body,relief,big)
    # Slab is carried by its own saddle and two runners.
    saddle=[(3,143),(26,173),(161,173),(241,85),(245,-24),(201,-176),(55,-176),(3,-134)]
    if sg<0:saddle[3:5]=[(202,85),(202,-24),(218,-63)]
    p.plate((FRONT-DEPTH+5,0,0),X,mir(saddle),10,'iron',2,7)
    for zz in TRACK_Z:carriage(p,sg,zz)
    bolted(body,eye[:4]+([gash] if sg>0 else []))
    bolted(cap,eye[4:])
    for j,(u,v) in enumerate(big):steel.fixing(p,FRONT,u,v,sg,j)
    if sg>0:torn_rim(p,gash)
    k0=len(p.v)
    key_cover(p,sg)
    if sg<0:
        for k in range(k0,len(p.v)):
            p.v[k]=V(p.v[k])+LATCH_INSET*Y
    heat_seal(p,sg)
    for u,v in [(67,139),(179,143),(102,-166),(179,-135)]:
        p.screw((FRONT,sg*u,v),X,3.3,'iron')
    o=p.finish()
    slide(o,sg)
    steel.return_spring(sg,TRACK_X,TRACK_Z[0])

def spider(p,phi,index):
    # The low pressure side of the impeller sits on a swept stator. Unlike
    # the fast-moving vanes this assembly is bolted to the motor cradle.
    # Each spoke stands clear of the blade roots by over a millimetre.
    def section(d,lateral,x):
        # Sweep the stator across the outflow. The fixed part of the
        # turbine retains a strong curve behind the blurred moving blades.
        angle=phi+.238-.182*d-.47*d*d+lateral/(34.7+86*d)
        return V((x,(34.7+86*d)*cos(angle),(34.7+86*d)*sin(angle)))
    edge=[];lip=[]
    for j in range(22):
        t=j/21
        shoulder=(1.-t)**8+1.45*t**10
        h1=4.67+3.3*shoulder+4.6*t
        h2=4.2+2.1*shoulder+6.1*t
        points=[(-h1+1,97),(-h1,98),(-h1,101),(-h1+.86,102.15),
                (.1,103.1),(h2-.8,102.9),(h2,101.9),(h2,98),(h2-1,97)]
        cur=p.verts([section(t,w,z) for w,z in points])
        if j:
            for k in range(len(cur)):
                p.face((cur[k-1],cur[k],prev[k],prev[k-1]),'cu' if k==3 else 'vane' if k in (4,5) else 'iron',k in (4,5))
        else:p.face(cur,'iron')
        prev=cur
        edge.append(section(t,-h1+.44,101.7))
        lip.append(section(t,h2*.42,102.86))
    p.face(prev[::-1],'dark')
    p.tube(edge,.84,'drawn',6,1)
    p.tube(lip,.43,'gash',6,1)
    for t in [.21,.88]:
        p.cyl(section(t,-1.,103.),X,1.95,1.2,'old_nut',.38,8)
    if index%3==0:
        p.tube([section(k/20,-7.-4.62*k/20-2.88*(k/20)**6,98.95) for k in range(21)],1.,'cu',7,1)

def heater(p):
    # The hot annulus and four turns of hotter wire are visible behind the
    # rotor and the six load-bearing spokes that hold the motor in place.
    p.lathe((0,0,0),X,[(86,132),(116,132,'zinc'),(120,129,'iron'),(123,129,'iron'),
            (127,126,'zinc'),(127,121,'dark'),(125,120,'oil'),(90,120)],'dark',96,closed=True)
    p.cyl((89,0,0),X,FAN_R-1,4,'heat',.7,96,31)
    p.bead((122,0,0),X,120.2,1.45,'cu',96)
    p.bead((127,0,0),X,128,1.2,'oil',96)
    for i in range(4):
        r=45+i*21.85
        p.bead((92,0,0),X,r,(1.65,2.01,1.9,1.68)[i],'hot',128,8)
        p.cyl((94,0,0),X,r-7,5.2,'cu',.4,96,r-8.85)
        if i>0:
            p.cyl((94,0,0),X,r-10,2.5,'old_nut',.16,96,r-10.81)
    for j in range(SPIDER_ARMS*2):
        a=pi*(j+.39)/SPIDER_ARMS
        yz=V((0,cos(a),sin(a)))
        if not (j%2):
            spider(p,a+.29,j//2)
        elif j in (1,7):
            # Two sensing leads pick up on the motor boss. Run them between
            # adjacent fixed webs, behind the rotor and clear of the tubes.
            def lead(rad):
                t=(rad-34.7)/86
                angle=a+.45-.154*t-.37*t*t
                x=96.35+2.95*max(0.,min(1.,(rad-31.)/6.))
                return V((x,rad*cos(angle),rad*sin(angle)))
            p.tube([lead(30.1+90.4*k/20) for k in range(21)],.91,'cu',8,1)
            for rad in [41,107]:
                axis=(lead(rad+1)-lead(rad-1)).normalized()
                p.cyl(lead(rad),axis,2.65,7.2,'iron',.65,12)
                p.cyl(lead(rad)+axis*2.1,axis,2.9,1.7,'zinc',.34,12)
        p.screw(yz*124+X*127,X,2.35,'zn')
    p.cyl((91,0,0),X,31,13,'dark',2,48)
    p.cyl((97,0,0),X,11,3.7,'zinc',.42,24,7.2)
    for i in range(57):
        a=i*tau/57
        if abs(cos(a))>.78:continue
        tangent=V((0,-sin(a),cos(a)))
        perp=V((0,cos(a),sin(a)))
        pt=123*X+perp*120
        p.rod(pt-tangent*1.5-X*1.1,pt+tangent*1.5+X*1.1,1.1,'dark',.03,8)

def airfoil(p,j):
    # A cambered strip folded at its leading edge, clipped tip and riveted tang.
    # Split shading on the cut edges avoids the inflated round look of wire.
    phi=tau*j/VANES
    def xyz(t,a,b):
        rr=28+(FAN_R-29)*t
        if t>.91:
            rr-=(t-.91)**2*550*(abs(a-.51)*2)**3
        ang=phi+(.305-.105*t)*(a-.5)-.22*t+.435*t*t
        # Tight initial curl directs a sliver of the glowing core towards
        # the viewer even at the flatter blade tips.
        camber=112+13*(a-.5)+4.1*sin(pi*a)+8.4*a*(1.-a)**4
        return V((camber+b*.76,rr*cos(ang),rr*sin(ang)))
    leading=[];trailing=[];last=None
    for k in range(25):
        t=k/24
        row=[xyz(t,i/7,-1) for i in range(8)]+[xyz(t,i/7,1) for i in range(7,-1,-1)]
        ids=p.verts(row)
        if k:
            for i in range(16):
                mat='temper' if i%8 else 'cu'
                if i in (1,15):mat='rubbed'
                elif i in (2,14):mat='drawn'
                p.face((last[i-1],last[i],ids[i],ids[i-1]),mat,bool(i%8))
        else:p.face(ids[::-1],'iron')
        leading.append(xyz(t,1,.2))
        trailing.append(xyz(t,.18,1))
        last=ids
    p.face(ids,'zinc')
    p.tube(leading,.95,'zinc',6,1)
    p.tube(trailing[:19],.45,'vane',5,1)
    for t in [.095,.172]:
        p.cyl(xyz(t,.62,1),X,1.35,1.1,'old_nut',.38,10)
    turbine.tab(p,xyz,j)
    if j==5:
        p.rod(xyz(.93,.25,1),xyz(.93,.75,1),1.41,'cu',.29,9)

def blower():
    c=V((0,0,FAN_Z));p=Part('Chest_Exchanger','CHEST',c)
    heater(p)
    turbine.radiator(p)
    turbine.guard(p)
    turbine.reflector(p)
    turbine.apron(p)
    p.finish()
    p=Part('Chest_Rotor','CHEST',c)
    for j in range(VANES):airfoil(p,j)
    turbine.spinner(p)
    ob=p.finish()
    for j in range(2*(B.N+1)+1):
        f=j*.5
        ob.rotation_euler.x=B.fan(B.now(f))
        ob.keyframe_insert('rotation_euler',index=0,frame=f)
    B.linear(ob)
    ob.cycles.motion_steps=3

def belly():
    from region_core_hydraulics import WAIST_B
    p=Part('Chest_Sump','CHEST')
    # A folded collector just forward of the four rams. Paired
    # side drains and the recessed service draw ring break the bottom silhouette.
    p.plate((109,0,-183),X,[(-185,6),(185,6),(128,-36),(83,-57),
        (-83,-57),(-128,-36)],47,'dark',3,9)
    cover=[(-156,-199),(156,-199),(97,-251),(-97,-251)]
    p.plate((133,0,0),X,cover,30,'ruby',4,10)
    p.plate((148,0,-220),X,slot(138,26),8,'ox',1)
    p.plate((151,0,-222),X,slot(101,16),6,'dark',1.5)
    p.plate((153,0,-232),X,rect(25,41,3),7,'iron',1.2,3,
            holes=[slot(10,22,0,-4,5)])
    p.cyl((156,0,-217),Y,3.8,43,'zinc',.4,12)
    p.rod((158,0,-249),(158,0,-227),2.5,'zn',.3)
    for s in [-1,1]:
        p.screw((154,s*50,-220),X,5,'iron',True)
        p.screw((148,s*104,-216),X,4,'old_nut',True)
        for j in range(4):p.box((115,s*(145+j*15),-197),(50,6,17),'ox',1.5,c=2.2)
        p.plate((-34,s*138,-191),Z,rect(169,75,18),32,'iron',4,7)
        p.cyl((-67,141*s,-208),Z,30,17,'dark',2,24)
        p.plate((-67,141*s,-215),-Z,rect(41,31,6),6,'ruby',1.7,3)
    for s in (-1,1):
        for q in (-1,1):
            mount=V((WAIST_B[0]*q,s*WAIST_B[1],WAIST_B[2]))
            p.cyl(mount,Z,22.5,17.4,'iron',1.59,36,16.22)
            p.cyl(mount-Z*7.13,Z,19.11,5.21,'seal',.88,32,16.63)
            p.bead(mount-Z*8.48,Z,18.36,1.2,'zinc',24,5)
    p.cyl((0,0,-196),Z,48,21,'dark',1.4,32)
    p.cyl((0,0,-204),Z,41,12,'iron',1.4,32)
    p.finish()

def cartridge(p,s,i,row):
    # Inclined two-port ferrules, on an uphill rack. The two forwardmost sockets
    # are stepped down and outboard to clear the nose at full droop.
    a=V((.22,s*.50,1.)).normalized()
    top=V((-114+44*i+row*3,s*(178+43*row+7*(i==3)),285+row*5-i*8-4*(i==3)))
    old=(i==2 and s==-1 and row==0)
    aged=(i==3 and s==-1 and row==0) or (s==1 and row==1 and i==2)
    rim='ivory' if not aged else 'transfer'
    wear=.76 if aged else .41 if (i+row+(s<0))%3 else .16
    face=len(p.f)
    p.lathe(top,a,[(-60,15.6,'dark'),(-32,16.1,'zinc'),(-28,16.1,'oil'),(-27,15,'ruby'),
      (-11,15,'ox'),(-10.4,15.6,'iron'),(-8.2,15.6,'red'),
      (-7,16.4,rim,.38),(-4,16.4,'oil'),(-3.6,16.1,rim,.09),(-2,16.6,rim,.04),
      (-.83,16.6,rim,wear),(0,15.7,rim,wear*.85),(0,12.85,'ruby',wear*.26),
      (-.75,12.2,'red',.53),(-4.85,12.2,'ox'),(-5.39,11.95,'iron'),
      (-5.86,12.08,'ox'),(-9,12,'ox'),(-11,11.5,'oil'),
      (-12,10.7,'iron'),(-14,10.7,'ox'),(-17,10.2,'oil')],'dark',36)
    seals.shade_rim(p,top,a,s,i,row,face)
    # Flat gasket compressed at the oblique port in the lid. Start from the
    # centreline intersection so that the seat protrudes only a millimetre.
    axis=V((.22,.5*s,0)).normalized()
    lat=Z.cross(axis)
    hole=top-a*((top.z-247.5)/a.z)
    last=None
    for zz,r in [(-.73,18.18),(.32,18.28),(.87,17.4),(.93,15.55),(-.6,15.51)]:
        xx=hole+Z*zz
        pts=p.verts((xx+axis*(cos(k*tau/36)*r/a.z)+lat*(sin(k*tau/36)*r) for k in range(36)))
        if last:p.bridge(last,pts,'iron' if r<18.2 else 'seal',True)
        last=pts
    if i<3:
        p.bead(top-a*9,a,15.71,.61,'grit' if old else 'oil',32,5)
    if aged or old:
        p.bead(top-a*5.61,a,11.97,.51,'grit',32,5)

    p.cyl(top-a*16.3,a,9,.96,'seal',.22,20)
    p.bead(top-a*32,a,15.66,1.08,'zinc',24,5)
    if old:
        p.bead(top-a*4.1,a,16.38,.52,'grit',28,6)
    if i<=2:
        p.cyl(top-a*20,a,15.77,3,'iron' if i%2 else 'ox',.42,24)
        p.bead(top-a*19,a,15.82,.65,'old_nut' if old else 'zinc',24,5)
    # Isolated screw holes break the broad red interior of each socket.
    u,v,a=basis(a)
    for k in range(2):
        b=i*1.4+row*.73+k*pi
        pt=top+14.25*(cos(b)*u+sin(b)*v)
        p.cyl(pt,a,1.04,.26,'oil',.065,12)
        p.cyl(pt+.17*a,a,.67,.21,'old_nut',.07,6,start=b)
    if old or aged or (i==2 and row==1):
        # A chipped arc of ivory on the upper chamfer and a hairline breach.
        phase=3.25+.42*i+row*1.31
        ray=u*cos(phase)+v*sin(phase);lat=a.cross(ray)
        scar=top+ray*14.22+a*.03
        p.tube([scar-1.59*ray,scar-1.23*ray+.6*lat,scar-.89*ray+.39*lat,
                scar+.55*lat,scar+.5*ray+.51*lat,scar+1.43*ray+.88*lat,
                scar+2.27*ray+.9*lat-.91*a,scar+2.24*ray+.36*lat-2*a],.26,'gash',6,1)
        chip(p,scar+.36*ray-.47*lat,a,3.1,1.43,.32+phase,SEED+row+32*i,'gash','zinc',3)
    if row==1 and i in (0,2):
        p.rod(top-a*7+u*16,top-a*2+u*16,.94,'dye',.15,8)

def terminal(p):
    sp=mm(B.SPARK)
    p.plate(sp-Z*22,Z,rect(49,42,8),22,'iron',2.2,4)
    p.plate(sp-Z*13,Z,rect(43,35,5),7,'oil',1,4)
    p.cyl(sp-Z*9,Z,12.45,7.6,'dark',.76,20)
    p.cyl(sp-Z*6,Z,9,8.5,'cu',1,6)
    p.cyl(sp-Z*3,Z,7,3,'grit',.6)
    p.cyl(sp-Z*1.4,Z,4,2.8,'iron',.3,16)
    for i in [-1,1]:
        p.screw(sp+V((16*i,0,-9.5)),Z,2.2,'zinc')
    p.rod(sp+V((1,-10,-10)),sp+V((.3,-4,-2)),1.05,'cu',.26,10)
    p.rod(sp+V((4,7,-12)),sp+V((2,6,-3)),1.37,'grit',.26,9)
    p.box(sp+V((22,0,-22)),(8,29,16),'seal',.94,c=2)
    for i,mat in [(-1,'ox'),(1,'rubber')]:
        p.tube([sp+V((22,i*5,-20)),(117,230+i*5,213),(121,221+i*5,208),
          (117,195+i*4,208),(112,170+i*4,198),(86,158+i*4,165)],3.1,mat,9)
    p.box((119,211,209),(9,22,10),'zinc',1)
    p.screw((123,211,209),X,2.15,'iron')

def collar():
    p=Part('Chest_Collar','CHEST')
    seat=mm(B.NECK['RED'])
    # Laminated flange with a shallow rebate and dark sealing ring. Free radius
    # 76 inside the top bearing, the turret belongs to the head.
    p.plate((0,0,207),Z,rect(246,434,24),31,'iron',3.2,7,holes=[ring2(86,56)])
    p.plate((-4,0,224),Z,rect(245,437,26),5,'seal',1,5,holes=[ring2(90,56)])
    p.plate((-1,0,229),Z,rect(244,440,31),7,'iron',1.5,6,holes=[ring2(92,56)])
    seals.race_stock()
    p.lathe(seat,Z,[(-56,92),(-33,94,'race'),(-30,94,'iron'),(-28,92,'race'),
       (-19,92,'oil'),(-18,91,'race'),(-15,91,'dark'),(-14,88,'iron'),(-9,88,'race'),
       (-7,86,'iron'),(-3,86,'race'),(-1,84,'oil'),(-1,76),(-48,76)],'dark',80,closed=True)
    seals.turntable(p)
    p.bead((0,0,251),Z,88.5,1.93,'rubber',64)
    p.cyl((0,0,247),Z,92,1,'cu',.18,64,90)
    for k in range(16):
        phi=(k+.5)*tau/16;p.screw((81*cos(phi),81*sin(phi),264),Z,2.46,'iron',False)
    p.plate((122.5,0,208),X,rect(164,24,6),5,'dark',1,1.8)
    p.plate((125,0,208),X,rect(148,19,3),3,'iron',.6,1.45,
            holes=[slot(31,4,k*37,0,5) for k in (-1,0,1)])
    for s in (-1,1):
        p.screw((126.5,63*s,208),X,3.45,'zn')
        p.box((120,s*123,213),(10,61,28),'ruby',1.55,c=4)
        for u in (99,146):p.screw((125,s*u,214),X,3,'old_nut',True)
        p.box((121,s*167,211),(9,19,17),'oil',1)
        # Captive conduits between the bearing housing and each valve bank
        for i,mat in enumerate(('rubber','seal','ox')):
            yy=96+7.5*i
            p.tube([(-95,yy*s,230),(-67,yy*s,240),(-50,(yy+2)*s,241.5),
                    (-22,(yy+5)*s,237),(13,(yy+5)*s,238.5),
                    (54,(yy+4)*s,238),(87,(yy+12)*s,236),(99,(yy+28)*s,227)],3.44,mat,9)
        for a,b in [(-57,106),(65,110)]:
            p.box((a,s*b,237),(11,35,14),'iron',1.7,axis=X,c=3)
            p.screw((a,s*(b+12),244),Z,3.1,'zn')
        p.box((86,s*164,232),(56,63,7),'dark',2,c=7)
        p.box((89,s*164,236),(43,54,4),'ruby',1.1,c=6)
        p.screw((89,s*164,238),Z,5.5,'old_nut',True)
        for u in (-15,15):p.cyl((98,s*164+u,237.6),Z,3.1,2.8,'zinc',.42,6)
    terminal(p)
    p.finish()
    for side,s in SIDES:
        p=Part('Chest_Accumulator_'+side,'CHEST')
        p.plate((-54,186*s,233),Z,rect(202,122,12),16,'dark',3,5)
        p.plate((-56,187*s,241),Z,rect(191,119,12),10,'ruby',2,5)
        p.plate((-54,187*s,246),Z,rect(187,115,11),3,'iron',.64,4)
        for row in range(BANKS//2):
            for i in range(PER_BANK):
                cartridge(p,s,i,row)
        p.box((51,s*178,227),(20,104,35),'iron',2.53,axis=X,c=9,r=4)
        p.plate((59,s*178,227),X,rect(87,27,6),6,'dark',1.56)
        for sign in [-1,1]:
            p.screw((62,s*178+sign*32,227),X,3.8,'zn',True)
        p.box((-61,244*s,233),(164,15,24),'iron',1.48,axis=Y,c=6)
        for xx in (-124,-76,-18,9):
            p.screw((xx,s*251,233),Y*s,3.9,'old_nut')
        p.rod((-140,s*250,240),(27,s*250,240),3,'zinc')
        p.finish()

def stencil(p,o,a,scale=1):
    # Upright on the rear face, red ties through each loop hold stencil islands
    # in place. The bridge through the 9 retains a narrow cream splinter.
    u,v,w=basis(a);o=V(o)
    zero=[(-4,41),(-20,41),(-30,31),(-30,-30),(-19,-41),(19,-41),(30,-30),(30,30),(19,41),
          (4,41),(4,24),(9,24),(12,20),(12,-20),(8,-24),(-8,-24),(-12,-20),(-12,20),(-9,24),(-4,24)]
    nine=[(-4,41),(-21,41),(-30,32),(-30,0),(-21,-9),(11,-9),(11,-21),(8,-24),(-24,-24),
          (-24,-41),(20,-41),(30,-31),(30,29),(20,41),(4,41),(4,25),(8,25),(11,22),(11,7),
          (-9,7),(-12,10),(-12,22),(-8,25),(-4,25)]
    for loop,x in [(zero,-37),(nine,37)]:
        p.plate(o+u*x*scale,w,[(y*scale,z*scale) for y,z in loop],.41,'transfer',.061,1.54)
    for j,(u1,v1,l,h,angle) in enumerate(((41,36,36,8,-.41),(-38,32,13,5,.76),(-43,-14,41,3.2,.56),
                      (-13,-29,13,11,1.2),(49,-14,26,4,.82),(31,22,48,2,-.86))):
        chip(p,o+u*u1*scale+v*v1*scale+w*.24,w,l,h,angle,1018+j,'ruby','old_nut',7)

def id_plate(p):
    p.plate((-79,0,-48),-X,rect(313,161,32),16,'iron',2.1,9)
    p.plate((-86,0,-48),-X,rect(299,151,29),8,'seal',2.7,10)
    p.plate((-91,0,-48),-X,rect(281,144,25),10,'red',2.4,6)
    stencil(p,(-96.16,0,-48),-X,1.22)
    for i in (-1,1):
        for j in (-1,1):
            pt=V((-96,i*110,-48+j*45))
            p.screw(pt,-X,6.35,'old_nut',True)
            if i==1 and j<0:torque(p,pt,-X,6.35,.39)
        for x in (-1,1):
            z=-48+x*86
            p.box((-87,i*133,z),(17,38,21),'iron',2,axis=X,c=4)
            p.screw((-95,i*133,z),-X,4.14,'old_nut')
            p.cyl((-90,i*106,z),Y,9.2,26,'dark',1.1,16)
        p.rod((-90,-101,-48+i*86),(-90,101,-48+i*86),6.44,'zinc',1.,20)
    chip(p,(-96,-94,-10),-X,32,12,-.43,298841)
    chip(p,(-96,105,-74),-X,27,10,-.03,298842)

def exhaust(p,pos):
    # Lip centre coincides with LIFE vent origin. The open bore continues into
    # the recessed labyrinth. No disc or rack crosses the leaving steam.
    o=mm(B.EXHAUST)-pos
    p.lathe(o,-X,[(-38,42),(-20,42,'iron'),(-18,46,'iron'),(-15,46,'zinc'),
        (-13,44,'oil'),(-13,38,'gash'),(-10,37,'old_nut'),(-8,37,'grit'),
        (-6,38,'gash'),(-3,38,'oil'),(0,35,'oil'),(0,30,'dark'),
        (-1,29,'seal'),(-8,29,'oil'),(-10,30,'seal'),(-30,30)],'dark',48,closed=True)
    p.cyl(o+X*31,-X,31,3,'seal')
    p.bead(o+X*4.1,-X,37,1.43,'gash',36)
    p.bead(o+X*16,-X,28.54,1.83,'oil',36)
    for k in range(8):
        a=(k+.5)*tau/8
        p.screw(o+X*13+V((0,41.6*cos(a),41.6*sin(a))),-X,2.95,'old_nut')
    for i in range(-2,3):
        h=(29*29-i*i*110)**.5
        p.rod(o+V((22,10*i,-h)),o+V((22,10*i,h)),1.1,'iron',.06,9)

def radiator(p):
    p.plate((-77,-47,102),-X,rect(220,113,21),17,'seal',2,5)
    p.plate((-86,-47,102),-X,rect(208,108,23),12,'ruby',1.72,8,
            holes=[slot(159-6*abs(j),10,0,j*18,7) for j in range(-2,3)])
    for j in range(21):
        p.rod((-86,-119+j*7.1,56),(-86,-119+j*7.1,149),.77,'iron',.08,6)
    for u in [-1,1]:
        p.screw((-92,-47+92*u,102),-X,4.36,'zn',True)
        p.screw((-92,-47+61*u,58),-X,3.3,'iron')
    chip(p,(-92,28,133),-X,18,4,-.4,7311)
    # Thin ribs under a separately fixed, pressed-steel rail.
    for j in range(FINS):
        y=(j-(FINS-1)*.5)*40
        fin=[(-64,144),(-55,205),(-40,221),(21,221),(58,185),(58,144)]
        if j in (0,3,4):
            k=4*(j-1)
            fin[2:3]=[(-42,218),(-36+k,220),(-30+k,213-j),(-21+k,221)]
        p.plate((0,y,0),-Y,fin,11,'ruby' if j in (2,3,5) else 'red',1.49,3.2)
        p.plate((0,y,0),-Y,[(-69,158),(-65,171),(64,171),(64,158)],20,'iron',1,3)
        p.rod((-60,y,172),(-53,y,204),2.79,'ox',.61,10)
        if j in (0,3,4):chip(p,(-29+4*(j-1),y-5.5,204),-Y,22,5,.49,841+j)
    p.rod((-34,-174,192),(-34,174,192),6,'cu',.4,16)
    p.rod((11,-166,195),(11,166,195),6,'iron',.4,16)
    for s in (-1,1):
        p.plate((0,s*147,193),s*Y,rect(100,23,6,-8*s,0),5,'ox',1,3)
        p.cyl((11,s*162,195),s*Y,9,19,'iron',1.1,16)
        p.screw((11,s*171,195),s*Y,5,'old_nut')
        p.cyl((-34,s*153,192),s*Y,7,17,'dark',1,16)
    # Rack terminates on four feet outside the smoke stream
    for s in (-1,1):
        y=s*164
        p.tube([(-73,y,95),(-81,y,149),(-63,y,202),(-37,y,228),
                (3,y,235),(33,y,231),(52,y,206),(65,y,153)],8.4,'red',16,5)
        for x,z in ((-74,117),(66,162)):
            p.box((x,y,z),(26,24,37),'iron',2,c=4)
            p.screw((x,y+12*s,z),s*Y,5,'zinc',True)
        p.cyl((-53,164*s,213),(1,0,1),9,11,'old_nut',1.,16)
        for x,z in [(31,232),(-23,232)]:
            p.cyl((x,s*151,z),Y,10.1,7,'iron',.68,16)
            p.bead((x,s*144,z),Y,8.5,.95,'zn',16)
        p.cyl((39,164*s,224),(-1,0,1),8.93,14,'iron',.74,16)
        p.cyl((-34,172*s,192),s*Y,10,11,'iron',1.,16)
        p.screw((-34,177*s,192),s*Y,6,'zinc')
    seals.handrail(p,-23,232,8.5,'red',485)
    seals.handrail(p,30,232,7.9,'ox',551)
    for y in [-138,-91,118]:p.cyl((-23,y,232),Y,8.67,20,'ruby',.76,16)
    for y in [-106,97]:p.cyl((30,y,232),Y,8.7,10,'zinc',1.1,16)

def side_grille(p,s):
    # Rounded hex access cover and deep louvres. Slats are inset well beyond
    # the surrounding return and backed by a fine guard mesh.
    a=s*Y
    def cc(pts):return [(-s*x,z) for x,z in pts]
    ext=[(-76,-59),(-76,114),(-49,152),(34,152),(77,98),(77,-90),
         (44,-115),(-20,-115)]
    p.plate((0,s*177,0),a,cc(ext),16,'iron',3,9)
    p.plate((0,s*184.3,0),a,cc(ext),6,'dark',1.46,8)
    holes=[]
    hexagon=[(-76,0),(-41,-69),(41,-69),(76,0),(41,69),(-41,69)]
    centre=V((0,0,23))
    def shaped(path,scale=1):
        return cc([(x*scale,z*scale+.132*x) for x,z in path])
    p.plate(centre+a*189,a,shaped(hexagon,1.03),7.5,'zinc',1.45,12)
    p.plate(centre+a*192,a,shaped(hexagon,.975),6,'oil',1.36,11)
    for j in range(-2,3):holes.append(shaped(slot(9.8,89-4.5*abs(j),j*18,0,8)))
    p.plate(centre+a*198,a,shaped(hexagon,.94),10.4,'ruby' if s<0 else 'iron',1.54,13,holes=holes)
    for i in range(-8,9):
        pt=centre+a*195.3+Z*(i*4.78)
        p.rod(pt-X*45-Z*5.94,pt+X*45+Z*5.94,.65,'iron',.11,6)
    for i in range(-2,3):
        pt=centre+a*197+X*(i*18)+Z*(i*2.376)
        p.rod(pt-Z*41,pt+Z*41,1.35,'iron',.24,8)
    for i in (-1,1):
        for j in (-1,1):
            pt=centre+a*203+X*(i*50)+Z*(j*27+.132*i*50)
            p.screw(pt,a,4.41,'old_nut',True)
    for xx,zz in [(-59,102),(42,118),(64,-81),(-10,-103),(-58,-59)]:
        p.screw((xx,s*187,zz),a,5.05,'zinc',True)
    chip(p,(-42,203.21*s,57),a,23,7,.57,SEED+6*s)
    chip(p,(21,203.21*s,-30),a,29,6,-.14,SEED-9*s)
    p.box((4,s*185,112),(59,11,31),'iron',2,axis=Y,c=4)
    if s<0:p.badge((4,s*190.5,112),a,45,17,'transfer',2)
    else:
        for u in (-18,18):p.screw((4+u,s*190,112),a,4,'zinc',True)
    # Removable rolled cover and paired hoses run from the bottom toward chest.
    p.plate((0,s*176,-122),a,cc([(-70,41),(-31,-32),(36,-49),(75,-22),
        (135,-16),(135,9),(66,11),(25,-11),(-15,-6),(-46,43)]),24,'iron',2,9)
    p.box((104,s*235,-127),(23,34,59),'iron',2.5,axis=X,c=6)
    p.plate((92,s*235,-127),-X,rect(33,57,5),5.1,'dark',.98,2)
    for j in range(2):
        z=-92-22*j
        p.box((-39,s*183,z),(43,28,26),'dark',2.5,c=5)
        pipe(p,(-39,s*197,z),a,(89.5,s*235,z-24),-X,
            [(-33,239*s,z-10),(-10,245*s,z-20),(17,246*s,z-26),(37,242*s,z-26)],
            7.2 if j==0 else 6.51,'rubber','zinc' if j==0 else 'old_nut')
    # The damaged outer wire braid has a short replacement crimp.
    if s<0:
        q=V((14,-246,-139))
        axis=V((1,.037,-.10)).normalized()
        p.cyl(q,axis,7.61,23,'ox',.53,20)
        for t in [-10,8]:
            p.cyl(q+axis*t,axis,8.05,3.4,'zinc',.65,20)
    p.plate((80,178*s,-132),a,rect(38,34,8),22,'ruby',2.4,4)
    for i in (-1,1):p.screw((80+i*9,s*189,-130),a,3.6,'zinc')

def pack():
    d,w,h=mm(B.PACK_SIZE)
    pos=mm(B.BACKPACK);ex=mm(B.EXHAUST)-pos
    p=Part('Pack_Boiler','CHEST',pos)
    p.plate((15,0,-10),-X,rect(w-52,h-66,47),d-30,'dark',8,13)
    p.plate((-64,0,-10),-X,rect(w-49,341,43),19,'iron',3.2,10,
            holes=[ring2(40,36,(-ex.y,ex.z+10))])
    p.plate((-73,0,-12),-X,rect(341,337,38),7,'dark',2.1,8,
            holes=[ring2(41,36,(-ex.y,ex.z+12))])
    for side,s in SIDES:
        side_grille(p,s)
        p.plate((21,s*156,-124),s*Y,rect(119,137,23),22,'dark',4,7)
    p.plate((7,0,-184),Z,rect(120,294,34),25,'iron',2.7,8)
    p.plate((5,0,-197),-Z,rect(90,233,23),9,'dark',2.1,6,
       holes=[slot(58,6,0,12*j,4) for j in range(-8,9)])
    p.finish()
    p=Part('Pack_09','CHEST',pos)
    id_plate(p);p.finish()
    p=Part('Pack_Sink','CHEST',pos)
    exhaust(p,pos);radiator(p);p.finish()

def build():
    import region_core_paint
    region_core_paint.apply(panel_profile, fasteners, LATCH_INSET, bench.materials())
    steel.screw_stock()
    turbine.finishes()
    frame()
    blower()
    for side,s in SIDES:leaf(side,s)
    belly()
    collar()
    pack()
    import region_core_running as gear
    gear.pelvis()
    import region_core_hydraulics
    region_core_hydraulics.build()
    for side,s in SIDES:
        gear.thigh(side,s)
        gear.shin(side,s)
        gear.boot(side,s)
