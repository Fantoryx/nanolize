"""Footwear with chalky canvas, foxing and small worn fastenings."""
from math import cos,sin,pi
import numpy as np
from region_guests import B, hk, material, mesh, SHOES, GARDENER, HOST, GRAN
from region_guests_trim import Support
from region_guests_fabric import vertex_float,attach_weights,fade,setverts
from region_guests_material import Shader

LACING_ROWS=5
EYELET_SIDES=9

def upper(ob,w):
    # Both low shoes were fitted with calf-length linings. Turn the lining
    # down inside the trouser leg and leave a short, close knit cuff at the ankle.
    co=hk._np_co(ob.data)
    x,y,z=co.T
    sock=np.zeros(len(co))
    if w!=GRAN:
        for comp in hk._components(ob.data):
            p=co[comp]
            if np.max(p[:,2])<.16:continue
            t=fade(.068,.147,p[:,2])
            p[:,:2]-=(p[:,:2]-p[:,:2].mean(0))*(t*.19)[:,None]
            p[:,2]=np.minimum(.119,p[:,2]-.84*np.maximum(0.,p[:,2]-.089))
            co[comp]=p
            sock[comp]=1.
        # The fitted rig plants the foot, but subdivision pulls the
        # canvas sole back off the tile. Restore the thickness at the ball.
        drop=.00152 if w==GARDENER and B.STATE=="D" else .00057
        co[:,2]-=drop*fade(.018,.004,z)
        # The sole under the heel builds up to meet the same tile as the
        # tread. Preserve the instep above, and the toe spring in front.
        distance=z-.024*fade(-.118,.023,y)-.006*fade(-.166,-.21,y)
        if w==GARDENER and B.STATE=='D':
            heel=.0245*fade(-.117,.019,y)*fade(.074,.029,z)
            co[:,2]-=np.minimum(np.maximum(0.,z-.00022),heel)
        setverts(ob.data,co)
    else:distance=z
    vertex_float(ob,'SoleHeight',distance)
    vertex_float(ob,'Lining',sock)
    ob.add_rest_position_attribute=True
    col={GARDENER:'C8BFA8',HOST:'3A2A23',GRAN:'482E2B'}[w]
    m=material(w+' Worn shoe',col,.72,Sheen_Weight=.098)
    a=Shader(m)
    dust=a.noise(67.,detail=4)
    grain=a.noise(741.,detail=2)
    h=a.attr('SoleHeight')
    edge=.023 if w!=GRAN else .012
    sole=a.map(h,edge+.001,edge-.0005)
    low=a.map(h,.009,.005)
    base=a.blend(1.,col,a.map(grain,.18,.69,.78,1.12),'MULTIPLY')
    tyre=('BCB8A2' if w==GARDENER else '3B302C')
    sand='7B6249' if w==GARDENER else '271E1A'
    rubber=a.blend(low,tyre,sand)
    rubber=a.blend(a.map(a.math('ABSOLUTE',a.add(h,-edge+.004)),.002,.0008),rubber,(.52,.43,.37),'MULTIPLY')
    base=a.blend(sole,base,rubber)
    base=a.blend(a.attr('Lining'),base,'766855' if w==GARDENER else '241C18')
    dirt=a.times(a.map(h,.064,.007),a.map(dust,.36,.82,0.,.72))
    a.into('Base Color',a.blend(dirt,base,'8B735A' if w==GARDENER else '6A513E'))
    a.into('Roughness',a.map(dust,.16,.81,.54 if w==GARDENER else .32,.785))
    a.bump(grain,.00062,.52);a.bump(dust,.0012,.34)
    ob.data.materials[0]=m
    for p in ob.data.polygons:p.material_index=0

def laces(ob):
    """Baked to the canvas upper, with shallow, slightly uneven crossovers."""
    bvh=Support(ob)
    vv=[];ff=[];weights=[];idx=[]
    def point(p,w):
        vv.append(p)
        weights.append(w)
    def face(f,k):
        ff.append(f);idx.append(k)
    def ray(x,y):
        pt,N,k,dist=bvh.bvh.ray_cast((x,y,.165),(0.,0.,-1.))
        if pt is None:pt=(x,y,.075)
        p,n,w=bvh.sample(pt)
        return p,w
    def eye(x,y):
        n=EYELET_SIDES
        p,w=ray(x,y)
        for k,r in enumerate([.0015,.0021,.0034,.00365]):
            for j in range(n):
                a=2*pi*j/n
                i=len(vv)
                h,t=ray(x+r*cos(a),y+r*sin(a))
                point(h+np.array([0,0,(-.0007,.0014,.0012,-.0017)[k]]),t)
                if k:
                    b=i+1 if j<n-1 else i-n+1
                    face((i-n,i,b,b-n),1)
    def lace(path,h):
        path=np.array(path)
        for i,(x,y) in enumerate(path):
            t=i/(len(path)-1)
            q=path[min(i+1,len(path)-1)]-path[max(0,i-1)]
            n=np.array([q[1],-q[0]])/max(.0001,np.linalg.norm(q))
            for j,(d,dh) in enumerate([[-.00188,0],[0.,.001],[.00188,0.],[0.,-.001]]):
                u,v=path[i]+n*d
                p,w=ray(u,v)
                p[2]+=dh-.0011+h*min(1.,sin(pi*t)*2.7)
                a=len(vv);point(p,w)
                if i:
                    b=a+1 if j<3 else a-3
                    face((a-4,b-4,b,a),0)
    for side in [-1,1]:
        def anchor(i,d):return (side*(.183-.002*i/5+d*(.0133+.00102*i)), -.151+.015*i+.0015*d*side)
        for i in range(LACING_ROWS):
            for d in (-1,1):
                eye(*anchor(i,d))
                if i+1<LACING_ROWS:
                    lace(np.linspace(anchor(i,d),anchor(i+1,-d),9),.0035 if d==1 else .0059)
        lace(np.linspace(anchor(0,1),anchor(0,-1),11),.004)
        for d in [-1,1]:
            a=np.linspace(0,2*pi,21)
            loop=np.stack([.182*side+d*.028*(1-np.cos(a))*.5,-.095+.01*np.sin(a)+.002*np.cos(a)*side],axis=1)
            lace(loop,.0074)
    lace_material=material('Flat cotton laces','D4CDBD',.81,Sheen_Weight=.28)
    loops=mesh('Laces',vv,ff,lace_material)
    loops.data.materials.append(material('Worn eyelets','8E8270',.48,Metallic=.63))
    loops.data.polygons.foreach_set('material_index',np.array(idx,dtype='i'))
    attach_weights(loops,ob,weights)

def fit(arm,w):
    ob=hk.parts(arm)[SHOES[w]]
    upper(ob,w)
    if w==GARDENER:laces(ob)
