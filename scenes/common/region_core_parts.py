"""Millimetre workshop for CORE. All points local to the moving mount.
Profiles run anticlockwise when viewed from the chosen cap normal.
The castings, turned profiles, tubes and fasteners are batched per rigid part.
"""
from math import sin, cos, pi, tau
import bpy
from mathutils import Vector as V, Quaternion as Q, geometry
import base as B

X,Y,Z = B.X,B.Y,B.Z
PAINT = {}
SIDES = (('R',-1),('L',1))
def mm(x):
    return V(x)*1000
def obj(name,data,parent,p=(0,0,0)):
    ob=bpy.data.objects.new('CORE_'+name,data)
    B.collection('CORE').objects.link(ob)
    if isinstance(parent,str):parent=B.anchor('RED',parent)
    ob.parent=parent
    ob.location=V(p)*.001
    if data is None: ob.empty_display_size=.008
    return ob

def basis(axis):
    # Front X uses u=Y, v=Z. Side -Y uses u=X, v=Z. Lid Z uses u=X, v=Y.
    a=V(axis).normalized()
    if abs(a.z)>.99999:return X,a.cross(X),a
    u=Z.cross(a).normalized()
    return u,a.cross(u),a

def ring2(r,n=24,c=(0,0),start=0):
    return [(c[0]+r*cos(start+tau*i/n),c[1]+r*sin(start+tau*i/n)) for i in range(n)]

def rect(w,h,c=0,x=0,y=0):
    a=w/2;b=h/2
    if c<=0:return [(x-a,y-b),(x+a,y-b),(x+a,y+b),(x-a,y+b)]
    c=min(.98*a,.98*b,c)
    return [(x+u,y+v) for u,v in ((-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c))]

def slot(w,h,x=0,y=0,n=8):
    if h>w:return [(x-b,y+a) for a,b in slot(h,w,n=n)]
    return [(x+(w-h)*s*.5+h*.5*s*sin(pi*i/n),y-h*.5*s*cos(pi*i/n)) for s in [1,-1] for i in range(n+1)]

def _area(pp):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(pp,pp[1:]+pp[:1]))
def round2(pp,r=3,n=3):
    if not r:return pp
    out=[]
    pp=[V(p) for p in pp]
    for i,p in enumerate(pp):
        a,b=pp[i-1]-p,pp[(i+1)%len(pp)]-p
        a*=min(.455,r/max(.001,a.length))
        b*=min(.455,r/max(.001,b.length))
        out.extend(p+a*(1-j/n)**2+b*(j/n)**2 for j in range(n+1))
    return out
def _inset(pp,amount):
    if not amount:return pp
    out=[]
    for i,p in enumerate(pp):
        a,b=(p-pp[i-1]).normalized(),(pp[(i+1)%len(pp)]-p).normalized()
        m=V((-a.y-b.y,a.x+b.x))
        out.append(p+m*(amount/max(.45,1+a.dot(b))))
    return out

def spline(points,n=4):
    pp=[V(p) for p in points];res=[]
    for i in range(len(pp)-1):
        a,b,c,d=pp[max(0,i-1)],pp[i],pp[i+1],pp[min(len(pp)-1,i+2)]
        for j in range(n):
            t=j/n
            res.append(b+(c-a)*(.5*t*(1-t)**2)+(c-b)*(t*t*(3-2*t))-(d-b)*(.5*t*t*(1-t)))
    return res+[pp[-1]]

class Part:
    def __init__(self,name,parent,p=(0,0,0)):
        self.name,self.parent,self.pos=name,parent,p
        self.v=[];self.f=[];self.m=[];self.sm=[];self.w=[]
        self.slots={}
    def verts(self,pts,w=0):
        start=len(self.v)
        self.v.extend(pts)
        self.w.extend([w]*(len(self.v)-start))
        return list(range(start,len(self.v)))
    def face(self,indices,m,soft=False):
        self.f.append(indices)
        self.m.append(self.slots.setdefault(m,len(self.slots)))
        self.sm.append(soft)
    def bridge(self,a,b,m,soft=False,rev=False,loop=True):
        for i in range(0 if loop else 1,len(a)):
            ix=(a[i-1],a[i],b[i],b[i-1])
            self.face(ix[::-1] if rev else ix,m,soft)
    def finish(self):
        name='CORE_'+self.name
        me=bpy.data.meshes.new(name)
        me.from_pydata([(x*.001,y*.001,z*.001) for x,y,z in self.v],[],self.f)
        for k in self.slots:me.materials.append(PAINT[k])
        me.polygons.foreach_set('material_index',self.m)
        me.polygons.foreach_set('use_smooth',self.sm)
        att=me.attributes.new('CORE_rub','FLOAT','POINT')
        att.data.foreach_set('value',self.w)
        me.update()
        return obj(self.name,me,self.parent,self.pos)

    def plate(self,p,axis,pp,h,m,b=1,r=0,holes=(),side=None,back=None,wear=1,steps=2,relief=None):
        """An extruded plate with inner loops and a quarter-round on the cap.
        Side and cap share the actual corner profile. No live booleans."""
        origin=V(p);U,W,A=basis(axis)
        b=min(b,h*.45)
        if r:pp=round2(pp,r)
        loops=[]; backs=[]; ends=[[],[]]
        for k,pts in enumerate((pp,*holes)):
            path=[V(x) for x in pts]
            if (_area(path)>0)!=(k==0):path.reverse()
            # At the crowns only, carry a paint loss bias onto the surface.
            if b:
                prof=[(-h*.5+b*(1-cos(pi*.5*j/steps)),b*(1-sin(pi*.5*j/steps)),wear*sin(pi*.5*j/steps)) for j in range(steps+1)]
                bias=min(b*1.1,(h*.5-b)*.97)
                prof+=[(-h*.5+b+bias,0,0)]
                prof+= [(-x,y,w) for x,y,w in prof[::-1]]
            else:prof=[(-h/2,0,0),(h/2,0,0)]
            last=None
            for j,(z,cut,val) in enumerate(prof):
                pts2=_inset(path,cut)
                if relief is not None and k==0:
                    pts2=[V(relief(x,y,z)) for x,y in pts2]
                if j==0:backs.append(pts2)
                ids=self.verts((origin+U*x+W*y+A*z for x,y in pts2),val)
                if last is None:ends[0].extend(ids)
                else:self.bridge(last,ids,side or m,soft=bool(r and (j<=steps or j>steps+3)))
                last=ids
            ends[1].extend(ids)
            loops.append(pts2)
        if holes:
            # A relieved cap can have a different silhouette from the
            # front. Tessellate its boundary in the correct coordinates.
            def triangles(contours):
                flat=[p for loop in contours for p in loop]
                for tri in geometry.tessellate_polygon(contours):
                    i,j,k=tri
                    if (flat[j]-flat[i]).cross(flat[k]-flat[i])<0:j,k=k,j
                    yield i,j,k
            for i,j,k in triangles(loops):
                self.face((ends[1][i],ends[1][j],ends[1][k]),m)
                if relief is None:self.face((ends[0][k],ends[0][j],ends[0][i]),back or m)
            if relief is not None:
                for i,j,k in triangles(backs):
                    self.face((ends[0][k],ends[0][j],ends[0][i]),back or m)
        else:
            self.face(ends[0][::-1],back or m)
            self.face(ends[1],m)
    def box(self,p,d,m,b=1,axis=Z,c=0,r=0,**kw):
        u,v,a=basis(axis);size=V(d)
        self.plate(p,a,rect(abs(u.dot(size)),abs(v.dot(size)),c),abs(a.dot(size)),m,b,r,**kw)

    def lathe(self,p,axis,prof,m,n=24,start=0,closed=False,caps=True,smooth=True,wear=0):
        """(axial distance,radius[,finish for next band[,wear]]) rails, cylinders, nuts."""
        o=V(p);u,v,a=basis(axis)
        basis_ring=[u*x+v*y for x,y in ring2(1,n,start=start)]
        chain=[]
        for row in prof:
            z,r=row[:2];base=o+a*z
            chain.append(self.verts((base+vec*r for vec in basis_ring),row[3] if len(row)>3 else wear))
        for i in range(0 if closed else 1,len(chain)):
            prev,cur=prof[i-1],prof[i]
            self.bridge(chain[i-1],chain[i],prev[2] if len(prev)>=3 else m,smooth and abs(prev[0]-cur[0])>.0001)
        if not closed and caps:
            self.face(chain[0][::-1],m)
            self.face(chain[-1],prof[-1][2] if len(prof[-1])>=3 else m)

    def cyl(self,p,axis,rad,h,m,b=.55,n=20,inner=0,start=0,wear=.8):
        d=h/2;b=min(b,d*.92,.4*(rad-inner))
        if b>0:
            w=wear
            if h>14 and rad>10:
                e=min(.80*d,b*2.1+1.5)
                prof=[(-d,rad-b,m,w*.19),(-d+b,rad,m,w),(-d+e,rad,m,.035),
                      (d-e,rad,m,.035),(d-b,rad,m,w),(d,rad-b,m,w*.19)]
            else:
                prof=[(-d,rad-b,m,w*.28),(-d+b,rad,m,w*.60),(d-b,rad,m,w*.60),(d,rad-b,m,w*.28)]
        else:prof=[(-d,rad),(d,rad)]
        if inner:
            prof+=[(d,inner),(-d,inner)]
        self.lathe(p,axis,prof,m,n,start,closed=bool(inner),smooth=(n>=10))
    def bead(self,p,axis,rad,t,m,n=24,k=6):
        self.lathe(p,axis,[(t*sin(i*tau/k),rad+t*cos(i*tau/k)) for i in range(k)],m,n,closed=True)
    def rod(self,p,q,r,m,b=.4,n=12):
        a=V(p);z=V(q);self.cyl((a+z)*.5,z-a,r,(z-a).length,m,b,n)
    def tube(self,points,r,m,n=10,sub=4):
        pp=spline(points,sub) if sub>1 else list(map(V,points))
        prev=None
        for i,p in enumerate(pp):
            t=(pp[min(len(pp)-1,i+1)]-pp[max(i-1,0)]).normalized()
            if prev is None:u=basis(t)[0]
            else:u=(u-t*(t.dot(u))).normalized()
            v=t.cross(u)
            ids=self.verts((p+u*x+v*y for x,y in ring2(r,n)))
            if prev is not None:self.bridge(prev,ids,m,True)
            else:self.face(ids[::-1],m)
            prev=ids
        self.face(ids,m)
    def screw(self,p,axis,s=5,head='zn',deep=False,rot=None):
        """Washer, turned lip and hex socket, all diameters given here as radii."""
        o=V(p);a=V(axis).normalized()
        if rot is None:rot=(o.x*.031+o.y*.17-o.z*.19)%tau
        if deep:
            self.lathe(p,a,[(-.15,s*1.6,'dark'),(.5,s*1.58,'iron'),(1.3,s*1.34,'oil'),(1.3,s*1.06,'oil'),(0,s*1.04)],'oil',20,closed=True)
        self.lathe(p,a,[(-.35,s),(.35*s,s),(.49*s,s*.81,head),(.49*s,s*.46,'dark'),(.18*s,s*.46,'dark')],head,12 if deep else 6,start=rot,smooth=False)
    def badge(self,p,axis,w,h,mat='ivory',variant=0):
        """Worn transfers, installed before the maintenance punches.
        The marks are pictograms, witness checks and individual rating bars.
        Yaw, the torn corner and the fine strokes differ with their location.
        """
        u,v,a=basis(axis);p=V(p)
        angle=.047*sin(p.y*.07+p.x*.21+p.z*.125)
        def tag(points,z,t,m):
            path=[(w*x*cos(angle)-h*y*sin(angle),h*y*cos(angle)+w*x*sin(angle)) for x,y in points]
            self.plate(p+z*a,a,path,t,m,.028)
        def line(cx,cy,width,height,m='dark'):
            tag(rect(width,height,0,cx,cy),.17,.057,m)
        outline=[(-.5,-.36),(-.454,-.5),(.33,-.5),(.376,-.36),(.453,-.41),(.50,-.26),(.5,.41),(.48,.5),
                 (-.09,.5),(-.105,.432),(-.11,.49),(-.46,.5),(-.5,.37)]
        tag(outline,0,.23,mat)
        if variant==1:
            line(-.30,.03,.215,.63,'ox')
            for i,vw in enumerate((.026,.064,.037,.014)):
                line(-.38+i*.053,.03,vw,.49,'iron')
            line(.13,.209,.516,.126)
            line(.058,-.05,.372,.075)
            line(.096,-.242,.45,.061)
        elif variant==2:
            tag([(-.43,-.26),(-.29,.36),(-.151,-.26)],.17,.057,'ox')
            line(-.287,-.032,.025,.27)
            for j in range(11):
                line(-.08+j*.047,.058,.014 if j%3 else .028,.48 if j%4 else .55)
            line(.067,-.31,.327,.051)
        else:
            tag([(-.273,.337),(-.166,.02),(-.273,-.322),(-.382,.02)],.17,.057,'dark')
            line(.128,.21,.49,.108)
            line(.091,.012,.405,.057)
            line(.043,-.206,.331,.073)
            line(.306,-.207,.118,.061)
        # A scraped vertical interruption to the printed rule.
        tag([(.262,.425),(.280,.25),(.239,.146),(.297,-.043),(.256,.151),(.293,.26)],.23,.046,mat)
        for j in (0,1,2):
            tag([(.38-.02*j,-.32+.23*j),(.31,-.3+.23*j),(.391,-.27+.23*j)],.232,.039,'grit')
