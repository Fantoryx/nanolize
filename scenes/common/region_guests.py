"""Neighbours across the seasons. These builders use GLOBAL film frame numbers.
The root armatures stay on a fixed bearing. The changing hips, turn and feet
in the performance are world-space targets, converted to that frame at bake.
"""
import os
import sys
from math import cos, sin, pi, radians as rad, sqrt
import bpy
from mathutils import Vector as V
import base as B
sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
import humankit as hk

PREFIX = 'GUESTS_'
GARDENER, HOST, GRAN = 'W_YELLOW','M_JUG','ELDER'
SEEDS = {GARDENER:82731,HOST:2916,GRAN:47099}
KNOT_STRANDS, CROP_STRANDS = 36200,31200
TEES = {GARDENER:'toigo_basic_tucked_t-shirt',HOST:'male_casualsuit06',GRAN:'toigo_fisherman_sweater'}
DENIM, SKIRT = 'toigo_wool_pants','toigo_long_full_skirt'
SHOES = {GARDENER:'shoes01',HOST:'shoes04',GRAN:'toigo_mj_cloth_shoes'}
UP = V((0,0,1))
DOWN = -UP
E = B.ease
AT = B.at
FAN_R = .11
FAN_PERIOD = 33.7
FAN_BINDINGS = 40
PITCHER_SEGMENTS = 84
TUMBLER_SEGMENTS = 56

def rgb(c):
    def lin(x):
        u=x/255
        return u/12.92 if u<.04045 else ((u+.055)/1.055)**2.4
    return tuple(lin(int(c[i:i+2],16)) for i in (0,2,4))

def material(n,c,r=.48,**args):
    m=bpy.data.materials.new(PREFIX+n)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*rgb(c),1)
    p.inputs['Roughness'].default_value=r
    for k,v in args.items(): p.inputs[k.replace('_',' ')].default_value=v
    return m

def attach(n,data,parent,mat=None):
    ob=bpy.data.objects.new(PREFIX+n,data)
    GROUP.objects.link(ob)
    if parent: ob.parent=parent
    if mat: data.materials.append(mat)
    return ob

def mesh(n,verts,faces,mat,parent=None,smooth=True):
    me=bpy.data.meshes.new(PREFIX+n)
    me.from_pydata(verts,[],faces)
    me.update()
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(faces))
    return attach(n,me,parent,mat)

def lathe(n,rz,m,o,segments=64,warp=None):
    vv=[]; ff=[]
    for row,(r,z) in enumerate(rz):
        for j in range(segments):
            a=2*pi*j/segments
            v=(r*cos(a),r*sin(a),z)
            vv.append(v if warp is None else warp(v,row,a))
            if row:
                i=(row-1)*segments+j
                k=(row-1)*segments+(j+1)%segments
                ff.append((i,k,k+segments,i+segments))
    ff.append(tuple(reversed(range(segments))))
    ff.append(tuple(range(len(vv)-segments,len(vv))))
    return mesh(n,vv,ff,m,o)

def tube(n,path,r,m,o,smooth=True):
    cu=bpy.data.curves.new(PREFIX+n,'CURVE')
    cu.dimensions='3D'
    cu.resolution_u=4
    cu.bevel_depth=r
    cu.bevel_resolution=2 if smooth else 0
    cu.use_fill_caps=True
    sp=cu.splines.new('BEZIER' if smooth else 'POLY')
    if smooth:
        sp.bezier_points.add(len(path)-1)
        for p,pt in zip(sp.bezier_points,path):
            p.co=pt[:3]
            p.handle_left_type=p.handle_right_type='AUTO'
            if len(pt)>3:p.radius=pt[3]
    else:
        sp.points.add(len(path)-1)
        for p,pt in zip(sp.points,path):p.co=(*pt[:3],1)
    return attach(n,cu,o,m)

def pitch_vessel():
    import region_guests_props
    return region_guests_props.pitcher()

def toast(g):
    x,y,d,z=walk_mark(GARDENER,g)
    u=E(g,397,409)
    p=V(AT([(235,-5.419,-1.137,.953),(246,-5.392,-1.136,1.017),
       (261,-5.359,-1.108,1.097),(270,-5.355,-1.115,1.132),(277,-5.364,-1.113,1.121),
       (299,-5.421,-1.131,1.015),(323,-5.442,-1.132,.98),(375,-5.413,-1.157,.936),
       (402,-5.398,-1.151,.943),(418,-5.191,-1.091,1.007),(439,-5.215,-.974,1.26)],g))
    dx,dy,h,bow,lean,side,tw=rise(g)
    a=rad(bow+lean*.47)
    # Carry the glass forwards with the shoulder as she rises over her feet.
    carry=V((x+dx,y+dy,h+.36-.29*(1-cos(a))+.014*cos(.104*g)))
    return p.lerp(carry+B.heading(d)*(.386+.49*sin(a))+B.heading(d+90)*.159,u)

def tumbler():
    import region_guests_props
    return region_guests_props.tumbler()

def fan(g):
    x,y,d,z=B.mark(GRAN,g)
    a=(g-245)*2*pi/FAN_PERIOD+.29*sin(.068*g)
    dip=E(g,536,555)-E(g,587,606)
    f=sin(a)*(1-.79*dip)
    p=V((x+.31-.062*dip,y+.102+.041*f-.049*dip,.887+.023*cos(a)-.133*dip))
    return B.tr(p)@B.rot('Z',-58+4*f)@B.rot('X',-8-15*f-29*dip)@B.rot('Y',6+5*cos(a))

def palm_fan():
    import region_guests_props
    return region_guests_props.palm_fan()

def appearance(w):
    common=dict(height=B.HEIGHT[w],seed=SEEDS[w],eyes='brown',subdiv=1,shoes=SHOES[w],face_strength=.47)
    if w==GARDENER:
        return dict(**common,age=28,sex='female',weight=.43,muscle=.57,bust=.39,
             ethnicity=dict(african=.56,caucasian=.22,asian=.22),skin_tone=1.10,
             hair=dict(style='top_bun',colour='black',strands=KNOT_STRANDS),
             face=dict(cheek_bones=.27,chin_width=-.15,cheek_volume=.27,mouth_width=.15,head_width=.1,nose_length=-.15,
                       eye_slant=-.014,eye_open=.116,brow_angle=.34,brow_height=.154,nose_width=-.16,upper_lip=.17),
             clothes=[TEES[w],DENIM])
    if w==HOST:
        return dict(**common,age=45,sex='male',weight=.59,muscle=.67,
             ethnicity='african',skin_tone=.71,hair=None,brow_colour='black',
             face=dict(cheek_bones=.24,head_width=.08,nose_width=.28,nose_tip=.36,nose_depth=-.22,nose_length=-.25,
                       nostrils=.26,nose_tip_width=.3,jaw_width=.39,
                       chin_forward=.27,neck_width=.48,brow_height=-.09,eye_bags=.31),
             clothes=[TEES[w]])
    return dict(**common,age=75,sex='female',weight=.54,muscle=.37,
             ethnicity=dict(african=.86,caucasian=.14),skin_tone=.83,
             hair=dict(style='curly',colour='grey',grey=.70,strands=CROP_STRANDS,length=.046,
                       curl=(.0058,2.6),lift=.47,recede=.28,clump=.94,frizz=.061),brow_colour='grey',
             face=dict(eye_open=-.17,eye_bags=.68,eye_fold=.21,brow_height=.16,nose_tip=.024,nose_depth=-.10,
                       chin_width=-.23,chin_height=-.20,cheek_volume=.162,jaw_width=-.27,jaw_drop=.037,double_chin=.31,cheek_inner=.07,
                       ear_lobe=.39,head_width=.108,cheek_bones=.068,mouth_corners=.03,upper_lip=-.22,lower_lip=-.16),clothes=[TEES[w],SKIRT])

def style(arm,w):
    parts=hk.parts(arm)
    shirt=parts[TEES[w]]
    def plain(ob,c,**kw):
        hk.restyle(ob,colour=rgb(c),keep_shading=0.,**kw)
    if w==GARDENER:
        plain(shirt,'D9A21F')
        plain(parts[DENIM],'2B3A55',pattern='denim')
        plain(parts[SHOES[w]],'C6BDA8')
    elif w==HOST:
        plain(shirt,'4A2A2A',part=0)
        plain(shirt,'3A2E28',part=1)
        plain(parts[SHOES[w]],'332922')
    else:
        plain(shirt,'7A2E2A',pattern='floral',scale=.055,colour2=rgb('D9BE98'))
        plain(parts[SKIRT],'51262C')
        plain(parts[SHOES[w]],'432A23')

# ---- goals (right and left always anatomical) ---------------------------------
def blinks(g,times):
    return max((E(g,t-2,t)-E(g,t+1,t+3.7) for t in times),default=0)

def pelvis(arm,world):
    # humankit defines hip offsets from the pelvis midpoint of the fitted person
    legs=hk._rig(arm).legs
    offset=arm.matrix_world.inverted()@V(world)-(legs['R']['a0']+legs['L']['a0'])*.5
    return offset.x,-offset.y,offset.z

def body_motion(arm,w,g,origin,xyz,az,bow,lean,side,twist):
    # quiet movement between task poses, phase locked to the full take
    breath=sin(.065*g+(SEEDS[w]%17)+.12*sin(.018*g))
    return dict(hips=pelvis(arm,xyz),turn=origin-az,bow=bow,lean=lean+.69*breath,
                side=side+.36*breath,twist=twist)

def sole_track(g,start,steps):
    # Each step ends in a completely stationary sole until the next lift.
    x,y,a=start
    z=0.;heel=0.
    for g0,g1,nx,ny,na,h in steps:
        if g<=g0: break
        u=E(g,g0,g1)
        x+=u*(nx-x); y+=u*(ny-y); a+=u*(na-a)
        t=max(0.,min(1.,(g-g0)/(g1-g0)))
        z=h*4*t*(1-t)
        heel=9.4*(h/.06)*4*u*(1-u)*(1.-.63*u)
        if g0==443:
            # The lead foot clears before the trail shoe sweeps around
            # the east side of the stool.
            x+=.178*4*u*(1-u)
    return dict(at=(x,y,z),dir=90-a,heel=heel)

def kneel(arm,s):
    # The trainer flexes over the tucked toes, laces pointing forwards.
    rig=hk._rig(arm)
    k=V((-1.365,-4.177,.050) if s=='R' else (-1.55,-4.264,.050))
    ld=rig.legs[s]
    dz=.110
    dy=sqrt((ld['c0']-ld['b0']).length**2-dz**2)
    target=k+V((.006,-dy,dz))
    foot=dict(at=(0,0,0),dir=90,heel=70,knee=k)
    r=hk._foot_resolve(rig,s,foot,arm.matrix_world.inverted())
    foot['at']=target-(arm.matrix_world@hk._foot_frame(rig,s,r)[0])
    return foot

def contact_pass(arm,w,f,kw):
    # Upper/lower twist bones on the fitted rig deviate slightly from the
    # central axes of the solver. Iterate the targets against the resulting FK.
    Mw=arm.matrix_world
    rig=hk._rig(arm)
    refs={}
    for s in 'RL':
        foot=kw['foot_'+s]
        ft=hk._foot_resolve(rig,s,foot,Mw.inverted())
        refs[s]=Mw@hk._foot_frame(rig,s,ft)[0]
        if 'knee' in foot:refs['knee'+s]=V(foot['knee'])
    for i in range(2):
        pose,_,_=hk._solve(arm,rig,hk._goals(arm),f,24.,fingers=False)
        for s in 'RL':
            # Never move a prop in response to the fingers.
            H=rig.hand[s]
            goal=kw['hand_'+s];bar=goal.get('wrap',0)
            part=goal.get('part','grip' if bar else 'palm')
            actual=Mw@pose.point(rig.arms[s]['hand'],H[part]+H['pn0']*(bar*.5))
            if not i:refs['hand'+s]=V(goal['at'])
            error=refs['hand'+s]-actual
            goal['at']=V(goal['at'])+error*min(1,.012/max(.001,error.length))
            fgoal=kw['foot_'+s]
            error=refs[s]-Mw@pose.pos(rig.legs[s]['foot'])
            if error.length<.086:
                fgoal['at']=V(fgoal['at'])+error
            if 'knee' in fgoal:
                error=refs['knee'+s]-Mw@pose.pos(rig.legs[s]['lower'])
                fgoal['knee']=V(fgoal['knee'])+error

def rake(g):
    # Index pads go through the loose top grains and pull a ridge to the west.
    p=V(AT([(84,-1.712,-3.86,.581),(94,-1.766,-3.828,.561),(99,-1.772,-3.795,.560),
          (102,-1.774,-3.845,.578),(105,-1.761,-3.952,.605),
          (107,-1.757,-3.98,.5614),(111,-1.757,-3.98,.5614),(113,-1.773,-3.928,.597),
          (116,-1.817,-3.841,.554),(119,-1.90,-3.801,.559),(121,-1.965,-3.777,.564),
          (123,-1.965,-3.829,.615),(127,-1.97,-3.90,.606),(136,-1.97,-3.895,.595)],g))
    sweep=E(g,113,117)-E(g,121,125)
    flex=AT([(89,.65),(99,1.),(104,.41),(110,.87),(116,.06),(120,.52),(124,.95),(129,.41)],g)[0]
    steer=AT([(84,.652),(99,.513),(105,.313),(110,.091),(114,.21),(117,.27),
              (121,.048),(126,-.076),(136,-.048)],g)[0]
    brace=E(g,101,106)-E(g,111,116)
    steer+=(.17-steer)*brace
    hand=dict(at=p,fingers=(steer,1,-.29+.24*brace),palm=(.14-.14*brace,-.235+.235*brace,-1),
              elbow=AT([(88,-1.917,-4.137,.672),(101,-1.902,-4.124,.684),
                 (110,-1.831,-4.323,.653),(116,-1.866,-4.162,.633),(120,-1.955,-4.194,.666),(125,-1.948,-4.229,.623)],g))
    fingers=dict(pose='open',index=[4+8*flex,8+14*flex,4+3*flex,2+4*sweep],
              middle=[-5+7*flex,6+20*flex,6+7*flex],
              ring=[-2+9*flex,9+20*flex,6+6*flex,-1-3*sweep],
              pinky=[1+6*flex,10+7*flex,9,-5-5*sweep],thumb=[-3,-6,14,6,7])
    # Sink into the brace knuckle by knuckle. The thumb stays along
    # the plank and the last two fingers trail the scoop on the way out.
    load=E(g,106,109)-E(g,110,113)
    rest=dict(index=[10+2*load,14,6,2],middle=[10+2*load,19,9],ring=[9,23,10,-.5],
              pinky=[19,18,8,-5],thumb=[-25,-8,15,2,3])
    for key,values in rest.items():
        fingers[key]=[a+(b-a)*brace for a,b in zip(fingers[key],values)]
    return hand,fingers

def press(g):
    p=V(AT([(84,-1.27,-3.98,.5609),(113,-1.27,-3.98,.5609),
       (115,-1.293,-3.902,.642),(117,-1.397,-3.797,.672),(120,-1.607,-3.658,.681),
       (122,-1.765,-3.701,.639),(125,-1.881,-3.747,.520),(126.6,-1.875,-3.736,.575),
       (128,-1.889,-3.746,.520),(130,-1.90,-3.749,.529),(134,-1.909,-3.742,.522)],g))
    u=E(g,113,123)
    rise=E(g,113,118)-E(g,119,125)
    lift=E(g,125,126.5)-E(g,126.5,128)
    angle=rad(AT([(113,-11.0),(116,-12),(118,-31),(120,-54),(122,-74),(125,-78),(128,-75),(135,-72)],g)[0])
    hand=dict(at=p,palm=(-.18*rise,-.15*rise,-1),fingers=(sin(angle),cos(angle),-.1*rise),
              elbow=AT([(84,-1.288,-4.26,.643),(109,-1.274,-4.248,.648),
              (114,-1.119,-4.18,.628),(117,-1.197,-4.062,.636),(120,-1.218,-3.77,.657),
              (125,-1.398,-3.876,.785),(132,-1.419,-3.881,.792)],g))
    seat=1-E(g,113,116)
    f=rise+.38*lift
    fingers=dict(pose='open',index=[3-18*u+14*f+7*seat,7-6*u+4*f+5*seat,3-2*u+seat,5.4],
                     middle=[4-16*u+18*f+11*seat,8-8*u+8*f+9*seat,4-3*u+3*seat],
                     ring=[7-16*u+15*f+8*seat,6-5*u+8*f+7*seat,6-5*u+seat,-5],
                     pinky=[10-18*u+16*f+4*seat,9-8*u+7*f+2*seat,5-4*u,-14+3*u],
                     thumb=[-27+12*rise,-12+8*rise,3,2+5*rise,5])
    # Put more weight onto the splayed index as the left hand comes
    # off the plank. Let the pinky curl clear of the soil on lift.
    weight=AT([(84,.18),(96,.65),(101,.93),(106,.51),(109,.33),(112,.78),(115,.0)],g)[0]
    support=dict(index=[7+4*weight,15,6,1.9],middle=[10+weight,22,8,.6],
                 ring=[11,18,9,-.7],pinky=[16,21,12,-5.8],thumb=[-24,-4,15,4,3])
    for key,vals in support.items():
        current=fingers[key]
        if len(current)<len(vals):current.append(0)
        fingers[key]=[a+(b-a)*seat for a,b in zip(current,vals)]
    fingers['index'][3]-=3.9*f
    fingers['ring'][3]+=4.*f
    fingers['pinky'][3]+=8.*f
    fingers['pinky'][1]+=12.*rise
    fingers['ring'][2]+=6.*rise
    return hand,fingers
 
def planting(arm,g,origin):
    x,y,d,z=B.mark(GARDENER,g)
    dx,dy,h,bow,lean,side,tw=AT([
       (84,.008,-.006,.419,30,13,2,-7),(96,0,-.009,.418,32.3,12.5,3,-8),
       (100,-.014,-.014,.413,33.8,12.8,3,-8),(104,-.010,-.004,.423,29,11,4,-6),
       (109,-.044,.022,.451,14,5,10,5),(112,-.049,.04,.459,14,6,10,7),
       (116,-.043,.064,.448,26,11,6,6),(120,-.063,.055,.444,35,13,5,6),
       (123,-.083,.053,.44,34,12,6,10),(125,-.091,.067,.448,36,13,7,15),
       (126.6,-.087,.057,.445,33,12,6,14),(128,-.091,.065,.447,36,13,7,15),
       (132,-.075,.046,.443,33,13,7,13),(137,-.072,.041,.441,31,14,6,12)],g)
    drop=AT([(84,.028),(96,.027),(104,.029),(109,.029),(111,.031),(113,.029),
             (116,.015),(121,.014),(123,.014),(125,.021),(128,.020),(134,.016)],g)[0]
    h-=drop
    kw=body_motion(arm,GARDENER,g,origin,(x+dx+.021*(1-E(g,112,120)),y+dy-.052*(1-E(g,104,110)),h),d,bow,lean,side,tw)
    L,lf=rake(g);R,rf=press(g)
    look=AT([(84,-1.93,-3.75,.53),(98,-1.981,-3.685,.528),(102,-2.13,-3.78,.865),
        # Measured from the eye centres as Livia lowers the plug.
        (104,-2.288,-3.796,1.157),(106,-2.282,-3.779,1.136),
        (110,-2.275,-3.758,1.096),(111,-2.274,-3.753,1.086),
        (113,-2.177,-3.757,.904),(115,-2.08,-3.702,.735),
        (119,-1.993,-3.697,.521),(128,-1.934,-3.684,.518),(133,-2.05,-3.70,.695)],g)
    smile=AT([(85,.13),(100,.07),(105,.42),(111,.88),(115,.7),(124,.34),(129,.38)],g)[0]
    lift=E(g,101,109)-E(g,112,118)
    # Lead the turn with the eyes, easing the chin through the change in
    # bearing while she listens, then looks back down at the root ball.
    yaw,chin=AT([(95,2,10),(100,1,6),(104,-1.6,5),(106,-3,7),
             (109,-3,5),(110,-1.6,4),(112,4.4,6),(114,7,10),(117,4,11),(121,2,10)],g)
    return dict(**kw,hand_L=L,hand_R=R,fingers_L=lf,fingers_R=rf,
            foot_L=kneel(arm,'L'),foot_R=kneel(arm,'R'),
            look=look,look_head=.57+.252*lift,head=(yaw+3.35*lift,chin-1.75*lift,-4+6.4*lift),
            face=dict(smile_teeth=.624*smile,smile_closed=.314*smile,brow_up=.14*lift,focus=.16*(1-lift),
                      jawOpen=.024*lift,browInnerUp=.246*lift,cheekSquintRight=.166*lift,
                      eyeSquintLeft=.19*lift,eyeSquintRight=.21*lift,
                      mouthDimpleLeft=.21*smile,mouthDimpleRight=.094*smile,
                      mouthUpperUpRight=.074*lift,mouthUpperUpLeft=.044*lift,browOuterUpLeft=.118*lift,
                      mouthSmileLeft=.081,cheekSquintLeft=.095*lift,
                      blink=max(blinks(g,[102,132]),.135*(E(g,105,111)-E(g,113,120)))))

def walk_mark(w,g):
    # Ease into the held mark at the far end of each retreat
    end=B.MARKS[w][-1][0]
    if g<end-5 or g>end+5:return B.mark(w,g)
    return tuple(sum(a)/11 for a in zip(*(B.mark(w,g+i) for i in range(-5,6))))

def rise(g):
    dx,dy,h,bow,lean,side,tw=AT([
        (236,0,0,.548,4,4,0,3),(252,0,0,.548,1,1,1,0),(270,0,0,.548,6,2,-2,-6),
        (291,0,0,.548,2,4,-1,2),(331,0,0,.548,8,4,-1,-3),(398,0,0,.548,5,5,0,0),
        (409,.01,-.01,.554,14,9,1,1),(419,.128,-.05,.611,27,12,3,3),
        (429,.193,-.11,.802,13,8,2,0),(439,.125,-.055,.861,2,3,0,1),
        (450,.064,-.013,.853,2,2,-2,-4),(465,0,0,.86,1,3,2,-2),(500,0,0,.868,3,1,0,0)],g)

    h+=.017*(1-E(g,411,426))
    dx+=AT([(421,0),(433,-.016),(440,.074),(446,.109),(450,.076),(457,-.028),
           (463,-.041),(471,.046),(475,.041),(484,-.043),(490,-.018),(494,.009),(499,0)],g)[0]
    h+=(AT([(426,0),(431,-.006),(435,-.032),(442,-.053),(449,-.026),
          (454,-.067),(460,-.041),(466,-.064),(473,-.039),(480,-.074),
          (486,-.052),(491,-.063),(495,-.035),(502,-.028)],g)[0])
    return dx,dy,h,bow,lean,side,tw

def seated_yellow(arm,g,origin):
    x,y,d,z=walk_mark(GARDENER,g)
    dx,dy,h,bow,lean,side,tw=rise(g)
    u=E(g,410,431)
    kw=body_motion(arm,GARDENER,g,origin,(x+dx,y+dy,h),d,bow,lean,side,tw)
    p=toast(g)
    start=V(AT([(235,-5.273,-.754,.5994),(395,-5.273,-.754,.5994),(406,-5.273,-.754,.6045),
             (414,-5.215,-.749,.606),(421,-5.154,-.746,.634)],g))
    hand=start.lerp(V((x+dx,y+dy,h))+B.heading(d-78)*(.262+.014*(E(g,431,436)-E(g,439,445)))+V((0,0,.032))+B.heading(d)*(.39*sin(rad(bow+lean*.4))),u)
    palm=V((-.37,-.064,-1)).lerp(B.heading(d+96),E(g,412,430))
    fingers=V((.99,-.042,-.37)).lerp(V((.08,-.157,-1)),E(g,413,431))
    elbow=V(AT([(237,-5.704,-1.132,.855),(246,-5.679,-1.169,.892),
               (261,-5.642,-1.192,1.012),(270,-5.614,-1.219,1.052),
               (277,-5.603,-1.223,1.027),(299,-5.665,-1.142,.866),(375,-5.671,-1.124,.826),
               (402,-5.642,-1.108,.829)],g))
    elbow=elbow.lerp(V((x+dx,y+dy,h))+B.heading(d+87)*.285+B.heading(d)*.09+V((0.,0.,.228)),E(g,396,427))
    return dict(**kw,
        foot_L=sole_track(g,(-5.24,-.832,96),[(430,441,-5.287,-.389,123,.049),
            (456,467,-5.49,.197,144,.053),(482,491,-5.612,.808,152,.045)]),
        foot_R=sole_track(g,(-5.438,-1.116,145),[(401,413,-5.342,-.959,136,.037),
            (443,454,-5.58,-.255,153,.059),(469,480,-5.753,.435,160,.052),
            (493,498,-5.812,.768,160,.024)]),
        hand_R=dict(at=p,axis=UP,palm=B.heading(d-109+29*u),wrap=.062,elbow=elbow),
        fingers_R=('grip',.062),
        hand_L=dict(at=hand,palm=palm,fingers=fingers,elbow_rel=(.52+.46*u,-.23+.20*u,-1.)),
        fingers_L=dict(curl=.029+.162*u,index=.100+.05*u,ring=.068+.099*u,
                       pinky=.122+.1*u,spread=2.1,thumb=[11.4-5.*E(g,397,414)+7*u,-8+7*u,4,4,6]),
        look=AT([(237,-3.962,-2.48,1.29),(248,-3.01,-2.5,1.595),(271,-3.156,-1.699,1.374),
            (279,-1.87,-2.54,1.598),(309,-2.35,-2.3,1.87),(365,-2.,-1.79,.89),
            (422,-2,-1.8,.95),(495,-2.91,-2.52,1.684),(526,-3.45,-2.2,1.12),(584,-4.7,-2.16,1.26),
            (641,-6.59,-2.49,1.17)],g),look_head=.72,head=(2,1,-3+4*u),
        face=dict(smile_teeth=AT([(232,.55),(259,.72),(272,.78),(321,.47),(500,.29),(523,.03),(548,.74)],g)[0],
                  blink=blinks(g,[243,318,413,474,530,621,711])))

def bearer(arm,g,origin):
    x,y,d,z=walk_mark(HOST,g)
    bow,lean,tw,side,dh=AT([(234,3,2,0,2,.016),(255,1,3,-3,1,.029),
       (263,4,2,-7,0,.041),(268,11,7,-14,1,.053),(271,15,9,-18,2,.058),
       (276,9,4,-12,1,.045),(286,2,2,1,-1,.025),(327,2,4,-5,1,.024),
       (385,1,1,-3,0,.029),(422,2,2,1,0,.023)],g)
    dx,dy,yaw=AT([(236,.026,-.017,5),(243,.012,-.006,6),
        (257,-.074,.063,10),(262,-.081,.083,11),(268,-.016,.006,4),
        (271,0,0,1),(277,-.041,.033,3),(286,-.073,.073,9),
        (328,-.066,.075,10),(363,-.041,.071,7),(411,0,0,0)],g)
    shift,load=AT([(320,0.,0.),(331,.024,.007),(339,.015,.015),(347,-.028,.003),(354,-.024,.017),
              (362,.037,.005),(368,.019,.019),(375,-.026,.004),(382,-.021,.021),
              (388,.034,.003),(395,.017,.019),(402,-.032,.006),(408,-.018,.014),
              (415,.025,.006),(423,0.,0.)],g)
    x+=dx+shift;y+=dy;dh+=load+.010*(E(g,358,365)-E(g,366,373))
    kw=body_motion(arm,HOST,g,origin,(x,y,1.027-dh),d+yaw,bow,lean,side,tw)
    R,L=[B.pitcher_grip(s,g) for s in 'RL']
    arc=E(g,261,270)-E(g,273,284)
    normal=V((.68,.73,0)).lerp(V((.9,.42,0)),arc)
    elbow=(x-.221,y-.031-.237*arc,1.08+.132*arc)
    return dict(**kw,
        foot_R=sole_track(g,(-3.82,-1.071,153),[(327,339,-3.802,-.701,155,.051),
            (356,367,-3.777,-.151,161,.056),(383,394,-3.812,.556,168,.053),(409,421,-3.849,1.057,166,.033)]),
        foot_L=sole_track(g,(-3.427,-.779,126),[(341,354,-3.453,-.396,129,.042),
            (369,381,-3.502,.315,144,.055),(396,407,-3.544,.956,153,.045)]),
        hand_R=dict(at=R,axis=UP,palm=normal,wrap=.022,elbow=elbow),
        hand_L=dict(at=L+DOWN*.0096,palm=(.02,.035,1),fingers=(.16-.68*E(g,238,254),-1,0),elbow=(x+.354,y-.107-.05*arc,1.068+.052*arc)),
        # Thumb stretches over the curve of the handle as the wrist turns.
        fingers_R=dict(index=[46,57,50,5],middle=[62,55,81,0],ring=[62,43,79,-4],pinky=[44,42,44,-9],
                       thumb=[-6,4.97-3.32*arc,24,4,10]),
        fingers_L=dict(pose='open',index=(0,14,8,4),middle=(-2,19,11,0),ring=(-2,17,10,-4),pinky=(-3,22,11,-9),thumb=(4,-5,3,5,9)),
        look=AT([(235,-2.91,-2.50,1.68),(259,-2.911,-2.48,1.669),(267,-3.046,-1.699,1.414),
                 (274,-2.895,-2.442,1.633),(288,-2.35,-2.3,1.87),(320,-1.93,-2.5,1.487),
                 (346,-2,-1.8,.9),(451,-2,-1.8,.89),(506,-3,-2.49,1.63),(527,-3.511,-2.18,1.11),
                 (583,-5.3,-2.52,1.56),(650,-6.6,-2.5,1.173)],g),
        look_head=.62,head=(-1,-3,2+2*E(g,262,271)-4*E(g,273,287)),
        face=dict(smile=.47+.34*(E(g,254,270)-E(g,280,308)),blink=blinks(g,[253,280,352,442,543,644])))

def elder(arm,g,origin):
    x,y,d,z=B.mark(GRAN,g)
    back=E(g,537,560)-E(g,586,605)
    facing=12.-6*back
    kw=body_motion(arm,GRAN,g,origin,(x,y,.551),facing,1-14*back,9-5*back,1+7*back,facing-d-6)
    hand=fan(g)
    concern=E(g,506,524)-E(g,525,542)
    laugh=E(g,529,547)-E(g,577,601)
    # Check the board, the carrier's face, then track the pear past her.
    gaze=V(AT([(233,-3.789,-2.77,1.243),(263,-3.8,-2.72,1.246),(275,-2.0,-2.5,1.68),
          (311,-2.35,-2.30,1.86),(388,-2.,-1.8,1.03),(491,-2.71,-2.52,1.61),
          (512,-3.1,-2.287,1.33),(526,-3.56,-2.07,1.118),(542,-3.884,-2.487,1.543),
          (565,-4.72,-2.089,1.26),(586,-5.3,-2.55,1.549),(621,-6.17,-2.476,1.07),
          (647,-6.59,-2.49,1.171)],g))
    watch=E(g,543,553)-E(g,574,586)
    if watch:
        pear=B.board(g+1).translation+V((-.014,.003,.079))
        gaze=gaze.lerp(pear,watch)
    return dict(**kw,foot_R=dict(at=(-4.349,-2.512,0),dir=69,knee=(-4.383,-2.56,.448)),
        foot_L=dict(at=(-4.675,-2.435,0),dir=91,knee=(-4.673,-2.502,.466)),
        hand_R=dict(at=hand.translation,axis=B.axis(hand,UP),palm=B.axis(hand,(-.866,-.50,0)),
                  wrap=.018,elbow=(x+.314,y-.18,.67)),
        fingers_R=('grip',.018),
        hand_L=dict(at=(-4.635-.019*back,-2.583-.018*back,.595+.0012*back),palm=(.068,-.16,-1),fingers=(.15,1,-.14),elbow=(x-.194,y+.081,.766)),
        fingers_L=dict(pose="open",index=[-1-2*back,3,3],middle=[4+2*back,6,4],ring=[-3,3,4],pinky=[-6-2*back,4,5],thumb=[-24+6*back,-8,4,4,3]),
        look=gaze,look_head=.872,head=(2*watch,1-1.7*watch,-4-5*back),
        face=dict(smile_closed=.31+.138*sin(g*.071)-.116*concern,smile_teeth=.47*laugh,
                  brow_up=.144*back+.18*concern,jawOpen=.108*concern+.074*laugh,
                  browInnerUp=.25*concern,cheekSquintLeft=.166*laugh,eyeSquintRight=.25*laugh,
                  eyeSquintLeft=.239*laugh,cheekSquintRight=.152*laugh,
                  mouthSmileRight=.065*back,mouthDimpleRight=.137*laugh,blink=max(blinks(g,[240,312,438,515,579,637]),.081+.08*laugh)))

def actor(w):
    arm=hk.make(PREFIX+w,appearance(w))
    coll=bpy.data.collections[arm.name]
    GROUP.children.link(coll)
    bpy.context.scene.collection.children.unlink(coll)
    style(arm,w)
    import region_guests_fabric
    region_guests_fabric.dress(arm,w)
    import region_guests_material
    region_guests_material.dye(arm,w)
    import region_guests_shoes as shoes
    shoes.fit(arm,w)
    import region_guests_skin
    region_guests_skin.complexion(arm,w)
    if w!=HOST: region_guests_skin.knot_coils(arm,w)
    first=85 if B.STATE=='B' else 237
    x,y,az,_=B.mark(w,first)
    hk.place(arm,(x,y),facing=90-az)
    fn=planting if B.STATE=='B' else {GARDENER:seated_yellow,HOST:bearer,GRAN:elder}[w]
    for f,g in B.frames():
        kw=fn(arm,g,az)
        hk.key(arm,f,**kw)
        contact_pass(arm,w,f,kw)
    hk.bake_keys(arm,0,B.N+1)
    if w==GARDENER and B.STATE=='B':
        import region_guests_hands as hands
        hands.plank_contact(arm)
    if w==GRAN:
        import region_guests_lap as lap
        lap.drape(arm)
    return arm

def build():
    global GROUP
    GROUP=B.collection('GUESTS')
    if B.STATE not in ('B','D'):return
    groups=['images','materials','shape_keys','actions','node_groups','armatures','meshes','hair_curves','curves','collections']
    keep={n:set(getattr(bpy.data,n)) for n in groups}
    people={}
    for w in (GARDENER,HOST,GRAN):
        if w in B.CAST[B.STATE]:people[w]=actor(w)
    if B.STATE=='D':
        import region_guests_props as P
        for who,grip in [(HOST,pitch_vessel()),(GARDENER,tumbler()),(GRAN,palm_fan())]:
            P.cushions(people[who],who,grip)
    for k,ids in keep.items():
        for d in set(getattr(bpy.data,k))-ids:
            if not d.name.startswith(PREFIX):d.name=PREFIX+d.name
    bpy.context.view_layer.active_layer_collection=bpy.context.view_layer.layer_collection
