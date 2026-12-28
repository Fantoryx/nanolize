"""The number looks back. S1 is a continuous dolly, photographed at 24 fps."""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector as V
import base as B
import craft
import filmlook
import tremble
import shot_s1_visor as visor
import shot_s1_wear_red as wear_red

PRIME, STOP = 93., 4.

# Transverse shaft relative to collar. Keep the drive centred on the fork.
_PIN = V(B.HEAD_PIVOT)
_AXLE = V(B.HEAD[B.RED]) - V(B.NECK[B.RED]) + _PIN

# The hips come forward over the planted feet as the trunk straightens.
# The upper shaft thus rises almost vertically, keeping 09 in the pull.
_LOAD = (
    (1, -3.946, -.681, .858, 0, 3, 21, 0, 0),
    (5, -3.930, -.680, .860, 0, 3, 19.8, 0, 0),
    (9, -3.890, -.678, .865, 0, 3, 16.8, 0, 0),
    (13, -3.838, -.675, .872, 0, 3, 13, 0, 0),
    (17, -3.787, -.672, .878, 0, 3, 9.3, 0, 0),
    (21, -3.750, -.671, .883, 0, 3, 6.7, 0, 0),
    (24, -3.74, -.67, .884, 0, 3, 6, 0, 0),
)

# Angles in the frame of the straightened chest. A small roll on the
# upward stroke unwinds as the head comes back from its upper stop.
_TURN = (
    (-3, -10.45, 48.6, -10.8), (12, -10.2, 48.7, -11.0),
    (20, -7.6, 52.4, -12.7), (22, -6.8, 52.6, -12.8),
    (24, -5.0, 43.13, -9.6), (25, -3.4, 33, -6.0), (26, -1.4, 20.59, -1.8),
    (28, 1.6, -3.90, 3.4), (29, 2.4, -9, 3.0), (32, 2.2, -5, -2.0),
    (34, 2.3, -6, -3.2), (37, 2.9, -7, -3.4),
    (43.5, 5.3, -8.7, -3.9), (48.6, 6.7, -5.9, -4.9), (52, 7, -6.3, -4.7),
)

# Position, mark on the x = -3.6 plane, bank. Stay in motion through
# the cut. The opening rise leads the tilt by a fraction of a second.
_RAIL = (
    (-2, -1.049, -1.181, 1.748, -.649, 1.736, 1.4),
    (1, -1.077, -1.176, 1.755, -.646, 1.737, 1.2),
    (5, -1.118, -1.168, 1.772, -.637, 1.741, .9),
    (9, -1.167, -1.159, 1.800, -.620, 1.746, .5),
    (13, -1.230, -1.148, 1.836, -.603, 1.748, .1),
    (17, -1.312, -1.132, 1.877, -.594, 1.750, -.5),
    (20, -1.386, -1.118, 1.907, -.597, 1.757, -1.1),
    (23, -1.462, -1.104, 1.933, -.603, 1.774, -1.65),
    (26, -1.532, -1.091, 1.953, -.609, 1.807, -2.2),
    (29, -1.605, -1.071, 1.970, -.609, 1.838, -2.65),
    (33, -1.710, -1.032, 1.983, -.600, 1.838, -3.2),
    (38, -1.846, -.972, 1.994, -.588, 1.831, -3.7),
    (44, -2.005, -.900, 2.002, -.570, 1.819, -3.95),
    (50, -2.150, -.835, 2.006, -.557, 1.812, -4),
    (53, -2.219, -.803, 2.008, -.5515, 1.8105, -4),
    (56, -2.287, -.772, 2.010, -.546, 1.809, -4),
)


def _trunnion(body, f, play, tick):
    _, r = body['CHEST']
    n, _ = body['NECK']
    yaw, pitch, bank = B.pchip(_TURN, f)
    # One continuous acceleration into the lift. The skew vanishes with
    # its slope at both stops and puts 50° at 23 and 33° at 25.
    if 22 < f < 29:
        u = (f-22.) / 7.
        pitch = B.mix(52.6,-9.,B.smooth(u)) + (u*(1.-u))**2*(42.535+81.4625*u)
    # Slight servo play after take-up, always about the real pivot.
    slack = .48 * B.ramp(f, 1, 10)
    yaw += slack * play['yaw'][tick]
    pitch += slack * play['pitch'][tick]
    bank += slack * play['roll'][tick]
    fork = r @ B.rot(yaw)
    gaze = B.rot(3,6) @ B.rot(yaw,pitch,bank)
    body['HEAD'] = (n + fork @ _AXLE - gaze @ _PIN, gaze)
    body['NECK'] = (n, fork)


def _dolly(f,h,r):
    x,y,z,u,v,bank = B.pchip(_RAIL, f)
    p = V((x,y,z))
    mark = V((-3.6,u,v))
    q = (mark-p).to_track_quat('-Z','Y') @ Quaternion((0,0,1),math.radians(bank))

    # Follow the paint to the latch, then find the wires over the lamps.
    axis = q @ (-B.Z)
    crown = (r @ V((.039,0,.13))).dot(axis)
    eyes = (r @ V((.150,0,-.013))).dot(axis)
    rack = B.ramp(f, 23.9,27.6)
    corner = .029*math.exp(-.5*((f-25.4)/.92)**2)
    return p,q,(h-p).dot(axis)+B.mix(crown,eyes,rack)-corner


def _poses():
    length = B.LENGTHS['S1']
    play = tremble.channels(length+2, seed=925, preset='mount')
    poses = {}
    original = B.ROOTS[B.RED]
    try:
        B.ROOTS[B.RED] = _LOAD + original[1:]
        for fn in (B._seconds, B._transitions, B._hands, B._roll):
            fn.cache_clear()
        for tick in range(4*(length+1)+1):
            f = tick*.25
            body = B.pose(B.RED, B.story('S1',f))
            _trunnion(body, f, play, tick)
            poses[f] = body
    finally:
        B.ROOTS[B.RED] = original
        for fn in (B._seconds, B._transitions, B._hands, B._roll):
            fn.cache_clear()
    return poses


def _move(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    data.dof.focus_object = None
    data.lens = PRIME
    poses = _poses()
    for k in poses[0]:
        mount = B.anchor(B.RED, k)
        mount.animation_data_clear()
        B.keyposes(mount, ((f, *body[k]) for f,body in poses.items()))

    # A corner of each shoulder can enter the overscan at the bottom.
    for side, sign in (('R',-1), ('L',1)):
        tilt = bpy.data.objects.get('ARMS_Tilt_' + side)
        if tilt is None:
            continue
        import region_arms
        tilt.animation_data_clear()
        keys = []
        for f,body in poses.items():
            q = body['CHEST'][1]
            u = body['UPPER_'+side][1]
            d = q.inverted() @ u @ -B.Z
            turn = region_arms.shell_frame(side,sign,d,B.story('S1',f))
            keys.append((f, (0.,0.,0.), u.inverted() @ q @ turn))
        B.keyposes(tilt, keys)

    path = []
    for f,body in poses.items():
        p,q,focus = _dolly(f,*body['HEAD'])
        path.append((f,p,q))
        data.dof.focus_distance = focus
        data.dof.keyframe_insert('focus_distance',frame=f)
    B.keyposes(cam,path)
    B.linear(data)
    filmlook.dof(cam,'close',fstop=STOP)
    tremble.bake(cam, B.LENGTHS['S1'], seed=193, preset='mount', peak_px=2.8,
                 envelope=lambda f:B.ramp(f,1,10))

    # The nearer hinge touches its rubber stop first. Limit the swing to 62
    # degrees for clearance at the base. The second hinge trails by 12 ms.
    stops = (
        (-2,44.,34.5), (13,44.,34.5), (19.5,45.,35.), (22.3,55.2,49.7),
        (24.1,62.,58.6), (25.1,61.2,61.6), (27.5,55.2,55.8),
        (30.6,61.8,61.55), (32.8,58.0,58.9), (35.6,60.2,61.25),
        (38.4,59.6,60.9), (45.3,61.,61.65), (47.5,60.5,61.35), (51.5,61.,61.8)
    )
    stops = tuple((f+2 if 19.5 <= f <= 47.5 else f, a, b) for f,a,b in stops)
    for i,side in enumerate(('R','L')):
        hinge = bpy.data.objects.get('RED_Crown_Hinge.' + side)
        if hinge is None:
            continue
        for fc in craft.curves(hinge):
            if fc.data_path == 'rotation_euler' and fc.array_index == 0:
                for k in fc.keyframe_points:
                    t = B.story('S1', k.co.x)
                    k.co.y = math.radians(B.track(stops, t - i*.012)[i]) * (1-2*i)
                fc.update()


def _return(label,p,toward,w,h,watts,tint,spread,along=None):
    name = 'S1_' + label
    d = bpy.data.lights.new(name,'AREA')
    d.shape = 'RECTANGLE'
    d.size, d.size_y = w,h
    d.energy, d.color = watts,tint
    d.spread = math.radians(spread)
    d.cycles.max_bounces = 1
    o = bpy.data.objects.new(name,d)
    B.collection('S1').objects.link(o)
    o.visible_volume_scatter = False
    o.location = p
    z = (V(p)-V(toward)).normalized()
    if along is None:
        o.rotation_euler = (-z).to_track_quat('-Z','Y').to_euler()
    else:
        # Choose the direction of the long edge in the plane of the strip.
        y = z.cross(V(along)).normalized()
        o.rotation_euler = Matrix((y.cross(z),y,z)).transposed().to_euler()
    return d


def _lamps(sc):
    sc.view_settings.exposure -= .345
    for name, gain in (('LOOK_North_return',1.01), ('LOOK_End_return',1.93),
                       ('LOOK_Stair_return',.72), ('LOOK_High_return',.68),
                       ('LOOK_Sun',.585)):
        light = sc.objects.get(name)
        if light and light.type == 'LIGHT':
            light.data.energy *= gain

    end = sc.objects.get('LOOK_End_return')
    if end and end.type == 'LIGHT':
        end.data.color = (.442,.698,1.)

    # Fixed in hall space. The casting gets its own neutral return below.
    _return('Lintel',(-4.53,-2.41,2.29),(-3.56,-.68,1.85),
            .68,.104,1.14,(.49,.765,1.),10)
    # The caged opal lights the wall. Copy its keyed filament power so this
    # return follows the dip even when frames are rendered out of order.
    opal = _return('Opal_spill',(-13.27,3.82,1.22),(-14.30,3.76,1.13),
                   .32,.235,4.65,(1.,.51,.165),120)
    bulb = bpy.data.materials.get('HALL_EMIT_Opal_0')
    if bulb and bulb.use_nodes:
        for fc in craft.curves(bulb.node_tree):
            if 'default_value' not in fc.data_path:
                continue
            full = max(k.co.y for k in fc.keyframe_points)
            gain = opal.energy / full if full>0 else 0.
            for k in fc.keyframe_points:
                opal.energy = gain*k.co.y
                opal.keyframe_insert('energy', frame=k.co.x)
            B.linear(opal)
            break
    _return('Reveal',(-2.75,.135,3.07),(-3.46,-.541,1.810),
            .298,.076,.48,(.91,.84,.71),5.6,(.5,-.2,-.93))
    _return('Boards',(-2.,-1.72,.24),(-3.5,-.65,1.75),
            1.45,.49,15.,(.75,.90,.84),150)

    # Preserve the practical wall lamp's original trim.
    mat = bpy.data.materials.get('HALL_EMIT_Opal_0')
    if mat and mat.use_nodes:
        for node in mat.node_tree.nodes:
            if node.label == 'LOOK_Trim' and node.type == 'MIX_RGB':
                s = node.inputs[2]
                gain = (1.95,2.55,1.92)
                s.default_value = tuple(v*g for v,g in zip(s.default_value,gain))+(1.,)


def _red_returns(sc):
    # Keep each original source for the hall, air and motes. The neutral
    # returns on RED retain the broken pane pattern and narrow lintel.
    parts = [bpy.data.collections[n] for n in ('RED', 'ARMS', 'CORE')
             if n in bpy.data.collections]
    if not parts:
        return
    body = bpy.data.collections.new('S1_Red_receivers')
    hall = bpy.data.collections.new('S1_Other_receivers')
    for part in parts:
        body.children.link(part)
        hall.children.link(part)
    for child in hall.collection_children:
        child.light_linking.link_state = 'EXCLUDE'
    # North and lintel reach the cheek but miss the bowed plate. Trim
    # the direct sun and the broad glint beside the 9 separately. The
    # high window reaches the rivets after the head shades the guard.
    for name, gain in (('LOOK_North_return', .90), ('S1_Lintel', .90),
                       ('LOOK_Sun', .52), ('S1_Reveal', .12),
                       ('LOOK_High_return', 3.)):
        lamp = sc.objects.get(name)
        if lamp is None:
            continue
        own = lamp.copy()
        own.data = lamp.data.copy()
        own.name = own.data.name = name + '_for_RED'
        lamp.users_collection[0].objects.link(own)
        own.data.color = (1., 1., 1.)
        own.data.energy *= gain
        own.light_linking.receiver_collection = body
        lamp.light_linking.receiver_collection = hall


def _wash_falloff(nt, socket, axis, start, end, tint, mode):
    """Let the cool reflected colour fall away across a surface in the hall."""
    x,y = socket.node.location
    p = nt.nodes.new('ShaderNodeNewGeometry')
    p.location = (x-910, y-570)
    coords = nt.nodes.new('ShaderNodeSeparateXYZ')
    coords.location = (x-705, y-570)
    fac = nt.nodes.new('ShaderNodeMapRange')
    fac.location = (x-523, y-570)
    fac.interpolation_type = 'SMOOTHSTEP'
    fac.inputs[1].default_value = start
    fac.inputs[2].default_value = end
    nt.links.new(p.outputs['Position'], coords.inputs[0])
    nt.links.new(coords.outputs[axis], fac.inputs[0])
    mix = nt.nodes.new('ShaderNodeMixRGB')
    mix.location = (x-262, y-570)
    mix.blend_type = mode
    nt.links.new(fac.outputs[0], mix.inputs[0])
    if socket.is_linked:
        nt.links.new(socket.links[0].from_socket, mix.inputs[1])
    else:
        mix.inputs[1].default_value = socket.default_value
    mix.inputs[2].default_value = tint
    nt.links.new(mix.outputs[0], socket)


def _wall():
    # Bring in some bounced skylight on the wall behind RED. Flag it
    # off the metal, the hanging strap and the practical opal itself.
    from region_red_finish import colour
    wash_light = _return('West_return',(-10.56,.98,2.89),(-14.3,.90,1.98),
                         7.60,4.92,333.,(.69,.87,1.),28.,(0,1,0))
    west = bpy.data.collections.new('S1_West')
    bpy.data.objects[wash_light.name].light_linking.receiver_collection = west

    # Compress the relief about the face of the west wall. These meshes
    # carry their vertices in hall coordinates. Include the projecting
    # wind sheet and clips that cast a line over the first transom.
    relief = ('Flutes_Cold', 'Transoms_Cold', 'Kicklining_Cold',
              'Clip_angles_Cold', 'Deep_returns_Cold', 'Radiator_guard_West',
              'Radiator_rails_West', 'Register_West', 'Wind_panel_sheets',
              'Wind_panel_clips')
    # Same reflected daylight down to the foot of the wall. Let the
    # uncompressed skirting and cove turn away from it naturally.
    copies = {}
    for name in ('End_wall_Cold', 'End_shear_panel', 'Skirting', 'Cove') + relief:
        obj = bpy.data.objects.get('HALL_'+name)
        if obj is None:
            continue
        if name in relief:
            obj.scale.x = .05
            obj.location.x = -13.585
        west.objects.link(obj)
        for slot in obj.material_slots:
            old = slot.material
            if old not in copies:
                m = old.copy()
                m.name = 'S1_'+old.name
                nt = m.node_tree
                out = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
                surface = out.inputs['Surface']
                wash = nt.nodes.new('ShaderNodeBsdfDiffuse')
                wash.inputs[0].default_value = colour('192325')
                wash.inputs['Roughness'].default_value = .68
                wash.location = (300,-120)
                mix = nt.nodes.new('ShaderNodeMixShader')
                mix.inputs[0].default_value = .984
                mix.location = (555,170)
                out.location = (795,170)
                nt.links.new(surface.links[0].from_socket,mix.inputs[1])
                nt.links.new(wash.outputs[0],mix.inputs[2])
                nt.links.new(mix.outputs[0],surface)
                copies[old] = m
            slot.material = copies[old]

    # In the last third of the push the foot of the wall comes into frame.
    # Carry its cool tone onto the distant apron. Leave the court, the wax
    # highlights and all of the reflections alone.
    lacquer = bpy.data.materials.get('FLOOR_Hall lacquer')
    p = craft.principled(lacquer) if lacquer else None
    if p:
        _wash_falloff(lacquer.node_tree, p.inputs['Base Color'], 'X', -9., -10.4,
                      (.54,1.06,1.67,1.), 'MULTIPLY')


def _lamp_lip():
    # Keep the folded nickel lip distinct from the discharge it catches.
    # Dull the pits in the existing metal finish. The raised areas still glint.
    mat = bpy.data.materials.get('RED_Polished return')
    if mat is None or not mat.use_nodes:
        return
    p = craft.principled(mat)
    nt = mat.node_tree
    pits = next((n for n in nt.nodes if n.type=='TEX_NOISE'),None)
    if not p or not pits or not p.inputs['Base Color'].is_linked:
        return
    source = p.inputs['Base Color'].links[0].from_socket
    scale = nt.nodes.new('ShaderNodeMapRange')
    scale.location = (-680,-670)
    scale.interpolation_type = 'SMOOTHSTEP'
    for i,value in enumerate((.292,.608,.262,.064),1):
        scale.inputs[i].default_value = value
    nt.links.new(pits.outputs['Fac'],scale.inputs[0])
    patina = nt.nodes.new('ShaderNodeMixRGB')
    patina.location = (-324,-625)
    patina.blend_type = 'MULTIPLY'
    patina.inputs[0].default_value = 1.
    nt.links.new(source,patina.inputs[1])
    nt.links.new(scale.outputs[0],patina.inputs[2])
    nt.links.new(patina.outputs[0],p.inputs['Base Color'])
    rough = p.inputs['Roughness']
    if rough.is_linked:
        plus = rough.links[0].from_node
        if plus.type=='MATH' and plus.operation=='ADD' and not plus.inputs[0].is_linked:
            plus.inputs[0].default_value = .210


def _glass(sc):
    if not sc.use_nodes:
        return
    filmlook.lens(sc, grain=.035, grain_size=1.17, chroma=.21,
                  halation=.315,softness=0.,chromatic=.00095,distortion=0.,vignette=.245)
    nt = sc.node_tree
    glare = nt.nodes.get('FILM_lens_halation')
    if glare:
        glare.inputs['Tint'].default_value = (1.,.66,.44,1.)
        glare.inputs['Threshold'].default_value = 1.05

    # Give the kit grain a floor in the shadows. Bias only the signal
    # multiplied by the grain, then restore the original black level.
    grain = nt.nodes.get('FILM_lens_grain')
    if grain and grain.inputs[1].is_linked and grain.outputs[0].is_linked:
        src = grain.inputs[1].links[0].from_socket
        dst = grain.outputs[0].links[0].to_socket
        x,y = grain.location
        bias = .020
        up = filmlook._mix(nt,'FILM_lens_toe','ADD',src,bias,x=x-180,y=y)
        down = filmlook._mix(nt,'FILM_lens_black','SUBTRACT',grain.outputs[0],bias,x=x+25,y=y-170)
        nt.links.new(up,grain.inputs[1])
        nt.links.new(down,dst)


def apply():
    sc = bpy.context.scene
    _move(sc.camera)
    _lamps(sc)
    _wall()
    visor.wake()
    _lamp_lip()
    wear_red.apply()
    # The spring guides have shape keys, so the common finish skips them.
    # Their end blocks share the moving plate's original slot layout.
    guides = sc.objects.get('RED_Face_Brow_Guides')
    if guides:
        i = guides.material_slots.find('RED_Kiln red')
        if i >= 0:
            guides.material_slots[i].material = sc.objects['RED_Face_Brow'].material_slots[i].material
    _red_returns(sc)
    _glass(sc)
    samples = sc.cycles.samples
    filmlook.quality(sc,'close',threshold=.032)
    sc.cycles.samples = samples
    filmlook.motion_blur(sc)
    sc.frame_set(1)
