"""Three narrow wooden work boats. Only the one beside C carries a figure.
His staff plants in the bed for 43 frames of each three-second stroke.
"""
import random
import tremble
import base
from math import cos, pi, sin, sqrt, tau
from region_life_tools import (
    O, R, SIDES, Skin, T, V, Y, Z, circle, clamp, ease, install, smooth_rows, swing,
)
from region_life_people import person, POLER, reach, plant, place, skirt_tracks, PELVIS, ATLAS

SKIFF_COUNT=3
POLE_PERIOD=72
CATCH_FRAME=412
POLE_LENGTH=4.487
GRIP_HEIGHT=3.192
CONTACT=43/POLE_PERIOD
DECK=.248
STATION=V((-.201,-1.476,DECK-.004))
STANCE=T(STATION)@R(0,0,1.223)
SEED=13013


def hull_lines(i):
    # y, beam radius at gunwale, sheer height, garboard depth
    stations=[(-2.5,.322,.439,-.032),(-2.32,.396,.406,.012),
       (-1.976,.496,.345,.125),(-1.547,.574,.303,.188),
       (-1.017,.608,.278,.227),(-.231,.627,.26,.246),
       (.376,.609,.272,.236),(1.087,.573,.29,.185),
       (1.641,.468,.334,.106),(2.003,.332,.396,.031),
       (2.266,.171,.463,-.045),(2.49,.016,.558,-.211)]
    half=base.SKIFF_LENGTH*.5
    factor=base.SKIFF_BEAM/1.30
    return [(y*half/2.5,w*factor*(1-.045*i+.052*i*max(0,-.46*y)),
           h*(1+.049*i*cos(y*1.8)),d) for y,w,h,d in smooth_rows(stations,2)]


def timber(m,i,w):
    rng=random.Random(SEED+i)
    stations=hull_lines(i)
    rows=[]
    colors=[]
    for y,r,h,d in stations:
        z=-d
        # The same shell returns along the inside. Slightly sprung soft chines.
        def side(s,inside):
            o=inside*min(.042,.39*r)
            x=s*(r-o)
            return [(x*.097,y,z+o),(x*.643,y,z+.07*(h-z)+o),
                    (x*.783,y,z+.169*(h-z)+o),(x*.834,y,z+.282*(h-z)+o),
                    (x*.912,y,z+.568*(h-z)+o),(x*.961,y,z+.792*(h-z)+o),
                    (x,y,h)]
        rows.append(side(-1,0)[::-1]+side(1,0)+side(1,1)[::-1]+side(-1,1))
        colors.append(['tar','pitch','tar','tar','pitch','pitch','pitch',
                    'pitch','pitch','tar','tar','pitch','tar','worn']+
                    ['oak','tar','oak','oak','oak','tar','tar',
                    'tar','oak','oak','oak','tar','oak','worn'])
    m.net(rows,colors,w,cap=True,flip=True,smooth=False)
    # Transom and breasthook.
    y,r,h,d=stations[0]
    m.tube([(0,y-.022,h*.5-d*.5),(0,y+.061,h*.5-d*.5)],
       [(r*.91,(h+d)*.582),(r*.94,(h+d)*.564)],'tar',w,n=8)
    m.tube([(-r,y,h),(r,y,h)],(.052,.036),'oak',w,n=7,ref=Y)
    m.tube([(0,2.163,-.047),(0,2.343,.188),(0,2.469,.455),(0,2.49,.635)],
           [.046,.051,.063,.036],'oak',w,n=7)
    for s in SIDES:
        # Worn cap and a much thinner lower line at the seam.
        m.tube([(s*r,y,h+.009+rng.uniform(-.008,.008)) for y,r,h,d in stations],
               [rng.uniform(.03,.042) for _ in stations],
               [rng.choice(['oak','oak','worn','edge']) for _ in stations],w,n=8)
        m.tube([(s*r*.954,y,h-.09) for y,r,h,d in stations[:-1]],.021,'oak',w,n=6)
        m.tube([(s*r*.919,y,(h-d)*.50) for y,r,h,d in stations[:-1]],.008,'pitch',w,n=5)
    # Lash the loosened stem just above the gunwales. A frayed bight
    # stays on deck, shaped to the breasthook. Nothing runs ashore.
    seat=base.spline(stations)
    for tier in range(3):
        loop=[(.071*cos(t),2.466+.066*sin(t),.488+.026*tier+.016*cos(t-.44))
              for t in circle(11)+[tau]]
        m.tube(loop,.016,'hemp' if tier!=1 else 'rope',w,n=6)
    m.tube([(.021,2.49,.512),(.069,2.298,.457),(.016,2.012,.331),
            (-.09,1.927,.255),(-.165,1.817,.159),(-.132,1.711,.212),
            (-.097,1.695,.248),(-.131,1.774,.156),(-.082,1.942,.279),
            (-.041,2.279,.424),(-.008,2.463,.509)],
           .021,'hemp',w,n=7)
    # Dark oar pads cross a chipped rail where the spare looms lie. A
    # polished stretch along the far gunwale takes a thin line of skylight.
    for side in SIDES:
        y=.474-.08*i
        r,h,d=seat(y)
        m.tube([(side*(r-.012),y+v,h+.029) for v in (-.163,-.098,.059,.115)],
               [.04,.062,.061,.036],['worn','pitch','worn'],w,n=9)
        a=1.326-.233*i-.109*side
        m.tube([(side*(seat(a+v)[0]+.012),a+v,seat(a+v)[1]+.015)
                for v in (-.134,-.059,.188,.321)],
               [.021,.039,.044,.012],'edge',w,n=7)
    # Pairs of ribs, thwarts and a solid narrow platform for the standing man.
    for j in range(9):
        y=-2.05+.47*j
        r,h,d=seat(y)
        side=[(r*.879,y,h-.046),(r*.789,y,-d+.52*(h+d)),
              (r*.703,y,-d+.282*(h+d)),(r*.566,y,.076-d)]
        m.tube([(-x,y,z) for x,y,z in side]+[(0,y,.063-d)]+side[::-1],
               (.021,.028),'oak',w,n=6,ref=Y)
    for y in (-.634+i*.05,.473-i*.08,1.55):
        r,h,d=seat(y)
        plank(m,-r*.902,r*.902,y-.102,y+.102,h-.081,'oak',w)
    for j in range(7):
        y=-2.251+.194*j
        r,h,d=seat(y)
        plank(m,-r*.931,r*.938,y-.094,y+.092,DECK,'oak' if j%5!=i else 'edge',w)
    # Close the space under the thwarts above the shared river surface.
    for j in range(12):
        y=-1.067+j*.252
        r,h,d=seat(y+.13)
        width=r*clamp(.698+.422*d)
        plank(m,-width,width,y,y+.251,.070,'pitch',w)
    cargo(m,i,w)
    for s in ((1,) if not i else SIDES):spare_blade(m,i,s,w)


def cargo(m,i,w):
    """A lidded river basket and two cloth bundles lashed below the thwarts."""
    # Three boats carry different loads. Keep these well below a seated person.
    rng=random.Random(SEED+411*i)
    b=m.local(T((.182,.974,.071))@R(0,0,.69+.873*i))
    h=(.28,.411,.239)[i]
    rings=[]
    for z,r in [(0,.142),(.06,.172),(.22,.201),(.51,.213),(.864,.201),
                (.906,.207),(.943,.192),(.958,.199),(1,.148),(1.01,.043)]:
        row=[]
        for t in circle(16):
            radius=r*(1+.029*cos(6*t+z*.54)+.037*sin(2*t-.137*i))
            row.append((radius*cos(t),radius*1.184*sin(t),h*z+.005*sin(3*t+z*4)))
        rings.append(row)
    b.net(rings,['coffee','canvas','hemp','hemp','rope','coffee','hemp','canvas','coffee'],w,cap=True)
    for j in (2,4,6):
        b.tube(rings[j]+rings[j][:1],.011,'rope',w,n=5)
    for k in (2,7):
        b.tube([row[k] for row in rings[1:]]+[row[k+8] for row in rings[1:][::-1]],.009,'pitch',w,n=5)
    for j in range(1+(i!=2)):
        x=-.233 if not j else -.19
        y=.855+.354*j
        height=rng.uniform(.177,.341)
        radius=rng.uniform(.129,.18)
        bag=m.local(T((x,y,.074))@R(.064,.106*(-1)**j,.29))
        rows=[]
        for z,r in [(0,.622),(.134,.93),(.512,1.),(.779,.791),(.934,.315),
                    (.96,.216),(1.071,.391)]:
            row=[]
            for a in circle(13):
                fold=.092*sin(4*a-3*z)+.058*cos(6*a+.113*j)
                u=(r+fold)*radius
                row.append((u*cos(a),u*1.19*sin(a),height*z+.018*sin(3*a)*z))
            rows.append(row)
        bag.net(rows,['coffee']*4+['hemp','coffee'] if not j else
                 ['rug']*4+['rope','rug'],w,cap=True)
        bag.tube(rows[4]+rows[4][:1],.008,'hemp',w,n=5)
    # A coiled line sits on the thwart, loose end dropped inboard.
    x=.166-.117*i
    y=-.634+i*.05
    z=base.spline(hull_lines(i))(y)[1]-.071
    pts=[]
    for j in range(62):
        t=j/61
        a=t*6.968*pi
        pts.append((x+(.157-.039*t)*cos(a)+.02*sin(3*a),y+.096*sin(a)+.011*cos(a*3.6),
                    z+.089*t+.012*cos(3*a)))
    m.tube(pts+[(x-.133,y+.172,z+.031),(x-.08,y+.201,.09),(x-.083,y+.36,.084)],
           .014,'rope',w,n=6)


def spare_blade(m,i,s,w):
    y=.474-.08*i
    r,h,d=base.spline(hull_lines(i))(y)
    # Narrow blade, wide flat face. Bind the loom where it bears on the rail.
    points=[(.416*s,-1.392,.364),(.473*s,-.842,.324),(.535*s,.15,.318),
            ((r-.035)*s,y,h+.054),(.537*s,.773,.342),(.498*s,1.006,.359),
            (.462*s,1.356,.393),(.436*s,1.738,.43)]
    m.tube(points,[.03,.023,.021,.023,.023,(.029,.043),(.023,.081),(.018,.093)],
           ['worn','oak','oak','worn','oak','oak','edge'],w,n=9,ref=Z)
    for j in range(2):
        m.tube([((r-.016)*s+.059*cos(a),y+j*.021,h+.026+.077*sin(a))
                for a in circle(11)+[tau]],.009,'hemp',w,n=5)


def plank(m,x1,x2,y1,y2,z,c,w):
    m.net([[(x1+b,y1+b,a),(x2-b,y1+b,a),(x2-b,y2-b,a),(x1+b,y2-b,a)]
            for a,b in ((z-.049,.002),(z-.006,0),(z,.005))],c,w,cap=True,smooth=False)


def pole(m):
    # Crooked end and a split beside the upper grip. Dark polished immersed foot.
    m.tube([(0,0,0),(0,0,.039),(.003,.002,.622),(.009,0,1.465),
            (.012,0,1.787),(0,0,2.565),(0,0,3.229),(0,0,3.975),(.017,0,POLE_LENGTH)],
            [.041,.038,.037,.036,.037,.034,.03,.035,.034],
            ['pitch','tar','tar','tar','tar','oak','tar','pitch'],'staff',n=10)
    m.tube([(-.033,0,3.714),(-.036,.008,3.783),(-.034,.003,3.869),(-.029,.014,3.927)],
           [.003,.006,.004,.002],'pitch','staff',n=6)
    for j in range(3):
        m.tube([(0,0,3.682+j*.017),(0,0,3.697+j*.017)],.039,'hemp','staff',n=8)


def stroke(t):
    """Loaded pole stays put in world coordinates. Recover in an arc to port."""
    u=clamp((t-CONTACT)/(1-CONTACT))
    drag=base.SKIFF_SPEED[0]*(POLE_PERIOD/base.FPS)
    y=-1.779+drag*(ease(u)-t)
    x=-.963-.35*sin(pi*u)**2
    z=base.bed_z(*base.SKIFFS[0][:2])-base.WATER_Z-.012+.297*sin(pi*u)**2
    return V((x,y,z))


def scull(f):
    t=((f-CATCH_FRAME)/POLE_PERIOD)%1.
    recovery=clamp((t-CONTACT)/(1-CONTACT))
    thrust=sin(pi*clamp(t/CONTACT))**2
    reset=sin(pi*recovery)**2
    # Very slight list under the poler's shifting weight.
    hull=swing(O,.006-.013*thrust,-.013-.018*thrust+.01*reset)
    foot=stroke(t)
    yshift=.086*cos(tau*(t-.067))
    # The grip stays fixed. Pulling the bottom forward on the recovery
    # lifts both hands, and the ferrule stays below water until the next plant.
    # Follow the planted foot aft with both hands. By the time the
    # shoulders start to unwind there is a little follow-through at the wrists.
    late=sin(pi*clamp((t-.381)/.497))**2
    mid_x=-.647-.072*thrust-.011*reset
    mid_y=-1.478+1.42*yshift-.167*thrust-.14*late
    dz=sqrt(GRIP_HEIGHT**2-(mid_y-foot.y)**2-(mid_x-foot.x)**2)
    midpoint=V((mid_x,mid_y,foot.z+dz))
    axis=(midpoint-foot).normalized()
    pole_rotation=Z.rotation_difference(axis).to_matrix().to_4x4()
    pose={'hull':hull,'staff':T(foot)@pole_rotation}
    parent=hull@STANCE
    # Braced across the deck, shoulders twist into the push then rise.
    knees=(.053*cos(tau*t),.048*thrust,-.063-.082*thrust+.026*reset)
    chest=swing(PELVIS,-.149-.245*thrust,.074*cos(tau*t),-.294-.41*thrust-.304*late,knees)
    p={'chest':chest,'pelvis':swing(PELVIS,move=knees),
       'head':chest@swing(ATLAS,-.12+.106*thrust,-.05,.37+.168*reset)}
    for s in SIDES:
        plant(p,s,V((s*.251,-.113 if s>0 else -.069,.082)))
        skirt_tracks(p,s,.063*thrust,0.)
        grip=parent.inverted()@(midpoint+axis*(s*.178))
        hand=parent.inverted().to_3x3().to_4x4()@pole_rotation
        reach(p,s,grip,V((.85*s,-.201,-.7)),hand)
    place(pose,'poler.',parent,p)
    # place() normally conjugates a static bind frame. Undo the dynamic list
    # at rest so that both soles and hands follow the rocking hull.
    for key in p:pose['poler.'+key]=pose['poler.'+key]@hull
    return pose


def skiffs(col,p):
    for i in range(SKIFF_COUNT):
        m=Skin()
        timber(m,i,'hull' if not i else None)
        # The stations give lengths without the thickness of the end pieces.
        # Include the trim when measuring a five-metre hull about the waterline.
        lo=min(v.y for v in m.verts)
        hi=max(v.y for v in m.verts)
        for v in m.verts:
            v.y=(v.y-.5*(lo+hi))*base.SKIFF_LENGTH/(hi-lo)
        if not i:
            person(m.local(STANCE,'poler.'),POLER)
            pole(m)
        # The plant lasts an odd number of intervals. Sample the loaded
        # boat every frame so the first recovery cannot move a planted tip.
        ob=install(col,'Skiff_%02d'%i,m,p,lambda f:base.skiff_pos(i,f),base.SKIFF_AZ[i],
                None if i else scull,step=12 if i else 1)
        if i:
            # The current carries the two small drifting boats. Keep the centre
            # on the survey and limit wind roll to fractions of a degree.
            tremble.bake(ob,frames=base.FRAMES,seed=SEED+911*i,
                         preset='mount',strength=.84,location=False,substeps=2)
