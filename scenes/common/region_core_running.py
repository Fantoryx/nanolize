"""Lower castings of RED. All lengths in mm. Leg -Z points toward the
next pivot, +X is the knee pole, and the tread undersides sit at boot Z=0.
The knee's posterior wedges are relieved for the 125 degree tuck at 384.
"""
import base as B
from region_core_parts import Part, mm, X,Y,Z, V,Q, rect,slot,ring2,basis,spline
from region_core_service import flare,chip,crown
from region_core_hydraulics import WAIST_A,ANKLE_A,ANKLE_B,FEED_A,FEED_B
from math import sin, cos, pi, tau, tanh
import random

SEED=19237
GROOVES=10
KNEE_RIBS=14
AXLE=1000*B.ANKLE['RED']
HEEL=-1000*B.ANKLE_BACK
HIP_SPLINES=16
JUMPER_HZ=120
JUMPER_FREQ=6.7
JUMPER_LIMIT=.137
JUMPER_DAMP=.39

def side_shape(points,s):
    return [(-x*s,h) for x,h in points]

def comb(p,o,r,depth,n,m='dark'):
    for j in range(n):
        a=j*tau/n
        u=V((cos(a),sin(a),0))
        p.rod(V(o)+u*r-Z*depth*.5,V(o)+u*r+Z*depth*.5,2.1,m,.3,6)

def cast(p,o,axis,r,m='iron',screw_m='old_nut',n=6,feed=False):
    o=V(o);u,v,w=basis(axis)
    p.cyl(o,w,r,5.5,m,1.26,32)
    p.cyl(o+w*3,w,r*.63,4.56,'oil',.77,28)
    p.cyl(o+w*5,w,r*.48,4,'zinc',1,12)
    if not feed:p.screw(o+w*6,w,r*.24,screw_m)
    for i in range(n):
        a=tau*(i+.5)/n
        p.screw(o+w*2.5+(u*cos(a)+v*sin(a))*(r*.815),w,r*.085,screw_m)

def pelvis():
    x,_,h=mm(B.PELVIS_SIZE['RED'])
    p=Part('Pelvis_Keel','PELVIS')
    # Central weldment, lower access box and scarred front sump plug.
    p.plate((0,0,0),X,[(-120,51),(-106,78),(106,78),(120,51),(103,-21),
                  (61,-77),(-61,-77),(-103,-21)],x-62,'dark',6,12)
    p.plate((60,0,0),X,[(-122,63),(-102,81),(100,81),(119,63),(94,-44),
            (64,-73),(-68,-73),(-103,-44)],53,'ruby',5,9)
    p.plate((92,0,2),X,rect(166,136,35),20,'ox',4,9)
    p.plate((103,0,1),X,rect(150,122,32),17,'red',2.74,9)
    p.plate((111,0,-2),X,rect(108,66,20),7,'ruby',1.64,5)
    p.plate((114,0,-3),X,slot(75,39),6,'iron',1.64)
    p.badge((117.1,0,-3),X,48,19,'transfer')
    p.box((-93,0,9),(47,216,h-35),'ruby',4,axis=X,c=27,r=8)
    p.plate((0,0,-71),-Z,rect(154,109,20),23,'iron',3.1,7)
    p.plate((0,0,-83),-Z,rect(127,82,15),13,'dark',2,5,
         holes=[slot(76,7,0,t*13,5) for t in (-1,0,1)])
    p.cyl((0,0,71),Z,96,18,'iron',3,48)
    # Cut the four swivel wells into the flat top casting so that the spherical
    # piston feet can turn freely even at 36 degrees from vertical.
    wells=[ring2(18.72,32,(q*WAIST_A[0],s*WAIST_A[1])) for q in (-1,1) for s in (-1,1)]
    p.plate((0,0,82.2),Z,ring2(92.86,56),6.6,'dark',.74,holes=wells)
    p.bead((0,0,81),Z,91,2.1,'zinc',36)
    p.cyl((0,0,91),Z,44,23,'oil',1.4,32)
    for sign in (-1,1):
        for sign2 in (-1,1):
            mount=V((WAIST_A[0]*sign2,sign*WAIST_A[1],WAIST_A[2]))
            p.cyl(mount-Z*7.3,Z,23.52,15.5,'iron',1.,36,20.26)
            p.cyl(mount-Z*.93,Z,23.13,4.15,'seal',.77,36,20.51)
            p.bead(mount+Z*.94,Z,22.39,.98,'zinc',32,6)
            p.cyl(mount-Z*10.4,Z,23.81,4.1,'ox',1.,32,19.9)
            p.screw((111,sign*44,45*sign2),X,5.72,'old_nut',True)
            p.screw((-117,sign*67,31*sign2),-X,6.03,'iron',True)
        p.plate((0,sign*96,0),sign*Y,rect(149,115,33),32,'iron',4,7)
        p.cyl((0,sign*106,0),sign*Y,66,35,'seal',4,32)
        p.cyl((0,sign*115,0),sign*Y,65,12,'zinc',2,36)
        p.cyl((0,sign*121,0),sign*Y,61,12,'iron',1,36)
        p.cyl((0,sign*131,0),sign*Y,48,18,'dark',2,32)
        p.box((-79,sign*91,54),(72,54,51),'red',3.33,c=10)
        for xx in (-81,72):p.screw((xx,sign*91,78),Z,6,'old_nut',True)
        p.screw((96,sign*90,31),X,6,'zn',True)
        # A clevis for the paired return line.
        p.box((-119,sign*83,-16),(18,41,46),'iron',2.5,axis=X,c=7)
    chip(p,(111.52,27,-44),X,27,8,.36,SEED)
    chip(p,(111.52,-48,21),X,45,10,-.66,SEED+31)
    p.finish()
    # Side-mounted reservoir on the racket side, additional to the central casting.
    p=Part('Pelvis_Auxiliary','PELVIS')
    p.plate((-93,-126,48),-Y,[(-39,-26),(-28,31),(30,32),(54,6),(4,-27)],75,'iron',3,7)
    p.plate((-91,-142,61),-Y,[(-43,-27),(-34,28),(32,32),(53,11),(26,-27)],69,'red',3.7,6)
    p.box((-124,-147,58),(17,71,51),'ruby',2.5,axis=X,c=6)
    p.box((-129,-147,57),(10,59,42),'ox',2.4,axis=X,c=8)
    p.plate((-92,-176.6,69),-Y,rect(56,23,4),2,'ruby',.45)
    p.plate((-92,-177.62,69),-Y,rect(39,10,1),.28,'transfer',.093)
    for i in range(2):
        p.screw((-114+i*54,-175,52),-Y,4.23,'zinc',True)
    p.finish()

def hip_drum(p,s):
    # The axis through this drum is carried by THIGH. The deep inner cup nests
    # in the spherical knuckle which is free to roll in the pelvic casting.
    a=s*Y
    prof=[(-55,27),(-45,42),(-35,53),(-23,58),(-10,61),(1,62),(17,62),
        (26,60,'iron'),(32,55,'dark'),(35,52,'zinc'),(36,49,'iron')]
    p.lathe((0,0,0),a,prof,'dark',32)
    p.cyl((0,s*37,0),a,52,7,'ox',1.63,32)
    crown(p,(0,s*40,0),a,49,12,'iron',36)
    p.bead((0,s*48,0),a,43.6,2.64,'old_nut',32)
    p.cyl((0,s*51,0),a,35,6,'oil',1.,32)
    p.cyl((0,s*56,0),a,29,7,'zinc',1.6,12)
    p.cyl((0,s*61,0),a,19,5,'ruby',1,20)
    p.screw((0,s*63,0),a,10,'iron',True)
    for j in range(6):
        p.screw((39*cos(tau*j/6),s*50,39*sin(tau*j/6)),a,3.6,'zn')
    p.cyl((0,0,-62),Z,35,60,'rod',1.8,24)
    p.cyl((0,0,-64),Z,45,19,'iron',1.4,28)
    p.bead((0,0,-56),Z,43,2,'oil')
    p.cyl((0,0,-84),Z,46,14,'dark',2,28)
    p.cyl((0,0,-98),Z,51,19,'iron',1.5,28)
    comb(p,(0,0,-96),50,12,HIP_SPLINES,'zinc')

def service_loop(p):
    # Two fixed swages carry a short external jumper on the racket thigh.
    # Swing the free, stiff arc about the line between the exits. Thus both
    # ends stay put and the cut length of the braid stays constant.
    a=flare(p,(-22,-95,-192),-Y,5.83,'old_nut')
    b=flare(p,(-48,-74,-151),(-.38,-.925,0),5.83,'old_nut')
    p.cyl((-22,-101,-192),Y,17.8,12,'iron',1.6,24)
    p.cyl((-22,-108,-192),Y,15.1,7,'red',1.1,16)
    p.cyl((-22,-114,-192),Y,11.51,7.2,'old_nut',.75,6)
    p.bead((-22,-120,-192),Y,7.15,1.26,'zinc',16)
    axis=V((-.38,-.925,0)).normalized()
    p.cyl(b-axis*13,axis,10.62,7.9,'iron',.8,6)
    p.cyl(b-axis*6.75,axis,8.65,6,'zinc',.53,14)
    cable=Part('Thigh_ServiceLoop_R','THIGH_R',a)
    route=[a,(-24,-142,-197),(-44,-151,-213),(-90,-150,-235),
               (-123,-145,-239),(-143,-138,-227),(-147,-133,-206),
               (-133,-122,-164),(-110,-116,-144),(-76,-109,-145),b]
    cable.tube([V(pt)-a for pt in route],5.83,'rubber',14,6)
    # Anti-chafe sleeve over the return, ending just short of the lower bend.
    spine=spline([V(pt)-a for pt in route],12)
    for j in range(78,102,2):
        d=(spine[j+1]-spine[j-1]).normalized()
        cable.bead(spine[j],d,6.63,1.55,'seal',12,5)
    for j in (2,7):
        d=(V(route[j+1])-V(route[j-1])).normalized()
        pt=V(route[j])-a
        cable.cyl(pt,d,8.7 if j==7 else 7.6,10.7,'iron',.71,16)
        cable.bead(pt+d*2.7,d,8.46 if j==7 else 7.48,.8,'zinc',16)
        cable.cyl(pt-Y*7,d,2.81,12,'old_nut',.52,8)
    loop=cable.finish()
    axis=(b-a).normalized()
    middle=V((-113,-137,-195))
    radius=(middle-a)*.001
    sweep=axis.cross(radius)
    # Sample on an absolute lattice for the same pre-roll through the replay.
    # Torque uses the acceleration the line would have if it were rigid.
    # Integrate the spring and its damping at twice the sampling frequency.
    hz=JUMPER_HZ
    w=tau*JUMPER_FREQ
    t0=int((B.now(0)-1.)*hz)-2
    t1=int(B.now(B.N+1)*hz)+3
    def fixed(j):
        tr,q=B.pose('RED',j/hz)['THIGH_R']
        return tr+q@(middle*.001),q@sweep
    states=[fixed(j) for j in range(t0-1,t1+2)]
    angle=velocity=0.
    angles=[]
    down=-Z*9.81
    for i in range(1,len(states)-1):
        centre,tangent=states[i]
        acceleration=((states[i+1][0]-centre)-(centre-states[i-1][0]))*(hz*hz)
        torque=(down-acceleration).dot(tangent)/sweep.length_squared
        limit=w*w*JUMPER_LIMIT
        torque=limit*tanh(torque/limit)
        for tick in range(2):
            velocity+=(torque-w*w*angle-2*JUMPER_DAMP*w*velocity)/(2*hz)
            angle+=velocity/(2*hz)
        angles.append(angle)
    def sample(f):
        x=B.now(f)*hz-t0
        j=int(x)
        theta=angles[j]+(x-j)*(angles[j+1]-angles[j])
        return f,a*.001,Q(axis,theta)
    B.keyposes(loop,(sample(i/2) for i in range(2*(B.N+1)+1)))
    loop['peak_travel_deg']=round(max(abs(v) for v in angles)*180/pi,3)
    loop['fixed_ends_mm']=list(a)+list(b)

def thigh(side,s):
    l=B.THIGH['RED']*1000
    p=Part('Thigh_Link_'+side,'THIGH_'+side)
    a=s*Y
    hip_drum(p,s)
    # Forked shin socket. Leave space behind the knee during the scissor.
    p.plate((6,0,-204),-Y,rect(97,232,27),100,'iron',4,9)
    p.cyl((0,0,-l+111),Z,37,97,'dark',3,28)
    p.cyl((0,0,-l+102),Z,43,36,'zinc',3,28)
    p.cyl((0,0,-l+101),Z,44,21,'iron',1.9,28)
    p.cyl((0,0,-l+77),Z,36,12,'oil',1.4,28)
    p.bead((0,0,-l+88),Z,40,2,'old_nut',24,6)
    p.cyl((0,0,-l+52),Z,29,45,'rod',2,24)
    for q in [-1,1]:
        p.plate((2,q*41,-l),-Y,[(-19,4),(-17,54),(-12,82),(20,81),(35,30),(33,4)],15,'iron',2.25,5)
        p.screw((3,49*q,-l+65),q*Y,6.5,'zn',True)
        p.cyl((-29,q*38,-306),Z,7,38,'old_nut',1.1,12)
    p.finish()
    p=Part('Thigh_Plate_'+side,'THIGH_'+side)
    body=[(-58,-271),(-75,-233),(-73,-151),(-39,-111),(27,-101),
          (67,-139),(75,-216),(57,-272),(25,-303),(-32,-301)]
    p.plate((0,0,0),-Y,body,123,'ruby',6.2,14)
    front=[(8,-106),(27,-99),(71,-108),(100,-166),(94,-229),(68,-271),(38,-299),
           (12,-301),(30,-256),(48,-176)]
    enamel='ivory' if s>0 else 'casing'
    p.plate((0,0,0),-Y,front,144,enamel,4.7,9)
    p.plate((75,0,-188),X,rect(128,125,29),48,enamel,4,11)
    p.plate((99.15,0,-184),X,rect(92,100,20),2,'oil',.74,6)
    p.plate((99.65,0,-184),X,rect(87,95,18),6.7,'casing' if s<0 else 'ivory',2.6,7)
    p.plate((102,0,-199),X,rect(48,37,7),7,'ox',1.16)
    p.plate((106,0,-199),X,rect(30,12,1),.76,'transfer',.225)
    for y in (-31,31):
        p.screw((103,y,-216),X,3.42,'zinc' if s*y>0 else 'old_nut')
    p.box((83,0,-132),(20,75,31),'dark',2.78,c=4)
    p.plate((94,0,-145),X,rect(71,28,6),13,enamel,1.75)
    for q in [-1,1]:
        p.screw((100,24*q,-144),X,4,'iron',True)
        p.screw((98,47*q,-222),X,5.2,'zn',True)
        p.screw((61,q*72,-140),Y*q,5.26,'old_nut',True)
        p.screw((49,q*72,-253),Y*q,4.82,'old_nut',True)
    p.plate((0,-s*60,0),-a,side_shape([(-48,-156),(12,-151),(33,-204),(1,-258),(-34,-239)],-s),10,'ox',2.1,6)
    p.cyl((-13,-s*67,-193),a,34,9,'dark',2,28)
    p.plate((-13,-s*72,-193),-a,rect(44,13,2.5),1.3,'transfer',.39)
    # Outboard drive cover. One machine screw has lost the inspection paint.
    access=[(-73,-166),(-35,-132),(7,-135),(38,-178),(27,-245),(-6,-276),(-60,-244),(-79,-207)]
    p.plate((0,61*s,0),a,side_shape(access,s),12,'oil',3.1,7)
    p.plate((0,69*s,0),a,side_shape(access,s),13,'red',3.5,7)
    p.cyl((-22,s*76,-192),a,40,12,'ox',2.6,32)
    p.plate((-22,83*s,-192),a,rect(64,74,14),11,'iron',1.8,5)
    p.cyl((-22,89*s,-192),a,27,7,'seal',1.4,24)
    p.cyl((-22,93*s,-192),a,23,6,'ruby',1.3,24)
    for x,z in [(-49,-222),(7,-223),(-50,-161),(7,-162)]:
        p.screw((x,s*88,z),a,3.1,'zn')
    for x,z in [(-27,-145),(22,-187),(-8,-255),(-61,-234)]:
        p.screw((x,s*75,z),a,4.8,'old_nut',True)
    if s<0:
        service_loop(p)
        chip(p,(68,-72.1,-166),a,38,9,-1.09,SEED+3)
    else:
        p.cyl((-22,100,-192),a,13,12,'iron',1.22,6)
        p.screw((-22,105,-192),a,7,'zn')
        p.cyl((-50,78,-158),a,9,9,'dark',1,20)
        p.screw((-50,82,-158),a,4.38,'zn')

        chip(p,(48,72.1,-183),a,49,15,-1.34,SEED+804)
    p.rod((-67,s*52,-151),(-63,s*52,-257),7,'iron',1.,16)
    chip(p,(103.04,11,-173),X,39,9,.79,SEED+42*s)
    p.finish()

def knee(side,s):
    p=Part('Knee_'+side,'SHIN_'+side)
    # Horizontal axle and concentric reduction gears
    p.cyl((0,0,0),Y,57,102,'dark',2.69,36)
    p.cyl((0,0,0),Y,57.8,31,'iron',2.21,36)
    for q in [-1,1]:
        a=q*Y
        p.cyl((0,q*44,0),Y,56,11,'zinc',1.5,32)
        p.bead((0,q*46,0),Y,55.7,2.45,'oil',32,6)
        p.cyl((0,q*54,0),Y,54,14,'iron',2,36)
        p.cyl((0,q*61,0),Y,48,6,'ox',1.84,32)
        cast(p,(0,q*65,0),a,42,'dark','old_nut',8)
        p.bead((0,q*70,0),Y,26,1.34,'cu',32)
        p.cyl((0,q*74,0),a,18,8,'iron',1.75,24)
        p.screw((0,q*78,0),a,8,'zn',True)
        for k in range(KNEE_RIBS):
            angle=tau*k/KNEE_RIBS;d=X*cos(angle)+Z*sin(angle)
            p.rod(d*56+a*9,d*56+a*29,2.25,'old_nut' if k==5 else 'iron',.14,6)
    # Bracket mated to a domed ivory kneecap. Clean grease nipple on the
    # left leg, oil-blackened fitting with a short drip on the right leg.
    p.plate((34,0,-22),X,rect(104,126,25),44,'dark',3.4,8)
    p.cyl((50,0,-12),X,57,24,'iron',2.4,36)
    p.cyl((61,0,-12),X,61,23,'red',3.5,36)
    p.cyl((71,0,-12),X,54,7,'ox',1.4,36)
    p.bead((73,0,-12),X,51,2.3,'zinc',32,6)
    p.bead((74,0,-12),X,48.5,2.82,'seal',32,6)
    crown(p,(74,0,-12),X,46.8,15,'ivory',36)
    for i in range(4):
        ang=.516+.5*pi*i
        o=V((88.73,26*cos(ang),-12+26*sin(ang)))
        p.cyl(o,X,2.32,1.31,'grit' if i==1 and s>0 else 'old_nut',.38,8)
    p.cyl((89,0,-12),X,8,2.45,'grit' if s<0 else 'old_nut',.68,20)
    p.screw((89.75,0,-12),X,5.54,'iron')
    chip(p,(89.04,7,-20),X,28,6,-1.33,SEED+731*s)
    for q in (-1,1):
        p.plate((0,q*51,0),q*Y,side_shape([(32,27),(60,13),(61,-41),(32,-57),(12,-30)],q),11,'ruby',2,6)
        p.screw((46,q*56,-23),q*Y,5.3,'zn',True)
    o=V((16,s*63,-41));n=V((0,s*.88,-.47)).normalized()
    p.cyl(o,n,8,12,'zinc',.91,6)
    p.cyl(o+n*7,n,5.62,5,'old_nut',.76,10)
    p.cyl(o+n*11,n,4.33,4,'oil' if s<0 else 'zinc',1.27,12)
    if s<0:
        p.bead(o+n*4,n,7.25,1.76,'grease')
        p.tube([o+n*5+X,o+n*7-Z*2,o+n*7-Z*5,o+n*7-Z*6.6],1.7,'grease')
    p.finish()

def swivel(p,pt,a):
    # Swaged pin, hex union, hardened ball. The smaller crimp follows the hose.
    p.cyl(pt-a*18,a,13.3,10,'iron',1.3,18)
    p.cyl(pt-a*16,a,13.55,7.2,'old_nut',.79,6)
    p.cyl(pt-a*10,a,10,7,'seal',.78,18)
    p.bead(pt-a*10,a,9.94,1.12,'zinc',16,5)
    p.lathe(pt,a,[(10.6*sin(k*pi/14),10.6*cos(k*pi/14)) for k in range(-6,7)],'iron',18)

def shin(side,s):
    knee(side,s)
    l=B.SHIN['RED']*1000
    p=Part('Shin_Housing_'+side,'SHIN_'+side)
    a=s*Y
    p.plate((0,0,0),-Y,[(-19,-53),(-22,-139),(41,-153),(42,-51)],
            80,'iron',3.4,6)
    # The rear edge is relieved at the top for the return stroke.
    pan=[(-31,-79),(22,-72),(64,-95),(83,-152),(64,-185),(6,-211),(-51,-226),(-70,-206),(-66,-149)]
    p.plate((0,0,0),-Y,pan,128,'ruby',6,12)
    p.box((0,0,-207),(85,81,58),'dark',4,c=14,r=5)
    p.plate((0,0,0),-Y,[(-61,-174),(2,-145),(6,-220),(21,-243),(-17,-271),
                          (-48,-254),(-65,-222)],86,'red',3.2,9)
    # Swept toe guard, two cheeks with the transfer numbers and plug socket
    front=[(19,-85),(54,-87),(86,-108),(94,-144),(87,-179),(44,-211),
           (12,-225),(4,-195),(44,-156),(35,-114)]
    p.plate((0,0,0),-Y,front,110,'casing',4,8)
    p.plate((85,0,-143),X,rect(131,91,22),27,'ox',3,5)
    p.plate((98,0,-144),X,rect(120,84,23),12,'casing',2.64,6)
    p.badge((104.09,0,-143),X,69,24,'transfer',1 if s>0 else 0)
    for q in (-1,1):
        p.screw((104,q*42,-158),X,5,'zinc',True)
        p.rod((58,q*59,-102),(73,q*59,-131),4.6,'old_nut',.5)
        p.cyl((0,q*56,-151),Y,59,25,'iron',2.71,32)
        p.cyl((0,q*70,-151),Y,56,9,'seal',2,32)
        p.plate((-2,q*74,-148),q*Y,rect(105,108,22),15,'casing',3,9)
        p.plate((-2,q*81.54,-148),q*Y,rect(88,71,17),1.5,'dark',.55,4)
        p.plate((-2,q*82,-148),q*Y,rect(83,66,15),5.2,'casing',1.42,4)
        if q==s:
            p.badge((-2,q*84.72,-148),q*Y,62,19,'transfer',2 if s>0 else 1)
        else:
            # Inboard service caps are unlabelled. The raised black plugs
            # cover their drain eyes, off centre to favour the outside tilt.
            for j in (-1,1):
                p.cyl((15*j,q*84.6,-152),q*Y,8,3,'oil',1.14,20)
                p.screw((15*j,q*85,-152),q*Y,4.4,'iron')

        for t in (-1,1):p.screw((-1,q*81.35,-148+41*t),q*Y,4.2,'old_nut',True)
        for t in (-1,1):p.screw((30*t,q*84.6,-129),q*Y,3.3,'iron')
        # Twin lower damper eyes separated from the hinged service panel
        pt=V((ANKLE_B[0],q*ANKLE_B[1],ANKLE_B[2]))
        p.plate((0,q*53,0),-Y,[(-4,-191),(23,-184),(29,-213),(21,-222),
                               (-3,-219)],19,'iron',2.1,3)
        p.cyl(pt,Y,15.2,27,'dark',1.5,24)
        p.cyl(pt+q*Y*12,Y,11.6,8,'ruby',1.32,20)
        p.screw(pt+q*Y*16.1,q*Y,6.04,'zn',True)
    p.plate((-60,0,-177),-X,rect(122,96,21),23,'ruby',3.8,9)
    p.plate((-71,0,-181),-X,rect(104,71,17),12,'iron',2.8,5,
            holes=[slot(69,6,0,12*k,5) for k in range(-1,2)])
    if s>0:
        for q in [-1,1]:p.screw((-77,q*42,-181),-X,4,'zn')
    p.box((-33,0,-230),(46,83,40),'ox',3.3,c=11)
    anchor=V(FEED_B);anchor.y*=s
    p.box(anchor-a*28+Z*3,(39,24,35),'dark',2.76,c=7)
    swivel(p,anchor,a)
    if s<0:
        p.plate((-57.3,0,-231),-X,rect(72,24,1.5),1.1,'ivory',.38)
        # The colour runs around the shank on a broad abraded field, stencilled
        # before the guard was bolted on. Rivet heads have kept a little paint.
        p.plate((-77.32,0,-182),-X,rect(97,61,15),1.02,'ivory',.21,6,
                holes=[slot(72,7,0,j*12+1,6) for j in (-1,0,1)])
        for yy in (-41.8,41.8):
            p.screw((-77.9,yy,-181),-X,3.6,'ox')
        chip(p,(-77.9,-17,-203),-X,31,8,.03,SEED+41,'ruby','gash')
        chip(p,(-77.9,12,-159),-X,25,4,-.04,SEED+42,'gash','rod')
        chip(p,(-57.91,17,-229),-X,26,6,-1.2,SEED-82)
    chip(p,(104.13,-19,-119),X,32,10,-.4,SEED+162*s)
    chip(p,(15,s*84.66,-130),a,28,7,-.52,SEED+622*s)
    p.finish()
    p=Part('Shin_Strut_'+side,'SHIN_'+side)
    # Oil-swept plunger between shank and ankle universal.
    p.lathe((0,0,-l),Z,[(1,14),(32,15,'iron'),(40,16,'zinc'),(47,17,'oil'),
        (48,18,'rod'),(119,21,'dark'),(124,28,'iron'),(137,28,'dark'),(194,27)],'dark',28)
    p.cyl((0,0,-l+145),Z,32,37,'iron',2.22,24)
    p.bead((0,0,-l+124),Z,28.6,1.54,'oil',24,6)
    p.cyl((0,0,-l+158),Z,34,12,'ruby',1.5,28)
    p.cyl((0,0,-l+112),Z,27,10,'zinc',1,24)
    p.cyl((0,0,-l+49),Z,18.52,4,'old_nut',.65,24)
    # Bronze wiper and two dusty bands along the end of the polished stroke
    for z,r,mat in [(55,18.7,'grease'),(84,19.87,'iron'),(98,20.38,'cu')]:
        p.bead((0,0,-l+z),Z,r,.88,mat,24,5)

    p.rod((-19,0,-l+61),(-22,0,-l+144),3.19,'zinc')
    # Spherical socket. Its axle is fixed to the boot, the rocker swings
    # about it in pitch and yaw. Reserve four mm for the wiper at each cheek.
    p.lathe((0,0,-l),Z,[(31*sin(k*pi/18),31*cos(k*pi/18)) for k in range(-8,9)],'iron',24)
    p.finish()

def tread(side,s):
    l,w,h=mm(B.BOOT_SIZE['RED'])
    p=Part('Boot_Tread_'+side,'BOOT_'+side)
    # The carrier tread is 40 mm. Asymmetry records wear of each outside heel.
    top=[(-165,-38),(-144,-61),(-90,-70),(-37,-70),(-11,-65),(30,-64),
         (93,-70),(137,-70),(165,-45),(165,43),(140,68),(95,70),(56,67),
         (9,62),(-68,69),(-131,65),(-157,49),(-165,27)]
    p.plate((0,0,27.5),Z,[(x,-s*y) for x,y in top],25,'gum',4.6,8)
    p.plate((0,0,38),Z,rect(l-8,w-6,27),4,'gum',1.4,8)
    p.plate((0,0,41),Z,rect(l-13,w-10,24),4,'seal',1,7)
    # Eleven interlocking chevrons make ten deep drainage grooves and a flat
    # support. The first and last are clipped back, one side ground further.
    rng=random.Random(SEED+57*s)
    pitch=(l-14.)/(GROOVES+1)
    for i in range(GROOVES+1):
        xx=-l*.5+6+(i+.5)*pitch
        a=pitch*.5-rng.uniform(1.51,1.95)
        b=[49,58,63,64,62,58,57,60,65,63,52][i]
        jut=6 if i<5 else -6
        if not i:
            loop=[(-a,-16),(-a+11,-b+5),(a-2,-b),(a+3,3),(a-2,b),(-a+6,b-11),(-a,21)]
        elif i==GROOVES:
            loop=[(-a,-b),(a-4,-b+5),(a+1,-24),(a+1,27),(a-9,b-6),(-a,b),(-a-6,0)]
        else:
            prev=6 if i<=5 else -6
            loop=[(-a,-b),(a,-b),(a+jut,0),(a,b),(-a,b),(-a+prev,0)]
        p.plate((xx,0,8.5),Z,[(x,-s*y) for x,y in loop],17,'gum',2.3,4)
        if i not in (0,GROOVES):
            for q in (-1,1):
                # Worn witness moulding inside the wall of the channel
                p.cyl((xx-1,q*(b-1),9),q*Y,2.15,2,'rubber_dirt',.49,9)
    p.finish()

def clevis(p,s):
    hp=V((HEEL,0,AXLE))
    # One pitch axle lives in the foot. The central rocker is on the shin.
    for q in [-1,1]:
        a=q*Y
        pt=hp+a*45
        p.plate((0,q*51,0),a,side_shape([(-74,58),(-54,112),(-45,128),
            (-17,134),(12,89),(14,61)],q),12,'dark',2.2,5)
        p.lathe(hp,a,[(30,13),(35,16),(45,16),(45,2),(32,2),(31.7,5),(30.4,10)],'iron',24,closed=True)
        p.bead(hp+a*35.5,a,15.5,1.5,'dark',24)
        p.cyl(pt+a*4,a,26.7,10,'ox',1.7,28)
        cast(p,pt+a*10,a,25,'iron','zn',5,feed=(q==s))
        p.bead(pt+a*13,a,22.6,1.55,'old_nut',24,5)
        if q==s:swivel(p,hp+a*FEED_A[1],a)
        # Ankle ram clevis bore coincides with the fixed part of ANKLE_A
        ram=hp+V((ANKLE_A[0],ANKLE_A[1]*q,ANKLE_A[2]))
        p.plate((0,q*54,0),a,side_shape([(-6,71),(6,121),(19,129),(31,121),(40,66)],q),15,'ruby',2.5,6)
        p.cyl(ram,a,15.4,21,'iron',1.22,22)
        p.screw(ram+a*10,a,7,'old_nut',True)
    p.box((-27,0,69),(92,93,23),'iron',2.4,c=12)

def heel(p,s):
    # A triangular grind across the outer corner shortens the heel on its
    # outboard side. Low machined block carries the rolling hinge above it.
    upper=[(-159,-24),(-126,-62),(-88,-62),(-69,-47),(-69,46),
           (-86,60),(-142,60),(-159,43)]
    p.plate((0,0,79),Z,[(x,-s*y) for x,y in upper],57,'ruby',4.4,7)
    p.plate((-113,0,105),Z,rect(76,102,18),23,'red',3,9)
    p.plate((-118,0,114),Z,rect(53,71,14),11,'ox',2,7)
    p.box((-114,0,119),(21,59,2),'iron',.45,c=5)
    for i in [-1,1]:
        p.screw((-113,i*41,116.4),Z,4.45,'old_nut')
    p.box((-156,2,78),(8,72,39),'iron',1.5,axis=X,c=8)
    for q in [-1,1]:
        p.screw((-160,q*22,77),-X,4.66,'zn',True)
    p.plate((-156,0,54),-X,rect(78,16,4),10,'oil',1.42)
    chip(p,(-160.1,18,86),-X,24,6,-.3,SEED+15*s,'gash','rod')

def toe(p,s):
    # Clearance under the shank at its deepest flex comes from the sloping toe.
    outline=[(4,53),(11,68),(39,74),(68,83),(111,89),(144,83),(162,76),
             (158,51),(134,46),(32,46)]
    p.plate((0,0,0),-Y,outline,105,'dark',3.1,7)
    p.plate((77,0,73),Z,rect(108,117,22),18,'ruby',3.5,9)
    p.plate((111,0,82),Z,rect(94,123,19),22,'red',4.5,8)
    p.plate((154,0,71),X,rect(99,36,9),19,'iron',2.81,6)
    p.plate((162,0,69),X,rect(88,29,6),4.8,'zinc',1.48,3.4)
    for q in (-1,1):
        p.screw((164,q*28,70),X,4.1,'oil',True)
        p.screw((90,q*44,92),Z,3.72,'iron',True)
        p.rod((71,q*50,86),(41,q*48,79),3.1,'old_nut')
    p.box((105,0,93),(43,70,5),'red',1.1,c=12,r=3)
    p.cyl((112,0,94),Z,8,5,'dark',.95,24)
    p.cyl((112,0,96),Z,6.3,3,'zinc',.87,6)
    p.plate((57,0,82),Z,rect(38,79,9),12,'iron',2.4,6,
            holes=[slot(5,42,x,0,4) for x in (-8,0,8)])
    for j in range(3):p.rod((164.5,-8,61+j*6),(164.5,8,61+j*6),.63,'oil',.1,6)
    chip(p,(164.55,12,76),X,29,6,.48,SEED+9*s,'iron','rod')
    chip(p,(135,0,93.1),Z,26,9,-.54,SEED+11*s,'grit','rod')

def boot(side,s):
    tread(side,s)
    p=Part('Boot_Casting_'+side,'BOOT_'+side)
    p.plate((-2,0,49),Z,rect(318,127,23),14,'dark',2.3,7)
    p.plate((-2,0,56),Z,rect(311,122,26),11,'iron',1.7,4.5)
    clevis(p,s)
    toe(p,s);heel(p,s)
    for q in [-1,1]:
        a=q*Y
        rail=[(-128,54),(-118,92),(-87,98),(-71,94),(-44,68),(34,74),
              (62,86),(103,87),(134,67),(133,52),(60,45),(-85,46)]
        p.plate((0,q*57,0),a,side_shape(rail,q),18,'ruby',2.54,5)
        buckle=[(-79,47),(-93,67),(-71,82),(-22,89),(0,67),(-7,47)]
        p.plate((0,q*62,0),a,side_shape(buckle,q),13,'red',2.4,4)
        p.plate((-47,69*q,66),a,rect(41,18,4),2,'ox',.53)
        p.plate((-47,70*q,66),a,rect(30,12,3),.37,'transfer',.13)
        p.plate((84,65*q,67),a,rect(52,27,8),6,'red',1.24,4)
        for x,z in [(-107,71),(-13,63),(32,58),(88,67),(120,62)]:
            p.screw((x,(68 if x in (-13,88) else 66)*q,z),a,4.77,'old_nut',True)
        p.rod((-105,q*64,52),(-39,q*64,52),1.8,'iron')
        # Edge-on the soles catch a dark line of compacted dust just under
        # the welt. Pair of off-centre jack screws in the ivory witness patch.
        for x in (-57,-37):
            p.cyl((x,q*70.18,66),a,1.71,.41,'grit',.15,8)
        p.rod((17,63*q,44),(49,65*q,44),1.12,'rubber_dirt',.12,8)

    if s<0:chip(p,(109,-68.18,73),-Y,21,9,-.57,SEED-18,'grit','rod')
    p.finish()
