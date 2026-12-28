"""S4 rig bake. All the pose tables below use film frames.

Build a fresh copy in memory so the wrist hoses, neck links, keyed springs
and debris are evaluated from the same poses as the rigid parts. No file
or Python callback is needed at render time.
"""
import importlib
import json
from pathlib import Path
import sys
from math import radians

import bpy
from mathutils import Quaternion


def _rows(b):
    def splice(seq, lo, hi, *rows):
        return tuple(r for r in seq if r[0] < lo) + rows + tuple(r for r in seq if r[0] > hi)

    red = b.RED
    # Lean over the racket foot at the cut. The lateral component keeps
    # the hub near the centre of the dolly frame as the waist tips forward.
    b.ROOTS[red] = splice(b.ROOTS[red], 286, 299,
        (282,-3.262,-.018,.914,-6,2,-3,0,.004),
        (289,-3.245,-.075,.866,-8,1,-3,0,.008),
        (296,-3.243,-.078,.864,-8,1,-3,0,.008),
        (299,-3.223,-.141,.861,-10,-1.4,3,0,.010))

    # Both soles take the load until the forward lean.
    b.STEPS[red,'R'] = splice(b.STEPS[red,'R'], 287, 287, (300,306,-3.095,-.272,-63,.11))
    b.STEPS[red,'L'] = splice(b.STEPS[red,'L'], 294, 294, (302,312,-2.453,-.288,-26,.084))

    # Carry the turn across the first shutter, lock the neck through the
    # hold, then keep sight of the shuttle as the waist pitches forward.
    b.LOOK[red] = splice(b.LOOK[red], 264, 299,
        (264,13.5,-8.52,5.75),
        (266,14,-9,7),(271,15,-10,10),(277,16,-16,17),(283,18,-21,20.4),
        (289,20,-27.25,23.26),(296,20,-27.25,23.26),(299,22,-33.5,23.32))

    # Wrist, handle and racket form a single tool in the pose solver.
    b._SWINGS[red] = splice(b._SWINGS[red], 277, 299,
        (273,(-2.892,-.88,1.211),(.23,.18,.956),(.68,-.76,.2)),
        (276.5,(-2.968,-.956,1.095),(.19,-.176,.96),(.82,-.46,-.05)),
        (283.1,(-3.116,-.922,.884),(.07,-1,-.086),(.93,.08,-.2)),
        (289,(-3.13,-1.00,.862),(.07,-1,-.09),(.95,.06,-.2)),
        (296,(-3.132,-1.003,.859),(.07,-1,-.09),(.95,.06,-.2)),
        (299,(-3.18,-1.03,.854),(-.1,-.98,-.09),(.95,-.2,-.2)))
    b._FREE[red] = splice(b._FREE[red], 289, 299,
        (289,.126,.432,-.483),(296,.126,.432,-.483),(299,.15,.445,-.45))

    b.door = lambda t: b.curve(t, (272,0.), (277,.026), (282.7,.061), (289,.061))
    # Fire within the exposure for local frame 27. This gives the first
    # drop time to separate from the contact at the centre of the frame.
    b.SPIT = 291.84


def _shoulder(arms, b):
    # Roll the bearing on the racket arm. As the forearm lowers, the shell
    # rides out on its post before turning to expose the inside of the hood.
    original = arms.shell_frame
    def shell(side, sign, direction, t):
        rotation = original(side, sign, direction, t)
        if side == 'R':
            angle = b.curve(t, (270,0), (277,-33), (282,-48))
            rotation = rotation @ Quaternion(b.Z, radians(angle))
        return rotation
    arms.shell_frame = shell

    class SlidingCover(arms.Kit):
        # Keep the original race, replace the two rigid cheek mounts with
        # one telescoping spindle, then continue pressing the same cover.
        def ring(self, m, p, r, *args, **kw):
            if self.n == 'Pauldron_R' and r == 82.4:
                r = 81.25  # running clearance inside the folded cheek
            super().ring(m,p,r,*args,**kw)
        def cyl(self, m, p, *args, **kw):
            if self.n == 'Pauldron_R' and tuple(p) in ((84,-17,-89),(-84,-17,-89)):
                return
            super().cyl(m,p,*args,**kw)
        def box(self, m, p, *args, **kw):
            if self.n == 'Pauldron_R':
                if tuple(p) in ((83,-17,-89),(-83,-17,-89)):
                    return
                if tuple(p) == (0,-99.5,-26):
                    self.n = 'CowlGuide_R'
                    self.box('iron',(65,-46,-79.5),(20,14,6.4),1.2,3)
                    self.ring('gun',(66,-56.5,-64),14.6,11.6,51,.75,arms.XZ)
                    self.ring('iron',(66,-78,-64),15.4,14.45,6,.4,arms.XZ)
                    # The blank end of the barrel is visible as the cover
                    # swings clear. The service plug faces the joint.
                    face = arms.rx(-90)
                    self.cyl('iron',(66,-29.9,-64),14.4,2.55,.51,face)
                    self.ring('turn',(66,-28.5,-64),12.8,11.4,.86,.18,face)
                    arms.screw(self,(66,-28.6,-64),face,8.65,'steel',key=16,grade=1)
                    self.done()
                    super().__init__('Pauldron_R',self.parent)
                    self.ring('iron',(66,-92,-64),15.2,6.25,4.1,.5,arms.XZ)
                    self.ring('turn',(66,-90,-64),10.8,6.36,.57,.16,arms.XZ)
                    # Back the two handle feet with clamping strips. The
                    # upper pair has left a trace of oil on the inner face.
                    # Restore the wear seed before pressing the outer skin.
                    seed = arms.rng.getstate()
                    for z in (38,-92):
                        self.box('iron',(24,-93.45,z),(39,16,1.1),.4,5.,face)
                        for x in (14,34):
                            arms.screw(self,(x,-92.9,z),face,4.25,'iron')
                            arms.stain(self,(x,-93.98,z-3),face,22,32,.76)
                    arms.stain(self,(35,-93.94,18),face,9,54,.54,'stain')
                    arms.stain(self,(57,-93.93,-54),face,47,49,.85)
                    arms.rng.seed(716)
                    arms.stain(self,(21,-93.88,37),face,59,37,.79)
                    arms.stain(self,(17,-93.86,6),face@arms.rz(13),12,87,.88,'stain')
                    arms.trail(self,'oil',(17,-93.82,13),face,38,2.14,-77,.81,13)
                    arms.trail(self,'rust',(21,-93.79,-6),face,23,1.91,-77,.83,13)
                    arms.trail(self,'rust',(39,-93.82,19),face,16,1.73,-75,.84,11)
                    arms.stain(self,(32,-93.83,-36),face@arms.rz(-27),58,21,.74)
                    arms.scrape(self,(32,-93.74,-36),face,35,3.1,-29)
                    arms.trail(self,'oil',(20,-93.69,-35),face,44,.95,-30,.62)
                    arms.rng.setstate(seed)
            super().box(m,p,*args,**kw)
    arms.Kit = SlidingCover


def _open_cover(arms,b):
    # Each nested stage travels 36 mm with at least 10 mm still engaged.
    root = bpy.data.objects['ARMS_Tilt_R']
    joint = arms.bind('Hood_R',root)
    for name in ('ARMS_Pauldron_R','ARMS_Grab_R'):
        bpy.data.objects[name].parent = joint
    stages = []
    for i,(outer,inner,end) in enumerate(((11.45,8.95,84),(8.8,6.27,86),(6.12,0,93.7))):
        k = arms.Kit('HoodPost%d_R' % i,root)
        c = (66,-(end+32)/2,-64)
        if inner:
            k.ring('steel',c,outer,inner,end-32,.44,arms.XZ)
            k.ring('oil',(66,-end,-64),outer-.36,inner-.035,.5,.13,arms.XZ)
        else:
            k.cyl('turn',c,outer,end-32,.36,arms.XZ)
            k.ring('gun',(66,-88.5,-64),8.9,5.94,1.4,.27,arms.XZ)
        stages.append(k.done())
    pivot = arms.V((.066,0,-.064))
    poses = []
    for j in range(4*(b.N+1)+1):
        f = j*.25
        t = b.now(f)
        extension = -.036*b.ramp(t,b.T(270),b.T(280))
        for i,post in enumerate(stages):
            post.location.y = (i+1)*extension
            post.keyframe_insert('location',index=1,frame=f)
        q = arms.ry(34*b.ramp(t,b.T(274),b.T(282)))
        poses.append((f,pivot-q@pivot+3*extension*b.Y,q))
    b.keyposes(joint,poses)
    for post in stages:
        b.linear(post)


def _after_sparks(life, b):
    # Re-strike at the terminal four frames later. Recompute in world
    # space from the new birth poses as RED begins to shift his weight.
    first, scatter = b.SPIT, life.SPARK_SCATTER
    try:
        b.SPIT = first + 4
        life.SPARK_SCATTER = ((.055,.76,-.106), (.08,-.55,.59), (-.05,.39,-.19), (.03,-.24,.89))
        for i in range(4):
            life.spit(i)
            if i == 0:
                life.spit(i, True)
    finally:
        b.SPIT, life.SPARK_SCATTER = first, scatter


def _drop(label):
    proxy = bpy.data.collections.get('PROXY_' + label)
    if proxy is None:
        return
    for ob in list(proxy.all_objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for group in list(proxy.children_recursive):
        bpy.data.collections.remove(group)
    bpy.data.collections.remove(proxy)


def restage(base):
    # Preserve the active package list and passes, including partial previews.
    root = Path(base.__file__).parent
    layers = (('finish','finish'), ('surface','apply'), ('motion','apply'),
              ('look','apply'), ('cams','apply'))
    present = set(sys.modules)
    for name in present:
        if name in ('base','shot_s4_fan') or name.startswith('region_') or name in dict(layers):
            del sys.modules[name]
    b = importlib.import_module('base')
    _rows(b)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b.build_base()
    for region in json.loads((root/'regions.json').read_text()):
        label = region['id'].upper()
        name = 'region_' + label.lower()
        if name not in present:
            continue
        module = importlib.import_module(name)
        if label == 'CORE':
            import shot_s4_fan
            shot_s4_fan.fit(module)
        elif label == 'ARMS':
            _shoulder(module, b)
        elif label == 'LIFE':
            # Separate the last flecks in the first burst. Only the launch
            # vectors change. The drop and cooling still use the shared rig.
            module.SPARK_SCATTER = module.SPARK_SCATTER[:3] + (
                (.061,.006,.666), (.23,.699,-.177), (.38,.743,.463), (.14,.511,.207))
        module.build()
        if label == 'ARMS':
            _open_cover(module,b)
        if label == 'LIFE':
            _after_sparks(module, b)
        _drop(label)
    for name, function in layers:
        if name in present:
            getattr(importlib.import_module(name), function)()
    b.setup_shot('S4')
    return b
