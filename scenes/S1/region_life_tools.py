"""Small lofts and baked skin animation. All coordinates are metres, right/forward/up."""
from math import atan, pi, tau, sin, cos, radians, sqrt
import bpy
import numpy as np
from mathutils import Vector as V, Matrix, Euler
from collections import defaultdict
import base

T = Matrix.Translation
I = Matrix.Identity(4)
O = V((0,0,0))
X,Y,Z = (V(axis) for axis in ((1,0,0),(0,1,0),(0,0,1)))
SIDES = (-1,1)
D = radians
mix = base.mix
ease = base.ease
clamp = base.clamp


def R(x=0., y=0., z=0.):
    return Euler((x,y,z)).to_matrix().to_4x4()


def swing(p, x=0.,y=0.,z=0.,move=O):
    p = V(p)
    return T(p+V(move)) @ R(x,y,z) @ T(-p)


def along(a,b,u,v):
    """Carry an axis a..b to u..v, with its origin locked to u."""
    a,b,u,v = map(V,(a,b,u,v))
    return T(u) @ (b-a).rotation_difference(v-u).to_matrix().to_4x4() @ T(-a)


def world(x,y,az):
    return (x*cos(D(az))+y*sin(D(az)), -x*sin(D(az))+y*cos(D(az)))


def smooth_rows(rows,steps=2):
    """Rounded transitions through measured cross-sections."""
    out=[]
    for i in range(len(rows)-1):
        a,b,c,d=rows[max(0,i-1)],rows[i],rows[i+1],rows[min(i+2,len(rows)-1)]
        for j in range(steps):
            t=j/steps
            out.append(tuple(B+.5*t*((C-A)+t*(2*A-5*B+4*C-D+t*(3*(B-C)-A+D)))
                             for A,B,C,D in zip(a,b,c,d)))
    return out+[rows[-1]]


def pick(a,b,t):
    if t<=0 or a==b:return a
    if t>=1:return b
    return (a,b,t)


def bands(v,i):
    return v[i] if isinstance(v,list) else v


class Skin:
    """Join detail on construction. w on each ring is a bone, or (bone1,bone2,w2)."""
    def __init__(self, parent=None, offset=I, tag=''):
        if parent is None:
            self.verts, self.faces, self.shades, self.smooth = [],[],[],[]
            self.groups = defaultdict(list)
            self.space = I
            self.tag = ''
        else:
            self.__dict__ = parent.__dict__.copy()
            self.space = parent.space @ offset
            self.tag = parent.tag+tag

    def local(self,offset=I,tag=''):
        return Skin(self,offset,tag)

    def point(self, v, w):
        i=len(self.verts)
        self.verts.append(self.space @ V(v))
        if isinstance(w,dict):
            for k,amount in w.items():
                if amount>0:self.groups[(self.tag+k,amount)].append(i)
        elif isinstance(w,tuple):
            a,b,t = w
            self.groups[(self.tag+a,1-t)].append(i)
            self.groups[(self.tag+b,t)].append(i)
        elif w:
            self.groups[(self.tag+w,1.)].append(i)
        return i

    def face(self, f, ma, smooth=True):
        self.faces.append(f)
        self.shades.append(ma)
        self.smooth.append(smooth)

    def net(self,rows,mat,weights=None,loop=True,cap=False,flip=False,smooth=True):
        last = None
        for j,row in enumerate(rows):
            w = bands(weights,j)
            ids = [self.point(v,bands(w,k)) for k,v in enumerate(row)]
            n=len(ids)
            if last is None:
                if cap:self.face(tuple(ids if flip else reversed(ids)),bands(bands(mat,0),0),False)
            else:
                m = bands(mat,j-1)
                for i in range(n if loop else n-1):
                    h=(i+1)%n
                    f=(last[i],last[h],ids[h],ids[i])
                    self.face(f[::-1] if flip else f,bands(m,i),smooth)
            last=ids
        if cap:self.face(tuple(reversed(ids) if flip else ids),bands(bands(mat,-1),0),False)

    def ell(self, c,r,ma,w=None,n=12,k=8,rot=I):
        c=V(c)
        a,b,h=r
        rows=[]
        for j in range(k+1):
            u=(j/k-.5)*(pi-.08)
            rows.append([c+rot@V((a*cos(t)*cos(u),b*sin(t)*cos(u),h*sin(u)))
                        for t in circle(n)])
        self.net(rows,ma,w,cap=True)

    def tube(self, pts, sizes, ma, w=None,n=10,ref=X):
        """Variable circular/elliptic sections along a path. ref controls roll."""
        p=list(map(V,pts))
        rows=[]
        x=V(ref)
        for j,c in enumerate(p):
            t=(p[min(j+1,len(p)-1)]-p[max(j-1,0)]).normalized()
            y=t.cross(x)
            if y.length<.001:y=t.orthogonal()
            y.normalize()
            x=y.cross(t)
            r=bands(sizes,j)
            a,b=r if isinstance(r,tuple) else (r,r)
            rows.append([c+x*(a*cos(u))+y*(b*sin(u)) for u in circle(n)])
        self.net(rows,ma,w,cap=True)

    def loft(self, rows, mat,w=None,n=24,warp=None):
        """Anatomical sections, in increasing Y. Each is y, half-width, floor, crown."""
        rings=[]
        for i,(y,r,l,h) in enumerate(rows):
            ring=[]
            for a in circle(n):
                p=V((r*cos(a),y,(h+l)*.5-(h-l)*.5*sin(a)))
                ring.append(warp(i,a,p) if warp else p)
            rings.append(ring)
        self.net(rings,mat,w,cap=True)

    def object(self,coll,name,palette):
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.verts,[],self.faces)
        rest=me.attributes.new('LIFE_rest','FLOAT_VECTOR','POINT')
        rest.data.foreach_set('vector',np.asarray(self.verts,dtype=np.float32).ravel())
        slots={m:i for i,m in enumerate(dict.fromkeys(self.shades))}
        for m in slots:me.materials.append(palette[m])
        me.polygons.foreach_set('material_index',[slots[m] for m in self.shades])
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=bpy.data.objects.new(name,me)
        coll.objects.link(ob)
        groups={}
        for (key,t),ids in self.groups.items():
            if key not in groups:groups[key]=ob.vertex_groups.new(name=key)
            groups[key].add(ids,t,'REPLACE')
        return ob


def circle(n):
    return [tau*i/n for i in range(n)]


def tracks(action,path,time,values,group):
    """Write sorted keys directly, including shutter neighbours."""
    co=np.empty(len(time)*2,dtype=np.float32)
    co[::2]=time
    for i,col in enumerate(np.asarray(values).T):
        if np.max(np.abs(col))<1e-7 and 'quaternion' not in path:continue
        fc=action.fcurves.new(path,index=i,action_group=group)
        keys=fc.keyframe_points
        if np.ptp(col)<1.e-7:
            keys.insert(time[0],float(col[0]))
            continue
        keys.add(len(time))
        co[1::2]=col
        keys.foreach_set('co',co)
        keys.foreach_set('interpolation',[1]*len(time)) # LINEAR
        fc.update()


def install(coll,name,skin,palette,center,az,motion=None,step=2,scale=1,full_rate=None):
    """One mesh, one rig. The route is independent of the deforming bones."""
    name='LIFE_'+name
    ob=skin.object(coll,name,palette)
    obj=ob
    if motion:
        arm=bpy.data.armatures.new(name+'_skeleton')
        obj=bpy.data.objects.new(arm.name,arm)
        coll.objects.link(obj)
        obj.show_in_front=True
        ob.parent=obj
        layout=bpy.context.view_layer.objects
        original=layout.active
        layout.active=obj
        bpy.ops.object.mode_set(mode='EDIT')
        # Centroids keep the controls inside each animal, and local keys small.
        pivots={}
        vv=np.array(skin.verts)
        grouped=defaultdict(list)
        for (key,t),ids in skin.groups.items():grouped[key].extend(ids)
        for key,ids in grouped.items():
            pivot=V(vv[ids].mean(axis=0))
            b=arm.edit_bones.new(key)
            b.head=pivot
            b.tail=pivot+Y*.07
            pivots[key]=pivot
        bpy.ops.object.mode_set(mode='OBJECT')
        layout.active=original
        modifier=ob.modifiers.new('LIFE_skin','ARMATURE')
        modifier.object=obj
        modifier.use_bone_envelopes=False
    obj.rotation_euler.z=-D(az)
    obj.scale=(scale,)*3
    if not motion and not callable(center):
        obj.location=center
        return ob
    action=bpy.data.actions.new(name+'_performance')
    frames=list(range(-step,base.FRAMES+2*step,step))
    if full_rate:
        # Sample at every frame while the action is near the lens, including
        # a short lead-in to preserve subframe motion at the shutter edges.
        frames=sorted(set(frames).union(range(full_rate[0],full_rate[1]+1)))
    if callable(center):
        centers=[center(f) for f in frames]
        tracks(action,'location',frames,centers,'Path')
    else:obj.location=center
    if motion:
        sequence=[motion(f) for f in frames]
        for key,pivot in pivots.items():
            loc,quat=[],[]
            prev=None
            for pose in sequence:
                mat=pose[key]
                loc.append(tuple(mat @ pivot-pivot))
                q=mat.to_quaternion()
                if prev is not None and prev.dot(q)<0:q.negate()
                quat.append(tuple(q))
                prev=q
            path='pose.bones["'+key+'"].'
            tracks(action,path+'location',frames,loc,key)
            if np.max(np.abs(np.array(quat)[:,1:]))>1.e-7:
                tracks(action,path+'rotation_quaternion',frames,quat,key)
    obj.animation_data_create().action=action
    return ob


def step_arc(phase, travel, stance):
    """One stride. Relative foot motion cancels route velocity while loaded.

    Return the forward offset, the height pulse, and the progress of the swing.
    Position and velocity match at toe-off and heel-strike.
    """
    t = phase%1
    u = clamp((t-stance)/(1-stance))
    return travel*(stance/2 - t + ease(u)), sin(pi*u)**2, u


def ground(p,az,center,fn,scale=1.):
    dx,dy=world(p[0]*scale,p[1]*scale,az)
    return (fn(center[0]+dx,center[1]+dy)-center[2])/scale


def slope(p,probe,distance=.099):
    """Orient local X and Y along the grade under each planted foot."""
    forward=atan((probe(p+Y*distance)-probe(p-Y*distance))/(distance*2))
    side=atan((probe(p+X*distance)-probe(p-X*distance))/(distance*2))
    return R(forward,-side)


def hinge(a,b,L1,L2,pole):
    """Nearest solution in the plane a, b, pole+a. Limited stretch on a slope."""
    axis=b-a
    length=axis.length
    axis.normalize()
    offset=(length*length+L1*L1-L2*L2)/(2*length)
    perp=(pole-axis*pole.dot(axis)).normalized()
    return a+axis*offset+perp*sqrt(max(.0004,L1*L1-offset*offset))


def pulse(f,peak,rise,fall=None):
    """Asymmetric raised cosine, zero outside the event."""
    t=(f-peak)/(rise if f<peak else (fall or rise))
    if abs(t)>1:return 0.
    return .5+.5*cos(pi*t)


def rounded_min(a,b,band):
    """C1 limit, with an exact straight section on either side of the blend."""
    return min(a,b)-.25*max(0.,band-abs(a-b))**2/band


def ungulate(joints,start,foot,bend,fore):
    """Hinge solve from shoulder (or hip) to the fetlock with a free hock.

    Limit the hock bend to the arc the stifle can reach. At full extension
    allow the shoulder blade to slide inside the trunk rather than changing
    segment length or moving a planted foot. The carpus and the tarsus bend
    in opposite directions.
    """
    from math import acos
    hip,knee,hock,pad=joints
    l1=(knee-hip).length
    l2=(hock-knee).length
    l3=(pad-hock).length
    axis=start-foot
    distance=axis.length
    axis.normalize()
    reach=rounded_min(distance,l1+l2+l3-.014,.051)
    start=foot+axis*reach
    limit=(reach**2+l3**2-(l1+l2-.006)**2)/(2*reach*l3)
    alpha=rounded_min(bend,acos(max(-1.,min(1.,limit))),.212)
    flex=fore*(Y-axis*axis.y).normalized()
    heel=foot+l3*(axis*cos(alpha)+flex*sin(alpha))
    middle=hinge(start,heel,l1,l2,-Y*fore)
    return start,middle,heel
