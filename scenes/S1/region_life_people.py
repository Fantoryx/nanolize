"""Working galabeyas, wraps and the four performers' common anatomy.

The seated cut has the skirt pulled up over braced knees. On foot the hem
is driven by the legs with an independent, delayed cloth swing.
"""
from math import cos, exp, pi, sin, tau
from region_life_tools import (
    O, R, SIDES, T, V, X, Y, Z, along, circle, clamp, ease, hinge, pick, pulse,
    smooth_rows, swing,
)

ROLES=('teal','charcoal','chalk','flax')
SEATED=2
POLER=3
PELVIS=V((0,0,.924))
ATLAS=V((0,.011,1.482))
RIDER_ORIGIN=T((0,-.112,.556))
RIDER_STICK=V((.362,.261,1.173))


def place(pose,prefix,space,source):
    inverse=space.inverted()
    for key,value in source.items():
        pose[prefix+key]=space@value@inverse


def shoulder(s):
    a=V((.181*s,.003,1.362))
    b=a+V((.046*s,.041,-.302))
    c=b+V((.019*s,.168,-.279))
    return a,b,c


def leg(s):
    return V((.089*s,.005,.924)),V((.094*s,.036,.501)),V((.096*s,0,.084))


def face(m,role):
    # Skull, jaw and forehead in the same sections. Nose and brow catch the sun.
    profile=[(1.461,.038,.054,.067),(1.478,.032,.065,.084),
             (1.506,.018,.078,.093),(1.55,.017,.086,.103),
             (1.594,.011,.089,.102),(1.637,.004,.086,.093),
             (1.684,.001,.052,.067)]
    m.net([[(a*cos(t),y+b*sin(t),z) for t in circle(18)] for z,y,a,b in profile],
          'skin','head',cap=True)
    m.tube([(0,.112,1.596),(0,.121,1.568),(0,.138,1.544),(0,.125,1.539)],
           [.014,.012,(.017,.012),(.018,.01)],'skin','head',n=10)
    m.tube([(-.031,.118,1.515),(.003,.122,1.511),(.033,.116,1.515)],
           [.002,.006,.003],'crease','head',n=6)
    for s in SIDES:
        m.tube([(.011*s,.102,1.585),(.034*s,.107,1.595),(.062*s,.089,1.588)],
               [.008,.012,.008],'beard','head',n=7)
        m.ell((.037*s,.11,1.569),(.016,.006,.0065),'eye','head',n=9,k=5,rot=R(0,0,-s*.29))
        m.tube([(.018*s,.112,1.571),(.039*s,.113,1.574),(.055*s,.105,1.57)],
               [.005,.004,.003],'skin','head',n=7)
        m.tube([(.018*s,.113,1.567),(.036*s,.111,1.564),(.054*s,.102,1.569)],
               [.003,.003,.002],'skin','head',n=7)
        m.ell((s*.017,.121,1.541),(.011,.012,.008),'skin','head',n=8,k=5)
        m.ell((s*.014,.129,1.538),(.005,.005,.003),'crease','head',n=7,k=4)
        m.ell((.083*s,.018,1.544),(.016,.022,.032),'skin','head',n=10,k=5,rot=R(.25))
        if role==SEATED:
            m.tube([(.055*s,.091,1.567),(.073*s,.069,1.544),(.078*s,.038,1.51),
                    (.061*s,.043,1.49)],[.012,.019,.016,.01],'skin','head')
            m.tube([(.081*s,-.026,1.604),(.079*s,-.018,1.55),(.083*s,.021,1.504),
                    (.064*s,.069,1.467),(.027*s,.089,1.451),(0,.087,1.438)],
                   [.019,.014,.017,.021,.026,.021],'beard','head')
        m.tube([(.079*s,.037,1.559),(.074*s,.053,1.526),(.071*s,.06,1.506),
                (.055*s,.083,1.487),(.032*s,.094,1.471),(0,.099,1.468)],
                [.01,.012,.018,.018,.022,.024],'beard','head',n=9)
        for k in range(5):
            x=.009*k*s
            m.tube([(x,.112-.024*(k/5)**2,1.483),(x,.111-.018*(k/5)**2,1.46),
                    (x+.002,.11-.021*(k/5)**2,1.434+.012*k/5+.006*sin(k*3.61))],
                  [.009,.01,.002],'beard','head',n=5)
    m.tube([(-.043,.109,1.516),(0,.121,1.528),(.042,.112,1.517)],
           [.006,.009,.006],'beard','head',n=6)


def headwrap(m,role):
    # Wrapped folds alternately cross the brow high and low.
    tone='turban' if role==SEATED else ('linen' if role!=POLER else 'bone')
    m.ell((0,0,1.653),(.113,.134,.073),tone,'head',n=20,k=9,rot=R(.181,.124))
    m.tube([(-.086,-.044,1.66),(-.043,-.051,1.71),(.048,-.026,1.717),(.101,.023,1.682)],
           [.021,(.057,.021),(.047,.019),.023],tone,'head',n=12,ref=Y)
    for j in range(4):
        pts=[]
        for k in range(25):
            a=k*tau/24
            r=1-(j-1.3)**2*.046
            pts.append((.101*r*cos(a),.119*r*sin(a),
                  1.596+j*.024+.021*sin(a+.17*role)+.026*(1-j*.616)*cos(a)+.006*sin(3*a+.87*j)))
        m.tube(pts,(.022,.022 if j!=3 else .016),tone if j!=1 else 'bone','head',n=7,ref=Z)
    if role<2:
        # The north breeze carries them aft on the walkers' left.
        for j in range(2):
            rows=[]
            for k in range(14):
                u=k/13
                t=(1.21*u+.04+role*.38)*pi
                x=-.062-(.245-.082*role)*u-.095*j*u+.042*sin(t*1.3)
                y=-.084-u*(.347+.067*j)
                z=1.628-(.46-.11*j-.06*role)*u**.79+.025*sin(t*1.81)
                w=.061-.016*u
                rows.append([(x+v*w*cos(t),y+v*w*sin(t),z+.008*sin(v*4+t)) for v in (-1,-.5,0,.5,1)])
            m.net(rows,tone,[pick('head','flutter',ease(k/12)) for k in range(14)],loop=False)
            m.tube([a[-1] for a in rows],.005,'bone',[pick('head','flutter',ease(k/12)) for k in range(14)],n=5)
    else:
        pts=[(-.08,-.057,1.612),(-.072,-.106,1.516),(-.102,-.116,1.449),
                (-.111,-.11,1.382)]
        m.tube(pts,[.037,(.059,.026),(.067,.023),(.071,.012)],tone,'head',ref=X)
        if role==SEATED:
            # Short flap of cloth, tucked beside the neck.
            rows=[]
            for j in range(15):
                u=j/14
                x=.06+.049*u+.031*sin(u*5)
                y=-.062-.136*u+.022*sin(u*7)
                z=1.646-.296*u
                # The near end makes a half turn before slipping behind
                # the shoulder. It is folded over itself at the knot.
                w=.049+.018*sin(pi*u)
                rows.append([(x+a*w*cos(4.4*u)+.011*sin(5*a-u*7),
                         y+a*w*sin(4.4*u)+.013*sin(6*a+u*6),
                         z+.033*a-.021*a*a) for a in (-1,-.77,-.53,-.246,.01,.28,.59,.829,1.)])
            w=[pick('head','wrap',ease(j/12)) for j in range(len(rows))]
            m.net(rows,tone,w,loop=False)
            m.tube([r[0] for r in rows],.007,tone,w,n=5)
            m.tube([r[-1] for r in rows],.006,'bone',w,n=5)
            m.tube([(-.046,-.074,1.638),(.007,-.104,1.622),(.063,-.092,1.593),
                    (.088,-.045,1.633)],[(.03,.029),(.046,.034),(.043,.039),.032],
                    'bone','head',n=10,ref=X)


def robe(m,role):
    cloth=ROLES[role]
    seated=role==SEATED
    n=40 if seated else 36
    # z, half width, fore-aft radii, forward offset, fold amount
    profiles=[(.831,.221,.164,-.021,.021),(.884,.212,.16,-.026,.015),(.946,.185,.146,-.011,.01),
              (.976,.176,.147,-.009,.012),(1.008,.179,.142,-.008,.01),
              (1.032,.165,.135,-.013,.015),(1.074,.168,.129,-.003,.008),
              (1.122,.17,.129,.004,.015),(1.201,.169,.132,.006,.01),
              (1.259,.184,.135,.013,.011),(1.335,.209,.12,.002,.009),
              (1.376,.218,.104,-.01,.007),(1.41,.157,.094,-.014,.008),
              (1.435,.103,.078,-.004,.006),(1.451,.077,.064,.005,.004)]
    if seated:
        # Compression under the sit bones. The cloth between the two
        # thighs is carried by the seat even as the shoulders turn.
        profiles=[(.767,.191,.16,-.009,.007),(.778,.218,.177,-.012,.011),
                  (.816,.229,.184,-.02,.015)]+profiles
    else:
        hem=[.18,.117,0,.418][role]
        profiles=[(hem,.262,.239,-.055,.032),(hem+.024,.259,.237,-.055,.033),
                  (hem+.069,.254,.225,-.045,.031),(.553,.241,.219,-.032,.026),
                  (.674,.223,.192,-.029,.022),(.774,.218,.167,-.025,.02)]+profiles
    # Insert sections to carry oblique folds below the belt.
    dense=[]
    for a,b in zip(profiles,profiles[1:]):
        dense.append(a)
        if b[0]-a[0]>.073:dense.append(tuple((u+v)*.5 for u,v in zip(a,b)))
    profiles=dense+[profiles[-1]]
    rows=[]
    weights=[]
    for j,(z,rx,ry,y,fold) in enumerate(profiles):
        row=[]
        weight=[]
        for a in circle(n):
            phi=.74*role+z*1.36
            creases=(.92*sin(8*a+phi)+.57*cos(13*a-phi*1.8)+.27*cos(a*6+z*24)+.24*sin(a*3+z*34))
            r=fold*creases+.007*sin(2*a+z*33)*exp(-((z-1.)/.167)**2)
            if z>.706:r+=.006*sin(5*a-z*46+role)
            if not seated and z<.507:r+=.014*cos(8*a-3*z)
            p=V(((rx+r)*cos(a),y+(ry+r)*sin(a),
                  z+sin(3*a+phi)*fold*.39+.012*cos(2*a-z*8+role)))
            row.append(p)
            if not seated and z<1.14:
                # Drape across the advancing knee. The weights form a partition
                # of unity, including the triangular folds between the legs.
                side=clamp(.5+1.163*cos(a))
                m1=clamp((.51-z)/.366)
                m2=clamp((.894-z)/.384)-m1
                m3=clamp((1.141-z)/.258)-m1-m2
                weight.append({'hem1':m1*side,'hem-1':m1*(1-side),
                          'knee1':m2*side,'knee-1':m2*(1-side),
                          'pelvis':m3,'chest':1-m3-m2-m1})
            elif seated:weight.append(pick('seat','chest',ease((z-.846)/.143)))
            else:weight.append('chest')
        weights.append(weight)
        rows.append(row)
    m.net(rows,cloth,weights,cap=seated)
    if seated:
        # A folded length of plain cloth holds up the robe. A low tuck on
        # the left, two overlapping folds on the visible side.
        waist=[]
        for height in (0,.013,.046,.057,.072):
            row=[]
            for a in circle(32):
                r=.186+.008*cos(4*a)+.012*sin(a+height*33)+.006*sin(11*a)
                row.append((r*cos(a),-.012+.836*r*sin(a),
                         .967+height-.034*cos(a)+.018*sin(a*2+.468)-.009*sin(a*3-height*19)))
            waist.append(row)
        m.net(waist,['facing','sash','facing','sash'],'chest')
        for k in (0,3):
            m.tube(waist[k]+waist[k][:1],.008,'facing','chest',n=6)
        m.tube([(.109,.083,1.417),(.166,.094,1.351),(.174,.066,1.255),
                (.155,.069,1.149),(.164,.037,1.038)],
               [.018,.024,.021,.026,.019],cloth,'chest',n=9)
    if not seated:
        inside=[[(x*.983,y*.98,z+.006) for x,y,z in rows[0]],[(x*.97,y*.983,z+.074) for x,y,z in rows[0]]]
        m.net([rows[0]]+inside,cloth,[weights[0],weights[0],weights[0]],flip=True)
        # Applied repairs on and near a worn skirt hem.
        patch={'teal':'darn','charcoal':'slate','flax':'bone'}[cloth]
        start=[3,10,0,9][role]
        inds=[k%n for k in range(start,start+5)]
        patch_rows=[]
        for row in rows[:4]:
            patch_rows.append([(row[k][0]*1.018,row[k][1]*1.018,row[k][2]+.013*sin(k)) for k in inds])
        m.net(patch_rows,patch,[[w[k] for k in inds] for w in weights[:4]],loop=False)
        m.tube(rows[0]+[rows[0][0]],.009,patch,weights[0]+[weights[0][0]],n=5)
    # A shadow under the neck and standing collar with the placket partly open.
    m.tube([(0,.005,1.375),(0,.008,1.47),(0,.023,1.55)],
            [(.083,.072),.057,.054],'skin',['chest','chest','head'],n=14)
    m.net([[(.089*cos(t),.084*sin(t),z+.004*sin(t*4)) for t in circle(20)]
            for z in (1.417,1.46)],cloth,'chest',cap=False)
    m.tube([(0,.08,1.446),(.012,.113,1.389),(.019,.133,1.309),(.027,.146,1.244)],
           [.027,.013,.007,.004],'beard','chest',n=7)
    for s in SIDES:
        m.tube([(.036*s,.083,1.446),(.012+.022*s,.113,1.389),(.019+.017*s,.133,1.309),(.027,.146,1.244)],
               [.014,.015,.01,.008],cloth,'chest',n=7)


def arm(m,s,role):
    cloth=ROLES[role]
    tag=str(s)
    a,b,c=shoulder(s)
    high,low,hand=['upper'+tag,'forearm'+tag,'hand'+tag]
    # Gathered sleeves, a worn turned-back cuff on the herder and the poler.
    roll=.37 if role>1 else .73
    m.tube([a,a.lerp(b,.27),a.lerp(b,.67),a.lerp(b,.89),b,b.lerp(c,roll*.44),
            b.lerp(c,roll*.82),b.lerp(c,roll)],
           [.081,.093,.082,.086,.092,.081,.086,.076],
           cloth,[('chest',high,.57),high,high,(high,low,.172),(high,low,.5),low,low,low],n=15)
    m.ell(a,(.081,.085,.073),cloth,('chest',high,.44),n=14,k=7)
    cm='facing' if role==SEATED else ('bone' if role==POLER else cloth)
    m.tube([b.lerp(c,roll-.113),b.lerp(c,roll-.074),b.lerp(c,roll-.065),
            b.lerp(c,roll),b.lerp(c,roll+.025),b.lerp(c,roll+.043)],
            [.077,.089,.091,.084,.087,.081],[cloth,cm,cm,cloth,cm],low,n=15)
    # Slack on the inside of the elbow.
    m.tube([a.lerp(b,v) for v in (.715,.755,.809,.847,.888,.918)],
           [.078,.086,.089,.08,.09,.081],cloth,[high,high,high,high,(high,low,.17),(high,low,.2)],n=13)
    m.tube([b,b.lerp(c,.4),b.lerp(c,.731),c],[.052,.047,.032,.029],'skin',low,n=12)
    palm_mesh(m,c,s,role,hand)


def palm_mesh(m,c,s,role,w):
    if role==SEATED and s<0:
        # The loose hand flattens over the withers, fingers pointing forward.
        m.ell(c,(.05,.076,.03),'skin',w,n=12,k=6)
        for k in range(4):
            x=(k-1.5)*.021
            m.tube([c+V((x,.036,0)),c+V((x,.081,-.014)),
                    c+V((x+.005,.112-.007*abs(k-1),-.043))],
                   [.014,.012,.008],'skin',w,n=7)
        m.tube([c+V((.031,0,0)),c+V((.069,.033,-.013)),c+V((.074,.059,-.021))],
            [.019,.017,.01],'skin',w,n=7)
    elif role==SEATED or role==POLER or (role==0 and s>0):
        # Gripping fingers curl around the wood or the short bight of lead.
        r=.026 if role!=POLER else .039
        m.ell(c+V((s*(r-.004),-.018,0)),(.025,.043,.057),'skin',w,n=14,k=8)
        m.ell(c+V((0,-r,.009)),(.038,.023,.046),'skin',w)
        for k in range(4):
            z=.034-k*.022
            m.tube([c+V((s*x,y,z+d)) for x,y,d in [(r,-.013,.003),(r,.015,.002),
                         (r*.39,r+.002,0),(-r*.51,r-.001,-.004),(-r,.008,-.009)]],
               [.014,.014,.013,.012,.01],'skin',w,n=7)
        m.tube([c+V((s*x,y,z)) for x,y,z in [(-.01,-.023,.012),(-r-.006,-.02,.032),
                      (-r-.007,.002,.04),(-r+.002,.026,.03)]],
               [.023,.022,.016,.013],'skin',w,n=9)
    else:
        m.ell(c,(.032,.047,.067),'skin',w,n=12,k=6)
        m.ell(c+V((-.029*s,.018,.017)),(.019,.037,.028),'skin',w,n=8,k=5)
        for k in range(4):
            y=(k-1.5)*.021
            m.tube([c+V((0,y,-.035)),c+V((-.004*s,y,-.071)),
                          c+V((-.019*s,y,-.099+.009*abs(k-2)))],
                          [.013,.011,.008],'skin',w,n=6)


def riding_skirt(m,s):
    """A single layer of the tucked robe falling over each braced knee."""
    cloth=ROLES[SEATED]
    w='seat'
    h=.018*s
    rows=[]
    # The radial folds have a long pitch on top of the knee. Short diagonal
    # gathers point up from the low side of the hem, towards the inner thigh.
    sections=[(.421,.123,.425,.081,.103),(.417,.124,.446,.093,.114),
        (.413,.129,.462,.099,.125),(.412,.136,.483,.093,.126),
        (.414,.148,.512,.088,.119),(.411,.165,.56,.088,.118),
        (.405,.203,.607,.101,.13),(.402,.214,.627,.105,.132),
        (.395,.22,.651,.103,.143),(.38,.232,.694,.114,.151),
        (.372,.224,.718,.12,.152),(.36,.205,.743,.113,.166),
        (.338,.181,.775,.121,.184),(.319,.155,.808,.129,.197),
        (.285,.119,.84,.131,.196),(.254,.101,.867,.125,.202),
        (.189,.049,.904,.128,.188),(.153,.018,.944,.121,.157),
        (.094,-.008,.976,.094,.131)]
    for x,y,z,wx,wy in smooth_rows(sections):
        row=[]
        for a in circle(40):
            phi=a+.568*z+.682*s
            out=cos(a)
            side=sin(a)
            lower=exp(-((z-.522)/.139)**2)
            # A long tension fold over the kneecap runs obliquely into
            # shorter compressed folds behind the calf.
            fold=6*a+1.04*s-4.87*z+.46*sin(8*z+a*2)
            crease=.016*cos(fold)*(.538+.46*lower)
            crease+=.011*sin(9*a+6*z+s)+.007*cos(4*a+z*12)
            crease+=.022*cos(3*a+z*32+.92*sin(3*a))*exp(-((z-.72)/.132)**2)
            crease+=.013*cos(a*4+z*63+4*side)*max(0,-side)
            dz=-.024*out+.015*sin(phi*2-13*z)+.017*sin(a*3-z*11)
            dz+=.043*side*exp(-((z-.483)/.154)**2)-.014*side*side
            row.append((s*(x+(wx+crease)*out),y+(wy+crease)*side,z+h+dz))
        rows.append(row)
    # Worn, turned hem. Pin each knee to the side and let the calf
    # follow the animal's roll with a small delay.
    cuff='ankle'+str(s)
    wt=[pick(cuff,w,ease((row[0][2]-.406)/.267)) for row in rows]
    tones=['facing','facing','bone','facing']+[cloth]*(len(rows)-5)
    m.net(rows,tones,wt,cap=True,flip=s<0)
    # Narrow facing on the turned-under edge.
    m.tube(rows[0]+[rows[0][0]],.007,'facing',wt[0],n=6)
    # Fuller calf, tension along the tendon, ankle and slightly turned out foot.
    m.tube([(.406*s,.181,.574),(.411*s,.156,.493),(.423*s,.123,.402),
            (.425*s,.079,.333),(.426*s,.081,.289+h),(.419*s,.086,.254+h)],
            [(.052,.071),(.059,.073),(.054,.064),(.043,.052),(.037,.039),.037],
            'skin',[(cuff,w,.68),(cuff,w,.19),cuff,cuff,cuff,cuff],n=14)
    shoe=m.local(T((.419*s,.086,.254+h))@R(-.319+s*.063,s*.12,-.184*s))
    foot(shoe,O,s,cuff,False)
    # Heel and arch, closing the angle of the ankle against the wet ribs.
    shoe.tube([(0,-.012,.035),(0,-.015,-.022),(0,-.011,-.057),
               (0,.023,-.061),(0,.08,-.049),(0,.139,-.059)],
              [.037,.047,.042,.041,.038,(.055,.03)],'skin',cuff,n=9)
    shoe.ell((.039*s,-.005,.013),(.012,.022,.019),'skin',cuff,n=9,k=6)


def foot(m,ankle,s,name,sole=True):
    shoe=m.local(T(ankle)@R(0,0,-.107*s))
    shoe.ell((0,-.01,-.029),(.046,.057,.047),'skin',name,n=10,k=6)
    shoe.ell((0,.081,-.048),(.051,.118,.031),'skin',name,n=10,k=5)
    if sole:
        shoe.ell((0,.065,-.078),(.055,.139,.012),'jaw',name,n=10,k=4)
        shoe.tube([(-.049,.076,-.071),(0,.074,-.014),(.049,.09,-.07)],[.012,.017,.013],'jaw',name,n=6)
    else:
        for j in range(5):
            shoe.ell(((j-2)*.02*s,.184-.007*j,-.052),(.014-.001*j,.038-.003*j,.018-.001*j),'skin',name,n=7,k=4)


def standing_leg(m,s,role):
    a,b,c=leg(s)
    high,low,sole=['thigh'+str(s),'shin'+str(s),'foot'+str(s)]
    # Above mid-thigh the loose outer garment is the visible skin.
    m.tube([a.lerp(b,.59),a.lerp(b,.74),a.lerp(b,.889),b,b.lerp(c,.32),b.lerp(c,.76),c],
           [.048,.051,.054,.057,.059,.039,.034],'skin',
           [high,high,high,(high,low,.58),low,low,low],n=10)
    foot(m,c,s,sole,role!=POLER)


def person(m,role):
    robe(m,role)
    face(m,role)
    headwrap(m,role)
    for s in SIDES:
        arm(m,s,role)
        if role==SEATED:riding_skirt(m,s)
        else:standing_leg(m,s,role)


def reach(pose,s,target,guide,hand=None):
    a,b,c=shoulder(s)
    root=pose['chest']@a
    elbow=hinge(root,target,(b-a).length,(c-b).length,guide)
    pose['upper'+str(s)]=along(a,b,root,elbow)
    lower=along(b,c,elbow,target)
    pose['forearm'+str(s)]=lower
    pose['hand'+str(s)]=T(target)@(hand if hand is not None else lower.to_3x3().to_4x4())@T(-c)


def plant(pose,s,target,angle=0.):
    a,b,c=leg(s)
    hip=pose.get('pelvis',pose['chest'])@a
    k=hinge(hip,target,(b-a).length,(c-b).length,Y+X*.069*s)
    pose['thigh'+str(s)]=along(a,b,hip,k)
    pose['shin'+str(s)]=along(b,c,k,target)
    pose['foot'+str(s)]=swing(c,angle,move=target-c)


def skirt_tracks(p,s,h,drag):
    a,b,c=leg(s)
    knee=p['shin'+str(s)]@b
    shift=p['foot'+str(s)]@c-c
    p['hem'+str(s)]=T((shift.x*.86,shift.y*.79+drag,shift.z*.75+.026*h))
    p['knee'+str(s)]=T((knee.x-b.x,.923*(knee.y-b.y),knee.z-b.z))


def herder(m):
    man=m.local(RIDER_ORIGIN,'rider.')
    person(man,SEATED)
    # Palm-thick at the hand, peeled to yellow ochre in patches.
    z=(-.224,-.133,-.073,-.046,.061,.092,.441,.82,1.027)
    man.tube([RIDER_STICK+V((.014*sin(k),.006*cos(k),v)) for k,v in enumerate(z)],
             [.012,.014,.016,.019,.016,.015,.014,.012,.009],
             ['oak','worn','jaw','jaw','oak','worn','oak','worn'],'crook',n=9)


def in_saddle(pose,f,phase):
    q=tau*phase
    # In the rider's coordinates, hips tied to the moving back, shoulders resist roll.
    seat=RIDER_ORIGIN.inverted()@pose['chest']@RIDER_ORIGIN
    chest=seat@swing(PELVIS,-.095-.039*cos(q-.491),-.039*sin(q+.214),-.118+.073*sin(q*.5))
    tilt=.025+.061*sin(q*.5+.23)-.114*pulse(f,647,17,24)
    turn=-.254-.883*pulse(f,662,23,32)-.431*pulse(f,697,16,22)
    head=chest@swing(ATLAS,tilt,.047*sin(q-.23),turn)
    p={'seat':seat,'chest':chest,'head':head}
    for s in SIDES:
        brace=.051*sin(q-.316*s)+.131*s*pulse(f,666,16,22)
        p['ankle'+str(s)]=seat@swing((.399*s,.215,.654),brace,.045*cos(q+.4),-.043*s)
    p['wrap']=head@swing((.079,-.095,1.53),.18*sin(.182*f)+.19*pulse(f,654,8,23),
                          .132*cos(.218*f),-.126+.102*cos(.328*f))
    left=seat@V((-.108,.347,.821))
    reach(p,-1,left,V((-.7,-.55,-.5)),R(.26,-.167,.281))
    urge=pulse(f,678,19,31)
    palm=chest@(RIDER_STICK+V((.013,.054+.066*urge,.046+.024*cos(q-.428)+.097*urge)))
    angle=-.359-.398*urge-.212*pulse(f,631,18,16)+.052*sin(q-.562)
    rot=R(angle,.053,-.138)
    reach(p,1,palm,V((.432,-.47,-.898)),rot)
    p['crook']=T(palm)@rot@T(-RIDER_STICK)
    place(pose,'rider.',RIDER_ORIGIN,p)
