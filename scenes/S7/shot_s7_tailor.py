"""Sandro's open neck. Work on the original cut and the skin in its clearance key.
The binding and its stitches take their weights from the root of the neck.
"""
from math import pi, sin, cos
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import base as B


def ring():
    # The ring stays on the head joint. Plane almost tangent to the left ala.
    ob=bpy.data.objects['CHECK_Septum']
    u=Vector((.86,.51,0)).normalized()
    axis=Vector((-u.y,u.x,0))
    c=Vector((.0133,-.15925,1.65745))
    for i,v in enumerate(ob.data.vertices):
        a,b=2*pi*(i//9)/36,2*pi*(i%9)/9
        spoke=u*cos(a)+Vector((0,0,sin(a)))
        v.co=c+spoke*(.004+.0005*cos(b))+axis*(.0005*sin(b))
    ob.data.update()


def smooth(x, passes=2):
    p=x.copy()
    for _ in range(passes):
        p[1:-1]=.25*p[:-2]+.5*p[1:-1]+.25*p[2:]
    return p


def weights(o, i):
    groups=o.vertex_groups
    return {groups[g.group].name:g.weight for g in o.data.vertices[i].groups}


def mix(groups,ts):
    out={}
    for group,t in zip(groups,ts):
        for k,v in group.items():
            out[k]=out.get(k,0)+t*v
    return out


def assign(o,i,values):
    groups=o.vertex_groups
    for k in weights(o,i):
        if k not in values:groups[k].remove([i])
    for k,w in values.items():
        if k not in groups:groups.new(name=k)
        groups[k].add([i],max(0.,min(float(w),1.)),'REPLACE')


def bary(p,v):
    a,b,c=v
    x,y=np.linalg.lstsq(np.array([b-a,c-a]).T,np.array(p)-a,rcond=None)[0]
    return np.array([1-x-y,x,y]).clip(0.,1.)


def stitches(thread,shirt,old,new):
    # The stitches were sewn on the smooth limit of the original mesh.
    # Carry the placket and roll stitches to their positions on the new limit.
    me=shirt.data
    tris=np.empty((len(me.loop_triangles),3),np.int32)
    me.loop_triangles.foreach_get('vertices',tris.ravel())
    tris=tris[(old[tris,2].max(axis=1)>1420)&(abs(old[tris,0]).min(axis=1)<105)]
    edges=np.empty((len(me.edges),2),np.int32)
    me.edges.foreach_get('vertices',edges.ravel())
    ids=np.concatenate((edges,edges[:,::-1]))
    def limit(v):
        a=np.zeros_like(v)
        np.add.at(a,ids[:,0],v[ids[:,1]])
        return .46*v+.54*a/np.bincount(ids[:,0],minlength=len(v))[:,None]
    src,dst=limit(old),limit(new)
    tree=BVHTree.FromPolygons(src,tris,all_triangles=True)
    vv=thread.data.vertices
    # First come the hem and neck paths in groups of six points per stitch.
    # Last are the button and hole threads, which stay on the unmodified cloth.
    for j in range(0,len(vv)-5,6):
        center=vv[j+2].co*1000.
        if center.z<1435 or abs(center.x)>103:continue
        p,n,k,d=tree.find_nearest(center)
        if d>3.5:continue
        tri=tris[k]
        a=src[tri]
        b=dst[tri]
        if np.max(abs(a-b))<.01:continue
        q=bary(p,a)
        norm=np.cross(b[1]-b[0],b[2]-b[0])
        norm/=max(1.e-7,np.linalg.norm(norm))
        wg=mix([weights(shirt,int(i)) for i in tri],q)
        for i in range(j,j+6):
            off=np.array(vv[i].co)*1000.-np.array(p)
            side,high=np.linalg.lstsq((a[1:]-a[0]).T,off,rcond=None)[0]
            vv[i].co=(q@b+side*(b[1]-b[0])+high*(b[2]-b[0])+norm*np.dot(off,n))*.001
            assign(thread,i,wg)
    thread.data.update()


def fit():
    import humankit as hk
    ring()
    ob=bpy.data.objects
    shirt=ob['CHECK_SupperHenley']
    body=ob['CHECK_Sandro.body']
    surf=hk._Surface(body)
    pts=np.empty_like(surf.co,dtype='f')
    body.data.shape_keys.key_blocks['CHECK_collar_clearance'].data.foreach_get('co',pts.ravel())
    pts*=1000.
    tri=surf.tv[surf.body_tri]
    skin=BVHTree.FromPolygons(pts,tri,all_triangles=True)
    bones=set(body.parent.data.bones.keys())
    old=hk._np_co(shirt.data)*1000
    new=old.copy()
    # 80 gores, the front opened at row 44. Each armhole eliminates
    # seventeen points from rows 39 through 55.
    start=61*80+17-2*17*17
    seam=np.arange(start-81,start)
    newweights={}
    def attach(i,amount):
        p,n,k,d=skin.find_nearest(new[i])
        ref=tri[k]
        at_skin=mix([{key:w for key,w in weights(body,int(j)).items() if key in bones}
                    for j in ref],bary(p,pts[ref]))
        newweights[int(i)]=mix([weights(shirt,int(i)),at_skin],[1.-amount,amount])

    curve=[(0,20.4,1486),(2,28,1492),(4,35.7,1501),(6,42.5,1511),
           (8,48.5,1520),(11,57.5,1529),(15,71,1535.5),(20,91,1539),
           (25,112,1544.5),(30,134,1549),(35,156,1552),(40,180,1553)]
    # Fold up from the collarbone and turn a narrow double thickness
    # inwards. The ends run down into the button stand instead of flaring.
    for j,(rise,gap) in enumerate(((0,7),(1.6,7.3),(4,5.6),(7.8,5.14),
                                  (9.3,4.97),(10.3,4.52),(10.7,3.74),(8.2,2.91))):
        idx=seam+j*81
        for i in range(81):
            k=min(i,80-i)
            a,z=B.at(curve,k)
            t=B.ease(k,0,5)
            side=1 if i<=40 else -1
            a=(a-rise*.035*(1.-t))*pi/180*side
            z+=rise*(.31+.69*t)+1.28*sin(4*a+.2)+.62*sin(7*a-1.4)
            ray=(sin(a),-cos(a),0)
            p,n,_,_=skin.ray_cast((0,-30,z),ray)
            room=gap+.37*sin(6*a+.6)+.21*sin(14*a)-.30*B.ease(k,6,13)
            new[idx[i]]=np.array(p)+np.array(ray)*room
        new[idx]=smooth(new[idx],3)
        for i in idx:attach(i,.985)
    # Give the row beneath it the same fall, dying out over sixty mm.
    # Cut position, UVs and buttons below the open stand stay in place.
    for i in np.where((old[:,2]>1426)&(abs(old[:,0])<152))[0]:
        if seam[0]<=i<start+7*81:continue
        d=np.linalg.norm(old[seam]-old[i],axis=1)
        k=d.argmin()
        if d[k]>=60:continue
        w=np.maximum(0.,1.-((d-d[k])/6.)**2)
        w[d>d[k]+6.]=0.
        w/=w.sum()
        u=1.-B.ease(d[k],0.,60.)
        new[i]+=u*(w@(new[seam]-old[seam]))
        attach(i,u*.94)
    # Round off the little folded corners and nest the facing over
    # the end of each turned section.
    for first,k,side in [(8330,80,-1),(8468,0,1)]:
        for row in range(6):
            for j in range(6):
                i=first-6*row+j
                t=1.-B.ease(row,0,5)
                pos=new[seam[k]-row*81]
                off=old[i]-old[seam[k]-row*81]
                off[2]+=t*[-3.7,-2.1,-.4,2.1,3.,3.6][j]
                off[1]+=t*[0,0,.1,1.2,2.9,3.6][j]
                off[0]-=side*t*max(0.,(j-2)*.83)
                new[i]=(pos+off)*t+new[i]*(1.-t)
                attach(i,1.-.06*row)
    # Keep the animated pull and hem unchanged in each shape.
    delta=.001*(new-old)
    for key in shirt.data.shape_keys.key_blocks:
        for i in newweights:
            key.data[i].co+=Vector(delta[i])
    for i,w in newweights.items():assign(shirt,i,w)
    shirt.data.vertices.foreach_set('co',np.asarray(new*.001,'f').ravel())
    shirt.data.update()
    stitches(ob['CHECK_Topstitch'],shirt,old,new)
