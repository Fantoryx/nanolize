"""Salvo. A rest-space likeness and groom, shared between both costumes."""


def apply():
    import bpy
    arm = bpy.data.objects.get('BALD_Salvo')
    if arm is None:
        return

    import os
    import sys
    import numpy as np
    if os.path.join(os.environ['FILM_ROOT'], 'assets', 'human') not in sys.path:
        sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
    import humankit as hk

    parts = hk.parts(arm)
    body = parts['body']
    mesh = body.data
    skin, lips, nails = mesh.materials[:3]
    if skin.node_tree.nodes.get('BALD_Olive'):
        return
    smooth = hk._smooth
    rng = np.random.default_rng(62036)

    # Model a few broad planes in millimetres in the original neutral head.
    # Every expression gets exactly the same delta. No change to the bite,
    # corners of the mouth, globes or eye pivots.
    def head_mask(points):
        x, y, z = points.T
        a = np.abs(x)
        mouth = smooth(41.,31.,a)*smooth(1541,1549,z)*smooth(1577,1572,z)*smooth(-111,-127,y)
        return (smooth(1496,1511,z)*smooth(103.,96.,a)*(1.-mouth))[:,None]

    def form(points):
        x, y, z = points.T
        a, side = np.abs(x), np.sign(x)
        def bell(q, span):
            return np.exp(-(q / span)**2)
        def lobe(u, v, width, height):
            return bell(a-u, width)*bell(z-v, height)
        front = smooth(-40,-99,y)
        face = smooth(-103,-133,y)
        high = smooth(1650,1748,z)
        # High crown, gently rounded towards the front.
        dz = high*(3.5 + 7.4*bell(y+66,49)*bell(a,51))
        dx = -x*(.017*high + .014*bell(z-1679,47))
        dy = -3.75*front*bell(z-1688,37)
        # Taper under the zygoma, keep the malar ridge and round the chin.
        outer = smooth(26,56,a)
        jaw = bell(z-1550,36)*smooth(0,-68,y)*smooth(78,65,a)
        dx -= side*outer*(8.76*jaw + 3.3*bell(z-1581,25)*front)
        dx -= x*.138*bell(z-1534,21)*front*smooth(48,29,a)
        dy += front*(3.46*lobe(46,1566,16,26) + 2.66*lobe(30,1539,13,24))
        dy += front*(1.48*lobe(0,1526,27,19)+2.02*lobe(0,1544,18,5.4))
        dz += 3.23*front*lobe(38,1525,17,15)
        # Sharpen the turn from the upper cheek into the plane below.
        malar = lobe(46,1600,16,13)*front
        dy -= 1.31*malar
        dx += side*(1.12*malar-1.42*front*lobe(54,1574,14,18))
        dy += front*(.88*lobe(35,1552,6,18)-.46*lobe(38,1558,5,14))
        dy += front*.73*lobe(42,1614,10,4)
        dz -= front*.9*lobe(0,1522,15,13)
        # Reduce the submental pad just behind the point of the chin.
        dz += 5.12*bell(y+103,25)*lobe(0,1510,37,21)
        # Compact pinna. Feather the attachment into the mastoid.
        ear = smooth(63,76,a)*smooth(-78,-60,y)*smooth(-6,-28,y)*smooth(1558,1582,z)*smooth(1668,1640,z)
        dx -= side*ear*(1.08+.089*(a-74))
        dy -= .09*(y+45)*ear
        dz -= .10*(z-1612)*ear
        # Roll the lobe under the antitragus and soften the two corners.
        lobe_edge = ear*bell(z-1583,10)
        dz += lobe_edge*(2.37*bell(y+43,5)+.72*bell(y+56,4)+.08*bell(y+47,5))
        dx -= side*lobe_edge*(1.41-1.69*bell(z-1587,6)*bell(y+49,6.5))
        dy -= lobe_edge*(2.85*bell(y+46,9)*bell(z-1580,7)+.64*bell(y+41,6))
        # The raised antihelix divides the shallow fossa and the concha.
        pinna = side*ear*smooth(73,81,a)
        dx += pinna*(1.11*bell(y+37,4.4)*bell(z-1624,13)
                      -1.17*bell(y+42,4.1)*bell(z-1633,5)
                      -.86*bell(y+46,6.5)*bell(z-1616,8)
                      +.71*bell(y+47,4)*bell(z-1604,4))
        # Slender straight dorsum with a rounded, slightly dependent tip.
        bridge = smooth(1575,1586,z)*smooth(1638,1616,z)*smooth(-138,-152,y)
        tip = smooth(-150,-167,y)*lobe(0,1581,14,12)
        dx -= x*bridge*(.172*bell(a,19)+.105*bell(a-11,9)-.076*tip)
        dy += 3.61*bridge*lobe(0,1604,16,16) + 4.71*tip
        dy += 1.45*smooth(-160,-170,y)*lobe(0,1578,13,5)
        dz += 1.54*tip
        dy -= 1.2*face*lobe(0,1629,9,9)
        # Relax the inner brow ridge. Hood the upper lid below the fold.
        ridge = face*bell(z-1644,9)
        dy += ridge*(2.6*bell(a-15,23)+.9*bell(a-39,18))
        dz += ridge*(3.44*bell(a-13,14)-1.65*bell(a-45,14))
        hood = smooth(-128,-139,y)*lobe(32,1636,14,4.1)
        dy -= 1.18*hood
        dz -= .94*hood
        return np.column_stack((dx,dy,dz))*head_mask(points)

    def shape(ob):
        m = ob.data
        p = hk._np_co(m)
        delta = .001*form(p*1000)
        if m.shape_keys:
            temp = np.empty(p.shape,'f')
            for key in m.shape_keys.key_blocks:
                key.data.foreach_get('co',temp.ravel())
                # This static detail key also models the throat and lips.
                # Reduce its relief locally, leaving those points intact.
                if key.name == 'BALD_Jowls':
                    temp -= .72*head_mask(p*1000)*(temp-p)
                key.data.foreach_set('co',(temp+delta).astype('f').ravel())
        m.vertices.foreach_set('co',(p+delta).astype('f').ravel())
        m.update()

    for member in (body,parts['lashes'],bpy.data.objects.get('BALD_Lid margins')):
        if member:
            shape(member)

    surf = hk._Surface(body)

    def bronze(mat, colour):
        tree = mat.node_tree
        base = hk._principled(mat).inputs['Base Color']
        node = tree.nodes.new('ShaderNodeMixRGB')
        node.name = 'BALD_Olive'
        node.blend_type = 'MULTIPLY'
        node.inputs[0].default_value = 1.
        node.inputs[2].default_value = (*colour,1.)
        tree.links.new(base.links[0].from_socket, node.inputs[1])
        tree.links.new(node.outputs[0], base)

    def weather(root_shadow):
        # Keep the body's photographic map, hand painting, pores, and sun marks.
        # The old scalp shadow was the extent of the old white fringe.
        x,y,z = (surf.co*1000).T
        ear = surf.groups['ears']
        attr = mesh.attributes
        m = np.empty((len(z),4),'f')
        attr['hk_mask1'].data.foreach_get('color',m.ravel())
        m[:,1] *= (1.-.94*ear)*(.25+.70*smooth(1490,1550,z))
        m[:,3] = root_shadow
        # A little oil carried up the forehead, less on the high dome.
        m[:,0] = .48*m[:,0] + .26*smooth(1656,1708,z)
        attr['hk_mask1'].data.foreach_set('color',m.ravel())
        attr['hk_mask2'].data.foreach_get('color',m.ravel())
        m[:,3] *= 1.-.49*smooth(1515,1545,z)
        attr['hk_mask2'].data.foreach_set('color',m.ravel())
        atlas = attr['BALD_Sun and smile']
        uvw = np.empty((len(z),3),'f')
        atlas.data.foreach_get('vector',uvw.ravel())
        uvw[:,2] *= 1.-.74*smooth(1662,1678,z)+.42*smooth(1686,1707,z)
        # Preserve the fan at the lateral canthus under the low sun.
        uvw[:,2] *= 1.+.34*np.exp(-((np.abs(x)-54.)/12.)**2-((z-1628.)/10.)**2)
        atlas.data.foreach_set('vector',uvw.ravel())
        attr['hk_scalp'].data.foreach_set('value',root_shadow.astype('f'))
        crown = .90*smooth(1655,1708,z)*(1.-root_shadow)
        attr['BALD_crown'].data.foreach_set('value',crown.astype('f'))
        v = np.empty(len(z),'f')
        attr['BALD_translucency'].data.foreach_get('value',v)
        attr['BALD_translucency'].data.foreach_set('value',v*.21)
        def rgb(h):
            return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)
        for n in skin.node_tree.nodes:
            inp = n.inputs
            if n.type == 'HUE_SAT' and abs(inp['Saturation'].default_value-.948)<.001:
                inp['Saturation'].default_value = .81
            elif n.type == 'MIX_RGB' and n.blend_type == 'MIX' and abs(inp[2].default_value[0]-.2581)<.001:
                inp[2].default_value = (.061,.046,.041,1)
            elif n.type == 'MIX' and n.data_type=='RGBA':
                if n.blend_type == 'MIX' and not inp[6].is_linked and abs(inp[6].default_value[0]-.42869)<.001:
                    inp[6].default_value = rgb('A56C47')
                    inp[7].default_value = rgb('B9865F')
                elif abs(inp[7].default_value[0]-1.028)<.001:
                    inp[7].default_value = (1.003,.89,.88,1.)
            elif n.type=='BUMP' and abs(inp['Distance'].default_value-.004)<1.e-6:
                # Only the face and neckline maps, leave the hands intact.
                src = inp['Height'].links[0].from_node.inputs[0].links[0].from_node
                if any(link.from_node.type=='ATTRIBUTE' and link.from_node.attribute_name
                       in ('BALD_Sun and smile','BALD_Jaw and neck') for link in src.inputs[0].links):
                    inp['Strength'].default_value = .53
        bs = hk._principled(skin)
        spec = bs.inputs['Specular IOR Level']
        if spec.is_linked:
            spec = spec.links[0].from_node.inputs[0]
        spec.default_value = .235
        # Drier skin below the short sleeves. Keep the colour map continuous
        # through the wrist and preserve the softer sheen on the crown.
        nt = skin.node_tree
        dry = attr.new('BALD_Dry skin','FLOAT','POINT')
        dry.data.foreach_set('value',smooth(211,286,np.abs(x)).astype('f'))
        zone = nt.nodes.new('ShaderNodeAttribute')
        zone.attribute_name = dry.name
        for socket, change in ((bs.inputs['Roughness'], .116), (spec, -.094)):
            adjust = nt.nodes.new('ShaderNodeMath')
            adjust.operation = 'MULTIPLY_ADD'
            nt.links.new(zone.outputs['Fac'], adjust.inputs[0])
            adjust.inputs[1].default_value = change
            if socket.is_linked:
                nt.links.new(socket.links[0].from_socket, adjust.inputs[2])
            else:
                adjust.inputs[2].default_value = socket.default_value
            nt.links.new(adjust.outputs[0], socket)
        bs.inputs['Specular Tint'].default_value = (1.,.67,.365,1.)
        bs.inputs['Coat Tint'].default_value = (1.,.785,.57,1.)
        bs.inputs['Coat Roughness'].default_value = .293
        bs.inputs['Subsurface Radius'].default_value = (.837,.314,.17)
        bronze(skin,(.707,.751,.808))
        # More pigment where the forearm and back of the hand stay uncovered.
        # Feather through the sleeve and keep all the local circulation detail.
        bronze_arm = nt.nodes.new('ShaderNodeMixRGB')
        bronze_arm.blend_type = 'MULTIPLY'
        nt.links.new(zone.outputs['Fac'],bronze_arm.inputs[0])
        nt.links.new(bs.inputs['Base Color'].links[0].from_socket,bronze_arm.inputs[1])
        bronze_arm.inputs[2].default_value = (.974,.949,.883,1.)
        nt.links.new(bronze_arm.outputs[0],bs.inputs['Base Color'])
        bronze(lips,(.67,.733,.813))
        bronze(nails,(.776,.794,.78))

        # Soften the wet sparkle on the lower lip.
        lip = hk._principled(lips)
        lip.inputs['Specular IOR Level'].default_value = .31
        lip.inputs['Coat Roughness'].default_value = .275
        lip.inputs['Specular Tint'].default_value = (1.,.776,.61,1.)
        # A dry, wind-worn lower lip. Retain a narrow reflected glint.
        if lip.inputs['Roughness'].is_linked:
            nt_lip = lips.node_tree
            r = nt_lip.nodes.new('ShaderNodeMath')
            r.operation = 'ADD'
            nt_lip.links.new(lip.inputs['Roughness'].links[0].from_socket,r.inputs[0])
            r.inputs[1].default_value = .075
            nt_lip.links.new(r.outputs[0],lip.inputs['Roughness'])

        eye, shell = parts['eyes'].data.materials[:2]
        for n in eye.node_tree.nodes:
            if n.type=='TEX_IMAGE':
                n.image = bpy.data.images.load(os.path.join(hk.DATA,'eyes','materials','brown_eye.png'),check_existing=True)
            elif n.type=='HUE_SAT':
                n.inputs['Saturation'].default_value = .84
                n.inputs['Value'].default_value = .437
            elif n.type=='MATH' and n.operation=='MULTIPLY_ADD' and n.label.startswith('Inner eye'):
                n.inputs[1].default_value = .238
        cornea = hk._principled(shell)
        cornea.inputs['Specular IOR Level'].default_value = .574
        cornea.inputs['Roughness'].default_value = .041

    # Keep each Curves object with its original deform stack and material.
    # Pigment belongs to a fibre, so the silver travels with the comb.
    def comb(ob, paths, uv, radii, melanin, roughness, tint):
        old = ob.data
        name = old.name
        count, steps = paths.shape[:2]
        data = bpy.data.hair_curves.new(name)
        data.add_curves([steps]*count)
        data.points.foreach_set('position',(.001*paths).astype('f').ravel())
        data.points.foreach_set('radius',(1.e-6*radii).astype('f').ravel())
        for attr,kind,field,val in [('surface_uv_coordinate','FLOAT2','vector',uv),
                                    ('BALD_Pepper','FLOAT','value',melanin)]:
            a = data.attributes.new(attr,kind,'CURVE')
            a.data.foreach_set(field,val.astype('f').ravel())
        data.surface, data.surface_uv_map = body, old.surface_uv_map
        mat = old.materials[0]
        data.materials.append(mat)
        ob.data = data
        if not old.users:
            bpy.data.hair_curves.remove(old)
        data.name = name
        nt = mat.node_tree
        hair = next(n for n in nt.nodes if n.type == 'BSDF_HAIR_PRINCIPLED')
        pigment = nt.nodes.new('ShaderNodeAttribute')
        pigment.attribute_name = 'BALD_Pepper'
        nt.links.new(pigment.outputs['Fac'],hair.inputs['Melanin'])
        hair.inputs['Melanin Redness'].default_value = .32
        hair.inputs['Tint'].default_value = (*tint,1.)
        hair.inputs['Roughness'].default_value = roughness
        hair.inputs['Coat'].default_value = .045
        if ob in (parts['beard'],parts['brows']):
            # Coarser moustache shafts have an opaque core. Temper grazing
            # transmission so even the sunlit whiskers retain their pigment.
            hair.inputs['Radial Roughness'].default_value = .51
            hair.inputs['Melanin Redness'].default_value = .19
            grey = nt.nodes.new('ShaderNodeMixRGB')
            grey.inputs[1].default_value = (.45,.448,.442,1.)
            grey.inputs[2].default_value = (.035,.036,.039,1.)
            nt.links.new(pigment.outputs['Fac'],grey.inputs[0])
            core = nt.nodes.new('ShaderNodeBsdfDiffuse')
            nt.links.new(grey.outputs[0],core.inputs['Color'])
            blend = nt.nodes.new('ShaderNodeMixShader')
            blend.inputs[0].default_value = .719 if ob==parts['beard'] else .222
            nt.links.new(hair.outputs[0],blend.inputs[1])
            nt.links.new(core.outputs[0],blend.inputs[2])
            output = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
            nt.links.new(blend.outputs[0],output.inputs['Surface'])
        hair.inputs['Random Roughness'].default_value = .16
        hair.inputs['Random Color'].default_value = .072
        data.update_tag()

    # Sample a wide strip of skin in its own UVs. Test each root at the
    # hairline so the outline stays independent of the triangle edges.
    centres = surf.co[surf.tv].mean(1)*1000
    def sprout(count, mask):
        region = surf.body_tri & (mask(centres,10)>0.)
        region &= ~(surf.groups['ears'][surf.tv]>.5).any(1)
        region &= ~(surf.groups['lips'][surf.tv]>.5).any(1)
        p, n, uv, _, _ = surf.sample(region,count*12,rng)
        p *= 1000
        w = mask(p,0)*smooth(-.3,.38,np.sum(p[:,:2]*n[:,:2],1)/80)
        i = rng.choice(len(w),count,p=w/w.sum(),replace=False)
        return p[i], n[i], uv[i]

    def band(p, extra=0):
        # Coordinates run from the temple around the ear towards the nape.
        x,y,z = p.T
        u = 90*np.arctan2((y+45)/95,np.abs(x)/77)
        ripple = 1.65*np.sin(y*.29+z*.24)+1.34*np.cos(x*.37-z*.09)
        top = np.interp(u,[-57,-48,-30,-4,26,71,128,142],[1647,1658,1666,1683,1696,1699,1697,1694])
        low = np.interp(u,[-57,-42,-28,-10,9,20,34,57,142],[1646,1639,1635,1645,1643,1632,1621,1614,1616])
        mass = smooth(-55-extra,-44-extra,u+ripple+.092*(1653.-z))*smooth(top+extra+2,top+extra-5,z+ripple)
        mass *= smooth(low-extra-2,low-extra+6,z+ripple)
        # Retain a narrow darker strip just in front of the helix.
        side = smooth(-84-extra,-77-extra,y+.86*ripple-.092*(z-1622))*smooth(-62+extra,-66+extra,y)
        side *= smooth(1617-extra,1624-extra,z+ripple)*smooth(1653+extra,1643+extra,z)
        # At the temples long swept strands overlap the short sideburn.
        return np.maximum(mass*(1.+.31*smooth(-5.,-39.,u)),1.49*side)

    def waves():
        count = 11500
        p, _, uv = sprout(count, band)
        x,y,z = p.T
        s = np.sign(x)
        u = 90*np.arctan2((y+45)/95,np.abs(x)/77)
        burn = smooth(1648,1632,z)*smooth(-57,-67,y)
        back = smooth(8,122,u)
        # First comb the roots into skewed, overlapping locks. Neighbours
        # share a bend and a phase, with a little variation within the lock.
        arch = np.interp(u,[-59,-27,-2,30,72,142],[-18,-5,0,-3,-18,-57])
        lane = (z-arch+2.25*np.sin(u*.083+s)+rng.normal(0,.56,count))/9.04
        row = np.floor(lane)
        col = np.floor((u+8*row+rng.normal(0,1.2,count))/20)
        _, index = np.unique(row*64+col+2048*s,return_inverse=True)
        def lock(low,high):
            return rng.uniform(low,high,len(np.unique(index)))[index]
        stray = rng.random(count)<.043
        outside = lock(.05,.98)
        angle = np.interp(u,[-55,-27,-11,13,42,77,112,142],
                          [.37,.28,.15,-.09,-.36,-.64,-1.,-1.46])
        angle += lock(-.13,.13)+rng.normal(0,.063,count)
        angle = np.maximum(angle,-.31-(z-1617)*.023)
        angle = angle*(1-burn)-burn*(1.17+.12*np.cos(.41*y))
        length = lock(37.,45.)+rng.normal(0,2.4,count)+7.*stray
        length *= (1.-.18*back)*(1.-.75*burn)
        lift = (6.7+9.72*outside+rng.normal(0,1.32,count)+4.1*stray)
        edge = smooth(1640,1616,z)*smooth(7,40,u)
        lift *= (1.-.36*back)*(1.-.83*burn)*(1.-.53*edge)
        length *= 1.-.38*edge
        phase = lock(-1.3,1.3)+rng.normal(0,.23,count)
        turn = lock(4.38,6.16)
        roll = lock(2.56,5.28)+.65*stray
        # Bend around the cranial vault. The wave is shared in two planes,
        # and the ends partly turn out, away from the skin.
        t = np.linspace(0,1,12)
        def along(v):
            return v[:,None]
        wave = along(turn)*t+along(phase)
        amp = along(roll*(1-.8*burn))*np.sin(2.76*t)
        loose = along(.16+stray*.98)*np.sin(t*2.3)
        drift = amp*np.sin(wave)+along(rng.normal(0,.56,count))*t
        drift += loose*rng.normal(0,.52,(count,len(t)))
        du = along(length*np.cos(angle))*t-along(np.sin(angle))*drift
        dz = along(length*np.sin(angle))*t+along(np.cos(angle))*drift
        dz += along(3.3*(1-burn))*np.sin(np.pi*t)
        dz += along((row+.5-lane)*7.61)*np.minimum(t*3.,1.)*along(1.-burn)
        a = (along(u)+du)/90.
        zz = along(z)+dz
        flare = along(lift)*(.80*np.sin(t*2.82)+.38*t)+amp*np.cos(wave)
        flare += along((lock(-.94,4.17)+stray*3.62)*(1.-.84*burn))*t**4.3+loose*rng.normal(0,.56,(count,len(t)))
        def vault(h):
            return np.sqrt(np.maximum(.24,1.-((h-1647)/99)**2))
        radius = along(np.hypot(x/77,(y+45)/95)/vault(z))*vault(zz)+flare/83.
        pts = np.stack((along(s)*77*radius*np.cos(a),95*radius*np.sin(a)-45,zz),axis=2)
        silver = rng.random(count)<(.13+.81*outside-.17*burn+lock(-.165,.165))
        colour = np.where(silver,rng.uniform(.023,.104,count),rng.uniform(.62,.797,count))
        root = rng.uniform(49,78,count)*(1-.34*stray)*(1-.315*burn)
        width = along(root)*(1.-.76*t**2.2)
        comb(parts['hair'],pts,uv,width,colour,.314,(.455,.63,.81))

    def upper_lip(p,extra=0):
        x,y,z = p.T
        a = abs(x)
        high = 1581.-5.*smooth(12.,31.,a)+.47*np.sin(x*.43)
        low = 1572.-5.6*smooth(12.,29.,a)
        return (smooth(high+extra+1,high+extra-2,z)*smooth(low-extra-2,low-extra+1,z)*
                smooth(32+extra,24+extra,a)*smooth(-123+extra,-135+extra,y)*smooth(-156-extra,-153-extra,y))

    def whiskers():
        # Short roots fan out under the alae and turn down over the lip.
        # Two curving lobes overlap in the middle. Leave the lower lip bare.
        count = 8500
        p, _, uv = sprout(count,upper_lip)
        x,y,z = p.T
        a = abs(x)
        s = np.tanh((x+.51)/4.35)
        t = np.linspace(0,1,6)
        loose = rng.random(count)<.055
        side = smooth(11.,25.,a)
        spread = 12.26-4.7*side+1.7*np.cos(.76*x)+rng.normal(0,1.95,count)
        end = x+s*spread+rng.normal(0,.98,count)
        drop = smooth(22,35,abs(end))
        lip = 1563.76 - 8.71*drop + .93*np.cos(.55*end)+.57*np.sin(.89*x)
        lip += 1.12*smooth(8.,19.,abs(end))*(1.-drop)
        lip += .51*np.sin(1.8*x) - 2.68*smooth(29.,38.,abs(end))
        fall = np.maximum(5.8,z-lip+rng.normal(0,1.89,count)+3.01*loose)
        def col(q):
            return q[:,None]
        wave = np.sin(2.96*t)
        px = col(x)+col(end-x)*t**1.18+col(1.33*s+.41*np.sin(.5*x)+rng.normal(0,.66,count))*wave
        pz = col(z)-col(fall)*t**1.24+col(rng.normal(.12,1.,count))*wave
        py = col(y)+col(-3.6+4.1*side+rng.normal(0.,2.33,count))*t
        py += .017*(px**2-col(x)**2)*.65
        py -= col(4.1-1.18*side+.81*np.sin(x*.53)+rng.normal(0,1.,count))*wave
        # Pull fine bundles together, interleave the longer tips.
        strand = (.64*np.sin(.78*x+.3*z)+.44*np.cos(1.19*x))
        px += col(strand)*t**2.1
        py += col(.68*np.sin(.83*x-.29*z))*t**1.39
        pts = np.stack((px,py,pz),axis=2)
        pts += rng.normal(0,.27,pts.shape)*t[None,:,None]
        width = col(rng.uniform(42.,72.,count)*(1-.28*loose))*(1-.84*t**2.7)
        silver = rng.random(count)<.393+.131*np.cos(.55*x)-.071*side
        colour = np.where(silver,rng.uniform(.044,.17,count),rng.uniform(.704,.837,count))
        comb(parts['beard'],pts,uv,width,colour,.44,(.526,.664,.764))

    def browline(p,extra=0):
        x,y,z = p.T
        a = np.abs(x)
        height = 1642.35+.58*np.cos(x*.37)-3.54*smooth(30,55,a)+.32*np.sign(x)+2.06*smooth(31.,9.,a)
        depth = 4.07-1.41*smooth(38,58,a)-.57*smooth(24.,9.,a)
        return (smooth(8-extra,15-extra,a)*smooth(59+extra,42+extra,a)*smooth(-114+extra,-127+extra,y)*
                smooth(depth+extra+1.3,depth+extra-2.4,abs(z-height)))

    def brows():
        count = 2440
        p, norm, uv = sprout(count,browline)
        x,y,z = p.T
        a = abs(x)
        edge = smooth(34,55,a)
        long = rng.random(count)<.203
        t = np.linspace(0.,1.,5)
        run = (rng.uniform(4.3,7.4,count)+3.6*edge)*(1.+.55*long)
        rise = 3.84*smooth(28,10,a)-1.96*edge+(1643.-z)*.37+rng.normal(.25,1.67,count)
        slope = np.stack((np.sign(x)*run,np.zeros(count),rise),axis=1)
        along = slope-norm*np.sum(slope*norm,axis=1)[:,None]
        arch = rng.uniform(.67,2.17,count)+1.12*long
        pts = p[:,None,:]+along[:,None,:]*t[None,:,None]
        pts += (arch[:,None]*norm)[:,None,:]*(.72*t+.85*np.sin(t*2.94))[None,:,None]
        pts[:,:,2] += np.sin(3.1*t)*rng.normal(.64,.83,count)[:,None]
        colour = np.where(rng.random(count)<.445+.134*np.sin(x*.87),rng.uniform(.026,.125,count),rng.uniform(.603,.777,count))
        width = rng.uniform(28,43,count)[:,None]*(1.-.76*t**1.64)
        comb(parts['brows'],pts,uv,width,colour,.381,(.663,.74,.83))

    def clean_shave():
        ob = bpy.data.objects.get('BALD_Fine regrowth')
        if not ob:
            return
        c = ob.data
        count = len(c.curves)
        p = np.empty((count,4,3),'f')
        r = np.empty((count,4),'f')
        uv = np.empty((count,2),'f')
        c.points.foreach_get('position',p.ravel())
        c.points.foreach_get('radius',r.ravel())
        c.attributes['surface_uv_coordinate'].data.foreach_get('vector',uv.ravel())
        keep = p[:,0,2]<1.620
        roots = p[keep,0]*1000
        pts = (roots+form(roots))[:,None,:]+(p[keep]-p[keep,:1])*805.
        colour = rng.uniform(.26,.72,len(pts))
        comb(ob,pts,uv[keep],r[keep]*.46e6,colour,.47,(.76,.76,.76))

    waves()
    whiskers()
    brows()
    clean_shave()
    rest = surf.co*1000
    shadow = np.maximum(np.minimum(.96,band(rest)),.74*upper_lip(rest))
    weather(shadow*(1.-surf.groups['ears']))
