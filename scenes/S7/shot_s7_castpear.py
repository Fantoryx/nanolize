"""The ripe fruit in its own coordinates. Applicable before any shot's local work."""
import bpy
import numpy as np
import base as B
import region_fruit_pear as pear
from region_fruit_tools import Shader, rgb


def _blush(mat):
    """Retune the orchard's shared skin in whole-fruit coordinates."""
    nt=mat.node_tree

    def source(node,i):
        return node.inputs[i].links[0].from_node

    def limits(node,a,b):
        node.inputs[1].default_value=a
        node.inputs[2].default_value=b

    # Follow the red ramp back through the mixing mask to its two
    # shoulder falloffs and lengthwise streaks. Keep the golden ground,
    # scars, fine mottling and the bruise at the cut edge.
    red=next(n for n in nt.nodes if n.type=='VALTORGB' and
             tuple(round(e.position,2) for e in n.color_ramp.elements)==(.2,.45,.57,.72))
    for stop,hue in zip(red.color_ramp.elements,('AF512E','CE693C','E57B45','F18B4C')):
        stop.color=rgb(hue)
    mix=red.outputs[0].links[0].to_node
    flame=source(mix,0)
    limits(flame,18.,37.)
    top=source(flame,0)
    foot=source(top,0)
    for end,weight,a,b in ((top,26.,54.,76.),(foot,24.,22.,4.)):
        shoulder=source(end,1)
        shoulder.inputs[0].default_value=weight
        limits(source(shoulder,1),a,b)
    grain=source(foot,0)
    limits(source(grain,1),72.,-36.)
    ground=source(source(grain,0),0)
    source(ground,0).inputs[1].default_value=.9

    # Longer streaks between the little breaks in the blush. Work in
    # the same coordinates as the pores so the stripes cross both cuts.
    s=Shader.__new__(Shader)
    s.nt=nt
    tissue=next(n for n in nt.nodes if n.type=='ATTRIBUTE' and
                n.attribute_name=='FRUIT_tissue_mm').outputs['Vector']
    along=s.vec('MULTIPLY',tissue,(1.,1.,.115))
    veins=s.noise(2.95,2.6,.55,v=along,dist=.25,title='Streaks of blush')
    s.put(foot.inputs[0],s.add(grain.outputs[0],s.mad(veins,77.,-38.5)))

    # More flaxen lenticels survive the blush. Preserve their locations
    # and relief, and the predominantly brown ones on the green flank.
    pores=next(n for n in nt.nodes if n.type=='MAP_RANGE' and
               abs(n.inputs[1].default_value-.54)<1e-5 and
               abs(n.inputs[2].default_value-.79)<1e-5)
    limits(pores,.255,.505)

    # Reduce the whitening from dry bloom over the red only. The wet
    # rim still feeds the other input of the original coat calculation.
    coat=source(nt.nodes['Principled BSDF'],'Coat Weight')
    bloom=coat.inputs[2].links[0].from_socket
    s.put(coat.inputs[2],s.mul(bloom,s.mad(flame.outputs[0],-.60,1.)))


def apply():
    fruit = {i: bpy.data.objects.get('FRUIT_' + name) for i, name in pear.NAMES.items()}
    if not all(o and o.type == 'MESH' and len(o.data.materials) >= 3 for o in fruit.values()):
        return
    _blush(fruit[0].data.materials[0])

    # Millimetres from the calyx. Keep the high shoulder of the two low lobes
    # near the old rolling radius, and open out the stem end of both sections.
    profile = ((0,14), (2,19), (5,22.8), (12,27.2), (19,30), (26,31.8),
               (32,32.5), (38,32.5), (44,31.5), (50,29.3), (57,25.5),
               (63,22.2), (71,18.5), (76,17), (85,15.5), (89,14),
               (93,10), (95,3))
    prior = np.asarray(pear.orchard()[0])[:, :3]
    B.PEAR_PROFILE = tuple((h/1000, r/1000) for h, r in profile)
    shell, faces = pear.orchard()
    n = pear.LONGITUDES
    xyz = np.asarray(shell)[:, :3]
    rings = xyz.reshape((-1, n, 3))
    for i, (h, r) in enumerate(pear.profile()):
        # The underside of the shared loft has its own two seating rings.
        if h == 0 and r in (10.15,11.):
            seat = 11. if r == 10.15 else profile[0][1]
            rings[i] = [pear.pear_point(2*np.pi*j/n,seat,h) for j in range(n)]
        if 20 < h < 38:
            # The lobe above the eye adds 0.18 mm to the oblique caliper.
            # Ease that out before the original 65 mm rolling contact.
            rings[i,:,:2] *= 1. - .00846*np.sin(np.pi*(h-20)/18)**2
    delta = xyz - prior
    xyz[:] = prior + delta*4./np.maximum(np.linalg.norm(delta,axis=1,keepdims=True),4.)
    tangent = np.roll(rings,-1,axis=1) - np.roll(rings,1,axis=1)
    norms = np.cross(tangent, np.gradient(rings, axis=0))
    norms /= np.linalg.norm(norms,axis=2,keepdims=True)
    whole = (np.column_stack((xyz,norms.reshape(-1,3))).tolist(),faces)

    for side, obj in fruit.items():
        # Retain the objects, their motion roots, decorators, materials and the
        # skin material selection used for pad contact. Only exchange the mesh.
        old = obj.data
        mesh_name = old.name
        body = pear.slice_fruit(side, whole, list(old.materials), obj.parent)
        obj.data = me = body.data
        bpy.data.objects.remove(body, do_unlink=True)
        if not old.users:
            bpy.data.meshes.remove(old)
            me.name = mesh_name

        if side:
            # The section consists of nested loops. Pack the inner courses
            # closer together to turn a shallow, tapered locule in the flesh.
            # Keep the outer ring and all points along the peel exactly welded.
            points = np.empty((len(me.vertices), 3), np.float32)
            tissue = me.attributes['FRUIT_tissue_mm']
            tissue.data.foreach_get('vector', points.ravel())
            inset = np.empty(len(points), np.float32)
            me.attributes['inside'].data.foreach_get('value', inset)
            start = np.flatnonzero(inset > 0)[0]
            centre = points[-1, 1:].copy()
            courses = points[start:-1].reshape((21, -1, 3))
            ray = courses[0, :, 1:] - centre
            y, z = ray.T
            # A very slight lean, independent on the two sides of the carpel.
            u = (y - (.15*side + .054)*z)/(2.47+.035*side)
            v = z/4.38
            radius = np.hypot(u, v)
            a = np.arctan2(v, u)
            wall = (1.0 - .33*np.sin(a)*np.cos(a)**2
                    + .054*np.sin(3*a+side) + .026*np.cos(5*a-.4*side)
                    + .010*np.sin(12*a+side))
            step = ray * (wall/radius)[:, None]
            # Use nearly uniform courses all the way up to the cavity.
            # Long triangles across a cut would bridge the bevel of the steel.
            wall_r = radius / wall
            lip = np.array([1.40,1.18,1.07,.99,.87,.69,.45,.24])
            dist = np.full(len(points), 50., np.float32)
            rr = dist[start:-1].reshape(courses.shape[:2])
            rr[:-len(lip)] = np.linspace(wall_r, lip[0], len(rr)-len(lip), endpoint=False)
            rr[-len(lip):] = lip[:, None]
            courses[:, :, 1:] = centre + rr[:, :, None] * step
            dist[-1] = 0.
            # Recess the cut surface itself. The cut stays flat outside the
            # cavity and there is no floating seed to lose during the roll.
            # The wall curves inward unevenly around the harder string of
            # cells that fed the pip. Nick the lip where it meets the fibre.
            depth = np.interp(dist, [.0,.24,.45,.69,.87,.99,1.07,1.18,1.4],
                              [1.,.958,.86,.666,.40,.141,.04,.017,.0])
            t = np.minimum(rr, 1.)
            shelter = .067*np.sin(3*a+side) + .038*np.cos(5*a-.3) + .047*np.sin(a)
            depth[start:-1] += (shelter*np.sin(np.pi*t)).ravel()
            nick = np.maximum(0., np.sin(a))**16
            depth[start:-1] += (.059*nick*np.exp(-((rr-1.03)/.195)**2)).ravel()
            points[:, 0] += side*(1.93 - .006*side)*depth
            tissue.data.foreach_set('vector', points.ravel())
            me.vertices.foreach_set('co', (points*.001).ravel())
            radius_attr = me.attributes.new('locule', 'FLOAT', 'POINT')
            radius_attr.data.foreach_set('value', dist)
            # Shortest distance to the curved outline in the section plane.
            # Radial distances would stretch the rind around the waist.
            from mathutils.kdtree import KDTree
            border = courses[0].copy()
            tree = KDTree(len(border))
            for i, p in enumerate(border):
                tree.insert(p, i)
            tree.balance()
            inset[start:] = [tree.find(p)[2] + pear.PEEL for p in points[start:]]
            me.attributes['inside'].data.foreach_set('value', inset)
            me.update()

            # Use the film's roll and steel compression bakes with the new
            # support contour. Origin, cut planes and lay-down marks are shared.
            pear.roll_support(obj, side)
            pear.roll_keys(obj.parent, side)
        pear.open_cut(obj, side)
        if side < 0:
            pear.bite(obj)

        # The juice is a thin continuous coat of the cut material below.
        # Retire the individual bead lenses, including those on the core.
        drops = bpy.data.objects.get('FRUIT_Moisture_' + pear.NAMES[side])
        if drops:
            drops.hide_render = True
            drops.hide_viewport = True

    for core in (False, True):
        # Use the same two material datablocks on the finished sections.
        s = Shader.__new__(Shader)
        s.m = fruit[0 if core else 1].data.materials[2]
        s.nt = s.m.node_tree
        s.p = s.nt.nodes.get('Principled BSDF')
        for node in list(s.nt.nodes):
            if node.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'):
                s.nt.nodes.remove(node)
        tissue = s.node('Attribute', 'Before cutting')
        tissue.attribute_name = 'FRUIT_tissue_mm'
        s.xyz = tissue.outputs['Vector']
        x, y, z = s.sep()
        grain = s.noise(.58, 3, .60, title='Grit cells')
        clear = s.noise(5.78, 4, .61, dist=.31, title='Translucent patches')
        masses = s.noise(21, 4, .54, title='Clouded pulp')
        tint = s.add(s.mul(clear, .48), s.mul(masses, .52))
        col = s.ramp(tint, [(.27,'9F8867'), (.39,'D2C08C'), (.49,'F3E89A'),
                            (.59,'FFF7BB'), (.74,'FFFADC')], 'EASE', 'Fresh cream')
        # A yellow-green trace beneath the cuticle, strongest right at its rim.
        d = s.add(s.attr('inside'), s.mad(clear, 1.72, -.86))
        rim = s.remap(d, .77, 2.18, 1., 0., 'SMOOTHSTEP')
        col = s.mix(col, 'B5AE2C', s.remap(d,1.,3.7,.43,0.,'SMOOTHSTEP'))
        col = s.mix(col, s.mix('6D830A', 'ABB31F', clear), rim)
        col = s.mix(col, '706416', s.remap(d, .06, .51, .88, 0.))
        col = s.mix(col, s.remap(grain, .23, .74, .935, 1.063), .86, 'MULTIPLY')
        cell, scatter = pear.cells(s, .975, 'Stone cells')
        a, b, _ = s.sep(scatter)
        v = s.add(s.sub(cell, s.mad(a, .178, .136)), s.mad(grain, .78, -.39))
        specks = s.mul(s.remap(v, -.086, .143, 1., 0.), s.remap(clear, .43, .59, .9, .17))
        col = s.mix(col, s.mix('FFEBAB','FFFDD7',a), s.mul(specks,.20))
        col = s.mix(col, 'FFFFE7', s.remap(grain, .593, .714, 0., .15))
        grit = s.noise(1.38, 3, .61, dist=.27, title='Grit between cells')
        cluster = s.mul(s.remap(grit,.51,.69),s.remap(b,.25,.71,.10,1.))
        col = s.mix(col, '856D48', s.mul(cluster, .5))
        # Fine drag marks under the liquid pick up the direction of the cut.
        drag = s.noise(1.19, 2, .55, v=s.pack(x,y,s.mul(z,.28)),dist=.28,
                       title='Draw of the blade')
        pockets = s.mul(s.remap(drag,.50,.72),s.remap(clear,.39,.66,1.,.1))
        col = s.mix(col, 'A48B5D', s.mul(pockets,.31))
        if core:
            line = s.mad(masses, 4.2, -2.1)
            axis = s.sub(s.add(y,line), s.remap(z,54,89,0,2.85))
            col = pear.seed_bundle(s, col, y, z, axis, grain, clear)
            bed = s.attr('chamber')
        else:
            # Diffuse, incomplete halo of denser cells around the seed pocket.
            dy = s.sub(y, .06)
            dz = s.sub(z, 37.1)
            # The diameter changes a little around each bundle. Allow
            # denser arcs to fade away under clear juice between them.
            strand = s.noise(6.7, 3., .56, v=s.pack(x,dy,s.mul(dz,.68)),
                             dist=.38, title='Vessels around the cavity')
            across = s.add(s.mad(dz,-.092,dy),s.mad(masses,3.4,-1.7))
            taper = s.remap(dz,-8.,10.,.914,1.172,'SMOOTHSTEP')
            r = s.vec('LENGTH', s.pack(s.mul(across,taper),s.mul(.936,dz),0.))
            r = s.add(r, s.mad(clear, 4., -2.))
            r = s.add(r, s.mad(strand, 3.6, -1.8))
            ring = s.remap(s.ab(s.sub(r,9.16)), .12, 2.05, .645, 0., 'SMOOTHSTEP')
            col = s.mix(col, 'BC9449', s.remap(r, 3.2, 11., .32, 0.))
            seeds = s.mix('725832','E4C582',s.remap(grit,.26,.65))
            visible = s.remap(strand,.33,.585,.46,1.0,'SMOOTHSTEP')
            col = s.mix(col, seeds, s.mul(s.mul(ring,visible),s.mad(b,1.44,.6)))
            # Closely packed sclereids interrupt the film in patches.
            knots = s.mul(s.remap(b,.24,.73),s.remap(grit,.4,.62))
            dense = s.mul(ring, s.mad(knots, .93, .22))
            col = s.mix(col, 'A28346', s.mul(dense,.48))
            # One tapering fibre leading to the slightly offset stem socket.
            vein = s.ab(s.sub(dy, s.mad(dz,.056,s.mad(clear,1.36,-.68))))
            stem = s.mul(s.remap(z,39.,44.), s.remap(z,89.,79.))
            stripe = s.remap(vein, .20, 2.19, .46, 0., 'SMOOTHSTEP')
            hair = s.remap(s.add(vein,s.mad(grain,.45,-.225)), .07,.49,.50,0.)
            trace = s.mul(s.mad(grit,1.69,.064),s.add(hair,stripe))
            col = s.mix(col, 'AD883F', s.mul(stem,trace))
            pit = s.add(s.attr('locule'), s.mad(grain,.23,-.115))
            bed = s.remap(pit, .96, 1.084, 1., 0., 'SMOOTHSTEP')
            lip = s.remap(pit, .99, 1.68, .77, 0.)
            fold = s.noise(.78, 2., .49, v=s.pack(x, y, s.mul(z,.55)),
                           title='Cavity wall')
            col = s.mix(col, s.mix('8C5525','FFDB8F',fold), lip)
            cavity = s.ramp(s.add(pit,s.mad(fold,.53,-.265)),
                            [(.05,'DFA665'), (.46,'AF7742'), (.68,'864B22'),
                             (.87,'522811'), (.96,'6B4424')], title='Seed cavity')
            col = s.mix(col, cavity, bed)
        s.set('Base Color', col)
        s.set('Subsurface Weight', s.mul(s.remap(d,2.,17.,.54,.39), s.sub(1., s.mul(.85,bed))))
        s.set('Subsurface Scale', .00305)
        s.set('Subsurface Radius', (1., .9, .59))
        s.set('IOR', 1.406)
        # Juice wells from broken cells in the belly and thins out in the
        # drier outer layers. One gently undulating reflective interface.
        flow = s.noise(31., 2, .57, v=s.pack(x,y,s.mul(z,.84)),
                       dist=.38, title='Wet swath')
        # The damaged cells weep a little more along the centre of the swath.
        waterline = s.add(d, s.mad(flow,43.,-21.5))
        wet = s.remap(waterline, .7,16.,.125,1.,'SMOOTHSTEP')
        wet = s.mul(wet,s.mad(bed,-.55,1.))
        if not core:
            wet = s.mul(wet,s.mad(dense,-.80,1.))
        s.set('Roughness', s.mad(wet, -.198, s.remap(clear,.3,.68,.375,.459)))
        s.set('Coat Weight', s.mad(wet,.77,.2))
        s.set('Coat Roughness', s.mad(wet,-.21, s.remap(flow,.37,.61,.378,.327)))
        s.set('Specular IOR Level', s.mad(wet,.55,.29))
        s.set('Coat IOR', 1.334)
        soft = s.bump(clear, .34, .84)
        cells = s.bump(s.sub(grain, s.mul(specks,.34)), .12, .88, soft)
        film = s.noise(16., 1.45, .53, dist=.21, title='Film of juice')
        shine = s.bump(film, 2.15, .90, s.bump(drag,.123,.85))
        # A shallow meniscus spreading from the ruptured tissue near
        # the axis, interrupted where the lateral vessels feed the pulp.
        if not core:
            swell = s.add(s.mad(masses,5.,-2.5),y)
            swell = s.add(swell, s.mad(clear,1.,-.5))
            swell = s.remap(s.ab(swell), 1., 13., 1., 0., 'SMOOTHSTEP')
            shine = s.bump(swell,1.34,.89,shine)
        shine = s.bump(s.remap(d,.1,1.4,1.,0.,'SMOOTHSTEP'),.165,.88,shine)
        s.set('Normal', cells)
        s.set('Coat Normal', shine)
        s.finish()
