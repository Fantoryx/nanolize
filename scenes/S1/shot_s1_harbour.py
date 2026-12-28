"""Spring. The uphill streets behind the laundry, in the morning sea air."""
from math import sin, cos, radians, hypot, atan2, degrees
from random import Random
import bpy
import numpy as np
from mathutils import Vector
import base as B
from region_town import Part, age_plaster, opening, downpipe, aerial, drips, balustrade, pantiles
from shot_s1_morning import return_light


# Street, bearing, roof centre, span along street, depth, rotation and pitch.
# The bends in the nearest street alternate along lines of sight to clear
# eaves, notches in the older rooftops, and the view of the church drum.
STREETS = (
    ('A', 81, 54.91, 10.14, 7.68, 10,6.5,285,1.01),
    ('A', 88, 66.60,  3.64, 8.86, 11,6.5,284,0),
    ('A', 95, 58.40, -4.00, 7.51, 10,6.5,271,.88),
    ('A',102, 66.13,-13.13, 8.67, 12,6.5,264,0),
    ('A',109, 56.35,-18.63, 5.26, 10,6.5,263,1.33),
    ('A',115, 62.14,-28.33, 3.47,  9,6.5,257,0),
    ('A',120, 52.36,-29.80, 2.37,  9,6.5,230,.80),
    ('A',127, 40.20,-30.10, 1.44,7.5,5.5,223,0),
    ('A',133, 43.24,-40.40, 1.41, 10,6.5,239,.92),
    ('A',139, 32.80,-38.00,-.79,  9,6.5,227,0),
    ('B', 79,114.5,23.8,16.6,14,8,301,0),
    ('B', 85,106.2,10.7,15.9,13,8,287,1.20),
    ('B', 91,120.6, -.9,16.8,14,8,259,0),
    ('B', 98,109.6,-14.3,15.8,13,8,244,1.12),
    ('B',104,119.0,-28.8,16.9,14,8,262,0),
    ('B',111,105.1,-39.6,11.4,13,8,245,1.30),
    ('C', 82,176.9,26.3,28.1,18,10,268,0),
    ('C', 88,188.5, 7.9,29.3,19,10,254,1.12),
    ('C', 94,176.2,-11.2,28.2,18,10,278,0),
    ('C',101,181.2,-34.3,27.8,18,10,279,1.31),
    ('C',107,170.8,-51.4,24.8,18,10,273,0),
    ('C',113,173.5,-73.,19.61,19,10,229,0),
)


def colour(h):
    return (*B._rgb(h),1.)


def palette():
    # The windows disappear into the same atmosphere as the plaster.
    shades = {
        'A':('E3BFAE','DBD3C4','EBDFCA','B09283','986F62','838682','E8DED2','CCBFB1'),
        'B':('DDD3CB','DDD7D1','DBCEC4','C5B1A6','C0ABA1','B0AFAC','DEDAD4','C6B5AF'),
        'C':('E2DBD5','E2DEDB','E5DBD3','D9CCC4','D6CAC2','D3CDC7','E7DFDA','D5CECB')}
    mats = {}
    for level,hues in shades.items():
        for key,h in zip(('rose','ash','cream','tile','fired','glass','cap','stone'),hues):
            m = bpy.data.materials.new('S1_'+level+'_'+key)
            m.use_nodes = True
            p = m.node_tree.nodes.get('Principled BSDF')
            p.inputs['Base Color'].default_value = m.diffuse_color = colour(h)
            p.inputs['Roughness'].default_value = .85
            p.inputs['Specular IOR Level'].default_value = .18
            if level=='A' and key in ('rose','ash','cream','cap'):
                age_plaster(m,key)
            mats[level,key] = m
    # Haze is strongest inside the dark recesses of these openings.
    for key,h in dict(shutter='76837B',slat='929691',iron='666366',soot='64686B',
                      night='64666A',fadedgreen='8D9994',flashing='797775',wire='625C5C',
                      rust='886D5D',mortar='92887D',coping='DCD6CD',buff='B9AD9F',
                      pitch='936E63',old='A88070',calce='C59F8E',terracotta='BB8673',
                      pot='AE7F6E',pantile='A1786E',new='C4937C').items():
        m = mats['A','glass'].copy()
        m.name = 'S1_Shade_'+key
        colour_in = m.node_tree.nodes.get('Principled BSDF').inputs['Base Color']
        colour_in.default_value = m.diffuse_color = colour(h)
        mats['A',key] = m
    return mats


def place(scene,part,title,level,mats):
    # Only use TOWN's mesh primitives. The sunny plaster belongs to S1.
    mesh = bpy.data.meshes.new('S1_'+title)
    mesh.from_pydata(part.v,[],part.f)
    for k in part.slots:
        mesh.materials.append(mats[level,k])
    mesh.polygons.foreach_set('material_index',part.mid)
    mesh.polygons.foreach_set('use_smooth',part.smooth)
    if part.rain:
        wet = mesh.attributes.new('TOWN_runoff','FLOAT','POINT')
        for i,v in part.rain:
            wet.data[i].value = v
    mesh.update()
    ob = bpy.data.objects.new(mesh.name,mesh)
    scene.collection.objects.link(ob)
    ob.matrix_world = part.origin
    return ob


def roofs(q,row,num,w,d,h,paint,rng):
    # Same courses of lapped coppi as on the next roof. At the second
    # street the courses merge into one faintly coloured plane.
    if num==109:
        # Here the lane turns, bringing a low gable end and the pale
        # returns of its coping into view above the laundry.
        for sign in (-1,1):
            y = sign*d*.5
            q.panel([(sign*w*.5,y,0),(-sign*w*.5,y,0),(0,y,h)],paint)
            pantiles(q,w*.5,d,h,sign,4)
            q.rod((0,-d*.5-.16,h+.02),(sign*w*.5,-d*.5-.16,.01),.106,'stone',8)
        q.rod((0,-d*.5-.17,h+.14),(0,d*.5+.17,h+.14),.13,'tile',8)
        q.box((0,-d*.5,-.043),(w+.29,.26,.14),'cap')
    elif h:
        for sign in (-1,1):
            end = sign*w*.5
            q.panel([(end,-sign*d*.5,0),(end,sign*d*.5,0),(end,0,h)],paint)
            if row=='A':
                first = len(q.v)
                pantiles(q,d*.5,w,h,sign,{81:16,95:11,109:4,120:19,133:8}[num])
                q.v[first:] = [(-y,x,z) for x,y,z in q.v[first:]]
            else:
                a = degrees(atan2(h,d*.5))
                length = hypot(d*.5,h)
                q.box((0,sign*.25*d,.5*h+.065),(w+.30,length+.28,.146),
                      'fired' if num==85 else 'tile',(-sign*a,0,0))
        q.rod((-.5*w-.14,0,h+.144),(.5*w+.14,0,h+.144),.104,'tile',8)
        q.box((0,-.5*d,-.13),(w+.16,.21,.21),'stone')
    else:
        parapet = rng.uniform(.28,.68)
        for sign in (-1,1):
            y = sign*(d*.5-.10)
            x = sign*(w*.5-.10)
            q.box((0,y,parapet/2),(w,.20,parapet),paint)
            q.box((x,0,parapet/2),(.20,d-.40,parapet),paint)
            q.box((0,y,parapet+.045),(w+.09,.29,.09),'cap')
            q.box((x,0,parapet+.045),(.29,d-.49,.09),'cap')
        q.box((0,0,-.18),(w+.131,d+.13,.115),'stone')
        # Roof access on a few terraces subdivides the long ridge.
        if num in (88,79,104,82,94,107,113):
            x = w*(.27 if num in (79,115) else -.214)
            width = rng.uniform(2.21,3.56)
            rise = rng.uniform(1.68,2.65)
            if num==94:
                x,width,rise=-4.16,4.94,2.43
            if num==107:
                x,width,rise=-3.89,4.61,2.39
            q.box((x,.42,rise*.5),(width,2.58,rise),paint)
            q.box((x,.42,rise+.104),(width+.20,2.83,.208),'cap')
            q.box((x+.19,-.894,1.),(.94,.068,1.84),'glass')
    if num in (81,95,109,127,85,98,101):
        x = w*rng.choice((-.31,.28))
        y = d*rng.uniform(-.09,.19)
        top = h+rng.uniform(.8,1.5)
        q.box((x,y,top*.5),(.51,.57,top),'stone')
        q.box((x,y,top),(.67,.67,.145),'cap')
        q.lathe((x,y,top),[(.19,.042),(.135,.33),(.161,.42)],'fired',7)
    if row=='A' and num in (88,115,139):
        aerial(q,{88:9,115:2,139:22}[num],w,d)
    if num in (102,115,127,139):
        balustrade(q,-.061*w,-d*.5+.18,parapet+.09,w*.72,.49)


def street(scene,mats,entry):
    level,num,x,y,z,w,d,angle,h = entry
    rng = Random(1273+num)
    q = Part('',(x,y,z),angle)
    wall = 'rose' if num in (81,109,120,91,101) else rng.choice(('ash','cream'))
    foot = z+16.
    q.box((0,0,-.5*foot),(w,d,foot),wall)
    roofs(q,level,num,w,d,h,wall,rng)
    # Darker apertures, shutters and stone surrounds only on the low street.
    count = 2 if num==109 else round(w/3.1)
    if level=='A':
        if not h:
            downpipe(q,w*.44,-.5*d,-.07,7.2,r=.069)
        for u in (w*.44,-w*.26,-w*.41):
            drips(q,u,-.5*d,-.3,.25,rng.uniform(.72,1.66),wall,rng)
    # The farthest squares of colour are very low in contrast. Interrupt
    # the window rhythm below them with paired and missing openings.
    for floor in range(2 if level=='A' else 3):
        for j in range(count):
            if rng.random()<.16 and num!=109:
                continue
            left = (j-(count-1)*.5)*w/count
            high = -1.54-3.21*floor
            if level=='A':
                idx = 7+(j+3*num+floor*2)%14
                if num==109 and floor==0:
                    # Two apartments below the lime string course. One
                    # set of shutters thrown wide, the other almost closed.
                    opening(q,left,-d*.5,-1.49,(9,21)[j],w=1.1,h=1.49)
                else:
                    opening(q,left,-d*.5,high,idx)
            else:
                width = 1.32 if num%3 else 1.06
                q.box((left,-d*.5-.061,high),(width,.124,1.53),'glass')
                if level=='B':
                    q.box((left,-d*.5-.11,high-.79),(width+.42,.29,.15),'cap')
    return place(scene,q,'Lane_%s%03d'%(level,num),level,mats)


def east_ridge(hill):
    # Continue the inhabited slope into the distant headland behind the
    # drum. Taper into the existing profile before reaching the bay.
    from region_town import TERRAIN_STEPS, slope_normals, SLOPE_ROWS
    mesh = hill.data
    n = TERRAIN_STEPS[0]+1
    xyz = np.empty((len(mesh.vertices),3),'f')
    mesh.vertices.foreach_get('co',xyz.ravel())
    x,y,z = xyz.T
    a = np.degrees(np.arctan2(x,y))
    up = np.array([B.ease(t,92.,111.)*(1.-B.ease(t,120.,136.)) for t in a])
    z += np.maximum(z,0.)*up*(.753+.189*np.exp(-((a-114.)/5.6)**2))
    # Reduce the sharp faces across the skyline where we see the inland
    # rise through a kilometre of air. Include both sides of the crest.
    heights = z.reshape(-1,n)
    pad = np.pad(heights,((0,0),(7,7)),mode='edge')
    mean = sum((8-abs(k))*pad[:,k+7:k+7+n] for k in range(-7,8))/64.
    heights += .675*(mean-heights)
    mesh.vertices.foreach_set('co',xyz.ravel())
    mesh.update()
    slope_normals(mesh,n,SLOPE_ROWS[0]+1)


def slope(scene,mats):
    # One stepped hillside carries all three rows. It runs out beneath
    # the church before reaching the low headland. Backs of the houses
    # continue down past the retaining courses to sea level.
    courses = ((31,-11),(48,-2.8),(66,1.1),(88,4.1),(102,8.0),
               (118,10.3),(137,13.4),(163,18.7),(187,21.5),(205,18.3),(216,-19))
    previous = None
    for i,(r,height) in enumerate(courses):
        ring = []
        for a in range(69,144):
            strength = 1.-B.ease(a,105,121)
            slope = min(height,-1.87)
            up = slope + strength*(height-slope)
            up -= 15.*(B.ease(a,134,143)+1.-B.ease(a,69,73))
            up += .44*sin(a*2.9+i)+.37*sin(a*.87-i)
            ring.append((r*sin(radians(a))-1.44,r*cos(radians(a))+1.278,up))
        if previous:
            level = 'A' if r<100 else 'B' if r<154 else 'C'
            q = Part('')
            q.grid([previous,ring],'ash',smooth=True)
            place(scene,q,'Rise_%s%02d'%(level,i),level,mats)
        previous = ring


def wash(obj,swatches):
    # Each surface keeps the damp, brushed render and fine normal variation.
    # Bias diffuse colour toward chalk with a little of the old value field.
    for slot in obj.material_slots:
        key = slot.material.name.removeprefix('TOWN_')
        if key not in swatches:
            continue
        m = slot.material.copy()
        m.name = 'S1_'+obj.name[5:]+'_'+key
        slot.link = 'OBJECT'
        slot.material = m
        t = m.node_tree
        bs = next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
        base = bs.inputs['Base Color']
        pigment = m.diffuse_color = colour(swatches[key])
        if base.is_linked:
            c = t.nodes.new('ShaderNodeMixRGB')
            c.location = bs.location + Vector((-244,194))
            c.label = 'Pale lime'
            c.inputs[0].default_value = .91
            t.links.new(base.links[0].from_socket,c.inputs[1])
            c.inputs[2].default_value = pigment
            t.links.new(c.outputs[0],base)
        else:
            base.default_value = pigment


def distant_sun(scene):
    # The 43% solar disc overhead on the terrace would be too close to
    # the nearest rooftops. Use its angular bearing at a kilometre there.
    east = scene.objects['S1_East']
    roofs = bpy.data.collections.new('S1_Uphill')
    lower = bpy.data.collections.new('S1_Below')
    for o in scene.objects:
        if o.type in {'MESH','CURVE','CURVES'}:
            coll = roofs if o.name.startswith(('S1_Lane_','S1_Rise_')) else lower
            coll.objects.link(o)
    east.light_linking.receiver_collection = lower
    copy = east.copy()
    copy.data = east.data.copy()
    copy.name = copy.data.name = 'S1_East_above_town'
    scene.collection.objects.link(copy)
    copy.location = east.location*10
    copy.data.energy *= 100.
    copy.light_linking.receiver_collection = roofs
    copy.data.cycles.max_bounces = 0


def build(scene,softbox):
    if not scene.objects.get('TOWN_dome'):
        return
    for name in ('TOWN_dome','TOWN_dome_basilica'):
        wash(scene.objects[name],dict(ochre='E4E1DC',buff='DFDEDA',butter='E4E1DC',
                                     cream='E5E4E1',sand='E4E1DC',stone='E8E7E5',
                                     limewash='ECEBE7',shell='8097A2',rib='E6E9EA',
                                     night='889396',flashing='7A8084'))
    east_ridge(scene.objects['TOWN_east_hills'])
    wash(scene.objects['TOWN_east_hills'],dict(east='C8CDD1'))
    # These three lots are now occupied by the first uphill street.
    for n in (7,8,9):
        scene.objects['TOWN_steps_%02d'%n].hide_render = True
    mats = palette()
    for entry in STREETS:
        street(scene,mats,entry)
    slope(scene,mats)
    distant_sun(scene)
    for row,aim,source,level,tint in (
            ('A',(59,-14,6),(-54,17,36),1.934,(1.,.956,.92)),
            ('B',(114,-14,16),(-76,29,59),1.727,(1.,.951,.921)),
            ('C',(179,-19,28),(89,66,52),1.495,(1.,.914,.821))):
        return_light(softbox,'Light_'+row,source,aim,level,tint,
                     ('S1_Lane_'+row,'S1_Rise_'+row))
    # Bring the farthest row's side walls into the same light as the
    # street fronts, so the distant roofs read mainly as silhouettes.
    return_light(softbox,'West_arc',(88,-108,45),(179,-19,28),
                 1.378,(1.,.92,.864),('S1_Lane_C','S1_Rise_C'))
    return_light(softbox,'Drum',(90.,-65.,22.),(130.,-75.,14.),
                 .62,(.82,.94,1.),('TOWN_dome',))
    return_light(softbox,'Headland',(-720,224,581),(1120,-545,31),
                 2.41,(1.,.948,.911),('TOWN_east_hills',))
