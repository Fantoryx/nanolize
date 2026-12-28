"""GREEN. Place and dress Livia, then bake one slice of the shared clock."""
import sys, math, bpy
from math import sin,cos,pi
import base as B
from region_green_person import woman, hk, NAME, TEE, SHOES, PANTS, rgb, tailored_body, waves
from region_green_act import perform

CUP_SEGMENTS=96

def pottery(label,color,rough):
    """Specks of iron through a pale tin glaze. A thinner wash on the foot."""
    m=bpy.data.materials.new('GREEN_'+label);m.use_nodes=True
    nt=m.node_tree;new=nt.nodes.new;link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    base=rgb(color)
    pos=new('ShaderNodeTexCoord').outputs['Object']
    def noise(scale,detail):
        nd=new('ShaderNodeTexNoise')
        link(pos,nd.inputs[0])
        nd.inputs['Scale'].default_value=scale
        nd.inputs['Detail'].default_value=detail
        return nd.outputs['Fac']
    def blend(a,b,u,mode='MIX'):
        n=new('ShaderNodeMixRGB');n.blend_type=mode
        link(u,n.inputs[0])
        if isinstance(a,bpy.types.NodeSocket):link(a,n.inputs[1])
        else:n.inputs[1].default_value=(*a,1)
        n.inputs[2].default_value=(*b,1)
        return n.outputs[0]
    def band(a,x,y):
        n=new('ShaderNodeMapRange')
        n.interpolation_type='SMOOTHSTEP'
        link(a,n.inputs[0])
        n.inputs['From Min'].default_value=x;n.inputs['From Max'].default_value=y
        return n.outputs[0]
    grains=noise(933,2.)
    pools=noise(46,3.)
    side=new('ShaderNodeSeparateXYZ');link(pos,side.inputs[0])
    stain=band(side.outputs[2],-.009,-.042)
    patch=blend(tuple(v*.733 for v in base),tuple(v*1.17 for v in base),pools)
    patch=blend(patch,(.83,.783,.68),stain,'MULTIPLY')
    clay=label=='biscuit'
    pits=band(grains,.67 if clay else .731,.815)
    link(blend(patch,rgb('80563D'),pits),p.inputs['Base Color'])
    r=new('ShaderNodeMapRange');link(pools,r.inputs[0])
    r.inputs['To Min'].default_value=rough-.132
    r.inputs['To Max'].default_value=rough+.19
    link(r.outputs[0],p.inputs['Roughness'])
    b=new('ShaderNodeBump')
    b.inputs['Strength'].default_value=.26 if clay else .16
    b.inputs['Distance'].default_value=.00052 if clay else .00021
    link(grains,b.inputs['Height']);link(b.outputs[0],p.inputs['Normal'])
    if not clay:
        p.inputs['Coat Weight'].default_value=.37
        p.inputs['Coat Roughness'].default_value=.137
    return m

def cup(coll):
    # foot ring, tapered biscuit, glazed lip rolled over to the well
    profile=[(.0001,-.041),(.019,-.041),(.020,-.0425),(.021,-.043),(.025,-.043),
             (.026,-.0425),(.026,-.04),(.028,-.039),(.029,-.037),(.030,-.032),
             (.032,-.012),(.0339,.009),(.037,.032),(.038,.040),(.0378,.042),
             (.037,.0428),(.0359,.043),(.035,.0428),(.034,.042),(.0339,.040),
             (.033,.033),(.0274,-.021),(.026,-.030),(.024,-.033),(.020,-.034),(.0001,-.034)]
    vv=[]; faces=[]; n=CUP_SEGMENTS
    for i,(r,z) in enumerate(profile):
        for j in range(n):
            a=2*pi*j/n
            nick=max(0,1-abs(j-33)*.71)*max(0,1-abs(i-15)*.26)
            rr=r*(1+.003*sin(a*3+.2)+.007*sin(2*a+.7))-.0018*nick
            if 7<=i<=11:
                rr+=.00015*sin(2.3*i+1.4*cos(a))+.000071*sin(11*a+z*18)
            vv.append((rr*cos(a),rr*sin(a),z-.0021*nick+max(z,0)*.007*cos(3*a)))
            if i:
                k=(j+1)%n
                faces.append(((i-1)*n+j,(i-1)*n+k,i*n+k,i*n+j))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range(len(vv)-n,len(vv))))
    me=bpy.data.meshes.new('GREEN_cup')
    me.from_pydata(vv,[],faces)
    ob=bpy.data.objects.new(me.name,me);coll.objects.link(ob)
    for label,color,rough in [('celadon','E9DEB6',.24),('biscuit','B9926E',.75),('hairline','838B64',.27)]:
        me.materials.append(pottery(label,color,rough))
    for p in me.polygons:
        i,j=divmod(p.index,n)
        p.material_index=1 if i<6 or (j in (32,33) and 13<=i<16) else 2 if i==13 else 0
        p.use_smooth=True
    B.bake(ob,lambda g:B.tr(B.cup(g)))
    return ob

def compress_palm(body,ob):
    """Flatten the heel of the gripping palm against the outside of the ceramic."""
    co=hk._np_co(body.data)
    vg=body.vertex_groups.new(name='GREEN_thenar')
    vg.add([i for i,q in enumerate(co) if q[0]<-.36],1.,'REPLACE')
    m=body.modifiers.new('GREEN_pressure','SHRINKWRAP')
    m.target=ob
    m.wrap_method='NEAREST_SURFACEPOINT'
    m.wrap_mode='OUTSIDE'
    m.offset=.00007
    m.vertex_group=vg.name


def simplify(shoes):
    for md in list(shoes.modifiers):
        if md.type=='SUBSURF':shoes.modifiers.remove(md)
    md=shoes.modifiers.new('GREEN_cobbling','DECIMATE');md.ratio=.21
    shoes.modifiers.move(len(shoes.modifiers)-1,0)
    with bpy.context.temp_override(object=shoes,active_object=shoes):
        bpy.ops.object.modifier_apply(modifier=md.name)

def build():
    coll=B.collection('GREEN')
    if B.STATE not in ('B','D'):return
    groups=[getattr(bpy.data,k) for k in ('objects','meshes','materials','images','node_groups','actions','shape_keys',
               'textures','hair_curves','armatures','collections','curves')]
    before={o.as_pointer() for group in groups for o in group}
    arm=woman()
    sub=bpy.data.collections[NAME]
    bpy.context.scene.collection.children.unlink(sub)
    coll.children.link(sub)
    parts=hk.parts(arm)
    simplify(parts[SHOES])
    tailored_body(parts)
    waves(parts)
    from region_green_hair import cut
    cut(arm,parts)
    from region_green_cloth import wardrobe
    wardrobe(arm,parts)
    if B.STATE=='D':compress_palm(parts['body'],cup(coll))
    from region_green_face import refine
    refine(arm,parts)
    from region_green_hands import patina
    patina(hk._rig(arm),parts)
    from region_green_eyes import optics
    optics(parts)
    perform(arm)
    for group in groups:
        for o in list(group):
            if o.as_pointer() not in before and not o.name.startswith('GREEN_'):
                o.name='GREEN_'+o.name
    bpy.context.view_layer.active_layer_collection=bpy.context.view_layer.layer_collection
