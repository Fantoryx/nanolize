"""Light over the bend. A reflection and a scattered component from the same
wind field and the same sun. Leave the mirror along the village untouched.
"""
import bpy
import base, sky
from shot_s1_morning import _value

def sediment(t, g, mix, noise, backlit):
    """Lighter sediment resuspended across the sandbar by the current.
    It thins under the bow where the channel turns before the island."""
    x,y,z=t.sep(g['Position'])[:3]
    north=t.ramp(y,-294.,-250.)
    # Broad ripple trains and a tapering tongue of sand just beyond.
    shift=t.vmath('SUBTRACT',g['Position'],(261.,-266.,base.WATER_Z))
    zone=t.vmath('LENGTH',t.vmath('MULTIPLY',shift,(1./73.,1./48.,1.)))
    d=t.math('MULTIPLY_ADD',noise,.305,zone)
    deposit=t.ramp(d,.49,1.26,.211,0.)
    incidence=t.vmath('DOT_PRODUCT',g['Incoming'],g['Normal'])
    scatter=t.math('MULTIPLY',deposit,t.ramp(incidence,.18,.581,.075,1.))
    angle=t.math('MULTIPLY',t.math('MULTIPLY_ADD',north,.59,.41),backlit)
    v=t.math('MULTIPLY',angle,scatter)
    t.link(t.math('ADD',v,_value(mix.inputs[0]),clamp=True),mix.inputs[0])

def glints():
    mat=bpy.data.materials.get('RIVER_Fresh water')
    if mat is None:return
    # The extra glow through the clear skin comes from pale ribbons
    # on the bed as well as suspended particles. Stain the shoal along
    # the sailing reach. The shallows under the herd retain their colour.
    bed=bpy.data.materials.get('RIVER_Alluvium')
    if bed:
        t=sky._T(bed.node_tree,'Loam_')
        old=next(n for n in t.nt.nodes if n.type=='BSDF_DIFFUSE').inputs[0]
        g=t.new('ShaderNodeNewGeometry').outputs
        y=t.sep(g['Position'])[1]
        recovery=t.ramp(y,-368.,-329.)
        dry=t.vmath('MULTIPLY',_value(old),(.85,.52,.434))
        wet=t.mix(.29,dry,(.096,.084,.043))
        t.link(t.mix(recovery,_value(old),wet),old)
    cloud=bpy.data.materials.get('RIVER_Suspended loam')
    if cloud:
        s=next(n for n in cloud.node_tree.nodes if n.type=='VOLUME_SCATTER')
        s.inputs['Density'].default_value=.143
        s.inputs['Color'].default_value=(.796,.631,.432,1.)
    t=sky._T(mat.node_tree,'Reach_')
    nt=t.nt
    water=next(n for n in nt.nodes if n.label=='Air / water interface')
    g=next(n for n in nt.nodes if n.type=='NEW_GEOMETRY').outputs
    silt=next(n for n in nt.nodes if n.label=='Suspended ochre near the sandbar')
    mix=silt.outputs[0].links[0].to_node
    wind=next(n for n in nt.nodes if n.label=='Capillary glints')
    wide=wind.outputs[0].links[0].to_node
    p=g['Position']
    direction=g['Incoming']
    # Shallow angle to the sun. Scattering in the uppermost layer
    # warms the scattered pedestal beneath the individual speculars.
    lobe=t.vmath('DOT_PRODUCT',direction,(-base.SUN_DIR[0],-base.SUN_DIR[1],base.SUN_DIR[2]))
    backlit=t.ramp(lobe,.412,.98)
    tint=t.mix(backlit,(.116,.163,.154),(.391,.385,.296))
    col=t.vmath('MULTIPLY',p,(.92,.41,.05))
    shoals=t.noise(col,.27,detail=4.,rough=.62).outputs[0]
    tint=t.vmath('SCALE',tint,scale=t.ramp(shoals,.27,.77,.74,1.14))
    t.link(tint,silt.inputs['Color'])
    # As the view flattens, a longer illuminated column contributes.
    depth=t.vmath('DOT_PRODUCT',direction,g['Normal'])
    flake=t.math('MULTIPLY',t.ramp(depth,.28,.665,1.,0.),backlit)
    t.link(t.math('MULTIPLY',_value(mix.inputs[0]),t.math('MULTIPLY_ADD',flake,.46,.65)),mix.inputs[0])
    sediment(t,g,mix,shoals,backlit)
    # Through the bend the current scours the light sediment away.
    # The wake is actual surface relief, only soften capillary waves.
    bend=t.vmath('SUBTRACT',p,(259.,-288.,base.WATER_Z))
    radius=t.vmath('LENGTH',t.vmath('MULTIPLY',bend,(1./61.,1./60.,1.)))
    clear=t.ramp(radius,.72,1.38,1.,0.)
    def local(socket,factor):
        t.link(t.math('MULTIPLY',_value(socket),t.math('MULTIPLY_ADD',clear,factor-1.,1.)),socket)
    # In this shallow reach the lit edge of the suspended clay
    # registers the outline of the yard. Keep its share of the
    # mirror small, even at the dark edge of the sail's shadow.
    local(mix.inputs[0],.206)
    # A silty, shallow shelf reaches out from the main bank. Light
    # turned back from this layer stops at the actual cast shadow.
    bank=t.ramp(t.sep(p)[0],230.,266.,1.,0.)
    tongue=t.math('MULTIPLY',bank,clear)
    slip=t.math('MULTIPLY_ADD',tongue,.059,0.)
    t.link(t.math('ADD',slip,_value(mix.inputs[0])),mix.inputs[0])
    t.link(t.mix(clear,tint,(.258,.264,.184)),silt.inputs['Color'])
    local(water.inputs['Roughness'],.22)
    # Longer illumination path down into the turbid green channel.
    through=next(n for n in nt.nodes if n.type=='BSDF_TRANSPARENT')
    t.link(t.mix(clear,_value(through.inputs['Color']),(.779,.867,.765)),through.inputs['Color'])
    # The short path scatters below the clear skin. Retain its
    # share of the specular reflection, including the shadowed sail.
    n=_value(water.inputs['Normal'])
    fr=t.new('ShaderNodeFresnel')
    fr.inputs[0].default_value=1.333
    t.link(n,fr.inputs[1])
    sheen=t.new('ShaderNodeBsdfAnisotropic')
    sheen.label='Smooth water over silt'
    sheen.inputs['Roughness'].default_value=.07
    t.link(n,sheen.inputs['Normal'])
    cover=t.new('ShaderNodeMixShader')
    t.link(t.math('MULTIPLY',fr.outputs[0],1.705,clamp=True),cover.inputs[0])
    t.link(silt.outputs[0],cover.inputs[1])
    t.link(sheen.outputs[0],cover.inputs[2])
    t.link(cover.outputs[0],mix.inputs[2])

    # Restore the long dark breaks where little fleets of travelling
    # ripples are resolved. Re-use the actual advected optical slopes.
    wash=_value(wide.inputs[0])
    t.link(t.math('MULTIPLY',wash,.645),wide.inputs[0])
    # The lee of the spit breaks the breeze over the sheltered shallows,
    # but the open channel still catches the low sun on many fine facets.
    shelter=t.ramp(t.sep(p)[1],-286.,-264.,1.,0.)
    quiet=t.math('MULTIPLY',clear,shelter)
    t.link(t.math('MULTIPLY',_value(wide.inputs[0]),t.ramp(quiet,.0,1.,.782,.233)),wide.inputs[0])
    # Keep the fine angular spread below the scale of the long waves.
    t.link(t.math('MULTIPLY',_value(wind.inputs['Roughness']),t.ramp(clear,.0,1.,1.04,.728)),wind.inputs['Roughness'])
    geo=t.vmath('SUBTRACT',n,g['Normal'])
    flutter=t.vmath('SCALE',geo,scale=t.math('MULTIPLY',wash,.613))
    # Over the narrow sand tongue the water lies in the lee of
    # the spit. A little undamped ripple still reaches the rigging.
    # The bow and Kelvin waves live on the displaced mesh itself.
    quiet=t.vmath('SUBTRACT',p,(264.,-287.,base.WATER_Z))
    length=t.vmath('LENGTH',t.vmath('MULTIPLY',quiet,(1./23.,1./18.,1.)))
    lane=t.ramp(length,.34,1.56,.42,.86)
    lane=t.math('ADD',lane,t.ramp(t.sep(p)[1],-283.,-265.,0.,.39))
    capillaries=t.mix(clear,t.vmath('ADD',geo,flutter),t.vmath('SCALE',geo,scale=lane))
    blown=t.vmath('NORMALIZE',t.vmath('ADD',g['Normal'],capillaries))
    t.link(blown,water.inputs['Normal'])
    t.link(blown,wind.inputs['Normal'])
    t.link(blown,sheen.inputs['Normal'])
    t.link(blown,fr.inputs[1])

def sunlight(scene):
    # A softer, cooler shoulder on the angular sky radiance. The
    # direction is global, including the early pass over the desert.
    nt=scene.world.node_tree
    t=sky._T(nt,'Opal_')
    v=next(n for n in nt.nodes if n.type=='TEX_COORD').outputs['Generated']
    bg=next(n for n in nt.nodes if n.type=='BACKGROUND')
    seen=_value(bg.inputs[0]).node.inputs[7]
    mu=t.vmath('DOT_PRODUCT',v,base.SUN_DIR)
    height=t.sep(v)[2]
    # Warm horizon around the sun and a little blue skylight at
    # quadrature. The atmospheric band thins as the view rises.
    horizon=t.ramp(height,.076,.303,1.,0.)
    toward=t.ramp(mu,.055,.986)
    warm=t.math('MULTIPLY',toward,t.math('MULTIPLY_ADD',horizon,.87,.13))
    noon=t.mix(warm,(.084,.194,.317),(.79,.732,.665))
    amount=t.math('MULTIPLY',t.ramp(mu,-.56,-.08),t.ramp(mu,-.08,.95,.51,.09))
    amount=t.math('MULTIPLY',amount,t.ramp(height,-.073,.03))
    tint=t.mix(amount,_value(seen),noon)
    air=t.math('MULTIPLY',horizon,toward)
    haze=t.vmath('SCALE',(1.,.808,.642),scale=t.math('MULTIPLY',air,.315))
    warmth=t.vmath('ADD',tint,haze)
    atten=t.math('MULTIPLY',t.ramp(mu,.68,.915),t.ramp(height,.02,.33))
    # Dust settles out above the river, leaving blue over the belt.
    halo=t.math('MULTIPLY',t.ramp(mu,.171,.724),t.ramp(mu,.753,.94,1.,0.))
    reach=t.math('MULTIPLY',halo,t.ramp(height,.101,.244))
    warmth=t.mix(t.math('MULTIPLY',reach,.514),warmth,(.138,.196,.279))
    t.link(t.vmath('SCALE',warmth,scale=t.math('MULTIPLY_ADD',atten,-.149,1.)),seen)

    # Warm shadow in the valley and a gradual return to the cool blue
    # skylight between the haze and the reflected high clouds.
    mist=bpy.data.materials.get('LOOK_River haze')
    if mist:
        src=next(n for n in mist.node_tree.nodes if n.type=='VOLUME_SCATTER')
        src.inputs['Anisotropy'].default_value=.321
        src.inputs['Color'].default_value=(.76,.691,.603,1.)
        skylight=next(n for n in mist.node_tree.nodes if n.label=='Diffuse skylight in the air')
        skylight.inputs[0].default_value=(.125,.142,.129,1.)
        # Let the far ribbon of marsh show through a little more.
        t=sky._T(mist.node_tree,'Reach_')
        density=t.math('MULTIPLY',_value(src.inputs['Density']),.775)
        t.link(density,src.inputs['Density'])
        t.link(density,skylight.inputs[1])
    # Scattering at the top of the humid layer: airborne dust above
    # the fields must still catch the low, oblique morning light.
    m=bpy.data.materials.get('LOOK_Suspended dust')
    if m:
        t=sky._T(m.node_tree,'Saharan_')
        a=next(n for n in t.nt.nodes if n.label=='Diffuse skylight in the air')
        g=t.new('ShaderNodeNewGeometry').outputs
        east=t.vmath('DOT_PRODUCT',g['Incoming'],tuple(-u for u in base.SUN_DIR))
        t.link(t.mix(t.ramp(east,.06,.862),_value(a.inputs[0]),(.252,.219,.187)),a.inputs[0])

def cotton():
    m=bpy.data.materials.get('SAIL_Strip cotton')
    if m is None:return
    t=sky._T(m.node_tree,'Seam_')
    lap=next(n.outputs['Fac'] for n in t.nt.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='SAIL_Lap')
    # The visible lap includes the shadow just beside the turned edge.
    opacity=t.ramp(lap,.008,.046,.43,1.072)
    cloth=next(n for n in t.nt.nodes if n.type=='BSDF_TRANSLUCENT')
    col=cloth.inputs['Color']
    # Forward scatter through the thin gores towards the water,
    # reusing the cloth normal and the actual stitched light path.
    reflected=t.new('ShaderNodeLightPath').outputs['Is Glossy Ray']
    # The stitch laps turn away more light than loose cotton.
    # Keep the darker joins in the specular image of the sail.
    seam=t.ramp(lap,.024,.061,.374,1.)
    amount=t.math('MULTIPLY',seam,2.59)
    transmission=t.math('MULTIPLY_ADD',reflected,amount,1.108)
    t.link(t.vmath('SCALE',_value(col),scale=t.math('MULTIPLY',opacity,transmission)),col)

    # The projecting strip of doubled fabric at the rope is narrower
    # than the penumbra on the river. Integrate the narrow gaps between
    # the ties for sunlight, keeping all individual lashings in view.
    parent=bpy.data.objects.get('SAIL_Yard in the wind')
    if parent:
        import region_sail as sail
        vs,fs=[],[]
        for i in range(97):
            u=i/96.
            end=sail.yardhead(u)-sail.HITCH
            vs.extend((end-sail.Z*.056,end+sail.Z*.198))
            if i: fs.append((2*i-2,2*i-1,2*i+1,2*i))
        me=bpy.data.meshes.new('S1_Headrope penumbra')
        me.from_pydata(vs,[],fs)
        o=bpy.data.objects.new(me.name,me)
        parent.users_collection[0].objects.link(o)
        o.parent=parent
        o.visible_camera=o.visible_diffuse=o.visible_glossy=False
        o.visible_transmission=o.visible_volume_scatter=False

def clear_air(scene):
    # The tailwind carries much less dust on the northern side. The
    # scattered blue extends further down towards that horizon.
    t=sky._T(scene.world.node_tree,'Sky_')
    nt=t.nt
    v=next(n for n in nt.nodes if n.type=='TEX_COORD').outputs['Generated']
    b=next(n for n in nt.nodes if n.type=='BACKGROUND')
    fg=_value(b.inputs[0]).node.inputs[7]
    x,north,z=t.sep(v)[:3]
    mu=t.vmath('DOT_PRODUCT',v,base.SUN_DIR)
    free=t.math('MULTIPLY',t.ramp(north,-.205,.96),t.ramp(mu,-.12,.88,1.,0.))
    free=t.math('MULTIPLY',free,t.ramp(z,-.014,.135,.153,1.))
    color=t.mix(free,(1.,1.,1.),(.359,.466,.515))
    skycol=t.vmath('MULTIPLY',_value(fg),color)
    # A single broad aureole. Its shoulder decreases monotonically
    # with angular distance from the sun, including above the haze
    # line. Use the same sky for the palm gaps and the water.
    belt=t.ramp(z,-.048,.396,1.,0.)
    warm=t.ramp(mu,.242,1.112)
    high=t.mix(warm,(.116,.201,.287),(.441,.397,.358))
    low=t.mix(warm,(.397,.406,.408),(.676,.609,.547))
    overcast=t.mix(belt,high,low)
    forward=t.math('POWER',t.math('MULTIPLY_ADD',mu,-3.39,4.39),-1.88)
    shoulder=t.vmath('SCALE',(1.,.843,.698),scale=t.math('MULTIPLY',forward,1.304))
    east=t.vmath('ADD',overcast,shoulder)
    weight=t.math('MULTIPLY',t.ramp(x,-.258,.618),t.ramp(z,-.16,-.009))
    weight=t.math('MULTIPLY',weight,t.ramp(north,.47,.857,1.,.0))
    high=t.math('MULTIPLY',t.ramp(z,.047,.396),t.ramp(x,.319,.935,1.,0.))
    high=t.math('MULTIPLY',high,t.ramp(north,-.338,-.792))
    east=t.mix(high,east,(.092,.174,.274))
    dust=t.math('MULTIPLY',t.ramp(north,-.49,-.954),t.ramp(z,.074,.44,1.,0.))
    skycol=t.vmath('MULTIPLY',skycol,t.mix(dust,(1.,1.,1.),(1.512,1.373,1.267)))
    t.link(t.mix(weight,skycol,east),fg)

def scattering():
    """Sky, sunlight and a blue-green return from the river, integrated
    through the white feathers. Narrow occlusion in the overlaps only."""
    for tag in ('Remiges','Winter','Nap','Patagium','Coverts','Quill'):
        mat=bpy.data.materials.get('EGRET_'+tag)
        if not mat:continue
        t=sky._T(mat.node_tree,'Flight_')
        plumage=tag in ('Winter','Nap')

        node=next(n for n in t.nt.nodes if n.label=='Diffuse transport through down')
        illum=node.inputs[0]
        pigment=_value(illum)
        g=t.new('ShaderNodeNewGeometry').outputs
        n=g['Normal']
        up=t.sep(n)[2]
        sun=t.vmath('DOT_PRODUCT',n,base.SUN_DIR)
        # A wing held vertically collects considerably less skylight
        # than the top of the folded neck. A broad shoulder lets the
        # coverts turn through that light during each stroke.
        fade=t.math('MULTIPLY_ADD',up,.64,t.math('MULTIPLY',sun,.70))
        strength=t.ramp(fade,-.57,1.06)
        shadow=(.526,.505,.478) if plumage else (.497,.478,.453)
        sunlit=(1.55,1.434,1.328) if plumage else (1.58,1.45,1.31)
        ambient=t.mix(strength,shadow,sunlit)
        if tag in ('Remiges','Coverts'):
            # Only the end of the vane, free from the next layer,
            # scatters light through to the underside of the wing.
            q=t.new('ShaderNodeAttribute',attribute_name='quill').outputs['Vector']
            tip=t.ramp(t.sep(q)[2],.57,.984)
            soft=t.math('MULTIPLY',tip,t.ramp(strength,.073,.796,.263 if tag=='Remiges' else .089,0.))
            ambient=t.mix(soft,ambient,(1.338,1.235,1.108))
        # The darkest wing visible from below still transmits the sky.
        layer=node.outputs[0].links[0].to_node
        layer.inputs[0].default_value=.587 if plumage else .625
        if tag!='Quill':
            edge=t.new('ShaderNodeAmbientOcclusion')
            edge.samples=3
            edge.inputs['Distance'].default_value=.043 if plumage else .027
            shelter=t.ramp(edge.outputs['AO'],.02,.94,.62,1.04)
            ambient=t.vmath('SCALE',ambient,scale=shelter)
        node.inputs[1].default_value=.805
        tint=t.vmath('MULTIPLY',pigment,ambient)
        t.link(tint,illum)

def apply(scene):
    glints()
    cotton()
    if bpy.data.materials.get("LOOK_River haze"):
        sunlight(scene)
        clear_air(scene)
    scattering()
