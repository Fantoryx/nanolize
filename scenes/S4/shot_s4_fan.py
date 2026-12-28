"""Chest doors, fan and emissive panel, animated on the film clock.

Positive X faces out of the chest. Rotor space is behind the fixed guard and in
front of the panel. Lengths in millimetres in the Part, metres in the scene.
"""
from math import radians, cos, sin, tau, sqrt
import bpy
import base as B
from region_core_parts import Part, PAINT, V, X, Y, Z, rect, ring2, slot
from region_core_service import chip, torque

LIGHT = (1., .548, .0)
K = 1.12              # ring 200 -> 224 mm wide; the gap between the doors is 210 to 230 mm
TRAVEL = ((272, 0.), (277, .026), (283, .063), (287, .097),
          (289, .106), (290, .1043), (291, .105))


def heat(t):
    # A trace at the first crack, then the lamp and its reflections rise
    # together until the panel reaches its running temperature.
    return (.14*B.ramp(t, B.T(272), B.T(273.5)) +
            .39*B.ramp(t, B.T(272), B.T(277)) +
            .47*B.ramp(t, B.T(272), B.T(283)))


def glow(t, rim=False):
    u = B.ramp(t, B.T(275), B.T(282))
    start, end = ((.84,.101,.014),(.90,.40,.015)) if rim else ((1.,.185,.026), LIGHT)
    return tuple(a + (b-a)*u for a,b in zip(start,end))


def _widen(p, start=0):
    # About the axis of the fan only. Depth, and so every clearance along X, stays.
    for i in range(start, len(p.v)):
        x, y, z = p.v[i]
        p.v[i] = V((x, y*K, z*K))


def fit(core):
    # Build the two stages separately, before the stamped parts are batched.
    # The die springs and four bearing sleeves per side use the short stroke.
    # Only the outboard sleeve plate and the armoured door go on to 105 mm.
    original = core.carriage
    slides = {}
    def carriage(leaf, sign, z):
        if sign not in slides:
            side = 'L' if sign > 0 else 'R'
            slides[sign] = Part('Chest_Carriage_' + side, 'CHEST')
            # Relieve the rear of the saddle for the sliding plate. Only
            # the saddle has been pressed at this point in leaf assembly.
            for v in leaf.v:
                v.x = 148 + (v.x - 148)*.36
        sled = slides[sign]
        start = len(sled.v)
        original(sled, sign, z)
        for v in sled.v[start:]:
            if v.x > 137.8:
                v.x = 137.8 + (v.x-137.8)*.52

        pin = 87 if z > 0 else 99
        edge = 23 if z > 0 else 36
        slot_u = sign*(pin-22.)
        leaf.plate((142.8,0,z), X, rect(146-edge,21,3,sign*(146+edge)/2,0),
                   3.2, 'park', .46, 1.5, holes=[slot(68,10,slot_u)], side='drawn')
        sled.cyl((142.65,sign*pin,z), X, 4.65, 3.3, 'plate', .34, 24)
        for dz in (-7.7,7.7):
            leaf.rod((142.29,sign*(edge+6),z+dz), (142.29,sign*139,z+dz), .87, 'rod', .1, 10)

    original_slide = core.slide
    def slide(leaf, sign):
        original_slide(slides[sign].finish(), sign)
        for j in range(4*(B.N+1)+1):
            f = j*.25
            leaf.location.y = sign * B.curve(B.now(f), *TRAVEL)
            leaf.keyframe_insert('location', index=1, frame=f)
        B.linear(leaf)

    original_seal = core.heat_seal
    def seal(leaf, sign):
        start = len(leaf.v)
        original_seal(leaf, sign)
        # Shorter pin and keeper at the lower knuckle. The outer tip stays
        # put, the root clears the end of the first slide on the run-up.
        for v in leaf.v[start:]:
            if v.z < -140.:
                v.y = sign*(211. + (abs(v.y)-211.)*.68)

    core.heat_seal = seal
    core.carriage = carriage
    core.slide = slide
    core.blower = _fan


def _diffuser():
    # Frosted, illuminated ceramic. The lip shades only the outer few mm.
    mat = bpy.data.materials.new('FAN_Opal')
    mat.use_nodes = True
    nt = mat.node_tree
    def node(kind,x,y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        return n
    bs = nt.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (.27,.16,.074,1.)
    bs.inputs['Roughness'].default_value = .6
    tex = node('TexCoord',-1420,170)
    radius = node('VectorMath',-1180,150)
    radius.operation = 'DISTANCE'
    radius.inputs[1].default_value = (.09,0.,0.)
    nt.links.new(tex.outputs['Object'],radius.inputs[0])
    edge = node('MapRange',-943,130)
    edge.interpolation_type = 'SMOOTHERSTEP'
    edge.inputs['From Min'].default_value = .061*K
    edge.inputs['From Max'].default_value = .088*K
    nt.links.new(radius.outputs['Value'],edge.inputs[0])
    tint = node('MixRGB',-670,134)
    nt.links.new(edge.outputs[0],tint.inputs[0])
    nt.links.new(tint.outputs[0],bs.inputs['Emission Color'])
    hot = bs.inputs['Emission Strength']
    for f,t in B.frames():
        for j in (1,2):
            tint.inputs[j].default_value = (*glow(t, j==2), 1.)
            tint.inputs[j].keyframe_insert('default_value',frame=f)
        hot.default_value = 2.73*heat(t)
        hot.keyframe_insert('default_value',frame=f)
    B.linear(nt)
    PAINT['opal'] = mat


def _housing(p):
    # Inset the cartridge into the existing 252 mm recess, gasket seated
    # against the cabinet. Leave room for both linear guides.
    p.plate((116.1,0,0),X,rect(260,262,9),4.2,'dark',.85,3,
            holes=[ring2(98.5*K,112)],side='park')
    for sy in (-1,1):
        for sz in (-1,1):
            c = V((118.2, sy*93., sz*112.))
            p.screw(c,X,5.65,'plate' if sy*sz > 0 else 'drawn',True)
            if sy < 0 and sz > 0:
                torque(p,c,X,5.65,-.74)
    # The plate and its corner screws keep their size, the cartridge grows.
    start = len(p.v)
    # Matte well, one unbroken panel and the central drive boss.
    p.cyl((88.2,0,0),X,86.,3.6,'opal',.54,112,inner=9.)
    p.cyl((93.,0,0),X,8.7,15.,'park',.55,48)
    p.cyl((94.,0,0),X,19.7,7.,'iron',1.1,56,inner=8.75)
    p.lathe((0,0,0),X,[(85.5,97.3),(118.2,97.3,'iron'),(118.2,100.),
        (123.7,100.,'plate'),(125.1,98.8,'gunblue'),(125.1,96.5,'grease'),
        (124.5,96.1,'grease'),(124.5,95.2,'drawn'),(125.5,94.3,'dark'),
        (125.5,88.4,'park'),(124.9,87.7,'iron'),(124.9,86.6,'tin'),
        (123.3,85.1,'park'),(91.,85.1,'cu'),(90.,85.8,'seal'),
        (90.,86.4,'seal'),(85.5,86.4)],'dark',120,closed=True)
    for k in range(8):
        a = (k+.5)*tau/8
        c = V((125.48,91.9*cos(a),91.9*sin(a)))
        p.screw(c,X,2.58,'oxidised' if k in (1,6) else 'drawn',True)
        if k==1:
            torque(p,c,X,2.6,-.93)
    # A pair of concentric wire guards on pressed clips. The narrow tongue
    # of each clip carries the inner wire. Their backs clear the moving tips.
    for r in (44.,66.):
        p.bead((121.75,0,0),X,r,.84,'park',112,10)
    for j in range(4):
        phi = j*tau/4
        d = Y*cos(phi) + Z*sin(phi)
        h = X.cross(d)
        loop = [(42.,-1.25),(58.2,-1.6),(61.,-4.),(85.,-4.8),(88.1,-5.4),
                (94.5,-5.4),(97.,-3.),(97.,3.),(94.5,5.4),(88.1,5.4),
                (85.,4.8),(61.,4.),(58.2,1.6),(42.,1.25)]
        edge = [(a*cos(phi)-b*sin(phi),a*sin(phi)+b*cos(phi)) for a,b in loop]
        p.plate((126.65,0,0),X,edge,2.3,'gunblue',.47,1.2,side='drawn')
        for r in (44.,66.):
            p.cyl(124*X + r*d,X,1.62 if r==44 else 2.34,3.45,'drawn',.26,18)
        p.rod(127.62*X+69*d,127.62*X+83*d,.89,'drawn',.21,12)
        p.screw(127.8*X + 91.8*d, X, 2.86, 'plate')
        for s in (-1,1):
            p.rod(125.84*X+62*d+s*h*3.37,125.84*X+84.8*d+s*h*4.06,
                  .63,'iron',.15,10)
    _widen(p, start)


def _blade(p, a):
    # A pressed airfoil in cylindrical sections. The trailing edge returns
    # towards the hub, with a rolled leading edge and rounded outer corners.
    prev = None
    for i in range(37):
        t = i/36
        r = 25.4 + 53.9*t
        half = 7.1 + 5.5*B.smooth(t*1.57)
        if t > .917:
            half -= 4.1*(1.-sqrt(max(0.,1.-((t-.917)/.083)**2)))
        mid = a + radians(9*t - 25*t*t)
        pitch = .78 - .345*t
        section = []
        for j in range(24):
            u = -cos(tau*j/24)
            angle = mid + half*u/r
            x = 108.45 + u*half*pitch + (1-u*u)*(1.8-.5*t) - .82*sin(tau*j/24)
            section.append((x,r*cos(angle),r*sin(angle)))
        row = p.verts(section)
        if prev:
            for k in range(len(row)):
                mat = 'drawn' if k in (0,1,11,12,13) else 'temper'
                p.face((prev[k-1],prev[k],row[k],row[k-1]),mat,True)
        else:
            p.face(row[::-1],'temper')
        prev = row
    p.face(prev,'plate')


def _boss(p):
    # The impeller carries a turned lip and a spun red cap crimped onto
    # the centre web. Sink the shaft nut into a cupped washer.
    p.lathe((0,0,0),X,[(101.,8.94),(98.7,8.94),(98.7,23.),(101.2,26.8),(116.4,26.8,'iron'),
        (118.,28.),(121.3,28.,'plate'),(123.4,26.7,'grease'),
        (123.4,24.3,'drawn'),(123.9,23.8,'gunblue'),(124.,20.6,'grease'),
        (123.4,19.7),(122.9,17.)],'dark',80)
    p.bead((123.4,0,0),X,25.65,.49,'iron',72)
    p.cyl((124.,0,0),X,19.75,2.1,'oil',.42,72,inner=17.45)
    p.lathe((0,0,0),X,[(122.7,16.7),(125.1,17.1,'ox'),(126.5,17.1,'ruby',.68),
        (127.8,16.65,'red',.58),(128.7,15.2,'ox',.32),(128.9,14.5,'ruby',.18),
        (129.3,14.05,'red'),(130.03,11.35,'red'),(130.1,8.2,'ruby'),
        (130.03,6.87,'ox'),(128.7,6.09,'oil'),(128.44,5.8)],'ruby',72)
    p.bead((128.68,0,0),X,15.07,.36,'oxidised',72)
    p.bead((130.03,0,0),X,7.04,.31,'ox',56)
    p.lathe((0,0,0),X,[(128.4,5.96,'grease'),(129.2,5.96,'drawn'),(129.7,5.43,'nickel'),
        (129.58,5.14,'gunblue'),(129.75,4.41,'oil'),(129.44,3.98),(128.17,3.98)],
        'gunblue',56,closed=True)
    p.cyl((128.45,0,0),X,3.98,1.37,'oil',.17,32)
    p.screw((129.08,0,0),X,3.78,'plate',rot=.27)
    for s in (-1,1):
        c = V((129.84, s*11.3, .4))
        p.cyl(c,X,2.27,.92,'oil',.18,24)
        p.screw(c+.43*X,X,1.74,'park' if s>0 else 'drawn')
    chip(p,(130.04,6.15,8.9),X,4.9,1.7,-.39,312,'ox','drawn',5)
    for i in range(6):
        c = V((124.,22.1*cos(i*tau/6),22.1*sin(i*tau/6)))
        p.cyl(c,X,1.21,.68,'oil',.14,16)
        p.screw(c+.28*X,X,.92,'drawn')


def _fan():
    _diffuser()
    # A deeper oxide on the vanes keeps the bright window reflection
    # from washing out a blade as it passes behind the left guard clip.
    # Keep the burnished edges, pitting and roughness of the original steel.
    nt = PAINT['temper'].node_tree
    steel = nt.nodes['Principled BSDF']
    colour = steel.inputs['Base Color']
    oxide = nt.nodes.new('ShaderNodeVectorMath')
    oxide.location = steel.location.x-205, steel.location.y+180
    oxide.operation = 'SCALE'
    oxide.inputs['Scale'].default_value = .56
    nt.links.new(colour.links[0].from_socket, oxide.inputs[0])
    nt.links.new(oxide.outputs[0], colour)
    steel.inputs['Metallic'].default_value = .90
    steel.inputs['Specular IOR Level'].default_value = .20

    p = Part('Chest_Exchanger','CHEST',(0,0,-10))
    _housing(p)
    p.finish()
    rotor = Part('Chest_Rotor','CHEST',(0,0,-10))
    for k in range(7):
        _blade(rotor,tau*k/7)
    _boss(rotor)
    _widen(rotor)
    ob = rotor.finish()
    for j in range(4*(B.N+1)+1):
        f = .25*j
        t = B.now(f)
        turns = B._ease_integral(t,B.T(273),B.T(281))
        # A clear gap above the hub on the half-open frame. The outer
        # tips advance less than a third of the blade spacing per frame.
        ob.rotation_euler.x = radians(-13.5 + 15.05*B.FPS*turns)
        ob.keyframe_insert('rotation_euler',index=0,frame=f)
    B.linear(ob)
    ob.cycles.motion_steps = 3


def lamps(prefix):
    """Two point lights carry the panel glow onto the door edges."""
    made = []
    for tag, z, power in (('Upper', .077, .030), ('Lower', -.087, .026)):
        data = bpy.data.lights.new(prefix + '_Furnace_' + tag, 'POINT')
        data.energy = power * heat(B.now(1))
        data.color = glow(B.now(1))
        data.shadow_soft_size = .057
        data.cycles.max_bounces = 1
        ob = bpy.data.objects.new(data.name, data)
        ob.visible_volume_scatter = False
        B.collection(prefix).objects.link(ob)
        B.attach(ob, B.RED, 'CHEST', (.222, 0., z))
        made.append(ob)
    return made
