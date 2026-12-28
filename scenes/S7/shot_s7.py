"""S7 · The catch. Follow the dipping edge and settle level with the fruit."""
from math import radians
import numpy as np


def _spline(start, end, incoming, outgoing, marks, lo=7, hi=128):
    """Clamped cubic through the operator's marks, matching the velocity on either join."""
    keys = np.asarray([(lo, *start), *marks, (hi, *end)], dtype=float)
    time, v = keys[:, 0], keys[:, 1:]
    h = np.diff(time)
    slopes = np.diff(v, axis=0) / h[:, None]
    # Solve for the second derivatives. All channels share the same break times.
    m = np.diag(2 * (np.r_[h, 0] + np.r_[0, h])) + np.diag(h, 1) + np.diag(h, -1)
    rhs = np.vstack((slopes[0] - incoming, np.diff(slopes, axis=0), outgoing - slopes[-1]))
    a = np.linalg.solve(m, 6*rhs)
    f = np.arange(lo+1, hi)
    i = np.searchsorted(time, f) - 1
    t = ((f-time[i])/h[i])[:, None]
    u = 1-t
    return u*v[i] + t*v[i+1] + h[i,None]**2/6 * ((u**3-u)*a[i] + (t**3-t)*a[i+1])


def rail(lead):
    """Rows for local frames 0…135. Use the intact shared rail on both shutter handles."""
    work = np.array(lead, dtype=float)
    work[:, 3] += 180   # heading in degrees west of south
    def pass_at(section, marks):
        v = work[:, section]
        v[8:128] = _spline(v[7], v[128], v[7]-v[6], v[129]-v[128], marks)

    # Shoulder and glass first. Move ahead of the pear to look back into the catch.
    # Get far enough west to see fingers at the back as she trades rim for foot.
    # Look obliquely along his forearm to separate the sitter from the contact.
    # Unwind with his turn, then join the shared pan at its incoming speed.
    pass_at(slice(0, 3), [
        (14, -2.208, -0.66, 1.329),
        (21, -2.388, -0.613, 1.36),
        (33, -2.92, -0.53, 1.426),
        (41, -3.349, -0.673, 1.473),
        (48, -3.682, -0.815, 1.488),
        (54, -3.896, -0.88, 1.447),
        (60, -4.063, -0.966, 1.436),
        (67, -4.284, -1.033, 1.452),
        (73, -4.532, -1.007, 1.357),
        (81, -4.948, -0.989, 1.242),
        (88, -5.205, -1.051, 1.157),
        (96, -5.371, -1.119, 1.095),
        (105, -5.453, -1.153, 1.058),
        (111, -5.42, -1.161, 1.04),
        (117, -5.293, -1.149, 1.044),
        (123, -5.065, -1.11, 1.033),
    ])
    pass_at(slice(3, 5), [
        (14, 3.62, -0.125),
        (21, 5.46, -0.96),
        (31, 5.49, -1.85),
        (36, 3.22, -2.5),
        (41, -1.92, -4.27),
        (47, -10.15, -6.95),
        (54, -16.97, -10.21),
        (60, -21.33, -9.12),
        (67, -25.5, -8.53),
        (73, -27.56, -3.8),
        (81, -28.63, 2.88),
        (89, -28.51, 8.25),
        (97, -29.04, 11.3),
        (105, -29.05, 11.63),
        (111, -27.74, 12.06),
        (117, -21.08, 12.62),
        (122, -8.92, 13.29),
        (125, -0.09, 13.14),
    ])
    pass_at(slice(5, 6), [
        (16, 36.45),
        (33, 35.09),
        (52, 36.32),
        (67, 37.88),
        (83, 37.96),
        (94, 36.93),
        (108, 36.55),
        (117, 35.27),
        (123, 35.45),
    ])
    pass_at(slice(6, 8), [
        (14, 1.636, 5.35),
        (23, 1.624, 5.75),
        (32, 1.683, 6.1),
        (42, 1.533, 6.53),
        (52, 1.36, 7.3),
        (59, 1.299, 7.6),
        (67, 1.295, 7.79),
        (74, 1.303, 7.71),
        (81, 1.361, 7.61),
        (93, 1.333, 6.96),
        (105, 1.302, 6.73),
        (111, 1.275, 6.87),
        (119, 1.203, 6.82),
        (124, 1.155, 6.03),
    ])
    work[:, 3] -= 180
    return work


def follow(path):
    # Keep the small operator tremor, dolly, iris, and both original handles.
    # Float over the passing hands until they have exchanged the load.
    v=path[:,2:6].copy()
    v[:,1]+=360.
    v[68:131]=_spline(v[67],v[131],v[67]-v[66],v[132]-v[131],[
        (74,1.380,152.2,-4.3,37.8),
        (81,1.308,150.9,-1.02,37.4),
        (89,1.249,150.4,2.48,36.7),
        (94,1.234,150.2,3.37,36.3),
        (100,1.224,150.1,3.59,36.15),
        (107,1.210,150.4,3.98,36.05),
        (113,1.188,153.5,5.25,35.95),
        (119,1.150,163.0,7.00,35.88),
        (125,1.098,180.,10.,35.9),
    ],67,131)
    v[:,1]-=360.
    path[68:131,2:6]=v[68:131]
    return path


def handoff(path):
    """The low pass in front of both carriers. Match the rail at both ends.
    Heading stays on the same unwrapped branch as the camera's other keys.
    """
    v=path[:,:6].copy()
    v[:,3]+=360.
    v[68:128]=_spline(v[67],v[128],v[67]-v[66],v[129]-v[128],[
        (74, -4.450,-1.045,1.370,155.6,-3.95,37.50),
        (81, -4.505,-1.045,1.255,165.6,  .45,36.80),
        (89, -4.535,-1.035,1.165,181.8, 3.85,36.30),
        (95, -4.545,-1.030,1.135,188.6, 5.45,36.10),
        (101,-4.560,-1.030,1.120,191.0, 6.45,36.00),
        (107,-4.590,-1.035,1.110,191.0, 7.15,36.00),
        (113,-4.650,-1.050,1.100,189.5, 7.95,36.00),
        (119,-4.765,-1.075,1.090,186.8, 9.10,36.00),
        (124,-4.890,-1.092,1.082,184.5,10.30,36.10),
    ],67,128)
    # Allow the height of the new waves above her crown. In projection
    # both heads were a little to the left of the frame marks.
    from base import ease
    for f in range(68,128):
        w=ease(f,73,89)*(1.-ease(f,117,128))
        v[f,0]+=.009*w
        v[f,3]-=1.25*w
        v[f,4]+=.49*w
    v[:,3]-=360.
    path[68:128,:6]=v[68:128]
    path[68:128,6]=[
        1.30, 1.31, 1.31, 1.32, 1.33, 1.33, 1.33, 1.33, 1.33, 1.33,
        1.33, 1.32, 1.32, 1.32, 1.32, 1.31, 1.30, 1.29, 1.28, 1.27,
        1.26, 1.26, 1.26, 1.25, 1.25, 1.25, 1.25, 1.25, 1.25, 1.25,
        1.25, 1.25, 1.25, 1.25, 1.25, 1.24, 1.24, 1.23, 1.22, 1.22,
        1.22, 1.22, 1.21, 1.21, 1.21, 1.21, 1.21, 1.21, 1.21, 1.21,
        1.21, 1.21, 1.21, 1.21, 1.21, 1.21, 1.22, 1.22, 1.23, 1.23
    ]
    return path


def apply():
    import bpy
    import base as B
    import filmlook
    import tremble

    import shot_s7_castpear, shot_s7_castgreen
    import shot_s7_castbald, shot_s7_castblue
    import shot_s7_evening as evening
    shot_s7_castpear.apply()
    shot_s7_castgreen.apply()
    sc = bpy.context.scene
    cam = sc.camera
    data = cam.data
    f0, sub = sc.frame_current, sc.frame_subframe
    samples = sc.cycles.samples
    filmlook.quality(sc, 'medium', threshold=.025)
    sc.cycles.samples = samples
    filmlook.motion_blur(sc, shutter=.5)
    # Keep the static roof and textures on the device between frames.
    # The moving cast still updates at each shutter sample.
    sc.render.use_persistent_data = True

    path = follow(rail([B.camera_at(g) for f, g in B.frames()]))
    handoff(path)
    for f in range(8,131):
        x,y,z,az,pitch,lens,focus,iris = path[f]
        cam.location = x,y,z
        cam.rotation_euler = radians(90+pitch), 0., radians(-az)
        data.lens = lens
        if f<128:
            data.dof.focus_distance = focus
            filmlook.dof(cam, 'medium', fstop=iris)
        for prop in ('location','rotation_euler'):
            cam.keyframe_insert(prop, frame=f)
        for prop in ('lens','dof.focus_distance','dof.aperture_fstop'):
            if f<128 or prop=='lens': data.keyframe_insert(prop, frame=f)
    B.linear(cam)
    B.linear(data)
    sc.frame_set(f0,subframe=sub)
    # Residual operator breath. Do not disturb the global keys at the joins.
    drift = tremble.bake(cam, frames=134, seed=2573, preset='handheld', strength=.14,
        envelope=lambda f: B.ease(f,8,25)*(1-B.ease(f,109,127)))
    print('S7', drift['say'])
    _returns(sc,B)
    _gingham()
    _mending()
    from shot_s7_relay import revise
    evening.sunset(sc)
    evening.platter()
    evening.supper()
    revise(sc)
    if bpy.data.objects.get('CHECK_SupperHenley'):
        from shot_s7_tailor import fit
        fit()
    shot_s7_castbald.apply()
    shot_s7_castblue.apply()
    evening.sea_air(sc)
    sc.frame_set(f0,subframe=sub)


def _west_net(group):
    """A fixed, feathered net high at the west parapet. Let the sun
    through above the cheek and below the chin as she crosses the light.
    The sun itself and the coloured fringe of light in the sky hold."""
    import bpy
    u,v=np.meshgrid(np.linspace(-3.73,-3.10,49),np.linspace(2.0,2.47,44))
    def patch(y,z,s,t,slope):
        return np.exp(-(((u-y)/s)**2+((v-z-slope*(u-y))/t)**2)**1.72)
    transmit = ((1.-.84*patch(-3.446,2.279,.074,.086,-.30))*
                (1.-.91*patch(-3.284,2.222,.099,.109,-.5)))
    verts=np.stack((np.full_like(u,-8.25),u,v),axis=-1).reshape(-1,3)
    row=u.shape[1]
    i=np.arange(u.size).reshape(u.shape)[:-1,:-1].ravel()
    mesh=bpy.data.meshes.new('S7_West_net')
    mesh.from_pydata(verts.tolist(),[],np.stack((i,i+1,i+1+row,i+row),1).tolist())
    mesh.update()
    value=mesh.attributes.new('S7_transmission','FLOAT','POINT')
    value.data.foreach_set('value',np.float32(transmit).ravel())
    net=bpy.data.objects.new(mesh.name,mesh)
    group.objects.link(net)
    material=bpy.data.materials.new(mesh.name)
    material.use_nodes=True
    nt=material.node_tree
    nt.nodes.clear()
    a=nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name=value.name
    bs=nt.nodes.new('ShaderNodeBsdfTransparent')
    nt.links.new(a.outputs['Fac'],bs.inputs[0])
    nt.links.new(bs.outputs[0],nt.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    mesh.materials.append(material)


def _returns(sc, B):
    """Sun on the western lime returns onto the pear, the doors return a sliver to the eyes."""
    import bpy
    from mathutils import Vector
    group = B.collection('S7_Bounce')
    _west_net(group)
    def card(name, xyz, aim, wh, tint, watts, spread, glint=False):
        d = bpy.data.lights.new('S7_'+name, 'AREA')
        ob = bpy.data.objects.new(d.name,d)
        group.objects.link(ob)
        ob.location = xyz
        ob.rotation_euler = (Vector(aim)-Vector(xyz)).to_track_quat('-Z','Y').to_euler()
        d.shape = 'RECTANGLE'
        d.size,d.size_y = wh
        d.spread = radians(spread)
        d.energy = watts
        d.color = tint
        d.cycles.max_bounces = 0 if glint else 1
        if glint:
            ob.visible_diffuse = ob.visible_volume_scatter = False
        for f,amount in ((7,0.),(24,1.),(108,1.),(128,0.)):
            d.energy = watts*amount
            d.keyframe_insert('energy', frame=f)
        return ob

    def carry(ob, xyz, aim, p, q):
        # Carry the two limewash returns round to the other side of the
        # rail. Clear the actors from above, keeping the falloff off the
        # shirts. The brightness, width and original fade are unchanged.
        side = Vector(xyz)
        last = None
        for f in range(73,129):
            w = B.ease(f,73,93)*(1.-B.ease(f,117,128))
            pos = side.lerp(Vector(p),w)
            pos.z += 1.10*w*(1.-w)
            target = Vector(aim).lerp(Vector(q), w)
            rot = (target-pos).to_track_quat('-Z','Y')
            if last and last.dot(rot)<0: rot.negate()
            last=rot
            ob.rotation_mode='QUATERNION'
            ob.rotation_quaternion=rot
            ob.location=pos
            ob.keyframe_insert('rotation_quaternion',frame=f)
            ob.keyframe_insert('location',frame=f)

    # Keep the lab's soft shade. The film's direct view is .64 even
    # where the actual sky return differs from the other terrace shots.
    sky = sc.world.node_tree.nodes.get('LOOK_Sky_print')
    if sky:
        sky.inputs[2].default_value = .64
        sky.inputs[1].default_value = .64 - sky.inputs[2].default_value
    for name, fac in [('LOOK_Enamel',.60), ('LOOK_Lime',.34),
                      ('LOOK_West_lime',.40), ('LOOK_Clay',.84)]:
        d=bpy.data.lights.get(name)
        if d: d.energy *= fac
    # Keep the existing backlight and its join handles.
    bay = bpy.data.lights.get('LOOK_Bay')
    if bay:
        home = bay.energy
        for f,v in ((8,1.),(30,.96),(107,.96),(127,1.)):
            bay.energy = home*v
            bay.keyframe_insert('energy',frame=f)
    a,b=(-4.54,-1.68,2.17),(-3.956,-2.14,1.065)
    wood=card('Lime_on_wood',a,b,(.67,.32),(1.,.79,.54),.445,55)
    carry(wood,a,b,(-4.692,-1.605,1.616),(-4.973,-2.14,1.465))
    # A broader patch of open sky reflected by the limewash. As she ducks
    # under his shoulder it still reaches her eyes and the edge of the board.
    card('Shell',(-3.22,-1.49,1.78),(-3.9,-2.38,1.30),
         (.96,.62),(.80,.89,1.),1.60,71)
    card('Door',(-4.57,-1.68,.832),(-3.976,-2.166,1.11),
         (.74,.26),(1.,.735,.48),.31,108)

    # Sunlit wall behind her shoulder. Keep the other two returns specular only.
    a,b=(-4.79,-3.29,2.34),(-3.89,-2.25,1.4)
    lime=card('High_lime',a,b,(.65,.56),(1.,.74,.47),.41,53)
    carry(lime,a,b,(-4.677,-1.890,1.550),(-4.469,-2.305,1.525))
    card('Waterline',(-3.08,-3.75,1.69),(-3.68,-2.13,1.17),
         (1.18,.24),(1.,.915,.73),1.2,76,True)
    # A small reflection from the low window, just for the eyes. On the
    # skin it made a silver band across both lids as she looked down.
    eyes=bpy.data.objects.get('GREEN_Livia.eyes')
    if eyes:
        pane=card('Pane',(-3.66,-2.328,.797),(-3.87,-2.37,1.36),
                  (.145,.081),(.86,.94,1.),.312,103)
        pane.rotation_euler.rotate_axis('Z',.28)
        pane.data.shape='ELLIPSE'
        pane.data.cycles.max_bounces=2
        receivers=bpy.data.collections.new('S7_Window_receivers')
        receivers.objects.link(eyes)
        pane.light_linking.receiver_collection=receivers
        # Ease off the kit's compensation for the shadow under the lids
        # while she looks up into the direct sun. Leave the wet shell alone.
        iris = eyes.data.materials[0].node_tree
        tone = next((n for n in iris.nodes if n.type == 'HUE_SAT'), None)
        if tone:
            value = tone.inputs['Value']
            shade = value.default_value
            for f, level in ((89, shade), (95, .51), (97, .51), (103, .68),
                             (113, .68), (123, shade)):
                value.default_value = level
                value.keyframe_insert('default_value', frame=f)

    # Small returns off the table as they meet. Keep the bright reflections
    # inside the wet surfaces. Allow light to reach through the cornea.
    for name, xyz, aim, size, watts, parts in (
        ('Lip',(-4.45,-1.84,1.15),(-4.25,-2.3,1.48),(.31,.16),.73,
         ('GREEN_Livia.teeth','GREEN_Livia.eyes')),
        ('Sill',(-4.59,-2.143,1.453),(-5.07,-2.34,1.51),(.126,.085),1.27,
         ('BALD_Salvo.eyes',))):
        surfaces = [bpy.data.objects.get(n) for n in parts]
        if not any(surfaces): continue
        ob = card(name,xyz,aim,size,(1.,.924,.79),watts,180)
        ob.data.shape='ELLIPSE'
        ob.data.cycles.max_bounces = 2
        receivers = bpy.data.collections.new('S7_'+name+'_receivers')
        for part in surfaces:
            if part: receivers.objects.link(part)
        ob.light_linking.receiver_collection = receivers


def _gingham():
    """Ease the already subdivided right sleeve and restore the check spacing."""
    import bpy
    shirt = bpy.data.objects.get('CHECK_SupperHenley')
    if not shirt:
        return
    mesh = shirt.data
    uv = mesh.uv_layers.get('CHECK_warp')
    if not uv:
        return

    # The armhole, cuff, neck and body panels have their own UV islands.
    # At the raised shoulder a unit of warp was covering 1.6 to 2.4 units of
    # cloth. Give the cap extra length, keeping the turnback at its own pitch.
    tex = np.empty((len(mesh.loops), 2), np.float32)
    ids = np.empty(len(mesh.loops), np.int32)
    xyz = np.empty((len(mesh.vertices), 3), np.float32)
    mesh.vertices.foreach_get('co', xyz.ravel())
    mesh.loops.foreach_get('vertex_index', ids)
    uv.data.foreach_get('uv', tex.ravel())
    u, v = tex.T
    sleeve = (xyz[ids, 0] < -.12) & (v < .22)
    feed = np.interp(v, [0, .026, .057, .076, .087, .10, .114, .13, .166],
                       [0, .019, .042, .055, .060, .064, .066, .066, .066])
    bias = .86 - .14 * np.sin(2*np.pi*u/.545)
    v[sleeve] += (feed*bias)[sleeve]
    uv.data.foreach_set('uv', tex.ravel())
    mesh.update()

    # Relax the kink as the arm goes out. Work on the moving cage before
    # Catmull-Clark, tapering to zero before the buttons and the folded cuff.
    zone = shirt.vertex_groups.new(name='S7_shoulder')
    for i, (x, y, z) in enumerate(xyz):
        w = min(1., (z-1.21)/.09, (1.574-z)/.065, (-x-.046)/.08, (.333+x)/.06)
        if w > 0:
            zone.add([i], float(w*w*(3-2*w)), 'REPLACE')
    m = shirt.modifiers.new('S7_drape', 'CORRECTIVE_SMOOTH')
    m.factor = .71
    m.iterations = 15
    m.smooth_type = 'LENGTH_WEIGHTED'
    m.vertex_group = zone.name
    shirt.modifiers.move(len(shirt.modifiers)-1, 1)

    # The darker check needs no moving shade.
    nt = mesh.materials[0].node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    col = bs.inputs['Base Color']
    if col.links:
        tint = nt.nodes.new('ShaderNodeMixRGB')
        tint.name = 'S7_Gingham shade'
        tint.blend_type = 'MULTIPLY'
        tint.inputs[2].default_value = (.73, .715, .70, 1.)
        nt.links.new(col.links[0].from_socket, tint.inputs[1])
        nt.links.new(tint.outputs[0], col)
        tint.inputs[0].default_value = 0.


def _mending():
    """Soil in the knuckle creases, and the top seam of the gathered waist."""
    import bpy
    from mathutils import Vector
    body = bpy.data.objects.get('GREEN_Livia.body')
    if body:
        nt = body.data.materials[0].node_tree
        # In this projection a cluster of soil flecks reads as an open split
        # by the thumb. Thin the earth channel. Retain sun spots and folds.
        for n in list(nt.nodes):
            if n.type != 'TEX_IMAGE' or not n.image or not n.image.name.startswith('GREEN_soil'):
                continue
            source = n.outputs['Color']
            rub = nt.nodes.new('ShaderNodeMixRGB')
            rub.name = 'S7_Thumb dust'
            rub.blend_type = 'MULTIPLY'
            rub.inputs[0].default_value = 1.
            rub.inputs[2].default_value = (1.10, .24, .49, 1.)
            for link in list(source.links):
                nt.links.new(rub.outputs[0], link.to_socket)
            nt.links.new(source, rub.inputs[1])

    # Ease out the sharp tips of the folds where the blouse tucks under
    # the band. Keep the vertical drape and animated pull at the shoulder.
    blouse = bpy.data.objects.get('GREEN_Livia.toigo_basic_tucked_t-shirt')
    if blouse:
        group = blouse.vertex_groups.new(name='S7_hem')
        for v in blouse.data.vertices:
            w = min(1., (1.105 - v.co.z) / .072)
            if w > 0:
                group.add([v.index], w*w*(3-2*w), 'REPLACE')
        mod = blouse.modifiers.new('S7_tuck', 'SMOOTH')
        mod.factor = .61
        mod.iterations = 5
        mod.vertex_group = group.name
        mod.use_z = False
        blouse.modifiers.move(len(blouse.modifiers)-1, 1)

    for name, radius in (('GREEN_twin_seam', .00245), ('GREEN_gathered_band', .00150)):
        ob = bpy.data.objects.get(name)
        if ob:
            for v in ob.data.vertices:
                x, y, z = v.co
                v.co += Vector((.72*x, y+.043, 0)).normalized() * radius
            ob.data.update()
