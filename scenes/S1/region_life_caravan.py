"""The two dromedaries on the crest and their walkers. Motion is solved in a
travelling frame based on camel_pos. The rest animal has its own local slope.
"""
import random
import base
from math import atan, atanh, cos, cosh, exp, pi, sin, sinh, sqrt, tau
from mathutils import Matrix
from region_life_tools import (
    O, R, SIDES, Skin, T, V, X, Y, Z, along, circle, clamp, ease, ground,
    install, mix, pick, pulse, slope, smooth_rows, step_arc, swing, ungulate, world,
)
from region_life_people import person, shoulder, leg, place, reach, plant, skirt_tracks, PELVIS, ATLAS

SEED=761
FULL_RATE=(220,334)
PACK_SIDES=(-1,1)
CAMEL_SPEED=1.12
PACE=38.1
LINE_LENGTH=3.
LINKS=22
HALTER=V((0,2.098,1.983))
KNEEL_AZ=55.
# Travel space offsets. The shorter guide is a little further along the crest.
WALKERS=((-1.015,4.399,1.016,27.13),(.865,5.081,.954,25.42))
SCAPULA=V((0,.791,1.44))
SKULL=V((0,1.781,2.109))
SECTIONS=[(-1.055,.051,1.26,1.558),(-1.005,.172,1.142,1.653),(-.925,.252,1.069,1.687),
        (-.792,.322,1.034,1.739),(-.629,.36,1.036,1.815),(-.499,.383,.971,1.878),
        (-.326,.407,.923,2.022),(-.091,.418,.914,2.151),(.051,.406,.917,2.135),
        (.237,.396,.953,1.994),(.385,.382,.97,1.889),(.521,.353,.991,1.835),
        (.651,.319,1.029,1.849),(.789,.283,1.077,1.815),(.928,.238,1.121,1.684),
        (1.032,.135,1.194,1.532),(1.061,.068,1.302,1.449)]
HEIGHTS=base.spline(SECTIONS)


def walker_space(i):
    x,y,height,period=WALKERS[i]
    return T((x,y,0))@Matrix.Scale(height,4)


def guides(m):
    for i in range(len(WALKERS)):
        person(m.local(walker_space(i),'guide%d.'%i),i)


def march(pose,i,f,center):
    x,y,size,period=WALKERS[i]
    phase=f/period+(.422,.029)[i]
    theta=tau*phase
    shift=V((x,y,0))
    az=base.CARAVAN_AZ
    ground_here=lambda v:ground(shift+v*size,az,center,base.desert_z)/size
    level=ground_here(O)
    # The body settles after heel contact, and is highest at mid-stance.
    shift_z=level-.041-.022*cos(2*theta-.977)
    shift_x=.033*cos(theta-1.91)
    step=period*CAMEL_SPEED/(base.FPS*size)
    sites={}
    # Place both feet first. Rotate about the contacting end of the sole and
    # solve the highest reachable pelvis position on the actual slope.
    for s in SIDES:
        t=(phase+(.5 if s<0 else 0))%1
        ystep,h,u=step_arc(t,step,.62)
        a,b,c=leg(s)
        phi=-.61*pulse(t,.645,.159,.192)+.191*(pulse(t,.984,.081,.081)+pulse(t,-.016,.081,.081))
        support=V((0,mix(-.055,.184,ease((.044-phi)/.113)),-.086))
        lift=h*(1.62-.62*h)
        v=c+V((s*.01*h,ystep,.077*lift))
        v.z+=ground_here(v)-.006
        grade=slope(v,ground_here)
        rotation=grade@R(phi)
        v+=grade@support-rotation@support
        sites[s]=(v,rotation,h,t)
        delta=(swing(PELVIS,0,0,.151*cos(theta-.473),(shift_x,0,0))@a)-v
        limit=(b-a).length+(c-b).length
        maximum=sqrt(max(.02,limit**2-delta.x**2-delta.y**2))-delta.z-.007
        # Round the constraint when transferring weight to the other leg.
        shift_z=.5*(shift_z+maximum-sqrt((shift_z-maximum)**2+.000256))
    gait=swing(PELVIS,-.071-.02*sin(2*theta),-.052*cos(theta-1.74),-.094*cos(theta-.43),
                  (shift_x,.009*sin(theta*2),shift_z))
    pelvis=swing(PELVIS,0,0,.151*cos(theta-.473),(shift_x,0,shift_z))
    check=pulse(f,304,23,24) if i==0 else 0.
    # The guide glances back, turning shoulder and elbow with the head.
    gait=gait@swing(PELVIS,.028*check,-.04*check,-.243*check)
    head=gait@swing(ATLAS,-.106+.027*cos(2*theta+.78)+.124*check,.03*cos(theta-1.95),
                   -.16*cos(theta*.162+i*3)+(-1.142*check if i==0 else .176+.27*pulse(f,291,19,24)))
    p={'chest':gait,'pelvis':pelvis,'head':head,'flutter':head@swing((-.052,-.085,1.614),
        .141*sin(.448*f+3.91*i),.241*sin(.246*f+1.1*i),.13*sin(.311*f+i))}
    grip=None
    for s in SIDES:
        v,rotation,h,t=sites[s]
        plant(p,s,v)
        p['foot'+str(s)]=T(v)@rotation@T(-leg(s)[-1])
        # The lower edge trails the advancing shin, and lifts off the toe.
        drag=.018*cos(t*2*pi+.454)
        skirt_tracks(p,s,h,drag)
        carry=(i==0 and s==1)
        if carry:
            give=pulse(f,307,45,42)
            hand=gait@V((.362+.06*give,.012+.063*sin(theta)-.117*give,
                         .942+.058*cos(theta+.83)+.149*give))
            grip=walker_space(i)@hand
            reach(p,s,hand,V((.083,-1.,-.478)),R(.49,.135,.03))
        else:
            arm=-.412*cos(tau*t+.172)+.127
            a,b,c=shoulder(s)
            hand=gait@(a+R(arm)@V((.084*s,.024,-.59)))
            reach(p,s,hand,V((s*.37,-1.,-.135)))
    place(pose,'guide%d.'%i,walker_space(i),p)
    return grip


def lead_curve(clip,palm):
    """Catenary of measured length between unequal-height moving supports."""
    dx=palm-clip
    span=(dx.x**2+dx.y**2)**.5
    ratio=sqrt(max(0,LINE_LENGTH**2-dx.z**2))/span
    lo,hi=.001,4.
    for k in range(19):
        q=(hi+lo)/2
        if sinh(q)/q<ratio:lo=q
        else:hi=q
    a=span/(2*q)
    x0=span*.5-a*atanh(dx.z/LINE_LENGTH)
    out=[]
    for j in range(LINKS+1):
        v=j/LINKS
        p=clip+v*dx
        if ratio>1:
            p.z=clip.z+a*(cosh((span*v-x0)/a)-cosh(x0/a))
        out.append(p)
    return out


REST_LINE=lead_curve(HALTER,V((-.618,4.339,1.006)))


def lead(m):
    w=['cord%02d'%k for k in range(LINKS+1)]
    m.tube(REST_LINE,[.026 if k in (0,LINKS) else .019 for k in range(LINKS+1)],'harness',w,n=8)
    m.tube([REST_LINE[0]+V((-.036,0,-.141)),REST_LINE[0],REST_LINE[1]],
           [.013,.034,.019],'hemp',[w[0],w[0],w[1]],n=9)
    # Short free tail folded back into the leading hand.
    p=REST_LINE[-1]
    m.tube([p,p+V((.048,.042,-.073)),p+V((.07,.04,-.162)),p+V((.053,.019,-.284))],
           [.019,.016,.015,.02],'rope',w[-1],n=8)


def camel_body(m,kneel):
    coat='umber' if kneel else 'gold'
    def shape(i,a,p):
        x,y,z=p
        q=-sin(a)
        # Taper to a single hump. Keep the volume of the chest down between the forelegs.
        x*=1.-.32*max(0.,q)**2*exp(-((y+.11)/.566)**2)+.044*cos(9*y+q*2.5)
        z+=.021*cos(a*7+y*7)*exp(-((y-.66)/.22)**2)
        return V((x,y,z))
    m.loft(smooth_rows(SECTIONS),coat,'back',n=26,warp=shape)
    long_neck(m,kneel)
    camel_tail(m,kneel)


def long_neck(m,kneel):
    """Rolling cross sections from brisket to poll.

    The dorsal crest follows the inner curve of the S. The short mane and
    loose curls under the throat grow from these same weighted sections.
    """
    coat='umber' if kneel else 'gold'
    p=[(.678,1.464,.218,.273),(.796,1.407,.225,.293),
       (.921,1.383,.214,.286),(1.096,1.325,.182,.235),
       (1.251,1.304,.159,.205),(1.356,1.342,.148,.182),
       (1.465,1.424,.144,.178),(1.561,1.563,.131,.17),
       (1.632,1.733,.12,.151),(1.698,1.914,.112,.146),
       (1.761,2.057,.119,.13),(1.828,2.127,.083,.103)]
    p=smooth_rows(p,3)
    pts=[V((0,y,z)) for y,z,rx,ry in p]
    weights=[pick('back','neck',ease((y-.781)/.428)) if y<1.26 else
             pick('neck','nape',ease((z-1.411)/.522)) for y,z,a,b in p]
    def on_skin(j,t):
        c=pts[j]
        _,y,z=c
        tangent=(pts[min(len(pts)-1,j+1)]-pts[max(0,j-1)]).normalized()
        v=tangent.cross(X)
        r,h=p[j][2:]
        # Longitudinal muscles disappear under the cheeks. The crease and
        # ridge each side turn outward as the lower neck hangs on the chest.
        q=sin(t)
        side=(1+.073*cos(11*q+.67*z)*exp(-((z-1.593)/.51)**2))
        side*=1+.047*sin(6*t+8*y-3*z)+.022*cos(9*t+7*z-4*y)
        depth=1+.026*cos(t*6+5*z)-.022*cos(t*5+4*y)
        return c+X*r*cos(t)*side+v*h*q*depth
    m.net([[on_skin(j,t) for t in circle(30)] for j in range(len(p))],coat,weights,cap=True)
    rng=random.Random(SEED+int(kneel))
    # Trim curls to small broken groups that catch a raking light.
    for j in range(4,len(p)-3):
        for i in range(13):
            a=pi*(1.5+rng.uniform(-.18,.18)) if i<4 else pi*(.5+rng.uniform(-.266,.266))
            if j>20 and i>=3 and rng.random()>.3:continue
            u=rng.uniform(.03,.99)
            root=on_skin(j,a).lerp(on_skin(j+1,a),u)
            normal=(root-pts[j].lerp(pts[j+1],u)).normalized()
            if i<4:
                length=rng.uniform(.021,.061)
                end=root+V((.013*cos(j),-length*.273,-length*.864))
            else:
                length=rng.uniform(.019,.068)*(.66+.38*exp(-((j-12)/7)**2))
                end=root+V((rng.uniform(-.017,.021),-.39*length,-length))
            mid=root.lerp(end,.48)+normal*.008
            r=rng.uniform(.004,.011)
            m.tube([root-normal*.012,root,mid,end],
                [(r*.81,r*.55),(r,r*.59),(r*.621,r*.39),(.002,.001)],
                'mane' if not kneel and rng.random()<.26 else coat,
                weights[j if u<.6 else j+1],n=5)


def camel_tail(m,kneel):
    # A long hanging switch in stride. At rest it bends to lie across
    # the slope to the animal's left.
    if kneel:
        inv=rest_space().inverted()
        pts=[(0,-.861,1.632),(0,-.998,1.51),(-.041,-1.062,1.268)]
        for x,y,h in [(-.092,-1.137,.087),(-.196,-1.183,.069),
                      (-.249,-1.188,.053),(-.334,-1.169,.03),(-.46,-1.089,.023)]:
            pts.append(inv@V((x,y,knee_height(x,y)+h)))
        m.tube(pts,[.054,.051,.039,.033,.041,.053,.038,.021],
               ['umber']*4+['beard']*3,['back']*4+['tail']*4,n=12)
    else:
        p=[(0,-.872,1.66),(0,-.999,1.542),(.02,-1.066,1.414),
           (.033,-1.115,1.222),(.066,-1.161,1.049),(.101,-1.164,.971),
           (.106,-1.164,.882),(.086,-1.155,.79),(.041,-1.134,.692)]
        m.tube(p,[.057,.049,.041,.03,.032,.041,.049,.037,.009],
            ['gold']*4+['jaw']*4,['back','back',('back','tail',.59)]+['tail']*6)
        rng=random.Random(SEED-14)
        for j in range(13):
            a=rng.uniform(0,tau)
            root=V(p[5])
            m.tube([root,V(p[6])+V((.04*cos(a),.037*sin(a),0)),
                V(p[7])+V((.051*cos(a+.4),.046*sin(a+.4),0)),
                V(p[8])+V((.048*cos(a+.56),.054*sin(a+.56),rng.uniform(-.048,.063)))],
                [.009,.016,.014,.002],'jaw','tail',n=5)


def camel_face(m,kneel):
    coat='umber' if kneel else 'gold'
    mouth='jaw' if not kneel else coat
    m.loft(smooth_rows([(1.673,.039,2.048,2.188),(1.743,.104,2.017,2.24),
                     (1.816,.131,1.994,2.264),(1.916,.129,1.987,2.24),
                     (2.035,.112,2.044,2.18),(2.182,.091,2.035,2.144),
                     (2.237,.077,2.036,2.13),(2.264,.046,2.064,2.116)]),coat,'head',n=20)
    m.loft([(1.841,.096,2.017,2.103),(1.902,.116,1.981,2.065),
            (2.047,.088,1.979,2.059),(2.209,.082,1.984,2.04),
            (2.246,.056,1.992,2.019)],mouth if kneel else 'mane','chew',n=14)
    m.tube([(0,1.995,2.023),(0,2.111,2.034),(0,2.206,2.026),(0,2.236,2.02)],
         [(.087,.018),(.094,.008),(.089,.008),(.061,.007)],'crease','head')
    for s in SIDES:
        m.loft([(2.135,.055,2.029,2.141),(2.208,.061,2.028,2.126),
               (2.237,.06,2.024,2.118),(2.267,.052,2.019,2.091),
               (2.279,.034,2.021,2.064),(2.285,.016,2.031,2.056)],
                mouth,'head',n=16,warp=lambda j,t,p: p+V((s*(.039+.004*(j==4)),.006*s,-.004*s)))
        m.tube([(.087*s,2.21,2.094),(.098*s,2.23,2.098),(.099*s,2.251,2.087),
                 (.089*s,2.259,2.067)],[.003,.009,.012,.006],'crease','head',n=7)
        m.tube([(.071*s,2.193,2.104),(.089*s,2.23,2.111),(.09*s,2.259,2.098),
                 (.084*s,2.268,2.07)],[.012,.012,.01,.006],mouth,'head',n=7)
        m.ell((.12*s,1.922,2.144),(.021,.031,.021),'eye','head',n=10,k=6)
        m.tube([(.118*s,1.854,2.15),(.124*s,1.921,2.172),(.102*s,1.988,2.157)],
               [.026,.029,.015],coat,'head')
        m.tube([(.114*s,1.88,2.132),(.127*s,1.92,2.118),(.115*s,1.96,2.128)],
               [.01,.012,.007],coat,'head',n=9)
        for j in range(7):
            m.tube([(.129*s,1.89+j*.009,2.158),(.153*s,1.887+j*.009,2.164+.003*sin(j))],
               [.004,.0005],'beard','head',n=4)
        ear='ear'+str(s)
        m.tube([(.079*s,1.766,2.19),(.117*s,1.731,2.248),(.125*s,1.682,2.318),
                (.123*s,1.666,2.334)],[.032,(.042,.05),(.029,.039),.011],coat,ear)
        m.ell((.127*s,1.741,2.271),(.028,.023,.048),mouth,ear,n=9,k=6,rot=R(.53,0,-.188*s))
        if not kneel:
            m.tube([(.084*s,1.713,2.207),(.144*s,1.794,2.088),(.146*s,1.858,2.051),
                    (.116*s,2.111,2.075)],.015,'jaw','head',n=8)
            m.tube([(.121*s,1.911,2.066),(.101*s,2.033,1.994),HALTER],
                    .011,'hemp','head',n=7)
    rng=random.Random(SEED+34)
    for j in range(49):
        x=rng.uniform(-.085,.085)
        y=rng.uniform(1.751,1.84)
        z=2.251-2.87*x*x-2.62*(y-1.81)**2
        m.tube([(x,y,z-.023),(x+.006,y+.004,z+.021),(x-.013,y+.041,z+rng.uniform(.027,.049)),
                (x-.018,y+.063,z+.014)],
                [.011,.009,.006,.001],coat if j%3 or kneel else 'mane','head',n=5)
    if not kneel:
        m.tube([(.111*cos(t),2.11,2.084+.103*sin(t)) for t in circle(16)+[tau]],
                (.018,.011),'jaw','head',n=7,ref=Y)
        m.tube([(-.087,1.719,2.196),(0,1.713,2.249),(.087,1.719,2.196)],
                .017,'jaw','head',n=7)
        m.ell(HALTER,(.035,.028,.03),'jaw','head',n=9,k=6)


def camel_leg(s,end):
    if end>0:
        return list(map(V,[(.196*s,.735,1.528),(.185*s,.555,1.049),
                           (.185*s,.792,.618),(.179*s,.706,.125)]))
    return list(map(V,[(.172*s,-.708,1.481),(.203*s,-.471,1.038),
                       (.221*s,-.922,.603),(.202*s,-.792,.124)]))


def camel_limbs(m):
    for s in SIDES:
        for end in SIDES:
            tag='leg%d_%d'%(s,end)
            a,b,c,d=[tag+k for k in 'abcd']
            hip,knee,hock,pad=camel_leg(s,end)
            if end>0:
                r=[(.119,.131),(.142,.192),(.134,.175),(.093,.099),(.08,.081),
                   (.061,.066),(.071,.087),(.051,.054),(.041,.05),(.055,.052)]
            else:
                r=[(.112,.159),(.155,.249),(.17,.239),(.131,.162),(.118,.123),
                   (.057,.073),(.061,.086),(.044,.056),(.041,.049),(.049,.048)]
            ridge=hip+Z*.138-X*.101*s-Y*.018*end
            points=[ridge+Z*.038-X*.054*s,ridge,hip+Z*.083-X*.048*s,hip,
                    hip.lerp(knee,.238),hip.lerp(knee,.533),hip.lerp(knee,.764),
                    knee,knee.lerp(hock,.168),knee.lerp(hock,.359),knee.lerp(hock,.651),
                    knee.lerp(hock,.818),knee.lerp(hock,.933),hock,hock.lerp(pad,.069),
                    hock.lerp(pad,.209),hock.lerp(pad,.514),hock.lerp(pad,.79),pad]
            sizes=[(.038,.058),(.071,.099),(.117,.148),r[1],
                  tuple((x+y)*.525 for x,y in zip(r[1],r[2])),r[2],
                  tuple((x+y)*.48 for x,y in zip(r[2],r[3])),r[3],
                  (.091,.103) if end>0 else (.116,.138),r[4],
                  (.069,.071),r[5],(.073,.084),r[6],(.069,.08),r[7],
                  (.041,.046),r[8],r[9]]
            w=['back','back',('back',a,.168),('back',a,.441),('back',a,.694),a,
                    (a,b,.161),(a,b,.548),(a,b,.79),b,b,b,(b,c,.189),(b,c,.5),
                    (b,c,.816),c,c,c,(c,d,.5)]
            m.tube(points,sizes,'gold',w,n=16)
            m.ell(hock+Y*.052*end,(.058,.043,.066),'callus',(b,c,.5),n=10,k=5)
            m.tube([pad+Z*.044,pad,pad+V((0,.039,-.048)),pad+V((0,.079,-.084))],
                   [.041,.048,.052,.067],'gold',d,n=12)
            # Broad two-lobed foot and short projecting nails.
            m.ell(pad+V((0,.036,-.091)),(.089,.107,.042),'callus',d,n=12,k=6)
            for toe in SIDES:
                m.ell(pad+V((.042*toe,.119,-.087)),(.046,.087,.042),'callus',d,n=10,k=6,rot=R(0,0,-.125*toe))
                m.ell(pad+V((.051*toe,.184,-.082)),(.024,.033,.024),'jaw',d,n=8,k=4)


def pacing(p,center,phase,body):
    # Slow lateral pace, the hind foot on each side lifts just before the fore.
    for s in SIDES:
        for e in SIDES:
            tag='leg%d_%d'%(s,e)
            a,b,c,d=[tag+k for k in 'abcd']
            hip,knee,hock,pad=camel_leg(s,e)
            stride=phase+(.5 if s>0 else 0)+(.073 if e<0 else 0)
            y,h,u=step_arc(stride,CAMEL_SPEED*PACE/base.FPS,.612)
            # As the ankle flexes the soft pad peels off the sand. Unroll
            # the toes through the whole second half of the swing.
            terrain=lambda v:ground(v,base.CARAVAN_AZ,center,base.desert_z)
            toe=-.315*pulse(u,.383,.383,.421)+.087*pulse(u,.804,.217,.196)
            foot=pad+V((s*.033*h,y-.034*h,.151*h*(1.56-.56*h)))
            foot.z+=terrain(foot)-.008
            rotation=slope(foot,terrain)@R(toe)
            bend=(.222+.514*h) if e>0 else (.284+.366*h)
            start,j,heel=ungulate((hip,knee,hock,pad),body@hip,foot,bend,e)
            p[a]=along(hip,knee,start,j)
            p[b]=along(knee,hock,j,heel)
            p[c]=along(hock,pad,heel,foot)
            p[d]=T(foot)@rotation@T(-pad)


def knee_height(x,y):
    dx,dy=world(x,y,KNEEL_AZ)
    return base.desert_z(base.KNEEL[0]+dx,base.KNEEL[1]+dy)-base.desert_z(*base.KNEEL)


def rest_space():
    # The edge of the wind crest slopes up to the front knees.
    a=knee_height(0,-.722)
    b=knee_height(0,.928)
    cross=knee_height(.311,0)-knee_height(-.311,0)
    return T((0,0,(a+b)*.5-.038))@R(atan((b-a)/1.65),-atan(cross/.622))@T((0,0,-.913))


def couch(m):
    # The fore hoof points backward under the chest. Hocks and hind pads
    # lie on either side of the belly. Seat each contact on the actual sand.
    def pad(x,y,h):return V((x,y,knee_height(x,y)+h))
    mat=rest_space()
    for s in SIDES:
        elbow=mat@V((s*.219,.52,1.146))
        knee=pad(.222*s,1.022+s*.048,.093)
        hoof=pad(.194*s,.623,.05)
        m.tube([mat@V((s*.123,.674,1.589)),mat@V((s*.194,.624,1.379)),
                elbow,(elbow+knee)/2,knee],
               [(.059,.094),(.146,.173),.102,.078,.092],'umber','back',n=14)
        m.tube([knee,pad(s*.21,.853,.065),hoof,pad(s*.172,.515,.058)],
               [.064,.052,.053,.066],'umber','back')
        m.ell(knee,(.099,.119,.104),'jaw','back')
        hip=mat@V((.191*s,-.691,1.485))
        stifle=mat@V((.321*s,-.264,1.137))
        hock=pad(.294*s,-.866,.098)
        hind=pad(.296*s,-.431,.046)
        m.tube([hip-X*.081*s,hip.lerp(stifle,.536),stifle,hock],[.122,.212,.152,.096],'umber','back',n=16)
        m.tube([hock,hind,pad(.272*s,-.201,.053)],[.071,.049,.076],'umber','back')
        m.ell(hock,(.098,.117,.105),'jaw','back')
        m.ell(hind,(.108,.136,.069),'jaw','back')
    # Sternum rests on a callous pad.
    m.ell((0,.372,knee_height(0,.372)+.054),(.19,.34,.114),'umber','back',rot=R(.19))


def blanket_point(t,v):
    """Cross the ridge of the hump from one hanging hem to the other."""
    y=-.758+1.37*v+.022*sin(t*3+2*v)+.039*t
    r,l,h=HEIGHTS(y)
    support=r*1.049+.027
    u=min(1,abs(t)/.61)
    drop=clamp((abs(t)-.61)/.39)
    x=sin(.5*pi*u)*support*(1 if t>=0 else -1)
    z=.5*(h+l)+.5*(h-l)*cos(.5*pi*u)+.047
    # More room and deeper folds low on the unsupported cloth.
    ripple=.019*cos(y*32+3.77*drop)+.009*sin(y*57+2.4*u)
    x*=(1+.115*drop+ripple*(.2+1.78*drop))
    z+=.016*cos(y*22+4*t)+.009*sin(13*t+v)
    # The pad is tucked up between the two bows and pulls diagonally
    # to the right under the front binding.
    z+=.021*cos(y*15-2.18*t)*exp(-((v-.74)/.245)**2)+.029*sin(5*t+.88*y)
    z=mix(z,1.06+.027*t+.061*sin(4.5*y)+.023*cos(18*y)+.021*sin(23*y),drop)
    return V((x,y,z))


def drape_weight(t):
    return pick('back','skirt%d'%(1 if t>0 else -1),ease((abs(t)-.54)/.46))


def saddle_weave(m):
    """Alternating diamonds in the pile and old repairs along the rolled hem."""
    def surface(t,v):
        p=blanket_point(t,v)
        a=blanket_point(t+.0005,v)-p
        b=blanket_point(t,v+.0005)-p
        return p+a.cross(b).normalized()*.006
    for sign in SIDES:
        ts=[sign*t for t in (.662,.668,.688,.707,.734,.754,.775,.795,.807)]
        rows=[]
        colors=[]
        weights=[]
        for j in range(57):
            v=.101+.774*j/56
            rows.append([surface(t,v) for t in ts])
            weights.append([drape_weight(t) for t in ts])
            if j==56:continue
            colors.append(['rug' if k in (1,6) else 'band' if k in (0,7)
               else ('selvedge' if abs(k-3.5)+abs((j%8)-3.5)<3 else 'madder')
                       for k in range(len(ts)-1)])
        m.net(rows,colors,weights,loop=False,flip=sign<0)
        for v in (.046,.943):
            seam=[surface(sign*(.21+k*.0157),v) for k in range(51)]
            ww=[drape_weight(sign*(.21+k*.0157)) for k in range(51)]
            m.tube(seam,.007,'rug',ww,n=5)
        for j in range(10):
            v=.353+j*.012
            t=sign*(.954+.006*cos(j*3))
            m.tube([surface(t,v),surface(t+.023*sign,v+.005),
                    surface(sign,v+.004)],[.003,.005,.004],'hemp',drape_weight(t),n=5)
    # Old handwoven cross bands, worn down on the crown. A wider repair
    # overlaps the front edge where the leather has chafed the top.
    for v0,thickness in ((.281,.066),(.733,.087)):
        ts=[-.719+1.426*k/42 for k in range(43)]
        stripe=[]
        for j in range(6):
            stripe.append([surface(t,v0+thickness*j/5+.012*cos(t*6+.32)+.012*t) for t in ts])
        colors=[]
        for j in range(5):
            colors.append([('madder' if j in (0,4) else
                ('selvedge' if j!=2 or (k+1)%6>1 else 'band'))
                if not (v0>.5 and k in (9,18,19,25,30)) else 'cloth' for k in range(42)])
        m.net(stripe,colors,[[drape_weight(t) for t in ts]]*6,loop=False)
    repair=[]
    for v in (.843,.897,.942,.976):
        repair.append([surface(t,v+.012*sin(12*t)) for t in (.169,.243,.324,.383,.437)])
    m.net(repair,['selvedge','selvedge','band'],'back',loop=False)
    # A rolled underquilt is exposed at the back of the travelling camel.
    for v in (.087,.888):
        tt=[k/23 for k in range(-19,20)]
        p=[surface(t,v) for t in tt]
        ww=[drape_weight(t) for t in tt]
        m.tube(p,[(.019,.018+.006*cos(j*3.79)) for j in range(len(tt))],
            ['rug' if j%7 not in (1,2) else 'selvedge' for j in range(len(tt))],
             ww,n=7,ref=Y)


def saddle(m,kneel):
    base_color='rug' if kneel else 'cloth'
    trim='jaw' if kneel else 'madder'
    n=38
    tt=[(k*2/n)-1 for k in range(n+1)]
    vv=[0,.018,.038,.069,.091]+[.107+.788*j/29 for j in range(30)]+[.904,.934,.956,.976,1.]
    cloth=[[blanket_point(t,v) for t in tt] for v in vv]
    colors=[]
    for j in range(len(vv)-1):
        c=trim if j in (0,3,len(vv)-5,len(vv)-2) else base_color
        if j in (1,len(vv)-4):c='band' if not kneel else 'canvas'
        colors.append([c if 2<k<n-3 else trim if k in (1,n-2) else 'selvedge' if
                  k in (0,n-1) and 6<j<18 else c for k in range(n)])
    m.net(cloth,colors,[[drape_weight(t) for t in tt]]*len(vv),loop=False)
    for idx,t in ((0,-1),(-1,1)):
        m.tube([row[idx] for row in cloth],.014,'selvedge' if t==1 else trim,drape_weight(t),n=7)
        rng=random.Random(SEED+t)
        for j in range(26):
            a=blanket_point(t,.026+.037*j+rng.uniform(-.006,.006))
            if j in (11,16,17):continue
            b=a+V((t*.019,rng.uniform(-.037,.031),-rng.uniform(.049,.124)))
            m.tube([a,a.lerp(b,.38),a.lerp(b,.66),b],[.007,.014,.009,.022],
                   trim if j%3 else 'band',drape_weight(t),n=6)
            if not kneel and j%2:
                m.ell(a.lerp(b,.414),(.016,.017,.013),'bone',drape_weight(t),n=7,k=4)
    for i in (0,-1):
        m.tube(cloth[i],.017,trim,[drape_weight(t) for t in tt],n=7)
    # Woven surcingle sits on the quilt and hangs close round the rib cage.
    for v in [.151,.821]:
        pts=[blanket_point(t,v)+V((.018*t,0,.018*(1-t*t))) for t in tt]
        m.tube(pts,(.032,.012),'harness',[drape_weight(t) for t in tt],n=7,ref=Y)
        m.tube([pts[0],(-.381,pts[0].y,.991),(-.186,pts[0].y,.937),(0,pts[19].y,.913),
                (.202,pts[-1].y,.948),(.384,pts[-1].y,.991),pts[-1]],(.032,.013),
               'harness',[drape_weight(-1)]+['back']*5+[drape_weight(1)],n=7,ref=Y)
        y=pts[19].y
        h=pts[19].z
        # Curved wooden bows, bound horns and a low pad left on top.
        m.tube([(-.322,y,h-.248),(-.208,y,h-.036),(0,y,h+.035),(.193,y,h-.022),(.32,y,h-.243)],
               [.04,.041,.049,.041,.041],'oak','back')
        m.tube([(0,y,h),(0,y+.027,h+.114),(0,y+.075,h+.185)],
               [.039,.035,.022],['oak','worn'],'back')
        m.tube([(0,y+.01,h+.06),(0,y+.03,h+.096)],.046,'band','back')
    if kneel:panniers(m)
    else:
        saddle_weave(m)
        # Low crossed bows and sun-polished projecting handles just
        # proud of the folded cloth. Most of the madder stays exposed.
        for v in (.151,.821):
            _,y,z=blanket_point(0,v)
            for s in SIDES:
                m.tube([(s*.36,y,z-.208),(s*.234,y,z-.036),
                        (s*.15,y,z+.032),(s*.034,y+.033,z+.082),
                        (-s*.096,y+.031,z+.134)],
                       [.026,.031,.028,.028,.026],['oak','oak','oak','worn'],'back',n=8)
            m.tube([(0,y+.021,z+.067),(0,y+.029,z+.126)],.061,'hemp','back',n=10)


def panniers(m):
    for s in PACK_SIDES:
        r=m.local(T((s*.506,-.135+s*.079,1.482+s*.046))@R(.029+s*.118,.096*s,.042))
        # A yielding tied sack on the near side, stiffer woven pack on the far.
        scale=1 if s>0 else .9
        rings=[(-.341,.109,.319),(-.296,.176,.392),(-.213,.197,.428),(-.048,.204,.441),
               (.126,.196,.42),(.242,.179,.38),(.292,.118,.346),(.347,.059,.149)]
        cargo=[]
        for z,rx,ry in rings:
            row=[]
            for a in circle(24):
                t=(.049+.086*max(0,z+.07))*sin(6*a+z*4)
                t+=.019*cos(4*a+z*33)+.063*cos(a*3+z*4.2+s)
                t-=.09*exp(-((abs(ry*sin(a))-.237)/.052)**2)
                row.append((rx*cos(a)*(1+t),ry*sin(a)*(1+t),z*scale+.022*cos(3*a+z*4)))
            cargo.append(row)
        r.net(cargo,'canvas' if s>0 else 'coffee','back',cap=True)
        for t in [-1,1]:
            y=.237*t
            r.tube([(0,y,-.361),(.164,y,-.303),(.2,y,.036),(.162,y,.236),
                    (0,y,.351),(-.158,y,.227),(-.205,y,.034),(-.178,y,-.232),(0,y,-.361)],
                   .017,'hemp','back',n=7)
        for j in [1,4]:
            r.tube(cargo[j]+[cargo[j][0]],.019,'jaw','back')
        m.tube([(.636*s,-.395,1.528),(.56*s,-.235,1.811),(.281*s,-.327,1.982),(0,-.331,2.094)],
               .022,'rope','back')
        if s<0:
            pts=[(0,-.537,.313),(-.01,-.469,.327),(-.014,-.384,.336),(-.01,-.333,.333),
                (-.008,-.222,.338),(0,.037,.347),(.018,.221,.348),(.021,.29,.348),
                (.026,.376,.359),(.024,.465,.361),(.014,.54,.336)]
            r.tube(pts,[.056,.104,.116,.095,.127,.121,.118,.092,.116,.109,.062],'rug','back',n=16)
            for j in range(2):
                p=[(x-.096*cos(1+j*.69),y,z+.093*sin(.777+j*.652)) for x,y,z in pts]
                r.tube(p,.012,'hemp','back',n=6)
            for y in [-.345,.3]:
                r.tube([(0,y,.35),(0,y+.055,.347)],.118,'rope','back',n=12)
            # A sun-bleached reed face on a dark load, as on the rightmost
            # camel in the flood photograph. Carry both bindings over the
            # pale panel and around the bedroll. The old hem pulls askew.
            for side in SIDES:
                strap=[]
                for d in (-.034,.034):
                    off=side*.231+d
                    strap.append([(-.098,off,-.334),(-.178,off+.016,-.271),
                         (-.264,off-.012,-.197),(-.241,off,.051),(-.199,off,.224),
                         (-.139,off+.019,.353),(-.076,off+.023,.436),
                         (-.01,off+.017,.475),(.069,off+.019,.44),
                         (.117,off+.024,.345),(.126,off+.013,.268)])
                r.net(strap,[['hemp','rope','harness','hemp','hemp','rope','rope','hemp','rope','hemp']],
                    'back',loop=False)
            panel=[[(x+.014*sin(3.4*y+k),y+.03*z,z+.041*y+.012*cos(k*4.12+y))
                    for k,y in enumerate((-.371,-.331,-.231,-.112,.004,.119,.235,.338))]
                    for x,z in [(-.239,-.189),(-.225,-.161),(-.21,-.08),(-.207,.041),
                                 (-.192,.154),(-.169,.21),(-.118,.277)]]
            r.net(panel,['hemp','flax','bone','bone','linen','flax'],'back',loop=False)
            for row in (0,5):
                r.tube(panel[row],.012,'rope','back',n=6)
        else:
            r.tube([(0,.03,.29),(-.036,.056,.376),(-.078,.108,.448)],
                   [(.08,.123),(.05,.064),(.068,.083)],'canvas','back')
            r.tube([(-.039,.041,.359),(-.044,.056,.39)],.072,'jaw','back')


def camel_gesture(f,kneel):
    phase=f/PACE+.294
    t=tau*phase
    if kneel:
        body=swing((0,0,1.042),.006*sin(f*.086))
        # A chew and a glance as the walking camel comes by. The hump
        # does not drift with the jaw.
        notice=pulse(f,314,26,33)
        neck=body@swing(SCAPULA,-.17+.033*cos(f*.107)+.123*notice,
                       -.056*notice,.135*sin(f*.054)+.24+.173*notice)
        incline=.09*cos(f*.071)-.251+.091*notice
        turn=.159*sin(f*.095)+.365*notice
    else:
        body=swing((0,0,1.438),.024*cos(t*2-.625),.069*sin(t+.24),
                   .065+.037*sin(t+.61),(.056*sin(t+.9),.022*cos(t*2),.036*cos(t*2+.53)))
        # Bend below the mane before turning the poll. The change in
        # direction of the halter is taken up by the guide's right arm.
        notice=pulse(f,312,42,37)
        neck=body@swing(SCAPULA,.023+.076*cos(2*t-.55)+.057*notice,
                       -.042*sin(t+.24)-.169*notice,.177+.067*sin(.081*f)+.273*notice)
        incline=-.096+.096*sin(2*t-.39)+.035*cos(f*.112)+.083*notice
        turn=.188+.123*cos(f*.066)+.199*pulse(f,309,17)
    nape=neck@swing((0,1.572,1.518),-.62*incline,.09*notice,.56*turn)
    head=nape@swing(SKULL,incline,.041*sin(.141*f),turn)
    chew=sin(tau*f/21.37)
    jaw=head@swing((0,1.859,2.073),-.059-.069*chew if kneel else -.013*chew,0,0,
                   (.018*cos(tau*f/21.37) if kneel else .006*cos(t),0,0))
    p={'back':body,'neck':neck,'nape':nape,'head':head,'chew':jaw,
       'tail':body@swing((0,-1.014,1.542),.06*sin(.087*f),.22*sin(.117*f))}
    if kneel:
        p['tail']=body@swing((-.092,-1.137,1.035),z=.038*sin(.125*f))
    for s in SIDES:
        flick=pulse((f+22*s)%77,28,4,9)
        p['ear%d'%s]=head@swing((s*.078,1.765,2.194),.35*flick,.267*s*flick,.023*s)
        tilt=.043*sin(.213*f+s)
        if not kneel:tilt+=.138*sin(t-.428)+.087*cos(2*t+s)+.072*pulse(f,305,7,13)
        p['skirt%d'%s]=body@swing((s*.426,0,1.653),tilt,-.039*s+tilt,.023*cos(t+s))
    return p,phase


def convoy(f):
    """Solve the guide and the halter before hanging the lead between them."""
    center=base.camel_pos(f)
    p,phase=camel_gesture(f,False)
    pacing(p,center,phase,p['back'])
    hand=march(p,0,f,center)
    march(p,1,f,center)
    for i,v in enumerate(lead_curve(p['head']@HALTER,hand)):
        p['cord%02d'%i]=T(v-REST_LINE[i])
    return p


def chewing(f):
    p,phase=camel_gesture(f,True)
    result={}
    place(result,'',rest_space(),p)
    return result


def caravan(col,p):
    for kneel in (False,True):
        m=Skin()
        b=m.local(rest_space()) if kneel else m
        camel_body(b,kneel)
        camel_face(b,kneel)
        saddle(b,kneel)
        if kneel:
            couch(m)
            install(col,'Caravan_Resting',m,p,(*base.KNEEL,base.desert_z(*base.KNEEL)),
                    KNEEL_AZ,chewing,step=2,full_rate=FULL_RATE)
        else:
            camel_limbs(m)
            guides(m)
            lead(m)
            install(col,'Caravan_Travellers',m,p,base.camel_pos,base.CARAVAN_AZ,convoy,step=2,full_rate=FULL_RATE)
