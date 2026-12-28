"""Lucia's left hand. Wrist offsets in mm from the board centre.
Angles use the axes of Lucia's own hand rig, in degrees.
"""
import math
import bpy
import craft
import base as B
from mathutils import Matrix, Quaternion, Vector


# Rows start with wrist xyz, yaw, pitch and roll. The remaining 21 values
# are the thumb's five angles and each finger's MCP, PIP, DIP and spread.
# Fitted to the skinned pads including the thickness of the nails.
NECK = (-31.567, -127.929, 124.071, -6.377, -5.571, 6.95,
        6.289, 38.858, -16.606, -9.812, -11.779,
        20.925, 46.268, 21.015, -8.401, 36, 43, 17, 5.5,
        40, 38, 16, 12.8, 34, 34, 15, 15.3)
SHOULDER = (-28.427, -143.802, 94.436, -8.892, -10.346, 12.331,
            11.632, 52.406, -6.184, -10.983, -23.522,
            30.966, 25.163, 11.371, -10.430, 56.301, 12.904, 1.562, 10.922,
            28, 37, 15, 13.8, 24, 36, 15, 16.5)
REST = (-34, -351, 9.065, 31.848, 5.586, 33.484, 11, 28, 5, 16, 15,
        15.173, 42, 16, -8.986, 25.561, 48.974, 20.341, -.39,
        34.573, 51.317, 23.503, 10.394, 28.102, 35.796, 17.162, 15.16)

# Slight rotation of the index and middle pads around the finger axes.
# Keep both fingernails off the peel as the second pad comes to rest.
ROLL_A = (-10.857, 1.977)
ROLL_B = (3.478, -21.035)


def turn(v):
    a,b,c = (math.radians(x) for x in v)
    return (Matrix.Rotation(-a,3,'Z') @ Matrix.Rotation(-b,3,'X')
            @ Matrix.Rotation(-c,3,'Y') @ Matrix(((0,1,0),(1,0,0),(0,0,-1))))


def marks(rig, teal, hk):
    H = rig.hand['L']
    inv = hk._frame(H['f0'], H['pn0']).transposed()

    def original(f):
        # Match the adjoining gestures in wrist space. Unwrap the palm
        # roll so she can turn the fingers underneath the board.
        p,q,ang,_ = teal.arm_pose(B.gf(f),'L',rig)
        w = p - q @ (inv @ (H['grip']-H['wrist']))
        b,c,a = (-math.degrees(x) for x in
                 (q.to_matrix() @ turn((0,0,0))).to_euler('YXZ'))
        vals = [u for nm in hk._FINGERS for u in ang[nm]]
        return (f, *((w-Vector(B.CUT))*1000), a,b,c%360,*vals)

    loose = (20,11,8,14,9, 16,23,11,-10.5, 16,24,12,4.2, 18,26,13,13.3, 19,27,13,22)
    gather = (18,25,1,9,4, 21,30,12,-8.5, 23,32,15,3.1, 26,34,16,11.8, 27,33,16,18.8)
    free = (19,22,7,21,12, 21,30,12,-7, 23,32,15,2, 26,34,16,10, 27,33,16,13)
    trailing = (19,22,7,21,12, 21,30,12,-7, 23,32,15,2, 26,34,16,12, 27,33,16,17)
    unfold = (29,4,-3,34,25, 15,37,4,-17, 8,48,1,-9, 12,31,9,1, 11,11,14,11)
    approach = original(109)
    return [
        original(16),original(17),original(18),
        (20.35,-103,-117,138,2,4,47,*loose),
        (22.3,-76,-143,132,.3,-5,20,*gather),
        (25,*NECK),(47,*NECK),
        (60,*SHOULDER),(73,*SHOULDER),
        (77,-49,-222,111,1,-11,13,*trailing),
        (81,-55,-287,91,16,1,21,*trailing),
        (85,-51,-333,41,31,9,26,*REST[6:]),
        (88,*REST),(102.3,*REST),
        (105,-27,-347,33,30,20,85,*free),
        (107,-5,-332,36,27,34,145,*unfold),
        (109,13,-304,28,26,43,198,*approach[7:]),
        (110,13,-282,27.5,*original(110)[4:]),
        original(111), original(112), original(113)
    ]


def guide(keys,f):
    v = list(B.at(keys,f))
    # Ease round the widening shoulder. Keep the index pad on the
    # peel and let the middle finger settle alongside it a little later.
    slide = B.at([(47,0),(50,.45),(53,1.38),(56,1.12),(60,0)],f)[0]
    # Roll from the neck onto the lower, narrower shoulder. The thumb
    # stays seated behind the fruit as the index takes the weight.
    towards, around = B.at([(47,0,0),(49,.35,.06),(50,.60,.22),
                            (52,1.34,1.26),(53,1.37,1.52),
                            (55,.90,1.40),(57,.66,.84),
                            (58,.48,.36),(59,.26,.09),(60,0,0)],f)
    v[1] += towards - slide
    v[0] += around
    v[18] -= 4.8*slide
    # Unwind the overlapping arcs of the two fingers on release.
    tilt = B.at([(73,0),(74,1.75),(75,2.8),(76,1.9),(78,0)],f)[0]
    v[14] += tilt*1.75
    v[18] -= tilt*1.85
    # Let the little finger follow the others around the rim.
    v[26] -= B.at([(105,0),(107,2),(108,8),(110,12),(111,6),(112,0)],f)[0]
    # Three fingertips stay on the wood. The index finger relaxes,
    # then leads the turn under the rim.
    release = B.at([(86,0),(91,2.7),(97,1.2),(102,-2.1),(105,0)],f)[0]
    v[11] += release
    v[12] += release*.68
    v[9] += .9*release
    # Rock off the outer fingertips as the forearm turns to take the board.
    v[2] -= B.at([(102,0),(103,1.46),(105,0)],f)[0]
    # The little and ring fingers soften while the bearing pads stay put.
    for i,delay in [(19,0),(23,1.2)]:
        curl = B.at([(22,0),(27,1.6),(33,-1.7),(42,1.4),(48,0),
                     (58,1.2),(64,-1.6),(70,2.6),(77,0)],f-delay)[0]
        v[i] += curl
        v[i+1] += curl*.7
        v[i+2] += curl*.34
    # A little more curl away from the cut. The outer digits close
    # in succession while the three bearing pads follow the same path.
    weight = B.at([(21,0.,0.), (30,.65,.46), (33,.54,.58), (41,.72,.87),
                   (46,.55,.68), (54,.66,.89), (62,.92,.97), (66,.86,.93),
                   (70,1.,1.), (74,.72,.96), (81,0.,0.)], f)
    for i,amount,flex in ((19,weight[0],(.6,10.,6.)), (23,weight[1],(-1.,14.,8.))):
        for j,angle in enumerate(flex):
            v[i+j] += angle*amount
    # Pivot the wrist round the line between thumb and index on the first stroke.
    p, rot = Vector(v[:3]), turn(v[3:6])
    angle = B.at([(24,0),(29,-2.3),(35,-3.2),(42,-.8),(47,0)],f)[0]
    if angle:
        origin = Vector((1.6,-15.2,77.0))
        twist = Matrix.Rotation(math.radians(angle),3,origin-Vector((-13.7,-8.2,85.4)))
        p = origin + twist @ (p-origin)
        rot = twist @ rot
    return Vector(B.CUT)+p*.001,rot,v[6:]


def apply():
    arm = bpy.data.objects.get('TEAL_Lucia')
    if not arm or arm.type != 'ARMATURE':
        return
    import region_teal as teal
    hk = teal.hk
    rig = hk._rig(arm)
    A = rig.arms['L']
    H = rig.hand['L']
    inv = hk._frame(H['f0'], H['pn0']).transposed()
    keys = marks(rig,teal,hk)
    mi = arm.matrix_world.inverted()
    curves = {(c.data_path,c.array_index):c for c in craft.curves(arm)}

    def channels(name,prop='rotation_quaternion'):
        path = arm.pose.bones[name].path_from_id(prop)
        return [curves[path,i] for i in range(3 if prop=='location' else 4)]

    # Read the existing spine keys into the solver. Only rewrite rotations
    # of the left arm and digits between the two shared gestures.
    torso = {n:channels(n) for n in [rig.root,*rig.spine]}
    root = channels(rig.root, 'location')
    bones = [A[k] for k in ('clav','upper','upper_tw','lower','lower_tw','hand')]
    bones += [n for row in rig.fingers['L'].values() for n in row]
    tracks = {n:channels(n) for n in bones}
    # Preserve the original tangents just inside both joins. Blender's
    # continuous-acceleration smoothing otherwise changes the exposure
    # before frame 18 and after frame 112, even with untouched key values.
    for row in tracks.values():
        for c in row:
            for f in (18,112):
                k = c.keyframe_points[f]
                k.handle_left_type = k.handle_right_type = 'FREE'
    last = {n:Quaternion([c.evaluate(18) for c in row]) for n,row in tracks.items()}
    max_miss = 0.
    # Bake the contact phases at the shutter endpoints too. Independent
    # Bezier interpolation of the joints can otherwise push the nails
    # into the pear even when the pads are seated on each whole frame.
    extra = []
    for tick in range(19*4,112*4):
        f = tick / 4
        if tick % 4 and not (24 < f < 74 or 87 < f < 102):
            continue
        pose = hk._Pose(rig)
        pose.off = rig.rest3[rig.root] @ Vector([c.evaluate(f) for c in root])
        for name,row in torso.items():
            pose.q[name] = Quaternion([c.evaluate(f) for c in row])
        wrist,rot,angles = guide(keys,f)
        target = mi @ wrist
        R = mi.to_3x3() @ rot @ inv
        elbow = B.at([(17,-2.197,-2.216,1.099),(19,-2.194,-2.213,1.097),
                      (27,-2.16,-2.25,1.10),(71,-2.17,-2.25,1.10),
                      (90,-2.25,-2.30,1.05),(103,-2.255,-2.3,1.056),
                      (111,-2.313,-2.285,1.083),(113,-2.327,-2.285,1.083)],f)
        pole = mi @ Vector(elbow) - pose.pos(A['upper'])
        # Open the elbow just enough to clear the bodice as she leans in.
        axis = target - pose.pos(A['upper'])
        swivel = B.at([(18,0),(25,18),(43,19),(55,27),(60,25),
                       (71,21),(80,10),(90,11),(100,6),(110,0)],f)[0]
        pole = Matrix.Rotation(math.radians(swivel),3,axis) @ pole
        # Reconcile the two non-coaxial forearm bones before baking.
        dest = target.copy()
        for _ in range(4):
            hk._arm_apply(pose,'L',dest,R,pole)
            err = target - pose.pos(A['hand'])
            dest += err
        max_miss = max(max_miss,err.length)
        hk._apply_fingers(pose,'L',teal.fingers((0,)*9+tuple(angles)))
        tilt = B.at([(18,0,0),(25,*ROLL_A),(47,*ROLL_A),
                     (60,*ROLL_B),(73,*ROLL_B),(82,0,0)],f)
        for finger,k in zip(('index','middle'),tilt):
            for bone,amount in zip(rig.fingers['L'][finger],(.56,.27,.17)):
                pose.q[bone] @= Quaternion((0,1,0),math.radians(k*amount))
        for name,row in tracks.items():
            q = pose.q.get(name,Quaternion()).copy()
            if q.dot(last[name]) < 0:
                q.negate()
            last[name] = q
            # TEAL has one key per frame starting at zero. Defer insertion
            # until after updating the existing keys by index.
            for c,k in zip(row,q):
                if tick % 4:
                    extra.append((c,f,k))
                else:
                    c.keyframe_points[int(f)].co.y = k
    for c,f,k in extra:
        c.keyframe_points.insert(f, k, options={'FAST'})
    for row in tracks.values():
        for c in row:
            c.update()
    if (bpy.data.objects.get('FRUIT_Handle_and_ferrule')
            and any('Shaft_pressure' in m.name for m in bpy.data.objects['TEAL_Lucia.body'].modifiers)):
        knife_thumb(arm,rig,teal,curves)
    arm.update_tag()
    print('S6 guiding wrist max residual mm',round(max_miss*1000,4))


def knife_thumb(arm, rig, teal, curves):
    """Bring the web closer to the walnut without levering the nail into
    the shaft. Joint offsets follow Lucia's existing roll of the knife.
    The first three values are opposition, radial closure and twist,
    followed by the two flexions, in degrees. No new wrist track.
    """
    hk = teal.hk
    bones = rig.fingers['R']['thumb']
    rows = {}
    for name in bones:
        path = arm.pose.bones[name].path_from_id('rotation_quaternion')
        rows[name] = [curves[path,i] for i in range(4)]
    rest = hk._Pose(rig)
    grip = hk._Pose(rig)
    keys=[(18,0,0,0,0,0),
          (28, -3.0, 7.41, -20.94, -5.73, 9.41),
          (34, -2.14, 7.87, -21.33, -5.79, 9.97),
          (45, -2.11, 8.13, -21.2, -6.12, 10.1),
          (51, -0.33, 8.38, -24.83, -8.37, 9.85),
          (57, 0.18, 8.48, -25.66, -9.75, 8.78),
          (64, -1.07, 8.21, -23.33, -8.47, 8.69),
          (67, -1.5, 8.07, -22.6, -7.72, 8.97),
          (71, -1.87, 7.95, -21.58, -7.05, 8.91),
          (75, -2.5, 7.86, -20.57, -5.66, 9.79),
          (81, -2.74, 7.72, -19.85, -5.11, 9.71),
          (87, -2.31, 7.71, -21.74, -6.9, 8.67),
          (94,0,0,0,0,0)]
    for f in range(19,94):
        angles = teal.knife_hand(B.gf(f),rig)[2]
        angles['thumb'][2] *= -1    # CMC twist is mirrored in teal.play
        hk._apply_fingers(rest,'R',angles)
        angles['thumb'] = [x+y for x,y in zip(angles['thumb'],B.at(keys,f))]
        hk._apply_fingers(grip,'R',angles)
        for name in bones:
            points = [c.keyframe_points[f] for c in rows[name]]
            q = Quaternion([p.co.y for p in points]) @ rest.q[name].inverted() @ grip.q[name]
            for p,s in zip(points,q):
                p.co.y = s
    for row in rows.values():
        for c in row:
            c.update()
