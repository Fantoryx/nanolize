"""Lucia, the woman in blue. Rest-space portrait, independent of the action.

Millimetres in the undeformed figure, facing -Y. The rig, facial expression
tracks, cloth, hand geometry and object names all stay in place.
"""
import json
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree


def _read(data, field, n=3):
    a = np.empty((len(data), n), np.float32)
    data.foreach_get(field, a.ravel())
    return a.astype(float)


def _write(data, field, a):
    data.foreach_set(field, np.ascontiguousarray(a, np.float32).ravel())


def _smooth(t):
    w = np.clip(t, 0., 1.)
    return w*w*(3.-2.*w)


def _g(t):
    return np.exp(-t*t)


def _offset(mesh, mm):
    # The mesh carries the rest position for the shaders and root bindings.
    # The basis (which already contains some custom sculpting) and all
    # relative expression shapes receive exactly the same displacement.
    parts = [mesh.vertices]
    if mesh.shape_keys:
        parts.extend(k.data for k in mesh.shape_keys.key_blocks)
    for part in parts:
        _write(part, 'co', _read(part, 'co') + mm*.001)
    mesh.update()


def _target(arm, body, p):
    """Subtract the old face targets, add the new ones on the same topology.
    Only the linear head portion of the human kit is needed here. Read its
    deltas directly to avoid making a second rig or touching any other ID.
    """
    try:
        import humankit as hk
    except ModuleNotFoundError:
        # Loading a saved character can skip the kit import in region_teal.
        import os
        import sys
        sys.path.insert(0, os.path.join(os.environ['FILM_ROOT'], 'assets', 'human'))
        try:
            import humankit as hk
        finally:
            sys.path.pop(0)
    spec = json.loads(arm['hk_spec'])
    old = json.loads(arm['hk_face'])
    face = dict(head_shape=('oval', .36), head_height=-.33, head_width=-.04,
                head_depth=-.05, head_fat=.01, temple=-.12, ear_wing=-.20,
                ear_size=.25, ear_lobe=.10, cheek_bones=.17, cheek_volume=-.14,
                cheek_inner=-.14, jaw_width=.04, chin_width=-.02, chin_height=.20,
                chin_forward=-.15, jaw_drop=.30, double_chin=-.05,
                nose_width=-.02, nose_length=.12, nose_bridge=0., nose_tip=-.26,
                nose_curve=.08, nose_tip_width=-.06, nostrils=-.045,
                nose_depth=-.04, nose_hump=.08, mouth_width=-.025, mouth_height=-.05,
                upper_lip=-.415, lower_lip=-.21, mouth_corners=.09, philtrum=.03,
                eye_spacing=.05, eye_size=.03, eye_open=-.08, brow_height=-.14,
                eye_bags=.20, eye_fold=-.10)
    change = np.zeros_like(p)
    def transfer(path, weight):
        # MPFB stores X, Z, -Y. Its scale is recorded on the mesh object.
        v = np.loadtxt(path)
        change[v[:, 0].astype(int)] += weight * v[:, [1, 3, 2]] * (1, -1, 1)
    for sign, block, age in [(-1, old, 'young'), (1, face, 'old')]:
        for path, weight in hk._face_targets(block):
            transfer(path, weight*sign)
        for group, amount in spec['ethnicity'].items():
            path = hk.HERE + '/mpfb/data/targets/macrodetails/' + group + '-female-' + age + '.target.gz'
            transfer(path, sign*amount*(48 - spec['age'])/65.)
    change *= body['MPFB_GEN_scale_factor']*1000
    # Register the two shapes on the sockets to keep the eyeball pivots.
    change[:, 1:] -= change[[6828, 6838, 6784, 6820], 1:].mean(0)
    return change


def _turn_lashes(row, lash, key, side):
    """Bend each upper lash with the mobile lid. The triangular sections
    must rotate too, otherwise the fibre becomes flat as the eye closes.
    Work entirely in the open and shut shapes of the character.
    """
    x = np.linspace(0.,1.,len(row))[:,None]
    u = np.linspace(0.,1.,row.shape[1])[None,:]
    rng = np.random.default_rng(4329 if side<0 else 514)
    cluster = np.sin((x+.006*side)*19.*np.pi)
    centre = lash.mean(2)
    hairs = lash-centre[:,:,None,:]
    # The natural upper lash row is made of little fans. Fine, short
    # hairs lie between them. The margin itself is slightly denser.
    group = (.93+.12*np.cos(x*19.*np.pi)+rng.normal(0.,.09,x.shape)).clip(.68,1.17)
    rim = (.46*(1.-u)**2+.15+group) * (.23+.83*_smooth(x/.34))
    rim *= (.69+.31*_smooth((1.-x)/.22))
    # Taper both ends of the row. Hairs at the very outside lie
    # lower and turn along the rim as they approach the crow's feet.
    keep = .915 - .156*_smooth((x-.61)/.38)-.1*_g((x-.18)/.19)
    keep *= (1.-.21*_g((x-.045)/.167)+rng.normal(0.,.048,x.shape))
    row += (keep-1.)[:,:,None,None]*(centre-centre[:,:1])[:,:,None,:]
    row += (rim-1.)[:,:,None,None]*hairs
    row[:,:,:,0] += (side*u*(.17-.74*cluster))[:,:,None]
    row[:,:,:,1] -= np.linspace(.19,.82,6)[None,:,None]
    row[:,:,:,1] += ((.32-1.69*u)*_g((x-.205)/.145)+.287-.83*u)[:,:,None]
    row[:,:,:,2] -= (.46*np.sin(x*np.pi)*u)[:,:,None]
    row[:,:,:,1] += (.302*_smooth((x-.17)/.29)*(1.-u)**2)[:,:,None]
    # The first section follows the curvature of the lid. Bury the
    # roots at the middle while the shafts turn out, so that the lashes
    # are still seated when the lid is partway down.
    front = _smooth((x-.247)/.091)*(1.-_smooth((x-.762)/.173))
    row[:,:,:,1] += (front*(.485-.38*u)*(1.-u)**3)[:,:,None]
    row[:,:,:,2] -= (front*.239*(1.-u)**2)[:,:,None]
    # The upper margin rolls under as the lids meet. Place the lash
    # row on its exposed edge. The line sits farther forward at the
    # centre where the lid passes over the peak of the cornea.
    # A soft horizontal sweep over the outer canthus, with a short,
    # graduated row towards the inner third. Bury the root of each
    # fibre slightly so it emerges from the lip of the lid.
    row[:,:,:,1] += ((.17+.27*_g((x-.713)/.146))*(1.-u)**4)[:,:,None]
    row[:,:,:,2] -= (.36*u + .45*u*_g((x-.83)/.16))[:,:,None]
    row[:,:,:,2] -= (u**1.2*(.21-.27*np.cos(17.4*np.pi*x)+rng.normal(0.,.16,x.shape)))[:,:,None]
    row[:,:,:,0] += (side*(.44*_g((x-.85)/.176))*u)[:,:,None]
    open_shape = lash+row
    exposed = np.array([
        # row fraction, horizontal distance, depth, height
        [0.,18.25,136.2,1576.91], [.10,20.20,136.76,1576.0],
        [.19,22.6,137.64,1575.46], [.28,25.2,138.46,1575.48],
        [.37,28.3,138.88,1575.89], [.48,31.9,138.98,1576.32],
        [.59,35.5,138.88,1576.83], [.69,38.75,137.98,1577.34],
        [.79,41.70,136.48,1577.78], [.90,44.3,134.34,1578.05],
        [1.,46.08,132.24,1578.16]])
    rim = np.stack([np.interp(x[:,0],exposed[:,0],c) for c in exposed.T[1:]],axis=-1)
    for _ in range(16):
        rim[1:-1] = .5*rim[1:-1]+.25*(rim[:-2]+rim[2:])
    rim += rng.normal(0.,[.058,.036,.048],rim.shape)
    # The fine inner fringe meets the skin first. The longer lashes
    # lie across the lower rim in a loose fan with a slight curl.
    length = np.linalg.norm(np.diff(open_shape.mean(2),axis=1),axis=2).sum(1)[:,None]
    length *= (.96-.48*_g(x/.226)-.16*_smooth((x-.762)/.208))
    tilt = .803+.066*np.sin(np.pi*x)-.024*cluster+rng.normal(0.,.049,x.shape)
    tilt -= .123*_g((x-.19)/.19)
    angle = .49*x-.056-.072*cluster + rng.normal(0.,.038,x.shape)
    sweep = u*length
    down = sweep*np.sin(tilt)+1.18*u*(1.-u)
    forward = sweep*np.cos(tilt)+.11*u*(1.-u)
    inner = _g(x/.26)
    rim[:,2:3] += .245*inner+.104*np.sin(2.84*x)
    forward -= (.275+.27*inner)*(1.-u)**4
    path = np.stack((rim[:,0:1]+sweep*np.sin(angle),
                     rim[:,1:2]+forward,
                     rim[:,2:3]-down),axis=2)*[side,-1,1]
    shut = path[:,:,None,:]
    def axis(fibre):
        tangent = np.gradient(fibre.mean(2),axis=1)
        return tangent/np.linalg.norm(tangent,axis=2,keepdims=True)
    fr = axis(open_shape)[:,:,None,:]
    to = axis(shut)[:,:,None,:]
    cross = np.cross(fr,to)
    section = open_shape-open_shape.mean(2,keepdims=True)
    w = np.cross(cross,section)
    circ = section+w+np.cross(cross,w)/(1.+np.sum(fr*to,axis=3,keepdims=True))
    key[:] = shut.mean(2,keepdims=True) + circ - row


def _lower(delta, fibre, key, side):
    """Shorter, irregular fans just below the moist edge of the lid.
    The roots emerge as the lid closes over the curved globe."""
    n = 49
    u = np.linspace(0.,1.,6)[None,:]
    t = np.linspace(.01,.99,n)[:,None]
    rng = np.random.default_rng(4125 if side>0 else 2197)
    q = delta[:n*18].reshape(n,6,3,3)
    paths = fibre[:n*18].reshape(n,6,3,3)
    ctr = paths.mean(2,keepdims=True)
    low = key[:n*18].reshape(n,6,3,3)
    sway = np.sin(9.*np.pi*t-.44*side)
    w = (.202+.43*t)*(1.+.21*sway+rng.normal(0.,.14,t.shape))
    w *= 1.-.58*_smooth((t-.68)/.31)
    # Fine pale lower lashes dwindle at either end of the margin
    # and are less conspicuous than the mobile upper row.
    ratio = 1.026-.55*_smooth((t-.53)/.31)-.43*_g((t-.025)/.21)
    q += ((w+1.)*ratio-1.)[:,:,None,None]*(paths-ctr)
    # A lash at the outside of the eye angles towards its neighbours.
    outward = .39+.98*_g((t-.41)/.257)
    q[:,:,:,1] -= (.07+outward*u**.73)[:,:,None]
    q[:,:,:,0] += (u*side*(.11-.63*sway))[:,:,None]
    q[:,:,:,2] -= (u*(.38+1.29*t-.46*sway))[:,:,None]
    low[:,:,:,1] -= (.78+.62*_g(t/.28)+.34*_smooth((t-.55)/.26))[:,:,None]
    low[:,:,:,1] += (.83*_smooth((t-.68)/.18)*(.77+.23*u))[:,:,None]
    low[:,:,:,2] -= (.83+.47*_smooth((t-.42)/.39))[:,:,None]
    # Small lower row tucked under the upper one at full closure.
    low[:,:,:,2] += (u*.87+.29*u*u)[:,:,None]
    # Carry the short lashes out with the outer corner.
    q[:,:,:,1] -= (1.34*_g((t-.896)/.28))[:,:,None]
    q[:,:,:,1] += ((.13+.24*_smooth((t-.67)/.21))*(1.-u)**3)[:,:,None]
    q[:,:,:,2] += (.24*u*_smooth((t-.43)/.48))[:,:,None]
    # The short outer lashes are finer at their tips.
    shorten = (.71*_smooth((t-.63)/.31))[:,:,None,None]
    q[:] -= shorten*((paths+q)-(paths+q)[:,:1])
    # Bring the meniscus out along the wet line. It stays covered by
    # the upper lid when the eye is closed.
    margin = delta[n*18:].reshape(62,7,3)
    r = np.linspace(0.,1.,62)[:,None]
    margin[:,:,1] -= .154+.479*_g((r-.41)/.26)
    margin[:,:,2] += .219*_g((r-.38)/.19)+.147
    strip = fibre[n*18:].reshape(62,7,3)
    margin += .24*(strip-strip.mean(1,keepdims=True))*_g((r-.47)/.36)[:,:,None]


def _dentition(teeth, delta):
    """Shape the visible upper teeth individually. The incisal edges
    are slightly worn, thinner and cooler than the body of the tooth.
    The two central teeth have different tilts and the laterals sit
    slightly behind them in the arch.
    """
    import humankit as hk
    neutral = _read(teeth.shape_keys.key_blocks[0].data,'co')*1000.
    attr = teeth.attributes['TEAL_Enamel'].data
    tint = _read(attr,'vector')
    for group in hk._components(teeth):
        p = neutral[group]
        c = p.mean(0)
        if len(group)>190 or c[2]<1526. or abs(c[0])>19.:
            continue
        x,y,z = (p-c).T
        side = np.sign(c[0])
        incisor = abs(c[0])<7
        lateral = 7<=abs(c[0])<14
        # Recover the outward normal and tangent of each crown.
        angle = side*(.154 if incisor else .41 if lateral else .73)
        cs,sn = np.cos(angle),np.sin(angle)
        h = (x*cs + y*sn)/4.3
        depth = (-x*sn+y*cs)
        u = (c[2]-p[:,2])/(c[2]-p[:,2].min())
        edge = _smooth((u-.4)/.57)
        outer = _smooth((.54-depth)/1.5)
        if incisor:
            height = .50 if side>0 else .67
            cant = -.047 if side>0 else .084
            yaw = -.052 if side>0 else -.021
            push = -.39 + .036*side
            wear = .13*np.cos(3.*h+.36*side) + .27*_smooth((h*side-.55)/.36)
            width = -.041
        elif lateral:
            height = .49 if side>0 else .41
            cant = -.092 if side>0 else -.055
            yaw = .041 if side>0 else .029
            push = .14 if side>0 else .12
            wear = -.18*h*h+.105*side*h
            width = .081
        else:
            height = 1.13 if side>0 else .98
            cant = .026*side
            yaw = .063*side
            push = -.08
            wear = .17*h*h-.27
            width = -.061
        # Less convex across the front. Put the line of reflected
        # light on a plane and break its run at each contact.
        step = push + x*yaw - outer*(.36*h*h+.14*u)
        dx = h*width+.44*cant*z
        if lateral:
            dx += .18*h*edge
            step -= .23*_smooth((u+.05)/.88)*_smooth((.13-depth)/1.1)
            step += .37*outer*_g((u-.26)/.38)*_g(h/.75)
        elif not incisor:
            step += .32*outer*_g((u-.14)/.36)*_g(h/.72)
            step -= .32*_smooth((.29-depth)/.8)*_smooth((u-.18)/.6)
            dx += .16*h*edge
        else:
            # Low, asymmetric ridges split the long reflection.
            step += .11*_g((h-.28*side)/.38)*outer*_g((u-.36)/.53)
        delta[group,0] += cs*dx-sn*step
        delta[group,1] += sn*dx+cs*step
        # The visible enamel stops at a worn but rounded edge. Allow
        # slight clearances at the incisal corners where teeth meet.
        corner = _smooth((abs(h)-.54)/.38)*edge
        delta[group,0] -= np.sign(h)*.092*corner
        delta[group,2] += height + cant*x + wear*edge + .13*corner
        tone = np.array([1.04,1.014,.945]) if incisor else np.array([.944,.926,.845])
        if incisor:
            tone *= (1.062,1.142,1.177)
        tint[group] *= tone + edge[:,None]*np.array([-.083,-.052,.017])
        tint[group] *= 1.-.14*_smooth((-u-.12)/.77)[:,None]
        tint[group] *= 1.-.13*corner[:,None]
        tint[group] *= 1.+.045*np.cos(6.*h+.3*z)[:,None]*outer[:,None]
    _write(attr,'vector',tint)


def _forearms(arm, points):
    """Radial change of section in the rest pose, in millimetres. Carry
    the existing tendons and vessels out with the surface on both arms.
    Leave the wrist crease and the whole hand in their fitted positions.
    """
    delta = np.zeros_like(points)
    for side in ('L','R'):
        bones = arm.data.bones
        elbow = np.array(bones['lowerarm01.'+side].head_local)*1000.
        wrist = np.array(bones['wrist.'+side].head_local)*1000.
        axis = wrist-elbow
        length = np.linalg.norm(axis)
        axis /= length
        u = points-elbow
        along = u @ axis
        radial = u-along[:,None]*axis
        r = np.linalg.norm(radial,axis=1)
        # Blend across the elbow onto the back of the upper arm.
        # Follow the humerus there so the change dies underneath the
        # sleeve and stays centred even on the flexed side of the arm.
        hum = elbow-np.array(bones['upperarm01.'+side].head_local)*1000.
        hum /= np.linalg.norm(hum)
        high = u-(u@hum)[:,None]*hum
        radial += (high-radial)*_smooth((19.-along)/46.)[:,None]
        gate = _smooth((along+89.)/163.)*_smooth((length-6.-along)/28.)
        gate *= _smooth((89.-r)/23.)
        # More volume in the belly of the forearm, running into the
        # existing two flexor cords as they approach the wrist.
        belly = _g((along-76.)/78.)
        gain = .122+.013*belly
        ridge = radial[:,2]/np.maximum(1.,r)
        gain += .009*belly*ridge + .006*_g((ridge-.38)/.29)
        delta += radial*(gate*gain)[:,None]
    return delta


def _planes(arm, body):
    mesh = body.data
    p = _read(mesh.shape_keys.key_blocks[0].data, 'co')*1000
    x, y, z = p.T
    a, side = abs(x), np.sign(x)
    target = _target(arm, body, p)
    shift = np.zeros_like(target)
    front = _smooth((-y-96.)/22.)
    def spot(u, v, w, h):
        return front*_g((a-u)/w)*_g((z-v)/h)

    # The tip sits well below the wings. A straight bony bridge, slightly
    # narrower at the root, turning into a small plane above the columella.
    bridge = spot(0., 1568., 8., 14.)
    tip = spot(0., 1552., 8., 9.)*_smooth((-y-155.)/12.)
    alar = spot(12., 1548., 5., 7.)
    shift[:, 1] -= 1.54*bridge - .57*tip
    shift[:, 2] -= 1.94*tip + 1.29*alar
    shift[:, 0] -= side*(.46*alar + .65*bridge*_smooth(a/4.))
    # Fair the dorsum between the nasion and the supratip. A small
    # change in slope distinguishes cartilage from the nasal bone.
    dorsum = spot(.25,1565.5,9.8,9.15)
    flank = spot(7.,1558.3,4.1,7.7)
    point = spot(2.,1554.2,6.9,4.8) * _smooth((-y-157.)/10.)
    shift[:,1] += 1.20*dorsum+.51*flank-.36*point
    shift[:,0] -= side*(.51*flank+.43*point*_smooth(a/5.3))
    shift[:,2] -= .45*point
    # The nostril has an outer wing, a small notch where it meets
    # the face and a round bright edge over the opening.
    ala_edge = spot(11.7,1550.,3.4,4.0)
    shift[:,1] += .64*spot(15.25,1552.,2.9,4.9)-.46*ala_edge
    shift[:,0] += side*(.63*ala_edge-.21*spot(16.,1549.,4.,4.))
    # Reduce the pad under the malar arch, draw a hollow down to the
    # jaw and form the soft ridge beside the smile line on its cheek side.
    ridge = spot(44., 1559., 19., 9.)
    hollow = spot(45., 1531., 14., 19.)
    cheek = spot(35., 1547., 18., 14.)
    d = (a-29.4 + .38*(z-1522.) + .010*(z-1522.)**2)
    naso = spot(25., 1532., 17., 18.3)
    line = naso*_g(d/2.95)
    roll = naso*_g((d-5.9)/5.55)
    shift[:, 1] += 2.95*hollow + 1.99*cheek - 1.17*ridge + 1.86*line - 3.87*roll
    shift[:, 0] += side*(.4*ridge-1.49*hollow+.60*roll)
    shift[:, 2] -= .91*cheek
    # Loss of soft volume across the side of the face.
    gaunt = spot(50., 1541., 16., 17.)
    shift[:, 1] += 1.20*gaunt
    shift[:, 0] -= side*1.24*gaunt
    # Draw the cheek in beneath the arch; keep the bony jaw behind
    # the hollow instead of tapering the whole lower face to a point.
    flank = _smooth((-y-47.)/39.)*_g((a-62.)/15.)
    shift[:,0] -= side*flank*(2.27*_g((z-1535.)/20.)+1.47*_g((z-1556.)/23.))
    shift[:,0] += side*_g((a-54.)/11.)*_g((z-1510.)/15.)*_smooth((-y-42.)/29.)*.83
    shift[:,1] += 1.49*spot(39.,1541.,16.,12.)
    shift[:,1] -= .63*spot(34.,1558.,17.,8.8)
    shift[:,1] += .42*spot(28.,1534.,9.,15.)
    # A finer transition across the folds at the base of the nose.
    shift[:,1] += .47*spot(16.,1542.,4.62,3.9)-.41*spot(12.,1546.,3.1,3.77)
    shift[:,1] -= .47*spot(27.,1536.,5.13,7.77)
    shift[:,1] += .57*spot(21.6,1534.,4.4,6.)
    shift[:,1] += .39*spot(50.,1544.,13.,16.)
    # The shallower secondary crease stops above the chin. The bulge
    # either side of it is very slight; the relief changes with expression.
    support = spot(31.,1516.,12.,9.)
    shift[:,1] += .32*_g((d-.07)/4.2)*support-.32*support*_g((d-5.)/4.4)
    shift[:,1] -= .42*spot(25.,1520.,4.1,4.6)
    shift[:,0] += side*.25*spot(27.,1518.,7.,6.)
    shift[:,1] -= .47*spot(11.,1496.,10.1,10.)
    shift[:,1] += .52*spot(.5,1494.,4.5,7.1)
    # The upper edge of the fold under the nostril has a soft return.
    shift[:, 1] -= .95*spot(24.,1536.,5.35,8.4) + .34*spot(34.,1521.,8.,8.)
    # The underside rounds up to the jaw, particularly behind the chin.
    chin = spot(8., 1484., 29., 15.)
    under = spot(14., 1482., 37., 13.)*_smooth((y+150.)/23.)
    shift[:, 2] += 1.94*chin+.94*under
    shift[:, 0] -= side*.84*spot(23.,1495.,15.,14.)
    # Firm pad and shallow crease between the lower lip and the chin.
    shift[:, 1] += .93*spot(5., 1506., 16., 4.8) - 1.04*spot(8.,1496.,17.,8.)
    # Narrow the red margins, particularly the upper one. Keep the
    # inner contact line and preserve the shape of the smile.
    height = z-(1522.1-.00175*a*a)
    lip = _smooth((31-a)/13)*_smooth((-y-131.)/16)
    shift[:, 2] -= height*lip*np.where(height>0, .532*_g(height/14.), .393*_g(height/16.))
    shift[:, 1] += .68*spot(5., 1529., 12., 4.6)
    # The two ridges of the philtrum end at the peaks of the upper
    # vermilion. The upper lip tucks under a little at the middle.
    centre = spot(.4,1528.3,3.8,5.5)
    peak = spot(5.1,1530.,3.45,4.1)
    border = spot(9.,1528.7,10.5,6.2)
    shift[:,2] += -.48*centre+.46*peak-.558*border
    shift[:,1] += .52*centre-.49*peak+.24*border
    shift[:,1] += .69*spot(.4,1535.54,3.32,4.2)-.37*spot(5.25,1534.,2.72,5.3)
    # A softer paired pad of the lower lip. Leave the line of closure.
    shift[:,1] -= .744*spot(5.81,1516.8,6.92,3.54)
    shift[:,2] -= .386*spot(7.,1516.2,10.,4.9)
    shift[:,1] += .21*spot(.3,1516.,2.3,3.7)
    shift[:,2] += side*.19*spot(14.,1519.,8.1,6.)
    # The corners of the lips are tucked into the cheek. The inner margin
    # approaches the commissure at a shallower angle than the red edge.
    shift[:,1] += .47*spot(23.,1521.,4.7,1.94)
    shift[:,2] += .57*spot(18.,1522.,6.8,4.6)-.41*spot(23.,1519.,4.5,5.1)
    # One lobe on each side of the upper tubercle; light falls away under them.
    shift[:,2] += .33*spot(10.,1523.,4.7,2.1)-.42*spot(1.,1523.,4.6,3.1)
    shift[:,1] -= .44*spot(.1,1525.,3.8,2.4)
    shift[:,1] += .31*spot(9.,1525.,4.7,3.1)
    # Brow ledge, lower lid and the concave transition to the cheek.
    shift[:, 1] -= 1.46*spot(23., 1594., 20., 7.) + .86*spot(6., 1599., 4., 9.)
    bag = spot(31., 1570., 13., 3.4)
    sulcus = spot(31., 1565.4, 16., 3.7)
    shift[:, 1] += 1.96*sulcus - 1.53*bag
    # The tear trough travels down and out before it fades into the cheek.
    crescent = spot(27.,1563.,12.2,9.)*_g((z-1565.+.42*(a-23.)-.012*(a-27.)**2)/3.45)
    shift[:,1] += .84*crescent-.33*spot(23.,1557.,13.,6.)
    shift[:, 1] += .72*spot(19.,1564.,6.,6.)-.5*spot(43.,1563.,13.,7.)
    # A soft roll just beneath the lashes, tending to a hollow at the
    # inner corner of the lower lid. Ease the overhang near the nose.
    roll = spot(32.,1568.,12.2,3.22)
    turn = spot(28.,1563.8,13.,2.86)
    shift[:,1] -= .72*roll-.31*turn
    shift[:,1] += .481*spot(45.,1577.,5.96,3.98)
    shift[:,1] -= .39*spot(43.,1571.,5.51,3.47)
    # Keep some volume beneath the malar arch as the cheek turns down
    # into the jaw. Give more definition to the lips and the smile fold.
    shift = target + .55*shift
    # Register the soft landmarks after the face targets have been
    # combined. Keep the base and cartilage of the nose independent.
    px, py, pz = (p+shift).T
    bare = _smooth((pz-1615.)/72.)
    shift[:,2] -= 1.04*bare
    ala = _g((pz-1535.)/5.2)*_g(px/11.)*_smooth((-py-145.)/10.)
    round_tip = _g((pz-1548.)/9.7)*_g(px/9.5)*_smooth((-py-155.)/10.)
    shift[:,2] += .42*ala - .41*round_tip
    shift[:,1] += .52*round_tip
    # Turn the lower edges of the jaw toward the neck and soften the
    # pad of the chin. Keep its lowest point and the contact line.
    jaw = _smooth((-py-52.)/35.)*_g((pz-1493.)/23.)
    shift[:,0] -= side*jaw*(.36*_g((a-42.)/22.)+.20*_g((a-29.)/17.))
    shift[:,2] += jaw*.79*_g((a-27.)/19.)-.20*spot(.5,1485.,13.,11.)
    shift[:,1] -= .81*spot(9.,1491.,18.,10.)+.83*spot(38.,1546.,24.,23.)
    # A narrow band of vermilion with more fullness in the lower lip.
    lower_red = _g((pz-1516.)/3.6)*_g(px/14.)*_smooth((-py-146.)/6.)
    upper_red = _g((pz-1526.)/4.4)*_g(px/15.)*_smooth((-py-148.)/6.)
    shift[:,1] += .91*upper_red-.18*lower_red
    shift[:,2] += .67*lower_red-.62*upper_red
    # Let the upper lip turn under the philtrum more gently.
    # Keep the line of closure while making a small hollow in its bow.
    cupid = _smooth((-py-144.)/9.)*_g((pz-1526.8)/2.35)
    shift[:,1] += cupid*(.6*_g(px/11.)+.29*_g(px/2.58))
    shift[:,2] -= cupid*(.26*_g(px/2.65)-.13*_g((abs(px)-4.6)/2.15))
    # There is a slight break in the curve between the central
    # tubercle and the softer edges either side. Carry this into the
    # smile with the same offset as the resting face.
    return_lip = _g((pz-1522.3)/2.27)*_smooth((-py-150.)/4.)
    shift[:,2] += return_lip*(.29*_g((abs(px)-8.8)/4.)-.21*_g(px/3.2))
    shift[:,1] += .34*return_lip*_g((abs(px)-8.3)/4.8)
    # The chin rolls into the underside of the jaw over a broad
    # curve. Spread the slightly square turn at its two corners.
    neckside = _g((py+122.)/20.)*_g((pz-1478.)/10.)
    shift[:,2] += neckside*(.76*_g((py+132.)/5.7)-1.03*_g((py+115.)/11.1))
    shift[:,0] -= side*.92*jaw*_g((a-36.)/19.)
    shift[:,1] += 1.18*_g((pz-1486.)/9.2)*_g(px/13.)*_smooth((-py-117.)/21.)
    # Carry the planes of the jaw forward to a broad, firm chin.
    jaw_tip = _g((pz-1485.)/15.)*_smooth((-py-92.)/28.)
    shift[:,0] += .42*side*jaw_tip*_g((a-22.)/16.)*_smooth(a/11.)
    shift[:,1] += .92*jaw_tip*_g((a-19.)/19.)
    shift[:,2] += .54*jaw_tip*_g((a-21.)/14.)*_smooth(a/14.)
    shift[:,2] -= .72*jaw_tip*_g(a/11.)*_g((py+126.)/14.)
    # Ease the bony jaw into the underside of the chin. At the side
    # of the face the fleshy cheek keeps its width above this turn.
    u,v,h = (p+shift).T
    j = np.abs(u)
    along = _smooth((-v-43.)/43.)*_smooth((h-1460.)/21.)
    mandible = _g((h-1497.-.29*(j-39.))/20.) * _g((j-47.)/17.) * along
    shift[:,0] -= side*(.59*mandible + .62*_g((j-27.)/12.)*_g((h-1492.)/16.)*along)
    shift[:,1] -= .27*mandible
    shift[:,2] -= 1.39*mandible
    # Keep the sweep continuous from the gonion to the chin.
    collar = _g((h-1488.-.72*(j-33.))/9.68)*_g((j-34.)/14.)*_smooth((-v-69.)/32.)
    shift[:,2] -= .96*collar
    heel = _g((h-1479.)/9.)*_g((v+125.)/17.)
    shift[:,2] += heel*(.95*_g(j/12.)+.17*_g((j-21.)/9.))
    # Round the jaw between the lowest point of the chin and
    # the angle behind it. At the front, broaden the support for
    # the chin pad and carry the softness back underneath the jaw.
    chin_turn = (_g((h-1481.8-.011*(j-15.)**2)/12.) *
                  _smooth((-v-79.)/27.)*_smooth((46.-j)/11.))
    shift[:,2] += chin_turn*(2.03*_g((j-32.5)/12.) -
                            1.34*_g((j-13.)/9.6)*_smooth(j/9.))
    shift[:,0] -= u*.021*chin_turn
    shift[:,1] -= chin_turn*.82*_g((j-12.)/13.)*_g((v+137.)/9.)
    shift[:,2] -= 1.23*_g((h-1479.)/11.)*_g((v+104.)/9.)*_g(j/22.)
    # Restore a little of the soft volume in front of the masseter,
    # particularly below the cheekbone where the skin rises in a smile.
    pad = _g((h-1540.)/20.)*_g((j-42.)/19.)*_smooth((-v-83.)/29.)
    shift[:,1] -= 1.9*pad
    shift[:,0] += side*1.27*pad
    shift[:,2] -= .28*pad
    # Soft change of plane where the cheek meets the upper lip, just
    # visible in repose. The fold deepens with the pull at the corners.
    seam = j-29.4+.39*(h-1522.)+.009*(h-1522.)**2
    nasolabial = _g((h-1531.)/15.)*_smooth((-v-123.)/11.)
    shift[:,1] += nasolabial*(.93*_g(seam/3.75)-1.06*_g((seam-6.)/6.5))
    shift[:,0] += side*.41*nasolabial*_g((seam-6.)/6.5)
    shift[:,2] += .67*_g((j-25.)/8.)*_g((h-1521.)/10.)*_smooth((-v-126.)/13.)
    # A straighter lower dorsum. Ease the cartilage into the round end
    # and leave the central point beneath the nose in place.
    tip_pad = _g((h-1548.)/7.1)*_g(j/9.)*_smooth((-v-155.)/10.)
    shift[:,2] -= .27*tip_pad
    shift[:,1] += tip_pad*(1.72-.8*_g((j-7.)/3.7))-.10*_g((h-1563.)/9.)*_g(j/6.)*front
    shift[:,0] += u*.135*tip_pad
    # The rim of the nostril turns under the ala. Lift a little
    # cartilage at its widest point and restore the shallow hollow
    # where the curve turns into the cheek.
    wing = _g((j-13.2)/3.9)*_g((h-1547.)/5.3)*_smooth((-v-146.)/7.)
    alar_groove = _g((j-16.5+.22*(h-1547.))/3.1)*_g((h-1547.)/5.9)*front
    septum = _g((h-1540.)/3.7)*_g(j/3.2)*_smooth((-v-156.)/6.)
    shift[:,1] -= .91*wing-.57*alar_groove+.26*septum
    shift[:,2] += .245*wing-.217*septum
    shift[:,0] += side*(1.17*wing+.25*septum*_smooth(j/2.4))
    # Turn the lower lip in towards the teeth without moving the seal.
    lip = _g((h-1515.5)/3.87)*_g(j/16.)*_smooth((-v-147.)/6.)
    shift[:,2] += 1.75*lip
    shift[:,1] += .61*lip
    # Soften the central dip where the two halves of the upper lip
    # meet. The roll crosses both lips so it preserves their contact.
    centre_lip = _g(j/5.35)*_g((h-1522.)/6.8)*_smooth((-v-144.)/9.)
    shift[:,2] += .32*centre_lip
    shift[:,1] -= .21*centre_lip
    # Keep the central chin pad broad as it turns under the jaw.
    underside = _g((h-1481.)/11.) * _smooth((-v-98.)/32.)
    shift[:,2] += .84*underside*_g(j/20.)
    shift[:,1] += .53*_g((h-1497.)/12.)*_g(j/15.)*_smooth((-v-125.)/14.)
    # A little more edge to the thinning top lip, especially where
    # it turns down toward the corners. Leave the central line sealed.
    roll = _g((h-1526.5)/3.2)*_smooth((-v-144.)/9.)*_g((j-10.)/15.)
    shift[:,2] += .22*roll
    shift[:,1] -= .36*roll
    # Keep the slight hollow between the lower lip and chin pad.
    shift[:,1] += .92*_g((h-1508.)/5.2)*_smooth((-v-130.)/13.)*_g(j/19.)
    shift[:,1] -= .35*_g((h-1516.)/3.8)*_smooth((-v-145.)/6.)*_g(j/13.)
    # Round out the skin at the nasal tip, with a small hollow
    # following its outside edge where the nostril joins the cheek.
    shift[:,0] += side*.75*_g((j-8.6)/5.7)*_g((h-1546.)/6.9)*_smooth((-v-152.)/9.)
    shift[:,1] -= .51*wing
    shift[:,1] += .62*alar_groove
    # Let the nostril rim roll back into the cheek. Round the far
    # edge of the tip where the vertical bridge turns into cartilage.
    shift[:,0] += u*.066*_g((h-1547.)/6.)*_g(j/10.)*_smooth((-v-158.)/6.)
    shift[:,1] += .41*_g((h-1547.)/6.6)*_g(j/6.3)*_smooth((-v-160.)/6.)
    shift[:,1] -= .56*_g((h-1547.)/4.8)*_g((j-8.2)/4.8)*_smooth((-v-151.)/6.)
    shift[:,2] += .27*wing
    # A fuller lateral crus and softer transition down to the septum.
    # Bring the foremost point up from the base of the tip.
    underside = _g((h-1541.7)/4.1)*_g(j/5.7)*_smooth((-v-159.)/7.)
    side_tip = _g((h-1547.8)/5.1)*_g((j-6.6)/4.8)*_smooth((-v-159.)/7.)
    shift[:,1] += .37*underside-.56*side_tip
    shift[:,2] += .06*underside + .05*side_tip
    shift[:,0] += .31*side*side_tip*_smooth(j/3.)
    # Softer plane where the nostril meets the tip.
    shift[:,1] -= .55*_g((h-1543.)/3.9)*_g((j-5.)/3.4)*_smooth((-v-158.)/7.)
    shift[:,1] += .29*alar_groove-.45*wing
    shift[:,0] += .39*side*wing
    # Scale the openings with their globes. The outer and inner rim,
    # tear strip and lash rows agree even when both lids come together.
    centres = np.array(arm.data.bones['eye.L'].head_local)*1000
    def socket(points):
        q = points.copy()
        q[:, 0] -= np.sign(q[:, 0])*centres[0]
        q[:, 1:] -= centres[1:]
        return q
    q = socket(p)
    radius = np.where(q[:,2] < 0.,10.9,12.1)
    around = _smooth((23.-abs(q[:,0]))/7.)*_smooth((radius-abs(q[:,2]))/4.2)*front
    eye = -.010*q
    eye[:, 2] -= .020*(q[:,2]+1.)
    shift += around[:,None]*(eye-shift)
    # Pad the lateral portion of the lower lid. The descending margin
    # passes just behind this roll in a blink. Work on the neutral mesh
    # so the same change travels with the existing expression keys.
    lower = 2.27*_g((a-45.)/8.85)*_g((z-1572.32)/6.12)
    lower += .36*_g((a-35.)/8.4)*_g((z-1572.4)/4.7)
    foldback = .39*_g((a-41.5)/7.4)*_g((z-1583.4)/3.76)
    shift[:,1] += (foldback-lower)*front
    # Neck registration tapers out beneath the jaw, before the collar.
    head = _smooth((z-1434.)/51.)*_smooth((z-1449.+np.clip((-y-80.)*.65,0,31))/69.)
    head *= _smooth((127.-a)/24.)
    shift *= head[:,None]
    skin = mesh.attributes['TEAL_Shallow_vessels'].data
    tint = _read(skin,'vector')
    # Retain reflected warmth while making the tan more even.
    tint += head[:,None]*(1.-tint)*.42
    shade = .63*line+.34*turn+.205*spot(49,1579,7,3.81) + .40*hollow + .866*sulcus + .23*crescent + .52*spot(21,1575,10,6)
    tint *= 1.-.30*(.24*gaunt+.145*cheek+.15*hollow)[:,None]*(.25,.3,.29)
    tint *= 1.-.48*shade[:,None]*(.27,.32,.275)
    tint *= 1.-.5*spot(29.,1595.,15.,4.2)[:,None]*(.128,.117,.108)
    # Model the exposed ear in side view. Curl the rim back over the
    # scapha, then split the inner ridge into the two crura above the bowl.
    import humankit as hk
    ear = hk._vgroups(body,['ears'])['ears']
    ex,ez = -(y+shift[:,1]), z+shift[:,2]
    rim = abs(x+shift[:,0])
    def cartilage(u,v,w,h,slope=0.):
        return ear*_g((ex-u-(ez-v)*slope)/w)*_g((ez-v)/h)
    helix = 1.09*cartilage(33.,1567.,2.5,10.)+1.25*cartilage(44.,1581.,9.,2.6)
    scapha = cartilage(35.8,1563.,2.08,12.,-.071)+.68*cartilage(44.3,1577.,8.,2.3)
    crus = (cartilage(40.6,1563.,3.5,9.,.086)+1.21*cartilage(43.7,1572.,2.4,6.,.38)
            +.76*cartilage(46.,1568.,4.2,2.41,1.51))
    hollow = cartilage(48.53,1572.5,3.16,2.86,.24)
    outer = _smooth((rim-76.)/6.)
    tragus = cartilage(57.7,1554.6,3.21,3.77,.28)
    anti = cartilage(49.,1548.6,4.63,3.24)
    notch = cartilage(54.4,1548.,2.35,4.2)
    edge = cartilage(43.1,1548.,2.66,7.,-.89)
    # The wall slopes down into the hollow behind the tragus.
    bowl = cartilage(49.,1558.,5.6,4.5)
    isthmus = cartilage(52.,1563.,5.54,2.22,-1.23)
    wall = cartilage(43.,1558.,3.,7.,-.16)
    lobe = cartilage(51.,1539.,5.,5.)
    border = cartilage(49.,1544.,4.,2.)
    crux = cartilage(46.25,1563.,4.16,1.64,-1.16)
    cave = cartilage(44.5,1554.,4.41,4.14)
    shift[:,0] += side*((helix-3.35*scapha+1.58*crus-2.37*hollow)*outer
                         +2.37*tragus+1.75*anti-1.31*notch-.94*edge
                         +2.13*isthmus-.94*bowl+1.27*wall+.716*lobe-1.18*border
                         +1.62*crux-1.34*cave)
    shift[:,1] += 1.47*tragus-1.18*anti-1.26*crus+.7*hollow+.42*edge
    shift[:,1] += -2.24*wall+.67*isthmus+.095*(ex-50.)*ear-.61*crux
    shift[:,2] += 1.5*anti-.66*notch-2.1*cartilage(55.,1530.,10.,10.)-.31*isthmus+.71*crux-.57*cave
    tint *= 1.-(.56*scapha+.46*hollow+.40*bowl+.32*notch+.28*edge+.36*border+.27*cave)[:,None]*(.48,.53,.53)
    tint *= 1.+(.69*crus+.69*anti+.61*isthmus+.71*wall+.29*lobe+.57*crux)[:,None]*(.117,.167,.164)
    tint *= 1.+ear[:,None]*(.012,.065,.064)
    # Diffuse circulation deep in the nostril. Avoid a grey reflection
    # at the back of the opening while retaining its warm rim.
    inner = spot(7.4,1545.,4.65,4.8)*_smooth((y+167.)/7.)
    tint *= 1.-inner[:,None]*(.33,.366,.38)
    tint *= 1.-alar_groove[:,None]*(.085,.096,.081)
    tint *= 1.+wing[:,None]*(.024,.045,.068)
    tint *= 1.+(spot(47.,1531.,29.,37.)+spot(56.,1559.,24.,24.)*.4)[:,None]*(.021,.052,.115)
    _write(skin, 'vector', tint)
    # The pores beside the nose and down onto the cheek are less even
    # than those across the mouth. Keep the delicate skin around the
    # eyes free of the larger grain. The coordinates follow the smile.
    w = spot(10.,1550.,9.,10.) + .84*spot(23.,1544.,11.,12.)
    w += .58*spot(36.,1544.,17.,14.)+.48*spot(8.,1493.,13.,9.)
    w += .44*spot(12.,1602.,19.,14.)
    cheek = spot(37.,1546.,18.,18.)+.31*spot(12.,1506.,19.,13.)
    dry = spot(31.,1578.,17.,8.)+.37*spot(31.,1570.,18.,7.)
    all_skin = mesh.attributes.new('TEAL_Malar','FLOAT_VECTOR','POINT')
    _write(all_skin.data,'vector',np.stack((w.clip(0,1),cheek.clip(0,1),dry.clip(0,1)),1))
    mask = mesh.color_attributes['hk_mask1'].data
    color = _read(mask,'color',4)
    color[:,1] *= 1.-head*.51
    _write(mask,'color',color)
    mask = mesh.color_attributes['hk_mask2'].data
    color = _read(mask,'color',4)
    color[:,3] *= 1.-.76*head
    _write(mask,'color',color)
    original = _read(mesh.vertices,'co')*1000
    shift += _forearms(arm,p)
    _offset(mesh, shift)
    eyes = bpy.data.objects['TEAL_Lucia.eyes'].data
    ec = _read(eyes.vertices,'co')
    # Retain the iris's own coordinates for the fibre and limbus masks.
    at = eyes.attributes.new('TEAL_Iris_position','FLOAT_VECTOR','POINT')
    _write(at.data,'vector',ec)
    _offset(eyes, -.010*socket(ec*1000))
    lashes = bpy.data.objects['TEAL_Lucia.lashes'].data
    lash = _read(lashes.vertices,'co')*1000
    dark = lashes.materials[0].node_tree.nodes.get('Principled BSDF')
    if dark:
        dark.inputs['Base Color'].default_value = (.038, .019, .011, 1.)
        dark.inputs['Roughness'].default_value = .489
        dark.inputs['Specular IOR Level'].default_value = .234
    water = lashes.materials[1].node_tree.nodes.get('Principled BSDF')
    if water:
        water.inputs['Base Color'].default_value = (.54,.271,.236,1.)
        water.inputs['Transmission Weight'].default_value = .589
        water.inputs['Roughness'].default_value = .049
        water.inputs['Coat Weight'].default_value = .84
        water.inputs['Coat Roughness'].default_value = .065
    q = socket(lash)
    delta = -.010*q
    delta[:,2] -= .020*(q[:,2]+1.)
    # Keep the upper lash roots just inside the margin. Let the tips
    # project beyond it as the upper lid rolls over the lower.
    for start in (0, len(delta)//2):
        row = delta[start:start+113*18].reshape(113,6,3,3)
        fibres = lash[start:start+113*18].reshape(113,6,3,3)
        entry = 'eyeBlinkLeft' if start else 'eyeBlinkRight'
        key = lashes.shape_keys.key_blocks[entry].data
        xyz = _read(key,'co')*1000.
        bundle = xyz[start:start+113*18].reshape(113,6,3,3)
        _turn_lashes(row, fibres, bundle, 1 if start else -1)
        base = slice(start+113*18, start+len(delta)//2)
        _lower(delta[base], lash[base], xyz[base], 1 if start else -1)
        _write(key,'co',xyz*.001)
    # Fine tapered shafts. Keep the section of the separate wet margin.
    for start in (0,len(delta)//2):
        ids = slice(start,start+(113+49)*18)
        local = (lash[ids]+delta[ids]).reshape(-1,3,3)
        delta[ids] -= (.25*(local-local.mean(1,keepdims=True))).reshape(-1,3)
    _offset(lashes,delta)
    # Lower the resting upper lids along their own paths over the globe.
    # Subtract the same travel from the blink, keeping the closed shapes
    # and the lash roots in register, including the other dinner shots.
    for m in (mesh, lashes):
        keys = m.shape_keys.key_blocks
        base = _read(keys[0].data, 'co')
        folds = {}
        for which in ('eyeBlinkLeft','eyeBlinkRight'):
            travel = _read(keys[which].data,'co') - base
            folds[which] = travel * (.125*_smooth((-travel[:,2]*1000.+.1)/1.24))[:,None]
        _offset(m, 1000.*sum(folds.values()))
        for name, fold in folds.items():
            _write(keys[name].data, 'co', _read(keys[name].data,'co')-fold)
    # Follow the displacement of the inner lip with the dental arcade.
    # Set back the incisors slightly, so the smile reveals less gum.
    for part in ('teeth','tongue'):
        m = bpy.data.objects['TEAL_Lucia.'+part].data
        co = _read(m.vertices,'co')*1000
        front = np.clip((-co[:,1]-72.)/58.,0,1)
        delta = np.zeros_like(co)
        delta[:,2] = (-1.2 - .60*front)
        delta[:,1] = .75*front
        if part=='teeth':
            for j, group in enumerate(hk._components(m)):
                g = co[group]
                centre = g.mean(0)
                if j==0 or len(group)>190:
                    delta[group,2] += .93*np.clip((g[:,2]-1514)*.19,0,1)*np.clip((-g[:,1]-110)*.037,0,1)
                elif centre[2]>1514:
                    delta[group,2] += .88*np.clip((-centre[1]-104)/34,0,1)
            delta[:,1] -= .44*front
            _dentition(m,delta)
            enamel = m.materials[0].node_tree.nodes.get('Principled BSDF')
            if enamel:
                enamel.inputs['Specular IOR Level'].default_value = .424
                enamel.inputs['Coat Weight'].default_value = .221
                enamel.inputs['Coat Roughness'].default_value = .241
                enamel.inputs['Subsurface Weight'].default_value = .26
                enamel.inputs['Subsurface Scale'].default_value = .00128
        _offset(m, delta)
    return original, shift


def _iris():
    from region_teal_portrait import Pencil
    mat, glass = bpy.data.objects['TEAL_Lucia.eyes'].data.materials[:2]
    iris = Pencil(mat)
    rest = iris.rest
    for n in iris.tree.nodes:
        if n.type=='ATTRIBUTE' and n.attribute_name=='rest_position':
            n.attribute_name = 'TEAL_Iris_position'
    # Use the tonal drawing of the existing stroma without any of its
    # green. Ochre starburst over olive-brown, dark outer annulus.
    x, _, z = iris.split(rest)
    u = iris.calc('SUBTRACT', iris.calc('ABSOLUTE',x), .03119)
    v = iris.calc('SUBTRACT', z, 1.5803)
    r = iris.calc('SQRT', iris.calc('ADD', iris.product(u,u), iris.product(v,v)))
    cover = iris.limit(iris.linear(r, -1850,12.05))
    annulus = iris.limit(iris.linear(r, 1650, -8.31))
    value = iris.node('RGBToBW')
    iris.link(iris.old('Base Color'),value.inputs[0])
    fibres = iris.calc('POWER',value.outputs[0],.96)
    centre = iris.limit(iris.linear(r,-862.,3.73))
    hazel = iris.mix('MIX',centre,(.474,.439,.31,1.),(.657,.393,.254,1.))
    stain = iris.mix('MULTIPLY',1.,fibres,hazel)
    color = iris.mix('MULTIPLY',annulus,stain,(.588,.603,.643,1.))
    iris.color('MIX',cover,color)
    # Low-contrast warmth and striations over the white. Modulate the
    # pale ring with the existing pattern to keep its edge irregular.
    tonal = next(n.outputs['Fac'] for n in iris.tree.nodes if n.type=='TEX_NOISE'
                 and abs(n.inputs['Scale'].default_value-12.6)<.01)
    band = iris.product(cover,iris.limit(iris.linear(r,1650.,-4.36)))
    iris.color('MULTIPLY',band,iris.linear(tonal,1.19,.41))
    exposed = iris.limit(iris.linear(r,448.,-2.89))
    vessels = next(n.outputs[0] for n in iris.tree.nodes if n.type=='TEX_VORONOI'
                   and n.feature=='DISTANCE_TO_EDGE')
    veins = iris.product(exposed,iris.limit(iris.linear(vessels,-16.,1.)))
    # Soften the vessels over the conjunctiva. Irregular blood flow
    # breaks the longer lines before they reach the limbus.
    warp = iris.node('TexNoise')
    warp.inputs['Scale'].default_value = 650.
    warp.inputs['Detail'].default_value = 2.75
    iris.link(rest,warp.inputs[0])
    def vmath(op,a,b):
        k = iris.node('VectorMath')
        k.operation = op
        iris.put(k.inputs,(a,b))
        return k.outputs[0]
    offset = vmath('MULTIPLY',warp.outputs['Color'],(.00073,.00073,.00073))
    iris.link(vmath('ADD',rest,offset),vessels.node.inputs['Vector'])
    blood = iris.limit(iris.linear(iris.noise(411,2.),2.4,-.53))
    iris.color('MULTIPLY',iris.product(veins,blood),(1.062,.819,.707,1.))
    # The tear film is less smooth over the whites. A gradual change
    # keeps the stroma sharp, with diffuse reflections further out.
    film = Pencil(glass)
    shell = film.p
    dest = film.attr('TEAL_Iris_position').outputs['Vector']
    x, _, z = film.split(dest)
    u = film.calc('SUBTRACT', film.calc('ABSOLUTE',x), .03119)
    v = film.calc('SUBTRACT', z, 1.5803)
    radial = film.calc('ADD', film.product(u,u),film.product(v,v))
    outer = film.limit(film.linear(radial, 20800., -.537))
    film.send('Roughness',film.linear(outer,.131,.081))
    film.send('Coat Weight',film.linear(outer,-.142,.196))
    shell.inputs['Coat Roughness'].default_value = .163
    film.send('Specular IOR Level',film.linear(outer,-.196,.464))


def _even_tone(skin, body):
    """Feather out the tiny pigment marks in the underlying complexion.
    Use a corner attribute for the local average at each skin UV. This
    leaves the shared source image and all other people's shaders alone.
    """
    hs = next(n for n in skin.tree.nodes if n.label=='hk_tone')
    src = hs.inputs['Color'].links[0].from_socket
    image = src.node.image
    w,h = image.size
    m = body.data
    layer = next(l for l in m.uv_layers if l.active_render)
    ids = np.empty(len(m.loops),np.int32)
    m.loops.foreach_get('vertex_index',ids)
    x,y,z = (_read(m.vertices,'co')*1000).T
    # Keep the orbit, nostril, lip, ear and neck textures. The
    # feathered transition follows the surface through expressions.
    a = abs(x)
    mask = _smooth((-y-86.)/29.)*_smooth((z-1477.)/24.)*_smooth((1664.-z)/19.)
    mask *= 1.-_smooth((16.-abs(z-1580.))/10.)*_smooth((21.-abs(a-31.))/9.)
    mask *= 1.-_smooth((1548.-z)/9.)*_smooth((27.-a)/8.)*_smooth((z-1507.)/7.)
    mask *= _smooth((75.-a)/13.)
    level = np.minimum(1.,.696+.64*_g((z-1564.)/22.)+.62*_g((z-1617.)/28.))
    # The tip of the nose and the middle of the forehead have very
    # little UV area. Use a wider area on the face for the local colour,
    # to avoid picking up a single pigmented pore under a root.
    level += (1.-level)*_g(a/14.)*_g((z-1574.)/24.)
    use = np.nonzero(mask[ids]>.001)[0]
    uv = _read(layer.uv,'vector',2)[use]
    pix = np.empty((h,w,4),np.float32)
    image.pixels.foreach_get(pix.ravel())
    st = (uv*(w,h)).astype(int)
    rows = []
    for u in np.arange(-7,8):
        for v in np.arange(-7,8):
            i = (st[:,0]+int(u*w/770.))%w
            j = (st[:,1]+int(v*h/770.))%h
            rows.append(pix[j,i,:3])
    # A trimmed mean rejects the little dark accents in the kit maps
    # but retains the difference between the cheeks and the temples.
    nearby = np.partition(np.stack(rows),[44,181],axis=0)
    mean = np.mean(nearby[44:181],axis=0)
    col = np.zeros((len(ids),4))
    # Byte textures give their untransformed sRGB samples to Python.
    # The shader reads scene-linear values.
    if not image.is_float and image.colorspace_settings.name=='sRGB':
        mean = np.where(mean<.04045,mean/12.92,((mean+.055)/1.055)**2.4)
    col[use,:3] = mean
    col[use,3] = (mask*level)[ids[use]]
    at = m.color_attributes.new(name='TEAL_Complexion',type='FLOAT_COLOR',domain='CORNER')
    _write(at.data,'color',col)
    attr = skin.attr(at.name)
    tone = skin.mix('MIX',attr.outputs['Alpha'],src,attr.outputs['Color'])
    skin.link(tone,hs.inputs['Color'])
    for node in skin.tree.nodes:
        if node.type=='RGBTOBW' and node.inputs[0].is_linked and node.inputs[0].links[0].from_node==src.node:
            skin.link(tone,node.inputs[0])
    # Moderate the contrast of the broad tan patches on the face.
    # Keep their mean and leave the finer pore response untouched.
    # The character's arms and hands use the same material.
    for block in list(skin.tree.nodes):
        if block.type!='TEX_NOISE':
            continue
        amount = {46:.43,142:.42,341:.27}.get(round(block.inputs['Scale'].default_value))
        if not amount:
            continue
        value = block.outputs['Fac']
        sinks = [link.to_socket for link in value.links if link.to_node.type=='MATH']
        signal = skin.linear(value,-amount,.5*amount)
        zonal = skin.calc('ADD',value,skin.product(signal,attr.outputs['Alpha']))
        for socket in sinks:
            skin.link(zonal,socket)


def _summer_skin(body):
    """Replace pigment and relief in the portrait's own rest-space map.
    Its original animated strength and registration follow the smile.
    """
    skin, lips = body.data.materials[:2]
    tex = next(n for n in skin.node_tree.nodes if n.type=='TEX_IMAGE'
               and n.image and n.image.name.startswith('TEAL_Summer_skin'))
    image = tex.image
    size = image.size[0]
    pix = np.empty((size, size, 4), np.float32)
    image.pixels.foreach_get(pix.ravel())
    rng = np.random.default_rng(6037)
    axis = (np.arange(size, dtype=np.float32)+.5)/size
    u = (axis[None,:]-.5)*176.
    z = 1479.+176.*axis[:,None]
    def cloud(n):
        d = rng.random((n+1,n+1),dtype=np.float32)-.5
        i = (axis*n).astype(int)
        w = _smooth(axis*n-i).astype(np.float32)
        a = d[:,i]*(1-w)+d[:,i+1]*w
        return a[i]*(1-w[:,None])+a[i+1]*w[:,None]
    broad = cloud(29) + .68*cloud(63)
    fine = cloud(187) + .61*cloud(367)
    x = abs(u) + .21*broad + .13*fine
    y = z + .17*broad + .107*fine
    def area(a,b,c,d):
        return _g((x-a)/c)*_g((y-b)/d)
    # A diffuse flush follows the cheek pad, with a cooler area above
    # the smile. Leave the forehead clear and the nose very lightly pink.
    blush = area(38.,1551.,21.7,15.6)*np.where(u<0,1.,.86)
    pix[:,:,0] = pix[:,:,0]*.15 + (.045+.016*broad+.009*fine)*blush
    # A single flat mark on her right jaw. The edge follows the
    # irregular pigment grain of the surrounding skin.
    mole = ((u+38.6+.16*fine)/.94)**2 + ((y-1494.1+.29*(u+38.6))/1.31)**2
    pix[:,:,1] = .40*_smooth(1.42-.93*mole)
    # The deeper folds spring from the corner itself, while fine creases
    # start further down the lower lid. They fan with the orbicularis.
    lines = np.zeros_like(x)
    s = np.sign(u)
    for slope, bend, length, start, depth, width, begin in [
           (.451, -.0146, 7.7,1580.1,.37,.371,1.9),
           (.196, -.0097, 9.5,1579.9,.68,.413,.1),
           (-.061,-.0043,10.9,1578.91,.69,.436,-.32),
           (-.48,  .0061, 8.8,1578.48,.73,.39,.59),
           (-.87,  .0034, 5.84,1578.1,.31,.321,1.62)]:
        t = x-44.28
        w = (.985+.12*np.sin(.71*t+start))*width
        k = .21*np.sin(.45*t+start*.7)+.097*np.sin(1.19*t+start*.91)
        centre = start+(slope+.048*s)*t + bend*t*t + k
        d = y-centre+.17*fine+(.42+depth*.35)*broad
        strength = _g((t-5.72)/length)*_smooth((t-begin)/4.81)
        lines += strength*depth*(.86*_g(d/w)+.23*_g((d-.18)/(2.87*w)))
    # Interrupted continuations and short transverse creases.
    for a,b,c,d,e in [(57.,1577.3,.2,4.3,.29),(55.,1571.7,-.53,5.7,.27),
                       (50.,1571.,-.72,6.17,.34),(48.9,1567.5,-.82,4.3,.26),
                       (42.,1565.6,.48,5.1,.28),(38.,1563.4,.2,4.1,.21),
                       (28.,1563.3,-.12,3.8,.26),(33.,1563.1,.28,5.8,.24)]:
        t = x-a
        f = y-b-t*c+(.28+.02*t)*broad-.203*fine-.216*np.sin(.86*t+.07*b)
        lines += e*_g(f/.31)*_g(t/d)
    lines *= .655
    arc = y-1570.84-.019*(x-31.)**2+.238*broad+.181*np.sin(.83*x)
    lines += .57*.481*_g(arc/.56)*area(34,1572,12.,5.)
    lines += .59*.294*_g((y-1568.-.018*(x-30.)**2+.316*broad)/.447)*area(33,1569,10.1,4.6)
    bag_line = y-1565.53-.015*(x-31.)**2+.391*broad+.16*np.cos(x*.68)
    lines += .54*.326*_g(bag_line/.496)*area(31,1566,9.,4.)
    lines += .37*.243*_g((y-1571.2+.77*broad-.014*(x-39.)**2)/.25)*area(46.,1571,7.8,4.)
    lines += .37*.236*_g((y-1566.-.31*broad-.027*(x-37.)**2)/.23)*area(42.,1568,8.,4.)
    lines += .37*.27*_g((y-1569.-.013*(x-34.)**2)/.61)*area(22.,1571,7.,7.)
    lines += .27*_g((y-1587.9+.019*(x-31.)**2+.18*broad)/.53)*area(32,1588,13.,4.)
    lines += .13*_g((y-1589.74+.019*(x-33.)**2-.24*broad)/.48)*area(38,1587,9.,4.)
    # Paired, unequal furrows over the nose. The existing expression
    # mask carries the fine creases into the smile.
    groove = x-4.15-.48*s-.125*(y-1599.)+.24*broad+.18*np.cos(y*.56)
    lines += (.311-.062*s)*_g(groove/1.06)*_g((y-1599.-1.6*s)/7.3)
    crease = x-29.6+.39*(y-1522.)+.009*(y-1522.)**2
    lines += .309*_g(crease/.97)*area(23.,1530.,12.,13.5)
    pix[:,:,2] = np.clip(lines*(.98+.93*broad+.64*fine),0,1)
    image.pixels.foreach_set(pix.ravel())
    image.update()
    image.pack()

    from region_teal_portrait import Pencil
    skin_p = Pencil(skin)
    _even_tone(skin_p,body)
    oily, cheek, lid = skin_p.split(skin_p.attr('TEAL_Malar').outputs['Vector'])
    # Small groups of enlarged pores, on a half to one mm spacing. Use
    # an irregular mask so that the polished areas break up in sunlight.
    grain = skin_p.noise(1216.,2.)
    pits = skin_p.limit(skin_p.linear(grain, -5.7,2.36))
    pits = skin_p.product(pits,oily)
    skin_p.color('MULTIPLY',pits,(.938,.921,.899,1.))
    skin_p.bump(pits,.39,.000161,True)
    oily = skin_p.product(oily,skin_p.limit(skin_p.linear(skin_p.noise(154.,2.),3.32,-1.11)))
    # Sun-dried skin, including the arms and hands. Keep the small-scale
    # differences in roughness but diffuse the sheen over the high planes.
    rough = skin_p.old('Roughness')
    coat = skin_p.calc('ADD',rough,skin_p.calc('ADD',skin_p.linear(oily,.071,.056),skin_p.product(lid,.073)))
    skin_p.send('Roughness',skin_p.calc('MAXIMUM',.442,coat))
    skin_p.send('Coat Weight',skin_p.product(skin_p.old('Coat Weight'),.28))
    skin_p.send('Specular IOR Level',skin_p.product(skin_p.old('Specular IOR Level'),.73))
    # Reduce forward scatter across the very thin rim. The wet strip
    # and lashes have their own materials and retain their glints.
    rim = skin_p.split(skin_p.attr('hk_mask1').outputs['Color'])[2]
    thin = skin_p.calc('MAXIMUM',rim,skin_p.product(lid,.65))
    skin_p.send('Subsurface Weight',skin_p.product(skin_p.old('Subsurface Weight'),skin_p.linear(thin,-.93,1.)))
    skin_p.color('MULTIPLY',1.,(.945,.97,1.08,1.))
    skin_p.color('MULTIPLY',cheek,(.797,.854,.943,1.))
    skin_p.color('MULTIPLY',rim,(.65,.88,.911,1.))
    # Break up the regular lip furrows and rein in the polished highlight.
    p = Pencil(lips)
    for n in p.tree.nodes:
        if n.type=='BUMP' and n.inputs['Height'].is_linked and n.inputs['Height'].links[0].from_node.type=='MATH':
            n.inputs['Distance'].default_value = .000028
    p.send('Coat Weight',p.product(p.old('Coat Weight'),.23))
    p.send('Roughness',p.calc('ADD',p.old('Roughness'),.162))
    p.color('MULTIPLY',1.,(.99,.931,1.054,1.))
    # The thin vermilion at the commissures loses much of its top light.
    # Counter the pale cast of the old, wider lip's transition to skin.
    lx, _, _ = p.split(p.rest)
    corners = p.limit(p.linear(p.calc('ABSOLUTE',lx), 113., -1.716))
    p.color('MULTIPLY',corners,(.97,.858,.848,1.))
    # Narrow furrows continue up to the white roll; their colour loses
    # contrast there and in the centre of the moist lower lip.
    groove = next(n.outputs[0] for n in p.tree.nodes if n.type=='MATH' and n.operation=='SINE')
    cut = p.product(p.linear(groove,.47,.47),p.limit(p.linear(p.noise(492,3),3.48,-1.26)))
    # Break up the regular pitch of the underlying sine grooves.
    ridge = groove.node.inputs[0]
    previous = ridge.links[0].from_socket
    p.link(p.calc('ADD',previous,p.linear(p.noise(120,3),13.4,-6.7)),ridge)
    p.color('MULTIPLY',cut,(.967,.908,.903,1.))
    p.bump(cut,.19,.00007,True)
    p.send('Roughness',p.calc('ADD',p.old('Roughness'),p.linear(cut,.125,-.03)))
    # The upper edge is a skin-coloured roll. Interpolate over the
    # distance from the outer margin on the rest mesh so the two
    # materials meet softly even when the corners curl up.
    v = _read(body.data.shape_keys.key_blocks[0].data,'co')*1000.
    x,y,z = v.T
    faces = np.asarray([f.vertices[:] for f in body.data.polygons])
    which = np.asarray([f.material_index for f in body.data.polygons])
    lip_idx = np.unique(faces[which==1])
    edge = np.intersect1d(lip_idx,np.unique(faces[which==0]))
    shell = edge[(y[edge]<-151.+.021*x[edge]**2)&(z[edge]>1519.)]
    d = np.linalg.norm(v[lip_idx,None]-v[shell],axis=2).min(1)
    attr = body.data.attributes.new('TEAL_Vermilion','FLOAT_VECTOR','POINT')
    zone = np.zeros_like(v)
    zone[lip_idx,0] = np.clip(d/2.97,0.,1.)
    zone[lip_idx,1] = _smooth((z[lip_idx]-1518.)/4.3)
    zone[lip_idx,2] = _g((z[lip_idx]-1517.5)/2.92)*_g(x[lip_idx]/17.)
    _write(attr.data,'vector',zone)
    border, high, moist = p.split(p.attr(attr.name).outputs['Vector'])
    # The outer roll loses red pigment gradually into the skin.
    # Its narrow, bright rim is softer over a smile.
    margin = skin_p.attr(attr.name)
    _,rim,_ = skin_p.split(margin.outputs['Vector'])
    skin_p.color('MULTIPLY',rim,(.984,.945,.935,1.))
    tone = p.mix('MIX',border,(1.002,.851,.771,1.),(1.028,1.054,1.082,1.))
    # Pale skin near the upper edge merges with the vermilion over
    # about one millimetre. Keep the central tubercle light.
    transition = p.limit(p.linear(border,-2.06,1.166))
    p.color('MULTIPLY',p.product(transition,high),(.996,.956,.948,1.))
    p.color('MULTIPLY',high,tone)
    # A few broken highlights from moisture on the inner lip. The
    # central pad is a little plumper and catches the light first.
    shine = p.product(moist,p.limit(p.linear(p.noise(324,3),5.71,-2.06)))
    p.send('Coat Weight',p.calc('ADD',p.old('Coat Weight'),p.product(shine,.21)))
    p.send('Roughness',p.calc('SUBTRACT',p.old('Roughness'),p.product(shine,.087)))
    wet = p.product(moist,p.limit(p.linear(p.noise(873,2),5.,-1.78)))
    p.p.inputs['Coat Roughness'].default_value = .151
    p.color('MULTIPLY',wet,(1.042,1.071,1.12,1.))
    # A pale, softly polished enamel over the warmer dentine.
    tooth = Pencil(bpy.data.objects['TEAL_Lucia.teeth'].data.materials[0])
    tooth.color('MULTIPLY',1.,(1.31,1.29,1.19,1.))
    tooth.p.inputs['Roughness'].default_value += .006
    tooth.p.inputs['Coat Roughness'].default_value = .185


def _pigment(hair, melanin, redness, diffuse_share=0.):
    tree = hair.materials[0].node_tree
    bsdf = next(n for n in tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED')
    value = bsdf.inputs['Melanin']
    if value.is_linked:
        value = value.links[0].from_node.inputs[0]
    value.default_value = melanin
    bsdf.inputs['Melanin Redness'].default_value = redness
    if melanin>.62:
        bsdf.inputs['Tint'].default_value = (.55, .971, 1., 1.)
        bsdf.inputs['Coat'].default_value = .222
        bsdf.inputs['IOR'].default_value = 1.63
        bsdf.inputs['Random Color'].default_value = .202
        bsdf.inputs['Random Roughness'].default_value = .225
    if diffuse_share:
        # A small diffuse return from the lengths in shadow. Keep the
        # directional glints from individual fibres across the twist.
        output = next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
        socket = output.inputs['Surface']
        base = socket.links[0].from_socket
        diffuse = tree.nodes.new('ShaderNodeBsdfDiffuse')
        diffuse.inputs['Color'].default_value = (.443,.495,.507,1.)
        diffuse.inputs['Roughness'].default_value = .41
        mix = tree.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value = diffuse_share
        tree.links.new(base,mix.inputs[1])
        tree.links.new(diffuse.outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],socket)


def _locks(cu):
    return _read(cu.points, 'position').reshape(len(cu.curves),-1,3)*1000.


def _heads(body, original, shift):
    """Rest surfaces and UVs for re-rooting the brows and combing the hair."""
    import humankit as hk
    mesh = body.data
    surface = hk._vgroups(body,['body'])['body']>.5
    skin = surface & (original[:,2]>1450)
    corners = np.array([t.loops[:] for t in mesh.loop_triangles],dtype=int)
    ids = np.empty(len(mesh.loops),np.int32)
    mesh.loops.foreach_get('vertex_index',ids)
    corners = corners[skin[ids[corners]].all(1)]
    faces = ids[corners]
    uv = _read(mesh.uv_layers['hk_surface'].uv,'vector',2)[corners]
    def build(points):
        return BVHTree.FromPolygons(points.tolist(), faces.tolist(), all_triangles=True)
    return build(original),build(original+shift),faces,uv


def _peach_fuzz(original, shift, surfaces):
    """Seat the fine hairs on the new cheek and chin. The deformation
    modifier accounts for the moving face, but the roots themselves live
    on the neutral surface and have to follow its changed contour."""
    ob = bpy.data.objects.get('TEAL_Cheeks')
    if ob is None:
        return
    tree, _, tris, _ = surfaces
    p = _locks(ob.data)
    face = np.array([tree.find_nearest(v)[2] for v in p[:,0]])
    tri = tris[face]
    # Carry each tiny shaft by the local change of basis. Keep its
    # original normal height as the surrounding skin narrows.
    def basis(points):
        a, b, c = points[tri].transpose(1,0,2)
        n = np.cross(b-a,c-a)
        n /= np.linalg.norm(n,axis=1,keepdims=True)
        return a, np.stack((b-a,c-a,n),axis=1)
    a, M = basis(original)
    b, N = basis(original+shift)
    local = (p-a[:,None,:]) @ np.linalg.inv(M)
    moved = b[:,None,:] + local @ N
    _write(ob.data.points,'position',moved*.001)


def _brows(original, shift, surfaces):
    cu = bpy.data.objects['TEAL_Lucia.brows'].data
    _pigment(cu,.66,.30,0.)
    _, after, faces, uv = surfaces
    p = _locks(cu)
    r = _read(cu.points,'radius',1).reshape(p.shape[:2])
    x,y,z = p.transpose(2,0,1)
    a = abs(x)
    # Preserve local variation in root height and individual growth
    # directions. Flatten the arch and keep the inner heads delicate.
    z0 = np.interp(a[:,0], [12,16,20,24,28,32,36,40,44,48,52,57],
                   [1589.,1590.1,1591.36,1592.69,1593.47,1594.24,
                    1594.75,1595.39,1595.73,1596.31,1596.42,1596.4])
    dz = z[:,0]-z0
    line = np.interp(a[:,0], [12,16,24,34,43,49,54,58],
                     [1589.2,1589.9,1591.2,1593.1,1593.4,1591.8,1589.8,1588.9])
    line += -.21*np.sign(x[:,0]) + .10*np.cos(a[:,0]*.28)
    h = line + 1.03*dz - z[:,0]
    # Bind each root just below the skin and comb the shaft again at
    # the new orbital rim. Short inner hairs emerge nearly upright.
    # The last few sweep round the side of the head.
    def depth(tree, px, pz):
        q, _, t, _ = tree.ray_cast((px,-240.,pz),(0.,1.,0.))
        return q[1], t
    # Shorter hairs at the medial edge of each brow.
    frac = np.linspace(0.,1.,p.shape[1])[None,:]
    rng = np.random.default_rng(4197)
    root = a[:,:1]
    new_z = z+h[:,None]-frac*(.64+1.05*_g((root-18.)/8.))
    new_x = x - .059*(x - np.sign(x)*17) - (x-x[:,:1])*.154
    # Almost level brows, thinning out towards the temples.
    d = abs(new_x)
    new_z -= .78+1.76*_g((d-39.)/14.2)
    outer = _smooth((d-42.)/14.4)
    new_z += outer*(1591.72-.13*(d-43.)-new_z)*.64
    new_z += rng.normal(0.,.22,root.shape) + outer*rng.normal(0.,.50,root.shape)
    new_x += .55*frac*rng.normal(0.,.85,root.shape)
    new_z += .37*_g((d-26.)/9.)-.26*_g((d-43.)/5.)
    # Soften the head with a few rising hairs. Ease both shoulders of
    # the arch into a nearly level course over the hood of the eyelid.
    brow_head = _g((d-17.5)/7.8)
    new_z += .83*brow_head - .58*_g((d-36.)/10.6)
    new_z += frac*brow_head*(.33 + rng.normal(0.,.37,root.shape))
    fluffy = np.clip(rng.normal(1.,.36,root.shape),.42,1.8)
    height = .75*(1.+.52*_smooth((root-43.)/13.))*fluffy
    lift = height*(.651*np.sin(frac*np.pi*.88)+.66*frac)
    lift -= .18*(1.-frac)**2+.36*_g((root-32.)/8.)
    lift -= .22*_smooth((root-44.)/8.)*(1.-frac)**2
    new_uv = np.zeros((len(p),2))
    v = original+shift
    for i in range(len(p)):
        for j in range(p.shape[1]):
            y1, t = depth(after,new_x[i,j],new_z[i,j])
            y[i,j] = y1-lift[i,j]
            if j==0:
                tr = v[faces[t]][:,[0,2]]
                st = np.linalg.solve((tr[1:]-tr[0]).T, [new_x[i,j],new_z[i,j]]-tr[0])
                new_uv[i] = uv[t,0] + st @ (uv[t,1:]-uv[t,0])
    _write(cu.attributes['surface_uv_coordinate'].data,'vector',new_uv)
    _write(cu.points,'radius',r*1.22*(1.-.33*_g((a-18)/8.4))*(.49+.51*_smooth((root-13.)/8.))*(1.-.28*outer))
    _write(cu.points,'position',np.stack((new_x,y,new_z),axis=-1)*.001)


def _scalp_radius(tree, origin):
    """Sample the skull once. Smooth it on a spherical grid at the scale
    of the comb, so strands bridge small hollows instead of clipping in."""
    n, m = 216, 117
    a = np.linspace(-np.pi,np.pi,n,endpoint=False)
    h = np.linspace(-1.3,np.pi/2,m)[:,None]
    u = np.stack((np.cos(h)*np.sin(a),np.cos(h)*np.cos(a),
                  np.sin(h)+np.zeros_like(a)),axis=2)
    radius = []
    for direction in u.reshape(-1,3):
        hit = tree.ray_cast(origin,direction)
        radius.append(hit[3] if hit[0] is not None else 98.)
    rho = np.array(radius).reshape(m,n)
    expected = np.linalg.norm(u / (79.,98.,106.),axis=2)**-1
    rho = np.clip(rho, expected-9,expected+9)
    for _ in range(9):
        # Wrap across the meridian, never across the poles.
        w = np.pad(rho,((1,1),(0,0)),mode='edge')
        rho = (.32*rho + .17*(w[:-2]+w[2:]+np.roll(rho,1,axis=1)+np.roll(rho,-1,axis=1)))
    def sample(unit):
        x, y, z = unit.transpose(2,0,1)
        U = (np.arctan2(x,y)/(2*np.pi)+.5)*n
        V = np.clip((np.arcsin(np.clip(z,-1,1))+1.3)*(m-1)/(np.pi*.5+1.3),0,m-1.001)
        j = U.astype(int)%n
        i = V.astype(int)
        dx, dy = U-np.floor(U),V-i
        k = (j+1)%n
        return (rho[i,j]*(1-dx)+rho[i,k]*dx)*(1-dy)+(rho[i+1,j]*(1-dx)+rho[i+1,k]*dx)*dy
    return sample


def _bind(curves, points, idx, v, surfaces, bury=.14):
    """Attach a moved root to a surface triangle, carrying its UV anchor."""
    _, tree, tris, uv = surfaces
    hits = [tree.find_nearest(p) for p in points[idx,0]]
    pos = np.array([a[0][:] for a in hits])
    normal = np.array([a[1][:] for a in hits])
    face = np.array([a[2] for a in hits])
    A,B,C = v[tris[face]].transpose(1,0,2)
    tri = np.stack((B-A,C-A,normal),1)
    coeff = ((pos-A)[:,None,:]@np.linalg.inv(tri))[:,0,:2]
    bind = curves.attributes['surface_uv_coordinate'].data
    uvs = _read(bind,'vector',2)
    uvs[idx] = uv[face,0]+(coeff[:,None,:]@(uv[face,1:]-uv[face,:1]))[:,0]
    _write(bind,'vector',uvs)
    delta = pos-normal*np.asarray(bury).reshape(-1,1)-points[idx,0]
    t = np.linspace(0,1,points.shape[1])[None,:,None]
    points[idx] += delta[:,None,:]*(1.-_smooth((t-.012)/.246))


def _arch(x,y):
    angle = np.degrees(np.arctan2(abs(x),-y-51.))
    return np.interp(angle, [0,12,20,25,31,36,38,43,47,52,55,58,67,90],
                           [1652,1649,1647,1640,1630,1627,1620,1612,1605,
                            1599,1591,1586,1582,1586])


def _hairline(curves, points, v, surfaces):
    """Slide the frontal roots along the forehead. The thin growth at
    the temples runs forward and then around the side of the face."""
    x,y,z = points[:,0].T
    frontal = (z>1547.) & (y<-60.)
    idx = np.flatnonzero(frontal)
    x,y,z = x[idx],y[idx],z[idx]
    a = .84*x+np.sign(x)*np.maximum(0.,1660.-z)*.73
    angle = np.degrees(np.arctan2(abs(x),-y-51.))
    edge = _arch(x,y)
    # Distance above the native leading edge in each meridian.
    # Drop the high temples, draw the low points up and free the ear.
    native = np.interp(angle,[0,7,14,20,27,33,38,44,49,53,56,60,65,70,75,81],
                                [1659,1660,1659,1656,1652,1649,1639,1632,1625,1618,1606,1589,1576,1574,1575,1585])
    falloff = 1.-_smooth((z-native)/45.)
    family = .97*np.sin(.167*a)+.66*np.cos(.329*a)+.42*np.sin(.867*a+.38)
    fine = np.random.default_rng(551+len(points)).normal(0.,1.43,len(x))
    # A few outlying roots sit well below the mass of hair.
    drop = 3.43-1.45*_smooth((angle-40.)/23.)
    guide_z = z+(edge+2.15-drop+1.57*family+1.45*fine-native)*falloff
    guide_z = np.maximum(guide_z,edge-5.9+family+fine)
    new_z = np.minimum(guide_z,1687.5)
    theta = np.radians(angle)
    heads = np.stack((np.zeros_like(z),np.full_like(z,-51.),new_z),1)
    dirs = np.stack((np.sign(x)*np.sin(theta),-np.cos(theta),np.zeros_like(z)),1)
    offset = np.zeros_like(heads)
    for j in np.flatnonzero((falloff>.001)&(new_z<1678.)):
        pt = surfaces[1].ray_cast(heads[j],dirs[j])[0]
        if pt is not None:
            offset[j] = np.asarray(pt)-points[idx[j],0]
    points[idx] += offset[:,None,:]
    side = _smooth((1588.-z)/21.)
    growth = np.clip(.91+.17*np.sin(.46*a)+.14*np.cos(.71*a+1.)+.088*np.cos(1.25*a),.48,1.06)
    _bind(curves, points, idx, v, surfaces,.12+.21*(1.-growth)+.064*side)
    rad = _read(curves.points,'radius',1).reshape(len(curves.curves),-1)
    h = points[idx,0]
    fine = .38+.62*_smooth((h[:,2]-_arch(h[:,0],h[:,1])+4.1)/13.)
    rad[idx] *= (growth*fine*(1.-.41*side))[:,None]
    _write(curves.points,'radius',rad)
    return points



def _edge_hairs(cu, v, surfaces):
    # Fine secondary growth at the boundary. Distribute it *along* the
    # arch and comb in little groups, with skin visible between them.
    n, k = len(cu.curves), len(cu.points)//len(cu.curves)
    rand = np.random.default_rng(5631)
    angle = rand.uniform(-78.,78.,n)
    # Finer growth softens the edge of the swept hair directly
    # above the ear. Keep it above the short curls on the cheek.
    tips = np.arange(n)<288
    angle[tips] = np.sign(angle[tips])*(69.1+8.87*np.sin(.073*np.arange(tips.sum())))
    theta = np.radians(angle)
    sn, cs = np.sin(theta), np.cos(theta)
    az = _arch(sn,-51.-cs)
    bay = 1.56*np.sin(angle*.315) + 1.52*np.sin(angle*.706) + .83*np.cos(angle*1.41)
    dz = rand.normal(-3.78,5.4,n).clip(-12.,8.) + 1.67*bay
    z = az+dz
    z[tips] = 1579.75 + .17*(abs(angle[tips])-74.) + .62*dz[tips]
    direction = np.stack([sn,-cs,np.zeros(n)],1)
    hits = [surfaces[1].ray_cast((0.,-51.,h),a) for h,a in zip(z,direction)]
    base = np.array([hit[0][:] for hit in hits])
    normal = np.array([hit[1][:] for hit in hits])
    flow = np.stack((np.tanh((angle-10.)/7.)*.65 + .41*np.sin(.32*angle),
                     1.18+.27*np.cos(angle*.24),1.24+.27*np.sin(angle*.46)),1)
    # Group neighbouring roots into small bends in the leading edge.
    flow[:,0] += .35*np.cos(.83*angle+.22)
    flow[:,2] += .39*np.sin(.72*angle-.61)
    flow += rand.normal(0.,.39,flow.shape)
    flow -= (flow*normal).sum(1,keepdims=True)*normal
    flow /= np.linalg.norm(flow,axis=1,keepdims=True)
    across = np.cross(flow,normal)
    t = np.linspace(0.,1.,k)[None,:,None]
    short = _smooth((dz+5.)/11.)
    length = rand.uniform(9.8,20.,n) + 5.*short
    lift = rand.uniform(1.16,5.87,n) + 1.08*short
    w = np.sin(3.05*t)*rand.normal(.15,1.19,(n,1,1))
    w += .34*np.sin(6.81*t)*rand.normal(.04,1.1,(n,1,1))
    p = base[:,None] + flow[:,None]*(length[:,None,None]*t) + across[:,None]*w
    p += normal[:,None]*(np.sin(2.57*t)*lift[:,None,None]-.1)
    p[tips] = base[tips,None] + .83*(p[tips]-base[tips,None])
    _bind(cu,p,np.arange(n),v,surfaces,.075)
    r = _read(cu.points,'radius',1).reshape(n,k)
    r *= (1.28+.14*short)[:,None]
    r[tips] *= 1.24
    _write(cu.points,'radius',r)
    _write(cu.points,'position',p*.001)


def _sweep(combed, original, tree):
    """Hair drawn from the existing roots in lanes, out over the temples,
    back to the narrow neck of the twist. Keep short new growth shorter."""
    origin = np.array([0.,-51.,1591.])
    radius = _scalp_radius(tree,origin)
    rng = np.random.default_rng(2208)
    roots = combed[:,:1]-origin
    n = len(roots)
    t = np.linspace(0.,1.,combed.shape[1])[None,:,None]
    def unit(q):
        return q/np.maximum(1.e-9,np.linalg.norm(q,axis=-1,keepdims=True))
    a = unit(roots)
    b = unit(np.array([-15.,36.,1653.])-origin)
    arc = np.arccos(np.clip(a@b,-.99999,.99999))[:,:,None]
    along = t+.028*np.sin(np.pi*t)
    d = (a*np.sin(arc*(1-along))+b*np.sin(arc*along))/np.sin(arc)
    tangent = unit(np.cross(a,b))
    phi = np.arctan2(tangent[:,:,0],tangent[:,:,2])[:,:,None]
    _,y,z = roots.transpose(2,0,1)
    bend = (3.1*np.sin(8*phi+.8)+1.13*np.cos(26*phi)+
            3.6*np.cos(3*phi)+rng.normal(0,1.36,(n,1,1)))
    gain = np.sin(np.pi*t)
    across = gain*(bend+1.25*np.sin(5.6*t+22*phi)+.78*np.cos(9.2*t-19*phi+.2))+2.4*np.sin(2.67*t)
    # A hint of a side part. Comb up, then back, above each ear.
    d = d + tangent*across*.01
    d[:,:,2] += (.066*gain[:,:,0]*_smooth((-y-18.)/33.)*_smooth((z+36.)/45.))
    # Part a finger-width left of centre. The roots have a short
    # lift across the part before their direction turns towards the tie.
    sep = roots[:,:,0:1]-13.
    bank = _smooth((-roots[:,:,1:2]-28.)/30.) * _smooth((roots[:,:,2:3]-8.)/29.)
    arc_top = _g((t-.17)/.23)*_smooth(t/.12)*bank
    d[:,:,0:1] += .068*np.tanh(sep/12.)*_g(sep/48.)*arc_top
    d = unit(d)
    height = radius(d)[:,:,None]
    base = np.linalg.norm(roots,axis=2,keepdims=True)
    height += (base-height[:,:1])*(1-t)**7
    # Bundles part, flatten and bunch. Individual hairs catch the rim.
    layer = rng.uniform(0.,1.,(n,1,1))
    lane = (1.15*np.sin(13*phi+.86*t)+.96*np.cos(21*phi-.73*t)
            +.67*np.sin(42*phi)+.54*np.cos(66*phi+1.6*t))
    puff = (2.+8.5*layer+1.04*lane)*gain**.45
    puff += (.62+1.21*layer)*arc_top
    puff += bank*_g((t-.078)/.053)*layer*4.12
    puff += 2.84*arc_top*_g((sep+17.)/17.)*layer
    puff -= .79*bank*gain
    puff += 1.41*arc_top*np.sin(.52*sep+.62)*layer
    puff -= 5.6*_g(sep/9.)*arc_top
    puff += 6.1*layer*gain*_smooth((d[:,:,1:2]-.13)/.61)
    puff += (1.1+1.47*layer)*_smooth(t/.16)
    puff += rng.normal(0,.55,(n,1,1))*np.sin(4.2*t)
    # Pull the heavier lengths above the ear close to the scalp.
    side = _smooth((abs(d[:,:,0:1])-.48)/.34)*_smooth((d[:,:,2:3]+.05)/.52)
    puff -= .3*(1.52+1.13*layer)*_smooth((.33-d[:,:,1:2])/.34)*_smooth((t-.21)/.35)*gain
    puff -= .3*side*(2.15+1.80*layer)*gain
    puff = np.maximum(puff,1.04*_smooth(t/.18))
    puff += 18.*_smooth((t-.69)/.31)
    # Group the outer layer by longitude about the direction of the
    # tie. Use the distance along the skull instead of strand length
    # here so a short hair can belong to the same lock as a long one.
    cross = unit(np.cross(b,d))
    east = unit(np.cross(b,[0.,0.,1.]))
    high = np.cross(east,b)
    az = np.arctan2(d @ east,d @ high)[:,:,None]
    dist = np.arccos(np.clip(d@b,-1.,1.))[:,:,None]
    lace = (az + .031*np.cos(4.*az-2.*dist)
              + .035*np.sin(8.*az+2.67*dist) + .009*np.sin(13.*az+3.2*dist))
    groove = 27.*lace+.28*np.cos(3.*dist-az*17.)
    fine = 76.*lace+.72*np.cos(4.6*dist-az*11.)
    flow = _smooth(t/.175)*_smooth((.924-t)/.226)
    flow = flow*(.18+.82*_smooth((layer-.25)/.61))
    flow *= _smooth((d[:,:,2:3]+.08)/.36)
    flow *= _smooth((dist-.16)/.51)
    puff += flow*(2.06*np.cos(groove)+.92*np.cos(fine)
                  + 1.65*np.cos(12.*az+1.52*dist+.5*np.cos(groove)))
    draw = flow*(2.19*np.sin(groove)+.66*np.sin(fine))
    # Scattered hairs escape the comb as the surface curves over the
    # crown. Their roots and ends stay inside their parent locks.
    stray_rng = np.random.default_rng(59839)
    stray = _smooth((stray_rng.random((n,1,1))-.948)/.044)
    flight = stray*_smooth(t/.19)*(1.-_smooth((t-.64)/.25))
    phi0 = stray_rng.uniform(0.,6.28,(n,1,1))
    puff += flight*(5.45+1.47*np.cos(11.3*t+phi0)+1.33*np.sin(7.51*t))
    draw += flight*(3.84*np.sin(5.7*t+phi0))
    puff = np.maximum(puff,.96*_smooth(t/.18))
    out = origin + d*(height+puff)-cross*draw
    out += rng.normal(0,.203,out.shape)*_smooth(t/.26)
    out += rng.normal(0,2.68,(n,1,3))*t*t
    short = np.linalg.norm(original[:,-1]-original[:,0],axis=1)<29.
    out[short] = combed[short]
    # Lift growth in front of the pinna over its rim.
    ear = _smooth((1590.-combed[:,0,2])/20.)*_smooth((-combed[:,0,1]-61.)/10.)
    ear *= np.where(short,.02,1.)
    ear *= _smooth((abs(combed[:,0,0])-55.)/10.)
    # End the lift just above the ear. Carrying it through to the
    # knot makes the short side lengths stand proud of the crown.
    climb = np.sin(np.pi*t[0,:,0])**.7
    out[:,:,2] += ear[:,None]*17.*climb*(1.-.53*_smooth((t[0,:,0]-.2)/.35))
    out[:,:,1] -= ear[:,None]*7.4*np.sin(np.pi*t[0,:,0])**.74
    # The short growth at the top of the ear turns with its cartilage.
    # It ends within the sweep and does not run all the way to the knot.
    x, y, z = combed[:,0].T
    edge = (abs(x)>73.) & (abs(y+45.)<11.) & (abs(z-1583.)<8.)
    u = t*rng.uniform(1.83,3.24,(edge.sum(),1,1))
    j = u.astype(int)
    stretch = out[edge]
    lo = np.take_along_axis(stretch,j,axis=1)
    hi = np.take_along_axis(stretch,j+1,axis=1)
    out[edge] = lo+(hi-lo)*(u-j)
    # The low hair at the nape grows into the sweep. Let it finish
    # in that mass so it can flex with the neck independent of the tie.
    nape = (z<1548.) & (y>-46.) & ~short
    front = (z<1575.) & (y<-57.) & ~short
    tuft = nape | front
    q = out[tuft,:1].copy()
    u = t*rng.uniform(2.83,6.14,(tuft.sum(),1,1))
    j = u.astype(int)
    blend = out[tuft]
    lo = np.take_along_axis(blend,j,axis=1)
    hi = np.take_along_axis(blend,j+1,axis=1)
    clipped = lo+(hi-lo)*(u-j)
    clipped += (origin-clipped)*.032*_smooth(t)
    # The lowest few at the sideburn are finer and turn into the
    # curl on the cheek, following the direction of the little hairs.
    sweep = np.array([0.,-3.7,13.])[None,None,:]*t
    sweep = sweep+rng.normal(0.,2.4,(tuft.sum(),1,3))*t
    sweep[:,:,0] += 2.*np.sign(q[:,:,0])*np.sin(np.pi*t[:,:,0])
    sweep[:,:,1] += 2.5*np.sin(5.*t[:,:,0])
    clipped[front[tuft]] = (q+sweep)[front[tuft]]
    out[tuft] = clipped
    # Smooth the bend where locks gather over the parietal ridge.
    # A shorter, irregular edge of down over the tragus.
    soft = short & (abs(x)>67.) & (abs(y+75.)<12.) & (z<1576.)
    p0 = out[soft,:1]
    length = rng.uniform(.28,.89,(soft.sum(),1,1))
    out[soft] = (p0 + length*(out[soft]-p0) +
                 rng.normal(0.,1.84,(soft.sum(),1,3))*np.sin(np.pi*t*.85))
    # Several gathered locks fold over the foot of the knot.
    tie = _smooth((t-.735)/.265)
    # Keep the dense hair behind each ear close to the sweep.
    over = _smooth((1630.-z)/56.)*_smooth((y+57.)/26.)*(~short)
    out += (origin-out)*over[:,None,None]*(.019*np.sin(t*np.pi))
    out += (~(tuft|short|edge))[:,None,None]*tie*np.array([-5.4,5.46,1.8])
    out[:,1:-1] = .58*out[:,1:-1]+.21*(out[:,2:]+out[:,:-2])
    return out


def _coils(p, crown):
    """Two turns of a loose rope of hair. The inner turn slips behind the
    outer one and rises across it. Follow a curved centreline for each
    turn, with the strands rotating in its cross section as it winds.
    """
    rng = np.random.default_rng(3528)
    core = np.array([-31.,68.,crown-1.])
    axis = np.array([-.373,.88,.266])
    axis /= np.linalg.norm(axis)
    width = np.cross(axis,[0.,0.,1.])
    width /= np.linalg.norm(width)
    up = np.cross(width,axis)
    n,k = p.shape[:2]
    t = np.linspace(0.,1.,k)[None,:]
    def rnd(a,b):
        return rng.uniform(a,b,(n,1))
    second = rnd(0.,1.)>.56
    lane = rng.integers(0,17,(n,1))
    # Irregular groups of hair, merging into the roll before their ends.
    start = lane*(np.pi*2./17.) + rng.normal(0.,.068,(n,1))
    spin = start + rnd(3.75,5.29)*t
    spin += .079*np.sin(4.*spin+.2)
    # Keep fibres in hanks through each turn, leaving shallow furrows
    # where two hanks meet. A few unevenly wound lengths stand proud.
    radial = (.42*np.sin(3.*start) + .67*lane
              + rng.normal(0.,.315,(n,1)) + rnd(-.87,.87))
    theta = radial+1.35*spin+.18*np.sin(2.*spin+radial)
    rho = rnd(.01,1.)**.49
    loose = rnd(0.,1.)>.881
    wave = .74*np.sin(3*spin+1.8)+.75*np.cos(5*spin+.44)
    taper = _smooth((t-.81)/.19)
    # Wider first turn, a narrower one crossing it at the back.
    layer = rho*(1.+loose*(.175+.131*np.sin(4.1*t+start)))
    ring = np.where(second,19.55,19.81) + .82*wave + .75*np.sin(2*spin-.83)
    ring += (12.65+1.1*np.cos(theta+1.26))*layer*np.cos(theta)-3.7*taper
    axis_h = np.where(second,12.51,-10.94) + (12.65*layer*np.sin(theta))
    axis_h += (2.22*np.cos(2*spin+1.31)+1.8*np.sin(spin-.2)-3.6*taper)
    h = np.sin(spin)*ring*.963 + np.where(second,2.2,-.64)
    w = np.cos(spin)*ring + np.where(second,2.26,-1.)
    # Let the loops open into one another in places. A few strands
    # escape over the crease joining the two coils.
    axis_h += 2.75*np.cos(spin+.41)*np.where(second,-1.,1.)
    # Lower coil drops over the twist on one side. A tucked end
    # tips forward at the top, interrupting the silhouette.
    h += 1.73*np.sin(2*spin+.51) + np.where(second,-1.72,1.55)*np.cos(spin-.8)
    w += np.where(second,-2.01,.41)*np.sin(spin+.26)
    axis_h += 2.35*np.sin(spin+.64)*np.where(second,1.,-1.)
    # Offset the opening between turns so the outside has a loose,
    # twisted silhouette where it is seen against the sky.
    axis_h += (2.1*np.cos(2*spin-1.8)+1.24*np.sin(spin))*np.where(second,-1.,1.)
    h += np.where(second,-.88,1.1)
    # Tuck the underside of the outer length into the first turn.
    return_curl = _smooth((-h-8.)/18.)*second
    axis_h -= 1.3*return_curl
    w += 3.75*return_curl
    axis_h += 2.85*np.sin(theta*2.3)*np.sin(spin*1.37)
    # A broader roll, particularly on the lower, exposed edge.
    h += -2.17*(np.sin(spin)<0)*np.sin(spin)**2
    w += 2.92*np.sin(spin)*np.cos(spin-.14)*np.where(second,-1.,1.)
    offset = w[:,:,None]*width + 1.02*h[:,:,None]*up + 1.14*axis_h[:,:,None]*axis
    # Wrap each turn round the other one. Bring the firm lengths
    # back into a rounded knot before separating the flyaways.
    length = np.linalg.norm(offset,axis=2,keepdims=True)
    excess = np.maximum(length-30.,0.)
    offset *= 1.-(excess-3.7*np.tanh(excess/3.7))/np.maximum(length,1.)
    # Preserve the shallow spiral valley where the two turns meet.
    # Pull the cross-section in, keeping a few crossing fibres above it.
    seam = axis_h - (1.34 + 2.9*np.cos(spin-.91) + 1.63*np.sin(2*spin))
    channel = _g(seam/4.32)*(1.-.7*loose)*(1.+.31*np.sin(spin+.97))
    offset *= (1.-.102*channel)[:,:,None]
    # A few of the outside strands take a wider path round the rim.
    offset *= 1.+.047*_g((rho-.96)/.1)[:,:,None]*np.cos(4.1*spin)[:,:,None]
    loops = (rng.random((n,1,1))<.053)
    strand = rnd(0,6.28)[:,:,None]
    offset = offset*(1.+loops*.165*np.sin(np.pi*t[:,:,None]))
    offset += loops * axis*(2.59*np.sin(6.*t[:,:,None]+strand))
    knot = core + offset + rng.normal(0.,.292,offset.shape)
    return knot


def _comb(body, original, shift):
    surfaces = _heads(body,original,shift)
    _peach_fuzz(original,shift,surfaces)
    _brows(original,shift,surfaces)
    after = surfaces[1]
    mesh = body.data
    cap = _read(mesh.attributes['hk_scalp'].data,'value',1)[:,0]
    skull = cap>.075
    crown = (original+shift)[skull,2].max()
    # Feather the underlying scalp into the growing edge of the hair.
    mask = mesh.color_attributes['hk_mask1'].data
    color = _read(mask,'color',4)
    x,y,z = (original+shift).T
    weight = _smooth((-y-59.)/18.)*_smooth((z-1554.)/27.)*_smooth((1690.-z)/21.)
    boundary = _arch(x,y)
    tone = _smooth((z-boundary+5.1)/14.)
    color[:,3] += weight*(tone-color[:,3])
    _write(mask,'color',color)
    # A smooth extension of the scalp displacement into the combed mass.
    def fields(p):
        x,y,z = ((p.reshape(-1,3)-[0,-45.,1590.])/100.).T
        return np.stack([x*0+1,x,y,z,x*x,x*y,x*z,y*z,z*z,y*y],axis=-1)
    beta = np.linalg.lstsq(fields(original[skull]),shift[skull],rcond=1.e-4)[0]
    def fit(p):
        return p+(fields(p)@beta).reshape(p.shape)
    cu = bpy.data.objects['TEAL_Lucia.hair'].data
    _pigment(cu,.74,.40)
    p = _locks(cu)
    n = len(p)*5//6
    combed = fit(p[:n])
    t = np.linspace(0,1,combed.shape[1])[None,:]
    combed = _hairline(cu, combed, original+shift, surfaces)
    combed = _sweep(combed, p[:n], after)
    knot = _coils(p[n:],crown)
    w = _smooth(t/.301)[:,:,None]
    # Pin the coil at the tie. Widely scattered root normals would
    # otherwise fan the tips apart when Blender binds to the curved skull.
    roots = fit(p[n:,:1])
    distance = np.linalg.norm(roots[:,0]-[-9.,28.,crown-40.],axis=1)
    near = np.flatnonzero(distance<8.)
    pin = np.random.default_rng(6082).choice(near,len(roots))
    binding = cu.attributes['surface_uv_coordinate'].data
    uv = _read(binding,'vector',2)
    uv[n:] = uv[n+pin]
    _write(binding,'vector',uv)
    up = _smooth(t/.18)[:,:,None]
    route = roots[pin]*(1.-up) + np.array([-18.,43.,crown-28.])*up
    knot = route*(1.-w)+knot*w
    _write(cu.points,'position', np.concatenate([combed,knot],axis=0)*.001)
    cu = bpy.data.objects['TEAL_Fringe'].data
    _pigment(cu,.70,.43)
    _edge_hairs(cu,original+shift,surfaces)
    # Recomb the original temple and forehead tufts, preserving the
    # curve count, their bindings and the two moving wind attributes.
    cu = bpy.data.objects['TEAL_Loosened_hair'].data
    _pigment(cu,.72,.41)
    old = _locks(cu)
    p = fit(old)
    p = _hairline(cu, p, original+shift, surfaces)
    t = np.linspace(0,1,p.shape[1])[None,:,None]
    r = _read(cu.points,'radius',1).reshape(p.shape[:2])
    drift = np.ones(len(p))
    rng = np.random.default_rng(793)
    for start, sign in [(0,-1),(369,1)]:
        # Three delicate strands of curls. The remaining hairs are
        # caught up into the sweep just above the rim of the free ear.
        stray = np.arange(start,start+89)
        tucked = np.arange(start+89,start+179)
        p[tucked] = _sweep(p[tucked],old[tucked],after)
        r[tucked] *= .66
        drift[tucked] *= .14
        # Springy, uneven wisps growing in front of the tragus. Trace
        # the skin in profile and lift the individual locks away from it
        # as they turn. Let one short strand escape in the other direction.
        from region_teal_portrait import catmull
        waves = [
            [(89,1604,0), (88,1592,2), (83,1580,3), (75,1572,2),
             (70,1564,2), (73,1555,3), (80,1553,4), (82,1558,3)],
            [(96,1608,0), (95,1591,1), (88,1581,3), (83,1576,4),
             (80,1569,2), (84,1562,2), (88,1561,3), (90,1557,2)],
            [(85,1608,0), (91,1594,2), (91,1584,3), (86,1578,4),
             (85,1574,3), (90,1568,2), (96,1569,1), (99,1574,1)],
            [(88,1600,0), (86,1585,1), (79,1577,1), (71,1574,1),
             (67,1569,2), (68,1564,3), (73,1563,3)],
            [(90,1602,0), (82,1594,3), (80,1582,2), (82,1573,2),
             (79,1569,2), (74,1564,2), (74,1558,2), (72,1556,1)]]
        for j, group in enumerate(np.array_split(stray,[31,53,72,82])):
            root = p[group,0:1].copy()
            m = len(group)
            travel = t[:,:,0]*np.clip(rng.normal(.975,.094,(m,1)),.731,1.096)
            coords = catmull(waves[j],travel)
            # Adjacent hairs wind into small groups and split again at
            # the tips. Stagger the ends so they cannot form a hard hook.
            phases = rng.uniform(-np.pi,np.pi,(m,1,1))
            offset = rng.normal(0.,[.77,1.33,.3],(m,1,3))
            offset = offset + np.sin(6.*t+phases)*rng.normal(0.,[1.07,.75,.61],(m,1,3))
            coords += offset + 1.07*t*t*rng.normal(0.,[.89,1.07,.57],(m,1,3))
            if sign>0:
                coords += t*np.array([-3.4,2.2,.6])
            wave = np.empty_like(coords)
            for ii,path in enumerate(coords):
                for jj,(depth,z,lift) in enumerate(path):
                    hit = after.ray_cast((sign*113.,-depth,z),(-sign,0.,0.))[0]
                    wave[ii,jj] = hit.x+sign*max(lift,.79),-depth,z
            alpha = _smooth(t/.41)
            path = wave*alpha+root*(1.-alpha)
            path[:,1:-1] = .54*path[:,1:-1]+.23*(path[:,2:]+path[:,:-2])
            p[group] = path + rng.normal(0.,.116,path.shape)*_smooth(t/.32)
            drift[group] *= .37
        r[stray] *= 1.55
    # Index ranges are the tuft groups in Lucia's native groom.
    for group in (slice(179,328),slice(548,697)):
        lock = p[group]
        lock[:,:,1:] += t*np.array([7.,7.])
        lock[:,:,0] *= 1.-.064*t[:,:,0]
        r[group] *= .35
        drift[group]*=.46
    # Tuck the long side locks up over the ear, clearing its edge.
    for group, sign in [(slice(738,860),-1),(slice(860,982),1)]:
        u = t[0,:,0]
        root = p[group,:1].copy()
        path = np.stack((sign*(5.8*np.sin(np.pi*u)-13*u),60*u,34.*u+4.*np.sin(4*u)),axis=1)
        p[group] = root + path + rng.normal(0.,1.85,root.shape)*np.sin(np.pi*t)
        drift[group] *= .24
        r[group] *= .72
    from region_teal_portrait import catmull
    left = np.arange(982,1124)
    right = np.arange(1219,1229)
    rest = np.setdiff1d(np.arange(982,1233),np.r_[left,right])
    p[rest] = _sweep(p[rest], old[rest], after)
    r[rest] *= .69
    drift[rest] *= .12
    def forelock(index, path, spread):
        # A single lock with fibres that part, cross then join again.
        # Set the guide off the actual skin, so its shadow stays close.
        guide, normals = [], []
        for pt in path:
            hit, normal, _, _ = after.find_nearest(pt)
            guide.append(hit[:])
            normals.append(normal[:])
        w = np.array([-.11]+[3.45]*(len(path)-2)+[2.5])
        w[1] = 3.5
        if len(path)>6:
            w[1:-1] = [6.23,4.54,3.43,3.67,3.66,4.06,3.65,3.03,3.57]
        else:
            w[1:] = [7.12,13.58,9.65,2.21]
        guide = np.array(guide)+np.array(normals)*w[:,None]
        m = len(index)
        t1 = t[:,:,0]*rng.uniform(.953,1.054,(m,1))
        curve = catmull(guide,t1)
        normal = catmull(normals,t1)
        normal /= np.linalg.norm(normal,axis=2,keepdims=True)
        across = np.cross(normal,np.gradient(curve,axis=1))
        across /= np.linalg.norm(across,axis=2,keepdims=True)
        # A fine, broken edge on the turn, a denser central ribbon on
        # the long diagonal. Fibres change places following the twist.
        phase = rng.uniform(0.,2.*np.pi,(m,1,1))
        width = np.clip(rng.normal(0.,1.41,(m,1,1)),-2.9,2.9)
        depth = rng.normal(0.,.69,(m,1,1))
        turn = 4.06*t+.36*np.cos(12.7*t)
        tilt = np.cos(turn)*width+np.sin(turn)*depth*1.48
        height = np.sin(turn)*width-np.cos(turn)*depth*1.48
        bank = 1.09+.54*np.sin(14.5*t+1.38)+.28*np.cos(27.48*t-.72)
        fan = tilt*bank + .76*np.sin(12.9*t+phase)+.41*np.cos(18.6*t+phase)
        # The twist holds more tightly on its lower edge, and a few
        # fine hairs come free between the two changes of direction.
        fan = 2.96*np.tanh(fan/3.21)
        halo = np.arange(m)[:,None,None] < m//5
        loose = np.sin(7.26*t+phase*.36)*np.sin(t*np.pi)
        fan += halo*loose*2.04
        # A few finer hairs fall away from the turn and find it again.
        fan = np.clip(fan,-2.95,2.95)+halo*.82*np.sin(np.pi*t)*np.sin(6.8*t+phase)
        lift = .58*height+.51*np.sin(7.*t+phase)+halo*1.69*np.abs(loose)
        curve += across*spread*fan + normal*lift*_smooth(t/.16)
        curve += rng.normal(0.,.097,curve.shape)
        curve[:,1:-1] = .74*curve[:,1:-1]+.13*(curve[:,:-2]+curve[:,2:])
        p[index] = curve
        _bind(cu,p,index,original+shift,surfaces)
        # Keep a common tangent frame for each loose lock. Adjacent
        # scalp triangles can have very different attachment tangents.
        # The tiny spread of roots still lies on the skin.
        bind = cu.attributes['surface_uv_coordinate'].data
        uv = _read(bind,'vector',2)
        cluster = p[index,0,:]
        centre = np.linalg.norm(cluster-np.median(cluster,0),axis=1).argmin()
        uv[index] = uv[index[centre]]
        _write(bind,'vector',uv)
        drift[index] *= .32
        r[index] *= (.88 if m>20 else 1.42)
        # The finest hairs are at the outside of the twist.
        r[index] *= (1.085-.45*(fan[:,:,0]/2.95)**2)
    forelock(left,[(17,-115,1672),(8,-129,1662),(-1,-138,1647),
             (-12,-144,1639),(-24,-146,1634),(-36,-142,1629),
             (-46,-133,1622.),(-55,-125,1614),(-61,-114,1609),
             (-68,-99,1607),(-72,-83,1611)],2.43)
    forelock(right,[(38,-126,1648),(54,-124,1642),(68,-117,1628),
              (64,-124,1612),(43,-130,1598)],.85)
    # Keep the ear and nape open, a few loose hairs broken by the breeze.
    r[1233:1294] *= .08
    nape = (old[:,0,2]<1563.) & (old[:,0,1]>-34.)
    p[nape] += (p[nape,:1]-p[nape])*.39
    drift[nape] *= .58
    r[nape] *= .66
    crown_hairs = (np.arange(len(p))>=1372)&(np.arange(len(p))<len(p)-165)&~nape
    p[crown_hairs,:,2] -= 11.*np.sin(np.pi*t[0,:,0])
    p[crown_hairs,:,1] += 8.*t[0,:,0]
    r[crown_hairs] *= .76
    w = _smooth(4.6*t)
    p[-165:] += (_coils(old[-165:],crown)-p[-165:])*w
    drift[-165:] *= .27
    r[-165:] *= .63
    p[-165:] += w*(p[-165:]-np.array([-31.,68.,crown-1.]))*.104
    # Draw short growth along the side of the skull, behind the ear.
    p[1233:1294] = p[1233:1294,:1]+(p[1233:1294]-p[1233:1294,:1])*.43
    rise = p[:-165,:,2] - (crown+11.5)
    p[:-165,:,2] = np.where(rise>0, crown+11.5+4.1*np.tanh(rise/4.1), p[:-165,:,2])
    for name in ['TEAL_Breeze','TEAL_Lag']:
        at = cu.attributes[name].data
        _write(at,'vector',_read(at,'vector').reshape(p.shape)*drift[:,None,None])
    _write(cu.points,'radius',r)
    _write(cu.points,'position',p*.001)


def apply():
    """Apply Lucia's portrait once to any assembled scene containing her."""
    arm = bpy.data.objects.get('TEAL_Lucia')
    body = bpy.data.objects.get('TEAL_Lucia.body')
    if arm is None or body is None:
        return
    original, shift = _planes(arm,body)
    _comb(body,original,shift)
    _iris()
    _summer_skin(body)
