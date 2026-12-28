"""S4. Local changes to the pottery, food and colour of the supper reveal."""
from math import radians, cos, sin, exp, pi
import bpy
from mathutils import Vector
from region_supper import colour
import base as B


def colours():
    mats = bpy.data.materials
    for name, dye in [('olive_linen','5C6732'),('placket','5B6333'),('join','556234'),
                      ('pear_yellow','868A48'),('underlap','7A7B41')]:
        m = mats.get('GREEN_'+name)
        if not m:
            continue
        for n in m.node_tree.nodes:
            if (n.type == 'MIX_RGB' and n.blend_type == 'MULTIPLY'
                    and not n.inputs[0].is_linked and abs(n.inputs[0].default_value-.52)<1e-5):
                n.inputs[1].default_value = colour(dye)

    for name, a, b in [('red','B02A26','D03A32'), ('yellow','D39A22','F0C63A')]:
        m = mats.get('DOORS_'+name)
        if not m:
            continue
        for n in m.node_tree.nodes:
            if n.label == name.title()+' oil paint':
                n.inputs[1].default_value = colour(a)
                n.inputs[2].default_value = colour(b)
            if (name == 'red' and n.type == 'MIX_RGB' and n.label.startswith('Oil paint and lime')
                    and n.blend_type == 'MULTIPLY' and not n.inputs[2].is_linked
                    and abs(n.inputs[2].default_value[0]-.733)<1e-5):
                n.inputs[2].default_value = (1.,1.,1.,1.)
            if name == 'yellow' and n.type == 'MATH' and n.operation == 'MULTIPLY':
                for v in n.inputs[:2]:
                    if not v.is_linked and abs(v.default_value-1.18)<1e-5:
                        v.default_value = .5

    tile = bpy.data.objects.get('ROOF_cotto')
    if tile:
        tree = tile.active_material.node_tree
        shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        col, rough = [shader.inputs[k] for k in ('Base Color','Roughness')]
        bleach = tree.nodes.new('ShaderNodeMixRGB')
        bleach.label = 'Sun-bleached cotto'
        bleach.blend_type = 'MIX'
        bleach.inputs[0].default_value = .5
        bleach.inputs[2].default_value = colour('CDB8A6')
        tree.links.new(col.links[0].from_socket,bleach.inputs[1])
        tree.links.new(bleach.outputs[0],col)
        for mode, value in [('ADD',.12), ('MINIMUM',.95)]:
            n = tree.nodes.new('ShaderNodeMath')
            n.operation = mode
            tree.links.new(rough.links[0].from_socket,n.inputs[0])
            n.inputs[1].default_value = value
            tree.links.new(n.outputs[0], rough)

    sun = bpy.data.objects.get('LOOK_Sun')
    if sun:
        for f, elevation in [(1,11), (3,15), (34,15), (41,11)]:
            sun.rotation_euler.x = radians(90-elevation)
            sun.keyframe_insert('rotation_euler',index=0,frame=f)


def _glaze(name, dark, mid, light, rough):
    """Satin glaze pooling in vertical runs on a wheel-thrown body."""
    from region_guests_material import Shader
    m = bpy.data.materials.new('S4_'+name)
    m.use_nodes = True
    a = Shader(m)
    p = a.node('TexCoord').outputs['Object']
    sep = a.node('SeparateXYZ')
    a.put(p,sep.inputs[0])
    z = sep.outputs[2]
    dip = a.noise(19, p)
    runs = a.noise(15, a.scale(p,(4.75,4.75,.92)),3)
    thin = a.noise(29, a.scale(p,(7.,7.,.71)),2)
    rings = a.noise(41, a.scale(p,(.43,.43,5.1)),3)
    grit = a.noise(610,p,2)
    color = a.blend(a.map(runs,.19,.535),dark,mid)
    color = a.blend(a.map(a.add(runs,a.times(thin,.29)),.762,.95),color,light)
    color = a.blend(a.map(dip,.45,.71,0,.24),color,dark)
    color = a.blend(1.,color,a.map(rings,.16,.83,.9,1.08),'MULTIPLY')
    color = a.blend(a.map(grit,.234,.159),color,'544336')
    base = a.map(a.add(z,a.lin(dip,.006,-.003)),-.096,-.094)
    clay = a.blend(1.,'7A5238',a.map(grit,.21,.73,.78,1.21),'MULTIPLY')
    # Scuffs through the glaze just under the lip.
    abrasions = a.map(a.add(thin,a.times(grit,.39)),.915,.99)
    base = a.times(base,a.lin(a.times(abrasions,a.map(z,.091,.108)),-1.,1.))
    a.into('Base Color',a.blend(base,clay,color))
    a.into('Roughness',a.add(a.map(dip,.26,.76,rough+.058,rough-.048),a.lin(base,-.26,.26)))
    a.into('Coat Weight',a.times(base,.068))
    a.into('Coat Roughness',rough-.036)
    a.into('Specular IOR Level',.275)
    a.bump(rings,.00058,.28)
    a.bump(runs,.00069,.46)
    a.bump(grit,.00022,.29)
    a.into('Coat Normal',a.get('Normal'))
    return m


def pottery():
    obs = bpy.data.objects
    body = obs.get('GUESTS_Pitcher thrown body')
    if not body:
        return
    ear = obs['GUESTS_Pitcher pulled ear']
    water = obs['GUESTS_Pitcher water']
    # Millimetres. Keep the foot and handle stations. The wall rolls
    # in continuously above the equator, then turns out at the lip.
    profile = [(27,-106),(30,-107),(31,-109),(34,-110),(46,-110),(47,-109),
               (47,-103),(49,-101),(60,-96),(67,-85),(70.9,-67),(73.2,-42),
               (74.8,-21),(75,-6),(73.7,6),(70.6,17),(66.4,27),(60.7,37),
               (54.4,47),(49.2,57),(46,66),(44.8,75),(45,84),(46.6,93),
               (49,99),(52.6,105.6),(53,108),(51,110),(48,110),(46.5,108),
               (42.4,99.6),(39.8,89),(39.1,77),(40.6,65),(44,55),(50,44),
               (56.5,34),(62,24),(66.8,12),(69.5,-6),(67.8,-41),(66,-66),
               (63,-77),(59,-85),(54,-90),(43,-95),(27,-96)]
    # Use the existing mesh where the grip pressure field reads it.
    vertices, faces = [], []
    n = 84
    for i,(r,z) in enumerate(profile):
        for j in range(n):
            a = j*2*pi/n
            tip = exp(-18*(1-cos(a+1.045))) * B.ease(z,74,110)
            rr = r*(1 + (.009*sin(3*a+.41+z*.002) + .005*cos(5*a-1.3))*B.ease(z,-82,-14))
            vertices.append(((rr*cos(a)+6.5*tip)*.001, (rr*sin(a)-11.*tip)*.001,
                             (z+4.7*tip+.74*sin(3*a)*B.ease(z,73,110))*.001))
            if i:
                k = (i-1)*n + j
                l = (i-1)*n + (j+1)%n
                faces.append((k,l,l+n,k+n))
    faces += [tuple(reversed(range(n))),tuple(range(len(vertices)-n,len(vertices)))]
    me = body.data
    me.clear_geometry()
    me.from_pydata(vertices,[],faces)
    me.update()
    me.polygons.foreach_set('use_smooth',[True]*len(faces))
    slate = _glaze('Slate blue','3F5664','5F7F8E','86A3AC',.399)
    for o in (body,ear):
        o.data.materials.clear()
        o.data.materials.append(slate)
    # Keep every animated water ring on the inside wall of the pot.
    levels = [(40,-95.4),(59.2,-85),(66.15,-66),(67.95,-41),(69.65,-6),
              (66.95,12),(62.15,24),(56.65,34),(50.15,44),(44.15,55),
              (40.75,65),(39.25,77),(39.35,82),(35,80.7),(18,80.6)]
    keys = water.data.shape_keys
    for i,(r,z) in enumerate(levels):
        for j in range(64):
            idx = 64*i+j
            v = water.data.vertices[idx]
            a = j*pi/32
            rr = r*(1+(.009*sin(3*a+.41+z*.002)+.005*cos(5*a-1.3))*B.ease(z,-82,-14))
            xyz = Vector((rr*cos(a),rr*sin(a),z))*.001
            v.co = xyz
            for k in keys.key_blocks:
                k.data[idx].co = xyz
                if k != keys.reference_key and i>=12:
                    k.data[idx].co.z += .0028*exp((r-39.35)/10)*xyz[1 if k.name=='Across' else 0]/.03935
    water.data.update()

    # The hidden vase makes way for a smaller jug on the yellow door.
    vase = obs.get('SUPPER_bottle_vase')
    if not vase:
        return
    vase.hide_render = True
    ink = _glaze('Ink','172731','2E3A46','516374',.456)
    for src, name in [(body,'Jug'),(ear,'Handle')]:
        # A second piece from the same wheel, broader low down, with
        # a shorter neck, a rolled rim and a bowed handle.
        shape = src.data.copy()
        shape.materials[0] = ink
        for v in shape.vertices:
            x,y,z = v.co
            if src == body:
                scale = (1. + .127*exp(-((z+.042)/.049)**2)
                         - .058*exp(-((z-.041)/.024)**2)
                         + .038*exp(-((z-.102)/.004)**2))
                v.co = (x*scale,y*scale,z-.009*exp(-((z-.027)/.04)**2))
            else:
                bow = .022*exp(-((z-.021)/.049)**2) * B.ease(-x,.072,.1)
                v.co = (x-bow,y+.415*bow,z-.003)
        shape.update()
        small = bpy.data.objects.new('S4_Table_'+name,shape)
        bpy.context.scene.collection.objects.link(small)
        small.location = (-4.083,-1.827,.890)
        small.rotation_euler.z = radians(-12)
        small.scale = (.865,.865,.09/.11)


def bread():
    """Two irregularly torn heels. Use the original baker's crumb and crust."""
    from random import Random
    from mathutils.noise import noise
    from region_supper import mark, raycaster
    obs = bpy.data.objects
    saucer = obs.get('SUPPER_roll_saucer')
    if not saucer:
        return
    link = bpy.context.scene.collection.objects.link
    centre = Vector((-3.62,-1.932,.8))
    plate = bpy.data.objects.new('S4_Bread plate',saucer.data)
    link(plate)
    plate.location = centre
    plate.rotation_euler.z = 1.37
    plate.scale = (1.11,1.11,1.)
    cast = raycaster(plate)
    local = plate.rotation_euler.to_matrix().transposed()
    def basin(x,y):
        # Height in mm. Let the bread yield to the saucer's sloping sides.
        pt = local @ Vector((x*.001/plate.scale.x, y*.001/plate.scale.y, .04))
        return cast(pt,(0,0,-1))[0].z*1000

    rng = Random(416)
    for i, (x,y,yaw,r,h,d) in enumerate([(-33,19,-23,37,70,54), (33,-17,73,32,45,43)]):
        cs,sn = cos(radians(yaw)),sin(radians(yaw))
        coords, faces = [], []
        attrs = {k:[] for k in ['crumb','flour','score','toasted','cavity']}
        holes = [(rng.uniform(-.76,.76),rng.uniform(-.73,.7),rng.uniform(.038,.156)) for _ in range(35)]
        n = 76
        # Local +X is the newly opened face. Lay open the coarse alveoli
        # and leave a torn ridge of crust around them.
        def perlin(x,y,z,scale):
            return noise((x/scale,y/scale,z/scale),noise_basis='PERLIN_ORIGINAL')
        for j in range(62):
            u = min(1,(j+.25)/28)
            ca = sin(u*pi*.5)
            for k in range(n):
                a = k*2*pi/n
                t = ca if j<28 else (62-j)/34
                b,c = cos(a)*t, sin(a)*t
                v = b*r
                w = h*(.45+.55*c)
                depth = d*(.41-cos(u*pi*.5))
                warp = perlin(v,w,4,15)
                torn = B.ease(j+warp*5,26,31)
                pits = sum(max(0.,1-((b-yy)**2+(c-zz)**2)/(rr*rr))**2*rr
                           for yy,zz,rr in holes) if j>=28 else 0.
                grain = perlin(v,w,depth,2.9)
                rough = warp*5.9+grain*1.35+perlin(v,w,depth,6)*1.7
                depth += B.ease(j,14,28)*(-.17*w+4.+12.*warp+3.4*grain+3.*perlin(v,w,depth,5)-52*pits)
                v += b*rough
                w += c*rough + max(0,c)*(1.4*sin(b*8+i))
                if w < 10:
                    w = max(w,basin(x+cs*depth-sn*v,y+sn*depth+cs*v)-10.)
                coords.append((depth*.001,v*.001,w*.001))
                attrs['crumb'].append(torn)
                attrs['cavity'].append(pits*3.6)
                attrs['flour'].append(.38*max(0,c+.2)*(1-torn))
                attrs['score'].append(0.)
                attrs['toasted'].append(.16+.46*warp+.17*grain+.32*max(0,1-abs(j-27)*.33))
                if j:
                    m = k+n*(j-1)
                    l = (k+1)%n+n*(j-1)
                    faces.append((m,l,l+n,m+n))
        faces += [tuple(reversed(range(n))),tuple(range(len(coords)-n,len(coords)))]
        me = bpy.data.meshes.new('S4_Torn crust')
        me.from_pydata(coords,[],faces)
        me.materials.append(obs['SUPPER_roll'].active_material)
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
        me.update()
        o = bpy.data.objects.new(me.name,me)
        link(o)
        o.location = centre+Vector((x*.001,y*.001,.00996))
        o.rotation_euler.z = radians(yaw)
        for key,val in attrs.items():
            mark(o,key,val)
    # A few loose flakes on the flat panel and some near the rim.
    for i,(x,y) in enumerate([(42,44),(35,48),(58,29),(-10,52),
                              (79,65),(84,71),(88,65),(-94,44),(-98,39)]):
        src = obs['SUPPER_blue_%02d'%i]
        crumb = bpy.data.objects.new('S4_Crust flake',src.data)
        link(crumb)
        z = basin(x,y) if i < 4 else 0.
        crumb.location = centre+Vector((x,y,z))*.001
        crumb.scale = (1.65,)*3
        crumb.rotation_euler.z = rng.random()*pi*2
