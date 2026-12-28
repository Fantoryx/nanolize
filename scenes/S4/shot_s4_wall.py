"""West bay. A thin relief and softly weathered limewash in the cross light."""
import bpy

from region_red_finish import colour


def _wash(name, tint, rolloff, *, side=None, skirt=None, sling=False):
    mat = bpy.data.materials.new('S4_' + name)
    mat.use_nodes = True
    mat.diffuse_color = colour(tint)
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(kind, x, y):
        n = tree.nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        return n

    def feed(value, target):
        if isinstance(value, bpy.types.NodeSocket):
            link(value, target)
        else:
            target.default_value = value

    def calc(op, u, v, x, y, w=0.):
        n = node('Math', x, y)
        n.operation = op
        feed(u, n.inputs[0])
        feed(v, n.inputs[1])
        feed(w, n.inputs[2])
        return n.outputs[0]

    def grad(value, start, end, lo, hi, x, y, mode='SMOOTHERSTEP'):
        n = node('MapRange', x, y)
        n.interpolation_type = mode
        for src, dst in zip((value, start, end, lo, hi), n.inputs):
            feed(src, dst)
        return n.outputs[0]

    pos = node('NewGeometry', -2590, 0).outputs['Position']
    xyz = node('SeparateXYZ', -2360, 140)
    link(pos, xyz.inputs[0])
    u, z = xyz.outputs['Y'], xyz.outputs['Z']

    # All the pieces take the same wash, including the vertical joints
    # between the sheet ends. Only large-scale clouding in the pigment.
    fleck = node('TexNoise', -1990, -30)
    link(pos, fleck.inputs['Vector'])
    fleck.inputs['Scale'].default_value = .54
    fleck.inputs['Detail'].default_value = 1.4
    dose = grad(fleck.outputs['Fac'], .2, .8, .95, 1.05, -1710, -30, 'LINEAR')
    foot = grad(z, *rolloff, 1., -1710, 320)
    shade = calc('MULTIPLY', foot, dose, -1380, 320)

    # The paint thins around the arrises. Use the slopes and widths of
    # the two actual braces so their fasteners share the soft edges.
    if name == 'Struts':
        def wear(a, b, radius, height):
            slope = (b-a) / (6.932-3.64)
            axis = calc('MULTIPLY_ADD', z, slope, -1990, height, a-3.64*slope)
            delta = calc('SUBTRACT', u, axis, -1700, height)
            offset = calc('ABSOLUTE', delta, 0., -1440, height)
            return grad(offset, radius-.135, radius, 1., .8, -1180, height, 'SMOOTHSTEP')
        west = wear(4.318, 2.814, .262, 1130)
        east = wear(4.806, 5.977, .219, 745)
        both = calc('MAXIMUM', west, east, -904, 955)
        shade = calc('MULTIPLY', shade, both, -672, 370)
    elif name == 'Upright':
        across = calc('ADD', u, 1.96, -1780, 750)
        offset = calc('ABSOLUTE', across, 0., -1480, 750)
        edge = grad(offset, .2095, .3345, 1., .84, -1180, 750, 'SMOOTHSTEP')
        shade = calc('MULTIPLY', shade, edge, -672, 370)
    elif sling:
        # The webbing turns slowly. Thick rolled hems are more dyed
        # than the broad weave, which takes light from both sides.
        wear = node('Attribute', -1630, 710)
        wear.attribute_name = 'MOTION_wear'
        hem = grad(wear.outputs['Fac'], .697, .85, .47, 1., -1170, 710, 'LINEAR')
        # The doubled keeper blocks light from the rear. Its binding
        # has faded further than the long, single thickness of webbing.
        dye = node('Attribute', -1630, 1090)
        dye.attribute_name = 'MOTION_dye'
        binding = grad(dye.outputs['Fac'], .80, .955, .963, 0., -1170, 1090)
        cloth = calc('MAXIMUM', hem, binding, -907, 885)
        shade = calc('MULTIPLY', shade, cloth, -672, 370)

    pigment = colour(tint)
    for i, (v, change) in enumerate(((u, side), (z, skirt))):
        if change:
            start, end, code = change
            weight = grad(v, start, end, 0., 1., -1620, -472-350*i)
            mix = node('MixRGB', -1295+308*i, -470-335*i)
            link(weight, mix.inputs[0])
            feed(pigment, mix.inputs[1])
            mix.inputs[2].default_value = colour(code)
            pigment = mix.outputs[0]

    scale = node('VectorMath', -390, 150)
    scale.operation = 'SCALE'
    feed(pigment if isinstance(pigment, bpy.types.NodeSocket) else pigment[:3], scale.inputs[0])
    link(shade, scale.inputs['Scale'])
    lime = node('BsdfDiffuse', -108, 154)
    link(scale.outputs[0], lime.inputs['Color'])
    surface = lime.outputs[0]
    if sling:
        lime.inputs['Roughness'].default_value = .95
        through = node('BsdfTranslucent', -108, -90)
        link(scale.outputs[0], through.inputs['Color'])
        weave = node('MixShader', 100, 130)
        weave.inputs[0].default_value = .53
        link(surface, weave.inputs[1])
        link(through.outputs[0], weave.inputs[2])
        surface = weave.outputs[0]
    link(surface, node('OutputMaterial', 330, 160).inputs['Surface'])
    return mat


def dress():
    if not bpy.data.objects.get('HALL_End_wall_Cold'):
        return
    plain = _wash('End bay', '535252', (.60, 2.05, .55),
                  side=(4.78, 6.80, '4D4D50'), skirt=(4.85, 1., '4D5059'))
    return_face = _wash('Upright', '61615C', (.70, 4.60, .54))
    brace = _wash('Struts', '667070', (3.58, 4.44, .72), side=(4.28, 4.88, '64696B'))
    sling = _wash('Canvas', 'ADB6B8', (.87, 2.4, .35), sling=True)

    def coat(part, surface, depth):
        obj = bpy.data.objects.get('HALL_' + part)
        if not obj:
            return
        # Compress about the west face. Reduce the width of the bevels
        # too, as a deep return at the foot of a ledge leaves a dark seam.
        obj.scale.x = depth
        obj.location.x = -14.30 * (1. - depth)
        if part in ('End_shear_panel', 'Transoms_Cold', 'Wind_panel_sheets'):
            for mod in obj.modifiers:
                if mod.type == 'BEVEL':
                    mod.width *= .21
        for slot in obj.material_slots:
            slot.material = surface
        return obj

    coat('End_wall_Cold', plain, 1.)
    for part in ('Flutes_Cold', 'Clip_angles_Cold'):
        coat(part, plain, .059)
    for part in ('Transoms_Cold', 'Kicklining_Cold', 'End_shear_panel', 'Wind_panel_sheets',
                 'Wind_panel_clips', 'Radiator_guard_West', 'Radiator_rails_West', 'Register_West'):
        coat(part, plain, .013)
    for part in ('Wall_diagonals', 'Wind_brace_fishplates', 'Wind_brace_rivets',
                 'Clasp', 'Wind_drop'):
        coat(part, brace, .030)
    post = coat('Deep_returns_Cold', return_face, .023)
    if post:
        mesh = post.data
        mesh.materials.append(plain)
        for face in mesh.polygons:
            if face.center.z < 2.3 and 2.62 < face.center.y < 3.45:
                face.material_index = len(mesh.materials) - 1
    web = bpy.data.objects.get('MOTION_West lift eye')
    if web:
        for slot in web.material_slots:
            slot.material = sling
