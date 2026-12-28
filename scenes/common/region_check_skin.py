"""Close performance details. These pigment and relief layers are in rest
space, so eyebrows, expression keys and fingertip pads carry the pattern."""
import math
from math import sin,cos,pi
import numpy as np
import bpy
import humankit as hk
from mathutils import Vector as V
from region_check_cloth import rgb

FLYAWAYS=7
HAIR_SEED=41052

def ramp(a,b,x):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3-2*t)

def unit(z):
    return z/np.maximum(1e-10,np.linalg.norm(z,axis=-1,keepdims=True))

def haircut(P):
    def read(h):
        p=h.data.points
        xyz=np.empty(len(p)*3,np.float32)
        p.foreach_get('position',xyz)
        return xyz.reshape(len(h.data.curves),-1,3)
    def write(h,xyz,r):
        p=h.data.points
        p.foreach_set('position',np.ascontiguousarray(xyz,dtype=np.float32).ravel())
        rad=np.empty(len(p),np.float32)
        p.foreach_get('radius',rad)
        rad*=np.repeat(r,xyz.shape[1])
        p.foreach_set('radius',rad)
    h=P['hair']
    old=read(h)
    roots=old[:,0,:]
    x,y,z=roots.T
    # Clip the sides quite close. Handfuls of curls turn in opposite
    # directions and sink into each other as they roll over.
    rng=np.random.default_rng(HAIR_SEED)
    N=len(roots)
    axis=unit((roots-[.0,-.043,1.711])*[1.34,1,1.13])
    fringe=.0032*np.sin(x*221+y*149)+.0017*np.cos(y*510)
    u=ramp(1.647,1.76,z+fringe)
    top=ramp(1.706,1.819,z)
    fade=.08+.92*u
    tuft=(np.cos(282*x+88*z+2*np.sin(y*198))+np.sin(351*y+.9*np.cos(121*z))+np.cos(383*z-172*x))
    length=(.014+.014*top+.0021*tuft)*fade
    first=np.linalg.norm(old[:,-1]-roots,axis=1)
    boundary=ramp(.0015,.013,first)
    length*=.18+.82*boundary
    length*=np.clip(rng.normal(.98,.13,N),.63,1.32)
    wisps=rng.random(N)<.018
    length[wisps]*=1.36
    t=np.linspace(0,1,old.shape[1])[None,:,None]
    n=unit(axis+[.04,-.11,.23])
    a=unit(np.cross(n,[.32,.95,.17]))
    c=unit(np.cross(n,a))
    phi=(149*y+142*x+188*z+tuft*.41+rng.normal(0,.37,N))[:,None,None]
    turn=2*pi*(1.82+.28*np.sin(tuft)+.35*top+rng.normal(0,.075,N))
    turn*=np.where(np.cos(132*y-121*x+82*z)>0,1,-1)
    roll=phi+turn[:,None,None]*t
    ring=(np.cos(roll)*a[:,None,:]+np.sin(roll)*c[:,None,:])
    radius=(.0033+.00063*tuft)*fade*(.12+.88*boundary)
    pts=roots[:,None,:]+t*n[:,None,:]*length[:,None,None]
    pts+=ring*radius[:,None,None]*ramp(0,.25,t)
    pts+=(old-roots[:,None,:]-(old[:,-1:,:]-roots[:,None,:])*t)*.23*fade[:,None,None]
    pts+=rng.normal(0,.00021,pts.shape)*t
    write(h,pts,(.66+.43*boundary)*(.4+.6*u))
    breeze(h, t[...,0]**2.2*(length/.029)[:,None]**1.33*(.93+.18*tuft[:,None]))
    brow=P['brows']
    xyz=read(brow)
    t=np.linspace(0,1,xyz.shape[1])[None,:,None]
    lift=rng.normal(0,.00076,(len(xyz),1,3))
    lift[:,:,1]*=.45
    xyz=xyz[:,:1]+(xyz-xyz[:,:1])*rng.uniform(.68,1.06,(len(xyz),1,1))+t*lift
    xyz[:,:,2]+=t[:,:,0]*rng.normal(0,.0008,(len(xyz),1))
    # Break up the lower brow arch, comb the inner ends upwards.
    roots=xyz[:,0].copy()
    inner=ramp(.032,.014,np.abs(roots[:,0]))
    xyz[:,:,1]-=.0012*np.sin(t[:,:,0]*2.27)
    xyz[:,:,2]+=.0027*t[:,:,0]*inner[:,None]
    write(brow,xyz,rng.uniform(.41,1.06,len(xyz)))
    b=P['beard']
    xyz=read(b)
    rt=xyz[:,0:1].copy()
    x,y,z=rt[:,0].T
    # Keep a clear neckline below the ear, a narrow philtrum, a softer
    # patch under the lip and a broken fade across either cheek.
    def trim(x,y,z):
        cheek=ramp(.026,.07,abs(x))
        height=1.579+.024*cheek-.006*ramp(-.04,-.14,y)
        height+=.001*np.sin(y*338)
        jaw=ramp(height,height+.010,z)*ramp(-.054,-.069,y)
        jaw*=1-.76*ramp(1.618,1.656,z)*ramp(1.671,1.648,z)*ramp(.032,.042,abs(x))
        jaw*=1-.61*ramp(.007,0,abs(x))*ramp(1.639,1.646,z)
        return jaw
    rate=trim(x,y,z)
    hot=ramp(-.133,-.167,y)
    length=(.63+.22*hot)*(.12+.88*rate)
    length*=.84+.19*np.cos(350*x+226*y+213*z)+rng.random(len(x))*.24
    ids=rng.choice(np.where((rate>.9)&(z<1.626))[0],FLYAWAYS,replace=False)
    length[ids]*=2.19
    xyz=rt+(xyz-rt)*length[:,None,None]
    # A few of the upper-lip hairs are coarser, lying at different
    # angles across the main direction and connecting to the cheek.
    t=np.linspace(0,1,xyz.shape[1])[None,:,None]
    lip=ramp(1.632,1.646,z)*ramp(.042,.027,abs(x))*ramp(-.125,-.146,y)
    offsets=rng.normal((.0,-.00051,-.00065),(.0014,.00052,.00160),(len(x),1,3))
    xyz+=t*offsets*lip[:,None,None]
    xyz[:,:,1]-=np.sin(t[:,:,0]*pi)*.00057*lip[:,None]
    # Short curls along the jaw. Keep the trimmed outline, breaking
    # the parallel glints on the cheek where the sun grazes the stubble.
    edge=ramp(.013,.041,abs(x))*ramp(1.678,1.641,z)
    phase=rng.uniform(-pi,pi,(len(x),1))
    arc=phase+t[:,:,0]*rng.uniform(2.2,5.5,(len(x),1))
    roll=np.stack((np.sin(arc),np.cos(arc),np.cos(arc+.9)*.47),axis=2)
    xyz+=t*edge[:,None,None]*(roll*.00081+rng.normal(0,.00063,(len(x),1,3)))
    write(b,xyz,rate*(.67+.41*rng.random(len(x)))*(.93+.24*lip))
    m=P['body'].data
    co=hk._np_co(m)
    x,y,z=co.T
    attr=m.color_attributes['hk_mask1']
    arr=np.empty((len(co),4),np.float32)
    attr.data.foreach_get('color',arr.ravel())
    arr[:,3]*=np.where((z<1.667)&(y<-.034),trim(x,y,z)*.55,1)
    # The kit's strong wet mask also covers the upper lid, dull it slightly.
    arr[:,2]*=.27
    arr[:,0]*=.64
    attr.data.foreach_set('color',arr.ravel())
    attr=m.color_attributes['hk_mask2']
    attr.data.foreach_get('color',arr.ravel())
    arr[:,3]=.39*np.exp(-(((abs(x)-.048)/.017)**2+((z-1.697)/.016)**2))*ramp(-.08,-.116,y)
    attr.data.foreach_set('color',arr.ravel())

def blend(nt,mode,f,a,b):
    n=nt.nodes.new('ShaderNodeMixRGB')
    n.blend_type=mode
    for i,s in enumerate([f,a,b]):
        if hasattr(s,'is_linked'):
            nt.links.new(s,n.inputs[i])
        elif i==0:n.inputs[0].default_value=s
        else:n.inputs[i].default_value=(*s,1)
    return n.outputs[0]

def noise(nt,uv,sc,detail=3):
    n=nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value=sc
    n.inputs['Detail'].default_value=detail
    nt.links.new(uv,n.inputs[0])
    return n.outputs[0]

def mathnode(nt,op,*args):
    n=nt.nodes.new('ShaderNodeMath');n.operation=op
    for i,k in enumerate(args):
        if isinstance(k,(int,float)):n.inputs[i].default_value=k
        else:nt.links.new(k,n.inputs[i])
    return n.outputs[0]

def rest(nt):
    n=nt.nodes.new('ShaderNodeAttribute')
    n.attribute_name='rest_position'
    return n.outputs['Vector']

def complexion(a,P):
    m=P['body'].data
    for i,mat in enumerate(m.materials):
        nt=mat.node_tree
        p=hk._principled(mat)
        v=rest(nt)
        base=p.inputs['Base Color']
        c=base.links[0].from_socket
        # Original photograph is underexposed, compensate before the specular layer.
        mul=[(2.23,2.44,1.99),(1.82,1.72,1.61),(1.41,1.26,1.12)][i]
        c=blend(nt,'MULTIPLY',1,c,mul)
        a0=mathnode(nt,'MULTIPLY_ADD',noise(nt,v,94),.46,.776)
        c=blend(nt,'MULTIPLY',1,c,a0)
        if i==0:
            grain=noise(nt,v,550)
            hue=mathnode(nt,'MULTIPLY_ADD',grain,.72,-.18)
            c=blend(nt,'MULTIPLY',hue,c,(1.06,.8,.69))
            r=p.inputs['Roughness']
            rough=mathnode(nt,'MULTIPLY_ADD',noise(nt,v,159),.24,-.085)
            nt.links.new(mathnode(nt,'ADD',r.links[0].from_socket,rough),r)
            # Do not let the high frequency pore ridge turn into a
            # granular crust in backlight on the carrying arm.
            for node in nt.nodes:
                if node.type=='BUMP' and node.inputs['Distance'].default_value<.00051:
                    distance=node.inputs['Distance']
                    distance.default_value*=(.31 if distance.default_value>.0004 else .59) if node.invert else .81
            p.inputs['Subsurface Weight'].default_value=.60
            p.inputs['Specular IOR Level'].default_value=.42
        elif i==1:
            p.inputs['Coat Weight'].default_value=.05
            p.inputs['Specular IOR Level'].default_value=.31
            for node in nt.nodes:
                if node.type=='BUMP':node.inputs['Strength'].default_value*=.6
        else:
            c=blend(nt,'MIX',.24,c,rgb('BC856B'))
            p.inputs['Coat Weight'].default_value=.21
        nt.links.new(c,base)
    teeth=P['teeth'].data.materials[0]
    p=hk._principled(teeth)
    teeth.node_tree.nodes['hk_white'].inputs['Value'].default_value=1.15
    p.inputs['Coat Weight'].default_value=.27
    p.inputs['Coat Roughness'].default_value=.16


def eyes(P):
    # Concentric iris, diffuse sclera and a little shadow from the lash line.
    m=P['eyes'].data
    # The fitted iris axes diverge by 7 degrees and drop 6 degrees
    # relative to the eye bones. Re-centre around the tracked pivots.
    rig=hk._rig(P['eyes'].parent)
    for bone in rig.eyes:
        side=1 if bone.endswith('.L') else -1
        center=rig.head[bone]
        q=V((.104*side,-.985,-.114)).rotation_difference(V((0,-1,0)))
        for vertex in m.vertices:
            if vertex.co.x*side>0:
                vertex.co=center+q@(vertex.co-center)
    uv=m.uv_layers.active.data
    for p in m.polygons:
        if p.material_index:continue
        for i in p.loop_indices:
            u,v=uv[i].uv
            x,y=(.30,.30) if m.vertices[m.loops[i].vertex_index].co.x>0 else (.70,.70)
            uv[i].uv=x+(u-x)*.886,y+(v-y)*.886
    mat=m.materials[0]
    nt=mat.node_tree
    p=hk._principled(mat)
    base=p.inputs['Base Color']
    col=base.links[0].from_socket
    ao=nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples=2
    ao.inputs['Distance'].default_value=.003
    shade=mathnode(nt,'MULTIPLY_ADD',ao.outputs['AO'],.34,.64)
    col=blend(nt,'MULTIPLY',1,col,shade)
    col=blend(nt,'MULTIPLY',1,col,(1.21,1.18,1.10))
    nt.links.new(col,base)
    cornea=hk._principled(m.materials[1])
    cornea.inputs['Roughness'].default_value=.025
    cornea.inputs['Specular IOR Level'].default_value=.64


def breeze(hair,flex):
    # A soft gust deflects the exposed tips, while the fade stays close
    # to the scalp. Each tuft inherits one weight from its rest length.
    import base as B
    attr=hair.data.attributes.new('CHECK_tip_flex','FLOAT','POINT')
    attr.data.foreach_set('value',np.ascontiguousarray(flex,np.float32).ravel())
    group=bpy.data.node_groups.new('CHECK_Hair_tips','GeometryNodeTree')
    for mode in ('INPUT','OUTPUT'):
        group.interface.new_socket(name='Geometry',in_out=mode,socket_type='NodeSocketGeometry')
    n=group.nodes.new
    link=group.links.new
    pos=n('GeometryNodeSetPosition')
    link(n('NodeGroupInput').outputs[0],pos.inputs['Geometry'])
    link(pos.outputs[0],n('NodeGroupOutput').inputs[0])
    stretch=n('ShaderNodeVectorMath')
    stretch.operation='SCALE'
    weight=n('GeometryNodeInputNamedAttribute')
    weight.data_type='FLOAT'
    weight.inputs['Name'].default_value=attr.name
    link(weight.outputs['Attribute'],stretch.inputs['Scale'])
    link(stretch.outputs['Vector'],pos.inputs['Offset'])
    flow=stretch.inputs[0]
    # World-space impulses with a short recovery after the turn.
    gusts=[(137,.5,-.13),(164,.13,.1),(185,.79,.05),(197,.53,-.09),
      (211,.22,-.36),(219,.48,-.54),(224,.3,.19),(228,.44,-.05),(236,.31,.1),
      (237,.27,.1),(266,.57,.05),(271,.28,.61),(280,.31,-.29),(293,.44,.22),
      (340,.76,-.21),(378,.39,.14),(417,.57,-.12),(461,.26,.25),
      (481,.33,.14),(492,-.48,.93),(497,-.79,1.04),(502,-.31,.37),
      (505,.51,-.15),(510,.14,.28),(524,.66,.36),(537,.42,.25),
      (545,.61,-.24),(571,.33,.16),(599,.64,.03),(630,.25,-.09),(710,.29,-.06),(722,.37,.13)]
    for f,g in B.frames():
        x,y=B.at(gusts,min(g,236) if B.STATE=='C' else max(g,237))
        flow.default_value=(x*.00123,y*.00093,-.00022*y)
        flow.keyframe_insert('default_value',frame=f)
    md=hair.modifiers.new('CHECK_Breeze','NODES')
    md.node_group=group
