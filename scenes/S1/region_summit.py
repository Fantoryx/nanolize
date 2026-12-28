"""The three stripped beds of Khufu, S1. All coordinates in survey metres.

The receiver is stone throughout. The two shadows are cast by FALCON.
See crown_plan() for the individual stones on the 12 m platform. An address
like E5 is counted from the south, S1 from the west. Joints, scour, spalls and
loose stone use separate seeds so the dressing can be edited in isolation.

Large features have survey coordinates in crown_plan, WEDGES, FAULTS,
PITS and CROPS. The last two bind to the distressed wall in world space.
For a different wear pattern preserve the handoff on EAST2, D2, C2, B1,
A1 and S1. RELEASE uses measured seat heights from the geometry at build.
All temporary cutting objects are destroyed before the package returns.
"""
from os import environ as _film_env
from math import sin, cos, sqrt, exp, pi, radians, hypot
from pathlib import Path
from random import Random
from functools import lru_cache
import base
import bpy
import numpy as np
from mathutils import Vector, Quaternion
from mathutils.noise import noise, fractal
from mathutils.bvhtree import BVHTree
import assets, supplied

NAME = 'SUMMIT_Deck'
SURFACE = 'SUMMIT_patina'
SEED_BEDS, SEED_EROSION, SEED_FILL, SEED_CHIPS = 479, 20321, 776, 1057
SEED_SHELL, SEED_SCRIBE, SEED_PITTING = 261, 7219, 1586
SEED_SPALL, SEED_CHOCKS = 2283, 83124
# Frame, y and z of the weak shell, radius, starting vy / vx.
RELEASE = ((99.85,-.374,138.452,.034,-.028,.413),
           (100.3,-.32,138.437,.013,.094,.471),
           (101.07,-.42,138.421,.019,-.22,.488),
           # Two slivers from beside the pecked grooves, travelling
           # only a hand's breadth to the lower seat in C3.
           (122.91,-.973,138.744,.027,-.063,.518),
           (124.04,-1.039,138.729,.013,-.113,.441))
H, R = base.P1_H, base.DECK / 2
COURSES = base.COURSES[198:]
N_FINE, SEED_FINE = 485, 2045
N_TOP, N_GAPS = 60, 7
N_HOLLOWS, N_HEAD, N_FIST, N_CHIPS, N_FLAKES = 12, 34, 130, 450, 32
N_SHELLS, N_LIME, N_SCALES, N_DIRT = 45, 6, 26, 6
# This is laid out from the survey direction, north up. The damaged southern
# rim leaves S1 to take the whole shadow at 137, just beyond the S1/A1 joint.
LOST = ('S0','N8','N3','E1','B4','EAST3','F1')
BEDSPLIT = ('E0','E3','E6','S4','A4','D4','N5','200E2','199E3','200N4')
BATTERED = ('E0','E2','E6','N6','N0','S5','C0','A4','W2','200E4','199E1')
PALE = ('E0','E6','N4','S4','200E2','B3','A4','D5')
INK = ('E4','E0','200E2','199E1')
# Block, relative centre in Y / Z, two radii and depth of the scour.
SCARPS={
    'E4':(.34,.48,.53,.32,.206), 'E3':(.64,.77,.51,.17,.134),
    'E0':(.75,.38,.41,.36,.167), 'E6':(.68,.42,.45,.3,.208),
    '200E1':(.67,.72,.69,.32,.175), '200E2':(.45,.66,.71,.29,.186),
    '200E3':(.66,.61,.53,.23,.139), '199E3':(.34,.53,.78,.32,.196),
    '199E0':(.81,.49,.60,.403,.21), 'S4':(.61,.88,.28,.25,.123),
    'A4':(.51,.73,.56,.27,.147),
}
SAND = (.404, .269, .157)
CORE = (.273, .178, .099)
GYPSUM = (.612, .502, .356)
LIME = (.53, .38, .23)

def tint(c,s):
    return (c[0]*s, c[1]*s, c[2]*s)

def blend(c,d,t):
    return (c[0]+(d[0]-c[0])*t, c[1]+(d[1]-c[1])*t, c[2]+(d[2]-c[2])*t)

class Batch:
    """Static mesh island per piece. Store dry mineral colours at the vertices."""
    def __init__(self, label):
        self.label = label
        self.pts, self.faces, self.patina = [], [], []

    def point(self, p, col, tooth=.78):
        i = len(self.pts)
        self.pts.append(p)
        self.patina.append((*col, tooth))
        return i

    def launch(self, coll, mat, smooth=True, angle=37):
        if not self.faces:
            return
        name=NAME+'_'+self.label
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.pts,[],self.faces)
        col=me.color_attributes.new(name=SURFACE,type='FLOAT_COLOR',domain='POINT')
        col.data.foreach_set('color',np.asarray(self.patina,dtype='f').ravel())
        me.materials.append(mat)
        if smooth:
            me.shade_smooth()
            me.set_sharp_from_angle(angle=radians(angle))
        me.update()
        ob=bpy.data.objects.new(name,me)
        coll.objects.link(ob)
        return ob

    def join(self, lower, upper):
        for i in range(len(upper)):
            self.faces.append((lower[i-1], lower[i], upper[i], upper[i-1]))

# ------------ The survey. Fill the interior as well as the visible risers.
def crown_plan():
    # Six irregular interior rows. The two broad flanking bands interrupt
    # these beds, and the north and south heads lap over both in turn.
    def row(key, y0, y1, xs):
        return [(key+str(i),x,y0,p,y1) for i,(x,p) in enumerate(zip(xs,xs[1:]))]
    s,n=-4.58,4.53
    l,r=-4.65,4.56
    pan = row('S', -R,s,[-R,-5.02,-2.86,-1.77,-.22,1,2.33,3.84,5.01,R])
    pan += row('N', n,R,[-R,-4.82,-3.06,-2.11,-.92,1.17,2.33,3.44,5.26,R])
    for key,x,x1,ys in [('W',-R,l,[s,-3.52,-1.83,-.25,.73,2.22,3.8,n]),
                        ('E',r,R,[s,-2.98,-1.9,-.65,.82,2.46,3.54,n])]:
        pan += [(key+str(i),x,y,x1,p) for i,(y,p) in enumerate(zip(ys,ys[1:]))]
    pan += row('A',s,-3.18,[l,-3.63,-1.86,-.43,.54,2.82,r])
    pan += row('B',-3.18,-1.64,[l,-2.97,-1.09,1.27,2.57,r])
    pan += row('C',-1.64,-.20,[l,-3.26,-2.31,-.34,.73,3.04,r])
    pan += row('D',-.20,1.26,[l,-3.64,-2.17,-.11,1.93,3.41,r])
    pan += row('EAST',1.26,3.02,[l,-2.74,-1.36,1.27,2.34,3.61,r])
    pan += row('F',3.02,n,[l,-3.37,-1.92,-.50,1.03,2.96,r])
    assert len(pan)==N_TOP+N_GAPS and len(LOST)==N_GAPS
    return pan

def bed_plan(num,rad,rng):
    """Long stretchers around the outer turn, rubble set between the inner stones."""
    w=1.38 if num==200 else 1.49
    a,b = (rad-w,rad) if num==200 else (rad,rad-w)
    for side in ('S','N','W','E'):
        width=a if side in 'SN' else b
        count=round(2*width/2.37)
        ends=[-width]+[-width+2*width*k/count+rng.uniform(-.36,.36) for k in range(1,count)]+[width]
        for i,(u,v) in enumerate(zip(ends,ends[1:])):
            op,cl=(-rad, -rad+w) if side in 'SW' else (rad-w,rad)
            box = (u,op,v,cl) if side in 'NS' else (op,u,cl,v)
            yield (str(num)+side+str(i),*box)
    a=rad-w
    n=round(2*a/1.48)
    for j in range(n):
        y=-a+2*a*j/n
        m=round(2*a/2.46)
        ends=[-a]+[-a+2*a*i/m+rng.uniform(-.49,.49) for i in range(1,m)]+[a]
        for i,(x,u) in enumerate(zip(ends,ends[1:])):
            yield (str(num)+'i'+str(j)+'_'+str(i),x,y,u,y+2*a/n)

@lru_cache(maxsize=1)
def crossing():
    return tuple(base.shadow_on(f)[:2] for f in range(113,141))

def under_wing(x,y):
    return min((x-p)**2+(y-q)**2 for p,q in crossing())

def geology(rng):
    c=rng.choices([LIME,(.482,.354,.227),(.611,.472,.311),(.513,.391,.284),
                   (.54,.356,.205),(.438,.315,.229)], [6,2,2,2,1,1])[0]
    return tint(c,rng.uniform(.876,1.09))

# Above the buried foot a few stones lean, with one end settled into a
# hollow. The winding joints are shared. The broken wedges part company.
# Offsets from plan at the four top corners SW, SE, NE, NW in metres.
WEDGES={
 'B3': ((.258,.021,-.103),(.374,.245,-.151),(-.001,-.154,-.027),(.026,-.244,.014)),
 'A4': ((.069,.169,-.034),(.083,.142,.034),(-.124,.028,.023),(.29,-.027,-.071)),
 'A3': ((.103,.084,-.072),(-.081,.127,.0),(.193,.026,-.004),(-.011,-.058,.048)),
 'A5': ((.16,.04,.064),(.004,.147,-.051),(-.051,.015,-.095),(.05,-.132,-.078)),
 'B2': ((.08,.046,-.166),(.183,.042,-.064),(-.06,-.119,.042),(-.023,-.027,-.039)),
 'C4': ((.032,-.039,-.047),(-.046,.191,-.082),(-.132,.015,.001),(.0,.0,.0)),
 'C5': ((.109,.273,-.151),(-.051,.082,-.134),(.019,-.066,-.034),(-.023,.005,.047)),
 'C3': ((.138,-.048,-.039),(.0,-.054,-.058),(-.085,-.057,.018),(-.039,.038,-.039)),
 'EAST4': ((-.329,.107,-.054),(-.12,.08,.031),(-.012,-.112,-.06),(-.044,-.066,-.097)),
 'EAST0': ((.068,.0,.095),(-.098,.098,.02),(-.315,.017,-.09),(.0,-.027,-.09)),
 'D5': ((-.076,.073,.031),(-.021,-.053,-.01),(.019,-.127,-.093),(.136,-.19,-.078)),
 'N4': ((-.097,.114,-.077),(.0,.069,-.006),(-.05,.042,.06),(.178,-.02,-.014)),
 'F2': ((-.276,.183,-.154),(-.277,.109,-.063),(-.01,-.021,.036),(-.04,-.051,-.046)),
 'F0': ((.08,.075,-.096),(-.061,-.022,.0),(.289,-.193,.0),(.01,-.006,.037)),
}
def offset(delta,u,v,h):
    a,b,c,d=delta
    return tuple(h*((1-v)*((1-u)*a[i]+u*b[i])+v*((1-u)*d[i]+u*c[i])) for i in range(3))

def plane_distort(x,y,num):
    amp=.133 if num==201 else .069
    return (x + amp*(.64*sin(y*1.2+x*.57)+noise((x*.51,y*.54,num*.4))),
            y + amp*(.74*sin(x*1.34+y*.37)+noise((x*.91,y*.84,num*.7))))

# ------------ A block has a struck core and an older, weathered crust.
# The surface lattice has extra samples on the arrises. The lower cap is
# closed with a fan as it is in permanent contact with the preceding bed.
@lru_cache(maxsize=200)
def lattice(nx,ny,nz,both):
    ii=[]; faces=[]
    def ring(k):
        return ([(i,0,k) for i in range(nx)] + [(nx,j,k) for j in range(ny)] +
                [(nx-i,ny,k) for i in range(nx)] + [(0,ny-j,k) for j in range(ny)])
    for k in range(nz+1):
        row=ring(k)
        start=len(ii)
        ii.extend(row)
        if k:
            for j in range(len(row)):
                b=start+j
                a=b-1 if j else start+len(row)-1
                faces.append((a-len(row),b-len(row),b,a))
    for k in (0,nz):
        if not k and not both:
            middle=len(ii)
            ii.append((nx*.5,ny*.5,0))
            for j in range(len(row)):
                faces.append((j,(j-1)%len(row),middle))
            continue
        st=(nx+ny)*2*k
        key={p[:2]:i+st for i,p in enumerate(ring(k))}
        for i in range(1,nx):
            for j in range(1,ny):
                key[i,j]=len(ii)
                ii.append((i,j,k))
        for i in range(nx):
            for j in range(ny):
                f=(key[i,j],key[i+1,j],key[i+1,j+1],key[i,j+1])
                faces.append(f if k else f[::-1])
    u=np.array(ii,dtype=float)/[nx,ny,nz]
    return u,faces

def wear_uprights(points,first,nx,ny,rows,amount):
    # A narrow streak on the side of an inner block catches the sun. Round
    # the exposed teeth laterally into the neighbouring surfaces while
    # leaving the arris and the top lattice completely alone.
    cols=(nx+ny)*2
    end=first+cols*(1+rows)
    p=np.asarray(points[first:end]).reshape((rows+1,cols,3))
    q=amount*np.minimum(1.,.54*np.minimum(np.arange(rows+1),np.arange(rows,-1,-1))).reshape((-1,1,1))
    for _ in range(3):
        neighbours=(np.roll(p,1,axis=1)+np.roll(p,-1,axis=1))
        p=p+q*(neighbours*.5-p)
    points[first:end]=list(map(tuple,p.reshape((-1,3))))

def erode(batch,key,rect,z0,zt,num,rng,detail,c,split=0):
    x0,y0,x1,y1=rect
    w,d,h=x1-x0,y1-y0,zt-z0
    nx,ny=[max(4,round(detail*(.48+.37*s))) for s in (w,d)]
    nz=max(4,round(detail*.52))
    if 'i' in key and num<201: nx=ny=nz=3
    q=rng.uniform(.65,1.25)
    wear=rng.uniform(.018,.092) if detail>=10 else .066
    if key in BATTERED: wear=.137
    if key in ('B3','A3','EAST4','C4','F0'): wear=.104
    if key in ('E5','C2'): wear=.045
    radius=[rng.uniform(.47,1.59)*wear for _ in range(8)]
    if key in BATTERED:
        radius[rng.choice((5,7))]=min(.44,w*.415,d*.425)
    tilt_x,tilt_y=rng.uniform(-.034,.034),rng.uniform(-.03,.03)
    if key in ('C2','D2','S1','B1','EAST2'): tilt_x*=.36;tilt_y*=.4
    dx,dy=rng.uniform(-.033,.033),rng.uniform(-.03,.03)
    skew=rng.uniform(-.028,.028)
    if key in ('S5','A4','W4','C4','S6','N6','B3','E2','F2','EAST5','200E1','200E4'):
        tilt_x,tilt_y=tilt_x*3.6,tilt_y*3.9
        dx,dy=dx*2.73,dy*2.42
        skew*=2.14
    seed=rng.uniform(3.,74.)
    prng=np.random.default_rng(rng.randrange(2**31))
    # Organised pockets of spalling on the more weathered east-facing sides.
    cups=[]
    if detail>9 and key not in ('E5','C2','D2','EAST2','B1'):
        for j in range(rng.randint(1,6)):
            side=rng.choice([1,1,1,3,5,5])
            if side==1: centre=(w,rng.uniform(.0,d),rng.uniform(.03,h))
            elif side==3: centre=(rng.random()*w,d,rng.uniform(.2,h))
            else: centre=(rng.random()*w,rng.random()*d,h)
            a=rng.uniform(.084,.345)
            cups.append((centre,(a,rng.uniform(.62,1.48)*a,a*rng.uniform(.34,.97)),a*rng.uniform(.13,.56)))
    # Some edges still carry the rough stone, others have been trodden on
    # for centuries. Soft fronts have shells left proud and undercut lips.
    sheltered=num==201 and under_wing(.5*(x0+x1),.5*(y0+y1))<1.66
    foot_polish=.90 if sheltered else (.34+.48*abs(sin(seed)))
    if key in ('E5','C2','D2'): foot_polish=.94
    if num<201: foot_polish=.31
    # A few strikes shear off planar corners. They leave fresh flat faces
    # shorter and paler than the surrounding karst pockets.
    knocks=[]
    cuts=Random(int(seed*3958))
    if detail>8 and key not in ('E5','C2'):
        for n in range(cuts.randint(1,5)):
            a,b,e=[cuts.uniform(.28,1.3)*cuts.choice((-1,1)) for i in range(3)]
            if n==0: a,e=abs(a),abs(e)
            if n==1: b=0
            if n==2: a=0
            depth=cuts.uniform(.044,.19) if key not in BATTERED else cuts.uniform(.11,.33)
            # Keep the upstream north edge of D2 high. A deep diagonal
            # break here would split the leading shadow at f122 as well.
            if key=='D2' and b>0 and e>0:
                depth*=.185
            knocks.append((a,b,e,depth))
    if key=='C4':
        # The vertical chip has lost its tip at the open angle over B4.
        knocks.extend([(1.,-.92,.08,.239),(.378,-1.,.81,.207)])
    if key=='A3':
        knocks.append((1.,.97,.12,.24))
    if key=='D5':
        knocks.append((-.46,.91,.31,.295))
    if key=='B3':
        knocks.append((.35,-.65,.571,.202))
    bed_z=rng.uniform(.47,.8)*h
    scar=SCARPS.get(key)
    if scar:
        # Main shell-like spall and the smaller pockets sharing its upper
        # margin. The iron skin wears more slowly than the calcite below.
        yc,zc,span_xy,hh,depth=scar
        scale_rng=Random(int(3712*seed))
        bowls=[(yc*d,zc*h,span_xy,hh,depth)]
        for j in range(scale_rng.randint(6,14)):
            oy=scale_rng.uniform(-1.,1.)
            oz=scale_rng.uniform(-.71,1.14)*sqrt(1-.73*oy*oy)
            ra=scale_rng.uniform(.043,.156)
            bowls.append((yc*d+oy*span_xy,zc*h+oz*hh,ra,ra*scale_rng.uniform(.39,1.17),scale_rng.uniform(.53,1.27)*ra))
    else:
        bowls=[]
    for half in ([0,1] if split else [0]):
        level=max(5,round(nz*((1-bed_z/h) if half else bed_z/h))) if split else nz
        uvz,faces=lattice(nx,ny,level,bool(half))
        first=len(batch.pts)
        if split and half:
            batch.half=(first,len(batch.faces))
        # Warp the grid within each face, leaving the shared vertices welded.
        p=uvz+(prng.random(uvz.shape)-.5)*.53/[nx,ny,level]*((uvz!=0)&(uvz!=1))
        p-=.078*np.sin(p*2*pi)
        for u,v,t in p.tolist():
            # The rounded hull is star-shaped in each half of a split
            # block. Radial erosion preserves the ordering of the samples
            # even next to a deep scoop or a thin broken feather edge.
            zbase=bed_z+.036 if half else 0.
            part=(h-zbase if half else bed_z) if split else h
            x,y,local=u*w,v*d,t*part
            z=zbase+local
            ix,iy,iz=int(u>.5),int(v>.5),int(t>.5)
            r=radius[ix+iy*2+iz*4]
            r*=1+.52*noise((x*2.68,y*3.25,z*3.5+seed))
            if split and half!=iz: r*=.39
            r=min(r,w*.43,d*.43,part*.42)
            rx=max(r-x,0) if not ix else max(x-w+r,0)
            ry=max(r-y,0) if not iy else max(y-d+r,0)
            rz=max(r-local,0) if not iz else max(local-part+r,0)
            length=sqrt(rx*rx+ry*ry+rz*rz)
            ax,ay,az=((ix*2-1)*rx/max(length,.001),(iy*2-1)*ry/max(length,.001),(iz*2-1)*rz/max(length,.001))
            # Rain pockets and soft strata erode back from the crust.
            layer=noise((x*1.72+seed,y*1.59,z*10.6))
            tooth=fractal((x*4.6,y*4.6+seed,z*5.4),.8,2.,3)
            crag=fractal((x*1.66+seed,y*1.46,z*1.48),.71,2.,3)
            pocket=0.
            for (px,py,pz),(a,b,e),strength in cups:
                rr=((x-px)/a)**2+((y-py)/b)**2+((z-pz)/e)**2
                if rr<1.18:
                    pocket=max(pocket,strength*base.ease(1.18-rr+.29*tooth))
            scoop=0.
            if ix and bowls:
                for cy0,cz0,wy,wz,depth in bowls:
                    rr=((w-x)/.32)**2+((y-cy0)/wy)**2+((z-cz0-.044*layer)/wz)**2
                    if rr<1.69:
                        scoop=max(scoop,(.86+.24*tooth)*depth*base.ease(1.58-1.43*rr+.61*tooth))
            pocket=max(pocket,scoop)
            if key=='200S2' and az>.7:
                # The second step flashes past below the south lip. Shallow
                # pocks keep the broad abraded face from catching a sharp glint.
                pocket*=.32
            crust=min(1.,abs(ax)+abs(ay))
            cut=(.026*crag+.028*tooth+.037*crust*layer)*q-pocket-(.018+.05*crust)*max(0,abs(tooth)-.31)
            if key in ('E5','C2') and (ax>.9 or az>.9): cut*=.43
            if split:
                dist=t if half else 1-t
                seam=max(0.,1-dist*5.5)
                cut*=1-seam*.83
                cut-=crust*seam*(.033+.026*crag)
            if num==201 and iz and az>.1:
                cut*=1-foot_polish*.43*az
            cx,cy,cz=x-w*.5,y-d*.5,local-part*.5
            span=max(.041,ax*cx+ay*cy+az*cz)
            scale=max(.59,1+(r-length+cut)/span)
            oldscale=scale
            for aa,bb,ee,kdepth in knocks:
                far=(w*abs(aa)+d*abs(bb)+h*abs(ee))*.5
                delta=zbase+part/2-h/2
                dot=cx*aa+cy*bb+cz*ee
                if dot>.04:
                    limit=(far-delta*ee-kdepth+.021*tooth)/dot
                    scale=min(scale,max(.51,limit))
            broken=base.clamp((oldscale-scale)*16)
            x=w*.5+cx*scale
            y=d*.5+cy*scale
            z=zbase+part*.5+cz*scale
            xw,yw=plane_distort(x0+x,y0+y,num)
            xw+=dx*(z/h)+(y-d*.5)*skew
            yw+=dy*(z/h)-(x-w*.5)*skew
            if split:
                joint_profile=.052*fractal((x*1.74,y*1.57,seed),.75,2.,4)+.071*(x/w-.5)
                z+=joint_profile*(1-(z-zbase)/part if half else z/part)
            zw=z0+z+tilt_x*(x/w-.5)+tilt_y*(y/d-.5)
            if num==199: zw=max(base.SUMMIT_Z-.104,zw)
            if key=='D2':
                yw+=.041*(y/d)**3*base.ease(z/h)
            if key in WEDGES:
                a1,a2,a3=offset(WEDGES[key],x/w,y/d,base.ease(.16+z/h))
                xw+=a1
                yw+=a2
                zw+=a3
            # Honey crust, pale newly exposed interior, darker clay at the foot.
            col=tint(c,1+.108*crag+.079*layer+.067*tooth)
            if z<.27: col=blend(col,CORE,.64*base.ease(1-z/.27))
            if pocket>.01: col=blend(col,(.754,.61,.41) if key in PALE else GYPSUM,min(.86,pocket*10))
            if split and seam>0:
                col=blend(col,(.344,.17,.064) if key!=BEDSPLIT[-1] else CORE,seam*.75)
            if key in INK:
                stain=base.ease(1-abs(y-d*.65+.025*tooth+.036*crag)/.14)*base.ease((z-.18)*2)
                col=blend(col,(.20,.143,.10),.74*stain*max(0,ax))
            rim=base.ease(1-min(x,y,w-x,d-y)/.18)
            polish=base.clamp(foot_polish*base.ease(1-(h-z)/.155)*(.99-.65*rim))
            if key=='E5' and ax>.7: polish=.76
            if key=='C2': polish=max(.66,polish)
            if scoop>.006:
                col=blend(col,(.743,.581,.397),min(.88,scoop*8))
            # Edge case-hardening, worn track across the softer tops, spots
            # of fresh break and a darker pellicle where water dissolved out.
            col=tint(col,1-.14*rim*max(0,az)+.046*polish)
            col=blend(col,(.71,.543,.361) if key not in PALE else (.79,.654,.456),broken*.71)
            grain=base.clamp(.84-.69*polish+.14*rim+.17*tooth-.18*broken)
            aged=base.clamp(crust*base.ease((z/h-.07)*3.6)*(.77+1.97*layer+.8*tooth))
            if z>.23:
                col=blend(col,(.282,.213,.158),aged*(.46 if scar else .27))
            # The lower exposed bed carries the same dark skin as 198.
            # The tread is wind-scrubbed, with islands of hard old crust
            # on edges, hanging over the friable yellow strata below.
            a=fractal((xw*1.24+seed,yw*1.77,zw*1.18),.72,2.3,4)
            exterior=base.clamp(.5+.56*crust+.42*rim+.47*a-.61*polish-.52*broken)
            stone_age=base.clamp(.64+.39*a+.17*crag-.78*broken-.7*polish)
            if num<201:
                fade=base.ease((zw-135.3)/2.66)
                col=blend(col,(.472,.298,.165),.248*(1.-.62*fade))
                col=tint(col,.657+.227*fade+.135*broken)
            elif z>h-.35 and key in ('D2','C2','A1','EAST2'):
                col=blend(col,(.671,.521,.354),(.34+.16*polish)*base.ease((z-h+.31)/.29))
            if num==201:
                col=tint(col,1.-.23*exterior)
            col=blend(col,(.239,.165,.102),.263*stone_age*exterior)
            col=tint(col,1.+.16*a+.052*tooth)
            if key in ('C3','D3','A3','C4','B0','EAST1','W3','N5','B2'):
                loft=base.ease((z-h+.42)/.255)
                ash=base.ease(.65+.82*a+.17*crag-.63*broken)
                factor={'B0':.59,'C3':.77,'A3':.52,'N5':.59,'B2':.39,'C4':.55}.get(key,.325)
                col=blend(col,(.187,.141,.118),factor*ash*loft)
            batch.point((xw,yw,zw),col,grain)
        if key in WEDGES or (num==201 and key[0] in 'BCDAF' and key not in LOST):
            wear_uprights(batch.pts,first,nx,ny,level,.42 if key in ('C4','A4','D5') else .24)
        if key=='D4' and half:
            # Feather the upper rim seen almost in silhouette on the
            # pull-over. Work across each row without flattening the bedding.
            cols=2*(nx+ny)
            for row in (level,level-1,level-2):
                i=first+row*cols
                pts=np.asarray(batch.pts[i:i+cols])
                gain=np.clip((2.27-pts[:,0])*5.,0.,1.)
                for step in range(3):
                    mid=(np.roll(pts,1,axis=0)+np.roll(pts,-1,axis=0))*.5
                    pts+=.538*gain[:,None]*(mid-pts)
                batch.pts[i:i+cols]=list(map(tuple,pts))
        batch.faces.extend(tuple(a+first for a in f) for f in faces)

    if split:
        batch.tied=(len(batch.pts),len(batch.faces))
        intact_ligament(batch,x0,y0,z0+bed_z,w,d,num,seed,c)

def intact_ligament(batch,x,y,z,w,d,num,seed,color):
    """Tie the two halves of each bedding fault together at the heart."""
    lo,hi=[],[]
    for i in range(20):
        t=2*pi*i/20
        r=.307+.042*noise((cos(t)*4,sin(t)*4,seed))
        u=x+w*(.445+r*cos(t))
        v=y+d*(.5+r*sin(t))
        xx,yy=plane_distort(u,v,num)
        lo.append(batch.point((xx,yy,z-.17),tint(color,.55)))
        hi.append(batch.point((xx,yy,z+.17),tint(color,.61)))
    batch.join(lo,hi)
    batch.faces.extend([lo[::-1],hi])

def masonry():
    rng=Random(SEED_BEDS)
    groups={}
    gaps=[]
    plans=[list(bed_plan(num,rad,rng)) for num,bottom,top,rad in COURSES[:2]]+[crown_plan()]
    for (num,bottom,top,rad),plan in zip(COURSES,plans):
        for i,(k,x,y,u,v) in enumerate(plan):
            draw=Random(SEED_EROSION+num*100+i)
            if k in LOST:
                gaps.append((k,x,y,u,v))
                continue
            mx,my=(x+u)*.5,(y+v)*.5
            if num==201:
                height=H+draw.uniform(-.099,.036)
                if mx>.91 and mx<4.75 and -2.3<my<3.56:
                    height+=draw.uniform(.026,.156)
                if under_wing(mx,my)<.9: height=H+draw.uniform(-.028,.012)
                if k in ('S2','A4','E2','D5','W4','N7','F0','F2','S6','C5'):
                    height-=draw.uniform(.108,.31)
                if k=='S1':height=H-.044
                # Abrupt drops and a few buckled corners set off the intact
                # run in the middle of the terrace.
                if k in ('S7','B3','C3','W3','N0','N5','EAST0'): height-=.109
                if k in ('E4','C4','D4','EAST5','A4'): height+=.059
                detail=24 if mx>2 or my<1.5 else 19
                group='201_'+k[0] if k not in ('E5','C2') and k not in FAULTS and k not in PIT_STONES else '201_cut_'+k
            else:
                height=top+draw.uniform(-.092,.003)
                detail=(6 if 'i' in k else (21 if 'E' in k or 'N' in k else 12))
                if k in ('199E2','200N2','200E0','200W1','199W3','199N2'):
                    height-=draw.uniform(.12,.282)
                group=k if k in PIT_STONES else str(num)+'_'+k[3]
            if 'i' in k: detail=4
            if k in SCARPS: detail=33 if num==201 else 27
            # Keep the polygon allowance on the crossing. The back and
            # north risers are never seen this close.
            if num<201 and 'N' in k: detail=14
            if num<201 and 'W' in k: detail=10
            if num==201 and k.startswith('N'): detail=15
            if num==201 and k.startswith('F'): detail=15
            if num==201 and k.startswith('W'): detail=18
            # Keep the lower grid of this split clear of its bent crease.
            if k=='S4': detail=31
            if group not in groups: groups[group]=Batch(group)
            space=draw.uniform(.016,.037) if num==201 else draw.uniform(.012,.025)
            rect=(x+space,y+space,u-space,v-space)
            erode(groups[group],k,rect,bottom-(.104 if num==199 else .167),height,num,draw,detail,geology(draw),k in BEDSPLIT)
    return groups,gaps

# ---------- What is left between the blocks
def down(tree,x,y):
    return tree.ray_cast((x,y,H+1),(0,0,-1),H-base.SUMMIT_Z+1.1)[:2]

def field(groups):
    """Only the summit is relevant to gravity. Avoid depsgraph evaluation."""
    verts, faces=[],[]
    for batch in groups.values():
        f=len(verts)
        if f==0:
            faces.extend(batch.faces)
        else:
            faces.extend((f+p[0],f+p[1],f+p[2],f+p[3]) if len(p)==4
                         else tuple(f+j for j in p) for p in batch.faces)
        verts.extend(batch.pts)
    return BVHTree.FromPolygons(verts,faces)

def collapse(groups,gaps):
    # Buried floors under the open joints. Use the preceding seat where the
    # stretcher goes missing. Broken rubble has slid towards its centre.
    b=groups['fill']=Batch('broken_core')
    rng=Random(SEED_FILL)
    for num,bottom,top,rad in COURSES:
        h=top-(.44 if num<201 else .92)
        sz=rad-1.03
        lid=[]
        for z in (bottom-.05,h):
            ids=[b.point((x*sz,y*sz,z),CORE) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
            lid.append(ids)
        b.join(*lid)
        b.faces.extend((lid[0][::-1],lid[1]))
    for k,x,y,u,v in gaps:
        a=0 if k in ('F1','B4','EAST3') else .18
        z=H-{'B4':.61,'N8':1.0,'EAST3':.33,'F1':.66,'E1':.83,'S0':.93,'N3':.55}[k]
        l=len(b.pts)
        erode(b,k,(x+a,y+a,u-a,v-a),COURSES[2][1]-.15,z,201,rng,11,tint(SAND,.9))
        for i in range(l,len(b.pts)):
            xx,yy,zz=b.pts[i]
            rx,ry=(xx-(x+u)/2)/(u-x),(yy-(y+v)/2)/(v-y)
            ht=base.clamp((zz-COURSES[2][1]+.08)/.25)
            noise1=fractal((xx*3.1, yy*3.6, zz*.52),.72,2.5,3)
            zz+=ht*(.064*noise1-.14*exp(-9*(rx*rx+ry*ry))+.104*rx)
            b.pts[i]=(xx,yy,zz)

# Broken backing pieces chocking dirt and loose sand in the gaps. They
# bear below the crests, down on the previous course or the core fill.
CHOCKS=(
  ((2.634,-1.947,3.447,-1.401),.48),
  ((3.325,-1.924,3.737,-1.386),.512),
  ((1.581,-4.857,2.16,-4.341),.265),
  ((3.41,-2.121,4.083,-1.823),.675)
)
def backing(groups):
    r=Random(SEED_CHOCKS)
    b=groups['fill']
    for i,(area,drop) in enumerate(CHOCKS):
        erode(b,'backing'+str(i),area,H-1.19,H-drop,201,r,12,tint(geology(r),.81))

def drift_shape(batch,tree,rng,p,sx,sy,rise,c,yaw,cupped,bank=0):
    """An asymmetric deposit. Grade the margins into the host stone, with
    the lee slope against the riser and a shallow bowl in the middle."""
    u,v,n=frame(Vector((0,0,1)),yaw)
    rows,cols=11,18
    walk=abs(p.x-.8)<.001 and abs(p.y+.32)<.001
    if walk:
        rows,cols=19,33
        p.z-=.09
    # Wedge left at the head of the break on B4. Below the chock
    # the steeper slope must run all the way to the lower sand bed.
    tongue=abs(p.y+1.56)<.001 and abs(p.x-3.07)<.001
    if tongue:
        sx,sy=.767,.569
        rows,cols=24,26
        rng=Random(4119)
    seed=rng.uniform(1,143)
    low=p.z-.271
    sheltered=max(abs(p.x),abs(p.y))<R-.75
    ids=[]
    for j in range(rows+1):
        row=[]
        for i in range(cols+1):
            fu=2*(i+rng.uniform(-.21,.21))/cols-1
            fv=2*(j+rng.uniform(-.21,.21))/rows-1
            co=p+u*(sx*fu)+v*(sy*fv)
            var=fractal((co.x*6.4,co.y*6.4,seed),.87,2.6,3)
            floor=down(tree,co.x,co.y)[0]
            f=fu*fu+fv*fv+.31*var
            amp=base.clamp(1.-max(0.,f))**1.1
            # Silt laps up the wall, and almost disappears towards the tread.
            z=rise*(amp*(1+bank*fv)-cupped*exp(-f*3.5))+.017*var
            z+=min(0.,.08*(.51-f))-.003
            if floor:
                change=floor.z-p.z
                z+=.57*min(.032,max(-.115,change))
                # In an open slot the deposit continues down to the joint
                # floor. At an exposed shoulder let the free slope fall away.
                if sheltered:
                    low=min(low,floor.z-.032)
                if sheltered and change<-.124:
                    d=tree.find_nearest((co.x,co.y,co.z+z),.55)[-1]
                    exposed=base.ease(((d or .55)-.076)/.266)
                    ratio=base.ease(f*1.22-.126)
                    z-=min(-change-.082,.255)*exposed*(.53+.47*ratio)

            if tongue:
                # Scallop the edge where the sand has blown away
                # between the exposed chips.
                bank_height=base.ease((f+.117*var-.163)*1.23)
                z-=.217*bank_height+.026*base.ease(.48+.92*fu)
                z-=.084*base.ease((fv+.49*fu+.23)*2.1)
            if abs(p.x-2.58)<.001 and abs(p.y-3.1)<.001:
                # Against the broken seat of EAST3 the old filling trails
                # beneath the keystone. Let its exposed edge fall away.
                z-=.038+.119*base.ease(f+.42*var)+.075*base.ease(-fv-.4)
            if walk:
                # The edge of this fan is particularly exposed at f125.
                # Let the tail drop away into the open slot, well below
                # the tread. The middle against the wall stays high.
                z-=.115*base.ease(1.04*f)+.074*base.ease((fu-.11)*1.4)
                z-=.041*base.ease(.59+fv*.82)
            if i==0 or i==cols or j==0 or j==rows:
                z=min(-.125,z-.085)
            low=min(low,co.z+z-.029)
            row.append(batch.point((co.x,co.y,co.z+z),tint(c,(1.+.146*var)*(.708 if walk else 1.))))
        ids.append(row)
    for j in range(rows):
        for i in range(cols):
            batch.faces.append((ids[j][i],ids[j][i+1],ids[j+1][i+1],ids[j+1][i]))
    outline=ids[0][:-1]+[row[-1] for row in ids[:-1]]+ids[-1][:0:-1]+[row[0] for row in ids[:0:-1]]
    foot=[]
    for i in outline:
        x,y,z=batch.pts[i]
        foot.append(batch.point((x,y,max(base.SUMMIT_Z+.03,low)),tint(c,.72)))
    batch.join(foot,outline)
    batch.faces.append(foot[::-1])

def packed_lens(groups):
    """A survivor of the mortar bedding between C2 and D2. The level,
    worn part of the joint receives the passing wing. At either end the
    binder has gone and the soft centre has dropped out of the gap."""
    r=Random(805)
    b=groups['lick']=Batch('worn_gypsum_joint')
    rows=[]
    nx,ny=67,10
    for i in range(nx+1):
        t=i/nx
        x=-1.72+1.32*t
        y=plane_distort(x,-.20,201)[1]-.013
        fall=.185*base.ease(1-t/.282)+.163*base.ease(1-(1-t)/.115)
        level=H-.017 + .004*noise((x*7.1,12.,2.))
        ids=[]
        for j in range(ny+1):
            u=j/ny*2.-1.
            xx=x+r.uniform(-.006,.006)
            yy=y+.103*u+r.uniform(-.005,.005)
            var=fractal((xx*21,yy*24,1.3),.71,2.32,3)
            dip=.009*base.ease((x+1.41)/-.091+.29*var)
            z=level+.005*var+.005*u*u-dip-fall*(1.+.17*var)-.082*base.ease((abs(u)-.67)*3)
            col=tint((.513,.395,.27),1+.22*var-.35*base.ease(5*fall))
            ids.append(b.point((xx,yy,z),col,.46))
        rows.append(ids)
    for lo,hi in zip(rows,rows[1:]):
        for j in range(ny):
            b.faces.append((lo[j],hi[j],hi[j+1],lo[j+1]))
    outline=[row[0] for row in rows[:-1]]+rows[-1][:-1]+[row[-1] for row in rows[:0:-1]]+rows[0][:0:-1]
    foot=[b.point((*b.pts[k][:2],H-1.02),CORE) for k in outline]
    b.join(foot,outline)
    b.faces.append(foot[::-1])
    # Lime crumbs and small pinning chips caught at the broken ends.
    ground=field(groups)
    for i in range(40):
        x=r.gauss(-1.398 if i%3 else -.628,.083)
        y=plane_distort(x,-.20,201)[1]+r.gauss(-.01,.024)
        p,n=down(ground,x,y)
        if not p or n.z<.81 or p.z<H-.112: continue
        rad=r.uniform(.006,.024)
        flint(b,r,p,n,r.uniform(-.37,.37),rad,rad*r.uniform(.27,.78),rad*.81,
              tint(GYPSUM,r.uniform(.56,1.06)),'gravel')


# Trapped fines survive in short stretches, held in place by gallets
# of the same rough core stone. End profiles disappear into the gap.
# Plan stations along N-S and E-W joints in metres, before plane distortion.
#                  x        y     length  width   drop   fall (m)  rise at cheeks
JOINTS=(
    (1, -.34,  -1.106, .652,.296,.144,  .034,.021),
    (1, -.11,    .78,  .539,.207,.096,  .006,.028),
    (1, -.11,    .035, .414,.188,.073, -.023,.017),
    (1,-2.31,   -.574, .524,.155,.075, -.021,.023),
    (1, 1.27,  -2.34,  .692,.351,.324,  .107,.034),
    (1, 2.997,  -.985, .682,.316,.269, -.038,.024),
    (0, -.69,  -1.64,  .511,.187,.041,  .031,.022),
    (0,  .957, -1.64,  .633,.249,.148, -.024,.028),
    (0, 1.847,  -.20,  .464,.278,.122,  .051,.023),
    (0,-1.187, -3.18,  .457,.381,.131, -.061,.048),
    (0, -.29,  -3.18,  .615,.347,.175,  .032,.051),
    (0,-3.575, -1.64,  .371,.304,.092, -.032,.043),
    (0,-4.146,  -.20,  .493,.306,.109,  .025,.035),
    (0,-1.203,  1.26,  .402,.185,.086, -.031,.023),
    (0,-.014,   1.26,  .355,.178,.061,  .023,.015),
    (1,-2.86,  -5.027, .471,.277,.246,  .019,.035),
    (1,-2.86,  -5.55,  .348,.244,.232, -.021,.036),
)

def bedding_shims(groups):
    g=groups['detritus']=Batch('lenticular_backing')
    fines=groups['matrix']=Batch('sandy_beds')
    rock=groups['grus']=Batch('marl_splinters')
    r=Random(8741)
    seats=[]
    for i,(vertical,x,y,a,b,drop,fall,rim) in enumerate(JOINTS):
        if i:
            drop+={1:.064,2:.088,3:.063,4:.15,5:.132,6:.128,7:.085,
                   8:.093,9:.118,10:.145,11:.056,12:.112,13:.06,14:.034}.get(i,.067)
            a*=.86
        vx,vy=(0.,1.) if vertical else (1.,0.)
        # Below the lip of C2 loose chips land on the blade of
        # tightly compacted fines remaining behind the joint stone.
        cols=23 if a>.5 else 17
        wide=10
        rows=[]
        hue=tint((.326,.245,.161),r.uniform(.608,.975))
        if i==0: hue=(.294,.209,.136)
        for j in range(cols+1):
            row=[]
            for k in range(wide+1):
                t=((j+r.uniform(-.268,.268))/cols-.5)*2
                u=((k+r.uniform(-.236,.236))/wide-.5)*2
                px,py=plane_distort(x+a*t*vx-b*u*vy,y+a*t*vy+b*u*vx,201)
                # settle into a shallow trough, with a few grains high
                # against either wall and a steeper tail against the wind.
                n=fractal((px*12,py*13,5.47),.69,2.54,3)
                shape=t*t+.57*u*u+n*.14
                z=H-drop+fall*t*.53+rim*(u*u-.27)+n*.023
                z-=.343*base.ease((shape-.367)*1.52)
                if j in (0,cols) or k in (0,wide): z-=.109
                wash=1.-.47*base.ease((H-drop-z)/.25)
                row.append(fines.point((px,py,z),tint(hue,wash*(1+n*.32)),.43))
            rows.append(row)
        for lo,hi in zip(rows,rows[1:]):
            for k in range(wide): fines.faces.append((lo[k],hi[k],hi[k+1],lo[k+1]))
        rimids=[row[0] for row in rows[:-1]]+rows[-1][:-1]+[row[-1] for row in rows[:0:-1]]+rows[0][:0:-1]
        foot=[fines.point((*fines.pts[k][:2],H-1.07),CORE) for k in rimids]
        fines.join(foot,rimids)
        fines.faces.append(foot[::-1])
        # Crowns of angular chinking pieces show through the binding sand.
        size=r.uniform(.062,.14)
        for j in range(r.randint(1,3)):
            t=r.choice([-.44,-.27,.38])+.144*j
            if i==0: t=-.68+.49*j
            xx,yy=plane_distort(x+a*t*vx,y+a*t*vy,201)
            height=H-drop+r.uniform(-.011,.041)-.031*abs(t)+fall*t*.5
            if i==0: height-=.015
            length=size*r.uniform(.61,1.47)
            u=.86*length if vertical else length*1.16
            v=length if vertical else .63*length
            # Rinded wedges disappear all the way into the buried seat.
            loops=[]
            m=r.randint(5,7)
            spin=r.uniform(-.77,.77)
            ring=[]
            for k in range(m):
                ang=2*pi*(k+r.uniform(-.31,.31))/m
                ring.append((cos(ang)*u*r.uniform(.69,1.02),sin(ang)*v*r.uniform(.82,1.23)))
            col=tint(geology(r),r.uniform(.61,.94))
            for radius,z in ((.83,H-.994),(1.18,height-.102),(.92,height-.026),(.74,height)):
                loop=[]
                for tx,ty in ring:
                    rx,ry=tx*radius,ty*radius
                    co=(xx+cos(spin)*rx-sin(spin)*ry,yy+sin(spin)*rx+cos(spin)*ry,
                        z+.134*rx+.19*ry+r.uniform(-.013,.014))
                    loop.append(g.point(co,tint(col,r.uniform(.62,1.13))))
                if loops: g.join(loops[-1],loop)
                else: g.faces.append(loop[::-1])
                loops.append(loop)
            g.faces.append(loop)
        seats.append((vx,vy,x,y,a,b,drop))
    # The shadows stay completely geometric. The small shell fragments on
    # either bank are seated on actual sand, chocks or stones by ray.
    tree=field(groups)
    for i,(vx,vy,x,y,a,b,drop) in enumerate(seats):
        occupied=[]
        for k in range(r.randint(31,68)):
            s=r.gauss(.13,.48)*a
            t=r.gauss(0,.37)*b
            px,py=plane_distort(x+s*vx-t*vy,y+s*vy+t*vx,201)
            p,n=down(tree,px,py)
            if not p or n.z<.77 or p.z<H-drop-.103: continue
            if under_wing(px,py)<.14: continue
            if i==0 and -1.21<py<-.936 and px>-.45: continue
            size=.006+.044*r.random()**3.4
            if any((p-pos).length<.81*(size+w) for pos,w in occupied): continue
            ratio=r.uniform(.237,.89)
            ht=size*r.uniform(.18,.84)
            spin=r.uniform(-1.,1.)+vy*pi*.5
            u0,v0,_=frame(n,spin)
            good=True
            for spot in (p-u0*size*.56,p+u0*size*.56,p-v0*ratio*size*.53,p+v0*ratio*size*.53):
                q,_=down(tree,spot.x,spot.y)
                if not q or abs(spot.z-q.z)>.26*ht+.0019:
                    good=False
                    break
            if not good: continue
            col=tint(geology(r),r.uniform(.49,1.14))
            if k%7==4: col=GYPSUM
            flint(rock,r,p+n*(.208*ht),n,spin,size,size*ratio,ht,col,'gravel')
            occupied.append((p,size))


def north_fillet(groups):
    """Consolidated lime and sand on an old backing piece. A shallow,
    asymmetric fall at the edge of the 17 cm lower seat behind D2."""
    b=groups['saddle']=Batch('clay_fillet')
    r=Random(721)
    rows=[]
    cols,steps=41,18
    for j in range(cols+1):
        row=[]
        for k in range(steps+1):
            s=(j+r.uniform(-.23,.23))/cols
            t=(k+r.uniform(-.205,.205))/steps
            x=-2.284+1.134*s+.064*t
            y=plane_distort(x,1.26,201)[1]-.141+.76*t
            n=fractal((x*6.2,y*9.1,21.),.81,2.3,4)
            f=fractal((x*25.,y*25.,19.53),.62,2.5,3)
            z=H-.026-.168*base.ease((t-.246)*1.84)+.036*n+.014*f
            rim=base.ease((t-.781)*4)+base.ease((.17-t)*6.)
            drop=base.ease((.218-s+.096*n)*4.53)+base.ease((s-.52-.15*t+.07*n)*3.81)
            z-=drop*(.29+.124*t)+rim*.147
            age=.25*drop+.15*t-.18*f+.33*base.ease((s-.452)*3.6)
            col=blend((.411,.338,.232),(.205,.145,.077),base.clamp(age+.14))
            row.append(b.point((x,y,z),tint(col,1+.24*n),.48))
        rows.append(row)
    for a,d in zip(rows,rows[1:]):
        for j in range(steps): b.faces.append((a[j],d[j],d[j+1],a[j+1]))
    rim=[row[0] for row in rows[:-1]]+rows[-1][:-1]+[row[-1] for row in rows[:0:-1]]+rows[0][:0:-1]
    heel=[b.point((*b.pts[k][:2],H-1.07),CORE) for k in rim]
    b.join(heel,rim)
    b.faces.append(heel[::-1])
    tree=field(groups)
    # Broken nodules. Keep the middle worn.
    for k in range(104):
        x=r.gauss(-1.558 if k<83 else -2.13,.129)
        y=r.gauss(1.276,.138)
        p,n=down(tree,x,y)
        if p and n.z>.708 and H-.22<p.z<H-.042:
            a=.005+r.random()**2*.039
            flint(b,r,p,n,r.uniform(0.,pi),a,r.uniform(.43,.74)*a,.623*a,
                  tint(geology(r),r.uniform(.445,.808)),'gravel')


# Exfoliation along an exposed bed. Each piece still joins the parent
# rock at one end. Its underside lifts from the weathered surface,
# exposing a thin, pale line. Keep these clear of the shadow body.
FLAKING=(
 # x, y, long and short radii, grain direction, thickness, raised edge
 (2.04,-1.026,.213,.082,.63,.024,.022),
 (1.894,-1.154,.098,.044,.5,.017,.009),
 (2.283,-.93,.106,.052,.297,.015,.008),
 (.977,-2.487,.164,.070,1.64,.025,.022),
 (.934,-2.266,.13,.059,1.54,.018,.009),
 (.291,-2.492,.146,.046,1.13,.013,.009),
 (.501,.646,.194,.063, .417,.021,.011),
 (.295,.521,.074,.039,.624,.017,.018),
 (1.35,-.549,.181,.076,.007,.016,.014),
 (-.23,-1.169,.098,.044,1.494,.026,.009),
 (-.142,-1.278,.062,.046,2.75,.017,.007),
 (-1.927,-2.985,.113,.038,.37,.012,.012),
 (-2.586,-4.935,.147,.067,-.79,.024,.013),
 (2.508,.839,.13,.044,-.77,.019,.016),
 (2.469,.996,.184,.081,-.732,.025,.016),
 (1.77,1.74,.083,.069,.648,.019,.008),
)

def lifted_plates(groups):
    tree=field(groups)
    plate=groups['plates']=Batch('flakes_from_sheet')
    sites=[]
    for i,(x,y,a,b,theta,h,lip) in enumerate(FLAKING):
        r=Random(9217+i)
        u=Vector((cos(theta),sin(theta),0.))
        v=Vector((-sin(theta),cos(theta),0.))
        pts=[]
        n=r.randint(14,20)
        skew=r.uniform(-.34,.17)
        for k in range(n):
            t=(k+r.uniform(-.27,.27))*pi*2/n
            tx=cos(t)*r.uniform(.843,1.083)
            ty=sin(t)*r.uniform(.73,1.149)+skew*tx
            # The plate breaks cleanly across the grain at one end.
            tx=min(tx, (.839 if i%3==0 else .55)-ty*(.43 if i%2 else -.318))
            ty=max(ty,-.754+tx*.244)
            if i%3: ty=min(ty,.62-tx*.248)
            pts.append((tx,ty))
        # Robust plane fit. A few points will fall in the open fissure
        # or strike the edge of an overlapping fragment.
        samples=[]
        for k in (.57,.94):
            for tx,ty in pts:
                d=u*(a*tx*k)+v*(b*ty*k)
                p,normal=down(tree,x+d.x,y+d.y)
                if p and normal.z>.67:
                    samples.append((tx*k,ty*k,1,p.z))
        if len(samples)<n: continue
        sample=np.asarray(samples)
        z=np.median(sample[:,3])
        valid=sample[np.abs(sample[:,3]-z)<.039]
        if len(valid)<10: continue
        sx,sy,level=np.linalg.lstsq(valid[:,:3],valid[:,3],rcond=None)[0]
        if abs(sx)>.4*a or abs(sy)>.47*b: continue
        base_color=blend((.471,.306,.183),(.462,.353,.262),r.random())
        base_color=tint(base_color,r.uniform(.712,1.036))
        rind=blend(base_color,GYPSUM,r.uniform(.04,.353))
        heel=tint(base_color,.53)
        center=Vector((x,y,level))
        def point(tx,ty,z):
            p=center+u*(a*tx)+v*(b*ty)
            p.z+=(sx*tx+sy*ty+lip*(.297+tx*.595+.28*tx*tx)
                 +z*h+r.uniform(-.13,.133)*h)
            return p
        first=len(plate.pts)
        prev=None
        for rad,height,c in [(.85,-.61,heel),(1.,-.18,base_color),(.965,.168,blend(rind,GYPSUM,.627)),(.886,.35,rind),(.53,.47,base_color)]:
            row=[]
            for tx,ty in pts:
                f=rad*r.uniform(.948,1.035)
                p=point(tx*f,ty*f,height)
                row.append(plate.point(tuple(p),tint(c,r.uniform(.81,1.12)),.53))
            if prev: plate.join(prev,row)
            else: plate.faces.append(row[::-1])
            prev=row
        plate.faces.append(row)
        # Seat the heel. Only a portion peels clear of the surface.
        contact=[]
        for j in range(n):
            xx,yy,zz=plate.pts[first+j]
            p,no=down(tree,xx,yy)
            if p and abs(p.z-level)<.052: contact.append(p.z-zz)
        if contact:
            corr=max(contact)-.0057
            for j in range(first,len(plate.pts)):
                xx,yy,zz=plate.pts[j]
                plate.pts[j]=(xx,yy,zz+corr)
        sites.append((x,y,a,b,u,v))
    dust=groups['crumb_face']=Batch('edge_scatter')
    tree=field(groups)
    r=Random(20195)
    for i,(x,y,a,b,u,v) in enumerate(sites):
        for _ in range(r.randint(9,28)):
            d=u*(r.gauss(a*.74,a*.53))+v*(r.gauss(b*.62,b*.84))
            p,n=down(tree,x+d.x,y+d.y)
            if not p or n.z<.874 or p.z<H-.33 or under_wing(p.x,p.y)<.36: continue
            size=r.uniform(.006,.023)
            ht=r.uniform(.214,.64)*size
            flint(dust,r,p+n*(.102*ht),n,r.uniform(-pi,pi),size,r.uniform(.26,.81)*size,
                  ht,tint(geology(r),r.uniform(.53,1.17)),'gravel')


    # Small wedge of shell and grit at the base of the open joint
    # beneath the first shadow. Allow the early bird to cross clear.
    r=Random(857)
    buried=[]
    for k in range(165):
        x=r.gauss(1.639 if k%4 else 1.887,.163)
        y=r.gauss(2.308 if k%3 else 2.734,.168)
        p,n=down(tree,x,y)
        if not p or not H-.63 < p.z < H-.184 or n.z<.841: continue
        size=.006+.052*r.random()**2.65
        if any((p-q).length<.91*(size+w) for q,w in buried): continue
        height=size*r.uniform(.425,1.02)
        flint(dust,r,p+n*(.105*height),n,r.uniform(-pi,pi),
              size,r.uniform(.314,.93)*size,height,tint(geology(r),r.uniform(.47,.89)),'gravel')
        buried.append((p,size))
        if len(buried)==69: break

def frame(normal,yaw):
    w=normal.normalized()
    ref=Vector((0,0,1)) if abs(w.z)<.72 else Vector((0,1,0))
    u=ref.cross(w).normalized()
    u=u*cos(yaw)+w.cross(u)*sin(yaw)
    return u,w.cross(u),w

def soften_banks(groups):
    """Dust driven across the dry margins and over the old lime mortar.
    Fade the mineral transition at the rock contact. Relative height above
    the *actual* host, including weathering, matters more than plan radius.
    """
    ground=field({k:v for k,v in groups.items() if k not in ('plaster','drifts')})
    sand=field({0:groups['drifts']})
    lime=field({0:groups['plaster']})
    for kind,bank in [('plaster',sand),('drifts',lime)]:
        b=groups[kind]
        plaster=kind=='plaster'
        for i,p in enumerate(b.pts):
            x,y,z=p
            bed=ground.find_nearest(p,.20)[-1]
            other=bank.find_nearest(p,.32)[-1]
            wind=fractal((x*5.8,y*5.6,z*4.1),.83,2.25,3)
            var=fractal((x*10.,y*10.,z*15.),.75,2.,2)
            outer=0 if bed is None else base.ease(1.-bed/.112+.34*var)
            dust=0 if other is None else base.ease(1.-other/(.265 if plaster else .14)+.49*wind)
            crust=(.375,.265,.166)
            coverage=max((.898 if plaster else .72)*outer, .94*dust)
            clr=blend(b.patina[i][:3],crust,coverage)
            clr=tint(clr,(1.0+.175*wind)*(.904 if plaster else .99))
            b.patina[i]=(*clr,coverage)

def silt_marks(groups):
    # Wind dust fades into the surrounding stone at the margins of the drift.
    # Bake proximity at the vertices. No AO or tracing nodes in the material.
    earth=field({'sand':groups['drifts'],'plaster':groups['plaster']})
    for key,b in groups.items():
        if key in ('drifts','plaster'): continue
        for i,p in enumerate(b.pts):
            if p[2]<base.SUMMIT_Z+.72: continue
            hit,_,_,dist=earth.find_nearest(p,.314)
            if not hit: continue
            factor=base.ease(1-dist/.314)*(.75+.41*noise((p[0]*6,p[1]*6,p[2]*4)))
            orig=b.patina[i]
            col=blend(orig,(.36,.243,.144),min(1.,factor*.9))
            b.patina[i]=(*col,max(.21,orig[3]*(1-.29*factor)))

def joint_fills(groups,gaps):
    tree=field(groups)
    r=Random(SEED_FILL+1)
    s=groups['drifts']=Batch('cupped_sand')
    centers=[((x+u)*.5,(y+v)*.5,(u-x)*.59,(v-y)*.56,r.uniform(-.37,.37)) for k,x,y,u,v in gaps]
    centers.extend([(6.145,3.28,.97,.66,1.55),(6.218,-.31,1.28,.541,1.54),(6.191,-3.91,.97,.552,1.63),
                    (7.22,1.34,1.24,.613,1.6),(1.7,6.21,.86,.66,pi)])
    for i,(x,y,a,b,theta) in enumerate(centers[:N_HOLLOWS]):
        p,n=down(tree,x,y)
        # Proximity to a missing corner changes how much wind-blown sand the
        # surrounding masonry can hold.
        outer=max(abs(x),abs(y))>R
        if not outer and gaps[i][0] in ('N8','S0','E1','N3'):
            # Outer corner pockets have lost their windward shoulder.
            a*=.68
            b*=.67
            p.z-=.029
        if not outer and gaps[i][0]=='B4':
            p.z-=.05
            a*=.81
            b*=.96
        if outer:
            bed=COURSES[0 if x>7 else 1][2]
            p.z=min(bed-.01,p.z)
        drift_shape(s,tree,r,p,a,b,.147 if outer else .186,tint(SAND,r.uniform(.9,1.16)),theta,
                    .126 if outer else .20,1.34 if outer else .03)
    mortar=groups['plaster']=Batch('gypsum')
    for x,y,rot in [(6.16,-4.17,1.56),(6.23,1.04,1.56),(7.27,3.66,1.56),
                    (7.22,-1.85,1.56),(4.22,6.24,pi),(-1.36,-6.28,-.15)][:N_LIME]:
        p,n=down(tree,x,y)
        p.z=min(p.z,COURSES[0 if x>7 else 1][2]-.04)
        if y==1.04:
            p.z-=.022
        drift_shape(mortar,tree,r,p,r.uniform(.51,.71),.487,.083,tint(GYPSUM,.86),rot,.09,1.8)
    for x,y,theta in [(4.56,1.16,1.4),(3.07,-1.56,.1),(2.58,3.1,.2),
                      (1.85,-4.6,0),(.8,-.32,.1),(4.047,4.631,.02)][:N_DIRT]:
        p,n=down(tree,x,y)
        z=min(p.z,H-.081)
        z=max(H-.227,z)
        if y>4.: z=H-.382
        if y< -4.: z=H-.196
        if y== -1.56:
            z=H-.435
            # Preserve the downstream sand profiles when this grid changes.
            for _ in range((11+1)*(18+1)*2+1): r.random()
        drift_shape(s,tree,r,Vector((x,y,z)),.61,.383,.109,tint(SAND,.91),theta,.06,.17)

# ---------- Cleavage chips and talus
def flint(batch,r,p,n,axis,a,b,h,col,kind):
    # The two major planes differ. The shell of a thin scale breaks in steps.
    u,v,w=frame(n,axis)
    thin=kind in ('flake','scale')
    st,fc=len(batch.pts),len(batch.faces)
    m=r.randint(5,8) if not thin else r.randint(7,11)
    levels=[(.68,-.44),(.96,-.18),(.83,.27),(.63,.45)] if kind in ('head','fist') else [(.9,-.47),(1,.1),(.74,.44)]
    outline=[]
    for j in range(m):
        ang=(j+r.uniform(-.28,.28))*2*pi/m
        x,y=cos(ang),sin(ang)
        power=r.uniform(.52,1.35)
        outline.append((r.uniform(.77,1.09)*x*abs(x)**(power-1),r.uniform(.75,1.11)*y*abs(y)**(power-1)))
    drift=r.uniform(-.23,.23)
    offset=r.uniform(-.12,.12)
    last=None
    for i,(f,z) in enumerate(levels):
        ids=[]
        for x,y in outline:
            weight=r.uniform(.75,1.16) if not thin else r.uniform(.90,1.04)
            a1=(f*weight*x+drift*z)*a
            a2=(f*y*weight+offset*z)*b
            sz=h*(z+(.12*x if thin else .019*y)+r.uniform(-.093,.08))
            pt=p+u*a1+v*a2+w*sz
            ids.append(batch.point(tuple(pt),tint(col,r.uniform(.78,1.11)*(.78 if i==0 else 1))))
        if last is None: batch.faces.append(ids[::-1])
        else: batch.join(last,ids)
        last=ids
    batch.faces.append(last)
    if kind in ('head','fist'):
        soften_chips(batch,st,fc,m)

def soften_chips(batch,start,face_start,m):
    """Wind rounds the ridges of loose gallets. Preserve a broad bevel
    and a narrower, newly struck chip on the way up to the cap. The original
    seating points stay on the underside. No calls on the placement RNG."""
    points=np.asarray(batch.pts[start:]).reshape((4,m,3))
    colors=np.asarray(batch.patina[start:]).reshape((4,m,4))[:,:,:3]
    del batch.pts[start:],batch.faces[face_start:],batch.patina[start:]
    ring=None
    seed=noise(tuple(points[1,1]*17.))
    # Paired points either side of a break. Lower contact is intact.
    for i in range(5):
        if i==3:
            p=points[2]*.32+points[3]*.68
            c=colors[2]*.39+colors[3]*.61
            p+=.066*(p-p.mean(axis=0))
            c*=1.14
        else:
            ref=min(i,3)
            p,c=points[ref],colors[ref]
        row=[]
        for j in range(m):
            q=Vector(p[j])
            var=noise((j*7.7,seed*11,i*.41))
            # Leave the broad underside resting where the rays put it.
            first=.136+.116*var if i else 0.
            last=.125-.097*var
            for d,t in ((-1,first),(1,last)):
                pt=q.lerp(Vector(p[(j+d)%m]),t)
                row.append(batch.point(tuple(pt),tint(c[j],1.+d*.135*var)))
        if ring is None:
            batch.faces.append(row[::-1])
        else:
            batch.join(ring,row)
        ring=row
    batch.faces.append(ring)

def talus(groups):
    tree=field(groups)
    r=Random(SEED_CHIPS)
    # Unequal fans of debris. The lanner crosses the rest, a much-used
    # walkable stretch. Concentrate the loose chips at the feet of steps.
    sites=[(6.35,3.57,.54),(6.49,1.15,.44),(6.48,-.42,.47),(7.34,2.0,.62),
           (7.48,5.64,.75),(7.53,-2.77,.54),(7.44,-4.79,.80),(.8,6.32,.62),
           (5.17,-2.42,.55),(3.52,-2.45,.70),(3.82,-1.81,.61),(-.52,5.27,.54),
           (3.54,4.43,.38),(1.98,1.46,.45),(4.02,1.06,.36),(5.55,2.23,.28),
           (3.06,-1.81,.44),(2.24,-3.91,.46),(.89,-4.66,.44),(.02,-2.84,.37),
           (1.11,-1.37,.26),(-.21,-.44,.26),(.66,2.66,.34),(4.37,-.76,.45),
           (-5.54,-5.52,.34),(-3.32,3.68,.35),(-4.9,.06,.27),(-2.1,-5.5,.30),
           (-1.82,-3.04,.30),(2.61,-.17,.33),(-.19,-6.4,.60),(2.42,-6.58,.35)]
    occupied=[]
    for kind,count,low,high in [('head',N_HEAD,.092,.159),('fist',N_FIST,.042,.084),
                                ('flake',N_FLAKES,.077,.183),('gravel',N_CHIPS,.008,.035)]:
        b=groups[kind]=Batch(kind)
        j=0
        for trial in range(count*80):
            if j>=count: break
            locx,locy,width=r.choice(sites[:16] if kind=='head' else sites)
            x,y=r.gauss(locx,width*.79),r.gauss(locy,width*.69)
            a=low+(high-low)*r.random()**1.22
            ratio=r.uniform(.39,.95)
            bound=a*(1+ratio)*.49
            if max(abs(x),abs(y))>7.90-a or under_wing(x,y)<(.68+a)**2: continue
            p,n=down(tree,x,y)
            if not p or n.z<.79 or p.z<base.SUMMIT_Z+.5: continue
            if kind=='head' and p.z>H-.23: continue
            if any((x-cx)**2+(y-cy)**2<(rad+bound)**2 for cx,cy,rad in occupied): continue
            axis=r.uniform(0,6.283)
            u,v,w=frame(n,axis)
            # Require either side of the centre to have real support, too.
            check=[p+u*(a*t) for t in (-.66,.66)]+[p+v*(a*ratio*t) for t in (-.62,.62)]
            if any((loc:=down(tree,t.x,t.y)[0]) is None or abs(loc.z-t.z)>.26*a for t in check):
                continue
            h=a*(r.uniform(.067,.20) if kind=='flake' else r.uniform(.47,1.28))
            if p.z+h>139.135: continue
            pos=p+w*(h*(.25 if kind=='flake' else .32))
            c=geology(r)
            if r.random()<.29: c=tint(c,r.uniform(.5,.77))
            if kind=='flake': c=blend(c,GYPSUM,.54)
            flint(b,r,pos,n,axis,a,a*ratio,h,c,kind)
            occupied.append((x,y,bound))
            j+=1
        assert j==count,(kind,j)

def scales(groups):
    """Partly loosened crusts. Preserve an attached end under the scar."""
    tree=field(groups)
    b=groups['scale']=Batch('delaminating_crust')
    r=Random(SEED_CHIPS+2)
    placed=[]
    for i in range(N_SCALES):
        for trial in range(170):
            xc,yc=r.choice([(6.,3.93),(6.,.16),(6.,-3.33),(6.,1.13),(6.,-1.45),
                            (6.,1.83),(7.,3.41),(7.,.76),(8.,.92),(7.,-3.91)])
            y=yc+r.uniform(-.52,.52)
            z=H-1.27*(xc-6)-r.uniform(.117,.726)
            if xc==6. and 2.35<y<3.67: continue
            p,n,_,_=tree.ray_cast((xc+.58,y,z),(-1.,0.,0.),.95)
            if p is None or n.x<.77: continue
            a=r.uniform(.067,.244)
            if any((pt-p).length<.61*(rad+a) for pt,rad in placed): continue
            thin=r.uniform(.013,.048)
            axis=r.uniform(-.36,.36)
            u,v,w=frame(n,axis)
            # The delaminating end can stand a finger's breadth away. Avoid
            # extending stone chips across an empty joint onto the next face.
            e,f=[tree.ray_cast(p+t*u*a*.86+n*.14,-n,.31)[0] for t in (-1.,1.)]
            if not e or not f: continue
            jumps=[(pos-p).dot(n) for pos in (e,f)]
            if abs(jumps[0])>.047 or abs(jumps[1])>.049: continue
            col=blend(geology(r),GYPSUM,.35)
            first=len(b.pts)
            flint(b,r,p+n*(thin*.09),n,axis,a,a*r.uniform(.17,.57),thin,col,'scale')
            for j in range(first,len(b.pts)):
                co=Vector(b.pts[j])
                t=(co-p).dot(u)/(.86*a)
                # Flex a weathered rind around the high spot. Hinge on one end.
                away=(jumps[0] if t<0 else jumps[1])*t*t*.78 + .224*t*thin
                b.pts[j]=tuple(co+n*away)
            placed.append((p,a))
            break
    assert len(placed)==N_SCALES

def fossils(groups):
    # The larger lenticular shells stand just proud of a bed. Several
    # smaller oblique sections share the worn patches on the skirt.
    tree=field(groups)
    b=groups['fossils']=Batch('nummulites')
    r=Random(SEED_SHELL)
    centers=[(2.01,-.88),(2.07,-.976),(5.253,1.511),(4.0,1.39),
             (.11,-2.18),(-1.42,-4.96),(4.95,2.76),(-2.28,-3.797)]
    occupied=[]
    for i in range(N_SHELLS):
        for trial in range(150):
            x,y=centers[i%len(centers)]
            p,n=down(tree,r.gauss(x,.097),r.gauss(y,.11))
            if p is None or p.z<H-.175 or n.z<.922: continue
            a=r.uniform(.007,.013) if i%5 else r.uniform(.015,.0201)
            if any((q-p).length<1.08*(a+rad) for q,rad in occupied): continue
            near=[down(tree,p.x+dx*a,p.y+dy*a)[0] for dx,dy in [(0,-1),(0,1),(1,0),(-1,0)]]
            if any(pt is None or abs((pt-p).dot(n))>.0025 for pt in near): continue
            occupied.append((p,a))
            break
        yaw=r.uniform(-pi,pi)
        u,v,w=frame(n,yaw)
        ratio=r.uniform(.51,.98)
        old=None
        mineral=(.708,.58,.398) if r.random()<.8 else (.468,.325,.192)
        for k,z,t in [(1.06,-.003,.42),(1,.001,.48),(.92,.0019,1.13),(.75,.0022,.84),(.56,.00265,1.07),(.34,.00285,.68)]:
            row=[b.point(tuple(p+u*(a*k*cos(theta))+v*(a*k*ratio*sin(theta))+w*(z+.00105*k*sin(theta))),tint(mineral,t),.17)
                 for theta in [j*pi/6 for j in range(12)]]
            if old is not None: b.join(old,row)
            else: b.faces.append(row[::-1])
            old=row
        b.faces.append(row)
    assert len(occupied)==N_SHELLS

def rind_crumbs(groups):
    # Graduated fans of slivers in the sheltered angle beside a larger
    # fragment. The bare run down the middle of the cap is intentional.
    tree=field(groups)
    r=Random(SEED_FINE)
    b=groups['rind']=Batch('grit_and_shells')
    centers=[(6.158,-1.12,.17),(6.545,-.35,.25),(6.324,.61,.3),(6.227,2.84,.26),
             (6.406,3.31,.23),(6.32,3.58,.26),(6.27,3.56,.19),(7.182,3.32,.25),
             (3.465,-2.304,.25),(3.233,-2.214,.23),(4.267,-2.72,.28),(3.723,-1.946,.45),
             (1.845,1.748,.24),(2.582,1.795,.21),(2.451,-.496,.21),
             (5.632,1.762,.24),(5.8,1.854,.21),(5.536,3.121,.25),
             (3.053,-1.163,.124),(.29,-2.89,.166),(-1.94,-5.37,.16),(-1.819,-4.834,.151)]
    done=[]
    for i in range(N_FINE*15):
        if len(done)>=N_FINE: break
        x,y,radius=r.choice(centers)
        x+=r.gauss(0,radius)
        y+=r.gauss(0,radius*.84)
        if under_wing(x,y)<.53: continue
        p,n=down(tree,x,y)
        if not p or n.z<.855 or p.z<H-2.56: continue
        a=r.uniform(.0045,.021)
        if any((pos-p).length<a+rad for pos,rad in done[-220:]): continue
        h=a*r.uniform(.23,.896)
        c=tint(geology(r),r.uniform(.55,1.13))
        flint(b,r,p+n*h*.224,n,r.uniform(0,pi*2),a,a*r.uniform(.31,.81),h,c,'gravel')
        done.append((p,a))
    assert len(done)==N_FINE

# --------- Scratched-up planes and fractures
# Fragments only. No fonts. Each line is sunk by a V-ground tool. Its width,
# dirt in the groove and angle survive even when the light changes direction.
CUTS_ON_EAST=[
 [(-.314,.147),(-.369,.063),(-.378,-.062)],
 [(-.306,.13),(-.338,.137),(-.386,.133)],
 [(-.359,-.016),(-.29,.035),(-.26,.061)],
 [(-.304,-.036),(-.309,-.063),(-.261,-.089)],
 [(-.225,.136),(-.201,.112),(-.16,.141),(-.147,.124),(-.183,.032)],
 [(-.126,.117),(-.114,.035),(-.126,-.054),(-.126,-.129)],
 [(-.171,-.111),(-.097,-.102),(-.071,-.107)],
 [(-.03,.024),(.034,.114),(.049,.15),(.072,.125)],
 [(.04,.046),(.088,.052),(.137,.084)],
 [(.13,-.14),(.113,-.068),(.122,.008)],
 [(.208,.142),(.244,.121),(.283,.119),(.295,.058),(.266,.016),(.21,.018)],
 [(.193,.132),(.184,.045),(.189,-.077),(.176,-.136)],
 [(.224,.021),(.284,-.065),(.302,-.071)],
 [(.338,-.061),(.345,.034),(.352,.059)],
 [(-.307,-.184),(-.002,-.179),(.114,-.191)]]
CUTS_ON_WALK=[
 [(-.338,.11),(-.244,.129),(-.209,.056),(-.211,.038),(-.228,.01)],
 [(-.362,.096),(-.353,.035),(-.341,-.025)],
 [(-.167,.168),(-.148,.074),(-.155,.036)],
 [(-.402,-.136),(-.324,-.111),(-.242,-.12),(-.191,-.081)],
 [(-.051,-.251),(.039,-.201),(.074,-.199),(.113,-.164)],
 [(.109,-.201),(.124,-.232),(.096,-.269),(.049,-.267)],
 [(.152,-.156),(.214,-.251),(.265,-.264),(.304,-.226)],
 [(.372,-.073),(.393,.016),(.437,.062)],
 [(-.293,-.062),(-.317,-.01),(-.302,.061),(-.312,.134)],
 [(-.249,-.028),(-.209,-.06),(-.188,-.13)],
 [(-.103,.108),(-.056,.162),(.015,.147)],
 [(-.09,.077),(-.063,-.075),(-.087,-.091),(-.125,-.13)],
 [(-.018,.029),(.057,.017),(.067,-.087),(.05,-.173)],
 [(-.071,-.135),(.146,-.114)],
 [(.125,.112),(.203,.126),(.242,.075),(.218,.028),(.142,.014)],
 [(.171,.014),(.192,-.067),(.23,-.09),(.311,-.086)],
 [(.32,-.102),(.336,-.028),(.309,.052)],
 [(-.311,-.076),(-.19,.019),(.018,.092),(.151,.176)]]

def chisel(b,tree,path,center,u,v,normal,rng,width,depth,crack=False,step=.021,crag=False):
    # Resample the stroke against the real battered face. Do not assume it
    # is planar. Submillimetre irregularities are left at the ends of cuts.
    stroke=[]
    for (x,y),(xt,yt) in zip(path,path[1:]):
        n=max(2,int(hypot(xt-x,yt-y)/(step if crack else .018)))
        for j in range(n):
            stroke.append((x+(xt-x)*j/n,y+(yt-y)*j/n))
    stroke.append(path[-1])
    prev=None
    for i,(x,y) in enumerate(stroke):
        axis=Vector(stroke[min(len(stroke)-1,i+1)])-Vector(stroke[max(0,i-1)])
        perp=(u*(-axis.y)+v*axis.x).normalized()
        variation=rng.uniform(-.17,.17)*width
        if not crack:
            variation+=.003*fractal((x*10.3,y*12.6,.34),.75,2.6,3)
        if crack:
            variation+=.018*fractal((x*8.4,y*8.4,7.),.67,2.413,4)
        where=center+u*x+v*y+perp*variation
        pt,norm,_,_=tree.ray_cast(where+normal*.55,-normal,1.2)
        if pt is None or norm.dot(normal)<.28:
            if not crack: break
            pt=where
        spread=rng.uniform(.68,1.19) if i and i<len(stroke)-1 else .27
        if crag:
            # On the leading slope the fissure continues at one angle
            # beneath the lip. Uneven depths here sawed teeth up the face.
            pt.z=max(pt.z,where.z-.014)
            spread=.537*spread+.455
        if crack:
            spread*=.90+.7*noise((x*11,y*13,2.7))+.37*noise((x*5,y*5,1.27))
            spread*=.27+.73*base.ease((1.-i/len(stroke))*6.1)
        else:
            spread*=.86+.58*noise((x*11.7,y*13.4,.1))
        w=width*.5*spread
        h=depth*spread
        high=.23 if crack else .029
        col=(.323,.195,.094) if not crack else (.247,.123,.06)
        verts=[]
        for m,z in [(-1.26,high),(-1,0),(.15,-h),(1,.0),(1.16,high)]:
            if crag and z==0:
                m*=.944
            elif crack and z==0:
                m*=rng.uniform(.68,1.38)
            p=pt+perp*m*w+normal*z
            verts.append(b.point(tuple(p),tint(col,.68 if z<0 else 1.13)))
        if prev: b.join(prev,verts)
        else: b.faces.append(verts[::-1])
        prev=verts
    if prev: b.faces.append(prev)

def pair_tools(batch,cutters,coll,mat):
    """Bake closed cutter solids at build time. No booleans survive into S1."""
    ob=batch.launch(coll,mat,angle=24)
    tool=cutters.launch(coll,mat,False)
    mod=ob.modifiers.new('SUMMIT_flint','BOOLEAN')
    mod.solver='EXACT'
    mod.operation='DIFFERENCE'
    mod.object=tool
    mod.use_self=True
    return (ob,tool,batch)

def keep_root(batch):
    """Removing a pocket from the inside of a ragged lip occasionally
    detaches a few grains. The Boolean is done on one solid at a time,
    before the upper and lower portions of a bedding split are joined."""
    adjacent=[[] for p in batch.pts]
    for face in batch.faces:
        for j,v in enumerate(face):
            adjacent[v].append(face[j-1])
            adjacent[face[j-1]].append(v)
    foot=min(range(len(batch.pts)),key=lambda i:batch.pts[i][2])
    seen={foot}
    todo=[foot]
    while todo:
        for j in adjacent[todo.pop()]:
            if j not in seen:
                todo.append(j)
                seen.add(j)
    if len(seen)>len(batch.pts)*.5 and len(seen)!=len(batch.pts):
        order=sorted(seen)
        old={v:i for i,v in enumerate(order)}
        batch.faces=[tuple(old[i] for i in f) for f in batch.faces if f[0] in seen]
        batch.pts=[batch.pts[j] for j in order]
        batch.patina=[batch.patina[j] for j in order]

def transfer(batch,me):
    if len(me.polygons)>len(batch.faces):
        batch_old_pts,batch_old_faces=batch.pts,batch.faces
        batch.pts=[tuple(v.co) for v in me.vertices]
        batch.faces=[tuple(p.vertices) for p in me.polygons]
        # Boolean attribute transfer on cut n-gons can extrapolate colours
        # outside the mineral range. Re-sample from the original uncut hull.
        oldtree=BVHTree.FromPolygons(batch_old_pts,batch_old_faces)
        paint=[]
        for i,pt in enumerate(batch.pts):
            if i<len(batch_old_pts) and (Vector(batch_old_pts[i])-Vector(pt)).length<1.e-5:
                paint.append(batch.patina[i])
                continue
            pos,n,k,d=oldtree.find_nearest(pt)
            ids=batch_old_faces[k]
            c=tuple(sum(batch.patina[j][t] for j in ids)/len(ids) for t in range(3))
            grain=sum(batch.patina[j][3] for j in ids)/len(ids)
            col=blend(c,(.153,.082,.047),.79*base.ease(d/.019))
            # Broken, recently exposed lips colour differently to the deep
            # cores of etched pits. Fade back into the pellicle at a rim.
            for p,u,v,a,b,h,f in getattr(batch,'wounds',()):
                t=Vector(pt)-p
                if abs(t.z)>h*1.75: continue
                dist=(t.dot(u)/a)**2+(t.dot(v)/b)**2+.29*(t.z/h)**2
                if dist>2.: continue
                var=noise((pt[0]*13.,pt[1]*16.,pt[2]*8.))
                exposed=base.ease((1.95-dist)*1.34+.29*var)
                fresh=blend((.44,.302,.191),(.708,.583,.397),f)
                col=blend(col,tint(fresh,.91+.33*var),exposed*base.ease(.32+d/.012))
                grain=grain+.37*exposed*(.76-grain)
            paint.append((*col,grain))
        batch.patina=paint
        keep_root(batch)

def incised(groups,cutters):
    for i,(key,strokes,center,u,v,tilt) in enumerate([
       ('E5', CUTS_ON_EAST,(R,3.036,H-.488),(0,1,0),(0,0,1),-.089),
       ('C2', CUTS_ON_WALK,(-1.35,-.971,H),(0,1,0),(-1,0,0),.34)]):
        batch=groups['201_cut_'+key]
        tree=field({0:batch})
        b=Batch('burin')
        r=Random(SEED_SCRIBE+i)
        u,v=Vector(u),Vector(v)
        normal=u.cross(v)
        u,v=u*cos(tilt)+v*sin(tilt),v*cos(tilt)-u*sin(tilt)
        for stroke in strokes:
            chisel(b,tree,stroke,Vector(center),u,v,normal,r,r.uniform(.0091,.018),r.uniform(.0053,.013))
        cutters[key]=b

# The shadow nicks the last fork just before going out over the southern
# ledge. Other fine splits follow the strike of the quarry bed in plan.
FAULTS={
    'S1':[[(-4.49,-6.22),(-4.12,-5.68),(-4.036,-5.57),(-3.991,-5.46),(-3.80,-5.345),
            (-3.728,-5.243),(-3.461,-5.14),(-3.42,-5.04),(-3.341,-4.99),(-3.13,-4.36)],
           [(-3.75,-5.29),(-3.705,-5.433),(-3.57,-5.56),(-3.486,-5.73)],
           [(-3.967,-5.47),(-4.101,-5.434),(-4.177,-5.335),(-4.31,-5.281)] ],
    'S4':[[(-.48,-5.74),(.031,-5.69),(.26,-5.49),(.51,-5.405),(.58,-5.26),(.82,-5.074)]],
    'A4':[[(.68,-4.82),(1.105,-4.32),(1.475,-4.14),(1.62,-4.06),(2,-4.1),(2.144,-4.04),(2.33,-3.92),(2.43,-3.77),(3.,-3.575)]],
    'D4':[[(2.61,1.47),(2.58,.92),(2.739,.785),(2.714,.55),(2.965,.366),(3.21,.355),(3.6,.241)],
          [(2.739,.785),(2.96,.816),(3.21,.716)]],
    'E4':[[(6.24,1.11),(5.74,1.38),(5.631,1.52),(5.467,1.553),(5.37,1.71),(4.855,1.837)],
          [(5.46,1.552),(5.507,1.687),(5.479,1.854),(5.601,2.03)]],
    'F3':[[(.924,2.76),(.668,3.515),(.47,3.57),(.33,3.78),(.057,3.982),(-.156,4.79)]],
    'E0':[[(4.24,-3.29),(5.15,-3.447),(5.24,-3.591),(5.439,-3.591),(5.844,-3.866),(6.34,-3.909)]],
    'D1':[[(-3.15,-.39),(-3.25,-.11),(-3.05,.09),(-3.035,.39),(-2.91,.6),(-2.92,.82)]],
    'C4':[[(1.68,-1.829),(1.725,-1.48),(1.957,-1.287),(2.09,-1.226),(2.176,-1.075),
            (2.297,-1.034),(2.363,-.994),(2.574,-.97),(2.712,-.844),(2.831,-.657),(3.081,-.531)],
           [(2.136,-1.152),(2.155,-1.231),(2.362,-1.379),(2.427,-1.504)]],
    'B2':[[(.618,-1.475),(.639,-1.8),(.478,-1.956),(.487,-2.162),(.387,-2.199),
           (.308,-2.293),(.209,-2.51),(.166,-2.538),(.128,-2.64),(.017,-2.779),(.031,-2.901)],
          [(.391,-2.189),(.197,-2.28),(.155,-2.24),(.047,-2.283),(-.016,-2.367)]],
    'D3':[[(-.245,.278),(.02,.381),(.269,.408),(.364,.464),(.467,.462),(.74,.681),
           (.815,.729),(.906,.705),(1.107,.843),(1.516,.901),(1.568,1.008),(1.891,1.12)],
          [(.744,.688),(.81,.813),(.967,.902),(1.012,1.009)]],
    'B1':[[(-1.95,-3.37),(-1.832,-3.03),(-1.9,-2.761),(-1.89,-2.633),(-1.935,-2.52)]],
    'A2':[[(-1.931,-3.916),(-1.568,-3.978),(-1.512,-4.03),(-1.426,-4.046),(-1.231,-4.239),(-1.207,-4.732)]],
    'N7':[[(5.38,5.6),(4.612,5.549),(4.597,5.49),(4.369,5.396),(4.142,5.151),(3.51,4.2)]],
    'C2':[[(-.297,-1.372),(-.488,-1.38),(-.552,-1.328),(-.695,-1.313),
             (-.754,-1.353),(-.937,-1.295),(-1.015,-1.3)],
            [(-.687,-1.308),(-.734,-1.244),(-.732,-1.225),(-.809,-1.164)]],
    'D2':[[(-.146,.883),(-.349,.742),(-.421,.725),(-.512,.697),(-.579,.624),(-.634,.64)],
            [(-.353,.748),(-.382,.81),(-.498,.863),(-.514,.951)]],
}
def fissures(groups,cutters):
    for i,(key,cracks) in enumerate(FAULTS.items()):
        r=Random(SEED_SCRIBE+57+{'C2':13,'D2':14}.get(key,i))
        batch=groups['201_cut_'+key]
        tree=field({0:batch})
        b=cutters.setdefault(key,Batch('split'))
        for j,path in enumerate(cracks):
            width={'S1':.04,'C4':.022,'D3':.018,'B1':.013,'A2':.029,'B2':.028,'C2':.013,'D2':.012}.get(key,r.uniform(.016,.044))/(1+j*.75)
            chisel(b,tree,path,Vector((0.,0.,max(p[2] for p in batch.pts)-.03)),
                   Vector((1.,0.,0.)),Vector((0.,1.,0.)),Vector((0.,0.,1.)),r,
                   width,width*3.83,True,.039 if key=="S4" else .021,key=="D4")


# ------- Clustered dissolution hollows
# Counted groups of solution pits, confined to a few lips and fossil bands.
# U,V are Y and Z on the east wall, X and Y on plan. Raycast to the dressed
# stone, not a rectangular estimate, before forming any tool.
PITS = [
  ('C2',1,-.70,-1.396,.14,.039,.037,13),
  ('D2',1,-.52,1.024,.118,.058,.039,10),
  ('C1',1,-2.902,-.88,.132,.036,.036,13),
  ('C4',1,1.903,-.584,.156,.039,.035,16),
  ('B1',1,-2.222,-2.903,.107,.097,.038,12),
  ('D3',1,.593,.224,.199,.076,.041,18),
  ('D3',1,1.12,.905,.082,.155,.028,9),
  ('A2',1,-.829,-3.39,.161,.078,.043,12),
  ('EAST2',1,.839,1.575,.161,.088,.043,12),
  ('E4',0,1.413,138.572,.27,.065,.049,23),
  ('E4',0,1.946,138.39,.106,.074,.037,14),
  ('E3',0,.083,138.46,.28,.075,.055,29),
  ('E5',0,2.737,138.66,.175,.041,.030,11),
  ('E0',0,-3.609,138.332,.245,.082,.043,19),
  ('E6',0,4.016,138.351,.172,.053,.034,16),
  ('200E3',0,1.756,137.299,.388,.062,.064,24),
  ('C4',1,2.348,-1.411,.126,.084,.035,12),
  ('C4',1,2.847,-.937,.064,.114,.052,11),
  ('B2',1,.111,-2.953,.198,.086,.041,14),
  ('S1',1,-3.175,-5.739,.075,.137,.027,12), ('S1',0,-5.381,138.677,.123,.052,.045,18),
  ('EAST5',1,4.063,1.643,.195,.068,.039,10),
  ('E4',1,5.675,1.883,.156,.061,.038,13),
  ('A1',1,-2.194,-3.755,.141,.061,.035,11),
  ('C4',0,-1.167,138.814,.183,.047,.046,21),
  ('A4',0,-3.654,138.449,.146,.034,.054,17),
  ('B2',1,.554,-1.748,.147,.075,.025,14),
  ('B3',1,1.882,-2.326,.179,.052,.034,13),
  ('E5',1,5.78,3.061,.061,.163,.039,10),
  ('EAST2',1,-.449,2.774,.158,.073,.041,23),
  ('B1',1,-1.685,-1.873,.19,.08,.034,17),
  ('B1',1,-1.492,-1.93,.09,.06,.028,8),
  ('C3',1,.337,-.455,.055,.081,.029,12),
]

def alveolus(shell,p,n,r,a):
    u,v,w=frame(n,r.gauss(0,.44))
    b=a*r.uniform(.42,.99)
    h=a*r.uniform(.58,1.14)
    skew=r.uniform(-.43,.43)
    # These tear angular openings. A few hollow out behind a narrow mouth.
    seg=r.randint(6,9)
    ring=[]
    for i in range(seg):
        angle=2*pi*(i+r.uniform(-.25,.25))/seg
        ring.append((cos(angle)*r.uniform(.7,1.21),sin(angle)*r.uniform(.71,1.25)))
    last=None
    for scale,z in [(.42,-1),(.96,-.65),(r.uniform(.61,1.09),-.061),(1.36,.41),(.78,.94)]:
        row=[]
        for x,y in ring:
            hz=(z+r.uniform(-.165,.151))*h
            pt=p+u*(a*x*scale+hz*skew)+v*b*y*scale+w*hz
            row.append(shell.point(tuple(pt),CORE))
        if last: shell.join(last,row)
        else: shell.faces.append(row[::-1])
        last=row
    shell.faces.append(last)

def pitted_rind(groups,cutters):
    for i,(key,up,x,y,s,t,width,count) in enumerate(PITS):
        # Keep the first group on its original local seeds when
        # opening additional bands on the terrace.
        i=(i-9)%29 if i<29 else i
        r=Random(SEED_PITTING+i)
        batch=groups['201_cut_'+key if not key.startswith('200') else key]
        tree=field({0:batch})
        cutter=cutters.setdefault(key,Batch('alveoli'))
        f=Random(SEED_PITTING+i*6+3100)
        n=Vector((0.,0.,1.)) if up else Vector((1.,0.,0.))
        for j in range(count):
            for trial in range(40):
                u,v=r.gauss(x,.82*s),r.gauss(y,.88*t)
                ray=Vector((u,v,H+.6)) if up else Vector((8.5 if key!='S1' else -2.,u,v))
                pos,normal,_,_=tree.ray_cast(ray,-n,3.6)
                if not pos or normal.dot(n)<.52: continue
                a=width*(.225+.99*r.random()**1.61)*(.69 if up else 1.)
                alveolus(cutter,pos,n.lerp(normal,.66),r,a)
                if a>.018 and f.random()<.75:
                    o,l,_=frame(n,0.)
                    for satellites in range(f.randint(1,3)):
                        origin=ray+o*(a*f.uniform(-1.12,1.18))+l*(a*f.uniform(-1.32,1.32))
                        p,no,_,_=tree.ray_cast(origin,-n,3.6)
                        if p and no.dot(n)>.38:
                            alveolus(cutter,p,n.lerp(no,.72),f,a*f.uniform(.26,.61))
                break

# Where one weak inclusion has gone completely the mouth of a
# dissolution pit may reach a handspan. Tapered chalk lips and a
# little shelf down inside, cut into the slab like the finer pits.
BASINS=(
    ('C5',3.942,-.564,.067,.104,.069),
    ('B2',.025,-2.153,.058,.047,.082),
    ('D5',3.744,.54,.074,.128,.077),
    ('EAST2',.684,2.692,.092,.061,.05),
)

def solution_basins(groups,cutters):
    w=Vector((0.,0.,1.))
    for i,(key,x,y,a,b,depth) in enumerate(BASINS):
        r=Random(1601+i)
        batch=groups['201_cut_'+key]
        tree=field({0:batch})
        p,n=down(tree,x,y)
        if not p or n.z<.7: continue
        bore=cutters.setdefault(key,Batch('cups'))
        u,v,_=frame(n,r.uniform(-2.1,1.83))
        seg=r.randint(16,24)
        knots=[]
        for k in range(seg):
            theta=(k+r.uniform(-.19,.19))*2*pi/seg
            radius=r.uniform(.828,1.141)
            knots.append((cos(theta)*radius,sin(theta)*radius,r.uniform(-.145,.181)))
        last=None
        # Mouth chipped back beyond the undercut lower shelf.
        for size,ht,tx,ty in ((.21,-1.32, .1,0),(.716,-1.21,.07,-.1),
                              (.772,-.72,.19,-.1),(.737,-.316,.09,-.04),
                              (.786,-.114,.05,0.),(1.18,.007,.11,.04),(1.46,.9,.133,.107)):
            row=[]
            for rx,ry,lift in knots:
                sx=size*r.uniform(.914,1.089)
                pt=p+u*(a*(rx*sx+tx))+v*(b*(ry*sx+ty))+n*(depth*(ht+lift*r.uniform(.5,1.13)))
                row.append(bore.point(tuple(pt),LIME))
            if last: bore.join(last,row)
            else: bore.faces.append(row[::-1])
            last=row
        bore.faces.append(row)
        for j in range(r.randint(11,19)):
            dx,dy,_=r.choice(knots)
            q=p+u*(a*dx*r.uniform(.951,1.54))+v*(b*dy*r.uniform(.955,1.338))
            hit,no=down(tree,q.x,q.y)
            if hit and no.z>.58:
                alveolus(bore,hit,no,r,r.uniform(.006,.025))


def split_ends(b):
    # The recessed core bridges the two shells of a split. Keep this solid
    # joint. Its overlap can otherwise fuse with the cutter in the boolean.
    parts=[]
    ij=[(0,0),b.half,b.tied,(len(b.pts),len(b.faces))]
    for (p,f),(q,g) in zip(ij,ij[1:]):
        n=Batch(b.label)
        n.pts=b.pts[p:q]
        n.patina=b.patina[p:q]
        n.faces=[tuple(k-p for k in ids) for ids in b.faces[f:g]]
        parts.append(n)
    return parts

def join_ends(b,parts):
    b.pts,b.patina,b.faces=[],[],[]
    for n in parts:
        start=len(b.pts)
        b.pts.extend(n.pts)
        b.patina.extend(n.patina)
        b.faces.extend(tuple(i+start for i in face) for face in n.faces)

# Cross sections of shell spalls. The first tool finds the edge of the
# dressed stone, even when the arris has shifted from the course plan.
# Stone, side, station, two half widths, depth and the surviving crust.
SPALLS=(
 ('C2','E',.335,.255,.127,.068,.83), ('C2','E',.448,.139,.066,.043,.96),
 ('C2','S',.915,.101,.103,.059,.62), ('C2','W',.681,.164,.109,.035,.6),
 ('D2','E',.685,.323,.173,.089,.82), ('D2','E',.846,.106,.126,.04,.9),
 ('D2','E',.538,.166,.124,.043,.86), ('D2','N',.792,.217,.131,.054,.45),
 ('D3','W',.458,.365,.154,.043,.74), ('D3','N',.606,.166,.132,.039,.72),
 ('D3','S',.79,.19,.224,.092,.54), ('C4','N',.535,.248,.124,.067,.44),
 ('B2','E',.509,.277,.136,.103,.31), ('B2','E',.705,.164,.112,.046,.84),
 ('B2','N',.709,.201,.109,.042,.47), ('B2','W',.275,.173,.134,.041,.57),
 ('B1','S',.38,.278,.176,.063,.87), ('C1','E',.556,.295,.164,.108,.56),
 ('C1','E',.336,.13,.13,.058,.86), ('C1','N',.74,.202,.17,.087,.83),
 ('A2','W',.57,.323,.202,.085,.7), ('A1','E',.787,.185,.119,.043,.44),
 ('S1','E',.30,.131,.104,.059,.54), ('S1','S',.887,.247,.118,.066,.64),
 ('S1','S',.173,.141,.184,.085,.83), ('S1','W',.463,.186,.171,.088,.95),
 ('C3','W',.347,.231,.12,.082,.7), ('EAST2','S',.21,.167,.113,.054,.74),
 ('EAST2','E',.722,.339,.265,.093,.79), ('EAST2','E',.561,.137,.129,.037,.83),
 ('EAST2','E',.103,.152,.077,.044,.69),
 ('A3','E',.689,.247,.211,.153,.45), ('A3','E',.28,.199,.141,.091,.72),
 ('A3','S',.411,.149,.252,.174,.69), ('E5','E',.729,.214,.085,.071,.56),
 ('E5','E',.888,.143,.127,.041,.68),
 ('C4','S',.343,.29,.143,.052,.69),('C4','E',.616,.304,.171,.085,.72),
 ('B2','N',.478,.109,.189,.083,.26),
 ('B1','E',.326,.198,.091,.126,.41),
 ('D3','E',.762,.175,.175,.043,.87),('D3','E',.521,.249,.176,.052,.47),
 ('D5','E',.725,.355,.148,.093,.51), ('D5','S',.28,.181,.164,.096,.54),
 ('C5','E',.574,.159,.212,.129,.53), ('C5','N',.212,.342,.275,.144,.47),
 ('EAST2','N',.42,.314,.151,.079,.84),('EAST2','N',.547,.171,.144,.091,.6),
 ('B3','E',.54,.226,.117,.098,.69), ('D2','W',.677,.171,.168,.069,.53),
 ('D2','N',.568,.217,.085,.036,.53),
 ('B1','E',.641,.218,.151,.058,.76),
 ('B1','W',.73,.371,.155,.089,.51),
 ('EAST2','W',.635,.168,.264,.099,.38),
)

def slough(groups,cutters):
    plans={name:(x,y,u,v) for name,x,y,u,v in crown_plan()}
    nz=Vector((0,0,1))
    for i,(key,side,station,a,b,h,light) in enumerate(SPALLS):
        r=Random(1721+i)
        batch=groups['201_cut_'+key]
        tree=field({0:batch})
        tool=cutters.setdefault(key,Batch('slough'))
        x0,y0,x1,y1=plans[key]
        along=x0+station*(x1-x0)
        across=y0+station*(y1-y0)
        x,y,dx,dy={'E':(x1,across,1,0),'W':(x0,across,-1,0),
                   'N':(along,y1,0,1),'S':(along,y0,0,-1)}[side]
        x,y=plane_distort(x,y,201)
        v=Vector((-dx,-dy,0))
        u=v.cross(nz)
        q=down(tree,x-dx*b*1.3,y-dy*b*1.3)[0]
        if not q: continue
        edge=tree.ray_cast(Vector((x,y,q.z-.069))-v*.55,v,1.08)[0]
        if not edge or q.z<H-.53: continue
        p=edge+v*(b*.038)+nz*.061
        if not hasattr(batch,'wounds'): batch.wounds=[]
        batch.wounds.append((p,u,v,a,b,h,light))
        layers=[]
        skew=r.uniform(-.45,.39)
        cant=r.uniform(-.41,.36)
        if key=='C4': skew=.37; cant=.315
        count=r.randint(13,19)
        for j in range(count):
            angle=(j+r.uniform(-.28,.29))*2*pi/count
            rx=cos(angle)*r.uniform(.78,1.18)
            ry=sin(angle)*r.uniform(.68,1.25)
            # Tilt the cut to leave a flat, pale interior at a different
            # angle to the brown lip. Undercut one side of the old crust.
            layers.append((rx,ry+rx*skew,r.uniform(-.147,.23)+rx*cant+.46*ry))
        prev=None
        for size,z,slip in [(.32,-1.11,-.21),(.74,-.79,-.12),(.922,-.50,.06),
                            (.99,-.062,.018),(1.24,1.32,.09)]:
            row=[]
            for rx,ry,rise in layers:
                f=size*r.uniform(.937,1.134)
                co=p+u*(a*f*rx)+v*(b*(f*ry+slip))+nz*h*(z+rise+r.uniform(-.076,.084))
                row.append(tool.point(tuple(co),GYPSUM))
            if prev: tool.join(prev,row)
            else: tool.faces.append(row[::-1])
            prev=row
        tool.faces.append(row)
        # Small re-entrant pockets are tightly clustered at ONE corner
        # where the remaining crust is no more than a few cm thick.
        end=r.choice((-1.,1.))
        for j in range(r.randint(5,11)):
            spot=p+u*(a*end*r.uniform(.61,1.17))+v*(b*r.uniform(.21,.86))
            pt,n=down(tree,spot.x,spot.y)
            if pt and pt.z>p.z-.109 and n.z>.35:
                rad=r.uniform(.009,.043)
                alveolus(tool,pt,n.lerp(nz,.38),r,rad)


# Partial cleavage starting in the riser. The darker gaps run just under
# a hard layer, with the shallowest reaching only a hand into the stone.
# Coordinates on the east wall, northing and depth below the nominal top.
SHEETS=(
    ('B2',.041,[(-2.94,.207),(-2.69,.197),(-2.51,.184),(-2.457,.156),(-2.22,.131),(-2.15,.109),(-1.872,.137)]),
    ('B2',.018,[(-2.461,.267),(-2.286,.247),(-2.136,.242),(-2.071,.202),(-1.913,.205)]),
    ('C2',.018,[(-.85,.096),(-.76,.092),(-.67,.082),(-.615,.088),(-.489,.076),(-.37,.058)]),
    ('C4',.038,[(-1.534,.006),(-1.443,.022),(-1.174,.032),(-.996,.028),(-.856,.069),(-.525,.098)]),
    ('C4',.021,[(-1.321,-.027),(-1.079,-.014),(-.966,-.028),(-.742,-.004)]),
    ('D2',.026,[(.231,.095),(.28,.076),(.389,.081),(.588,.088),(.665,.095),(.714,.096),(.796,.106),(.967,.079)]),
    ('A3',.041,[(-4.527,.18),(-4.202,.166),(-4.11,.187),(-3.971,.198),(-3.895,.18),(-3.755,.17),(-3.55,.207)]),
    ('E5',.028,[(2.651,.91),(2.706,.934),(2.751,.969),(2.907,.969),(2.946,1.018),(3.255,1.048)]),
    ('E5',.025,[(2.542,.315),(2.63,.307),(2.685,.287),(2.724,.286),(2.852,.261)]),
)

def laminae(groups,cutters):
    for i,(key,width,profile) in enumerate(SHEETS):
        batch=groups['201_cut_'+key]
        tree=field({0:batch})
        b=cutters.setdefault(key,Batch('old_rind'))
        r=Random(32772+i)
        anchor=max(p[0] for p in batch.pts)-.051
        path=[(y,H-z) for y,z in profile]
        chisel(b,tree,path,Vector((anchor,0.,0.)),
           Vector((0.,1.,0.)),Vector((0.,0.,1.)),Vector((1.,0.,0.)),r,
           width,width*r.uniform(2.43,4.2),True,.025)
        if i in (0,3,5,6,7):
            start,z=path[1]
            end=path[-1][0]
            for j in range(13):
                y=r.uniform(start,end)
                z=next(z0+(z1-z0)*(y-y0)/(y1-y0) for (y0,z0),(y1,z1) in zip(path,path[1:]) if y0<=y<=y1)
                pt,n=tree.ray_cast((anchor+.42,y,z+r.gauss(-.015,.029)),(-1,0,0),.83)[:2]
                if pt and n.x>.65:
                    alveolus(b,pt,n,r,r.uniform(.014,.043))

def surface_loss(groups,coll,mat):
    cutters={}
    incised(groups,cutters)
    fissures(groups,cutters)
    pitted_rind(groups,cutters)
    solution_basins(groups,cutters)
    slough(groups,cutters)
    laminae(groups,cutters)
    # Evaluate all cutters together. Avoid updating the rest of the set
    # whenever an individual stone is worked on.
    pairs=[]
    seams=[]
    for key,cutter in cutters.items():
        batch=groups['201_cut_'+key if not key.startswith('200') else key]
        if key in BEDSPLIT:
            pieces=split_ends(batch)
            seams.append((batch,pieces))
            height=min(p[2] for p in cutter.pts)
            for piece in pieces[:2]:
                if max(p[2] for p in piece.pts)>height:
                    pairs.append(pair_tools(piece,cutter,coll,mat))
        else:
            pairs.append(pair_tools(batch,cutter,coll,mat))
    graph=bpy.context.evaluated_depsgraph_get()
    for ob,tool,batch in pairs:
        transfer(batch,ob.evaluated_get(graph).data)
    for batch,pieces in seams:
        join_ends(batch,pieces)
    bpy.data.batch_remove(ids=[item for ob,tool,b in pairs for item in (ob,tool,ob.data,tool.data)])

PIT_STONES={row[0] for row in PITS+list(SPALLS)+list(SHEETS)+list(BASINS)}

# ----------------- Crumbs break from the soft bed on E3 and lip on C2.
def loose_scales(coll,groups,mat):
    """Natural loss of a few fragments from the lip into the sandy hollow.
    Contact and restitution are solved here once. Only rigid keys are saved.
    Axis is local to the flake, to keep its grain fixed while it rotates."""
    terrain=field(groups)
    for i,(f,y,z,a,vy,vx) in enumerate(RELEASE):
        r=Random(SEED_SPALL+i)
        batch=Batch('spall_%02d'%i)
        flint(batch,r,Vector((0,0,0)),Vector((0,0,1)),.21*i,
              a,a*r.uniform(.82,1.26),a*r.uniform(.27,.38),geology(r),'flake')
        ob=batch.launch(coll,mat,angle=27)
        ob.rotation_mode='QUATERNION'
        local=[Vector(p) for p in batch.pts]
        short=i>=3
        start_x=-.18 if short else R+.48
        def shoulder(q):
            side=[]
            for pt in local:
                v=q@pt
                hit=terrain.ray_cast((start_x,y+v.y,z+v.z),(-1,0,0),.64 if short else .96)[0]
                if hit is not None: side.append(hit.x-v.x)
            return max(side)-.0009
        def seat(x,y,q):
            zs=[]
            for pt in local:
                v=q@pt
                hit=down(terrain,x+v.x,y+v.y)[0]
                if hit: zs.append(hit.z-v.z)
            return max(zs)-.0013
        def orientation(x,y,spin,tip):
            n=down(terrain,x,y)[1]
            return (Vector((0,0,1)).rotation_difference(n) @
                    Quaternion((0,0,1),spin) @ Quaternion((0,1,0),tip))
        def store(f,p,q):
            ob.location=p
            ob.rotation_quaternion=q
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_quaternion',frame=f)
        start=Quaternion((0,1,0),1.51)
        q=Quaternion((0,1,0),1.69+.03*i)
        if short: q=Quaternion((0,1,0),1.87)
        # A last thin attachment at its foot, then free rotation.
        for step in range(9):
            t=step/8
            turn=start.slerp(q,t*t)
            pos=Vector((shoulder(turn),y,z))
            store(f+(t-1)*1.75,pos,turn)
        g=9.81
        duration=.155 if short else .41
        for bounce in range(2):
            if bounce==1:
                vx*=.47
                vy*=.45
            vz=g*duration*.133 if bounce==1 else 0.
            dt=2*vz/g if bounce else duration
            for j in range(5):
                x1=pos.x+vx*dt
                y1=pos.y+vy*dt
                target=orientation(x1,y1,-.21+.25*bounce,pi+(.18 if not bounce else 0.))
                z1=seat(x1,y1,target)
                dt=(vz+sqrt(max(0,vz*vz+2*g*(pos.z-z1))))/g
            if target.dot(q)<0: target.negate()
            steps=max(2,round(dt*base.FPS*3))
            for k in range(1,steps+1):
                t=dt*k/steps
                point=pos+Vector((vx*t,vy*t,vz*t-.5*g*t*t))
                store(f+t*base.FPS,point,q.slerp(target,k/steps))
            pos,q=point,target
            f+=dt*base.FPS
        action=ob.animation_data.action
        action.name='SUMMIT_Spall_%02d'%i
        for curve in action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation='LINEAR'

class Network:
    """Small node helpers. Each mineral layer is legible in the saved shader."""
    def __init__(self,label):
        self.m=m=bpy.data.materials.new('SUMMIT_'+label)
        m.diffuse_color=(*LIME,1.)
        m.use_nodes=True
        self.nodes=m.node_tree.nodes
        self.connect=m.node_tree.links.new
        self.bs=self.nodes.get('Principled BSDF')
        self.bs.location=(1470,100)
        self.nodes.get('Material Output').location=(1810,100)
    def node(self,kind,title,x=0,y=0):
        n=self.nodes.new('ShaderNode'+kind)
        n.label=title
        n.location=(x,y)
        return n
    def feed(self,n,i,x):
        if isinstance(x,bpy.types.NodeSocket): self.connect(x,n.inputs[i])
        else: n.inputs[i].default_value=x
    def op(self,op,a,b,x,y,name='',clamp=False):
        n=self.node('Math',name,x,y)
        n.operation=op
        n.use_clamp=clamp
        self.feed(n,0,a)
        self.feed(n,1,b)
        return n.outputs[0]
    def vec(self,op,a,b,x,y,name=''):
        n=self.node('VectorMath',name,x,y)
        n.operation=op
        self.feed(n,0,a)
        self.feed(n,1,b)
        return n.outputs[0]
    def mad(self,a,b,c,x,y,name='',clamp=False):
        n=self.node('Math',name,x,y)
        n.operation='MULTIPLY_ADD'
        n.use_clamp=clamp
        for i,v in enumerate([a,b,c]): self.feed(n,i,v)
        return n.outputs[0]
    def scan(self,item,key,uv,x,y):
        n=self.node('TexImage',item+' '+key,x,y)
        # Own copies so changing colour space cannot change the adjacent region.
        im=bpy.data.images.load(assets.path(item,key),check_existing=False)
        im.name='SUMMIT_'+item+'_'+key
        im.colorspace_settings.name='sRGB' if key=='color' else 'Non-Color'
        n.image=im
        n.projection='BOX'
        n.projection_blend=.23
        self.feed(n,0,uv)
        return n.outputs[0]
    def turbulence(self,v,scale,detail,x,y,name=''):
        n=self.node('TexNoise',name,x,y)
        self.feed(n,'Vector',v)
        self.feed(n,'Scale',scale)
        self.feed(n,'Detail',detail)
        self.feed(n,'Roughness',.588)
        return n.outputs['Fac']
    def bump(self,fac,distance,strength,x,y):
        b=self.node('Bump','Weathered relief',x,y)
        self.feed(b,'Height',fac)
        self.feed(b,'Distance',distance)
        self.feed(b,'Strength',strength)
        self.feed(self.bs,'Normal',b.outputs[0])

def sand_mortar():
    a=Network('gypseous_sand')
    pigment=a.node('VertexColor','Iron, sand and lime',0,600)
    pigment.layer_name=SURFACE
    geo=a.node('NewGeometry','Survey',-1270,100)
    p=a.vec('MULTIPLY',geo.outputs['Position'],(1/2.48,)*3,-1030,280)
    field=a.scan('gravelly_sand','color',p,-640,440)
    height=a.scan('gravelly_sand','disp',p,-640,40)
    value=a.mad(field,4.17,.33,-330,440,'Dark dust')
    wind=a.turbulence(geo.outputs['Position'],14.,3,-684,-358,'Wind scour')
    contact=a.mad(pigment.outputs['Alpha'],.49,.108,-325,-330)
    bias=a.op('SUBTRACT',wind,.48,-307,-560)
    value=a.mad(contact,bias,value,-96,210,'Granular margin')
    tint=a.vec('MULTIPLY',pigment.outputs[0],value,160,300)
    a.feed(a.bs,'Base Color',tint)
    rough=a.mad(field,-.48,.961,825,405,'Dusty',True)
    a.feed(a.bs,'Roughness',rough)
    a.feed(a.bs,'Specular IOR Level',.2)
    h=a.mad(field,.16,height,170,-62)
    a.bump(h,a.mad(pigment.outputs['Alpha'],-.019,.039,211,-450),.84,640,-200)
    return a.m

# Wind-sheltered lines of white along the edges of a few blocks. The
# lower, longer stains continue below open joints. Row = centre, radii, gain.
CROPS = (
  ((-.511,-1.475,138.775),(.224,.384,.17),1.27),
  ((-.432,-1.139,138.655),(.118,.369,.235),.88),
  ((-.255, .783,138.748),(.175,.28,.114),1.14),
  ((.46,.033,138.693),(.455,.166,.142),1.33),
  ((1.093,.18,138.723),(.249,.133,.17),.93),
  ((1.898,-.271,138.897),(.45,.188,.272),1.31),
  ((2.210,-.33,138.745),(.088,.225,.391),1.16),
  ((.897,-2.726,138.723),(.086,.652,.152),.94),
  ((-2.37,-.794,138.695),(.238,.207,.245),1.11),
  ((-4.33,-.214,138.668),(.685,.309,.45),1.33),
  ((-4.11,-4.821,138.747),(.367,.176,.245),1.41),
  ((-3.59,-5.881,138.6),(.295,.163,.217),.97),
  ((7.945,1.937,136.116),(.263,.145,.485),1.41),
  ((7.981,1.877,135.68),(.189,.067,.488),1.12),
  ((7.943,-3.163,135.915),(.304,.275,.407),1.27),
  ((5.86,1.244,138.74),(.30,.30,.22),.645),
  ((5.994,2.259,138.681),(.22,.20,.53),.69),
  ((5.981,2.29,138.361),(.22,.073,.44),1.),
  ((5.985,3.399,138.541),(.18,.159,.344),.59),
  ((6.833,1.016,137.454),(.31,.374,.265),.864),
  ((6.928,.941,137.153),(.18,.068,.48),1.08),
  ((5.788,-2.774,138.379),(.294,.198,.52),1.1),
  ((4.679,-2.101,138.417),(.305,.577,.31),.82),
  ((3.148,-1.249,138.631),(.312,.181,.32),.94),
  ((2.078,-1.619,138.75),(.461,.181,.27),1.23),
  ((.75,.554,138.793),(.284,.215,.22),.48),
  ((1.971,1.438,138.75),(.277,.402,.197),.99),
  ((-1.749,-4.818,138.661),(.221,.693,.29),1.06),
  ((-2.612,-1.521,138.819),(.201,.217,.19),.87),
  ((-.618,-3.183,138.565),(.419,.187,.46),1.),
  ((-3.62,2.443,138.672),(.24,.342,.26),1.2),
  ((3.93,-.55,138.567),(.22,.31,.124),1.19),
  ((.032,-2.17,138.823),(.185,.149,.08),1.08),
  ((3.698,.516,138.771),(.299,.379,.193),.862),
  ((.715,2.723,138.779),(.448,.222,.159),1.24),
  ((.555,2.981,138.699),(.70,.203,.081),1.01),
)
def calcite(ob,batch):
    # Draw broad limits at vertices. The material eats into the border at
    # grain scale. Use the same mask across the joint and down into the bed.
    p=np.asarray(batch.pts,dtype='f')
    mask=np.zeros(len(p),dtype='f')
    for centre,radii,gain in CROPS:
        d=(p-np.asarray(centre,dtype='f'))/np.asarray(radii,dtype='f')
        mask=np.maximum(mask,gain*(1.-np.einsum('ij,ij->i',d,d)))
    if mask.max()>.025:
        a=ob.data.attributes.new('SUMMIT_bloom','FLOAT','POINT')
        a.data.foreach_set('value',mask)

def nummulitic_rind():
    """Porous skin at real scale. A ~2.2 m patch. Elliptical weathering
    cups eat one another along bedding planes. Smaller lentils leave an
    oblique chalk rim as the groundmass is abraded. The RGB channels carry
    cavity shade, height at the fracture, and tiny calcite inclusions.
    Generate once, embed as data, then use per island in the stone shader.
    """
    n=1536
    rng=np.random.default_rng(6723771)
    r=Random(66282)
    y,x=np.mgrid[-36:37,-36:37]
    out=np.zeros((n,n,4),np.float32)
    def stamp(cx,cy,radius,aspect,angle,fall,shell):
        width=int(1.68*radius)+2
        part=slice(36-width,37+width)
        u,v=x[part,part],y[part,part]
        s,t=cos(angle),sin(angle)
        j=int(cx)
        k=int(cy)
        h=(u+j-cx)*s+(v+k-cy)*t
        d=(v+k-cy)*s-(u+j-cx)*t
        if shell:
            rr=(h/radius)**2+(d/(radius*aspect))**2
            rim=np.maximum(0,1-abs(rr-.69)*2.31)
            seat=np.maximum(0,1-abs(rr-1.18)*2.95)
            chalk=fall*(np.clip((1.-rr)*3.3,0.,.68)+.66*rim)
            crater=.44*seat*fall
            step=fall*(.48*rim+.36*np.maximum(0,1-rr))
        else:
            # Angular pitting. Retain one side of the harder upper lip.
            shear=r.uniform(-.21,.21)
            rr=abs(h/radius)**2.26+abs(d/(radius*aspect)+shear)**2.56
            rr+=rng.standard_normal(u.shape)*.173
            slope=np.clip(.66+h/radius*r.uniform(-.69,.69),0,1.)
            chalk=np.maximum(0,1-abs(rr-1.123)*2.53)*fall*slope*.83
            crater=np.clip((1.-rr)*2.27,0.,1.)*fall
            step=(chalk*.33-np.minimum(1,crater*1.24))
        i1=(k+v)%n
        i2=(j+u)%n
        old=out[i1,i2,:]
        old[:,:,0]=np.maximum(old[:,:,0],crater)
        old[:,:,1]=np.where(abs(step)>abs(old[:,:,1]),step,old[:,:,1])
        old[:,:,2]=np.maximum(old[:,:,2],chalk)
        out[i1,i2,:]=old
    for i in range(186):
        shell_bed=i%5==4
        cx,cy=r.uniform(0,n),r.uniform(0,n)
        spread=r.uniform(16,108)
        theta=r.gauss(.24,.47)
        for k in range(r.randint(6,47)):
            u=r.gauss(0,spread)
            v=r.gauss(0,spread*.327)
            ox=cx+cos(theta)*u-sin(theta)*v
            oy=cy+sin(theta)*u+cos(theta)*v
            a=r.uniform(1.93,7.67) if shell_bed else 1.3+11.38*r.random()**2.81
            ratio=r.uniform(.205,.7) if shell_bed else r.uniform(.366,.93)
            stamp(ox,oy,a,ratio,theta+r.gauss(0,.526),r.uniform(.38,1.),shell_bed)
    out[:,:,1]=.5+.475*out[:,:,1]+rng.standard_normal((n,n))*.037
    out[:,:,3]=1.
    np.clip(out,0.,1.,out=out)
    im=bpy.data.images.new('SUMMIT_lentil_sections',width=n,height=n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(out.ravel())
    im.update()
    im.pack()
    return im

def dry_stone():
    a=Network('honey_limestone')
    pigment=a.node('VertexColor','Rind, matrix and iron',-130,860)
    pigment.layer_name=SURFACE
    geo=a.node('NewGeometry','Island offset',-1980,150)
    point=a.node('TexCoord','Rock-local position',-1980,617)
    p=a.vec('ADD',point.outputs['Object'],a.vec('MULTIPLY',geo.outputs['Random Per Island'],(8.5,3.17,4.052),-1740,100),-1540,380)
    grain=a.vec('MULTIPLY',p,(.756,.81,.95),-1340,740,'Coarse grains')
    crust=a.vec('MULTIPLY',p,(.565,.577,.61),-1340,150,'Laminated surface')
    field=a.scan('rock_08','color',grain,-1090,800)
    skin=a.scan('rock_boulder_dry','color',crust,-1090,480)
    height=a.scan('rock_08','disp',grain,-1090,120)
    relief=a.scan('rock_boulder_dry','disp',crust,-1090,-250)
    line=a.vec('MULTIPLY',p,(1.6,1.5,24.6),-1340,-740,'Bedding')
    beds=a.turbulence(line,1.1,4,-1050,-730,'Silty veins')
    fine=a.turbulence(p,156,2,-820,-1040,'Fine pits')
    value=a.mad(field,1.99,.099,-660,725)
    value=a.mad(skin,1.48,value,-410,570,'Chalk')
    value=a.mad(beds,.42,value,-170,465,'Strata')
    value=a.op('SUBTRACT',value,.215,60,520)
    pore=a.scan('rock_08','ao',grain,-1100,1170)
    pore=a.mad(pore,2.55,-.925,-660,1020,'Micro cavities')
    pore=a.op('MAXIMUM',pore,.19,-420,1030)
    value=a.op('MULTIPLY',value,pore,350,860)
    albedo=a.vec('MULTIPLY',pigment.outputs[0],value,580,640)
    # On a polished top the coarse grain has been abraded. The fine
    # fossil and stain pattern remains. Hard edges keep the deeper relief.
    rate=pigment.outputs['Alpha']
    worn=a.node('MixRGB','Foot wear and case hardening',1110,810)
    a.feed(worn,0,a.mad(rate,.43,.585,872,1020))
    a.feed(worn,1,pigment.outputs[0])
    a.feed(worn,2,albedo)
    # Stains hang vertically. Use two scales for the thin pale trails
    # and broader blooms. Suppress trails on the upper planes.
    rise=a.vec('MULTIPLY',p,(1.,1.,.106),-1120,1740,'Mineral bleed')
    flow=a.turbulence(rise,4.4,3,-852,1780,'Rain wash')
    trail=a.turbulence(rise,29.,2,-851,1480,'Streaks')
    sep=a.node('SeparateXYZ','Upright faces',-620,2100)
    a.feed(sep,0,geo.outputs['Normal'])
    up=a.op('ABSOLUTE',sep.outputs[2],0.,-400,2000)
    upright=a.mad(up,-1.46,1.24,-170,2000,'Risers',True)
    stream=a.mad(flow,.68,trail,-617,1630)
    bloom=a.mad(stream,7.8,-7.86,-325,1610,'Salt bloom',True)
    bloom=a.op('MULTIPLY',bloom,upright,-83,1570,'On vertical stone')
    drip=a.mad(stream,-5.86,4.04,-328,1330,'Staining',True)
    drip=a.op('MULTIPLY',drip,upright,-63,1310)
    wet=a.node('MixRGB','Weathered film',1408,1224)
    a.feed(wet,0,a.op('MULTIPLY',drip,.47,833,1308))
    a.feed(wet,1,worn.outputs[0])
    a.feed(wet,2,(.182,.127,.084,1.))
    prism=a.node('MixRGB','Pale runnels',1667,1492)
    a.feed(prism,0,a.op('MULTIPLY',bloom,.38,950,1530))
    a.feed(prism,1,wet.outputs[0])
    a.feed(prism,2,(.77,.668,.509,1.))
    # Tight cups in the harder crust with a narrow lip of exposed lime.
    pockets=a.turbulence(p,34.,2.4,-232,-1250,'Pocks in the rind')
    gate=a.turbulence(p,4.5,3.6,-232,-1660,'Uneven case')
    bias=a.mad(rate,-.178,.113,85,-1426)
    signal=a.mad(gate,.354,bias,345,-1460)
    signal=a.op('ADD',signal,pockets,590,-1330)
    hole=a.mad(signal,-19.,8.68,781,-1290,'Under the lip',True)
    lip=a.mad(signal,-25.,12.29,780,-1612,'Crust edge',True)
    lip=a.op('SUBTRACT',lip,hole,1040,-1590)
    gain=a.mad(hole,-.659,1.,1250,-1175,'Pocket')
    gain=a.mad(lip,.274,gain,1446,-1360,'Chalky lip')
    # The softer lines in each bed weather back between harder projecting
    # corbels. The layers break up under the spalled crust. Preserve the
    # abraded tops. Coordinates and offset remain fixed to each island.
    seam=a.vec('MULTIPLY',p,(.56,.62,7.08),-2006,-2043,'Bed thickness')
    stone=a.turbulence(seam,1.,3,-1768,-2047,'Bands in the riser')
    shelf=a.mad(stone,.86,beds,-1449,-1963)
    selvage=a.mad(shelf,-7.3,5.73,-1150,-1875,'Softer band',True)
    stony=a.mad(shelf,7.1,-7.45,-1155,-2143,'Shelly band',True)
    side=a.op('MULTIPLY',upright,rate,-900,-1921,'Weathered strata')
    tone=a.mad(selvage,-.465,1.,-619,-2044)
    tone=a.mad(stony,.28,tone,-409,-2136)
    strength=a.op('SUBTRACT',tone,1.,-205,-2032)
    pulse=a.mad(strength,side,1.,67,-1983)
    gain=a.op('MULTIPLY',gain,pulse,1636,-1431,'Strata')
    # A weathered split layer. Break up the large photographed seams
    # at the grain boundaries of each block. Preserve swaths of chalk.
    scale=a.mad(geo.outputs['Random Per Island'],.444,.309,-1866,-2650,'Cleavage scale')
    lode=a.vec('MULTIPLY',p,scale,-1640,-2520)
    mark=a.scan('rock_face_03','ao',lode,-1380,-2520)
    mark=a.mad(mark,-2.74,2.64,-990,-2560,'Drawn apart',True)
    peel=a.mad(gate,4.07,-1.78,-1040,-2850,'Denudation')
    peel=a.mad(rate,.82,peel,-754,-2850,'Exposed rock',True)
    mark=a.op('MULTIPLY',mark,peel,-490,-2600)
    cracks=a.mad(mark,-.813,1.,628,-2530,'Joint patina')
    gain=a.op('MULTIPLY',gain,cracks,1512,-2333)
    actual=a.vec('MULTIPLY',prism.outputs[0],gain,1880,883,'Calcite matrix')
    humid=a.node('Attribute','Sheltered deposits',1324,2163)
    humid.attribute_name='SUMMIT_bloom'
    rough=a.mad(flow,.53,trail,1589,2024,'Seepage')
    border=a.mad(rough,1.14,humid.outputs['Fac'],1833,2024)
    border=a.mad(pockets,1.81,border,2070,2024)
    border=a.mad(border,3.99,-8.98,2280,2024,'Local bleaching',True)
    footprint=a.mad(humid.outputs['Fac'],.612,0.,1872,2317,'Catchment',True)
    border=a.op('MULTIPLY',border,footprint,2492,1968)
    calc=a.node('MixRGB','Calcite at the joint',2483,1389)
    veil=a.mad(upright,-.33,.92,2452,1718,'Sunlit edge')
    a.feed(calc,0,a.op('MULTIPLY',border,veil,2673,1750))
    a.feed(calc,1,actual)
    milk=a.vec('MULTIPLY',(.667,.574,.462),value,2250,1145)
    a.feed(calc,2,milk)
    a.bs.location=(2737,796)
    a.nodes['Material Output'].location=(3095,796)
    # Shell and pinhole scale is fixed to stone space even on moving flakes.
    tex=a.node('TexImage','Dissolution cups and nummulites',1582,-3022)
    tex.image=nummulitic_rind()
    tex.projection='BOX'
    tex.projection_blend=.167
    freq=a.mad(geo.outputs['Random Per Island'],.211,.368,908,-2828,'Individual shells')
    uv=a.vec('MULTIPLY',p,freq,1248,-2860)
    a.feed(tex,0,uv)
    chan=a.node('SeparateXYZ','Pores, profile, shell walls',1823,-2960)
    a.feed(chan,0,tex.outputs[0])
    shade,rel,shell=chan.outputs
    mask=a.mad(gate,2.4,-1.06,1840,-2220,'Broken crust')
    mask=a.mad(rate,.85,mask,2080,-2240,'Retained cups',True)
    section=a.op('MULTIPLY',shell,mask,2090,-2826,'Fossil wall')
    cup=a.op('MULTIPLY',shade,mask,2090,-2450,'Cavity')
    shape=a.mad(section,1.13,1.,2291,-2460)
    shape=a.mad(cup,-.918,shape,2479,-2350)
    pore_color=a.vec('MULTIPLY',calc.outputs[0],shape,2735,1558)
    a.feed(a.bs,'Base Color',pore_color)
    rough=a.mad(field,-.50,.68,825,405,'Polished edges',True)
    rough=a.mad(rate,.246,rough,1050,218,'Wear',True)
    a.feed(a.bs,'Roughness',rough)
    a.feed(a.bs,'Specular IOR Level',.265)
    h=a.mad(relief,.55,height,-565,-50)
    h=a.mad(field,.071,h,-235,-170)
    h=a.mad(beds,.119,h,46,-285)
    h=a.mad(fine,.068,h,292,-445)
    relief_depth=a.mad(rate,.045,.012,568,-700,'Variable scale')
    h=a.mad(hole,-.218,h,1260,-550)
    h=a.mad(lip,.023,h,1510,-750)
    h=a.mad(pulse,.497,h,1538,-899)
    h=a.mad(mark,-.178,h,1771,-1048)
    hh=a.op('SUBTRACT',rel,.5,2094,-3164,'Shell relief')
    hh=a.op('MULTIPLY',mask,hh,2291,-3137)
    h=a.mad(hh,.52,h,2186,-1165,'Pits')
    a.bump(h,relief_depth,.95,2410,-621)
    return a.m


def build():
    coll=bpy.data.collections.new('SUMMIT')
    bpy.context.scene.collection.children.link(coll)
    # Register the procedural limestone material when the manifest is available.
    receipt=Path(_film_env["FILM_ROOT"])/'assets'/'supply'/'SUMMIT.json'
    if receipt.is_file():
        stone=supplied.take('SUMMIT',lambda name: assets.pbr('SUMMIT_honey_limestone',name),dry_stone)
    else:
        stone=dry_stone()
    blocks,gaps=masonry()
    surface_loss(blocks,coll,stone)
    collapse(blocks,gaps)
    backing(blocks)
    joint_fills(blocks,gaps)
    soften_banks(blocks)
    silt_marks(blocks)
    packed_lens(blocks)
    scales(blocks)
    talus(blocks)
    fossils(blocks)
    rind_crumbs(blocks)
    bedding_shims(blocks)
    north_fillet(blocks)
    lifted_plates(blocks)
    loose_scales(coll,blocks,stone)
    sand=sand_mortar()
    for key,b in blocks.items():
        angle=52 if key=='drifts' else 22
        if key in ('201_cut_C4','201_cut_A4','201_cut_D4','201_cut_B2','201_C','201_A','201_B','201_D'):
            angle=32
        if key=='200_S': angle=38
        ob=b.launch(coll,sand if key in ("drifts","plaster","matrix","saddle") else stone,angle=angle)
        if key[0].isdigit() or key in ('scale','fill'):
            calcite(ob,b)
