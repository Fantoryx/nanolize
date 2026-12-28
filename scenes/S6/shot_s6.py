"""A handspan to spare. One moving camera, from the string bed to the boards."""
import math
import bisect
import bpy
import numpy as np
from mathutils import Vector as V, Quaternion as Q
import base as B
import filmlook
import shot_s6_stroke as stroke
import shot_s6_wear_red as wear_red
import shot_s6_wear_teal as wear_teal

# Film frame, camera centre, pan, tilt, roll, angle of view as mm on 36 mm.
# Use a rail just inside the near bank. Sight the same patch of court from
# here by shortening the throw and the equivalent focal length together.
# Hold on the space between the falling cork and the low bed. Leave the
# right half open for the receiver before turning back up under the pop.
_RAIL = (
    # Clear both white lines with the whole hoop. Truck a little to
    # the right around the grip so the face opens into the light.
    (433, 1.462,-9.123,3.201,-15.555,-11.196, 1.65,132.4),
    (445, 1.650,-9.136,3.183,-16.659,-11.632, 1.07,131.0),
    # Ease the tilt level at the catch to hold the weave.
    (452, 1.767,-9.140,3.172,-17.487,-11.933, .689,129.522),
    (457, 1.831,-9.141,3.163,-17.800,-11.952,  .42,127.55),
    (463, 1.863,-9.141,3.152,-17.474,-11.960, .130,123.429),
    (469, 1.846,-9.140,3.153,-16.310,-12.247, -.12,116.36),
    (481, 1.695,-9.137,3.180,-11.976,-13.085, -.50, 96.6),
    (490, 1.565,-9.138,3.078, -7.736,-12.949,-0.610, 85.650),
    (501, 1.552,-9.143,2.842, -1.176,-12.881,-0.300, 66.210),
    # Stay with the bright cork as it comes over the tape. Pick
    # up the leading arm, then go down with the sliding heel.
    (507, 1.452,-9.144,2.658,  2.007,-11.844,-0.105, 63.790),
    (513, 1.301,-9.142,2.476,  3.777,-10.436, 0.000, 65.320),
    (519, 1.153,-9.140,2.269,  4.491, -9.023,-0.135, 69.240),
    (528, 0.945,-9.133,1.824,  5.128, -6.446,-0.550, 77.040),
    (536, 0.772,-9.099,1.448,  5.453, -3.936,-1.050, 87.870),
    (542, 0.722,-9.073,1.305,  5.074, -3.349,-1.240, 92.590),
    # Catch the lateral motion of the loaded shoe for the save.
    (547, 0.816,-9.052,1.390,  4.612, -3.990,-0.910, 87.800),
    (551, 0.996,-9.038,1.539,  3.988, -4.980,-0.457, 82.650),
    (554, 1.116,-9.026,1.620,  3.140, -5.300,-0.052, 79.290),
    (557, 1.145,-8.992,1.640,  2.418, -5.146, 0.024, 75.000),
    (560, 1.040,-8.954,1.607,  2.210, -4.590, 0.050, 70.100),
    (566,  .640,-8.911,1.465,  2.32, -2.51,  .21, 64.1),
    (572,  .150,-8.852,1.280,  1.70,   .70,  .62, 51.6),
    (578, -.420,-8.750,1.050,  3.10,  4.50, 1.14, 41.5),
    (584, -.980,-8.650, .830,  5.20,  7.90, 1.66, 34.6),
    (590,-1.470,-8.560, .640,  7.10, 10.90, 2.02, 30.3),
    (596,-1.785,-8.490, .510,  7.70, 13.50, 2.14, 27.8),
    (602,-1.964,-8.474, .448,  7.58, 15.13, 2.04, 26.0),
)

# Local frame, jib head, sight line, mm, roll. At floor level,
# the spline must match the incoming velocity and acceleration.
_MOVE = (
    (139,  0.213,-5.097,1.469,    0.459,-0.031,1.342,  31.29, 1.03),
    (146, -0.206,-5.918,1.340,    0.027,-0.195,1.741,  28.10, 1.83),
    # Delay the run in along the boards until the cork clears the roof light.
    (158, -1.052,-7.476,0.837,   -0.473,-0.389,2.202,  26.18, 2.29),
    (171, -2.037,-8.520,0.422,   -0.951,-0.455,2.619,  25.91, 1.98),
    (179, -2.856,-8.690,0.271,   -1.107,-0.603,2.617,  25.60, 1.25),
    (185, -3.640,-8.417,0.191,   -1.365,-0.840,2.507,  25.46, 0.66),
    (191, -4.149,-7.708,0.137,   -1.682,-1.209,2.134,  25.40, 0.34),
    (195, -4.257,-6.910,0.114,   -1.842,-1.405,1.809,  25.40, 0.04),
    (201, -4.297,-5.386,0.088,   -2.456,-2.050,1.143,  25.41,-0.39),
    (205, -4.216,-4.435,0.079,   -3.066,-2.638,0.638,  25.53,-0.66),
    (208, -4.133,-3.866,0.075,   -3.392,-2.790,0.358,  25.63,-0.73),
    (211, -4.056,-3.462,0.071,   -1.185, 0.581,0.982,  25.72,-0.79),
    (215, -3.990,-3.190,0.061,   -1.160, 0.739,0.883,  25.86,-0.82),
    (220, -3.953,-3.068,0.051,   -1.154, 0.798,0.851,  26.03,-0.83),
)


def _angles(row):
    f, x, y, z, u, v, w, mm, roll = row
    pan = math.atan2(u-x, v-y)
    tilt = math.atan2(w-z, math.hypot(u-x, v-y))
    return f, x, y, z, pan, tilt, mm, math.radians(roll)


def _spline(rows, initial=None):
    """Natural cubic, continuously changing velocity and acceleration."""
    frames = np.array([row[0] for row in rows], float)
    marks = np.array([row[1:] for row in rows], float)
    h = np.diff(frames)
    v = np.diff(marks, axis=0)/h[:,None]
    n = len(rows)
    A = np.eye(n)
    rhs = np.zeros_like(marks)
    if initial is not None:
        rhs[0] = initial
    for i in range(1, n-1):
        a, b = h[i-1], h[i]
        A[i, i-1:i+2] = (a, 2*(a+b), b)
        rhs[i] = 6*(v[i]-v[i-1])
    acc = np.linalg.solve(A, rhs)

    def sample(f):
        j = max(0, min(n-2, bisect.bisect_right(frames, f)-1))
        t = (f-frames[j])/h[j]
        s = 1-t
        return s*marks[j]+t*marks[j+1]+(h[j]**2/6)*(
            (s*s*s-s)*acc[j]+(t*t*t-t)*acc[j+1])
    return sample


# Clamp the incoming acceleration at the frame 139 knot
# so the jib glides continuously into the move along the boards.
_boards = _spline([_angles(r) for r in _MOVE], (
    .003765484526, .003347413133, -.001146434888, .001634345360,
    -.000017003059, -.04775370032, .000061627134))
_rail = _spline([(g-432, x,y,z, math.radians(p), math.radians(t), mm, math.radians(r))
                 for g,x,y,z,p,t,r,mm in _RAIL] +
                [(f, *_boards(f)) for f in (176,179,185)])
# Marked focus for the receiver and for the two-shot. Pull between that and
# the actual optical depth of the shuttle, with a little depth behind the cork.
_glass = _spline([
    (1, 2.18, 7.65), (15, 1.79, 9.6), (25, 1.52, 10.95), (33, 1.61, 8.5),
    (44, 2.07, 6.7), (54, 2.77, 5.9), (68, 4.9, 5.6), (81, 5.25, 5.4),
    (93, 4.68, 4.85), (110, 3.52, 4.02), (122, 3.63, 4.1), (133, 4.64, 4.35),
    (146, 5.62, 4.8), (158, 6.96, 5.2), (171, 8.48, 5.6), (186, 8.31, 5.8),
    (195, 6.38, 6.4), (201, 3.34, 7.9), (209, 1.1, 10.41), (220, 1.0, 10.7)])


def camera(f):
    # The two paths share their position and sight line at 176. Close
    # the residual difference in velocity before the boards take over.
    if f>=176:
        pose = _boards(f)
    else:
        pose = _rail(f)
        if f>170:
            pose = B.mix(pose,_boards(f),B.ramp(f,170,176))
    x,y,z,p,t,mm,roll = pose
    c = V((x,y,z))
    q = Q(B.Z,-p) @ Q(B.X,t+math.pi*.5) @ Q(B.Z,roll)
    dist, stop = _glass(f)
    time = B.now(f)
    bird = B.shuttle(time)[0]
    depth = (bird-c).dot(q @ (-B.Z))
    # Split the opening focus between the cork and the face. Follow
    # the cork out, easing onto the common plane of knee and strings.
    if f < 176:
        lead = depth + .18*(1-B.ramp(f,28,63))
        receiver = (B.point(B.TEAL, 'BOOT_L', time)-c).dot(q @ (-B.Z))
        mark = B.mix(lead,receiver,B.ramp(f,80,113)*.5)
        dist = B.mix(mark,dist,B.ramp(f,127,164))
    dist = B.mix(dist,depth*1.139,B.ramp(f,191,205))
    return c,q,mm,dist,stop


def _zoom(data, mm):
    # The camera carries a 25-46.6 mm zoom. Use the central gate for
    # the long view. Open to the full sensor as the zoom widens into
    # the two-shot, with a smooth crossover between the two controls.
    # The horizontal field angle is exactly 2 atan(18 / mm).
    u = B.sat((mm-42.6)/8)
    data.lens = min(mm,50.6)-4*u*u
    data.sensor_width = 36*data.lens/mm


def _prepare(rig):
    # Fold down, push across the court and open the feet in the air.
    # The ready position is further back, so the first thing in the
    # frame is the descending racket coming out of the split.
    t, r = rig.TEAL,rig.RED
    rig.HOPS[t] = ((495,rig.SPLIT), (539,rig.BRAKE))
    rig.ROOTS[t] = stroke._take(rig.ROOTS[t],378,526,(
        (378,3.160,.696,.804,182,183,14,0,.016),
        (416,3.122,.664,.766,181,189,18,0,.023),
        (441,3.145,.659,.801,180,187,14,0,.016),
        (461,3.172,.652,.772,179,181,15,-2,.013),
        (480,3.125,.626,.712,178,169,29,-3,.026),
        (495,3.028,.572,.769,173,155,31,1,.009),
        (506,2.855,.532,.813,169,148,36,3,.015),
        (517,2.649,.481,.761,166,154,38,4,.015),
        (526,2.569,.448,.695,169,160,34,3,.032)))
    rig.LOOK[t] = stroke._take(rig.LOOK[t],430,516,(
        (439,11,-16,-4),(477,19,-22,-4),(497,31,-18,-2)))
    rig._SWINGS[t] = stroke._take(rig._SWINGS[t],378,516,(
        (378,(2.839,.312,.918),(-.662,-.24,.713),(-.4,-.95,.05)),
        (426,(2.833,.292,.914),(-.634,.182,.754),(-.66,-.82,.04)),
        (479,(2.838,.226,.860),(-.344,.120,.916),(-.77,-.78,.07)),
        (495,(2.590,.149,.931),(-.447,.138,.885),(-.70,-.89,.14))))
    rig._FREE[t] = stroke._take(rig._FREE[t],431,516,(
        (477,.091,-.379,-.186),(496,-.332,-.344,-.123)))
    for side, rise, step in [('L',.069,(338,365,3.018,.563,193,.08)),
                             ('R',.062,(307,334,3.319,.92,166,.10))]:
        steps = rig.STEPS[t,side]
        rig.STEPS[t,side] = tuple(sorted([step]+[
            (495,b,x,y,a,rise) if b==rig.SPLIT else (s,b,x,y,a,h)
            for s,b,x,y,a,h in steps]))
    _split(rig)
    # Let the chin clear the rear coaming when he turns round. Keep
    # the load, reach and position of each boot on the original marks.
    rig.LOOK[r] = stroke._take(rig.LOOK[r],639,657,(
        (639,-150,2,3), (645,-149,3,4), (657,-149,3,3)))
    for cache in (rig._transitions,rig._hands,rig._seconds):
        cache.cache_clear()


def _split(rig):
    """Spread the feet about the ballistic hip. The right toe hangs low,
    left heel leading. Both velocity offsets vanish at lift and landing.
    Work through the shared IK before it keys the linkages and pistons.
    """
    t=rig.TEAL
    foot=rig.foot
    a,b=rig.T(495),rig.T(rig.SPLIT)

    def split_foot(actor,side,time):
        p,q=foot(actor,side,time)
        if actor==t and a<time<b:
            u=(time-a)/(b-a)
            spread=16*u*u*(1-u)*(1-u)
            lead=side=='L'
            p.x+=(-.175 if lead else .17)*spread
            p.z=(.094 if lead else .139)*spread
            yaw=math.degrees(q.to_euler().z)
            q=rig.rot(yaw,(-15 if lead else 31)*spread)
        return p,q


    # Let the leading arm unfold across the net as the other hand
    # rises behind her. Fade back onto the save before film 539.
    racket=rig.grip
    free=rig.free_hand
    start,end=rig.T(463),rig.T(536)
    reach=((463,0,0,0,0),(472,0,0,0,0),(485,-.076,0,0,-1),
           (495,-.212,-.02,-.025,-11),(505,-.33,-.020,-.03,-18),
           (517,-.326,-.042,.065,-6),(526,-.161,-.04,.033,0),
           (535,0,0,0,0),(536,0,0,0,0))
    counter=((463,.043,-.37,-.194),(482,-.268,-.379,-.148),
             (495,-.492,-.331,-.069),(506,-.557,-.275,.044),
             (517,-.415,-.31,.191),(528,-.341,-.372,.041),
             (536,-.359,-.39,-.106))

    def lift(actor,time):
        p,q=racket(actor,time)
        if actor==t and start<time<end:
            x,y,z,pitch=rig.track(reach,time)
            p+=V((x,y,z))
            q=rig.rot(0,pitch)@q
        return p,q

    def lag(actor,time,shoulder,q):
        p,r=free(actor,time,shoulder,q)
        if actor==t and start<time<end:
            blend=rig.ramp(time,start,rig.T(482))*(1-rig.ramp(time,rig.T(526),end))
            return p.lerp(shoulder+q@V(rig.track(counter,time)),blend),r
        return p,r

    rig.foot=split_foot
    rig.grip=lift
    rig.free_hand=lag


def _lint():
    for name in ('LIFE_Floating lint','MOTION_Cotton fly'):
        mat = bpy.data.materials[name]
        for n in mat.node_tree.nodes:
            if n.type in {'MIX_RGB','BSDF_DIFFUSE','BSDF_TRANSLUCENT'}:
                for sock in n.inputs:
                    if sock.type == 'RGBA' and not sock.is_linked:
                        v = sock.default_value
                        sock.default_value = (.45*v[0],.45*v[1],.45*v[2],v[3])


def _north(sc):
    # Same size, position and mullion shadows as the existing soft source.
    # Flag it off the three red assemblies and give only them the neutral return.
    lamp = sc.objects['LOOK_North_return']
    own = lamp.copy()
    own.data = lamp.data.copy()
    own.name = own.data.name = 'S6_White north return'
    lamp.users_collection[0].objects.link(own)
    own.data.color = (1.,1.,1.)
    own.data.energy *= 1.25
    models = [bpy.data.collections[n] for n in ('RED','ARMS','CORE')]
    white = bpy.data.collections.new('S6_North white')
    cool = bpy.data.collections.new('S6_North flags')
    for model in models:
        white.children.link(model)
        cool.children.link(model)
    for c in cool.collection_children:
        c.light_linking.link_state = 'EXCLUDE'
    # The glass faces straight into this card on the look back.
    # Flag it off the lamp assembly so the two filaments read through.
    white.objects.link(sc.objects['RED_Face_Grilles'])
    white.collection_objects[0].light_linking.link_state = 'EXCLUDE'
    lamp.light_linking.receiver_collection = cool
    own.light_linking.receiver_collection = white


def _occlusion(sc):
    """Light lost to the cork and feather skirt on the fine nylon.
    Use the angle of the high pane. A short dark contact shadow softens
    and spreads as the cork rises, falling off before it leaves the head.
    Distances here are in the bird's local metres, including its scale.
    """
    coll = B.collection('S6')
    def guide(label,h):
        o = bpy.data.objects.new('S6_'+label+' penumbra',None)
        coll.objects.link(o)
        o.parent = sc.objects['BIRD_Cork']
        o.location = (0.,0.,h-B.COM)
        o.empty_display_size = .013
        o.empty_display_type = 'SPHERE'
        return o

    cork = guide('Cork', B.CORK_R)
    collar = guide('Binding', .039)
    feather = guide('Skirt', .070)
    lobes = ((cork,.0138,.708,.0036), (collar,.014,.49,.005),
             (feather,.027,.56,.008))
    for yarn in ('strings','cross'):
        nt = bpy.data.materials['RACKET_R_'+yarn].node_tree
        out = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
        surface = out.inputs['Surface']
        nylon = surface.links[0].from_socket
        def add(kind, x, y):
            n = nt.nodes.new('ShaderNode'+kind)
            n.location = out.location + V((x,y))
            return n
        def link(n, *v):
            for sock, value in zip(n.inputs,v):
                if isinstance(value,(tuple,float)):
                    sock.default_value = value
                else:
                    nt.links.new(value,sock)
            return n.outputs[0]
        def op(kind,x,y,*values):
            node = add('Math',x,y)
            node.operation = kind
            return link(node,*values)
        def fade(x,y,*v):
            n = add('MapRange',x,y)
            n.interpolation_type = 'SMOOTHSTEP'
            return link(n,*v)

        union = None
        for i,(obj,radius,density,soft) in enumerate(lobes):
            y = -450-i*770
            axis = add('TexCoord',-1760,y)
            axis.object = obj
            local = axis.outputs['Object']
            height = add('SeparateXYZ',-1550,y-265)
            link(height,local)
            d = height.outputs['Z']
            reach = op('MAXIMUM',-1560,y-500,d,0.)
            # The lit opening spans about 14 degrees from here. Follow
            # the edge of its cone back from each bit of the shuttle.
            lower = op('MULTIPLY_ADD',-1330,y-230,reach,-.119,radius-soft)
            upper = op('MULTIPLY_ADD',-1330,y-460,reach, .119,radius+soft)
            cross = add('VectorMath',-1550,y)
            cross.operation = 'MULTIPLY'
            xy = link(cross,local,(1.,1.,0.))
            length = add('VectorMath',-1330,y)
            length.operation = 'LENGTH'
            link(length,xy)
            profile = fade(-1100,y,length.outputs['Value'],lower,upper,1.,0.)
            coverage = fade(-1100,y-370,d,.134,.304,density,0.)
            above = op('GREATER_THAN',-870,y-555,d,0.)
            weight = op('MULTIPLY',-870,y-320,above,coverage)
            blocked = op('MULTIPLY',-865,y,profile,weight)
            if union is None:
                union = blocked
            else:
                union = op('MAXIMUM',-855+220*i,y+290,blocked,union)
        blend = add('MixShader',0,0)
        out.location.x += 210
        link(blend,union,nylon)
        nt.links.new(blend.outputs[0],surface)
    return cork,collar,feather


def _channels(obj):
    ad = obj.animation_data
    return {(c.data_path, c.array_index): c
            for layer in ad.action.layers for strip in layer.strips
            for bag in strip.channelbags if bag.slot_handle == ad.action_slot.handle
            for c in bag.fcurves}


def _heel(sc):
    """Roll the unloaded leading heel onto the boards. At the brake the
    whole tread, hip and slide are already on their shared trajectory.
    Use the actual rubber profile for the changing support point.
    """
    boot = sc.objects.get('JADE_LegL.Tread')
    race = sc.objects.get('JADE_LegL.Azimuth')
    coil = sc.objects.get('JADE_LegL.LinkB.Return')
    if boot is None or race is None or coil is None:
        return
    tread = np.empty(3*len(boot.data.vertices), np.float32)
    boot.data.vertices.foreach_get('co', tread)
    tread = tread.reshape(-1, 3)
    heel = tread[tread[:, 0] < -.07]
    press = coil.data.shape_keys.key_blocks['Extended']
    # Shared mounts are in world space. The ring is local to the shin.
    T = B.TEAL
    anchors = [B.anchor(T, part+'_L') for part in ('BOOT', 'ANKLE', 'THIGH', 'SHIN')]
    anchors.append(race)
    takeoff, touch, loaded = 526, B.BRAKE-6, B.BRAKE
    start = B.T(takeoff)
    hit = B.T(touch)
    mark, flat = B.foot(T, 'L', B.T(loaded))
    ax = V((-B.ANKLE_BACK, 0, B.ANKLE[T]))
    pitch_keys = ((526,0), (530,8), (533,3), (537,-17),
                  (539,-20), (541,-14), (544,-4), (547,0))
    # Carry the lifted shoe to the heel patch. The last six frames roll
    # around the heel, before the loaded shoe starts its 351 mm skid.
    def solve(f):
        t = B.now(f)
        u = B.sat((t-start)/(hit-start))
        toe = B.track(pitch_keys, t)[0]
        origin, yaw = B.foot(T, 'L', start)
        swing = B.smooth(u)
        yaw = yaw.slerp(flat, swing)
        shoe = yaw @ B.rot(0, toe)
        p = origin.lerp(mark, swing)+(shoe @ B.X-yaw @ B.X)*(.14*swing)
        support = -float(np.min(heel @ np.array(shoe.inverted() @ B.Z)))
        # Ease into the camber, ending on the heel with the instep up.
        p.z = .111*4*u*(1-u)*(1.2-.4*u)+support*B.ramp(t, B.T(532), B.T(539))
        ankle = p+shoe @ ax
        root, hip_q = B.place(T, t)[:2]
        hip = root+hip_q @ V((0, B.HIP[T], 0))
        hint = hip_q @ V((1,.34,0))+.34*(shoe @ B.X)
        thigh, shin, end = B.ik(hip, ankle, B.THIGH[T], B.SHIN[T], hint, True)
        if (end-ankle).length > .0001:
            raise ValueError('leading leg exceeds its travel')
        azimuth = (shoe @ B.Z).rotation_difference(shin[1] @ B.Z) @ shoe
        ring = -B.Z*B.SHIN[T], shin[1].inverted() @ azimuth
        eye = shoe @ V((-.018,.046,.006))
        socket = azimuth @ V((-.026,.037,.156))
        return ((p, shoe), (ankle, shoe), thigh, shin, ring), (socket-eye).length

    first, last = (B.local('S6', B.T(k)) for k in (takeoff, loaded))
    frames = {first+i/4 for i in range(round(4*(last-first))+1)}
    for obj in anchors+[coil.data.shape_keys]:
        for curve in _channels(obj).values():
            frames.update(k.co.x for k in curve.keyframe_points if first <= k.co.x <= last)
    keys = [(f, *solve(f)) for f in sorted(frames)]
    for i, obj in enumerate(anchors):
        curves = _channels(obj)
        for f, poses, length in keys:
            p, q = poses[i]
            prev = Q(tuple(curves['rotation_quaternion', j].evaluate(f) for j in range(4)))
            if prev.dot(q) < 0:
                q = -q
            obj.location, obj.rotation_quaternion = p, q
            obj.keyframe_insert('location', frame=f)
            obj.keyframe_insert('rotation_quaternion', frame=f)
        B.linear(obj)
    # Spring limits measured between the two seats in the JADE assembly.
    for f, poses, length in keys:
        press.value = (length-.122)/.060
        press.keyframe_insert('value', frame=f)
    B.linear(coil.data.shape_keys)


def _follow():
    """Cancel the shoulder turn at TEAL's yaw bearing while receiving.
    Read the keyed poses, including subframes. Keep both physical pivot
    points and the existing quaternion signs. Only edit the approach.
    """
    # Film frame, added yaw and pitch in degrees. Track in story time.
    pan = ((516, 0, 0), (523, 6, 0), (532, 21, 0), (538, 26, 7), (542, 26, 9),
         (547, 18, 7), (550, 10, 3), (554, 0, 0), (557, 0, 0))

    def read(curves, f):
        xyz = V(tuple(curves['location', i].evaluate(f) for i in range(3)))
        q = Q(tuple(curves['rotation_quaternion', i].evaluate(f) for i in range(4)))
        return xyz, q.normalized()

    head = _channels(B.anchor(B.TEAL, 'HEAD'))
    neck = _channels(B.anchor(B.TEAL, 'NECK'))
    frames = sorted({k.co.x for channels_ in (head, neck) for c in channels_.values()
                   for k in c.keyframe_points if 48 < k.co.x < 122})
    changes = {}
    for f in frames:
        center, yaw = read(neck, f)
        pos, look = read(head, f)
        t = B.now(f)
        y, p = B.track(pan, t)
        pivot = pos+look @ V(B.HEAD_PIVOT)
        swivel = Q(yaw @ B.Z, math.radians(y))
        yaw = swivel @ yaw
        look = Q(yaw @ B.Y, math.radians(p)) @ swivel @ look
        # Keep the iris on the lower incoming arc during the split.
        # Pitch on the trunnion. Return to the original brake by 107.
        follow = B.ramp(t,B.T(482),B.T(492))*(1.-B.ramp(t,B.T(528),B.T(539)))
        if follow:
            # As the chest opens away from the bird, compensate at
            # the yaw bearing. Close again before the braking step.
            target = B.shuttle(t-.008)[0]
            direction = yaw.inverted() @ (target-center)
            delta = math.atan2(direction.y,direction.x)
            trim = Q(yaw @ B.Z,follow*delta)
            swivel = trim @ swivel
            yaw, look = trim @ yaw, trim @ look
            v = look.inverted() @ (target-center-swivel @ (pivot-center)) + V(B.HEAD_PIVOT)
            look = Q(yaw @ B.Y, -follow*math.atan2(v.z,v.x)) @ look
        pos = center+swivel @ (pivot-center)-look @ V(B.HEAD_PIVOT)
        changes[f] = (pos, look, yaw)

    for curves, path, n in ((head, 'location', 0), (head, 'rotation_quaternion', 1),
                          (neck, 'rotation_quaternion', 2)):
        for (name, i), curve in curves.items():
            if name != path:
                continue
            for k in curve.keyframe_points:
                if k.co.x in changes:
                    k.co.y = changes[k.co.x][n][i]
            curve.update()


def _return(sc, label, source, target, size, watts, tint, receivers, spread=91):
    name = 'S6_'+label
    bulb = bpy.data.lights.new(name, 'AREA')
    bulb.shape = 'RECTANGLE'
    bulb.size, bulb.size_y = size
    bulb.energy = watts
    bulb.color = tint
    bulb.spread = math.radians(spread)
    bulb.cycles.max_bounces = 1
    o = bpy.data.objects.new(name, bulb)
    B.collection('S6').objects.link(o)
    o.location = source
    o.rotation_euler = (V(target)-V(source)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_volume_scatter = False
    cards = bpy.data.collections.new(name+' receivers')
    for ob in sc.objects:
        if ob.type in {'MESH', 'CURVE'} and ob.name.startswith(receivers):
            cards.objects.link(ob)
    o.light_linking.receiver_collection = cards


def _light(sc):
    sc.view_settings.exposure -= .026
    # Let the warm return off the gallery pick out the feathers against
    # the cooler strings. Leave the sun, the haze and the floor pattern alone.
    for name, scale in [('LOOK_North_return', .675), ('LOOK_High_return', .88)]:
        ob = sc.objects.get(name)
        if ob and ob.type == 'LIGHT':
            ob.data.energy *= scale
    actors = ('ARMS_', 'RED_', 'CORE_', 'TEAL_', 'JADE_', 'GRIP_', 'RACKET_', 'BIRD_')
    _return(sc, 'Clear pane', (5.27, 4.18, 7.3), (.85, .25, .97),
            (2.55, .86), 596, (1.,.697, .384), actors)
    _return(sc, 'West gallery', (-3.67, -3.75, 4.28), (1.28, .31, .83),
            (3.08, .72), 52, (.496, .747, 1.), ('TEAL_', 'JADE_', 'GRIP_', 'RACKET_T'))
    _return(sc, 'Gauze', (-1.83, -4.05, 2.565), (-2.04, -.33, 1.45),
            (3.24, 2.12), 53, (1.,.907, .761), ('BIRD_',))

    _return(sc, 'Rail', (.82, 3.38, 4.01), (-1.61, -.21, 1.94),
            (2.02, .26), 218, (1.,.681, .378), ('ARMS_', 'RED_', 'CORE_', 'RACKET_R'))
    # A low reflection up the lifted arm and a broad strip of sky
    # where the feathers clear the roof truss.
    _return(sc, 'Court return', (-1.88, -2.348, .758), (-.36, .015, 2.8),
            (1.78, 1.038), 39., (1., .856, .651), ('RACKET_R', 'ARMS_', 'RED_', 'CORE_'), 38)
    _return(sc, 'Clerestory', (-5.19, -2.97, 4.97), (-1.95, -1.44, 4.22),
            (1.54, .94), 87, (.751, .893, 1.), ('BIRD_',), 43)


def apply():
    global B
    B = stroke.rebuild(B,'S6',_prepare)
    sc = bpy.context.scene
    stroke.dress(B,sc,true_from=(470,500))
    cam = sc.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    _follow()
    _heel(sc)
    _lint()
    guides = _occlusion(sc)
    wear_red.apply()
    wear_teal.apply()
    _light(sc)
    _north(sc)
    # Project from just inside the west edge of the high light.
    pane = bpy.data.objects.new('S6_West pane edge',None)
    pane.parent = sc.objects['S6_Clear pane']
    B.collection('S6').objects.link(pane)
    pane.location = (1.18,0.,0.)
    for guide in guides:
        aim = guide.constraints.new('DAMPED_TRACK')
        aim.target, aim.track_axis = pane, 'TRACK_NEGATIVE_Z'
    data.dof.focus_object = None
    data.sensor_fit = 'HORIZONTAL'
    samples = []
    # Half-frame samples include a spare frame at either end for the shutter.
    for i in range(2*(B.N+1)+1):
        f = i*.5
        c, q, mm, dist, stop = camera(f)
        samples.append((f, c, q))
        _zoom(data,mm)
        data.dof.focus_distance = dist
        zone = filmlook.dof(cam, 'wide', stop)
        if f in (1, 25, 110, 122, 171, 209, 220):
            print('S6 focus', f, zone)
        data.keyframe_insert('lens', frame=f)
        data.keyframe_insert('sensor_width', frame=f)
        data.dof.keyframe_insert('focus_distance', frame=f)
        data.dof.keyframe_insert('aperture_fstop', frame=f)
    B.keyposes(cam, samples)
    B.linear(data)
    filmlook.motion_blur(sc, .42)
    sc.frame_set(1)
    stroke.check(B,'S6')
