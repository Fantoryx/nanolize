"""S1. Morning on the plateau. One sun and a scattering sky, with
separate short and long paths in the sediment-laden water of the bend.
"""
import bpy, base, sky
from shot_s1_stone import _grade, _principled

def _value(s):
    if s.is_linked:return s.links[0].from_socket
    if s.type=='RGBA':return tuple(s.default_value)[:3]
    return s.default_value

def _scale(t,s,k):
    t.link(t.math('MULTIPLY',_value(s),k),s)

def _ahead(t,src,new,entry):
    links=[x.to_socket for x in src.links]
    t.link(src,entry)
    for out in links:t.link(new,out)

def atmosphere(scene):
    # Single angular law shared by sky, water and all of the materials.
    # Keep the original high sky and its sparse strands of cloud.
    nt=scene.world.node_tree
    t=sky._T(nt,'Air_')
    bg=next(n for n in nt.nodes if n.type=='BACKGROUND')
    v=next(n for n in nt.nodes if n.type=='TEX_COORD').outputs['Generated']
    blue=next(n.outputs[0] for n in nt.nodes if n.type=='VECT_MATH'
              and n.operation=='MULTIPLY' and not n.inputs[1].is_linked
              and abs(n.inputs[1].default_value[0]-.425)<.001)
    old=_value(bg.inputs[0]).node
    cloud=_value(old.inputs[7]).node.inputs[7].links[0].from_node
    wisps=_value(cloud.inputs[0])
    z=t.sep(v)[2]
    mu=t.vmath('DOT_PRODUCT',v,base.SUN_DIR)
    # Much less white light low in the north. Preserve a slight warm,
    # dusty horizon on the west side of the plateau in the climb.
    high=t.vmath('MULTIPLY',blue,(.8,.771,.788))
    cobalt=t.mix(.35,high,(.076,.171,.238))
    edge=t.mix(t.ramp(mu,-.165,.934),(.177,.274,.351),(.615,.556,.484))
    upper=t.mix(t.ramp(z,-.046,.207),edge,cobalt)

    # Dust has a broad forward lobe. A smaller, narrower peak around
    # the centre of this lobe gives a continuous falloff up to the disc.
    def phase(a):
        return t.math('POWER',t.math('MULTIPLY_ADD',mu,-a,1.+a),-1.5)
    shoulder=t.math('MULTIPLY',phase(1.84),t.ramp(mu,.265,.851))
    strength=t.math('MULTIPLY',shoulder,t.ramp(z,.05,.384,1.97,1.312))
    lobe=t.math('MULTIPLY_ADD',phase(28.),.31,strength)
    light=t.vmath('SCALE',(1.,.766,.51),scale=lobe)
    daylight=t.vmath('ADD',upper,light)
    # Atmospheric extinction limits the broad glow high in the sky.
    # Leave the reflection bright at glancing angles.
    dome=t.mix(t.ramp(mu,.635,.938),daylight,(1.561,1.27,1.011))
    daylight=t.mix(t.ramp(z,.03,.24,0.,.55),daylight,dome)
    veil=t.mix(wisps,daylight,t.vmath('ADD',(.67,.707,.755),light))
    result=t.mix(t.ramp(z,-.127,-.026),(.162,.125,.086),veil)
    # Clearer air above the dust layer. Separate the broad horizontal
    # belt from the halo of the disc. Keep the original diffuse fill.
    belt=t.ramp(z,.118,.329,1.,0.)
    band=t.math('MULTIPLY',belt,t.ramp(mu,-.59,1.06))
    sun=t.ramp(mu,.58,.977)
    warm=t.math('MULTIPLY_ADD',band,.585,t.math('MULTIPLY',sun,1.33))
    cool=t.vmath('SCALE',(1.,.819,.652),scale=t.math('MULTIPLY',phase(1.68),warm))
    skybase=t.vmath('ADD',upper,cool)
    opal=t.mix(wisps,skybase,t.vmath('ADD',(.67,.707,.755),cool))
    opal=t.mix(t.ramp(mu,.76,.935),opal,veil)
    visible=t.mix(t.ramp(z,-.055,.045),result,opal)

    lp=t.new('ShaderNodeLightPath').outputs
    seen=t.math('MAXIMUM',lp['Is Camera Ray'],lp['Is Glossy Ray'])
    # The diffuse integral sees the whole dome and the occlusion of
    # the low banks. Keep it well below the direct solar contribution.
    fill=t.mix(t.ramp(mu,-.22,.87),(.447,.505,.621),(.237,.251,.32))
    indirect=t.vmath('MULTIPLY',result,fill)
    t.link(t.mix(seen,indirect,visible),bg.inputs[0])
    m=bpy.data.materials['LOOK_River haze']
    for n in m.node_tree.nodes:
        if n.type=='VOLUME_SCATTER':
            n.inputs['Color'].default_value=(.789,.704,.58,1.)
            n.inputs['Anisotropy'].default_value=.608
        if n.label=='Diffuse skylight in the air':
            n.inputs[0].default_value=(.134,.142,.14,1.)

def channel():
    mat=bpy.data.materials.get('RIVER_Fresh water')
    if not mat:return
    t=sky._T(mat.node_tree,'Alluvium_')
    nt=t.nt
    water=next(n for n in nt.nodes if n.label=='Air / water interface')
    g=next(n for n in nt.nodes if n.type=='NEW_GEOMETRY').outputs
    p=g['Position']
    x,y,z=t.sep(p)[:3]
    # A little crosswind in the long southern reaches, so a distant
    # island always reads as a strip of land against rougher water.
    rough=water.inputs['Roughness']
    floor=t.ramp(y,-782.,-428.,.269,0.)
    t.link(t.math('MAXIMUM',_value(rough),floor),rough)
    for n in nt.nodes:
        if n.label=='Ambient silt':
            n.inputs['Density'].default_value=.194
            n.inputs['Color'].default_value=(.80,.82,.70,1.)
        elif n.label=='Beer attenuation':
            n.inputs['Density'].default_value=.83
    # In the shoal water light is scattered just under the interface,
    # before it travels through the deeper absorbing volume. Integrate
    # this short path as a diffuse term. The cloth and the spar cast
    # the actual shadow. There is no component following the boat.
    co=t.vmath('SUBTRACT',p,(254.,-290.,base.WATER_Z))
    s=t.vmath('MULTIPLY',co,(1./46.,1./39.,1.))
    d=t.vmath('LENGTH',s)
    mottle=t.noise(p,.081,detail=3.8,rough=.61).outputs[0]
    edge=t.math('MULTIPLY_ADD',mottle,.27,d)
    shoal=t.ramp(edge,.48,1.32,1.,0.)
    flux=t.math('MULTIPLY_ADD',mottle,.095,.283)
    # The reflection is still continuous across the bank at grazing angles.
    incidence=t.vmath('DOT_PRODUCT',g['Incoming'],g['Normal'])
    wet=t.ramp(incidence,.018,.29,.046,1.)
    weight=t.math('MULTIPLY',shoal,t.math('MULTIPLY',wet,flux))
    # The last of the breeze reaches into the channel south of the
    # village. Integrate the wind ripples finer than a pixel with a
    # second distribution over the same surface. The specular return
    # follows the low sun out from behind the island into the channel.
    upwind=t.vmath('MULTIPLY',co,(1./83.,1./71.,1.))
    zone=t.ramp(t.vmath('LENGTH',upwind),.58,1.58,.565,0.)
    # The two arms of the channel diverge here. Short wind waves
    # die away in the shelter of the marsh at the bend.
    zone=t.math('MULTIPLY',zone,t.ramp(y,-354.,-306.))
    ripples=t.new('ShaderNodeBsdfGlass')
    ripples.label='Capillary glints'
    # The fine-scale lobe is broadest in the patches with more cross
    # chop. The larger waves continue to reflect the sail and palms.
    patch=t.noise(p,.155,detail=3.2,rough=.48).outputs[0]
    t.link(t.math('MULTIPLY_ADD',patch,.102,.259),ripples.inputs['Roughness'])
    zone=t.math('MULTIPLY',zone,t.math('MULTIPLY_ADD',patch,.57,.667))
    ripples.inputs['IOR'].default_value=1.333
    t.link(_value(water.inputs['Normal']),ripples.inputs['Normal'])
    breeze=t.new('ShaderNodeMixShader')
    t.link(zone,breeze.inputs[0])
    t.link(ripples.outputs[0],breeze.inputs[2])
    _ahead(t,water.outputs[0],breeze.outputs[0],breeze.inputs[1])
    loess=t.new('ShaderNodeBsdfDiffuse')
    loess.label='Suspended ochre near the sandbar'
    loess.inputs[0].default_value=(.294,.354,.31,1.)
    loess.inputs[1].default_value=.33
    join=t.new('ShaderNodeMixShader')
    t.link(weight,join.inputs[0])
    t.link(loess.outputs[0],join.inputs[2])
    _ahead(t,breeze.outputs[0],join.outputs[0],join.inputs[1])

def boat():
    for name,strength in [('Strakes',.122),('Rubbing band',.12),
                          ('Gunwale',.165),('Worn teak',.291)]:
        mat=bpy.data.materials.get('SAIL_'+name)
        if not mat:continue
        _grade(mat,(strength*1.04,strength,strength*.92))
        t=sky._T(mat.node_tree,'Pitch_')
        bs=_principled(mat)
        for field,amount in [('Coat Weight',.41),('Specular IOR Level',.63)]:
            _scale(t,bs.inputs[field],amount)
    m=bpy.data.materials.get('SAIL_Strip cotton')
    if m:
        # Transmission responds to the actual number of layers in the
        # patch and seam attributes. A single layer is almost luminous.
        t=sky._T(m.node_tree,'Cotton_')
        cloth=next(n for n in t.nt.nodes if n.type=='BSDF_TRANSLUCENT')
        for link in cloth.outputs[0].links:
            if link.to_node.type=='MIX_SHADER':
                fac=link.to_node.inputs[0]
                t.link(t.math('MULTIPLY_ADD',_value(fac),1.48,-.162,clamp=True),fac)

def falcons():
    for tag in ('Contour','Remiges','Plumae','Rachis'):
        mat=bpy.data.materials.get('FALCON_'+tag)
        if not mat:continue
        t=sky._T(mat.node_tree,'Umber_')
        bs=_principled(mat)
        _scale(t,bs.inputs['Sheen Weight'],.255)
        _scale(t,bs.inputs['Specular IOR Level'],.702)
        bs.inputs['Sheen Tint'].default_value=(.66,.593,.49,1.)
        for n in list(t.nt.nodes):
            if n.type=='MIX_RGB':
                for i in (1,2):
                    c=n.inputs[i]
                    if c.is_linked:continue
                    r,g,b,_=c.default_value
                    if abs(r-.938)<.001 or abs(r-.932)<.001:
                        c.default_value=(1.035,.997,.951,1.)
                    if abs(r-1.092)<.001 and abs(g-1.132)<.001:
                        c.default_value=(1.115,1.062,.97,1.)
            if n.type=='VALTORGB' and tag=='Remiges':
                src=_value(n.inputs[0])
                if src.name=='X' and src.node.type=='SEPXYZ':
                    # Both sides share the dark bars through the thin
                    # outer vane. A hint is visible even on the mantle.
                    value=t.math('MULTIPLY_ADD',src.node.outputs[1],.134,t.math('MULTIPLY',src,.866))
                    t.link(value,n.inputs[0])
            if n.type=='BSDF_TRANSPARENT':
                # Flight feathers pass very little collimated sunlight.
                # Retain diffuse transmission and thin slots in the web.
                n.inputs['Color'].default_value=(.24,.21,.18,1.)
            if n.type=='BSDF_TRANSLUCENT':
                inp=n.inputs['Color']
                t.link(t.vmath('MULTIPLY',_value(inp),(.759,.712,.655)),inp)
        col=bs.inputs['Base Color']
        old=_value(col)
        light=t.vmath('DOT_PRODUCT',old,(.32,.55,.13))
        gain=t.mix(t.ramp(light,.101,.269),(.489,.439,.418),(1.06,1.038,.99))
        t.link(t.vmath('MULTIPLY',old,gain),col)

def fringes():
    """The tips of the outer vanes are thin and abraded. Calculate width
    from the untapered web, then let the break-up follow the actual barbs.
    """
    import numpy as np
    import region_falcon as model
    mat=bpy.data.materials.get('FALCON_Remiges')
    if not mat:return
    field='S1_Distal'
    for me in bpy.data.meshes:
        if not me.name.startswith('FALCON_') or not me.name.endswith('_Remiges'):continue
        uv=me.uv_layers.get('Feather')
        if not uv:continue
        ids=np.empty(len(me.loops),np.int32)
        me.loops.foreach_get('vertex_index',ids)
        uvco=np.empty((len(ids),2),np.float32)
        uv.data.foreach_get('uv',uvco.ravel())
        u,y=uvco.T
        h=y*4.
        v=np.clip((h%1-.001)/.998,0,1)
        local=(u*model.VARIANTS%1.-.5)/.495
        span=local/(.14+.86*np.maximum(.002,1.-v**7.2)**.4)
        thin=np.clip((abs(span)-.826)/.168,0,1)**1.59
        thin*=np.clip((v-.48)*4.7,0,1)*np.where(span>0,.826,.735)
        thin=np.maximum(thin,.494*np.clip((v-.964)/.033,0,1))
        tips=np.zeros(len(me.vertices),np.float32)
        tips[ids]=np.where(h<2.,thin,0.)
        attr=me.attributes.new(field,'FLOAT','POINT')
        attr.data.foreach_set('value',tips)
        me.update()
    bs=_principled(mat)
    t=sky._T(mat.node_tree,'Fringe_')
    mask=t.new('ShaderNodeAttribute')
    mask.attribute_name=field
    channels=next(n for n in t.nt.nodes if n.type=='SEPXYZ' and n.inputs[0].is_linked and n.inputs[0].links[0].from_node.type=='TEX_IMAGE')
    gain=t.ramp(channels.outputs[2],.27,.72,.29,1.34)
    light=t.math('MULTIPLY',mask.outputs['Fac'],gain,clamp=True)
    for inp in [bs.inputs['Base Color']]+[n.inputs['Color'] for n in t.nt.nodes if n.type=='BSDF_TRANSLUCENT']:
        t.link(t.mix(light,_value(inp),(.72,.565,.389)),inp)


def egrets():
    # The hollow white barbs scatter light across each feather. Approximate
    # the multiply scattered part of the sky as a soft constant irradiance
    # times the actual pigmentation. Coordinate-free, including reflections.
    # Leave the complementary energy to the detailed surface and transmission.
    for tag in ('Remiges','Winter','Nap','Patagium','Coverts','Quill'):
        mat=bpy.data.materials.get('EGRET_'+tag)
        if not mat:continue
        t=sky._T(mat.node_tree,'Down_')
        bs=_principled(mat)
        basecol=bs.inputs['Base Color']
        pigment=t.mix(.60,_value(basecol),(.941,.93,.888))
        t.link(pigment,basecol)
        for n in list(t.nt.nodes):
            if n.type=='BSDF_TRANSLUCENT':
                inp=n.inputs['Color']
                t.link(t.mix(.41,_value(inp),(.94,.932,.887)),inp)
                for link in n.outputs[0].links:
                    if link.to_node.type=='MIX_SHADER':
                        k=link.to_node.inputs[0]
                        t.link(t.math('MULTIPLY_ADD',_value(k),.84,.124,clamp=True),k)
        skyward=t.new('ShaderNodeNewGeometry').outputs['Normal']
        hue=t.mix(t.ramp(t.sep(skyward)[2],-.82,.81),(1.,.93,.843),(1.,.979,.922))
        diff=t.new('ShaderNodeEmission')
        diff.label='Diffuse transport through down'
        t.link(t.vmath('MULTIPLY',pigment,hue),diff.inputs[0])
        diff.inputs[1].default_value=.76
        mat.cycles.emission_sampling='NONE'
        mix=t.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.691 if tag not in ('Winter','Nap') else .666
        t.link(diff.outputs[0],mix.inputs[2])
        io=next(n for n in t.nt.nodes if n.type=='OUTPUT_MATERIAL').inputs['Surface']
        # Insert inside the shadow branch, retaining its thin transmission.
        end=_value(io).node
        if end.type=='MIX_SHADER' and end.inputs[2].links[0].from_node.type=='BSDF_TRANSPARENT':
            io=end.inputs[1]
        t.link(_value(io),mix.inputs[1])
        t.link(mix.outputs[0],io)

def apply(scene):
    if bpy.data.materials.get('LOOK_River haze'):atmosphere(scene)
    channel()
    boat()
    falcons()
    fringes()
    egrets()

# The small trim is independent of the action camera's delayed metering.
STOPS=((1,.142),(66,.189),(87,.275),(117,.36),(134,.441),
       (143,.365),(158,.011),(185,-.15),(244,-.135),(285,-.164),(317,.019),
       (350,-.012),(384,-.096),(402,.041),(421,.254),(440,.535),
       (451,.47),(466,.208),(481,.118),(495,.20),(510,.359),(521,.302),
       (548,-.058),(588,.006),(624,-.118),(652,-.226),(685,-.434),(696,-.471))

def trim(scene):
    nt=scene.node_tree
    target=nt.nodes['FILM_day_out'].inputs[0]
    node=nt.nodes.new('CompositorNodeExposure')
    node.name='S1_Print'
    node.label='Morning print trim'
    node.location=(target.node.location.x-120,target.node.location.y-430)
    nt.links.new(_value(target),node.inputs[0])
    nt.links.new(node.outputs[0],target)
    for f,value in STOPS:
        node.inputs[1].default_value=value
        node.inputs[1].keyframe_insert(data_path='default_value',frame=f)
