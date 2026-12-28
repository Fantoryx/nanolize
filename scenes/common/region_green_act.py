"""Baked performance. Positions in metres, time in global frames. Positive bearings go east."""
import math
from math import degrees, radians, sin, cos, pi
from mathutils import Matrix, Vector as V, Quaternion as Q
import base as B
from region_green_person import WHO, hk

E = B.ease
A = B.at
Z = V((0,0,1))
X = V((1,0,0))
Y = V((0,1,0))
SIT = B.mark("W_GREEN",237)[:2]
def shot(g):
    return g<150

def weight(g):
    x,y,d,z = B.mark(WHO,g)
    if shot(g):
        # knees unlock before the root plug descends
        u,v,h,bow,lean,side = A([
            (83,-.009,-.065,-.10,28,10,-3),(95,-.01,-.06,-.105,33,9,-2),
            (100,.008,-.055,-.118,34,10,1),(108,.016,-.033,-.148,39,10,2),
            (116,.013,-.03,-.175,43,11,3),(122,.006,-.026,-.194,44,10,1),
            (124,.004,-.029,-.188,43,9,0),(126,.003,-.023,-.191,44,9,-1),
            (131,-.009,-.02,-.186,42,7,-3),(137,-.02,-.021,-.163,40,8,-3)],g)
        return dict(hips=(u,v,h-.017*E(g,116,122)-.032*E(g,127,135)),turn=-1,bow=bow,lean=lean,side=side,twist=23-d)
    # lead the reach across the table with a shift of the pelvis and the ribs
    dx,dy,h,bow,lean,side,pelvis = A([
        (235,.006,-.015,-.316,3,6,4,-23),(249,.003,-.017,-.312,2,4,3,-23),
        (263,-.002,-.01,-.315,1,3,2,-24),(276,.002,-.01,-.318,1,5,1,-24),
        (310,.011,-.015,-.316,4,6,0,-24),(352,0,-.012,-.318,2,4,2,-25),
        (410,0,-.014,-.316,2,5,3,-24),(440,.003,-.012,-.316,2,6,4,-23),
        (466,.005,-.006,-.315,6,8,1,-20),(478,-.005,.003,-.316,15,10,-2,-15),
        (486,-.006,.015,-.312,21,11,0,-4),(492,-.012,.013,-.31,14,10,2,2),
        (498,-.023,.012,-.301,16,12,4,6),(503,-.025,.018,-.264,13,10,4,8),
        (508,-.026,.017,-.181,9,7,3,11),(514,-.015,-.009,-.064,5,5,2,14),
        (517,-.014,-.023,-.049,4,3,2,13),(520,-.014,-.034,-.061,5,5,1,12),
        (526,-.018,-.044,-.103,9,6,-1,11),(529,-.021,-.043,-.107,9,6,0,10),
        (534,-.019,-.049,-.087,7,6,0,7),(539,-.02,-.059,-.067,5,6,2,5),
        (544,-.016,-.052,-.043,4,3,2,-2),(550,.004,-.035,-.024,0,2,3,-10),
        (555,.007,-.024,-.034,2,3,4,-20),(562,.006,-.023,-.022,4,3,2,-34),
        (571,-.008,-.025,-.016,5,4,0,-38),(580,-.01,-.028,-.027,7,4,-1,-39),
        (589,-.022,-.015,-.032,8,4,-1,-39),(594,-.011,-.008,-.029,5,4,1,-38),
        (603,.006,-.014,-.016,1,3,3,-34),(628,.005,-.012,-.021,3,4,2,-36),
        (669,.005,-.008,-.03,6,5,0,-35),(701,.008,-.007,-.02,4,4,1,-36),
        (721,.006,-.015,-.02,2,2,1,-35)],g)
    # Clear the table and the forearm as the rim travels across her blouse.
    back=.24*(E(g,512,534)-E(g,550,562))+.76*(E(g,542,548)-E(g,550,562))
    dy-=.086*back
    brace=E(g,514,526)-E(g,541,552)
    turn=E(g,552,560)-E(g,576,587)
    dy-=.014*brace+.031*turn
    dx+=.017*turn
    side+=1.3*brace
    bow-=.38*brace+1.5*turn
    dy+=.036*(E(g,484,488)-E(g,491,495))
    bow+=3.4*(E(g,485,490)-E(g,491,496))
    dx-=.038*(E(g,512,535)-E(g,540,551))
    bow-=3*back
    # Recoil from the board and give the right elbow room as it crosses.
    recoil=E(g,531,540)-E(g,543,554)
    bow-=.12*recoil
    dy-=.001*recoil+.014*(E(g,575,586)-E(g,604,616))
    dx+=.021*(E(g,573,586)-E(g,604,616))
    return dict(hips=(SIT[0]-x-dx,y-SIT[1]+dy,h),turn=-pelvis,bow=bow,lean=lean,
                side=side,twist=pelvis-d)

def ankle(g,s):
    if shot(g):
        x,y,_,_=B.mark(WHO,g)
        k=1 if s=='R' else -1
        pt=V((x+(.164 if k>0 else -.148),y-(.148 if k>0 else .2),0))
        return dict(at=pt,dir=90-(31 if s=='R' else -11),knee=(x+(.212 if k>0 else -.165),-4.03,.40))
    # The left shoe lands before the right heel comes up. Two frames of
    # double support while the tray crosses the chest.
    if s=='L':
        rows=[(470,-4.007,-2.477,0,-16,0),(538,-4.007,-2.477,0,-16,0),
              (539,-4.007,-2.477,.002,-16,4),(541,-4.013,-2.476,.021,-19,9),(546,-4.232,-2.467,.051,-43,4),
              (550,-4.366,-2.492,.024,-63,0),(552,-4.392,-2.495,.007,-68,0),(553,-4.392,-2.495,0,-68,0)]
    else:
        rows=[(481,-3.714,-2.433,0,3,0),(554,-3.714,-2.433,0,3,0),
              (555,-3.714,-2.433,.004,3,8),(557,-3.737,-2.422,.021,1,11),(561,-3.926,-2.37,.043,-8,5),
              (565,-4.103,-2.343,.018,-18,1),(567,-4.115,-2.339,.005,-23,0),(568,-4.115,-2.339,0,-23,0)]
    x,y,z,a,h = A(rows,g)
    return dict(at=(x,y,z),dir=90-a,heel=h)

def eyelids(g):
    return sum(E(g,k-2,k)-E(g,k+.3,k+3.4) for k in (109,272,339,432,490,542,587,659,693))

def expression(g):
    # pupils snap down first. Lip corners lag by four frames.
    if shot(g):
        smiles,jaw,focus,brow=A([(85,.31,.014,.15,.03),(97,.07,.042,.6,0),
            (108,.2,.069,.38,.05),(119,.04,.018,.84,.04),(121.5,.07,.039,.48,.28),
            (125.5,.23,.144,.04,.5),(134,.46,.085,.1,.32)],g)
        return dict(smile_closed=smiles,jawOpen=jaw,focus=focus,brow_up=brow,blink=eyelids(g))
    # smile, laugh, focus, open lids, brows, round vowels, chin drop
    sm,la,fo,wi,br,oh,ja=A([
        (235,.46,.2,.06,.01,.19,.05,.08),(246,.19,.08,.04,.02,.33,.19,.13),
        (250,.32,.1,.04,0,.32,.1,.02),(257,.29,.56,0,0,.14,0,.027),
        (264,.27,.51,0,.02,.16,.03,.08),(272,.54,.17,.04,.02,.23,.1,.03),
        (287,.25,.11,.32,.01,.12,.18,.12),(324,.72,.07,.1,0,.28,.1,.04),
        (378,.48,.14,.2,.01,.07,.18,.14),(403,.59,.08,.06,.01,.23,0,.05),
        (452,.56,.16,.01,.02,.14,.1,.11),(484,.32,.06,.14,.02,.27,.06,.08),
        (496,.46,.22,.04,0,.26,.06,.04),(506,.25,.72,0,0,.19,0,.085),
        (511,.34,.63,0,.05,.19,.01,.045),(514,.3,.52,0,.24,.32,.01,.02),
        (517,.24,.37,0,.66,.67,.03,.02),(520,.09,.13,.02,.98,.94,.44,.12),
        (523,.01,.01,0,1,.99,.88,.17),(526,.04,0,.03,.94,.88,.9,.14),
        (530,.04,0,.16,.77,.67,.61,.09),(534,.14,.06,.29,.44,.35,.34,.084),
        (539,.45,.22,.14,.12,.18,.16,.058),(544,.41,.55,0,.03,.13,.03,.081),
        (550,.26,.74,0,.0,.18,0,.036),(556,.62,.33,.04,.0,.07,.02,.01),
        (563,.68,.14,.1,.03,.14,0,0),(571,.78,.0,.26,.03,.19,.0,0),
        (581,.66,.0,.33,.0,.16,0,0),(589,.71,.01,.16,.02,.21,.005,.02),
        (598,.61,.26,.02,.03,.32,.04,.03),(625,.47,.19,.11,.01,.15,.04,.045),
        (657,.61,.02,.2,.03,.08,.1,.03),(699,.58,.2,.04,.01,.17,0,.05),
        (719,.31,.64,.0,.01,.26,.0,.024)],g)
    return dict(smile_closed=sm,laugh=la*.84,focus=fo,wide=.398*wi,browInnerUp=br,
                browOuterUpLeft=br*.59,browOuterUpRight=br*.43,oh=.872*oh,jawOpen=.36*ja,blink=eyelids(g),
                mouthSmileLeft=.08*sm+.05*la+.051*oh,mouthPucker=.29*oh,mouthFrownRight=.035*oh,eyeWideLeft=.052*wi,
                mouthUpperUpRight=.08*la+.03*oh,noseSneerLeft=.05*la,cheekSquintRight=sm*.07)

def attention(g,d):
    x,y,az,z=B.mark(WHO,g)
    if shot(g):
        a,p,t=A([(84,23,-36,5),(99,27,-41,6),(108,30,-46,2),(118.75,28,-51,-2),
                 (121.5,28,-39,-3),(126.25,34,4,-5),(131,35,8,-4)],g)
        eye=(B.plug(g)+Z*.028).lerp(V((0,0,3)),E(g,119.8,122.7))
    else:
        a,p,t=A([(235,-78,0,-5),(245,-82,-5,-3),(252,-85,-2,-1),(260,-91,-5,2),
          (268,-85,1,-3),(281,-78,2,-3),(300,-80,-1,2),(357,-85,-6,3),(407,-83,-1,-3),
          (443,-67,-8,2),(468,-28,-19,1),(484,8,-22,-1),(493,38,-4,3),
          (502,64,9,6),(510,65,8,7),(513,49,4,4),(518,45,-8,-2),
          (524,39,-20.3,-5.1),(527,34,-22,-5),(532,20,-25,-1),(537,22,-28,2),
          (541,10,-17,4),(545,-29,-3,7),(551,-60,6,6),(555,-53,6,3),
          (561,-57,-2,1),(568,-58,-20,-4),(577,-62,-21,-6),(584,-62,-14,-3),
          (592,-66,4,0),(602,-57,3,5),(627,-55,-4,1),(661,-57,-11,3),
          (691,-66,-8,1),(720,-59,-3,-4)],g)
        def h(w):
            x_,y_,b_,z_=B.mark(w,g)
            return V((x_,y_,z_)) + B.heading(b_)*.093
        eye=h('ELDER').lerp(B.cup(g),E(g,451,458)).lerp(h('M_CHECK'),E(g,485,490))
        eye=eye.lerp(B.pt(B.board(g),(-.05,-.065,.036)),E(g,511,515))
        eye=eye.lerp(h('M_BALD'),E(g,540,548)-E(g,556,562)+E(g,584,589))
        eye=eye.lerp(h('BOY'),E(g,606,614))
    # cancel the deep hinge as the chin comes up
    return dict(look=eye,look_head=0,head=(az-a,p+d['bow']+d['lean'],t-d['side']*.3))

def bend(p,f,n,e):
    return (V(p),hk._frame(V(f).normalized(),V(n).normalized()).to_quaternion(),V(e))
def tween(a,b,u):
    return a[0].lerp(b[0],u),a[1].slerp(b[1],u),a[2].lerp(b[2],u)
def hand(h):
    p,q,e=h
    return dict(at=p,fingers=q@X,palm=q@Z,elbow=e)
def mixgrip(a,b,u):
    return {k:[x+(y-x)*u for x,y in zip(v,b[k])] for k,v in a.items()}

REST=hk._finger_angles('relaxed')
OPEN=hk._finger_angles(dict(index=(2,6,1,4),middle=(1,8,3,0),ring=(2,6,3,-2.1),
                           pinky=(1,5,3,-5.2),thumb=(17,-11,13,9,3)))
RIM=hk._finger_angles(dict(index=(1,7,4,3), middle=(0,9,4,0),ring=(0,10,5,-3),pinky=(4,12,6,-6),thumb=(43,18,32,29,20)))
FLAT=hk._finger_angles(dict(pose='hold_flat',thumb=(6,-16,16,0,0)))
SOIL=hk._finger_angles(dict(pose='hold_flat',spread=7,thumb=(7,-9,6,9,6)))
SCOOP=hk._finger_angles(dict(index=(8,21,9,6),middle=(12,22,13,0),ring=(18,25,14,-1),pinky=(23,31,12,-4),thumb=(22,-11,23,14,8)))

import region_green_grips as fit

def fitted(vals,p,f,a,n,elbow):
    # Map the hand-frame pose into the current contact plane, correcting parity.
    m=Matrix((f,a,n)).transposed()
    x,y,z,az,pitch,roll=vals[:6]
    orient=m@(B.rot('Z',az)@B.rot('Y',-pitch)@B.rot('X',roll)).to_3x3()
    wrist=bend(p+(m@V((x,y,z)))*.001,orient@X,orient@Z,elbow)
    fingers=dict(thumb=vals[6:11],index=vals[11:15],middle=vals[15:19],
                 ring=vals[19:23],pinky=vals[23:27])
    return wrist,fingers

def planting(g,s):
    k=1 if s=='R' else -1
    p=B.plug(g)
    if s=='R':
        elbow=V((-1.967,-4.076,.912-.224*E(g,94,118)))
        a,start=fitted(fit.STEM,p,Y,-X,-Z,elbow)
        u=E(g,117.35,122)
    else:
        elbow=V((-2.528,-4.064,.902-.201*E(g,94,118)))
        tm=Q(Z,radians(-29+11*E(g,95,113)))
        a,start=fitted(fit.BASE,p,tm@Y,Z,tm@X,elbow)
        u=E(g,109,119)
    lift=A([(114,.073),(117,.055),(119,.038),(122,-.005),(124,.011),(126,-.005),(130,.011),(136,.034)],g)[0]
    d=B.heading(20-10*k)
    b,firm=fitted(fit.FOOT,V(B.PLANT)+V((.077*k-.011,-.046,lift)),d,Z.cross(d)*k,-Z,elbow)
    p,q,e=tween(a,b,u)
    if s=='L':
        p+=V((-.043,.004,.065))*sin(pi*u)
    else:
        # Thread the index back past the stem before opening to the right.
        p+=V((-.006,-.062,.058))*(E(g,116,118.8)-E(g,119,122))
        p.x+=.014*(E(g,118.4,120)-E(g,120,122))
    return hand((p,q,e)),mixgrip(start,firm,u)

def pedestal(g,s):
    p=B.board_grip(WHO,s,g)
    up=B.board_up(g)
    out=B.board_out(WHO,s,g)
    k=1 if s=='R' else -1
    tangent=up.cross(-out)
    if s=='R':

        elbow=A([(515,-3.48,-2.58,.98),(526,-3.538,-2.417,.827),(535,-3.591,-2.374,.829),
                 (544,-3.681,-2.232,.91),(554,-3.969,-2.045,1.002),(566,-4.162,-2.032,1.06),
                 (580,-4.175,-2.092,1.01),(593,-4.23,-2.112,1.036)],g)
    else:

        elbow=A([(517,-4.171,-2.405,.984),(530,-4.214,-2.341,.93),(540,-4.253,-2.292,.98),
                 (550,-4.436,-2.361,.966),(561,-4.461,-2.498,.991),(577,-4.54,-2.522,.998),
                 (591,-4.66,-2.552,1.045)],g)
    if s=='R':
        elbow=V(elbow)+V((.181,.113,.064))*(E(g,524,533)-E(g,540,550))
        elbow+=V((.207,.315,.144))*(E(g,571,587))
        v=E(g,541,551)
        w=E(g,551,563)
        vals=tuple((a+(b-a)*v)+(c-b)*w for a,b,c in zip(fit.CATCH,fit.TURN,fit.OFFER))
        elbow+=V((-.053,-.085,-.042))*(E(g,518,526)-E(g,539,548))
        h,grip=fitted(vals,p+up*.003,-out,-tangent,up,elbow)
        grip['thumb']=list(grip['thumb'])
        grip['thumb'][0]+=.92*(1-v)
        # Let the outer three fingers lengthen against the underside
        # through the roll, so the pads still skim as her wrist turns.
        for digit,bias in [('middle',1.01),('ring',.71),('pinky',.94)]:
            grip[digit]=list(grip[digit])
            grip[digit][0]-=4*v*(1-v)*bias
        grip['pinky']=list(grip['pinky'])
        grip['pinky'][3]-=8.4*(1-v)
        return h,grip
    elbow=V(elbow)+V((-.275,-.054,.092))*(E(g,549,560)-E(g,568,581))
    rim,fr=fitted(fit.NEAR,p+up*.003,-out,tangent,up,elbow)
    u=B.support(g,WHO,s)
    # As the next palm arrives, slide back onto three fingertips on the east half.
    share=E(g,572,580)
    p+=V((.036,-.035,0))*share
    footdir=B.heading(A([(540,30),(551,8),(562,-29),(576,-47),(581,-63),(587,-61)],g)[0])
    lateral=up.cross(footdir).normalized()
    foot,ff=fitted(fit.FOOT,p+up*.0004,lateral.cross(up),lateral,up,elbow)
    h=tween(rim,foot,u)
    h[0].xyz+=out*.039*(E(g,541,545)-E(g,545,551))
    h[0].xyz-=up*.003*(E(g,548,553)-E(g,553,556))
    return h,mixgrip(fr,ff,u)

def giving(g,s):
    right=s=='R'
    k=1 if right else -1
    onset,end,angle=B.HOLD[WHO,s]
    # One continuous move from the cupped hand, through load, to the open fingers.
    h,f=pedestal(min(g,end),s)
    if right:
        p=A([(484,-3.83,-2.046,.863),(494,-3.602,-2.243,.94),(501,-3.54,-2.247,1.035),
             (509,-3.498,-2.307,1.242),(514,-3.489,-2.264,1.25),(519,-3.55,-2.245,1.13),
             (525,-3.659,-2.178,1.034)],g)
        # The forearm rolls in as the reaching palm goes from vertical to supporting.
        a=bend(p,(.17,.76,.68),(.29,.9,-.04),(-3.444,-2.481,.919))
        a=tween(a,bend(p,(.48,.51,.81),(-.49,.73,.27),(-3.489,-2.401,.885)),E(g,501,516))
        a=tween(a,bend(p,(.29,.237,.92),(.04,.97,-.177),(-3.416,-2.383,.915)),
                E(g,500,509)-E(g,511,520))
        a=tween(a,bend(p,(.13,.95,.23),(-.31,.16,.96),(-3.456,-2.373,.89)),E(g,512.75,521)-E(g,522,528))
        if g<502:
            cup= B.cup(g)
            n=B.heading(A([(237,-223),(258,-231),(284,-235),(391,-223),(422,-203),(444,-183),(461,-148),(472,-133),(486,-99)],g)[0])
            face=n.cross(Z)
            e=V(A([(237,-3.70,-2.166,1.016),(259,-3.754,-2.166,1.06),(442,-3.754,-2.273,.937),
                   (465,-3.67,-2.329,.918),(478,-3.62,-2.362,.903),(486,-3.588,-2.378,.881)],g))
            ch,close=fitted(fit.CUP,cup-.0007*n,face,Z,n,e)
            # Splay the thumb and index, draw off along the vessel's radius.
            a=tween(ch,a,E(g,490,499))
            a[0].xyz-=n*(.053*(E(g,486,491)-E(g,491,498)))
            a[0].z+=.021*(E(g,486,492)-E(g,492,498))
            opening=mixgrip(close,OPEN,E(g,486,493))
            opening["thumb"]=[v+(c-v)*E(g,486,491) for v,c in zip(close["thumb"],(53,-29,13,-6,2))]
            opening=mixgrip(opening,REST,E(g,493,500))
        else: opening=REST
        blend=E(g,515,526)
        at=tween(a,h,blend)
        at[0].x-=.064*(E(g,513,520)-E(g,520,onset))
        at[0].y-=.068*(E(g,513,520)-E(g,521,onset))
        fs=mixgrip(mixgrip(opening,OPEN,E(g,497,508)),f,E(g,515,onset))
        # Early turn of the forearm exposes all four fingers. Keep the
        # palm outside the wood until the thumb clears the upturned edge.
        approach=E(g,515,521.7)-E(g,522,527)
        at[0].xyz+=V((-.026,-.010,-.011))*approach
        at=(at[0],Q(Z,radians(53.4*approach))@Q(Y,radians(-4.5*approach))@at[1],at[2]+V((-.064,-.036,-.038))*approach)
        # A loose grasp is prepared only in the last two frames.
        for name,abduct,curl in (('index',10.2,4.5),('middle',-1,1.2),
                                 ('ring',-4.8,-4.5),('pinky',-8.5,-7.1)):
            fs[name][3]+=abduct*approach
            fs[name][1]-=curl*approach
        fs['thumb'][0]-=7.3*approach
        fs['thumb'][3]-=12.6*approach
        fs['thumb'][4]-=9.4*approach
        fs['thumb'][3]-=2.52*(E(g,524,525.8)-E(g,526,onset))
    else:
        p=A([(236,-4.185,-2.71,.788),(262,-4.202,-2.698,.82),(300,-4.175,-2.737,.789),
             (444,-4.154,-2.718,.771),(478,-4.046,-2.569,.68),(494,-4.002,-2.593,.668),
             (502,-4.011,-2.574,.67),(512,-4.078,-2.413,.836),(518,-4.093,-2.34,.899),
             (524,-4.034,-2.194,.945),(532,-3.801,-1.997,1.018)],g)
        p=V(p)-X*(.097*(E(g,468,481)-E(g,511,523)))
        u=E(g,432,490)
        # An answering flick of the open hand as they talk over the cup.
        chat=E(g,240,254)-E(g,259,272)
        p+=V((-.024,.009,.043))*chat
        el=A([(234,-4.00,-2.989,.823),(478,-4.043,-2.783,.858),(509,-4.092,-2.654,.967),
              (522,-4.213,-2.427,.923)],g)
        a=tween(bend(p,(-.75,.65,.16),(.53,.56,.6),el),bend(p,(-.06,.72,-.84),(.98,.21,0),el),u)
        a=tween(a,bend(p,(-.86,.35,.29),(.4,.36,.89),el),chat)
        a[2].x-=.13*(E(g,494,509)-E(g,512,525))
        a=tween(a,bend(p,(.55,.82,.08),(.13,-.13,1),el),E(g,511,525))
        at=tween(a,h,E(g,522,onset))
        at[0].z-=.018*(E(g,525,529)-E(g,529,onset))
        fs=mixgrip(mixgrip(REST,OPEN,E(g,509,524)+.44*chat),f,E(g,524,onset))
        # Second palm sweeps forward from the hip, palm up. Finger flexion
        # rolls from the little finger back to the index as she slides under.
        reach=E(g,514,524)-E(g,524,532)
        at[0].xyz+=V((.044,.064,.027))*reach
        at=(at[0],(Q(Z,radians(-15*reach))@Q(X,radians(-8*reach)))@at[1],at[2])
        for i,name in enumerate(('index','middle','ring','pinky')):
            power=E(g,512+i,521+i)-E(g,524+i,531+.5*i)
            fs[name][3]+=(7.5,2.1,-2.8,-6.3)[i]*power
            fs[name][0]+=(-1.9,2.3,6.1,10.3)[i]*power
            fs[name][1]+=(2.4,5.2,11.4,16.3)[i]*power
            fs[name][2]+=(1.1,1.8,4,6.2)[i]*power
        fs["thumb"][3]+=8*reach
        # Hold the thumb over the bevel as the palm comes from below.
        fs["thumb"][3]-=7.3*(E(g,527,531)-E(g,532,onset))
    if g>end:
        p,q,e=h
        release=E(g,end,end+10)
        ph=p+V((.161 if right else .122,.108 if right else -.022,-.033 if right else -.095))*release
        ph.z-=(.0065 if right else .009)*(E(g,end,end+1.5)-E(g,end+2,end+6))
        b=bend(ph,(-.82,.54,-.14),(-.06,.02,1),e+V((.191 if right else .075,.148 if right else 0,.085 if right else -.05))*release)
        at=tween((ph,q,e),b,release)
        fs=mixgrip(f,OPEN,E(g,end-1,end+6))
        down=E(g,end+13,end+41)
        low=bend((-4.437+.163*k,-2.182+.130*k,.939),(-.68,.63,-.38),(-.21*k,-.66*k,-.46),
                 (-3.893,-2.254,1.02) if right else (-4.52,-2.727,1.022))
        at=tween(at,low,down)
        fs=mixgrip(fs,REST,down)
    return hand(at),fs

def solve(arm,goals,f,g,digits):
    """Lift both shoulders into the catch. Solve elbows and wrists again with the new pivots."""
    pose,shp,info=hk._solve(arm,_rig,goals,f,B.FPS,fingers=digits)
    if g<512 or g>=548:return pose,shp,info
    mi=arm.matrix_world.inverted()
    up=pose.delta(_rig.chest)@V((0,-.31,1))
    for s in 'RL':
        v=(E(g,513,525)-E(g,529,542)) if s=='R' else (E(g,515,531)-E(g,535,548))
        if v<1e-5:continue
        A=_rig.arms[s]
        cmd=goals['ch']['hand_'+s][f][1]
        H=_rig.hand[s]
        R=pose.delta(A['hand'])
        wrist=mi@cmd['at']-R@(H['palm']-H['W0'])
        joint=pose.pos(A['clav'])
        sh=pose.pos(A['upper'])
        vec=sh-joint
        q=vec.rotation_difference(vec+up*(.043*v if s=='R' else .036*v))
        reach=max(0,A['len']*.996-(sh-wrist).length)
        need=max(.0001,(joint+q@vec-wrist).length-(sh-wrist).length)
        q=Q().slerp(q,min(1,reach/need))
        pose.turn(A['clav'],q.to_matrix())
        elbow=mi@cmd['elbow']-pose.pos(A['upper'])
        for key in ('upper_tw','lower_tw'):pose.q.pop(A[key],None)
        pose._m.clear()
        hk._ik2(pose,A['upper'],A['upper_tw'],A['lower'],A['a0'],A['b0'],A['c0'],
                wrist,elbow,(0,1,-.2))
        handR=R@_rig.rest3[A['hand']]
        pose.orient(A['hand'],handR)
        swing,twist=pose.q[A['hand']].to_swing_twist('Y')
        if abs(twist)>.03:
            pose.local(A['lower_tw'],Q((0,1,0),twist*.60))
            pose.orient(A['hand'],handR)
    return pose,shp,info

def record(arm,goals):
    # One self-contained FK and morph key on each sample, including handles.
    import bpy
    sample=[(f,*solve(arm,goals,f,g,True)) for f,g in B.frames()]
    units=set().union(*(shp.keys() for _,_,shp,_ in sample))
    goals['units']=units;goals['lastq']={}
    for f,pose,shp,info in sample:
        hk._write(arm,_rig,goals,pose,shp,f,units)
        goals['baked'][f]=info
    scene=bpy.context.scene
    scene.frame_set(scene.frame_current)

def perform(arm):
    global _rig
    _rig=hk._rig(arm)
    spring=B.STATE=='B'
    hk.place(arm,B.mark(WHO,100)[:2] if spring else SIT,facing=68 if spring else 90)
    act=planting if spring else giving
    for f,g in B.frames():
        d=weight(g)
        d.update(attention(g,d),face=expression(g))
        for s in 'LR':
            d['foot_'+s]=ankle(g,s)
            d['hand_'+s],d['fingers_'+s]=act(g,s)
        hk.key(arm,f,**d)
    # Removing distributed twist at the wrist can move a fingertip several mm.
    # Correct the placement iteratively, then report against the original goals.
    goals=hk._goals(arm)
    targets={}
    for f,g in B.frames():
        initial={}
        for s in 'RL':
            initial[s]=V(goals['ch']['hand_'+s][f][1]['at'])
        targets[f]=initial
        ankles={}
        for s in 'RL':
            goal=goals['ch']['foot_'+s][f][1]
            goal['at']=V(goal['at'])
            cmd=hk._foot_resolve(_rig,s,goal,arm.matrix_world.inverted())
            ankles[s]=hk._foot_frame(_rig,s,cmd)[0]
        for _ in range(3):
            pose,_,_=solve(arm,goals,f,g,False)
            for s in 'RL':
                miss=ankles[s]-pose.pos(_rig.legs[s]['foot'])
                goals['ch']['foot_'+s][f][1]['at']+=arm.matrix_world.to_3x3()@miss
                actual=arm.matrix_world@pose.point(_rig.arms[s]['hand'],_rig.hand[s]['palm'])
                err=initial[s]-actual
                if err.length<.022:
                    goals['ch']['hand_'+s][f][1]['at']+=err
        # Keep a sliver of sclera visible both sides at the fastest eye leads.
        ch=goals['ch']
        M=arm.matrix_world
        H=M.to_3x3()@pose.delta('head')
        origin=M@((pose.pos('eye.L')+pose.pos('eye.R'))*.5)
        d=H.transposed()@(V(ch['look'][f][1])-origin)
        yaw=degrees(math.atan2(d.x,-d.y))
        pitch=degrees(math.asin(d.z/d.length))
        # Use the cheek of the receiver or the near edge of the board during the turn.
        yaw=19*math.tanh(yaw/20)
        pitch=22.3*math.tanh(pitch/19.6)
        ray=(B.rot('Z',yaw)@B.rot('X',-pitch)).to_3x3()@(-Y)
        ch['look'][f]=(f,origin+H@ray*max(.72,d.length),'smooth')
    record(arm,goals)
    for f,initial in targets.items():
        for s in 'RL':
            goals['baked'][f]['hand_'+s]=('palm',tuple(initial[s]))
