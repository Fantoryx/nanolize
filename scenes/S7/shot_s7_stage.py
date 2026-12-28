"""Local S7 performance. Build every dependent part against the same new marks."""
import functools
import importlib
import importlib.util
import json
import math
import os
import sys

import bpy
from mathutils import Vector as V, Quaternion as Q

import shot_s7_marks as marks

# Contact envelope of the moulded treads (x,z in mm). At high heel
# angles the tread rolls onto the shoulder of the last block of rubber.
_SUPPORT = {
    'RED': ((-155.05,0),(153.84,0),(155.45,.67),(163.65,16.35),(165,19.6)),
    'TEAL': ((-137.82,1.84),(-133.36,.40),(-132.36,.11),(-131.48,0),
             (123.55,0),(126.41,.77),(130.21,2.01),(131.32,2.48),(133.17,3.37),
             (134.57,4.1),(136.87,5.45),(141.2,8.17),(142.52,9.41),(143.01,11.22)),
}


def _height(actor, pitch):
    a = math.radians(pitch)
    u, v = math.sin(a), math.cos(a)
    return max(x*u-z*v for x,z in _SUPPORT[actor]) * .001


@functools.lru_cache(None)
def _roll(actor, pitch):
    """Advance a moulded sole without slip, including the rounded toe.

    The centre travels the length of tread rolled onto the boards less
    the horizontal projection from the centre to the new contact point.
    """
    a = math.radians(pitch)
    points = _SUPPORT[actor]
    x, z = points[0]
    arc = x
    for nx, nz in points[1:]:
        dx, dz = nx-x, nz-z
        if math.atan2(dz, dx) > a:
            break
        arc += math.hypot(dx, dz)
        x, z = nx, nz
    # The chamfer at the back makes the path slightly longer than X.
    heel = next(i for i,p in enumerate(points) if p[1] == 0)
    arc -= sum(math.dist(p,q) - (q[0]-p[0])
               for p,q in zip(points[:heel], points[1:]))
    return (arc - x*math.cos(a) - z*math.sin(a)) * .001


def install(B):
    """Replace just the S7 end of the pose tables on a fresh copy of base."""
    for table, rows in ((B.ROOTS,marks.ROOTS), (B.STEPS,marks.STEPS),
                        (B._SWINGS,marks.SWINGS), (B._FREE,marks.FREE), (B.LOOK,marks.LOOK)):
        for k,tail in rows.items():
            table[k] = tuple(v for v in table[k] if v[0]<640) + tail
    B.SALUTE = (0.,-.299,2.06)

    def salute(actor):
        # Solve the support point of each rotated ellipse along court X.
        d = 1 if actor == B.RED else -1
        axis = V((d*.788,0,.616)).normalized()
        q = B.basis(axis,-B.Y)
        r = q @ B.Y
        a, b = B.HOOP[0]/2, B.HOOP[1]/2
        tip = (r * (r.x*a*a) + axis * (axis.x*b*b))/math.hypot(r.x*a,axis.x*b)
        return V(B.SALUTE) - d*tip - axis*B.BED, q

    B.salute = salute
    strokes = B._hands

    @functools.lru_cache(None)
    def hands(actor):
        # Preserve every earlier stroke. Rebuild the tail from the
        # handle marks, then use offsets from the shared contact pose.
        seq = [r for r in strokes(actor) if r[0]<B.T(640)]
        for f,midpoint,direction,normal in marks.SWINGS[actor]:
            r = B.basis(direction,normal)
            p = V(midpoint) - (r@B.Z)*(.080-B.BUTT)
            if r.dot(Q(seq[-1][4:]))<0:
                r.negate()
            seq.append((B.T(f),*p,*r))
        g, q = salute(actor)
        d = 1 if actor == B.RED else -1
        for f,dx,dz,dy,angle in marks.SALUTE[actor]:
            p = g + V((d*dx,dy,dz))
            r = B.rot(0,d*angle) @ q
            if r.dot(Q(seq[-1][4:]))<0:
                r.negate()
            seq.append((B.T(f),*p,*r))
        return seq
    B._hands = hands
    prior_foot,prior_place,prior_head = B.foot,B.place,B.head

    def film(t):
        return 652.0 + (t-B.T(652))*B.FPS

    def foot(actor,side,t):
        if t < B.T(651):
            return prior_foot(actor,side,t)
        f = film(t)
        (_,_,x0,y0,r0,_),(a,b,x1,y1,r1,h) = marks.STEPS[actor,side]
        kneel = actor == B.TEAL and side=='L'
        stride = actor == B.RED and side=='L'
        rise = 78 if kneel else 38
        u = B.sat((f-a)/(b-a))
        w = B.smooth(u)
        if stride:
            # The far boot passes the near leg early. The heel reaches out
            # in front and hangs a moment before the foot takes the load.
            w = B.pchip(((0,0),(.35,.615),(.70,.888),(1,1)),u)[0]
        x,y,yaw = B.mix(x0,x1,w), B.mix(y0,y1,w), B.mix(r0,r1,w)
        if f <= a:
            tilt = (B.pchip(((667,0),(674,61),(677,76),(681,78)),f)[0]
                    if kneel else rise*B.ramp(f,a-.17*B.FPS,a))
        elif f < b:
            tilt = B.pchip(((0,rise),(.32,rise*.64),(.73,-7),(1,-18)),u)[0]
        else:
            tilt = -18*(1-B.ramp(f,b,b+.10*B.FPS))
        # Pin the local contact edge during roll-off and roll-on. Match
        # the arc tangentially in plan, avoiding a slide after heel strike.
        shift = _roll(actor,tilt)
        z = _height(actor,tilt)
        if 0 < u < 1:
            z = B.mix(_height(actor,rise),_height(actor,-18),w) + 4*u*(1-u)*h
            if stride:
                z += .194*B.ramp(u,0,.332)*(1-B.ramp(u,.332,.745))
        pt = V((x,y,z)) + B.rot(yaw) @ V((shift,0,0))
        return pt, B.rot(yaw,tilt)

    B.foot = foot

    def place(actor,t):
        if t < B.T(651):
            return prior_place(actor,t)
        f = film(t)
        x,y,z,yaw,turn,pitch,bank,sink = B.track(B.ROOTS[actor],t)
        feet = {s:foot(actor,s,t) for s in 'RL'}
        roll = .45*bank
        for s,sign in (('R',-1),('L',1)):
            a,b = marks.STEPS[actor,s][-1][:2]
            roll -= sign*(4 if actor==B.RED else 3)*B.ramp(f,a,a+2.6)*(1-B.ramp(f,b-2.6,b))
        qp = B.rot(yaw,.45*pitch,roll)
        q = B.rot(turn,pitch,bank)
        p = V((x,y,z))
        c = p+B.Z*.098 + q @ V((0,0,B.CHEST_Z[actor]-.098-sink))
        return p,qp,c,q,feet
    B.place = place

    def head(actor,t,c,q):
        if actor == B.RED or t < B.T(651):
            return prior_head(actor,t,c,q)
        yaw,pitch,bank = B.track(B.LOOK[actor],t)
        # Advance the gooseneck about the collar. Counter-rotate the camera
        # housing on its top pin so the sightline stays with the other player.
        lean = B.track(B.ROOTS[actor],t)[5]
        nod = 20*B.ramp(lean,15,32)
        base = c + q @ V(B.NECK[actor])
        neck = q @ B.rot(yaw,nod)
        socket = V(B.HEAD_PIVOT)
        pivot = base + neck @ (V(B.HEAD[actor])-V(B.NECK[actor])+socket)
        lens = neck @ B.rot(0,pitch-nod,bank)
        return (base,neck),(pivot-lens@socket,lens)
    B.head = head

    # Roll around the shoulder-to-grip line. This keeps the wrist on the
    # handle while giving the elbow a clear contour above the near thigh.
    solve = B.pose
    def pose(actor,t):
        joints = solve(actor,t)
        f = film(t)
        if actor == B.RED:
            swing = -26 * B.ramp(f,677,685)
        else:
            swing = 19 * B.ramp(f,665,675) * (1-B.ramp(f,689,696))
            swing += 16 * B.ramp(f,696,704)
        if swing:
            hand = B.RACKET_HAND[actor]
            root = joints['UPPER_'+hand][0]
            axis = (joints['GRIP'][0]-root).normalized()
            turn = Q(axis,math.radians(swing))
            for link in ('UPPER_','FORE_','WRIST_'):
                pos,ori = joints[link+hand]
                joints[link+hand] = root + turn @ (pos-root), turn @ ori
        return joints
    B.pose = pose

    # Key the contacts through the shutter edges. All attachments use the
    # same poses, including the flexible feeds and wrist turntables.
    strike = B.strike_frames
    def samples():
        if B.SHOT != 'S7':
            return strike()
        return [(i*.25,B.now(i*.25)) for i in range(4*(B.N+1)+1)]
    B.strike_frames = samples


def _drop(name):
    coll = bpy.data.collections.get(name)
    if coll is None:
        return
    for ob in list(coll.all_objects):
        bpy.data.objects.remove(ob,do_unlink=True)
    for child in list(coll.children_recursive):
        bpy.data.collections.remove(child)
    bpy.data.collections.remove(coll)


def _steam():
    """Keep the thin core visible as the valve pressure falls in the hold."""
    mat = bpy.data.materials.get('LIFE_Steam whisper A condensation')
    if not mat:
        return

    def upstream(node, socket=0):
        return node.inputs[socket].links[0].from_node

    # Keep LIFE's plume path and fine folds. Lower the contrast of the
    # pockets of clear air so the thread survives crossing a bright bench.
    scatter = next(n for n in mat.node_tree.nodes if n.type == 'VOLUME_SCATTER')
    profile = upstream(upstream(scatter, 'Density'))
    folds, jet = upstream(profile), upstream(profile, 1)
    ridge, breakup = upstream(folds), upstream(folds, 1)
    upstream(ridge).inputs[2].default_value = .815
    ridge.inputs[2].default_value = .019
    breakup.inputs[1].default_value = 2.82
    breakup.inputs[2].default_value = -.88
    # Ease the jet into the first curl over 27 cm. As the pack turns out
    # of the light and valve pressure falls, hold the bright part at the lip.
    taper = upstream(jet)
    upstream(taper).inputs[1].default_value = 3.65
    for frame, strength in ((12, .39), (19, .51), (32, .83), (62, .83), (68, 1.58)):
        for i, value in ((1, .083-strength), (2, strength)):
            taper.inputs[i].default_value = value
            taper.inputs[i].keyframe_insert('default_value', frame=frame)


def rebuild(old):
    # Re-evaluate the packages in normal order. Neither shared code nor
    # the saved poses of a neighbouring take are edited on disk.
    path = old.__file__
    here = os.path.dirname(path)
    layers = (('finish','finish'), ('surface','apply'), ('motion','apply'),
              ('look','apply'), ('cams','apply'))
    active = [(name,call) for name,call in layers if name in sys.modules]
    directory = os.path.dirname(__file__)
    candidates = (directory, os.path.join(directory, 'live'), here)
    table = next(os.path.join(d, 'regions.json') for d in candidates
                 if os.path.isfile(os.path.join(d, 'regions.json')))
    with open(table, encoding='utf-8') as data:
        names = ['region_'+r['id'].lower() for r in json.load(data)]
    active_regions = [name for name in names if name in sys.modules]
    for name in list(sys.modules):
        if name.startswith('region_') or name in dict(active):
            del sys.modules[name]
    spec = importlib.util.spec_from_file_location('base',path)
    B = importlib.util.module_from_spec(spec)
    sys.modules['base'] = B
    spec.loader.exec_module(B)
    install(B)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B.build_base()
    for name in active_regions:
        m = importlib.import_module(name)
        if name=='region_arms':
            m.SQUEEZES = tuple((705 if f==703 else f,v) for f,v in m.SQUEEZES)
            # Roll the shoulder guard on its bearing as the elbow comes up.
            # The skylight glances off its bevel through the held salute.
            bearing = m.shell_frame
            def shield(side,sign,direction,t):
                q = bearing(side,sign,direction,t)
                if side == 'R':
                    q = q @ B.rot(-19 * B.ramp(t,B.T(676),B.T(683)))
                return q
            m.shell_frame = shield
        if name=='region_grip':
            m.SALUTE_FRAME = 705
            # The new lunge keeps the shaft clear of the forearm axis.
            # No reversal of the wrist race is needed at the bow.
            m.AXIAL_PASSES = tuple(pair for pair in m.AXIAL_PASSES if pair[0]<640)
        if name=='region_life':
            # Keep the bleed connected to the moving pack from 12 to the cut.
            m.WHISPERS = ((0., 2.345, 5.2),)
        m.build()
        _drop('PROXY_'+name[7:].upper())
    _steam()
    for name,call in active:
        getattr(importlib.import_module(name),call)()
    B.setup_shot('S7')
    return B
