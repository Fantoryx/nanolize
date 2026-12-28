"""Late light across court 04. Constant in world space for the entire point."""
import math
import random

import bpy
from mathutils import Vector

import base as B
import filmlook

SUN = 12.1
SKY = 0.267
AIR = 0.01095
EXPOSURE = 0.055
CONTRAST = 'AgX - High Contrast'
# Radiometric trims upstream of the lens. Eye and fan timing belong to their builders.
TRIM = {'RED': .78, 'CORE': .96, 'TEAL': 1.08, 'LIFE': 1., 'HALL': .325}


def _light(label, kind, p, direction, watts, tint):
    name = 'LOOK_' + label
    data = bpy.data.lights.new(name, kind)
    data.energy = watts
    data.color = tint
    obj = bpy.data.objects.new(name, data)
    B.collection('LOOK').objects.link(obj)
    obj.location = p
    obj.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
    return obj


def _broken_return(data):
    """The dark breaks in a sky reflection come from the deep reveals and
    beams of the hall. Shaped at the emitter, so they move over curved glass."""
    data.use_nodes = True
    nt = data.node_tree
    coords = nt.nodes.new('ShaderNodeTexCoord')
    coords.location = (-850, 0)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    sep.location = (-650, 0)
    nt.links.new(coords.outputs['UV'], sep.inputs[0])
    def falloff(axis, points):
        n = nt.nodes.new('ShaderNodeValToRGB')
        n.location = (-465, 150 - axis*305)
        nt.links.new(sep.outputs[axis], n.inputs[0])
        ramp = n.color_ramp
        ramp.interpolation = 'EASE'
        ramp.elements.remove(ramp.elements[1])
        for i, (x, v) in enumerate(points):
            e = ramp.elements.new(x) if i else ramp.elements[0]
            e.position = x
            e.color = (v, v, v, 1.)
        return n.outputs[0]
    horizontal = falloff(0, ((0, .05), (.17, .69), (.23, .77), (.265, .14),
                              (.32, 1.49), (.54, 1.35), (.571, .17), (.607, 1.58),
                              (.73, 1.78), (.81, .49), (.85, .89), (1., .04)))
    vertical = falloff(1, ((0, .03), (.16, .74), (.57, 1.42), (.84, 1.25), (1., .05)))
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = 'MULTIPLY'
    n.location = (-155, 20)
    nt.links.new(horizontal, n.inputs[0])
    nt.links.new(vertical, n.inputs[1])
    nt.links.new(n.outputs[0], nt.nodes['Emission'].inputs['Strength'])


def _bounce(name, p, toward, width, height, watts, tint, spread=150):
    lamp = _light(name, 'AREA', p, Vector(toward) - Vector(p), watts, tint)
    lamp.data.shape = 'RECTANGLE'
    lamp.data.size, lamp.data.size_y = width, height
    lamp.data.spread = math.radians(spread)
    lamp.data.cycles.max_bounces = 1
    lamp.visible_volume_scatter = False
    if name in ('North_return', 'High_return', 'Stair_return'):
        _broken_return(lamp.data)
    return lamp


def _daylight(sc):
    for o in list(sc.objects):
        if o.type == 'LIGHT' and (o.name in ('BASE_Sun', 'BASE_Bounce') or o.name.startswith('LOOK_')):
            data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if data.users == 0:
                bpy.data.lights.remove(data)
    v = Vector(B.SUN_TO).normalized()
    sun = _light('Sun', 'SUN', v * 20, -v, SUN, (1., .749, .464))
    sun.data.angle = math.radians(B.SUN_ANGLE)

    # The sky texture carries the bright circumsolar region, never a second sun.
    sky = bpy.data.worlds.get('LOOK_Sky') or bpy.data.worlds.new('LOOK_Sky')
    old_world = sc.world
    sc.world = sky
    if old_world and old_world.name == 'BASE_Sky' and old_world.users == 0:
        bpy.data.worlds.remove(old_world)
    sky.use_nodes = True
    nt = sky.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.location = (-204, 0)
    bg.inputs['Strength'].default_value = SKY
    dome = nt.nodes.new('ShaderNodeTexSky')
    dome.location = (-640, 0)
    dome.sky_type = 'NISHITA'
    dome.sun_disc = False
    dome.sun_elevation = math.asin(v.z)
    dome.sun_rotation = math.atan2(v.x, v.y)
    dome.dust_density = 1.6
    # Extended aureole of the sun through dusty glass. Analytic falloff in
    # solid angle leaves the actual solar disc and hard shadows intact.
    f = 1. - math.cos(math.radians(4.1))
    peak = 6.0 / (math.pi * f * SKY)
    coord = nt.nodes.new('ShaderNodeTexCoord')
    coord.location = (-1250, -420)
    dot = nt.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    dot.location = (-1030, -420)
    dot.inputs[1].default_value = v
    nt.links.new(coord.outputs['Generated'], dot.inputs[0])
    ramp = nt.nodes.new('ShaderNodeMapRange')
    ramp.location = (-807, -420)
    ramp.interpolation_type = 'SMOOTHSTEP'
    ramp.inputs[1].default_value = 1. - f
    nt.links.new(dot.outputs['Value'], ramp.inputs[0])
    aureole = nt.nodes.new('ShaderNodeMixRGB')
    aureole.location = (-405, -420)
    aureole.blend_type = 'ADD'
    aureole.inputs[2].default_value = (peak, peak * .82, peak * .585, 1.)
    nt.links.new(ramp.outputs[0], aureole.inputs[0])
    nt.links.new(dome.outputs['Color'], aureole.inputs[1])
    nt.links.new(aureole.outputs[0], bg.inputs['Color'])

    nt.links.new(bg.outputs[0], out.inputs[0])
    sky.cycles.sampling_method = 'AUTOMATIC'

    # Sample skylight at its one entrance. Portal has no radiance of its own.
    x0, x1, y0, y1 = B.SKYLIGHT
    port = _light('Portal', 'AREA', ((x0+x1)*.5, (y0+y1)*.5, B.ROOF_Z+.15),
                  (0, 0, -1), 0., (1., 1., 1.))
    port.data.shape = 'RECTANGLE'
    port.data.size, port.data.size_y = x1-x0, y1-y0
    port.data.cycles.is_portal = True

    # Two broad returns from the unseen side. Keep a dark seam between them
    # so the convex enamel sees more than an undifferentiated bright tent.
    _bounce('North_return', (-6.56, -4.07, 4.61), (-.14, .8, 1.54),
            4.8, 1.74, 304, (.442, .768, 1.), 99)
    _bounce('High_return', (5.98, -5.41, 3.98), (-2., 1.3, 1.1),
            5.9, 2.07, 149, (1., .893, .812), 111)
    # Soft light from the brightest group of frosted panes.
    _bounce('Opal_return', (6.76, 7.94, 11.03), (-1.35, -.85, 2.45),
            2.95, 2.94, 246, (1., .868, .702), 83)
    # Smaller, more silver reflection from the pale eastern gallery.
    _bounce('East_return', (8.44, 5.81, 6.44), (2.2, -.13, 1.72),
            2.41, 1.22, 97, (.732, .926, 1.), 76)
    # Thin strip of light reflected by the pale steps and their upper rail at the far side.
    _bounce('Stair_return', (-4.8, 5.84, 7.2), (-.7, .25, 2.2),
            3.6, 1.22, 283, (.589, .844, 1.), 91)
    _bounce('Gallery_return', (-9.6, 6.8, 5.5), (-1.4, 10.8, 2.25),
            3.35, 5.2, 278, (.368, .709, .942), 115)
    # Rake the ribs opposite the sidelight, where the last blue sky catches the wall.
    _bounce('End_return', (-10.2, -4.8, 5.2), (-14.3, 1.64, 1.75),
            4.7, 6.65, 439, (.411, .775, 1.), 135)
    # Glancing return from the worn boards at the end of the service lane.
    _bounce('Board_return', (-5.45, 2.46, .385), (3.2, 1., 1.6),
            .60, .383, 4.15, (1., .791, .562), 36)


def _practical(name, kind):
    """Repeatable by fixture even if another department adds or removes one."""
    package = name.partition('_')[0]
    level = TRIM.get(package, .90)
    if package in ('RED', 'CORE', 'TEAL', 'LIFE'):
        # Optics, turbine and hot metal have calibrated colours and keyed drives.
        return level, None, (1., 1., 1.)
    rng = random.Random('Court04/' + name.replace('_LAMP_', '_EMIT_'))
    tube = any(k in name.lower() for k in ('tube', 'strip', 'fluor'))
    nominal = 4100 if tube else (3050 if kind == 'AREA' and package != 'HALL' else 2700)
    kelvin = nominal + rng.uniform(-300, 300)
    level *= rng.uniform(.68, 1.32)

    # Approximate linear RGB for warm lamps under the hall's white balance.
    # Add a little independent variation from the phosphor and old opal glass.
    def balanced(k):
        t = (k - 2700) / 1000.
        return (1., .39 + .165*t, .105 + .143*t + .022*t*t)
    r, g, b = balanced(kelvin)
    rgb = (r, g*rng.uniform(.935, 1.106), b*rng.uniform(.9, 1.12))
    relative = tuple(a/b for a, b in zip(rgb, balanced(nominal)))
    return level, rgb, relative


def _practicals(sc):
    for o in sc.objects:
        if o.type != 'LIGHT' or '_LAMP_' not in o.name:
            continue
        lamp = o.data
        level, rgb, _ = _practical(o.name, lamp.type)
        # Use an exposure trim where available to retain keyed wattage.
        if hasattr(lamp, 'exposure'):
            if 'LOOK_initial_EV' not in lamp:
                lamp['LOOK_initial_EV'] = lamp.exposure
            lamp.exposure = lamp['LOOK_initial_EV'] + math.log2(level)
        else:
            if 'LOOK_initial_W' not in lamp:
                lamp['LOOK_initial_W'] = lamp.energy
            lamp.energy = lamp['LOOK_initial_W'] * level
        if rgb:
            lamp.color = rgb
        if lamp.energy < 5:
            lamp.cycles.max_bounces = 1

    for m in bpy.data.materials:
        if '_EMIT_' not in m.name or not m.use_nodes:
            continue
        level, rgb, relative = _practical(m.name, 'MATERIAL')
        for n in list(m.node_tree.nodes):
            if n.type == 'BSDF_PRINCIPLED':
                color = n.inputs.get('Emission Color')
            elif n.type == 'EMISSION':
                color = n.inputs.get('Color')
            else:
                continue
            if color is None:
                continue
            # Trim the level and colour after a procedural lamp colour. Preserve
            # authored gradients, wiring, and all animation on the strength.
            if color.is_linked:
                mix = color.links[0].from_node
                if mix.label != 'LOOK_Trim':
                    src = color.links[0].from_socket
                    mix = m.node_tree.nodes.new('ShaderNodeMixRGB')
                    mix.location = (n.location.x - 215, n.location.y - 465)
                    mix.label = 'LOOK_Trim'
                    mix.blend_type = 'MULTIPLY'
                    mix.inputs[0].default_value = 1.
                    m.node_tree.links.new(src, mix.inputs[1])
                    m.node_tree.links.new(mix.outputs[0], color)
                mix.inputs[2].default_value = tuple(g*level for g in relative) + (1.,)
                continue
            if 'LOOK_source' not in n:
                n['LOOK_source'] = list(color.default_value)
            c = rgb or n['LOOK_source']
            color.default_value = tuple(c[i]*level for i in range(3)) + (1.,)


def _air(sc):
    # Same enclosure at every camera position. Single scattering, one uniform
    # slab, no marching noise from density textures or layer intersections.
    filmlook.haze(sc, density=AIR, layers=1, anisotropy=.272,
                  color=(.857, .966, 1.), bounces=0,
                  box=((-14.5, -6.4, -.25), (14.5, 11.6, B.ROOF_Z+.03)))
    # Check the underside before correcting inward-facing kit boxes. The sun
    # otherwise attenuates all the way to infinity outside the hall.
    for o in sc.objects:
        if (o.name.startswith('FILM_haze') and o.type == 'MESH'
                and o.data.polygons[0].normal.z > 0):
            o.data.flip_normals()


def _print_response(nt):
    """Keep sunlit red paint from going pink in the AgX highlight roll-off."""
    for old in list(nt.nodes):
        if old.name.startswith('LOOK_Print_') or old.name == 'LOOK_Toe':
            nt.nodes.remove(old)
    sat = nt.nodes['FILM_grade_sat']
    x, y = sat.location
    grade_out = nt.nodes['FILM_grade_out']
    grade_out.location = (x + 1140, y)
    for n in nt.nodes:
        if n.type == 'COMPOSITE':
            n.location.x = x + 1200

    def node(tag, dx, dy):
        n = nt.nodes.new('CompositorNode' + tag)
        n.name = 'LOOK_Print_' + tag
        n.location = (x + dx, y + dy)
        return n

    # Key by linear red excess. Neutrals and shadowed reds get little or
    # none of this extra density. Taper to zero well before orange.
    col = node('SeparateColor', 165, -260)
    nt.links.new(sat.outputs[0], col.inputs[0])
    diff = node('Math', 348, -260)
    diff.operation = 'SUBTRACT'
    diff.use_clamp = True
    nt.links.new(col.outputs[0], diff.inputs[0])
    nt.links.new(col.outputs[1], diff.inputs[1])
    density = node('HueCorrect', 524, 0)
    density.label = 'Sunlit enamel'
    for i, peak in ((1, .514), (2, .296)):
        curve = density.mapping.curves[i]
        curve.points[0].location[1] = peak
        curve.points.new(.051, .50)
        curve.points.new(.94, .50)
    density.mapping.update()
    nt.links.new(diff.outputs[0], density.inputs[0])
    nt.links.new(sat.outputs[0], density.inputs['Image'])

    # A little veiling light retains a coloured toe in deep shadow.
    level = node('MixRGB', 877, 0)
    level.name = level.label = 'LOOK_Toe'
    level.blend_type = 'ADD'
    level.inputs[0].default_value = 1.
    level.inputs[2].default_value = (.0115, .0167, .0201, 1.)
    nt.links.new(density.outputs[0], level.inputs[1])
    nt.links.new(level.outputs[0], grade_out.inputs[0])


def _finish(sc):
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.exposure = EXPOSURE
    filmlook.grade(sc, look=CONTRAST, saturation=.976)
    _print_response(sc.node_tree)
    filmlook.lens(sc, grain=.024, grain_size=1.18, chroma=.23, halation=.225,
                  softness=0., chromatic=.00095, distortion=0., vignette=.18)
    # Preserve the colours of small lamps on the bloom fringe.
    glare = sc.node_tree.nodes.get('FILM_lens_halation')
    if glare:
        glare.inputs['Tint'].default_value = (1., .68, .48, 1.)
        glare.inputs['Threshold'].default_value = 1.045


def apply():
    sc = bpy.context.scene
    _daylight(sc)
    _practicals(sc)
    c = sc.cycles
    sample_cap = c.samples
    try:
        filmlook.quality(sc, 'wide', threshold=.026)
    finally:
        c.samples = sample_cap
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 6, 2, 3
    c.transmission_bounces, c.transparent_max_bounces = 5, 14
    c.sample_clamp_direct, c.sample_clamp_indirect = 35., 4.5
    _air(sc)
    _finish(sc)
