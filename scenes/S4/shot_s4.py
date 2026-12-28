"""S4 • Heat under armour. A low 50 mm dolly through RED's intake of breath."""
from math import radians, tau
from random import Random

import bpy
from mathutils import Quaternion as Q, Vector as V

import base as B
import filmlook


# Framing marks in metres. The bracket at each end continues the move
# through the shutter. Anticipate the end stop, then follow the load.
_AIM = (
    (-6, -3.240,  .117, 1.542),
    ( 1, -3.240,  .103, 1.558),
    (11, -3.240,  .041, 1.571),
    (18, -3.240, -.047, 1.552),
    (23, -3.240, -.053, 1.520),
    (27, -3.235, -.068, 1.493),
    (32, -3.182, -.144, 1.515),
    (36, -3.120, -.233, 1.495),
)


def _camera(sc):
    cam = sc.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    lens.lens = 50
    lens.sensor_width = B.GATE
    lens.sensor_fit = 'HORIZONTAL'
    lens.dof.focus_object = None
    filmlook.dof(cam, 'medium', fstop=3.7)
    lens.dof.aperture_fstop = 2.2

    keys = []
    for f, t in B.frames():
        u = (f - 1) / (B.N - 1)
        p = V((-.079 - .207*u, -.439 - .365*u, 1.105 - .084*u))
        aim = V(B.pchip(_AIM, f))
        q = (aim - p).to_track_quat('-Z', 'Y') @ Q(B.Z, radians(-.24 + .10*u))
        keys.append((f, p, q))

        # Focus along the optical axis. Carry the pull from the grilles
        # to the face of the turned red cap and follow it into the lean.
        pose = B.pose(B.RED, t)
        centre, face = pose['HEAD']
        c, chest = pose['CHEST']
        optic = centre + face @ V((.15, 0, .012))
        hub = c + chest @ V((.130, 0, -.01))
        target = optic.lerp(hub, .13 + .87 * B.ramp(f, 10, 19))
        lens.dof.focus_distance = (target - p).dot(q @ (-B.Z))
        lens.dof.keyframe_insert('focus_distance', frame=f)
    B.keyposes(cam, keys)
    B.linear(lens)


def _source(tag, p, colour, energy, radius, rect=None):
    name = 'S4_' + tag
    d = bpy.data.lights.new(name, 'AREA' if rect else 'POINT')
    ob = bpy.data.objects.new(name, d)
    B.collection('S4').objects.link(ob)
    ob.location = p
    ob.visible_volume_scatter = False
    d.cycles.max_bounces = 1
    d.energy = energy
    d.color = colour
    if rect:
        aim, width, spread = rect
        d.shape = 'RECTANGLE'
        d.size = width
        d.size_y = radius
        d.spread = radians(spread)
        ob.rotation_euler = (V(aim) - V(p)).to_track_quat('-Z', 'Y').to_euler()
    else:
        d.shadow_soft_size = radius
    return ob


def _light(sc):
    sc.view_settings.exposure -= .346
    if sc.world and sc.world.use_nodes:
        back = sc.world.node_tree.nodes.get('Background')
        if back:
            back.inputs['Strength'].default_value *= .73
    for name, factor in (('LOOK_End_return', .85), ('LOOK_Sun', .382),
                         ('LOOK_High_return', .77), ('LOOK_North_return', 1.18)):
        lamp = bpy.data.objects.get(name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= factor

    # Two reflections in the metal and a glancing return across the end wall.
    _source('Side_windows', (-2.12, -4.34, 3.38), (.496, .715, 1), 10.5, .185,
            ((-3.23, -.45, 1.58), 1.061, 70))
    _source('High_pane', (-5.38, -2.49, 3.75), (.656, .795, 1.), 55, .243,
            ((-3.21, .15, 1.6), 1.43, 66))
    _source('Clerestory', (-8.60, 6.90, 9.95), (1, .931, .88), 88, 1.46,
            ((-14.30, 4.93, 6.22), 3.2, 62))

    # Balance the glass and the hotter tube independently of the keyed strengths.
    for tag, colour in (('RED_EMIT_Emitter', (.303, .853, .002)),
                        ('RED_EMIT_Sodium', (.507, 1.044, .007))):
        mat = bpy.data.materials.get(tag)
        if mat and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.label == 'LOOK_Trim':
                    node.inputs[2].default_value = (*colour, 1.)
                elif tag == 'RED_EMIT_Emitter' and node.type == 'LAYER_WEIGHT':
                    # Keep the existing hot stripe visible along the tube
                    # at the oblique angle of the raised face.
                    node.inputs['Blend'].default_value = .058

    # Looking up through the grille, the reflection of the roof can cover
    # the coils. Model the low-reflection finish by its effective index on
    # these two panes only. Keep the glass tint, dirt and both lamp drives.
    grilles = bpy.data.objects.get('RED_Face_Grilles')
    if grilles:
        for slot in grilles.material_slots:
            if slot.name == 'RED_Fumed silica':
                pane = slot.material.copy()
                pane.name = 'S4_Coated lamp glass'
                pane.node_tree.nodes['Principled BSDF'].inputs['IOR'].default_value = 1.073
                slot.material = pane
                from shot_s4_lamps import scatter
                scatter(grilles, pane)
            elif slot.name == 'RED_Burnt copper':
                from region_red_finish import colour as srgb
                copper = slot.material.copy()
                copper.name = 'S4_Light copper reflector'
                bs = copper.node_tree.nodes['Principled BSDF']
                # Keep rolling marks and the hammered texture of the stamp.
                copper.diffuse_color = srgb('DD9154')
                bs.inputs['Base Color'].links[0].from_node.inputs[1].default_value = copper.diffuse_color
                # Stock roughness is an offset plus two scales of grain.
                bs.inputs['Roughness'].links[0].from_node.inputs[0].default_value = .008
                bs.inputs['Metallic'].default_value = .90
                slot.material = copper

    if bpy.data.objects.get('CORE_Chest_Exchanger'):
        from shot_s4_fan import glow, heat, LIGHT
        for tag, z, power in (('Upper', .077, .030), ('Lower', -.087, .026)):
            ob = _source('Furnace_' + tag, (.222, 0, z), LIGHT, power, .057)
            B.attach(ob, B.RED, 'CHEST')
            for f, t in B.frames():
                ob.data.color = glow(t)
                ob.data.keyframe_insert('color', frame=f)
                ob.data.energy = power * heat(t)
                ob.data.keyframe_insert('energy', frame=f)
            B.linear(ob.data)


def _collar(sc):
    fragments = [o for o in sc.objects if o.name.startswith('LIFE_Spark')]
    if not fragments or not bpy.data.objects.get('RIG_RED_CHEST'):
        return
    for ob in fragments:
        ob.delta_scale = (1.18, 1.18, 2.41)
    pilot = _source('Contact', V(B.SPARK) + V((.025, .014, .023)),
                    (1, .286, .052), 0, .012)
    B.attach(pilot, B.RED, 'CHEST')
    for f, power in ((26.85, 0), (27.35, .12), (28, .33), (28.4, .16), (28.85, .46),
                     (29.25, .18), (29.76, .27), (30.4, .041), (30.85, 0),
                     (31.15, .22), (31.7, .087), (32.15, .36), (32.6, .14), (33.5, 0)):
        pilot.data.energy = power
        pilot.data.keyframe_insert('energy', frame=f)
    B.linear(pilot.data)


def _lint():
    """A few folded fibres in the light from the clear panes over the service line."""
    mat = bpy.data.materials.get('LIFE_Floating lint')
    if mat is None:
        return
    rng = Random(436)
    cut = bpy.data.meshes.new('S4_split fibre')
    cut.from_pydata([(-.51, -.29, -1.5), (.26, .16, -.93), (.71, .13, .54),
                     (.09, .58, 1.84), (-.21, -.20, .42), (-.54, -.42, -.11)],
                    [], [(0, 1, 5), (5, 1, 4), (4, 1, 2), (4, 2, 3)])
    cut.materials.append(mat)
    for n, (x, y, z, size) in enumerate((
            (-1.974, -.688, 1.719, .66), (-1.908, .195, 1.537, 1.13),
            (-2.591,  .428, 1.446, .77), (-1.931, -.667, 1.653, .86),
            (-1.855,  .076, 1.476, 1.42), (-2.483, .367, 1.657, .88),
            (-2.309, -.656, 1.445, .78), (-2.333, -.391, 1.627, .64),
            (-2.525, -.612, 1.523, .53), (-1.824, .162, 1.346, 1.38),
            (-2.150,  .518, 1.277, 1.30), (-2.441, .436, 1.789, .75))):
        ob = bpy.data.objects.new('S4_Lint_%02d' % n, cut)
        B.collection('S4').objects.link(ob)
        ob.scale = (size * .001,) * 3
        origin = V((x, y, z))
        v = V((-.018, rng.uniform(-.018, .014), rng.uniform(-.029, .011)))
        draft = V((-.006, -.023, .009)) if y < -.36 else V((.012, 0, -.006))
        axis = V((rng.random(), 1., rng.random())).normalized()
        q = Q(axis, tau * rng.random())
        rate = rng.uniform(-1.85, 1.81)
        keys = []
        for f, t in B.frames():
            sec = t - B.T(282)
            u = B.ramp(t, B.T(269), B.T(291))
            loc = origin + sec*v + (u - .5)*draft
            keys.append((f, loc, Q(B.Z, rate*sec) @ q @ Q(B.X, .8*u)))
        B.keyposes(ob, keys)


def _soften_dust():
    for name in ('LIFE_Floating lint', 'MOTION_Cotton fly'):
        mat = bpy.data.materials.get(name)
        if not mat or not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type in ('MIX_RGB', 'BSDF_DIFFUSE', 'BSDF_TRANSLUCENT'):
                for socket in node.inputs:
                    if socket.type == 'RGBA' and not socket.is_linked:
                        for component in range(3):
                            socket.default_value[component] *= .45


def apply():
    global B
    from shot_s4_stage import restage
    B = restage(B)
    sc = bpy.context.scene
    _camera(sc)
    _light(sc)
    from shot_s4_wall import dress
    import shot_s4_wear_red
    dress()
    shot_s4_wear_red.apply()
    _collar(sc)
    _lint()
    _soften_dust()
    cap = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.023)
    sc.cycles.samples = cap
    sc.cycles.diffuse_bounces = 1
    sc.cycles.max_bounces = 5
    filmlook.motion_blur(sc, shutter=.4)
    sc.frame_set(sc.frame_current)
