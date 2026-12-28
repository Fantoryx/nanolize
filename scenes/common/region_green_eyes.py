"""Contact at the eyelids, individually curved lashes, wet optics."""
from math import sin,cos,pi
from mathutils import Vector as V
import bpy
import numpy as np
from region_green_person import hk,rgb
import base as B

LASH_SEED=36945
N_UPPER=92
N_LOWER=51
# These two rows are the external lid margin in the common skin topology.
UPPER=(6847,6844,6841,6838,6785,6784,6790,6793,6796,6799,6802,6805)
LOWER=(6856,6837,6834,6831,6828,6825,6820,6817,6814,6811,6808,6805)

def material(name,tone,rough,spec,wetness):
    mat=bpy.data.materials.new('GREEN_'+name)
    mat.use_nodes=True
    p=hk._principled(mat)
    p.inputs['Base Color'].default_value=(*rgb(tone),1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Specular IOR Level'].default_value=spec
    p.inputs['Coat Weight'].default_value=wetness
    p.inputs['Coat Roughness'].default_value=.043
    return mat

def lashes(parts):
    rng=np.random.default_rng(LASH_SEED)
    body=parts['body']
    original=parts['lashes']
    skin=hk._np_co(body.data)
    flip=V((-1,1,1))
    verts=[];polys=[];col=[];weights=[];rows=[]
    # Replace the proxy alpha cards with fibres grown from both eyelids.
    for side in (1,-1):
        for which,guides in enumerate((UPPER,LOWER)):
            lower=bool(which)
            ids=np.array(guides)
            if side<0:
                target=skin[ids]*np.array(flip)
                ids=np.array([np.argmin(((skin-x)**2).sum(1)) for x in target])
            start=len(rows)
            rows.extend(ids)
            base=skin[ids]
            distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(base,axis=0),axis=1))]
            distance/=distance[-1]
            def guide(f):
                i=min(len(ids)-2,max(0,np.searchsorted(distance,f)-1))
                t=(f-distance[i])/(distance[i+1]-distance[i])
                w=np.zeros(len(ids))
                for j,u in enumerate(((1-t)**3,3*t**3-6*t*t+4,-3*t**3+3*t*t+3*t+1,t**3)):
                    w[np.clip(i+j-1,0,len(ids)-1)]+=u/6
                return V(w@base),w
            def ring(points,i,material,w):
                offset=len(verts)
                n=len(points)
                verts.extend(points)
                weights.extend([(start,w)]*n)
                if i:
                    for j in range(n):
                        k=(j+1)%n
                        polys.append((offset-n+j,offset-n+k,offset+k,offset+j))
                        col.append(material)
            N=N_LOWER if lower else N_UPPER
            for j in range(N):
                f=.073+.854*(j+rng.uniform(.04,.94))/N
                q,w=guide(f)
                length=(.0038 if lower else .0071)*rng.uniform(.63,1.18)*(.56+.47*sin((f-.02)*pi))
                delta=rng.normal(0,.00014)
                q.y-=.00013
                q.z+=delta+(-.00036 if lower else .00015)
                radius=(.000056 if lower else .000119)*rng.uniform(.63,1.13)
                curl=rng.uniform(.13,.37)
                fan=.88*(f-.35)+rng.normal(0,.112)
                for i,t in enumerate((0,.12,.36,.66,.87,1.)):
                    r=radius*(1.03-.91*t*t)
                    p=q+V((side*(fan+.26*t),-(.84-.22*t),(-.28-.61*t if lower else -.19+curl+.462*t)))*(length*t)
                    ring([p+V((cos(a),.12*sin(a),sin(a)))*r for a in (0,2*pi/3,4*pi/3)],i,0 if j%5 else 1,w)
            # A narrow catching edge just inside the waterline.
            for i,f in enumerate(np.linspace(.008,.985,69)):
                q,w=guide(f)
                q.y-=.000065
                q.z+=.000105 if lower else -.000041
                radius=(.00028 if lower else .000185)*(.37+.68*sin(pi*f)**.43)
                ring([q+V((0,-.86*cos(a),sin(a)))*radius for a in np.arange(6)*pi/3],i,2,w)
    me=bpy.data.meshes.new('GREEN_lashline')
    me.from_pydata(verts,[],polys);me.update()
    me.materials.append(material('umber','401F13',.39,.21,.02))
    me.materials.append(material('sienna','7A4327',.49,.19,.015))
    water=material('wet_edge','AD6654',.104,.64,.78)
    p=hk._principled(water)
    p.inputs['Subsurface Weight'].default_value=.67
    p.inputs['Subsurface Scale'].default_value=.00082
    me.materials.append(water)
    for f,k in zip(me.polygons,col):f.material_index=k;f.use_smooth=True
    old=original.data
    original.data=me
    original.vertex_groups.clear()
    original.vertex_groups.new(name='head').add(list(range(len(verts))),1.,'REPLACE')
    # The line shares the actual skin's blink, squint, wide eye and smile shapes.
    original.shape_key_add(name='Basis')
    coords=hk._np_co(me)
    rows=np.array(rows)
    w=np.zeros((len(verts),len(rows)),np.float32)
    for i,(j,co) in enumerate(weights):w[i,j:j+len(co)]=co
    for key in body.data.shape_keys.key_blocks:
        if key.name=='Basis':continue
        delta=np.array([key.data[i].co for i in rows])-skin[rows]
        if np.max(abs(delta))<.000004:continue
        b=original.shape_key_add(name=key.name)
        b.data.foreach_set('co',(coords+w@delta).astype(np.float32).ravel())
    if not old.users:bpy.data.meshes.remove(old)
    me.update()

def limbus(parts):
    # Radial coordinates on each half of the high-poly eye map. Leave the outer
    # vascular sclera in place, widen the pupil for open shade under the tree.
    o=parts['eyes'];iris=o.data.materials[0]
    uv=o.data.uv_layers[0]
    coords=np.empty((len(o.data.loops),2),np.float32)
    uv.data.foreach_get('uv',coords.ravel())
    centers=np.where(coords[:,0:1]<.5,np.array([.2943,.2986]),np.array([.7049,.6999]))
    delta=coords-centers
    radius=np.linalg.norm(delta,axis=-1)
    f=hk._smooth(.022,.094,radius)
    fac=(.832+.215*f)*(1-hk._smooth(.125,.255,radius))+hk._smooth(.125,.255,radius)
    uv.data.foreach_set('uv',(centers+delta*fac[:,None]).astype(np.float32).ravel())
    o.data.update()
    nt=iris.node_tree
    new=nt.nodes.new;link=nt.links.new
    p=hk._principled(iris)
    col=p.inputs['Base Color'].links[0].from_socket
    def times(col,coeff):
        m=new('ShaderNodeMixRGB')
        m.blend_type='MULTIPLY';m.inputs[0].default_value=1.
        link(col,m.inputs[1]);link(coeff,m.inputs[2]);return m.outputs[0]
    ra=new('ShaderNodeAttribute');ra.attribute_name='rest_position'
    v=new('ShaderNodeVectorMath');v.operation='ABSOLUTE';link(ra.outputs['Vector'],v.inputs[0])
    d=new('ShaderNodeVectorMath');d.operation='SUBTRACT';link(v.outputs[0],d.inputs[0])
    d.inputs[1].default_value=(.03075,0,1.5542)
    m=new('ShaderNodeVectorMath');m.operation='MULTIPLY';link(d.outputs[0],m.inputs[0])
    m.inputs[1].default_value=(70,0,70)
    l=new('ShaderNodeVectorMath');l.operation='LENGTH';link(m.outputs[0],l.inputs[0])
    mask=new('ShaderNodeValToRGB');link(l.outputs['Value'],mask.inputs[0])
    ramp=mask.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=(.234,.26,.31,1)
    ramp.elements[-1].color=(.49,.33,.30,1)
    for u,c in [(.147,(.77,.74,.69)),(.288,(.72,.79,.78)),(.406,(.397,.48,.544)),(.492,(1.19,1.07,1.05)),(.71,(1.32,1.19,1.14))]:
        e=ramp.elements.new(u)
        e.color=(*c,1)
    link(times(col,mask.outputs['Color']),p.inputs['Base Color'])

def optics(parts):
    iris,cornea=parts['eyes'].data.materials[:2]
    eye=hk._principled(iris)
    hs=next(n for n in iris.node_tree.nodes if n.type=='HUE_SAT')
    hs.inputs['Saturation'].default_value=.64
    hs.inputs['Value'].default_value=1.311
    under_lid=next(n for n in iris.node_tree.nodes if n.type=='MAP_RANGE')
    under_lid.inputs['To Max'].default_value=.59
    eye.inputs['Subsurface Weight'].default_value=.20
    eye.inputs['Subsurface Scale'].default_value=.00066
    # The wet outer film and clear cornea use the sky and set for their reflection.
    p=hk._principled(cornea)
    p.inputs['IOR'].default_value=1.362
    p.inputs['Roughness'].default_value=.032
    p.inputs['Coat Weight'].default_value=.51
    p.inputs['Coat IOR'].default_value=1.51
    p.inputs['Coat Roughness'].default_value=.036
    # Seat both corneas behind the mobile upper lids, even when the
    # pupil rotates downwards as the board drops away.
    for v in parts['eyes'].data.vertices:
        v.co.y+=.00034
    parts['eyes'].data.update()
    limbus(parts)
    lashes(parts)
