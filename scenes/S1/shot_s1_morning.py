"""S1 morning. Keep the same source directions before and after the print."""
from math import radians, pi
from mathutils import Vector as V
import bpy
import numpy as np
import base as B


def paving(scene):
    ob = scene.objects.get('ROOF_cotto')
    if not ob:
        return
    for mat in set(ob.data.materials):
        t = mat.node_tree
        for bs in [n for n in t.nodes if n.type == 'BSDF_PRINCIPLED']:
            col = bs.inputs['Base Color']
            mix = t.nodes.new('ShaderNodeMixRGB')
            mix.blend_type = 'MIX'
            mix.label = 'Dry cotto'
            mix.location = bs.location+V((-228,115))
            mix.inputs[0].default_value = .5
            # Keep the clay, polish and joints below this 50% wash.
            # Its pigment now comes from firing each slab individually.
            attr = t.nodes.new('ShaderNodeAttribute')
            attr.attribute_name = attr.name = 'ROOF_firing'
            attr.location = mix.location+V((-1499,214))
            # Use the firing value only for lightness. The same clay and
            # transfer curve run across the whole roof in all seasons.
            lum = t.nodes.new('ShaderNodeVectorMath')
            lum.operation = 'DOT_PRODUCT'
            lum.location = mix.location+V((-1287,214))
            t.links.new(attr.outputs['Color'],lum.inputs[0])
            lum.inputs[1].default_value = (.2126,.7152,.0722)
            value = lum.outputs['Value']
            for i,(op,level) in enumerate((('DIVIDE',.301),('POWER',1.5))):
                m = t.nodes.new('ShaderNodeMath')
                m.operation = op
                m.location = mix.location+V((-1075+212*i,214))
                t.links.new(value,m.inputs[0])
                m.inputs[1].default_value = level
                value = m.outputs[0]
            clay = t.nodes.new('ShaderNodeVectorMath')
            clay.operation = 'SCALE'
            clay.location = mix.location+V((-651,214))
            clay.inputs[0].default_value = (.6105,.4793,.3813)
            t.links.new(value,clay.inputs['Scale'])
            value = clay.outputs[0]
            for i,(op,level) in enumerate((('MINIMUM',.90),('MAXIMUM',.05))):
                step = t.nodes.new('ShaderNodeVectorMath')
                step.location = mix.location+V((-439+212*i,214))
                step.operation = op
                t.links.new(value,step.inputs[0])
                step.inputs[1].default_value = (level,)*3
                value = step.outputs[0]
            t.links.new(value,mix.inputs[2])
            if col.is_linked:
                t.links.new(col.links[0].from_socket,mix.inputs[1])
            else:
                mix.inputs[1].default_value = col.default_value
            t.links.new(mix.outputs[0],col)
            rough = bs.inputs['Roughness']
            if not rough.is_linked:
                rough.default_value = min(.95,rough.default_value+.12)
                continue
            val = rough.links[0].from_socket
            for i,(op,level) in enumerate((('ADD',.12),('MINIMUM',.95))):
                m = t.nodes.new('ShaderNodeMath')
                m.operation = op
                m.location = bs.location+V((-442+214*i,-226))
                t.links.new(val,m.inputs[0])
                m.inputs[1].default_value = level
                val = m.outputs[0]
            t.links.new(val,rough)


def enamel(scene):
    """Shared turquoise, worn through to gold. Only the shoulder is matt."""
    if not scene.objects.get('LIFE_Can'):
        return
    colours = {(.12,.49,.82):('226487','3186AD','4A99B4'),
               (.28,.43,.53,.64):('5A3F24','8F6633','B98B4E','D9B87E')}
    flakes = {(.669,.683):(.639,.653),(.706,.759):(.676,.729)}
    for name in ('Cobalt','Thinned_enamel','Footing','Spout','Socket'):
        m = bpy.data.materials['LIFE_'+name]
        for n in m.node_tree.nodes:
            if n.type == 'VALTORGB':
                stops = n.color_ramp.elements
                pos = tuple(round(e.position,4) for e in stops)
                if pos in colours:
                    for e,hexcode in zip(stops,colours[pos]):
                        e.color = (*B._rgb(hexcode),1.)
            elif n.type == 'MAP_RANGE':
                lo,hi = n.inputs['From Min'],n.inputs['From Max']
                key = round(lo.default_value,4),round(hi.default_value,4)
                if key in flakes:
                    lo.default_value,hi.default_value = flakes[key]
    lid = next(o for o in scene.objects if o.name.startswith('LIFE_Can_fill_shoulder'))
    copy = bpy.data.materials['LIFE_Thinned_enamel'].copy()
    copy.name = 'S1_Enamel on lid'
    lid.data.materials[0] = copy
    t = copy.node_tree
    bs = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    coat = bs.inputs['Coat Weight']
    m = t.nodes.new('ShaderNodeMath')
    m.operation = 'MULTIPLY'
    m.location = bs.location + V((-206,-374))
    m.inputs[1].default_value = .2
    t.links.new(coat.links[0].from_socket,m.inputs[0])
    t.links.new(m.outputs[0],coat)
    r = bs.inputs['Roughness']
    for link in list(r.links):
        t.links.remove(link)
    r.default_value = .5


def wings(scene):
    for o in scene.objects:
        if o.name.startswith('MOTION_Bay gull'):
            o.hide_render = True
        if o.name.startswith('LIFE_Copper_wing') and o.type=='MESH':
            a = o.data.color_attributes['LIFE_scales']
            c = np.empty((len(a.data),4),'f')
            a.data.foreach_get('color',c.ravel())
            # Follow LIFE's 24 radial steps and 51 steps along each scalloped
            # edge. The membrane thins to amber between the ribs at the tip.
            amber = (c[:,0]>.27)&(c[:,2]<.13)
            r,t = np.divmod(np.flatnonzero(amber),52)
            r,t = .017+.983*r/24., t/51.
            fore = 'Fore' in o.parent.name
            # Seat the two membranes against one another at the thorax.
            # Carry the overlap through camber and twist, leaving the
            # span, scalloped tips and hinge animation alone.
            radial = .017+.983*(np.arange(len(c))//52)/24.
            dy = (-.00128 if fore else .00128)*np.maximum(0.,1.-radial/.6)**1.24
            for block in [o.data.vertices]+[k.data for k in o.data.shape_keys.key_blocks]:
                p = np.empty((len(block),3),'f')
                block.foreach_get('co',p.ravel())
                p[:,1] += dy
                p[:,2] += .019*dy
                block.foreach_set('co',p.ravel())
            o.data.update()
            flute = .5+.5*np.cos(2*pi*t*(8. if fore else 7.35))
            vein = r*flute**4
            u = np.clip(.22+1.5*(r-.42)+.27*(t-.5)+.15*np.sin(18*t)*r,.08,1.)
            if not fore:
                u *= .84
            scale = (c[amber,0]/.755)**.354 * .964 * (1.-.39*flute**7*r)
            red = (.99+.15*u)*(1.-.46*vein)
            green = (.265+.575*u)*(1.-.92*vein)*(1.-.32*np.exp(-((r-.32)/.25)**2))
            c[amber,:3] = np.column_stack((red,green,np.full_like(red,.001)))*scale[:,None]
            a.data.foreach_set('color',c.ravel())
    mat = bpy.data.materials.get('LIFE_Copper_scales')
    if not mat:
        return
    t = mat.node_tree
    for node in t.nodes:
        if node.type=='MIX_SHADER':
            node.inputs[0].default_value = .41
        if node.type=='BSDF_PRINCIPLED':
            t.links.new(node.inputs['Base Color'].links[0].from_socket,node.inputs['Emission Color'])
            node.inputs['Emission Strength'].default_value = .94
            node.inputs['Sheen Weight'].default_value = .01
            node.inputs['Specular IOR Level'].default_value = .22


def _sea_air(t,scatter):
    """Directional tint of the upper sky. Keep the original cloud
    photograph and the original lighting of the water and roof."""
    n = t.nodes
    clear = n.get('S1_Clear_above')
    if not clear:
        return
    high = n.new('ShaderNodeMixRGB')
    high.location = (-237,1937)
    high.label = 'Looking out to sea'
    high.inputs[1].default_value = (1.31,1.094,.714,1.)
    high.inputs[2].default_value = clear.inputs[2].default_value
    t.links.new(scatter,high.inputs[0])
    t.links.new(high.outputs[0],clear.inputs[2])

    # Recover the thin bright edges of the clouds in the salt air.
    # The red to blue ratio separates them from the blue sky in the
    # HDRI. Fade this out near the horizon, which merges into the sea.
    env = n['LOOK_A_remove_disc'].outputs[0]
    channels = n.new('ShaderNodeSeparateXYZ')
    channels.location = (-1793,1025)
    t.links.new(env,channels.inputs[0])
    tint = n.new('ShaderNodeMath')
    tint.location = (-1591,1037)
    tint.operation = 'DIVIDE'
    t.links.new(channels.outputs[0],tint.inputs[0])
    t.links.new(channels.outputs[2],tint.inputs[1])
    mask = n.new('ShaderNodeMapRange')
    mask.location = (-1392,1043)
    mask.interpolation_type = 'SMOOTHERSTEP'
    mask.inputs[1].default_value = .36
    mask.inputs[2].default_value = .565
    t.links.new(tint.outputs[0],mask.inputs[0])
    view = n.new('ShaderNodeMath')
    view.location = (-1179,1010)
    view.operation = 'MULTIPLY'
    t.links.new(mask.outputs[0],view.inputs[0])
    t.links.new(n['LOOK_Direct_view'].outputs['Is Camera Ray'],view.inputs[1])
    lift = n.new('ShaderNodeMath')
    lift.location = (-1179,1334)
    lift.operation = 'MULTIPLY_ADD'
    lift.inputs[1].default_value = .88
    lift.inputs[2].default_value = .12
    t.links.new(n['S1_Sea_mist'].outputs[0],lift.inputs[0])
    edge = n.new('ShaderNodeMath')
    edge.location = (-971,1114)
    edge.operation = 'MULTIPLY'
    t.links.new(view.outputs[0],edge.inputs[0])
    t.links.new(lift.outputs[0],edge.inputs[1])
    clouds = n.new('ShaderNodeMixRGB')
    clouds.location = (-766,1019)
    clouds.blend_type = 'ADD'
    clouds.inputs[2].default_value = (.462,.421,.442,1.)
    t.links.new(env,clouds.inputs[1])
    t.links.new(edge.outputs[0],clouds.inputs[0])
    t.links.new(clouds.outputs[0],n['LOOK_Morning'].inputs[1])


def skylight(scene):
    scene.world.mist_settings.start = 25.
    t = scene.world.node_tree
    n = t.nodes
    bg = n.get('LOOK_Sky')
    if not bg:
        return
    n['LOOK_A_bearing'].inputs['Rotation'].default_value[2] = radians(-33.1)
    n['LOOK_A_bearing'].inputs['Scale'].default_value[2] = 1.754
    n['LOOK_Sea_glow'].inputs[1].default_value = (.955,-.050,.293)
    # Keep the HDRI for both the illumination and reflected glints.
    n['LOOK_Morning'].inputs[2].default_value = (.648,.472,.28,1.)
    n['LOOK_Warm_horizon'].inputs[1].default_value = 6.01
    # Split the same radiance, including the camera-ray multiplier. Keep
    # the strength of the background available to the film's final pass.
    sky = n.new('ShaderNodeVectorMath')
    sky.operation = 'SCALE'
    sky.location = (603,685)
    # Forward scattering close to the morning sun, visible above the boy.
    towards = n.new('ShaderNodeVectorMath')
    towards.location = (-478,1224)
    towards.operation = 'DOT_PRODUCT'
    sun = scene.objects['LOOK_Sun']
    towards.inputs[1].default_value = sun.rotation_euler.to_matrix()@V((0,0,1))
    t.links.new(n['LOOK_Sky_direction'].outputs['Generated'],towards.inputs[0])
    # Thin marine haze has a long blue-grey shoulder and a much
    # narrower, apricot forward lobe. Both are fixed on the world dome.
    colour = bg.inputs[0].links[0].from_socket
    for i,(near,far,blend,rgb) in enumerate((
            (.23,.9,'MULTIPLY',(.736,.547,.531)),
            (.913,1.002,'ADD',(2.32,1.381,.709)))):
        curve = n.new('ShaderNodeMapRange')
        curve.location = (-241,1271+316*i)
        curve.interpolation_type = 'SMOOTHERSTEP'
        curve.inputs[1].default_value = near
        curve.inputs[2].default_value = far
        t.links.new(towards.outputs['Value'],curve.inputs[0])
        if i==0:
            _sea_air(t,curve.outputs[0])
        view = n.new('ShaderNodeMath')
        view.location = (0,1207+316*i)
        view.operation = 'MULTIPLY'
        t.links.new(curve.outputs[0],view.inputs[0])
        t.links.new(n['LOOK_Direct_view'].outputs['Is Camera Ray'],view.inputs[1])
        bank = n.new('ShaderNodeMixRGB')
        bank.label = ('Salt air','Sun glow')[i]
        bank.location = (110+i*216,966)
        bank.blend_type = blend
        t.links.new(view.outputs[0],bank.inputs[0])
        t.links.new(colour,bank.inputs[1])
        bank.inputs[2].default_value = (*rgb,1.)
        colour = bank.outputs[0]
    t.links.new(colour,sky.inputs[0])
    t.links.new(bg.inputs[1].links[0].from_socket,sky.inputs['Scale'])
    t.links.remove(bg.inputs[1].links[0])
    t.links.new(sky.outputs[0],bg.inputs[0])
    bg.inputs[1].default_value = .57
    emit = n.new('ShaderNodeEmission')
    emit.label = 'Sky return'
    emit.location = (829,745)
    t.links.new(sky.outputs[0],emit.inputs[0])
    emit.inputs[1].default_value = .43
    add = n.new('ShaderNodeAddShader')
    add.location = (1080,488)
    out = n['LOOK_World']
    out.location = (1300,488)
    t.links.new(bg.outputs[0],add.inputs[0])
    t.links.new(emit.outputs[0],add.inputs[1])
    t.links.new(add.outputs[0],out.inputs[0])


def light(scene, softbox):
    sun = scene.objects.get('LOOK_Sun')
    if not sun:
        return
    sun.rotation_euler = (radians(62),0,radians(87))
    skylight(scene)
    distance = 100.
    d = bpy.data.lights.new('S1_East','AREA')
    east = bpy.data.objects.new(d.name,d)
    scene.collection.objects.link(east)
    east.rotation_euler = sun.rotation_euler
    east.location = east.rotation_euler.to_matrix() @ V((0,0,distance))
    d.shape = 'DISK'
    d.size = 2.4
    d.color = sun.data.color
    d.energy = sun.data.energy*.43*pi*distance*distance
    sun.data.energy *= .57
    window = scene.objects.get('LOOK_Window')
    if window:
        group = bpy.data.collections.new('S1_Window_receivers')
        for ob in scene.objects:
            if ob.type in {'MESH','CURVES','CURVE'} and not ob.name.startswith('TREE_'):
                group.objects.link(ob)
        window.light_linking.receiver_collection = group
    # Light coming back off the lime terraces should still carry the
    # shutter green and ochre across the bay after the morning finish.
    softbox('Opposite_terrace',(4.56,4.91,6.9),(15.6,.1,1.44),
            (4.3,4.12),1802.,(.981,.943,.913),
            ('TOWN_window','TOWN_laundry','TOWN_shutters','LIFE_Wash',
             'TOWN_steps','TOWN_dark','TOWN_reserve','TOWN_tank_dark'))
    softbox('Dome',(125.,-54.,30.),(130.,-75.,14.),
            (8.2,7.8),5437.,(1.,.91,.82),('TOWN_dome','TOWN_steps_14'))
    for name,w,h in [('S1_Thin_haze',2.9,2.3),('S1_Cotto_light',2.5,1.8),
                     ('LOOK_Lime',2.8,2.29),('LOOK_Laundry',.89,2.81),
                     ('S1_Opposite_terrace',2.82,2.64),('S1_Dome',2.82,2.69)]:
        original = scene.objects.get(name)
        if not original:
            continue
        bounce = original.copy()
        bounce.data = original.data.copy()
        bounce.name = bounce.data.name = 'S1_Return_'+name
        scene.collection.objects.link(bounce)
        bounce.data.size = w
        bounce.data.size_y = h
        bounce.data.energy *= .43
        original.data.energy *= .57
        bounce.light_linking.receiver_collection = original.light_linking.receiver_collection
    softbox('Sky_on_flowers',(-2.87,4.87,6.16),(0.,0.,3.46),
            (2.87,2.68),729.,(.959,.981,1.),
            ('TREE_Blossom','TREE_Foliage','TREE_Hook_flowers','TREE_May'))
    # Keep both parts of the return at the same angular size on the bark.
    # Fade the colour so the lamp wattages remain available for the finish.
    pivot = V((-.07,.05,1.08))
    colour = V((1.,.904,.816))
    for name,k,part in [('Lime_on_bark',1.,.43),('Lime_on_bark_wide',2.25,.57)]:
        source = pivot + k*(V((-1.45,.41,1.74))-pivot)
        light = softbox(name,source,pivot,(k,1.4*k),33.28*part*k*k,colour,
                        ('TREE_Bark_old','TREE_Sloughing','TREE_Foliose'))
        if not light:
            continue
        for f,v in [(1,0.),(76,0.),(79,.22),(82,.88),(83,1.),(85,1.)]:
            light.data.color = colour*v
            light.data.keyframe_insert('color',frame=f)


def return_light(softbox, name, source, aim, level, colour, receivers, span=4.4):
    """Sky return onto one group. Level in W/m² perpendicular to centre.
    The distant lamps lie nearly on one ray at the scale of these roofs."""
    distance = (V(source)-V(aim)).length
    power = level*pi*distance**2
    for suffix,size,share in (('_sky',span,.57),('_return',2.76,.43)):
        lamp = softbox(name+suffix,source,aim,(size,size),power*share,colour,receivers)
        if lamp:
            lamp.data.use_shadow = False
            lamp.visible_glossy = False


def coast(scene,softbox):
    # The opposite side of the sky returns to the east parapet.
    # Only the wall receives the full return.
    return_light(softbox,'West_lime',(-17.,-3.8,10.),(5.94,-.7,.54),
                 .951,(.672,.84,1.),
                 ('ROOF_parapets','ROOF_bedding','ROOF_copings','ROOF_old lime'))
    return_light(softbox,'North_lime',(-2.,17.7,8.1),(.4,-4.92,.59),
                 .577,(1.,.946,.906),
                 ('ROOF_parapets','ROOF_bedding','ROOF_copings','ROOF_old lime'))
    return_light(softbox,'Caps',(-14.5,3.61,11.),(4.12,-2.1,.92),
                 1.18,(1.,.911,.761),('ROOF_copings','ROOF_bedding'))
    # A much weaker return in the shadow of the coping. Its extent is
    # limited by the angle, ending short of the sun line at x = 4.10 m.
    # In each three-metre run the two shares have the same footprint.
    for i in range(4):
        y = -3.5 + 3.*i
        for side,length,fraction in (('wide',3.,.57),('near',2.975,.43)):
            lamp = softbox('Limestone_%d_%s'%(i,side),(5.292,y,.892),(5.292,y,0.),
                           (.924,length),1.18*fraction,(.382,.858,1.),('ROOF_cotto',))
            if lamp:
                lamp.visible_glossy = False
                lamp.data.spread = radians(59)
    bay = scene.objects.get('TOWN_bay')
    if not bay:
        return
    # Diffuse colour of suspended material below the ripples. Keep the
    # photographed sky in the moving lanes and the launch's broken wake.
    t = bay.data.materials[0].node_tree
    out = next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
    result = out.inputs[0].links[0].from_socket
    scatter = t.nodes.new('ShaderNodeBsdfDiffuse')
    scatter.location = out.location+V((-226,-280))
    scatter.inputs['Color'].default_value = (.642,.716,.60,1.)
    mix = t.nodes.new('ShaderNodeMixShader')
    mix.location = out.location
    out.location.x += 223
    # At grazing incidence the silvery scattering takes over from the
    # deeper green and the long wind lanes nearest the houses.
    geometry = t.nodes.new('ShaderNodeNewGeometry')
    geometry.location = mix.location + V((-1030,330))
    separate = t.nodes.new('ShaderNodeSeparateXYZ')
    separate.location = mix.location + V((-826,330))
    t.links.new(geometry.outputs['Position'],separate.inputs[0])
    receding = t.nodes.new('ShaderNodeMath')
    receding.location = mix.location + V((-617,330))
    receding.operation = 'DIVIDE'
    receding.inputs[0].default_value = -185.
    t.links.new(separate.outputs['Y'],receding.inputs[1])
    depth = t.nodes.new('ShaderNodeMapRange')
    depth.location = mix.location + V((-334,340))
    depth.inputs[3].default_value = .694
    depth.inputs[4].default_value = .302
    t.links.new(receding.outputs[0],depth.inputs[0])
    t.links.new(depth.outputs[0],mix.inputs[0])
    t.links.new(result,mix.inputs[1])
    t.links.new(scatter.outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],out.inputs[0])
    return_light(softbox,'Gulf',(910,-1692,14200),(810,-670,-15),
                 2.65,(1.,.978,.97),('TOWN_bay',))


def _scrim(scene,hair,lid):
    """Trim the very narrow solar reflection as the can turns into it.
    The rim of the hair needs a lighter scrim against the morning sky.
    Keep both the direction and the two existing shares of the sun."""
    sun = scene.objects.get('LOOK_Sun')
    east = scene.objects.get('S1_East')
    if not sun or not east:
        return
    others = bpy.data.collections.new('S1_Terrace_sun')
    groups = [('Lid',lid,.084),('Rim',hair,.68)]
    for ob in scene.objects:
        if ob.type in {'MESH','CURVE','CURVES'} and not ob.name.startswith(hair+lid):
            others.objects.link(ob)
    sun.light_linking.receiver_collection = others
    full = east.light_linking.receiver_collection.objects
    for name,parts,level in groups:
        group = bpy.data.collections.new('S1_'+name+'_sun')
        for ob in list(full):
            if ob.name.startswith(parts):
                group.objects.link(ob)
                full.unlink(ob)
        if not group.objects:
            continue
        for source in (sun,east):
            lamp = source.copy()
            lamp.data = source.data.copy()
            lamp.name = lamp.data.name = 'S1_'+name+'_'+source.name
            scene.collection.objects.link(lamp)
            lamp.light_linking.receiver_collection = group
            lamp.data.energy *= level
            lamp.data.cycles.max_bounces = 0


def reflections(scene,softbox):
    """Keep the window across the jets, off the enamel and backlit hair."""
    pane = scene.objects.get('LOOK_Glazing')
    if not pane:
        return
    hair = ('BOY_Luca.hair','BOY_Luca.windblown fringe')
    lid = ('LIFE_Can_fill_shoulder','LIFE_Can_lid_medallion','LIFE_Can_cap_pin')
    # The boy already has a rim of direct sun, with no change of bearing.
    for name in ('S1_Glazed_lime','LOOK_Window'):
        lamp = scene.objects.get(name)
        if lamp and lamp.light_linking.receiver_collection:
            objects = lamp.light_linking.receiver_collection.objects
            for obj in list(objects):
                if obj.name.startswith(hair+lid):
                    objects.unlink(obj)
    receivers = bpy.data.collections.new('S1_Pane_receivers')
    for o in scene.objects:
        if o.type in {'MESH','CURVE','CURVES'} and o.name not in hair and not o.name.startswith(lid):
            receivers.objects.link(o)
    pane.light_linking.receiver_collection = receivers
    _scrim(scene,hair,lid)
    # Broad reflected sky along the part and the blue return from
    # the window in the lid. Keep the occlusion of the fine strands
    # and of the fingers and handle against the enamel.
    body = ('LIFE_Can_cobalt','LIFE_Can_spout','LIFE_Can_foot','LIFE_Can_stay',
            'LIFE_Can_folded','LIFE_Can_filling','LIFE_Can_top_',lid[0])
    can = (.39,.72,.89)
    head = (.474,1.05,1.196)
    for name,loc,aim,power,rgb,objects,span in (
            ('Open_sky',(.21,3.59,4.74),head,6.84,(.718,.891,1.),hair,4.37),
            ('Upper_pane',(4.12,-1.58,2.12),can,2.18,(.404,.91,.904),lid[:1],3.36),
            ('Mint',(-2.31,2.51,3.41),can,.38,(.74,1.,.841),body,3.36)):
        watts = power*pi*(V(loc)-V(aim)).length_squared
        for suffix,size,k in (('_wide',span,.57),('_near',2.75,.43)):
            lamp = softbox(name+suffix,loc,aim,(size*.88,size),watts*k,rgb,objects)
            if lamp and name=='Mint':
                lamp.visible_glossy = False
    # The dulled brass badge catches a warmer, broken reflection from
    # plaster around the same window. Same solid angle for both parts.
    for suffix,span,share in (('wall',3.19,.57),('return',2.36,.43)):
        softbox('Ochre_'+suffix,(4.24,-1.72,1.914),can,
                (1.04*2.36/span,span),118.617*share,(1.,.66,.212),lid[1:],spec=True)
