"""S4, Table for eight. Local frames here, set tracks on the film clock."""
from math import radians, sin, exp

import bpy

import base as B
import filmlook
import craft
import tremble
from mathutils import Vector, Quaternion, Matrix

# Back past the trunk, then round the planter towards Lucia. The opening
# bark and its shutter handle are keyed on the original rail.
# Local frame, east, north, height, compass, pitch, focal length, focus.
# The arc follows the ridges of the trunk at 5, 8 and 15. At the turn,
# the higher sightline separates the raised hand and leaves at 21.
# Focus favours Lucia, with some depth reserved for the far seats.
_WIDE = [
    ( 2,  0.14007,  0.19123, 1.45907, -131.97893, -0.95499, 35.04345, 3.3000),
    ( 3,  0.20234,  0.27948, 1.39941, -130.98298, -1.74645, 34.98175, 3.4445),
    ( 4,  0.26402,  0.36994, 1.35173, -130.20924, -2.35156, 34.91790, 3.6062),
    ( 5,  0.32407,  0.46044, 1.31573, -129.65349, -2.78081, 34.85883, 3.7840),
    ( 6,  0.38055,  0.55020, 1.29060, -129.31861, -3.05085, 34.81065, 3.9641),
    ( 7,  0.43035,  0.64115, 1.27513, -129.22428, -3.18644, 34.77882, 4.1360),
    ( 8,  0.47004,  0.73628, 1.26788, -129.39609, -3.20680, 34.77032, 4.2924),
    ( 9,  0.49672,  0.83836, 1.26720, -129.84818, -3.13932, 34.79048, 4.4298),
    (10,  0.50888,  0.94628, 1.27132, -130.56255, -3.02317, 34.86244, 4.5466),
    (11,  0.50620,  1.05619, 1.27867, -131.49361, -2.89207, 35.00471, 4.6429),
    (12,  0.48946,  1.16310, 1.28855, -132.55502, -2.75384, 35.22990, 4.7187),
    (13,  0.46019,  1.25998, 1.30077, -133.67062, -2.60448, 35.56068, 4.7739),
    (14,  0.41940,  1.33932, 1.31510, -134.78964, -2.43313, 36.02206, 4.8073),
    (15,  0.36735,  1.39416, 1.33111, -135.88355, -2.24480, 36.63326, 4.8177),
    (16,  0.30375,  1.42124, 1.34800, -136.94542, -2.06091, 37.37588, 4.8043),
    (17,  0.22578,  1.42347, 1.36502, -137.97795, -1.88309, 38.10787, 4.7675),
    (18,  0.13003,  1.40560, 1.38066, -138.99854, -1.73422, 38.67987, 4.7092),
    (19,  0.01707,  1.37327, 1.39339, -139.99135, -1.61966, 38.96329, 4.6331),
    (20, -0.09607,  1.33026, 1.40181, -140.85836, -1.53128, 38.85347, 4.5436),
    (21, -0.19548,  1.27770, 1.40419, -141.49198, -1.47083, 38.35422, 4.4454),
    (22, -0.28034,  1.21324, 1.40138, -141.87849, -1.36181, 37.63309, 4.3424),
    (23, -0.35652,  1.13820, 1.39576, -142.09297, -1.14056, 36.86597, 4.2380),
    (24, -0.42681,  1.05766, 1.38843, -142.21515, -0.82251, 36.12094, 4.1343),
    # Through the first frame of S5. Interpolate only the missing focus keys.
    (25, -0.496,  0.979, 1.380, -142.42, -0.59, 35.93, 3.95),
    (26, -0.564,  0.901, 1.372, -142.70, -0.38, 36.08, 3.77),
    (27, -0.630,  0.825, 1.363, -143.07, -0.16, 36.47, 3.58),
    (28, -0.694,  0.750, 1.354, -143.51,  0.08, 36.97, 3.40),
    (29, -0.757,  0.677, 1.344, -144.03,  0.36, 37.52, 3.300),
    (30, -0.819,  0.604, 1.333, -144.61,  0.69, 38.06, 3.20),
    (31, -0.880,  0.530, 1.322, -145.24,  1.05, 38.54, 3.120),
    (32, -0.940,  0.456, 1.309, -145.90,  1.46, 38.94, 3.04),
    (33, -0.999,  0.381, 1.295, -146.60,  1.91, 39.22, 2.955),
    (34, -1.058,  0.303, 1.279, -147.33,  2.41, 39.39, 2.87),
    (35, -1.117,  0.223, 1.262, -148.09,  2.95, 39.44, 2.785),
    (36, -1.175,  0.139, 1.244, -148.88,  3.54, 39.39, 2.70),
    (37, -1.233,  0.051, 1.225, -149.68,  4.21, 39.27, 2.605),
    (38, -1.290, -0.040, 1.207, -150.50,  4.95, 39.08, 2.51),
    (39, -1.346, -0.134, 1.188, -151.34,  5.79, 38.85, 2.410),
    (40, -1.401, -0.231, 1.171, -152.21,  6.71, 38.58, 2.31),
    (41, -1.453, -0.329, 1.156, -153.11,  7.72, 38.26, 2.210),
    (42, -1.504, -0.427, 1.142, -154.04,  8.79, 37.89, 2.11),
    (43, -1.551, -0.523, 1.131, -155.01,  9.93, 37.50, 2.02),
]


def _rail(cam):
    # Keep the iris curve at full precision. Its two knots at
    # either end are from the film rail, as in the original wide shot.
    def shared_iris(f):
        return f, B.camera_at(B.gf(f, 'S4'))[-1]

    iris = [shared_iris(5), shared_iris(6), (7,4.26), (10,4.69),
            (14,4.74), (21,4.81), (26,4.98), (31,5.14), (34,5.13),
            (36,5.04), shared_iris(37), shared_iris(38)]
    d = cam.data
    for f, x, y, z, bearing, pitch, lens, focus in _WIDE:
        cam.location = (x, y, z)
        cam.rotation_euler = (radians(90 + pitch), 0, radians(-bearing))
        d.lens = lens
        d.dof.focus_distance = focus
        if 7 <= f <= 36:
            filmlook.dof(cam, 'wide', B.at(iris, f)[0])
            d.keyframe_insert('dof.aperture_fstop', frame=f)
        for prop in ('location', 'rotation_euler'):
            cam.keyframe_insert(prop, frame=f)
        for prop in ('lens', 'dof.focus_distance'):
            d.keyframe_insert(prop, frame=f)
    B.linear(cam)
    B.linear(d)
    # The small movement of the operator eases out before the shared
    # hand-off. The tree and its wind keys run independently of this.
    # The operator noise uses the lens at bake time to turn pixels into
    # angular motion. Keep the original calibration through the reveal.
    last_lens = d.lens
    d.lens = 28.30
    tremble.bake(cam, frames=42, seed=4718, preset='handheld', peak_px=3.8,
                 envelope=lambda t: B.ease(t, 3, 13) * (1.-B.ease(t, 31, 40)))
    d.lens = last_lens


def apply():
    import shot_s4_castpear, shot_s4_things, shot_s4_castgreen, shot_s4_castboy
    import shot_s4_castbald, shot_s4_castblue, shot_s4_evening
    shot_s4_castpear.apply()
    shot_s4_things.apply()
    shot_s4_castgreen.apply()
    shot_s4_castboy.apply()
    s = bpy.context.scene
    samples = s.cycles.samples
    filmlook.quality(s, 'wide', threshold=.025)
    s.cycles.samples = samples
    filmlook.motion_blur(s, shutter=.5)
    _rail(s.camera)
    _knife()
    _response()
    _skin()
    _lemon()
    import shot_s4_supper as supper
    supper.colours()
    supper.pottery()
    supper.bread()
    if any(o.type == 'ARMATURE' for o in s.objects):
        import shot_s4_company as company
        company.perform()
    glass = bpy.data.objects.get('CHECK_Tumbler')
    if glass:
        _water(glass)
    _light(s)
    _saplings()
    shot_s4_evening.apply(s)
    shot_s4_castbald.apply()
    shot_s4_castblue.apply()
    shot_s4_evening.haze(s)
    s.frame_set(s.frame_current, subframe=s.frame_subframe)


def _area(scene, name, origin, target, w, h, tint, glint=False):
    d = bpy.data.lights.new('S4_'+name, 'AREA')
    o = bpy.data.objects.new(d.name, d)
    scene.collection.objects.link(o)
    o.location = origin
    o.rotation_euler = (Vector(target)-o.location).to_track_quat('-Z', 'Y').to_euler()
    d.shape = 'RECTANGLE'
    d.size, d.size_y = w,h
    d.color = tint
    if glint:
        o.visible_diffuse = o.visible_volume_scatter = False
    d.cycles.max_bounces = 0 if glint else 1
    return d


def _light(scene):
    # A vertical pane seen in the pressed facets as Sandro lifts his glass.
    pane = _area(scene, 'Shutter', (.67,-1.27,1.72), (-2.96,-1.95,1.35),
                 .25, 1.58, (.895,.97,1.), glint=True)
    # Let the sky beyond the coping read through the heavy base where
    # the tumbler crosses the dark shutters. Transmission only.
    sea = _area(scene, 'Sea', (-3.631,-2.854,1.38), (-2.934,-1.943,1.24),
                .47, .70, (.735,.90,1.), glint=True)
    sea.cycles.max_bounces = 6
    bpy.data.objects[sea.name].visible_glossy = False
    # A sunlit strip of the east return grazes Lucia's ear, sleeve and hilt.
    strip = _area(scene, 'Plaster', (-1.25,-2.70,2.23), (-1.91,-2.4,1.55),
                  .32, 1.3, (.94,.68,.38))
    # Warm return from the roofline just across the bay parapet.
    edge = _area(scene, 'Tiles', (-4.38,-4.12,2.88), (-2.24,-2.43,1.51),
                 2.23, 1.26, (1.,.58,.28))
    # Sunlit east wall reflected across the narrow aisle. Its lower
    # edge catches the curled fingers behind the ceramic handle.
    wall = _area(scene, 'Return', (-2.05,-.25,1.86), (-3.79,-1.08,1.46),
                 1.16, 1.54, (1.,.756,.55))
    wall.spread = radians(77)
    wall.cycles.max_bounces = 0
    sources = []
    for name, stops in [('Lime', -.83), ('Enamel', -.94), ('Bay', -.35),
                        ('West_lime', -.39), ('Clay', .18), ('Jug', -1.28),
                        ('Sun', -.06)]:
        d = bpy.data.lights.get('LOOK_' + name)
        if d:
            sources.append((d, d.exposure, stops))
    v = scene.view_settings
    ev = v.exposure
    # Keep the film's lens stack, noise scale, colour and frame seed.
    # Resolve smaller silhouettes against the brighter part of the sky.
    gain = scene.node_tree.nodes.get('FILM_lens_noise_gain') if scene.use_nodes else None
    one = scene.node_tree.nodes.get('FILM_lens_noise_one') if scene.use_nodes else None
    lens = scene.node_tree.nodes.get('FILM_lens_glass') if scene.use_nodes else None
    fringe = lens.inputs.get('Dispersion') if lens else None
    if fringe:
        chroma = fringe.default_value
    if one and gain:
        amp = gain.inputs[2].default_value[0]
    for f, u in [(1,0.), (3,1.), (28,1.), (37,0.)]:
        for d, energy in ((pane,30.), (edge,49.), (strip,7.1), (sea,1.12), (wall,4.5)):
            d.energy = u*energy
            d.keyframe_insert('energy',frame=f)
        for d, level, stops in sources:
            d.exposure = level + stops*u
            d.keyframe_insert('exposure',frame=f)
        v.exposure = ev - .116*u
        v.keyframe_insert('exposure',frame=f)
        if one and gain:
            strength = amp*(1. - .36*u)
            for n,x in ((gain,strength),(one,1.-strength*.5)):
                n.inputs[2].default_value = (x,x,x,1.)
                n.inputs[2].keyframe_insert('default_value',frame=f)
        if fringe:
            fringe.default_value = chroma*(1. - .68*u)
            fringe.keyframe_insert('default_value',frame=f)


def _poses(prefix, start, end, side='R'):
    arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'
                and o.name.startswith(prefix)), None)
    if not arm:
        return
    bones = arm.pose.bones
    links = ['wrist.'+side, 'lowerarm01.'+side, 'upperarm01.'+side]
    if not all(n in bones for n in links):
        return
    wrist, elbow, shoulder = (bones[n] for n in links)
    # Sample this FK chain only. No frame passes over the other seven rigs.
    chain = list(reversed(wrist.parent_recursive)) + [wrist]
    tracks = {(c.data_path, c.array_index): c for c in craft.curves(arm)}

    def sample(pb, prop, f):
        path = pb.path_from_id(prop)
        vals = getattr(pb, prop).copy()
        for i in range(len(vals)):
            fc = tracks.get((path,i))
            if fc:
                vals[i] = fc.evaluate(f)
        return vals

    for f in range(start,end+1):
        world, base = {}, {}
        for pb in chain:
            q = sample(pb, 'rotation_quaternion', f)
            base[pb] = q
            rest = pb.bone.matrix_local
            parent = pb.parent
            m = Matrix.LocRotScale(sample(pb,'location',f), q, pb.scale)
            world[pb] = (world[parent] @ parent.bone.matrix_local.inverted() @ rest @ m
                         if parent else arm.matrix_world @ rest @ m)
        S = world[shoulder].translation
        W = world[wrist].translation

        def turn(pb, delta):
            orientation = world[pb].to_quaternion()
            value = base[pb] @ orientation.inverted() @ delta @ orientation
            value.make_compatible(base[pb])
            pb.rotation_quaternion = value
            pb.keyframe_insert('rotation_quaternion',frame=f)
            return delta @ orientation @ pb.bone.matrix_local.to_quaternion().inverted()
        yield f, S, world[elbow].translation, W, shoulder, elbow, wrist, turn


def _knife():
    # One small turn at waist height as Lucia speaks.
    # Rotate the blade and fist together, forward and down throughout.
    knife = bpy.data.objects.get('FRUIT_Knife')
    if not knife or knife.parent or knife.rotation_mode != 'QUATERNION':
        return
    # The costume's finger pad solver samples an oval handle gauge. Give
    # it the same keys, including roll, as the actual handle in the fist.
    gauge = bpy.data.objects.get('TEAL_Grip_gauge')
    driven = [knife]
    if gauge and not gauge.parent and gauge.rotation_mode == 'QUATERNION':
        driven.append(gauge)
    curves = {(c.data_path, c.array_index): c for c in craft.curves(knife)}
    if not all((p,i) in curves for p,n in (('location',3), ('rotation_quaternion',4))
               for i in range(n)):
        return
    sleeve = bpy.data.objects.get('TEAL_Flutter_R')
    cloth = getattr(sleeve.data, 'shape_keys', None) if sleeve else None

    def sample(prop,f,n):
        return tuple(curves[prop,i].evaluate(f) for i in range(n))

    for f, S, E, W, shoulder, elbow, wrist, turn in _poses('TEAL_',7,36):
        w = B.at([(6,0.), (9,.14), (16,.91), (20,1.), (26,.98),
                  (29,.84), (34,.16), (37,0.)],f)[0]
        arm = Quaternion((E-S).normalized(), radians(-25*w))
        flex = Quaternion((E-S).cross(W-E).normalized(), radians(9*w))
        forearm = flex @ Quaternion((W-E).normalized(), radians(-63*w))
        palm = Quaternion((0,1,0), radians(-6*w)) @ Quaternion((0,0,1), radians(32*w))
        grip = palm @ arm @ forearm
        upper = turn(shoulder, arm)
        turn(elbow, forearm)
        turn(wrist, (arm @ forearm).inverted() @ grip)
        xyz = Vector(sample('location',f,3))
        rot = Quaternion(sample('rotation_quaternion',f,4))
        for prop in driven:
            prop.location = E + (arm @ forearm) @ (W-E) + grip @ (xyz-W)
            prop.rotation_quaternion = grip @ rot
            prop.keyframe_insert('location',frame=f)
            prop.keyframe_insert('rotation_quaternion',frame=f)
        if cloth:
            # Gravity resolved into the three existing sleeve folds.
            down = upper.inverted() @ Vector((0,0,-1))
            for axis,v in zip('XYZ',down):
                key = cloth.key_blocks.get('Hang_'+axis)
                if key:
                    key.value = v
                    key.keyframe_insert('value',frame=f)
    # Close the nail joints over the handle while it rolls. The
    # existing pressure field seats the pads against the oval shaft.
    _joint_offsets('TEAL_Lucia', [('finger%d-3.R'%i, x, None)
                                  for i,x in enumerate((4,4,17,20,5),1)],
                   [(6,0.),(11,.45),(18,.98),(23,1.),(29,.89),(37,0.)])


def _joint_offsets(name, joints, weights):
    """Modify baked local joint rotations inside the reveal, keeping
    the six-frame overlap at either end of the shot untouched."""
    obj = bpy.data.objects.get(name)
    if not obj or obj.type != 'ARMATURE':
        return
    tracks = {(c.data_path,c.array_index):c for c in craft.curves(obj)}
    for bone, degrees, axis in joints:
        pb = obj.pose.bones.get(bone)
        if not pb:
            continue
        path = pb.path_from_id('rotation_quaternion')
        curves = [tracks.get((path,i)) for i in range(4)]
        if not all(curves):
            continue
        if axis == 'up':
            axis = pb.bone.matrix_local.to_quaternion().inverted() @ Vector((0,0,1))
        for f in range(7,37):
            a, = B.at(weights, f)
            old = Quaternion(tuple(c.evaluate(f) for c in curves))
            q = Quaternion(axis if axis is not None else old.axis, radians(a*degrees))
            new = q @ old if bone.startswith('eye.') else old @ q
            new.make_compatible(old)
            pb.rotation_quaternion = new
            pb.keyframe_insert('rotation_quaternion', frame=f)


def _response():
    for actor, additions, peak in [
        ('GUESTS_M_JUG', {'mouthSmileLeft':.25, 'mouthSmileRight':.18,
            'mouthDimpleLeft':.13,'cheekSquintLeft':.11,'cheekSquintRight':.07,
            'browInnerUp':.09,'browOuterUpLeft':.17},24),
        ('TEAL_Lucia', {'mouthSmileLeft':.19,'mouthSmileRight':.14,
            'mouthDimpleLeft':.09,'cheekSquintLeft':.06,'cheekSquintRight':.04},21)]:
        body = bpy.data.objects.get(actor+'.body')
        keys = getattr(body.data,'shape_keys',None) if body else None
        if not keys:
            continue
        curves = {c.data_path:c for c in craft.curves(keys)}
        for name, change in additions.items():
            key = keys.key_blocks.get(name)
            if not key:
                continue
            curve = curves.get(key.path_from_id('value'))
            vals = [(f, curve.evaluate(f) if curve else key.value) for f in range(6,38)]
            for f,v in vals:
                blend = B.ease(f,9,peak) - B.ease(f,peak,35)
                key.value = min(1.,v+change*blend)
                key.keyframe_insert('value',frame=f)


def _skin():
    # In the wide shot the fine-scale undertone map is mostly lost to
    # the lens. Widen its existing patches slightly on the sunlit faces.
    for name in ('GUESTS_M_JUG.skin','GUESTS_W_YELLOW.skin',
                 'CHECK_Sandro.skin'):
        mat = bpy.data.materials.get(name)
        if not mat or not mat.use_nodes:
            continue
        for n in mat.node_tree.nodes:
            if not n.label.startswith('Skin undertones'):
                continue
            if n.type == 'TEX_NOISE':
                scale = n.inputs['Scale']
                if scale.default_value == 87:
                    scale.default_value = 54.
                elif scale.default_value == 344:
                    scale.default_value = 273.
            if n.type == 'MIX_RGB' and n.blend_type == 'MIX' and not n.inputs[1].is_linked:
                if abs(n.inputs[1].default_value[0]-.982)<.001:
                    n.inputs[1].default_value = (.892,.819,.792,1.)
                    n.inputs[2].default_value = (1.106,1.173,1.186,1.)


def _lemon():
    mat = bpy.data.materials.get('GUESTS_Glass')
    if mat and mat.use_nodes:
        tree = mat.node_tree
        base = tree.nodes.get('Principled BSDF')
        transparent = tree.nodes.get('Transparent BSDF')
        mix = tree.nodes.get('Mix Shader')
        if base and transparent and mix:
            # Simplify the thin sides, retain refraction at the rim.
            base.inputs['Roughness'].default_value = .069
            clear = tree.nodes.new('ShaderNodeMixShader')
            fade = tree.nodes.new('ShaderNodeLayerWeight')
            fade.inputs[0].default_value = .72
            tree.links.new(fade.outputs['Facing'],clear.inputs[0])
            tree.links.new(transparent.outputs[0],clear.inputs[1])
            tree.links.new(base.outputs[0],clear.inputs[2])
            tree.links.new(clear.outputs[0],mix.inputs[1])
    mat = bpy.data.materials.get('GUESTS_Lemon granita')
    if mat and mat.use_nodes:
        base = mat.node_tree.nodes.get('Principled BSDF')
        if base:
            base.inputs['Roughness'].default_value = .285
            base.inputs['Transmission Weight'].default_value = .01
            base.inputs['Subsurface Weight'].default_value = .22
            base.inputs['Coat Weight'].default_value = .14


def _saplings():
    # Smooth the blade margins and midrib folds of the two nearest
    # saplings after their wind deformation.
    for i in (0,5):
        ob = bpy.data.objects.get('GARDEN_sapling_%02d_crown' % i)
        if ob and ob.type == 'MESH':
            sm = ob.modifiers.new('S4_Leaf_margins', 'SUBSURF')
            sm.render_levels = sm.levels = 1
            sm.boundary_smooth = 'ALL'


def _water(glass):
    """Recompute CHECK's two baked free-surface modes after the reach."""
    water = bpy.data.objects.get('CHECK_Meniscus')
    keys = getattr(water.data, 'shape_keys', None) if water else None
    if not keys or water.parent != glass:
        return
    if not all(name in keys.key_blocks for name in ('Swell_0', 'Swell_1')):
        return
    location = {c.array_index:c for c in craft.curves(glass) if c.data_path=='location'}
    rotation = {c.array_index:c for c in craft.curves(glass) if c.data_path=='rotation_quaternion'}
    xy = {t:Vector((location[0].evaluate(max(0,t)),location[1].evaluate(max(0,t)),0.))
          for t in range(-25,42)}
    for curve in craft.curves(keys):
        axis = next((i for i in range(2) if 'Swell_'+str(i) in curve.data_path), None)
        if axis is None:
            continue
        for k in curve.keyframe_points:
            f = int(k.co.x)
            if not 0 <= f <= 40:
                continue
            flow = Vector((0.,0.,0.))
            for lag in range(25):
                t = f - lag
                acc = (xy[t-1]-xy[t]*2+xy[t+1]) * B.FPS**2
                flow -= acc * (.022 * sin((lag+.4)*.94) * exp(-.17*lag))
            flow /= 1. + flow.length/.12
            q = Quaternion(tuple(rotation[i].evaluate(f) for i in range(4)))
            a = (q.inverted() @ flow)[axis]/.135
            k.co.y += (a-k.co.y)*(1.-B.ease(f,37,41))
        curve.update()
