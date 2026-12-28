"""RED's two relays and the spring-driven visor carriage in the opening close-up."""
import bmesh
import bpy
import base as B
import craft


def _pieces(bm):
    """Yield each connected part complete, including its bevels and returns."""
    for v in bm.verts:
        if v.tag:
            continue
        active = [v]
        v.tag = True
        part = []
        while active:
            p = active.pop()
            part.append(p)
            for e in p.link_edges:
                u = e.other_vert(p)
                if not u.tag:
                    active.append(u)
                    u.tag = True
        yield part


def _backing():
    from region_red_finish import Finish
    f = Finish('Oil blued carriage bed','332F2D',.48,.78)
    def grain(scale):
        n = f.node('VectorMath')
        n.operation = 'MULTIPLY'
        f.feed(f.uv,n.inputs[0])
        f.feed(scale,n.inputs[1])
        return n.outputs[0]
    def absval(v):
        return f.math('ABSOLUTE',v,0.)

    # The rolled grain runs across the plate. Rub marks run with the
    # slide and reach up to the two screw bosses in their parked position.
    coord = f.node('SeparateXYZ')
    f.feed(f.uv,coord.inputs[0])
    y,z = coord.outputs[1],coord.outputs[2]
    frame = grain((1.,1.,.055))
    tooth = f.noise(2300.,3,.58,frame)
    dry = f.noise(149.,3,.63,frame)
    pits = f.noise(188.,5,.72)
    fine = f.noise(1750.,3)
    oil = f.noise(65.,4,.68)
    roll = f.noise(1330.,3,.63,grain((1.,.183,1.)))
    dist = absval(f.sub(absval(y),.087))
    limit = f.add(.071,f.mul(.009,pits))
    tracks = f.mul(f.ramp(dist,.0075,.002),f.ramp(f.sub(z,limit),.002,-.004))
    rub = f.add(f.mul(.74,tracks),f.mul(.49,f.ramp(dry,.405,.638)))
    scores = f.mul(rub,f.ramp(f.add(tooth,f.mul(.27,f.sub(dry,.51))),.605,.816))

    # A pair of old oblique nicks across the folded lip.
    wobble = f.add(f.mul(.00021,f.sub(fine,.5)),f.mul(.00072,f.sub(pits,.5)))
    distress = f.ramp(f.add(pits,f.mul(.26,roll)),.56,.77)
    def nick(u,v,slope,w):
        a = f.sub(y,u)
        line = f.add(f.sub(f.sub(z,v),f.mul(a,slope)),wobble)
        width = f.add(absval(line),f.mul(.038,absval(a)))
        return f.ramp(width,w,.00008)
    dents = f.add(f.mul(.5,nick(-.072,.087,.80,.000422)),nick(.022,.094,1.09,.000387))
    scores = f.add(scores,f.mul(distress,dents))

    # The black oxide wears through unevenly at the return.
    edge = f.attr('Edge')
    rim = f.add(.093,f.mul(.007,f.ramp(absval(y),.051,.042)))
    bleed = f.ramp(f.sub(rim,z),.0046,.00061)
    scale = f.mul(bleed,f.ramp(f.add(oil,f.mul(.35,pits)),.61,.87))
    grit = f.ramp(f.add(f.add(pits,f.mul(.48,fine)),f.mul(.35,oil)),.89,1.08)
    spot = f.mul(f.mul(1.14,f.add(edge,bleed)),grit)
    glint = f.add(scores,f.mul(.175,edge))
    colour = f.mix(f.ramp(f.add(oil,f.mul(.46,pits)),.43,1.02),'17181B','393A3C')
    colour = f.mix(f.mul(tracks,.42),colour,'24262A')
    colour = f.mix(f.mul(roll,.22),colour,'464442')
    colour = f.mix(f.mul(scale,.76),colour,'4E3024')
    colour = f.mix(spot,colour,'191617')
    f.prop('Base Color',f.mix(f.mul(glint,1.28),colour,'97938A'))
    rough = f.add(.302,f.add(f.mul(fine,.095),f.mul(pits,.195)))
    rough = f.add(rough,f.mul(edge,.084))
    f.prop('Roughness',f.mix(spot,f.mix(glint,rough,.275),.725))
    f.prop('Metallic',f.mix(f.mul(spot,.68),.79,.16))
    relief = f.add(f.mul(roll,.46),f.add(f.mul(tooth,.28),f.add(fine,pits)))
    relief = f.sub(relief,f.add(f.mul(1.3,scores),f.mul(spot,2.8)))
    f.bump(relief,.000105,.49)
    return f.mat


def _bore(bm, part, y):
    """Open the two end faces for a 12.98 mm bore on the original 12.54 mm pin."""
    from math import atan2, sin, cos, tau
    from mathutils.geometry import tessellate_polygon

    caps = {f for v in part for f in v.link_faces if abs(f.normal.z) > .9999}
    mat = next(iter(caps)).material_index
    rims = []
    for sign in (-1,1):
        edge = {v for f in caps if f.normal.z*sign>.999 for v in f.verts}
        rims.append(sorted(edge, key=lambda v:atan2(v.co.y-y,v.co.x-.153)))
    bmesh.ops.delete(bm, geom=list(caps), context='FACES')

    def metal(vertices, smooth=False):
        f = bm.faces.new(vertices)
        f.material_index = mat
        f.smooth = smooth

    rings = []
    for outer in rims:
        rim = [bm.verts.new((.153+.00649*cos(i*tau/32),y-.00649*sin(i*tau/32),outer[0].co.z))
               for i in range(32)]
        vertices = outer + rim
        for tri in tessellate_polygon([[v.co for v in outer], [v.co for v in rim]]):
            metal([vertices[k] for k in (tri if rings else reversed(tri))])
        rings.append(rim)
    lo,hi = rings
    for j in range(32):
        metal((lo[j-1],lo[j],hi[j],hi[j-1]), True)


def _sleeves(bm):
    # The original collars were solid. Bore the sliders and the spring
    # seats before the assembly is put in motion. Keep every outer bevel.
    for part in list(_pieces(bm)):
        x,y,z = zip(*(v.co * 1000 for v in part))
        if min(x)<141 or max(x)>165.1 or min(z)<13.5 or min(map(abs,y))<108:
            continue
        u = .122 if y[0]>0 else -.122
        if min(z)<15.1:
            # Allow a running clearance for the oil scraper and seal.
            for v in part:
                dx,dy = v.co.x-.153,v.co.y-u
                rad = (dx*dx+dy*dy)**.5
                if rad<.0065:
                    size = .0065 + (rad-.00613)*.54 if 13.9<min(z)<14.1 else .0065
                    v.co.x = .153+dx*size/rad
                    v.co.y = u+dy*size/rad
        elif min(z)<26 or 49<min(z)<62.1:
            _bore(bm,part,u)
            if min(z)>61.9:
                # Seat the shim on the casting.
                for v in part:
                    if v.co.z<.063:
                        v.co.z -= .001


def _channel(part, x, y, z):
    """Recess the liner and backing just behind the sliders."""
    if min(x)>144 and max(x)<154 and min(y)<-110 and max(y)>110:
        fac = (108.6-94)/(max(y)-94)
        for v in part:
            if abs(v.co.y)>.094:
                cy = .094 if v.co.y>0 else -.094
                v.co.y = cy + fac*(v.co.y-cy)
    elif min(x)>106 and max(x)<146 and max(z)>90 and min(z)<-27:
        for v in part:
            v.co.x -= .0034*B.ramp(v.co.x,.111,.14)
    elif -17.4<max(z)<-17.3:
        for v in part:
            v.co.z -= .000125
    elif -16.8<max(z)<-16.7:
        u = .122 if y[0]>0 else -.122
        for v in part:
            dx,dy = v.co.x-.153,v.co.y-u
            rad = (dx*dx+dy*dy)**.5
            if rad<.00648:
                v.co.x = .153+dx*.00648/rad
                v.co.y = u+dy*.00648/rad
    elif min(z)>10 and max(z)<14.3 and min(x)>158 and len(part)==35:
        # Flatten the old bead of oil against the shaft.
        for v in part:
            dx,dy = v.co.x-.153,v.co.y+.122
            rad = (dx*dx+dy*dy)**.5
            size = .0063+(rad-.0063)*.3
            v.co.x = .153+dx*size/rad
            v.co.y = -.122+dy*size/rad


def _release(t,turns):
    # Ground, closed ends. The free turns in the middle take up the stroke.
    seat,zone = .58,.55
    d = max(0.,min(t,turns-t)-seat)
    lift = d*d/(2*zone) if d<zone else d-zone*.5
    h = lift/(turns-2*seat-zone)
    return 1.-h if t<turns*.5 else h


def _carriage(plate):
    # Relieve just the corners hidden inside the spring channels.
    house = bpy.data.objects.get('RED_Face_Housing')
    if house:
        for v in house.data.vertices:
            x,y,z = v.co
            if .043<z<.0831 and x>.136 and .094<abs(y)<.148:
                v.co.x -= .73*(x-.136)*B.ramp(abs(y),.094,.111)
        house.data.update()

    # Split along actual component boundaries in the original head space.
    # Both meshes retain the paint, dirt and wear fields and local textures.
    guides = plate.copy()
    guides.data = plate.data.copy()
    guides.name = guides.data.name = 'RED_Face_Brow_Guides'
    plate.users_collection[0].objects.link(guides)
    bm = bmesh.new()
    bm.from_mesh(guides.data)
    moving = set()
    reverse = set()
    coils = []
    rubber = []
    for part in _pieces(bm):
        x,y,z = zip(*(v.co * 1000 for v in part))
        if 63 < min(z) and max(z) < 85 and len(part) > 1000:
            # Every turn has 28 sections with ten vertices to a section.
            # Move each cross-section as a unit so the wire keeps its gauge.
            ordered = sorted(part, key=lambda v:v.index)
            turns = (len(part)//10-1)/28.
            for i,v in enumerate(ordered):
                v.co.z = min(.083795,max(.064105,v.co.z))
                coils.append((v, _release((i//10)/28.,turns)))
        elif min(x) > 146 and max(x) < 154 and min(y) < -110 and max(y) > 110:
            # Only the fixed steel sheet exposed by the descending brow.
            guides.data.materials.append(_backing())
            for v in part:
                for face in v.link_faces:
                    face.material_index = len(guides.data.materials)-1
        elif min(x) > 147.9 and max(y) < 110 and min(y) > -110:
            moving.update(v.index for v in part)
            reverse.update(v.index for v in part if v.co.x < .155)
        elif min(x) > 140 and min(z) > 13 and max(z) < 65:
            moving.update(v.index for v in part)
        elif -17.51 < min(z) < -17.49 and -16.75 < max(z) < -16.73:
            rubber.extend((v, (v.co.z+.0175)/.00076) for v in part)
        if part[0].index not in moving:
            _channel(part,x,y,z)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index in moving], context='VERTS')
    bm.verts.index_update()
    bm.normal_update()
    bm.to_mesh(guides.data)
    guides.shape_key_add(name='Basis')
    spring = guides.shape_key_add(name='Release', from_mix=False)
    for v,w in coils:
        spring.data[v.index].co.z -= .031*w
    stop = guides.shape_key_add(name='Stop compression', from_mix=False)
    for v,w in rubber:
        stop.data[v.index].co.z -= .00062*w
    bm.clear()
    bm.from_mesh(plate.data)
    # The pressed rim curves back to 148 mm at its hidden wings. Mill
    # the reverse face clear of both the stationary bed and lamp wires.
    # Keep every part of the painted front, including the dent, intact.
    for v in bm.verts:
        if v.index in reverse:
            v.co.x = .15308 + .00192 * ((v.co.x-.148)/.007)**3
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in moving], context='VERTS')
    _sleeves(bm)
    bm.normal_update()
    bm.to_mesh(plate.data)
    bm.free()

    # The scraper ring meets its stop at 30.38 mm. Just the last
    # fraction of a millimetre is taken up by the rubber before rebound.
    travel = ((41,0.), (42,5.), (43,18.), (44,28.), (45,31.), (46.3,29.), (48,30.5))
    for frame in sorted({tick/4 for tick in range(164,193)} | {46.3}):
        mm = B.pchip(travel, frame)[0]
        plate.location.z = -.001 * mm
        plate.keyframe_insert('location', index=2, frame=frame)
        spring.value = mm/31.
        stop.value = max(0., mm-30.38)/.62
        for key in (spring,stop):
            key.keyframe_insert('value', frame=frame)
    B.linear(guides.data.shape_keys)
    B.linear(plate)


def _ignition(nt, trim):
    # Both tubes are in one casting. Start at a short hot section on
    # screen left, then strike the rest of the discharge before frame 26.
    # Local coordinates keep the ember behind the moving grille.
    pos = nt.nodes.new('ShaderNodeTexCoord')
    pos.location = (-1170,-1610)
    dist = nt.nodes.new('ShaderNodeVectorMath')
    dist.operation = 'DISTANCE'
    dist.location = (-962,-1610)
    # Strike slightly high on the curved tube. The core sits between
    # grille uprights, with a warm falloff across the first cross wire.
    dist.inputs[1].default_value = (.142,-.0525,-.011)
    nt.links.new(pos.outputs['Object'],dist.inputs[0])
    spot = nt.nodes.new('ShaderNodeMapRange')
    spot.location = (-753,-1610)
    spot.interpolation_type = 'SMOOTHSTEP'
    nt.links.new(dist.outputs['Value'],spot.inputs[0])
    for i,v in enumerate((.002,.0117,1.),1):
        spot.inputs[i].default_value = v
    outside = spot.inputs[4]
    for f,v in ((25.25,0.),(26,1.)):
        outside.default_value = v
        outside.keyframe_insert('default_value',frame=f)
    gate = nt.nodes.new('ShaderNodeMixRGB')
    gate.location = (-550,-1610)
    gate.blend_type = 'MULTIPLY'
    gate.inputs[0].default_value = 1.
    nt.links.new(trim.inputs[1].links[0].from_socket,gate.inputs[1])
    nt.links.new(spot.outputs[0],gate.inputs[2])
    nt.links.new(gate.outputs[0],trim.inputs[1])


def _reflectors():
    """Let the two pressed copper reflectors return the tube into the lower
    corners when the brow masks the direct light. No change to lamp power."""
    from region_red_finish import colour
    obj = bpy.data.objects.get('RED_Face_Grilles')
    if obj is None:
        return
    index = obj.material_slots.find('RED_Burnt copper')
    if index < 0:
        return
    mesh = obj.data
    mat = mesh.materials[index]
    nt = mat.node_tree
    bs = craft.principled(mat)
    tint = bs.inputs['Base Color'].links[0].from_node
    rough = bs.inputs['Roughness'].links[0].from_node
    bump = bs.inputs['Normal'].links[0].from_node
    tint.inputs[1].default_value = colour('DD9154')
    rough.inputs[0].default_value = .025
    bs.inputs['Metallic'].default_value = .89

    # Shallow parabolic grooves in the foil. The slope runs across the
    # tube, with a weaker curve along its length. Keep the original pitting.
    field = mesh.attributes.new('RED_Reflector', 'FLOAT_VECTOR', 'POINT')
    for i in {i for face in mesh.polygons if face.material_index == index for i in face.vertices}:
        _,y,z = mesh.vertices[i].co
        centre = .0545 if y>0 else -.0545
        field.data[i].vector = (1., (centre-y)*.245/.045, (-.014-z)*.58/.021)
    normals = nt.nodes.new('ShaderNodeAttribute')
    normals.attribute_name = field.name
    normals.location = (-2220,-1470)
    transform = nt.nodes.new('ShaderNodeVectorTransform')
    transform.vector_type = 'NORMAL'
    transform.convert_from = 'OBJECT'
    transform.convert_to = 'WORLD'
    transform.location = (-1980,-1470)
    nt.links.new(normals.outputs['Vector'], transform.inputs[0])
    nt.links.new(transform.outputs[0], bump.inputs['Normal'])


def _eyes():
    _reflectors()
    on = ((24.25,0.),(25,.15),(26,.50),(27,.80),(28.5,1.))
    for name, gain in (('Emitter',(.80,1.05,.50)), ('Sodium',(1.20,1.40,.60)), ('Witness',None)):
        m = bpy.data.materials.get('RED_EMIT_'+name)
        if not m:
            continue
        nt = m.node_tree
        power = craft.principled(m).inputs['Emission Strength']
        full = max((k.co.y for fc in craft.curves(nt) if fc.data_path == power.path_from_id('default_value')
                    for k in fc.keyframe_points), default=power.default_value)
        nt.animation_data_clear()
        if gain:
            trim = next((n for n in nt.nodes if n.label=='LOOK_Trim'),None)
            if trim:
                trim.inputs[2].default_value = (*gain,1.)
                _ignition(nt,trim)
        for tick in range(96,117):
            f = tick*.25
            share = B.pchip(on,f)[0]
            if name == 'Witness':
                share *= B.ramp(f,25.25,26)
            power.default_value = full * share
            power.keyframe_insert('default_value',frame=f)
        B.linear(nt)
    for side in ('R','L'):
        blade = bpy.data.objects.get('RED_Face_Shutter.'+side)
        if blade is None:
            continue
        blade.animation_data_clear()
        for tick in range(100,117):
            f = tick*.25
            blade.location.z = B.mix(-.0052,.0053,B.ramp(f,25,29))
            blade.keyframe_insert('location',index=2,frame=f)
        B.linear(blade)


def _lint():
    for name in ('LIFE_Floating lint','MOTION_Cotton fly'):
        m = bpy.data.materials.get(name)
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type in ('MIX_RGB','BSDF_DIFFUSE','BSDF_TRANSLUCENT'):
                    for socket in n.inputs:
                        if socket.type == 'RGBA' and not socket.is_linked:
                            socket.default_value[:3] = [v*.45 for v in socket.default_value[:3]]


def wake():
    plate = bpy.data.objects.get('RED_Face_Brow')
    if plate is not None:
        _carriage(plate)
        _eyes()
    _lint()
