"""Shop drawings for 09. Dimensions here are mm in the relevant rig mount.
Plates are actual closed shells. Their cap and hole borders have a rolled lip,
with interpolated edge exposure for the worn enamel shader.
"""
import bpy, math
from math import pi, sin, cos, atan2, radians, sqrt
from mathutils import Vector as V
from mathutils.geometry import delaunay_2d_cdt
import base as B
X=V((1,0,0))
Y=V((0,1,0))
Z=V((0,0,1))
# Work planes (u,v,outward depth). Top reads along +Y and toward -X.
F=(Y,Z,X)
T=(Y,-X,Z)
S=(X,Z,-Y)
P=(X,Y,Z)
def plane(axes,x,y,z):
    return axes[0]*x+axes[1]*y+axes[2]*z
def orient(n):
    n=V(n).normalized()
    u=(Y if abs(n.y)<.95 else X)
    v=n.cross(u).normalized()
    return v.cross(n),v,n

def at(loop,x,y):
    return [(a+x,b+y) for a,b in loop]
def mirror(loop,s):
    return [(x*s,y) for x,y in loop]
def ccw(loop):
    li=list(loop)
    if sum(x*w-y*z for (x,y),(z,w) in zip(li,li[1:]+li[:1]))<0:li.reverse()
    return li
def offset(poly,d):
    if not d:return poly
    points=[V(x) for x in poly]
    arr=[]
    for i,b in enumerate(points):
        a,c=points[i-1],points[(i+1)%len(poly)]
        u=(b-a).normalized()
        v=(c-b).normalized()
        arr.append((b.x-d*(u.y+v.y)/max(.12,1+u.dot(v)),b.y+d*(u.x+v.x)/max(.12,1+u.dot(v))))
    return arr
def circle(x,y,r,N=28,angle=0):
    return [(x+r*cos(2*pi*j/N+angle),y+r*sin(2*pi*j/N+angle)) for j in range(N)]
def rect(x,y,w,h,c=0):
    a,b=w/2,h/2
    if c<=0:return at([(-a,-b),(a,-b),(a,b),(-a,b)],x,y)
    c=min(c,min(a,b)*.95)
    return at([(-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),(a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c)],x,y)
def roundrect(x,y,w,h,r,steps=5):
    r=min(w*.496,h*.496,r)
    a,b=w/2-r,h/2-r
    return [(x+cx+r*cos((j+i/steps)*pi/2),y+cy+r*sin((j+i/steps)*pi/2))
            for j,(cx,cy) in enumerate(((a,b),(-a,b),(-a,-b),(a,-b))) for i in range(steps+1)]

def empty(name,parent,loc):
    ob=bpy.data.objects.new('RED_'+name,None)
    B.collection('RED').objects.link(ob)
    ob.empty_display_size=.008
    ob.parent=parent
    ob.location=V(loc)*.001
    return ob

def exp_fade(d):
    return max(0,.72-d*.144)
class Unit:
    def __init__(self,name,parent=None):
        self.name='RED_'+name
        self.parent=parent if parent is not None else B.anchor('RED','HEAD')
        self.v=[]
        self.faces=[]
        self.mats=[]
        self.ids=[]
        self.sm=[]
        self.lip=[]
        self.attr=[]
        self.custom={}
        self.front={}
    def vert(self,pt,wear=0,attr=0):
        self.v.append(tuple(a*.001 for a in pt))
        self.lip.append(wear)
        self.attr.append(attr)
        return len(self.v)-1
    def face(self,ids,m,smooth=False):
        if m not in self.mats:self.mats.append(m)
        self.ids.append(self.mats.index(m))
        self.faces.append(tuple(ids))
        self.sm.append(smooth)
    def join(self,a,b,m,smooth=False,reverse=False):
        for i in range(len(a)):
            face=(a[i-1],a[i],b[i],b[i-1])
            self.face(face[::-1] if reverse else face,m,smooth)
    def press(self,axes,poly,d,e,m,bevel,holes,form,details,density,ink_shapes,seed,cuts=()):
        """Stamp the visible panel. Sample at controlled spacings over the
        face, triangulate round every bore and calculate distances on the
        folded sheet. Enamel and paint marks use the same damaged substrate.
        """
        from random import Random
        import numpy as np
        rnd=Random(seed)
        start=len(self.v)
        start_f=len(self.faces)
        self.plate(axes,poly,d,e,m,bevel,holes)
        loops=[]
        offset_v=start
        for loop in [poly,*holes]:
            k=len(loop)
            offset_v+=self._nprof*k
            loops.append(list(range(offset_v-k,offset_v)))
        def uv(i):
            v=V(self.v[i])*1000
            return v.dot(axes[0]),v.dot(axes[1])
        # Remove original top cap. Side rings and lower face are untouched.
        rim={i for loop in loops for i in loop}
        keep=[i for i in range(len(self.faces)) if i<start_f or self.faces[i][0] not in rim or not all(j in rim for j in self.faces[i])]
        for name in ('faces','ids','sm'):
            old=getattr(self,name)
            setattr(self,name,[old[i] for i in keep])
        outlines=[]
        coords=[]
        src=[]
        for loop in loops:
            ix=list(range(len(coords),len(coords)+len(loop)))
            outlines.append(ix[::-1] if outlines else ix)
            for i in loop:
                coords.append(V(uv(i)))
                src.append(i)
        for xmin,xmax,ymin,ymax,step in density:
            for j in range(math.ceil((xmax-xmin)/step)):
                for k in range(math.ceil((ymax-ymin)/step)):
                    coords.append(V((xmin+step*(j+rnd.uniform(-.22,.22)),ymin+step*(k+rnd.uniform(-.22,.22)))))
        # Imprint a series of tapered tool and collision tracks. Five rows
        # suffice at macro scale. Delaunay merges any accidental crossings.
        force={}
        for a,b,c,d2,width,weight,oxide in cuts:
            length=math.hypot(c-a,d2-b)
            x,y=(c-a)/length,(d2-b)/length
            steps=math.ceil(length/.77)
            shift=rnd.uniform(-1,1)
            walk=0.
            for j in range(steps+1):
                k=j/steps
                walk=walk*.61+rnd.uniform(-.18,.18)
                h=(.08+.92*sin(k*pi)**.58)*rnd.uniform(.76,1.34)
                level=weight*rnd.uniform(.67,1.24)*(.32+.68*sin(k*pi)**.47)
                p=walk*width+sin(k*pi)*shift*.68
                for side in (-1.65,-.56,0,.56,1.65):
                    w=side*width*h+p
                    force[len(coords)]=(level,side,oxide,width*h)
                    coords.append(V((a+(c-a)*k-y*w,b+(d2-b)*k+x*w)))
        # Cut paint boundaries. Extra points just inside and outside the
        # outline keep stencil bridges sharp even on a large flat pressing.
        for path in ink_shapes:
            for j,(u,v) in enumerate(path):
                a,b=path[j-1]
                length=math.hypot(u-a,v-b)
                if length<=.0001:continue
                steps=math.ceil(length/.92)
                for k in range(steps):
                    for w in (-.26,.26):
                        coords.append(V((a+(u-a)*k/steps-w*(v-b)/length,b+(v-b)*k/steps+w*(u-a)/length)))
        pts,_,tris,orig,_,origin=delaunay_2d_cdt(coords,[],outlines,1,1e-5)
        used={}
        impact={}
        for face,owners in zip(tris,origin):
            if len(owners)!=1:continue
            for i in face:
                if i not in used:
                    j=orig[i][0] if orig[i] else len(src)
                    used[i]=src[j] if j<len(src) else self.vert(plane(axes,*pts[i],e))
                    if j in force:impact[used[i]]=force[j]
            self.face([used[i] for i in face],m,True)
        us,vs=np.array([uv(i) for i in range(start,len(self.v))]).T
        def distance(coords):
            # Painted masks are interpolated signed distances (mm).
            least=np.full_like(us,1e7)
            inside=np.zeros(us.shape,dtype=bool)
            for i,(b,c) in enumerate(coords):
                a,h=coords[i-1]
                v,w=b-a,c-h
                if v*v+w*w<1e-8:continue
                t=((us-a)*v+(vs-h)*w)/(v*v+w*w)
                t=t.clip(0,1)
                least=np.minimum(least,(us-a-t*v)**2+(vs-h-t*w)**2)
                if abs(w)>1e-6:inside^=((h>vs)!=(c>vs)) & (us<a+(vs-h)*(v/w))
            return np.where(inside,1,-1)*np.sqrt(least)
        ink=np.maximum.reduce([distance(pg) for pg in ink_shapes]) if ink_shapes else -np.ones_like(us)*50.
        edist=np.abs(distance(poly))
        for hole in holes:edist=np.minimum(edist,np.abs(distance(hole)))
        for index,(u,v,inkdist,rimdist) in enumerate(zip(us,vs,ink,edist),start):
            f=V(self.v[index])*1000
            depth=f.dot(axes[-1])
            level=max(0,min(1,(depth-d)/(e-d)))
            if m in ('visor','jaw','chin','lid'):
                # Taper the plate drawing at the rolled lip, out of the bore.
                self.front[index]=max(0,min(1,1.-(e-depth)/max(.01,bevel)))
            f+=axes[2]*form(u,v,level)
            self.v[index]=tuple(f*.001)
            heat,scar,dust,*inkloss=details(u,v,rimdist)
            if inkloss:
                # Millimetres of the sprayed marking lost to rubbing.
                inkdist-=inkloss[0]
            self.attr[index]=heat
            if index in impact:
                power,side,oxide,width=impact[index]
                z=1 if not side else (.48 if abs(side)<1. else 0)
                scar=max(scar,z*power*1.4)
                dust+=.4*oxide*power
                if z:
                    f+=axes[2]*(min(.21,width*.21)*(-1. if not side else .19))
                    self.v[index]=tuple(f*.001)
                    self.attr[index]=max(heat,oxide*z)
            # Edge attrition extends onto the front of the sheet but does
            # not automatically strip the entire shear face of a thick lid.
            if level>.84:self.lip[index]=max(self.lip[index],exp_fade(rimdist))
            self.custom[index]=(scar,dust,inkdist if level>.88 else -50)

    def spawn(self,materials):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.faces)
        for key in self.mats:me.materials.append(materials[key])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.sm)
        for nm,vs in [('RED_Edge',self.lip),('RED_Heat',self.attr)]:
            if not any(vs):continue
            attr=me.attributes.new(nm,'FLOAT','POINT')
            attr.data.foreach_set('value',vs)
        if self.custom:
            for i,nm in enumerate(('RED_Wear','RED_Dirt','RED_Paint')):
                attr=me.attributes.new(nm,'FLOAT','POINT')
                attr.data.foreach_set('value',[self.custom.get(j,(0,0,-50))[i] for j in range(len(self.v))])
        if self.front:
            attr=me.attributes.new('RED_Front','FLOAT','POINT')
            attr.data.foreach_set('value',[self.front.get(j,0.) for j in range(len(self.v))])
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        B.collection('RED').objects.link(ob)
        ob.parent=self.parent
        ob.matrix_parent_inverse.identity()
        return ob
    def plate(self,axes,poly,d,e,m,bevel=0,holes=(),origin=(0,0,0),side=None,heat=0,warp=None,hem=False):
        """A profile extruded toward the viewer. Holes can be concave."""
        if d>e:d,e=e,d
        origin=V(origin)
        b=min(bevel,.46*(e-d))
        # Cap loops are wound outward at the front. Roll with two broken-back facets.
        profile=[(0,d,0),(0,e,0)] if not b else [(b,d,0),(.27*b,d+.22*b,.78),(0,d+b,1),
             (0,e-b,1),(.27*b,e-.22*b,.85),(b,e,0)]
        if b and e-d>3*b+.6:
            # Worn lips bound unmarked cheek flats. Preserve real paint at rest.
            h=min((e-d-2*b)*.39,1.9)
            profile[3:3]=[(0,d+b+h,0),(0,e-b-h,0)]
        if hem:
            # The rolled return of two stampings meets in a fine dark joint.
            mid=(d+e)*.5
            profile[4:4]=[(0,mid-.92,.08),(.09,mid-.53,.28),
                          (.35,mid-.147,.21),(.35,mid+.147,.32),
                          (.07,mid+.49,.21),(0,mid+.84,.1)]
        self._nprof=len(profile)
        ends=[[],[]]
        vecs=[]
        for i,loop in enumerate([poly,*holes]):
            loop=ccw(loop)
            if i:loop.reverse()
            prev=None
            for j,(inset,depth,l) in enumerate(profile):
                path=offset(loop,inset)
                ring=[]
                for x,y in path:
                    v=origin+plane(axes,x,y,depth)
                    if warp is not None:v=warp(v)
                    ring.append(self.vert(v,l,heat))
                if j==0:ends[0]+=ring
                if j==len(profile)-1:
                    ends[1]+=ring
                    vecs.append([V(x) for x in path])
                if prev is not None:self.join(prev,ring,(side or m) if j==len(profile)//2 else m)
                prev=ring
        if not holes:
            self.face(ends[0][::-1],m)
            self.face(ends[1],m)
        else:
            coords,loops=[],[]
            for loop in vecs:
                ix=list(range(len(coords),len(coords)+len(loop)))
                loops.append(ix[::-1] if loops else ix)
                coords.extend(loop)
            _,_,tris,orig,_,src=delaunay_2d_cdt(coords,[],loops,1,1e-6)
            for tri,owners in zip(tris,src):
                if len(owners)!=1 or any(not orig[i] for i in tri):continue
                self.face([ends[0][orig[i][0]] for i in reversed(tri)],m)
                self.face([ends[1][orig[i][0]] for i in tri],m)
    def box(self,p,dims,m,b=0,c=None):
        x,y,z=p
        w,h,l=dims
        self.plate(P,rect(x,y,w,h,(b*1.4 if c is None else c)),z-l/2,z+l/2,m,b)
    def lathe(self,pt,n,profile,m,N=32,spin=0,closed=False):
        """Turn a section defined by (axial position, radius [,edge [,finish]]) around n."""
        u,v,w=orient(n)
        vec=[cos(i*(2*pi/N)+spin)*u+sin(i*(2*pi/N)+spin)*v for i in range(N)]
        base=V(pt)
        loops=[]
        for row in profile:
            z,r=row[:2]
            a=base+w*z
            loops.append([self.vert(a+ray*r,row[2] if len(row)>2 else 0) for ray in vec])
        if not closed:
            self.face(loops[0][::-1],m)
            self.face(loops[-1],m)
        for i in range(0 if closed else 1,len(loops)):
            row=profile[i]
            smooth=(N>10 and abs(row[0]-profile[i-1][0])>1e-4)
            self.join(loops[i-1],loops[i],row[3] if len(row)>3 else m,smooth)
    def cyl(self,pt,n,r,z,h,m,b=.0,N=28,spin=0,hole=0):
        b=min(r*.45,b,h*.45)
        prof=[(z,r),(z+h,r)] if not b else [(z,r-b,0),(z+b,r,.82),(z+h-b,r,.82),(z+h,r-b,0)]
        if b and h>3*b+1.5:
            v=min(b*2,1.4,.3*(h-2*b))
            prof[2:2]=[(z+b+v,r,0),(z+h-b-v,r,0)]
        if hole>0:prof+=[(z+h,hole,1),(z,hole)]
        self.lathe(pt,n,prof,m,N,spin,hole>0)
    def rod(self,a,b,r,m,N=12):
        delta=V(b)-V(a)
        self.cyl(a,delta,r,0,delta.length,m,0,N)
    def wire(self,points,r,m,N=8,loop=False):
        pts=list(map(V,points))
        prev=None
        for i,p in enumerate(pts):
            a=pts[i-1] if i or loop else p
            b=pts[(i+1)%len(pts)] if i+1<len(pts) or loop else p
            n=(b-a).normalized()
            if i==0:u,v,n=orient(n)
            else:
                v=n.cross(u).normalized()
                u=v.cross(n)
            ring=[self.vert(p+(u*cos(j*2*pi/N)+v*sin(j*2*pi/N))*r) for j in range(N)]
            if prev:self.join(prev,ring,m,True)
            else:first=ring
            prev=ring
        if loop:self.join(ring,first,m,True)
        else:
            self.face(first[::-1],m)
            self.face(ring,m)
