"""Livia. A rest-pose portrait adjustment for the assembled GREEN character.

All measurements below are in millimetres in her rig's rest space. +X is
her left. Work directly on the kit's common topology and the existing fibres.
"""
import json
import os
import numpy as np

_FACE = dict(head_shape=('oval', .10), head_width=.03, head_fat=.05,
             jaw_width=-.20, chin_width=-.04, chin_forward=.04, chin_height=-.03,
             double_chin=.08, cheek_bones=.12, cheek_volume=.28,
             nose_length=-.10, nose_depth=.015, nose_tip=0., nose_tip_width=.20,
             nose_width=.05, nose_curve=.02, nose_bridge=0.,
             brow_height=-.05, eye_size=-.14, eye_open=-.22, eye_bags=.22,
             mouth_width=-.08, mouth_corners=.25, upper_lip=-.02, lower_lip=.05,
             neck_width=0.)


def _ease(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def _g(x, c, w):
    return np.exp(-((x-c)/w)**2)


def _targets(hk, co, previous, scale):
    # Difference of the two heads on the same kit base, without building
    # temporary rigs. Keep the original body scale and sole offset.
    def add(out, path, weight):
        rows = np.loadtxt(path)
        ids = rows[:, 0].astype(int)
        out[ids] += rows[:, (1, 3, 2)] * (weight*scale*1000) * (1, -1, 1)
    delta = np.zeros_like(co)
    for f, sign in ((previous, -1), (_FACE, 1)):
        for path, w in hk._face_targets(f):
            add(delta, path, sign*w)

    # Advance only the head through a little of the kit's age blend.
    # Her weight and muscle settings are .65 and .45 respectively.
    age = np.zeros_like(co)
    for band, k in (('young', -1), ('old', 1)):
        w = k*(52-40)/65
        root = os.path.join(hk.HERE, hk._T, 'macrodetails')
        add(age, os.path.join(root, 'caucasian-female-'+band+'.target.gz'), w)
        for m, mw in [('averagemuscle', .9), ('minmuscle', .1)]:
            for b, bw in [('averageweight', .7), ('maxweight', .3)]:
                if m == 'averagemuscle' and b == 'averageweight':
                    continue
                add(age, os.path.join(root, f'universal-female-{band}-{m}-{b}.target.gz'), w*mw*bw)
    return delta, age


def _sockets(p):
    """Scale each palpebral opening about the axis of its intact globe.
    Apply the same linear map to the close and wide shapes and lash roots.
    """
    x,y,z = p.T
    a = abs(x) - 30.55
    tight = (_ease(23, 14, abs(a))*_ease(13.8, 6.4, abs(z-1553.0))
             *_ease(-107, -128, y))
    move = np.stack((-.086*np.sign(x)*a, -.15-.0027*a*a,
                     -.107*(z-1551.80)), axis=1)
    return tight, move


def _sculpt(p, delta, age):
    x, y, z = p.T
    a, s = abs(x), np.sign(x)
    front = _ease(-94, -131, y)
    def patch(u, v, w, h):
        return _g(a, u, w)*_g(z, v, h)
    # Lose the posture change carried by the age and neck targets. Register
    # the two heads at the orbital margin, keeping the gaze pivots fixed.
    d = delta + age
    d[:, 1:] -= np.median(d[6784:6848, 1:], axis=0)
    d *= (_ease(1653,1583,z)*_ease(22,-50,y))[:,None]
    dx,dy,dz = d.T
    # Keep the turn under the cheek rounded, including in profile.
    side = _ease(-45,-91,y)
    dy += front*(.85*patch(41,1510,20,23) - 1.12*patch(43,1533,20,10))
    dy -= front*.82*patch(9,1466,15,9)
    dx -= side*s*1.8*patch(24,1458,16,13)
    dz += side*1.6*patch(19,1454,11,9)
    dz += side*(1.22*patch(49,1470,24,19) - .51*patch(16,1467,20,13))
    # A straighter bridge, round tip and separate wings. The wings
    # sit slightly higher than the columella in three-quarter view.
    bridge = _ease(-143, -155, y)
    tip = _ease(-144,-166,y)
    dx += s*front*.5*(1.26*patch(12,1522,8,9) + .71*patch(6,1531,5,13))
    dy -= bridge*(3.3*patch(0,1542,8.8,12.5)+.81*patch(7,1530,6,9))
    dy += 1.19*patch(0,1529,5,6.7)*tip
    dy -= front*(.57*patch(13,1523,5.5,4.3)+.49*patch(6,1527,4.1,6.8))
    dz -= tip*.30*(3.1*patch(2,1527,13,12) + 1.02*patch(11,1521,11,7))
    dz -= front*.49*patch(6,1510,10,7)
    # Break between the bridge and the brow. The alae have their own
    # rounded lower rim, a slight groove above and a soft return to the lip.
    dy += front*(1.64*patch(0,1559,9.2,8.2)+.71*patch(7,1563,5.1,6.1))
    dy += front*(.71*patch(10.4,1528,3.8,5.2)-.54*patch(14.4,1520.8,4.5,4.2))
    dy += front*(.76*patch(18.8,1521,3.4,6.8) + .81*patch(0,1526,2.5,4.2)*tip)
    dz -= .68*tip*patch(1.3,1520,6.2,6.8)
    dx += s*.35*.82*patch(15.,1520.,6.6,7.1)*front
    dy -= .71*tip*patch(3.6,1524.5,5.4,5.1)
    # Carry the vermilion edges together over the full range of her smile.
    mouth = front*patch(11,1493.1,25,13.2)
    dz -= .05*(z-1493.6)*mouth
    dz += (.98+s*.32)*front*patch(23,1494,13,11)
    dy += (1.37*patch(6,1499,12,4.5) + .64*patch(8,1488,11,5))*front
    # The centre of the bow presses a little way into the lower lip.
    # Raise the lateral lobes by unequal amounts and carry both edges
    # together, including at the root of the smile.
    seam = _ease(-135,-150,y)*_g(z,1493.6,9.7)
    dz += seam*(.44*_g(a,7.9+1.03*s,5.1)-.24*_g(x,.86,3.85)
                -.12*_g(a,19,4.8)+.69*_g(a,26.,5.5))
    dy += front*(.45*patch(11.,1496.,4.7,5.6)-.34*patch(4.,1497.,3.3,5.3))
    dy -= front*.61*patch(10.,1487.,8.6,4.4)
    nasolabial = 20.-.36*(z-1518)-.0021*(z-1518)**2
    dy += front*.65*(1.11*patch(31,1490,4,11)-.86*patch(33,1502,6,15))
    dy += front*.65*(1.37*patch(nasolabial,1504,3.44,16)-1.12*patch(nasolabial+7,1503,6,14))
    dy += front*(.59*patch(0,1506,2.8,5.2) - .41*patch(3.2,1505,2.,5.54))
    dy += front*(1.75*patch(9,1479,14,4.7) - .46*patch(7,1487,11,4.65))
    dy += front*.65*(1.02*patch(26,1485,3.6,7.8) - .56*patch(29,1474,9.1,8.4))
    dy += front*(.64*patch(5,1466,2.8,4.7) - .65*patch(0,1463,12.4,5.5))
    # Soft orbital rim, without the contracted corrugator.
    dy += front*(1.17*patch(26,1541+.35*(a-24),11,2.6)-1.12*patch(29,1544,13,3))
    dy += front*(.83*patch(32,1537+.016*(a-29)**2,15,3.1)-.72*patch(31,1540,11,3.6))
    dy += front*(.84*patch(51,1553,6.3,2.7)-.87*patch(48,1546,6,3.7))
    # Carry the shadow of a soft pad beneath the eyes. Pick up the
    # nasolabial groove at each side of the lower cheek and let it fade.
    crescent = 1542.5 + .011*(a-31)**2
    dy += front*.65*(1.13*patch(29,crescent-2.7,15.,2.9)-.82*patch(30,crescent,13.,2.6))
    dy += front*.65*(.89*patch(25,1501,3.2,14.)-.83*patch(31,1499,5.,10.))
    dy += front*.35*(1.53*patch(50,1513,13,20)-.55*patch(42,1490,16,11))
    dz -= front*.65*(.87+.32*s)*patch(44,1501,12,20)
    # A plane below each cheekbone. Carry its lower edge down towards
    # the angle of the jaw. One cheek sits just higher than the other.
    dx += side*s*.35*(.47*patch(59,1534,16,17)-.84*patch(57,1512,14,16)
                  +.43*patch(50,1485,16,14)-.89*patch(26,1468,13,11))
    dy += front*.35*(1.29*patch(46,1511,10,16)-.77*patch(48,1532+1.3*s,13,10)
                 +.8*patch(18,1476,10,6)-.49*patch(9,1467,10,6))
    dz += side*(1.15*patch(30,1467,18,9)-.53*patch(52,1484,17,16))
    dz += front*.76*s*patch(35,1529,20,13)
    # Round the light over the paired tip cartilages, blending out well
    # above the nostril rims. Leave the straight bridge in place.
    u,v,h = (p+d).T
    r2 = ((u-.52)/12.4)**2 + ((h-1524.7)/11.5)**2
    ball = -163.0-9.5*np.sqrt(np.maximum(0.,1.-r2))
    dy += (ball-v)*.94*_ease(-164,-170,v)*_ease(1.,.65,r2)
    # Keep a small pad between the underside of the chin and the neck.
    u,v,h = (p+d).T
    front_chin = _ease(-105,-129,v)*_g(h,1451,9.8)
    dz += front_chin*(.83*_g(u,0,6.3) - 1.29*_g(abs(u),12.7,7.9))
    dz -= 1.15*_g(v,-106,18)*_g(h,1452,14)*_g(u,0,31)
    dy -= .75*_g(v,-100,17)*_g(h,1446,15)*_g(u,0,29)
    # A little weight to the lower cheeks, with a continuous roll into
    # the pad behind the chin. Keep the silhouette round below the smile.
    pad = _g(abs(u),46.,19.)*_g(h,1472.,16.)*_ease(-61.,-96.,v)
    dx += 2.05*np.sign(u)*pad
    dz -= .76*pad
    # Soften the cheek beside the mouth. Let the smile turn out of
    # the cheek rather than scoring two narrow hollows at the corners.
    dy -= front*(1.21*patch(28.,1492.,6.4,9.5)+.63*patch(22.,1505.,4.,11.))
    dy += front*(.51*patch(34.,1497.,7.,11.)+.82*patch(47.,1488.,14.,16.))
    dx -= front*.54*s*patch(26.,1494.,12.,13.8)
    # Separate the small alar rolls from the central bulb.
    dy += _ease(-155,-168,v)*(1.62*_g(abs(u),10.1,2.8)*_g(h,1524.,4.4)
                       +.53*_g(abs(u),7.5,4.9)*_g(h,1531.,7.8))
    # Ease the tip into the straight bridge, allowing the two nostril
    # wings to roll back a little from the dome of the nose.
    u,v,h = (p+d).T
    nose = _ease(-147.,-163.,v)
    dy -= nose*1.38*_g(u,.38,7.75)*_g(h,1524.8,8.6)
    dy += nose*(.56*_g(abs(u),10.7,3.)*_g(h,1522.6,5.2)
                +.68*_g(abs(u),13.4,4.6)*_g(h,1524.5,6.2))
    dx += nose*np.sign(u)*.68*_g(abs(u),15.1,4.1)*_g(h,1522.,5.3)
    dz += nose*(.45*_g(abs(u),13.1,3.8)*_g(h,1522.,6.)
                -.57*_g(u,0.,5.3)*_g(h,1515.,5.))
    # A soft vermilion border. The centre of the upper lip rolls over
    # the seam. At either end it turns into the skin below the dimple.
    u,v,h = (p+d).T
    vermilion = _ease(-131.,-151.,v)
    dz += vermilion*(.48*_g(u,1.1,4.1)*_g(h,1493.1,3.4)
                     +1.0*_g(abs(u),17.1,7.9)*_g(h,1493.,5.7)
                     -.52*_g(abs(u),9.8,4.3)*_g(h,1487.7,5.7))
    dy -= vermilion*(.47*_g(u,-1.3,5.9)*_g(h,1498.,5.)
                     -.33*_g(u,.8,3.1)*_g(h,1487.7,4.))
    turn = _ease(-116.,-135.,v)
    dz += turn*(.38-.32*s)*_g(abs(u),24.,5.)*_g(h,1497.1,6.)
    dy += turn*((.43-.21*s)*_g(abs(u),24.7,3.9)*_g(h,1496.9,3.6)
                -.63*_g(abs(u),30.,5.4)*_g(h,1492.,5.9)
                +.52*_g(abs(u),31.5,4.7)*_g(h,1500.6,5.1))
    w, lids = _sockets(p)
    d = d*(1-w[:,None]) + lids*w[:,None]
    # Roll the outer cheek up under the eye, with a shallow, off-centre
    # tear trough. Stay clear of the lid margin that carries the lashes.
    u,v,h = (p+d).T
    r = abs(u)
    face = _ease(-105.,-128.,v)
    arc = .014*(r-30.)**2
    under = _ease(1548.,1544.,h-arc)*face
    d[:,1] -= under*(1.62*_g(r,32.,13.7)*_g(h,1543.0+arc,3.4)
                   -.81*_g(r,28.,13.2)*_g(h,1539.7+arc,2.5))
    d[:,1] -= face*(1.08*_g(r,43.,14.2)*_g(h,1528.4+.86*s,9.2)
                   -.52*_g(r,46.,13.3)*_g(h,1514.,9.8))
    # Turn the smile gently through the upper lip into the cheek. Widen
    # the paired cartilages just off the centre of the rounded tip.
    d[:,0] += s*_ease(-151.,-168.,v)*.83*_g(r,7.6,4.63)*_g(h,1525.,6.1)
    d[:,1] -= face*.74*_g(r,27.,5.31)*_g(h,1494.,8.9)
    d[:,2] += face*(1.31*_g(u,-.58,9.7)*_g(h,1494.4,8.1)
                     -.68*_g(r,22.,6.63)*_g(h,1493.,7.74))
    # A gentle return of the lower lip below the central pair of teeth.
    d[:,1] -= face*.32*_g(u,-.32,9.12)*_g(h,1488.,3.23)
    d[:,2] -= face*(.67*_g(r,21.,11.5)*_g(h,1455.,10.3)
                    +.52*_g(r,38.,11.7)*_g(h,1472.,17.))
    return d*(_ease(1422,1454,z)*_ease(119,98,a))[:,None]


def _lid_contact(basis, posed, lashes):
    """Seat the upper margin on the lower one at closure. In the base
    blink the lateral third passes through the cheek on this smaller eye.
    Apply the same clearance at the root of each blade and its wet edge.
    """
    fall = 1000.*(basis[:,2]-posed[:,2])
    x = abs(posed[:,0])*1000.
    if lashes:
        start = 0
        for n in (92,51,92,51):
            stop = start+n*18
            x[start:stop] = np.repeat(x[start:stop:18],18)
            start = stop+69*6
    a = _ease(.45,6.1,fall)
    lift = np.interp(x,(15,19.5,22.,26.,30.,34.,38.,40.,42.,44.,47.),
                     (0.,.18,.62,1.4,1.96,3.1,4.21,4.46,4.02,2.8,.0))
    posed[:,2] += a*lift*.001
    posed[:,1] -= a*(1.47*_g(x,31.5,11.8)+.36*_g(x,22.,4.5))*.001


def _move(obj, d, eyelid=0):
    """Carry the keys as offsets from the new rest mesh. Leave tracks intact."""
    mesh = obj.data
    basis = np.empty((len(mesh.vertices),3), np.float32)
    mesh.vertices.foreach_get('co', basis.ravel())
    offset = np.asarray(d*.001, np.float32)
    if mesh.shape_keys:
        co = np.empty_like(basis)
        for key in mesh.shape_keys.key_blocks:
            key.data.foreach_get('co',co.ravel())
            if key.name.startswith(('eye', 'cheekSquint')):
                co[:,2] -= (co[:,2]-basis[:,2])*(.107*eyelid)
                co[:,0] -= (co[:,0]-basis[:,0])*(.086*eyelid)
            if key.name.startswith('eyeLookDown'):
                # Follow the globe down to keep a narrow overlap of
                # the upper margin and the coloured iris in profile.
                fall = 1000.*(basis[:,2]-co[:,2])
                co[:,2] -= .00048*_ease(.71,2.8,fall)*eyelid
            if key.name == 'browInnerUp':
                # Ease the amplified inner lift without retiming the reaction.
                co[:] = basis + .5*(co - basis)
            co += offset
            if key.name.startswith('eyeBlink'):
                _lid_contact(basis+offset, co, obj.name.endswith('.lashes'))
            key.data.foreach_set('co',co.ravel())
    mesh.vertices.foreach_set('co',(basis+offset).ravel())
    mesh.update()


def _portrait(hk, rig, body, parts):
    co = hk._np_co(body.data)*1000
    prev = json.loads(rig['hk_face'])
    delta, age = _targets(hk, co, prev, body['MPFB_GEN_scale_factor'])
    d = _sculpt(co, delta, age)
    # Relieve the bowl of the visible ear and bring up the two forks
    # of the antihelix. Work in the dimensions of the new head.
    x,y,z = (co+d).T
    auricle = hk._vgroups(body,['ears'])['ears']
    def ear(v,h,a,b):
        return _g(y,v,a)*_g(z,h,b)
    ridge = -45+.108*(z-1534)-.011*(z-1534)**2
    d[:,0] += np.sign(x)*auricle*(
        1.41*ear(-62,1527.9,3.5,4.) - 1.28*ear(-55.2,1529.,5.,4.4)
        +1.23*ear(ridge,1532,3.9,13.2)-.95*ear(-39.,1537.,2.4,10.)
        +1.32*ear(-51-.35*(z-1544),1544.,2.9,6.6)
        +1.05*ear(-55.+.65*(z-1538),1538.,6.,1.8)
        -.99*ear(-54.,1542.,3.9,2.5)+.81*ear(-56.,1518.,3.1,3.9))
    d[:,1] += auricle*(1.29*ear(-61.,1527.,3.3,3.6)-.55*ear(-53.,1518.,3.1,3.6))
    d[:,2] -= auricle*(.86*ear(-55.,1509.,9.,6.4)+.77*ear(-57.,1534.,5.,2.8))
    # The tragus rolls over the entrance to the ear. Separate the
    # antihelix from the rim where it forks around the triangular fossa.
    x,y,z = (co+d).T
    tragus = ear(-59.8,1528.3,5.1,5.1)*_ease(71.,76.,abs(x))
    branch = -48.1-.25*(z-1543.)
    plate = _ease(74.,80.,abs(x))
    d[:,0] += auricle*np.sign(x)*(
        1.24*tragus - .82*ear(-58.3,1522.8,3.3,3.1)
        +plate*(1.57*ear(branch,1546.2,3.,7.1)-1.71*ear(-41.6,1547.,2.9,5.6)
        +1.32*ear(-52.4+.52*(z-1538.),1538.,6.8,2.4)
        -1.82*ear(-39.1-.025*(z-1536.)**2,1536.,2.1,10.5)
        +1.18*ear(-51.8,1523.4,3.8,3.6)))
    d[:,1] += auricle*(.53*tragus-.74*plate*ear(-48.,1544.,4.,7.))
    d[:,2] += auricle*plate*(-.87*ear(-51.,1520.,4.6,2.8)+.74*ear(-50.,1537.,5.7,3.2))
    _move(body, d, _sockets(co)[0])
    # The soft down follows by surface UV. Its rest roots need the same
    # displacement as the skin (including the change of jaw silhouette).
    ob = parts['velvet']
    hd = ob.data
    points = np.empty((len(hd.curves),3,3),np.float32)
    hd.points.foreach_get('position',points.ravel())
    # Original barycentric samples, before changing the head, in the
    # same triangle order as the kit's surface.
    from mathutils.bvhtree import BVHTree
    surf = hk._Surface(body)
    tri = surf.tv[surf.body_tri]
    tree = BVHTree.FromPolygons(co,tri,all_triangles=True)
    ii = np.where(points[:,0,2]>1.42)[0]
    roots = points[ii,0]*1000.
    near = [tree.find_nearest(q) for q in roots]
    ids = tri[[p[2] for p in near]]
    pos = np.array([p[0] for p in near])
    a,b,c = co[ids].transpose(1,0,2)
    weights = _bary(a,b,c,pos)
    points[ii] += np.einsum('nij,ni->nj',d[ids],weights)[:,None,:]*.001
    hd.points.foreach_set('position',points.ravel())
    hd.update_tag()

    # Preserve both wet margins, right down to the canthi. The upper
    # and lower fibres are tapered tubes in the existing lash mesh.
    lashes = parts['lashes']
    p = hk._np_co(lashes.data)*1000
    _, shift = _sockets(p)
    start = 0
    for n in (92,51,92,51):
        stop = start+n*18
        row = p[start:stop].reshape(n,6,3,3)
        mid = row.mean(2,keepdims=True)
        thin = (mid-row)*.24 + (mid[:,:1]-mid)*.113
        shift[start:stop] += thin.reshape(-1,3)
        start = stop+69*6
    _move(lashes, shift, 1.)
    for mat, color in zip(lashes.data.materials, ((.069,.032,.016,1),(.13,.065,.039,1))):
        hk._principled(mat).inputs['Base Color'].default_value = color
    # The mouth cavity follows the small vertical shift of the lips.
    for name in ('teeth','tongue'):
        q = hk._np_co(parts[name].data)*1000
        d = _ease(-73,-132,q[:,1:2])*np.array([0.,.44,-1.37])
        if name == 'teeth':
            x,y,z = q.T
            front = _ease(-108,-140,y)
            d[:,0] += front*.012*x
            d[:,1] -= .72*front
            d[:,2] -= .49*front*_g(z,1494.3,7.4)
            for vt in hk._components(parts[name].data):
                if len(vt)>100 or y[vt].mean()>-121 or z[vt].mean()<1497:
                    continue
                # Slight bevel on each cutting edge. The lateral incisors
                # end higher and sit a little deeper in the arch.
                u = x[vt].mean()
                lateral = _g(abs(u),11,3.8)
                edge = _ease(3.7,.18,z[vt]-z[vt].min())
                d[vt,2] += edge*(.37*lateral+.043*(x[vt]-u)**2-.18+.18*np.sin(u*.47))
                d[vt,1] += .34*lateral+.09*np.cos(.53*u)
                # The front teeth have distinct incisal edges. Open a
                # shallow notch between them and turn one slightly inward.
                if abs(u)<15.:
                    d[vt,0] -= (x[vt]-u)*(.018+.046*edge)
                    d[vt,1] += (.048*np.sign(u)+.032)*(x[vt]-u)
                    d[vt,2] += edge*(.075*np.sign(u)-.18*lateral)
                    d[vt,2] -= .54*(1.-lateral)
                    d[vt,1] -= .27*edge*(1.-lateral)
        _move(parts[name],d)
    # Reduce the kit's whitening and wet coat on the enamel.
    mat = parts['teeth'].data.materials[0]
    p = hk._principled(mat)
    nt = mat.node_tree
    p.inputs['Coat Weight'].default_value = .11
    p.inputs['Coat Roughness'].default_value = .175
    p.inputs['Roughness'].default_value = .34
    p.inputs['Subsurface Weight'].default_value = .43
    p.inputs['Subsurface Scale'].default_value = .00112
    color = p.inputs['Base Color'].links[0].from_socket
    tint = nt.nodes.new('ShaderNodeMixRGB')
    tint.blend_type = 'MULTIPLY'
    nt.links.new(color,tint.inputs[1])
    tint.inputs[2].default_value = (.88,.78,.68,1.)
    tint.inputs[0].default_value = 1.
    nt.links.new(tint.outputs[0],p.inputs['Base Color'])
    _brows(hk, parts['brows'], surf)


def _bary(a,b,c,p):
    n = np.cross(b-a,c-a)
    m = n/np.einsum('...i,...i->...',n,n)[...,None]
    return np.stack([np.einsum('...i,...i->...', np.cross(u-p,v-p),m)
                     for u,v in ((b,c),(c,a),(a,b))], -1)


def _brows(hk, ob, surf):
    """Soft arches over the iris. Stand the inner hairs up and lay
    the outside ones in the direction of the temple, with a few strays."""
    rng = np.random.default_rng(17931)
    tree = surf.bvh()
    cu = ob.data
    n = len(cu.curves)
    s = np.repeat([-1.,1.],n//2)
    t = rng.uniform(0,1,n)**1.09
    q = np.clip(rng.normal(size=n),-2.1,2.1)
    x = s*(.0103+t*.040+.00125*np.sin(355*t)*_ease(.28,0,t))
    z = (1.5675+.00353*_ease(-.085,.649,t)-.00490*_ease(.548,1.062,t)
         +.00039*s*(.75-t)+.00021*np.sin(7*t+s)+q*(.00242-.00112*t**2))
    hits = [tree.ray_cast((u,-.26,v),(0,1,0)) for u,v in zip(x,z)]
    idx = surf._bvh_tris[[k[2] for k in hits]]
    r = np.array([k[0] for k in hits])
    vi = surf.tv[idx]
    a,b,c = surf.co[vi].transpose(1,0,2)
    bc = _bary(a,b,c,r)
    uv = np.einsum('nij,ni->nj',surf.uv[surf.tl[idx]],bc)
    normal = hk._unit(np.einsum('nij,ni->nj',surf.nrm[vi],bc))
    slope = .37+.75*_ease(.20,0,t)-.75*_ease(.425,.825,t)-.146*q+rng.normal(0,.24,n)
    v = np.stack((s,np.zeros(n),slope),1)
    v = hk._unit(v-normal*np.sum(v*normal,1,keepdims=True))
    f = np.linspace(0,1,5)[None,:,None]
    length = rng.uniform(.0042,.0083,(n,1,1))
    p = r[:,None]+length*(v[:,None]*f+normal[:,None]*(.28*f-.18*f*f))
    p[:,:,2] -= .00122*f[0,:,0]**2
    p += rng.normal(0,.000055,p.shape)*f
    thickness = rng.uniform(.64,1.21,(n,1,1))*(.000048-.000039*f**1.68)
    thickness *= 1.-.38*_ease(.15,0,t[:,None,None])
    cu.points.foreach_set('position',np.float32(p).ravel())
    cu.points.foreach_set('radius',np.float32(thickness).ravel())
    cu.attributes['surface_uv_coordinate'].data.foreach_set('vector',np.float32(uv).ravel())
    cu.update_tag()
    _pigment(ob.data.materials[0],.655,.60,(1.,.87,.77))


def _pigment(mat, melanin, red, tint):
    """Keep the material pass's root and fibre variation."""
    nt = mat.node_tree
    hair = next(n for n in nt.nodes if n.type == 'BSDF_HAIR_PRINCIPLED')
    hair.inputs['Melanin Redness'].default_value = red
    hair.inputs['Tint'].default_value = (*tint,1)
    hair.inputs['Random Color'].default_value = .136 if red < .90 else .207
    for n in nt.nodes:
        if n.type != 'MAP_RANGE' or not n.inputs[0].links:
            continue
        f = n.inputs[0].links[0].from_socket
        if f.node.type == 'MATH' and f.node.operation == 'LESS_THAN':
            n.inputs['To Min'].default_value = melanin
            n.inputs['To Max'].default_value = .23
        if f.node.bl_idname == 'ShaderNodeHairInfo' and f.name == 'Intercept':
            n.inputs['To Max'].default_value = .80


def _eyes(hk, eyes):
    import bpy
    iris, tear = eyes.data.materials[:2]
    plate = os.path.join(hk.DATA, 'eyes','materials','brownlight_eye.png')
    for n in iris.node_tree.nodes:
        if n.type == 'TEX_IMAGE':
            n.image = bpy.data.images.load(plate,check_existing=True)
        elif n.type == 'HUE_SAT':
            n.inputs['Saturation'].default_value = .70
            n.inputs['Value'].default_value = .80
        elif n.type == 'MAP_RANGE' and n.inputs['From Min'].default_value > 1.5:
            n.inputs['To Max'].default_value = .854
        elif n.type == 'VALTORGB':
            for e in n.color_ramp.elements:
                if .1 < e.position < .2:
                    e.color = (1.56,1.33,1.06,1)
                elif .2 < e.position < .35:
                    e.color = (1.38,1.23,1.12,1)
                elif .35 < e.position < .45:
                    e.color = (.56,.52,.43,1)
                elif .45 < e.position < .78:
                    e.color = (1.85,1.63,1.57,1)
                elif e.position > .89:
                    e.color = (.69,.35,.30,1.)
            n.color_ramp.elements.new(.616).color = (1.83,1.61,1.6,1.)
    # Keep a little coloured iris outside the pupil in downcast eyes.
    uv = eyes.data.uv_layers[0].data
    coords = np.empty((len(uv),2),np.float32)
    uv.foreach_get('uv',coords.ravel())
    centers = np.where(coords[:,0:1]<.5, [.2943,.2986], [.7049,.6999])
    radial = coords-centers
    coords += radial*(.137*_ease(.127,.018,np.linalg.norm(radial,axis=1))[:,None])
    uv.foreach_set('uv',coords.ravel())
    eyes.data.update()
    ball = hk._principled(iris)
    ball.inputs['Subsurface Weight'].default_value = .47
    ball.inputs['Subsurface Scale'].default_value = .00111
    wet = hk._principled(tear)
    wet.inputs['Roughness'].default_value = .081
    wet.inputs['Coat Roughness'].default_value = .102
    wet.inputs['Coat Weight'].default_value = .50
    wet.inputs['Specular IOR Level'].default_value = .36
    wet.inputs['IOR'].default_value = 1.376
    # Fade the bright corneal reflection into the vascular limbus.
    # Both layers refract the underlying iris by the same amount.
    pos = hk._np_co(eyes.data)
    radius = np.hypot(abs(pos[:,0])-.03075, pos[:,2]-1.5542)
    clear = 1.-.855*_ease(.0048,.00635,radius)
    field = eyes.data.attributes.new('GREEN_limbus','FLOAT','POINT')
    field.data.foreach_set('value',np.float32(clear))
    nt = tear.node_tree
    boundary = nt.nodes.new('ShaderNodeAttribute')
    boundary.attribute_name = field.name
    film = nt.nodes.new('ShaderNodeBsdfRefraction')
    film.inputs['IOR'].default_value = 1.376
    film.inputs['Roughness'].default_value = .045
    original = wet.outputs[0].links[0].to_socket
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(boundary.outputs['Fac'],mix.inputs[0])
    nt.links.new(film.outputs[0],mix.inputs[1])
    nt.links.new(wet.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],original)


def _sun_skin(hk, body):
    """Tan across the exposed skin. Break the faint existing arm marks
    up with groups of smaller spots in the same rest space as the face."""
    for j,mat in enumerate(body.data.materials[:3]):
        nt = mat.node_tree
        col = hk._principled(mat).inputs['Base Color']
        def node(kind):
            return nt.nodes.new('ShaderNode'+kind)
        def link(a,b):
            nt.links.new(a,b)
        def multiply(color,tint,amount=None):
            m = node('MixRGB')
            m.blend_type = 'MULTIPLY'
            link(color,m.inputs[1])
            m.inputs[2].default_value = (*tint,1.)
            if amount is None:
                m.inputs[0].default_value = 1.
            else:
                link(amount,m.inputs[0])
            return m.outputs[0]
        def band(x,a,b,lo=0.,hi=1.):
            r = node('MapRange')
            r.interpolation_type = 'SMOOTHSTEP'
            link(x,r.inputs[0])
            for i,v in enumerate((a,b,lo,hi),1):
                r.inputs[i].default_value = v
            return r.outputs[0]
        def mul(a,b):
            m = node('Math')
            m.operation = 'MULTIPLY'
            link(a,m.inputs[0])
            link(b,m.inputs[1])
            return m.outputs[0]
        value = col.links[0].from_socket
        if j == 0:
            pos = node('Attribute')
            pos.attribute_name = 'GREEN_skin_space'
            v = pos.outputs['Vector']
            axis = node('SeparateXYZ')
            link(v,axis.inputs[0])
            under = band(axis.outputs['Z'],1.456,1.419)
            palm = node('Attribute')
            palm.attribute_name = 'GREEN_palm'
            under = mul(under,band(palm.outputs['Fac'],.1,.78,1.,0.))
            wash = node('TexNoise')
            wash.inputs['Scale'].default_value = 51.
            wash.inputs['Detail'].default_value = 2.4
            link(v,wash.inputs[0])
            clusters = band(wash.outputs['Fac'],.363,.635,.05,.74)
            seed = node('TexVoronoi')
            seed.inputs['Scale'].default_value = 199.
            link(v,seed.inputs[0])
            size = band(seed.outputs['Color'],.18,.79,.80,1.55)
            flecks = band(mul(seed.outputs['Distance'],size),.34,.046)
            spots = mul(mul(under,clusters),flecks)
            value = multiply(value,(.40,.177,.107),spots)
        tint = ((.77,.79,.825),(.755,.715,.67),(.84,.83,.81))[j]
        link(multiply(value,tint),col)


def _weather(hk, body):
    """Extend her pinned pigment plate. A few dense constellations, cooler
    edges to the flushed areas, short creases at the eyes.
    Preserve all non-facial UVs and the hands' separate dirt channels.
    """
    skin, lips = body.data.materials[:2]
    tree = skin.node_tree
    tex = next(n for n in tree.nodes if n.type == 'TEX_IMAGE' and n.image and
               n.image.name.startswith('GREEN_terra_rossa'))
    im = tex.image
    n = im.size[0]
    pixels = np.empty((n,n,4),np.float32)
    im.pixels.foreach_get(pixels.ravel())
    pigment, flush, height = [pixels[:,:,i] for i in range(3)]
    j = (np.arange(n)+.5)*184/n
    x, z = j[None,:]-92, j[:,None]-110
    a = np.abs(x)
    rng = np.random.default_rng(729846)
    # The pigment plate projects onto skin from the front. Compensate
    # its footprint for the slope of each patch, particularly the steep
    # sides of the bridge of the nose. Measure along the new surface.
    from mathutils.bvhtree import BVHTree
    original = np.empty((len(body.data.vertices),3),np.float32)
    body.data.attributes['GREEN_skin_space'].data.foreach_get('vector',original.ravel())
    original *= 1000
    surf = hk._Surface(body)
    triangles = surf.tv[surf.body_tri]
    bvh = BVHTree.FromPolygons(original, triangles, all_triangles=True)
    current = surf.co*1000.
    def metric(cx,cz):
        _,_,j,_ = bvh.ray_cast((cx,-270,1554+cz),(0,1,0))
        if j is None:
            return np.eye(2)
        tri = triangles[j]
        P = original[tri][:,(0,2)]
        Q = current[tri]
        deriv = np.linalg.solve(P[1:]-P[0],Q[1:]-Q[0])
        u, scale, v = np.linalg.svd(deriv,full_matrices=False)
        return (u*np.clip(scale,.92,3.8))@u.T
    def stain(cx,cz,w,h):
        return _g(x,cx,w)*_g(z,cz,h)
    def spot(cx,cz,r,ink):
        u = np.where(abs(x[0]-cx)<r*2.85)[0]
        v = np.where(abs(z[:,0]-cz)<r*3.22)[0]
        if not (len(u) and len(v)):
            return
        sl = np.s_[v[0]:v[-1]+1,u[0]:u[-1]+1]
        M = metric(cx,cz)
        dx,dz = (x[:,u]-cx)/r,(z[v]-cz)/r
        X = M[0,0]*dx + M[0,1]*dz
        Z = (M[1,0]*dx + M[1,1]*dz)*rng.uniform(.79,1.22)
        rot = rng.uniform(-.38,.38)
        f = rng.uniform(-np.pi,np.pi)
        rr = ((X+rot*Z+.137*np.sin(Z*2.6+f))**2 +
              (Z+.12*np.sin(3.7*X-f))**2)
        mark = ink*(.82*np.exp(-rr**1.41)+.18*np.exp(-rr*.63))
        pigment[sl] += mark*(1-.66*pigment[sl])
    pigment *= 1.-.86*_g(a,31,15)*_g(z,2.4,6.6)
    pigment *= 1.-.60*_g(z,-21,14)*_g(a,25,35)
    pigment *= 1.-.78*_g(z,31,9)*_g(a,12,32)
    height *= 1.-.75*_g(z,31,9)*_g(a,12,32)
    # Retain the kit skin around the eyes, soften the original glabellar lines.
    glabella = stain(0,23,19,10)
    pigment *= 1.-.83*glabella
    height *= 1.-.83*glabella
    base_ink,base_relief = pigment.copy(),height.copy()
    for i in range(3):
        wand = i*4.4 + 24.5 + .005*(x-8)**2 + np.sin(.22*x+.63*i)*.54
        crease = stain(-3+i*2,wand,26.-i*2,.49+i*.055)
        broken = crease*(.38+.37*np.cos(i+.14*x)**2)
        height += broken*.69
        pigment += broken*.19
    flush *= .46
    flash = .39*stain(.4,-21,49,18)+.32*stain(0,34,47,19)
    flash += .173*stain(.7,-9,63,61)
    flash += .13*stain(.7,-81,28,14)
    for side in (-1,1):
        flash += .32*stain(45*side,-21+side*3,24,25)
        pigment += .09*stain(26*side,-10,13,5)
        # Break the surface under the eye and where the cheek meets the smile.
        for i in range(3):
            crease = -2.4-i*2.5 + (.14-.21*i)*(a-48) + .74*np.sin(.46*a+.32*i)
            g = stain(side*(50+i*2.7), crease, 7.3, .49)
            pigment += g*.23
            height += g*.66
        edge = 19.7-.32*(z+35)-.00071*(z+34)**2
        g = stain(side*edge,-50,.86,11.6)
        height += .41*g
        pigment += .113*g
        # Catch the shallow hollow beside the bridge and a few little
        # radiating folds from the sun-exposed pad under the eye.
        pigment += .094*stain(12*side,1,4,12)
        pigment += .152*stain(33*side,-9+.012*(a-30)**2,14,1.14)
        g = stain(31*side,-9+.012*(a-30)**2,9,.69)
        height += .38*g
        pigment += .16*stain(30*side,-62.5,2.8,3.8)
        height += .39*stain(29.5*side,-62.5,1.2,4.8)
        marionette = 28.7+side*.27-.11*(z+64)
        pigment += .17*stain(marionette*side,-68,1.4,6.4)
        height += .37*stain(marionette*side,-68,.85,6.4)
        pigment += .087*stain(9.8*side,-74.1,8.7,3.3)
        pigment += .092*stain(17*side,-36,3.1,4.8)
        # Fine alternating light and shade along sun creases.
        u = x*side
        for i in range(3):
            lift = -3.8-i*2.8+(.225-.24*i)*(u-45)+.44*np.sin(.31*u+side+i)
            tail = stain(50*side,lift,7.4,.56+i*.04)
            pigment += tail*(.36+.13*np.sin(.71*u+side))
            height += .76*tail
        trough = -12.1+.015*(u-31)**2
        pigment += .181*stain(29*side,trough,14,1.03)
        pigment += .087*stain(29*side,trough-1.,14,2.1)
        height += .58*stain(29*side,trough,14.,.83)
        eye = 8.7-.014*(u-30)**2
        pigment += .21*stain(31*side,eye,12,.95)
        height += .55*stain(31*side,eye,14,.77)
        groove = 20.2-.44*(z+34)-.0045*(z+34)**2+.36*np.sin(.4*z+side)
        pigment += .28*stain(groove*side,-49,1.03,14)
        height += .66*stain(groove*side,-49,.76,15)
        pigment += .15*stain(33*side,-68,1.27,6.78)
        pigment += .09*stain(6.81*side,-71.,8.94,1.3)
        # The hollow under the brow is cooler than the bridge. Short
        # creases turn under the eye and stop where the cheek is full.
        inner = 18.7+.41*(-z-6)+.021*(z+6)**2
        g = stain(inner*side,-9.,.93,6.4)
        pigment += .16*g
        height += .28*g
        line = -7.86+.018*(u-29)**2-.29*np.sin(.49*u+side)
        g = stain(side*29,line,10.3,.46)
        height += .52*g
        pigment += .22*g
        # Short breaks in the fold at the side of the nostril.
        nasal = 18.3-.05*(z+31)-.063*(z+31)**2
        g = stain(side*nasal,-31.,.94,4.2)
        height += .61*g
        pigment += .26*g
        pigment += .093*stain(side*10.,-34.5,3.79,2.53)
        pigment += .095*stain(side*26.,-75.4,6.9,8.)
        flash += .16*stain(side*46.,-41.,22.,18.)
        flash += .094*stain(side*6.,-65.,13.,27.)
    flash *= (1+.15*np.sin(.47*x+.15*z)*np.cos(.53*z)+.12*rng.normal(size=flash.shape)
              +.12*np.sin(.29*x+.21*z)*np.sin(.18*z-.08*x))
    pigment[:] = .76*pigment+.24*base_ink
    height[:] = .77*height+.23*base_relief
    # Sun creases. A few tapered forks run past the corner of each
    # squint. The shorter breaks sit under the orbit and turn down along
    # the cheek. Leave the full surfaces between those folds unscored.
    for side in (-1,1):
        u = side*x
        for i,(root,slope,centre,length,strength) in enumerate((
                (-1.45,.22,51.4,7.2,.30),(-2.86,.026,52.1,8.4,.37),
                (-4.23,-.26,50.3,6.9,.44),(-5.67,-.49,49.6,5.4,.32))):
            v = root+slope*(u-44.)+.38*np.sin(.48*u+1.46*i+.75*side)
            v += side*.024*(u-44.)+.17*np.sin(.96*u+.6*i)
            fade = _ease(42.,46.,u)*_g(u,centre+side*.82,length)
            fade *= .78+.22*np.cos(.68*u+i*1.72)
            crease = fade*_g(z,v,.45+.052*i)
            height += (.75*crease-.092*fade*_g(z,v-.9,.6))
            pigment += strength*crease
        # A compressed arc of skin under the eye and a longer, softer
        # one blending into the cheekbone.
        v = -11.6+.022*(u-32.)**2+.29*np.sin(.43*u+side)
        crease = stain(36.3*side,v,10.8,.62)
        pigment += .25*crease
        height += .38*crease
        pigment += .115*stain(27.2*side,v-3.7,11.4,1.22)
        v = 20.1-.49*(z+37.)-.0067*(z+37.)**2
        fold = stain(v*side,-49.-side,1.52,12.7)
        pigment += .184*fold
        height += .33*fold
        pigment += .117*stain((v+5.)*side,-62.,1.46,6.2)
        # Vertical lines on the glabella fade into the brow.
        furrow = 7.2+.23*(z-21.)+.43*np.sin(.62*z+.91*side)
        g = stain(furrow*side,21.1,1.2,5.36)
        height += .38*g
        pigment += .135*g
    flush += flash*.49
    # Cluster over the zygoma and the bridge, scatter more sparsely on
    # the temples, forehead and lower cheeks. Widen a few sub-surface spots.
    for nspots,u0,u1,v0,h,amp in ((194,16,60,-24,10.8,.75),(72,0,16,-18,8.2,.67),
                                   (19,2,55,31,12,.52),(49,18,57,-44,12,.66),
                                   (17,4,20,-46,3.1,.63)):
        for side in (-1,1):
            groups = max(5,nspots//8)
            centres = np.column_stack((rng.uniform(u0,u1,groups),
                                       rng.normal(v0,h,groups)))
            for i in range(nspots):
                cx,cz = centres[rng.integers(0,len(centres))]+rng.normal(0,(5.5,4.2))
                if (abs(cx)>61 or (-41<cz<-33 and abs(cx)<16) or (cz<-52 and abs(cx)<23)
                    or (abs(cz)<8 and 12<abs(cx)<46)):
                    continue
                spot(cx*side,cz,rng.uniform(.38,1.25),amp*rng.uniform(.335,.815))
    pigment *= 1+rng.normal(0,.117,pigment.shape)
    # Soft broken variation in relief, including the flatter areas of
    # the weathered face. Taper away from the contour and the plate edges.
    region = _ease(72,53,a)*_ease(73,52,z)*_ease(-109,-89,z)
    grain = rng.normal(0,1,pigment.shape)
    fine = (.42*grain+.16*(np.roll(grain,1,0)+np.roll(grain,-1,0)+
                            np.roll(grain,1,1)+np.roll(grain,-1,1)))
    height += region*(.16+.216*fine)
    pigment += region*np.maximum(0,.014+.046*fine)
    # Subtle changes in tan over areas a few millimetres wide, with some
    # sun spots fading into the surrounding skin.
    def mottling(scale):
        samples = int(np.ceil(184/scale))+2
        u = np.arange(n)*(samples-1)/n
        i = u.astype(int)
        t = _ease(0.,1.,u-i)
        noise = rng.normal(0,1,(samples,samples))
        rows = noise[:,i]*(1-t) + noise[:,i+1]*t
        return rows[i]*(1.-t[:,None])+rows[i+1]*t[:,None]
    clouds = .42*mottling(9.7)+.37*mottling(4.2)+.3*mottling(2.1)
    pigment += region*(np.maximum(0,.038+.084*clouds)-.054*pigment)
    # The darkest grains are overlapping freckles. Limit the build-up
    # of pigment there while leaving the scattered light marks intact.
    spots = _ease(-6.,-15.,z)*_ease(-57.,-35.,z)*_ease(61.,49.,a)
    dark = np.maximum(0.,pigment-.50)
    pigment -= spots*(dark-.212*np.tanh(dark/.212))
    flush *= 1.+.169*clouds
    height += .074*mottling(1.43)*region
    np.clip(pixels,0,1,out=pixels)
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    for node in tree.nodes:
        if node.type == 'MIX_RGB' and not node.inputs[2].is_linked:
            if abs(node.inputs[2].default_value[0]-.233)<1.e-5:
                node.inputs[2].default_value = (.415,.18,.115,1)
            if abs(node.inputs[2].default_value[1]-.662)<1.e-5:
                node.inputs[2].default_value = (.98,.61,.74,1)
    # Keep some highlight on the skin and take the wet film off the lips.
    m = body.data.color_attributes['hk_mask2']
    data = np.empty((len(m.data),4),np.float32)
    m.data.foreach_get('color',data.ravel())
    data[:,3] *= 1.+1.33*_ease(1422,1454,original[:,2])*_ease(119,98,abs(original[:,0]))
    m.data.foreach_set('color',data.ravel())
    # A little transmitted red on the ear's thin rolled edge. The hollow
    # is darker than surrounding sunlit cartilage.
    ear = hk._vgroups(body,['ears'])['ears']
    x0,y0,z0 = original.T
    deep = _g(y0,-57.2,5.9)*_g(z0,1530.2,4.6)
    lip = _g(y0,-49.4,14.6)*_g(z0,1550.4,11.6)
    hollow = body.data.attributes.new('GREEN_auricle','FLOAT','POINT')
    rim = _g(y0,-43.,3.7)*_g(z0,1542.,12.1)
    channel = _g(y0,-57.,6.9)*_g(z0,1524.,5.6)
    fossa = _g(y0,-55.8,4.3)*_g(z0,1545.9,5.8)
    canal = _g(y0,-57.,5.4)*_g(z0,1530.,5.8)*_ease(82.,75.,np.abs(x0))
    shadow = .09+.67*deep+.23*lip+.26*rim+.22*channel+.51*fossa+.50*canal
    hollow.data.foreach_set('value',np.float32(ear*np.minimum(1.,shadow)))
    col = hk._principled(skin).inputs['Base Color']
    at = tree.nodes.new('ShaderNodeAttribute')
    at.attribute_name = hollow.name
    tint = tree.nodes.new('ShaderNodeMixRGB')
    tint.blend_type = 'MULTIPLY'
    tree.links.new(at.outputs['Fac'],tint.inputs[0])
    tree.links.new(col.links[0].from_socket,tint.inputs[1])
    tint.inputs[2].default_value = (.60,.19,.23,1.)
    tree.links.new(tint.outputs[0],col)
    p = hk._principled(lips)
    for socket,v in [('Coat Weight',0.),('Specular IOR Level',.22),('Roughness',.59),
                     ('Subsurface Weight',.55)]:
        for item in list(p.inputs[socket].links):
            lips.node_tree.links.remove(item)
        p.inputs[socket].default_value = v
    for node in lips.node_tree.nodes:
        if node.type == 'MIX_RGB' and not node.inputs[2].is_linked:
            if abs(node.inputs[2].default_value[0]-.86)<1.e-5:
                node.inputs[0].default_value = .48
                node.inputs[2].default_value = (.73,.41,.45,1.)
    # Short vertical cracks vary in depth, density and angle over the
    # two lips. Use her own undeformed skin space so they follow each vowel.
    nt = lips.node_tree
    rest = nt.nodes.new('ShaderNodeAttribute')
    rest.attribute_name = 'GREEN_skin_space'
    scale = nt.nodes.new('ShaderNodeVectorMath')
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = (851.,210.,145.)
    nt.links.new(rest.outputs['Vector'],scale.inputs[0])
    furrow = nt.nodes.new('ShaderNodeTexNoise')
    furrow.inputs['Scale'].default_value = 1.
    furrow.inputs['Detail'].default_value = 2.8
    furrow.inputs['Distortion'].default_value = .22
    nt.links.new(scale.outputs[0],furrow.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .52
    bump.inputs['Distance'].default_value = .00028
    nt.links.new(furrow.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    tint = nt.nodes.new('ShaderNodeMixRGB')
    tint.blend_type = 'MULTIPLY'
    nt.links.new(furrow.outputs['Fac'],tint.inputs[0])
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
    tint.inputs[2].default_value = (.79,.64,.70,1.)
    nt.links.new(tint.outputs[0],p.inputs['Base Color'])


# Transverse guide sections, from the front of the part to the occiput.
# Coarse guides set the cut. Locks between them have independent length,
# curvature and lift. The left side turns over and behind the helix.
_RIGHT = [
  [(19,-119,1615),(12,-146,1639),(-15,-157,1644),(-47,-153,1632),
   (-63,-144,1611),(-72,-140,1592),(-71,-138,1581),(-65,-127,1574),(-61,-113,1572)],
  [(18,-107,1637),(7,-126,1660),(-27,-139,1663),(-61,-137,1640),
   (-74,-128,1611),(-87,-118,1587),(-87,-95,1565),(-79,-84,1540),(-73,-89,1515)],
  [(21,-91,1642),(1,-104,1671),(-42,-106,1666),(-75,-103,1641),
   (-87,-99,1607),(-96,-82,1576),(-88,-71,1549),(-81,-76,1522),(-71,-80,1496)],
  [(13,-70,1646),(-1,-79,1670),(-42,-83,1669),(-75,-77,1640),
   (-90,-71,1601),(-102,-68,1572),(-100,-71,1533),(-92,-78,1505),(-79,-78,1489)],
  [(11,-42,1643),(0,-49,1667),(-39,-49,1666),(-76,-46,1637),
   (-96,-41,1603),(-96,-46,1569),(-103,-43,1532),(-91,-46,1507),(-90,-51,1481)],
  [(10,-24,1633),(-10,-21,1659),(-48,-16,1651),(-79,-10,1623),
   (-89,-17,1594),(-98,-21,1559),(-93,-15,1522),(-85,-17,1491),(-91,-9,1472)]
]
_LEFT = [
  [(24,-118,1618),(28,-144,1635),(44,-144,1626),(56,-139,1606),
   (66,-132,1586),(73,-119,1571),(77,-101,1559),(78,-90,1541),(81,-92,1533)],
  [(25,-107,1633),(36,-126,1647),(58,-130,1641),(75,-122,1613),
   (81,-107,1589),(84,-85,1573),(88,-65,1559),(91,-53,1548),(87,-45,1536)],
  [(23,-91,1641),(36,-107,1666),(67,-98,1649),(87,-87,1618),
   (93,-77,1596),(92,-59,1574),(94,-39,1558),(91,-29,1531),(86,-34,1506)],
  [(20,-67,1648),(42,-79,1667),(66,-70,1654),(86,-55,1634),
   (94,-44,1606),(94,-32,1583),(89,-23,1554),(96,-20,1521),(86,-23,1484)],
  [(17,-39,1643),(33,-39,1661),(65,-32,1653),(79,-20,1627),
   (92,-7,1597),(91,-15,1568),(86,-16,1534),(87,-14,1508),(77,-22,1481)]
]
# Loose, shorter locks that break over the temples, separate from the ear tuck.
_FRINGE = [
  [(20,-124,1612),(18,-146,1623),(9,-153,1628),(-7,-154,1624),
   (-26,-155,1612),(-43,-152,1599),(-51,-143,1595)],
  [(16,-122,1617),(10,-150,1631),(-9,-156,1634),(-26,-160,1622),
   (-42,-156,1604),(-59,-146,1588),(-61,-141,1571)],
  [(17,-106,1631),(15,-137,1648),(-2,-155,1648),(-29,-160,1639),
   (-54,-151,1611),(-69,-146,1587),(-77,-133,1578)],
  [(15,-90,1642),(6,-132,1668),(-11,-147,1665),(-39,-155,1644),
   (-66,-142,1622),(-79,-132,1594),(-77,-125,1575)]
]
_RSIDE = [
  [(-48,-112,1609),(-66,-134,1618),(-81,-132,1600),(-86,-115,1577),
   (-79,-91,1558),(-75,-86,1542),(-70,-89,1521)],
  [(-51,-92,1617),(-77,-115,1623),(-83,-113,1594),(-90,-90,1563),
   (-83,-78,1536),(-74,-80,1518),(-67,-88,1502)],
  [(-52,-74,1616),(-79,-96,1621),(-91,-90,1589),(-91,-78,1555),
   (-94,-62,1533),(-81,-75,1504),(-74,-72,1481)],
  [(-54,-57,1612),(-83,-76,1616),(-94,-69,1588),(-100,-74,1552),
   (-98,-68,1530),(-89,-71,1514),(-87,-57,1504)],
  [(-51,-37,1603),(-88,-42,1619),(-98,-46,1586),(-106,-53,1551),
   (-98,-46,1523),(-90,-48,1493),(-86,-65,1478)],
  [(-49,-24,1611),(-78,-11,1624),(-95,-15,1580),(-91,-20,1547),
   (-94,-20,1519),(-86,-19,1489),(-89,-17,1471)]
]
_LSIDE = [
  [(48,-110,1593),(68,-121,1603),(78,-110,1591),(81,-98,1578),
   (78,-92,1557),(78,-96,1533),(75,-105,1525)],
  [(50,-103,1597),(67,-119,1611),(77,-111,1592),(78,-90,1572),
   (78,-80,1558),(78,-83,1540),(76,-85,1536)],
  [(50,-98,1615),(71,-111,1618),(83,-105,1595),(80,-85,1577),
   (85,-64,1556),(90,-53,1547),(87,-47,1531)],
  [(53,-85,1618),(72,-101,1621),(85,-87,1598),(86,-67,1581),
   (91,-49,1553),(88,-34,1538),(84,-30,1514)],
  [(52,-65,1611),(79,-70,1624),(91,-63,1600),(91,-47,1578),
   (86,-26,1556),(93,-21,1518),(84,-25,1482)]
]


def _neckline(high):
    a = np.linspace(-1.55,1.53,14)
    cx,cy = np.sin(a),np.cos(a)
    g = []
    for i,(x,y) in enumerate(zip(cx,cy)):
        h = 1464+5*np.sin(3*a[i]+.84)+6*x*x
        if high:
            g.append([(11+19*x,-41,1638),(15+33*x,-31+32*y,1666),
                      (64*x,-24+53*y,1650),(84*x,-17+65*y,1624),
                      (92*x,-19+66*y,1594),(87*x,-20+69*y,1566),
                      (86*x,-17+71*y,1538),(70*x,-20+58*y,1502),
                      (81*x,-23+77*y,h+15)])
        else:
            g.append([(55*x,-18+38*y,1580),(81*x,-18+61*y,1586),
                      (78*x,-18+62*y,1552),(79*x,-21+60*y,1525),
                      (65*x,-17+56*y,h+30),(65*x,-21+59*y,h+8),
                      (82*x,-24+76*y,h+6)])
    return g


def _escapes(rng, n, k, layer):
    """Small sections turning independently of the larger waves."""
    paths = [
        # lifted ridge, several growth directions across the part
        [(23,-107,1631),(22,-135,1650),(23,-139,1657),(10,-146,1656),
         (-12,-158,1634),(-38,-163,1614),(-54,-149,1606)],
        [(22,-124,1613),(18,-144,1631),(21,-141,1641),(40,-140,1637),
         (55,-141,1610),(74,-139,1591),(83,-118,1577)],
        [(24,-109,1633),(27,-120,1652),(9,-127,1668),(-7,-140,1668),
         (-46,-147,1641),(-70,-148,1614),(-79,-132,1586)],
        [(26,-82,1631),(28,-87,1661),(23,-97,1676),(-3,-110,1676),
         (-47,-125,1664),(-73,-125,1631),(-96,-116,1609)],
        [(11,-53,1642),(16,-64,1663),(23,-89,1677),(46,-92,1672),
         (70,-85,1658),(79,-82,1639),(88,-62,1628)],
        # breaks across the forehead
        [(17,-135,1616),(3,-158,1623),(-12,-161,1613),(-25,-163,1597),
         (-41,-163,1584),(-54,-157,1580),(-59,-143,1582)],
        [(16,-121,1613),(12,-151,1624),(0,-157,1619),(-7,-157,1609),
         (-17,-159,1602),(-35,-156,1600),(-39,-151,1598)],
        [(27,-119,1622),(30,-147,1635),(42,-154,1629),(46,-157,1611),
         (49,-153,1596),(62,-144,1585),(75,-137,1584)],
        [(20,-119,1610),(35,-147,1618),(40,-148,1600),(42,-151,1589),
         (53,-147,1581),(63,-143,1579),(65,-139,1577)],
        # two loose locks along the cheek, clear of the left ear
        [(47,-104,1613),(66,-132,1610),(77,-136,1583),(77,-123,1564),
         (71,-118,1546),(70,-128,1537),(65,-132,1530)],
        [(53,-99,1613),(71,-123,1612),(73,-131,1588),(84,-127,1574),
         (87,-99,1558),(80,-105,1540),(75,-121,1529)],
        [(-32,-104,1625),(-52,-151,1628),(-63,-158,1616),(-55,-158,1599),
         (-60,-156,1583),(-75,-148,1578),(-71,-139,1574)],
        [(-38,-117,1625),(-62,-149,1631),(-81,-145,1605),(-71,-134,1580),
         (-63,-122,1562),(-72,-100,1549),(-72,-88,1525)],
        [(-51,-102,1610),(-72,-132,1600),(-88,-119,1577),(-83,-101,1558),
         (-79,-88,1538),(-74,-81,1517),(-65,-88,1500)],
        [(-42,-95,1620),(-89,-127,1620),(-99,-117,1586),(-92,-85,1553),
         (-94,-79,1517),(-78,-88,1503),(-74,-84,1485)],
        [(-51,-90,1616),(-81,-99,1632),(-97,-96,1600),(-111,-81,1564),
         (-106,-80,1530),(-91,-87,1505),(-101,-89,1492)],
    ]
    groups = n//(5 if layer==2 else 24)
    select = np.arange(groups)%len(paths)
    guide = np.array(paths,dtype=float)[select]
    phase = rng.uniform(0,6.28,(groups,1,3))
    t = np.linspace(0,1,7)[None,:,None]
    guide += rng.normal(0,1.61,guide.shape)+rng.normal(0,[5.,4.,5.],(groups,1,3))*t
    guide += np.sin(phase+t*7.3)*3.4
    index = np.arange(n)*groups//n
    t = np.linspace(0,1,k)[None,:,None]
    path = _through(guide[index],t[:,:,0]*rng.uniform(.845,1.025,(n,1)))
    for i in range(3):
        path[:,1:-1] += .22*(path[:,2:]+path[:,:-2]-2*path[:,1:-1])
    path += rng.normal(0,1.50,(n,1,3))*(1.-.62*t)
    path += rng.normal(0,2.1,(n,1,3))*t**3
    path += np.sin(rng.uniform(-3,3,(n,1,3))+t*9.1)*rng.uniform(.52,1.41,(n,1,1))
    if layer == 2:
        # A few strands standing clear of the main masses.
        front = _ease(-96,-132,path[:,:,1:2])
        path[:,:,1:2] -= front*rng.uniform(.5,11.,(n,1,1))*np.sin(np.pi*t)
        path[:,:,2:] += rng.uniform(1,13,(n,1,1))*np.sin(np.pi*t*1.37)
    return path


def _through(g, u):
    # Vector Catmull-Rom with one set of control points for each lock.
    u = np.clip(u*(g.shape[1]-1),0,g.shape[1]-1.00001)
    i = u.astype(int)
    v = (u-i)[:,:,None]
    row = np.arange(len(g))[:,None]
    a,b,c,d = [g[row,np.clip(i+j,0,g.shape[1]-1)] for j in (-1,0,1,2)]
    return b+.5*v*((c-a)+v*((2*a-5*b+4*c-d)+v*(3*(b-c)+d-a)))


def _locks(rng, curves, n, k, layer):
    """A lock narrows toward its end, then breaks apart again. Some cut
    ends curl out a little farther. Avoid a continuous line of tips."""
    outer = layer != 0
    stray = layer == 2
    guides = np.array(curves,float)
    # Shape larger sections together. Keep the wisps fine and independent.
    count = min(n, max(2,round(n/(4 if stray else 48 if outer else 60))))
    index = np.arange(n)*count//n
    f = (np.arange(count)+rng.uniform(0,1,count))/count
    # Sample smoothly across sections.
    f += .014*np.sin(8.7*f+.6)+.015*np.sin(44.6*f+.2)
    g = _through(guides.transpose(1,0,2),f[None,:]).transpose(1,0,2)
    m = g.shape[1]
    v = np.linspace(0,1,m)[None,:,None]
    # Direction out from the skull at each knot.
    axis = (g-[0,-55,1565])/[80,96,90]
    axis[:,:,2] = np.maximum(0,axis[:,:,2])
    axis /= np.maximum(.1,np.linalg.norm(axis,axis=2,keepdims=True))
    crown = _ease(1590,1640,g[:,:,2:])
    lift = rng.normal(1.7 if outer else -4.7,2.5 if outer else 3.7,(count,1,1))
    if stray:
        lift += rng.uniform(3.,11.,(count,1,1))
    shoulder = (.61*np.sin(25*f+1.4)+.38*np.cos(51*f+.89)+.36*np.sin(93.3*f))[:,None,None]
    bend = np.sin(v*8-31*f[:,None,None])
    g += axis*(lift+4.3*shoulder+(4.1-1.5*crown)*bend)*_ease(.01,.28,v)
    g += (.39+v)*np.sin(9*v+rng.uniform(-3,3,(count,1,3)))*(3.0 if outer else 1.6)
    g += rng.normal(0,1.64 if outer else 2.35,g.shape)
    g += (rng.normal(0,[5.1,5.7,9.1],(count,1,3))*(v**3))
    # Each main sheet has a few layers growing through it, at different lengths.
    stop = np.clip(rng.normal(.976,.055,(count,1)),.73,1.04)
    stop -= (rng.uniform(size=(count,1))<.20)*rng.uniform(.075,.22,(count,1))
    t = np.linspace(0,1,k)[None,:]
    u = np.minimum(1,t*np.clip(stop[index]+rng.normal(0,.037,(n,1)),.56,1.))
    p = _through(g[index],u)
    for _ in range(3):
        p[:,1:-1] += .20*(p[:,2:]+p[:,:-2]-2*p[:,1:-1])
    v = t[:,:,None]
    split = rng.random((n,1,1)) < (.12 if outer else .053)
    width = .84 if stray else .88 if outer else 1.45
    start = rng.normal(0,width*1.36,(n,1,3))
    end = rng.normal(0,width,(n,1,3))
    p += start*(1-v)+end*v**2 + rng.normal(0,width*.65,(n,1,3))*np.sin(v*np.pi)
    p += rng.normal(0,[1.6,1.8,3.2],(n,1,3))*(1+split*1.7)*v**5
    phase = rng.uniform(-np.pi,np.pi,(n,1,3))
    wave = np.sin(phase+v*10.5)+.46*np.sin(3.2*phase+v*18.8)
    p += rng.uniform(.27,.91,(n,1,1))*(.96+split*2.3)*wave
    p += rng.normal(0,.119,p.shape)
    return p


def _foundation(hk, surf, rng, n, k):
    # A short dense underlayer. Start on skin triangles along an irregular
    # hairline, sweep the temples well back and leave both ears clear.
    pts = surf.co[surf.tv].mean(axis=1)*1000
    x,y,z = pts.T
    a = np.abs(x)
    hairline = 1614 + 3.1*np.sin(x*.11) - 12*_ease(26,62,a)
    ear = surf.groups['ears']>.5
    front = _ease(hairline-3,hairline+6,z)
    temple = (_ease(-88-25*_ease(1564,1607,z),-78-25*_ease(1564,1607,z),y)
              *_ease(1537,1555,z))
    neck = _ease(-35,-21,y)*_ease(1474+25*(a/80)**2,1492+25*(a/80)**2,z)
    weight = np.maximum(np.maximum(front,temple),neck)*surf.body_tri*~ear[surf.tv].any(axis=1)
    roots,norm,_,_,_ = surf.sample(weight,n,rng)
    roots *= 1000
    x,y,z = roots.T
    s = np.sign(x-(20.-8*_ease(-125,-30,y)))
    side = _ease(15,73,abs(x))
    rear = _ease(-81,-6,y)
    top = _ease(1550,1642,z)
    direction = np.stack((s*(1-side)*(1-rear),.39+.55*side+.33*rear,.44*top-.8*side-.93*rear),1)
    direction += rng.normal(0,.16,(n,3))
    tangent = hk._unit(direction-norm*np.sum(direction*norm,axis=1,keepdims=True))
    t = np.linspace(0,1,k)[None,:,None]
    length = rng.uniform(23.,62.,(n,1,1))
    length *= 1.-.47*_ease(1567,1518,z[:,None,None])
    lift = rng.uniform(1.2,7.8,(n,1,1))
    dist = length*t
    bend = dist**2/177*top[:,None,None]
    layer = roots[:,None]+tangent[:,None]*dist + norm[:,None]*(lift*np.sin(2*t)-.28-bend)
    layer[:,:,2] -= 6.5*t[0,:,0]**2
    layer += np.sin(rng.uniform(-3,3,(n,1,3))+t*7.7)*t*1.1
    return layer


def _loose_ends(n,k):
    # Fine crossing strands and small curls in the spaces between layers.
    rng = np.random.default_rng(6623+k)
    guides = np.asarray([
       [(13,-115,1622),(11,-147,1628),(-7,-156,1616),(-19,-159,1595),
        (-30,-156,1585),(-43,-146,1589)],
       [(19,-114,1633),(9,-149,1645),(-14,-156,1640),(-38,-162,1612),
        (-58,-152,1585),(-58,-145,1570)],
       [(22,-127,1615),(31,-146,1621),(47,-148,1608),(58,-149,1584),
        (70,-127,1571),(73,-119,1547)],
       [(20,-103,1631),(15,-128,1657),(28,-136,1653),(47,-146,1632),
        (59,-150,1609),(68,-142,1601)],
       [(21,-88,1643),(32,-103,1664),(28,-121,1667),(13,-142,1656),
        (-15,-158,1642),(-36,-157,1618)],
       [(29,-111,1620),(25,-128,1645),(16,-136,1653),(-6,-147,1657),
        (-25,-160,1641),(-49,-158,1626)],
       [(17,-57,1631),(12,-89,1664),(25,-116,1674),(43,-118,1665),
        (64,-105,1654),(77,-89,1631)],
       [(19,-66,1643),(6,-85,1677),(-29,-101,1681),(-61,-121,1667),
        (-81,-127,1644),(-85,-124,1612)],
       [(-47,-38,1603),(-83,-65,1631),(-106,-74,1603),(-106,-71,1562),
        (-97,-80,1529),(-104,-83,1514)],
       [(49,-54,1603),(83,-61,1630),(103,-61,1618),(105,-69,1591),
        (88,-41,1574),(90,-22,1545)],
       [(41,-9,1540),(67,4,1524),(71,-5,1499),(73,-5,1469),
        (86,1,1456),(93,19,1461)],
       [(-51,-9,1553),(-85,-16,1537),(-83,-6,1496),(-78,-11,1471),
        (-94,-5,1463),(-100,6,1473)]],float)
    f = np.linspace(0,1,6)[None,:,None]
    paths = guides[np.arange(n)//7%len(guides)]
    freq = rng.uniform(4,9,(n//7+1,1,1))[np.arange(n)//7]
    paths += np.sin(f*freq+rng.uniform(-3,3,(n//7+1,1,3))[np.arange(n)//7])*[5,4.5,5.4]
    paths += rng.normal(0,1.76,(n,1,3))
    t = np.linspace(0,1,k)[None,:]
    pts = _through(paths,t*rng.uniform(.84,1.05,(n,1)))
    pts += np.sin(t[:,:,None]*13.4+rng.uniform(-3,3,(n,1,3)))*.89
    return pts


def _scalp(surf):
    """Root only on the scalp, including the fine border above each temple."""
    from mathutils.bvhtree import BVHTree
    co = surf.co*1000.
    tri = surf.tv[surf.body_tri]
    x,y,z = co[tri].mean(1).T
    a = abs(x)
    top = z > 1611 + 2.4*np.sin(.17*x)-12*_ease(26,54,a)
    temple = (y > -80-28*_ease(1560,1606,z)) & (z>1542)
    back = (y > -29) & (z>1479+20*(a/80)**2)
    keep = (top|temple|back) & (surf.groups['ears'][tri]<.5).all(1)
    return BVHTree.FromPolygons(co,tri[keep],all_triangles=True)


def _recut(scalp, p, cuts, layer, ends):
    """Section a swept guide into overlapping shorter locks. Each section
    has its own root on the head and keeps the wave of its parent guide."""
    n,k,_ = p.shape
    rng = np.random.default_rng(3804+layer)
    guide = np.searchsorted(cuts[1:],np.arange(n),side='right')
    lock = np.arange(n)//(60,48,4)[layer]
    m = lock[-1]+1
    # Tips nest over the ear on the right. Behind the opposite ear use
    # shorter locks, kept close and held by the tuck.
    length = np.array([140.,104.,111.,129.,95.,138.,122.,134.])[guide]
    length *= rng.uniform(.86,1.08,m)[lock] + rng.normal(.0,.037,n)
    length[ends] *= 1.35
    t = np.linspace(0.,1.,k)[None,:]
    seg = np.linalg.norm(np.diff(p,axis=1),axis=2)
    dist = np.column_stack((np.zeros(n),np.cumsum(seg,axis=1)))
    span = dist[:,-1]
    start = rng.beta(.66,.53,m)[lock]
    start = np.where(guide>=3,np.maximum(start,rng.uniform(.46,1,m)[lock]),start)
    # Let the underlayers reach the jaw and join up behind the ears.
    start = np.where(guide>=3, .58+.42*start, start)
    start = np.clip(start+rng.normal(0,.024,n),0,1)
    portion = np.maximum(0,span-length)
    # Longer sweep across the crown above the short layers. Leave some
    # distance between the tips of the upper and lower sections.
    sweep = (rng.uniform(0,1,m)[lock] < (.20,.42,.48)[layer]) & (guide < 3)
    portion[sweep] *= .26
    portion[ends] = 0.
    start[guide==2] = .15
    # Interpolate by distance to keep a root near a bend from forming a hook.
    d = (start*portion)[:,None]+t*(span-portion)[:,None]
    j = np.zeros(d.shape,dtype=int)
    for s in range(1,k-1):
        j += d > dist[:,s:s+1]
    row = np.arange(n)[:,None]
    u = (j + (d-dist[row,j])/np.maximum(.001,seg[row,j]))/(k-1)
    q = _through(p,u)
    # Separate the lengths from one another. Lift the dry ends a little,
    # with coherent sections breaking away from the contour of the wave.
    t = t[:,:,None]
    free = _ease(74,106,length)[:,None,None]
    turn = rng.normal(0,[3.2,3.3,3.1],(m,1,3))[lock]
    bend = rng.normal(0,[1.5,1.6,1.6],(m,1,3))[lock]
    wiggle = np.sin(t*8.2+rng.uniform(0,6.28,(m,1,3))[lock])
    q += (.36+.64*free)*(turn*t**3 + bend*wiggle*t)
    q += rng.normal(0,1.12,(n,1,3))*t**2
    # Keep the hair swept back from the outside of the right brow.
    x,y,z = q.transpose(2,0,1)
    temple = _ease(-5,-38,x)*_ease(-87,-134,y)*_ease(1620,1581,z)*_ease(1509,1540,z)
    x -= temple*(4.3+4.1*_ease(-84,-64,x))
    z += temple*4.5
    # A few locks undercut the others on the longer side. The curved edges
    # step from temple to cheek rather than following a straight hem.
    edge = _ease(-65,-84,x)*_ease(1627,1547,z)
    x += edge*(5.9*np.sin(.154*y+.027*z)+3.4*np.sin(.26*y-.055*z))
    z += edge*_ease(1567,1505,z)*(6.1*np.cos(.11*y+.013*z)-3.)
    y += edge*3.5*np.sin(.11*x+.08*z-.06*y)
    # Keep the tuck compact. Push a wave up in front of and behind it.
    ear = _ease(48,79,x)*_ease(1660,1586,z)*_ease(1530,1568,z)
    x += ear*(2.+4.7*np.cos(.159*y-.033*z)+2.8*np.sin(.35*y+.13*z))
    y += ear*3.9*np.sin(.128*y+.054*z)
    for _ in range(2):
        q[:,1:-1] += .13*(q[:,2:]+q[:,:-2]-2*q[:,1:-1])
    # A tapered blend from each actual follicle into the lock.
    hits = [scalp.find_nearest(x) for x in q[:,0]]
    root = np.array([hit[0] for hit in hits])-.26*np.array([hit[1] for hit in hits])
    shift = (root-q[:,0])[:,None,:]
    q += shift*(1.-_ease(.0,.39,t))**1.75
    p[:] = q


# Upper locks caught by the breeze. Alternate short ends reaching a
# neighbour's middle with longer ones which lie over the ear and turn.
_COVER = [
    [(19,-117,1634),(32,-139,1651),(49,-142,1644),(75,-122,1627),
     (89,-110,1600),(93,-84,1587),(91,-62,1581)],
    [(22,-88,1642),(35,-121,1666),(62,-124,1653),(81,-107,1634),
     (95,-95,1605),(99,-76,1585),(93,-47,1572)],
    [(25,-67,1644),(44,-96,1672),(67,-100,1663),(86,-92,1640),
     (100,-83,1613),(105,-61,1597),(97,-38,1577)],
    [(28,-43,1641),(49,-71,1667),(79,-62,1657),(94,-63,1631),
     (105,-61,1608),(106,-40,1581),(99,-29,1556)],
    [(22,-36,1642),(34,-51,1666),(62,-42,1665),(87,-29,1641),
     (100,-25,1609),(94,-29,1581),(93,-18,1565)],
    [(45,-108,1609),(69,-126,1614),(86,-115,1594),(85,-93,1574),
     (93,-69,1578),(96,-44,1567),(88,-26,1554)],
    [(41,-105,1611),(60,-135,1607),(75,-124,1583),(78,-107,1560),
     (73,-117,1547),(69,-132,1538),(61,-135,1521)],
    [(31,-72,1641),(30,-95,1668),(5,-101,1682),(-26,-103,1677),
     (-60,-104,1658),(-74,-121,1642),(-93,-115,1624)],
    [(23,-95,1642),(17,-115,1664),(-7,-125,1678),(-25,-127,1672),
     (-53,-132,1659),(-76,-123,1636),(-89,-129,1610)],
    [(12,-56,1641),(8,-67,1670),(-11,-73,1679),(-38,-76,1671),
     (-67,-76,1653),(-87,-70,1624),(-102,-72,1614)],
    [(-30,-114,1628),(-47,-147,1634),(-58,-160,1619),(-62,-160,1600),
     (-54,-159,1586),(-48,-156,1576),(-56,-151,1573)],
    [(-38,-120,1621),(-63,-152,1621),(-70,-151,1597),(-72,-141,1578),
     (-66,-122,1568),(-64,-104,1559),(-69,-89,1545)],
    [(-46,-110,1611),(-78,-138,1624),(-87,-132,1592),(-80,-116,1571),
     (-75,-91,1555),(-73,-80,1538),(-66,-88,1511)],
    [(-56,-92,1612),(-89,-115,1612),(-98,-109,1573),(-93,-84,1542),
     (-79,-78,1520),(-76,-88,1503),(-72,-87,1490)],
    [(-49,-73,1610),(-92,-90,1618),(-109,-91,1592),(-105,-89,1557),
     (-97,-72,1530),(-84,-79,1517),(-89,-80,1507)],
    [(-52,-57,1591),(-93,-59,1605),(-103,-68,1587),(-103,-61,1546),
     (-95,-68,1526),(-99,-71,1503),(-88,-79,1488)],
    [(-44,-38,1581),(-79,-44,1588),(-93,-43,1569),(-94,-39,1535),
     (-85,-50,1508),(-96,-44,1486),(-109,-28,1497)],
    [(-47,-25,1563),(-80,-27,1561),(-88,-29,1529),(-90,-27,1509),
     (-102,-26,1495),(-100,-16,1473),(-81,-13,1469)],
    [(-46,-10,1552),(-69,8,1540),(-79,8,1516),(-86,10,1493),
     (-86,9,1475),(-95,17,1470),(-110,26,1481)],
    [(51,-23,1572),(83,-20,1575),(95,-16,1548),(93,-20,1528),
     (83,-23,1505),(92,-23,1489),(100,-19,1490)],
    [(49,-13,1566),(74,0,1564),(88,-6,1534),(82,-6,1517),
     (76,-14,1490),(82,-5,1476),(98,3,1481)],
    [(43,0,1550),(61,14,1538),(71,18,1516),(71,10,1493),
     (80,11,1471),(86,22,1469),(90,30,1478)],
    # Three shorter, independent waves above the right ear, then
    # a little undercurl behind it where light passes through the ends.
    [(-52,-89,1607),(-83,-110,1614),(-95,-103,1590),(-101,-87,1569),
     (-97,-94,1544),(-85,-95,1519),(-87,-82,1502)],
    [(-54,-71,1613),(-93,-93,1613),(-106,-87,1579),(-102,-78,1559),
     (-95,-84,1532),(-84,-79,1504),(-92,-62,1490)],
    [(-45,-71,1614),(-96,-65,1623),(-107,-64,1589),(-105,-54,1553),
     (-103,-58,1526),(-93,-61,1500),(-85,-49,1483)],
    [(-52,-39,1575),(-82,-46,1567),(-99,-41,1538),(-95,-37,1513),
     (-87,-42,1490),(-92,-34,1475),(-101,-24,1480)]]


def _forelocks(scalp, n, k, layer):
    """Small waves at the front of the part growing against the main sweep."""
    rng = np.random.default_rng(911+layer)
    rails = np.array([
        [(13,-134,1622),(15,-151,1627),(24,-157,1625),(34,-158,1612),
         (41,-156,1599),(50,-149,1591),(62,-141,1589)],
        [(13,-125,1628),(19,-148,1638),(35,-153,1632),(47,-153,1617),
         (54,-153,1603),(65,-143,1593),(76,-127,1587)],
        [(21,-124,1634),(24,-142,1644),(38,-147,1641),(52,-146,1624),
         (61,-140,1604),(74,-127,1598),(82,-108,1592)],
        [(26,-117,1634),(24,-143,1643),(8,-155,1636),(-5,-162,1622),
         (-21,-163,1604),(-38,-161,1591),(-45,-151,1586)],
        [(33,-107,1635),(28,-136,1655),(10,-153,1650),(-6,-162,1634),
         (-22,-164,1622),(-42,-158,1614),(-54,-155,1607)],
        [(26,-95,1640),(26,-124,1666),(10,-142,1661),(-16,-152,1649),
         (-44,-150,1637),(-60,-143,1617),(-78,-137,1606)],
        [(15,-91,1640),(22,-123,1663),(42,-128,1660),(58,-129,1641),
         (70,-128,1620),(81,-116,1609),(93,-93,1609)]],float)
    rails = np.concatenate((rails,_COVER))
    index = np.arange(n)//(5 if layer==2 else 23)
    m = index[-1]+1
    rails = rails[np.arange(m)%len(rails)]
    v = np.linspace(0,1,7)[None,:,None]
    rails += rng.normal(0,[3.1,3.7,4.1],(m,1,3))
    rails += np.sin(v*6.5+rng.uniform(-3,3,(m,1,3)))*rng.uniform(1.,3.7,(m,1,1))
    rails += rng.normal(0,[6.,4.6,5.7],(m,1,3))*v**2
    t = np.linspace(0,1,k)[None,:]
    stop = np.clip(rng.normal(.91,.06,m)[index]+rng.normal(0,.041,n),.59,1)
    p = _through(rails[index],t*stop[:,None])
    p += rng.normal(0,.84,(n,1,3))
    p += np.sin(rng.uniform(-3.,3.,(n,1,3))+t[:,:,None]*12.1)*rng.uniform(.29,1.09,(n,1,1))
    p += rng.normal(0,1.7,(n,1,3))*t[:,:,None]**4
    # Fan the roots into the part instead of lining up the small humps
    # at the front. Open the temple above the outer end of the eyebrow.
    x,y,z = p.transpose(2,0,1)
    along = _ease(1597,1642,z)*_ease(53.,26.,abs(x))*_ease(-56,-108,y)
    y += along*rng.uniform(-2.5,2.5,(m,1))[index]
    x += along*rng.normal(0,2.4,(m,1))[index]
    z -= 2.1*along
    high = _ease(-8,-38,x)*_ease(-115,-149,y)*_ease(1619,1575,z)*_ease(1525,1563,z)
    x -= high*6
    z += high*4
    high = _ease(6,32,x)*_ease(-113,-146,y)*_ease(1620,1580,z)*_ease(1530,1573,z)
    x += 4.7*high
    z += 4.6*high
    if layer==2:
        p[:,:,1] -= rng.uniform(-1,7,(n,1))*np.sin(t*3.4)
    for _ in range(2):
        p[:,1:-1] += .18*(p[:,2:]+p[:,:-2]-2*p[:,1:-1])
    hits = [scalp.find_nearest(x) for x in p[:,0]]
    root = np.array([h[0] for h in hits])-.25*np.array([h[1] for h in hits])
    p += (root-p[:,0])[:,None,:]*(1.-_ease(0,.29,t[:,:,None]))**1.5
    return p


def _locks_in_sun(cu,p,index,layer):
    # Neighbouring fibres in an exposed lock weather together. Drive
    # pigment, leave the specular colour and the shadow alone.
    rng = np.random.default_rng(13940+layer)
    n,k = p.shape[:2]
    lengths = np.linalg.norm(np.diff(p,axis=1),axis=2).sum(1)
    block = np.arange(n)//(5 if layer==2 else 24)
    shift = rng.normal(.005,.051,block[-1]+1)[block]
    block = np.arange(len(index))//(5 if layer==2 else 23)
    shift[index] = rng.normal(-.012,.082,block[-1]+1)[block]
    shift += .029*_ease(96,39,lengths)
    # The outermost layer across her part has had the most summer sun.
    x,y,z = p[:,k//2].T
    exposed = _ease(1596,1646,z)*_ease(-67,-146,y)*_ease(75,34,abs(x))
    temple = _ease(-70,-92,x)*_ease(1610,1555,z)*_ease(-4,-56,y)
    shift -= .079*exposed + .091*temple + .021*(layer>0)
    shift = np.clip(shift,-.175,.105)*rng.uniform(.83,1.17,n)
    deep = cu.attributes.new('GREEN_copper_depth','FLOAT','CURVE')
    deep.data.foreach_set('value',np.float32(shift))
    for mat in cu.materials:
        nt = mat.node_tree
        h = next(n for n in nt.nodes if n.type=='BSDF_HAIR_PRINCIPLED')
        h.inputs['Random Color'].default_value = .182
        d = nt.nodes.new('ShaderNodeAttribute')
        d.attribute_name = deep.name
        mel = h.inputs['Melanin']
        add = nt.nodes.new('ShaderNodeMath')
        add.operation = 'ADD'
        add.use_clamp = True
        if mel.is_linked:
            nt.links.new(mel.links[0].from_socket,add.inputs[0])
        else:
            add.inputs[0].default_value = mel.default_value
        nt.links.new(d.outputs['Fac'],add.inputs[1])
        nt.links.new(add.outputs[0],mel)


def _overlapping(scalp, n, k, layer):
    """Separate short surface waves which cross the larger combed sections.
    A few end before the main sheet, others turn out to catch the sun.
    """
    guides = np.array([
        # Front of the part, left temple and sweep over the ear.
        [(16,-117,1624),(19,-144,1636),(30,-159,1636),(47,-161,1621),
         (53,-159,1601),(62,-152,1586),(77,-140,1582),(76,-128,1570)],
        [(28,-104,1632),(39,-141,1648),(59,-151,1634),(66,-146,1614),
         (73,-139,1596),(84,-118,1584),(89,-103,1567),(84,-95,1562)],
        [(16,-118,1614),(29,-142,1627),(40,-155,1618),(42,-161,1603),
         (48,-159,1591),(55,-153,1586),(58,-151,1574),(64,-141,1571)],
        [(33,-115,1620),(56,-142,1626),(71,-141,1612),(73,-137,1599),
         (86,-124,1593),(90,-105,1586),(88,-95,1577),(80,-96,1560)],
        [(41,-104,1619),(72,-133,1634),(92,-120,1612),(96,-97,1597),
         (102,-81,1594),(105,-63,1581),(101,-50,1565),(89,-33,1565)],
        [(49,-98,1611),(76,-126,1628),(90,-112,1606),(93,-94,1585),
         (97,-83,1577),(91,-71,1573),(93,-58,1575),(96,-42,1560)],
        [(50,-96,1597),(61,-124,1607),(73,-135,1596),(74,-137,1579),
         (67,-134,1568),(66,-128,1553),(73,-116,1546),(70,-111,1537)],
        # Right temple. A small break in the heavy sweep beside the part.
        [(19,-124,1621),(9,-152,1636),(-14,-163,1630),(-24,-171,1614),
         (-38,-172,1601),(-57,-165,1595),(-59,-151,1586),(-56,-139,1579)],
        [(10,-118,1625),(-4,-152,1635),(-13,-168,1627),(-20,-175,1607),
         (-31,-170,1596),(-47,-167,1591),(-54,-162,1580),(-64,-143,1574)],
        [(20,-119,1623),(15,-152,1635),(6,-158,1622),(-5,-159,1614),
         (-19,-162,1608),(-26,-158,1590),(-41,-157,1584),(-49,-142,1588)],
        [(-25,-107,1627),(-48,-144,1640),(-70,-156,1626),(-73,-154,1601),
         (-65,-163,1582),(-69,-152,1566),(-81,-119,1559),(-82,-89,1531)],
        [(-33,-101,1622),(-56,-133,1630),(-74,-154,1608),(-80,-151,1593),
         (-71,-142,1570),(-69,-122,1558),(-76,-105,1543),(-70,-91,1523)],
        [(-43,-101,1620),(-70,-135,1635),(-79,-149,1614),(-69,-157,1604),
         (-69,-161,1591),(-74,-153,1576),(-91,-126,1573),(-92,-120,1559)],
        # A break over the ear, a wave swallowing its neighbour.
        [(-47,-94,1604),(-85,-123,1614),(-99,-118,1597),(-106,-94,1585),
         (-105,-87,1564),(-98,-97,1545),(-88,-92,1520),(-89,-75,1512)],
        [(-58,-72,1608),(-95,-86,1613),(-111,-81,1583),(-113,-70,1562),
         (-107,-74,1546),(-103,-89,1537),(-91,-90,1521),(-92,-70,1503)],
        [(-49,-58,1608),(-92,-71,1614),(-104,-72,1597),(-108,-83,1566),
         (-112,-71,1534),(-101,-48,1528),(-100,-37,1500),(-105,-48,1491)],
        # Loose wave off the ridge in front.
        [(17,-90,1638),(9,-119,1660),(-7,-143,1668),(-15,-158,1661),
         (-22,-165,1653),(-38,-174,1639),(-44,-170,1620),(-61,-159,1604)],
        [(13,-110,1632),(14,-139,1643),(7,-158,1642),(-4,-169,1636),
         (-20,-177,1621),(-39,-170,1611),(-47,-167,1598),(-61,-156,1596)],
        [(21,-95,1638),(21,-120,1655),(6,-140,1663),(-14,-157,1659),
         (-26,-169,1647),(-41,-171,1635),(-58,-162,1616),(-69,-136,1608)],
        # Short sections curving down behind the exposed ear. Their
        # terminal arcs overlap without flaring in the same direction.
        [(48,-28,1577),(70,-6,1588),(87,-9,1565),(86,-12,1540),
         (88,-13,1526),(89,-18,1510),(87,-16,1489),(93,4,1488)],
        [(50,-14,1567),(71,5,1564),(86,5,1541),(92,-10,1524),
         (88,-18,1503),(83,-9,1490),(91,2,1485),(90,21,1495)],
        [(53,-23,1573),(79,-8,1575),(87,-10,1550),(92,-23,1528),
         (94,-29,1519),(89,-21,1504),(91,-9,1498),(102,2,1505)]
    ],float)
    rng = np.random.default_rng(12876+layer)
    bundles = np.arange(n)//(4 if layer==2 else 36)
    count = bundles[-1]+1
    v = np.linspace(0.,1.,8)[None,:,None]
    q = guides[np.arange(count)%len(guides)]
    q += rng.normal(0,[3.6,3.6,4.1],(count,1,3))
    q += rng.normal(0,[4.1,5.6,6.4],(count,1,3))*v**2
    q += np.sin(v*7.3+rng.uniform(-3,3,(count,1,3)))*2.2
    tt = np.linspace(0.,1.,k)[None,:]
    u = tt*np.clip(rng.normal(.943,.056,(n,1)),.72,1.)
    p = _through(q[bundles],u)
    t = tt[:,:,None]
    p += rng.normal(0,1.66,(n,1,3))*(1.19-.49*t)
    p += np.sin(t*rng.uniform(7.,14.,(n,1,1))+rng.uniform(-3,3,(n,1,3)))*.77
    p += rng.normal(0,1.57,(n,1,3))*t**3
    if layer == 2:
        p[:,:,1] -= rng.uniform(.88,9.8,(n,1))*np.sin(tt*3.4)
    for _ in range(2):
        p[:,1:-1] += .19*(p[:,2:]+p[:,:-2]-2*p[:,1:-1])
    hits = [scalp.find_nearest(pt) for pt in p[:,0]]
    root = np.array([h[0] for h in hits])-.25*np.array([h[1] for h in hits])
    p += (root-p[:,0])[:,None,:]*(1.-_ease(0,.33,t))**1.48
    x,y,z = p.transpose(2,0,1)
    forehead = _ease(-95,-143,y)*_ease(29,58,x)*_ease(1614,1582,z)*tt
    z += forehead*5.1
    x += forehead*3.
    temple = _ease(-36,-64,x)*_ease(1588,1552,z)*_ease(-77,-114,y)*tt
    y += temple*(8.3+12.5*_ease(-109,-143,y))
    for i in range(2):
        part = _ease(1601,1634,z)*_ease(45,27,abs(x))
        p[:,1:-1] += .21*part[:,1:-1,None]*(p[:,2:]+p[:,:-2]-2*p[:,1:-1])
    return p


def _texture_cut(points,t,layer):
    """Leave soft ridges in the waves with daylight between the ends."""
    x,y,z = points.transpose(2,0,1)
    free = _ease(.025,.4,t)
    # The open temple sweeps away from the cheek and over the ear.
    sweep = _ease(-38,-62,x)*_ease(1587,1557,z)*_ease(-68,-114,y)*free
    y += sweep*(7.+8.5*_ease(-93,-116,y))
    x += free*_ease(-72,-109,x)*_ease(1630,1560,z)*4.7
    # Follow the breast of the wave from the part, then break it across
    # a second, broader one at cheekbone height.
    right = .67*_ease(3,-47,x)*_ease(-32,-117,y)*_ease(1531,1578,z)*free
    a = .096*z-.051*x+.015*y
    b = .205*z-.073*x+.009*y
    y -= right*(4.7*np.cos(a)+2.75*np.sin(b)+1.38*np.cos(.287*z+.053*y))
    z += right*(3.35*np.sin(a)-2.3*np.cos(b))
    # Loosen the contour of the far side and angle the tips back.
    bank = _ease(-58,-94,x)*_ease(1653,1571,z)*_ease(-129,-82,y)*free
    wave = .094*z-.074*y
    x += bank*(4.8*np.cos(wave)+3.4*np.sin(.213*y+.046*z))
    turn = .48*bank*_ease(1572,1502,z)
    z += turn*(7.5*np.sin(.20*y+.037*x)+3.1*_ease(-50,-83,y))
    y += turn*4.8*np.sin(wave+.8)
    # Let the shorter side sit in several ridges over the tuck.
    left = (.34+.49*_ease(-152,-91,y))*_ease(-2,70,x)*_ease(1553,1593,z)*_ease(3,-93,y)*free
    roll = .105*z+.087*x-.02*y
    z += left*(4.3*np.cos(roll)+2.4*np.sin(.225*z+.178*x-.04*y))
    y -= left*(4.5*np.sin(roll)+2.36*np.cos(.225*z+.169*x-.04*y))
    x += left*(3.8*np.cos(roll-.81)+1.43*np.cos(.132*y-.117*z))
    # One short curl under the nape, one tipping outwards.
    ends = .33*_ease(1542,1480,z)*_ease(-46,-17,y)*_ease(28,62,x)*free
    out = .205*y+.037*x
    z += ends*(5.3*np.cos(out)+1.)
    x += ends*(5.6*np.sin(out+.5)-4.8*_ease(.6,1.,t))
    y += ends*(6.5*np.sin(out+.29)+2.)
    stray = _ease(1535,1488,z)*_ease(-54,-3,y)*_ease(34,76,x)*_ease(.58,1.,t)
    x -= stray*6.8
    y -= stray*6.2
    z += stray*4.2
    for i in range(2):
        points[:,1:-1] += .14*(points[:,2:]+points[:,:-2]-2*points[:,1:-1])


def _behind_ear(scalp, points, t, layer, side):
    """Brush the underlayers behind the left ear and over the right.
    The inside turn rests against the neck as the outer wave swings."""
    n,k = points.shape[:2]
    rails = [
        [(50,-82,1613),(78,-68,1612),(89,-52,1586),(94,-40,1548),
         (91,-41,1518),(79,-48,1489),(62,-55,1469)],
        [(50,-72,1607),(78,-47,1604),(84,-33,1576),(84,-26,1549),
         (80,-30,1516),(65,-45,1482),(55,-57,1461)],
        [(49,-61,1614),(80,-38,1620),(86,-22,1589),(79,-24,1547),
         (70,-29,1511),(59,-31,1484),(56,-39,1461)],
        [(52,-42,1605),(87,-31,1617),(96,-17,1583),(96,-15,1541),
         (92,-17,1512),(81,-17,1484),(65,-29,1465)],
        [(47,-20,1580),(77,-2,1592),(80,4,1552),(76,4,1521),
         (71,0,1495),(65,0,1473),(54,-13,1461)]]
    rails = np.array(rails,float)
    if not side:
        # The short inner layers follow the fold behind the left ear
        # and turn forward against the neck, under the swinging ends.
        rails = np.array([
            [(53,-55,1604),(82,-39,1591),(83,-26,1560),(79,-24,1527),
             (77,-33,1508),(69,-48,1488),(60,-54,1466)],
            [(54,-49,1603),(84,-34,1586),(86,-23,1556),(80,-24,1526),
             (73,-31,1507),(64,-44,1480),(61,-50,1460)],
            [(48,-32,1593),(79,-16,1581),(83,-13,1553),(75,-16,1520),
             (70,-23,1504),(62,-32,1479),(59,-39,1461)],
            [(54,-30,1585),(80,-11,1577),(80,-9,1557),(76,-7,1524),
             (69,-16,1499),(64,-20,1475),(50,-29,1466)]],float)
    if side < 0:
        rails[:,:,0] *= -1
        rails[:,:,1] -= (34,33,30,23,13,7,1)
        rails[0] = [(-45,-99,1616),(-73,-114,1626),(-87,-118,1590),
                    (-86,-111,1551),(-73,-103,1516),(-69,-94,1492),(-63,-88,1476)]
    rng = np.random.default_rng(1880+side+layer)
    p = _locks(rng,rails,n,k,layer)
    if not side:
        guide = _through(rails.transpose(1,0,2),np.linspace(.0,1.,n)[None,:]).transpose(1,0,2)
        p += .75*(_through(guide,t)-p)*_ease(.32,.88,t[:,:,None])
    hits = [scalp.find_nearest(v) for v in p[:,0]]
    root = np.array([h[0]-.25*h[1] for h in hits])
    p += (root-p[:,0])[:,None,:]*(1.-_ease(.0,.35,t[:,:,None]))**2
    # Roll the fall around the upper rim and the lobe.
    x,y,z=p.transpose(2,0,1)
    ear=_ease(1580.,1559.,z)*_ease(1481.,1505.,z)*_ease(-89.,-69.,y)*_ease(-20.,-36.,y)
    x += side*ear*_ease(71.,79.,abs(x))*np.maximum(0.,85.+6.*_ease(1504.,1530.,z)-abs(x))
    points[:] = p


def _nape(scalp,p,t,layer):
    """Comb the lower layers into the spaces between the side sections.
    The cut edge should stay together from behind as well as in profile."""
    rng = np.random.default_rng(5530+layer)
    n,k = p.shape[:2]
    # Fan down from the occipital ridge. Retain a small curl where
    # the long locks skim past the collar.
    a = np.linspace(-1.26,1.14,n)+rng.normal(0.,.041,n)
    x,y = np.sin(a),np.cos(a)
    guides = np.array([
        (54.*x,-18.+38.*y,1580.+3.*x),(77.*x,-16.+61.*y,1570.+4.*x),
        (83.*x,-13.+64.*y,1542.-5.*x),(76.*x,-14.+58.*y,1510.+4.*x),
        (68.*x,-14.+52.*y,1484.+4.*x),(65.*x,-19.+48.*y,1464.+2.*x*x),
        (67.*x,-18.+47.*y,1461.+4.*x*x)]).transpose(2,0,1)
    p[:] = _through(guides,t*rng.uniform(.92,1.,(n,1)))
    p += rng.normal(0.,2.3,(n,1,3))
    p += rng.normal(0.,(1.8,1.9,3.4),(n,1,3))*t[:,:,None]**3
    p += np.sin(t[:,:,None]*8.9+rng.uniform(-3.,3.,(n,1,3)))*1.34
    hits = [scalp.find_nearest(v) for v in p[:,0]]
    roots = np.array([h[0]-.25*h[1] for h in hits])
    p += (roots-p[:,0])[:,None]*(1.-_ease(0.,.28,t[:,:,None]))**2


def _contour(surf):
    """Radial silhouette, including helix and lobe. Spread the measured
    minimum slightly along and across the fall to clear the ear on turns."""
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons(surf.co*1000.,surf.tv[surf.body_tri],all_triangles=True)
    a = np.arange(171)*np.pi/180.
    u = np.stack((np.sin(a),np.cos(a),np.zeros(len(a))),1)
    radii = np.zeros((90,len(a)))
    for i,line in enumerate(radii):
        origin = (0.,-48.,1424.+2.*i)
        for j,axis in enumerate(u):
            hit = tree.ray_cast(origin+180.*axis,-axis)
            if hit[0] is not None:
                line[j] = 180.-hit[3]
    for axis in (0,1):
        # Allow a bundle of fine curves to bend over the rim together.
        for _ in range(3):
            v = np.swapaxes(radii,axis,0)
            a = v.copy()
            v[1:] = np.maximum(v[1:],a[:-1]-.83)
            v[:-1] = np.maximum(v[:-1],a[1:]-.83)
    return radii


def _clear_skin(p,t,bounds):
    x,y,z = p.transpose(2,0,1)
    rr = np.maximum(np.hypot(x,y+48.),1.)
    angle = np.degrees(np.arctan2(abs(x),y+48.))
    j = np.clip(np.rint(angle).astype(int),0,170)
    i = np.clip(np.rint((z-1424.)*.5).astype(int),0,len(bounds)-1)
    guard = _ease(1600.,1572.,z)*_ease(151.,131.,angle)*_ease(0.,.175,t)
    # A little space over the muscles of the neck when she inclines
    # her head. The ends of the side sections still turn toward it.
    nape = _ease(1490.,1455.,z)*_ease(-84.,-43.,y)
    delta = np.maximum(0.,bounds[i,j]+3.4+12.*nape-rr)*guard
    # Round bends away from the skin. Hold the roots in their follicles.
    for _ in range(4):
        v = delta[:,1:-1]
        v[:] = np.maximum(v,.42*(delta[:,:-2]+delta[:,2:])+.12*v)
    x += x*delta/rr
    y += (y+48.)*delta/rr
    # Reduce inertia only in the layer resting on the skin. Leave the
    # loose outside strands free to follow the existing breeze.
    clearance = rr+delta-bounds[i,j]
    rest = _ease(22.,4.,clearance)*_ease(1601.,1557.,z)*_ease(156.,127.,angle)
    rest[:,1:-1] = np.maximum(rest[:,1:-1],.46*(rest[:,:-2]+rest[:,2:]))
    return 1.-.94*rest


def _parting(scalp,p,t,layer):
    # A few locks fall obliquely across the main waves at the ridge.
    # Each one rises out of the part in the direction of the last stroke.
    x,y,z = p.transpose(2,0,1)
    free = _ease(0.,.27,t)
    crown = _ease(1582.,1652.,z)*_ease(-120.,-45.,y)*free
    y += 6.3*crown*_ease(21.,-28.,y)
    z += (7.8*_g(y,18.,31.)*_ease(102.,49.,abs(x))-
          3.75*_g(y,-74.,43.))*crown
    z -= 5.7*_ease(1652.,1680.,z)*_g(y,-22.,38.)*free
    # Blend the two sheets over the whorl. Below it the wave turns
    # smoothly down the back, with the ends brushing the nape.
    whorl = _g(x,13.,38.)*_g(y,-2.,32.)*_ease(1586.,1650.,z)*free
    z += whorl*8.5
    y += whorl*11.3
    # Ease ridges into one another at the roots. Keep fine strays.
    seam = _ease(1596.,1630.,z)*_ease(56.,15.,abs(x-22.))*_ease(-8.,-91.,y)
    for _ in range(3):
        v = p[:,1:-1]
        v += (.20*seam[:,1:-1,None])*(p[:,2:]+p[:,:-2]-2.*v)
    rng = np.random.default_rng(3478+layer)
    moves = np.array([
      [(22,-111,1625),(30,-144,1641),(32,-157,1639),(39,-162,1624),
       (56,-159,1607),(75,-152,1602),(82,-136,1593)],
      [(20,-94,1635),(25,-132,1658),(47,-148,1653),(65,-146,1633),
       (70,-142,1612),(78,-131,1599),(93,-109,1591)],
      [(21,-79,1640),(24,-107,1662),(48,-126,1665),(75,-125,1649),
       (82,-123,1627),(83,-126,1611),(92,-118,1598)],
      [(17,-103,1620),(23,-144,1640),(12,-166,1634),(-6,-172,1615),
       (-19,-175,1601),(-36,-174,1594),(-47,-162,1581)],
      [(21,-86,1638),(23,-124,1661),(9,-149,1661),(-12,-163,1643),
       (-20,-172,1626),(-34,-171,1613),(-47,-160,1602)],
      [(19,-65,1646),(16,-101,1670),(-5,-131,1669),(-31,-149,1658),
       (-52,-151,1640),(-58,-161,1619),(-59,-160,1606)],
      [(19,-42,1640),(34,-32,1668),(62,-27,1666),(86,-23,1638),
       (96,-20,1608),(101,-16,1589),(99,-8,1560)],
      [(23,-39,1640),(8,-28,1668),(-21,-14,1669),(-47,1,1651),
       (-61,17,1624),(-75,22,1600),(-84,22,1574)]],float)
    # Re-use existing fibres at the break. Short hairs soften the line
    # while the longer tips cross neighbouring sections.
    ix = np.flatnonzero((seam>.54).any(1))[::(15,15,6)[layer]]
    shape = np.arange(len(ix))//(17,11,2)[layer]
    count = shape[-1]+1
    guide = moves[np.arange(count)%len(moves)]
    guide += rng.normal(0.,(2.75,4.2,3.2),(count,1,3))
    guide += rng.normal(0.,(2.6,2.1,1.9),guide.shape)
    q = _through(guide[shape],t*rng.uniform(.69,1.,(len(ix),1)))
    q += rng.normal(0.,1.79,(len(ix),1,3))
    u = t[:,:,None]
    q += rng.normal(0.,1.95,(len(ix),1,3))*u**2
    q += np.sin(rng.uniform(0.,6.28,(len(ix),1,3))+u*10.7)*.89
    q += np.sin(u*np.pi)*rng.normal(0.,1.68,(len(ix),1,3))
    hits = [scalp.find_nearest(pt) for pt in q[:,0]]
    roots = np.array([h[0]-.25*h[1] for h in hits])
    q += (roots-q[:,0])[:,None]*(1.-_ease(0.,.32,u))**2
    for _ in range(2):
        q[:,1:-1] += .185*(q[:,2:]+q[:,:-2]-2.*q[:,1:-1])
    p[ix] = q


def _bob(points,t,layer):
    """Finish the cut on the combined sheets, flyaways and overlapping
    guides. Work down from the ridge above the ears, preserving roots."""
    x,y,z = points.transpose(2,0,1)
    free = _ease(.015,.38,t)
    # Roll out from the temples, in again below the helix. Carry some
    # width around the back of the skull, even on the tucked side.
    rear = _ease(-83.,-14.,y)
    wide = _ease(41.,91.,abs(x))*_ease(1678.,1606.,z)*free
    x += np.sign(x)*wide*(7.3+3.2*rear+2.4*np.sin(.074*z-.029*y))
    y += free*_ease(-30.,30.,y)*_ease(1673.,1604.,z)*7.
    # Ease every guide to the same scissors line. Leave a short curl
    # on either side, with a shallow fall towards the centre of the nape.
    fall = _ease(-131.,-85.,y)*_ease(1585.,1505.,z)*free
    edge = 1480.-15.*rear+2.4*np.sin(x*.096+y*.062)
    length = (21.+14.*rear)*fall
    z -= length
    z += fall*(.78-.12*layer)*np.logaddexp(0.,(edge-z)/6.)*6.
    end = _ease(1530.,1466.,z)*_ease(.55,1.,t)
    x -= end*np.sign(x)*_ease(39.,85.,abs(x))*(8.+3.*rear)
    y -= end*_ease(-16.,44.,y)*9.
    # Open the forehead on both sides of the part. Lift the inner
    # curves first so the fine outer filaments can break the silhouette.
    front = _ease(-101.,-150.,y)*_ease(81.,38.,abs(x))*_ease(1645.,1588.,z)*free
    z += front*(5.6-1.7*layer)
    x += front*(4.3*np.tanh((x-19.)/14.))
    y += front*5.6
    # Carry the long wave back under the occiput without a flare.
    inside = _ease(-48.,-1.,y)*_ease(1541.,1467.,z)*free
    x -= np.sign(x)*inside*_ease(24.,77.,abs(x))*9.5
    y -= inside*9.
    for i in range(2):
        points[:,1:-1] += .12*(points[:,2:]+points[:,:-2]-2*points[:,1:-1])


def _groom(hk, body, parts):
    rng = np.random.default_rng(89519)
    surf = hk._Surface(body)
    scalp = _scalp(surf)
    bounds = _contour(surf)
    guides = (_RIGHT,_LEFT,_FRINGE,_RSIDE,_LSIDE,_neckline(True),_neckline(False))
    for layer, name in enumerate(('hair','tousled','windblown')):
        cu = parts[name].data
        n = len(cu.curves)
        k = len(cu.points)//n
        under = 12100 if layer == 0 else 0
        loose = (1320,1940,355)[layer]
        weights = [20,16,9,15,7,18,15] if layer == 0 else [25,19,12,12,8,16,8]
        amounts = np.round(np.cumsum([0]+weights)*(n-under-loose)/100).astype(int)
        bunches = [_locks(rng, g, num, k, layer) for g,num in zip(guides,np.diff(amounts))]
        bunches.append(_escapes(rng,loose,k,layer))
        if under:
            bunches.append(_foundation(hk,surf,rng,under,k))
        p = np.concatenate(bunches,axis=0)
        t = np.linspace(0.,1.,k)[None,:]
        # Taper and root depth. Use the supplied breeze and inertia with
        # less play where the lock is held by the ear.
        x,y,z = p.transpose(2,0,1)
        part = _ease(1594,1644,z)*_ease(-12,-112,y)*_ease(66,18,abs(x))
        x += part*(4.9+1.3*np.sin(.15*y)+1.8*np.sin(.09*z+.065*y))
        # A wave across the brow and one at the ends of the right section.
        fringe = _ease(-133,-157,y)*_ease(1654,1618,z)*_ease(1546,1587,z)
        z -= fringe*(3.1+1.4*np.sin(.12*x))
        swept = _ease(1545,1576,z)*_ease(1650,1598,z)*_ease(-119,-147,y)
        z += swept*(8.2*_ease(61,23,abs(x)) + 3.8*_ease(-29,17,x))
        x += swept*(7.6*_ease(74,39,abs(x))*np.tanh((x-16)/14))
        side = _ease(-56,-84,x)*_ease(1609,1532,z)
        x += side*(5.8*np.sin(.073*(z-1492)-.03*(y+80))+3.5)
        y += side*5*np.cos(.07*(z-1495)-.033*(y+90))
        z += side*(5.35+_ease(1553,1501,z)*4.4*np.sin(.176*y+.036*x))
        right_locks = _ease(-65,-88,x)*_ease(1602,1542,z)*_ease(-131,-96,y)
        x += right_locks*(2.1*np.sin(.24*y+.041*z)+1.7*np.cos(.151*y-.048*z))
        turnback = _ease(-48,-5,y)*_ease(1513,1463,z)
        flip = turnback*_ease(.79,.99,t)
        x += np.sign(x)*(7.*flip - 4.*turnback)
        y += 5.6*flip-3.1*turnback
        z += 4.8*flip
        # Separate the tucked temple from the free hair at the nape.
        ear = _ease(61,83,x)*_ease(1572,1546,z)*_ease(1502,1520,z)
        y += ear*10*np.tanh((y+59)/4)*_ease(37,17,abs(y+53))
        select = np.array([],dtype=int)
        if layer:
            replace = 805 if layer==1 else 161
            select = np.linspace(0,n-1,replace,dtype=int)
            p[select] = _loose_ends(replace,k)
        _recut(scalp,p[:n-under],amounts,layer,select)
        comb = (2290,3970,318)[layer]
        hairline = np.linspace(7,n-under-1,comb,dtype=int)
        p[hairline] = _forelocks(scalp,comb,k,layer)
        # Raise the short front layer off the forehead. The swept tips
        # brush the temples, with a few much finer strands below.
        free = _ease(.00,.34,t)
        brow = (_ease(-108,-154,y)*_ease(1553,1588,z)*_ease(1650,1610,z)
                *_ease(67,36,abs(x))*free)
        z += brow*(8.1+.69*np.sin(x*.23))
        x += brow*6.1*np.tanh((x-18)/16)
        # Comb the two groups away from the part before they turn over.
        # Keep the odd loose wisp crossing it. Fan each lock out along
        # the hairline to soften the edge where the roots lift.
        if layer<2:
            line = 23.5+.071*(-y-98.)+1.45*np.sin(.077*y)
            dist = x-line
            face = np.tanh((x[:,k//2:k//2+1]-20.)/7.)
            combed = _ease(1599,1636,z)*_ease(1690,1668,z)*_ease(-26,-105,y)
            combed *= _ease(40.,9.,abs(dist))*_ease(0.,.18,t)
            x += combed*(face*1.8-.36*np.minimum(face*dist,1.)*face)
            z -= combed*(2.8*_ease(18.,0.,abs(dist)))
            for _ in range(3):
                p[:,1:-1] += (.21*combed[:,1:-1,None])*(p[:,2:]+p[:,:-2]-2*p[:,1:-1])
        # Round off the roll over the nape, leaving the extreme tips out.
        ends = _ease(-56,-10,y)*_ease(1545,1480,z)*free
        x += (4.5+5.*_ease(.64,.94,t))*_ease(-50,-80,x)*ends
        y -= ends*2.8
        z += ends*(5.8+5.4*_ease(1497,1474,z))
        curl = ends*_ease(.76,.99,t)*_ease(-46,-80,x)
        x -= curl*4.8
        z += 7.1*curl
        # Turn the long ends in just behind the jaw. The shorter waves
        # above them still stand away from the head.
        jaw = _ease(-47,-73,x)*_ease(1552,1488,z)*_ease(-17,-57,y)*free
        x += 6.3*jaw
        # The longer side curls away at the temple, then back over the
        # upper ear. Let its lowest wisps separate from the nape.
        wave = _ease(-55,-85,x)*_ease(1626,1557,z)*_ease(-9,-39,y)*free
        x += wave*(2.8*np.sin(.134*z-.049*y)+1.1*np.cos(.25*y-.043*z))
        y -= wave*(3.6*np.cos(.094*z+.026*y)+1.7)
        z += wave*(5.2*np.sin(.136*y+.36)-4.1)*_ease(1572,1511,z)
        ends = _ease(1521,1480,z)*_ease(-59,-14,y)*free
        z += ends*(4.3*np.sin(.125*x+.067*y)+2.6*np.cos(.19*y))
        # Air between the short surface locks and the longer wave below.
        # Lift by section, fading smoothly into their individual strays.
        if layer:
            parting = _ease(-63,-127,y)*_ease(1582,1630,z)*free
            lifted = _ease(-.15,.92,np.sin(.116*x-.081*y+.037*z))
            z += 2.9*parting*lifted
            y -= 1.7*parting*lifted
        # Tuck the short underlayer in and let the longer sheets brush
        # the upper half of the left ear.
        ear = (_ease(59,78,x)*_ease(1498,1519,z)*_ease(1567,1543,z)
               *_ease(-81,-62,y)*_ease(-20,-41,y)*_ease(0.,.23,t))
        outer = _ease(69.,82.,x)
        x += ear*(outer*np.maximum(0.,88.-x)-(1.-outer)*np.maximum(0.,x-63.))
        y += ear*3.1*np.tanh((y+58.)*.11)
        _texture_cut(p[:n-under],t,layer)
        overlap = np.linspace(33,n-under-37,(717,1721,182)[layer],dtype=int)
        p[overlap] = _overlapping(scalp,len(overlap),k,layer)
        _bob(p[:n-under],t,layer)
        _behind_ear(scalp,p[amounts[4]:amounts[5]:2],t,layer,1)
        _behind_ear(scalp,p[amounts[3]:amounts[4]:4],t,layer,-1)
        _behind_ear(scalp,p[amounts[4]+1:amounts[5]:2],t,layer,0)
        _parting(scalp,p[:n-under],t,layer)
        _nape(scalp,p[amounts[5]+3:amounts[7]:7],t,layer)
        # The ends of the long wave curl back above the helix.
        sideburn = _g(x,98.,21.)*_g(y,-67.,28.)*_g(z,1541.,24.)*_ease(.44,.92,t)
        z += 10.7*sideburn
        y += 8.5*sideburn
        x -= 3.6*sideburn
        turn = _g(x,68.,18.)*_g(y,-47.,23.)*_g(z,1466.,23.)*_ease(.76,.98,t)
        y += 4.7*turn
        z += 3.6*turn
        z += 3.8*np.logaddexp(0.,(1459.-z)/4.)*_ease(.29,.77,t)
        freedom = _clear_skin(p,t,bounds)
        tuck = _ease(56,80,x)*_ease(1618,1559,z)*_ease(-116,-66,y)*_ease(13,-31,y)
        weight = (.68,1.,1.17)[layer]*_ease(.12,.99,t)
        w = weight*(.17+.83*_ease(1641,1486,z))*np.minimum(freedom,1.-.80*tuck)
        w *= 1.-.55*_ease(-74.,-130.,y)*_ease(94.,51.,abs(x))
        if under:
            w[-under:] *= .27
        turn = np.stack((-y-45,x,.11*x),axis=2)*w[:,:,None]
        cu.attributes['GREEN_swivel'].data.foreach_set('vector',np.float32(turn*.001).ravel())
        cu.attributes['GREEN_flex'].data.foreach_set('value',np.float32(w).ravel())
        cu.points.foreach_set('position',np.float32(p*.001).ravel())
        width = (.000048,.000047,.000044)[layer]
        radii = width*np.clip(rng.normal(1,.17,(n,1)),.51,1.34)*(1.-.90*t**1.48)
        if layer:
            radii[select] *= .86
        radii[hairline] *= .94
        radii[overlap] *= .825
        cu.points.foreach_set('radius',np.float32(radii).ravel())
        cu.update_tag()
        for mat,mel in zip(cu.materials, ((.649,),(.611,),(.605,.658,.538))[layer]):
            _pigment(mat,mel,.93,(1.,.52,.32))
            shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_HAIR_PRINCIPLED')
            shader.inputs['Coat'].default_value = .045
            shader.inputs['IOR'].default_value = 1.535
            # Dry, weathered fibres scatter some light diffusely even
            # outside the long specular bands.
            nt = mat.node_tree
            scatter = nt.nodes.new('ShaderNodeBsdfDiffuse')
            scatter.inputs['Color'].default_value = (.405,.31,.251,1.)
            scatter.inputs['Roughness'].default_value = .45
            mix = nt.nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value = (.140,.118,.092)[layer]
            out = next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
            nt.links.new(shader.outputs[0],mix.inputs[1])
            nt.links.new(scatter.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],out.inputs['Surface'])
            rough = shader.inputs['Roughness']
            if rough.is_linked:
                nt = mat.node_tree
                scale = nt.nodes.new('ShaderNodeMath')
                scale.operation = 'MULTIPLY'
                nt.links.new(rough.links[0].from_socket,scale.inputs[0])
                scale.inputs[1].default_value = (.838,.817,.803)[layer]
                nt.links.new(scale.outputs[0],rough)
            else:
                rough.default_value *= .78
        _locks_in_sun(cu,p,hairline,layer)


def apply():
    """Refit just Livia's head on the assembled cast, where present."""
    import bpy, sys
    obj = bpy.data.objects
    rig = obj.get('GREEN_Livia')
    if rig is None:
        return
    # The character builder loads the kit. Also support applying to an
    # already assembled file opened in a fresh Blender process.
    sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
    try:
        import humankit as hk
    finally:
        sys.path.pop(0)
    parts = {key:obj[rig.name+'.'+key] for key in
             ('body','eyes','lashes','teeth','tongue','brows','hair')}
    parts.update({key:obj['GREEN_'+key] for key in ('velvet','tousled','windblown')})
    body = parts['body']
    _portrait(hk,rig,body,parts)
    _weather(hk,body)
    _sun_skin(hk,body)
    _eyes(hk,parts['eyes'])
    _groom(hk,body,parts)
