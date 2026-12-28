"""Stitching, ribbed collars and fastenings in the rest frame of the cloth."""
from math import sin,cos,pi,exp
import bpy
import numpy as np
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
import region_guests as G
from region_guests import PREFIX, GARDENER, HOST, GRAN, mesh, material, hk
from region_guests_fabric import vertex_float,attach_weights,norm
from region_guests_material import Shader

RIB_PITCH=.00162
TWIN_NEEDLES=.0042
THREAD_STEP=.0039
TAPE_WIDTH={GARDENER:.015,HOST:.019,GRAN:.018}

def normalize(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1)[...,None],1.e-9)

class Support:
    """Sample adjacent garment weights and surface normal below the trim."""
    def __init__(self,garment):
        me=garment.data
        self.p=hk._np_co(me)
        self.n=norm(me)
        me.calc_loop_triangles()
        self.tri=np.array([t.vertices[:] for t in me.loop_triangles])
        self.bvh=BVHTree.FromPolygons(self.p,self.tri,all_triangles=True)
    def sample(self,pt):
        p,n,i,d=self.bvh.find_nearest(V(pt))
        a,b,c=self.p[self.tri[i]]
        u,v=b-a,c-a
        r=np.array(p)-a
        det=max(1e-18,(u@u)*(v@v)-(u@v)**2)
        t1=((u@r)*(v@v)-(u@v)*(v@r))/det
        t2=((v@r)*(u@u)-(u@v)*(u@r))/det
        bary=np.maximum(0.,[1-t1-t2,t1,t2])
        bary/=np.sum(bary)
        blend=dict(zip(map(int,self.tri[i]),bary))
        return np.array(p),normalize(bary@self.n[self.tri[i]]),blend

def ribbed(w,col):
    m=material(w+' jersey binding',col,.71,Sheen_Weight=.243)
    a=Shader(m)
    u,v=a.attr('Across'),a.attr('Down')
    a.rest=a.node('TexCoord').outputs['Generated']
    g=a.noise(57.,detail=2.)
    rib=a.math('SINE',a.add(a.times(u,2*pi/RIB_PITCH),a.times(g,1.66)))
    dark=a.map(v,.82,.91)
    fibre=a.times(a.map(g,.24,.85,.79,1.13),a.lin(rib,.127,.978))
    fibre=a.times(fibre,a.lin(dark,-.19,1.))
    thread=a.times(a.map(a.math('ABSOLUTE',a.add(v,-.749)),.039,.009),
                   a.map(a.math('COSINE',a.times(u,2*pi/THREAD_STEP)),-.92,-.5))
    base=a.blend(1,col,fibre,'MULTIPLY')
    a.into('Base Color',a.blend(thread,base,(1.4,1.48,1.72),'MULTIPLY'))
    a.bump(a.add(a.lin(rib,.346,.43),thread),.00045,.46)
    return m

def neckband(shirt,loop,w):
    sh=Support(shirt)
    # Follow the scoop of the cut, with the tape running out onto each shoulder.
    c=sh.p[loop].copy()
    n=sh.n[loop].copy()
    for _ in range(2):n=normalize(n+.31*np.roll(n,-1,axis=0)+.31*np.roll(n,1,axis=0))
    D=np.roll(c,-1,axis=0)-np.roll(c,1,axis=0)
    side=normalize(np.cross(D,n))
    out=c-c.mean(0)
    out[:,2]-=.041
    if np.mean(np.sum(side*out,1))<0:side*=-1
    # Keep narrow seam allowance inside the opening. Width varies with pull.
    size=TAPE_WIDTH[w]
    width=(1.+.076*np.sin(np.arange(len(c))*6*pi/len(c))+.041*np.cos(np.arange(len(c))*14*pi/len(c)))
    tape=[(-.125,-.0032),(-.125,.0004),(-.065,.0024),(.05,.0028),(.33,.0024),
          (.68,.002),(.79,.00235),(.867,.00215),(.925,.0008),(.95,-.0011)]
    V0=[];weights=[];uv=[];ff=[]
    count=len(c)
    arclen=np.cumsum(np.linalg.norm(c-np.roll(c,1,axis=0),axis=1))
    for i,(d,h) in enumerate(tape):
        for j,k in enumerate(loop):
            v=c[j]+side[j]*d*size*width[j]
            normal=n[j]
            if d<=.04:wg=(k,k,0)
            else:
                v,n2,wg=sh.sample(v)
                normal=normalize(.31*normal+.69*n2)
            V0.append(v+normal*h)
            weights.append(wg)
            uv.append((arclen[j],d))
            if i:
                a=(i-1)*count+j;b=(i-1)*count+(j+1)%count
                ff.append((a,b,b+count,a+count))
    # The direction of the open edge is an implementation detail of the shirt.
    if np.dot(n[0],np.cross(D[0],side[0]))<0:ff=[f[::-1] for f in ff]
    collar={GARDENER:'DC9F2D',GRAN:'752C2B',HOST:'522E2D'}[w]
    ob=mesh(w+' Neck binding',V0,ff,ribbed(w,collar))
    attach_weights(ob,shirt,weights)
    vertex_float(ob,'Across',np.array(uv)[:,0])
    vertex_float(ob,'Down',np.array(uv)[:,1])
    md=ob.modifiers.new('Eased turn','SUBSURF');md.levels=0;md.render_levels=1
    return ob

def flat_knee(jeans):
    """The extra cloth at a bent knee is pressed flat against the terrace.
    All actors have an upright armature in world space with the origin at Z0.
    Deform only the jeans, after subdivision. The shoes are tucked behind."""
    tree=bpy.data.node_groups.new(PREFIX+'Cotton on tile','GeometryNodeTree')
    tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    nodes=tree.nodes;link=tree.links.new
    inp=nodes.new('NodeGroupInput');out=nodes.new('NodeGroupOutput')
    p=nodes.new('GeometryNodeInputPosition')
    split=nodes.new('ShaderNodeSeparateXYZ');link(p.outputs[0],split.inputs[0])
    fade=nodes.new('ShaderNodeMapRange')
    link(split.outputs['Z'],fade.inputs[0])
    for i,d in enumerate((.008,.045,.00018,.045),1):fade.inputs[i].default_value=d
    minus=nodes.new('ShaderNodeMath');minus.operation='SUBTRACT'
    link(fade.outputs[0],minus.inputs[0]);link(split.outputs[2],minus.inputs[1])
    cmp=nodes.new('ShaderNodeMath');cmp.operation='LESS_THAN'
    link(split.outputs[2],cmp.inputs[0]);cmp.inputs[1].default_value=.045
    xyz=nodes.new('ShaderNodeCombineXYZ');link(minus.outputs[0],xyz.inputs[2])
    delta=nodes.new('GeometryNodeSetPosition')
    link(inp.outputs[0],delta.inputs[0]);link(cmp.outputs[0],delta.inputs['Selection'])
    link(xyz.outputs[0],delta.inputs['Offset']);link(delta.outputs[0],out.inputs[0])
    md=jeans.modifiers.new('Floor pressure','NODES');md.node_group=tree

def fastener(jeans,surf):
    """A small rubbed, dished copper stud set just off the centre seam."""
    m=material('Copper','B68756',.341,Metallic=.89)
    a=Shader(m)
    mark=a.noise(296,a.node('TexCoord').outputs['Generated'])
    a.into('Roughness',a.map(mark,.25,.84,.21,.56))
    a.into('Base Color',a.blend(mark,'73442E','D5A875'))
    rz=[(.005,-.004),(.004,.001),(.008,.0016),(.0092,.0024),(.0095,.0035),(.0092,.0045),
       (.0085,.0051),(.0077,.0051),(.0071,.0049),(.0069,.0043),(.0067,.004),(.0063,.00435),(.004,.0039),(.003,.00435)]
    c,n,w=surf.sample((.009,-.159,.943))
    ang=.084
    ob=G.lathe('Riveted fly button',rz,m,None,32)
    for p in ob.data.vertices:
        x,y,z=p.co
        p.co=V(c)+V((x,-z*cos(ang)-y*sin(ang),y*cos(ang)-z*sin(ang)))
    ob.data.update()
    ob.data.materials.append(material('Recessed copper','593F2E',.63,Metallic=.47))
    for p in ob.data.polygons:
        if p.index//32 in (9,10):p.material_index=1
    attach_weights(ob,jeans,[w]*len(ob.data.vertices))

def belt_carriers(jeans,surf):
    """Short denim strips eased away from the band, twin-stitched at the ends."""
    dye=material('Indigo twill','324262',.75,Sheen_Weight=.24)
    thread=material('Selvedge','715F4E',.76)
    shadow=material('Return','1F2B43',.72)
    vv=[];ff=[];ink=[];weights=[]
    shape=[(-.0066,.00115),(-.006,.0022),(-.0051,.0026),(-.0041,.0022),(.0041,.0022),
           (.0051,.0026),(.006,.0022),(.0066,.00115),(.006,.00025),(-.006,.00025)]
    for side,delta in [(-1,.0014),(1,-.0011)]:
        for j in range(3):
            x,y,h,phi=[(.064,-.149,.942,.28),(.145,-.072,.960,1.33),(.087,.069,.968,2.55)][j]
            for i,off in enumerate([-.024,-.022,-.021,-.019,-.014,0,.013,.018,.02,.021,.023]):
                centre=np.array([side*(x+delta+off*.106),y,h+off+.004*j])
                for k,(d,t) in enumerate(shape):
                    pos=centre+d*np.array([cos(phi),side*sin(phi),-.018])
                    p,n,wt=surf.sample(pos)
                    if abs(off)>.022:t-=.0023
                    else:t+=.0026*exp(-((off+.001)/.014)**2)
                    vv.append(p+n*t)
                    weights.append(wt)
                    if i:
                        l=len(vv)-1;step=len(shape);q=l+1 if k<step-1 else l-step+1
                        ff.append((l-step,q-step,q,l))
                        ink.append(2 if k>=7 else int(k in (1,5) or i in (2,9)))
    ob=mesh('Belt loops',vv,ff,dye)
    ob.data.materials.append(thread);ob.data.materials.append(shadow)
    ob.data.polygons.foreach_set('material_index',np.array(ink,dtype='i'))
    attach_weights(ob,jeans,weights)
    md=ob.modifiers.new('Turned edges','SUBSURF');md.levels=0;md.render_levels=1

def denim_trim(jeans):
    surf=Support(jeans)
    fastener(jeans,surf)
    belt_carriers(jeans,surf)
    if G.B.STATE=='B':flat_knee(jeans)
    else:seat(jeans)

def seat(jeans):
    """Tension where the indigo jeans meet the stool. Settle the weight on
    the top surface and let the underside of each thigh drape past its edge."""
    tree=bpy.data.node_groups.new(PREFIX+'Denim at seat','GeometryNodeTree')
    tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    nodes=tree.nodes;link=tree.links.new
    inp=nodes.new('NodeGroupInput');out=nodes.new('NodeGroupOutput')
    p=nodes.new('GeometryNodeInputPosition')
    split=nodes.new('ShaderNodeSeparateXYZ');link(p.outputs[0],split.inputs[0])
    z=split.outputs['Z']
    xy=nodes.new('ShaderNodeVectorMath');xy.operation='MULTIPLY'
    link(p.outputs[0],xy.inputs[0]);xy.inputs[1].default_value=(1.,1.,0.)
    far=nodes.new('ShaderNodeVectorMath');far.operation='LENGTH';link(xy.outputs[0],far.inputs[0])
    fade=nodes.new('ShaderNodeMapRange')
    fade.interpolation_type='SMOOTHSTEP'
    link(far.outputs['Value'],fade.inputs[0])
    for i,d in enumerate((.197,.157,0.,1.),1):fade.inputs[i].default_value=d
    def mathnode(op,x,y):
        a=nodes.new('ShaderNodeMath');a.operation=op
        for i,v in enumerate([x,y]):
            if hasattr(v,'node'):link(v,a.inputs[i])
            else:a.inputs[i].default_value=v
        return a.outputs[0]
    area=mathnode('GREATER_THAN',z,.346)
    pen=mathnode('MAXIMUM',0.,mathnode('SUBTRACT',G.B.STOOL[2]+.00025,z))
    xyz=nodes.new('ShaderNodeCombineXYZ')
    link(mathnode('MULTIPLY',fade.outputs[0],pen),xyz.inputs[2])
    move=nodes.new('GeometryNodeSetPosition')
    link(inp.outputs[0],move.inputs[0]);link(area,move.inputs[1]);link(xyz.outputs[0],move.inputs['Offset'])
    link(move.outputs[0],out.inputs[0])
    jeans.modifiers.new('Compressed denim','NODES').node_group=tree
