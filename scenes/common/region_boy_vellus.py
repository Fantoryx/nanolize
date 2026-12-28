"""Peach fuzz on the rim of the ear, temple, cheek, jaw and forearm.
Each short tapered filament grows from the evaluated, moving skin.
"""
import base as B
import bpy,numpy as np
from region_boy_cast import hk,SEED
from region_boy_skin import soft
from region_boy_tools import mesh,vertex_field,Graph,rgb
from region_boy_pressure import Press
from math import pi,cos,sin

PEACH=.32
ARM=.39

def fine_hairs(arm):
    body=hk.parts(arm)['body']
    p=hk._np_co(body.data)
    x,y,z=p.T*1000
    l=abs(x)
    side=soft((l-30)/24)*soft((1234-z)/18)*soft((z-1116)/22)*soft((-y-20)/44)
    ear=soft((l-67)/7)*soft((z-1142)/16)*soft((1211-z)/12)
    jaw=soft((z-1107)/12)*soft((1138-z)/15)*soft((-y-74)/35)
    cheek=np.maximum.reduce([side,ear*.51,jaw])
    v=np.zeros_like(x)
    rig=hk._rig(arm)
    for s in 'LR':
        w=rig.arms[s]['c0'];e=rig.arms[s]['b0']
        n=np.array((e-w).normalized())
        q=p-np.array(w)
        h=q@n
        d=np.linalg.norm(q-n*h[:,None],axis=1)
        v=np.maximum(v,soft((h-.028)/.023)*soft((.22-h)/.055)*soft((.071-d)/.02))
    vertex_field(body,'BOY_down',np.stack([PEACH*cheek+ARM*v,.74+.72*v+.16*ear,0*x],1))
    fur=Graph('peach fuzz')
    fur.set('Base Color','D6A66D')
    fur.set('Roughness',.52)
    fur.set('Sheen Weight',.23)
    light=fur.node('BsdfTranslucent')
    fur.put(light.inputs['Color'],'E8BD80')
    mix=fur.node('MixShader')
    for link in list(fur.p.outputs[0].links):fur.put(link.to_socket,mix.outputs[0])
    fur.put(mix.inputs[0],.63);fur.put(mix.inputs[1],fur.p.outputs[0]);fur.put(mix.inputs[2],light.outputs[0])
    v=[];faces=[]
    for h,(r,z,d) in enumerate(((.014,-.041,0.),(.013,.413,.103),(.002,.664,.602))):
        for i in range(3):
            a=i*2*pi/3
            v.append((.001*(r*cos(a)+d),.001*r*sin(a),.001*z))
            if h:
                j=h*3+i;k=h*3+(i+1)%3;faces.append((j-3,k-3,k,j))
    o=mesh('Luca.fine hair',v,faces,[fur.m]);o.parent=arm
    g=Press(o);g.node.name='BOY_blond arm hair'
    s=g.new('GeometryNodeObjectInfo');s.transform_space='RELATIVE'
    s.inputs['Object'].default_value=body
    att=g.new('GeometryNodeInputNamedAttribute')
    att.data_type='FLOAT_VECTOR'
    att.inputs['Name'].default_value='BOY_down'
    a=g.new('ShaderNodeSeparateXYZ');g.wire(a.inputs[0],att.outputs['Attribute'])
    density,size=a.outputs[:2]
    h=g.new('ShaderNodeTexWhiteNoise');h.noise_dimensions='1D'
    g.wire(h.inputs['W'],g.add(g.new('GeometryNodeInputIndex').outputs[0],float(SEED+7413)))
    q=g.new('ShaderNodeSeparateXYZ');g.wire(q.inputs[0],h.outputs['Color'])
    u,v,w=q.outputs[:3]
    length=g.mul(size,g.add(.66,g.mul(v,1.23)))
    rotation=g.new('FunctionNodeAlignRotationToVector');rotation.axis='Z'
    g.wire(rotation.inputs['Vector'],g.new('GeometryNodeInputNormal').outputs[0])
    rot=g.new('ShaderNodeCombineXYZ')
    g.wire(rot.inputs[0],g.mul(u,.46))
    g.wire(rot.inputs[2],g.add(3.13,g.mul(w,2.11)))
    g.wire(rotation.inputs['Rotation'],rot.outputs[0])
    pieces=g.new('GeometryNodeInstanceOnPoints')
    g.wire(pieces.inputs['Selection'],g.m('LESS_THAN',u,density))
    g.wire(pieces.inputs['Points'],s.outputs['Geometry'])
    g.wire(pieces.inputs['Scale'],length)
    g.wire(pieces.inputs['Rotation'],rotation.outputs[0])
    g.wire(pieces.inputs['Instance'],g.new('NodeGroupInput').outputs[0])
    real=g.new('GeometryNodeRealizeInstances')
    g.wire(real.inputs[0],pieces.outputs[0])
    g.wire(g.new('NodeGroupOutput').inputs[0],real.outputs[0])
    o.modifiers.new('Short hairs','NODES').node_group=g.node
