"""TEAL's arms, racket cradle and shuttle clamp.

Rig transforms belong to base. All dimensions below are MILLIMETRES until
a Stock is committed to a mesh. Local Z points out of a turned part, material
names are keys in finishes(). Each rigid assembly is one multi-material mesh.

HAND_R is the pinch centre. Its +X points out of the tool, and local Y is
the slide axis. Jaw A is the near jaw in S2. In the left hand, angles run
around the wrap in the XY plane and Z points up the shaft. Both elbows
read their bend from the actual relative rotation of the two rig links.
Both BIRD and RACKET keep their own base anchors throughout.

"""
import math, random
from math import pi, cos, sin, atan2, sqrt, radians as rad
import bpy
from mathutils import Vector as V, Quaternion as Q
import base as B

SEED = 461078
SIDES = (('L',1),('R',-1))
FINGER_LAYOUT = (
    # digit, axial centre, width, hinge angles about the handle
    ('OuterDigit', -31.29, 14.62, (28,82,134,185)),
    ('RepairedDigit', -13.76, 15.29, (28,83,139,195)),
    ('Index', 36.35, 16.42, (29,81,131,176)),
)
FINGERS = len(FINGER_LAYOUT)
HAND_BANK = -164.
# Film intervals where the two wrist axes cross, indexed by story time below.
AXIAL_PASSES = ((114.,119.2),(522.,526.6),(682.46,687.1))
TENDON_OFFSETS = (-2.69,2.69)
JAW_PINS = ((-36.7,13.3),(-4.1,3))
WRIST_RADII = {'L':14.5,'R':15.5}  # leave room for the flared butt under the saddle
BELLOWS_FOLDS = 8
BELLOWS_KEYS = 14
FOLD_PROFILE = (0.,.052,.26,.51,.809,.957,1.,.965,.847,.594,.32,.064)
VALLEYS = {'L':(2,5),'R':(6,)}
SALUTE_FRAME = 703   # S7 local 51
FOREARM_SCARS = (  # transverse position, start, length, width
    (11.2,126,41,2.05),(7.8,122,55,3.36),(1.3,136,42,1.8),(-.9,131,27,1.),
)
LOUVRES = (137.,146.5,156.,165.5)
UPPER_SPAN = ((105,36.5),(123,37),(132,37),(155,36),(183,33),(203,30))
LEAD_MM = 7.0
WINDINGS = 18
GRIT_FLECKS = 21
GUIDE_X = (-55.87,-44.13)
RAIL_END = 67.75   # bearing centre beyond the moving pin at full release
TEAL = B.TEAL
UP = 1000 * B.UPPER[TEAL]
FORE = 1000 * B.FORE[TEAL]
PALM = 1000 * B.PALM[TEAL]
R = 1000 * B.GRIP_R
JAW = 1000 * B.JAW_CLOSED
HEIGHT = 1000*(B.SHUTTLE_LEN-B.COM-B.PINCH)
# Compression in mm while the flattened tip springs out of the nip.
# Intervals in real-time film frames from RELEASE.
UNLOAD = ((0.,0.),(.015,.025),(.035,.043),(.06,.112),(.081,.188),
          (.098,.269),(.106,.248),(.122,.099),(.143,.0))
X,Y,Z = B.X,B.Y,B.Z
I = Q()
O = (0,0,0)
def rx(a): return Q(X,rad(a))
def ry(a): return Q(Y,rad(a))
def rz(a): return Q(Z,rad(a))
XZ = rx(90)    # draw on the XZ face, thickness along -Y
def mount(part): return B.anchor(TEAL,part)
def link(name, mesh, parent, origin=O):
    obj=bpy.data.objects.new('GRIP_'+name,mesh)
    bpy.data.collections['GRIP'].objects.link(obj)
    obj.parent=mount(parent) if isinstance(parent,str) else parent
    obj.location=V(origin)*.001
    if mesh is None: obj.empty_display_size=.008
    return obj

def finishes():
    coat,navy,bone,dark,_=B.PALETTE[TEAL]
    table={
        'enamel':(coat,.18,.37),'deep':(navy,.22,.39),'ivory':(bone,.11,.42),
        'lacquer':('258D81',.28,.255),
        'mint':('78BEA5',.12,.36),'repair':('C73325',.13,.39),'seal':('272528',0.,.53),
        'pilot':('97633C',.12,.42),'pad':('705643',.008,.50),'wire':('382F2C',.01,.38),
        'copper':('98512E',.67,.36),'oxide':('71402A',.31,.61),'case':(dark,.57,.34),
        'cr':('6A7378',.93,.245),'bright':('A8A8A4',.9,.21),
        'lapped':('4C4B47',.88,.306),
        'satin':('938F86',.78,.365),'bronze':('A27646',.79,.33),
        'shadow':('151519',.18,.58),'grease':('433328',.17,.25),
        'dust':('564D42',.06,.68),'nick':('CBC0A9',.58,.41)}
    from region_grip_finish import Surface, scratches
    sheet=scratches()
    return {k:Surface(k,*v,sheet).m for k,v in table.items()}

def rect(x,y,r,n=3):
    """Countersunk tray perimeter, CCW seen from above."""
    x*=.5
    y*=.5
    r=min(r,x*.995,y*.995)
    lines=[]
    for index,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        if r<.001:
            lines.append((a*x,b*y))
            continue
        for k in range(n+1):
            u=pi*.5*(index+k/n)
            lines.append((a*(x-r)+r*cos(u),b*(y-r)+r*sin(u)))
    return lines

class Stock:
    """Batch the small parts by joint. Edges carry a paint wear mask."""
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]; self.e=[]
    def loop(self,points,edge=0):
        first=len(self.v)
        self.v.extend(points)
        self.e.extend([edge]*(len(self.v)-first))
        return list(range(first,len(self.v)))
    def face(self,pts,mat):
        self.f.append(pts); self.m.append(mat)
    def skin(self,a,b,mat):
        for j in range(len(a)):
            self.face((a[j-1],a[j],b[j],b[j-1]),mat)
    def loft(self,p,layers,mat,q=I,cap=True):
        """layers [(local z, polygon, wear at vertex, optional material)]"""
        p=V(p)
        last=None
        expanded=[]
        for z,xy,e,*mc in layers:
            if expanded and mat in ('enamel','deep','ivory','repair','satin','case'):
                z0,xy0,e0,*_=expanded[-1]
                if z-z0>4:
                    offset=min((z-z0)*.37,1.8 if z-z0<14 else 4.5)
                    for t in (offset/(z-z0),1-offset/(z-z0)):
                        pts=[V(l).lerp(V(r),t) for l,r in zip(xy0,xy)]
                        expanded.append((z0+t*(z-z0),pts,.11,*mc))
            expanded.append((z,xy,e,*mc))
        for z,xy,e,*mc in expanded:
            row=self.loop((p+q@V((x,y,z)) for x,y in xy),e)
            if last is None:
                first=row
                if cap: self.face(row[::-1],mat)
            else: self.skin(last,row,mc[0] if mc else mat)
            last=row
        if cap: self.face(last,mat)
        return first,last
    def plate(self,p,xy,d,mat,b=.5,q=I,bore=None):
        # Constant inset mitres on the border of a convex or notched pressing
        area=sum(xy[k-1][0]*y-x*xy[k-1][1] for k,(x,y) in enumerate(xy))
        if area<0:xy=xy[::-1]
        pts=[V(a) for a in xy]
        inner=[]
        b=min(b,.42*d)
        for k,a in enumerate(pts):
            u=(a-pts[k-1]).normalized()
            v=(pts[(k+1)%len(pts)]-a).normalized()
            inner.append(a+b*V((-u.y-v.y,u.x+v.x))/max(.45,1+u.dot(v)))
        centre=sum(inner,V((0,0)))/len(inner)
        # Give the large flats a clean centre while preserving the chipped lip.
        fade=mat in ('deep','enamel','ivory','repair','lacquer') and bore is None and d>.4
        fade=fade and all((a-inner[i-1]).cross(centre-a)>0 for i,a in enumerate(inner))
        bottom,top=self.loft(p,[(-d/2,inner,.64),(-d/2+b,xy,1),(d/2-b,xy,1),
                    (d/2,inner,.64)],mat,q,cap=bore is None and not fade)
        if fade:
            for outer in (bottom,top):
                mids=self.loop((self.v[i]+q@((centre-u)*.21).to_3d() for i,u in zip(outer,inner)),.135)
                if outer is bottom:
                    self.skin(mids,outer,mat)
                    self.face(mids[::-1],mat)
                else:
                    self.skin(outer,mids,mat)
                    self.face(mids,mat)
        if bore is not None:
            # For star-shaped cheeks, take the ordered rays through the
            # corners and split the wider angles at constant radius.
            dirs=[pt.normalized() for pt in inner]
            count=len(dirs)
            for z,outer in ((d/2,top),(-d/2,bottom)):
                row=[]
                for i in range(count):
                    u=dirs[i-1]
                    v=dirs[i]
                    samples=[u.lerp(v,j/4).normalized()*bore for j in range(4)]
                    row.extend(self.loop((V(p)+q@V((x,y,z)) for x,y in samples)))
                for i in range(count):
                    face=[outer[i-1],outer[i],row[(4*i+4)%len(row)]]
                    face.extend(reversed(row[i*4:i*4+4]))
                    self.face(face if z>0 else face[::-1],mat)
                if z>0:pair=row
                else:self.skin(pair,row,'case')
    def shell(self,p,profile,mat,q=I,n=3):
        # z, span X, span Y, corner radius, exposure, optionally centre X,Y, finish
        layers=[]
        for z,w,h,r,e,*extra in profile:
            xy=rect(w,h,r,n)
            if extra:
                dx,dy=extra[:2]
                xy=[(x+dx,y+dy) for x,y in xy]
            layers.append((z,xy,e,*extra[2:]))
        self.loft(p,layers,mat,q)
    def box(self,p,dim,mat,b=.6,q=I,r=None,n=3):
        w,h,d=dim
        b=min(b,min(dim)*.415)
        r=max(b*1.07,r or b*1.4)
        self.shell(p,[(-d*.5,w-2*b,h-2*b,r-b,.47),(-d*.5+b,w,h,r,1.),
                  (d*.5-b,w,h,r,1.),(d*.5,w-2*b,h-2*b,r-b,.47)],mat,q,n)
    def turn(self,p,profile,mat,q=I,n=28,hole=False,phase=0):
        """profile(z,radius,optional exposed edge,optional material). The bore turns back on itself."""
        p=V(p)
        radials=[q@V((cos(i*2*pi/n+phase),sin(i*2*pi/n+phase),0)) for i in range(n)]
        axis=q@Z
        last=None
        for z,r,*extra in profile:
            cen=p+z*axis
            row=self.loop((cen+r*v for v in radials),extra[0] if extra else 0)
            if last is None:first=row
            else:self.skin(last,row,extra[1] if len(extra)>1 else mat)
            last=row
        if hole:self.skin(last,first,mat)
        else:
            self.face(first[::-1],mat)
            self.face(last,profile[-1][3] if len(profile[-1])>3 else mat)
    def drum(self,p,r,d,mat,q=I,b=.5,n=28):
        b=min(.4*d,r*.46,b)
        self.turn(p,[(-d/2,r-b,.6),(-d/2+b,r,1),(d/2-b,r,1),(d/2,r-b,.6)],mat,q,n)
    def ring(self,p,r,inside,d,mat,q=I,b=.4,n=32):
        b=min(.42*d,.41*(r-inside),b); h=d/2
        self.turn(p,[(-h,r-b,.5),(-h+b,r,1),(h-b,r,1),(h,r-b,.55),
                  (h,inside+b,.45),(h-b,inside,.35),(-h,inside,.2)],mat,q,n,True)
    def ball(self,p,r,mat,n=40,k=22):
        self.turn(p,[(r*sin(i*pi/k),r*cos(i*pi/k)) for i in range(-k//2+1,k//2)],mat,n=n)
    def tube(self,points,r,mat,n=10,datum=None):
        pts=[V(a) for a in points]
        last=None
        for j,c in enumerate(pts):
            t=(pts[min(j+1,len(pts)-1)]-pts[max(0,j-1)]).normalized()
            if j==0:
                # A sleeved wire needs the same angular origin in all
                # shapes so the braid cannot twist through its own core.
                u=(datum-t.dot(datum)*t).normalized() if datum is not None else t.orthogonal().normalized()
            else: u=(u-t.dot(u)*t).normalized()
            v=t.cross(u)
            rad0=r[j] if isinstance(r,(tuple,list)) else r
            row=self.loop((c+rad0*(cos(a*2*pi/n)*u+sin(a*2*pi/n)*v) for a in range(n)))
            if last is None:self.face(row[::-1],mat)
            else:self.skin(last,row,mat)
            last=row
        self.face(last,mat)
    def bolt(self,p,r,q=I,mat='bright',phase=0,seated=False):
        """Machined hex socket with either a washer or a counterbored seat."""
        p=V(p)
        if seated:
            self.turn(p,[(-.24*r,1.31*r),(.11*r,1.35*r,.56),(.53*r,1.31*r,.75),
                 (.64*r,1.23*r,.91,'satin'),(.64*r,1.106*r,.45,'satin'),
                 (.51*r,1.054*r,.6),(.047*r,1.054*r,.1,'shadow'),
                 (.041*r,.84*r,0,'shadow')],'case',q,28)
        else:
            self.turn(p,[(-.24*r,1.24*r),(.09*r,1.24*r,.8),(.21*r,1.11*r,.6),
                 (.21*r,r),(.045*r,.98*r,0,'shadow'),(.045*r,.84*r,0,'shadow')],'case',q,18)
        n=18 if r<3 else 24
        phase+=.17*p.z+.042*p.x+.098*p.y
        for j,(z,width,e,m,hexagonal) in enumerate([
          (-.10,.962,0,mat,False),(.36,.962,.6,mat,False),(.465,.842,.95,mat,False),
          (.465,.523,.56,mat,True),(.40,.434,.5,mat,True),(.09,.434,.15,'case',True)]):
            ring=[]
            for i in range(n):
                angle=i*2*pi/n
                rr=width*math.cos(pi/6)/math.cos((angle%(pi/3))-pi/6) if hexagonal else width
                ring.append(p+q@V((r*rr*cos(phase+angle),r*rr*sin(phase+angle),z*r)))
            row=self.loop(ring,e)
            if j==0:self.face(row[::-1],mat)
            else:self.skin(prev,row,m)
            prev=row
        self.face(prev,'shadow')
    def slot(self,p,size,wall,h,mat,q=I,r=1,b=.25,n=3):
        """Through-cut, or a recess with the next plate as its floor."""
        w,d=size
        b=min(h*.42,b,wall*.39)
        r=max(r,wall+b+.02)
        layers=[(-h/2,w-2*b,d-2*b,r-b,.5),(-h/2+b,w,d,r,1),
                 (h/2-b,w,d,r,1),(h/2,w-2*b,d-2*b,r-b,.56),
                 (h/2,w-2*wall+2*b,d-2*wall+2*b,r-wall+b,.36),
                 (h/2-b,w-2*wall,d-2*wall,r-wall,.7),
                 (-h/2,w-2*wall,d-2*wall,r-wall,.2)]
        p=V(p)
        for i,(z,w,d,r,e) in enumerate(layers):
            row=self.loop((p+q@V((x,y,z)) for x,y in rect(w,d,r,n)),e)
            if i:self.skin(last,row,mat)
            else:first=row
            last=row
        self.skin(last,first,mat)
    def pit(self,p,w,d,mat,q=I,seed=0,bulge=.035,n=16):
        """Ragged edge of a disturbed layer. Flat peripheral facets sit on the face."""
        rand=random.Random(SEED+seed*381)
        p=V(p)
        root=self.loop([p+(q@Z)*bulge])[0]
        pts=[]
        # Irregular corrosion blooms grow in lobes, with pinpricks at the edge.
        rims=[rand.uniform(.28,.59) for _ in range(n)]
        for i in range(n):
            a=(i+rand.uniform(-.32,.31))*2*pi/n
            k=.27*rims[i-1]+.48*rims[i]+.25*rims[(i+1)%n]
            if i>2 and rand.random()<.23:k*=rand.uniform(.56,1.22)
            pts.append(p+q@V((w*k*cos(a),d*k*sin(a),.006)))
        ids=self.loop(pts)
        for j in range(n):
            self.face((ids[j-1],ids[j],root),mat)
    def scrape(self,p,end,w,q=I,mat='nick',seed=0,n=15):
        """A lifted paint lip along the tool path. End points in the plane."""
        rand=random.Random(SEED+237*seed)
        u=V(end)-V(p)
        v=(q@Z).cross(u).normalized()
        for i in range(n+1):
            t=i/n
            span=w*max(.02,sin(pi*t)**.55)
            c=V(p)+u*t+v*rand.uniform(-.20,.20)*span
            row=self.loop((c+v*span*k+(q@Z)*h for k,h in [
                 (-rand.uniform(.28,.75),.011),(rand.uniform(-.25,.18),.055),
                 (rand.uniform(.27,.65),.013)]))
            if i:
                self.face((last[0],row[0],row[1],last[1]),mat)
                self.face((last[1],row[1],row[2],last[2]),mat)
            last=row

    def commit(self,name,parent,mats,origin=O):
        me=bpy.data.meshes.new('GRIP_'+name)
        me.from_pydata([v*.001 for v in self.v],[],self.f)
        name_list=list(dict.fromkeys(self.m))
        for key in name_list:me.materials.append(mats[key])
        idx={k:i for i,k in enumerate(name_list)}
        me.polygons.foreach_set('material_index',[idx[k] for k in self.m])
        me.polygons.foreach_set('use_smooth',[True]*len(self.f))
        me.set_sharp_from_angle(angle=rad(37))
        me.attributes.new(name='GRIP_wear',type='FLOAT',domain='POINT').data.foreach_set('value',self.e)
        me.update()
        return link(name,me,parent,origin)


# Service clamp and contact motion

def rail_stop(s,sign):
    """The two hardened shafts are fixed on four small bronze collars."""
    first=len(s.v)
    y=64.8*sign
    axis=rx(-sign*90)
    s.box((-50,y,16.25),(24,7.25,20.4),'case',1.2,r=2.35)
    s.plate((0,sign*68.5,0),[(-60,9),(-57.6,7.5),(-44.4,7.5),(-40,10),
          (-40,20.5),(-42.8,24.8),(-57.2,24.8),(-60,22)],1.38,
          'deep' if sign==1 else 'ivory',.39,XZ)
    for i,x in enumerate(GUIDE_X):
        s.ring((x,69.24*sign,16),4.63,3.13,1,'satin',axis,.24,n=36)
        s.bolt((x,69.55*sign,16),2.75,axis,'bronze' if i==0 else 'cr',seated=True)
        s.ring((x,61.1*sign,16),4.45,3.38,.57,'case',axis,.14,28)
    s.box((-38.11,y,16),(14,4.8,1.01),'satin',.34,ry(90),r=1.4)
    s.box((-37.54,y,16),(10.4,3.3,.43),'seal',.17,ry(90),r=.92)
    s.scrape((-56.7,69.21*sign,23),(-48.,69.21*sign,22.1),.82,axis,'nick',24+sign)
    s.scrape((-55.,69.22*sign,23.7),(-47.,69.22*sign,22.7),.36,axis,'oxide',74+sign)
    s.pit((-50.92,69.25*sign,10.8),2.4,1.72,'oxide',axis,25+sign)
    if sign>0:
        grease(s,(-56.44,69.19,12.41),axis@rz(21),.77,31)
        s.pit((-54.6,69.27,10.13),1.66,3.74,'oxide',axis,381,n=19)
        s.scrape((-57.61,69.23,21.34),(-46.08,69.24,23.4),.42,axis,'case',153)
        s.scrape((-48.91,69.21,10.95),(-42.89,69.26,11.75),.71,axis,'satin',283)
    s.box((-50,y,26.58),(18,4.8,1.1),'satin',.29,r=1.4)
    s.box((-50,y,27.13),(14.3,3.4,.39),'deep',.12,r=1.0)
    # Place the complete end stop outside the swept pin-head envelope.
    for i in range(first,len(s.v)):
        s.v[i].y+=sign*(RAIL_END-64.8)
    s.ring((-50,63.79*sign,21.15),2.57,1.56,1.8,'case',axis,.28,32)
    s.ring((-50,63.2*sign,21.15),2.61,1.53,.76,'bronze',axis,.17,32)


def read_trajectory(ob):
    """An independent rack and the bird have different shutter samples.
    Evaluate the actual (linear component) curves at their combined knots,
    without changing the scene time or the animation."""
    anim=ob.animation_data
    curves={(c.data_path,c.array_index):c
            for layer in anim.action.layers for strip in layer.strips
            for bag in strip.channelbags if bag.slot_handle==anim.action_slot.handle
            for c in bag.fcurves}
    loc=[curves['location',i] for i in range(3)]
    quat=[curves['rotation_quaternion',i] for i in range(4)]
    def at(f):
        return V([c.evaluate(f) for c in loc]),Q([c.evaluate(f) for c in quat]).normalized()
    return at,{float(k.co.x) for k in loc[0].keyframe_points}


def tool_seat():
    """Only compensate subframe slip at the tool quick-change coupling.
    At the authored poses the hand and PINCH are already exactly coincident.
    A small telescoping seat accommodates the residual in the wrist socket."""
    seat=link('Clamp_coupling',None,'HAND_R')
    release=B.local(B.SHOT,B.T(B.RELEASE))
    if release<=0:return seat
    hand,hknots=read_trajectory(mount('HAND_R'))
    bird,bknots=read_trajectory(B.anchor('BIRD','COM'))
    duration=min(release,B.N+1)
    knots={f for f in hknots.union(bknots) if 0<=f<=duration}
    # Follow rotation of the skirt between the bird and the wrist's knots.
    raw=sorted(knots)
    for a,b in zip(raw,raw[1:]):
        n=math.ceil((b-a)/.117)
        if n>1:knots.update(B.mix(a,b,i/n) for i in range(1,n))
    if release<=B.N:
        knots.update(release+.025*i for i in range(1,21))
    keys=[]
    for f in sorted(knots):
        h,q=hand(f)
        # Base stores both poses independently. Turn local +Y toward
        # -bird.Y and carry the measured offset along the offered axis.
        if f<=release:
            c,r=bird(f)
            target=c+r@V((0,0,B.PINCH))
            orientation=r@rz(180)
        else:
            # Replace the short chord into withdrawal with the smooth
            # trajectory used by B.free_hand for the first half frame.
            target,orientation=B.pose(TEAL,B.now(f))['HAND_R']
            if f>release+.25:
                ease=B.ramp(B.now(f),B.now(release+.25),B.now(release+.5))
                target=target.lerp(h,ease)
                orientation=orientation.slerp(q,ease)
        keys.append((f,q.inverted()@(target-h),q.inverted()@orientation))
    B.keyposes(seat,keys)
    return seat


def release_pad(pad,coords,sign):
    """As the lip passes, only a fraction of a millimetre of the
    compliant shoe gives. Its freed face regains a slight crown.
    The bonded back and the two slides remain rigid."""
    pad.data['assembly_fitted']=True
    rel=B.local(B.SHOT,B.T(B.RELEASE))
    pad.shape_key_add(name='Held')
    response=pad.shape_key_add(name='Shear relief',from_mix=False)
    crown=pad.shape_key_add(name='Unloaded',from_mix=False)
    for i,(x,y,z) in enumerate(coords):
        w=1.-B.ramp(abs(y),.88,4.25)
        response.data[i].co.y+=sign*.00034*w
        crown.data[i].co.y-=sign*.000155*w*(1-B.ramp(abs(x),3.,11.))
        crown.data[i].co.z-=.00012*w*B.ramp(z,.1,6.)
    keys=pad.data.shape_keys
    keys.name=pad.name+'_compression'
    if rel<=0.:
        crown.value=1.
    elif rel<B.N:
        for df,peak in UNLOAD:
            response.value=peak/.34
            response.keyframe_insert('value',frame=rel+df)
        for df,h in ((.095,0.),(.119,.21),(.146,.72),(.182,1.),(.224,.91),(.32,1.)):
            crown.value=h
            crown.keyframe_insert('value',frame=rel+df)
        keys.animation_data.action.name=pad.name+'_unload'
        B.linear(keys)

def stator(s):
    """Slot through the black motor bezel, showing a fixed field winding.
    The stator stays with the clamp while the threaded spindle turns."""
    s.box((-37.68,0,15.4),(13.4,36,1.27),'case',.41,ry(90),r=1.7)
    s.slot((-36.93,0,15.4),(13.1,35.65),2.5,1.15,'satin',ry(90),3.8,.31,5)
    s.box((-36.91,0,15.47),(7.62,29.35,.3),'shadow',.1,ry(90),r=1.3)
    s.drum((-38.15,0,15.4),2.34,28.9,'cr',XZ,.34,n=34)
    for y,mat,len_,r in [(-13.87,'case',1.65,3.05),(-12.67,'bronze',.84,2.91),
                         (-11.8,'grease',1.27,2.82),(10.5,'case',.94,2.94),
                         (12.09,'cr',2.31,2.97),(13.78,'grease',1.29,2.74)]:
        s.ring((-38.14,y,15.4),r,2.11,len_,mat,XZ,.18,28)
    # Insulated wire bent around the armature. A folded band holds the
    # return wire. Leave an air space clear of the lip at either end.
    paths=[]
    for i in range(WINDINGS*24+1):
        t=i/(WINDINGS*24)
        u=2*pi*WINDINGS*t
        y=-11.16+t*21.45
        r=2.54+.063*sin(u/WINDINGS*5)
        paths.append((-38.1+r*cos(u),y,15.4+r*sin(u)))
    s.tube(paths,.431,'copper',9)
    s.tube([(-36.26,-11.83,16.12),(-35.54,-10.8,17.28),(-35.62,-3.62,17.61),
          (-35.61,5.42,17.53),(-35.6,9.24,17.4),(-36.66,11.43,16.12)],.38,'wire',8)
    for y,m in [(-5.96,'case'),(5.11,'grease')]:
        s.ring((-38.1,y,15.4),3.2,2.82,1.76,m,XZ,.11,n=30)
    # Rolled steel lip and small screws on the mounting flange.
    s.box((-36.13,0,17.9),(1.21,30.9,.98),'case',.24,ry(90),r=.4)
    for g in (-1,1):
        s.bolt((-36.37,16.28*g,15.5),.793,ry(90),'cr')
    s.scrape((-36.35,2.09,10.32),(-36.33,8.7,10.6),.53,ry(90),'case',239,11)
    s.pit((-36.316,2.13,10.4),.81,2.3,'grease',ry(90),504,n=13)
    # Chafing under the rolled flange and two stains from the screw holes.
    fascia=ry(90)
    s.pit((-36.344,-11.49,20.68),1.83,5.64,'oxide',fascia,743,n=23)
    s.pit((-36.313,-10.87,20.33),1.37,3.67,'case',fascia,134,n=17)
    s.scrape((-36.32,-13.84,20.14),(-36.31,-4.3,20.82),.37,fascia,'nick',781)
    s.pit((-36.321,-16.22,13.84),3.04,1.23,'grease',fascia,364)
    s.pit((-36.322,16.1,16.41),3.52,1.91,'oxide',fascia,534)
    s.scrape((-36.32,16.28,17.43),(-36.31,16.32,13.3),.45,fascia,'grease',572)

def grease(s,p,q,scale,seed):
    """Thin deposit below a leaking seal, then the dense and dusty rim.
    The first direction of the mounting plane points away from the leak."""
    rand=random.Random(SEED+seed*479)
    def at(x,y,z):return V(p)+q@V((x*scale,y*scale,z))
    s.pit(at(1.6,-.16,.013),5.99*scale,2.35*scale,'grease',q,seed+17,.096,31)
    s.pit(at(3.74,-.39,.023),4.65*scale,2.7*scale,'grease',q,seed+11,.076,28)
    s.pit(at(5.04,-.13,.034),2.7*scale,1.1*scale,'dust',q,seed+103,.136,23)
    for i in range(GRIT_FLECKS):
        x=rand.uniform(.56,6.95)
        y=rand.uniform(-1.8,1.07)
        r=rand.uniform(.067,.26)*scale
        s.ball(at(x,y,.056),r,'grease' if i%4 else 'dust',n=6,k=4)
    # Two fibres caught at the edge of the deposit.
    for i in range(2):
        y=rand.uniform(-.52,.32)
        s.tube(spline([at(2,y,.05),at(4.25,y+.86,.29),at(4.94,y+.51,.18),
                   at(6.2,y-.38,.28),at(6.63,y-.21,.13)],4),.062*scale,'dust',6)


# Low current return from the two slide sensors. Both cable ends are
# constrained, one on the motor cover and one on the travelling jaw.
def wire_terminal(s,p,g,moving):
    # Screw in grommet with the heat shrink lapped over its ferrule.
    p=V(p)
    s.drum(p,2.18,.67,'seal',b=.11,n=24)
    s.turn(p,[(.19,1.65),(.43,1.92,.45),(1.51,1.92,.76),
              (1.72,1.67,.67)],'satin' if moving else 'bronze',n=6,phase=.36*g)
    s.turn(p,[(1.48,1.36),(1.76,1.49),(2.02,1.49),(2.12,1.35),
              (2.87,1.28),(3.7,1.09),(4.4,1.02),(4.48,.935)],'seal',n=18)
    s.ring(p+Z*2.55,1.45,1.11,.53,'cr',b=.088,n=18)

def return_lead(g,travel,sway):
    # Choose the offset from the hinge line by arc length. The ends enter
    # their strain reliefs vertically. Pull out of the loop as the jaw opens.
    s=Stock()
    a=V((-57.77,g*10.94,30.42))
    b=V((-49.13,g*(8.12+JAW+travel),31.42))
    n=48
    reach=45.23 if g>0 else 45.63
    tilt=rad((-12 if g>0 else -36)+sway*9.)
    def path(r):
        rows=[]
        for j in range(n+1):
            u=j/n
            arch=4*u*(1-u)
            bend=arch**1.54
            p=a.lerp(b,B.smooth(u))
            p.z+=r*arch*cos(tilt)
            p.x-=r*bend*sin(tilt)
            rows.append(p)
        return rows
    lo,hi=0.,30.
    for k in range(16):
        r=(lo+hi)*.5
        rows=path(r)
        if sum((p-q).length for p,q in zip(rows,rows[1:]))<reach:lo=r
        else:hi=r
    # Sample the sleeve at fixed distance along the cable.
    pts=[a]
    d=0.
    for p,q in zip(rows,rows[1:]):
        size=(q-p).length
        while len(pts)<n and d+size>=len(pts)*reach/n:
            pts.append(p.lerp(q,(len(pts)*reach/n-d)/size))
        d+=size
    pts.append(b)
    rad0=.837 if g>0 else .732
    s.tube(pts,rad0,'wire' if g>0 else 'seal',12,datum=X)
    if g>0:
        s.tube(pts[10:20],[.878,1.1,1.22,1.22,1.24,1.28,1.34,1.38,1.38,.88],'seal',12,datum=X)
        s.tube(pts[14:16],1.346,'pilot',12,datum=X)
    else:s.tube(pts[39:43],[.77,.94,.97,.8],'case',10,datum=X)
    return s

def wire_inertia(poses,g):
    # Transverse deflection of a restrained cable from movement of the
    # tool. Integrate a damped mode in seconds, even in the replay.
    prev=vel=None
    x=v=0.
    w=32.8+3.25*g
    for f,p in poses.items():
        h,q=p['HAND_R']
        at=h+q@V((-.063,g*.027,.041))
        t=B.now(f)
        if prev is not None:
            dt=t-last
            speed=(at-prev)/max(dt,1e-6)
            if vel is not None and dt>1e-6:
                a=(speed-vel)*2./(dt+before)
                accel=a.dot(q@V((.75,.0,.66)))
                goal=.85*math.tanh(accel*.042)
                count=max(1,math.ceil(dt*220))
                step=dt/count
                for i in range(count):
                    v+=(w*w*(goal-x)-.74*w*v)*step
                    x+=v*step
            before=dt
            vel=speed
        prev=at
        last=t
        yield f,max(-1.,min(1.,x))

def sensor_leads(m,seat,poses):
    for g in (-1,1):
        tag='A' if g>0 else 'B'
        # Divide the 14 mm stroke into four intervals. Interpolation of
        # adjacent loops keeps each plug coincident with its keyed jaw.
        length=B.JAW_TRAVEL*1000.
        release=B.local(B.SHOT,B.T(B.RELEASE))
        moving=0.<release<B.N
        at=0. if release>0. else length
        base=return_lead(g,at,0.)
        o=base.commit('Clamp_lead'+tag,seat,m)
        o.shape_key_add(name='Dressed')
        def shape(name,d,u):
            k=o.shape_key_add(name=name,from_mix=False)
            coords=return_lead(g,d,u).v
            k.data.foreach_set('co',[x*.001 for p in coords for x in p])
            return k
        if moving:
            for j in range(1,5):
                k=shape('Travel %d'%j,length*j/4,0.)
                for f in release_times():
                    progress=(B.jaws(B.now(f))-B.JAW_CLOSED)/B.JAW_TRAVEL
                    k.value=max(0.,1-abs(j-progress*4))
                    k.keyframe_insert('value',frame=f)
        # Use the deflection of the stretched loop after release. The
        # "Travel 4" shape is its reference so there is no added travel.
        lean=shape('Settle',at,1.)
        lean.slider_min=-1.
        if moving:
            stretched=shape('Settle open',length,1.)
            stretched.relative_key=o.data.shape_keys.key_blocks['Travel 4']
            stretched.slider_min=-1.
        for f,value in wire_inertia(poses,g):
            if moving:
                progress=B.sat((B.jaws(B.now(f))-B.JAW_CLOSED)/B.JAW_TRAVEL)
                stretched.value=value*progress
                stretched.keyframe_insert('value',frame=f)
                value*=1.-progress
            lean.value=value
            lean.keyframe_insert('value',frame=f)
        keys=o.data.shape_keys
        keys.name=o.name+'_slack'
        keys.animation_data.action.name=o.name+'_return'
        B.linear(keys)


def crush_plate(s):
    """Recessed steel plate. The two chevrons indicate the closing
    direction. The service key has scraped through one at a slant."""
    s.slot((-49.7,0,26.43),(11.35,26.7),1.12,.53,'deep',r=2.6,b=.17,n=4)
    s.box((-49.7,0,26.46),(8.9,24.2,.28),'shadow',.11,r=1.4,n=5)
    s.box((-49.7,0,26.73),(7.6,23.7,.5),'cr',.18,r=1.25)
    s.box((-49.7,0,26.992),(6.54,22.87,.146),'case',.055,r=1.13)
    for sign in (-1,1):
        p=(-49.7,sign*9.46,27.044)
        s.turn(p,[(-.07,1.19),(.087,1.21,.21),(.186,.93,.62),
                 (.265,.62,.77),(.264,.35,.45),(.123,.24,.1,'shadow')],
                 'bronze' if sign==-1 else 'cr',n=18)
        s.plate((-49.7,4.86*sign,27.089),[(-2.47,1.55),(-.15,-1.25),(2.45,1.55),
                 (2.45,-.15),(-.12,-2.63),(-2.47,-.15)],.085,
                 'nick' if sign==-1 else 'satin',.027,rz(90-90*sign))
    s.scrape((-48.8,-8,27.145),(-52.58,9,27.145),.68,I,'case',126)
    s.scrape((-49.,-8.2,27.147),(-49.96,-3.4,27.147),.24,I,'nick',142)
    s.pit((-49.3,5.02,27.15),1.85,2.1,'case',I,53)
    s.pit((-52.5,-9.7,27.074),1.28,2.3,'oxide',I,91)
    s.pit((-46.44,2.71,27.08),1.74,5.42,'satin',I,191)
    s.pit((-46.79,1.34,27.117),1.1,2.64,'oxide',I,814)

def travel_rail(s):
    """The running fit of the front rod is polished between the seals.
    Darker shoulders lie outside the bearing stroke. The last 0.04 mm
    of polish clears the moving bronze wiper at either extreme."""
    x=GUIDE_X[1]
    s.drum((x,0,16),3.34,RAIL_END*2+5.1,'cr',XZ,.33,n=40)
    for g in (-1,1):
        q=rx(-g*90)
        # Two dry rings left by a previous end position.
        profile=[(31.37,3.32),(31.63,3.38),(32.14,3.39,.0,'grease'),
                 (32.47,3.381,.21,'satin'),(49.,3.384,.4),
                 (50.19,3.387,.34,'cr'),(56.6,3.386,.37),
                 (57.03,3.38,.13,'cr'),(58.98,3.386,.38),
                 (59.94,3.39,.17,'satin'),(60.08,3.381,.11,'case'),
                 (60.38,3.37,0,'grease'),(60.57,3.32,0,'grease')]
        s.turn((x,0,16),profile,'bright',q,n=40)
        s.ring((x,62.59*g,16),3.51,3.23,.9,'grease',XZ,.07,36)
        s.ring((x,61.09*g,16),3.42,3.29,.28 if g>0 else .44,'case',XZ,.045,40)

def clamp_body(m,seat):
    """Rigid shank and two guide rails. Local +X is the insertion axis."""
    s=Stock()
    s.ball((-PALM,0,0),WRIST_RADII['R'],'cr',48,28)
    s.commit('Clamp_ball','HAND_R',m)
    s=Stock()
    # A necked spigot joins the moving side of the spherical coupling.
    # The rear face of the motor is relieved for tilt in both directions.
    s.turn((-PALM,0,0),[(13.3,7.5),(14.91,10.9,.73),(16.11,10.9,.79),
           (17.7,10.28,.35),(21,10.28),(23.,10.)],'case',ry(90),44)
    s.ring((-PALM+16.43,0,0),11.64,9.92,1.3,'bronze',ry(90),.3,44)
    s.shell((-47,0,0),[(-10,15,19.4,4,.65),(-8,17.78,21,5,1.),
           (-1,17,22.6,5,.2),(5,17.6,25,4,.66),(8.47,18.91,32,4,.53)],'case')
    s.shell((-49.7,0,0),[(6.,17.3,41.3,3.2,.6,2.07,0),
            (7.27,20.73,44,3.9,1.,1.47,0),(12,23.7,44,3.9,.52),
            (22.32,23.7,44,3.9,.82),(23.55,21.4,41.5,2.7,.63)],'deep',n=5)
    stator(s)
    # Thin oil-dark seal under the chipped lid
    s.box((-49.7,0,23.4),(23.1,45,1.51),'seal',.31,r=2.8)
    s.box((-49.7,0,24.58),(22.22,44,1.6),'satin',.4,r=2.5)
    s.box((-49.7,0,25.78),(21.3,43.1,1.22),'enamel',.43,r=2.3)
    for sign in (-1,1):
        for x in (-56.5,-43.7):
            if sign==1 and x==-43.7:
                service_screw(s,(x,17.7,26.38),I,1.84,-42,'satin')
                s.pit((x+1.78,17.14,26.41),3.31,5.56,'oxide',I,51)
                s.scrape((x+1.88,17.44,26.44),(x+3.71,16.18,26.44),.71,I,'nick',61)
            else:s.bolt((x,17.7*sign,26.32),1.69,seated=True)
        for i,x in enumerate(GUIDE_X):
            s.ring((x,sign*22.27,16),4.58,3.28,1.,'cr',XZ,.26,32)
        wire_terminal(s,(-57.77,10.94*sign,26.36),sign,False)
        rail_stop(s,sign)
        s.ring((-50,22.63*sign,21.15),2.46,1.62,1.82,'case',XZ,.3,32)
        s.ring((-50,23.26*sign,21.15),2.6,1.53,.88,'bronze',XZ,.18,32)
    crush_plate(s)
    s.drum((GUIDE_X[0],0,16),3.35,RAIL_END*2+5.1,'cr',XZ,.33,n=38)
    travel_rail(s)
    s.commit('Clamp_carriage',seat,m)

def shuttle_pad(s,sign):
    """Moulded nitrile shoe on a harder bonded heel.

    The flattened feather tips in BIRD have their crown 2 mm off the
    shaft centre line. The two tools face opposite ways. At the pinch,
    follow that crown with a few microns' relief between the high spots.
    Two traction grooves cross the bite. The cut in A is a nick in its
    exposed end, leaving the working lands intact.
    """
    start=len(s.f)
    z_top=HEIGHT+.94
    # Height and recession of the three lands, with radiused leading edge.
    front=[(-.395,.49),(-.361,.284),(-.282,.146),(-.15,.049),(-.02,.003),
           (0.,0.),(.4,0.),(.82,0.),(1.18,0.),(1.32,.037),
           (1.43,.265),(1.54,.38),(1.66,.36),(1.77,.101),(1.9,0.),
           (2.15,0.),(2.56,0.),(2.94,0.),(3.2,0.),(3.38,.04),
           (3.49,.29),(3.6,.336),(3.75,.248),(3.86,.045),(3.94,0.),
           (4.16,0.),(4.61,0.),(4.92,0.),(5.17,0.),(5.36,.057),
           (5.64,.25),(5.85,.48),(6.03,.62),(6.21,.71),(6.38,.78),
           (6.49,.91),(z_top,1.13)]
    grain=random.Random(SEED+sign*1103)
    # A pair of old pressure lines near the end of the shoe. This edge
    # stands proud between the marks where the quills press on the lip.
    def burnish(x,z):
        p=x*sign
        return math.exp(-((p+4.06+.045*z)/1.04)**2)+.82*math.exp(-((p-7.59-.082*z)/.84)**2)
    prev=None
    for k,(z,relief) in enumerate(front):
        # Round the return to the holder above the last barb. The
        # unsupported nose of the loaded shoe bulges slightly outwards.
        t=B.sat((z+.395)/(z_top+.395))
        squash=sin(pi*t)
        roll=.45*B.ramp(-z,.01,.4)+.66*B.ramp(z,5.69,z_top)
        toe=(12.24 if sign==1 else 10.84)+.44*squash-roll
        tail=-8.82-.16*squash+roll
        heel=4.89-.66*roll
        r=.67
        knots=[]
        def land(x):
            # Same flattened conical skirt as the held BIRD, in tool axes.
            d=(x-sign*2)**2+z*z
            lip=B.ramp(z,5.26,6.54)
            wear=lip*(.47*burnish(x,z)+.19*math.exp(-((x-1.13)/2.25)**2))
            return -.1025*(1-math.exp(-max(0.,d-.075)/35.))+relief+wear
        def point(x,y,material='pad'):
            knots.append((V((x,y*sign,z)),material))
        def arc(x,y,a,b):
            for j in range(1,6):
                ang=a+(b-a)*j/5
                point(x+r*cos(ang),y+r*sin(ang),'pad' if y<2.5 else 'seal')
        lands={B.mix(tail+r,toe-r,i/46) for i in range(47)}
        lands.update((0,sign*2.,sign*1.78,sign*2.22))
        for x in sorted(lands):
            point(x,land(x),'seal' if 1.43<=z<=1.77 or 3.49<=z<=3.75 else 'pad')
        nose=land(toe-r)+r
        end=heel-r
        arc(toe-r,nose,-pi*.5,0)
        # The slit has a recessed root and one lip curled a little proud.
        # Keep the heel continuous where the shoe is bonded to its tray.
        for u in (-.782,-.52,-.32,-.19,-.083,0.,.087,.21,.315,.52,1.):
            middle=.125+.726*t
            v=middle+u*(middle if u<0 else 1-middle)
            h=sin(pi*t)**.41 if sign==1 else 0.
            inset=1.53*math.exp(-(u/.182)**2)-.266*math.exp(-((u-.21)/.12)**2)
            finish='shadow' if sign==1 and -.19<=u<=.087 else 'pad'
            if sign==1 and u==.21:finish='pilot'
            point(toe-h*inset-.018*v+grain.uniform(-.034,.034),B.mix(nose,end,v),finish)
        arc(toe-r,end,0,.5*pi)
        point(tail+r,heel,'seal')
        arc(tail+r,end,.5*pi,pi)
        y=land(tail+r)+r
        point(tail,y)
        # The first knot closes the last quarter circle.
        for j in range(1,5):
            a=pi+j*.1*pi
            point(tail+r+r*cos(a),y+r*sin(a))
        ids=s.loop(x[0] for x in knots)
        for vertex in ids:
            x,y,_=s.v[vertex]
            y*=sign
            if y<1.6:
                w=.28*B.ramp(z,4.2,6.)+.65*burnish(x,z)+.28*B.ramp(-z,-1.,0.)
            else:
                # A worn smooth patch along the leading lip of the cut.
                w=.14+.71*B.ramp(x,9.,12.)*(.46+.54*squash)
            s.e[vertex]=B.sat(w+grain.uniform(-.1,.1))
        if k==0:
            s.face(ids[::-1],'pad')
        else:
            for j,(_,material) in enumerate(knots):
                if material=='pad' and k==32 and j>50:material='dust'
                s.face((prev[j-1],prev[j],ids[j],ids[j-1]),material)
        prev=ids
    s.face(prev,'pad')
    if sign<0:
        s.f[start:]=[tuple(reversed(f)) for f in s.f[start:]]


def polished_flats(s,g):
    """The stoned flat has a narrow radius on the outside and a broad
    broken chamfer. Two small strikes bell out the softer edge."""
    rng=random.Random(SEED+g)
    def shelf(x):return min(23.,max(11.,-x*(8/17)+5.588235,-x*4/11+7.72727))
    # Dings have a smooth floor. Their raised edges are the last part of
    # the runner to polish when the pair is dressed on the stone.
    knocks=((-25.73,.94,1.2),(-8.7,1.02,.68),(-4.,1.33,1.47),(-2.17,.35,.53)) if g>0 else (
             (-31.6,1.18,1.22),(-17.98,1.07,1.07),(-16.5,.45,.66),(.68,1.56,1.66))
    def rim(x):
        return sum(a*math.exp(-((x-c)/w)**2) for c,w,a in knocks)
    # Two dressing passes from opposite ends overlap on this edge.
    hollows=((-29.,3.,.36),(-21.,2.,.63),(-16.,2.1,.29)) if g>0 else (
             (-31.4,2.4,.61),(-25.51,2.17,.31),(-19.2,3.,.58),(-12.8,2.,.4))
    def ht(x,y):
        # Fixed, faceted section across the land.
        t=abs(y)
        profile=.566-.039*t-.195*max(0.,t-1.09)-.25*max(0.,t-2.1)
        edge=max(0.,(t-1.27)/1.9)
        roll=rim(x)*(.46*edge+.142*B.ramp(t,1.05,1.82))
        dish=sum(h*math.exp(-((x-u)/d)**2) for u,d,h in hollows)*B.ramp(-y,.47,2.52)
        return shelf(x)+max(-.41,profile-roll-dish)
    def pos(x,y,delta=.0):
        return (x,g*8.92+y,max(shelf(x),ht(x,y))+delta)
    xpos=sorted(set([-38.,-37.7,-37.,-20.,-9.,3.42]+[-37.5+.32*i for i in range(128)]))
    # Sharpen only the worn upper facet. Leave a thin dark margin to
    # separate the plated cheek from the blackened arm beneath it.
    for i,x in enumerate(xpos):
        damage=rim(x)
        w=3.15+rng.uniform(-.028,.027)
        run=B.ramp(x,-37.81,-37.3)*(1-B.ramp(x,2.78,3.53))
        ys=[-w,-2.56,-2.28,-2.08,-1.09,-.94,0,.94,1.09,2.08,2.28,2.56,w]
        pts=[]
        for j,y in enumerate(ys[::-1]):
            f=abs(y)/w
            y*=1.-.167*f*f*damage
            z=(ht(x,y)-shelf(x))*run
            z+=rng.uniform(-.016,.016)*f+.025*math.exp(-((damage-.42)/.18)**2)
            pts.append(V((x,g*8.92+y,shelf(x)+z-.34*(1-run))))
        pts+=[V((x,g*8.92+y,shelf(x)-.66)) for y in (-w+.64,w-.64)]
        polish=.19+.72*(B.ramp(x,-34,-18) if g>0 else 1.-B.ramp(x,-19.,-11.8))
        row=s.loop(pts,polish)
        if i==0:s.face(row[::-1],'case')
        else:
            for j in range(len(row)):
                m='case' if j in (0,1,12,13,14) else 'lapped'
                if j in (3,10):m='cr' if damage<.41 else 'case'
                slip=x+(.34 if g<0 else -1.4)
                if (1<=j<=5 or 8<=j<=12) and (abs(slip+25.-g*4)<1.8 or abs(slip+27.9-g*4)<.31):
                    m='case' if rng.random()>.28 else 'oxide'
                if j in (2,11) and m=='lapped':m='satin'
                if damage>.57 and j in (3,4,9,10):
                    m='oxide' if rng.random()>.32 else 'case'
                if damage>1.2 and j in (5,8):
                    m='satin' if rng.random()>.48 else 'oxide'
                s.face((prev[j-1],prev[j],row[j],row[j-1]),m)
        prev=row
    s.face(row,'satin')
    # A few scores crossing the grain at the two exposed ends. Sample
    # their entire length on the changing plane.
    def score(a,b,w,material):
        for j in range(21):
            u=j/20
            x=a[0]+(b[0]-a[0])*u
            y=a[1]+(b[1]-a[1])*u+rng.uniform(-.055,.055)
            d=w*max(.025,sin(pi*u)**.4)*rng.uniform(.67,1.08)
            edge=[V(pos(x,y+m*d,v)) for m,v in ((-.42,-.066),(-.23,.044),(.36,.027),(.51,-.042))]
            row=s.loop(edge,.71)
            if j:
                for l in range(3):
                    s.face((pr[l],row[l],row[l+1],pr[l+1]),material if l!=0 else 'satin')
            pr=row
    strokes=((-36.09,-25.41,-1.38,-1.23,.39),(-36.33,-22.01,-.92,-.74,.24),
             (-33.52,-30.11,1.12,1.49,.23),(-27.11,-23.75,-.4,1.85,.64),
             (-6.,2.,-1.63,1.08,.39),(-18.,-14.,.22,1.62,.22)) if g>0 else (
             (-36.11,-32.3,1.77,.01,.36),(-29.4,-20.33,1.29,.37,.35),
             (-26.3,-21.57,.73,.18,.23),(-31.8,-23.27,-2.11,-1.78,.14),
             (-34.5,-20.8,-.81,-1.05,.17),(-19.13,-14.12,2.48,-2.38,1.14),
             (-17.24,-13.55,1.88,-.61,.29),(-7.91,-4.33,-1.34,1.19,.52))
    for j,(x0,x1,a,b,w) in enumerate(strokes):
        score((x0,a),(x1,b),w,('case','bright','satin','oxide')[j%4])

def shuttle_drive(s):
    """Concentric, opposed multi-start screw. Both nuts are in the jaw
    sliders, each shaft seats in two plain bearings."""
    for side in (-1,1):
        s.drum((0.,side*43.4,0.),1.45,41.16,'cr',XZ,.12,32)
        for start in range(2):
            pts=[]
            for i in range(144):
                dist=24.15+37.76*i/143
                a=2*pi*(dist/LEAD_MM+start/2)
                pts.append((1.62*cos(a),side*dist,1.62*sin(a)))
            s.tube(pts,.315,'bronze' if start==0 else 'bright',8)

def screw_drive(m,seat):
    s=Stock()
    shuttle_drive(s)
    screw=s.commit('Clamp_drive',seat,m,(-50,0,21.15))
    for f in release_times():
        screw.rotation_euler.y=2*pi*(B.jaws(B.now(f))-B.JAW_CLOSED)*1000/LEAD_MM
        screw.keyframe_insert('rotation_euler',index=1,frame=f)
    B.linear(screw)

def release_times():
    """Jaw travel resolves the 29 ms release with handles at both cuts."""
    rel=B.local(B.SHOT,B.T(B.RELEASE))
    if -.99<rel<B.N+1:
        return sorted({0.,B.N+1.}.union(rel+i*.025 for i in range(29)))
    return (0.,B.N+1.)

def crosshead(s,g):
    y=8.45*g
    # Split boring. Each bushing has a continuous clear path from stop to stop.
    for x in GUIDE_X:
        s.ring((x,y,16),5.31,3.46,12.25,'satin',XZ,.51,36)
        for face in (-1,1):
            s.ring((x,y+face*6.23,16),4.8,3.48,1.07,'case',XZ,.21,32)
            s.ring((x,y+face*6.87,16),4.12,3.43,.63,'bronze',XZ,.14,32)
    s.ring((-50,y,21.15),2.87,1.99,12.45,'bronze',XZ,.25,24)
    # Structural straps, lock nuts and phenolic guard
    s.box((-50,y,10.09),(21.2,12.18,3.96),'case',.65,r=1.4)
    s.box((-50,y,23.99),(22.72,12.28,1.49),'satin',.47,r=1.1)
    for x in (-57.41,-42.59):
        s.box((x,y,22.12),(5.1,12.05,4.78),'satin',.72,r=1.2)
    s.box((-50,y,24.94),(22.8,13.2,1.8),'case',.35,r=1.8)
    s.box((-50,y,26.33),(21.3,11.8,1.9),'enamel',.48,r=1.63)
    s.bolt((-54.5,y,27.19),2,seated=True)
    wire_terminal(s,(-49.13,8.12*g,27.28),g,True)
    for j,x in enumerate((-46,-44,-42)):
        s.box((x,y,27.31),(1,5.4,.21),'deep' if j else 'ivory',.085,rz(-14),r=.26,n=2)
    s.scrape((-58.7,y+2.45,27.33),(-47,y+1.95,27.33),.53,I,'nick',13+g)
    s.pit((-42.,y+.61,27.45),1.9,1.49,'enamel',I,68+g)
    s.pit((-45.,y+.4,27.38),2.8,1.78,'satin',I,51+g)

def service_screw(s,p,axis,r,ang,m='satin'):
    """Low domed slotted screw, in a steel washer with a folded lip."""
    q=axis@rz(ang)
    p=V(p)
    s.turn(p,[(-.18*r,1.38*r),(.074*r,1.39*r,.61),(.186*r,1.27*r,.81),
            (.186*r,1.13*r,.52),(.1*r,1.04*r,.17,'grease'),
            (.093*r,.82*r,.14,'shadow')],'case',q,26)
    s.drum(p+q@V((0,0,r*.145)),r,.2*r,'case',q,r*.035,28)
    # The screwdriver slot is cut all the way out to the rolled edge.
    for flip in (0,180):
        layers=[]
        for h,width,slot,e in ((.21,.99,.124,.34),(.39,.99,.122,.54),
                    (.483,.929,.135,.91),(.52,.86,.189,.78),(.558,.68,.19,.34)):
            a=math.asin(slot/width)
            pts=[(r*width*cos(a+(pi-2*a)*i/14),r*width*sin(a+(pi-2*a)*i/14)) for i in range(15)]
            layers.append((r*h,pts,e))
        s.loft(p,layers,m,q@rz(flip))

def jaw_cassette(s,g):
    """Crimp of the spring steel tray, its dark liner and the witness
    left by a screwdriver on the tab used for changing a shoe."""
    inside=rx(90*g)
    x=10.42 if g>0 else 9.68
    s.box((.82,4.98*g,3.12),(x*2-1.34,8.36,.86),'cr',.23,XZ,r=1.58,n=5)
    s.box((1.1,4.48*g,3.06),(x*2-2.03,7.84,.41),'seal',.136,XZ,r=1.41,n=5)
    s.box((.24,4.06*g,6.83),(17.36,1.69,.67),'satin',.19,r=.55,n=4)
    s.box((x-.75,5.12*g,3.05),(1.68,1.32,7.37),'satin',.31,r=.55,n=4)
    s.box((x-.29,5.71*g,3.05),(.83,.74,4.34),'case',.2,r=.43,n=4)
    s.scrape((x+.105,4.72*g,4.9),(x+.105,5.42*g,3.91),.27,ry(90),'nick',101+g,8)
    # Inside of the cheek. A pull strip between two pressed dimples is
    # captured by the rear pin. Its grease stays inside the guide.
    spine=ry(21.94)
    q=spine@inside
    c=V((-21.96,4.29*g,7.09))
    def at(x,y,z):return c+q@V((x,y,z))
    s.box(at(0,0,.028),(23.2,4.57,.32),'shadow',.103,q,r=2.14,n=6)
    s.slot(at(0,0,.132),(24.45,5.59),.63,.61,'case',q,2.77,.19,6)
    s.box(at(-.86,.05,.204),(16.2,2.12,.35),'satin',.118,q,r=1.,n=6)
    s.scrape(at(-6.04,.56,.391),at(4.7,.18,.392),.31,q,'case',116+g)
    for j,x1 in enumerate((-9.61,9.61)):
        s.drum(at(x1,0,.29),1.41,.55,'bronze' if j else 'cr',q,.125,22)
        s.drum(at(x1,0,.58),.77,.15,'case',q,.052,16)
    if g<0:
        s.pit((-27.4,-4.28,13.1),5.71,1.2,'oxide',spine@inside,65)
        for j in range(3):
            p=V((-14.78-j*.72,-4.27,8.07-j*.21))
            s.scrape(p,p+V((-2.23-j*.41,0,-1.2)),.28 if j else .54,inside,'case' if j else 'nick',j+76,8)


def jaw_tool(sign):
    s=Stock()
    polished_flats(s,sign)
    # Flat-ground side faces, reliefs ahead of the pin, retained shoe.
    s.plate((0,8.92*sign,0),[(-40.68,20.86),(-40.68,23),(-37,23),(-20,15),
        (-9,11),(4.3,11),(7.4,8.35),(7.4,-2.3),(4,-5),(-10,-5),
        (-20,-2.3),(-38,4.7),(-40.44,7.89),(-40.44,18.24)],8.5,'case',.73,XZ)
    s.plate((0,4.88*sign,0),[(-39,19),(-34,18),(-19,11),(-9,8.1),
        (6.6,8.1),(7.2,6.8),(7.2,-1.6),(5.2,-3.6),(-9,-3.6),(-18,-.5),
        (-37,6.2),(-40,10)],1.18,'satin',.32,XZ)
    # Short tongue sitting in a narrow guide on the back of the saddle
    s.box((.2,sign*4.8,2.76),(15.5,7.6,1.05),'seal',.26,XZ,r=1.1)
    s.plate((0,14.39*sign,0),[(-40.31,21),(-36,21),(-19,12),(-8,10.5),(4.7,10.5),
          (6,7.8),(6,-1.8),(3.5,-3.8),(-9,-3.8),(-16,-1),(-37,6.9),(-40.38,8)],
          2.7,'ivory',.54,XZ)
    # Recess around the pull link, open down to the pin
    axis=rx(-90*sign)
    recess=ry(22)@XZ
    s.box((-21.45,15.78*sign,7.8),(20.8,5.6,.31),'shadow',.115,recess,r=1.8)
    s.slot((-21.45,16.19*sign,7.8),(22.7,7.3),1.35,1.17,'deep',recess,2.9,.26,5)
    s.tube([(-30,16.1*sign,11.2),(-20,16.1*sign,7.15),(-12.4,16.*sign,4.05)],.82,'bright',12)
    s.tube([(-30,16.1*sign,11.2),(-26,16.1*sign,9.58)],1.47,'bronze',12)
    s.plate((0,16.1*sign,0),[(-40.51,10),(-37,9.5),(-31.4,8.3),(-28.5,14.25),
          (-37,18.9),(-40.51,18.9)],1.1,'deep',.31,XZ)
    # Pivot shadow / oil fan
    if sign==1:
        grease(s,(-6.46,15.75,.96),axis@rz(169),.94,27)
        s.scrape((-8.4,15.79,-.4),(-13.65,15.77,-.92),.32,axis,'grease',239,12)
        s.scrape((-3,15.77,8.6),(-5.7,15.77,8.05),.45,axis,'oxide',15,9)
        s.scrape((1.2,15.77,-2.5),(5.45,15.77,6.3),.28,axis,'case',18,12)
    # Each through pin is shouldered into the opposite cheek.
    for i,(x,z) in enumerate(JAW_PINS):
        outer=16.6 if i==0 else 15.7
        s.drum((x,sign*outer,z),4.4,1.34,'case',axis,.28,36)
        s.ring((x,sign*(outer+.51),z),4.26,3.17,.85,
               'satin' if i else 'bronze',axis,.18,36)
        s.bolt((x,sign*(outer+.56),z),2.86,axis,'bright' if i else 'cr',seated=True)
        s.drum((x,sign*3.96,z),3.65,.98,'cr',axis,.19,28)
        s.ring((x,sign*3.46,z),3.22,1.99,.28,'bright',axis,.075,28)
        s.drum((x,sign*3.34,z),1.89,.36,'case',axis,.09,24)
    jaw_cassette(s,sign)
    # Replaceable teal nose with two small retaining screws
    nose=ry(90)
    s.box((7.37,sign*10.2,3),(11.7,8.7,.94),'seal',.29,nose,r=1.55,n=4)
    s.slot((7.84,sign*10.2,3),(11.22,8.04),.68,1.19,'cr',nose,1.57,.21,5)
    s.box((7.98,sign*10.2,3),(10.18,6.9,1.28),'mint',.34,nose,r=1.26,n=5)
    for z in (-.17,6.12):
        if (sign<0)==(z>0):
            service_screw(s,(8.63,sign*10.2,z),nose,1.44 if sign>0 else 1.49,
                         39 if sign>0 else -35,'bright' if sign<0 else 'bronze')
        else:
            s.ring((8.63,sign*10.2,z),1.93,1.22,.37,'satin',nose,.098,n=28)
            s.bolt((8.68,sign*10.2,z),1.26,nose,'cr')
    # Paint loss on the lip where the tool slips off the screw.
    if sign<0:
        s.pit((8.652,-12.78,-.36),2.26,.87,'oxide',nose,89,n=21)
        s.scrape((8.671,-13.12,-.94),(8.672,-11.21,.19),.62,nose,'nick',185)
        s.scrape((8.693,-12.65,6.94),(8.684,-10.21,3.33),.41,nose,'oxide',205)
        s.pit((8.669,-9.4,7.6),.62,2.41,'case',nose,251,n=21)
    s.pit((8.645,sign*11.91,3.1),1.7,.8,'nick',nose,37+sign)
    if sign>0:
        s.scrape((8.65,7.62,1.47),(8.65,10.8,3.55),.37,nose,'case',532)
        s.pit((8.66,8.3,1.94),1.28,1.39,'oxide',nose,308,bulge=.083,n=17)
    else:
        s.pit((8.68,-8.72,4.31),2.21,.93,'satin',nose,80,n=18)
    crosshead(s,sign)
    return s

def jaw_slide(m,sign,seat):
    """One travel key per jaw. Independent pad mesh for contact inspection."""
    tag='A' if sign==1 else 'B'
    slide=jaw_tool(sign).commit('Clamp_jaw'+tag,seat,m)
    pad=Stock()
    shuttle_pad(pad,sign)
    pad_o=pad.commit('Clamp_pad'+tag,slide,m)
    release_pad(pad_o,pad.v,sign)
    for f in release_times():
        slide.location.y=sign*B.jaws(B.now(f))
        slide.keyframe_insert('location',index=1,frame=f)
    B.linear(slide)
    return pad_o


# Shoulder through elbow

def shoulder(m,side,sign):
    """Fixed inboard seat and angular contact ring around a 104 mm ball.
    The axes rotate about the ball centre, not the drive housing below it."""
    x,y,z=B.SHOULDER[TEAL]
    pos=V((x,y*sign,z))*1000
    ax=rx(-90*sign)
    s=Stock()
    s.turn(pos,[(-60,60),(-55,61,.75),(-51.2,61,.85),
                (-50.5,60.2,.7),(-50,43,.42),(-47,42.9,.81),
                (-45,41,.82),(-45,26.5),(-53,26.5)],'case',ax,56,True)
    s.ring(pos+ax@V((0,0,-50.55)),60.9,46.9,2.25,'deep',ax,.57,56)
    s.ring(pos+ax@V((0,0,-49.2)),45.3,41,3.7,'satin',ax,.6,56)
    s.ring(pos+ax@V((0,0,-46.1)),34.1,23.9,4.2,'grease',ax,.7,48)
    for j in range(8):
        pt=pos+ax@arc(45*j+22.5,53.25,-49.6)
        s.bolt(pt,3.36,ax,'satin')
    s.commit('ShoulderSeat_'+side,'CHEST',m)
    s=Stock()
    s.ball(O,52,'cr',64,40)
    # Offset socket picks up the curved upper beam. On the right it must
    # pass around the chest when the shuttle crosses in front of the body.
    dx,dy=(-.39,-.6) if side=='R' else (-.2,.16)
    axis=V((dx,dy,-sqrt(1-dx*dx-dy*dy)))
    q=Z.rotation_difference(axis)
    s.turn(O,[(23,46.1),(23,48,.42),(25,50,.91),(32,49,.88),
              (38,45,.3),(53,37.8,.31),(57,37.8,.75),(62,33.4,.5),
              (62,20),(45,24.6),(40,32.99),(35,38.52),(29,43.12)],'case',q,56,True)
    s.ring(q@V((0,0,29)),50.6,47.6,6.4,'satin',q,.91,56)
    s.ring(q@V((0,0,24.6)),48.8,46.2,3.,'grease',q,.39,56)
    s.ring(q@V((0,0,53.8)),39.27,35.44,4.6,'bright',q,.63,48)
    s.ring(q@V((0,0,58.3)),38.8,34.4,5,'deep',q,.72,48)
    # Slot covers leave the copper winding visible in paired shadowed reveals.
    for j in range(8):
        a=45*j+11.25
        v=q@rz(a)
        # local outward normal should flare towards positive Z of socket
        tangent=v@ry(64)
        pt=v@V((42.45,0,43.46))
        s.box(pt,(15.6,11.7,1.63),'shadow',.6,tangent,r=2)
        for k in (-1,1):
            s.box(pt+tangent@V((1,1.55*k,.76)),(9.2,1.79,1.68),
                    'bronze' if j in (1,2,5) else 'case',.43,tangent,r=.61,n=2)
        s.slot(pt,(15.94,13.1),2.34,3.8,'deep',tangent,r=4.45,b=.62)
        if j%2==0:
            a0=a+22.5
            zq=q@rz(a0)
            s.bolt(zq@V((44.4,0,39.2)),3.31,zq@ry(64),'satin')
    s.commit('Shoulder_'+side,'UPPER_'+side,m)

# Centre line of each dog-leg. Both termini stay on the shared shaft. The
# clearances differ because the service arm must pass across the sternum.
DOG_LEG={
 'R':[(0,0,0),(36,-20,-30),(64,-29,-41),(94,-34,-51),
      (120,-36,-55),(132,-34,-53),(155,-25,-41),(183,-13,-20),
      (206,-6,-8),(226,-3,-2),(250,0,0),(300,0,0)],
 'L':[(0,0,0),(60,-12,10),(99,-15,12),(124,-14,12),
      (160,-13,9),(187,-8,5),(210,-5,3),(227,-3,1),(251,0,0),(300,0,0)]}

def upper_spine(s,centre,side):
    """Cover on the rear of the upper beam, machined in stations. A
    slit under each punched louvre runs through to the dark heat sink."""
    def hx(d):
        for (d0,w0),(d1,w1) in zip(UPPER_SPAN,UPPER_SPAN[1:]):
            if d<=d1:return B.mix(w0,w1,(d-d0)/(d1-d0))
        return 30.
    def skin(table,mat):
        profile=[]
        for d,top,width,r,e in reversed(table):
            p=centre(d)
            profile.append((p.z,top+1.09,width,r,e,p.x-hx(d)-top*.5+.545,p.y))
        s.shell(O,profile,mat,n=3)
    skin([(110,1.11,26,.86,.42),(114,2.17,35,1.26,.9),(123,2.26,37,1.26,.4),
          (132,2.26,37,1.26,.29),(155,2.26,35,1.26,.3),(183,2.26,32,1.26,.31),
          (191,2.17,30,1.26,.92),(195,1.36,22.8,.75,.56)],'seal')
    skin([(112,1.22,24,.72,.61),(113,3.7,25,1.28,.92),(117,4.2,32,1.72,.43),
          (123,4.2,33,1.71,.28),(132,4.2,33,1.71,.17),(155,4.2,31.56,1.71,.14),
          (183,4.2,29.57,1.69,.22),(188,4.2,28,1.5,.55),(192,3.7,20,1.69,.89),
          (193,1.21,19.4,.79,.63)],'deep')
    # Draw the small fittings on a tangent sheet. Roll it over the
    # actual changes of section, including the offset on the service side.
    first=len(s.v)
    for ix,(d,off) in enumerate(((123.,8.6),(182.,-7.6))):
        s.bolt((d,off,4.07),2.73,I,'satin' if ix==0 else 'cr')
    for i,d in enumerate(LOUVRES):
        w=19.7-.42*i
        p=V((d,.04*i,4.2))
        q=rz(-6)
        s.box(p,(6.14,w+.27,.68),'shadow',.23,q,r=1.31)
        # Diagonal arris with dark bronze showing between the blades
        for y in (-6,-3,0,3,6):
            s.box(p+q@V((.3,y,.32)),(4.52,.84,.45),
                    'case' if i>1 or y>0 else 'bronze',.15,q,r=.23,n=2)
        u=q@ry(-19.)
        s.box(p+q@V((-1.56,0,.97)),(3.33,w,1.86),'deep',.54,u,r=1.31)
        s.box(p+q@V((.06,0,1.45)),(.6,w-.73,1.57),
               'cr' if i%2==0 else 'case',.21,u,r=.44)
    # Raised stop around a test port in the short shoulder-end apron
    s.box((123,-4.7,4.22),(6.8,10.33,.56),'case',.17,r=1.36)
    s.slot((123,-4.7,4.41),(7.6,11.7),1.4,1.6,'satin',I,2.53,.28)
    for y in (-2.19,-6.7):s.drum((123,y,4.56),1.1,.7,'bronze',b=.24,n=14)
    if side=='L':
        s.pit((181,6.1,4.23),9.6,8.6,'nick',I,161,.14,18)
        s.pit((179.66,7.2,4.31),6.29,4.18,'oxide',I,116,.14,15)
        s.scrape((176.31,2.94,4.27),(186.52,6.27,4.32),.64,I,'satin',68)
    for i in range(first,len(s.v)):
        d,y,h=s.v[i]
        s.v[i]=centre(d)+V((-hx(d)-h,-y,0))


def upper_arm(m,side):
    s=Stock()
    rt=side=='R'
    def center(d):
        rows=DOG_LEG[side]
        for (a,x,y),(b,X1,Y1) in zip(rows,rows[1:]):
            if d<=b:
                t=(d-a)/(b-a)
                return V((B.mix(x,X1,t),B.mix(y,Y1,t),-d))
        return V((0,0,-d))
    def shell(layers,material,n=4):
        shape=[]
        for d,w,h,r,e,*more in reversed(layers):
            p=center(d)
            if more:p+=V((more[0],more[1],0))
            shape.append((p.z,w,h,r,e,p.x,p.y))
        s.shell(O,shape,material,n=n)
    shell([(42,40,39,12,.44),(64,56,60,12,.23),
           (95,58,60,12,.17),(120,58,60,12,.26),
           (155,54,59,11,.37),(183,57,56,9,.5),
           (206,53,55,8,.35),(222,50,54,8,.25),
           (244,42,48,6,.28),(255,39,43,5,.36)],'case')
    shell([(61,53,56,10,.35),(64,60,63,11,.82),
           (80,69,65,9,.61),(86,67,63,10,.64)],'deep')
    shell([(76,64,64,10,.41),(79,69,69,12,.85),
           (86,70,72,13,.8),(95,70,71,11,.71)],'satin')
    shell([(82,65,67,12,.46),(87,73,74,13,.88),
           (96,73,74,12,.92),(99,72,73,12,.49)],'ivory')
    shell([(96,67,68,12,.32),(99,70,71,11,.78),(104,70,70,11,.54)],'seal')
    shell([(102,68,69,10,.56),(105,73,74,12,1.),
           (123,74,74,13,.39),(132,74,74,13,.14),
           (155,72,73,12,.19),(183,66,69,11,.32),
           (203,60,65,10,.64),(207,57,62,10,.97),
           (209,53,58,9,.47)],'enamel')
    upper_spine(s,center,side)
    # Cable running down the outer wall. Clamp it clear of the end bearing
    # and shadow the joint against the bright service cap.
    g=-1 if rt else 1
    pts=[]
    for d in (79,91,110,124,132,155,183,203,216,227):
        y=27 if d<=79 else 30 if d>=216 else 37-.076*max(0,d-140)
        pts.append(center(d)+V((-24,(y+1.37)*g,0)))
    s.tube(pts,3.36,'wire',12)
    for d in (112,181):
        p=center(d)+V((-24,(37.42-.062*max(0,d-140))*g,0))
        s.box(p,(14,11,9.6),'deep',1.14,r=1.91,n=3)
        s.bolt(p+V((0,g*5,0)),2.54,rx(-g*90),'bright')
    for sg in (-1,1):
        for d,y in [(90,37.),(118,37.),(190,33.5)]:
            # recess on the body-facing wall in the short reach
            pt=center(d)+V(((0 if d==90 else 12),sg*y,0))
            s.bolt(pt,3.5 if d==90 else 2.92,rx(-sg*90),'cr')
    shell([(208,54,56,10,.37),(210,57,59,11,.75),
           (216,55,58,10,.83),(218,52,55,9,.53)],'cr')
    # A rolled metal return above the black labyrinth separates the
    # elbow from its cover when the two painted shells fold together.
    shell([(205.7,57,60,10,.41),(207.7,60,65,11,.66),
           (210.9,60,65,11,.5),(212,56,62,9,.12)],'satin',n=6)
    shell([(212,54,60,9,.5),(213.4,57,61,10,.18),
           (218,56,60,10,.26),(219,51,57,8,.13)],'seal',n=6)
    shell([(219,50,56,8,.44),(221,53,58,9,.82),(228,52,58,9,.88),
            (230,50,56,9,.48)],'deep')
    # Tool slipped at this side of the old screw.
    if not rt:
        a=center(90)
        s.scrape(a+V((-9.7,37.1,2)),a+V((-1.,37.1,-2.1)),2.7,rx(-90),'nick',19,12)
        s.pit(a+V((-7.,37.17,1.3)),4.3,3.,'oxide',rx(-90),556)
    s.commit('Upper_'+side,'UPPER_'+side,m)

def bead_clamp(s,sign):
    # Rubber heels are trapped by a steel band on each side of the elbow.
    p=V((-27.95,0,38.44*sign))
    q=ry(-36 if sign>0 else -144)
    s.box(p,(13.6,65.2 if sign>0 else 61.6,8.68),'case',1.16,q,r=1.62)
    s.box(p+q@V((0,0,4.24)),(9.91,60.8,1.38),'satin',.51,q,r=2.36)
    for y in (-24.6,24.6):
        s.bolt(p+q@V((.4,y,4.87)),2.55,q,'cr')

def elbow(m,side):
    """Open fork, sealed outrunner and the moving half of the joint."""
    s=Stock()
    outer=-1 if side=='L' else 1
    for a in (-1,1):
        q=rx(-90*a)
        # The two blades lie outside the moving motor can.
        s.plate((0,36.2*a,0),[(-38,12),(-35,42),(-28,63),(-22,73),(17,74),
            (24,63),(33,28),(37,10),(37,-10),(27,-27),(13,-35),
            (-14,-35),(-32,-22)],9,'deep',1.72,XZ,bore=10.2)
        s.plate((0,41.1*a,0),[(-27,30),(-22,60),(-16,69),(13,69),(19,60),
                  (25,30),(0,38)],2.9,'enamel',.78,XZ)
        s.ring((0,41.1*a,0),34.2,10.4,5,'cr',q,1.07,48)
        s.ring((0,43*a,0),31.5,26.8,3.8,'satin',q,.73,44)
        s.ring((0,45*a,0),26.9,11.23,4.54,'case',q,.91,44)
        s.ring((0,46.6*a,0),24.75,21.3,2.9,'grease',q,.61,40)
        s.ring((0,47*a,0),21.72,12.38,4.78,'deep',q,.93,36)
        for x in (-14,10.9):
            s.bolt((x,42.29*a,55),3.05,q,'satin')
        if a!=outer:
            # Engraved zero with one surviving crossing of witness paint
            s.ring((0,49.1*a,0),19.21,13.9,2.5,'cr',q,.56,40)
            for j in range(4):
                u=rad(90*j+6)
                s.bolt((16.55*cos(u),50.3*a,16.55*sin(u)),1.99,q,'satin')
            s.drum((0,49.1*a,0),14.2,4.9,'bronze',q,.98,32)
            s.bolt((0,51.4*a,0),7.56,q,'cr')
            s.box((-.8,51.61*a,10.63),(1.7,.24,3.31),'ivory',.08,r=.14,n=2)
        else:
            s.ring((0,49.75*a,0),18.8,12.56,2.34,'satin',q,.46,32)
            s.ring((0,50.78*a,0),15.47,12.15,1.85,'case',q,.44,32)
    s.box((-2,0,61),(43,69,22),'case',2.9,r=3.9)
    # Lip of the upper gaiter, mated to the first valley.
    bead_clamp(s,1)
    s.commit('Elbow_'+side,'UPPER_'+side,m,(0,0,-UP))
    s=Stock()
    s.drum(O,42,61.7,'case',XZ,1.89,52)
    for a in (-1,1):
        q=rx(-90*a)
        s.ring((0,29.4*a,0),42.44,33.1,3.05,'cr',q,.61,44)
        s.ring((0,25.*a,0),42.23,39.1,2.72,'satin',q,.47,44)
        s.drum((0,31.*a,0),26.84,1.13,'bronze',q,.39,36)
    s.shell(O,[(-89,47,51,8,.35,-3,0),(-81,52,53,9,.8,-3,0),
          (-64,48,48,8,.66,-4,0),(-48,43,46,8,.44,-6,0),
          (-27,41,50,8,.2,-6,0)],'cr')
    s.shell(O,[(-78,49.6,53.8,7,.66,-4,0),(-75,52,56,9,.92,-4,0),
             (-64,50,54,9,.93,-4,0),(-61,47,52,9,.25,-4,0)],'deep')
    bead_clamp(s,-1)
    s.box((-25.2,0,-53.4),(13,43,18),'case',1.6,r=3.5)
    for a in (-1,1):
        s.box((-31.7,14.4*a,-54.5),(4,6,11),'deep',1,r=1.25)
        s.bolt((-33.76,14.4*a,-55.),1.93,ry(-90))
    # Exposed radial port turns with the forearm under the bearing.
    a=outer
    q=rx(-90*a)
    s.turn(O,[(24.9,9.1),(47.,9.1),(49.31,11.91),(55.1,11.91),(55.92,13.11,.81),
           (65,13.11,.81),(66.6,11.7,.55)],'case',q,n=32)
    s.ring((0,55.97*a,0),13.28,11.53,2.15,'bronze',q,.36,32)
    s.ring((0,65.29*a,0),12.81,8.1,2.47,'satin',q,.48,32)
    s.bolt((0,66.6*a,0),5.3,q,'cr')
    s.box((-12,60.61*a,0),(11,10.62,17.6),'deep',1.46,r=2)
    s.box((-14.1,28.84*a,-68.8),(26.2,10.9,17.2),'case',1.6,r=2.6)
    s.bolt((-4.53,34.09*a,-68.8),2.91,q,'bronze')
    s.commit('ElbowInput_'+side,'FORE_'+side,m)

def spline(nodes,samples=5):
    """Hermite cubic through the lead dress samples."""
    pts=[V(p) for p in nodes]
    path=[]
    for k,(a,b) in enumerate(zip(pts,pts[1:])):
        p=pts[max(0,k-1)]; n=pts[min(k+2,len(pts)-1)]
        t1=(b-p).normalized()*(b-a).length
        t2=(n-a).normalized()*(b-a).length
        for j in range(samples):
            t=j/samples
            path.append(a.lerp(b,t*t*(3-2*t))+t*(1-t)*((1-t)*t1-t*t2))
    return path+[pts[-1]]

def strain_relief(s,sign):
    """The loom runs through an old two-piece keeper on its outer bend.
    A black sleeve isolates it from the wire insulation. The front half of
    the right keeper has been replaced with a bent brass strap."""
    p=V((-58.93,59.17*sign,-26.3))
    tilt=rx(-6.*sign)@ry(-2.8)
    cap='bronze' if sign>0 else 'case'
    def point(x,y,z):return p+tilt@V((x,sign*y,z))
    # Jacket with openings along the tangent.
    s.slot(p,(21.5,8.42),.91,13.42,'seal',tilt,3.65,.28,5)
    for i,g in enumerate((-1,1)):
        c=point(0,0,4.07*g)
        s.slot(c,(23.44,10.4),1.31,3.69,cap,tilt,3.87,.39,4)
        s.box(point(-10.72,1.63,4.07*g),(2.02,7.2,4.13),cap,.49,tilt,r=.87)
    ax=tilt@rx(-90*sign)
    s.box(point(-.85,4.22,0),(13.44,10.93,2.25),cap,.63,ax,r=1.43)
    s.ring(point(-.85,5.33,0),4.32,2.93,.9,'case',ax,.19,n=24)
    s.bolt(point(-.85,5.36,0),2.67,ax,'bright')
    if sign>0:
        s.scrape(point(-5.54,5.42,3.63),point(.51,5.42,3.14),.82,ax,'nick',310)


def cable_loop(m,side,poses):
    """The electrical loom comes from the rotating plug just outboard of
    the fixed axle. A little lateral compliance with the acceleration load."""
    s=Stock()
    a=-1 if side=='L' else 1
    for j,(offset,width,sheath) in enumerate([(5,2.52,'wire'),(-1.1,2.91,'seal'),(-6.5,1.44,'pilot')]):
        # Curvature is in the elbow plane, offsets open the centre of the loop.
        path=spline([(-13,60.83*a,offset),(-28,60.7*a,offset),
                (-44-offset*.42,61.6*a,offset-2.84),
                (-55-offset*.79,60.83*a,-11+offset*.63),
                (-59.25-offset*1.1,59.5*a,-26),
                (-55.8-offset,56.4*a,-41.65-offset*.44),
                (-44.1-offset*.6,51.9*a,-55.61-offset*.93),
                (-34.15-offset*.57,43.79*a,-64.89-offset*.94),
                (-26.,32.49*a,-68.07-offset),(-19.4,20.4*a,-69.1-offset)])
        s.tube(path,width,sheath,n=12)
        at=path[3]
        s.ring(at,width+1.04,width-.21,6.48,'satin' if j<2 else 'bronze',ry(-90),.44,18)
        s.ring(at-V((4.6,0,0)),width+.41,width-.19,2.74,'case',ry(-90),.31,16)
        d=path[-5]-path[-1]
        s.drum(path[-6],width+.53,8.7,'seal',Z.rotation_difference(d.normalized()),.43,14)
    # Heat shrink and two narrower clips keep return leads together.
    s.box((-31.6,60.9*a,-.39),(5.38,8.84,17.5),'seal',1.1,r=2.)
    s.box((-32.,65.11*a,2.6),(5.45,2.69,6.34),'deep',.59,r=1.1)
    strain_relief(s,a)
    obj=s.commit('Loom_'+side,'FORE_'+side,m)
    obj.shape_key_add(name='Free')
    bow=obj.shape_key_add(name='Drift')
    bow.slider_min=-1
    for i,(x,y,z) in enumerate(s.v):
        # End connectors and the clips move only with the joint.
        bow.data[i].co.y+=.00364*a*B.ramp(-x,35.,58.)
    # Use the shared continuous pose to estimate acceleration without any
    # frame history. This gives both takes the same stress on the service loop.
    for f,pose in poses.items():
        t=B.now(f)-.031
        old=B.pose(TEAL,t-.058)['FORE_'+side][0]
        cur=B.pose(TEAL,t)['FORE_'+side][0]
        new=B.pose(TEAL,t+.058)['FORE_'+side][0]
        force=-B.G*Z-(new+old-cur*2)/(.058**2)
        bow.value=math.tanh(force.dot(pose['FORE_'+side][1]@Y)*a/31.)
        bow.keyframe_insert('value',frame=f)
    keys=obj.data.shape_keys
    keys.name='GRIP_Loom_'+side
    keys.animation_data.action.name='GRIP_Loom_motion_'+side
    B.linear(keys)


# Output bearings and forearm pressings

def wrist_socket(m,side,poses):
    """Yaw plate is the output of the roll drive. It keeps both cheeks of
    the right pitch joint normal to the approaching clamp shank."""
    s=Stock()
    r=WRIST_RADII[side]
    # Dished, open in the forward quadrant to permit 74 degrees of bend.
    s.turn(O,[(14.6,10.2),(16.4,13.9,.91),(19,16.9,.42),(22,16.9,.54),
              (22.8,16.1,.64),(23,15.2)],'case',n=40)
    s.ring((0,0,21),17.9,16.1,2.5,'satin',n=40)
    for g in (-1,1):
        q=rx(-90*g)
        y=r+2.3
        if side=='R':
            # Relieved cheek. The back arc clears the rotating drive and
            # the long upper land runs into the output flange.
            s.plate((0,y*g,0),[(-9.1,20),(-9.1,1),(-8.2,-4.43),
                (-4.45,-8.17),(0,-9.25),(6.35,-7.15),(11.64,-.71),
                (12.95,9.3),(10,19.26)],6.6,'deep',1.04,XZ,bore=5.65)
            s.plate((0,(y+.4)*g,0),[(-10,14),(9,13.85),(13,24.35),(-11,25)],
                     6.2,'case',.86,XZ)
            s.turn(O,[(13.3,5.2,.2),(20.6,5.2,.63),(20.95,9.1,.63),
                       (21.66,9.52,.87),(23.15,9.52,.82),(23.84,8.99,.39)],'satin',q,40)
            s.ring((0,23.81*g,0),6.77,4.76,1.23,'case',q,.29,36)
            s.ring((0,24.3*g,0),5.91,4.3,1.22,'bronze',q,.21,32)
            s.bolt((0,24.17*g,0),3.49,q,'cr')
            for a in (0.,120.,240.):
                s.bolt((7.8*cos(rad(a)),23.77*g,7.8*sin(rad(a))),1.05,q,'satin')
            s.bolt((3.81,21.19*g,12.4),2.54,q,'bright')
            s.box((-5.82,21.19*g,11.6),(2,7,.34),'ivory',.1,XZ)
    if side=='L':
        # Fork meets a radial bearing behind the butt.
        s.turn(O,[(8.6,14.3,.85),(9.39,15.59,.8),(12.61,15.59,.4),
              (13.5,14.7,.5),(13.5,7.4,.3),(12.8,6.8),(11.1,9.52),
              (9.61,10.91),(8.9,11.55),(8.6,12.15)],'satin',n=44,hole=True)
        s.ring((0,0,8.82),14.5,11.38,1.61,'grease',b=.32,n=44)
        s.ring((0,0,14.96),14.81,9.09,3.87,'seal',b=.74,n=32)
    s.drum((0,0,24),23,5.5,'cr',b=.8,n=44)
    s.ring((0,0,25),24.7,21.6,3.65,'deep',b=.58,n=44)
    swivel=s.commit(('Clamp_pitch' if side=='R' else 'Bearing_L'),'WRIST_'+side,m)
    if side=='R':
        def pitch_line(pose):
            w,q=pose['WRIST_R']
            d=q.inverted()@(pose['HAND_R'][0]-w)
            return atan2(-d.y,-d.x)
        # Once nearly straight the swivel can park gradually. Using the
        # projected axis all the way to zero would cause axial chatter.
        lock=B.T(B.RELEASE+6.5)
        home=B.T(B.RELEASE+13.5)
        last=pitch_line(B.pose(TEAL,lock))
        for f,pose in poses.items():
            t=B.now(f)
            swivel.rotation_euler.z=pitch_line(pose) if t<lock else last*(1-B.ramp(t,lock,home))
            swivel.keyframe_insert('rotation_euler',index=2,frame=f)
        B.linear(swivel)


def sleeve(m,side):
    """Splined cylindrical motor and three small exposed races below the wrist."""
    s=Stock()
    s.turn(O,[(25.1,20.4),(27.8,23.5,.2),(28.8,24.7,.7),(32.1,24.7,.7),
              (33,23.65,.4),(36.9,23.65,.2),(38.2,25.7,.47),(46.3,25.7,.91),
              (48,28.6,.8),(56,28.6,.54),(62,26)],'case',n=48)
    s.ring((0,0,27.4),23.74,20.7,1.35,'grease',b=.26,n=48)
    s.ring((0,0,29.35),25.6,24.4,1.35,'bright',b=.31,n=48)
    s.ring((0,0,34.28),24.2,22.6,2.56,'bright',b=.26,n=48)
    s.ring((0,0,36.18),24.18,22.6,.94,'bronze',b=.18,n=48)
    # Two old service flats separated by a dry recess, interrupted by the barrel lock
    s.turn(O,[(38,26.9,.52),(38.9,28.2,.91),(44,28.2,.91),(45,27,.59),
              (45,24.95,.4),(38,24.95,.5)],'satin',n=12,hole=True,phase=rad(15))
    s.ring((0,0,46.5),26.57,24.4,2.34,'seal',b=.4,n=40)
    s.ring((0,0,51.1),31,27.9,5.8,'deep',b=1,n=48)
    for k in range(10):
        q=rz(36*k+12)
        p=q@V((0,30.7,51.1))
        if k%5==0:
            s.bolt(p,2.53,q@rx(-90),'bronze')
        else:s.box(p,(9.4,1.55,3.1),'case',.51,q,r=.68,n=2)
    # Split band held by the wide clamping tab which faces camera.
    s.box((-7,28.8,43.5),(15,5,8.2),'case',.84,r=1.3)
    s.box((-7.5,30.73,43.2),(9,3.3,6.2),'deep',.92,r=1.1)
    s.bolt((-7,32,43.5),2.81,rx(-90),'bright')
    s.box((0,0,58.8),(57.2,57.2,10.6),'case',1.45,r=10,n=4)
    s.box((0,0,63.1),(60.2,59.4,6.9),'satin',1.04,r=11,n=5)
    s.box((0,0,66),(63.6,60.2,4.55),'seal',.89,r=11.5,n=4)
    s.commit('Cuff_'+side,'WRIST_'+side,m)

def formed_lid(s,layers,side):
    """Draw a pressed rib down the crown between the two access plates.
    Follow the die as it turns the corner. Keep the long skid flat intact."""
    n=16
    # The left forearm takes the scrapes. Its clear coat has weathered
    # away over the skid, where the other arm still has a bright crown.
    material='lacquer' if side=='R' else 'enamel'
    rings=[]
    for z,w,h,r,e,cx,cy in layers:
        rings.append((z,rect(w,h,r,n),e,cx))
    first=prev=None
    for i,(z0,xy0,e0,x0) in enumerate(rings):
        z1,xy1,e1,x1=rings[min(len(rings)-1,i+1)]
        count=(math.ceil((z1-z0)/.51) if 94<z0<106. else
               math.ceil((z1-z0)/3.6) if 164<=z0<201 else 1)
        for k in range(count):
            t=k/count
            z=B.mix(z0,z1,t)
            x=B.mix(x0,x1,t)
            pts=[]
            for j,(a,b) in enumerate(zip(xy0,xy1)):
                u,v=V(a).lerp(V(b),t)
                if n+1 <= j <= 2*n+1:
                    f=(j-n-1)/n
                    bend=.5*pi*f
                    # The raised edge fades into the shoulder of the die.
                    # The leading shoulder of the pressing is drawn at a
                    # slant. It has a shallow centre, with a rolled step
                    # on either side, before it blends out at the elbow.
                    angle=f-.5
                    shoulder=98.7+7.4*angle-8.*angle*angle
                    die=B.ramp(f,0.,.205)*B.ramp(1.-f,0.,.205)
                    crown=3.3*B.ramp(z,shoulder,shoulder+6.58)*(1.-B.ramp(z,173,194))
                    crown*=die*(.94+.061*cos(4*pi*f))
                    u-=crown*sin(bend)
                    v+=crown*cos(bend)
                pts.append(V((x+u,v,z)))
            row=s.loop(pts,B.mix(e0,e1,t))
            if first is None:
                first=row
                s.face(row[::-1],material)
            else:s.skin(prev,row,material)
            prev=row
    s.face(prev,material)

def forearm(m,side):
    """A removable pressed lid over the flexor drive. WRIST is the mount
    at -B.FORE[TEAL] so local Z runs back toward the elbow."""
    s=Stock()
    s.shell(O,[(58,48,51,10,.33),(67,60,55,10,.41),
            (91,65,61,13,.1,-2,0),(154,72,68,16,.18,-3,0),
            (194,63,62,12,.1,-5,0),(214,53,58,10,.26,-4,0),
            (221,48,50,8,.56,-3,0)],'case',n=5)
    # Cast spine visible behind the removable lid.
    s.shell(O,[(71,59,55,9,.61),(75,64,62,10,.96),
            (101,72,68,11,.22,2,0),(128,77,71,12,.1,2,0),
            (162,78,72,12,.16,1,0),(191,69,64,11,.41,-1,0),
            (204,61,58,10,.86,-2,0),(207,55,54,9,.7,-2,0)],
            'deep',n=4)
    s.shell(O,[(65,58.9,60,11,.56),(68,66,65.5,12,.87),
            (75,69,68,12,.55),(84,69,68,12,.6),(86,66,65,11,.71)],
            'ivory' if side=='R' else 'deep',n=5)
    # Clearance for hinge ends and the spanner
    for g in (-1,1):
        normal=rx(-90*g)
        s.bolt((7,33.75*g,76.85),4.01,normal,'cr')
        if side=='R' and g==1:
            s.pit((9,34.06,80.3),11.8,4.3,'grease',normal,20,n=19)
            s.pit((4.48,34.09,79.5),4,2.5,'oxide',normal,21,n=11)
            # The old spanner scar follows the upper rim of the pressing.
            rim=rx(-90-math.degrees(atan2(1.25,7)))
            def lip(x,z):
                return (x,32.78+(z-68)*1.25/7,z)
            s.scrape(lip(-17.3,70.2),lip(-3.62,71.3),1.16,rim,'satin',137,18)
            s.pit(lip(-12.1,71.1),9.46,4.8,'oxide',rim,57,n=25)
    # Crimped flange. The dark step is set back from both rims, so the
    # glint breaks at the gasket even while the arm is swinging upwards.
    s.shell(O,[(81.95,68.4,67.2,12,.13),(82.41,70.52,69.5,12.2,.74),
            (83.04,71,70,12.3,.97),(84.38,71,70,12.3,.42),
            (85.02,70.41,69.4,12.2,.71),(85.55,68.25,67.1,12,.66)],'bright',n=7)
    s.shell(O,[(84.8,65,64,10,.3),(85.73,68,66.38,11,.7),
            (87,67.8,66.2,11,.36,-.95,0),(87.74,66,64.83,10.9,.15,-1.57,0),
            (90.18,66,65,11,.1,-2.7,0),(92.,63,61.8,10,.12,-3.56,0)],'shadow',n=6)
    # Wider towards the elbow, shallow terminal taper. Rear 40mm is a broad
    # flat on -X. Keeping this flat lets the four contact scars break at the rail.
    formed_lid(s,[(89.,62.3,62.4,10,.31,-4,0),
             (89.56,65.51,65.08,11,.7,-4,0),
             (90.43,67.82,67.48,11.85,.87,-4,0),
             (91.83,69.31,68.91,12.5,.52,-4,0),
             (94.61,70.51,70.1,13,.24,-4.11,0),
             (102.,72,73.1,13.6,.16,-4.56,0),
             (121,75,77.4,14.5,.25,-5.54,0),
             (137,80,80.4,14.3,.28,-6,0),
             (164,80,80.4,14.3,.11,-6,0),
             (181,76,77.2,13.7,.18,-6,0),
             (201,65,65.2,10.7,.84,-6,0),
             (204.5,60,59.6,9.7,.56,-6,0)],side)
    s.shell(O,[(202.87,60.6,61,10,.21,-6,0),
               (204.54,61,61,10,.31,-5,0),(209.52,54.81,59,12,.16,-4,0),
               (211,52,53,10,.3,-3,0)],'seal',n=6)
    s.shell(O,[(208.8,54.4,57.43,11,.25,-4,0),
               (210,57,59,12,.6,-3.75,0),
               (213,56,58,11,.88,-3,0),(214.,51.,54.,10,.31,-3,0)],'satin',n=6)
    # Central -X flat bearing the skid load, narrow seam and steel reinforcement
    # on both sides. On the right it is the back of the service carrier.
    panel=ry(-90)  # plate X toward elbow, Y transverse
    s.plate((-44.,0,150),[(-34,-15),(-29,-21),(28,-21),(37,-12),
          (37,12),(30,21),(-29,21),(-34,12)],6.9,'case',.74,panel)
    s.plate((-47.7,0,150),[(-33.,-14),(-28,-20),(27,-20),(36,-11),
             (36,11),(29,20),(-28,20),(-33,12)],2.2,'deep',.7,panel)
    s.plate((-49.,0,150),[(-31,-13),(-26,-18),(25,-18),(34,-10),
             (34,10),(28,18),(-26,18),(-31,11.5)],1.19,'enamel',.43,panel)
    for z in (125,174):
        s.bolt((-49.54,-11,z),2.88,panel,'satin')
    if side=='L':
        # Wood-gold streaks follow material scraped forward in an old dive.
        for i,(y,start,length,w) in enumerate(FOREARM_SCARS):
            for j,(layer,w0,t) in enumerate([('oxide',w,0),('nick',w*.61,3),('satin',w*.42,7)]):
                x=-49.61-.061*j
                s.scrape((x,y,start+t),(x,y-3.8,start+length-.87*t),w0,panel,layer,i+j*12,21)
        s.pit((-49.75,6.2,162.94),15,8,'satin',panel,22,n=27)
        s.pit((-49.81,6.1,161.78),10,4.51,'oxide',panel,12,n=22)
    else:
        # Three offset cooling slots, a short cap over their upper edge
        for i in range(3):
            z=139.+8.2*i
            s.box((-49.65,2.4,z),(4.26,23.2,.71),'shadow',.27,panel,r=1.8)
            s.box((-50.,2.4,z+.44),(1.89,23.28,1.46),'deep',.41,panel,r=.93)
    # Raised but shallow side inspection hatch facing S2. Shape follows
    # the lobes of the die at the ends. Seat each foot on the shell.
    for g in (-1,1):
        normal=rx(-90*g)
        s.plate((0,38.02*g,0),[(-29,119),(-18,109),(10,109),(20,120),
                (20,169),(9,187),(-20,187),(-29,177)],6.45,'case',.69,XZ)
        s.plate((0,41.57*g,0),[(-27,122),(-17,111),(8,111),(18,121),
                (18,169),(7,184),(-17,184),(-27,176)],2.85,'lacquer',.9,XZ)
        s.bolt((-19,42.97*g,126),2.85,normal,'satin')
        s.bolt((8,42.97*g,170),3.4,normal,'cr')
        if g==1 and side=='R':
            # A scuffed, cut-back maintenance slash
            s.plate((0,43.02,0),[(-26.22,156),(-22.8,157),(-6,170),
                      (-11.5,170),(-16,167.6),(-17.3,168.3),(-26,161.4)],
                      .165,'ivory',.055,XZ)
            s.pit((-21.2,43.13,162.54),7.6,2.67,'enamel',normal,105)
            s.pit((-19.35,43.18,162.91),4.,1.5,'oxide',normal,310)
            s.scrape((-25.95,43.14,159.1),(-10.4,43.17,169),.83,normal,'nick',8)
            s.pit((14.1,43.02,125.45),5.3,9.7,'oxide',normal,5,n=25)
            s.pit((14.35,43.07,127),4.39,7,'nick',normal,62,n=24)
            s.pit((15,43.12,129.1),2.23,4.1,'satin',normal,90,n=13)
            s.scrape((1.98,43.01,120.6),(6.11,43.01,163),.617,normal,'deep',12,19)
    # Twin actuator conduits running to strain reliefs under the elbow
    for g in (-1,1):
        s.tube([(30,18*g,81),(37,19*g,95),(40,18*g,110),(41,17*g,145),
               (41,17*g,155),(37,16*g,171),(33,16*g,186),(26,15*g,204),
               (21,13*g,217)],3.74,'wire' if g<0 else 'seal',n=12)
        s.box((39,17*g,133),(11,12,8),'deep',1,r=2)
        s.bolt((44,17*g,133),2.22,ry(90))
    # Distance from the motor can, which rides on FORE.
    s.ring((-3,0,FORE-96),29.83,26.3,3.5,'seal',b=.58,n=40)
    s.drum((-3,0,FORE-91.5),29.47,6.7,'cr',b=1.2,n=40)
    s.ring((-3,0,FORE-89),29.9,25,2.62,'bronze',n=40)
    s.commit('Forearm_'+side,'WRIST_'+side,m)

def fold(flex,side='L'):
    """Concertina folds share a fixed length of rubber. As the back
    of the elbow lengthens the pleats become wider and shallower."""
    s=Stock()
    last=None
    # Small differences in the pleats come from the mould and are constant
    # across all flex keys. Only the three low pockets retain dry grit.
    rand=random.Random(SEED+(73 if side=='L' else 84))
    relief=[rand.uniform(.958,1.042) for _ in range(BELLOWS_FOLDS+1)]
    tilt=[rand.uniform(-.42,.46) for _ in relief]
    pitch=48*rad(98+flex)/BELLOWS_FOLDS
    height=.5*sqrt(max(13,26.2**2-pitch**2))
    stride=len(FOLD_PROFILE)
    inner=43.02
    for j in range(BELLOWS_FOLDS*stride+1):
        i,k=divmod(j,stride)
        t=(i+k/stride)/BELLOWS_FOLDS
        a=rad(41+(98+flex)*t)
        h=FOLD_PROFILE[k]
        r=43.71+height*relief[i]*h
        N=V((-sin(a),0,cos(a)))
        # A slight twist in the ridge, plus a narrow parting seam.
        rise=min(2.8,r-inner-.12)
        outline=[(-30.4,inner),(-30.4,r-rise),(-30.,r-rise*.36),(-28.9,r-.08),
                 (-26,r+.35),(-18.9,r+.53),(-18.55,r+.79),(-17.88,r+.81),
                 (-17.64,r+.55),(-7.,r+.65),(8.,r+.54),(25.,r+.32),
                 (28.5,r-.08),(29.75,r-rise*.36),(30.4,r-rise),(30.4,inner)]
        row=s.loop((N*(rr+(tilt[i]*h*y/31 if rr>inner+.35 else 0))+Y*y
                    for y,rr in outline))
        if last is None:s.face(row[::-1],'seal')
        else:
            pocket=round(j/stride)
            dust=pocket in VALLEYS[side] and j-pocket*stride in (0,1)
            for u in range(len(row)):
                coat='dust' if dust and (2+2*(pocket%2)<=u<=13-pocket%3) else 'seal'
                s.face((last[u-1],last[u],row[u],row[u-1]),coat)
        last=row
    s.face(last,'seal')
    return s

def gaiter(m,side,poses):
    step=140./BELLOWS_KEYS
    base=fold(0,side)
    obj=base.commit('Gaiter_'+side,'UPPER_'+side,m,(0,0,-UP))
    obj.shape_key_add(name='Neutral')
    keys=[]
    for j in range(1,BELLOWS_KEYS+1):
        sk=obj.shape_key_add(name='Flex %03d'%(j*step),from_mix=False)
        sk.data.foreach_set('co',[x*.001 for p in fold(j*step,side).v for x in p])
        keys.append(sk)
    for f,pose in poses.items():
        up,fore=pose['UPPER_'+side][1],pose['FORE_'+side][1]
        flex=math.degrees((up@Z).angle(fore@Z))
        for i,key in enumerate(keys):
            key.value=max(0,1-abs(flex/step-i-1))
            key.keyframe_insert('value',frame=f)
    obj.data.shape_keys.name='GRIP_Accordion_'+side
    obj.data.shape_keys.animation_data.action.name='GRIP_Accordion_motion_'+side
    B.linear(obj.data.shape_keys)


# Racket hand and through-bearing

def arc(a,r,z):
    return V((r*cos(rad(a)),r*sin(rad(a)),z))

def wrap_radius(angle,z):
    """Soft octagon of the TEAL overgrip. Support the bottom finger on
    its short flare as well as the flats under the thumb. Keep the foam
    a few hundredths proud to take up the edge of the spiral tape."""
    angle=rad(angle+HAND_BANK)%(.25*pi)-.125*pi
    start=-1000*B.BUTT+6.695
    rise=1.64*B.sat(1-(z-start)/13.)**1.6
    return (R+rise)*(.79+.21*cos(pi/8)/cos(angle))-.053

def grip_segment(s,a0,a1,ri,ro,z,h,mat,rad_bevel=.9,n=9):
    """Moulded curved shoe. Axial section travelling over a grip sector.
    The bottom of the pads bears on a finite patch at the wrap radius."""
    b=min(rad_bevel,(ro-ri)*.38,h*.36)
    mid=(ro+ri)*.5
    trim=math.degrees(b/mid)
    lining=mat=='seal' and ri<=R
    angles=[a0]+[B.mix(a0+trim,a1-trim,i/n) for i in range(n+1)]+[a1]
    if lining:
        for j in range(-10,11):
            corner=j*45.-HAND_BANK
            if a0+trim<corner<a1-trim and min(abs(x-corner) for x in angles)>.08:
                angles.append(corner)
        angles.sort()
    for i,a in enumerate(angles):
        edge=i==0 or i==len(angles)-1
        inset=b*.57 if edge else 0.
        uv=rect(h-2*inset,ro-ri-2*inset,b*1.25-inset,2)
        if lining:
            # Subdivide the inner face down the length of the flared wrap.
            u0,v=uv[8]
            u1,_=uv[9]
            divisions=max(2,math.ceil(h/2.6))
            uv[9:9]=[(B.mix(u0,u1,j/divisions),v) for j in range(1,divisions)]
        def shoe(u,r):
            radius=mid+r
            if lining:
                radius+=(wrap_radius(a,z+u)-ri)*(1.-B.ramp(radius,ri+.48,ro-.42))
            return arc(a,radius,z+u)
        row=s.loop((shoe(u,r) for u,r in uv),
                   .71 if edge else 1. if i==1 or i==len(angles)-2 else .27)
        if i==0:s.face(row[::-1],mat)
        else:s.skin(last,row,mat)
        last=row
    s.face(last,mat)

def palm(m):
    s=Stock()
    # The central annular race only occupies the gap under the thumb.
    # Both ends stay open. Do not put a plug behind the butt.
    s.ring(O,35.44,R+.32,8.17,'case',n=44)
    for side in (-1,1):
        s.ring((0,0,4.14*side),35.91,19.3,1.14,'satin',n=40)
        s.ring((0,0,4.68*side),30.4,27.1,.52,'grease',n=40,b=.12)
    for elevation in [(-38.8,-4.7),(4.7,42)]:
        z=.5*sum(elevation)
        height=elevation[1]-elevation[0]
        grip_segment(s,-24,24,R-.02,R+3.25,z,height-2,'seal')
        grip_segment(s,-20,19,17.4,28.8,z,height,'satin')
        grip_segment(s,-33,20,28.1,34.45,z,height-.4,'deep')
        grip_segment(s,-31,16,33.8,35.7,z,height-3.,'enamel',.58)
        for d in (-1,1):
            pt=arc(-9,35.69,z+d*(height*.5-6.4))
            s.bolt(pt,1.86,rz(-9)@ry(90),'satin')
        for k in range(3):
            grip_segment(s,-28,8,35.56,35.96,z+3.62*(k-1),1.2,'case',.12,6)
    s.commit('Palm','HAND_L',m).rotation_euler.z=rad(HAND_BANK)

def finger_hinge(s,a,z,width,index):
    # Pair of pulley flanges, plain bush and peened end caps.
    c=arc(a,25.64,z)
    s.drum(c,5.96,width*.95,'cr',b=.56,n=20)
    for k in (-1,1):
        s.drum(c+Z*(k*width*.47),5.07,1.13,'satin',b=.24,n=16)
        s.drum(c+Z*(k*(width*.46+.66)),2.92,1.18,
               'case' if index else 'bronze',b=.29,n=16)
    if index and index<3:
        s.ring(c,6.15,5.66,1.46,'bronze',b=.15,n=16)

def squeeze(o,j):
    """Small elastic wind-up in the fingers. Keep every loaded patch
    concentric with the wrap even when the dorsal ends move inward."""
    o.rotation_euler.z=rad(HAND_BANK)
    times=[t for row,t in zip(B.STROKES,B.CONTACT_TIMES) if row[1]==TEAL]
    times.append(B.T(SALUTE_FRAME))
    samples=B.strike_frames()
    if not any(samples[0][1]-.16<t<samples[-1][1]+.072 for t in times):return
    o.shape_key_add(name='Hold')
    k=o.shape_key_add(name='Squeeze',from_mix=False)
    for v in k.data:
        r=math.hypot(v.co.x,v.co.y)
        if r<=B.GRIP_R:continue
        alpha=math.degrees(atan2(v.co.y,v.co.x))*(1 if j>=0 else -1)
        alpha=alpha%360.
        d=B.ramp(alpha,33,159)*B.ramp(1000*r,R,28)*.00091
        v.co.x*=1-d/r
        v.co.y*=1-d/r
    for f,t in samples:
        c=min(times,key=lambda u:abs(t-u))
        dt=t-c+.002*j
        strength=.32 if c==times[-1] else 1.
        k.value=strength*B.ramp(dt,-.062,-.009)*(1-B.ramp(dt,.014,.135))
        k.keyframe_insert('value',frame=f)
    keys=o.data.shape_keys
    keys.name=o.name+'_load'
    keys.animation_data.action.name=o.name+'_drive'
    B.linear(keys)

def finger(m,j):
    """Three fingers. The upper digit is longer and more open, with a
    clean break below it to let the opposing thumb climb up the bevel."""
    s=Stock()
    tag,z,w,angles=FINGER_LAYOUT[j]
    for k,a in enumerate(angles):finger_hinge(s,a,z,w,k)
    for k,(a,b) in enumerate(zip(angles,angles[1:])):
        # Fork leaves the two tensile runs visible in the central slot
        for dz in (-.362,.362):
            grip_segment(s,a+1.7,b-1.7,20.2,27.2,z+dz*w,3.21,'satin',.74,6)
        grip_segment(s,a+3,b-3,R-.052,20.55,z,w-2.13,'seal',.87,8)
        # Individual hoods with generous exposed ends on the barrels.
        cover=('repair' if j==1 and k==1 else
               'deep' if k==0 else 'enamel')
        arc_start=a+10.75
        arc_end=b-8.37 if k<2 else b+3.2
        grip_segment(s,arc_start,arc_end,27.16,34.29,z,w-.24,cover,1.27,8)
        t=arc_start+5.92
        q=rz(t)@ry(90)
        s.bolt(arc(t,34.13,z+w*.222),1.49,q,'cr' if k!=1 else 'satin')
        if j==1 and k==1:
            # Dry white verification mark across the replacement cap
            t=arc_end-4.
            p=arc(t,34.31,z)
            s.box(p,(8.46,1.81,.26),'ivory',.08,rz(t)@ry(90),r=.25,n=2)
        if k==2 and j!=1:
            t=arc_end-8.1
            q=rz(t)@ry(90)
            s.pit(arc(t,34.31,z+3),6.3,4.7,'nick',q,154+j,bulge=.26,n=17)
            s.pit(arc(t,34.44,z+3.11),4.8,3.73,'satin',q,45+j,bulge=.27,n=18)
    # Double tendons feed through a crimp behind the first shackle,
    # passing outside each barrel and inside each floating knuckle.
    for dz in TENDON_OFFSETS:
        pts=[arc(a,31.82,z+dz) for a in range(21,angles[-1]+1,4)]
        s.tube(pts,.92,'bright' if dz>0 else 'bronze',8)
        s.drum(arc(24,31.57,z+dz),1.58,6.6,'bronze',rz(24)@rx(90),.31,12)
    squeeze(s.commit(tag,'HAND_L',m),j)

def thumb(m):
    """Wider web at the saddle, tip pressing opposite the index break."""
    s=Stock()
    for k,(a,z) in enumerate(((-30,13.82),(-82,14.65),(-137,16.95))):
        b=a-51.5
        w=16.68 if k==0 else 16.
        finger_hinge(s,a,z,w,k)
        grip_segment(s,b+1.54,a-1.54,R-.044,20.15,z,w-2,'seal',1.15)
        grip_segment(s,b+4,a-5.3,19.6,29.7,z,w-2.3,'satin',1.05,7)
        grip_segment(s,b+(5.3 if k<2 else 12.6),a-8.7,28.5,35.37,z,w,
                      'deep' if k==0 else 'enamel',1.15)
        t=b+20
        s.bolt(arc(t,35.15,z),1.75,rz(t)@ry(90),'cr')
    squeeze(s.commit('Thumb','HAND_L',m),-1)

def wrist_axis(pose):
    h,q=pose['HAND_L']
    return (q.inverted()@(pose['WRIST_L'][0]-h)).normalized()

def wrist_passes():
    """The axle is an unoriented line. When the forearm passes through
    alignment with the grip, let the bearing rock instead of spinning it
    half a turn. Ease the axial angle between the two measured tangents."""
    def heading(t):
        d=wrist_axis(B.pose(TEAL,t))
        return atan2(d.y,d.x)
    def delta(x):
        return (x+pi)%(2*pi)-pi
    events=[]
    for a,b in AXIAL_PASSES:
        lo,hi=B.T(a),B.T(b)
        eps=.025*(hi-lo)
        start,end=heading(lo),heading(hi)
        slope0=delta(start-heading(lo-eps))/.025
        slope1=delta(heading(hi+eps)-end)/.025
        events.append((lo,hi,start,delta(end+pi-start),slope0,slope1))
    return events

def wrist_rotation(d,t,events):
    az=atan2(d.y,d.x)
    phase=0.
    tilt=0.
    for lo,hi,start,turn,m,n in events:
        if t>=hi:
            phase+=pi
        elif t>lo:
            u=(t-lo)/(hi-lo)
            az=start+turn*B.smooth(u)+u*(1-u)*((1-u)*m-u*n)
            tilt=atan2(-d.x*sin(az+phase)+d.y*cos(az+phase),-d.z)
    station=Q(Z,az+phase)@Q(X,tilt)
    aim=station.inverted()@d
    fork=station@Q(Y,-atan2(aim.z,aim.x))
    return station,fork


def wrist(m,poses):
    """Annular bearing rides around the hand. Fork pivots on opposed
    trunnions, allowing the racket butt to nest without retracting."""
    s=Stock()
    s.turn(O,[(-4.1,39.33,.77),(-3.7,39.77,.81),(3.7,39.77,.81),
           (4.1,39.32,.66),(4.1,36.68,.74),(3.73,36.32,.38),(0,36.09),
           (-3.75,36.32),(-4.1,36.68,.56)],'cr',n=64,hole=True)
    for g in (-1,1):
        s.ring((0,0,g*4.28),39.48,36.48,.98,'bronze',b=.21,n=48)
        s.ring((0,0,g*2.91),40.09,39.,1.27,'bright',b=.23,n=48)
        s.turn(O,[(37.,5.77,.62),(38.17,8.32,.67),(39.51,8.25,.91),
           (40.18,7.98,.58),(40.18,5.05),(50.04,5.05)],'satin',rx(-90*g),32)
        s.bolt((0,50.02*g,0),4.11,rx(-90*g),'cr')
    for j in (0,45,135,180,225,315):
        s.bolt(arc(j,39.75,0),2.31,rz(j)@ry(90),'satin')
    station=s.commit('Rollrace','HAND_L',m)
    s=Stock()
    for g in (-1,1):
        q=rx(-90*g)
        s.plate(O,[(x,g*y) for x,y in
                [(6.12,40.6),(40,40.6),(51,36),(61.7,16.21),(66.9,15.15),
                 (67.35,22.6),(64,25),(57,42),(43,49),(6.12,49)]],14,'case',1.2)
        s.plate(O,[(x,g*y) for x,y in
               [(11,47.9),(42,47.9),(56,41.1),(61.5,28),
                (66,28.5),(60,44),(44.6,51.88),(11,51.88)]],10.93,'deep',.83)
        # Two wear strips on the projecting edges of the yoke. Both
        # stop short of the hinge barrel and clear the rotating race.
        s.plate((0,0,7.13),[(x,g*y) for x,y in
                [(10.,44.),(12.5,41.58),(39.4,41.58),(50.4,36.9),
                 (56.7,25.62),(59.2,28.2),(54.,40.68),(42.52,47.81),
                 (12.5,47.81),(10.,46.5)]],1.53,'satin',.52)
        for x,y in ((14.2,44.65),(40.85,44.17),(53.2,36.1)):
            s.bolt((x,g*y,7.85),1.64,I,'cr')
        s.scrape((20.32,46.82*g,7.906),(36.48,46.32*g,7.91),.83,I,'nick',641+g)
        s.box((23.4,g*52.18,0),(16,1.34,7.1),'satin',.39,r=.57)
        s.ring((0,45*g,0),10,5.35,9,'deep',XZ,.93,32)
        s.ring((0,49.36*g,0),8.67,5.39,1.34,'bronze',q,.25,28)
        s.drum((PALM,15.97*g,0),4.65,10.23,'cr',XZ,.55,28)
        s.ring((PALM,18.2*g,0),7.29,4.77,7.19,'deep',XZ,.62,32)
        s.ring((PALM,21.62*g,0),7.76,4.85,1.63,'satin',q,.34,32)
        s.bolt((PALM,21.04*g,0),4.47,q,'bright')
        s.bolt((38.2,51.83*g,0),2.61,q,'cr')
        s.tube(spline([(7.,46*g,-3.),(18,47*g,-6.48),(39,46*g,-6.79),
              (50,41*g,-6.72),(55,35*g,-6.51),(62,24.*g,-6.54),(70,18.7*g,-5.)]),1.28,'wire')
    fork=s.commit('Socket','HAND_L',m)
    # Actual joint centred on wrist, independent of interpolation on the yoke.
    s=Stock()
    s.ball(O,WRIST_RADII['L'],'cr',48,28)
    s.commit('WristBall_L','WRIST_L',m)
    events=wrist_passes()
    keys=[(f,*wrist_rotation(wrist_axis(p),B.now(f),events)) for f,p in poses.items()]
    B.keyposes(station,((f,O,u) for f,u,v in keys))
    B.keyposes(fork,((f,O,v) for f,u,v in keys))

def build():
    """Single entry point for every camera and every story interval."""
    B.collection('GRIP')
    m=finishes()
    poses=B.rig_poses(TEAL)
    seat=tool_seat()
    clamp_body(m,seat)
    screw_drive(m,seat)
    sensor_leads(m,seat,poses)
    for side,sign in SIDES:
        jaw_slide(m,sign,seat)
        shoulder(m,side,sign)
        upper_arm(m,side)
        elbow(m,side)
        cable_loop(m,side,poses)
        forearm(m,side)
        wrist_socket(m,side,poses)
        sleeve(m,side)
        gaiter(m,side,poses)
    wrist(m,poses)
    palm(m)
    for j in range(FINGERS):finger(m,j)
    thumb(m)
