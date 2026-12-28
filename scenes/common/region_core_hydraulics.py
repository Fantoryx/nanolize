"""Moving hardware below RED's chest. Four two-stage rams and two pairs
of ankle shocks per robot, each pair of opposed rigid pieces locked by
Damped Track. The intermediate sleeves share travel with a short hydraulic
delay on reversals. Curve handles for the six supply hoses are solved to
preserve their lengths. Every value is keyed at build time in story seconds.
"""
import math, bpy
from math import tau, cos,sin
from mathutils import Vector as V, geometry
import base as B
from region_core_parts import Part, obj, SIDES, PAINT, X,Y,Z
from region_core_service import flare,pipe

WAIST_A=(40,58,96)
WAIST_B=(40,65,-197)
# Barrel, middle stage, final piston and barrel radius in mm.
# Neutral stroke equalises the working overlap of the two sliding seats.
WAIST_RAM=(69,66,76,17.6)
ANKLE_RAM=(100,98,105,11.4)
ANKLE_A=(51,54,3)
ANKLE_B=(13,66,-214)
FEED_A=(0,86,0)
FEED_B=(-42,82,-216)
GAPS=(.027,.056,.092)
RESPONSE=(.56,.31,.13)
LOOM_OFFSETS=(-33,-11,11,33)
HOSE_A=V((-.80,0.,.6)).normalized()
HOSE_B=V((-.80,0.,-.6)).normalized()

def place(key,ctrl,p):
    t,q=key[ctrl]
    return t*1000.+q@V(p)

def samples():
    # Re-evaluate the rig, including its history outside the shot. Do not feed
    # a filter through the edit, as the strike is replayed on another clock.
    return [(f,pose,tuple(B.pose('RED',B.now(f)-dt) for dt in GAPS))
           for f,pose in B.rig_poses('RED').items()]

def sleeve(p,r,h,waist):
    # Outer jack. The return oil path is inside the extrusion with its feed port
    # at the base, below the moving tie bars. Air is visible in the wiper.
    n=24 if waist else 18
    if waist:
        shoulder=[(-3.85,18.73),(-3,19.55),(0,19.75),
                  (3,19.54),(6,18.86),(10,16.8),(12,15.39,'oil')]
    else:
        shoulder=[(3,r*.83),(8,r*.94)]
    p.lathe((0,0,0),Z,shoulder+[(16 if waist else 13,r,'dark'),(18,r,'ox'),
             (22,r-.7,'red'),(h-21,r-.7,'ruby'),(h-20,r,'ruby'),
             (h-17,r,'iron'),(h-16,r-.68,'old_nut'),(h-14,r-.68,'ruby'),
             (h-13,r+.68,'ruby'),(h-8,r+.68,'dark'),(h-7,r+.47,'iron'),
             (h-3,r+.47,'zinc'),(h-2,r-.32,'zinc'),(h-2,r*.82,'seal'),
             (h,r*.79,'seal'),(h,r*.72,'oil'),(h-12,r*.72,'oil'),(6,r*.72,'dark')],'iron',n)
    for i in range(4 if waist else 2):
        a=tau*i/(4 if waist else 2)+.64
        pt=V((cos(a),sin(a),0))*(r-.59)
        p.rod(pt+Z*(19 if waist else 14),pt+Z*(h-10),1.52 if waist else 1.1,'iron',.18,8)
        p.cyl(pt+Z*(h-9),Z,2.1,4.7,'zinc',.3,6)
    p.bead((0,0,h-6),Z,r+.59,.81,'oil',n,5)
    if waist:p.cyl((0,0,33),Z,r,6,'ox',.43,n,r*.74)
    else:p.cyl((0,0,h-26),Z,r,4.37,'zinc',.42,n,r*.74)

def collar(p,r,h):
    # Moving first stage. The wearing bands follow the two different strokes.
    p.lathe((0,0,0),Z,[(0,.68*r),(.7,.695*r,'rod'),(h-21,.695*r,'zinc'),
        (h-20,.695*r,'rod'),(h-12,.695*r,'zinc'),
        (h-10,.695*r,'oil'),(h-9,.708*r,'ox'),(h-7,.715*r,'iron'),
        (h-6,.72*r,'iron'),(h-2,.72*r,'zinc'),(h-1,.68*r,'zinc'),
        (h-1,.57*r,'seal'),(h,.55*r,'seal'),(h,.483*r,'oil'),
        (h-6,.483*r,'oil'),(.1,.483*r,'dark')],'iron',24,closed=True)
    p.bead((0,0,h-5.6),Z,.71*r,.52,'oil',24,5)

def shaft(p,r,h):
    # Polished swept face, thin flash of wet oil beyond it and the captured ball.
    p.lathe((0,0,0),Z,[(-1,r*.8,'dark'),(1.5,r*.81,'iron'),(6,r*.73,'zinc'),
          (9,r*.61,'iron'),(10,r*.52,'oil'),(11,r*.47,'rod'),(h-10,r*.47,'zinc'),
          (h-8,r*.47,'oil'),(h-6,r*.47,'rod'),(h-3,r*.47,'oil'),
          (h,r*.459,'dark')],'dark',24)
    p.bead((0,0,10.4),Z,r*.54,.55,'grit',20,5)

def bypass(p,s):
    # The two exposed jacks have an external metering bypass. The tube is
    # hard-drawn and turns with the cylinder. Keep it inside the hip width
    # even at full twist. A locknut and cupped washer secure each nipple.
    u=V((.15,s*.99,0)).normalized()
    w=Z.cross(u)
    def at(x,z):return u*x+Z*z
    for z in (24.,51.):
        p.cyl(at(17.4,z),u,7.8,5.2,'iron',1.,14)
        p.cyl(at(21.5,z),u,6.85,5.8,'old_nut',.63,6)
        p.cyl(at(25.46,z),u,5.68,4.2,'drawn',.6,16)
        p.bead(at(27.11,z),u,4.94,.83,'zinc',16,5)
    p.tube([at(x,z) for x,z in ((24,24),(31.,24),(38.,27),(41.,34),
        (41.,42),(38.,48),(31.,51),(24.,51))],3.33,'dark',10,3)
    p.cyl(at(41,37.8),Z,4.83,10.,'iron',.78,14)
    p.cyl(at(41,37.9),Z,5.2,6.1,'cu' if s>0 else 'zinc',.47,6)
    p.cyl(at(41,38.)-w*s*5,w,3.42,4.,'oil',.47,12)
    p.screw(at(41,38.)-w*s*6.6,-w*s,2.64,'old_nut')

def ram(curves,name,start,low,finish,high,waist):
    lo=obj(name+'_Bed',None,start,low)
    hi=obj(name+'_Ball',None,finish,high)
    barrel,stage,rod,r=WAIST_RAM if waist else ANKLE_RAM
    p=Part(name+'_Ram',lo)
    sleeve(p,r,barrel,waist)
    if waist and low[0]>0:bypass(p,1 if low[1]>0 else -1)
    shell=B.strut(p.finish(),lo,hi)
    p=Part(name+'_Shaft',hi)
    shaft(p,r,rod)
    B.strut(p.finish(),hi,lo)
    p=Part(name+'_Sleeve',shell)
    collar(p,r,stage)
    sleeve_obj=p.finish()
    lo['bore_mm']=r*1.45
    def span(k):
        return (place(k,finish,high)-place(k,start,low)).length
    def travel(k):
        # Equal engagement of both sliding stages before pressure lag.
        return .5*(span(k)+barrel-stage-rod)
    spans=[]
    for frame,k,history in curves:
        d=span(k)
        raw=travel(k)
        previous=sum(f*travel(then) for f,then in zip(RESPONSE,history))
        pos=raw+max(-4.,min(4.,(previous-raw)*.36))
        pos=min(barrel-13,d-stage-12.5,max(11.,barrel-stage+8,d-rod+13-stage,pos))
        sleeve_obj.location.z=pos*.001
        sleeve_obj.keyframe_insert('location',index=2,frame=frame)
        spans.append((d,barrel-pos,pos+stage+rod-d,d-pos-stage))
    B.linear(sleeve_obj)
    sleeve_obj['grip_mm']=round(min(min(t[1],t[2]) for t in spans),2)
    sleeve_obj['min_top_mm']=round(min(t[3] for t in spans),2)
    sleeve_obj['travel_mm']=(round(min(t[0] for t in spans),2),round(max(t[0] for t in spans),2))

def bellows(curves):
    low=(0,0,95);high=(0,0,-198)
    foot=obj('Belt_Knuckle',None,'PELVIS',low)
    head=obj('Belt_Swivel',None,'CHEST',high)
    p=Part('Belt_Concertina',foot)
    prof=[(-6,31),(-1,36,'iron'),(4,36,'oil')]
    for i in range(12):
        t=4+i*10
        prof.extend([(t+1,32,'seal'),(t+2,33,'rubber'),(t+4,39,'rubber'),(t+6,39,'rubber'),
                     (t+8,34,'seal'),(t+10,32,'seal')])
    prof.extend([(127,36,'iron'),(135,36,'oil')])
    p.lathe((0,0,0),Z,prof,'dark',32)
    boot=B.strut(p.finish(),foot,head)
    for f,k,h in curves:
        boot.scale.z=(place(k,'PELVIS',low)-place(k,'CHEST',high)).length/130.
        boot.keyframe_insert('scale',index=2,frame=f)
    B.linear(boot)

def service_line(keys,i,low,high,r):
    # Two tangent clamps. Solve the free bow of this hose against its cut length
    # on every frame, then store just the four Bezier controls in the file.
    name='Belt_OilLine_'+str(i)
    c=bpy.data.curves.new('CORE_'+name,'CURVE')
    c.dimensions='3D';c.resolution_u=16;c.bevel_resolution=2
    c.bevel_depth=r*.001;c.use_fill_caps=True
    c.materials.append(PAINT['rubber' if i!=1 else 'seal'])
    o=obj(name,c,'PELVIS')
    spline=c.splines.new('BEZIER');spline.bezier_points.add(1)
    first,second=spline.bezier_points
    for pt in (first,second):pt.handle_left_type='FREE';pt.handle_right_type='FREE'
    cut=225+1.05*i
    errors=[]
    for f,k,h in keys:
        qi=k['PELVIS'][1].inverted()
        a=V(low);d=qi@(place(k,'CHEST',high)-1000*k['PELVIS'][0])
        # Constant-radius bow relative to the current chord between the swivel
        # eyes. A fixed tangent would drive the hoses through themselves when
        # the torso folds. Solve the measured spline, including its end trims.
        chord=(d-a).length; u=(d-a)/chord
        rear=-X-qi@k['CHEST'][1]@X
        v=(rear-u*rear.dot(u)).normalized()
        lower,upper=.001,2.55
        for iteration in range(15):
            angle=(lower+upper)*.5
            reach=(2/3)*chord*math.tan(angle*.5)/math.sin(angle)
            du=u*(reach*cos(angle));dv=v*(reach*sin(angle))
            b=a+du+dv
            c2=d-du+dv
            pts=geometry.interpolate_bezier(a,b,c2,d,18)
            length=sum((n-m).length for m,n in zip(pts,pts[1:]))
            if length<cut:lower=angle
            else:upper=angle
        errors.append(abs(length-cut))
        first.co=a*.001;first.handle_right=b*.001;first.handle_left=a*.001
        second.co=d*.001;second.handle_left=c2*.001;second.handle_right=d*.001
        for pt,key in [(first,'handle_right'),(second,'co'),(second,'handle_left'),(second,'handle_right')]:
            pt.keyframe_insert(key,frame=f)
    B.linear(c)
    o['max_length_error_mm']=round(max(errors),3)
    c.animation_data.action.name='CORE_'+name+'_Flex'

def supply(keys):
    feed=Part('Belt_Return','PELVIS')
    chest=Part('Belt_Accumulator','CHEST')
    feed.box((-105,0,55),(31,94,37),'iron',4,c=7)
    chest.box((-114,0,-194),(45,99,31),'iron',3,c=7)
    for i,y in enumerate(LOOM_OFFSETS):
        r=4.98
        a=flare(feed,(-117,y,58),HOSE_A,r,'zinc')
        b=flare(chest,(-130,y,-205),HOSE_B,r,'old_nut')
        for q,o,d in ((feed,a,HOSE_A),(chest,b,HOSE_B)):
            q.cyl(o-d*1.5,d,6.99,8,'iron',2.5,16)
        service_line(keys,i,a,b,r)
    for s in (-1,1):
        pipe(feed,(-82,94*s,83),Z,(-114,85*s,-21),-X,
             [(-93,94*s,117),(-135,90*s,102),(-163,92*s,34),(-157,85*s,-14)],5.55,'seal')
    feed.finish();chest.finish()

def foot_feed(keys,side,s):
    """Ankle swivel to shank valve. Preserve the cut through the replay.
    The right boot has a newer hose, made up fifteen mm shorter. A quadratic
    bow normal to the line of the swivel pins is sufficient here, stored as
    an equivalent cubic for Cycles. End ferrules sit on the first and last
    chord of the evaluated tube. All positions are relative to the boot pin.
    """
    ankle='ANKLE_'+side
    shin='SHIN_'+side
    name='Ankle_'+side+'_Feed'
    a=V(FEED_A);a.y*=s
    seat=V(FEED_B);seat.y*=s
    cut=271 if s>0 else 256
    count=20
    c=bpy.data.curves.new('CORE_'+name,'CURVE')
    c.dimensions='3D';c.resolution_u=count;c.bevel_resolution=2
    c.bevel_depth=.00545;c.use_fill_caps=True
    c.materials.append(PAINT['rubber'])
    o=obj(name,c,ankle)
    spline=c.splines.new('BEZIER');spline.bezier_points.add(1)
    first,second=spline.bezier_points
    for pt in (first,second):
        pt.handle_left_type='FREE';pt.handle_right_type='FREE'
    first.co=first.handle_left=a*.001
    tip_frames=[[],[]]
    # Dimensionless increments of 4 t(1-t) at the nodes of the visible tube.
    step=[4.*(count-1-2*i)/count**2 for i in range(count)]
    errors=[]
    for f,k,_ in keys:
        qi=k[ankle][1].inverted()
        b=qi@(place(k,shin,seat)-k[ankle][0]*1000.)
        d=b-a
        u=d.normalized()
        w=V((-.5,s*.61,0))+qi@k[shin][1]@V((-.7,s*.65,0))
        v=(w-u*w.dot(u)).normalized()
        # The curve bends back into the outside of the leg as the joint closes.
        hh=d.length_squared/count**2
        lo=0.;hi=150.
        for _ in range(18):
            h=(lo+hi)*.5
            length=sum(math.sqrt(hh+(h*p)**2) for p in step)
            if length<cut:lo=h
            else:hi=h
        errors.append(abs(length-cut))
        offset=v*(h*4./3.)
        first.handle_right=(a+d/3+offset)*.001
        second.co=second.handle_right=b*.001
        second.handle_left=(b-d/3+offset)*.001
        for pt,key in [(first,'handle_right'),(second,'co'),(second,'handle_left'),(second,'handle_right')]:
            pt.keyframe_insert(key,frame=f)
        for i,point in enumerate((a,b)):
            ray=(d*((1-2*i)/count)+v*(h*step[0])).normalized()
            tip_frames[i].append((f,point*.001,Y.rotation_difference(ray)))
    B.linear(c)
    c.animation_data.action.name='CORE_'+name+'_Flex'
    o['cut_mm']=cut
    o['max_length_error_mm']=round(max(errors),3)
    for i,frames in enumerate(tip_frames):
        p=Part(name+('_Upper' if i else '_Lower'),ankle)
        alloy='zinc' if s<0 else 'old_nut'
        p.lathe((0,0,0),Y,[(6,7),(8,8,'iron'),(10,8,'zinc'),
              (11,7.3,'iron'),(13,7.3,alloy),(14,7.45,alloy),
              (20,7.45,'oil'),(21,7,alloy),(22,7.4,'iron'),
              (24,7.4,'iron'),(24.6,6.8,'rubber'),(26,6.6,'rubber'),
              (29,6.24,'seal'),(30,6.2,'seal')],alloy,16)
        p.cyl(Y*14.2,Y,8.96,6.2,alloy,.62,6)
        p.bead(Y*22.8,Y,7.2,.71,'zinc',16,5)
        B.keyposes(p.finish(),frames)

def build():
    keys=samples()
    for side,s in SIDES:
        foot_feed(keys,side,s)
        for q in (-1,1):
            waist='Waist_'+side+('F' if q>0 else 'A')
            a,b=WAIST_A,WAIST_B
            ram(keys,waist,'PELVIS',(a[0]*q,s*a[1],a[2]),'CHEST',(b[0]*q,s*b[1],b[2]),True)
            ankle='Ankle_'+side+('Outer' if s==q else 'Inner')
            a,b=ANKLE_A,ANKLE_B
            ram(keys,ankle,'ANKLE_'+side,(a[0],q*a[1],a[2]),'SHIN_'+side,(b[0],q*b[1],b[2]),False)
    bellows(keys)
    supply(keys)
