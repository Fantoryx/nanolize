"""The pear tree on the roof | light and negative for one continuous move.

One surveyed sun. The photographed sky supplies the cooler hemisphere, with
its direct source taken out before sampling. A few broad returns on the roof
carry the open sky and sunlit lime into the shade. All cues use the film clock.
"""
from math import radians, sin, cos, tan, log2
import random
import bpy
from mathutils import Vector
import assets
import base as B
import filmlook


# Heading and height of brightest pixel measured on the EXRs, first angle
# counterclockwise from +X in Blender's equirectangular convention.
# Name, heading, height, gain (linear RGB), radiance ceiling per channel.
SKIES = {
    'A': ('kloofendal_43d_clear_puresky', -36.1, 43.0, (.747, .934, 1.136), 4.8),
    'B': ('kloofendal_overcast_puresky', -29.4, 23.1, (.332, .427, .554), 4.5),
    'C': ('qwantani_noon_puresky', -36.1, 49.8, (2.61, 2.69, 2.45), 4.8),
    'D': ('qwantani_sunset_puresky', -35.9, 6.1, (.25, .21, .261), 1.38),
}
SUN = {
    # energy, colour, angular diameter
    'A': (6.95, (1., .845, .646), .80),
    'C': (9.58, (1., .939, .814), .55),
    'D': (13.25, (1., .598, .237), 1.05),
}
# Air colour at the horizon, percentage of veil at maximum distance.
AIR = {
    'A': ((.94, 1.06, 1.15), .45),
    'B': ((.24, .335, .43), .57),
    'C': ((.80, 1.03, 1.23), .53),
    'D': ((.438, .284, .271), .35),
}
PRINT_EV = -.245


def _cue(owner, prop, dull, clear):
    """Keys on sockets or light data, with the small breaks in the clouds.
    The only state built on two sets of light is the B to C transition.
    """
    def val(t):
        if isinstance(dull, (int, float)):
            return dull + t * (clear-dull)
        return tuple(a + t*(b-a) for a,b in zip(dull,clear))
    if B.STATE == 'C':
        for g in range(B.CLEARING[0][0]-1, B.CLEARING[-1][0]+2):
            setattr(owner, prop, val(B.clearing(g)))
            owner.keyframe_insert(data_path=prop, frame=B.lf(g))
    else:
        setattr(owner, prop, dull if B.STATE == 'B' else clear)


def _source(collection, name, kind, color, power):
    d = bpy.data.lights.new('LOOK_' + name, kind)
    o = bpy.data.objects.new(d.name, d)
    collection.objects.link(o)
    d.color = color
    d.energy = power
    return o


def _sun(collection):
    placeholder = bpy.data.objects.get('BASE_LAMP_Sun')
    if placeholder:
        bpy.data.objects.remove(placeholder, do_unlink=True)
    if B.STATE == 'B':
        return
    az, el = B.SUN[B.STATE]
    energy, color, angle = SUN[B.STATE]
    o = _source(collection, 'Sun', 'SUN', color, energy)
    o.data.angle = radians(angle)
    o.rotation_euler = (radians(90-el), 0, radians(180-az))
    _cue(o.data, 'energy', 0., energy)
    B.linear(o.data)


def _bounce(coll, name, origin, target, width, height, color, power, dull=0):
    o = _source(coll, name, 'AREA', color, power)
    o.location = origin
    o.rotation_euler = (Vector(target) - Vector(origin)).to_track_quat('-Z', 'Y').to_euler()
    d = o.data
    d.shape = 'RECTANGLE'
    d.size, d.size_y = width, height
    d.cycles.max_bounces = 1
    _cue(d, 'energy', dull, power)
    B.linear(d)
    return o


def _glint(c, name, origin, toward, w, h, tint, watts, dull=0):
    # Narrow reflections of the bright panes on the opposite terrace.
    # Their diffuse contribution is part of the much larger wall bounce.
    light = _bounce(c, name, origin, toward, w, h, tint, watts, dull)
    light.visible_diffuse = light.visible_volume_scatter = False
    light.data.cycles.max_bounces = 0


def _returns(c):
    # Fixed in the set, including when off camera. Long sources for reflections
    # in the rounded glass and can, shorter ones for the white of the eye.
    if B.STATE == 'A':
        _bounce(c, 'Lime', (-2.9, -.6, 2.65), (.7, 1.15, 1.1),
                3.3, 2.7, (.72, .90, 1.), 62)
        _bounce(c, 'Windward', (-2.8, 4.8, 2.2), (.22, .43, 1.3),
                2.24, 2.36, (.954, .914, .837), 26)
        _bounce(c, 'Laundry', (5.8, .15, 2.1), (.5, .75, .7),
                .95, 3., (.72, .895, 1.), 23)
        # The facing glazed door draws a broken line along the water jets.
        _glint(c, 'Glazing', (4.8, -1.44, 2.58), (.335, .525, .74),
               1.04, 2.36, (1., .878, .716), 148)
        _glint(c, 'Window', (-2.25, -1.7, 3.08), (.8, 1.35, 1.2),
               .63, .81, (.9, .954, 1.), 105)
    if B.STATE in ('B', 'C'):
        _bounce(c, 'Apron', (-2.64, -2.1, .94), (-2., -4., 1.16),
                2.18, .95, (.88, .966, 1.), 0., dull=21)
        _bounce(c, 'Back_cloud', (.8, -6.85, 4.), (-2., -4., 1.16),
                3.6, 2.1, (1., .953, .893), 0., dull=201)
        _bounce(c, 'North_cloud', (1.6, -.45, 3.4), (-2.1, -3.75, 1.),
                4.8, 3., (.84, .934, 1.), 15, dull=37)
        _glint(c, 'Window', (-.17, -.93, 2.4), (-2., -3.9, 1.13),
               .82, 1.2, (.83, .938, 1.), 60, dull=23)
        _glint(c, 'West_window', (-4.21, -1.61, 1.97), (-1.5, -4., 1.14),
               .63, .96, (.901, .946, 1.), 0., dull=52)
        if B.STATE == 'C':
            _bounce(c, 'Lime', (4.45, -3.4, 1.75), (-.6, -1.5, 1.3),
                    4.1, 2.3, (1., .84, .671), 48)
            _bounce(c, 'East_lime', (.05, -1.32, 1.93), (-2.22, -2.3, 1.56),
                    2.35, 1.45, (.956, .981, 1.), 27)
    if B.STATE == 'D':
        _bounce(c, 'Lime', (-2.0, 1.89, 2.36), (-4.7, -2.36, 1.4),
                4.5, 2.84, (.842, .958, 1.), 46)
        _bounce(c, 'West_lime', (-5.9, 1.15, 2.97), (-3.5, -2.1, 1.4),
                2.8, 1.22, (1., .878, .714), 29)
        _bounce(c, 'Clay', (-6.81, .31, 1.18), (-5.13, -2.52, 1.23),
                2.9, 1.14, (1., .635, .51), 6.8)
        _bounce(c, 'Bay', (-3.26, -5.7, 4.14), (-2.63, -1.7, 1.1),
                5., 1.42, (.65, .815, 1.), 67)
        _glint(c, 'Balcony', (-7.45, -4.68, 3.36), (-4.35, -2.34, 1.35),
               1.07, 1.65, (1., .834, .65), 180)
        _glint(c, 'Window', (-2.4, 1.58, 3.), (-5., -2.5, 1.39),
               .57, .78, (.807, .917, 1.), 82)
        _glint(c, 'Casement', (-5.7, .68, 2.72), (-3., -2.52, 1.25),
               .45, .39, (1., .86, .638), 54)
        # Low blue return reaches eyes under the brow as people look down
        # at the board. The glazed jug adds the smaller reflection.
        _bounce(c, 'Enamel', (-2.71, -.51, .95), (-3.8, -2.4, 1.38),
                1.25, .39, (.595, .849, 1.), 10.6)
        _glint(c, 'Jug', (-2.67, -.58, .91), (-3.7, -2.55, 1.4),
               .42, .175, (.83, .944, 1.), 16.)


def _west(t, node, v, sky):
    """High ice trails over the bay, catching the last sun.

    Intersect the view direction with a horizontal cloud layer. Flattening
    the noise only across the wind makes the strands fan out in perspective.
    Work in world directions, so sky, shadow, and reflection have no cuts.
    """
    def fn(typ, op, name, x, y, *values, output=0):
        a = node(typ, name, x, y)
        a.operation = op
        for i, b in enumerate(values):
            if b is None:
                continue
            if isinstance(b, (tuple, float, int)):
                a.inputs[i].default_value = b
            else:
                t.links.new(b,a.inputs[i])
        return a.outputs[output]
    def math(*args):
        return fn('Math', *args)
    def vec(*args):
        return fn('VectorMath', *args)
    def remap(name,x,y,arg,lo,hi,stop=1.):
        a = node('MapRange',name,x,y)
        a.interpolation_type = 'SMOOTHSTEP'
        t.links.new(arg,a.inputs[0])
        a.inputs[1].default_value = lo
        a.inputs[2].default_value = hi
        a.inputs[4].default_value = stop
        return a.outputs[0]
    def add(name,x,y,base,factor,col):
        a = node('MixRGB',name,x,y)
        a.blend_type = 'ADD'
        a.use_clamp = False
        t.links.new(factor,a.inputs[0])
        t.links.new(base,a.inputs[1])
        a.inputs[2].default_value = (*col,1)
        return a.outputs[0]
    az, el = map(radians,B.SUN['D'])
    sun = (sin(az)*cos(el),cos(az)*cos(el),sin(el))
    align = fn('VectorMath','DOT_PRODUCT','Facing_west',-1390,-850,v,sun,output='Value')
    west = math('MAXIMUM','Western_half',-1170,-850,align,0.)
    gold = math('POWER','Gold_air',-980,-810,west,3.)
    sunward = math('POWER','Near_sun',-980,-1000,west,18.)
    core = math('POWER','Aureole',-980,-1180,west,165.)
    xyz = node('SeparateXYZ','Cloud_height',-2140,-370)
    t.links.new(v,xyz.inputs[0])
    z = xyz.outputs[2]
    vis = remap('Above_haze',-550,-680,z,.035,.19)
    dist = math('MAXIMUM','Skimming_ray',-1950,-420,z,.03)
    elev = math('ADD','Curvature',-1760,-420,dist,.072)
    p = vec('DIVIDE','High_layer',-1570,-130,v,elev)
    rot = node('VectorRotate','Cloud_wind',-1390,-130)
    rot.rotation_type = 'Z_AXIS'
    rot.inputs['Angle'].default_value = radians(-30)
    t.links.new(p,rot.inputs['Vector'])
    warped = vec('MULTIPLY','Stretch',-1190,-130,rot.outputs[0],(2.94,.568,.92))
    shifted = vec('ADD','Breaks',-985,-130,warped,(1.47,.53,9.73))
    noise = node('TexNoise','Cirrus',-760,-130)
    t.links.new(shifted,noise.inputs[0])
    for k,n in [('Scale',1.),('Detail',5.),('Roughness',.55),('Distortion',.185)]:
        noise.inputs[k].default_value = n
    cloud = remap('Fibres',-555,-135,noise.outputs[0],.524,.728)
    fleck = math('MULTIPLY','Long_cloud',-350,-200,cloud,vis)
    blue = vec('ADD','Open_violet',-265,525,sky,(.058,.054,.151))
    rim = add('Airglow',-60,525,blue,gold,(.67,.304,.104))
    rim = add('Amber',150,525,rim,sunward,(3.46,1.61,.414))
    rim = add('Peach',360,525,rim,core,(7.4,4.85,2.65))
    return add('Lit_ice',570,525,rim,fleck,(1.78,1.058,.494))


def _sky(scene):
    w = bpy.data.worlds.new('LOOK_Gulf')
    scene.world = w
    w.use_nodes = True
    t = w.node_tree
    t.nodes.clear()
    def node(kind, name, x, y):
        n = t.nodes.new('ShaderNode' + kind)
        n.name = n.label = 'LOOK_' + name
        n.location = x, y
        return n
    link = t.links.new
    v = node('TexCoord', 'Sky_direction', -1460, 310).outputs['Generated']
    def sky_layer(state, y):
        name, heading, height, tint, ceiling = SKIES[state]
        az, el = B.SUN[state] or (138., height)
        mp = node('Mapping', state + '_bearing', -1210, y)
        mp.inputs['Rotation'].default_value[2] = radians(heading - (90.-az))
        # Zenith compression preserves a level sea while registering solar altitude.
        mp.inputs['Scale'].default_value[2] = tan(radians(height))/tan(radians(el))
        link(v, mp.inputs[0])
        env = node('TexEnvironment', state + '_clouds', -1010, y)
        env.image = assets.image(assets.path(name),'Linear Rec.709')
        env.interpolation = 'Linear'
        link(mp.outputs[0], env.inputs[0])
        mul = node('VectorMath', state + '_balance', -705, y)
        mul.operation = 'MULTIPLY'
        link(env.outputs['Color'], mul.inputs[0])
        mul.inputs[1].default_value = tint
        # The disc in an EXR can be ~120000x the ambient. Clip even for
        # glossy rays. All direct and reflected suns come from the one lamp.
        lim = node('VectorMath', state + '_remove_disc', -495, y)
        lim.operation = 'MINIMUM'
        lim.inputs[1].default_value = (ceiling,)*3
        link(mul.outputs[0], lim.inputs[0])
        return lim.outputs[0]
    sky = sky_layer(B.STATE, 380)
    if B.STATE == 'A':
        # Warm bank of haze below the high SE sun over the gulf.
        az = radians(B.SUN['A'][0])
        bank = node('VectorMath','Sea_glow',-955, -130)
        bank.operation = 'DOT_PRODUCT'
        bank.inputs[1].default_value = (.956*sin(az), .956*cos(az), .293)
        link(v,bank.inputs[0])
        pos = node('Math','Southeast',-742,-130)
        pos.operation = 'MAXIMUM'
        pos.inputs[1].default_value = 0.
        link(bank.outputs['Value'],pos.inputs[0])
        spread = node('Math','Warm_horizon',-543,-130)
        spread.operation = 'POWER'
        spread.inputs[1].default_value = 4.67
        link(pos.outputs[0],spread.inputs[0])
        wash = node('MixRGB','Morning',-252,370)
        wash.blend_type = 'ADD'
        link(spread.outputs[0],wash.inputs[0])
        link(sky,wash.inputs[1])
        wash.inputs[2].default_value = (.92,.65,.32,1.)
        sky = wash.outputs[0]
    if B.STATE == 'C':
        mix = node('MixRGB','Break_in_cloud',-260, 365)
        link(sky_layer('B', -70), mix.inputs[1])
        link(sky, mix.inputs[2])
        _cue(mix.inputs[0], 'default_value', 0., 1.)
        sky = mix.outputs[0]
    if B.STATE == 'D':
        sky = _west(t, node, v, sky)
    lp = node('LightPath','Direct_view',-255, -230)
    gain = node('Math','Sky_print',600, -60)
    gain.operation = 'MULTIPLY_ADD'
    link(lp.outputs['Is Camera Ray'], gain.inputs[0])
    _cue(gain.inputs[1], 'default_value', .12, {'A':.873,'B':.12,'C':1.18,'D':.025}[B.STATE])
    gain.inputs[2].default_value = 1.
    bg = node('Background', 'Sky', 810, 330)
    link(sky,bg.inputs[0])
    link(gain.outputs[0],bg.inputs[1])
    out = node('OutputWorld','World', 1030,330)
    link(bg.outputs[0], out.inputs['Surface'])
    w.cycles.sampling_method = 'MANUAL'
    w.cycles.sample_map_resolution = 512
    w['asset_hdri'] = SKIES[B.STATE][0]
    B.linear(t)


def _practicals(scene):
    """Bind future lamps at build time. Match a bulb and its luminous
    material by the part of their name apart from LAMP / EMIT. Each has
    its own stable seed, so inserting a fitting never re-rolls the street.
    """
    def fitting(key, kind):
        pkg, label = key
        rng = random.Random('Procida21/' + pkg + '/' + label)
        label = label.lower()
        # Kelvin, ageing of the cover, relative output.
        if 'tv' in label or 'screen' in label:
            temp, tint, power = 10600, (.80, .95, 1.), .47
        elif any(x in label for x in ('fluor', 'tube', 'work')):
            temp, tint, power = 4660, (.88, 1., .88), .92
        elif 'candle' in label or 'oil' in label:
            temp, tint, power = 1990, (1., .97, .9), .53
        elif 'led' in label or 'cool' in label:
            temp, tint, power = 6230, (.97, .924, 1.), .83
        else:
            temp = {'AREA':3880, 'SPOT':3190, 'POINT':2770}.get(kind, 3000)
            tint, power = (1., 1., 1.), 1.
        site = {'TOWN':.49, 'ROOF':.75, 'SUPPER':.53, 'LIFE':.66}.get(pkg, .71)
        return temp + rng.uniform(-300, 300), tint, site*power*rng.uniform(.67, 1.33)

    def front(t, socket, kind, name, operation, fac):
        # Leave the builder's texture or flicker connected through the trim.
        a = t.nodes.new(kind)
        a.name = a.label = 'LOOK_' + name
        a.operation = operation
        a.location = socket.node.location + Vector((-210., -240.))
        a.inputs[1].default_value = fac
        t.links.new(socket.links[0].from_socket, a.inputs[0])
        t.links.new(a.outputs[0], socket)

    paired = {}
    seen = set()
    for o in scene.objects:
        if o.type != 'LIGHT' or '_LAMP_' not in o.name or o.data in seen:
            continue
        d = o.data
        seen.add(d)
        if d.type == 'SUN':
            d.energy = 0
            continue
        key = tuple(o.name.split('_LAMP_', 1))
        k, tint, gain = fitting(key, d.type)
        d.use_temperature = True
        d.temperature = k
        d.color = tint
        paired[key] = (k, tint, gain)
        # Trim exposure instead of overwriting a keyed energy.
        d.exposure += log2(gain)
        if d.energy * gain < 4 or key[0] == 'TOWN':
            d.cycles.max_bounces = 1

    for m in bpy.data.materials:
        if '_EMIT_' not in m.name or not m.use_nodes:
            continue
        key = tuple(m.name.split('_EMIT_', 1))
        k, tint, gain = paired.get(key) or fitting(key, 'POINT')
        if key in paired or key[0] == 'TOWN':
            m.cycles.emission_sampling = 'NONE'
        # Display tint of the luminous front, normalised to the hottest channel.
        rgb = B.at([(1600,1.,.154,.006), (2100,1.,.247,.025),
                    (2770,1.,.392,.109), (4000,1.,.62,.38),
                    (5000,1.,.78,.62), (6500,1.,1.,1.),
                    (8000,.72,.79,1.), (12000,.55,.64,1.)], k)
        colour = tuple(a*b for a,b in zip(rgb, tint))
        t = m.node_tree
        for n in list(t.nodes):
            if n.type not in {'EMISSION', 'BSDF_PRINCIPLED'}:
                continue
            value = n.inputs['Strength' if n.type == 'EMISSION' else 'Emission Strength']
            col = n.inputs['Color' if n.type == 'EMISSION' else 'Emission Color']
            if value.is_linked:
                front(t, value, 'ShaderNodeMath', 'Power', 'MULTIPLY', gain)
                front(t, value, 'ShaderNodeMath', 'Ceiling', 'MINIMUM', 11.)
            else:
                value.default_value = min(11., gain*value.default_value)
            if col.is_linked:
                front(t, col, 'ShaderNodeVectorMath', 'Filter', 'MULTIPLY', colour)
            else:
                old = col.default_value[:3]
                if min(old) >= .88*max(old):
                    col.default_value = (*[max(old)*a for a in colour], 1.)


def _air(s):
    """An integrated coverage pass for distance, including defocus and blur."""
    s.view_layers[0].use_pass_mist = True
    mist = s.world.mist_settings
    mist.start, mist.depth = 7.3, 136.
    # Evaluate the square root per ray in Cycles. After resolve it would
    # amplify stray sky samples in fine hair, eyelashes and out-of-focus leaves.
    mist.falloff = 'INVERSE_QUADRATIC'
    s.use_nodes = True
    t = s.node_tree
    rl = next(n for n in t.nodes if n.type == 'R_LAYERS')
    out = next(n for n in t.nodes if n.type == 'COMPOSITE')
    out.location = (470, 130)
    gain = t.nodes.new('CompositorNodeMath')
    gain.name = gain.label = 'LOOK_Sea_air'
    gain.operation = 'MULTIPLY'
    gain.location = (-55, -215)
    _cue(gain.inputs[1], 'default_value', AIR['B'][1], AIR[B.STATE][1])
    slope = t.nodes.new('CompositorNodeMath')
    slope.operation = 'POWER'
    slope.name = slope.label = 'LOOK_Extinction'
    slope.location = (-267, -375)
    slope.inputs[1].default_value = 1. if B.STATE == 'A' else 1.31
    t.links.new(rl.outputs['Mist'],slope.inputs[0])
    t.links.new(slope.outputs[0],gain.inputs[0])
    mx = t.nodes.new('CompositorNodeMixRGB')
    mx.name = mx.label = 'LOOK_Horizon'
    mx.location = (200, 130)
    _cue(mx.inputs[2], 'default_value', (*AIR['B'][0],1.), (*AIR[B.STATE][0],1.))
    t.links.new(gain.outputs[0], mx.inputs[0])
    t.links.new(rl.outputs['Image'], mx.inputs[1])
    t.links.new(mx.outputs[0],out.inputs[0])
    B.linear(t)


def _finish(s):
    s.view_settings.view_transform = 'AgX'
    s.view_settings.exposure = PRINT_EV
    s.render.compositor_device = 'CPU'
    _air(s)
    filmlook.grade(s, saturation=.952, look='AgX - Medium High Contrast')
    filmlook.lens(s, grain=.026, grain_size=1.45, chroma=.27, halation=.16,
                  chromatic=.003, distortion=-.0036, vignette=.197)
    s.node_tree.nodes['FILM_lens_halation'].inputs['Tint'].default_value = (1., .54, .30, 1.)
    # Grain advances continuously even where local frame numbers restart.
    frame = s.node_tree.nodes['FILM_lens_frame_no']
    frame.operation = 'MULTIPLY_ADD'
    frame.inputs[2].default_value = B.START - 1
    filmlook.motion_blur(s, shutter=.5)


def apply():
    s = bpy.context.scene
    # Respect the scheduled sample count, time limit and the film gate.
    samples = s.cycles.samples
    filmlook.quality(s, 'medium', threshold=.025)
    c = s.cycles
    c.samples = samples
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 7, 2, 4
    c.transmission_bounces = 6
    c.sample_clamp_indirect, c.sample_clamp_direct = 5., 38.
    c.blur_glossy = .7
    coll = B.collection('LOOK')
    _sun(coll)
    _sky(s)
    _returns(coll)
    _practicals(s)
    _finish(s)
