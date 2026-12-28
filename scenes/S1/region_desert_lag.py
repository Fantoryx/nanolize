"""Lag deposits on exposed hard ground. Widths are in metres.

Each locality has a group of narrow lenses following the same old dip.
Eroding the margins leaves a trail of mixed sizes. A few resistant, low
slabs remain in situ. Farther out only the shingle survives.
"""
from math import radians, sin,cos
import random
import numpy as np

# x, y, long and short radii, strike, rise, available clast size, scatter.
BEDS=(
    # From the descending corner, either side of the crest and foot track.
    (122,-92, 14,4,72,.45,1.06,560),
    (136,-100,13,5,12,.48,1.24,590),
    (115,-123,9,3,27,.22,.71,860),
    (90,-123,14,4,7,.31,.85,440),
    (54,-145,12,5,24,.36,.75,502),
    (7,-169,13,5,8,.37,.86,240),
    (132,-141,6,2,-37,.21,.44,420),
    (169,-105,13,3,-22,.67,1.37,602),
    (172,-130,8,4,-69,.43,.92,365),
    # Thin remnants around the terminal sand drifts.
    (120,-187,9,2,58,.14,.47,362),
    (109,-204,9,3,8,.17,.61,396),
    (127,-213,14,6,-27,.42,.96,730),
    (133,-232,8,4,3,.31,.87,443),
    (98,-223,9,3,-20,.12,.47,308),
    (77,-239,12,3,-37,.21,.72,620),
    (58,-233,10,4,-4,.31,.84,710),
    (49,-221,8,3,31,.16,.72,378),
    (37,-254,21,7,-56,.57,1.09,765),
    (14,-279,11,6,56,.31,.96,237),
    # Lower parts of the dry fans. Short runs of stone across the fall line.
    (97,-263,14,3,78,.28,1.04,470),
    (85,-294,8,4,-33,.42,.97,426),
    (61,-312,13,6,-64,.52,1.07,738),
    (67,-348,12,4,76,.37,.85,388),
    (93,-370,11,5,-20,.32,1.06,318),
    (88,-398,17,5,-6,.55,1.24,547),
    # Shallow stony flats between the tombs, shrine and west pyramid.
    (-48,-195,11,4,46,.44,.96,176),
    (-73,-154,21,6,-6,.41,1.18,372),
    (-90,-233,9,5,-13,.53,1.31,268),
    (-63,-280,25,9,10,.61,1.31,308),
    (-25,-299,20,10,23,.36,1.45,176),
    (-125,-185,19,8,43,.82,1.36,412),
    (-165,-218,29,8,13,.96,1.73,437),
    (-157,-276,24,6,-3,.71,1.16,246),
    (-192,-304,18,6,-18,.6,1.37,187),
    (-179,-360,43,9,23,.85,1.51,315),
    (-118,-342,20,9,13,.61,1.66,241),
    (-61,-385,39,12,-42,.94,1.49,460),
    (24,-353,23,9,-32,.41,1.32,388),
    (-223,-282,24,6,78,.56,1.44,408),
    (-228,-372,23,10,49,.45,1.41,384),
    (-275,-186,27,5,-11,.59,1.5,270),
    (-393,-182,64,17,-23,1.1,1.72,302),
    # High-water side of the caravan saddle, clear of the walk and rest beds.
    (171.95,-154.3,6.5,2.2,-51,.24,.56,366),
    (167.06,-164.55,3.5,1.6,-55,.051,.33,162),
    (140.7,-178.5,5.9,2.1,-5,.091,.54,201),
    (137.4,-170.7,6.6,1.6,-35,.135,.46,146),
    # Tallest grains on each shoulder of the worn saddle. A line of
    # chalk nodules is showing through on the steep valley side.
    (174.7,-168.6,5.3,1.34,-38,.124,.52,322),
    (171.5,-162.3,3.1,1.35,-64,.162,.64,230),
    (159.8,-156.5,3.1,1.69,-32,.084,.32,226),
    (142.4,-165.6,3.2,.65,-41,.036,.39,117),
    # Fragments left between successive sheets of migrating sand.
    (73.8,-160.4,6.6,2.8,29,.13,.57,175),
    (66.4,-174.1,5.2,1.3,51,.104,.61,213),
    (91.6,-143.7,4.7,.94,3,.061,.38,127),
    (80.7,-216.8,6.3,1.2,-22,.14,.43,163),
    # Crosses and partly fills a pair of rain cuts below the eastern lip.
    (115.8,-228.3,4.2,1.3,48,.134,.67,391),
    (102.6,-243.2,3.5,1.2,26,.122,.51,254),
    # Thin shelves of stones surviving in the wide deflation plain
    # inland from the quarry. Leave the face itself to BLUFF.
    (-127,-516,35,6,-12,.76,1.92,411),
    (-163,-540,14,6,15,.54,1.47,176),
    (-225,-506,28,13,24,1.1,2.35,312),
    (-308,-531,41,9,-43,1.28,2.06,186),
    (-67,-611,21,11,10,.74,2.13,236),
    (-174,-652,45,12,-17,1.3,2.36,344),
    (-322,-724,52,21,37,1.9,2.18,492),
    (-392,-656,36,5,51,.61,1.93,152),
    (-490,-379,11,27,-17,.95,1.93,241),
    (-537,-262,49,13,-6,1.4,2.14,368),
    (-462,-176,24,14,-67,.78,2.21,313),
    (-418,-156,56,12,-5,1.33,1.79,297),
)

def lenses():
    rng=random.Random(483187)
    u=rng.uniform
    for x,y,a,b,az,rise,size,count in BEDS:
        c,s=cos(radians(az)),sin(radians(az))
        yield x,y,a,b,az,rise*.63,size,int(count*.53)
        for i in range(5):
            t,v=u(-1.16,1.16)*a,u(-1.22,1.22)*b
            yield (x+c*t-s*v,y+s*t+c*v,a*u(.22,.75),b*u(.16,.51),
                   az+u(-17.,17.),rise*u(.32,.97),size*u(.43,.91),int(count*u(.078,.235)))

def hard_ground(x,y,dune,tracks,calm):
    from region_desert_ground import field,s,sat
    near=(x>-713)&(x<190)&(y>-914)&(y<-52)
    outer,peaks,apron=[np.zeros_like(x) for _ in range(3)]
    xx,yy=x[near],y[near]
    drift=field(xx,yy,8.1,42)
    joint=field(xx+.26*yy,yy,2.72,95)
    u=xx+.91*drift+.57*joint
    v=yy+1.56*field(xx,yy,9.56,73)+.42*joint
    beds=list(lenses())
    chip,clay,shelf=[np.zeros_like(xx) for _ in range(3)]
    for a,b,w,h,r,d,_,_ in beds:
        idx=(abs(u-a)<(w+h)*1.4)&(abs(v-b)<(w+h)*1.4)
        co,si=cos(radians(r)),sin(radians(r))
        dx,dy=u[idx]-a,v[idx]-b
        k=((dx*co+dy*si)/w)**2+((dx*si-dy*co)/h)**2
        q=s((1.-k+.34*joint[idx])/.86)
        chip[idx]=np.maximum(chip[idx],q*(.59+.41*min(1.,d*3.43)))
        shelf[idx]=np.maximum(shelf[idx],d*q)
        clay[idx]=np.maximum(clay[idx],s(1.-.51*k))
    mask=(1.-.93*dune[near])*(1.-.91*tracks[near])*(1.-.73*calm[near])
    outer[near]=mask*sat(chip*(.83+.27*joint)+.24*clay)
    peaks[near]=mask*shelf*(1.+.39*joint+.17*drift)
    apron[near]=mask*sat(clay-.83*chip)
    return peaks,outer,apron

def deposits(scatter,sheltered,seed):
    rng=random.Random(seed+119)
    u=rng.uniform
    pieces,pan=[],[]
    for a,b,w,h,az,_,limit,count in lenses():
        co,si=cos(radians(az)),sin(radians(az))
        distal=b<-448. or a<-440.
        for j in range(count):
            t,v=rng.gauss(0,.61),rng.gauss(0,.54)
            x=a+t*w*co-v*h*si
            y=b+t*w*si+v*h*co
            size=limit*max(.26,1.1-.35*(abs(t)+abs(v)))*(.065+.98*rng.random()**2.4)
            if distal and (size<.45 or (x>-286 and y>-504.)):continue
            if size<(.070 if a>40 else .16) or sheltered(x,y,.58*size):continue
            bed=size>.38 and rng.random()<.77
            p=scatter.seat(x,y,size,u(-.236,-.049),'bed' if bed else 'flint')
            if not p:continue
            if bed:
                p=(p[0],p[1],(p[2][0],p[2][1],radians(az)+rng.gauss(0.,.28)))
                pan.append(p)
            else:pieces.append(p)
            # Fission on impact leaves a small tail pointing down slope.
            if size>.28 and not distal and rng.random()<.6:
                for k in range(rng.randint(2,6)):
                    dx,dy=rng.gauss(.63 if a>88 else .06,1.15),rng.gauss(-.17,.62)
                    cx=x+size*dx
                    cy=y+size*dy
                    if sheltered(cx,cy,.21):continue
                    q=scatter.seat(cx,cy,u(.14,.51)*size,u(-.21,.01),'flint')
                    if q:pieces.append(q)
    return pan,pieces
