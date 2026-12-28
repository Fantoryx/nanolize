"""Old caravan traces. Re-tessellate the centre of one terrain tile around
the bowl and wind-rounded rim of each print. Nothing sits over the surface.
At the film distance an adult pad is 4–10 pixels across.
"""
import math
from math import sin,cos,pi
import numpy as np
import base as B
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

SEED=306954
TRAILS=3
MAX_CUT=.0188
SPACING=.362

def arrivals():
    """Times of the successive loaded stances on the surveyed walk.

    Match LIFE's pacing dromedary and the two guides. Offsets are measured
    across and along the caravan track. The planted pad stays at the place
    the ankle passes at mid-stance. No rig or frame evaluation is needed.
    """
    dx,dy,_=B.bearing(B.CARAVAN_AZ)
    for side in (-1,1):
        pace=.294+(.5 if side>0 else 0.)
        opposite=.5 if side<0 else 0.
        feet=[
            (38.1,pace,.612,.179*side,.706+.064,.142,.098),
            (38.1,pace+.073,.612,.202*side,-.792+.064,.131,.089)]
        for rx,ry,size,period,phase in [(-1.015,4.399,1.016,27.13,.422),
                                        (.865,5.081,.954,25.42,.029)]:
            feet.append((period,phase+opposite,.62,rx+size*.096*side,ry+.061*size,
                         .134*size,.06*size))
        for period,phase,stance,across,along,radius,width in feet:
            for i in range(math.ceil(phase),math.ceil(B.FRAMES/period+phase)):
                frame=period*(i-phase)
                x,y,_=B.camel_pos(frame+.5*stance*period)
                yield (x+across*dy+along*dx,y-across*dx+along*dy,frame,
                       math.atan2(dy,dx),radius,width)

def imprints():
    r=np.random.default_rng(SEED)
    ox,oy,_=B.CARAVAN
    dx,dy,_=B.bearing(B.CARAVAN_AZ)
    for trail in range(TRAILS):
        # Walks on different days across this saddle. Paired tracks,
        # alternating left and right, some almost reclaimed by drift.
        t=r.uniform(-16.,-11.)
        k=0
        family=(1.02,.91,.86)[trail]
        bearing=r.uniform(-.04,.04)
        acc=r.uniform(-.45,.45)
        while t<25.5:
            k+=1
            t+=r.uniform(.77,1.01)
            acc=.78*acc+r.normal(0,.085)
            # Curl back to the bend in the track west of the cut.
            drift=.021*max(t-10.,0.)**2
            axis=(trail-1)*1.05+acc+.64*sin(.26*t+2.7*trail)+bearing*t+drift
            lateral=axis+(-1)**k*r.uniform(.127,.177)
            angle=.25*cos(.26*t+2.7*trail)+bearing+.042*max(t-10.,0.)
            yaw=math.atan2(dy,dx)+angle
            if (k+2*trail)%16 in (0,1) and r.random()<.8:continue
            for rear in (0,1):
                if rear and r.random()<.24:continue
                if rear and r.random()<.66:
                    # The hind pad often lands partly over a fore pad.
                    u=t+r.uniform(-.104,.151)
                else:u=t+rear*r.uniform(.182,.326)
                v=lateral+r.normal(0,.025)+angle*(u-t)
                a=ox+u*dx-v*dy
                b=oy+u*dy+v*dx
                if not (141<a<175 and -184<b<-146):continue
                size=r.uniform(.82,1.14)*(1.-.12*rear)
                force=family*r.uniform(.58,1.08)*(.81+.19*sin(u*.57+trail*1.7))
                yield a,b,yaw+r.normal(0,.127),size,force

def trample(verts,faces,x,y,ids):
    """Replace interior quads only. Keep the full perimeter and the first
    inset ring at identical stations for a welded join to neighbouring tiles."""
    ids0=np.r_[ids[1,1:-1],ids[2:-1,-2],ids[-2,-3:0:-1],ids[-3:1:-1,1]]
    # Cyclic order, no vertex duplication.
    x0,x1=x[1,1],x[-2,-2]
    y0,y1=y[1],y[-2]
    rng=np.random.default_rng(SEED+4)
    pts=[(verts[i][0]-x0,verts[i][1]-y0) for i in ids0]
    index=list(ids0)
    n=len(pts)
    marks=list(imprints())
    A=np.array([(a,b) for a,b,_,_,_ in marks])
    pgrid={}
    near={}
    def node(a,b,dz=0.,albedo=1.,strike=None):
        # Avoid nearly coincident points on overlapping strikes.
        k=(int(a*120.),int(b*120.))
        if k in pgrid:return
        i=len(verts)
        pgrid[k]=i
        pts.append((a-x0,b-y0))
        index.append(i)
        verts.append((a,b))
        if dz or albedo!=1. or strike:near[i]=(dz,albedo,strike)
    for yb in np.linspace(y0,y1,round((y1-y0)/SPACING)+1)[1:-1]:
        row=np.linspace(x0,x1,round((x1-x0)/SPACING)+1)[1:-1]
        v=A[abs(A[:,1]-yb)<.27]
        if len(v):row=row[np.min(abs(row[:,None]-v[None,:,0]),axis=1)>.218]
        for xb in row:
            node(xb+rng.uniform(-.061,.061),yb+rng.uniform(-.061,.061))
    for a,b,yaw,size,force in marks:
        c,s=cos(yaw)*size,sin(yaw)*size
        def stamp(u,v,h,tone):
            node(a+c*u-s*v,b+s*u+c*v,h*force,1+(tone-1.)*force)
        # Outer sand, scuffed-up lip and a shallow double-lobed pad.
        for j in range(10):
            theta=j*2*pi/10
            u,v=.129*cos(theta),.095*sin(theta)
            scale=rng.uniform(1.22,1.46)
            stamp(u*scale,v*scale,0.,1.)
            w=rng.uniform(.8,1.06)
            stamp(w*u,w*v,rng.uniform(.001,.007),rng.uniform(.88,1.18))
        for side in (-1,1):
            stamp(-.064,.043*side,-.014,.391)
            stamp(.018,.055*side,-MAX_CUT,.164)
            stamp(.079,.031*side,-.016,.371)
        stamp(.065,0,-.003,.78)
        stamp(-.034,0,-.012,.48)
    # Fresh compressions live on the very same mesh as the older prints.
    # We only change the granular relief and the tone at loading. Leave
    # the solid grade unchanged under the moving ankles.
    contacts=0
    for a,b,frame,angle,radius,width in arrivals():
        if not (x0+.23<a<x1-.23 and y0+.23<b<y1-.23):continue
        contacts+=1
        yaw=angle+rng.uniform(-.104,.104)
        c,s=cos(yaw),sin(yaw)
        force=rng.uniform(.71,1.)*(.85 if width<.07 else 1.)
        for j in range(8):
            r=rng.uniform(1.03,1.28)
            u,v=radius*r*cos(j*pi/4.),width*r*sin(j*pi/4.)
            node(a+c*u-s*v,b+s*u+c*v)
        for i,j in [(-.51,-.14),(-.09,.31),(.48,.39),(.49,-.34)]:
            u,v=i*radius,j*width
            weight=force*rng.uniform(.8,1.)
            node(a+c*u-s*v,b+s*u+c*v,strike=(frame*weight,weight,weight*width))
    print('DESERT new foot contacts',contacts)
    boundary=[(k,(k+1)%n) for k in range(n)]
    _,_,ff,vid,_,_=delaunay_2d_cdt([Vector(p) for p in pts],boundary,[],1,.000015,True)
    if len(vid)!=len(index) or any(len(q)!=1 for q in vid):
        raise RuntimeError('Unexpected point fusion in the camel tile')
    remap=[int(index[q[0]]) for q in vid]
    faces.extend(tuple(remap[j] for j in vs) for vs in ff)
    print('DESERT earlier pad impressions',len(marks),'faces',len(ff))
    return near
