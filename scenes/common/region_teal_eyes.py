"""Lash rows and waterline built on the margin loops of Lucia's eyelids.
Transfer all shape deltas to the new tapered strands. All lengths in mm.
"""
from math import pi, sin, cos
import numpy as np
import bpy
import humankit as hk
from mathutils import Vector as V
from region_teal_portrait import data,setdata,Pencil

PREFIX='TEAL_'
SEED=3726
UPPER=113
LOWER=49
CROWN_COUNT=28
# Order from the lower midpoint to the tear duct, upper lid and back.
MARGIN=[6828,6831,6834,11695,6837,6856,6853,6850,6847,6886,6844,6841,6838,6785,
        6784,6790,6793,6796,6799,6802,6805,6808,6811,11693,6814,6817,6820,6825]
MENISCUS=[13370,13368,13367,13378,13362,13361,13360,13365,13363,13364,13369,13371,13359,
          13352,13353,13358,13357,13356,13355,13354,13377,13376,13375,13379,13366,13374,13373,13372]

def material(name,c,r):
    m=bpy.data.materials.new(PREFIX+name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*c,1.)
    p.inputs['Roughness'].default_value=r
    return m,p

def enamel(P):
    # A little daylight under the incisors, slight variations of enamel.
    o=P['teeth'];m=o.data
    rng=np.random.default_rng(SEED)
    x=data(m.vertices,'co',3)
    delta=np.zeros_like(x)
    pigment=np.ones_like(x)
    for j,ids in enumerate(hk._components(m)):
        y=x[ids]*1000
        mid=y.mean(0)
        center=abs(mid[0])
        above=mid[2]>1514
        if j==0 or len(ids)>190:
            # Gums with the corresponding row, far less shift at the molars.
            high=np.clip((y[:,2]-1514)*.19,0,1)
            delta[ids,2]=.00189*high*np.clip((-y[:,1]-110)*.037,0,1)
            continue
        a=np.clip((-mid[1]-104)/34,0,1)
        d=np.array([rng.uniform(-.12,.12),rng.uniform(-.14,.11),rng.uniform(-.22,.22)])
        if above:
            d[2]+=1.94
            d[1]-=.51
            # Central teeth extend a fraction below their neighbours.
            if center<5:d[2]-=.32
            if 6<center<11:d[2]+=.26
        else:d[2]-=.18
        tooth=(y-mid)*np.array([rng.uniform(.016,.052),0,rng.uniform(.011,.088)])
        tooth[:,1]+=rng.uniform(-.08,.09)*(y-mid)[:,0]
        # The incisors are flatter and broader at the cutting edge.
        # Let the underlying warmer dentine show through near the root.
        upper=mid[2]>1524
        edge=np.clip((mid[2]-y[:,2])*(.22 if upper else -.22),0,1)
        base=np.clip((y[:,2]-mid[2])*(.25 if upper else -.25),0,1)
        if upper and center<17.8:
            tooth[:,0]+=(y[:,0]-mid[0])*edge*(.068 if center<6 else .042)
            lateral=(y[:,0]-mid[0])/3.65
            tooth[:,2]+=edge*(.076*lateral*sin(j*2.)-.24*lateral**2)
            d[2]-=.126 if center<6 else .047
        delta[ids]=.001*(tooth+d)*a
        pigment[ids]=rng.uniform(.906,1.07)*np.array([1.,.991,.973 if center>11 else 1.])
        pigment[ids]*=np.array([1.075,1.016,.925])+edge[:,None]*np.array([-.045,.004,.055])-base[:,None]*np.array([.016,.083,.116])
    for k in m.shape_keys.key_blocks:
        setdata(k.data,'co',data(k.data,'co',3)+delta)
    at=m.attributes.new(PREFIX+'Enamel','FLOAT_VECTOR','POINT')
    setdata(at.data,'vector',pigment)
    c=Pencil(m.materials[0])
    c.color('MULTIPLY',1.,c.attr(at.name).outputs['Vector'])
    c.p.inputs['Coat Weight'].default_value=.38
    c.p.inputs['Coat Roughness'].default_value=.143
    c.p.inputs['Subsurface Weight'].default_value=.19
    c.p.inputs['Subsurface Scale'].default_value=.00069
    c.p.inputs['Subsurface Radius'].default_value=(.7,.53,.43)

class Row:
    def __init__(self,o,body):
        self.co=hk._np_co(body.data)*1000
        self.points=[];self.weights=[];self.tris=[];self.mats=[]
        self.obj=o
        self.delta=[]
        self.body=body
    def mirror(self,L):
        co=self.co
        return [int(np.argmin(((co-co[i]*(-1,1,1))**2).sum(1))) for i in L]
    def strand(self,path,weights,radii,closed,side,material,segments):
        prev=None
        for i,(p,wt,r,dp) in enumerate(zip(path,weights,radii,closed)):
            ax=V(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            u=ax.orthogonal().normalized() if prev is None else (u-ax*u.dot(ax)).normalized()
            v=ax.cross(u)
            ids=[]
            for j in range(segments):
                a=2*pi*j/segments
                point=V(p)+(cos(a)*u+sin(a)*v)*float(r)
                ids.append(len(self.points))
                self.points.append(point*.001)
                self.weights.append(wt)
                self.delta.append((side,np.asarray(dp)*.001))
            if prev:
                for j in range(segments):
                    self.tris.append((prev[j-1],prev[j],ids[j],ids[j-1]))
                    self.mats.append(material)
            prev=ids
    def finish(self):
        m=bpy.data.meshes.new(PREFIX+'Lid_margins')
        m.from_pydata(self.points,[],self.tris);m.update()
        hair,p=material('Dark_lashes',(.053,.023,.011),.385)
        water,p=material('Wet_lower_lid',(.43,.19,.153),.115)
        p.inputs['Transmission Weight'].default_value=.52
        p.inputs['IOR'].default_value=1.365
        p.inputs['Coat Weight'].default_value=.5
        p.inputs['Coat Roughness'].default_value=.091
        m.materials.append(hair);m.materials.append(water)
        m.polygons.foreach_set('material_index',np.asarray(self.mats,np.int32))
        m.polygons.foreach_set('use_smooth',np.ones(len(self.mats),bool))
        o=self.obj;o.data=m
        o.vertex_groups.clear()
        o.vertex_groups.new(name='head').add(list(range(len(self.points))),1.,'REPLACE')
        src=self.body.data.shape_keys.key_blocks
        a,b,t=map(np.asarray,zip(*self.weights))
        xy=np.asarray(self.points)
        dl=np.array([v if s==-1 else np.zeros(3) for s,v in self.delta])
        dr=np.array([v if s==1 else np.zeros(3) for s,v in self.delta])
        basis=data(src[0].data,'co',3)
        for q in src:
            if q==src[0]:o.shape_key_add(name=q.name);continue
            if not q.name.startswith(('eye','cheek','brow')):continue
            dv=data(q.data,'co',3)-basis
            result=xy+dv[a]*(1-t[:,None])+dv[b]*t[:,None]
            if q.name=='eyeBlinkLeft':result+=dr
            if q.name=='eyeBlinkRight':result+=dl
            key=o.shape_key_add(name=q.name)
            setdata(key.data,'co',result)
        m.update()

def lashes(P):
    o=P['lashes'];body=P['body']
    row=Row(o,body);co=row.co
    rng=np.random.default_rng(SEED+1)
    for s in (-1,1):
        outer=MARGIN if s==1 else row.mirror(MARGIN)
        inner=MENISCUS if s==1 else row.mirror(MENISCUS)
        def interp(curve,t):
            i=min(len(curve)-2,int(t))
            a,b=curve[i:i+2];q=t-i
            return co[a]*(1-q)+co[b]*q,(a,b,q)
        for top,count in [(True,UPPER),(False,LOWER)]:
            ids=outer[9:21] if top else [outer[i] for i in range(4,-9,-1)]
            pts=co[ids]
            # Roughly even spacing along the margin, minor natural clustering.
            measure=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
            for j in range(count):
                t=(j+.5+rng.uniform(-.42,.42))/count
                p,w=interp(ids,np.interp(t*measure[-1],measure,np.arange(len(pts))))
                p=p+np.array([0,.064,.21 if top else -.12])+rng.normal(0,.124,3)
                cluster=sin(t*18*pi+.47*s)
                length=(6.84 if top else 4.24)*(.37+.63*sin(t*2.63))*rng.uniform(.74,1.22)
                length*=1.-.53*t**14
                sweep=s*(-.145+.89*t+.115*cluster+rng.normal(0,.104))
                up=rng.uniform(.05,.37) if top else rng.uniform(-.87,-.55)
                r=rng.uniform(.037,.07) if top else rng.uniform(.029,.055)
                path=[];rs=[];fold=[]
                for u in np.linspace(0,1,6):
                    v=np.array([sweep*u,-.84*u+.21*u*u,up*u+( .34 if top else -.09)*u*u])
                    path.append(p+length*v)
                    rs.append(r*(1.-.81*u*u)*(1.+.168*t if top else 1.))
                    # The original squint tucks upper rim vertices under the
                    # lower lid. Carry the hair roots out to the closed seam.
                    guard=(sin(pi*t)**.61 if top else 0.)
                    d=np.array([s*(t-.2)*.175*u,(.242+.102*t if top else .07)*u,
                              -u*(up+1.249+.24*t+cluster*.108) if top else -.07*u])*length
                    fold.append(d+guard*np.array([0.,-1.768-.33*t,1.93-1.61*t]))
                row.strand(path,[w]*6,rs,fold,s,0,3)
        path=[];weights=[];rs=[]
        ids=[inner[i] for i in range(6,-9,-1)]
        for x in np.linspace(0,1,62):
            p,w=interp(ids,x*(len(ids)-1))
            path.append(p+[0,-.21,.162])
            weights.append(w)
            rs.append(.086+.189*sin(pi*x)**.45+.153*math_exp(x))
        row.strand(path,weights,rs,np.zeros((len(path),3)),s,1,7)
    row.finish()

def math_exp(q):
    return np.exp(-((q-.12)/.12)**2)

def make(P):
    enamel(P)
    lashes(P)
