"""TEAL at the service mark. Controls in film frames, with shutter handles."""
from importlib import import_module, reload
from math import radians, exp
import sys

import bpy
import numpy as np
from mathutils import Quaternion, Vector
import tremble


def _downstroke(i):
    # A late ease into the drop from 54 to 60. Sample at the same quarter
    # frames as the wrist so that there is one continuous acceleration
    # into the move, with a little travel left through the final shutter.
    u = i / 24.
    d = .985 * u**4 * (15 - 24*u + 10*u*u) + .015 * u*u
    return (104+i/4, 2.568+.010*d, 1.236-.0094*d, 1.65-.052*d, -10+d, 10-d)


# Lead with the shoulder. Keep both feet and the service grip on their marks.
BODY = (
    (52, 3.318, 1.007, .884, 177, 197, 0, 0, .004),
    (70, 3.330, 1.009, .881, 177, 197, 1, 0, .004),
    (74, 3.325, 1.014, .878, 178, 199, 2, 0, .004),
    (80, 3.284, 1.030, .868, 192, 219.7, -4.5, -4.8, .002),
    (84, 3.253, 1.003, .864, 202, 231, -8, -7.5, .001),
    (107, 3.253, 1.003, .862, 202, 231, -8, -7.5, .002),
    (112, 3.278, .982, .861, 198, 227, -6.2, -3.9, .004),
    (118, 3.280, .990, .873, 177, 180, 4, -1, .007),
)
BIRD = (
    (76, 2.800, 1.200, 1.42, 0, -7),
    (82, 2.582, 1.226, 1.66, -10, 10),
    (88, 2.571, 1.234, 1.65, -11, 11),
    (104, 2.568, 1.236, 1.65, -10, 10),
    *(_downstroke(i) for i in range(1,25)),
    (111, 2.57808, 1.22652, 1.59758, -8.992, 8.992),
    (114, 2.720, 1.110, 1.42, 0, 4),
)
# The turret cancels the turn of the chest. All bank is above the neck.
LOOK = (
    (51, -47, 3, -5.2), (56, -45.6, 4.7, -5.7), (61, -43, 6.9, -6.1),
    (63, -41.6, 7, -14.6), (65, -39.9, 7, -25.9), (67, -38.2, 7.1, -32.8),
    (70, -37, 7.2, -39.1), (75, -40.6, 7.6, -37.8), (80, -59.9, 11.6, -36.9),
    (82, -67.6, 12.5, -29.8), (84, -72.9, 13, -23.4), (92, -73.6, 15.1, -23.8),
    (98, -73.8, 16.1, -23.1), (107, -73.5, 16.7, -12.2),
    (110, -69.3, 15.4, -10), (114, -53.7, 13.4, -5.1),
)


def _replace(rows, start, end, new):
    return tuple(r for r in rows if r[0] < start) + new + tuple(r for r in rows if r[0] > end)


def _poses(B):
    B.ROOTS[B.TEAL] = _replace(B.ROOTS[B.TEAL], 52, 115, BODY)
    B.LOOK[B.TEAL] = _replace(B.LOOK[B.TEAL], 52, 109, LOOK)
    B._PRESENT = _replace(B._PRESENT, 77, 110, BIRD)
    B.JAW_CLOSED = .0284  # further 2.1 mm of slide travel on each side

    # The moving wrist and the suspended bird sample one trajectory,
    # including between film frames. Use denser keys during the lift.
    knots = [i/4. for i in range(4*(B.N+1)+1)
             if i%2 == 0 or 10 <= i/4. <= 38 or i/4. >= 53]
    B.strike_frames = lambda: [(f, B.now(f)) for f in knots]

    # Small corrections at the tool, before solving the shoulder, elbow
    # and coupling. The same transform drives the real shuttle and jaws.
    original = B.held
    slow = tremble.series(62, seed=358, slow=.00054, fast=.00011, bumps=0.)
    across = tremble.series(62, seed=498, slow=.00023, fast=.00006, bumps=0., avoid=[slow])
    trim = tuple((n / 4., y, z) for n, (y, z) in enumerate(zip(across, slow)))

    def held(t):
        if t < B.T(73) or t > B.T(114):
            return original(t)
        x, y, z, pitch, roll = B.track(B._PRESENT, t)
        # Turn the ferrules into view. The nose clears the bright cuff
        # as the wrist relaxes and the whole arm starts to come down.
        a = B.curve(t, (73, 0.), (83, 1.), (105, 1.), (109.8, .65),
                    (111, .637), (114, 0.))
        twist = B.curve(t, (73, 0.), (77, -13.), (80, -7.), (84, 4.0),
                        (89, 8.2), (102, 7.0), (105, 5.7), (110, -4.), (114, 0.))
        dy, dz = B.pchip(trim, B.local('S2', t))
        load = B.ramp(t, B.T(80), B.T(88)) * (1 - B.ramp(t, B.T(104), B.T(112)))
        return (Vector((x, y + load * dy, z + load * dz)),
                B.rot(-13*a, pitch + 18*a, roll + 15.5*a) @ B.rot(twist))
    B.held = held

    # Bring the elbow under the clamp to put some dark wall behind
    # the lacing and cork. Keep the wrist, shoulder and tool marks.
    pose = B.pose

    def service(actor, t):
        mounts = pose(actor, t)
        if actor == B.TEAL and B.T(49) <= t <= B.T(112):
            shoulder = mounts['UPPER_R'][0]
            wrist = mounts['WRIST_R'][0]
            lateral = B.mix(.42, .13, B.ramp(t, B.T(68), B.T(77)))
            upper, fore, end = B.ik(shoulder, wrist, B.UPPER[actor], B.FORE[actor],
                                    Vector((.257, lateral, -1)), False)
            mounts['UPPER_R'] = upper
            mounts['FORE_R'] = fore
            mounts['WRIST_R'] = end, fore[1]
        return mounts
    B.pose = service


def _aerial(B, teal):
    # Feed the hinge correction into the prongs' inertial spring solve too.
    teal.YOKE_CANT += radians(20)
    original = teal.rake
    def hinged(t):
        advance = B.curve(t, (50, 0), (56, 0), (62, 20), (67, 16), (70, 17),
                          (75, 18), (80, 27), (84, 30), (89, 30), (101, 30),
                          (110, 34))
        return original(t) @ Quaternion(B.Y, radians(advance))
    teal.rake = hinged


def _press(B):
    # Under load the three rubber lands lose their crown and their
    # unsupported front edges bulge. The heel stays in the steel tray.
    for side, sign in zip('AB', (1, -1)):
        pad = bpy.data.objects['GRIP_Clamp_pad' + side]
        key = pad.shape_key_add(name='S2_Load', from_mix=False)
        for point in key.data:
            x, y, z = point.co
            free = 1 - B.ramp(abs(y), .0012, .0043)
            # Inverse of the small dish in GRIP.shuttle_pad(), so each
            # smooth land takes pressure over its width. Keep the grooves.
            d2 = (x - sign*.002)**2 + z*z
            dish = .0001025 * (1 - exp(-max(0., d2 - .075e-6)/35e-6))
            point.co.y += free * sign * dish
            point.co.z -= free * (.0005 + .00295 * (1 - B.ramp(z, 0., .0055)))
            point.co.x += free * .00082 * B.ramp(x, .008, .011)
        key.value = 1.

    def smooth(a, lo, hi):
        u = np.clip((a-lo)/(hi-lo), 0, 1)
        return u*u*(3-2*u)

    # Keep spine and vane together. Take up the lateral squeeze above
    # the top binding. At the edges of each shoe the unconfined feathers
    # spring out slightly, with a shallow crease just under the lip.
    for part in ('Flight feathers', 'Quills and spines'):
        keys = bpy.data.objects['BIRD_' + part].data.shape_keys.key_blocks
        co = np.empty((len(keys[0].data), 3), 'f')
        keys[0].data.foreach_get('co', co.ravel())
        x, y, z = co.T
        r = np.abs(y)
        bend = smooth(r, .016, .029) * smooth(z, .020, .050)
        x += .095 * x * bend
        z += .22 * np.maximum(r-B.JAW_CLOSED, 0.) + .00020 * bend
        r -= .00064 * bend
        edge = smooth(np.abs(x), .0142, .0175) * (1-smooth(np.abs(x), .0175, .0225))
        corner = edge * smooth(z, .040, .053)
        r += .00340 * corner
        z += .00066 * corner
        r += .00165 * np.exp(-((z-.041)/.0034)**2) * smooth(r, .018, .026)
        r -= .00053 * np.exp(-((z-.045)/.0019)**2) * edge
        limit = (B.JAW_CLOSED - .000004 + .00185 * corner
                 + .00127 * (1 - smooth(z, .040, .0427)))
        y[:] = np.sign(y) * (np.minimum(r,limit) + .0007 * np.maximum(r-limit, 0.))
        keys['BIRD_Clamp'].data.foreach_set('co', co.ravel())


def _drop(name):
    proxy = bpy.data.collections.get(name)
    if proxy:
        for ob in list(proxy.all_objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        for child in list(proxy.children_recursive):
            bpy.data.collections.remove(child)
        bpy.data.collections.remove(proxy)


def restage(B):
    """Rebake the packages that sample the shared controls at build time.

    Reuse the same modules, layer order and selections as the first build.
    All substitutions are local to this S2 build in memory.
    """
    passes = (('finish', 'finish'), ('surface', 'apply'), ('motion', 'apply'),
              ('look', 'apply'), ('cams', 'apply'))
    use = [(name, method) for name, method in passes if name in sys.modules]
    packages = [rid for rid in B.IDS if 'PROXY_' + rid not in bpy.data.collections]
    for name in list(sys.modules):
        if name.startswith('region_') or name in dict(passes):
            del sys.modules[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    reload(B)
    _poses(B)
    B.build_base()
    for rid in packages:
        mod = import_module('region_' + rid.lower())
        if rid == 'TEAL':
            _aerial(B, mod)
        if rid == 'BIRD' and 'GRIP' in packages:
            # GRIP.tool_seat follows the bird even at shutter subframes.
            # Do not add the wrist interpolation error a second time.
            mod.clamp_motion = lambda: ()
        mod.build()
        _drop('PROXY_' + rid)
    for name, method in use:
        getattr(import_module(name), method)()
    B.setup_shot('S2')
    if 'GRIP' in packages and 'BIRD' in packages:
        _press(B)
