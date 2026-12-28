"""The conversations at supper, keyed over S4 in shot frames.

Read the base FK once, before adding any keys. A vessel carries its
fitted hand frame with it. The bend of the arm is solved independently, so
both hands can stay on a full pitcher even as the shoulder moves.
"""
from math import radians, degrees, atan2, asin, sin, cos, exp, sqrt, tanh

import bpy
from mathutils import Vector as V, Quaternion as Q, Matrix
import base as B
import craft
import humankit as hk

Z = V((0.,0.,1.))
F = V((0.,-1.,0.))
H, ease, at = B.heading, B.ease, B.at
FRAMES = range(44)


def rot(axis, a):
    return Matrix.Rotation(radians(a),3,axis)


def path(keys,f):
    return V(at(keys,f))


def sample(obj):
    curves = {(c.data_path,c.array_index):c for c in craft.curves(obj)}
    def get(key, f, value):
        vals = value.copy()
        for i in range(len(vals)):
            c = curves.get((key,i))
            if c:
                vals[i] = c.evaluate(f)
        return vals
    return get


class Vessel:
    def __init__(self,name):
        o = self.obj = bpy.data.objects[name]
        get = sample(o)
        self.old, self.delta = {}, {}
        for f in FRAMES:
            p = get('location',f,o.location)
            self.delta[f] = get('delta_location',f,o.delta_location)
            q = get('rotation_quaternion',f,o.rotation_quaternion)
            self.old[f] = Matrix.LocRotScale(p+self.delta[f],q.normalized(),None)
        self.track = {f:m.translation.copy() for f,m in self.old.items()}

    def move(self,f,p,q=None):
        o = self.obj
        original = self.old[f].to_quaternion()
        if q is None:
            q = original
        if q.dot(original)<0:
            q = -q
        o.location = p - self.delta[f]
        o.keyframe_insert('location',frame=f)
        if o.rotation_mode == 'QUATERNION':
            o.rotation_quaternion = q
            o.keyframe_insert('rotation_quaternion',frame=f)
        self.track[f] = p.copy()
        return Matrix.LocRotScale(p,q,None) @ self.old[f].inverted()

    def ripple(self,child,radius,gain):
        # Re-key the small meniscus modes to the acceleration of this offer.
        keys = bpy.data.objects[child].data.shape_keys
        p = lambda f:self.track[max(0,f)]
        omega = sqrt(9.81*1.841/radius)/24
        for f in FRAMES:
            wave = V()
            for k in range(39):
                j = f-k
                wave -= (p(j)-2*p(j-1)+p(j-2))*exp(-.124*k)*sin((k+.5)*omega)
            for key,x in zip(('Along','Across'),wave):
                v = keys.key_blocks[key]
                v.value = tanh(gain*x)
                v.keyframe_insert('value',frame=f)


class Actor:
    def __init__(self,arm):
        self.arm = arm
        rig = self.r = hk._rig(arm)
        self.m = arm.matrix_world.copy()
        self.mi = self.m.inverted()
        self.m3 = self.m.to_3x3()
        self.mi3 = self.mi.to_3x3()
        self.original = {}
        self.last = {}
        self.maxerr = {}
        get = sample(arm)
        bones = arm.pose.bones
        root = bones[rig.root]
        names = [b.name for b in bones if b.rotation_mode == 'QUATERNION']
        for f in FRAMES:
            p = hk._Pose(rig)
            p.off = rig.rest3[rig.root] @ get(root.path_from_id('location'),f,root.location)
            p.q = {n:get(bones[n].path_from_id('rotation_quaternion'),f,bones[n].rotation_quaternion).normalized()
                   for n in names}
            self.original[f] = p
        self.face_keys = {}
        for o in hk.parts(arm).values():
            sk = getattr(o.data,'shape_keys',None)
            if not sk:
                continue
            curves = {fc.data_path:fc for fc in craft.curves(sk)}
            for k in sk.key_blocks:
                c = curves.get(k.path_from_id('value'))
                if c:
                    self.face_keys.setdefault(k.name,[]).append((k,[c.evaluate(t) for t in FRAMES]))

    def begin(self,f):
        self.f = f
        self.old = self.original[f]
        self.p = hk._Pose(self.r)
        self.p.off = self.old.off.copy()
        self.p.q = self.old.q.copy()

    def end(self):
        # Always choose the quaternion hemisphere adjacent to the previous
        # sample, including the last sample before the match to S5.
        bones = self.arm.pose.bones
        for n in self.old.q.keys() | self.p.q.keys():
            q = self.p.q.get(n,Q())
            base = self.old.q.get(n,Q())
            if q is base or (q == base and n not in self.last):
                continue
            if q.dot(self.last.get(n,base)) < 0:
                q = -q
            self.last[n] = q
            b = bones[n]
            b.rotation_quaternion = q
            b.keyframe_insert('rotation_quaternion',frame=self.f)
        if (self.p.off-self.old.off).length > 1e-8:
            b = bones[self.r.root]
            b.location = self.r.rest3[self.r.root].inverted() @ self.p.off
            b.keyframe_insert('location',frame=self.f)

    def face(self,values,amount=1.):
        for u,x in values.items():
            for k,vals in self.face_keys.get(u,[]):
                k.value = (1-amount)*vals[self.f]+amount*B.clamp(x)
                k.keyframe_insert('value',frame=self.f)

    def stance(self,hips,compass,bow,lean,side,twist,left,right):
        r = self.r
        ref = (r.legs['R']['a0'] + r.legs['L']['a0'])*.5
        offset = self.mi @ V(hips) - ref
        facing = self.m3 @ F
        heading = degrees(atan2(facing.x,facing.y))
        commands = dict(hips=(offset.x,-offset.y,offset.z),turn=heading-compass,
                        bow=bow, lean=lean, side=side, twist=twist,
                        foot_L=left,foot_R=right,hand_R='rest',hand_L='rest')
        goals = dict(ch={name:[(self.f,v,'linear')] for name,v in commands.items()},idle=[])
        pose,_,_ = hk._solve(self.arm,r,goals,self.f,24,fingers=False)
        self.p.off = pose.off
        self.p.q.update(pose.q)
        self.p._m.clear()
        # The two halves of the thigh have slightly different axes.
        # Refine at the ankle after splitting the rotation, keeping sole pitch.
        for s,foot in [('L',left),('R',right)]:
            leg = r.legs[s]
            cmd = hk._foot_resolve(r,s,foot,self.mi)
            a,mat,lat,hd = hk._foot_frame(r,s,cmd)
            pole = hd*.7 + pose.delta(r.root)@F*.3 + lat*(.12 if s=='L' else -.12)
            trial = a.copy()
            for _ in range(4):
                trial += a - self.p.pos(leg['foot'])
                hk._ik2(self.p,leg['upper'],leg['upper_tw'],leg['lower'],
                        leg['a0'],leg['b0'],leg['c0'],trial,pole,(0,-1,0))
                self.p.orient(leg['foot'],mat @ r.rest3[leg['foot']])
            self.measure('sole '+s,(self.p.pos(leg['foot'])-a).length)

    def measure(self,k,err):
        self.maxerr[k] = max(err, self.maxerr.get(k,0.))

    def bow(self,axis,angle):
        for joint,part in zip(self.r.spine,(.40,.25,.18,.12,.05)):
            self.p.turn(joint,rot(self.mi3@V(axis),angle*part))

    def look(self,az,pitch,roll,target,w=1.):
        # Share the head turn along the neck. The gaze can land before
        # the chin comes round. Keep the blink on the original face.
        head = self.r.neck[-1]
        aim = self.mi3 @ rot('Z',180-az) @ rot('X',-pitch) @ rot('Y',roll)
        diff = (aim @ self.p.delta(head).inverted()).to_quaternion()
        for n,part in zip(self.r.neck,(.2,.2,.2,.4)):
            self.p.turn(n,Q().slerp(diff,w*part).to_matrix())
        for n,side in [('eye.L','Left'),('eye.R','Right')]:
            base = self.p.delta(head)
            v = base.inverted() @ (self.mi @ V(target)-self.p.pos(n)).normalized()
            yaw = max(-25,min(25,degrees(atan2(v.x,-v.y))))
            tilt = max(-23,min(23,degrees(asin(v.z))))
            R = base @ rot('Z',yaw) @ rot('X',-tilt)
            q = self.old.delta(n).to_quaternion().slerp(R.to_quaternion(),w)
            self.p.orient(n,q.to_matrix() @ self.r.rest3[n])
            out = yaw if side=='Left' else -yaw
            self.face({'eyeLookUp'+side:tilt/30., 'eyeLookDown'+side:-tilt/30.,
                       'eyeLookOut'+side:out/40.,'eyeLookIn'+side:-out/40.},w)

    def free(self,s,wrist,palm,fingers,pole,curl=None,w=1.,pin=False):
        h = self.r.hand[s]
        A = self.r.arms[s]
        direction = hk._frame(self.mi3@V(fingers),self.mi3@V(palm))
        R = direction @ hk._frame(h['f0'],h['pn0']).transposed()
        W = self.mi @ V(wrist)
        if not pin:
            W = self.old.pos(A['hand']).lerp(W,w)
        R = self.old.delta(A['hand']).to_quaternion().slerp(R.to_quaternion(),w).to_matrix()
        self.solve(s,W,R,pole,w)
        if curl:
            hk._apply_fingers(self.p,s,hk._finger_angles(curl))
            if w<1:
                for name,q in list(self.p.q.items()):
                    if name.startswith('finger') and name.endswith('.'+s):
                        self.p.local(name,self.old.q.get(name,Q()).slerp(q,w))

    def hold(self,s,motion,pole,w=1.):
        hand = self.r.arms[s]['hand']
        local = self.mi @ motion @ self.m
        self.solve(s,local@self.old.pos(hand),local.to_3x3()@self.old.delta(hand),pole,w)

    def solve(self,s,W,R,pole,w):
        A = self.r.arms[s]
        p = self.p
        e = self.old.pos(A['lower']).lerp(self.mi @ V(pole),w)
        p.local(A['clav'],Q())
        guide = e-p.pos(A['upper'])
        guess = W.copy()
        for i in range(5):
            hk._arm_apply(p,s,guess,R,guide)
            err = W-p.pos(A['hand'])
            if err.length < .000008 or err.length > .03:
                break
            guess += err
        self.measure('wrist '+s,err.length)


def child(a,f):
    # One small demonstration, palms facing each other. A reply takes
    # the place of the two overhead swings. He keeps his shoes planted.
    sway,bow,lean,turn,chin = at([
        (0,-.006,1,2,-1,6),(9,-.005,1.4,2.4,-.5,8),
        (16,.001,2,3.2,1.6,7),(20,.006,1,1,1,10),
        (27,.003,1,2.3,-1,7.8),(35,-.003,1.2,3.5,-1.4,6.5),(43,0.,1.4,1,1,8)],f)
    z = (a.r.legs['L']['a0'].z+a.r.legs['R']['a0'].z)*.5-.012
    a.stance((-7.55+sway,-2.50+sway,z-.55*abs(sway)),93,bow,lean,1.2,turn,
             dict(at=(-7.583,-2.396,0),dir=10),dict(at=(-7.504,-2.603,0),dir=-8))
    a.look(100.-turn,chin-.3,2.-turn,(-5.334,-2.59,1.55))
    beat = ease(f,12,19)-ease(f,19,26)
    x,y,z = at([(0,.219,.121,.975),(9,.215,.11,.983),
                (15,.229,.116,.994),(19,.252,.135,1.027),(26,.24,.114,.987),
                (33,.226,.104,.983),(43,.216,.117,.986)],f)
    a.free('R',(-7.55+x,-2.50-y,z-.008),(.34,1,.15+.07*beat),(.93,.24+.23*beat,.5-.105*beat),
           (-7.47,-2.749,.819),dict(index=(10-5*beat,17-9*beat,10-4*beat,3),
                 middle=(16-8*beat,21-11*beat,14-6*beat,0),
                 ring=(18-8*beat,25-12*beat,16-5*beat,-2),
                 pinky=(23-13*beat,29-8*beat,17-5*beat,-5),
                 thumb=(18+5*beat,-5,8,16,7)))
    x,y,z = at([(0,.194,.115,.983),(11,.206,.103,.971),(17,.195,.099,.975),
                (23,.21,.112,.993),(31,.203,.105,.979),(43,.199,.114,.968)],f)
    a.free('L',(-7.55+x,-2.50+y,z),(-.16,-1,.31),(.9,-.22,.49+.06*beat),
           (-7.49,-2.304,.825),dict(curl=.22-.047*beat,spread=3.,
                                     index=(10,15,9,3),pinky=(22,27,18,-6),
                                     thumb=(14,-1,6,12,9)))
    talk,smile = at([(0,.049,.32),(7,.135,.34),(10,.024,.31),(15,.21,.415),
                    (18,.036,.36),(21,.24,.448),(25,.021,.37),(29,.178,.39),
                    (34,.02,.41),(43,.038,.34)],f)
    face = dict(jawOpen=talk,mouthSmileLeft=smile*.91,mouthSmileRight=smile,
                mouthPucker=.055*beat)
    for side in ('Left','Right'):
        face.update({'mouthUpperUp'+side:.05,'mouthLowerDown'+side:.03,
                     'cheekSquint'+side:smile*.51,'eyeSquint'+side:.11,
                     'mouthDimple'+side:.065})
    a.face(face)


def listener(a,f):
    # The response is a slight nod into the space between them.
    import region_bald_act as bald
    bow,lean,az,dip = at([(0,7,4,-71,20),(11,8,4.5,-72,21),
                          (17,8,5,-74,19.5),(23,9,5,-75,25),
                          (30,8,4,-73,20),(43,7.5,4,-72,21)],f)
    pos = V((-5.065,-2.67,0))
    a.stance((*pos.xy,.916),-73,bow,lean,-.6,-73-az,
             dict(at=(-5.101,-2.807,0),dir=175),dict(at=(-5.035,-2.542,0),dir=152))
    a.look(az+2.,-dip,2.,(-7.43,-2.492,1.203))
    for s in 'LR':
        right = s=='R'
        out = H(az+90 if right else az-90)
        front = H(az)
        w = pos+out*(.214 if right else .236)+front*((.206 if right else .203)+.002*(dip-20))
        w.z = .898+.001*(dip-20) if right else .858
        pole = pos+out*.283-front*.018+Z*1.10
        cmd = dict(at=w,elbow=pole,fingers=front*(.625 if right else .32)-Z-.058*out,
                   palm=-out-.164*front+.064*Z)
        bald.arm_ik(a.p,s,cmd,a.mi)
        relaxed = dict(index=(6,13,7,3),middle=(9,16,9,0),ring=(13,18,9,-1),
                       pinky=(17,24,14,-4),thumb=(12,-3,8,10,9))
        hk._apply_fingers(a.p,s,hk._finger_angles(relaxed))
        a.measure('wrist '+s,(a.m@a.p.pos(a.r.arms[s]['hand'])-w).length)


# The upper wall of the tumbler touches the lip above the fingertips.
# Both are upright. The offset includes the fluting and the poured lip.
_TOAST_JUG = V((-3.049,-1.619,1.339))
_TOAST_GLASS = _TOAST_JUG + V((.071066,-.071066,.073))


def host(a,f,jug):
    extension = ease(f,14,32)
    # Follow the offer from the hips. Keep the original foot plants.
    t = at([(24,0.),(27,.10),(32,.80),(34,.97),(35,1.),
            (36,.974),(38,.78),(41,.30),(43,.19)],f)[0]
    a.stance((-3.658+.044*t,-.92-.064*t,1.003-.025*t),137,
              .55+24*t,.71-.29*extension+2*t,.2,-3.2*extension,
              dict(at=(-3.427,-.779,0),dir=-36),dict(at=(-3.82,-1.071,0),dir=-63))
    az,pitch,roll = at([(0,147,-4,1),(12,149,-5,1),(21,150,-3,2.6),
                         (28,151,-4.7,1.5),(35,149,-5.8,.5),(43,147,-4,1)],f)
    # Follow Sandro's face as he lifts his gaze from the loaf.
    eyes = path([(0,-3.038,-2.346,1.595),(15,-3.055,-2.317,1.577),
                 (21,-3.077,-2.38,1.651),(28,-3.012,-2.434,1.666),
                 (34,-3.011,-2.235,1.651),(41,-2.933,-2.233,1.67)],f)
    a.look(az,pitch,roll,eyes)
    p = path([(0,-3.401,-1.172,1.274),(9,-3.407,-1.167,1.277),
              (15,-3.40,-1.17,1.28),(21,-3.36,-1.21,1.30),
              (28,-3.26,-1.32,1.35),(32,-3.24,-1.34,1.36),
              (43,-3.238,-1.342,1.357)],f)
    # Turn the handle out of the shirt. Both hands keep their grips
    # throughout the offer, including the thumb over the ear.
    # Just below Salvo's face even at full extension, against his dark shirt.
    p += V((.015,-.021,-.009-.012*extension))
    advance = (_TOAST_JUG-p)*t
    p += advance
    q = Q(Z,radians(15.-2.5*extension))
    jug.move(f,p,q)
    for s in 'RL':
        source = 19 if s=='R' else 9
        ref = a.original[source]
        bone = a.r.arms[s]['hand']
        grip = jug.old[source].inverted() @ a.m
        if s=='L':
            # The heel of the hand bears the foot ring. The four pads
            # turn up along the clay while the elbow stays close to his side.
            grip = Matrix.Rotation(radians(2.),4,'Z') @ Matrix.Translation((0,.022,.001)) @ grip
        g = a.mi @ Matrix.LocRotScale(p,q,None) @ grip
        pole = ((-3.86,-1.195-.155*extension,1.12-.06*extension) if s=='R'
                else (-3.298+.05*extension,-.952-.15*extension,1.057+.06*extension))
        for finger in a.r.fingers[s].values():
            for k in finger:
                a.p.local(k,ref.q[k])
        a.solve(s,g@ref.pos(bone),g.to_3x3()@ref.delta(bone),V(pole)+advance*.55,1.)
        if s=='L':
            cradle = dict(thumb=(4,-5,3,5,9),index=(-2,34,17,2.5),
                          middle=(-3,33,16,1),ring=(-3,27,13,-2),pinky=(-4,23,12,-10))
            hk._apply_fingers(a.p,s,hk._finger_angles(cradle))
    if f==43:
        jug.ripple('GUESTS_Pitcher water',.03935,28)


def yellow(a,f,lemon):
    # Turn on the stool, preserving her hand on her knee and the
    # distribution of weight between the seat and the two soles.
    R = rot('Z',-34.)
    centre = a.mi @ V((-5.6,-.8,.565))
    root = a.r.root
    orig = a.p.pos(root)
    a.p.turn(root,R)
    a.p.off += centre+R@(orig-centre)-orig
    a.p._m.clear()
    lift = ease(f,5,21)-ease(f,24,40)
    p = V((-5.452+.008*lift,-1.13-.009*lift,.996+.036*lift))
    a.look(151,-26+2*lift,-3.,p)
    d = lemon.move(f,p,Q(Z,radians(-16)))
    a.hold('R',d,(-5.806,-1.032,.81))
    if f==43:
        lemon.ripple('GUESTS_Yellow drink',.029,57)


def neighbour(a,f,cup):
    w = 1.-ease(f,28,41)
    nod = ease(f,9,17)-ease(f,17,26)
    a.bow((0,1,0),(-13.7-1.6*nod)*w)
    a.bow((1,0,0),4.*w)
    a.look(-96-2*nod,-6.-4*nod,1.7,(-4.311,-2.807,1.166),w)
    # Roll the empty cup inward, bringing the open rim into view while
    # keeping her hand almost in line with her forearm.
    p = path([(0,-4.091,-2.568,.948),(10,-4.097,-2.576,.973),
              (17,-4.113,-2.568,.956),(23,-4.096,-2.588,.981),
              (28,-4.092,-2.574,.964)],f)
    p = cup.old[f].translation.lerp(p,w)
    beat = ease(f,13,21)-ease(f,21,29)
    q = Q(Z,radians((-2.+3.*beat)*w)) @ Q((1.,0.,0.),radians((-7.-3.5*beat)*w))
    q = q @ cup.old[f].to_quaternion()
    motion = cup.move(f,p,q)
    a.hold('R',motion,(-3.897,-2.414,.879),w)
    # Keep the answering, palm-up gesture below the cup.
    a.free('L',(-4.150-.027*beat,-2.704+.02*beat,.764+.018*beat),
           (.42-.18*beat,.35,.88),(-.54,.82,.1+beat*.14),(-4.08,-2.928,.748),
           dict(curl=.18-.09*beat,spread=4.,thumb=(9,-5,4,12,8),
                pinky=(21-6*beat,23-6*beat,14,-5)),w)


def elder(a,f,fan):
    w = 1.-ease(f,28,41)
    reply = ease(f,15,24)-ease(f,24,31)
    a.bow((0,1,0),w*(16.7+1.4*reply))
    a.bow((1,0,0),w*4.)
    a.look(78.,7.-3.2*reply,-5.+reply,(-4.086,-2.771,1.195),w)
    # A short, quiet answer, then back to the shared head turn.
    word = at([(0,.012),(14,.022),(19,.132),(22,.038),(25,.09),(30,.02)],f)[0]
    a.face(dict(mouthSmileRight=.26+.22*reply,mouthSmileLeft=.25+.18*reply,
                mouthDimpleRight=.078+.074*reply,cheekSquintRight=.096+.08*reply,
                cheekSquintLeft=.085+.081*reply,browInnerUp=.071*reply,jawOpen=word),w)
    p = fan.old[f].translation.lerp(V((-4.330,-2.630,.65555)),w)
    # Swing out over her knees before bringing the fan upright.
    p += V((.011,.130,.002))*(ease(f,28,35)-ease(f,35,41))
    p -= V((.032,.005,0))*(ease(f,33,37)-ease(f,37,41))
    # Roll the round haft within the fingers as it comes off her lap.
    flat = rot('Z',80) @ rot('X',-96) @ rot('Z',-116)
    grip = fan.old[f].to_quaternion().slerp(flat.to_quaternion(),w)
    fan.move(f,p,grip @ Q(Z,radians(116*w)))
    motion = Matrix.LocRotScale(p,grip,None) @ fan.old[f].inverted()
    a.hold('R',motion,(-4.310,-2.941,.738),w)
    if f == 0:
        # No drag in the woven disk or rim while it rests on her skirt.
        for child in fan.obj.children:
            keys = getattr(child.data,'shape_keys',None)
            if keys:
                for c in craft.curves(keys):
                    if 'Drag' in c.data_path:
                        for k in c.keyframe_points:
                            k.co.y *= ease(k.co.x,28,37)
                        c.update()
    # Left hand stays settled on the skirt as she leans in.
    a.hold('L',Matrix.Identity(4),(-4.678,-2.786,.777),w)


def check(a,f,glass):
    # The eyes move first. Leave the final turn toward the pear intact.
    follow = 1.-ease(f,29,39)
    # His hand lifts a little in reply. Check the forward momentum in
    # the shoulders now he doesn't have to stretch for the jug.
    settle = ease(f,27,34)-ease(f,34,41)
    a.bow((1,0,0),4.1*settle)
    az,pitch,roll = at([(0,1,-28,-3),(11,2,-32,-3),(14,1,-32,-2),
                        (16,-4,-26,-2),(20,-22,-.8,2),(22,-25,3,1.1),
                        (27,-24,4,0),(34,-22,3,-1)],f)
    t = ease(f,15,18)
    eye = V((-2.668,-1.70,.87)).lerp(V((-3.57,-1.05,1.767)),t)
    a.look(az,pitch,roll,eye,follow)
    # Lift towards his friend. Follow the shared glass track from 41.
    w = 1.-ease(f,35,41)
    goal = path([(0,-3.008,-1.993,1.265),(11,-3.019,-1.987,1.278),
                 (15,-3.017,-1.983,1.283),(21,-3.010,-1.99,1.274),
                 (26,-3.007,-2.014,1.272),(36,-3.03,-1.88,1.36),
                 (41,-2.928,-1.86,1.359)],f)
    p = glass.old[f].translation.lerp(goal,w)
    from region_check_act import glass_heading
    # Turn the tumbler just enough to keep the fingers clear as the
    # pitcher arrives. It rebounds into the existing withdrawal by 41.
    t = at([(25,0.),(28,.13),(32,.74),(34,.951),(35,1.),
            (36,.921),(38,.38),(40,.025),(41,0.)],f)[0]
    advance = (_TOAST_GLASS-p)*t
    p += advance
    turn = (glass_heading(B.gf(f))+34.)*w-25*t
    move = glass.move(f,p,Q(Z,radians(turn))@glass.old[f].to_quaternion())
    pole = V((-2.698+.085*settle,-2.29,1.158+.09*settle))+advance*.55
    a.hold('R',move,pole,1.-ease(f,35,41))


def _reach(a,f):
    A, h = a.r.arms['L'], a.r.hand['L']
    # Lead the extension with the shoulder. Arrive on the existing
    # shoulder pose at 42. The elbow opens under the lifting hand.
    if 37 < f < 42:
        clav = A['clav']
        turn = a.original[42].q[clav]
        a.p.local(clav, a.original[37].q[clav].slerp(turn, ((f-37)/5)**2.2))
    S = a.m @ a.p.pos(A['upper'])
    az, el, length = at([(32,341,-23,.371), (33,340.12,-22.49,.368),
                         (35,329,-27.35,.379), (36,321,-31,.391), (38,310,-35,.42),
                         (42,310,-30,.46), (44,310,-25,.465)],f)
    wrist = S + (cos(radians(el))*H(az)+sin(radians(el))*Z)*length
    t = ease(f,33,38)
    pole = V((-.052,.115,-.210)).lerp(V((-.08,.04,-.244)),t)
    # Let the wrist roll palm-up with the forearm, index leading. Keep
    # the wrist relaxed as the thumb clears the leaves in the distance.
    fingers = path([(33,-.56,.55,.619),(36,-.65,.71,.31),
                    (38,-.70,.72,.12),(42,-.51,.856,.126),(44,-.57,.826,.20)],f)
    palm = V((.826,.308,.473)).lerp(V((.60,.38,.96)), t)
    hand = A['hand']
    frame = hk._frame(a.mi3@fingers,a.mi3@palm)
    orientation = frame @ hk._frame(h['f0'],h['pn0']).transposed() @ a.r.rest3[hand]
    # The two twist bones have slightly different axes. Compensate the
    # small translation after sharing the roll, keeping the wrist on its arc.
    target = a.mi @ wrist
    guess = target.copy()
    for _ in range(4):
        hk._ik2(a.p, A['upper'], A['upper_tw'], A['lower'], A['a0'], A['b0'], A['c0'],
                guess, a.mi3 @ pole, (0.,1.,-.2))
        a.p.local(A['lower_tw'], Q())
        a.p.orient(hand, orientation)
        _, twist = a.p.q[hand].to_swing_twist('Y')
        a.p.local(A['lower_tw'], Q((0,1,0),.60*twist))
        a.p.orient(hand, orientation)
        err = target - a.p.pos(hand)
        if err.length < .000008:
            break
        guess += err
    a.measure('wrist L',err.length)
    # Soften the fingertips as the hand dips under the fruit.
    curl = dict(index=(11,16,8,8), middle=(14,20,9,0), ring=(18,22,12,-4),
                pinky=(22,25,14,-10), thumb=(23,19,10,22,11))
    hk._apply_fingers(a.p,'L',hk._finger_angles(curl))
    soften = ease(f,33,42)
    for bone, start in a.waiting.items():
        a.p.local(bone,start.slerp(a.p.q[bone],soften))


def lucia(a,f):
    # Curled from the little finger in. Her forearm turns as the fingers
    # open on the way to the fruit; the knife side has its own track.
    w = 1.-ease(f,29,40)
    x,y,z,beat = at([(0,-2.131,-2.217,1.122,.1),
                      (9,-2.153,-2.201,1.157,.45),(15,-2.15,-2.197,1.137,.18),
                      (21,-2.177,-2.185,1.174,.66),(25,-2.183,-2.177,1.193,1.),
                      (29,-2.166,-2.191,1.162,.72),(39,-2.191,-2.189,1.31,.9)],f)
    y -= .031
    if 29 < f <= 33:
        # The next two controls also set the incident velocity at 33.
        x,y,z = path([(29,-2.166,-2.222,1.162),(34,-2.158,-2.211,1.195),
                      (37,-2.135,-2.214,1.221)],f)
    # Thumb and first two fingers describe a small arc as she speaks.
    # Curling the little fingers first keeps their rhythm off the index.
    answer = ease(f,20,26)-ease(f,28,34)
    curl = dict(index=(28-3*beat-14*answer,39-5*beat-17*answer,16-2*beat-6*answer,1),
                middle=(33-3*beat-11*answer,42-5*beat-15*answer,18-2*beat-5*answer,1),
                ring=(35-2*beat-9*answer,48-5*beat-7*answer,23-3*beat-3*answer,0),
                pinky=(41-2*beat-3*answer,50-4*beat-5*answer,25-2*beat-2*answer,-2),
                thumb=(32+4.5*beat+7*answer,-7+3*answer,17-5*answer,22-6*answer,15-3*answer))
    release = ease(f,29,36)
    facing = V((-.34-.1*beat-.05*answer-.28*release,.9,.34+.14*beat+.28*answer+.51*release))
    palm = Q(facing.normalized(),radians(4.-4*answer+3*release)) @ V((.82,-.82,.04+beat*.25))
    for name,angles in curl.items():
        if name == 'thumb':
            curl[name] = tuple(v+(r-v)*release for v,r in zip(angles,(6.,-13.,4.,6.,9.)))
        else:
            start = 28 if name in ('index','middle') else 29
            open_hand = ease(f,start,35)
            curl[name] = tuple(v*(1.-open_hand*.86) for v in angles[:3])+(angles[3],)
    if f <= 33:
        a.free('L',(x,y,z),palm,facing,(-2.08,-2.464,.998),curl,w,pin=True)
        if f == 33:
            a.waiting = {b:a.p.q[b].copy() for chain in a.r.fingers['L'].values() for b in chain}
    else:
        _reach(a, f)
    sleeve = bpy.data.objects.get('TEAL_Flutter_L')
    if sleeve:
        down = a.p.delta('upperarm01.L').transposed() @ -Z
        for axis,v in zip('XYZ',down):
            k = sleeve.data.shape_keys.key_blocks['Hang_'+axis]
            k.value = v
            k.keyframe_insert('value',frame=f)


def _linear_reach(a):
    # Interpolate the new arm samples through the extra shutter frame.
    arm = a.r.arms['L']
    names = [arm[n] for n in ('clav','upper','upper_tw','lower','lower_tw','hand')]
    paths = {a.arm.pose.bones[n].path_from_id('rotation_quaternion')
             for n in names + list(a.waiting)}
    tracks = [c for c in craft.curves(a.arm) if c.data_path in paths]
    sleeve = bpy.data.objects.get('TEAL_Flutter_L')
    if sleeve:
        tracks += [c for c in craft.curves(sleeve.data.shape_keys) if 'Hang_' in c.data_path]
    for c in tracks:
        for key in c.keyframe_points:
            if 33 <= key.co.x <= 43:
                key.interpolation = 'LINEAR'


def keep_exit(data):
    # Re-keying the approach changes the neighbouring automatic handles
    # even on untouched frames. Preserve the velocity across frame 42.
    for c in craft.curves(data):
        end = [(k, k.handle_left.copy(), k.handle_right.copy())
               for k in c.keyframe_points if 41 <= k.co.x <= 43 and k.interpolation == 'BEZIER']
        for k, left, right in end:
            k.handle_left_type = k.handle_right_type = 'FREE'
            k.handle_left = left
            k.handle_right = right


def perform():
    for name in ('TEAL_Flutter_L','CHECK_Meniscus'):
        ob = bpy.data.objects.get(name)
        if ob:
            keep_exit(ob.data.shape_keys)

    for name,fn,prop,end in [
        ('BOY_Luca',child,None,44),
        ('BALD_Salvo',listener,None,44),
        ('GUESTS_M_JUG',host,'GUESTS_Pitcher',44),
        ('GUESTS_W_YELLOW',yellow,'GUESTS_Lemon glass',44),
        ('GREEN_Livia',neighbour,'GREEN_cup',41),
        ('GUESTS_ELDER',elder,'GUESTS_Palmetto',41),
        ('CHECK_Sandro',check,'CHECK_Tumbler',41),
        ('TEAL_Lucia',lucia,None,44)]:
        arm = bpy.data.objects.get(name)
        if not arm or (prop and prop not in bpy.data.objects):
            continue
        if end <= 41:
            keep_exit(arm)
            if prop:
                keep_exit(bpy.data.objects[prop])
            for o in hk.parts(arm).values():
                if getattr(o.data,'shape_keys',None):
                    keep_exit(o.data.shape_keys)
        actor = Actor(arm)
        args = [Vessel(prop)] if prop else []
        for f in range(end):
            actor.begin(f)
            fn(actor,f,*args)
            actor.end()
        if fn is lucia:
            _linear_reach(actor)
        print('S4 reach',name,'mm',{k:round(x*1000,3) for k,x in actor.maxerr.items()})
