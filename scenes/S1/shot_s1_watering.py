"""Local spring performance, in the original two cylindrical handle fits."""
from math import sin, cos, radians
from mathutils import Vector as V
import numpy as np
import bpy
import base as B

# Most of the work happens at the handles. Only a slight lift at the axle.
# Each row is global frame, xyz of the body of the can, degrees down.
POUR = (
    ( 1, .422,.770,.815, 2.0),
    (15, .424,.774,.812, 2.7),
    (23, .424,.773,.809, 3.1),
    (27, .425,.774,.811, 4.3),
    (31, .424,.772,.815,11.5),
    (34, .423,.772,.820,23.0),
    (37, .423,.771,.826,38.0),
    (40, .422,.770,.830,48.0),
    (44, .421,.768,.833,51.2),
    (48, .425,.776,.828,52.7),
    (53, .426,.778,.831,53.6),
    (57, .429,.784,.829,54.4),
    (61, .432,.787,.826,53.9),
    (65, .431,.786,.828,54.3),
    (69, .43,.783,.825,52.2),
    (72, .425,.775,.822,46.8),
    (76, .426,.777,.818,34.0),
    (80, .427,.778,.815,19.5),
    (86, .425,.776,.809, 6.0),
)
STATION = V((.595,1.07,0))
LEFT = (
    ( 1,.60,.77,.860), (23,.599,.776,.855),(29,.591,.769,.862),
    (34,.59,.744,.891),(37,.58,.731,.918),(41,.564,.721,.951),
    (48,.565,.715,.947),(54,.562,.72,.953),(65,.56,.723,.95),
    (71,.566,.725,.948),(76,.589,.74,.91),(80,.60,.752,.884),
    (86,.60,.77,.86))
RIGHT = (
    ( 1,.361,1.049,.785),(25,.365,1.054,.782),(30,.38,1.044,.781),
    (34,.407,1.024,.791),(38,.435,.994,.786),(44,.439,.991,.779),
    (56,.444,.987,.781),(65,.442,.99,.783),(70,.44,.995,.784),
    (76,.424,1.012,.793),(83,.373,1.045,.787))
# Roll about the wooden bars, degrees. The top hand counter-rotates as
# the can tips, so the knuckles and forearm stay close to a straight line.
ROTATION = ((1,13,16),(25,15,15),(30,23,18),(34,49,24),
            (37,78,32),(41,98,39),(47,99,40),(57,102,41),
            (66,102,41),(72,94,39),(76,78,31),(80,48,22),(86,20,16))

# Both bars run obliquely across his palms. Fits on Luca's subdivided
# hand in the coordinates of region_boy_grip.grasp. First the wrist
# offset in mm, then open palm, thumb and four individual curls in degrees.
LIFT = (-45.96,-21.76,-34.46, 25.11,-7.84,-5.99,
         6.86,6.59,19.17,34.49,54.34,
         42.62,40.75,30.54,-3.01, 58.66,37.34,40.6,-2.77,
         67.58,18.7,49.5,4.7, 67.45,9.21,19.22,6.89)
TIP = (-44.57,-23.97,-34.53, 27.75,-7.87,-6.36,
        8.37,11.21,-15.78,22.46,55.39,
        41.2,32.8,51.34,-1.79, 57.26,38.57,40.9,1.32,
        69.74,16.01,49.39,4.9, 70.01,8.76,15.36,6.)


def hand(g, side):
    from region_boy_grip import grasp
    r = side == 'R'
    m = B.can(g)
    a = radians(B.at(ROTATION,g)[0 if r else 1])
    pole = V(B.at(RIGHT if r else LEFT,g))
    load = B.ease(g,27,42)-B.ease(g,71,82)
    if r:
        # Keep the inside of the forearm a finger width clear of the tee.
        away = B.at(((1,.024),(27,.024),(36,.051),(42,.064),(58,.093),
                     (67,.091),(72,.067),(80,.029)),g)[0]
        pole += V((-.928,.37,0))*away + V((-.009-.083*load,-.087,-.083-.024*load))
    else:
        pole.z += .006*load
    return grasp(np.asarray(TIP if r else LIFT), B.can_grip(side,g),
                 B.axis(m,(0,cos(a),sin(a))), B.axis(m,(-1 if r else 1,0,0)),
                 B.axis(m,(0,sin(a),-cos(a))), pole)


def expression(g):
    from region_boy_play import expression as face_at
    face = face_at(g)
    e = B.ease
    # Keep his blink at the beginning of the crane. The upward saccade
    # opens the upper lid before the corners of the mouth respond.
    watch = 1.-e(g,51,56)
    smile = B.at(((1,.06),(31,.045),(42,.099),(52,.082),(56,.16),(63,.457),
                  (66,.469),(75,.414),(85,.392)),g)[0]
    lift = e(g,52,62)-.23*e(g,67,80)
    face.update(blink=max(face['blink'] if g<30 else 0.,(.084+.079*e(g,5,29))*watch),
                browInnerUp=.033*watch+.056*lift, browDownRight=0.,
                browOuterUpLeft=.12*lift, browOuterUpRight=.064*lift,
                mouthSmileLeft=.936*smile, mouthSmileRight=1.084*smile,
                mouthDimpleLeft=smile*.1,mouthDimpleRight=smile*.15,
                cheekSquintLeft=.443*smile,cheekSquintRight=.429*smile,
                eyeSquintLeft=.045*lift,eyeSquintRight=.051*lift,
                eyeWideLeft=.16*(1.-watch), eyeWideRight=.158*(1.-watch),
                mouthClose=.092-.05*lift, jawOpen=0.,
                mouthUpperUpLeft=0.,mouthUpperUpRight=0.,
                mouthLowerDownLeft=0.,mouthLowerDownRight=0.)
    return face


def performance(scene, flight):
    arm = scene.objects.get('BOY_Luca')
    if not arm:
        return
    from region_boy_play import hk, bake
    if not hk._goals(arm)['ch']:
        return
    hk.place(arm,STATION,facing=-120)
    fw, across = B.heading(210), B.heading(300)
    feet = dict(foot_R=dict(at=STATION+across*.105-fw*.089,dir=-120,yaw=2.),
                foot_L=dict(at=STATION-across*.105+fw*.074,dir=-120))
    for f,g in B.frames():
        # Briefly dip at the knees. The weight settles on the forward shoe.
        bow, lean, twist, drop, shift, left = B.at((
            (1,2,4,-4,-.009,-.015,.001),(23,2.2,4.3,-4.5,-.011,-.014,.002),
            (29,2.1,4.7,-5.7,-.014,-.019,.001),(36,3.6,6.8,-8.6,-.016,.000,.006),
            (42,3.8,6.4,-9,-.009,.005,.008),(52,3.3,6.6,-8.5,-.009,.004,.007),
            (59,3.1,5.5,-8,-.007,.002,.009),(65,2.9,5.3,-7.7,-.006,.000,.010),
            (73,2.7,5.8,-7.8,-.008,.001,.007),(84,1.9,4.,-4,-.01,-.013,.003)),g)
        reach = B.ease(g,29,42)-B.ease(g,70,81)
        twist -= 5.2*reach + 3.6*(B.ease(g,43,59)-B.ease(g,65,73))
        # Counterbalance the full can. Come off the back heel just as
        # the rear handle rises past the front of his shirt.
        shift += .007*reach - B.at(((1,.035),(27,.035),(33,.038),(42,.004),
                                   (58,.006),(70,.007),(77,.039),(86,.04)),g)[0]
        left += .015*reach
        head_az, pitch, roll = B.at((
            (1,214,-23,1.7),(25,217,-26,2.2),(35,220.7,-28.1,.7),
            (42,223.8,-30.25,.2),(50,222.9,-29.2,.1),(53,225.4,-20.4,.6),
            (56,231.7,-7.7,.85),(58,235.5,1.5,-.5),(61,237.8,6.8,-2.),
            (65,237.8,9.8,-3.),(71,231,17,-3.1),(85,219,20,-2.4)),g)
        # Look at the near side of the spray as it opens.
        spread = B.ease(g,30,41)
        aim = B.rose(g).lerp(V(B.WATER_ZONE),.24+.145*spread)
        aim += V((-.098,.003,.032))*spread
        # The eyes find the butterfly before the chin lifts. Anticipate
        # the climbing turn, then let the gaze trail it into the leaves.
        az, rise = B.at(((52,235,.017),(57,240,.072),(60,242,.115),
                         (64,238,.204),(70,228,.31),(80,221,.37)),g)
        tree = V((.474,.96,1.203+rise))+.828*B.heading(az)
        crown = flight(g).lerp(tree,.47+.49*B.ease(g,55,63))
        arc = flight(g+.5).lerp(crown,.42+.58*B.ease(g,63,70))
        arc += V((.035,-.074,.022))*(1.-B.ease(g,55,63))
        arc = arc.lerp(flight(g),.6*(1.-B.ease(g,56,61)))
        aim = aim.lerp(arc, B.ease(g,50.42,55.88))
        right, fr = hand(g,'R')
        left_hand, fl = hand(g,'L')
        hk.key(arm,f,ease='linear',hips=(left,shift,drop),bow=bow,
               lean=lean,side=-1.4,twist=twist,hand_R=right,hand_L=left_hand,
               fingers_R=fr,fingers_L=fl,face=expression(g),look=aim,look_head=0.,
               head=(210-twist-head_az,pitch+bow+lean,roll),**feet)
    bake(arm)
    # Re-register the child's fingertip pressure fields to both moving bars.
    body = hk.parts(arm)['body']
    press = body.modifiers.get('Soft fingertips')
    if press:
        inv = body.matrix_world.inverted()
        for n in press.node_group.nodes:
            if n.label in ('R handle','L handle'):
                for f,g in B.frames():
                    n.vector = inv @ B.can_grip(n.label[0],g)
                    n.keyframe_insert('vector',frame=f)
        B.linear(press.node_group)


def move_can(root):
    root.animation_data_clear()
    B.bake(root,B.can)
    prev = B.can(28).to_quaternion()
    for i in range(28*8,81*8):
        if i%8==0:
            continue
        m = B.can(i/8.)
        root.location = m.translation
        q = m.to_quaternion()
        if q.dot(prev)<0:
            q.negate()
        root.rotation_quaternion = q
        prev = q
        for p in ('location','rotation_quaternion'):
            root.keyframe_insert(p,frame=i/8.)
    B.linear(root)


def discharge(life, fan):
    """Maintain pressure with pitch. Account for the shortened fall to
    the bed, keeping a discrete train of beads below each narrowing jet."""
    from random import Random
    rng = Random(life.SEED_FAN+253)
    clock = fan.clock
    carried = np.array([tuple((B.rose(t+.125)-B.rose(t-.125))*(3.6*B.FPS))
                        for t in clock])
    # Open the fan with the angle of the can. The upper row of holes
    # feeds the long arcs that clear the rim and run towards the root.
    pressure = (.04,.141,-.052,.057,.103,.080,.034,.121,-.025,-.072)
    attached = (.028,.191,.067,.192,.121,.042,.025,.168,.01,.044)
    spread = np.array([B.ease(t,35.4,40.5) for t in clock])
    for j in range(life.JETS):
        end = 72.48 - (j%2)*.41 + rng.uniform(-.44,.48)
        old = np.array([B.ease(t,58.5,fan.end[j]) for t in clock])
        fade = np.array([B.ease(t,70.31,end) for t in clock])
        # Remove the old early fall in pressure in base.jet and Fan.
        early = np.array([B.ease(t,58,69) for t in clock])
        full = spread*(1.-fade)
        attenuation = (1-.46*early)*(1-.095*old)
        vel = (fan.velocity[j]-carried)/attenuation[:,None]
        speed = (1.+.068*spread-.473*fade)*(1.+pressure[j]*full)
        fan.velocity[j] = carried+vel*speed[:,None]
        fan.width[j] *= (1.+.179*spread-.506*fade)/(1.-.395*old)
        breakup = fan.length[j]/(1.-.818*old)
        fan.length[j] = np.maximum(.52,breakup*.685*(1.-.785*fade)*(1.+attached[j]*full))
        fan.end[j] = end
        times = [fan.crests[j][0]]
        while times[-1] < end:
            spacing = rng.triangular(.126,.334,.206)
            times.append(times[-1]+spacing*(1.+.73*B.ease(times[-1],69,end)))
        fan.crests[j] = np.array(times)


def centre_row(life,fan):
    """Run five fine threads through the existing central perforations.
    Each shares the pressure of its neighbours above and below, but has
    its own capillary pulse, pinch-off time and ballistic drops."""
    from random import Random
    rng = Random(life.SEED_FAN+751)
    axis = np.array([B.axis(B.can(t)@B.rot('X',35),(0.,0.,1.)) for t in fan.clock])
    across = np.array(B.axis(B.can(42),(1,0,0)))
    u,w,_ = life.OUTLETS[0]
    middle = fan.origin[0]-.001*(u*across+w*axis)
    holes = life.hole_xy()[life.JETS+2:life.JETS+7]
    shares = ((2,1,.84),(4,3,.84),(4,5,.33),(6,5,.14),(8,7,.12))
    for (x,_),(a,b,r) in zip(holes,shares):
        def between(data):
            return (1.-r)*data[a]+r*data[b]
        fan.origin = np.concatenate((fan.origin,[middle+x*across]))
        fan.velocity = np.concatenate((fan.velocity,[between(fan.velocity)]))
        width = between(fan.width)
        width = width*(.000965/np.interp(45.,fan.clock,width))
        fan.width = np.concatenate((fan.width,[width]))
        length = between(fan.length)*rng.uniform(.86,1.)
        fan.length = np.concatenate((fan.length,[length]))
        fan.limit.append(np.maximum.accumulate(fan.clock+length))
        fan.start.append(35.+rng.uniform(.04,.46))
        fan.end.append(72.-rng.uniform(.11,.67))
        times = [fan.start[-1]+.03]
        while times[-1]<fan.end[-1]:
            times.append(times[-1]+rng.triangular(.124,.29,.18))
        fan.crests.append(np.array(times))


def finish_streams(life, fan, water):
    """The original surface bake ends at 71. Sample just the additional
    interval in the same solver, with a local time origin six frames on."""
    new = next(o for o in life.COLL.objects if o.name.startswith('LIFE_Jets_10.'))
    class Last:
        start = [s-6 for s in fan.start]
        end = [s-6 for s in fan.end]
        crests = [c-6 for c in fan.crests]
        def oldest(self,j,g): return fan.oldest(j,g+6)
        def points(self,j,g,age): return fan.points(j,g+6,age)
        def breakup(self,j,g): return fan.breakup(j,g+6)
        def jet_radius(self,j,g): return fan.jet_radius(j,g+6)
    # No live jets before this part of the time slice.
    late = Last()
    late.start = [64. - 6.]*life.JETS
    before = set(life.COLL.objects)
    life.sleeves(late,water)
    extra, = set(life.COLL.objects)-before
    keys = new.data.shape_keys
    xyz = np.empty(3*len(new.data.vertices),'f')
    for i,k in enumerate(extra.data.shape_keys.key_blocks):
        g = 40.+i/life.JET_STEPS
        if g <= 71.: continue
        k.data.foreach_get('co',xyz)
        tail = new.shape_key_add(name='LIFE_%06.2f'%g,from_mix=False)
        tail.interpolation = 'KEY_LINEAR'
        tail.data.foreach_set('co',xyz)
        keys.eval_time = tail.frame
        keys.keyframe_insert('eval_time',frame=g)
    B.linear(keys)
    mesh = extra.data
    bpy.data.objects.remove(extra,do_unlink=True)
    bpy.data.meshes.remove(mesh)


def contents(root, life, water):
    # Clip the level surface to the cylinder floor at the uphill side.
    life.inside_water(root,water)
    ob = next(o for o in root.children if o.name.startswith('LIFE_Can_contents.'))
    xyz = np.empty((len(ob.data.vertices),3),'f')
    for k in ob.data.shape_keys.key_blocks:
        k.data.foreach_get('co',xyz.ravel())
        np.clip(xyz[:,2],-.078,.079,out=xyz[:,2])
        k.data.foreach_set('co',xyz.ravel())
    life.running_drop(root,water)
