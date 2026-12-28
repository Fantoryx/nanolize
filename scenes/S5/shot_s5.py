"""Court 04 / S5. Full figure from the side of RED's run-up."""
import math
import bpy
import numpy as np
from mathutils import Vector, Quaternion
import base as B
import filmlook
import tremble
import shot_s5_stroke as stroke
import shot_s5_wear_red as wear_red


def _track(points):
    """Interpolate each channel with a single C2 curve through its marks."""
    a = np.array(points, dtype=float)
    t, vals = a[:, 0], a[:, 1:]
    h = np.diff(t)
    slope = np.diff(vals,axis=0) / h[:, None]
    A = np.eye(len(t))
    k = np.arange(1, len(t)-1)
    A[k,k-1], A[k,k], A[k,k+1] = h[:-1], 2*(h[:-1]+h[1:]), h[1:]
    b = np.zeros_like(vals)
    b[1:-1] = np.diff(slope,axis=0)
    D = np.linalg.solve(A, b)
    def at(f):
        i = min(len(h)-1, max(0, np.searchsorted(t,f)-1))
        v = (f-t[i])/h[i]
        u = 1-v
        return u*vals[i] + v*vals[i+1] + ((u**3-u)*D[i]+(v**3-v)*D[i+1])*(h[i]**2)
    return at


CAMERA = (
    (299, -2.735, -5.168, 0.297, 4.66, 7.6, 40.2, -2.3),
    (316, -2.096, -5.382, 0.26, -1.4, 8.27, 37.1, 0.4),
    (334, -1.896, -5.331, 0.244, -3.58, 10.06, 35.1, 4.3),
    # Give the near standard room at the apex and leave a ribbon of
    # dark wall behind the falling cork as the jib rides the downswing.
    (349,-1.495,-5.872,.505,-4.65,10.65,33.75,5.1),
    (365,-1.258,-6.219,.737,-5.07,8.32,34.87,4.27),
    (377,-1.228,-6.383,.881,-5.46,7.22,35.49,4.06),
    (388,-1.204,-6.672,1.036,-5.39,5.63,36.18,3.57),
    (404,-1.067,-7.245,1.388,-5.47,1.25,36.50,2.52),
    (416,-.818,-7.44,1.753,-6.37,-2.83,35.9,.9),
    (424,-.646,-7.478,1.915,-7.43,-5.09,35.96,.08),
    (432,-.524,-7.494,1.980,-8.52,-6.50,36.23,-.60),
    (440,-.442,-7.523,2.028,-9.22,-7.55,36.52,-1.18),
)

_jib = _track(CAMERA)


def frame(f):
    # Rise off the court, riding through the apex, and level into the smash.
    x,y,z,pan,tilt,mm,roll = _jib(f+298)
    p = Vector((x,y,z))
    pan,tilt = math.radians(pan),math.radians(tilt)
    v = Vector((math.sin(pan)*math.cos(tilt), math.cos(pan)*math.cos(tilt), math.sin(tilt)))
    q = v.to_track_quat('-Z','Y') @ Quaternion((0,0,1),math.radians(roll))
    chest = B.place(B.RED,B.now(f))[2]
    # Hand the focus from the body to the nearer fist and cork together.
    grip=B.pose(B.RED,B.now(f))['GRIP'][0]
    target=chest.lerp(grip,.82*B.ramp(f,79,106))
    return p,q,mm,(target-p).dot(v)


def _camera(sc):
    cam = sc.camera
    d = cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.dof.focus_object = None
    keys = []
    for i in range(271):
        f = i*.5
        p, q, d.lens, d.dof.focus_distance = frame(f)
        keys.append((f, p, q))
        d.keyframe_insert('lens', frame=f)
        d.dof.keyframe_insert('focus_distance', frame=f)
    B.keyposes(cam, keys)
    B.linear(d)
    sc.frame_set(1)
    filmlook.dof(cam, 'wide', fstop=4.85)


def _light(label, kind, p, rgb, watts, volume=False):
    name = 'S5_' + label
    data = bpy.data.lights.new(name,kind)
    data.color = rgb
    data.energy = watts
    data.cycles.max_bounces = 1
    obj = bpy.data.objects.new(name,data)
    B.collection('S5').objects.link(obj)
    obj.location = p
    obj.visible_volume_scatter = volume
    return obj


def _return(label, pos, aim, size, watts, rgb, spread, receive=None, volume=False):
    o = _light(label, 'AREA', pos, rgb, watts, volume)
    o.rotation_euler = (Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    o.data.shape = 'RECTANGLE'
    o.data.size,o.data.size_y = size
    o.data.spread = math.radians(spread)
    if receive:
        o.light_linking.receiver_collection = receive
    return o


def _light_plot(sc):
    for label,scale in {'Gallery_return':.762,'North_return':.92,'High_return':.86,
                        'Stair_return':.805,'East_return':.89}.items():
        obj = sc.objects.get('LOOK_'+label)
        if obj and obj.type=='LIGHT':
            obj.data.energy *= scale
    sc.view_settings.exposure -= .18

    # Reflected light flagged to the playing lane.
    rim = ('RACKET_R_Graphite','RACKET_R_Grommets','RACKET_R_Cone')
    catches = bpy.data.collections.new('S5_Edge')
    for o in sc.objects:
        if o.name.startswith(('ARMS_','RED_','CORE_','BIRD_','LIFE_Grit','LIFE_Motes')+rim):
            catches.objects.link(o)
    _return('Last_window', (1.8,2.63,5.0), (-2.1,-.3,1.86), (2.46,1.04),
            386, (1.,.764,.48), 84, catches)
    _return('Stair_edge', (-5.17,.77,3.80),(-2.72,-.31,1.8),(2.16,.56),
            217, (.572,.882,1.), 85, catches)
    _return('Court_return',(.43,-2.62,.60),(-2.46,-.32,1.38),(2.48,1.86),
            34,(1.,.84,.656),98,catches)

    # Keep the orange source behind the spindle face. The cap stays dark
    # while the grille and the inside edges of the open doors catch it.
    if sc.objects.get('RIG_RED_CHEST'):
        bulb = _light('Blower', 'POINT', (.114,0,-.01), (1.,.22,.025), 2.05)
        bulb.parent = sc.objects['RIG_RED_CHEST']
        bulb.data.shadow_soft_size = .053
        bulb.data.use_custom_distance = True
        bulb.data.cutoff_distance = .4

    # The gallery also catches the thin graphite edge as it passes
    # the ribs. Keep the strings out of that return through the roll.
    flight = bpy.data.collections.new('S5_Flight')
    for o in sc.objects:
        if o.name.startswith(('BIRD_',)+rim):
            flight.objects.link(o)
    if flight.objects:
        glint = _return('East_glint',(1.70,-2.72,4.55),(-.45,-.62,2.4),
                        (1.71,2.5),122,(1.,.92,.77),63,flight)
        glint.data.cycles.max_bounces = 0

    # One set of brighter panes behind the free hand. Carry their daylight
    # along the sun vector into the air above the service line. The original
    # sun and roof cast all the shadows on the court.
    dust = bpy.data.collections.new('S5_Clerestory')
    for o in sc.objects:
        if o.name.startswith(('FILM_haze','LIFE_Motes','LIFE_Grit','BIRD_')):
            dust.objects.link(o)
    if dust.objects:
        sky = Vector((5.64, 7.89, B.ROOF_Z + .221))
        _return('Pane', sky, sky-Vector(B.SUN_TO)*10, (2.54,1.74),
                152, (1.,.766,.51), 3.9, dust, volume=True)


def _red_returns(sc):
    """Give the worn enamel neutral light from the same two windows."""
    red = bpy.data.collections.new('S5_RED_returns')
    for name in ('RED', 'ARMS', 'CORE'):
        red.children.link(bpy.data.collections[name])

    for name in ('LOOK_North_return', 'S5_Stair_edge'):
        lamp = sc.objects.get(name)
        if lamp is None:
            continue
        white = lamp.copy()
        white.data = lamp.data.copy()
        white.name = name + '_RED'
        lamp.users_collection[0].objects.link(white)
        white.data.color = (1., 1., 1.)
        # The quarter-scale preview runs brighter than the 4K picture.
        # Keep the helmet readable without washing out the 09 at the cut.
        white.data.energy *= 1.10
        white.light_linking.receiver_collection = red

        others = bpy.data.collections.new(name + '_without_RED')
        original = lamp.light_linking.receiver_collection
        if original is None:
            for group in red.children:
                others.children.link(group)
            for child in others.collection_children:
                child.light_linking.link_state = 'EXCLUDE'
        else:
            # The stair shares S5_Edge with two warm returns. Keep those
            # intact and give the cool stair its own shorter list.
            for obj in original.objects:
                if obj.name not in red.all_objects:
                    others.objects.link(obj)
        lamp.light_linking.receiver_collection = others


def _details(sc):
    for o in sc.objects:
        if o.name.startswith(('TEAL_','JADE_','GRIP_','RACKET_T')):
            o.hide_render = True
    for name in ('LIFE_Floating lint','MOTION_Cotton fly'):
        mat = bpy.data.materials.get(name)
        if mat:
            for node in mat.node_tree.nodes:
                if node.type in ('MIX_RGB','BSDF_DIFFUSE','BSDF_TRANSLUCENT'):
                    for color in node.inputs:
                        if color.type=='RGBA' and not color.is_linked:
                            color.default_value[:3] = [v*.45 for v in color.default_value[:3]]

    # Very slight movement of the jib on the sprung boards during the
    # run-up. Let it die away as the shot stretches out at the apex.
    def load(f):
        return (.28+.72*B.ramp(f,10,13))*(1-B.ramp(f,39,61))
    tremble.bake(sc.camera,B.N,seed=1409,preset='mount',peak_px=4.8,
                 location=False,envelope=load)
    for j,o in enumerate(sorted((o for o in sc.objects if o.name.startswith('RED_Crown_Hinge.')),
                                 key=lambda o:o.name)):
        tremble.bake(o,B.N,seed=387+j,preset='mount',peak_px=27,
                     location=False,envelope=load)
    sc.frame_set(1)


def _air(life,B):
    # The two toe pivots loosen chips. Save suspended chalk for the landing.
    life.DUST_GAIN = 3.55
    life.JET_GAIN = .66
    life.JET_SEGMENTS = 7
    # Steam breaks up more quickly in the relief plume as RED descends.
    valve=life.valve
    def release(birth,duration,light,phase,nu):
        parcel=valve(birth,duration,light,phase,nu)
        def drift(t):
            p,r,w=parcel(t)
            if not light:
                # v is the age of an individual puff. The pressure
                # at its time of release (age-v) falls as the pack vents.
                age=max(0.,t-birth)
                v=min(age,duration)*nu
                a=1-math.exp(-v*246.)
                turn=B.ramp(v,.007,.068)
                p+=Vector((-.143,.052,.354))*a
                p+=Vector((-.390,.103,.059))*turn
                p+=Vector((.152,-.09,.053))*B.ramp(v,.053,.111)
                r+=a*(.132+.051*B.ramp(age,.01,.085))
                tail=1.-.79*B.ramp(age-v,.009,.051)
                w*=tail*(.65-.32*B.ramp(v,.010,.030)+.19*B.ramp(v,.033,.061))
            return p,r,w
        return drift
    life.valve=release

    # High initial velocity spins up the front curl while the
    # trailing jet breaks into wisps. Both start at the valve cue.
    roll=life.roll
    def billow(g,co,total,birth):
        field,flow,swirl=roll(g,co,total,birth)
        def front(f,t,p):
            age=max(0.,t-birth)
            return swirl(f,t+.049*(1-math.exp(-age*200)),p)
        return field,flow,front
    life.roll=billow

    life.KICK_COUNTS = (life.KICK_COUNTS[0],26,40,*life.KICK_COUNTS[3:])
    life.HEAVY_KICKS = (8,)
    flakes = life.flakes
    def shed(label,mat,timeline,sizes,angles,spin,solver,seed):
        if label.startswith('Grit 425'):
            # Suppress the front grains until the tread reaches the boards.
            t0=B.T(425)
            base=solver(t0)[0]
            mount,q=B.pose(B.RED,B.T(428))['BOOT_R']
            u=(base-np.array(mount))@np.array(q@B.X)
            def edge(t):
                pos,w,age=solver(t)
                delay=1.-B.ramp(t,t0,B.T(430))
                return pos,w*(1-delay*np.clip((u+.095)/.09,0,1)),age
            return flakes(label,mat,timeline,(sizes*1.83).clip(max=.0032),angles,spin,edge,seed)
        if not label.startswith('Grit '):
            return flakes(label,mat,timeline,sizes,angles,spin,solver,seed)
        def falling(t):
            p,w,age = solver(t)
            return p,w*(1-B.ramp(t,B.now(47),B.now(59))),age
        # Coarse chips skip close to the floor. Leave the twelve fine
        # flecks drawn up by each boot small, so they fade in the air.
        s = sizes.copy()
        s[:len(s)//4] *= 1.94
        s[len(s)//4:-12] *= 1.64
        s[-12:] *= .79
        return flakes(label,mat,timeline,s.clip(max=.0041),angles,spin,falling,seed)
    life.flakes = shed

    def toes():
        mat = life.flake_material('Fragments of varnish and chalk',None,None,.36,life.GRIT_RAMP)
        for i in (1,2):
            f,t,a,s,p = B.dust_origins()[i]
            p = B.point(a,'BOOT_'+s,t,(.143,0,0))
            life.grit((f,t,a,s,p),i,mat)
        # A restrained burst from the heel. Only about 36 ms elapse
        # between impact and the cut. The valve is already open by then.
        f,t,a,s,p=B.dust_origins()[3]
        heel=B.point(a,'BOOT_'+s,t,(-.041,0,0))
        heel.z=0.
        event=f,t,a,s,heel
        life.grit(event,3,mat)
        # A short pocket of chalk clears the outside of the boot
        # first. Its centre moves away from the heel along the floor.
        _,plume=life.tread_jet(event)
        def outside(now):
            pos,r,gain=plume(now)
            u=1-math.exp(-11*max(0,now-t))
            pos.x-=.095*u
            pos.y-=.174*u
            pos.z+=.018*u
            return pos,r*1.25,gain*.88
        # A smaller crescent from the toe as it comes flat.
        toe=B.point(a,'BOOT_'+s,B.T(428),(.136,0,0))
        _,fan=life.dust_lobe((428,B.T(428),a,s,toe),False)
        def puff(now):
            pos,r,gain=fan(now)
            v=1.-math.exp(-12*max(0,now-B.T(428)))
            pos.x+=.26*v
            pos.z+=.062*v
            return pos,r*.84,gain*.63
        life.chalk_volume('Dust heel',[life.dust_lobe(event,False),
                            (t,outside),(B.T(428),puff)],0.958)
        mat=bpy.data.materials['LIFE_Dust heel suspension']
        mat.cycles.volume_step_rate=.31
    life.footsteps = toes


def _board(mod,B):
    # The upper binding responds to the shock through the boards first.
    # Leave the later, broader pressure wave to NET's cable simulation.
    original=mod.displacement
    grid=np.linspace(-B.POST_Y,B.POST_Y,mod.PIN_GRID[1])
    def displacement(t,hist):
        d=original(t,hist)
        age=t-B.T(B.TOUCHDOWN)-.004
        if d.shape==(4,len(grid)) and 0.<age<.037:
            # The short downward tug rebounds once. Its value and speed
            # both go to zero before the long wave reaches the tape.
            u=np.clip((age-.001*abs(grid+.45))/.032,0.,1.)
            amp=66.*(u*(1.-u))**2*(.61-u)
            pulse=amp*np.exp(-.5*((grid+.45)/.762)**2)
            d+=np.outer([.0046,.0017,-.0058,.0026],pulse)
        return d
    mod.displacement=displacement


def _prepare(B):
    def package(key,mod,B):
        if key=='LIFE':_air(mod,B)
        if key=='NET':_board(mod,B)
    B.before_package=package


def apply():
    global B
    B = stroke.rebuild(B,'S5',_prepare)
    sc = bpy.context.scene
    stroke.dress(B,sc)
    _camera(sc)
    _details(sc)
    wear_red.apply()
    _light_plot(sc)
    _red_returns(sc)
    filmlook.motion_blur(sc, shutter=.36)
    # Set the adaptive threshold within the sample cap.
    samples = sc.cycles.samples
    filmlook.quality(sc, 'wide', threshold=.026)
    sc.cycles.samples = samples
    stroke.check(B,'S5')
