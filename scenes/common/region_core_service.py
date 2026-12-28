"""Fittings, weathered metal strikes and hydraulic lines. Units are mm."""
from region_core_parts import V,Q,basis
import random
from math import sin,cos,tau

def flare(p,c,a,r,alloy='zinc',count=12):
    # Captive union including a hex on two flats, a stamped crimp ferrule and
    # two compression lands. Hose enters on the axis at a distance of 5 r.
    start=V(c);a=V(a).normalized()
    p.cyl(start+a*(.26*r),a,1.68*r,.81*r,'oil',.13*r,16)
    p.cyl(start+a*r*1.42,a,1.61*r,1.58*r,alloy,.13*r,6)
    p.lathe(start,a,[(2*r,1.16*r),(2.6*r,1.08*r),(2.67*r,1.21*r,'iron'),
        (2.98*r,1.21*r,alloy),(3.09*r,1.25*r),(4.2*r,1.25*r,'iron'),
        (4.34*r,1.26*r,alloy),(4.98*r,1.26*r),(5.24*r,1.11*r)],alloy,count)
    return start+a*(4.91*r)

def pipe(p,seat,axis,seat2,axis2,path,r,mat='rubber',alloy='zinc'):
    x=flare(p,seat,axis,r,alloy);y=flare(p,seat2,axis2,r,alloy)
    p.tube([x,*path,y],r,mat,10,5)

def chip(p,o,a,w,h,angle,seed,mat='grit',silver='zinc',n=9):
    # Paint and zinc broken into directionally aligned islands. Keep the small
    # metallic highlight of the burred edge on the exit side only.
    rng=random.Random(seed);o=V(o)
    u,v,a=basis(a)
    u=Q(a,angle)@u;v=a.cross(u)
    def patch(ctr,x,y,step,material,count,amp=.35):
        verts=[]
        for k in range(count):
            t=k*tau/count
            kel=rng.uniform(1.-amp,1.+amp)
            verts.append(ctr+(u*(x*cos(t))+v*(y*sin(t)))*(.49*kel)+a*step)
        ix=p.verts(verts)
        p.face(ix,material)
    spots=[(o,w,h)]
    for j in range(n):
        t=rng.uniform(.12,.85)
        spots.append((o+u*w*rng.uniform(-.51,.51)+v*h*rng.uniform(-.59,.6),t*w*.37,t*h*.48))
    for j,(s,x,y) in enumerate(spots):
        patch(s,x,y,.063+j*.006,mat,32 if not j else 8)
        if not j or rng.random()<.65:
            patch(s-v*y*.08,x*.79,y*.64,.16+j*.006,'gash',27 if not j else 7)
            patch(s-u*x*.076-v*y*.16,x*.64,y*rng.uniform(.14,.43),.268+j*.006,silver,26 if not j else 7)
    for j in range(n):
        pt=o+v*rng.uniform(-.75,.91)*h+u*rng.uniform(-.63,.51)*w
        patch(pt,w*rng.uniform(.42,.91),h*.065,.35+j*.007,rng.choice((mat,'gash','iron',silver)),8)

def torque(p,pt,n,r,theta,m='dye'):
    u,v,n=basis(n)
    d=u*cos(theta)+v*sin(theta);pt=V(pt)
    p.tube([pt+n*.48*r+d*r*.24,pt+n*.50*r+d*r*.70,pt+n*.42*r+d*r*.9,
            pt+n*.27*r+d*r*.92,pt+n*.24*r+d*r*1.19],r*.106,m,7,2)
    p.rod(pt+n*.07*r+d*r*1.6,pt+n*.05*r+d*r*2.,r*.117,m,.03,7)

def crown(p,o,a,r,h,m,n=28):
    # Curved, proud stamped cover on a deep bearing
    o=V(o);a=V(a)
    p.lathe(o,a,[(-h*.2,r*.94),(0,r),(h*.48,r*.982),
       (h*.69,r*.959),(h*.88,r*.9),(h*.95,r*.8),(h,r*.63)],m,n,wear=.22)
