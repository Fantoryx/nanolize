"""Perform the handoffs on the original skeletons.

A change of bearing in a planted hand must arrive at the elbow and chest.
Solve the whole chain before writing the bones. The neck and eyes use
separate sight lines so they can lead, settle and blink independently.
"""
import math
import bpy
from mathutils import Vector as V, Quaternion as Q
from math import radians as rad, degrees as deg, asin, atan2
import craft
import base as B
from shot_s7_relay import low_board,drop,A,E,objects
import region_green_act as liv
import region_bald_act as sal
hk=liv.hk
X=V((1,0,0));Y=V((0,1,0));Z=V((0,0,1))
def mix(a,b,k):
    return a+(b-a)*k

def window(f,a,b,c,d):
    return E(f,a,b)*(1.-E(f,c,d))

def aim(bearing,pitch,roll=0):
    return (B.rot('Z',180-bearing)@B.rot('X',-pitch)@B.rot('Y',roll)).to_3x3()

def ray(v):
    return deg(atan2(v.x,-v.y)),deg(asin(max(-1,min(1,v.normalized().z))))

def blended(a,b,t):
    return a.to_quaternion().slerp(b.to_quaternion(),t).to_matrix()

def eyes_at(p):
    return (p.pos('eye.L')+p.pos('eye.R'))*.5

def solve_neck(p,world,heading,pitch,roll,strength):
    # Distribute an absolute head rotation over the cervical joints, starting
    # from the new upper spine. In particular a turn does not undo the bend.
    if strength<=0:return
    r=p.rig
    D=p.delta(r.chest)
    goal=world.to_3x3().inverted()@aim(heading,pitch,roll)
    old=[p.delta(n) for n in r.neck]
    for n,t,d in zip(r.neck,(.24,.46,.67,1.),old):
        p.orient(n,blended(d,blended(D,goal,t),strength)@r.rest3[n])

def eyes(p,world,target,limit,weight=1,kappa=0):
    D=p.delta('head')
    v=world.inverted()@target
    d=D.transposed()@(v-eyes_at(p))
    yaw,pitch=ray(d)
    # Limit only the excursion outside the comfortable gaze cone.
    def sat(x,m):
        k=max(0.,abs(x)-.66*m)
        return math.copysign(min(.66*m,abs(x))+.34*m*math.tanh(k/(.34*m)),x)
    yaw,pitch=sat(yaw,limit[0]),sat(pitch,limit[1])
    look=eyes_at(p)+D@aim(180-yaw,pitch)@(-Y)*max(.42,d.length)
    shape={}
    for n in p.rig.eyes:
        v=(look-p.pos(n)).normalized()
        q=(-Y).rotation_difference(D.transposed()@v)
        # The visual axis to a near object runs just nasal to the
        # optical axis. Keep the pupils from crowding the inner corners.
        goal=D@q.to_matrix()
        if kappa:
            goal=goal@B.rot('Z',kappa if n.endswith('L') else -kappa).to_3x3()
        final=blended(p.delta(n),goal,weight)
        p.orient(n,final@p.rig.rest3[n])
        a,b=ray(D.transposed()@final@(-Y))
        side='Left' if n.endswith('L') else 'Right'
        if side=='Right':a=-a
        for k,u in [('Down',-b/30),('Up',b/30),('In',-a/40),('Out',a/40)]:
            shape['eyeLook'+k+side]=B.clamp(u)
    return shape

class Actor:
    def __init__(self,name):
        self.arm=arm=objects[name]
        self.r=r=hk._rig(arm)
        self.M=arm.matrix_world.copy()
        self.inv=self.M.inverted()
        self.fc={(c.data_path,c.array_index):c for c in craft.curves(arm)}
        self.units=[]
        for ob in hk.parts(arm).values():
            sk=getattr(ob.data,'shape_keys',None)
            if sk and (sk.key_blocks.get('eyeBlinkLeft') or sk.key_blocks.get('jawOpen')):
                curves={c.data_path:c for c in craft.curves(sk)}
                self.units.append([(k,sk.key_blocks[k],curves.get(sk.key_blocks[k].path_from_id('value')))
                                   for k in hk.FACE_UNITS if sk.key_blocks.get(k)])
        self.last={}
        self.err={s:[] for s in 'LR'}
    def oldq(self,n,f):
        prop='pose.bones["'+n+'"].rotation_quaternion'
        return Q([self.fc[prop,i].evaluate(f) for i in range(4)]).normalized() if (prop,0) in self.fc else Q()
    def old(self,f):
        r=self.r
        p=hk._Pose(r)
        p.q={n:self.oldq(n,f) for n in hk._controlled(r)}
        prop='pose.bones["'+r.root+'"].location'
        p.off=r.rest3[r.root]@V(tuple(self.fc[prop,i].evaluate(f) for i in range(3)))
        return p
    def key(self,p,f,shape,face_amount=1,neck_only=False):
        bones=self.arm.pose.bones
        r=self.r
        names=r.neck+r.eyes if neck_only else hk._controlled(r)
        if not neck_only:
            b=bones[r.root]; b.location=r.rest3[r.root].inverted()@p.off
            b.keyframe_insert('location',frame=f)
            if self.arm.name=='BALD_Salvo':
                names=names+[sal.station(s,i) for s in 'LR' for i in range(len(sal.TWIST_STATIONS))]
        for n in names:
            q=p.q.get(n,Q()).copy()
            prev=self.last.get(n)
            if prev is None:prev=self.oldq(n,f)
            if q.dot(prev)<0:q.negate()
            self.last[n]=q
            b=bones[n]
            b.rotation_quaternion=q
            b.keyframe_insert('rotation_quaternion',frame=f)
        for part in self.units:
            for u,k,c in part:
                if not c and u not in shape:continue
                a=1. if u.startswith('eyeLook') else face_amount
                if a<=0:continue
                k.value=B.clamp(mix(c.evaluate(f) if c else 0,shape.get(u,0),a))
                k.keyframe_insert('value',frame=f)
    def report(self):
        for s,rows in self.err.items():
            if rows:
                err,f=max(rows)
                print('S7',self.arm.name,s,'largest hand goal miss %.2f mm at %g'%(err,f))
    def goals(self,d,f):
        return dict(ch={k:[(f,v,'linear')] for k,v in d.items()},idle=[],baked={},solved={},gaps={})

def shot_face(f):
    # The laugh is caught behind her fingertips. A short breath in, a pause
    # for the pear to stop, then her eyes crease first and the smile follows.
    sm,teeth,ja,br,lid=A([
       (20,.54,.04,.015,.025,0),(27,.60,.09,.02,.01,.05),
       (34,.65,.16,.033,.03,.065),(39,.46,.32,.044,.04,.03),
       (46,.41,.25,.026,.026,0),(50,.35,.11,.021,.015,0),
       (52,.17,.04,.053,.088,0),(56,.038,0,.15,.186,0),
       (60,.045,0,.146,.162,.016),(63,.125,0,.075,.077,.14),
       (67,.43,0,0,.015,.28),(69,.50,.10,.02,.015,.21),
       (72,.46,.36,.075,.022,.18),(74,.43,.67,.145,.026,.23),
       (78,.37,.91,.271,.020,.39),(80,.4,.86,.23,.017,.355),
       (83,.43,.78,.18,.018,.26),(85,.46,.73,.155,.02,.163),
       (87,.51,.60,.107,.023,.137),(89,.622,.197,.033,.035,.166),
       (92,.68,.123,.016,.03,.082),(96,.74,0,0,.025,.105),
       (103,.48,0,0,.03,.17),
       (109,.51,0,0,.012,.16),(115,.57,0,0,.022,.095),
       (121,.58,0,0,.04,.04),(132,.52,0,0,.04,.01)],f)
    gasp=window(f,51,56,60,67)
    curl=.204*window(f,68,74,87,91)
    blink=.90*window(f,115,117,117.3,120)
    study=window(f,58,67,68,71)+window(f,81,97,111,118)
    sun=window(f,91,95,97,101)
    # Let the smile settle into gently pressed lips, still lifted at the
    # corners as the weight goes onto his hand.
    settle=window(f,91,100,115,128)
    press=.140*window(f,92,96,122,131)
    sm+=.245*settle
    lid*=1.-.65*settle
    return hk._face_weights(dict(smile_closed=sm,smile_teeth=teeth,jawOpen=ja,
        mouthUpperUpLeft=curl,mouthUpperUpRight=curl,
        mouthPressLeft=press,mouthPressRight=press,
        mouthFunnel=.20*gasp,mouthPucker=.065*gasp,
        wide=.15*gasp+.066*window(f,89,93,96,101)+.095*settle,
        blink=max(lid*(1-.56*window(f,88,96,113,121)),blink),browInnerUp=br,browOuterUpLeft=br*.60,
        browOuterUpRight=br*.46,browDownLeft=.08*study,browDownRight=.12*study,
        mouthSmileLeft=.105*sm,cheekSquintRight=.074*sm,noseSneerLeft=.084*teeth,
        cheekSquintLeft=.065*teeth,eyeSquintLeft=.073*study+.11*sun,
        eyeSquintRight=.065*study+.10*sun))

def ride(palm,amount):
    return dict(palm,at=V(palm['at'])+Z*amount)

def blendhand(d,e,t):
    a=hk._frame(d['fingers'],d['palm'])
    b=hk._frame(e['fingers'],e['palm'])
    m=blended(a,b,t)
    return dict(at=V(d['at']).lerp(V(e['at']),t),elbow=V(d['elbow']).lerp(V(e['elbow']),t),
                fingers=m@X,palm=m@Z)

def private_laugh(f,p,actor,d):
    # Locate the index pad in the face's own moving frame. Let her other
    # fingers curl progressively further from the cheek.
    u=window(f,21,30,35,44)
    curl=E(f,28,35)
    finger=hk._finger_angles(dict(index=(0,9+4*curl,6,1.5),middle=(0,10,6,2),
             ring=(6,28,12,-1),pinky=(8,33,18,-4),thumb=(21,-10,16,12,6)))
    r=actor.r; H=r.hand['R']
    hd=actor.M.to_3x3()@p.delta('head')
    palm=hd@hk._frame((.66,.10,.75),(.19,1,-.13))
    direction=palm@X; normal=palm@Z
    D=palm@hk._frame(H['f0'],H['pn0']).transposed()
    test=hk._Pose(r)
    hk._apply_fingers(test,'R',finger)
    n=r.fingers['R']['index'][-1]
    tip=test.point(n,r.tail[n])
    at=actor.M@eyes_at(p)+hd@V((-.025,-.021-.010*(1-curl),-.056))
    target=dict(at=at+D@(H['palm']-tip),elbow=(-3.47,-2.50,.764),
                fingers=direction,palm=normal)
    d['hand_R']=blendhand(d['hand_R'],target,u)
    d['fingers_R']=liv.mixgrip(d['fingers_R'],finger,u)

def ready(f,d):
    # From the corner of her mouth her wrist drops below the rim.
    # Cup the fingers on the way, with the thumb arriving last.
    u=window(f,35,42,45,51)
    grip=hk._finger_angles(dict(index=(3,12,7,4),middle=(3,17,8,1),
             ring=(7,21,9,-1),pinky=(11,27,13,-5),thumb=(21,-8,14,13,7)))
    h=dict(at=V(A([(36,-3.622,-2.41,1.143),(40,-3.591,-2.318,1.126),
           (44,-3.573,-2.237,1.102),(50,-3.63,-2.205,1.093)],f)),
           fingers=(.22,.94,.12),palm=(-.26,-.21,1),elbow=(-3.49,-2.51,.897))
    d['hand_R']=blendhand(d['hand_R'],h,u)
    d['fingers_R']=liv.mixgrip(d['fingers_R'],grip,u)

def eye_target(f):
    return low_board(f)@V((-.012,-.065,.033))

def livia():
    actor=Actor('GREEN_Livia')
    gaze={}
    arm=actor.arm
    r=liv._rig=actor.r
    for f in range(18,136):
        g=B.gf(f)
        d=liv.weight(g)
        d.update(liv.attention(g,d))
        for s in 'LR':
            d['foot_'+s]=liv.ankle(g,s)
            d['hand_'+s],d['fingers_'+s]=liv.giving(g,s)
        # Weight stays forward during the rise, then the knees absorb the catch.
        bow,lean,side=A([(21,11,8,3),(29,7,4,3.2),(34,6.5,3,3.7),(39,7.5,4,2),
               (46,5.5,4,1),(51,9,5,-.5),(56,15.5,7.5,-1.2),
               (60,16.5,7.5,-1.9),(64,15.6,6.9,-2.5),(67,14.5,6.4,-2),
               (70,13.5,5,-1),(74,7,4,1.3),(78,6.5,4,2.8),
               (85,8.9,4.7,2.4),(94,9.5,4.2,1.1),(101,8.1,4.6,-.4),
               (110,9.5,4,-1.4),(118,11,4,-1.7),(122,9,4,-1.2),(130,3,3,2)],f)
        u=window(f,18,26,121,133)
        for key,val in zip(('bow','lean','side'),(bow,lean,side)):
            d[key]=mix(d[key],val,u)
        back=window(f,46,58,67,76)
        x,y,z=d['hips']
        d['hips']=(x+.018*back+.031*window(f,114,121,122,129),y-.067*back,z-.012*back-.008*window(f,77,88,112,123))
        # Let her weight settle back a little as she brings in her elbow.
        # Clear the linen across the turn, then take the next step.
        shift=window(f,50,61,74,84)
        adjust=window(f,69,78,85,93)
        d['hips']=V(d['hips'])+V((0.012,-0.034,0))*shift+V((0,-.037,0))*adjust
        d['twist']-=3.0*shift
        yaw,pitch,roll=A([(23,57,-6,5),(28,62,-11,6),(34,62,-13,3.5),(39,66,-9,2.5),
           (43,58,-6,1),(48,49,-12,-2),(52,41,-28,-4.5),(57,39,-38,-4),
           (61,36,-39,-3.5),(64,30,-38,0),(67,23,-31.8,3),
           (69,15,-30.5,4),(73,-10,-21,0),(75,-13,-15,-4),
           (78,-15,-12,-9),(81,-16,-18,-7),(84,-19,-26,-3),
           (87,-23,-28.5,1),(89,-26,-29,3),(92,-34,-24,2.7),
           (95,-40,-22,3),(99,-43,-24,6),(104,-44,-28,7),(109,-46,-26,8.5),
           (114,-50,-23,8),(117,-56,-17,8),(120,-67,-5,8),
           (123,-73,-4,8),(126,-75,-4,9),(133,-61,0,5)],f)
        for s,handoff in [('R',121),('L',114)]:
            dz=drop(min(f,handoff))*(1.-E(f,handoff,handoff+13))
            h=ride(d['hand_'+s],dz)
            h['elbow']=V(h['elbow'])+Z*dz*.77
            if s=='L':
                dx,dy,dz=A([(71,0,0,0),(73,-5,0,0),(74,-5,0,2.8),
                    (75,0,0,6.2),(76,19,2,13.5),(77,33,5,20.3),
                    (78,31,7,21.3),(79,22,6,16.9),(80,12,4,11.2),
                    (81,5,2,6.2),(82,2,1,2.2),(84,0,0,0)],f)
                h['at']+=V((dx,dy,dz))*.001
                h['at']+=V((.080,.042,.012))*window(f,45,53,54,60)
            d['hand_'+s]=h
        if 35<f<51: ready(f,d)
        if 44<f<57:
            # Hand skims beneath the edge, without taking weight until 57.
            h,grip=liv.pedestal(g,'R')
            pad=liv.hand(h)
            reach=E(f,45,54)
            release=1-E(f,53,57)
            pad['at']+=B.board_out('W_GREEN','R',g)*(.009*release)-B.board_up(g)*(.004*release)
            d['hand_R']=blendhand(d['hand_R'],pad,reach)
            grip['thumb'][3]-=5*release
            d['fingers_R']=liv.mixgrip(d['fingers_R'],grip,reach)
        if 21<f<45:
            t=hk._solve(arm,r,actor.goals(d,f),f,24,False)[0]
            solve_neck(t,actor.M,yaw,pitch,roll,u)
            private_laugh(f,t,actor,d)
        if 37<f<53:
            # Follow the outside of the lip until all four pads are low
            # enough to go under the board, keeping the thumb above it.
            dx,dy,dz=A([(37,0,0,0),(41,-20,-8,-4),(44,-43,-16,-10),
              (46,-49,-18,-18),(48,-41,-15,-21),(50,-23,-7,-13),
              (51,-11,-3,-6),(53,0,0,0)],f)
            d['hand_R']['at']+=V((dx,dy,dz))*.001
        if 41<f<95:
            # Roll under the far quadrant as she offers the weight from her left.
            deck=low_board(f)
            a=rad(17.0*window(f,43,56,76,94))
            q=Q(deck.to_3x3()@Z,a)
            h=d['hand_R']
            h['at']=deck.translation+q@(V(h['at'])-deck.translation)
            h['palm']=q@V(h['palm'])
            h['fingers']=q@V(h['fingers'])
            v=A([(49,0),(54,.12),(57,.22),(60,.67),(65,1.),(71,1.06),
                 (74,.92),(77,.72),(80,.48),(84,.27),(89,.14),(95,0.)],f)[0]
            h['elbow']=(V(h['elbow'])+V((-.31,-.136,-.108))*v*.34
                        +V((.08,.092,0))*window(f,73,79,83,91)*.05)
        # The IK solver shares twist, so correct the small induced wrist and
        # ankle errors against the actual palm and sole landmarks in each pose.
        G=actor.goals(d,f)
        for s in 'LR': G['ch']['hand_'+s]*=(f+1)
        original={s:V(d['hand_'+s]['at']) for s in 'LR'}
        ankles={s:hk._foot_frame(r,s,hk._foot_resolve(r,s,d['foot_'+s],actor.inv))[0] for s in 'LR'}
        for _ in range(3):
            p,_,_=liv.solve(arm,G,f,g,False)
            for s in 'LR':
                foot=d['foot_'+s]
                foot['at']=V(foot['at'])+actor.M.to_3x3()@(ankles[s]-p.pos(r.legs[s]['foot']))
                h=d['hand_'+s]
                err=original[s]-actor.M@p.point('wrist.'+s,r.hand[s]['palm'])
                if err.length<.022:h['at']=V(h['at'])+err
        p,_,_=liv.solve(arm,G,f,g,True)
        for s,lo,hi in [('L',63,114),('R',57,121)]:
            if lo<=f<=hi:
                err=original[s]-actor.M@p.point('wrist.'+s,r.hand[s]['palm'])
                actor.err[s].append((1000*err.length,f))
        solve_neck(p,actor.M,yaw,pitch,roll,u)
        # Watch the pear through the turn, then glance up as she lets go.
        deck=low_board(f)
        stem=deck@V((.031,0,.112))
        target=V((-3.014,-2.38,1.64)).lerp(stem,E(f,28,32))
        target=target.lerp(eye_target(f),E(f,43,50))
        target=target.lerp(deck@V((.014,-.041,.011)),window(f,62,66,68,72))
        # As the plate comes round, lift her gaze from the near edge
        # towards the hands about to take the weight.
        target=target.lerp(deck@V((.011,.072,.005)),window(f,80,86,89,93))
        target=target.lerp(deck@V((.014,-.011,.019)),window(f,89,93,108,114))
        # Her blink covers the change of target. His eyes rise and
        # recede once he straightens to turn towards the boy.
        sal_eye=V(A([(115,-5.04,-2.17,1.408),(119,-5.06,-2.20,1.410),
                     (121,-5.08,-2.22,1.425),(125,-5.18,-2.28,1.490),
                     (128,-5.31,-2.33,1.527)],f))
        target=target.lerp(sal_eye,E(f,115,119.25))
        gaze[f]=actor.M@eyes_at(p)
        shape=shot_face(f)
        down=22+10*window(f,22,29,41,48)+4*window(f,80,85,89,92)
        kappa=3.45*window(f,62,67,90,95)+1.35*window(f,90,95,114,118)
        handover=window(f,89,94,114,118)
        release=window(f,113,119,125,132)
        shape.update(eyes(p,actor.M,target,(24.-5.*handover-9.5*release,down+2.*handover),u,kappa+2.5*release))
        actor.key(p,f,shape,window(f,18,25,125,135))
    actor.report()
    return gaze

# Skinned grip fits from palm-up to travelling, in the local rim basis.
ROLL=[
    (0.0, -93.12, 1.27, -14.88, -10.14, -15.43, 9.06, 11.92, 33.3, -3.28, -1.2, 6.02, -11.58, 14.34, 5.67, -8.28, -4.93, 13.06, 3.83, 2.88, -0.81, 13.22, 4.67, 7.81, 0.93, 13.7, 4.05, 14.66),
    (0.2, -93.25, -5.73, -5.62, -6.55, -19.3, 11.65, 9.19, 38.2, -4.44, 2.52, 8.82, -11.85, 15.98, 6.24, -7.84, -4.46, 15.52, 4.67, 3.9, 0.2, 15.22, 5.29, 8.59, 1.56, 14.49, 4.68, 14.73),
    (0.4, -98.3, -12.02, 4.85, 1.11, -23.75, 13.52, 5.28, 40.43, -6.82, 2.69, 7.62, -11.8, 17.94, 6.92, -7.29, -3.88, 18.04, 5.54, 4.94, 1.02, 17.07, 5.88, 9.36, 1.59, 14.52, 4.73, 14.18),
    (0.6, -99.52, -17.24, 17.84, 11.29, -29.02, 15.0, 1.8, 38.57, -5.72, -4.75, -0.33, -11.88, 19.35, 7.5, -6.74, -3.59, 20.31, 6.35, 5.94, 1.26, 18.51, 6.36, 10.05, -0.4, 13.27, 4.71, 13.25),
    (0.8, -99.34, -24.53, 23.7, 13.97, -32.19, 15.22, 2.5, 42.71, -5.3, -2.88, -2.22, -11.24, 21.88, 8.28, -5.95, -2.99, 22.9, 7.22, 6.98, 1.97, 20.3, 6.92, 10.79, 0.33, 14.27, 5.19, 12.89),
    (1.,*sal.RIM)]

def open_palm(f,d):
    # Compass around the platter changes as it is passed on. Fit the
    # whole hand to the curved underside along that arc. Keeping the
    # original grip with a low elbow would bend the wrist almost 90°.
    t=E(f,120,132)
    g=B.gf(f)
    # Palm up for the catch, followed by four measured stages rolling
    # towards Salvo's carrying grip. Each row is the wrist in the frame
    # of the lip (mm, degrees), then the angles of the five digits.
    fit=A(ROLL,t)
    deck=low_board(f)
    up=deck.to_3x3()@Z
    angle=B.HOLD['M_BALD','L'][2]+48*(1.-t)
    normal=deck.to_3x3()@(sal.rz(angle)@X)
    at=deck.translation+normal*B.BOARD_R
    w,q,shape=sal.fit(at,-normal,up,'L',fit)
    opening=1.-E(f,92,99)
    lead=1.-E(f,86,99)
    # Stagger the bottom fingers and let the thumb settle last.
    target=dict(at=w+normal*(.125*lead)-up*(.042*lead),
                fingers=q@X,palm=q@Z,elbow=(-5.38,-2.21,.95))
    spread=sal.angles(fit[:6]+(14,28,0,-4,2,-14,5,3,-11,-8,5,3,0,-3,7,4,8,0,12,5,17))
    shape=sal.bend(shape,spread,opening)
    shape=sal.pads(shape,thumb=6.6*window(f,91,96,96,99),
                   pinky=1.24*t)
    h=d['hand_L']
    u=window(f,80,94,127,132)
    h=ride(h,drop(f)*E(f,80,96))
    grip=blendhand(h,target,u)
    grip.update(part='wrist',swivel=mix(h['swivel'],3.5,window(f,73,86,117,134)))
    d['hand_L']=grip
    d['fingers_L']=sal.bend(d['fingers_L'],shape,u)

def receiver(gaze):
    actor=Actor('BALD_Salvo')
    r=actor.r
    # Match his existing double-rate keys round the handoffs.
    for half in range(2*66,271):
        f=half*.5
        if f<84 and half%2:continue
        g=B.gf(f)
        d=sal.goals(g)
        # He turns in under her outstretched hands. Soften at the knees
        # and let his hips stay behind the centre of the foot.
        u=window(f,68,85,117,134)
        heading,bow,lean,side,tw=A([(69,35,9,6,0,2),(79,24,5,3,-1,0),
                   (89,25,4.6,3,-1.2,0),(94,26,5,3.4,-1.7,.5),
                   (98,26,12,7,-2,1),
                   (103,25,16,9.2,-2.7,1),(111,23,17,9,-1.5,1),
                   (118,21,16,8.8,0,2),(121,18,16,8,1,3),
                   (126,12,14,7,1,4),(130,8,9,6,2,3),(134,7,5,3,2,1)],f)
        for k,v in zip(('turn','bow','lean','side','twist'),(-heading,bow,lean,side,tw)):
            d[k]=mix(d[k],v,u)
        x,y,z=d['hips']
        ease_back=window(f,87,100,112,124)
        # Transfer a little weight to his forward foot. The straighter
        # spine still has to let his left palm reach its approach marks.
        step=window(f,79,87,89,97)
        d['hips']=(x-.020*u+.056*ease_back-.014*step,
                   y+.002*u+.019*ease_back+.017*step,z-.052*u-.014*step)
        # Turn the grip in board coordinates. Fingers, thumb and wrist
        # all travel on the same arc as he slips his palm under the lip.
        open_palm(f,d)
        h=ride(d['hand_R'],drop(f)*E(f,89,102)+.039*window(f,88,99,101,110))
        d['hand_R']=h
        p,_,_=hk._solve(actor.arm,r,actor.goals(d,f),f,B.FPS)
        for s,start in [('L',99),('R',111)]:
            sal.arm_ik(p,s,d['hand_'+s],actor.inv)
            if f>=start:
                err=V(d['hand_'+s]['at'])-actor.M@p.pos('wrist.'+s)
                actor.err[s].append((1000*err.length,f))
        yaw,pitch,roll=A([(74,20,-18,2),(83,41,-5,0),(91,58,-6,-1),
          (95,61,-7,-2),(97,56,-12,-2.5),(99,50,-21,-3.25),
          (103,46,-28,-3.5),(109,45,-27.5,-4.5),
          (116,42,-27,-6.5),(120,34,-28,-7.5),(124,18,-30,-4),
          (128,-7,-26,1),(131,-34,-19,1.5),(134,-51,-9,1.5)],f)
        t=window(f,68,81,126,134)
        solve_neck(p,actor.M,yaw,pitch,roll,t)
        target=eye_target(f).lerp(V((-6.50,-2.45,1.19)),E(f,126,131))
        if gaze and 76<f<99:
            her=gaze[int(f)].lerp(gaze[int(f)+1],f%1)
            target=target.lerp(her,window(f,76,82,96,98.5))
        blink=max(window(f,81,83.5,84,87),window(f,126,128,128.5,131.5))
        smile=A([(75,.2),(89,.20),(95,.29),(99,.17),(111,.24),(121,.3),(127,.33),(134,.4)],f)[0]
        glance=window(f,84,88,96,100)
        shape=hk._face_weights(dict(smile_closed=smile,blink=max(.045*u*(1.-glance),blink),
                   wide=.16*glance,focus=.125*u*(1.-glance),mouthPressLeft=.105,mouthPressRight=.115,
                   cheekSquintLeft=.07,cheekSquintRight=.09,browDownRight=.09*u*(1.-glance),
                   browInnerUp=.041*glance))
        # His eyes leave her face before his chin drops. The upper lids
        # follow the eyes, but stay clear of the pupils during the bow.
        downlook=window(f,96.5,100,122,126.5)
        for side in ('Left','Right'):
            shape['eyeWide'+side]+=(.32+.125*window(f,102,110,122,126))*downlook
            shape['eyeSquint'+side]*=1.-.75*downlook
            shape['eyeBlink'+side]*=1.-.65*downlook
        target=target.lerp(low_board(f)@V((-.012,.002,.012)),downlook)
        shape.update(eyes(p,actor.M,target,(30.-6.5*glance-2.5*downlook,24.-.75*downlook),t))
        actor.key(p,f,shape,E(f,66,78))
    actor.report()

def plant(actor,p,f,dx):
    # Her toes were meeting Livia's passing shoe. Keep the left heel
    # planted, tucking the other foot back as she shifts along the bench.
    for side,leg in actor.r.legs.items():
        step=V((0.,0.,0.))
        if side=='R':
            step=V((.075,-.058,0))*E(f,44,59)+Z*(.021*window(f,43,50,52,60))
        offset=actor.inv.to_3x3()@(X*dx-step)
        a,b,c=leg['upper'],leg['lower'],leg['foot']
        knee=V((-4.714,-2.48,.45) if side=='R' else (-4.793,-2.49,.46))
        pole=actor.inv@knee-p.pos(a)-.55*offset
        foot=p.mat(c).to_3x3()
        goal=p.pos(c)-offset
        target=goal.copy()
        for _ in range(7):
            hk._ik2(p,a,leg['upper_tw'],b,leg['a0'],leg['b0'],leg['c0'],
                    target,pole,(0.,-1.,0.))
            target+=goal-p.pos(c)
        p.orient(c,foot)
        for n in (a,leg['upper_tw'],b,c):
            q=p.q[n]
            if q.dot(actor.oldq(n,f))<0:q.negate()
            joint=actor.arm.pose.bones[n]
            joint.rotation_quaternion=q
            joint.keyframe_insert('rotation_quaternion',frame=f)


def neighbours():
    if objects.get('GUESTS_ELDER'):
        actor=Actor('GUESTS_ELDER')
        fan=objects['GUESTS_Palmetto']
        import region_guests
        # Follow the dip with a lean from the waist, then settle back
        # behind Livia. Carry the fan through the same arc as its hand.
        waist=actor.r.spine[1]
        def rotate(p,f,bone,degrees):
            pivot=actor.M@p.pos(bone)
            turn=B.rot('Y',degrees)
            M=actor.inv@turn@actor.M
            p.orient(bone,M.to_3x3()@p.mat(bone).to_3x3())
            joint=actor.arm.pose.bones[bone]
            q=p.q[bone]
            if q.dot(actor.oldq(bone,f))<0:q.negate()
            joint.rotation_quaternion=q
            joint.keyframe_insert('rotation_quaternion',frame=f)
            return B.tr(pivot)@turn@B.tr(-pivot)
        for f in range(41,135):
            p=actor.old(f)
            plant(actor,p,f,.20*E(f,40,62))
            lean=A([(41,0),(55,-5),(67,-12),(76,-6),(91,6),
                    (100,7),(113,11),(119,11),(134,0)],f)[0]
            m=rotate(p,f,waist,lean)@region_guests.fan(B.START+f-1)
            if 53<=f<=78:
                # Turn the woven palm behind the sleeve during the catch.
                m=rotate(p,f,actor.r.arms['R']['hand'],31*window(f,53,65,68,78))@m
            fan.location=m.translation
            fan.rotation_quaternion=m.to_quaternion()
            for k in ('location','rotation_quaternion'):
                fan.keyframe_insert(k,frame=f)
            if f<68:continue
            u=window(f,68,80,122,134)
            heading,bow,tilt=A([(73,42,8,-6),(87,35,-4,-5),(100,34,-8,-3),
                                (109,30,-6,-5),(119,33,-5,-6),(126,31,12,-7)],f)
            solve_neck(p,actor.M,heading,bow,tilt,u)
            target=V(A([(71,-3.94,-2.32,1.46),(90,-4.26,-2.33,1.482),
                        (105,-4.38,-2.37,1.47),(125,-4.32,-2.35,1.48)],f))
            shape=eyes(p,actor.M,target,(20,18),u)
            actor.key(p,f,shape,0,True)
        # As she leans towards the catch, move all three independent roots.
        skirt=objects['GUESTS_ELDER.toigo_long_full_skirt']
        gather=skirt.shape_key_add(name='S7_at_ankles',from_mix=False)
        for point in gather.data:
            point.co.x-=.20*(1.-E(point.co.z,.105,.63))
        for f in range(40,63):
            gather.value=E(f,40,62)
            gather.keyframe_insert('value',frame=f)
        for ob in (actor.arm, skirt, fan):
            x=ob.delta_location.x
            for f in range(40,63):
                ob.delta_location.x=x+.20*E(f,40,62)
                ob.keyframe_insert('delta_location',index=0,frame=f)
    boy=objects.get('BOY_Luca')
    if boy:
        # Wait just off the pan before his entrance in S8.
        boy.delta_location=V((-.87,.53,0))

def stage(sc):
    if objects.get("CHECK_Sandro"):shared_look()
    gaze=livia() if objects.get('GREEN_Livia') else None
    if objects.get('BALD_Salvo'):receiver(gaze)
    neighbours()

def shared_look():
    # She responds to his laugh as she gets up. Follow the nods in the
    # face chart without moving the gingham, glass or either grip.
    actor=Actor('CHECK_Sandro')
    for f in range(6,53):
        p=actor.old(f)
        u=window(f,5,11,45,53)
        D=actor.M.to_3x3()@p.delta('head')
        v=D@(-Y)
        a=deg(atan2(v.x,v.y))
        pitch,tilt=A([(5,-20,-3),(12,-26,-4),(17,-23,-2),(23,-10,3),
                      (29,-15,12),(33,-14,16),(37,-10.5,17),
                      (43,-11,14),(47,-16,9),(53,-21,3)],f)
        solve_neck(p,actor.M,a,pitch,tilt,u)
        look=V(A([(6,-2.27,-2.15,1.13),(14,-2.355,-2.18,1.128),
              (19,-2.58,-1.93,1.43),(23,-3.62,-2.22,1.34),
              (33,-3.76,-2.43,1.26),(42,-3.79,-2.36,1.39),
              (46,-3.82,-2.35,1.445),(51,-3.43,-2.085,1.12)],f))
        shape=hk._face_weights(dict(smile_closed=.48+.19*E(f,9,18),blink=window(f,16,18,18.2,20),
                   mouthSmileLeft=.07,cheekSquintRight=.08))
        shape.update(eyes(p,actor.M,look,(25,22),u))
        actor.key(p,f,shape,window(f,5,10,19,26),True)
