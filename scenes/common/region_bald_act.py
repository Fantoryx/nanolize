"""Salvo's continuous performance. Angles on the roof are compass bearings.
All tracks are evaluated on the film clock, including frame handles.
"""
import base as B
from mathutils import Vector as V, Matrix, Quaternion
import bpy, math, humankit as hk
AT, E, H = B.at, B.ease, B.heading
WHO = 'M_BALD'
UP=V((0,0,1))
# Contact milestones on the common film clock. Values inside the fitting
# tables below are measured on consecutive frames of these motions.
EVENT={name:(a,b) for a,b,name in B.CONTACTS}
LOWER,LANDED=EVENT['M_CHECK M_BALD blue long edges']
RECEIVE,GREEN_OFF=EVENT['to M_BALD']
CHILD_TAKES,RELEASE=EVENT['to BOY']
CUP_ON=B.HOLD[WHO,'R'][0]
YIELD=B.HOLD[WHO,'L'][1]
def rx(d):return B.rot('X',d).to_3x3()
def ry(d):return B.rot('Y',d).to_3x3()
def rz(d):return B.rot('Z',d).to_3x3()
def mix(a,b,t): return a+(b-a)*t

# Each row is a landing. Keep the previous foot plant until lift, then roll
# through the toe, with heel contact a little ahead of landing.
C_STEPS={
 'L': [(120,130,-1.939,-.727,176),(191,208,-2.247,-.493,156)],
 'R': [(120,130,-2.307,-.862,214)]}
D_STEPS={
 'L':[(222,232,-5.394,-2.577,21),(282,302,-5.704,-2.359,26),
      (543,559,-5.322,-2.4,45),(584,599,-5.553,-2.657,-11),
      (614,628,-5.714,-2.73,-62),(666,680,-5.464,-2.76,-57)],
 'R':[(222,232,-5.106,-2.767,42),(305,323,-5.432,-2.493,47),
      (528,543,-5.18,-2.62,58),(600,614,-5.357,-2.519,-27),
      (651,665,-5.222,-2.533,-33)]}

def foot(g,s):
    steps=(C_STEPS if B.STATE=='C' else D_STEPS)[s]
    x,y,az=steps[0][2:]; heel=toe=h=0
    for a,b,u,v,ang in steps[1:]:
        if g<a: break
        if g>=b:
            x,y,az=u,v,ang
            continue
        t=(g-a)/(b-a)
        f=E(t,.25,.84)
        x,y,az=mix(x,u,f),mix(y,v,f),mix(az,ang,f)
        h=.050*E(t,.11,.48)*(1-E(t,.48,.97))
        heel=12*E(t,0,.20)*(1-E(t,.21,.62))
        toe=6*E(t,.53,.82)*(1-E(t,.86,1))
        break
    if B.STATE=='C' and s=='R':
        # After the rear shoe lands, swivel the front heel. The planted
        # ball of that shoe stays put, letting the knee track his hips.
        a=az-24.*E(g,208,218)
        turn=(H(az+4.45)-H(a+4.45))*.1402
        x+=turn.x;y+=turn.y;az=a
        heel=7.1*E(g,204,208)*(1-E(g,218,222))
    return dict(at=(x,y,h),dir=90-az,heel=heel,toe=toe)

# Shifts wrt mark, measured hip drop, hip hinge, spine, lateral curve,
# shoulder counterturn. Lean into the next station before a shoe is free.
LUNGE=[
 (137,.104,.035,-.014,0,-2,-3,10),(181,.088,.038,-.019,1,-2,-3,10),
 (188,.075,.019,-.023,0,1,-2,8),(195,.002,-.019,-.048,2,2,2,7),
 (201,-.043,.015,-.083,8,3,3,3),(207,-.039,.052,-.113,14,5,3,-2),
 (212,-.031,.047,-.159,20,6,1,-6),(218,-.032,.041,-.201,25,7,2,-7),
 (222,-.052,.049,-.216,28,7,2,-6),(224,-.053,.049,-.221,28,8,2,-6),
 (226,-.052,.049,-.213,28,7,1,-6),(236,-.039,.036,-.18,24,5,0,-4)]
SUPPER=[
 (237,.016,-.024,-.023,0,2,-1,-6),(252,-.005,-.013,-.031,2,3,-2,-8),
 (264,.041,.005,-.021,1,1,-2,-10),(274,.022,-.011,-.022,1,1,0,-7),
 (284,.081,-.045,-.037,2,3,1,-5),(303,-.065,-.012,-.024,0,0,0,-4),
 (310,-.078,.011,-.03,1,2,2,-4),(323,-.031,-.029,-.022,1,2,-2,-3),
 (395,.012,-.06,-.03,1,5,3,-9),(465,.016,-.042,-.013,1,2,1,-8),
 (517,-.034,-.084,-.044,2,5,1,-14),(530,-.069,-.105,-.052,3,4,2,-10),
 (542,-.014,-.061,-.029,1,2,-1,-6),(548,.086,-.079,-.032,0,2,-3,-7),
 (558,.037,-.015,-.024,1,2,1,-2),(566,.026,.009,-.036,3,3,2,1),
 (575,.036,.015,-.04,4,5,1,-2),(581,.043,.013,-.048,6,5,-1,-5),
 (585,.032,.002,-.052,5,5,-2,-6),(589,.049,-.042,-.054,4,4,-3,-3),
 (593,.066,-.078,-.04,2,2,-3,1),(596,.044,-.082,-.034,2,2,-2,2),(601,-.021,-.082,-.048,4,2,-2,3),
 (605,-.021,-.085,-.056,3,3,1,0),(610,-.022,-.096,-.037,2,2,3,-4),
 (616,.045,-.099,-.036,1,1,1,-7),(621,.086,-.094,-.029,2,3,-2,-10),
 (627,.089,-.074,-.037,6,4,0,-10),(635,.052,-.085,-.064,12,6,1,-8),
 (641,.042,-.085,-.081,16,6,1,-8),(647,.034,-.088,-.086,18,6,0,-8),
 (652,.027,-.101,-.076,16,6,1,-6),(659,-.042,-.095,-.053,8,3,2,-5),
 (666,.04,-.052,-.035,3,2,1,-7),(672,.09,-.011,-.032,1,2,-1,-7),
 (681,.014,-.023,-.023,1,2,-1,-6),(701,-.024,-.021,-.032,3,3,2,-9),
 (721,.004,-.03,-.018,0,2,1,-11)]
# Blinks are separate from the pre-smile cheek contraction
FACE_C=[(137,.04,.15,.51,.05,.08),(184,0,.22,.62,.0,.12),
 (197,0,.27,.7,0,.04),(214,0,.39,.84,0,.02),(223,0,.42,.76,0,.02),
 (229,.04,.22,.24,.18,.14),(236,.21,.18,.05,.26,.18)]
FACE_D=[(236,.41,.16,.02,.05,.02),(257,.23,.21,.05,.21,.04),(269,.58,.26,0,.27,.1),
 (283,.41,.26,0,.19,.03),(322,.53,.25,.0,.22,.02),(430,.19,.19,.23,0,.02),
 (506,.41,.21,0,.07,.05),(518,.17,.13,.13,.2,.11),(527,0,.02,.21,.47,.19),
 (538,.28,.22,.05,.25,.11),(552,.24,.29,.28,.05,.1),(563,.07,.19,.65,0,.03),
 (581,.02,.13,.8,0,0),(586,.09,.23,.41,.06,.02),(593,.25,.21,.18,.22,.06),
 (602,.27,.16,.13,.13,.04),(608,.3,.44,.05,.16,.03),(613,.56,.36,0,.23,.085),(617,.85,.29,0,.21,.12),
 (626,.94,.28,0,.13,.12),(632,.82,.24,.06,.085,.071),
 (637,.88,.26,.04,.119,.075),(641,.84,.28,.02,.123,.06),(645,.74,.29,.04,.09,.041),
 (657,.74,.33,0,.11,.05),(670,.52,.26,.02,.1,.02),(690,.35,.16,.18,.19,.03),
 (708,.56,.28,.06,.21,.03),(721,.86,.37,.02,.19,.15)]
def face(g):
    smile,squint,focus,up,jaw=AT(FACE_C if B.STATE=='C' else FACE_D,g)
    blink=max([E(g,b-2,b)*(1-E(g,b+.5,b+3.5)) for b in [181,226,248,306,365,434,503,556,598,657,694]])
    # Keep the sliver of iris between the downcast lids readable.
    study=.158*E(g,554,566)*(1.-E(g,581,592))
    return dict(smile_teeth=1.04*smile,squint=.63*squint,focus=focus,brow_down=.12*focus,
                brow_up=up+.165*smile,jawOpen=jaw+.091*smile,blink=blink,mouthSmileLeft=.082*smile,
                mouthUpperUpRight=.33*smile, mouthUpperUpLeft=.21*smile,
                browInnerUp=.27*smile+.06*up, noseSneerRight=.10*smile,
                mouthDimpleRight=.26*smile,mouthDimpleLeft=.16*smile,
                cheekSquintRight=.35*squint,cheekSquintLeft=.29*squint, mouthStretchRight=.16*smile,
                mouthStretchLeft=.11*smile,eyeWideLeft=(.18+.22*focus+.11*smile+study)*(1-blink),eyeWideRight=(.19+.17*focus+.12*smile+.89*study)*(1-blink),browOuterUpRight=.083*up)

def gaze(g,p,az,bow,lean,side,tw):
    gg=max(137,min(236,g)) if B.STATE=='C' else max(237,g)
    head,pitch=B.gaze(WHO,gg)
    # Aim the eyes ahead of the head by a few frames, fixate the rim, then boy.
    ha,pe=B.gaze(WHO,min(236,gg+3) if B.STATE=='C' else gg+3)
    eyepos=p+UP*1.6+H(az)*.085
    look=eyepos+2*(H(ha)+UP*math.tan(math.radians(pe)))
    if B.STATE=='C':
        look=look.lerp(B.door_grip(WHO,'L',g),.8*E(g,LOWER,192)*(1-E(g,217,224)))
        roll=AT([(137,-4),(186,-6),(193,-3),(219,3),(228,0),(236,-3)],g)[0]
    else:
        # Through the turn he first tracks the receiving position then
        # finds the boy's face. Lead the shoulders without excessive eye yaw.
        da,dp=AT([(553,0,0),(568,0,-2),(579,-3,-5),(584,0,-2),(592,-1,0),
            (596,-5,0),(601,-18,-1),(605,-29,-2),(609,-33,-3),(614,-26,-6),
            (621,-15,-7),(625,-8,-6),(630,10,-10),(635,12,-9),(643,9,-7),
            (650,-1,-4),(655,-6,-7),(674,-6,-4),(719,-5,-6)],g)
        study=E(g,552,567)*(1-E(g,580,590))
        head+=da+study*5.5;pitch+=dp+study*1.7
        fruit=B.pt(B.board(g),(0,0,.045))
        look=look.lerp(fruit,E(g,551,562)*(1-E(g,580,587)))
        xb,yb,ab,zb=B.mark('BOY',gg)
        child=V((xb+.049,yb+.048,zb+.011))
        # One short saccade during the blink, then hold the child in view.
        aim=AT([(590,52,0),(595,12,-5),(600,-33,-10),(603,-65,-14),(610,-86,-17)],g)
        to_turn=eyepos+(H(aim[0])+UP*math.tan(math.radians(aim[1])))*1.3
        look=look.lerp(to_turn,E(g,590,596)).lerp(child,E(g,601,608))
        near_hand=B.board_grip('BOY','R',g)
        look=look.lerp(near_hand.lerp(fruit,.42),E(g,623,CHILD_TAKES-6)*(1-E(g,YIELD,652)))
        roll,nod=AT([(237,2,0),(265,-2,0),(323,3,-2),(483,0,1),(523,-3,2),(558,-4,2),(579,2,-1),
          (586,1,1),(591,-2,-6),(596,-3,1),(606,2,-2),(616,4,0),(637,3,-3),(648,2,-1),(658,5,1),(681,-2,0),(721,2,1)],g)
        toast=E(g,247,265)*(1-E(g,276,309))
        head+=9*toast
        look=look.lerp(B.pitcher_grip('R',g),.54*E(g,243,259)*(1-E(g,271,292))) if g<293 else look
        pitch+=nod+toast*1.5
        roll+=study*3.2
    return dict(look=tuple(look),look_head=0,head=(az-tw-head,pitch+bow+lean,roll-side*.7))

# Hand frame X into rim, Y toward thumb, Z up, coordinates in mm.
# Bones are angled at rest. Negative metacarpal corrections straighten them.
OFFER=(-104.45, 34.73, 20.39, -6.1, -31.34, 8.07, 4.24, 41.72, -6.14, -2.72, -2.0, -5.73, 20.94, 5.97, -9.69, -0.34, 19.0, 5.82, 6.61, 8.8, 5.71, 3.86, 13.59, -6.23, 15.99, 11.43, 10.32)
RIM=(-99.22, -31.26, 31.87, 18.64, -36.01, 16.62, 2.37, 45.38, -6.04, -2.34, -3.92, -11.17, 23.73, 8.93, -5.38, -2.63, 25.24, 8.05, 7.99, 2.6, 22.0, 7.47, 11.53, 0.63, 14.79, 5.58, 12.48)
EDGE=(-106.86, 46.67, 24.57, -18.07, -33.46, -3.56, 11.91, 29.74, -5.1, 3.7, 2.42, -6.25, 24.71, 7.11, -6.81, -0.98, 19.48, 6.74, 8.83, -0.15, 14.35, 5.69, 15.01, -8.03, 6.91, 6.23, 11.07)
EDGEUP=(-100.23, -44.18, 35.64, 25.78, -37.99, 14.43, 7.18, 43.03, -0.64, 0.32, -0.1, -10.52, 23.62, 10.74, -7.96, 0.46, 20.67, 6.63, 4.71, 1.91, 20.4, 7.06, 11.85, -2.89, 13.46, 5.27, 13.06)
CARRY_1=(-101.89, -9.58, 29.25, 10.27, -35.81, 14.07, 3.83, 43.34, -6.07, -2.17, -5.46, -9.3, 25.75, 9.3, -6.17, -1.08, 25.04, 8.09, 7.92, 5.81, 17.96, 6.62, 11.91, -0.32, 16.31, 7.95, 11.98)
CARRY_2=(-103.54, 12.54, 25.71, 1.53, -34.44, 11.26, 4.49, 42.12, -6.08, -2.27, -5.15, -7.55, 25.43, 8.63, -8.09, -0.12, 23.14, 7.46, 6.72, 8.09, 12.45, 5.44, 12.28, -2.49, 16.59, 9.76, 11.44)
CUP=(-105.,0,-25.88,-1.89,-2.3,-8.26, -18.06,-11.79,6.31,3.79,6.35,-6.86,5.34,2.84,-8.61,-11.16,7.79,2.95,2.64,-11.69,7.56,4.44,8.41,-16.18,5.66,3.04,9.76)
HALF_CUP=(-138.5, -6.54, -16.73, 2.1, -4.18, -1.84, -20.03, -7.83, 6.28, 5.3, 6.82, -12.19, 6.76, 6.16, -18.36, -13.0, 6.4, 3.01, -1.67, -13.22, 8.49, 5.57, 4.56, -13.53, 6.26, 3.02, 17.73)
# Shorter right thumb reach to leave room for the near cheek.
# These angles are fitted on the *turned* underside. A six degree roll
# lets the middle finger carry the deeper surface and leaves the index
# almost straight. The little fingers stop on the rounded outer cove.
GIVE=(-105.673, -37.269, 35.722, 20.294, -37.878, 21.631,
      .47,40.83,7.99,9.86,-15.67, -4.34,10.3,4.58,-1.55,
      -10.06,44.74,10.66,1.58, -3.20,39.46,11.12,2.25, 6.14,27.7,10.34,7.52)
BRACE=(3.71,41.72,-2.14,1.28,-15., -5.32,20.94,5.97,-9.69,
       .03,19.,5.82,6.61, 9.12,5.71,3.86,13.59, -4.12,20.99,14.43,12.32)
def angles(a):
    return dict(zip(('thumb','index','middle','ring','pinky'),[a[6:11],a[11:15],a[15:19],a[19:23],a[23:27]]))
def bend(a,b,t):
    return {k:tuple(mix(x,y,t) for x,y in zip(a[k],b[k])) for k in a}
def hand(p,x,z,fingers):
    x=x.normalized();y=z.cross(x).normalized()
    return (p,Matrix([x,y,x.cross(y)]).transposed().to_quaternion(),fingers)
def blend(a,b,t):
    return (a[0].lerp(b[0],t),a[1].slerp(b[1],t),bend(a[2],b[2],t))
def fit(origin,x,z,s,shape):
    sign=1 if s=='L' else -1
    M=Matrix((x,z.cross(x),z)).transposed()
    wrist=origin+M@V((shape[0],shape[1]*sign,shape[2]))*.001
    Q=M@rz(sign*shape[3])@ry(-shape[4])@rx(sign*shape[5])
    return wrist,Q.to_quaternion(),angles(shape)
TILT=(-102.54, -75.94, -5.61, 39.06, -12.38, 35.7, 1.79, 49.54, -5.07, -3.34, 4.22, -37.28, 2.56, 16.53, -16.52, -18.44, 17.16, 5.83, 1.77, -4.52, 12.46, 6.82, 11.24, 0.98, 15.59, 5.77, 21.49)
HIGH=(-88.56, -102.85, -8.7, 52.56, -9.65, 35.64, 0.47, 47.38, -5.18, 4.72, 11.16, -28.66, -4.35, 6.75, -12.81, -17.58, 14.05, 7.01, -4.08, -6.06, 11.85, 6.11, 7.78, -2.03, 13.31, 5.31, 22.01)
LEVEL=(-124.42, 15.32, -0.61, -1.28, -15.97, 16.22, -2.8, 36.79, -5.07, -7.19, -6.12, -38.48, 33.13, 9.77, -15.48, -15.81, 13.14, 5.7, 3.13, -7.21, 6.83, 4.46, 11.77, -7.02, 4.37, 2.81, 12.36)
ROLL0=(-112.34, -56.44, -0.97, 30.62, -15.6, 33.51, 0.59, 48.64, -7.29, -4.34, -0.24, -41.07, 15.44, 19.69, -12.69, -18.07, 18.34, 6.68, 6.1, -4.64, 13.38, 7.27, 14.72, 2.0, 14.54, 5.55, 22.0)
ROLL1=(-114.06, -31.43, -6.32, 18.94, -15.1, 27.06, 2.42, 44.55, -7.2, -4.99, -5.23, -39.33, 30.04, 18.83, -14.23, -12.68, 14.54, 6.21, 4.02, -2.91, 12.21, 6.88, 12.9, 2.46, 13.04, 5.28, 18.43)
ROLL2=(-121.18, -7.1, -2.5, 8.52, -15.66, 22.18, -1.61, 41.53, -7.04, -5.93, -4.19, -39.51, 33.95, 15.59, -17.99, -15.1, 16.51, 6.82, 0.64, -4.85, 9.72, 5.85, 10.28, -2.3, 8.45, 3.88, 14.68)
PRESS=(-56,0,45.88,1.89,2.3,171.74, -18.06,-11.79,6.31,3.79,6.35,-6.86,5.34,2.84,-8.61,-11.16,7.79,2.95,2.64,-11.69,7.56,4.44,8.41,-16.18,5.66,3.04,9.76)
def door_hand(g,s):
    a=B.door_grip(WHO,s,g)+V((0,.003,0))
    z=B.axis(B.door(g),(0,0,1)); x=V((0,-1,0))
    h=fit(a,x,z,s,EDGE if s=='L' else TILT)
    if s=='R':
        v=E(g,187,201)
        h=fit(a,x,z,s,AT([(0,*TILT),(.25,*ROLL0),(.5,*ROLL1),(.75,*ROLL2),(1,*LEVEL)],v))
    # Right finds the upper surface first. Left still controls the long
    # edge from below. Prop the fingers against the rail as the wrist rolls.
    # Accelerate for three frames, then keep a steadier roll across
    # the stile. Let go only after its weight is on the other hand.
    a0,a1=(209,LANDED-3) if s=='L' else (195,210)
    t=(g-a0)/(a1-a0)
    u=AT([(-.1,0),(0,0),(.2,.152),(.8,.848),(1,1),(1.1,1)],t)[0]
    j=blend(h,fit(a,x,z,s,PRESS),u)
    dx,dz=AT([(0,0,0),(.135,-.042,-.001),(.35,-.061,.015),
            (.56,-.050,.045),(.78,-.043,.045),(1,0,0)],u)
    # Peel digits from the underside and roll around the arris.
    # Offsets are mm measured along the two normals of the door.
    if s=='L':
        peel=AT([(209,0,0),(210,-3,-1),(211,-7,-5.8),(212,-10,-.35),
            (213,0,1),(214,7.5,6),(215,7.1,5.65),(216,1.25,3),
            (217,-1.2,20.15),(218,-2,17.72),(219,-1,8),(220,0,3.3),(221,0,1),(222,0,0)],g)
    else:
        peel=AT([(195,0,0),(196,-5,-4.1),(197,-17,-11.3),(198,-19,-9),
            (199,-8.1,-3),(200,4,3),(201,11.7,-1.1),(202,11,-6.1),
            (203,10,-.3),(204,0,10.4),(205,-3,9.3),(206,-2,5.67),
            (207,-1,.1),(208,0,-.6),(209,0,0)],g)
    # The supporting contact moves from middle to ring to little finger.
    # Resolve short crossings of the edge within the camera shutter too.
    toe=[(211.5,-3.2,0),(216.5,4.75,0),(217.5,0,1.5)] if s=='L' else [
        (197.5,-2.2,0),(202.5,4.82,0),(205.5,1.45,-1.4)]
    tx,tz=next(((a,b) for d,a,b in toe if g==d),(0,0))
    dx+=(peel[0]+tx)*.001;dz+=(peel[1]+tz)*.001
    if s=='R':
        dx-=.00075*E(g,188,192)*(1-E(g,193,195))
        dz-=.00062*E(g,190,192)*(1-E(g,193,194))
        j=j[0],j[1],pads(j[2],thumb=.66*E(g,190,192)*(1-E(g,193,194)),index=-2.6*E(g,191,192)*(1-E(g,193,194)))
    else:dx-=.00042*(1-E(g,209,210))
    relax={k:(20,32,12,v[3]) if k!='thumb' else (-5,17,5,1,6) for k,v in j[2].items()}
    return j[0]+x*dx+z*dz,j[1],bend(j[2],relax,math.sin(math.pi*u)**1.6)
def pads(fingers,thumb=0,index=0,middle=0,ring=0,pinky=0):
    """Small flexion adjustments in degrees at the base of each digit."""
    return {k:(a[0]+v,*a[1:]) for (k,a),v in zip(fingers.items(),(thumb,index,middle,ring,pinky))}
def rim_hand(g,s):
    out=B.board_out(WHO,s,g); up=B.board_up(g)
    pos=B.rim(g,B.HOLD[WHO,s][2],z=0)
    h=fit(pos,-out,up,s,GIVE)
    if s=='L':
        # Roll the wrist around the planted pads. As load moves from
        # index to little finger the tendons uncoil, then tighten again.
        u=E(g,598,617)
        hold=AT([(0,*RIM),(.33,*CARRY_1),(.67,*CARRY_2),(1,*OFFER)],u)
        h=fit(pos,-out,up,s,hold)
        reach=1-E(g,560,RECEIVE);release=E(g,YIELD,655)
        inner=1.24+3.36*u**4+1.69*E(g,601,608)*(1.-E(g,610,617))
        ad=pads(h[2],thumb=.15*u**4,pinky=inner)
        ad=bend(ad,angles(OFFER[:6]+BRACE),E(g,617,625))
        lift=AT([(561,0),(565,5.8),(567,4.6),(568,1.72),(569,0),
                 (645,0),(646,2.31),(647,4.),(650,0)],g)[0]
    else:
        ad=h[2];reach=0;release=E(g,RELEASE,659)
        lift=AT([(622,0),(626,4),(628,4.8),(629,3),(630,0),
                 (649,0),(650,2.44),(651,4.),(654,0)],g)[0]
    # When the child takes the load the proximal and middle phalanges
    # counter-rotate. The wrist does not skate around the rim. Pressure
    # goes from the farther hand first, then from the thumb near camera.
    if g>632:
        yield_at=YIELD if s=='L' else RELEASE
        t=E(g,635.3 if s=='L' else 637.4,yield_at-1.)
        a=.58*E(g,633.,636.)-t
        ad=ad.copy()
        for nm,load,ratio in [('index',1.55,.55),('middle',2.25,.49),('ring',1.22,.54)]:
            mp,pip,dip,spread=ad[nm]
            ad[nm]=(mp-ratio*load*a,pip+load*a,dip,spread)
        lift+=.31*t+.7*E(g,yield_at-1.5,yield_at+.8)
    d=max(reach,release)
    opened={**ad,'thumb':(19,14,17,2,7),'index':(-12,0,2,-2),'middle':(-13,4,3,5),'ring':(-11,6,2,7),'pinky':(-10,6,3,9)}
    shape=pads(bend(ad,opened,E(d,0,.78)),thumb=lift)
    return h[0]+out*(reach*.11+release*.13)-up*(d*.051),h[1],shape
def pedestal(g):
    up=B.board_up(g)
    a=AT([(553,40),(580,47),(591,34),(599,21),(605,-6),(614,-48),(621,-57),(630,-72)],g)[0]
    x=H(a); x=(x-up*up.dot(x)).normalized()
    # First take only our half of the foot before centring the palm.
    p=B.board_grip(WHO,'R',min(g,617))
    if g>617:p=B.pt(B.board(g),(0,0,-B.DECK_H))
    h=fit(p,x,up,'R',CUP)
    ext=AT([(562,.036),(579,.044),(584,.043),(587,.031),(595,0),(603,.004),(614,.037),(619,.04),(629,0.)],g)[0]
    u=E(g,617,630)
    dest=rim_hand(g,'R')
    handoff=blend(h,dest,u)
    off=B.board_out(WHO,'R',g)
    lift=1-E(g,570,CUP_ON)
    dx,dz=AT([(617,0,0),(620,.025,-.011),(622,.052,-.020),(624,.065,-.010),
                (625,.060,-.004),(627,.044,-.002),(628,.034,-.003),(629,.014,-.003),(630,0,0)],g)
    # His fingers trail across the pedestal, thumb clears the stepped
    # moulding, then glide under the disc before the thumb comes to rest.
    across,raise_mm=AT([(617,0,0),(618,0,2.9),(619,0,4.3),(620,0,4.5),
        (621,0,5.5),(622,0,5),(623,0,11),(624,-3,19),(625,-4,17.5),
        (626,-2,11.6),(627,0,7.53),(628,0,5.5),(629,0,3.6),(630,0,0)],g)
    dx+=across*.001;dz+=raise_mm*.001
    # Opposite hands under the foot. Keep our knuckles and fingertips
    # on the western half. Only centre the palm after Green withdraws.
    ready=fit(p,x,up,'R',HALF_CUP)
    k=E(g,GREEN_OFF-4,GREEN_OFF+5)
    common=(handoff[0]-x*ext+off*dx+up*dz,handoff[1],handoff[2])
    w,q,shape=blend(ready,common,k)
    shape=pads(shape,thumb=-.93*E(g,587,589.5)*(1-E(g,589.5,591)))
    return w-(x*.145+UP*.098)*lift,q,shape
def empty_palm(g,L):
    # Pressure has gone. The thumb adducts first, the fingers follow in
    # order, starting with the little finger. Leave the index extended.
    u=E(g,651 if L else 656,664 if L else 669)
    idx=(-3,9,4,2) if L else (-5,7,4,3)
    spread=dict(index=idx,middle=(-2,11,6,1),ring=(1,16,8,1),
                pinky=(5,19,9,1),thumb=(8,4,9,6,4))
    folded=dict(index=(2,13,6,0),middle=(6,18,12,3),ring=(12,21,15,3),
                pinky=(21,28,18,6),thumb=(14,11,9,9,16))
    # Residual curl travels from the small finger back towards the index.
    offset=0 if L else 5
    turn=bend(spread,folded,u)
    for nm,lead in [('thumb',2.0),('index',-1.1),('ring',1.3),('pinky',2.7)]:
        turn[nm]=bend(spread,folded,E(g+lead,651+offset,664+offset))[nm]
    return turn

def rest(g,s,base,az):
    side=1 if s=='L' else -1
    amt=(E(g,510,530)*(1-E(g,560,575)))
    fold=E(g,252,268)*(1-E(g,276,305))
    L=s=='L'
    limb=H(az-90)*side;front=H(az)
    # His left hand starts towards the raised glasses, the other stays
    # loose down by the trouser pocket. Drift follows the weight shift.
    if L:
        lift=AT([(237,0),(251,.08),(268,.87),(273,1),(294,.42),(312,0)],g)[0]
        across=.261+.025*amt-.034*lift
        up=.959+.045*amt+.148*lift
        away=.133+.09*amt+.156*lift
    else:
        lift=0
        across=.243+.031*amt+.008*fold
        up=.923+.087*amt+.032*fold
        away=.089+.094*amt+.038*fold
    w=base+limb*across+front*away+UP*up
    finger=(front*(.26+.37*amt+.74*lift)-UP*(.92-.23*amt-.79*lift)-limb*(.02+.48*lift)).normalized()
    palm=-limb*.86+front*(.27+.28*amt)+UP*(.16+.75*amt+.75*lift)
    grasp=hk._finger_angles('relaxed')
    if L:grasp=bend(grasp,empty_palm(g,L),lift*.7)
    return hand(w,finger,palm,grasp)
def dinner_hand(g,s,base,az):
    loose=rest(g,s,base,az)
    L=s=='L'
    if g<537 or g>680:return loose
    if g<CUP_ON:
        h=rim_hand(max(564,g),s) if L else pedestal(max(570,g))
        return blend(loose,h,E(g,550,566) if L else E(g,559,575))
    if not L and g<630:return pedestal(g)
    k=min(647 if L else 650,g)
    h=rim_hand(k,s)
    if g>k:
        u=E(g,k,k+5)
        pull=V((.066,-.033 if L else .024,-.029))*u
        h=h[0]+pull,h[1],bend(h[2],empty_palm(g,L),u)
    if g>=(YIELD if L else RELEASE):
        # Give the fruit room. Keep the open palm turned up after letting go.
        t=E(g,YIELD if L else RELEASE,658 if L else 662)
        side=H(az-90)*(1 if L else -1)
        wrist=base+H(az)*(.234 if L else .298)+side*(.238 if L else .268)+UP*(.963 if L else .928)
        angle=H(az)-UP*(.39 if L else .25)-side*(.22 if L else .04)
        leave=hand(wrist,angle,UP-side*(.53 if L else -1.08),empty_palm(g,L))
        return blend(blend(h,leave,t),loose,E(g,655 if L else 661,671 if L else 680))
    return h

STEER=[(573,0,0,0),(586,.012,.005,-1),(595,0,.076,3),(602,.014,.061,5),
       (607,.064,.031,9),(613,.112,.008,11),(620,.156,-.043,13),
       (628,.136,-.151,12),(637,.127,-.142,9),(645,.089,-.11,6),
       (650,.057,-.061,2),(662,0,0,0)]
def goals(g):
    work=B.STATE=='C'
    g=min(g,236) if work else max(237,g)
    x,y,az,z=B.mark(WHO,g)
    dx,dy,drop,bow,lean,side,tw=AT(LUNGE if work else SUPPER,g)
    if work:
        dx2,dy2,turn=AT([(137,.128,.195,-9),(184,.145,.198,-10),(189,.101,.217,-9),
            (196,.095,.243,-6),(203,.082,.239,-4),(211,.049,.232,-3),(216,.026,.260,-2),
            (222,-.001,.183,-1),(236,.023,.137,0)],g)
        dx+=dx2+.042*E(g,210,223)*(1-1.22*E(g,225,235));dy+=dy2;az+=turn
        drop-=.014*E(g,210,223)*(1-.68*E(g,226,236))
    if not work:
        ox,oy,da=AT(STEER,g);dx+=ox;dy+=oy;az+=da
    p=V((x+dx,y+dy,0))
    breath=math.sin(.066*g+.6*math.sin(.04*g))
    lean+=.56*breath
    ref=anchor()
    v=rz(ref[2]-180)@(p-V((*ref[:2],0)))
    pose=dict(hips=(v.x,-v.y,drop+.0018*breath),turn=ref[2]-az,bow=bow,lean=lean,side=side,twist=tw,
              foot_L=foot(g,'L'),foot_R=foot(g,'R'),face=face(g),**gaze(g,p,az,bow,lean,side,tw))
    for s in 'LR':
        wrist,q,f=door_hand(g,s) if work else dinner_hand(g,s,p,az)
        limb=H(az-90)*(1 if s=='L' else -1)
        el=p+limb*.32-H(az)*.012+UP*(1.15+drop)
        if work:
            elx,ely,elz=AT([(165,.354,.016,1.335),(187,.359,.032,1.311),
               (200,.303,.008,1.081),(210,.33,-.10,.949),(224,.34,-.129,.865)],g)
            if s=='R':
                elx,ely,elz=AT([(171,.396,-.166,1.309),(191,.376,-.205,1.258),
                    (200,.359,-.13,1.302),(210,.259,.14,.991),(224,.30,-.134,.92)],g)
            el=p+V((elx*(1 if s=='L' else -1),ely,elz))
        pose['hand_'+s]=dict(at=tuple(wrist),part='wrist',fingers=tuple(q@V((1,0,0))),palm=tuple(q@UP),elbow=tuple(el))
        # The elbow moves around the shoulder-wrist line when the forearm
        # turns under the load. Ease it outward before rotating the palm.
        if work:
            swivel=AT([(177,8),(188,16),(197,43),(203,46),(207,25),(211,0),
                       (214,-14),(216,-28),(221,-15),(226,-16)],g)[0] if s=='L' else AT([
                       (174,-50),(182,-57),(190,-76),(195,-83),(200,-68),(207,-31),(212,-10),(219,2),(224,11)],g)[0]
        else:
            swivel=AT([(548,0),(565,31),(578,38),(594,45),(603,29),(613,13),(618,14),
                        (633,17),(644,12),(650,17),(658,10),(673,0)],g)[0] if s=="L" else AT([(559,0),(571,-22),(582,-35),(596,-29),(603,-18),(612,0)],g)[0]
        if work:
            swivel+=AT([(177,-45),(188,-43),(197,-41),(204,-36),(209,-11),(214,0)],g)[0] if s=='L' else AT([(183,0),(191,3),(198,14),(201,15),(206,0)],g)[0]
        pose['hand_'+s]['swivel']=swivel
        if s=='R':
            # twist in the kit is measured around the thumb itself
            a=list(f['thumb']);a[2]=-a[2]
            f=dict(f,thumb=a)
        pose['fingers_'+s]=f
    return pose
def anchor():
    return (-2.2,-.968,180) if B.STATE=='C' else (-5.3,-2.52,0)
def segment(pose,first,second,d0,d,rotation,amount):
    """Share the twist between the two skinning bones. Re-aim after
    splitting so the small kink in the rest chain cannot move its end."""
    r=pose.rig
    axis=d0.normalized()
    swing=axis.rotation_difference(d.normalized())
    twist=(swing.inverted()@rotation.to_quaternion())
    theta=2*math.atan2(V((twist.x,twist.y,twist.z)).dot(axis),twist.w)
    theta=(theta+math.pi)%(2*math.pi)-math.pi
    r1=(swing@Quaternion(axis,theta*amount)).to_matrix()
    a=r.head[second]-r.head[first]
    at=r1@a+rotation@(d0-a)
    fix=at.rotation_difference(d).to_matrix()
    pose.orient(first,fix@r1@r.rest3[first])
    pose.orient(second,fix@rotation@r.rest3[second])
    return theta

# The ulna stays with the elbow while the radius turns with the hand.
# Five overlapping sections carry the skin between these two extremes.
# Rotating a whole forearm on the wrist collapses the elbow in these grips.
TWIST_STATIONS=(.0,.18,.43,.70,1.)
def station(s,i):
    return 'BALD_radius%02d.%s'%(i,s)
def twist_bones(arm):
    b=arm.data.edit_bones
    for s in 'LR':
        e=b['lowerarm01.'+s].head.copy()
        w=b['wrist.'+s].head.copy()
        for i,d in enumerate(TWIST_STATIONS):
            a=b.new(station(s,i));a.head=e;a.tail=e+(w-e)*(.08+.1*i)
            a.parent=b['upperarm02.'+s];a.use_deform=True
def twist_skin(arm):
    import numpy as np
    body=hk.parts(arm)['body']
    co=hk._np_co(body.data)
    b=arm.data.bones
    for s in 'LR':
        names=['lowerarm01.'+s,'lowerarm02.'+s]
        weight=sum(hk._vgroups(body,names).values())
        ix=np.where(weight>.00001)[0]
        u=[body.vertex_groups.new(name=station(s,i)) for i in range(len(TWIST_STATIONS))]
        A=b[names[0]].head_local;d=b['wrist.'+s].head_local-A
        dist=(co[ix]-np.array(A))@np.array(d.normalized())
        sample=np.interp(dist,[.0,.053,.109,.166,.229],range(len(u)))
        for v,t in zip(ix,sample):
            i=min(int(t),len(u)-2)
            u[i].add([int(v)],(1+i-t)*weight[v],'REPLACE')
            u[i+1].add([int(v)],(t-i)*weight[v],'REPLACE')
        for q in names:body.vertex_groups[q].remove(ix.tolist())

def distribute(pose,s,fore,base,align):
    axis=fore.normalized()
    a=(base.transposed()@align).to_quaternion()
    theta=math.degrees(2*math.atan2(V((a.x,a.y,a.z)).dot(axis),a.w))
    theta=(theta+180)%360-180
    if B.STATE=='C':
        if s=='L' and theta>101:theta-=360
        if s=='R' and theta<-135:theta+=360
    for i,amount in enumerate(TWIST_STATIONS):
        n=station(s,i)
        rot=base@Quaternion(axis,math.radians(theta*amount)).to_matrix()
        pose.orient(n,rot@pose.rig.rest3[n])

def key_radius(arm,f,pose,last):
    for s in 'LR':
        for i in range(len(TWIST_STATIONS)):
            n=station(s,i)
            q=pose.q[n].copy()
            if n in last and q.dot(last[n])<0:q.negate()
            last[n]=q
            bone=arm.pose.bones[n]
            bone.rotation_quaternion=q
            bone.keyframe_insert('rotation_quaternion',frame=f)

def forearm(pose,a,fore,c,align):
    # Divide pronation around the long axis, retaining the small rest bend.
    # The tilted north rail takes the near hand just past the -180 seam.
    axis=fore.normalized()
    swing=axis.rotation_difference(c.normalized())
    twist=swing.inverted()@align.to_quaternion()
    theta=math.degrees(2*math.atan2(V((twist.x,twist.y,twist.z)).dot(axis),twist.w))
    theta=(theta+180)%360-180
    if B.STATE=='C' and a['hand'].endswith('.L'):
        if theta>90:theta-=360
    first=(swing@Quaternion(axis,math.radians(.48*theta))).to_matrix()
    r=pose.rig
    link=r.head[a['lower_tw']]-r.head[a['lower']]
    v=first@link+align@(fore-link)
    fix=v.rotation_difference(c).to_matrix()
    pose.orient(a['lower'],fix@first@r.rest3[a['lower']])
    pose.orient(a['lower_tw'],fix@align@r.rest3[a['lower_tw']])

def arm_ik(pose,s,goal,inv):
    """FK in the cropped hand closeup. Solve in the plane of the elbow,
    distribute forearm pronation, end with the contact frame unchanged."""
    r=pose.rig; a=r.arms[s]; h=r.hand[s]
    up=inv.to_3x3()@V(goal['palm'])
    fingers=inv.to_3x3()@V(goal['fingers'])
    R=hk._frame(fingers,up)@hk._frame(h['f0'],h['pn0']).transposed()
    A=pose.pos(a['upper'])
    W=inv@V(goal['at'])
    normal=inv@V(goal['elbow'])-A
    hum=a['b0']-a['a0'];fore=a['c0']-a['b0']
    d=W-A; u=d.normalized();length=min(d.length,(fore.length+hum.length)*.9995)
    mid=(length**2+hum.length_squared-fore.length_squared)/(2*length)
    lat=(normal-u*normal.dot(u)).normalized()
    lat=Quaternion(u,math.radians(goal.get("swivel",0)))@lat
    b=u*mid+lat*math.sqrt(max(0,hum.length_squared-mid*mid))
    c=length*u-b
    z=u.cross(lat)
    z0=(hum+fore).cross(hum)
    R1=hk._frame(b,z)@hk._frame(hum,z0).transposed()
    R2=hk._frame(c,z)@hk._frame(fore,z0).transposed()
    segment(pose,a['upper'],a['upper_tw'],hum,b,R1,.56)
    align=(R@fore).rotation_difference(c).to_matrix()@R
    forearm(pose,a,fore,c,align)
    distribute(pose,s,fore,R2,align)
    pose.orient(a['hand'],R@r.rest3[a['hand']])

def animate(arm):
    x,y,az=anchor()
    hk.place(arm,(x,y),facing=90-az)
    r=hk._rig(arm); G=hk._goals(arm); G['lastq']={}
    twist_skin(arm)
    inv=arm.matrix_world.inverted()
    schedule=list(B.frames())
    if B.STATE=='C':
        schedule=sorted(schedule+[(f+.5,g+.5) for f,g in schedule if 187<=g<226])
    else:
        # A second key per frame at the moving handoffs prevents the
        # compound shoulder and wrist rotations lifting pads off target
        # between integer frames.
        schedule=sorted(schedule+[(f+.5,g+.5) for f,g in schedule if 554<=g<657])
    for f,g in schedule:
        goal=goals(g)
        hk.key(arm,f,**goal)
        pose,shp,info=hk._solve(arm,r,G,f,B.FPS)
        for s in 'LR':
            arm_ik(pose,s,goal['hand_'+s],inv)
        if not f: units=set(shp)|{'eyeLook%s%s'%(d,s) for d in ('Up','Down','In','Out') for s in ('Left','Right')}
        hk._write(arm,r,G,pose,shp,f,units)
        key_radius(arm,f,pose,G['lastq'])
        G['baked'][f]=info
    # Prevent overshoot between the two shutter samples during
    # the change from contact to the quicker release motion.
    a=arm.animation_data.action
    for fc in a.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
