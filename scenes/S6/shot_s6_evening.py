"""Supper continuity for the cutting shot. Palette codes are sRGB, node
coefficients are linear. Sea air follows the elevation of the finished camera.
"""
from math import hypot, radians, degrees, asin
import bpy
from mathutils import Vector
from region_fruit_tools import rgb


def node(t, kind, label, x, y, op=None):
    n = t.nodes.new('ShaderNode' + kind)
    n.name = n.label = 'S6_' + label
    n.location = (x, y)
    if op:
        n.operation = op
    return n


def ramp(t, positions, codes):
    row = next(n.color_ramp.elements for n in t.nodes if n.type == 'VALTORGB'
               and tuple(round(e.position, 3) for e in n.color_ramp.elements) == positions)
    for stop, value in zip(row, codes):
        stop.color = rgb(value)


def mapping(t, low, high):
    return next(n for n in t.nodes if n.type == 'MAP_RANGE'
                and abs(n.inputs[1].default_value-low) < 1e-5
                and abs(n.inputs[2].default_value-high) < 1e-5)


def base_colour(t):
    return next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color']


def tint(t, factor):
    dst = base_colour(t)
    if dst.is_linked:
        x,y = dst.node.location
        n = node(t, 'VectorMath', 'Pigment', x-210, y+160, 'MULTIPLY')
        n.inputs[1].default_value = factor
        t.links.new(dst.links[0].from_socket, n.inputs[0])
        t.links.new(n.outputs[0], dst)
    else:
        dst.default_value = tuple(a*b for a,b in zip(dst.default_value, factor)) + (1.,)


def floor():
    mat = bpy.data.materials.get('ROOF_unglazed cotto')
    if not mat:
        return
    t = mat.node_tree
    mix = base_colour(t).links[0].from_node
    x,y = mix.location
    a = node(t, 'Attribute', 'Slab', x-820, y+325)
    a.attribute_name = 'ROOF_firing'
    a.location.x -= 620
    def feed(kind, op, column, value, socket, factor):
        n = node(t, kind, 'Clay ' + op, x-1240+205*column, y+325, op)
        t.links.new(value, n.inputs[socket])
        n.inputs[1-socket if socket < 2 else 0].default_value = factor
        return n.outputs['Value'] if op == 'DOT_PRODUCT' else n.outputs[0]
    luma = feed('VectorMath', 'DOT_PRODUCT', 0, a.outputs['Color'], 0, (.2126,.7152,.0722))
    norm = feed('Math', 'DIVIDE', 1, luma, 0, .301)
    power = feed('Math', 'POWER', 2, norm, 0, 1.5)
    clay = feed('VectorMath', 'SCALE', 3, power, 3, (.6105,.4793,.3813))
    upper = feed('VectorMath', 'MINIMUM', 4, clay, 0, (.90,)*3)
    color = feed('VectorMath', 'MAXIMUM', 5, upper, 0, (.05,)*3)
    t.links.new(color, mix.inputs[2])


def sea_air(scene):
    """Measure the actual view axis, including the two shutter handles."""
    if not scene.use_nodes or 'LOOK_Sea_air' not in scene.node_tree.nodes:
        return
    import craft
    t = scene.node_tree
    share = t.nodes['LOOK_Sea_air'].inputs[1]
    # Evaluate the final, unconstrained camera in isolation. This is the
    # actual camera datablock, including its delta channels and animation,
    # without evaluating every person's hair and skin 136 times.
    view = bpy.data.scenes.new('S6_Camera survey')
    view.collection.objects.link(scene.camera)
    view.camera = scene.camera
    try:
        for f in range(scene.frame_start-1, scene.frame_end+2):
            view.frame_set(f)
            camera = view.camera.evaluated_get(view.view_layers[0].depsgraph)
            tilt = degrees(asin(-camera.matrix_world.col[2].z))
            share.default_value = .35 - .23 * min(1., max(0.,tilt)/16.5)
            share.keyframe_insert('default_value',frame=f)
    finally:
        bpy.data.scenes.remove(view)
    for curve in craft.curves(t):
        if curve.data_path == share.path_from_id('default_value'):
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'
    scene.frame_set(scene.frame_current)


def air(scene):
    if scene.world and scene.world.use_nodes:
        t = scene.world.node_tree
        ns = t.nodes
        if 'LOOK_Lit_ice' in ns:
            ns['LOOK_Open_violet'].inputs[1].default_value = (.045,.040,.085)
            ns['LOOK_Stretch'].inputs[1].default_value = (1.47,.40,.92)
            ns['LOOK_Cirrus'].inputs['Detail'].default_value = 2
            ns['LOOK_Cirrus'].inputs['Roughness'].default_value = .45
            ns['LOOK_Fibres'].inputs['From Min'].default_value = .46
            ns['LOOK_Fibres'].inputs['From Max'].default_value = .80
            ice = ns['LOOK_Lit_ice']
            ice.inputs[2].default_value = (1.25,.86,.52,1.)
            lp = ns['LOOK_Direct_view'].outputs
            seen = node(t, 'Math', 'View and reflection', 190, 920, 'MAXIMUM')
            for j,k in enumerate(('Is Camera Ray', 'Is Glossy Ray')):
                t.links.new(lp[k], seen.inputs[j])
            k = node(t, 'Math', 'West', 400, 920, 'MULTIPLY')
            t.links.new(seen.outputs[0], k.inputs[0])
            glow = node(t, 'Math', 'Sunward', -40, 1240, 'POWER')
            glow.inputs[1].default_value = 3.
            t.links.new(ns['LOOK_Gold_air'].outputs[0], glow.inputs[0])
            bands = node(t, 'Math', 'Lit bands', 190, 1240, 'ADD')
            t.links.new(glow.outputs[0], bands.inputs[0])
            t.links.new(ns['LOOK_Long_cloud'].outputs[0], bands.inputs[1])
            t.links.new(bands.outputs[0], k.inputs[1])
            ns['LOOK_Sky_print'].inputs[1].default_value = -.36
            n = node(t, 'MixRGB', 'Apricot', 805, 702)
            n.blend_type = 'ADD'
            n.use_clamp = False
            t.links.new(k.outputs[0], n.inputs[0])
            t.links.new(ice.outputs[0], n.inputs[1])
            n.inputs[2].default_value = (2.8,1.4,.25,1.)
            t.links.new(n.outputs[0], ns['LOOK_Sky'].inputs[0])
    if scene.use_nodes and 'LOOK_Horizon' in scene.node_tree.nodes:
        scene.node_tree.nodes['LOOK_Horizon'].inputs[2].default_value = (.86,.58,.50,1.)
    for ob in scene.objects:
        if ob.name.startswith('MOTION_Bay gull'):
            ob.hide_render = True
    for name in ('ROOF_limewash', 'ROOF_limestone coping'):
        mat = bpy.data.materials.get(name)
        if mat:
            tint(mat.node_tree, (1.25,1.02,.90))
            if name == 'ROOF_limewash':
                mapping(mat.node_tree,.058,.85).inputs[4].default_value = .35


def beds():
    for i in range(6):
        for part in ('stem', 'crown'):
            ob = bpy.data.objects.get('GARDEN_sapling_%02d_%s' % (i,part))
            if ob is None or ob.type != 'MESH':
                continue
            for j,(x,y,angle,size) in enumerate(((.07,.03,100,.90),(-.05,.06,-125,.80),
                                                 (.02,-.07,170,.72)), 1):
                c = ob.copy()
                c.name = ob.name + '_S6_%d'%j
                c.location += Vector((x,y,0.))
                c.rotation_euler.z += radians(angle)
                c.scale *= size
                ob.users_collection[0].objects.link(c)


def board():
    mat = bpy.data.materials.get('FRUIT_Teal on turned edge')
    if not mat:
        return
    t = mat.node_tree
    ramp(t, (.17,.42,.62,.82), ('2F4949','406260','597B7B','8B9E9C'))
    gold = next(n for n in t.nodes if n.type == 'MIX_RGB'
                and max(abs(a-b) for a,b in zip(n.inputs[1].default_value, rgb('D1AD78'))) < 1e-5)
    gold.inputs[1].default_value = rgb('C79A55')
    gold.inputs[2].default_value = rgb('E2BC72')
    # Use the same mm coordinates as the two turned lines on the lip.
    r = next(n.outputs['Value'] for n in t.nodes if n.type == 'VECT_MATH' and n.operation == 'LENGTH')
    z = next(n.outputs['Z'] for n in t.nodes if n.type == 'SEPXYZ')
    paint = mapping(t,.748,.853)
    x,y = paint.location
    worn = paint.outputs[0]
    targets = [link.to_socket for link in worn.links]
    bare = node(t, 'Math', 'Oak', x+220,y+350,'MAXIMUM')
    for j,(coord,a,b) in enumerate(((r,157.,157.6),(z,-7.5,-5.))):
        m = node(t, 'MapRange', ('Inner wall','Underside')[j],x-205+j*200,y+425)
        m.clamp = True
        t.links.new(coord,m.inputs[0])
        for k,h in enumerate((a,b,1.,0.),1):
            m.inputs[k].default_value=h
        t.links.new(m.outputs[0],bare.inputs[j])
    result = node(t, 'Math', 'Paint loss', x+430,y+280,'MAXIMUM')
    t.links.new(worn,result.inputs[0])
    t.links.new(bare.outputs[0],result.inputs[1])
    for dst in targets:
        t.links.new(result.outputs[0],dst)

    foot = bpy.data.objects['FRUIT_Pedestal'].data
    for v in foot.vertices:
        if -.0579 <= v.co.z <= -.017:
            q = .073 / hypot(v.co.x,v.co.y)
            v.co.x *= q
            v.co.y *= q
    foot.update()
    t = bpy.data.materials['FRUIT_Turned oak'].node_tree
    ramp(t, (0.,.205,.315,.395,.59,1.), ('A59495','98807D','8E766D','917D75','A4918D','A59495'))
    dark = next(n for n in t.nodes if n.type == 'MIX_RGB'
                and max(abs(a-b) for a,b in zip(n.inputs[2].default_value, rgb('482915'))) < 1e-5)
    dark.inputs[2].default_value = rgb('3E2C25')
    # Year ring spacing, wandering earlywood and pore contrast on the foot.
    for old, new in ((.264,(.11,)), (4.3,(8.,-4.)), (.99,(.50,.75))):
        m = next(n for n in t.nodes if n.type == 'MATH' and
                 n.operation == 'MULTIPLY_ADD' and abs(n.inputs[1].default_value-old)<1e-5)
        for j,value in enumerate(new,1):
            m.inputs[j].default_value = value
    rate = next(n for n in t.nodes if n.type == 'MATH' and
                n.operation == 'MULTIPLY' and abs(n.inputs[0].default_value-2.64)<1e-5)
    rate.inputs[0].default_value = 1.1
    tool = next(n for n in t.nodes if n.type == 'BUMP' and
                abs(n.inputs['Distance'].default_value-.000013)<1e-8)
    tool.inputs['Strength'].default_value = 0.
    bs = base_colour(t).node
    bs.inputs['Coat Weight'].default_value = 0.
    bs.inputs['Specular IOR Level'].default_value = .2
    rough = mapping(t,.21,.73)
    rough.inputs[3].default_value = .80
    rough.inputs[4].default_value = .64


def sandro():
    ring = bpy.data.objects.get('CHECK_Septum')
    if ring:
        ring.hide_render = True
    mat = bpy.data.materials.get('CHECK_Gingham')
    if mat:
        t = mat.node_tree
        next(n for n in t.nodes if n.type=='MAPPING' and n.name in ('ASSET_mapping','mapping')).inputs['Scale'].default_value = (3.268,)*3
        ramp(t,(0.,.059,.235,.76,1.),('84573C','AA774D','BA8955','C4A887','CFB698'))
    skin = bpy.data.materials.get('CHECK_Sandro.skin')
    if skin:
        tint(skin.node_tree,(1.25,1.60,1.90))
    mat = bpy.data.materials.get('CHECK_Sandro.hair')
    if mat:
        n = next(n for n in mat.node_tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED')
        n.inputs['Melanin'].links[0].from_node.inputs[0].default_value = .80
        n.inputs['Melanin Redness'].default_value = .38


def apply():
    floor()
    air(bpy.context.scene)
    beds()
    board()
    sandro()
