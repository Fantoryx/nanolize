"""Egyptian river buffalo. Section profiles follow the low ears, prominent hips,
shelving rumps, thick swept horns and lifted chins in look_26.
"""
import random
import base
from math import cos, exp, pi, sin, sqrt, tau
from region_life_tools import (
    R, SIDES, Skin, T, V, Z, along, circle, ease, ground, install, pick, pulse,
    rounded_min, slope, smooth_rows, step_arc, swing, ungulate,
)
from region_life_coats import HIDE, coat_zones
from region_life_people import herder, in_saddle

HERD_COUNT=5
COW_SIZES=(.966,.916,1.057,1.034,.984)
RIDER=2
SEED=45124
FULL_RATE=(555,698)
# Indices follow base.HERD. Gesture peaks below are shot frames.
# Full-grown animal with a worn outside horn, smooth young horns, a broad
# ridged older pair on the mount, then two very different degrees of curl.
HORN_SCALE=(.908,.647,1.05,1.135,.799)
HORN_SWEEP=(.728,.439,.993,1.136,.793)
CHIPPED=((0,1),(3,-1))
DIPS=((570,659),(343,553,631,693),(513,561),(547,601,674),(358,578,646))
SWISHES=((335,592,656,690),(359,575,640,688),(344,603,676),(358,591,665,694),(326,556,616,666,704))
PERIOD=(44,38,45,42,52)
POLL=V((0,1.058,1.213))
NAPE=V((0,.509,1.09))
RUMP=V((0,-.843,1.264))


def ribcage(m,i):
    # The barrel drops behind the foreleg. Tuck the underside up to the stifle.
    stations=[(-.973,.069,.894,1.114),(-.942,.208,.729,1.198),(-.846,.29,.707,1.256),
        (-.655,.344,.643,1.389),(-.547,.359,.608,1.4),(-.416,.34,.563,1.38),
        (-.289,.372,.53,1.378),(-.127,.384,.48,1.361),(.052,.383,.494,1.349),
        (.244,.354,.561,1.37),(.416,.336,.586,1.408),(.543,.323,.605,1.42),
        (.649,.298,.628,1.385),(.741,.235,.72,1.349),(.849,.198,.802,1.317),
        (.943,.159,.87,1.282),(1.048,.153,.972,1.316),(1.126,.149,1.032,1.34),
        (1.193,.104,1.052,1.301)]
    def surface(j,a,p):
        x,y,z=p
        q=-sin(a)
        u=abs(cos(a))
        # Bony hook and pin highlights, a shallow hollow behind the ribs,
        # moving shoulder and the two raised tendons either side of the spine.
        haunch=exp(-((y+.616)/.119)**2)
        hook=haunch*exp(-((q-(.62,.55,.64,.574,.53)[i])/.189)**2)
        scapula=exp(-((y-.484+.122*q)/.14)**2)
        hollow=exp(-((y+.394-.064*q)/.129)**2)
        h=exp(-((q-.44)/.51)**2)
        x*=1+(.23,.295,.154,.265,.164)[i]*hook+.077*scapula*h-.056*hollow*h+.034*exp(-((y-.64)/.49)**2)
        x*=1.05+.028*cos(i*4.43)+.02*sin(10*y+4.27*i)
        if -.55<y<.492 and q>0:
            z+=.016*sin(5*y+i*.73)*q*q
        z+=.063*hook+.016*exp(-(u/.151)**2)*max(0,q)-.012*h*scapula
        # Long plane between the two pin bones and the hook. Pinch at
        # the crest of the ilium, relax over the muscles of the thigh.
        pin=exp(-((y+.85)/.107)**2)*exp(-((q-.434)/.236)**2)
        x*=1+(.077,.146,.068,.109,.053)[i]*pin-.022*haunch
        z+=.059*pin
        z-=.044*haunch*max(0.,q)**2
        z+=.036*exp(-((y+.462)/.168)**2)*max(0.,q)**3
        z+=.014*cos(i*4.7+y*2)*q
        z-=.021*exp(-((y-.866)/.185)**2)*exp(-(u/.17)**2)*max(0,-q)
        # Cut the flanks under the spines and vary the amount of reserve;
        # one youngster lean on the left, a rounder working animal under the rider.
        ribs=exp(-((y+.106)/.334)**2)
        x*=1+(.002,-.09,.044,-.02,.034)[i]*ribs+.016*cos(9*y+.46*i)*h
        x*=1+.007*cos(62*y-6*q)*ribs*h
        z+=max(0,-q)*ribs*(.047,.059,-.017,.107,-.028)[i]
        z+=max(0,q)*(.026,.007,.012,.047,.013)[i]*exp(-((y-.476)/.19)**2)
        z-=max(0,q)*.044*exp(-((y-.779)/.128)**2)
        z+=(.007,.02,.005,.016,-.012)[i]*max(0,q)*haunch+.011*hook
        # The broad shelf of a buffalo's pelvis breaks more sharply than
        # the continuous round flank. A shallow furrow separates the
        # hindquarter from the abdomen, pulled forward at the stifle.
        plane=exp(-((y+.683)/.226)**2)
        x*=1+.081*plane*exp(-((q-.25)/.358)**2)
        x*=1-.074*exp(-((y+.414-.117*q)/.097)**2)*exp(-((q-.207)/.356)**2)
        x*=1-.041*exp(-((y+.719+.169*q)/.071)**2)*exp(-((q-.208)/.315)**2)
        z+=.022*plane*exp(-((q-.784)/.179)**2)
        x*=1+.052*exp(-((y-.464+.111*q)/.087)**2)*exp(-((q-.211)/.511)**2)
        x*=1+.033*exp(-((y-.534+.198*q)/.159)**2)*h
        # Sloping back and two different degrees of hollowness at the loin.
        z+=max(0,q)**2*exp(-((y+.114)/.431)**2)*(.013,-.018,0.,.031,.004)[i]
        x*=1-.049*exp(-((y-.747)/.065)**2)*h
        x*=1-.097*exp(-((y-.239+.04*q)/.1)**2)*exp(-((q-.116)/.417)**2)
        x*=1-.043*exp(-((y+.353-.071*q)/.123)**2)*exp(-((q-.18)/.38)**2)
        # Two hollow grooves between the neck muscles, a fold leading to
        # the dewlap, and the shallow web at the back of the forelimb.
        zone=exp(-((y-.781)/.23)**2)
        x*=1+zone*(.072*cos(11*q+4*y)-.036)
        x*=1+.071*exp(-((y-.665+.154*q)/.063)**2)*exp(-((q-.128)/.62)**2)
        x*=1-.087*exp(-((y-.722+.128*q)/.055)**2)*exp(-((q-.113)/.56)**2)
        x*=1-.147*exp(-((y-.282+.141*q)/.116)**2)*max(0.,-q)
        z-=.023*zone*exp(-(u/.23)**2)*max(0.,-q)
        z-=.018*exp(-((y-.789)/.155)**2)*exp(-(u/.161)**2)*max(0,-q)
        z+=.068*exp(-((y-.803)/.23)**2)*max(0,-q)
        # Slightly squared edges over the sacrum and the two hip bones.
        x*=1+.085*exp(-((y+.82)/.133)**2)*h-.076*haunch*max(q-.3,0)
        x*=1+.009*sin(a*7+i+2.2*y)*sin(y*13-1.2*q)
        return V((x+.005*cos(y*5+i),y,z))
    rows=smooth_rows(stations,3)
    def weight(y):
        if y<-.315:return pick('chest','croup',ease((-y-.315)/.378))
        if y<.69:return pick('chest','neck',ease((y-.43)/.26))
        return pick('neck','skull',ease((y-.913)/.241))
    join_body(m,i,rows,surface,weight)
    # Broken tufts where the guard hairs stand clear of the wet skin.
    # They follow the coat weights through an ear flick or a step.
    rng=random.Random(8339+i*117)
    profile=base.spline(stations)
    for patch in range(11):
        y0=rng.choice((-.759,-.61,-.453,-.294,.176,.469,.615,.725))+rng.uniform(-.063,.052)
        t0=-pi/2+rng.uniform(-.548,.574)
        for j in range(8):
            y=y0+rng.uniform(-.051,.044)
            t=t0+rng.uniform(-.106,.119)
            r,lo,hi=profile(y)
            p=surface(0,t,V((r*cos(t),y,(lo+hi)/2-sin(t)*(hi-lo)/2)))
            n=V((cos(t),0,-sin(t)))
            root=p-n*.012
            tip=p+n*rng.uniform(.006,.024)+V((rng.uniform(-.017,.011),-.047,-.004))
            width=rng.uniform(.004,.012)
            m.tube([root,(p+tip)*.5+.006*n,tip],[width,width*.612,.0009],
                   HIDE[i] if j%5 else 'poll',weight(y),n=4)
    # Small broken patches of silt, feathering downwards in the splash zone.
    if i!=RIDER:
        rng=random.Random(SEED+633*i)
        y0=(-.208,-.11,0,.107,-.193)[i]
        def fit(y,t,amount):
            r,l,h=profile(y)
            p=surface(0,t,V((r*cos(t),y,(l+h)/2-sin(t)*(h-l)/2)))
            return p+V((amount,0,0))
        for j in range(39):
            y=y0+rng.uniform(-.138,.091)
            t=rng.uniform(.082,.526)+.092*sin(y*22)+(.058,.119,0,.086,.013)[i]
            w=rng.uniform(.009,.042)*(1. if j<13 else .397)
            # Recess most of each deposit in the skin. Only a fraction of
            # the small crumb outlines should catch the light.
            h=rng.uniform(.003,.011)
            rings=[]
            border=[rng.uniform(.51,1.23) for _ in range(8)]
            for amount,radius in [(-.017,1.),(h*.575,.89),(h,.432)]:
                ring=[]
                for k,a in enumerate(circle(8)):
                    u=w*radius*border[k]
                    ring.append(fit(y+u*cos(a),t-1.634*u*sin(a)+.013*cos(a),amount))
                rings.append(ring)
            m.net(rings,'silt' if t>.253 or j%3 else 'siltDry',weight(y),cap=True)


def horn(m,i,s):
    q=HORN_SCALE[i]+s*.024
    lift=HORN_SWEEP[i]+s*.071
    width=(.816,.681,1.081,1.017,.944)[i]
    # The flattened horn leaves the skull almost horizontally. Vary the
    # length of the backsweep independently from the inward curl and spread.
    path=[(.112,1.103,1.319,.095),(.187,1.078,1.337,.087),
          (.269,1.035,1.323,.077),(.346,.966,1.301,.067),
          (.409,.872,1.283,.053),(.437,.803,1.306,.039),
          (.44,.746,1.35,.027),(.422,.698,1.406,.016),
          (.39,.671,1.451,.002)]
    chipped=(i,s) in CHIPPED
    if chipped:path=path[:-1]
    profile=smooth_rows(path,7)
    # Coarse growth rings, less pronounced toward the worn tips.
    ridge=[(.113,.038),(.198,.032),(.281,.023),(.332,.021),(.393,.021),
           (.466,.022),(.573,.018),(.674,.017)]
    points=[]
    backsweep=(1.19,.904,1.024,.84,.79)[i]
    for j,(x,y,z,r) in enumerate(profile):
        t=j/56
        curl=ease((t-.50)/.5)
        root=ease(t/.425)
        bend=.043*cos(4*i+s)*t
        span=(.986,1.23,.958,1.12,1.05)[i]
        points.append(V((s*(.112+(x-.112)*q*span+t*bend+curl*(.043,.091,-.071,.004,-.079)[i]),
            1.103+(y-1.103)*q*backsweep+curl*(.027,-.024,.028,.026,-.048)[i],
            1.324+(z-1.324)*lift+.028*t*cos(5*i+s)+root*(.002,.006,-.05,-.018,.003)[i]
                 +curl*(-.042,.016,.013,.072,-.029)[i])))
    rows=[];ma=[]
    for j,c in enumerate(points):
        t=j/56
        axis=(points[min(j+1,len(points)-1)]-points[max(j-1,0)]).normalized()
        b=axis.cross(Z).normalized()
        a=b.cross(axis)
        ring=[];color=[]
        for angle in circle(16):
            u=t+.016*sin(angle+t*7+i*3.1)+.006*sin(4*angle)
            raised=max(exp(-((u-pos)/w)**2) for pos,w in ridge)
            r=profile[j][-1]*(1+(.14 if i!=1 else .054)*raised+.051*sin(3*angle+3*t))*width
            flare=1+.024*cos(6*angle+t*9) if t<.81 else 1
            chip=0.
            if chipped and j==len(points)-1:
                chip=.014*cos(angle+.78)+.006*sin(3*angle)
            ring.append(c+r*(a*cos(angle)*(.77+.17*t)+b*sin(angle)*1.224*flare)+axis*chip)
            color.append('hornchip' if chipped and j==len(points)-1 else
                     'tip' if u>.816 else 'growth' if u>.683 else
                     'hornbase' if u<.175 else
                     ('growth' if raised>.67 else 'hornbase' if raised<.097 else 'horn'))
        rows.append(ring)
        if j:ma.append(color)
    m.net(rows,ma,'skull',cap=True)


def ear(m,i,s):
    # Rolled rim round a deeply cupped pinna. Splay outward and behind the jaw.
    w='ear'+str(s)
    basis=[(.125,1.1,1.196,.019,.021),(.183,1.046,1.193,.037,.041),
           (.236,.977,1.175,.047,.066),(.287,.911,1.158,.046,.084),
           (.341,.849,1.112,.036,.096),(.376,.794,1.086,.033,.075),
           (.417,.73,1.072,.021,.047),(.436,.703,1.088,.012,.011)]
    rows=[]
    angles=circle(18)
    for x,y,z,a,h in smooth_rows(basis):
        row=[]
        for t in angles:
            depth=cos(t)*a-.031*(h/.098)*max(0.,cos(t))**2+.0043*sin(t*5+y*27)
            tilt=(.008+.167*(x-.131))*sin(t)*h/.098
            row.append((s*(x+tilt+depth*.763),y+depth*.74+tilt*.15,
                       z+h*sin(t)+.009*sin(t*3)*h/.098-.012-.019*(x-.131)/.33))
        rows.append(row)
    colors=['canal' if cos(t)>.646 else 'rim' if cos(t)>.21 else HIDE[i] for t in angles]
    m.net(rows,[colors]*(len(rows)-1),w,cap=True,flip=s<0)
    # A fringe, slightly paler at the salt-crusted ends.
    rng=random.Random(SEED+451*i+s)
    for j in range(17):
        k=rng.randrange(4,15)
        start=V(rows[k][rng.choice((11,12,13,14))])
        length=rng.uniform(.008,.032)
        tip=start+V((s*.007,-.011,-length))
        m.tube([start,start.lerp(tip,.57)+V((0,.006,0)),tip],[.004,.002,.00045],
               'poll' if j%3 else 'rim',w,n=4)
    for j in (3,15):
        m.tube([row[j] for row in rows],.008,'rim' if j==3 else HIDE[i],w,n=5)


def muzzle(m,i):
    h=HIDE[i]
    # One shield-shaped moist nose pad, with a slight medial groove. Raised
    # rims and recesses of the nostrils follow its taper.
    path=[(1.513,.111,.851,1.048),(1.566,.129,.833,1.044),
          (1.604,.137,.821,1.022),(1.64,.138,.818,1.008),
          (1.669,.122,.829,.996),(1.694,.094,.857,.975),
          (1.706,.054,.886,.955),(1.709,.024,.913,.937)]
    # Sample more closely at the nostrils. The flared edge and the
    # depression behind it are part of the continuous wet pad.
    def shield(a,y,r,l,h):
        x=r*cos(a)
        z=.5*(h+l-sin(a)*(h-l))
        groove=exp(-(x/.031)**2)*ease((1.71-y)/.044)*ease((z-.861)/.11)
        strength=exp(-((y-1.665)/.072)**2)*ease((1.711-y)/.022)
        z-=.011*groove*strength
        z+=.012*cos(a)**2*strength
        x*=1+.109*exp(-((z-.885)/.054)**2)
        u=(y-1.657)/.029
        v=(-sin(a)-.381-.154*u+.102*u*u)/.341
        aperture=sqrt(u*u+v*v)
        relief=.012*exp(-((aperture-1.213)/.261)**2)-.03*ease((1.116-aperture)/.728)
        norm=V((cos(a),.667,-sin(a))).normalized()
        return V((x,y-.006*groove*strength,z))+norm*relief,aperture
    rows=[];shades=[]
    n=52
    stations=smooth_rows(path,5)
    for j,station in enumerate(stations):
        rows.append([shield(a,*station)[0] for a in circle(n)])
        if not j:continue
        mid=[(x+y)*.5 for x,y in zip(stations[j-1],station)]
        shade=[]
        for a in circle(n):
            cut=shield(a+pi/n,*mid)[1]
            shade.append('nostril' if cut<.969 else 'lip' if 1.08<cut<1.39 else 'nose')
        shades.append(shade)
    m.net(rows,shades,'skull',cap=True)
    # The lips meet in a curved groove rather than two parallel ledges.
    m.loft(smooth_rows([(1.405,.089,.831,.906),(1.485,.104,.817,.872),
            (1.566,.117,.804,.882),(1.614,.114,.806,.869),(1.644,.084,.811,.853),
            (1.656,.047,.813,.837)]),'crease','skull',n=18)
    chin=[(1.199,.102,.885,1.087),(1.306,.123,.827,.976),
          (1.429,.12,.795,.898),(1.546,.117,.77,.838),
          (1.604,.107,.777,.832),(1.638,.077,.791,.829),(1.65,.034,.803,.823)]
    m.loft(smooth_rows(chin),h,'jaw',n=20)
    for s in SIDES:
        # Dark mouth corner slopes up to the cheek. The lower lip rolls
        # outwards and catches light only when they lift their chins.
        m.tube([(.11*s,1.393,.872),(.128*s,1.456,.849),(.126*s,1.53,.836),
                (.122*s,1.597,.838),(.099*s,1.637,.842),(.054*s,1.652,.837)],
               [.007,.013,.015,.013,.009,.006],'nostril','skull',n=8)
        m.tube([(.099*s,1.437,.836),(.119*s,1.516,.812),(.116*s,1.584,.809),
                (.086*s,1.626,.819),(.053*s,1.645,.821)],
               [.007,.012,.013,.011,.006],'lip','jaw',n=8)


def visage(m,i):
    h=HIDE[i]
    rows=[(.914,.092,1.073,1.322),(.979,.16,.985,1.404),
          (1.047,.198,.939,1.439),(1.128,.214,.897,1.466),
          (1.194,.205,.872,1.449),(1.258,.197,.86,1.377),
          (1.304,.174,.842,1.307),(1.354,.149,.831,1.232),
          (1.437,.134,.827,1.151),(1.505,.119,.832,1.097),
          (1.587,.123,.851,1.049),(1.633,.074,.887,.989)]
    def cheek(j,a,p):
        x,y,z=p
        x*=1-.103*exp(-((y-1.363)/.081)**2)*exp(-((z-1.109)/.051)**2)
        x*=1+.13*exp(-((y-1.179)/.112)**2)*exp(-((z-1.036)/.081)**2)
        x*=1+.066*exp(-((y-1.291)/.083)**2)*exp(-((z-1.16)/.071)**2)
        z+=(-.013,.012,.003,.009,-.011)[i]*exp(-((y-1.164)/.097)**2)*max(0,-sin(a))
        x*=1-.061*exp(-((y-1.236)/.067)**2)*exp(-((z-1.229)/.045)**2)
        x*=1+.023*cos(5*a+6*y)+.015*sin(i*4.6+z)
        z-=.016*(1-abs(cos(a)))**3*exp(-((y-1.369)/.132)**2)
        z+=.011*sin(a*6+2.67*i)*exp(-((y-1.133)/.101)**2)
        return V((x,y,z))
    m.loft(smooth_rows(rows,3),h,'skull',n=27,warp=cheek)
    muzzle(m,i)
    for s in SIDES:
        horn(m,i,s)
        ear(m,i,s)
        # Brow flattens into the bridge. Dark eyes sit deep under a low shelf.
        m.ell((.189*s,1.239,1.228),(.038,.063,.041),'nostril','skull',rot=R(-.127))
        m.ell((.204*s,1.241,1.228),(.035,.042,.031),'cornea','skull',n=14,k=7)
        # The brow ridge runs into the high angular cheek behind the eye.
        m.tube([(.171*s,1.114,1.292),(.189*s,1.153,1.281),(.195*s,1.202,1.273),
                (.203*s,1.244,1.282),(.195*s,1.283,1.249),(.165*s,1.338,1.172)],
               [.046,.045,.041,.031,.023,.009],h,'skull')
        m.tube([(.183*s,1.133,1.204),(.208*s,1.202,1.194),(.206*s,1.253,1.197),
                (.192*s,1.292,1.221)],[.022,.021,.016,.01],h,'skull',n=8)
        m.tube([(.205*s,1.192,1.247),(.229*s,1.232,1.256),(.221*s,1.27,1.245),
                (.197*s,1.295,1.223)],[.009,.01,.008,.003],'switch','skull',n=7)
        m.tube([(.205*s,1.153,1.158),(.208*s,1.196,1.144),(.181*s,1.247,1.11),
                (.166*s,1.291,1.046),(.136*s,1.34,.97)],
               [.019,.018,.013,.012,.005],h,'skull',n=7)
        # A thick upper lid shades the dark, laterally placed eye.
        m.tube([(.21*s,1.189,1.242),(.231*s,1.209,1.253),(.232*s,1.244,1.254),
                (.225*s,1.278,1.24),(.197*s,1.294,1.22)],
               [.003,.008,.009,.006,.002],'nostril','skull',n=7)
    # Clumped short forehead hair catches a rim between the horn bases.
    rng=random.Random(SEED+i*73)
    for k in range(57):
        x=rng.uniform(-.107,.107)
        y=rng.uniform(1.094,1.192)
        z=1.47-3.32*x*x-3.37*(y-1.126)**2+(-.013,.012,.003,.009,-.011)[i]
        drift=.027*sin(i*1.953)-x*.23
        m.tube([(x,y,z-.021),(x+drift*.5,y+.018,z+.003),
                (x+drift,y+.038,z+rng.uniform(-.014,.021))],
                [.006,.003,.0006],h if k%3 else 'poll','skull',n=4)


def tail(m,i):
    h=HIDE[i]
    p=[(0,-.739,1.282),tuple(RUMP),(0,-.944,1.207),(0,-.982,1.126),
        (.016,-.989,.989),(.035,-.996,.822),(.032,-1.025,.707),(.021,-1.065,.592)]
    m.tube(p,[.047,.043,.039,.032,.026,.025,.022,.019],h,
           ['croup','croup',('croup','tail',.27),('croup','tail',.68),'tail',('tail','end',.38),('tail','end',.78),'end'])
    m.tube([p[-3],p[-2],p[-1],(.004,-1.083,.507),(.019,-1.091,.426)],
           [.018,.042,.051,.034,.009],'switch','end',n=10)
    rng=random.Random(SEED+i)
    for j in range(15 if i in (0,2,3) else 4):
        a=tau*rng.random()
        m.tube([(.032,-1.035,.689),(.027+.041*cos(a),-1.063+.043*sin(a),.603),
                (.039*cos(a+.63),-1.086+.043*sin(a+.63),.515),
                (.012+.083*cos(a+1.2),-1.124+.081*sin(a+1.2),rng.uniform(.343,.489))],
               [.015,.014,.013,.002],'switch','end',n=5)


def leg_joints(s,end):
    if end>0:
        return list(map(V,[(.192*s,.478,1.195),(.211*s,.436,.807),
                       (.219*s,.586,.431),(.212*s,.561,.114)]))
    return list(map(V,[(.182*s,-.694,1.158),(.198*s,-.49,.764),
                       (.206*s,-.757,.427),(.201*s,-.683,.124)]))


def join_body(m,i,rows,warp,weight):
    """One continuous surface from the vertebrae to all four ankles.

    The lower quadrants of selected trunk sections are replaced by concentric
    rings down the limbs. Keep the entire upper edge on the chest control so
    the hip points stay stable and the shoulder blade can slide underneath.
    """
    size=48
    inner=10
    openings={-1:(3,15),1:(27,39)}
    holes={}
    for end,(start,stop) in openings.items():
        for r in range(start,stop):
            for j in range(inner):
                holes[r,j]=holes[r,size//2-1-j]=end
    a=circle(size)
    surface={}
    def vertex(r,j):
        if (r,j) not in surface:
            y,w,z,h=rows[r]
            t=a[j]
            p=V((w*cos(t),y,.5*(z+h-sin(t)*(h-z))))
            surface[r,j]=m.point(warp(r,t,p),weight(y))
        return surface[r,j]
    for r in range(len(rows)-1):
        for j in range(size):
            if (r,j) in holes:continue
            k=(j+1)%size
            m.face((vertex(r,j),vertex(r,k),vertex(r+1,k),vertex(r+1,j)),HIDE[i])
    for r in [0,len(rows)-1]:
        rim=tuple(vertex(r,j) for j in range(size))
        m.face(rim if r else rim[::-1],HIDE[i])
    for end,(start,stop) in openings.items():
        for s in SIDES:
            outer=range(start,stop)
            order=[(start,j) for j in range(inner)]+[(r,inner) for r in outer]
            order+=[(stop,inner-j) for j in range(inner)]+[(stop-j,0) for j in range(stop-start)]
            rim=[vertex(r,j if s>0 else size//2-j) for r,j in order]
            leg(m,i,s,end,rim,inner)


def leg(m,i,s,end,rim,across):
    hip,knee,hock,pad=leg_joints(s,end)
    fore=end>0
    tag='leg%d_%d'%(s,end)
    a,b,c,d=[tag+k for k in 'abcd']
    count=len(rim)
    angles=[tau*(k/count+.25-across/(count*2)) for k in range(count)]
    def ring(ctr,rx,ry):
        return [ctr+V((rx*s*cos(t),-ry*sin(t),0)) for t in angles]
    # Give the medial side a lower attachment and flatten the inside of
    # the thigh. The front leg is narrower at the shoulder than the stifle.
    cent=V((s*.208,.51 if fore else -.654,.665 if fore else .661))
    upper=ring(cent,.104 if fore else .137,.131 if fore else .172)
    bend=ring(knee.lerp(hock,.547),.092 if fore else .097,.101 if fore else .135)
    anchor=[m.verts[k] for k in rim]
    bridge=[]
    for k,t in enumerate(angles):
        outward=cos(t)
        y=sin(t)
        # Broad teardrop over the elbow, and the tendon behind the haunch.
        upper[k].z+=outward*.065-.032*y
        upper[k].x+=s*(.012*cos(3*t-.76*i)+.008*y)
        upper[k].y+=.018*outward
        p=anchor[k].lerp(upper[k],.43)
        p.x+=s*(.017*outward-.009*y)
        p.y-=.026*y
        p.z-=.017
        if fore:
            p.y-=.051*outward
            p.x+=.026*s*outward
        else:
            p.x+=s*(.019*cos(3*t+.831)+.018*outward)
            p.y-=.039*max(0.,y)
            p.x-=s*.029*exp(-((y-.285)/.204)**2)*max(0,outward)
            p.z+=.027*y
        bridge.append(p)
    # Smooth both the turn off the ribcage and the change in section.
    def fair(points,k):
        for _ in range(k):
            points=[.55*p+.225*(points[j-1]+points[(j+1)%count]) for j,p in enumerate(points)]
        return points
    bridge=fair(bridge,4)
    mid=[anchor[k].lerp(bridge[k],.46) for k in range(count)]
    lower=[bridge[k].lerp(upper[k],.62) for k in range(count)]
    for k,t in enumerate(angles):
        lower[k].y+=.024*cos(t)
        lower[k].x+=.014*s*cos(t)
        if not fore:
            lower[k].y-=.071*max(0.,sin(t))+.021
            lower[k].x-=s*.027*exp(-((sin(t)-.342)/.212)**2)*max(0.,cos(t))
            upper[k].y-=.038*max(0.,sin(t))
            mid[k].y-=.017*max(0.,sin(t))
    rings=[fair(mid,1),bridge,fair(lower,2),upper,bend,
        ring(knee.lerp(hock,.79),.078,.095),ring(hock,.076,.101),
        ring(hock.lerp(pad,.286),.062,.067),ring(hock.lerp(pad,.759),.046,.052),
        ring(pad,.054,.059)]
    root='chest' if fore else 'croup'
    last=rim
    for j,row in enumerate(rings):
        ids=[]
        for k,p in enumerate(row):
            t=angles[k]
            muscle=.85+.15*cos(t)
            w=[(root,a,.155*muscle),(root,a,.373*muscle),
               {root:.391,a:.281,b:.328},{root:.116,a:.198,b:.686},
               b,b,(b,c,.5),c,c,(c,d,.5)][j]
            ids.append(m.point(p,w))
        for k in range(count):
            face=(last[k-1],last[k],ids[k],ids[k-1])
            m.face(face if s>0 else face[::-1],HIDE[i])
        last=ids
    m.face(tuple(last if s>0 else reversed(last)),HIDE[i])
    for toe in SIDES:
        m.ell(pad+V((toe*.03,.041,.054-pad.z)),(.039,.092,.063),'hock',d,n=9,k=5)


def walk(pose,i,f,phase,gait,body):
    center=base.buffalo_pos(i,f)
    size=COW_SIZES[i]
    az,speed=base.HERD[i][2:]
    for side in SIDES:
        for end in SIDES:
            tag='leg%d_%d'%(side,end)
            a,b,c,d=[tag+k for k in 'abcd']
            hip,knee,hock,pad=leg_joints(side,end)
            dy,h,t=step_arc(phase+(.5 if side==1 else 0)+(.75 if end==1 else 0),
                              speed*gait/(base.FPS*size),.703)
            dy-=h*.031
            foot=pad+V((side*.022*h,dy,.108*h*(1.66-.66*h)-.009))
            terrain=lambda v:ground(v,az,center,base.bed_z,size)
            foot.z+=terrain(foot)
            # The raised heel follows as the knee folds. At the waterline
            # there is a slower, heavier lift than on dry ground.
            bend=(.125+.393*h) if end>0 else (.228+.292*h)
            girdle=body if end>0 else pose['croup']
            up,fixed,heel=ungulate((hip,knee,hock,pad),girdle@hip,foot,bend,end)
            pose[a]=along(hip,knee,up,fixed)
            pose[b]=along(knee,hock,fixed,heel)
            pose[c]=along(hock,pad,heel,foot)
            pose[d]=T(foot)@slope(foot,terrain)@R(-.218*h)@T(-pad)


def performance(i,f):
    """Local poses, evaluated before install bakes the armature action."""
    gait=PERIOD[i]
    phase=f/gait+(.105,.244,.378,.396,.544)[i]
    q=tau*phase
    body=swing((0,0,1.04),.014*sin(2*q+.61),.043*sin(q+.67),.024*cos(q),
                    (.029*sin(q),.011*sin(2*q),.018*cos(2*q-.53)))
    # The loaded hind hip rises and rolls independently of the shoulders.
    # Keep the root fixed to the shared track and plant below this motion.
    shift=sin(q-.42)
    pelvis=body@swing((0,-.379,1.02),.021*cos(2*q-.7),-.078*shift,
                  .038*sin(q+.36),(.024*shift,0,.018*cos(2*q+1.17)))
    pose={'chest':body,'croup':pelvis}
    walk(pose,i,f,phase,gait,body)
    # Give each glance, drink and fly-flick its own onset and recovery time.
    dip=sum(pulse(f,p,19+2*i,16+3*i) for p in DIPS[i])
    up=(.321,-.013,.172,.068,.173)[i]+.04*sin(f*.057+3.26*i)+.027*cos(2*q+.612)
    angle=up+(-.174-up)*dip
    look=(.279,-.221,-.064,-.453,.156)[i]+.161*sin(f*.065+i*2.23)
    # Two animals almost coincide as seen from above the dunes. The
    # younger one reaches away from the rider to drink in the channel.
    if i==1:look-=.565*pulse(f,351,36,49)
    if i==0:
        angle-=.052*pulse(f,693,21,31)
        look+=.032*pulse(f,692,21,31)-.876*pulse(f,610,24,39)
    # Let the ridden animal glance towards the crossing birds. The turn
    # keeps its muzzle readable above the near rump through the bank.
    if i==RIDER:
        glance=pulse(f,635,62,36)
        look+=.694*pulse(f,349,31,41)-.934*glance
        angle+=.317*glance+.075*pulse(f,348,33,24)
    if i==3:
        look+=.412*pulse(f,636,27,22)-.67*pulse(f,696,28,24)
        angle+=.089*pulse(f,699,26,14)
    if i==4:
        look-=.602*pulse(f,689,29,23)
        angle+=.13*pulse(f,688,19,36)
    # Carry the lower lip just below the local water level at the end of
    # a drink. Breathing and gait keep the muzzle alive while the jaw skims.
    water=(base.WATER_Z-base.buffalo_pos(i,f)[2])/COW_SIZES[i]
    lip=V((0,1.573,.772))
    def tilt(angle):
        neck=body@swing(NAPE,angle,0,look*.636)
        return neck,neck@swing(POLL,-angle*.219+.031*sin(.107*f+i),.073*sin(.084*f+i),look*.364)
    neck,head=tilt(angle)
    height=(head@lip).z
    target=water-.054+.008*sin(f*.215+3*i)
    if dip:
        angle+=dip*(target-height)/1.011
    height=(tilt(angle)[1]@lip).z
    floor=water+.071-.143*dip
    angle+=-rounded_min(height-floor,0,.087)
    pose['neck'],head=tilt(angle)
    pose['skull']=head
    # Lateral chewing when the head is clear of the water. The rider's
    # mount is quiet while the youngster sips.
    chew=(.97,.396,.133,.211,.518)[i]*(1-dip)
    u=tau*f/(26.16+1.623*i)+i*3.24+2.265
    pose['jaw']=head@swing((0,1.217,.968),-.082*chew*(.59+.58*cos(u)),0,.04*chew*sin(u))
    for s in SIDES:
        t=(f+33+17*i+23*s+3.3*sin(.052*f+1.716*i+s))%(67+i*5+4*s)
        fly=pulse(t,13,3.2,6.4)-.47*pulse(t,21,4,4.5)
        # The pinna advances to clear the shoulder during a glance.
        support=(-.023,.03,-.012,.036,-.058)[i]+.71*max(-s*look,0)
        pose['ear'+str(s)]=head@swing((.168*s,1.057,1.179),.043*fly,
              s*(.081+.413*fly+.088*sin(.192*f+i+s)+.094*sin(.047*f+i)),
              s*(support+.412*fly+.069*sin(f*.127+3*i+s)))
    def brush(f):
        # Alternate flanks. The switch trails the tail by five frames.
        return sum((pulse(f,b,7+i%3,12+i)-.283*pulse(f,b+14,6,9))
                   *(.86+.189*cos(b*.371))*(-1 if (j+i+(i==0))%2 else 1)
                   for j,b in enumerate(SWISHES[i]))
    sweep=brush(f)
    pose['tail']=pelvis@swing(RUMP,-.241*abs(sweep),-.992*sweep+.117*cos(q+.28),-.204*sweep)
    late=brush(f-5)
    pose['end']=pose['tail']@swing((.035,-.996,.822),-.136*abs(sweep),-.736*late,.349*late)
    if i==RIDER:in_saddle(pose,f,phase)
    return pose


def build_herd(col,p):
    for i in range(HERD_COUNT):
        m=Skin()
        ribcage(m,i)
        visage(m,i)
        tail(m,i)
        if i==RIDER:herder(m)
        animal=install(col,'Herd_%02d'%i,m,p,lambda f:base.buffalo_pos(i,f),
                base.HERD[i][2],lambda f:performance(i,f),step=2,scale=COW_SIZES[i],full_rate=FULL_RATE)
        coat_zones(animal.data,i)
