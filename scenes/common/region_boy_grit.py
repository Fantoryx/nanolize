"""A few real grains of soil anchored to the finished, moving skin."""
import numpy as np
from region_boy_cast import hk,SEED
from region_boy_tools import *
from region_boy_pressure import Press
from region_boy_skin import soft
import base as B

DENSITY=.173
SMALL=.00018
LARGE=.00065
def film_density(arm,o):
    p=hk._np_co(o.data);x,y,z=p.T
    rig=hk._rig(arm)
    normals=np.zeros_like(p,'f');o.data.vertices.foreach_get('normal',normals.ravel())
    nails=hk._vgroups(o,['fingernails'])['fingernails']
    mud=bpy.data.images['BOY_clods and fissures']
    w,h=mud.size
    raster=np.empty((h,w,4),'f')
    mud.pixels.foreach_get(raster.ravel())
    amount=np.zeros(len(p),'f')
    for side in 'LR':
        hand=rig.hand[side]
        q=(p-np.array(hand['W0']))@np.stack([hand['f0'],hand['a0'],hand['pn0']]).T
        u,v,d=q.T
        reach=soft((u+.021)/.04)*soft((.146-u)/.035)*soft((.068-np.abs(v))/.03)
        reach*=soft((.14-np.abs(d))/.07)
        palm=normals@hand['pn0']
        # Exclude the finger pads, where the fruit or the board is held.
        reach*=soft((.66-palm)/.79)*(1.-nails)
        a=np.clip((w*(u+.09)/.24).astype(int),0,w-1)
        b=np.clip((h*(v+.08)/.16).astype(int),0,h-1)
        density=raster[b,a,int(side=='R')]
        amount+=reach*((.72*density+.13) if side=='L' else (.87*density+.09))
    return amount

def flecks(arm):
    if B.STATE!='D':return
    body=hk.parts(arm)['body']
    amount=film_density(arm,body)
    body.data.attributes.new('BOY_grains','FLOAT','POINT').data.foreach_set('value',amount)
    name='BOY_Luca.loam'
    d=bpy.data.meshes.new(name);o=bpy.data.objects.new(name,d)
    bpy.data.collections['BOY'].objects.link(o)
    o.parent=arm
    soil=Graph('loose potting soil')
    uv=soil.attr('BOY_complexion')
    tone=soil.noise(uv,368.,2)
    med=soil.ramp(tone,(.11,'241A14'),(.42,'382216'),(.52,'4D3221'),(.66,'885835'),(.83,'D6B48F'))
    soil.set('Base Color',med)
    soil.set('Specular IOR Level',.23)
    soil.set('Roughness',.79)
    d.materials.append(soil.m)
    g=Press(o);g.node.name='BOY_wrist soil'
    geo=g.new('GeometryNodeObjectInfo')
    geo.transform_space='RELATIVE';geo.inputs['Object'].default_value=body
    mask=g.new('GeometryNodeInputNamedAttribute')
    mask.data_type='FLOAT'
    mask.inputs['Name'].default_value='BOY_grains'
    # The surface has fixed topology. Draw hashes from its vertex indices
    # rather than evaluating noise in moving world coordinates.
    noise=g.new('ShaderNodeTexWhiteNoise');noise.noise_dimensions='1D'
    index=g.new('GeometryNodeInputIndex').outputs[0]
    g.wire(noise.inputs['W'],g.add(index,float(SEED+21)))
    split=g.new('ShaderNodeSeparateXYZ')
    g.wire(split.inputs[0],noise.outputs['Color'])
    x,y,z=split.outputs[:3]
    choose=g.m('LESS_THAN',x,g.mul(DENSITY,mask.outputs['Attribute']))
    rock=g.new('GeometryNodeMeshIcoSphere')
    rock.inputs['Radius'].default_value=1
    rock.inputs['Subdivisions'].default_value=1
    pieces=g.new('GeometryNodeInstanceOnPoints')
    g.wire(pieces.inputs['Points'],geo.outputs['Geometry'])
    g.wire(pieces.inputs['Selection'],choose)
    g.wire(pieces.inputs['Instance'],rock.outputs['Mesh'])
    g.wire(pieces.inputs['Rotation'],g.scale(noise.outputs['Color'],5.61))
    size=g.add(SMALL,g.mul(LARGE-SMALL,g.mul(y,y)))
    scale=g.new('ShaderNodeCombineXYZ')
    for k,factor in enumerate([size,g.mul(size,g.add(.65,z)),g.mul(size,.68)]):g.wire(scale.inputs[k],factor)
    g.wire(pieces.inputs['Scale'],scale.outputs[0])
    real=g.new('GeometryNodeRealizeInstances')
    g.wire(real.inputs[0],pieces.outputs[0])
    mat=g.new('GeometryNodeSetMaterial')
    mat.inputs['Material'].default_value=soil.m
    g.wire(mat.inputs['Geometry'],real.outputs[0])
    g.wire(g.new('NodeGroupOutput').inputs[0],mat.outputs[0])
    o.modifiers.new('Dry flecks','NODES').node_group=g.node
