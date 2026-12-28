"""An answering look, then the service feather. S2, local frames 1–60."""
from math import radians, sin, cos
import bpy
from mathutils import Vector
import base as B
import filmlook
import tremble
import shot_s2_stage as stage
import shot_s2_wear_teal as wear_teal


# Short diagonal slider, slowing as the clamp meets its mark. Track a
# little farther back for the 60 mm prime on the 36 mm gate.
_TRACK = (
    (-2, 1.719, .771, 1.640, 1.15),
    (1, 1.714, .775, 1.640, 1.16),
    (8, 1.703, .794, 1.641, 1.20),
    (14, 1.695, .815, 1.643, 1.24),
    (21, 1.687, .840, 1.645, 1.29),
    (30, 1.681, .868, 1.646, 1.35),
    (38, 1.678, .877, 1.647, 1.38),
    (62, 1.672, .884, 1.648, 1.40),
)


def _frame(f):
    t = B.now(f)
    x, y, z, pitch = B.pchip(_TRACK, f)
    pos = Vector((x, y, z))
    az, elevation = radians(12.97), radians(pitch)
    forward = Vector((cos(elevation)*cos(az), cos(elevation)*sin(az), sin(elevation)))
    rotation = forward.to_track_quat('-Z', 'Y')
    # Measure along the optical axis. Pull from the glass to the front
    # stitch and follow it into the first few centimetres of the serve.
    h, q = B.pose(B.TEAL, t)['HEAD']
    b, orient = B.held(t)
    pupil = (h + q @ Vector((.112, 0, 0)) - pos).dot(forward)
    ties = B.CORK_H + sum(B.TIES) / len(B.TIES) - B.COM
    threads = (b + orient @ Vector((0, 0, ties)) - pos).dot(forward) - .014
    focus = B.mix(pupil, threads, B.ramp(f, 29, 35))
    return pos, rotation, focus


def _camera(cam):
    cam.animation_data_clear()
    data = cam.data
    data.animation_data_clear()
    data.lens = 60.
    data.dof.use_dof = True
    data.dof.focus_object = None
    data.dof.aperture_blades = 9
    data.dof.aperture_fstop = 3.5
    path = []
    for f in range(B.N + 2):
        p, q, distance = _frame(f)
        path.append((f, p, q))
        data.dof.focus_distance = distance
        data.dof.keyframe_insert('focus_distance', frame=f)
    B.keyposes(cam, path)
    B.linear(data)
    tremble.bake(cam, frames=B.N, seed=206, preset='mount', peak_px=4.5)


def _bounce(label, at, target, width, height, power, tint, spread):
    name = 'S2_' + label
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = width, height
    lamp.energy = power
    lamp.color = tint
    lamp.spread = radians(spread)
    lamp.cycles.max_bounces = 1
    o = bpy.data.objects.new(name, lamp)
    B.collection('S2').objects.link(o)
    o.location = at
    o.rotation_euler = (Vector(target)-Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_volume_scatter = False
    return o


def _meniscus():
    # Both returns from the AR coating. Leave the other angles of
    # incidence on the front surface, the iris and the baffles alone.
    mat = bpy.data.materials.get('TEAL_Meniscus')
    if not mat:
        return
    from region_teal import rgb
    tints = {'9E87C5': '7FAFA8', '9670EC': '5FB8B0',
             'C23BFA': '5FB8B0', 'BF5DFF': '5FB8B0', '7D7FFC': '5FB8B0'}
    for node in mat.node_tree.nodes:
        if node.type == 'VALTORGB':
            for stop in node.color_ramp.elements:
                for old, new in tints.items():
                    if all(abs(x-y) < 1e-6 for x, y in zip(stop.color, rgb(old))):
                        stop.color = rgb(new)
                        break


def _lining():
    """Matte umber wash, continuous over the metalwork and masonry."""
    backing = bpy.data.objects.get('HALL_End_wall_Umber')
    if not backing:
        return
    import region_hall as hall
    mat = bpy.data.materials.new('S2_Umber distemper')
    mat.use_nodes = True
    g = hall.Shader(mat)
    p = g.node('NewGeometry').outputs['Position']
    _, y, z = g.node('SeparateXYZ', [p]).outputs

    # The wash has lost colour low down, especially in the far corner.
    # Sample in metres across every surface, so no batten has its own edge.
    def fade(v, a, b):
        return g.node('MapRange', [v, a, b], clamp=True,
                      interpolation_type='SMOOTHSTEP').outputs[0]

    foot = fade(z, 1.5, .19)
    corner = fade(y, 4.75, 7.4)
    loss = g.add(.10, g.mul(.18, fade(y, .25, 3.9)))
    loss = g.add(loss, g.mul(-.08, corner))
    tone = g.math('SUBTRACT', 1., g.mul(foot, loss))
    tone = g.add(tone, g.mul(-.14, g.mul(corner, fade(z, 1.75, .49))))
    # A broad, paler stretch of old distemper higher up, grading down
    # into the dark end of the wall. Carry the upper midtone behind
    # both spring leaves so their shadow edges read through the turn.
    high = g.mul(fade(z, 1.80, 3.50), fade(y, 3.50, .87))
    tint = g.node('MapRange', [y, -.18, .78, -.42, .665], clamp=True,
                  interpolation_type='SMOOTHSTEP').outputs[0]
    tone = g.add(tone, g.mul(high, tint))
    cloud = g.remap(g.noise(p, .46, 1., .42), .20, .80, .97, 1.03)
    paint = g.blend(1., hall.rgb('504A44'), g.mul(tone, cloud), 'MULTIPLY')
    bsdf = g.node('BsdfDiffuse', [paint, 0.])
    bsdf.location = (0, 200)
    g.set(g.nt.nodes['Material Output'], 'Surface', bsdf.outputs[0])
    g.nt.nodes.remove(g.p)
    hall.layout_shaders({'Lining': mat})

    # Keep each piece and its order in depth. The wall is the fixed
    # plane of the press, including behind the grille of the radiator.
    relief = ('Flutes_Umber', 'Transoms_Umber', 'Kicklining_Umber',
              'Clip_angles_Umber', 'Deep_returns_Umber',
              'Radiator_guard_East', 'Radiator_rails_East', 'Register_East')
    for obj in [backing] + [bpy.data.objects['HALL_' + part] for part in relief]:
        if obj != backing:
            obj.scale.x = .02
            obj.location.x = B.XW * (1. - obj.scale.x)
        for slot in obj.material_slots:
            slot.material = mat


def _guard_stock(guard, scale):
    """Lengthen the guard with the housing, using the same gauge of metal."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(guard)
    for v in bm.verts:
        if v.tag:
            continue
        # Each bar, strap or screw is one connected piece. Keep short
        # dimensions about its own centre so screws stay round and the
        # old centre strap doesn't grow into a thick bar across the light.
        v.tag = True
        piece = [v]
        for point in piece:
            for e in point.link_edges:
                other = e.other_vert(point)
                if not other.tag:
                    other.tag = True
                    piece.append(other)
        for k in (1, 2):
            lo = min(p.co[k] for p in piece)
            hi = max(p.co[k] for p in piece)
            if hi - lo < .025:
                c = (lo + hi) / 2
                for p in piece:
                    p.co[k] = c + (p.co[k] - c) / scale[k]
    bm.to_mesh(guard)
    bm.free()


def _diffuser(i):
    """Roll the opal glass around the front lip, inside the metal guard."""
    mat = bpy.data.materials.get('HALL_EMIT_Opal_%d' % i)
    holder = bpy.data.objects.get('HALL_Lantern_%d' % i)
    if not (mat and holder):
        return
    import region_hall as hall
    g = hall.Shader(mat)
    gel = next((n for n in g.nt.nodes if n.label == 'LOOK_Trim'), None)
    if not gel:
        return

    # Widen the hot centre of the original bulb behind the larger shade.
    # The dimmer still drives the original strength, including on the lip.
    x, y, z = B.WALL_LIGHTS[i]
    left = i == 3
    g.nt.nodes['Map Range'].inputs['From Min'].default_value = .24 if left else .29

    # A pressed rectangular diffuser has rounded shoulders. Measure the
    # falloff across the whole shade in the unscaled fitting's coordinates,
    # including where the glass rolls onto the lip. The extra thickness
    # attenuates both the light inside and the return from the hall.
    xyz = g.node('TexCoord').outputs['Object']
    centre = (x, y + .003, z - .003) if left else (x, y, z - .001)
    local = g.vec('SUBTRACT', xyz, centre)
    w, h = (.159, .100) if left else (.151, .097)
    face = g.vec('MULTIPLY', local, (0., 1/w, 1/h))
    square = g.vec('MULTIPLY', face, face)
    r4 = g.node('VectorMath', [square, square], operation='DOT_PRODUCT').outputs['Value']
    trans = g.remap(g.math('POWER', r4, .75), 0., 1., 1., .026)
    if left:
        # The left shade has a centre strap. A thinner run of glass
        # along its seat softens the stripe when the bulb dims.
        lateral = g.channels(local)[1]
        distance = g.mul(g.add(lateral, -.014), 1/.014)
        peak = g.math('DIVIDE', .39, g.add(1., g.mul(distance, distance)))
        trans = g.mul(trans, g.add(.895, peak))
    bulb = gel.inputs[1].links[0].from_socket
    g.set(gel, 1, g.blend(1., bulb, trans, 'MULTIPLY'))
    albedo = g.p.inputs['Base Color'].default_value
    milk = tuple(c * (.90 if left else .955) for c in albedo[:3]) + (1.,)
    g.set(g.p, 'Base Color', g.blend(1., milk, trans, 'MULTIPLY'))
    hall.layout_shaders({'Opal': mat})

    # Leave the iron back tray and the gasket in place. Only the rim and
    # the forward retaining strips are part of the flanged glass shade.
    mesh = holder.data
    lip = len(mesh.materials)
    mesh.materials.append(mat)
    for poly in mesh.polygons:
        stock = mesh.materials[poly.material_index].name
        if stock in ('HALL_Rim', 'HALL_Soot') or (
                stock == 'HALL_Iron' and poly.center.x < x + .046):
            poly.material_index = lip


def _light(sc):
    # The two thin bounces come from the lit gallery rails and the tall
    # patch of sky behind the roof truss. Leave the air and the sun alone.
    import look
    sc.view_settings.exposure -= .478
    for name, factor in (('North_return', .44), ('High_return', .58),
                         ('Stair_return', .78), ('Board_return', 1.85)):
        lamp = bpy.data.objects.get('LOOK_' + name)
        if lamp and lamp.type == 'LIGHT':
            lamp.data.energy *= factor
    # Keep the opals' independent dimmer motion. Trim after the diffuser.
    for name, factors in (('TEAL_EMIT_Opal', (.86,)*3),
                          ('TEAL_EMIT_Backlight', (1.10,)*3),
                          ('HALL_EMIT_Opal_2', (1.67, 1.99, 2.82)),
                          ('HALL_EMIT_Opal_3', (1.29, 1.37, 1.42))):
        mat = bpy.data.materials.get(name)
        if mat and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.label == 'LOOK_Trim':
                    gel = node.inputs[2]
                    gel.default_value = tuple(c*k for c,k in zip(gel.default_value, factors)) + (1.,)

    # Rehang both complete fittings on the same east lining. A broad
    # return from the gallery lights just the umber wall behind her.
    for i, y, z, w, h in ((3, 5.63, 3.149, 1.78, 2.20),
                           (2, .716, 2.738, 1.70, 2.10)):
        _diffuser(i)
        scale = Vector((1., w, h))
        offset = Vector((14.15, y, z)) - scale * Vector(B.WALL_LIGHTS[i])
        for label in ('Lantern', 'Opal', 'Guard'):
            obj = bpy.data.objects.get('HALL_%s_%d' % (label, i))
            if obj:
                if label == 'Guard':
                    _guard_stock(obj.data, scale)
                obj.scale = scale
                obj.location = offset
    wall = _bounce('Lining', (4.75, 4.32, 3.26), (14.3, 4.30, 4.9),
                   2.8, 2.8, 153., (1., .794, .34), 135)
    wall.data.cycles.max_bounces = 0

    rail = _bounce('Rail', (2.27, 2.55, 2.20), (2.56, 1.21, 1.69),
                   .56, .19, 11.0, (1., .657, .377), 76)
    look._broken_return(rail.data)
    _bounce('Skylight', (4.24, 1.05, 2.82), (3.17, 1.07, 1.68),
            .8, .15, 12.4, (.56, .74, 1.), 72)
    _bounce('Bleachers', (3.05, 2.44, 1.58), (2.565, 1.23, 1.65),
            .15, .83, 2.1, (1., .72, .512), 55)
    lane = _bounce('Lane', (-2.32, 5.14, .26), (3.12, 1.07, 1.68),
                   .635, .265, 1.6, (1., .92, .83), 15)
    lane.visible_diffuse = False
    look._broken_return(lane.data)
    floor = _bounce('Floor', (2.10, 1.27, .24), (2.56, 1.21, 1.69),
                    .37, .09, 3.25, (1., .89, .738), 28)
    floor.visible_diffuse = False
    look._broken_return(floor.data)


def _lint():
    for name in ('LIFE_Floating lint', 'MOTION_Cotton fly'):
        mat = bpy.data.materials.get(name)
        if not mat or not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type in ('MIX_RGB', 'BSDF_DIFFUSE', 'BSDF_TRANSLUCENT'):
                for socket in node.inputs:
                    if socket.type == 'RGBA' and not socket.is_linked:
                        for channel in range(3):
                            socket.default_value[channel] *= .45


def apply():
    stage.restage(B)
    _meniscus()
    wear_teal.apply()
    sc = bpy.context.scene
    _camera(sc.camera)
    _light(sc)
    _lining()
    _lint()
    cap = sc.cycles.samples
    filmlook.quality(sc, 'close', threshold=.029)
    sc.cycles.samples = cap
    filmlook.motion_blur(sc, .5)
    sc.frame_set(sc.frame_start)
