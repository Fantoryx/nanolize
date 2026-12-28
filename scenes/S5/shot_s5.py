"""At the joint • global 279–336. The hand, her eyeline and the spur."""
from math import radians
import bpy
from mathutils import Euler, Quaternion, Vector, Matrix
import base as B
import craft
import filmlook


def marks():
    def join(i):
        return (i,*B.camera_at(B.gf(i)),0.)
    # Camera centre, bearing, elevation, focal length, follow focus,
    # diaphragm, and a clockwise bank with the twist of the raised hand.
    return [
        join(5), join(6), join(7),
        (10,-1.812,-1.335,1.004,-166.55,30.66,39.01,1.246,5.6,1.1),
        (14,-1.876,-1.378,1.018,-168.83,31.79,39.72,1.187,7.9,3.27),
        (20,-1.977,-1.431,1.029,-172.00,33.29,40.86,1.104,9.05,7.90),
        (25,-2.055,-1.471,1.032,-174.64,34.53,41.86,1.059,9.45,12.31),
        (30,-2.111,-1.492,1.032,-176.38,35.12,42.48,1.022,9.62,15.21),
        (37,-2.143,-1.490,1.029,-178.05,35.36,42.80,.980,9.80,15.03),
        (42,-2.116,-1.456,1.034,-177.26,33.72,42.67,.978,9.74,11.79),
        (46,-2.061,-1.409,1.045,-175.02,31.09,42.36,.972,9.30,7.36),
        (49,-2.015,-1.367,1.061,-173.88,27.48,41.99,.941,8.35,2.92),
        (51,-1.998,-1.343,1.082,-174.65,23.99,41.80,.905,6.22,.32),
        join(52), join(53), join(54)
    ]


def _camera(scene):
    # Sample one continuous curve, in metres, with full overlap on both joins.
    cam = scene.camera
    data = cam.data
    rail = marks()
    for frame in range(8, 52):
        x, y, z, az, el, lens, distance, stop, roll = B.at(rail, frame)
        cam.location = x, y, z
        nominal = Euler((radians(90 + el), 0., radians(-az)))
        rotation = nominal.to_matrix() @ Matrix.Rotation(radians(roll), 3, "Z")
        cam.rotation_euler = rotation.to_euler("XYZ", nominal)
        data.lens = lens
        data.dof.focus_distance = distance
        span = filmlook.dof(cam, 'close', fstop=stop)
        if frame in (15, 29, 36, 43):
            print('S5 field', frame, span)
        for k in ('location', 'rotation_euler'):
            cam.keyframe_insert(k, frame=frame)
        for k in ('lens', 'dof.focus_distance', 'dof.aperture_fstop'):
            data.keyframe_insert(k, frame=frame)
    B.linear(cam)
    B.linear(data)


def _light(scene):
    # A bright patch of west-facing lime, a reflected casement and the
    # lower sea-side parapet returning light to the raised forearm.
    # All stay fixed in world space.
    eye = (-2.022, -2.406, 1.568)
    lamps = []
    def area(name, pos, aim, size, color, energy, glossy=False):
        light = bpy.data.lights.new('S5_' + name, type='AREA')
        ob = bpy.data.objects.new(light.name, light)
        scene.collection.objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        light.shape = 'RECTANGLE'
        light.size, light.size_y = size
        light.color = color
        light.cycles.max_bounces = 0 if glossy else 1
        ob.visible_diffuse = not glossy
        ob.visible_glossy = name not in ('Plaster', 'Coping')
        lamps.append((light, energy, 0.))

    area('Plaster', (-3.48, -1.88, 2.31), eye,
         (1.22, 1.04), (1., .594, .176), 29.)
    area('Casement', (-3.01, -1.112, 2.93), eye,
         (.34, .42), (.86, .947, 1.), 19.4, True)
    area('Sea_wall', (-1.47, -2.695, 1.122), (-2.27, -2.27, 1.498),
         (1.62, 1.21), (1., .838, .795), 5.76)
    # The long lower return wraps the cheek. Keep a little of its
    # light on the western end of the coping, skimming the arm.
    area('Coping', (-1.964, -1.912, 1.117), (-2.654, -1.734, 1.155),
         (.93, .67), (.602, .812, 1.), 1.64)
    # Trim the general bounce under the western key. Preserve the common
    # exposure and the original lighting through the overlap on either end.
    for name, gain in [('Lime', .97), ('West_lime', .64), ('Enamel', .86),
                       ('Bay', .81), ('Sun', .89), ('Window', .105),
                       ('Jug', .31), ('Casement', .22), ('Balcony', .46)]:
        lamp = bpy.data.objects.get('LOOK_' + name)
        if lamp and lamp.type == 'LIGHT':
            lamps.append((lamp.data, lamp.data.energy * gain, lamp.data.energy))
    sky = scene.world.node_tree.nodes.get('LOOK_Sky_print') if scene.world and scene.world.use_nodes else None
    ev = scene.view_settings.exposure
    sun = bpy.data.objects.get('LOOK_Sun')
    diameter = sun.data.angle if sun else 0.
    for frame in range(6, 57):
        w = B.ease(frame, 7, 21) * B.ease(frame, 52, 39)
        if sun:
            # Soften the edge on the cheek as the pick comes into view.
            soft = B.ease(frame,6,16)*B.ease(frame,56,49)
            sun.data.angle = diameter + soft * (radians(12.5) - diameter)
            sun.data.keyframe_insert('angle',frame=frame)
        if frame>=54:
            continue
        if sky:
            # Sum to the identical direct print at every shutter sample.
            sky.inputs[1].default_value = -.36 + .395 * w
            sky.inputs[2].default_value = 1. - .395 * w
            for socket in (sky.inputs[1], sky.inputs[2]):
                socket.keyframe_insert('default_value', frame=frame)
        for light, peak, initial in lamps:
            light.energy = initial + w * (peak - initial)
            light.keyframe_insert('energy', frame=frame)
        scene.view_settings.exposure = ev - .234 * w
        scene.keyframe_insert('view_settings.exposure', frame=frame)
    for light, _, _ in lamps:
        B.linear(light)


def _reach():
    """Open the left elbow a little on screen without disturbing the grasp.

    Swing the arm about the line shoulder to wrist. Work in the coordinate
    system of the posed humerus. Split the twist between the two segments
    and undo it at the wrist so its complete transform stays the same.
    """
    actor = bpy.data.objects.get('TEAL_Lucia')
    if actor is None or actor.type != 'ARMATURE':
        return
    bones = actor.pose.bones
    chain = [bones.get(n+'.L') for n in
             ('upperarm01','upperarm02','lowerarm01','lowerarm02','wrist')]
    if not all(chain) or not all(b.parent == a for a,b in zip(chain, chain[1:])):
        return
    curves = {(c.data_path,c.array_index):c for c in craft.curves(actor)}
    tracks = [[curves.get((b.path_from_id('rotation_quaternion'),i))
               for i in range(4)] for b in chain]
    if not all(all(row) for row in tracks):
        return
    offsets = [a.bone.matrix_local.inverted() @ b.bone.matrix_local
               for a,b in zip(chain, chain[1:])]
    # Solve the shutter positions against the original rotations too. The
    # wrist turns rapidly on release, so counter-rotation and interpolation
    # do not commute. Collect all samples before changing any of the curves.
    edits = []
    for k in range(29, 208):
        f = k / 4.0
        swivel = B.at([(7,0.), (10,-11.), (14,-43.), (18,-49.),
                        (23,-45.), (29,-54.), (34,-59.), (39,-51.),
                        (43,-46.), (47,-26.), (52,0.)], f)[0]
        q = [Quaternion([c.evaluate(f) for c in row]).normalized() for row in tracks]
        mats = [Matrix.Identity(4)]
        for off, rot in zip(offsets, q[1:]):
            mats.append(mats[-1] @ off @ rot.to_matrix().to_4x4())
        elbow, wrist = mats[2].translation, mats[4].translation
        sweep = Quaternion(wrist, radians(swivel))
        up = elbow.rotation_difference(sweep @ elbow).slerp(sweep, .28)
        fore = wrist - elbow
        down = fore.rotation_difference(sweep @ fore).slerp(sweep, .28)
        for j, extra in ((0, up), (2, up.inverted() @ down), (4, down.inverted())):
            ref = mats[j].to_quaternion()
            delta = ref.inverted() @ extra @ ref
            turn = (q[j] @ delta).normalized()
            if q[j].dot(turn) < 0:
                turn.negate()
            for c, value in zip(tracks[j], turn):
                edits.append((c, f, value))
    for c, f, value in edits:
        c.keyframe_points.insert(f, value, options={'FAST'}).interpolation = 'LINEAR'
    for j in (0,2,4):
        for c in tracks[j]:
            c.update()


def _thumb():
    # Round the folded joint, leaving the distal pad and nail alone.
    # The pear pressure constraint sees the finished surface.
    ob = bpy.data.objects.get('TEAL_Lucia.body')
    if not ob or not ob.modifiers.get('TEAL_Close_detail'):
        return
    src = [ob.vertex_groups['finger1-%d.L'%n].index for n in (1,2)]
    g = ob.vertex_groups.new(name='S5_thumb')
    for v in ob.data.vertices:
        w = sum(a.weight for a in v.groups if a.group in src)
        if w > .01:
            g.add([v.index], min(1.,w*1.25), 'REPLACE')
    smooth = ob.modifiers.new('S5_Thenar','SMOOTH')
    smooth.vertex_group = g.name
    smooth.iterations = 3
    ob.modifiers.move(len(ob.modifiers)-1, ob.modifiers.find('TEAL_Close_detail'))
    for f, value in [(7,0.), (15,.83), (43,.83), (52,0.)]:
        smooth.factor = value
        smooth.keyframe_insert('factor',frame=f)


def _leaves():
    # Turn the two lower blades in the pull, retaining their own breeze,
    # spring motion and the connection of each petiole to the spur.
    for idx,ang in [(2,(17,4,2)),(0,(24,3,-6))]:
        ob = bpy.data.objects.get('TREE_Spur_leaf_2_0%d'%idx)
        if not ob:
            continue
        track = sorted([c for c in craft.curves(ob) if c.data_path=='rotation_quaternion'],
                       key=lambda c:c.array_index)
        if len(track)!=4:
            continue
        edits = []
        for f in range(8,52):
            fac = B.ease(f,7,27)*B.ease(f,52,37)
            q = Quaternion([c.evaluate(f) for c in track]).normalized()
            edits.append((f,q@Euler(tuple(radians(a*fac) for a in ang)).to_quaternion()))
        for f,q in edits:
            for c,v in zip(track,q):
                c.keyframe_points.insert(f,v,options={'FAST'}).interpolation='LINEAR'
        for c in track:
            c.update()


def _sleeve():
    # Finer evaluation of the raised cloth and piping in the close view.
    sleeve = bpy.data.objects.get('TEAL_Flutter_L')
    fine = sleeve.modifiers.get('Laundered') if sleeve else None
    if fine and fine.type == 'SUBSURF':
        fine.render_levels = max(fine.render_levels, 2)


def _gaze_time(f):
    # Keep looking at the fruit until it starts its descent. Lead with
    # the eyes into the tilt and rejoin the board eyeline above the frame.
    return B.at([(43,43), (45,45), (49,46.6), (51,47.46),
                 (53,48.8), (55,55), (56,56)], f)[0]


def _follow():
    actor = bpy.data.objects.get('TEAL_Lucia')
    if not actor:
        return
    # Small changes about the atlanto-occipital joint. The eyes keep
    # their mark while the chin tips up, then follow the load down.
    marks = [(7,0,0,0), (14,-2.3,1.4,-.6), (19,-5.2,-1.3,-1.3),
             (27,-8.3,3.5,.6), (31,-7.2,3.1,.9), (36,-4.4,.9,.1),
             (39,-4.9,4.,-.6), (42,-5.,2.,-.4), (46,-2.4,3.2,.1),
             (50,.5,5.2,.6), (54,0,0,0)]
    curves = {(c.data_path,c.array_index): c for c in craft.curves(actor)}
    for name in ('head','eye.R','eye.L'):
        bone = actor.pose.bones[name]
        basis = bone.bone.matrix_local.to_quaternion()
        path = bone.path_from_id('rotation_quaternion')
        track = [curves[(path,j)] for j in range(4)]
        edits = []
        for f in range(8,55):
            yaw,nod,bank = B.at(marks, f)
            turn = Euler((radians(nod),radians(bank),radians(yaw))).to_quaternion()
            head = name == 'head'
            t = f if head or f <= 44 else _gaze_time(f)
            src = Quaternion([c.evaluate(t) for c in track]).normalized()
            if head:
                q = src @ (basis.inverted() @ turn @ basis)
            else:
                q = (basis.inverted() @ turn.inverted() @ basis) @ src
            edits.append((f,q.normalized()))
        for f,q in edits:
            for c,v in zip(track,q):
                c.keyframe_points.insert(f,v,options={'FAST'}).interpolation='LINEAR'
        for c in track:
            c.update()


def _reaction():
    # Let her follow the four-frame drop with open eyes. Animate the
    # margins and the lashes from the very same pulse as the lids.
    for part in ('body', 'lashes', 'teeth', 'tongue'):
        ob = bpy.data.objects.get('TEAL_Lucia.' + part)
        keys = ob.data.shape_keys if ob else None
        if not keys or not keys.animation_data:
            continue
        for curve in craft.curves(keys):
            name = curve.data_path.split('"')[1]
            if name.startswith('eyeLook'):
                look = {f:curve.evaluate(_gaze_time(f)) for f in range(45,55)}
                for k in curve.keyframe_points:
                    if k.co.x in look:
                        k.co.y = look[k.co.x]
                curve.update()
                continue
            for k in curve.keyframe_points:
                f, val = k.co
                if not 8 <= f < 52:
                    continue
                bloom = B.ease(f, 36, 44) * B.ease(f, 52, 47)
                effort = B.ease(f, 14, 27) * B.ease(f, 36, 31)
                if name.startswith('eyeBlink'):
                    val = B.ease(f, 40, 41.86) - B.ease(f, 43, 45.65)
                elif name.startswith('eyeWide'):
                    val += .15 * B.ease(f, 36, 38) * B.ease(f, 41, 39)
                    val += .13 * B.ease(f, 43, 45) * B.ease(f, 52, 49)
                elif name.startswith('mouthSmile'):
                    # A hint of amusement on the near side, followed by
                    # a softer symmetric stretch as the weight comes off.
                    val *= 1. - .13 * bloom
                    val += (.072 if name.endswith('Right') else .024)*effort
                elif name.startswith('cheekSquint'):
                    val += .06 * effort + .067 * B.ease(f, 37, 41)*B.ease(f, 48, 43)
                elif name.startswith(('mouthUpperUp','mouthLowerDown','jawOpen')):
                    val *= 1. - .14 * bloom
                else:
                    continue
                k.co[1] = val
            curve.update()


def _close_detail():
    # Carry the fine mesh beyond the chin and the picking thumb. A boundary
    # through the bent knuckle made a point there. Put the two transitions
    # under the collar and inside the left sleeve instead.
    ob = bpy.data.objects.get('TEAL_Lucia.body')
    if not ob or not ob.modifiers.get('TEAL_Close_detail'):
        return
    import numpy as np
    mesh = ob.data
    detail, ends, seam = [mesh.attributes['TEAL_'+s] for s in ('Detail','Ends','Selvage')]
    xyz = np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',xyz.ravel())
    faces = np.array([p.vertices[:] for p in mesh.polygons])
    x,y,z = xyz[faces].mean(axis=1).T
    level = np.empty(len(faces),np.float32)
    detail.data.foreach_get('value',level)
    level[((z>1.317) & (abs(x)<.148)) | ((x>.192) & (z>.91))] = 2
    low = np.full(len(xyz),2,np.float32)
    high = np.zeros_like(low)
    np.minimum.at(low,faces,level[:,None])
    np.maximum.at(high,faces,level[:,None])
    boundary = (low<high)
    edges = np.empty((len(mesh.edges),2),np.int32)
    mesh.edges.foreach_get('vertices',edges.ravel())
    detail.data.foreach_set('value',level)
    ends.data.foreach_set('value',boundary.astype(np.float32))
    seam.data.foreach_set('value',boundary[edges].all(1).astype(np.float32))
    mesh.update()


def _complexion(scene):
    # In broad sunlight let rough and polished patches break up the
    # specular lobe. Reuse the existing 46/m rest-space complexion field.
    skin = bpy.data.materials.get('TEAL_Lucia.skin')
    if skin:
        tree = skin.node_tree
        tan = next((n for n in tree.nodes if n.type=='TEX_NOISE' and
                    abs(n.inputs['Scale'].default_value - 46.)<.01),None)
        bs = tree.nodes.get('Principled BSDF')
        if tan and bs and bs.inputs['Roughness'].is_linked:
            rough = bs.inputs['Roughness']
            old = rough.links[0].from_socket
            v = tree.nodes.new('ShaderNodeMapRange')
            v.label = 'S5 • Variation across tanned skin'
            v.location = -200,-1150
            for inp,num in zip(list(v.inputs)[1:5], (.29,.71,.85,1.15)):
                inp.default_value = num
            tree.links.new(tan.outputs['Fac'], v.inputs[0])
            m = tree.nodes.new('ShaderNodeMath')
            m.operation = 'MULTIPLY'
            m.location = 50,-1150
            tree.links.new(old,m.inputs[0])
            tree.links.new(v.outputs[0],m.inputs[1])
            tree.links.new(m.outputs[0],rough)
    # The grain is added downstream of denoising. Keep its size and clock.
    grain = scene.node_tree.nodes.get('FILM_lens_grain') if scene.use_nodes else None
    if grain:
        grain.inputs[0].default_value = .54


def apply():
    import shot_s5_castpear, shot_s5_castgreen, shot_s5_castblue
    import shot_s5_spur, shot_s5_evening, shot_s5_pick
    shot_s5_castpear.apply()
    shot_s5_castgreen.apply()
    scene = bpy.context.scene
    samples = scene.cycles.samples
    filmlook.quality(scene, 'close', threshold=.024)
    scene.cycles.samples = samples
    scene.cycles.adaptive_min_samples = 16
    # The last frame holds her head and the arm against open sky.
    # Spend the budget on the visible skin, eyes and fine hair. Keep
    # the same diffuse return, cut the longest mixed paths.
    scene.cycles.max_bounces = 4
    scene.cycles.glossy_bounces = 2
    # Preserve the common centred half-frame shutter. Feather both ends
    # of its transmission curve to retain detail in fast vertical travel.
    response = scene.render.motion_blur_shutter_curve
    curve = response.curves[0]
    for p in (curve.points[0],curve.points[-1]):
        p.location[1] = .035
    for t in (.25,.75):
        curve.points.new(t,.37)
    for p in curve.points:
        p.handle_type = 'AUTO_CLAMPED'
    response.update()
    _camera(scene)
    _light(scene)
    _reach()
    _thumb()
    _leaves()
    _sleeve()
    _follow()
    _reaction()
    _close_detail()
    _complexion(scene)
    shot_s5_pick.apply(scene)
    shot_s5_spur.apply()
    shot_s5_evening.apply(scene)
    shot_s5_castblue.apply()
    scene.frame_set(1)
