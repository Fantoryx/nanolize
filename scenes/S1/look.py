"""One morning above the receding Nile. S1, metres and scene-linear RGB.

The light and both volumes stay in world space throughout the flight.
The action camera owns focus, exposure response, shutter and lens processing.
"""
import math
import random

import bpy
import base
import filmlook
import sky


SUN = 4.65
KEY = (1.0, .825, .635)
FILL = 2.68                     # multiple of the kit's clear-sky calibration
DUST = .000261                  # extinction per metre, 15 km to 2% contrast
MIST = .00184                   # in addition to DUST, about 1.86 km over water
STEP = 6.
CURVE = 1.                      # amount of the daylight colour curve
DIRECT_LIMIT = 36.              # hold detail around off-axis glints


def _day(scene):
    for name in ('BASE_LAMP_Morning', 'LOOK_Morning'):
        old = bpy.data.objects.get(name)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
        old = bpy.data.lights.get(name)
        if old and not old.users:
            bpy.data.lights.remove(old)

    world = scene.world
    if not world:
        world = bpy.data.worlds.new('LOOK_Lower sky')
        scene.world = world
    if world.name == 'LOOK_Lower sky' and world.node_tree:
        world.node_tree.animation_data_clear()
    world.name = 'LOOK_Lower sky'
    # The disc itself is always above the gate. Let only the lamp put it on water.
    info = sky.daylight(scene, base.SUN_EL, base.SUN_AZ, altitude_m=45, turbidity=2.25,
                        sky_scale=FILL, sun_disc=False)
    sun = info['sun']
    sun.name = sun.data.name = 'LOOK_Morning'
    sun.location = base.scaled(base.SUN_DIR, 380.)
    sun.data.angle = math.radians(base.SUN_DIAMETER)
    sun.data.energy = SUN
    sun.data.color = KEY
    _upper(world)
    world.cycles.sampling_method = 'MANUAL'
    world.cycles.sample_map_resolution = 512


def _wind(t, vector, rate):
    # The field moves south. Sample it north of the shading point.
    v = t.vmath('ADD', vector, (0., 0., 0.))
    sky._ramp(v.node.inputs[1], 'default_value', rate / base.FPS, index=1)
    return v


def _wisps(t, d, z):
    """A thin sheet of ice at 10 km, with fall streaks sheared by the high wind."""
    # Small-angle curvature correction near the horizon.
    reach = t.math('INVERSE_SQRT', t.math('MULTIPLY_ADD', z, z, .0032))
    v = t.vmath('SCALE', d, scale=reach)
    a, b, _ = t.sep(_wind(t, v, 13. / 10000.))[:3]
    x = t.math('MULTIPLY_ADD', b, .18, a)
    y = t.math('MULTIPLY_ADD', a, -.18, b)
    p = t.xyz(x, y, 1.37)
    shear = t.noise(p, .78, detail=4., rough=.59).outputs[0]
    jet = t.noise(p, .525, detail=2.65, rough=.5).outputs[0]
    u = t.math('MULTIPLY_ADD', shear, .59, y)
    filaments = t.xyz(x, t.math('MULTIPLY', u, 6.27), 3.76)
    threads = t.noise(filaments, 1.52, detail=6.7, rough=.622).outputs[0]
    dapple = t.noise(p, 5.45, detail=2.8, rough=.57).outputs[0]
    n = t.math('MULTIPLY_ADD', jet, .76, threads)
    n = t.math('MULTIPLY_ADD', dapple, .44, n)
    mask = t.ramp(n, 1.129, 1.43)
    return t.math('MULTIPLY', mask, t.ramp(z, .115, .263, 0., .148))


def _upper(world):
    """Shape the Nishita sky beyond the local air, preserving a single solar bearing."""
    nt = world.node_tree
    t = sky._T(nt, 'LOOK_')
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    v = next(n for n in nt.nodes if n.type == 'TEX_COORD').outputs['Generated']
    z = t.sep(v)[2]
    mu = t.vmath('DOT_PRODUCT', v, base.SUN_DIR)
    nishita = t.vmath('SCALE', bg.inputs[0].links[0].from_socket, scale=bg.inputs[1].default_value)
    y = t.vmath('DOT_PRODUCT', nishita, (.2126, .7152, .0722))
    k = t.math('DIVIDE', 1.2, t.math('MULTIPLY_ADD', y, 1., 1.))
    basecol = t.vmath('SCALE', nishita, scale=k)

    # Sunward the haze becomes a broad source. At quadrature the blues deepen.
    upper = t.vmath('MULTIPLY', basecol, (.425, .946, 1.213))
    haze = t.ramp(mu, .07, .96)
    edge = t.mix(haze, (.388, .471, .545), (.90, .729, .547))
    low = t.mix(t.ramp(z, -.03, .31), edge, upper)
    # Broad aerosol lobe around the absent disc. Retain a bright reflection
    # at slightly off-specular angles without enlarging the sunlight source.
    phase = t.math('MULTIPLY_ADD', mu, -45., 46.)
    fall = t.math('POWER', phase, -1.5)
    solar = t.vmath('SCALE', (1., .886, .75), scale=t.math('MULTIPLY_ADD', fall, 3.25, .579))
    skycol = t.mix(t.ramp(mu, .405, .973), low, solar)
    cloud = t.mix(_wisps(t, v, z), skycol, (.805, .838, .85))
    result = t.mix(t.ramp(z, -.12, -.02), (.16, .126, .087), cloud)

    # Keep the full sky in reflections. Meter the diffuse part separately to
    # retain a clear shadow on the crown and let the open west fill the hull.
    lp = t.new('ShaderNodeLightPath').outputs
    seen = t.math('MAXIMUM', lp['Is Camera Ray'], lp['Is Glossy Ray'])
    low_west = t.math('MULTIPLY', t.ramp(mu, -.72, .38, 1., 0.), t.ramp(z, .12, .68, 1., 0.))
    fill = t.mix(low_west, (.432, .565, .726), (.95, 1.09, 1.3))
    dome = t.vmath('MULTIPLY', result, fill)
    t.link(t.mix(seen, dome, result), bg.inputs[0])
    bg.inputs[1].default_value = 1.


def _valley(t, density):
    """Fade the haze smoothly as the lens crosses its top at the river turn."""
    pos = t.new('ShaderNodeNewGeometry').outputs['Position']
    x, y, z = t.sep(pos)[:3]
    high = t.ramp(z, -13., 37., 1., 0.)
    # The western bank runs sharply west under the scarp. Keep the other
    # direction clear so a reflected peak traverses the same thin air as its peak.
    bend = t.ramp(y, -818., -342., -184., 0.)
    bend = t.math('ADD', bend, t.ramp(y, -340., 260., 0., 53.))
    wet = t.ramp(t.math('SUBTRACT', x, bend), 89., 308.)
    drift = _wind(t, pos, -base.WIND[1])
    wide = t.vmath('MULTIPLY', drift, (1., .7, 8.1))
    n = t.noise(wide, .0053, detail=2., rough=.49).outputs[0]
    ripple = t.ramp(n, .21, .79, .41, 1.59)
    return t.math('MULTIPLY', t.math('MULTIPLY', density, ripple), t.math('MULTIPLY', high, wet))


def _layer(scene, name, box, density, tint, g, ambient, river=False):
    if density <= 0:
        return
    f = filmlook.haze(scene, density=density, box=box, color=tint,
                      anisotropy=g, layers=1, bounces=0)
    obj = bpy.data.objects[f['slabs'][0]['name']]
    obj.name = obj.data.name = obj.active_material.name = 'LOOK_' + name
    # Put the normals of the kit's slab on the outside for rays starting within it.
    obj.data.flip_normals()
    obj.data.update()
    m = obj.active_material
    nt = m.node_tree
    t = sky._T(nt, 'LOOK_')
    source = next(n for n in nt.nodes if n.type == 'VOLUME_SCATTER')
    end = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')

    # Single scatter carries the moving shadows. Approximate the diffuse sky
    # scattered into this column from surrounding air with a local source term
    # per metre. It falls with the same density, including in the clear gaps.
    rho = density
    if river:
        m.cycles.homogeneous_volume = False
        m.cycles.volume_step_rate = STEP
        rho = _valley(t, density)
        t.link(rho, source.inputs['Density'])
    m.cycles.emission_sampling = 'NONE'
    ambience = t.new('ShaderNodeEmission')
    ambience.label = 'Diffuse skylight in the air'
    t._put(ambience, 0, (*ambient, 1.))
    t._put(ambience, 1, rho)
    combined = t.new('ShaderNodeAddShader')
    t.link(source.outputs[0], combined.inputs[0])
    t.link(ambience.outputs[0], combined.inputs[1])
    t.link(combined.outputs[0], end.inputs['Volume'])
    source.location, ambience.location = (2590, 100), (2590, -310)
    combined.location, end.location = (2810, 0), (3040, 0)


def _air(scene):
    for name in ('LOOK_Suspended dust', 'LOOK_River haze'):
        obj = bpy.data.objects.get(name)
        if obj:
            me, mat = obj.data, obj.active_material
            bpy.data.objects.remove(obj, do_unlink=True)
            if not me.users:
                bpy.data.meshes.remove(me)
            if mat and not mat.users:
                bpy.data.materials.remove(mat)
    _layer(scene, 'Suspended dust', ((-13300, -8600, -28.25), (13300, 8600, 320)),
           DUST, (.693, .818, .991), .149, (.083, .136, .181))
    _layer(scene, 'River haze', ((-215, -4100, -28.1), (4100, 4100, 37.)),
           MIST, (.655, .642, .628), .437, (.123, .148, .154), river=True)


def _practical(name, marker, kind):
    """No practicals in the day exterior. Match any later lamp and shade by suffix."""
    package, tag = name.split(marker, 1)
    rng = random.Random('Nile:79:' + package + ':' + tag)
    # Kelvin and radiant watts. A hearth, a wick, light leaking from a court.
    default = {'SAIL': (2000, 1.3), 'VILLAGE': (2250, 3.2), 'LIFE': (1850, .8)}
    temp, watts = default.get(package, (2450, 2.4))
    tag = tag.lower()
    if 'fire' in tag or 'hearth' in tag:
        temp, watts = 1750, 10.
    elif 'oil' in tag or 'wick' in tag:
        temp, watts = 1960, 1.55
    elif 'sky' in tag or 'court' in tag:
        temp, watts = 7800, 18.
    elif 'window' in tag:
        temp, watts = 4100, 6.
    temp += rng.uniform(-300., 300.)
    watts *= rng.uniform(2/3, 4/3)
    table = [(1400,.124,.002), (1900,.22,.005), (2700,.39,.10), (3500,.53,.27),
             (4000,.62,.38), (5000,.78,.62), (6500,1.,1.), (8200,1.10,1.44)]
    for (a, g, b), (x, j, k) in zip(table, table[1:]):
        if temp <= x:
            u = (temp-a) / (x-a)
            rgb = (1., g+(j-g)*u, b+(k-b)*u)
            return tuple(c / max(rgb) for c in rgb), watts * {'AREA': 1.3, 'SPOT': .85}.get(kind, 1.)


def _practicals(scene):
    # There is one real key. Never introduce a second sun.
    for obj in scene.objects:
        if obj.type != 'LIGHT' or '_LAMP_' not in obj.name or obj.data.type == 'SUN':
            continue
        ld = obj.data
        rgb, watts = _practical(obj.name, '_LAMP_', ld.type)
        ld.color, ld.energy = rgb, watts
        if watts < 4:
            ld.cycles.max_bounces = 1
    for mat in bpy.data.materials:
        if '_EMIT_' not in mat.name or not mat.use_nodes:
            continue
        rgb, watts = _practical(mat.name, '_EMIT_', 'POINT')
        for n in mat.node_tree.nodes:
            if n.type == 'EMISSION':
                colour, power = n.inputs['Color'], n.inputs['Strength']
            elif n.type == 'BSDF_PRINCIPLED':
                colour, power = n.inputs['Emission Color'], n.inputs['Emission Strength']
                if not power.is_linked and power.default_value <= 0:
                    continue
            else:
                continue
            # Leave driven values, textures and flicker intact.
            if not colour.is_linked:
                colour.default_value = (*rgb, 1.)
            if not power.is_linked and power.default_value > 0:
                power.default_value = min(8., 1.2 + .82 * watts)
        mat.cycles.emission_sampling = 'NONE'


def _daylight_curve(scene):
    """Cool the bottom of the curve, open the middle and protect solar whites."""
    fl = filmlook
    nt, out, src = fl._tree(scene)
    fl._clear(nt, out, 'day')
    if not CURVE:
        return
    nt, out, src = fl._tree(scene)
    x, y = out.location.x, -390
    start = fl._reroute(nt, 'FILM_day_in', x, y)
    nt.links.new(src, start.inputs[0])
    image = start.outputs[0]
    lum = fl._new(nt, 'RGBToBW', 'FILM_day_luminance', x+60, y-210)
    nt.links.new(image, lum.inputs[0])
    mask = fl._new(nt, 'ValToRGB', 'FILM_day_curve', x+240, y-210)
    nt.links.new(lum.outputs[0], mask.inputs[0])
    line = mask.color_ramp
    line.interpolation = 'B_SPLINE'
    # Each knot holds an RGB gain as a function of scene-linear luminance.
    values = [(0., (.965, 1.035, 1.161)), (.04, (.912, .984, 1.138)),
              (.149, (1.153, 1.198, 1.255)), (.34, (1.222, 1.226, 1.237)),
              (.62, (1.082, 1.085, 1.108)), (1., (.974, .987, 1.007))]
    for value, rgb in values:
        if value in (0., 1.):
            el = line.elements[0 if value == 0. else -1]
        else:
            el = line.elements.new(value)
        el.color = (*(k/1.3 for k in rgb), 1.)
    gain = fl._mix(nt, 'FILM_day_factor', 'MULTIPLY', mask.outputs[0], 1.3, x=x+530, y=y-210)
    plate = fl._mix(nt, 'FILM_day_pivot', 'MULTIPLY', image, gain, fac=CURVE, x=x+760, y=y)
    end = fl._reroute(nt, 'FILM_day_out', x+955, y)
    nt.links.new(plate, end.inputs[0])
    nt.links.new(end.outputs[0], out.inputs[0])
    out.location.x += 1075


def _settings(scene):
    scene.render.compositor_device = 'CPU'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.exposure = 0
    filmlook.grade(scene, saturation=.972, look='AgX - High Contrast')
    _daylight_curve(scene)
    c = scene.cycles
    samples = c.samples
    try:
        filmlook.quality(scene, 'wide', threshold=.032)
    finally:
        c.samples = samples
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = 4
    c.max_bounces = 6
    c.sample_clamp_direct = DIRECT_LIMIT
    c.sample_clamp_indirect = 6.


def apply():
    scene = bpy.context.scene
    _settings(scene)
    _day(scene)
    _practicals(scene)
    _air(scene)
