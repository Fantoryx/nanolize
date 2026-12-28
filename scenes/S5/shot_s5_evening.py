"""Supper continuity. Values shared with the other evening shots."""
import bpy
from math import radians, degrees, asin
import base as B
from region_fruit_tools import rgb


def multiply(mat, factors):
    nt = mat.node_tree
    pin = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color']
    if not pin.is_linked:
        v = pin.default_value
        pin.default_value = (*(x * y for x, y in zip(v, factors)), v[3])
        return
    node = nt.nodes.new('ShaderNodeMixRGB')
    node.name = 'S5_Supper'
    node.location = pin.node.location.x-220, pin.node.location.y-650
    node.blend_type = 'MULTIPLY'
    node.inputs[0].default_value = 1.
    nt.links.new(pin.links[0].from_socket, node.inputs[1])
    node.inputs[2].default_value = (*factors, 1.)
    nt.links.new(node.outputs[0], pin)


def clouds(sc):
    if not sc.world or sc.world.name != 'LOOK_Gulf':
        return
    nt = sc.world.node_tree
    n = nt.nodes
    n['LOOK_Open_violet'].inputs[1].default_value = (.045,.040,.085)
    n['LOOK_Stretch'].inputs[1].default_value = (1.47,.40,.92)
    n['LOOK_Cirrus'].inputs['Detail'].default_value = 2.
    n['LOOK_Cirrus'].inputs['Roughness'].default_value = .45
    n['LOOK_Fibres'].inputs['From Min'].default_value = .46
    n['LOOK_Fibres'].inputs['From Max'].default_value = .80
    ice = n['LOOK_Lit_ice']
    ice.inputs[2].default_value = (1.25,.86,.52,1.)
    # Keep the aureole in the sky and its reflections.
    rays = n['LOOK_Direct_view'].outputs
    def math(op, tag, xy, x, y):
        a = n.new('ShaderNodeMath')
        a.operation = op
        a.name = a.label = 'S5_' + tag
        a.location = xy
        nt.links.new(x,a.inputs[0])
        nt.links.new(y,a.inputs[1])
        return a.outputs[0]
    mask = math('MAXIMUM','Direct',(75,-780),rays['Is Camera Ray'],rays['Is Glossy Ray'])
    falloff = n.new('ShaderNodeMath')
    falloff.name = falloff.label = 'S5_West falloff'
    falloff.operation = 'POWER'
    falloff.location = (-155,-945)
    nt.links.new(n['LOOK_Gold_air'].outputs[0],falloff.inputs[0])
    falloff.inputs[1].default_value = 3.
    bands = math('ADD','Lit bands',(75,-945),falloff.outputs[0],n['LOOK_Long_cloud'].outputs[0])
    gold = math('MULTIPLY','Low sun',(275,-780),bands,mask)
    haze = n.new('ShaderNodeMixRGB')
    haze.name = haze.label = 'S5_Western glow'
    haze.location = 810,655
    haze.blend_type = 'ADD'
    haze.use_clamp = False
    nt.links.new(gold,haze.inputs[0])
    nt.links.new(ice.outputs[0],haze.inputs[1])
    haze.inputs[2].default_value = (2.8,1.4,.25,1.)
    nt.links.new(haze.outputs[0],n['LOOK_Sky'].inputs[0])
    sc.node_tree.nodes['LOOK_Horizon'].inputs[2].default_value = (.86,.58,.50,1.)

    # Read the actual optical axis, including both shutter handles. The
    # camera is an unparented, baked transform. Evaluate it in isolation
    # to avoid re-evaluating eight skinned figures at each sample.
    air = sc.node_tree.nodes['LOOK_Sea_air'].inputs[1]
    probe = bpy.data.scenes.new('S5_Sightline')
    try:
        probe.collection.objects.link(sc.camera)
        probe.camera = sc.camera
        for f in range(sc.frame_start-1,sc.frame_end+2):
            probe.frame_set(f)
            axis = probe.camera.evaluated_get(probe.view_layers[0].depsgraph).matrix_world
            tilt = degrees(asin(-axis[2][2]))
            air.default_value = .35 - .23 * min(1.,max(0.,tilt)/16.5)
            air.keyframe_insert('default_value',frame=f)
    finally:
        bpy.data.scenes.remove(probe)
    B.linear(sc.node_tree)


def terrace():
    for obj in bpy.data.objects:
        if obj.name.startswith('MOTION_Bay gull'):
            obj.hide_render = True
    for name in ('ROOF_limewash', 'ROOF_limestone coping'):
        m = bpy.data.materials.get(name)
        if not m:
            continue
        multiply(m, (1.25,1.02,.90))
        if name == 'ROOF_limewash':
            streak = next(n for n in m.node_tree.nodes if n.type == 'MAP_RANGE'
                          and abs(n.inputs[1].default_value-.058)<1e-5
                          and abs(n.inputs[2].default_value-.85)<1e-5)
            streak.inputs['To Max'].default_value = .35
    # Each pair inherits its wind and delta tilt. Rotate at the soil line.
    for i in range(6):
        for part in ('stem','crown'):
            obj = bpy.data.objects.get('GARDEN_sapling_%02d_%s'%(i,part))
            if not obj:
                continue
            for j,(x,y,a,s) in enumerate(((.07,.03,100,.90),(-.05,.06,-125,.80),
                                          (.02,-.07,170,.72))):
                shoot = obj.copy()
                shoot.name = obj.name + '_lateral_%d'%(j+1)
                obj.users_collection[0].objects.link(shoot)
                shoot.location.x += x
                shoot.location.y += y
                shoot.rotation_euler.z += radians(a)
                shoot.scale *= s


def sandro():
    mats = bpy.data.materials
    if 'CHECK_Sandro' not in bpy.data.objects:
        return
    bpy.data.objects['CHECK_Septum'].hide_render = True
    multiply(mats['CHECK_Sandro.skin'],(1.25,1.60,1.90))
    hair = next(n for n in mats['CHECK_Sandro.hair'].node_tree.nodes
                if n.type == 'BSDF_HAIR_PRINCIPLED')
    hair.inputs['Melanin'].links[0].from_node.inputs[0].default_value = .80
    hair.inputs['Melanin Redness'].default_value = .38
    shirt = mats['CHECK_Gingham'].node_tree.nodes
    next(n for n in shirt if n.type=='MAPPING' and n.name.endswith('mapping')).inputs['Scale'].default_value = (3.268,)*3
    ramp = next(n.color_ramp for n in shirt if n.type=='VALTORGB'
                and len(n.color_ramp.elements)==5 and abs(n.color_ramp.elements[1].position-.059)<.001)
    for stop,c in zip(ramp.elements,('84573C','AA774D','BA8955','C4A887','CFB698')):
        stop.color = rgb(c)


def apply(sc):
    clouds(sc)
    terrace()
    sandro()
