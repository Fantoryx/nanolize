"""Whole-body performance. g always in film frames, distance in m, bearings in degrees."""
import math
from math import sin,cos,radians as rad,pi
import base as B
from base import at,ease,heading,pt,axis
from region_boy_cast import hk
from mathutils import Vector as V, Quaternion, Matrix
UP=V((0,0,1))
LR='LR'
ARRIVE,RELEASE,_=B.HOLD['BOY','R']
CLOSE_LEFT=B.HOLD['BOY','L'][0]
PINCH=next(a for a,b,n in B.CONTACTS if n.startswith('BOY R cheek'))
def val(g,*rows): return at(rows,g)[0]
def bump(g,a,b,c): return ease(g,a,b)-ease(g,b,c)
def between(g,a,b,c,d): return ease(g,a,b)-ease(g,c,d)
def xyz(g,*rows): return V(at(rows,g))
def P(x,y,z):return V((x,y,z))
def aim(a,p):return heading(a)*cos(rad(p))+UP*sin(rad(p))
def mixangles(a,b,t):
    aa,bb=hk._finger_angles(a),hk._finger_angles(b)
    return {n:[x*(1-t)+y*t for x,y in zip(aa[n],bb[n])] for n in aa}

def expression(g):
    # Teeth don't show with every smile. The little closed smile and the last
    # answering grin share the same right-corner lead and raised left eyebrow.
    blink=max(between(g,20,22,22.5,25),between(g,301,303,304,306),
        between(g,395,397,398,401),between(g,510,512,513,515),
        between(g,590,592,593,595),between(g,625,627,627.4,630),
        val(g,(698,0),(700,.454),(701,1),(704,1),(705,.265),(707,0)))
    smile=val(g,(1,.06),(43,.015),(54,.05),(59,.34),(65,.792),(76,.72),(84,.67),
        (237,.48),(258,.78),(272,.69),(300,.4),(337,.3),(427,.19),(487,.46),
        (519,.05),(561,.22),(600,.28),(613,.71),(620,.83),(627,.52),(635,.39),
        (644,.064),(651,.096),(662,.16),(670,.39),(681,.38),(689,.11),(697,.03),(701,.13),(706,.34),(713,.88),(717,1),(721,.96))
    lift=val(g,(1,0),(243,.21),(259,.68),(286,.1),(500,.1),(518,0),(595,.06),
        (613,.68),(620,.81),(633,0),(705,0),(709,.26),(715,.95),(718,1),(722,.94))
    bite=bump(g,693,698,702)
    press=val(g,(697,0),(699,.23),(700,.89),(701,.66),(702,.22),(704,0))
    chew=val(g,(701,0),(704,.075),(707,.018),(711,.11),(714,0))
    cheeks=smile*.47+bump(g,701,709,720)*.34+.11*bump(g,56,61,69)
    brow=val(g,(12,.08),(40,0),(53,.08),(60,.54),(70,.22),(83,.29),(261,.39),
        (330,.23),(447,.16),(527,.61),(546,.1),(597,.14),(615,.54),(634,.06),(663,.18),
        (677,.34),(688,.17),(700,.05),(706,.18),(712,.44),(721,.23))
    # The top lid follows his gaze over the rim. A little concentration at the
    # bridge, with a higher inner corner on one side, then the room opens up.
    lower=between(g,623,632,693,698)
    blink=max(blink,lower*(.101+.036*bump(g,658,672,687)),.072*between(g,1,20,51,56),.106*bump(g,53,59,71),
              .17*between(g,690,694,699,701))
    press_together=.51*between(g,632,642,653,665)+.36*bump(g,702,706,710)
    return dict(mouthSmileLeft=smile*.94,mouthSmileRight=smile+.16*bump(g,705,709,715)+.089*bump(g,55,61,68),
        mouthPressLeft=press_together,mouthPressRight=press_together*.84,
        cheekSquintLeft=cheeks,cheekSquintRight=cheeks*.92,eyeSquintLeft=.22*smile*(1-blink),
        eyeSquintRight=.305*smile*(1-blink),browInnerUp=.94*brow+.21+.33*lower-.19*between(g,48,55,78,85),
        browOuterUpLeft=brow*.86,browOuterUpRight=brow*.25,blink=blink,
        jawOpen=.223*lift+.556*bite+chew-.078*bump(g,698,700,702),mouthClose=.09*chew*8+.043*between(g,48,54,64,69),jawRight=.13*chew*9,
        mouthPucker=bite*.09+.11*bump(g,701,703,709),mouthRollLower=.81*press,
        mouthUpperUpLeft=.31*lift+.11*bite+.21*press,
        mouthUpperUpRight=.334*lift+.13*bite+.21*press,mouthLowerDownLeft=.097*lift+.15*bite,
        mouthLowerDownRight=.084*lift+.16*bite,mouthDimpleRight=.21*smile+.097*bump(g,56,66,83),mouthDimpleLeft=.15*smile,
        browDownRight=.09*between(g,18,36,48,54))

def feet(g,s):
    r=s=='R'
    if B.STATE=='A':
        x,y,a,z=B.mark('BOY',1)
        pos=P(x,y,0)+heading(a+90)*(.103 if r else -.103)+heading(a)*(-.028 if r else .019)
        return dict(at=pos,dir=90-a)
    # Heel and ball support alternately. Keys list departure, plant and world ankle.
    if r:
        pos=(-7.49,-2.603,75)
        steps=[(467,481,-7.324,-2.694,90),(499,513,-7.025,-2.743,84),
               (526,542,-6.555,-2.67,72),(614,625,-6.484,-2.543,50),
               (654,665,-6.51,-2.415,22)]
    else:
        pos=(-7.606,-2.406,58)
        steps=[(483,498,-7.222,-2.519,84),(514,525,-6.807,-2.500,73),
               (542,552,-6.709,-2.449,52),(636,648,-6.724,-2.362,3)]
    x,y,a=pos
    heel=toe=0.
    for i,j,u,v,d in steps:
        span=j-i
        stride=((x-u)**2+(y-v)**2)**.5
        reach=min(1.,stride/.39)
        # Roll off the ball, then clear the tile before travelling. The
        # heel lands first. Let it bear the weight as the toe settles.
        heel=max(heel,(7.+9.*reach)*bump(g,i-2.35,i+.8,i+.61*span))
        toe=max(toe,(2.+4.*reach)*bump(g,j-.48*span,j-1,j+1.8))
        if g>=j:x,y,a=u,v,d
        elif g>=i:
            t=ease(g,i+1.42,j-1.43)
            h=(.028+.022*reach)*sin(pi*(g-i)/span)**1.46
            lift=heading(a+90)*((.009 if r else -.009)*bump(g,i+1,i+.5*span,j-1))
            return dict(at=P(x+(u-x)*t,y+(v-y)*t,h)+lift,dir=90-a+(a-d)*t,
                        heel=heel,toe=toe)
    return dict(at=P(x,y,0),dir=90-a,heel=heel,toe=toe)

def trunk(g,az):
    # forward hinge, spine, side, twist, load drop, horizontal shift
    if B.STATE=='A':
        a=bump(g,25,47,83)
        bow,lean,drop=at([(1,3,5,-.013),(26,3.2,5.4,-.016),(39,6.3,10.9,-.011),(53,6.1,10.8,-.01),
                           (64,5.6,9.1,-.006),(75,2,5,-.008),(86,2,4,-.009)],g)
        # Let the full can counterbalance him until the spout dips. Leave room
        # between the elbow and his shirt while the loop is near the ribs.
        free=val(g,(1,.98),(22,.91),(30,.94),(34,.73),(38,.21),(43,0.),
                  (54,0),(63,.23),(70,.68),(77,.86),(84,.95))
        return bow-1.4*free,lean-2.1*free,-1-a,-3-10*a,drop,heading(az)*(.009+.022*a-.054*free)
    bow,lean,side,twist,drop,dx,dy=at([
        (237,1,2,0,1,-12,0,0),(246,2,4,-4,2,-31,-4,-8),(251,1,1,2,-3,-3,2,7),
        (256,1,2,5,-1,-29,1,11),(262,0,-1,-3,4,-1,4,-5),(267,2,4,-4,1,-21,3,-9),
        (273,1,1,0,-2,-4,6,0),(311,2,3,1,2,-14,1,3),(385,2,0,-2,-4,-12,-9,-16),
        (461,4,1,4,0,-13,-14,31),(480,6,1,-2,4,-14,4,-13),(496,4,3,0,5,-17,-6,4),
        (523,4,2,3,-4,-10,7,16),(552,1,2,-2,4,-14,5,-7),
        (577,2,3,3,-2,-16,-6,12),(609,1,1,-2,-3,-10,0,3),(619,1,3,1,-5,-17,5,1),
        (626,4,5,-2,-7,-12,11,3),(634,5,5,-1,-9,-16,-10,8),
        (640,5,5,-1,-11,-24,-21,1),(646,4,4,-1,-17,-25,-34,-16),
        (651,4,4,-1,-21,-31,-47,-19),(663,8,8,-2,-6,-51,4,6),(667,8,8,-3,-5,-55,7,11),
        (672,6,7,-3,-5,-39,5,8),(678,6,6,-2,-4,-31,1,6),
        (684,9,8,-1,0,-28,1,9),(690,14,9,2,6,-23,0,10),
        (693,13,8,2,5,-20,0,14),(697,4,2,1,0,-14,4,1),
        (700,0,0,0,-2,-9,18,-3),(703,1,1,0,-2,-12,15,0),
        (710,1,1,-1,-4,-8,6,7),(716,0,0,-2,-6,-7,4,4),(723,1,0,-2,-6,-9,3,6)],g)
    # The walk begins with a shift onto his left shoe, not a long lean out
    # over the planted feet. At the corner the shorter steps change direction.
    weight=xyz(g,(357,0,0,0),(411,-18,17,-1),(447,-65,77,-2),
        (464,-95,82,-4),(472,-105,124,1),(478,-77,91,-2),
        (482,-52,58,-7),(490,13,-4,3),(497,27,11,-5),
        (505,21,58,4),(513,10,-14,-8),(519,5,-64,-1),
        (525,6,-24,-11),(533,-4,42,4),(541,-17,1,-5),
        (547,-13,-31,1),(555,0,-7,0),(571,0,0,0),(599,19,0,-1),
        (605,34,3,0),(610,11,1,0),(615,0,0,0))
    return bow,lean,side,twist,(drop+weight.z)*.001,P(dx+weight.x,dy+weight.y,0)*.001

def watching(g,az,tilt,twist,station):
    bearing,pitch=B.gaze('BOY',g)
    roll=val(g,(1,2),(31,3),(46,4),(57,1),(65,-5),(78,-3),(260,5),(340,-2),
        (500,3),(545,-1),(616,-5),(632,3),(651,1),(676,-4),(690,-1),(701,3),(715,-5),(721,-4))
    if B.STATE=='A':
        pitch-=5*ease(g,52,66)
        pitch+=val(g,(50,0),(54,3),(57,10),(60,12),(63,4),(66,0))
        bearing+=val(g,(50,0),(55,-9),(57,-4),(60,10),(63,11),(67,8),(74,2),(84,0))
        a,p=at([(1,213,-38),(47,218,-37),(52,217,-36),(55,216,-7),(57,218,5),
                (60,226,12),(63,227,16),(66,225,18),(73,223,21),(86,218,24)],g)
    else:
        a,p=at([(237,83,5),(249,90,4),(258,87,3),(266,81,5),(275,89,7),(287,82,10),(385,78,-4),(459,94,-24),(503,89,-5),(525,74,5),
                (543,65,12),(600,72,12),(608,80,20),(622,85,23),(625,65,0),(628,54,-15),
                (640,48,-26),(655,36,-28),(670,27,-32),(679,22,-34),(683,16,-32),
                (691,11,-31),(697,19,-26),(700,28,-21),(702,31,-10),(705,33,-10),(706,36,-6),
                (707,40,1),(709,47,13),(711,46,14.1),(713,46.6,14.6),(715,46.5,14.7),(717,45.1,15.4),(722,45.3,15.2)],g)
        pitch+=5*between(g,600,612,620,631)
        bearing+=10*between(g,602,614,622,632)-9*ease(g,706,717)
        a+=4*between(g,600,612,620,626)
        pitch-=8*ease(g,705,716)
    target=station+UP*1.20+aim(a,p)*(1.3-.75*between(g,627,640,693,701))
    if B.STATE=='A':
        # Catch the orange wings in his peripheral vision before lifting
        # his chin into the light. They are behind his face at the crossing.
        target=target.lerp(B.butterfly(g),.16*bump(g,53,56.5,60))
    if g>=621:
        fruit=pt(B.cheek_b(g))
        board=pt(B.board(g))
        # Follow the weight first. Find the cheek before the hand leaves the rim.
        mark=board.lerp(fruit,ease(g,656,675))
        focus=between(g,624,631,690,696)
        target=target.lerp(mark,.94*focus)
        # Target the plane behind the cut face for softer convergence.
        eye=station+UP*1.15+aim(bearing,pitch)*.14
        target+=(target-eye)*(.28*focus)
    return dict(head=(az-twist-bearing,pitch+tilt,roll),look=target,look_head=0.)

from region_boy_grip import water,carrying,tasting

def transition(h0,h1,t):
    (a,u),(b,v)=h0,h1
    def fr(m):
        z=m['palm'].normalized()
        return hk._frame(m['fingers']-z*m['fingers'].dot(z),z).to_quaternion()
    rot=fr(a).slerp(fr(b),t)@fr(a).inverted()
    return dict(at=a['at'].lerp(b['at'],t),part='wrist',palm=rot@a['palm'],fingers=rot@a['fingers'],
                elbow=a['elbow'].lerp(b['elbow'],t)),mixangles(u,v,t)

def dinner(g,s,station,az):
    r=s=='R';v=1 if r else -1
    fw=heading(az);out=heading(az+90)*v
    gait=between(g,460,478,535,554)
    beat=gait*cos((g-466)*pi/15)*v
    # Swing from the weight-bearing torso, including the lateral transfer.
    rest_at=station+trunk(g,az)[-1]*between(g,355,384,602,614)
    rest=dict(at=rest_at+out*(.215+.008*beat)+fw*(.074+.105*beat)+UP*(.684+.016*beat),part='wrist',
              palm=-out-fw*.15,fingers=fw*(.27+.3*beat)-UP,elbow=rest_at+out*.24-fw*.11+UP*.84),'relaxed'
    if g<301:
        h=g if r else g-2
        w,z=at([(234,.308,1.135),(246,.33,1.22),(251,.215,1.30),(256,.376,1.22),(262,.195,1.31),
                (267,.369,1.21),(272,.263,1.27),(285,.364,.99),(300,.206,.724)],h)
        upturn=between(g,239,247,271,280)
        if not r:
            w-=(.047+.048*bump(h,251,255,260))*upturn
            z+=.043*upturn
        lag=val(h,(233,-.15),(247,.31),(252,-.18),(257,.30),(262,-.12),(269,.33),(287,0))
        fingers=UP+out*((w-.29)*4.6+lag)-fw*(.075+lag*.65)
        fin=dict(pose='open',thumb=[10+4*lag,-8,4,6,10],
                 index=[-3,6+4*lag,3,6],middle=[2,5,3,0],
                 ring=[3,8,6,-3],pinky=[5,14,7,-12])
        wave=dict(at=station+out*w+UP*z+fw*(.124+.009*lag),part='wrist',
                  palm=fw-out*(.2-.69*lag)+UP*(.07+lag*.65),fingers=fingers,
                  elbow=station+out*(.326 if r else .277)+UP*1.004-fw*.015),fin
        return transition(wave,rest,ease(g,276,300))
    if g<=610:return rest
    if r and g<ARRIVE:
        hand=dict(at=xyz(g,(611,-6.428,-2.617,.752),(620,-6.26,-2.488,.92),
                (626,-6.241,-2.377,1.004),(630,-6.27,-2.361,.997),(635,-6.337,-2.331,.978)),part='wrist',
                fingers=P(.75,.66,.28),palm=P(-.26,-.02,1),elbow=P(-6.29,-2.607,.84)),dict(pose='open',curl=.09,spread=5)
        # Extend under the board first. The thumb comes down after the fingers
        # are below deck height and after the other carrier starts to yield.
        result=transition(transition(rest,hand,ease(g,610,620)),carrying(ARRIVE,s),ease(g,628,ARRIVE))
        guide=result[0]
        guide['at']+=xyz(g,(626,0,0,0),(630,-.008,-.004,-.016),
                        (632,-.011,-.004,-.026),(633,-.009,-.003,-.018),
                        (634,-.004,-.002,-.0055),(635,0,0,0))
        return result
    if not r and g<CLOSE_LEFT:
        return transition(rest,carrying(CLOSE_LEFT,s),ease(g,625,CLOSE_LEFT))
    if not r or g<=RELEASE:return carrying(g,s)
    if g>=PINCH:return tasting(g)
    hold=carrying(RELEASE,s)
    grab=tasting(PINCH)
    over=dict(at=P(-6.358,-2.035,1.004),part='wrist',fingers=P(-.37,.90,-.18),
              palm=P(-.94,-.35,-.38),elbow=P(-6.269,-2.207,.911)),dict(pose='relaxed',curl=.1)
    t1=ease(g,677,685)
    t2=ease(g,681,689)
    hand,fin=transition(transition(hold,over,t1),grab,t2)
    hand['at']=xyz(g,(677,*hold[0]['at']),(678,-6.374,-2.192,.849),
                    (679,-6.356,-2.236,.848),(680,-6.332,-2.256,.870),
                    (681,-6.309,-2.235,.924),(682,-6.303,-2.186,.964),
                    (684,-6.342,-2.053,1.003),(686,-6.437,-1.955,.989),
                    (687,-6.488,-1.918,.974),(688,-6.498,-1.910,.939),(689,*grab[0]['at']))
    # Bring the thumb round the curved skin before sliding in. In particular
    # clear the skin between shutter samples on the last approach.
    approach=xyz(g,(684,0,0,0),(686,-.002,-.001,0),(687,-.006,-.005,0),
                   (688,-.011,-.013,-.001),(689,0,0,0))
    hand['at']+=axis(B.cheek_b(g),approach)
    hand['elbow']=xyz(g,(677,*hold[0]['elbow']),(679,-6.266,-2.393,.833),
                     (681,-6.240,-2.37,.837),(683,-6.215,-2.276,.925),
                     (686,-6.237,-2.207,.958),(689,*grab[0]['elbow']))
    return hand,fin

def perform(arm):
    spring=B.STATE=='A'
    origin=P(.7,1.25,0) if spring else P(-6.63,-2.55,0)
    azi=210 if spring else 55
    hk.place(arm,origin,facing=90-azi)
    mi=arm.matrix_world.inverted()
    for f,g in B.frames():
        x,y,az,z=B.mark('BOY',g)
        station=P(x,y,0)
        b,l,s,t,d,shift=trunk(g,az)
        # Quiet breath under the larger action
        l+=.45*cos((g-41)*.084)
        # Move into the last few millimetres of the bite. Match the incisal
        # edge in space, not the estimated centre of the head.
        shift+=xyz(g,(693,0,0,0),(698,.012,-.013,.007),(700,.01833,-.01169,.01506),
                   (701,.018,-.022,.0126),(702,.016,-.031,.0088),(707,.003,-.007,0),(713,0,0,0))
        rel=mi@(station+shift)
        goals=dict(hips=(rel.x,-rel.y,d+shift.z),turn=azi-az,bow=b,lean=l,side=s,twist=t,
                   face=expression(g),**watching(g,az,b+l,t,station))
        for side in LR:
            goals['foot_'+side]=feet(g,side)
            h,fin=water(g,side) if spring else dinner(g,side,station,az)
            goals['hand_'+side]=h
            goals['fingers_'+side]=fin
        hk.key(arm,f,ease='linear',**goals)
    bake(arm)

def ground(pose,rig,G,f,inv):
    """Refit each ankle after distributing the femoral twist. Preserve the
    foot frame so that the heel roll and the toe-off still pivot in place.
    """
    fwd=pose.delta(rig.root)@P(0,-1,0)
    for side in LR:
        leg=rig.legs[side]
        foot=leg['foot']
        raw=G['ch']['foot_'+side][f][1]
        contact=hk._foot_resolve(rig,side,raw,inv)
        target,rot,lat,forward=hk._foot_frame(rig,side,contact)
        pole=forward*.7+fwd*.3+lat*(.12 if side=='L' else -.12)
        guess=target.copy()
        for _ in range(4):
            correction=target-pose.pos(foot)
            if correction.length<.000016:break
            guess+=correction
            hk._ik2(pose,leg['upper'],leg['upper_tw'],leg['lower'],
                    leg['a0'],leg['b0'],leg['c0'],guess,pole,(0.,-1.,0.))
            pose.orient(foot,rot@rig.rest3[foot])

def bake(arm):
    """Fit wrist pivots too. The roll of the forearm works around an off-centre
    radius, so refine the IK after twisting, then write ordinary FK keys.
    """
    rig,G=hk._rig(arm),hk._goals(arm)
    inv=arm.matrix_world.inverted()
    G['lastq']={}
    current=B.bpy.context.scene.frame_current
    with hk._Quiet():
        for f,g in B.frames():
            pose,shp,info=hk._solve(arm,rig,G,f,24)
            # The eyelids stop tracking the irises as they meet.
            for k in shp:
                if k.startswith('eyeLook'):
                    shp[k]*=1.-shp.get('eyeBlinkLeft',0.)**2
            ground(pose,rig,G,f,inv)
            reach=1. if B.STATE=='A' else ease(g,596,613)
            if reach:
                for s in LR:
                    A=rig.arms[s]
                    wrist=A['hand']
                    # The goals sampled above are in world space
                    h=G['ch']['hand_'+s][f][1]
                    target=pose.pos(wrist).lerp(inv@h['at'],reach)
                    guide=inv@h['elbow']-pose.pos(A['upper'])
                    R=pose.delta(wrist)
                    guess=target.copy()
                    for i in range(4):
                        d=target-pose.pos(wrist)
                        if d.length<.00004 or d.length>.017:break
                        guess+=d
                        hk._arm_apply(pose,s,guess,R,guide)
            hk._write(arm,rig,G,pose,shp,f,shp)
            G['baked'][f]=info
    # Match interpolation on the rigid prop tracks across the shutter.
    B.linear(arm)
    B.bpy.context.scene.frame_set(current)
