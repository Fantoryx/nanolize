"""The transplant and a scatter of damp, loosely bound soil aggregates."""
from math import cos, sin, radians, tau
from random import Random
import bpy
import numpy as np
from mathutils import Vector
import base as B


def _rest(mesh):
    attr=mesh.attributes.new('GARDEN_rest_m','FLOAT_VECTOR','POINT')
    xyz=np.empty(len(mesh.vertices)*3,dtype='f')
    mesh.vertices.foreach_get('co',xyz)
    attr.data.foreach_set('vector',xyz)


def seedling():
    import region_garden as garden
    old=bpy.data.objects.get('GARDEN_seedling_stem')
    if not old:
        return
    leaves=bpy.data.objects['GARDEN_seedling_leaves']
    # Alternate broad, slightly cupped mature blades and the folded
    # new growth. Azimuth, insertion, pitch, roll, length in mm, scan.
    blades=[
        (158,.196,   9,-31,85,5),
        ( 10,.306,   7, 44,89,7),
        (274,.399,   5,-21,68,2),
        (105,.460,  24, 15,78,3),
        (197,.526,  26,-18,90,4),
        (340,.572,   7, 44,90,6),
        ( 54,.626,   6,-16,85,5),
        (156,.713,  27,-34,90,0),
        (262,.758,  17,-13,70,7),
        (  5,.813,  17, 37,90,2),
        ( 97,.852,  -4, 18,68,1),
        (191,.911,  38,-37,80,8),
        ( 31,.951,  49,-37,72,3)]
    rr=.0075
    seed=garden.SEEDLING_SEED
    h=B.SEEDLING_H
    plant=garden.Mesh()
    leaves_mesh=garden.Foliage()
    r=Random(seed)
    axis=garden.sprout_stem(h,seed,True)
    levels=[-.05,0,1]
    up=garden.UP
    for i,(az,t,pitch,roll,mm,scan) in enumerate(blades):
        levels.extend((t-.012,t,t+.016))
        a=radians(az)
        p=axis(t)
        direction=garden.aim(a)
        radius=rr*(1-.52*t)
        L=mm*.001
        q=p+L*(direction*r.uniform(.237,.366)+up*(.132+t*.153))
        carry=radius*.30
        plant.tube([p,p+(q-p)*.27-up*.001,p+(q-p)*.48-up*.0018,
                    p+(q-p)*.84-up*.00035,q,q+direction*.0008],
                   [carry*v for v in (1.85,1.18,1.1,1,.92,.56)],'sprout',8)
        plant.tube([p+direction*radius*.43,p+direction*radius*.96+up*.003,
                    p+direction*radius*1.59+up*.009],[radius*.36,radius*.38,.00014],'young',7)
        value=(.466+.69*t**1.25)*r.uniform(.89,1.06)
        width=L*r.uniform(.927,1.04)
        leaves_mesh.add(q,a,radians(pitch),radians(roll),L,width,scan,r,detail=2,
                        dust=i==0,bite=i in (1,4),colour=value,
                        hue=.537-.046*t+r.uniform(-.008,.009),hang=r.uniform(.28,.62))
    levels.sort()
    start=len(plant.v)
    plant.tube([axis(t) for t in levels],
               [rr*(1-max(t,0)**1.58*.74)*(1+.127*any(t==q[1] for q in blades)) for t in levels],
               'sprout',16)
    detail=len(plant.f)
    garden.sprout_detail(plant,axis,levels,start,rr,seed)
    # No dust sticks to the spot she has rubbed clean with her fingertip.
    # Remove whole grains there, leaving the fluting and bud scales alone.
    rubbed=set()
    for i in range(detail,len(plant.f)):
        if plant.m[plant.i[i]]=='dust':
            p=plant.v[plant.f[i][0]]
            if p.x<-.0035 and .010<p.z<.024:
                rubbed.update(plant.f[i])
    if rubbed:
        for face in plant.f[detail:]:
            if not rubbed.isdisjoint(face):
                rubbed.update(face)
        visible=[i for i,face in enumerate(plant.f) if rubbed.isdisjoint(face)]
        remap={i:j for j,i in enumerate(i for i in range(len(plant.v)) if i not in rubbed)}
        plant.v=[plant.v[i] for i in remap]
        plant.i=[plant.i[i] for i in visible]
        plant.f=[tuple(remap[v] for v in plant.f[i]) for i in visible]
    stem=plant.emit('new_stem')
    leaf=leaves_mesh.emit('new_blades',parent=stem)
    garden.attr(leaf,'new_growth',np.ones(len(leaves_mesh.v)))
    # Generate the complete set of flexes, including the rebound of
    # each new blade. Transfer it to the two original rigged objects.
    garden.young_motion(stem,leaf,leaves_mesh,h,seed)
    for src,dst in ((leaf,leaves),(stem,old)):
        # Tilt from just above the grip and carry the laminae with it.
        # Keep the collar seated on the original contact.
        me=src.data
        for data in [me.vertices]+[k.data for k in me.shape_keys.key_blocks]:
            points=np.empty((len(data),3),'f')
            data.foreach_get('co',points.ravel())
            x,y,z=points.T
            w=np.clip((z-.020)/.053,0.,1.)
            angle=radians(7.75)*w*w*(3.-2.*w)
            px=x*np.cos(angle)+(z-.032)*np.sin(angle)
            z[:]=.032+(z-.032)*np.cos(angle)-x*np.sin(angle)
            x[:]=px
            data.foreach_set('co',points.ravel())
        _rest(me)
        me.update()
        dst.data=me
        me.name=dst.name+' planted'
        me.shape_keys.name=dst.name+' bends'
        bpy.data.objects.remove(src,do_unlink=True)
        # Flex around the pad of the index finger as it opens, then
        # spring back. At the plug itself the displacement is zero.
        coords=np.asarray([v.co[:] for v in me.vertices])
        delta=np.zeros_like(coords)
        delta[:,0]=-.0073*np.clip((coords[:,2]-.004)/.028,0.,1.)
        slide=((30,0.),(31,-.08),(31.55,-.16),(31.95,-.06),(32.23,0.),
               (32.65,.3),(33.,.69),(33.35,1.),(33.6,1.),(34,.6),
               (34.8,.04),(35.5,-.10),(37,0.))
        garden.flex(dst,'Slip through fingers',delta,[(B.gf(f),v) for f,v in slide])
        B.linear(me.shape_keys)
    # Lower the brightness of the thin tissue too. The veins read through
    # the lamina in the same way as on the plants to either side of it.
    mat=leaves.data.materials[0].copy()
    mat.name='S2_Green blades'
    leaves.data.materials[0]=mat
    tree=mat.node_tree
    color=garden.bs(mat).inputs['Base Color']
    n=tree.nodes.new('ShaderNodeVectorMath')
    n.operation='MULTIPLY'
    n.inputs[1].default_value=(.72,.78,.61)
    tree.links.new(color.links[0].from_socket,n.inputs[0])
    tree.links.new(n.outputs[0],color)
    tree.links.new(n.outputs[0],tree.nodes['ASSET_atlas_through'].inputs[0])
    # A fine wax bloom on the newer leaves takes a reflection of the
    # cloud deck. The older leaves are duller on the turned-away sides.
    wax=garden.bs(mat).inputs['Coat Roughness']
    wax.default_value=.205


def aggregates(m,height):
    # Loose clods on undisturbed ground. A mix of singles and broken
    # groups at the edges of the raked patch. Each is its own shell.
    rng=Random(65527)
    seeds=[]
    clumps=[]
    for _ in range(5500):
        if len(seeds)>=332:
            break
        if clumps and rng.random()<.54:
            x,y=rng.choice(clumps)
            x,y=rng.gauss(x,.034),rng.gauss(y,.030)
        else:
            x,y=rng.uniform(-2.71,-1.01),rng.uniform(-3.87,-3.34)
            clumps.append((x,y))
        if not (-2.94<x<-.96 and -3.91<y<-3.28):
            continue
        if y< -3.516 and -2.335<x< -1.425:
            continue
        if ((x+2.60)/.09)**2+((y+3.56)/.08)**2<1.:
            continue
        r=.006+.0062*rng.random()**1.16
        if any((x-a)**2+(y-b)**2<(.93*(r+c))**2 for a,b,c in seeds):
            continue
        seeds.append((x,y,r))
        _lump(m,rng,x,y,r,height)


def _lump(m,rng,x,y,r,height):
    twist=rng.uniform(0,tau)
    u=Vector((cos(twist),sin(twist),0))
    v=Vector((-u.y,u.x,0))*rng.uniform(.69,1.02)
    w=Vector((0.,0.,rng.uniform(.64,.95)))
    p=Vector((x,y,height(x,y)))
    material=rng.choice(('humus','humus','loam','rock','humus_wet','rock','dust'))
    # Steep irregular cheeks catch the open sky, fine grains sit in
    # the fissures. Half of the shell is embedded in the scan.
    n=rng.randrange(7,11)
    start=len(m.v)
    rough=[rng.uniform(.79,1.08) for i in range(n)]
    for j,(dz,width) in enumerate(((-.88,.43),(-.40,.89),(.10,1.),(.63,.82),(.92,.41))):
        for i in range(n):
            a=tau*(i+rng.uniform(-.14,.14)+.09*j)/n
            reach=width*rough[i]*rng.uniform(.86,1.10)
            m.v.append(p+r*(reach*(u*cos(a)+v*sin(a))+w*(dz+rng.uniform(-.109,.107))))
        if j:
            m.join(len(m.v)-2*n,n,material)
    m.face(tuple(reversed(range(start,start+n))),material)
    m.face(tuple(range(start+4*n,start+5*n)),material)


def near_fingers(bed,points,nx,ny,height):
    """Smaller lumps just under the pads. Carry the centre in the soil
    triangle and let the rake turn each piece over as a solid."""
    import region_garden as garden
    import craft
    rng=Random(63074)
    m=garden.Mesh()
    anchors=[]
    turns=[]
    # Centres in millimetres from the seedling. Leave channels under
    # the thumb and fingertips where the finer soil is kneaded flat.
    rim=(
        (57,99), (81,92), (93,56), (109,-68), (117,54), (119,83),
        (126,-89), (129,-2), (133,-39), (139,31), (145,55), (153,-30),
        (160,-91), (162,-133), (163,77), (166,13), (167,44), (171,-49),
        (173,-13), (189,84), (193,58), (196,-41), (205,-135), (206,6),
        (211,-12), (210,64), (216,32), (225,-117), (229,60), (239,-133),
        (240,-46), (241,-153), (248,14), (251,-11), (250,-189), (263,-25),
        (264,-114), (267,6), (274,-184), (276,-53), (289,68), (287,40),
        (299,-59), (300,-21), (310,11), (313,-36), (327,-4), (343,-53),
        (351,-104), (351,-27), (376,-186), (380,-136), (383,-155), (393,-72),
        (396,-41), (421,-162), (423,-80), (434,-176), (434,-95), (453,-171),
        (453,-92), (517,-156), (521,-192), (539,-140),
    )
    for dx,dy in rim:
        x,y=garden.PX+dx*.001,garden.PY+dy*.001
        r=rng.uniform(.0050,.0092)
        start=len(m.v)
        _lump(m,rng,x,y,r,height)
        count=len(m.v)-start
        anchors.extend([(x,y,height(x,y))]*count)
        turns.extend([rng.uniform(.32,1.08)]*count)
    # Reuse the garden's rolling and palm compression. Read the actual
    # deformations including three additional strokes on this bed.
    t=garden.Terrain.__new__(garden.Terrain)
    t.dig=True
    t.bed='S1'
    t.u=np.linspace(points[0,0],points[nx-1,0],nx)
    t.v=np.linspace(points[0,1],points[ny*nx-1,1],ny)
    keys=bed.data.shape_keys
    times={fc.data_path:[(B.gf(k.co.x),k.co.y) for k in fc.keyframe_points]
           for fc in craft.curves(keys)}
    def layers():
        for key in list(keys.key_blocks)[1:]:
            frame=times.get(key.path_from_id('value'))
            if frame:
                pos=np.empty_like(points)
                key.data.foreach_get('co',pos.ravel())
                yield key.name,pos-points,frame
    t.motion=layers()
    carrier=garden.shape_earth(m,t,anchors,turns,'press')
    carrier.name='S2_Loose earth'
    _rest(carrier.data)
    return carrier


def mulch(crumbs,moving,tone):
    # Use local slots so the soil of the plug keeps its pale grit.
    # Include the faces of the broken terracotta as well as their edges.
    from shot_s2_wardrobe import multiply
    materials=bpy.data.materials
    humus=materials['GARDEN_humus'].copy()
    humus.name='S2_Broken compost'
    multiply(humus,(.85,1.08,1.12))
    # Slightly damp broken surfaces amongst the drier, matt grit.
    wet=materials['GARDEN_humus_wet'].copy()
    wet.name='S2_Moist fragments'
    tree=wet.node_tree
    bsdf=next(node for node in tree.nodes if node.type=='BSDF_PRINCIPLED')
    rough=bsdf.inputs['Roughness']
    if rough.is_linked:
        gain=tree.nodes.new('ShaderNodeMath')
        gain.operation='MULTIPLY'
        gain.inputs[1].default_value=.80
        tree.links.new(rough.links[0].from_socket,gain.inputs[0])
        tree.links.new(gain.outputs[0],rough)
    dark=materials['GARDEN_humus'].copy()
    dark.name='S2_Damp clods'
    multiply(dark,(.70,.93,1.05))
    loam=materials['GARDEN_loam'].copy()
    loam.name='S2_Clods'
    multiply(loam,(.70,.87,.94))
    for mat in (humus,wet,dark,loam):
        multiply(mat,tone)
    for ob in [crumbs,moving]+[o for o in bpy.data.objects if o.name.startswith('GARDEN_S1_') and o.type=='MESH']:
        for slot in ob.material_slots:
            name=slot.material.name.removeprefix('GARDEN_')
            if name in ('brick','lime','pumice','shale','terracotta_chip','perlite','dust','fracture','cork'):
                slot.material=humus
            elif name in ('stone','rock','humus'):
                slot.material=dark
            elif name=='loam':
                slot.material=loam
            elif name in ('charcoal','humus_wet'):
                slot.material=wet
