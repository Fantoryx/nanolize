"""Lucia, the picker. Times here are film frames, lengths in metres.
The hk rig bakes to ordinary FK and face keys. All contacts are in world space.
"""
import os
import sys, math, random
import bpy
from mathutils import Vector as V, Matrix, Quaternion
from math import sin, cos, pi, radians as rad, exp, sqrt
import numpy as np
import base as B
import region_teal_grips as G
sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
import humankit as hk

WHO='W_BLUE'
SEED=1759
PREFIX='TEAL_'
NAME='TEAL_Lucia'

# Contact intervals are in film time. Offset the soft parts of each
# movement from the shared hard cues. Individual grip angles in G use
# the same time base. All actors use the same HOLD windows per wrist.
def cue(label):
    return next((first,last) for first,last,what in B.CONTACTS if what.startswith(label))
AT_FRUIT,DETACH=cue(WHO+' L pear')
_,RELEASE=cue(WHO+' L carries')
_,OFF_HANDLE=cue(WHO+' R knife')
CUT_A,WOOD_A=cue('A blade')
CUT_B,WOOD_B=cue('B blade')
LIFT,_=cue(WHO+' lift')
COTTON='2F6670'
PRINT='5E9AA0'
def rgb(s):
    return tuple((int(s[i:i+2],16)/255+.055)**2.4 / 1.055**2.4 for i in (0,2,4))
def spec():
    return dict(sex='female',age=35,height=B.HEIGHT[WHO],muscle=.57,weight=.51,proportions=.51,bust=.47,
        ethnicity={'caucasian':.89,'african':.075,'asian':.035},seed=SEED,face_strength=.59,
        face={'head_shape':('oval',.36),'head_width':.06,'chin_width':-.17,'cheek_volume':.16,'cheek_bones':.26,
        'jaw_width':-.1,'mouth_width':.18,'upper_lip':.17,'lower_lip':.09,'eye_size':.15,'eye_slant':.1,
        'nose_tip':.32,'nose_width':-.16,'nose_depth':.09,'nose_length':-.07,'nose_hump':.09,
        'brow_angle':-.17,'mouth_corners':.15,'eye_open':.08,'ear_wing':-.26},
        hair=dict(style='top_bun',colour='brown',strands=30000),
        brow_colour='dark_brown',eyes='green',skin_tone=.80,shoes=dict(asset='toigo_flats',colour=rgb('7B4730'),keep_shading=0),
        clothes=[dict(asset='toigo_shift_dress',colour=rgb(COTTON),colour2=rgb(PRINT),scale=.047,pattern='floral',keep_shading=0)])

# Station stays fixed. She shifts her pelvis above a staggered stance.
ORIGIN=(-1.88,-2.48)
STANCE={'L':(-2.036,-2.38,.0),'R':(-1.716,-2.578,.0)}
FLEX=[ # g, hip dx,dy,lowering, pelvis turn, hinge, spine, side bend
 (236,.002,.00,.001,7,2,1,1),(252,-.004,.008,.006,7,3,1,2),
 (264,-.012,.004,.008,8,2,2,1),(274,-.013,.001,.014,9,4,1,.5),
 (283,-.03,.012,.0,10,1,0,2),(292,-.031,.027,.0,12,0,-2,3),
 (304,-.042,.026,.0,12,1,-2,3.8),(312,-.041,.021,.005,12,1,0,4),
 (317,-.043,.024,.012,12,2,1,3.6),(322,-.039,.02,.003,11,1,0,3),
 (332,-.012,.011,.01,9,5,4,1.2),(346,-.009,.013,.042,5,13,6,.5),
 (352,-.008,.01,.044,5,12,7,.3),(361,.006,.006,.035,4,11,6,.8),
 (379,.009,.013,.054,5,14,7,1.1),(382,.011,.016,.056,5,14.4,7,1.1),
 (391,-.003,.008,.035,6,11,6,1.5),(404,.005,.012,.043,5,13,6,1.7),
 (418,.01,.016,.054,4,14.5,7,1.9),(426,.005,.009,.033,4,11,6,1),
 (438,.03,.025,.067,0,14,8,-2),(445,.012,.019,.056,3,14,7,0),
 (453,-.013,.02,.043,6,13,6,1),(457,-.018,.017,.051,8,13,7,1.5),
 (464,-.016,-.006,.034,12,9,5,1.4),(474,-.018,-.025,.025,21,6,4,1.3),
 (484,-.021,-.017,.018,24,5,3,2.1),(498,-.02,-.005,.003,21,3,1,-.6),
 (521,.01,.005,.008,23,4,2,1.8),(536,.00,.004,.004,21,3,1,1),
 (579,-.012,.003,.012,20,2,2,0),(642,.009,.004,.005,23,1,2,2),
 (721,-.006,-.002,.006,19,3,2,1)]
def body(g):
    x,y,b,z=B.mark(WHO,g)
    dx,dy,lower,yaw,bow,lean,side=B.at(FLEX,g)
    hip=V((x+dx,y+dy,-lower))
    hip.x-=.024*(B.ease(g,304,313)-B.ease(g,314,322))
    hip.y+=.012*(B.ease(g,308,313)-B.ease(g,314,319))
    # The forward component from the hinge counts towards the floor mark.
    hip.y+=.013*(B.ease(g,343,351)-B.ease(g,352,359))
    hip.y+=.018*(B.ease(g,441,448)-B.ease(g,458,465))
    hip.y-=.058*(B.ease(g,322,348)-B.ease(g,454,472))
    # Settle behind the cutting stroke. Let the right shoulder clear the bust.
    work=B.ease(g,354,368)-B.ease(g,440,451)
    park=B.ease(g,414,432)-B.ease(g,439,447)
    hip.x-=.021*work+.051*park
    hip.y-=.008*work+.014*(B.ease(g,382,395)-B.ease(g,432,446))+.021*park
    # Stand back into the right hip to make room under the board.
    shift=B.ease(g,450,462)-B.ease(g,467,476)
    hip.x+=.028*shift
    hip.y-=.014*shift
    pulse=B.at([(236,.1),(272,1),(300,.54),(314,.26),(322,.96),(350,.16),(369,.5),(386,0),(401,.7),(419,.15),(445,.72),(462,0),(490,1),(516,.4),(532,.9),(568,.2),(625,1),(668,0),(706,.8),(724,.45)],g)[0]
    twist=-b-yaw+B.at([(236,0),(264,5),(285,0),(306,-4),(318,-2),(347,0),(377,4),(393,1),(417,5),(439,-6),(452,-3),(475,0),(486,6),(502,0)],g)[0]
    reach=B.ease(g,279,301)-B.ease(g,314,326)
    hip.x-=.012*reach
    hip.y+=.009*reach
    twist-=4.6*reach
    lean+=.7*reach
    return dict(hips=(ORIGIN[0]-hip.x,hip.y-ORIGIN[1],hip.z),turn=yaw,bow=bow,lean=lean-.86*pulse,
                side=side,twist=twist,foot_L=dict(at=STANCE['L'],dir=110),foot_R=dict(at=STANCE['R'],dir=92))

def eyes(g,pose):
    # Track fruit independently of the head. Eye saccades initiate larger turns.
    roll=B.at([(236,-2),(263,3),(276,.7),(292,-2.6),(311,-3.5),(317,-.8),(327,2.6),(348,-1),(389,2),(418,1),(436,-2),(453,0),(477,-3),(487,4),(498,3),(526,-4),(544,2)],g)[0]
    az,el=B.gaze(WHO,g)
    pear=B.belly(g)
    near=V(B.at([(236,-4.58,-1.6,1.54),(253,-4.79,-1.59,1.56),(255,-3.1,-1.445,1.48),(267,-3.12,-1.47,1.48)],g))
    aim=near.lerp(pear,B.ease(g,267,270))
    if g>323:
        dest=V(B.at([(324,*B.CUT),(373,-2.,-1.79,.92),(389,-2.03,-1.79,.98),
                      (402,-2.,-1.79,.918),(423,-2.01,-1.79,.90),(430,-2.,-1.79,.91),(433,-1.62,-1.96,.84),
                      (442,-1.64,-1.94,.84),(444,-1.95,-1.897,.89),(456,*B.CUT)],g))
        if g>456:
            # Sight along the top of the pear as the near rim comes up.
            dest=B.board(g).translation
            dest+=V((-.108,.113,.098))*B.ease(g,457,469)
        check=V(B.at([(478,-2.735,-2.46,1.64),(488,-2.708,-2.45,1.66),(498,-2.8,-2.48,1.69),(517,-3.11,-2.49,1.62)],g))
        check.y+=.283
        dest=dest.lerp(check,B.ease(g,477.5,481)*(1.-B.ease(g,511,514)))
        aim=pear.lerp(dest,B.ease(g,323,326))
    # During the low-angle reach, use a closer eyeline mark on the
    # sightline through the stem. Shift focus to the lower shoulder just
    # before release and back to the stem for the rebound.
    u=B.ease(g,266,272)-B.ease(g,324,332)
    if 266<g<332:
        stand=B.at([(267,-2.58,-1.45,1.80),(273,-2.655,-1.609,1.92),
                    (282,-2.487,-1.84,1.843)],g)
        z,t=B.at([(279,.076,.18),(288,.076,.176),(290,.055,.173),
                  (298,.059,.174),(300,.086,.181),(311,.091,.184),
                  (313,.053,.165),(319,.044,.155),(322,.044,.14),
                  (326,.04,.13),(330,.041,.105)],g)
        mark=B.pt(B.pear(g),(0.,0.,z))
        eye=mark.lerp(B.camera_matrix(g).translation,t)
        eye=eye.lerp(B.camera_matrix(g).translation,.034)
        eye.z+=.013
        target=V(stand).lerp(eye,B.ease(g,274,285))
        aim=aim.lerp(target,u)
    waiting=B.ease(g,235,254)-B.ease(g,266,279)
    az+=23*waiting
    el-=3*waiting
    follow=B.ease(g,267,274)-B.ease(g,276,285)
    el+=7.5*follow
    az+=7*u
    el-=6.5*u
    # A beat behind the eyes as she sights the stalk, then the falling pear.
    delta,tilt=B.at([(270,0,0),(281,5.7,1.3),(290,8.4,3.2),
        (301,6.9,3.1),(309,8.4,4.6),(314,9.3,5.7),
        (319,11.6,4.2),(324,9.1,4.2),(330,6.4,2.3),(341,0,0)],g)
    az-=delta
    el+=tilt
    el-=6.8*(B.ease(g,459,469)-B.ease(g,474,481))
    az-=3.5*(B.ease(g,473,482)-B.ease(g,492,501))
    head=(-az-pose['turn']-pose['twist'],el+pose['bow']+pose['lean'],roll-pose['side'])
    return dict(look=aim,look_head=0.,head=head)

def act(g):
    # Calm concentration held through the twist. An exhale and a crooked smile.
    smile,jaw,squint,brow,focus=B.at([
     (236,.17,.022,.15,.1,0),(250,.26,.07,.10,.12,0),(257,.15,.17,.06,.34,0),
     (264,.09,.09,.04,.53,0),(269,.21,.14,.16,.21,0),(275,.26,.03,.12,.17,0),
     (284,.11,.008,.09,.23,.15),(297,.05,.0,.17,.07,.38),(308,.04,.0,.24,.08,.59),
     (313,.05,.0,.27,.08,.63),(316,.16,.012,.18,.01,.23),(319,.51,.07,.04,.05,.04),
     (323,.9,.09,.08,.19,0),(327,.91,.06,.09,.12,0),(333,.75,.035,.15,.08,.04),
     (349,.15,0,.05,.08,.32),(380,.075,.0,.12,.03,.54),(395,.14,.035,.05,.14,.33),
     (416,.08,.0,.1,.05,.47),(431,.31,.026,.08,.06,.23),(454,.21,.0,.15,.08,.28),
     (472,.36,0,.15,.1,.07),(480,.42,.0,.12,.14,0),(487,.73,.0,.23,.11,0),
     (499,.66,.047,.15,.18,0),(518,.16,.08,.07,.38,.19),(535,.34,.03,.08,.18,0),
     (548,.71,.04,.15,.02,0),(611,.33,.0,.14,.0,0),(664,.39,.0,.12,.14,0),(720,.85,.02,.13,.12,0)],g)
    blink=max(B.ease(g,a-1.7,a)-B.ease(g,a+n-1,a+n+1.35) for a,n in [(245,2),(DETACH+2,3),(389,2),(446,2),(492,2),(560,2),(674,2)])
    teeth=B.ease(g,316,323)-B.ease(g,329,341)+.6*B.ease(g,694,712)
    blink=max(blink,.15*(B.ease(g,459,471)-B.ease(g,477,481)))
    # Ease the set of the lips and bring one brow down through the turn.
    resolve=B.ease(g,282,297)-B.ease(g,311,317)
    return dict(mouthClose=.035*resolve,mouthPressLeft=.067*resolve,
          mouthPressRight=.11*resolve, noseSneerRight=.065*resolve,
          smile_teeth=teeth*smile,smile_closed=(1.-teeth)*smile,mouthSmileRight=smile*.12,
          mouthDimpleRight=smile*.163,mouthUpperUpRight=-.037*smile,mouthUpperUpLeft=-.119*smile,
          mouthLowerDownLeft=.059*smile,mouthLowerDownRight=.09*smile,jawOpen=jaw+.032*teeth,
          eyeBlinkLeft=blink,eyeBlinkRight=blink,squint=squint*.51,wide=.28*(B.ease(g,270,278)-B.ease(g,314,316)),brow_up=brow,focus=focus,
          browOuterUpRight=.04+.2*brow,browDownLeft=.19*focus,browDownRight=.19*resolve,cheekSquintRight=.12*smile)

def axes(f,p):
    n=V(p).normalized()
    return hk._frame(V(f)-n*V(f).dot(n),n)
def hand(pt, pn, f, fingers, elbow):
    return V(pt),axes(f,pn).to_quaternion(),hk._finger_angles(fingers),V(elbow)
def blend(a,b,w):
    return (a[0].lerp(b[0],w),a[1].slerp(b[1],w),
           {n:[x+(y-x)*w for x,y in zip(v,b[2][n])] for n,v in a[2].items()},a[3].lerp(b[3],w))
def goal(h):
    pt,q,ang,e=h
    return dict(at=pt,palm=q@V((0,0,1)),fingers=q@V((1,0,0)),part='grip',elbow=e),ang

def fitted(pose_table,t):
    return B.at([(k,*v) for k,v in sorted(pose_table.items())],t)

def fingers(v):
    return {k:v[i:j] for k,i,j in [('thumb',9,14),('index',14,18),
                  ('middle',18,22),('ring',22,26),('pinky',26,30)]}

def from_prop(v,p,m,elbow):
    return hand(p+m@V(v[:3])*.001,m@V(v[3:6]),m@V(v[6:9]),fingers(v),elbow)

def knife_hand(g,rig):
    m=B.knife(g)
    # Fist travels with the handle throughout. Roll the shaft in the palm
    # as she brings it level. Thumb and index stay in contact as she parks it.
    e=B.at([(236,-1.585,-2.55,1.149),(258,-1.599,-2.556,1.148),(267,-1.593,-2.552,1.153),
            (280,-1.54,-2.49,1.119),(303,-1.471,-2.45,1.126),
            (314,-1.44,-2.405,1.215),(326,-1.45,-2.311,1.321),(336,-1.41,-2.247,1.374),
            (345,-1.4,-2.168,1.461),(352,-1.4,-2.174,1.425),
            (357,-1.506,-2.177,1.36),(360,-1.621,-2.074,1.205),
            (365,-1.731,-2.076,1.107),(379,-1.741,-2.059,1.065),
            (392,-1.753,-2.083,1.133),(416,-1.751,-2.082,1.075),
            (426,-1.751,-2.095,1.124),(428,-1.71,-2.106,1.132),
            (431,-1.652,-2.10,1.156),(433,-1.626,-2.135,1.132),
            (435,-1.633,-2.205,1.09),(437,-1.666,-2.263,1.035),
            (439,-1.678,-2.279,1.023),(443,-1.606,-2.225,1.062)],g)
    h=B.handle(g)
    if g>425:
        til=B.at(B.KNIFE_PATH,g)[4]
        m=m@B.rot('Y',-til)
    v=list(fitted(G.HILT,g))
    # Tuck the distal thumb around the ferrule, take up the slack on
    # the index and little finger as she bears down on each cut.
    more=B.at([(319,0,0,0,0,0),(339,6.8,3.4,.17,.21,1.24),
       (349,5.9,3.1,.25,.16,2.07),(355,4.5,2.19,1.12,.47,2.31),
       (360,6.87,3.3,0.,0.,.38),(367,9.2,4.8,1.48,.14,2.01),
       (379,9.86,5.05,1.7,.26,2.3),(389,7.19,4.05,1.59,.43,2.25),
       (402,9.76,4.9,1.26,.17,1.72),(414,10.08,5.13,1.01,.03,1.41),
       (424,8.32,4.84,1.13,.02,1.23),(429,2.95,2.8,.69,.25,0),
       (433,0,0,0,0,0)],g)
    for k,d in zip((12,14,18,22,26),more):v[k]+=d
    a=from_prop(v,h,m.to_3x3(),e)
    if g>438:
        # Release the shaft, lift clear of the ferrule and sweep straight
        # under the board. A single continuous roll through the palm.
        u=B.ease(g,438.81,447.78)
        lift=V((.001,-.007,.061))*(B.ease(g,438,442)-B.ease(g,442,448))
        b=carry(g,'R')
        a=blend(a,b,u)
        # Unfold middle and ring finger first while the palm turns.
        spread=hk._finger_angles(dict(pose='open',thumb=(3,-22,5,6,4),
            index=(7,16,6,3),middle=(8,15,7,0),ring=(12,16,7,-3),pinky=(15,18,9,-6)))
        ease=B.ease(g,OFF_HANDLE,444.5)-B.ease(g,444.5,LIFT-1)
        flat=blend(a,(a[0],a[1],spread,a[3]),ease*.81)
        a=(flat[0]+lift,*flat[1:])
    return a

def waiting(g):
    p=B.at([(236,-2.06,-2.178,1.13),(250,-2.055,-2.19,1.151),(255,-2.062,-2.202,1.129),
        (260,-2.146,-2.16,1.247),(264,-2.212,-2.17,1.335),(267,-2.226,-2.176,1.312),
        (274,-2.169,-2.168,1.287),(278,-2.229,-2.208,1.483),(284,-2.29,-2.289,1.674),(289,-2.327,-2.325,1.754)],g)
    s=B.ease(g,254,263)-B.ease(g,267,277)
    e=B.at([(236,-2.154,-2.445,1.035),(260,-2.138,-2.338,1.13),(264,-2.16,-2.377,1.147),(274,-2.115,-2.39,1.123),
      (282,-2.316,-2.441,1.348),(287,-2.294,-2.429,1.465)],g)
    a=hand(p,(.63,.08,-.78),(.06,.92,.17),'relaxed',e)
    # Offer a palm to the far end of the table, index leading.
    b=hand(p,(-.369,.94,-.272),(-.432,.24,1),dict(pose='open',
        thumb=(4,-11,1,7,4),index=(-7,4,3,2),middle=(-1,7,4,-1),
        ring=(4,10,6,-5),pinky=(11,16,8,-9)),e)
    c=hand(p,(.25,.87,-.39),(-.444,.66,.51),dict(pose='open',thumb=(1,-11,1,10,2),index=(1,7,5,2),middle=(5,11,6,-1),ring=(8,13,9,-4),pinky=(13,18,11,-7)),e)
    return blend(blend(a,b,s),c,B.ease(g,267,274))

def pick(g):
    p=B.belly(g)
    e=B.at([(277,-2.156,-2.465,1.191),(284,-2.221,-2.495,1.36),
            (292,-2.211,-2.506,1.496),(302,-2.236,-2.492,1.491),
            (312,-2.228,-2.511,1.502),(321,-2.214,-2.5,1.48),
            (329,-2.347,-2.38,1.359),(335,-2.307,-2.336,1.26),
            (345,-2.223,-2.244,1.119),(354,-2.194,-2.213,1.097)],g)
    # Set the lowest finger first then fold the others progressively round.
    grip=list(fitted(G.CUP,g))
    # Set the index across the shoulder. Independent distal flexion
    # closes the pad arc while the base joint makes room for the belly.
    roll=B.at([(283,0),(289,18),(294,21),(302,21),(311,17),(314,15),(317,11),(320,8),(325,0)],g)[0]
    axis=B.axis(B.pear(g),(0.,0.,1.))
    for j,(a,b,c) in enumerate([(-6,10,12),(-5,8,10),(-4,6,9),(-3,4,6)]):
        w=B.ease(g,288+j*.46,294+j*.35)-B.ease(g,315,326)
        for k,d in enumerate((a,b,c)):grip[14+4*j+k]+=w*d
    # Pressure measured on the subdivided pads against the final, slightly
    # asymmetric peel. Corrections in degrees to CMC opposition and the
    # four MCP joints. Roll across the thumb, firm up as the twig pulls,
    # let the index relax below the stem as the pear comes down.
    pressure=B.at([
        (289,0,0,0,0,0),(291,-.44,-.16,.25,-.15,.41),
        (294,-.91,-2.08,-.54,-1.72,-.38),(297,-1.23,-1.84,-.48,-1.56,-.87),
        (299,-1.36,-.78,-.46,-1.44,-1.06),(301,-1.68,-.21,-.19,-1.16,-.37),
        (302.4,-2.18,-.75,-.4,-.95,-.16),(306,-1.17,-1.39,-.67,-1.05,-.18),
        (308,-1.36,-1.67,-.84,-1.46,.19),(310,-1.06,-1.91,-1.,-1.28,.14),
        (312,-1.33,-2.07,-1.22,-1.31,-.19),(314,-.85,-2.21,-1.11,-1.36,-.53),
        (316,-.94,-2.14,-1.04,-1.22,-.51),(317,-1.2,-1.8,-.8,-1.,-.42),
        (319,-1.1,-.85,-.29,-.41,.15),(321,-1.28,.04,.61,.32,1.04),
        (323,-2.,-.83,1.26,.89,.81),(325,-2.3,-1.12,1.53,1.23,.8),
        (328,-1.78,1.29,1.44,.85,.83),(332,-1.27,.88,.88,.51,.9),
        (336,-.59,.59,.74,.56,.91),(345,0,0,0,0,0)],g)
    for k,d in zip([9,14,18,22,26],pressure):grip[k]+=d
    # As the palm turns over, let the last joint follow the shoulder
    # of the pear while keeping the middle phalanx in place.
    grip[16]+=B.at([(320,0),(323,2.61),(325,4.38),(327,3.6),(330,0)],g)[0]
    grip[10]+=B.at([(317,0),(321,-1.21),(323,-3.75),(325,-3.6),
                    (328,-2.44),(334,-.77),(343,0)],g)[0]
    h=from_prop(grip,p,Matrix.Rotation(rad(-roll),3,axis),e)
    if g<293:
        approach=1-B.ease(g,280,AT_FRUIT)
        delta=V((.033,-.003,-.17))*approach
        o=hand(h[0]+delta,(.07,1,.13),(-.22,.08,1),
               dict(pose='open',spread=6,curl=.09,thumb=(28,-4,13,8,7)),e)
        w=B.ease(g,282,AT_FRUIT+3)
        h=blend(o,h,w)
        h=(h[0]+delta*w+V((.005,-.003,-.007))*(1.-B.ease(g,285,290)),*h[1:])
        # Arc the spread fingertips round the back of the fruit. Ease the
        # thumb onto the east flank, with the fingers closing in succession.
        x,d=B.at([(277,0,0),(281,0,19),(284,0,42),(285,0,47),
           (286,0,44),(287,.32,35),(288,1.035,20),(289,1.99,7),
           (290,1.22,1.6),(291,.325,.2),(292,0,0)],g)
        h=(h[0]+.001*V((x,-d,0)),*h[1:])
    if g>350:
        o=hand(h[0],grip[3:6],grip[6:9],
              dict(pose='open',spread=5,curl=.106,thumb=(27,-7,10,7,2)),e)
        h=blend(h,o,B.ease(g,RELEASE-1.65,RELEASE+3))
        h=(h[0]+V((-.051,-.025,.062))*B.ease(g,RELEASE-1.42,RELEASE+4),*h[1:])
    return h

def guide(g):
    # Supported behind the blade. Thumb touches the shoulder of the pear.
    e=B.at([(358,-2.206,-2.245,1.111),(412,-2.19,-2.245,1.115),(433,-2.173,-2.252,1.062)],g)
    press=B.ease(g,358,CUT_A-1)-B.ease(g,CUT_A+4,WOOD_A-5)+B.ease(g,391,CUT_B-4)-B.ease(g,CUT_B+2,WOOD_B-6)
    m=B.board(g)
    braced=from_prop(G.GUIDE[0],m.translation,m.to_3x3(),e)
    p=B.at([(355,-2.093,-1.824,1.015),(359,-2.102,-1.846,.991),
           (374,-2.132,-1.875,.974),(382,-2.14,-1.882,.984),
           (389,-2.129,-1.878,.977),(397,-2.122,-1.854,.956),(411,-2.164,-1.887,.989),
           (421,-2.183,-1.924,.999),(430,-2.161,-2.0,.94),(436,-2.14,-2.063,.885)],g)
    # The index leads both times. After the second stroke the small
    # finger folds, then the others soften in anticipation of the rim.
    i,m,r,j,thumb,spread,roll=B.at([
        (356,.094,.132,.17,.19,.257,5,.41),(363,.148,.196,.22,.25,.3,2,.46),
        (374,.104,.15,.166,.18,.27,4.4,.43),(380,.078,.11,.173,.221,.238,4.27,.5),
        (387,.12,.17,.21,.25,.27,3.5,.54),(396,.148,.18,.19,.22,.31,2.1,.46),
        (405,.109,.14,.16,.16,.28,3.65,.46),(411,.075,.123,.164,.228,.19,5.7,.406),
        (419,.096,.13,.15,.16,.18,5.12,.32),(424,.113,.14,.18,.23,.205,3.5,.304),
        (431,.151,.17,.223,.265,.262,2.3,.394),(438,.149,.171,.195,.243,.3,1.93,.49)],g)
    hover=hand(p,(roll,.18,-.91),(.31,.89,-.41),
               dict(index=i,middle=m,ring=r,pinky=j,spread=spread,thumb=thumb),e)
    return blend(hover,braced,press)
    
def carry(g,side):
    right=side=='R'
    a,b,_=B.HOLD[WHO,side]
    k=min(g,b)
    n=B.board_out(WHO,side,k)
    up=B.board_up(k)
    edge=B.board_grip(WHO,side,k)
    # Approach from just outside the contact point with the palm rotated inwards.
    # The nail-side hand below the board clears the tabletop by about 1 cm.
    slide=1-B.ease(g,a-(6 if right else 8),a)+B.ease(g,b,b+5)
    basis=Matrix((n,up.cross(n)*(-1 if right else 1),up)).transposed()
    angle=B.at([(442,-34),(452,-32),(458,-30),(468,-18),(475,-10),(480,-4)],g)[0] if right else B.at([(441,36),(456,34),(465,26),(477,13),(487,12)],g)[0]
    e=V((-1.48,-2.16,1.02) if right else (-2.243,-2.285,1.083))
    e=e.lerp(V((-1.762,-2.22,1.126) if right else (-2.291,-2.738,1.083)),B.ease(g,454,478))
    v=list(fitted(G.RIM if right else G.RIML,angle))
    # Settle the board into the pads as both forearms approach horizontal.
    level=B.at([(462,0),(465,.62),(470,2.29),(476,3.93),(480,3.97)],g)[0] if right else B.at(
        [(462,0),(466,1.12),(472,2.81),(480,3.75),(487,3.52)],g)[0]
    v2=fitted(G.CARRY_R if right else G.CARRY_L,level)
    settle=B.ease(g,461,467)
    v=[a+(b-a)*settle for a,b in zip(v,v2)]
    if right:
        e.x+=.071*(B.ease(g,451,459)-B.ease(g,465,474))
        e=e.lerp(V((-1.825,-2.283,1.087)),B.ease(g,469,477))
    else:
        e.x-=.094*(B.ease(g,437,452)-B.ease(g,462,472))
    v[0]+=slide*(50 if right else 74)
    v[9]+=8*slide
    for j in (14,18,22,26):
        v[j]-=5*slide
    return from_prop(v,edge+.003*up,basis,e)

def after(g,side):
    if side=='R':
        pt=B.at([(483,-1.994,-2.221,1.01),(493,-1.816,-2.168,.968),(508,-1.783,-2.184,.827),(520,-1.836,-2.205,.908),(542,-1.778,-2.215,.812),(721,-1.79,-2.244,.817)],g)
        return hand(pt,(-.21,.573,.78),(-.48,.79,-.57),'relaxed',(-1.611,-2.409,1.107))
    pt=B.at([(487,-2.289,-2.397,1.024),(496,-2.265,-2.422,.967),(510,-2.249,-2.519,.891),(525,-2.35,-2.422,1.145),(544,-2.238,-2.351,.995),(721,-2.246,-2.406,.934)],g)
    return hand(pt,(.67,.69,.18),(-.51,.48,-1),'relaxed',(-2.193,-2.646,1.112))

def arm_pose(g,side,rig):
    if side=='R':
        if g<LIFT-1:return knife_hand(g,rig)
    else:
        if g<275:return waiting(g)
        if g<282:return blend(waiting(g),pick(g),B.ease(g,275,282))
        if g<=355:return pick(g)
        if g<359:return blend(pick(g),guide(g),B.ease(g,355,359))
        if g<430:return guide(g)
        if g<446:return blend(guide(g),carry(g,side),B.ease(g,430,443))
    end=B.HOLD[WHO,side][1]
    if g<=end:return carry(g,side)
    if g<end+8:return blend(carry(g,side),after(g,side),B.ease(g,end,end+8))
    return after(g,side)

def reach_correction(test,arm,pose,g):
    """Finish elevating the shoulder blade as the elbow extends. The default
    rig stops lifting the clavicle early, leaving the wrist short of the peel.
    Rotate the clavicle toward the goal and solve the forearm again, keeping
    the hand frame in world space. All deltas are baked back to the FK keys.
    """
    lift=B.at([(276,0),(286,3.7),(293,6.8),(298,10.7),(303,13.1),
        (306,12.8),(310,9.4),(314,10.9),(317,5.5),(320,5.4),(327,0)],g)[0]
    if lift<.001:return {}
    rig=test.rig
    A=rig.arms['L']
    test.q.pop(A['clav'],None)
    test._m.clear()
    w=hk._hand_resolve(test,'L',pose['hand_L'],arm.matrix_world.inverted())
    wr=w['wrist']
    ch=test.pos(A['clav'])
    q=(test.pos(A['upper'])-ch).rotation_difference(wr-ch)
    test.turn(A['clav'],Quaternion(q.axis,rad(lift)).to_matrix())
    test.q.pop(A['lower_tw'],None)
    test._m.clear()
    hk._ik2(test,A['upper'],A['upper_tw'],A['lower'],A['a0'],A['b0'],A['c0'],wr,w['pole'],(0,1,-.2))
    orientation=w['R'].to_matrix()@rig.rest3[A['hand']]
    test.orient(A['hand'],orientation)
    _,twist=test.q[A['hand']].to_swing_twist('Y')
    if abs(twist)>.03:
        test.local(A['lower_tw'],Quaternion((0,1,0),twist*.6))
        test.orient(A['hand'],orientation)
    return {A[k]:test.q.get(A[k],Quaternion()).copy()
        for k in ('clav','upper','upper_tw','lower','lower_tw','hand')}

def play(arm):
    turns={}
    hk.place(arm,ORIGIN,facing=90)
    rig=hk._rig(arm)
    load={"L":{},"R":{}}
    for f,g in B.frames():
        pose=body(g)
        pose.update(eyes(g,pose),face=act(g))
        for side in 'LR':
            pose['hand_'+side],pose['fingers_'+side]=goal(arm_pose(g,side,rig))
        # The rest axes on this rig mirror except for twist at CMC1.
        pose['fingers_R']['thumb'][2]*=-1
        hk.key(arm,f,ease='linear',**pose)
        # The split twist bones are not quite coaxial. Cancel the few mm
        # of drift they add by measuring the resulting FK at the actual grip.
        G0=hk._goals(arm)
        goals={side:pose['hand_'+side]['at'].copy() for side in 'LR'}
        for it in range(3):
            test,_,_=hk._solve(arm,rig,G0,f,24,fingers=False)
            corrections=reach_correction(test,arm,pose,g)
            if it==2:
                if corrections:turns[f]=corrections
                break
            for side in 'LR':
                actual=arm.matrix_world@test.point('wrist.'+side,rig.hand[side]['grip'])
                err=goals[side]-actual
                if .00005<err.length<.018:
                    pose['hand_'+side]['at']=pose['hand_'+side]['at']+err
        for side in 'LR':
            D=test.delta(rig.arms[side]['upper'])
            load[side][f]=D.transposed()@V((0.,0.,-1.))
    hk.bake_keys(arm,0,B.N+1)
    if turns:
        import craft
        # Match each corrected quaternion to the original hemisphere.
        # Read the curves directly, so the rest of the set need not
        # re-evaluate dozens of times during the build.
        keys={(fc.data_path,fc.array_index):fc for fc in craft.curves(arm)}
        for f,rotations in turns.items():
            for name,q in rotations.items():
                bone=arm.pose.bones[name]
                path=bone.path_from_id('rotation_quaternion')
                source=Quaternion([keys[path,j].evaluate(f) for j in range(4)])
                if source.dot(q)<0:q.negate()
                bone.rotation_quaternion=q
                bone.keyframe_insert('rotation_quaternion',frame=f)
    return load

def data():
    for attr in ('meshes','materials','images','actions','collections','shape_keys','node_groups','armatures','hair_curves','curves','objects','textures'):
        yield from getattr(bpy.data,attr)

def finish_names(before):
    for x in data():
        if x.as_pointer() not in before and not x.name.startswith(PREFIX):
            x.name=PREFIX+x.name
    bpy.context.view_layer.active_layer_collection=bpy.context.view_layer.layer_collection
    bpy.ops.object.select_all(action='DESELECT')

def build():
    coll=B.collection('TEAL')
    if B.STATE!='D':return
    before={x.as_pointer() for x in data()}
    arm=hk.make(NAME,spec())
    sub=bpy.data.collections[NAME]
    coll.children.link(sub)
    bpy.context.scene.collection.children.unlink(sub)
    P=hk.parts(arm)
    P['toigo_flats'].modifiers['Subdivision'].render_levels=0
    import region_teal_portrait as portrait
    portrait.make(arm,coll,P)
    import region_teal_hands as hands
    hands.make(arm,coll,P)
    import region_teal_likeness as portraiture
    portraiture.planes(P['body'])
    portraiture.wrists(arm,P['body'])
    portraiture.pigment(P['body'])
    load=play(arm)
    import region_teal_cloth as tailoring
    tailoring.make(arm,coll,P,load)
    import region_teal_finish as finishing
    finishing.make(P)
    hands.seat_handle(P["body"])
    finish_names(before)
