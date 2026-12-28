"""Stationary rig origin, keyed hip travel and fixed world-space footholds.
The prop contacts use the global rail even through the shutter handles.
"""
import math
from math import sin,cos,radians as rad
from mathutils import Vector as V, Matrix, Quaternion
import base as B
import humankit as hk
from base import at, ease, heading as hd
import region_check_poles as polepath

WHO='M_CHECK'
Z=V((0,0,1))
Y=V((0,1,0))
X=V((1,0,0))

def mix(a,b,u):
    return a+(b-a)*u

def chan(rows,g):
    return at(rows,g)[0]

def blend(a,b,t):
    return {k:tuple(mix(v,w,t) for v,w in zip(a[k],b[k])) for k in a}

def waves(g,rows):
    return sum(amp*math.exp(-((g-f)/wid)**2) for f,wid,amp in rows)

def footing(g):
    # Timings refer to swing of the unloaded foot.
    def step(rows):
        x,y,h=rows[0]
        z=toe=heel=0
        hi=.046
        for a,b,X,Y,H in rows[1:]:
            if g<a: break
            t=(g-a)/(b-a)
            u=ease(t,.08,.91)
            x,y,h=(mix(p,q,u) for p,q in zip((x,y,h),(X,Y,H)))
            z=hi*sin(math.pi*min(t,1))**2
            heel=10*ease(t,0,.28)*(1-ease(t,.28,.61))
            toe=6*ease(t,.44,.71)*(1-ease(t,.71,1))
        return dict(at=(x,y,z),dir=90-h,heel=heel,toe=toe)
    if B.STATE=='C':
        return step([(-2.491,-2.536,-8)]),step([(-1.985,-2.609,13)])
    return (step([(-3.078,-2.605,-38),(274,285,-3.205,-2.57,-26),
                  (388,403,-3.121,-2.554,0),(446,459,-2.917,-2.385,19),
                  (500,512,-3.172,-2.616,-48)]),
            step([(-2.751,-2.408,-17),(319,334,-2.792,-2.498,9),
                  (459,472,-2.604,-2.619,48),(486,500,-2.762,-2.39,-21)]))

def balance(g):
    x,y,az,h=B.mark(WHO,g)
    if B.STATE=='C':
        drop,bow,lean,side,twist,dy=at([
          (137,-.018,6,1,-4,-7,-.022),(183,-.025,8,2,-4,-6,-.034),
          (196,-.042,13,3,-1,-3,-.043),(205,-.062,22,4,1,2,-.073),
          (212,-.102,32,4,2,3,-.118),(219,-.125,39,4,4,3,-.142),
          (223,-.135,42,4,4,4,-.142),(225,-.147,43,4,4,4,-.147),
          (230,-.128,40,3,3,2,-.144),(237,-.107,37,3,2,0,-.14)],g)
        ex=chan([(137,.196),(187,.196),(198,.127),(208,.08),(220,.015),(236,.015)],g)
        back=chan([(137,.142),(187,.142),(202,.16),(213,.114),(224,.086),(236,.086)],g)
        return x+ex,y+dy-back,drop,-az-7,bow,lean,side,twist
    drop,bow,lean,side,twist,dx,dy=at([
       (236,-.023,2,1,4,3,0,.004),(250,-.03,3,2,4,2,-.016,.004),
       (263,-.033,3,1,5,4,-.005,0),(271,-.042,11,4,-1,7,.023,.024),
       (281,-.015,5,3,-3,-5,.052,.016),(289,-.01,1,1,-1,-8,.012,.007),
       (316,-.019,0,-1,0,-10,-.035,0),(339,-.029,5,3,1,-8,-.027,0),
       (378,-.019,5,2,0,-5,0,0),(398,-.014,4,2,-3,-5,.036,0),
       (420,-.017,6,2,-1,-6,0,0),(441,-.031,7,2,-1,-7,.022,0),
       (451,-.035,5,2,-3,-8,.065,-.008),(462,-.022,2,2,2,-7,-.04,.011),
       (474,-.043,5,3,3,-4,.006,0),(481,-.046,6,3,2,-4,.006,0),
       (486,-.062,7,4,4,-3,-.02,.005),(493,-.036,4,2,1,3,-.035,.002),
       (500,-.02,1,-1,-2,6,.028,-.006),(505,-.01,0,-2,-1,6,.044,0),
       (511,-.034,4,2,1,4,.008,0),(518,-.049,6,4,2,3,0,0),
       (526,-.065,9,4,3,3,-.006,0),(531,-.064,10,5,3,4,-.024,.007),
       (537,-.055,10,5,4,4,-.042,.009),(545,-.025,4,1,1,3,-.017,.005),
       (560,-.023,1,1,-2,0,.01,0),(590,-.028,3,1,1,2,-.018,0),
       (625,-.025,1,3,0,6,0,0),(657,-.03,4,2,0,4,.02,0),
       (694,-.016,1,0,-1,1,.006,0),(721,-.012,0,-2,0,0,0,0)],g)
    breath=chan([(236,.2),(269,-.7),(294,.9),(338,-.7),(376,.7),(410,-.4),(444,.8),(472,-.6),(498,.7),(510,-.5),(522,.3),(532,-.5),(556,.8),(588,-.6),(622,.7),(655,-.6),(690,.7),(721,-.3)],g)
    dy-=chan([(237,.06),(262,.075),(271,0),(287,0),(432,0),(470,.078),(481,.111),(486,.12),(496,.078),(506,.024),(521,0)],g)
    bend=chan([(470,0),(491,0),(501,7),(511,17),(525,19),(531,16),(541,3),(551,0)],g)
    twist-=bend
    dx+=chan([(236,-.025),(264,-.026),(275,0),(470,0),(491,.01),(500,.043),(513,.081),(524,.092),(531,.037),(538,.022),(549,0)],g)
    dy-=chan([(481,0),(502,.014),(512,.055),(523,.068),(534,.059),(546,.01)],g)
    twist-=chan([(237,10),(261,13),(269,-3),(276,-1),(286,6),(306,0),(530,0),(549,8),(561,17),(586,9),(730,8)],g)
    dy+=waves(g,[(482,12.4,.019)])
    # Settle back into the trailing leg while the board turns.
    dx+=waves(g,[(508,8.6,.043)])
    # Wind up before the quick extension to meet the pitcher.
    dx+=waves(g,[(265,4.2,.038)])
    dy+=waves(g,[(265,4.6,-.051)])
    # In the toast he braces on the stile, behind the stacked bowls.
    lean_in=1-ease(g,248,267)
    bow+=6.3*lean_in
    drop-=.019*lean_in
    dy+=.014*lean_in
    return x+dx,y+dy,drop+.003*breath,-az-.66*(twist+bend)-.13*bend,bow,lean-breath,side,twist

def performance(g,bow,lean):
    # Gaze jumps land first, chin and brows catch up. Uneven breath during laugh.
    if B.STATE=='C':
        az,_=B.gaze(WHO,g)
        pitch=chan([(137,2),(181,-2),(190,-8),(205,-22),(217,-18),(224,-9),(228,-1),(232,-5),(237,4)],g)
        target=V(at([(137,-2.22,-1.47,1.79),(187,-2.22,-1.47,1.75),
              (204,-2.6,-1.7,1.23),(214,-2.83,-1.46,.91),(219,-2.39,-.99,1.38),
              (237,-2.4,-1,1.39)],g))
        face=dict(focus=.84-.53*ease(g,218,232),jawOpen=.075+.07*ease(g,205,220),
                  mouthSmileLeft=.28*ease(g,219,231),blink=waves(g,[(197,1.6,1),(219,1,.88)]))
        return dict(face=face,head=(-az,pitch+bow+lean,-2),look=target,look_head=0)
    az,pitch=B.gaze(WHO,g)
    _,_,torso,_=B.mark(WHO,g)
    pitch+=chan([(237,-6),(261,-5),(271,-2),(277,0),(320,0),(335,1),(465,-3),
            (481,-16),(485,-16),(490,-4),(500,1),(506,3),(515,2),(526,-4),(536,0),(543,0),(553,-6),(720,-5)],g)
    pitch-=waves(g,[(503,9,5.6)])
    roll=chan([(236,-3),(259,1),(273,-4),(292,5),(350,-2),(423,2),(479,-3),
        (492,3),(502,9),(508,10),(516,6),(525,2),(532,-3),(552,4),(721,0)],g)
    target=V(at([(236,-3.59,-1,1.77),(265,-3.55,-1,1.76),(270,-3.26,-1.69,1.51),
        (275,-2.45,-1.26,1.95),(289,-2.36,-1.94,1.96),(316,-2.32,-1.89,1.93),
        (333,-2.1,-1.82,1.2),(348,*B.CUT),(416,*B.CUT),(454,-2,-1.79,.97),
        (475,-2.32,-2.153,1.14),(481,-2.357,-2.189,1.15),
        (485,-2.41,-2.145,1.12),(489,-2.30,-1.81,1.56),
        (495,-3.77,-2.36,1.376),(501,-3.796,-2.18,1.492),(509,-3.83,-2.134,1.566),
        (515,-3.8,-2.201,1.521),(521,-3.451,-2.05,1.12),(534,-3.67,-2.091,1.116),
        (541,-3.89,-2.38,1.51),(555,-4.06,-2.34,1.55),(581,-4.57,-2.17,1.214),
        (608,-5.33,-2.33,1.565),(667,-6.56,-2.32,1.14),(721,-6.54,-2.34,1.228)],g))
    smile,laugh,brow,openjaw=at([(236,.24,0,.07,.03),(256,.45,0,.21,.03),(272,.78,.14,.32,.06),
        (290,.52,0,.29,.09),(321,.69,0,.12,.03),(349,.23,0,.03,.01),(397,.18,0,.18,0),
        (426,.31,0,.2,.04),(457,.39,0,.08,.01),(478,.47,0,.14,.048),(485,.62,.07,.14,.056),
        (495,.27,.64,.27,.08),(501,0,.94,.18,.045),(505,.08,.79,.14,.011),
        (509,0,1,.09,.065),(515,.12,.69,.14,.035),(520,.3,.42,.35,.08),(525,.42,.13,.48,.096),
        (532,.55,.06,.24,.085),(538,.77,.07,.2,.05),(548,.25,.64,.16,.04),
        (563,.73,0,.07,.01),(612,.36,0,.1,.03),(664,.26,0,.06,.04),(714,.82,0,.28,.02),(721,.73,.15,.27,.02)],g)
    blink=waves(g,[(248,1.1,.97),(277,1.15,.91),(325,1.38,1),(387,1.34,.98),(429,1.35,.91),
                   (488,1.2,.97),(506,1.46,.27),(535,1.4,.98),(575,1.44,.98),(635,1.6,.98),(703,1.65,.97)])
    return dict(look=target,look_head=0,head=(torso-az+waves(g,[(518,16,20.5),(501,6,4.7)]),pitch+bow+lean,roll),face=dict(
        smile_teeth=smile+.71*laugh,laugh=.29*laugh,jawOpen=openjaw+.17*laugh,brow_up=brow,eyeBlinkLeft=blink,eyeBlinkRight=blink*.985,
        mouthDimpleLeft=.22*smile+.14*laugh,mouthSmileRight=.09,cheekSquintRight=.1,
        eyeSquintLeft=.025,eyeWideLeft=.157*laugh+.35*waves(g,[(482,13,1),(532,12,.62)])*(1-blink),eyeWideRight=.168*laugh+.33*waves(g,[(482,13,1),(532,12,.56)])*(1-blink),noseSneerLeft=.22*laugh,browOuterUpRight=.075))

# Dimensional palm frames. at is the wrist centre, not the mass centre of the hand.

# Parameters from fitting the rig's 3-D skin to each local solid. Wrist XYZ mm,
# XYZ Euler angles, five thumb controls and four angles per finger in degrees.
HAND_SCALE=.93
BOARD=[-92.1631, 65.9515, 11.7114, 12.4361, 23.0472, -24.6889, 3.4653, 47.4826, -93.881, -2.8068, 28.3278, -7.4838, 46.5208, 12.6682, -15.8857, -2.7641, 51.4858, 7.3913, -5.0984, -5.4096, 31.7452, 8.5957, 2.8965, -16.0605, 10.4938, 4.9612, 5.8175, 12.7903, 9.6583, 12.6881, 10.3251, 4.9154, 11.7109, -6.7786, 10.0479]
GLASS=[-87.2621, 6.0184, -55.4326, 3.1243, 1.3868, -3.8478, 49.4104, -10.9934, 6.7119, 9.2912, 34.7825, 18.3707, 33.1204, 27.1081, -7.23, 34.2821, 19.381, 32.7269, -4.5134, 28.2941, 16.8978, 35.5672, 5.5563, 15.0879, 10.7607, 20.6634, 6.3548]
DOOR=[-109.043, 1.137, -16.59, 8.001, 14.501, -1.369, 13.332, 41.342, -76.51, 1.138, 8.068, -8.254, 4.1, 1.466, -1.655, -2.188, 4.976, 1.664, 5.947, 1.873, 4.974, 1.566, 10.462, -0.855, 6.049, 2.346, 14.751]
FLAT=[-40.0, -0.001, -30.987, -0.89, -3.041, -0.003, -29.412, 7.166, 23.168, 2.945, 6.108, -18.073, 0.322, 0.455, 0.199, -16.142, 0.986, -0.057, 3.026, -13.632, 0.973, -0.165, 5.162, -17.349, 2.653, 0.847, 6.589]

def digits(values):
    return dict(thumb=values[6:11],index=values[11:15],middle=values[15:19],ring=values[19:23],pinky=values[23:27])

def fitted(values,p,x,z,S='L'):
    from mathutils import Euler
    mat=Matrix((x,z.cross(x),z)).transposed()
    if S=='R':
        mat=mat @ Matrix.Diagonal((1,-1,1))
    w=p+mat@V(values[:3])*.001
    hand=mat@Euler(tuple(map(rad,values[3:6]))).to_matrix()
    return w,hand@Z,hand@X

def door_hand(g,S):
    l=S=='L'
    m=B.door(g)
    p=B.door_grip(WHO,S,g)
    n=B.axis(m,(0,0,1))
    x=B.axis(m,(1,0,0))
    phase=B.clamp((g-(197 if l else 211))/(14 if l else 12))
    stage=ease(phase,.169,.874)
    ext=ease(phase,0,.34)*(1-ease(phase,.616,1.0))
    lift=ease(phase,.25,.62)*(1-ease(phase,.71,1))
    sign=1 if l else -1
    da=chan([(137,51),(197,51),(202,39),(208,2)],g) if l else 10
    dr=Quaternion(n,rad(da))
    w,palm,fing=fitted(DOOR,p,dr@Y,n,S)
    flat,n2,f2=fitted(FLAT,p+n*.02,Y,-n,S)
    w+=n*(.00045 if l else .00054)
    w+=Y*.002
    flat-=n*.00048+Y*.018
    w=w.lerp(flat,stage)-Y*(.132 if l else .143)*ext+n*(.051*lift-.005*ext*(1-stage))
    turn=Quaternion(Y,rad(180*sign*stage))
    palm=turn@palm.lerp(Quaternion(Y,math.pi)@n2,stage)
    fing=turn@fing.lerp(Quaternion(Y,math.pi)@f2,stage)
    return dict(at=w,part='wrist',palm=palm,fingers=fing),blend(dict(digits(DOOR),thumb=(19.55,37.69,-70.95,1.63,3.99) if not l else (17.58,46.54,-75.52,4.47,8.67)),digits(FLAT) if l else dict(digits(FLAT),thumb=(-28.05,2.51,26.92,-.06,5.99)),stage)

def left_hand(g):
    start,end,_=B.HOLD[WHO,'L']
    t=ease(g,451,start)
    u=ease(g,end,552)
    rest=V(at([(237,-3.116,-2.198,.9522),(274,-3.116,-2.198,.9522),(293,-3.24,-2.275,.98),
        (366,-3.27,-2.22,.96),(424,-3.226,-2.25,.955),(449,-3.119,-2.25,.94),
        (463,-2.978,-2.371,.963),(475,-2.586,-2.27,1.045),(537,-3.397,-2.27,1.054),
        (545,-3.35,-2.378,1.1),(557,-3.236,-2.474,.991),(585,-3.331,-2.535,.953),
        (662,-3.327,-2.53,.971),(721,-3.31,-2.541,.973)],g))
    # He lifts his left hand clear of the stile before the toast.
    rest+=V((.012,-.023,.061))*ease(g,253,263)*(1-ease(g,264,271))
    g1=max(464,min(g,541))
    p=B.board_grip(WHO,'L',g1)
    o=B.board_out(WHO,'L',g1)
    z=B.board_up(g1)
    w,palm,fing=fitted(BOARD,p,-o,z)
    w+=z*.00051
    reach=ease(g,458,start)*(1-u)
    w=rest.lerp(w,reach)
    w+=o*(.076*sin(math.pi*u)+.023*sin(math.pi*t))
    w.z-=.026*sin(math.pi*t)+waves(g,[(470.93,1.21,.00283),(472.93,.79,.00039)])
    # The supporting pads slide out from below while the thumb opens first.
    w.z-=.006*sin(math.pi*ease(g,end,543))
    rot=Quaternion(Y,-rad(173*ease(g,449,468)))@-Z
    ff=hd(-10+64*ease(g,449,468))
    droop=chan([(237,-46),(271,-46),(308,-46),(392,-40),(439,-31),(453,-18),(462,0)],g)
    droop_rot=Quaternion(ff.cross(Z),rad(droop))
    rot=droop_rot@rot
    ff=droop_rot@ff
    palm=rot.lerp(palm,reach)
    fing=ff.lerp(fing,reach)
    fing=fing.lerp(V((-.62,.43,-.64)),u)
    palm=palm.lerp(V((.6,.71,.13)),u)
    load=digits(BOARD)
    waiting=dict(load,thumb=(26,40,-66,4,11),index=(-15,8,3,-2),middle=(-12,24,7,1.4),ring=(-7,4,1,9),pinky=(-11,3,2,12))
    poised=dict(digits(FLAT),index=(-7.08,1.7,.45,.2),ring=(-1.,3.35,.9,2.12),
                 pinky=(-13,2.6,.87,7.3),thumb=(-16,6,18,6,8))
    ready=blend(poised,hk.FINGER_POSES['relaxed'],.44*ease(g,279,302)*(1-ease(g,437,454)))
    curl=blend(ready,waiting,ease(g,448,465))
    curl=blend(curl,load,ease(g,468,start))
    curl=blend(curl,waiting,ease(g,end,541))
    curl=blend(curl,hk.FINGER_POSES['relaxed'],ease(g,544,565))
    # Unlock middle and ring on slightly different paths as the arch flattens.
    arc=ease(g,end,540)*(1-ease(g,541,546))
    for k,angle in [('middle',3.4),('ring',-3.6)]:
        curl[k]=(*curl[k][:3],curl[k][3]+angle*arc)
    return dict(at=w,part='wrist',palm=palm,fingers=fing),curl

def glass_heading(g):
    return chan([(236,-37),(260,-34),(266,-22),(271,1),(281,-19),(292,-14),(342,-7),(411,4),
           (458,18),(478,10),(485,16),(494,25),(506,71),(521,74),(531,71),(553,62),(573,26),(721,23)],g)

def right_hand(g):
    yaw=glass_heading(g)
    w,palm,fing=fitted(GLASS,B.glass(g),hd(yaw),hd(yaw-90))
    return dict(at=w,part='wrist',palm=palm,fingers=fing),digits(GLASS)

def animate(a):
    x0,y0,*_=B.mark(WHO,181 if B.STATE=='C' else 440)
    hk.place(a,(x0,y0),facing=90)
    for f,g in B.frames():
        g=min(g,236) if B.STATE=="C" else max(g,237)
        x,y,d,turn,bow,lean,side,twist=balance(g)
        lf,rf=footing(g)
        L,fl=door_hand(g,'L') if B.STATE=='C' else left_hand(g)
        R,fr=door_hand(g,'R') if B.STATE=='C' else right_hand(g)
        L['elbow']=V(at(polepath.ELBOW_CL if B.STATE=='C' else polepath.ELBOW_DL,g))
        R['elbow']=V(at(polepath.ELBOW_CR if B.STATE=='C' else polepath.ELBOW_DR,g))
        if B.STATE=="D":
            L["elbow"].x+=waves(g,[(508,8.6,.054)])
            R["elbow"]+=V((.125,.044,-.174))*waves(g,[(483,14.,1)])
        hk.key(a,f,ease='linear',hips=(x0-x,y-y0,d),turn=turn,bow=bow,lean=lean,side=side,twist=twist,
               foot_L=lf,foot_R=rf,hand_L=L,hand_R=R,fingers_L=fl,fingers_R=fr,**performance(g,bow,lean))
    correct_endpoints(a)
    hk.bake_keys(a,0,B.N+1)
    if B.STATE=="D" and B.SID in ("S6","S7"): cup(a)
    for S in 'LR':
        a.pose.bones['wrist.'+S].scale=(HAND_SCALE,)*3

def correct_endpoints(a):
    # Lower-arm twist bones are slightly off-axis. Solve out the resultant
    # millimetres of wrist drift in pose space *before* baking the FK channels.
    rig=hk._rig(a)
    G=hk._goals(a)
    M=a.matrix_world
    for i,(f,g) in enumerate(B.frames()):
        hands=[G['ch']['hand_'+s][i][1] for s in 'LR']
        refs=[h['at'].copy() for h in hands]
        feet=[G['ch']['foot_'+s][i][1] for s in 'LR']
        goals=[hk._foot_frame(rig,s,hk._foot_resolve(rig,s,ft,M.inverted()))[0] for s,ft in zip('LR',feet)]
        for count in range(4):
            pose,_,_=hk._solve(a,rig,G,f,24,fingers=False)
            for S,ft,goal in zip('LR',feet,goals):
                diff=M.to_3x3()@(goal-pose.pos('foot.'+S))
                if diff.length<.14:
                    ft['at']=V(ft['at'])+diff
            for S,h,p in zip('LR',hands,refs):
                r=rig.hand[S]
                point=r[h.get('part','grip')]+r['pn0']*h.get('wrap',0)*.5
                diff=p-M@pose.point('wrist.'+S,point)
                if diff.length<.04:
                    h['at']=h['at']+diff

        if B.STATE=='C':
            # Free rotation of the unloaded hand follows the forearm.
            for S,h in zip('LR',hands):
                phase=(g-197)/14 if S=='L' else (g-211)/12
                u=ease(phase,.158,.339)*(1-ease(phase,.688,.943))
                if not u:continue
                normal=h['palm'].normalized()
                forward=(h['fingers']-normal*normal.dot(h['fingers'])).normalized()
                arm=(M.to_3x3()@(pose.pos('wrist.'+S)-pose.pos('lowerarm01.'+S))).normalized()
                bend=forward.rotation_difference(arm)
                turn=Quaternion(bend.axis,bend.angle*u*.65)
                h['palm']=turn@normal
                h['fingers']=turn@forward

def cup(a):
    # Short transverse arch across the four metacarpals. Straighten it
    # while offering the empty hand and allow it to take the weight.
    rig=hk._rig(a)
    H=rig.hand['L']
    M=Matrix([H['f0'],H['a0'],H['pn0']]).transposed()
    for i in range(4):
        name='metacarpal%d.L'%(i+1)
        pose=a.pose.bones[name]
        R=rig.rest3[name].transposed()@M
        for f,g in B.frames():
            w=ease(g,462,475)*(1-ease(g,537,549))
            pose.rotation_mode='QUATERNION'
            pose.rotation_quaternion=Quaternion(R@Y,rad(w*BOARD[27+2*i]))@Quaternion(R@Z,rad(w*BOARD[28+2*i]))
            pose.keyframe_insert('rotation_quaternion',frame=f,group=name)
