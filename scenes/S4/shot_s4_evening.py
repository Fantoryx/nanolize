"""Evening continuity for the supper reveal, in shot space only."""
from math import radians, sin, cos, asin, degrees
import bpy
import numpy as np
from region_fruit_tools import rgb


def _feed(tree, socket, arg):
    if isinstance(arg, bpy.types.NodeSocket):
        tree.links.new(arg, socket)
    else:
        socket.default_value = arg


def _math(tree, op, *values, vector=False):
    node = tree.nodes.new('ShaderNodeVectorMath' if vector else 'ShaderNodeMath')
    node.operation = op
    for socket, value in zip(node.inputs, values):
        _feed(tree, socket, value)
    return node.outputs[0]


def _multiply(mat, factors):
    """Last operation on the pigment. Leave the fibres and surface finish alone."""
    if isinstance(mat, str):
        mat = bpy.data.materials[mat]
    tree = mat.node_tree
    base = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color']
    if base.is_linked:
        source = base.links[0].from_socket
        tree.links.new(_math(tree, 'MULTIPLY', source, factors, vector=True), base)
    else:
        base.default_value = (*[c*k for c,k in zip(base.default_value, factors)], 1.)


def _replace(nodes, changes):
    """Replace only the unlinked paint swatches with the indicated colours."""
    swatches = {old: rgb(old) for old in changes}
    for n in nodes:
        for k in n.inputs:
            if k.type != 'RGBA' or k.is_linked:
                continue
            for old, ref in swatches.items():
                if all(abs(c-v) < .00001 for c,v in zip(k.default_value, ref)):
                    k.default_value = rgb(changes[old])
                    break


def _ramp(nodes, stops, colours):
    ramp = next(n.color_ramp for n in nodes if n.type == 'VALTORGB' and
                tuple(round(e.position, 3) for e in n.color_ramp.elements) == stops)
    for e, code in zip(ramp.elements, colours):
        e.color = rgb(code)


def _range(nodes, low, high):
    return next(n for n in nodes if n.type == 'MAP_RANGE' and
                abs(n.inputs['From Min'].default_value-low) < 1.e-5 and
                abs(n.inputs['From Max'].default_value-high) < 1.e-5)


def _terrace():
    tree = bpy.data.materials['ROOF_unglazed cotto'].node_tree
    bleach = next(n for n in tree.nodes if n.label == 'Sun-bleached cotto')
    firing = tree.nodes.new('ShaderNodeAttribute')
    firing.attribute_name = 'ROOF_firing'
    # Hold the hue of the flat clay. Vary its value with the firing.
    lum = tree.nodes.new('ShaderNodeVectorMath')
    lum.operation = 'DOT_PRODUCT'
    tree.links.new(firing.outputs['Color'], lum.inputs[0])
    lum.inputs[1].default_value = (.2126, .7152, .0722)
    scale = _math(tree, 'POWER', _math(tree, 'DIVIDE', lum.outputs['Value'], .301), 1.5)
    dye = tree.nodes.new('ShaderNodeVectorMath')
    dye.operation = 'SCALE'
    dye.inputs[0].default_value = (.6105, .4793, .3813)
    tree.links.new(scale, dye.inputs['Scale'])
    clay = _math(tree, 'MINIMUM', dye.outputs[0], (.90,)*3, vector=True)
    clay = _math(tree, 'MAXIMUM', clay, (.05,)*3, vector=True)
    tree.links.new(clay, bleach.inputs[2])

    for name in ('ROOF_limewash', 'ROOF_limestone coping'):
        _multiply(name, (1.25, 1.02, .90))
    lime = bpy.data.materials['ROOF_limewash']
    _range(lime.node_tree.nodes, .058, .85).inputs['To Max'].default_value = .35


def _sky(scene):
    tree = scene.world.node_tree
    ns = tree.nodes
    ns['LOOK_Open_violet'].inputs[1].default_value = (.045, .040, .085)
    ns['LOOK_Stretch'].inputs[1].default_value = (1.47, .40, .92)
    ns['LOOK_Cirrus'].inputs['Detail'].default_value = 2.
    ns['LOOK_Cirrus'].inputs['Roughness'].default_value = .45
    ns['LOOK_Fibres'].inputs['From Min'].default_value = .46
    ns['LOOK_Fibres'].inputs['From Max'].default_value = .80
    ice = ns['LOOK_Lit_ice']
    ice.inputs[2].default_value = (1.25, .86, .52, 1.)
    # In the photographed sky and its reflections only.
    rays = ns['LOOK_Direct_view'].outputs
    visible = _math(tree, 'MAXIMUM', rays['Is Camera Ray'], rays['Is Glossy Ray'])
    gold = _math(tree, 'POWER', ns['LOOK_Gold_air'].outputs[0], 3.)
    bands = _math(tree, 'ADD', gold, ns['LOOK_Long_cloud'].outputs[0])
    warmth = _math(tree, 'MULTIPLY', bands, visible)
    ns['LOOK_Sky_print'].inputs[1].default_value = -.36
    glow = ns.new('ShaderNodeMixRGB')
    glow.name = 'S4_Apricot'
    glow.blend_type = 'ADD'
    glow.use_clamp = False
    tree.links.new(warmth, glow.inputs[0])
    tree.links.new(ice.outputs[0], glow.inputs[1])
    glow.inputs[2].default_value = (2.8, 1.4, .25, 1.)
    tree.links.new(glow.outputs[0], ns['LOOK_Sky'].inputs[0])
    scene.node_tree.nodes['LOOK_Horizon'].inputs[2].default_value = (.86,.58,.50,1.)
    for ob in scene.objects:
        if ob.name.startswith('MOTION_Bay gull'):
            ob.hide_render = True


def haze(scene):
    # Based on the final evaluated optical axis, including operator motion.
    import craft
    saved = scene.frame_current, scene.frame_subframe
    tree = scene.node_tree
    share = tree.nodes['LOOK_Sea_air'].inputs[1]
    for f in range(0, 44):
        scene.frame_set(f)
        aim = -scene.camera.matrix_world.col[2].xyz.normalized()
        tilt = degrees(asin(max(-1., min(1., aim.z))))
        share.default_value = .35 - .23 * min(1., max(0., tilt) / 16.5)
        share.keyframe_insert('default_value', frame=f)
    for c in craft.curves(tree):
        if c.data_path == share.path_from_id('default_value'):
            for k in c.keyframe_points:
                k.interpolation = 'LINEAR'
    scene.frame_set(saved[0], subframe=saved[1])


def _shrubs(scene):
    for i in range(6):
        for part in ('stem','crown'):
            name = 'sapling_%02d_%s' % (i, part)
            src = bpy.data.objects['GARDEN_'+name]
            for j, (x, y, turn, size) in enumerate(((.07,.03,100,.90),
                    (-.05,.06,-125,.80),(.02,-.07,170,.72)), 1):
                ob = src.copy()
                ob.name = 'S4_%s_%d' % (name,j)
                scene.collection.objects.link(ob)
                ob.location.x += x
                ob.location.y += y
                ob.rotation_euler.z += radians(turn)
                ob.scale *= size


def _wardrobe():
    mats = bpy.data.materials
    cotton = mats['BALD_Pigment washed cotton'].node_tree.nodes
    _replace(cotton, {'2F7F86':'2C5D67', '6FB0B0':'5F7776', '255F63':'2A5357',
                      '6D9E9C':'8A9690', '5F9191':'7C8A84'})
    for n in cotton:
        if n.type == 'MATH' and n.operation == 'MULTIPLY':
            for v in n.inputs[:2]:
                if not v.is_linked and abs(v.default_value-50.) < .00001:
                    v.default_value = 31.25

    _multiply('GUESTS_W_YELLOW.skin', (.62,.66,.68))
    # The host's shirt and trousers are two parts of one garment mesh.
    # Use the original dye mask so the change ends at the trouser waist.
    shirt = (.296, .242, .235)
    trousers = (.14, .133, .12)
    suit = mats['GUESTS_M_JUG cotton'].node_tree
    part_id = next(n for n in suit.nodes if n.type == 'ATTRIBUTE' and n.attribute_name == 'hk_part')
    dye = suit.nodes.new('ShaderNodeMixRGB')
    suit.links.new(part_id.outputs['Fac'], dye.inputs[0])
    dye.inputs[1].default_value = (*shirt, 1.)
    dye.inputs[2].default_value = (*trousers, 1.)
    for part in (' cotton',' jersey binding',' Turned cotton',' Fold return'):
        if 'GUESTS_W_YELLOW'+part in mats:
            _multiply('GUESTS_W_YELLOW'+part, (.42,.40,.60))
        _multiply('GUESTS_M_JUG'+part, dye.outputs[0] if part == ' cotton' else shirt)
    for part in ('Indigo warp','Indigo twill','Return'):
        _multiply('GUESTS_'+part, (.35,.38,.36))
    yellow = bpy.data.objects['GUESTS_W_YELLOW.hair'].active_material
    hair = next(n for n in yellow.node_tree.nodes if n.type == 'BSDF_HAIR_PRINCIPLED')
    ends = hair.inputs['Melanin'].links[0].from_node
    ends.inputs['To Min'].default_value = .95
    ends.inputs['To Max'].default_value = .82
    hair.inputs['Melanin Redness'].default_value = .25

    gingham = mats['CHECK_Gingham'].node_tree.nodes
    gingham['ASSET_mapping'].inputs['Scale'].default_value = (3.268,)*3
    _ramp(gingham, (0.,.059,.235,.76,1.), ('84573C','AA774D','BA8955','C4A887','CFB698'))
    bpy.data.objects['CHECK_Septum'].hide_render = True
    _multiply('CHECK_Sandro.skin', (1.25,1.60,1.90))
    hair = next(n for n in mats['CHECK_Sandro.hair'].node_tree.nodes
                if n.type == 'BSDF_HAIR_PRINCIPLED')
    hair.inputs['Melanin'].links[0].from_node.inputs[0].default_value = .80
    hair.inputs['Melanin Redness'].default_value = .38


# The same eight sites as on the other side of the wipe. Row, house
# template, roof centre, compass turn, uniform scale and lime colour.
_HOUSES = (
    ('A224',14,(-45.9, -50.0, 3.0),131, .98,'E8CDBB'),
    ('A231',21,(-62.4, -52.7, 3.5),117,1.03,'E2D2C4'),
    ('A247',25,(-77.9, -34.7, 4.0),135,1.19,'DDB9A6'),
    ('A255', 6,(-76.0, -21.8, 3.3), 85, .88,'E6D8BE'),
    ('B243',13,(-116.3,-61.0, 7.1),105,1.01,'D9CFC0'),
    ('B251',10,(-110.3,-39.5, 7.6), 89,1.05,'E8CDBB'),
    ('C246',13,(-172.3,-78.4,12.9), 94,1.22,'E2D2C4'),
    ('C254',10,(-195.8,-57.6,15.2),121,1.61,'CDB59B'),
)


def _town(scene):
    paints = {}
    def paint(colour):
        if colour not in paints:
            m = bpy.data.materials.new('S4_Lime_'+colour)
            m.use_nodes = True
            p = m.node_tree.nodes['Principled BSDF']
            p.inputs['Base Color'].default_value = m.diffuse_color = rgb(colour)
            p.inputs['Roughness'].default_value = .79
            paints[colour] = m
        return paints[colour]

    link = scene.collection.objects.link
    for row, index, pos, turn, scale, colour in _HOUSES:
        src = bpy.data.objects['TOWN_steps_%02d' % index]
        house = bpy.data.objects.new('S4_House_'+row, src.data)
        link(house)
        house.location = pos
        house.rotation_euler.z = radians(turn)
        house.scale = (scale,)*3
        for slot in house.material_slots:
            key = slot.material.name.removeprefix('TOWN_')
            dye = None
            if key in {'fade','sage','butter','rose','chalk','buff','coping','stone','mortar'}:
                dye = colour
            elif index in (21,25) and key in {'pitch','pantile','terracotta','calce','pot','old','new'}:
                dye = 'B57A5E'
            # Retain the original windows, flashings and shutters on each mesh.
            if dye:
                slot.link = 'OBJECT'
                slot.material = paint(dye)

    vertices, quads = [], []
    for az in range(222,261):
        angle = radians(az)
        i = len(vertices)
        for distance,z in ((60,-8), (215,8)):
            vertices.append((distance*sin(angle), distance*cos(angle), z))
        if i:
            quads.append((i-2, i, i+1, i-1))
    slope = bpy.data.meshes.new('S4_Hillside')
    slope.from_pydata(vertices, [], quads)
    slope.materials.append(bpy.data.objects['TOWN_western_ridge'].active_material)
    slope.update()
    link(bpy.data.objects.new(slope.name, slope))


def _grow_wood(data):
    # Rebuild the axis from this pose. Project out the axial part of
    # each scar's offset so pores stay on the wood between two courses.
    p = np.empty((len(data),3), dtype=np.float32)
    data.foreach_get('co', p.ravel())
    count = 109*16
    centres = p[:count].reshape(109,16,3).mean(axis=1, dtype=np.float64)
    distance = np.linalg.norm(np.diff(centres, axis=0), axis=1)
    to_stem = np.r_[np.cumsum(distance[::-1])[::-1], 0.]
    increase = .0005 + .0045*np.minimum(1., to_stem/.20)
    tangent = np.gradient(centres, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:,None]
    rings = np.empty(len(p), dtype=int)
    rings[:count] = np.repeat(np.arange(109),16)
    d = p[count:,None,:] - centres
    rings[count:] = np.argmin(np.einsum('ijk,ijk->ij',d,d), axis=1)
    direction = p - centres[rings]
    axis = tangent[rings]
    direction -= axis * np.sum(direction * axis, axis=1)[:,None]
    norm = np.linalg.norm(direction, axis=1)
    p += direction * (increase[rings]/np.maximum(norm,1.e-10))[:,None]
    data.foreach_set('co', p.ravel())


def _bow(mesh):
    """Lay the existing rings along the open hook. Leave the spur from
    ring 84 onward intact, including its motion relative to the stem."""
    rest = mesh.shape_keys.reference_key.data
    p = np.empty((len(rest),3), dtype=np.float32)
    rest.foreach_get('co',p.ravel())
    count = 109*16
    rings = p[:count].reshape(109,16,3)
    old = rings.mean(axis=1,dtype=float)
    new = old.copy()
    knots = [0,8,14,22,30,35,41,51,65,84]
    path = np.array([old[0], (-2.478,-2.204,2.610), (-2.535,-2.165,2.570),
                     (-2.554,-2.144,2.420), (-2.598,-2.125,2.247),
                     (-2.606,-2.112,2.187), (-2.597,-2.131,2.142),
                     (-2.523,-2.182,2.082), (-2.437,-2.227,2.056), old[84]])
    def unit(v):
        return v / np.linalg.norm(v,axis=-1,keepdims=True)
    # Cubic arcs meet on the bisectors of the two chords. Follow the
    # original shoot's tangent at the last old growth scar.
    chord = np.diff(path,axis=0)
    u = unit(chord)
    tangents = np.vstack([u[0], unit(u[1:]+u[:-1]), unit(old[85]-old[84])])
    for j,(a,b) in enumerate(zip(knots,knots[1:])):
        t = np.arange(b-a)[:,None]/(b-a)
        m = np.linalg.norm(chord[j])
        new[a:b] = (path[j]+chord[j]*t*t*(3-2*t) + m*t*(1-t)*
                    ((1-t)*tangents[j]-t*tangents[j+1]))

    # Transport the cross-sections from the fixed end so that the
    # inside of the bend has neither a twist nor a flattened section.
    def frames(centres):
        z = unit(np.gradient(centres, axis=0))
        x = np.empty_like(z)
        x[84:] = unit(rings[84:,0]-old[84:])
        for k in range(83,-1,-1):
            x[k] = unit(x[k+1]-z[k]*z[k].dot(x[k+1]))
        return np.stack((x,np.cross(z,x),z),axis=2)
    # The old buds make shallow knees along the shoot, a few mm each.
    r = np.arange(109)
    for at, kink, width in [(27,(1,-1,2),1.6), (31,(-3,1,1),1.7),
                            (41,(2,-2,0),2.3), (45,(-1,2,-2),2.),
                            (54,(2,1,1),2.), (59,(0,0,-3.1),2.3),
                            (73,(1,-1,3),2.4), (78,(0,1,2),1.5)]:
        new[:84] += .001*np.array(kink)*np.exp(-((r[:84,None]-at)/width)**2)
    turn = frames(new) @ frames(old).transpose(0,2,1)
    factor = np.interp(r, knots, [1.56,1.56,1.57,1.55,1.53,1.54,1.52,1.48,1.42,1.])
    for at, swell, width in [(30,-.037,2.7),(40,.069,1.8),(46,.103,1.6),
                             (59,-.037,3.5),(70,.045,1.8),(78,.18,2.1)]:
        factor += swell*np.exp(-((r-at)/width)**2)
    idx = np.repeat(np.arange(109),16)
    d = p[count:,None]-old
    detail = np.argmin(np.einsum('ijk,ijk->ij',d,d),axis=1)
    idx = np.r_[idx,detail]
    off = p-old[idx]
    moved = new[idx]+np.einsum('ijk,ik->ij',turn[idx],off)*factor[idx,None]
    shift = (moved-p).astype('f')
    shift[idx>=84] = 0.
    # Identical displacements on all the bend modes keep the wind.
    for data in [mesh.vertices]+[k.data for k in mesh.shape_keys.key_blocks]:
        data.foreach_get('co',p.ravel())
        p += shift
        data.foreach_set('co',p.ravel())


def _petiole(leaf):
    """Give the stalk a broader foot at the shoot and a slight bow.
    Only the petiole is elongated. The blade and midrib move together."""
    data = leaf.data = leaf.data.copy()
    t = np.linspace(0.,1.,13)[:,None]
    spread = 1.12*(1.95-.63*t+.20*np.exp(-((t-.31)/.13)**2))
    for layer in [data.vertices]+[k.data for k in data.shape_keys.key_blocks]:
        p = np.empty((len(layer),3),dtype='f')
        layer.foreach_get('co',p.ravel())
        # close_leaf builds thirteen 8-sided rings before the lamina.
        rings = p[:104].reshape(13,8,3)
        rings += (rings-rings.mean(1,keepdims=True))*(spread-1)[:,:,None]
        rings[:,:,0] += .004*t
        rings[:,:,1] += .0011*np.sin(np.pi*t)
        p[104:,0] += .004
        layer.foreach_set('co',p.ravel())
    data.update()


def _tuft(whip, wood):
    """Small fruiting spurs growing out of the open bow. Keep the four
    blades furthest down the terminal shoot in their original wind."""
    import region_tree as tree
    import craft
    import base
    from mathutils import Vector, Euler

    # Sample the same ring in every bend mode. A spur and all its leaves
    # share this displacement while each blade keeps its own roll and flex.
    keys = whip.data.shape_keys
    modes = {fc.data_path:fc for fc in craft.curves(keys)}
    curves = [modes[k.path_from_id('value')] for k in keys.key_blocks[1:]]
    weights = np.array([[c.evaluate(f) for c in curves] for f in range(44)])

    def pin(ob, p, track):
        for f,x in enumerate(track):
            ob.location = Vector(x)+p
            ob.keyframe_insert('location',frame=f)
        base.linear(ob)

    scene = bpy.context.scene
    leaves = [bpy.data.objects['TREE_Spur_leaf_2_%02d'%i] for i in range(8)]
    for i in (3,5,1):
        blade = leaves[i].copy()
        blade.name = 'S4_Hook_leaf_%02d'%i
        blade.animation_data.action = blade.animation_data.action.copy()
        scene.collection.objects.link(blade)
        leaves.append(blade)

    across = Vector((-.79,.613,0))
    out = Vector((.613,.79,0))
    def spray(i,points,blades):
        centres = np.array([np.mean([v.co[:] for v in k.data[i*16:i*16+16]],axis=0)
                            for k in keys.key_blocks])
        track = centres[0] + weights @ (centres[1:]-centres[0])
        path = [Vector()]+[(across*x+out*y+Vector((0,0,z)))*.001 for x,y,z in points]
        d = tree.Draw()
        d.tube(tree.smooth(path,3), [.0039,.0029,.0024,.00252,.00181,.00194], 'Whips',9,.082)
        tip = (path[-1]-path[-2]).normalized()
        tree.scales(d,path[-1],tip,tip,.0061,.00184)
        tree.scales(d,path[2],tip,out,.0048,.00132)
        spur = d.emit('New_spur_%d'%i,scene.collection)
        spur.name = 'S4_Fruit_spur_%d'%i
        spur.data.materials[d.slots.index('Whips')] = wood
        tree.attr(spur.data,'TREE_rind',d.v,'FLOAT_VECTOR')
        pin(spur,Vector(),track)
        for j,k,angles,size in blades:
            leaf = leaves[j]
            aim = Euler(tuple(map(radians,angles))).to_quaternion()
            leaf.delta_rotation_quaternion = aim @ leaf.rotation_quaternion.inverted()
            leaf.delta_scale = (size,)*3
            _petiole(leaf)
            pin(leaf,path[k],track)

    # Two sprays beside the hook, a shorter one just below the bend.
    # Offsets in millimetres, then blade, node, orientation and scale.
    spray(89,[(-13,3,11),(-28,6,18),(-44,9,26),(-59,12,42)],
          [(5,4,(-39,-42,-57),.91),(4,2,(69,-53,168),.83)])
    spray(79,[(3,1,11),(5,3,21),(9,9,39),(8,11,46)],
          [(8,2,(51,-18,154),1.03),(9,4,(-92,-54,-39),.90),(10,3,(37,-58,109),.62)])
    spray(46,[(10,-1,-7),(21,-4,-15),(30,-4,-18),(38,-3,-15)],
          [(6,4,(83,-18,128),.87),(7,2,(-72,52,-158),.95)])


def _branch():
    whip = bpy.data.objects['TREE_Whip']
    mesh = whip.data
    _grow_wood(mesh.vertices)
    for key in mesh.shape_keys.key_blocks:
        _grow_wood(key.data)
    _bow(mesh)
    mesh.update()
    slot = whip.material_slots['TREE_Whips']
    wood = slot.material.copy()
    wood.name = 'S4_Pear wood'
    slot.material = wood
    _multiply(wood, (.55,.50,.47))
    _tuft(whip, wood)


def _board():
    tree = bpy.data.materials['FRUIT_Teal on turned edge'].node_tree
    ns = tree.nodes
    _ramp(ns, (.17,.42,.62,.82), ('2F4949','406260','597B7B','8B9E9C'))
    _replace(ns, {'D1AD78':'C79A55','EEDEB1':'E2BC72'})
    # Reuse the millimetre coordinates driving the fine lines and chips.
    radius = next(n for n in ns if n.type == 'VECT_MATH' and n.operation == 'LENGTH')
    xyz = next(n for n in ns if n.type == 'SEPXYZ')
    def bare(source, low, high):
        n = ns.new('ShaderNodeMapRange')
        n.clamp = True
        n.interpolation_type = 'LINEAR'
        tree.links.new(source, n.inputs[0])
        for k,x in enumerate((low,high,1.,0.), 1):
            n.inputs[k].default_value = x
        return n.outputs[0]
    wood = _math(tree, 'MAXIMUM', bare(radius.outputs['Value'],157.,157.6),
                 bare(xyz.outputs['Z'],-7.5,-5.))
    chips = _range(ns, .748, .853).outputs[0]
    consumers = [link.to_socket for link in chips.links]
    revealed = _math(tree, 'MAXIMUM', chips, wood)
    for dest in consumers:
        tree.links.new(revealed, dest)

    foot = bpy.data.objects['FRUIT_Pedestal'].data
    for v in foot.vertices:
        x,y,z = v.co
        if -.0579 <= z <= -.017:
            k = .073/(x*x+y*y)**.5
            v.co = x*k,y*k,z
    foot.update()
    ns = bpy.data.materials['FRUIT_Turned oak'].node_tree.nodes
    _ramp(ns,(0.,.205,.315,.395,.59,1.),
          ('A59495','98807D','8E766D','917D75','A4918D','A59495'))
    _replace(ns,{'482915':'3E2C25'})
    # Wide growth rings, open pores and unvarnished oak on the foot only.
    def coefficient(op, i, old):
        return next(n for n in ns if n.type == 'MATH' and n.operation == op
                    and not n.inputs[i].is_linked and abs(n.inputs[i].default_value-old) < 1.e-5)
    coefficient('MULTIPLY_ADD',1,.264).inputs[1].default_value = .11
    coefficient('MULTIPLY',0,2.64).inputs[0].default_value = 1.1
    for old, gain, bias in [(4.3,8.,-4.), (.99,.50,.75)]:
        n = coefficient('MULTIPLY_ADD',1,old)
        n.inputs[1].default_value = gain
        n.inputs[2].default_value = bias
    marks = next(n for n in ns if n.type == 'BUMP' and
                 abs(n.inputs['Distance'].default_value-.000013)<1.e-8)
    marks.inputs['Strength'].default_value = 0.
    p = next(n for n in ns if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Coat Weight'].default_value = 0.
    p.inputs['Specular IOR Level'].default_value = .2
    rough = _range(ns,.21,.73)
    rough.inputs['To Min'].default_value = .80
    rough.inputs['To Max'].default_value = .64


def apply(scene):
    _terrace()
    _sky(scene)
    _shrubs(scene)
    _town(scene)
    _branch()
    _board()
    _wardrobe()
