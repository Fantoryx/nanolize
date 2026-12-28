"""Western terraces. Bearings are site identifiers shared with S4 and S8."""
import math
import random
import bpy
import base as B
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from shot_s3_summer import rgba

# Row and bearing, roofline xyz, yaw, width, existing house mesh, stucco, scale.
# The eight shared neighbours have a specified uniform scale and keep their
# own window arrangement. Other proportions come from the facade width.
_HOUSES = (
    ('A224', -45.9,-50.0, 3.0,131,10,14,'E8CDBB',.98),
    ('A231', -62.4,-52.7, 3.5,117,11,21,'E2D2C4',1.03),
    ('A247', -77.9,-34.7, 4.0,135,12,25,'DDB9A6',1.19),
    ('A255', -76.0,-21.8, 3.3, 85,10, 6,'E6D8BE',.88),
    ('A263', -88.0,-12.1, 4.6, 77,11,11,'E8CDBB',None),
    ('A271', -82.7,   .4, 3.5,104,10, 9,'E2D2C4',None),
    ('A279', -85.6, 12.7, 4.4, 61,12,19,'DDB9A6',None),
    ('A287', -77.1, 22.9, 3.3, 68,11, 8,'E6D8BE',None),
    ('A296', -76.0, 36.6, 4.2, 79,12,13,'E8CDBB',None),
    ('A305', -64.2, 44.8, 3.3, 35,11, 4,'E2D2C4',None),
    ('A314', -62.0, 60.0, 4.4, 61,12,10,'CDB59B',None),
    ('B243',-116.3,-61.0, 7.1,105,15,13,'D9CFC0',1.01),
    ('B251',-110.3,-39.5, 7.6, 89,13,10,'E8CDBB',1.05),
    ('B265',-102.3,-10.2, 8.5, 75,8.5, 2,'DDB9A6',None),
    ('B272',-128.6,  3.4, 7.7, 96,15, 8,'E2D2C4',None),
    ('B279',-119.2, 18.0, 8.0, 89,14,20,'E8CDBB',None),
    ('B286',-127.5, 35.8, 7.7, 54,15,16,'D9CFC0',None),
    ('B294',-112.0, 49.3, 7.9, 54,14,14,'E6D8BE',None),
    ('B302',-108.9, 67.8, 7.5, 38,15, 0,'DDB9A6',None),
    ('B310', -92.2, 77.3, 7.8, 65,14, 6,'E2D2C4',None),
    ('B319', -85.3, 98.5, 7.6, 49,15,21,'E8CDBB',None),
    ('C246',-172.3,-78.4,12.9, 94,18,13,'E2D2C4',1.22),
    ('C254',-195.8,-57.6,15.2,121,20,10,'CDB59B',1.61),
    ('C270',-193.7, -1.1,14.2, 70,19, 4,'E6D8BE',None),
    ('C278',-201.7, 27.4,15.9, 70,20, 9,'D9CFC0',None),
    ('C287',-180.4, 54.5,13.6, 95,18,21,'E8CDBB',None),
    ('C297',-176.9, 89.7,14.9, 85,19, 2,'E2D2C4',None),
    ('C307',-150.4,113.2,13.2, 68,18,25,'D9CFC0',None),
    ('C316',-137.6,142.8,14.5, 24,19,20,'E6D8BE',None)
)


def _plaster(code):
    name='S3_Lime '+code
    mat=bpy.data.materials.get(name)
    if mat:return mat
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    bs=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=rgba(code)
    bs.inputs['Roughness'].default_value=.88
    mat.diffuse_color=rgba(code)
    return mat


def _weathered(code):
    # The same lime and fired clay pigments after a few winters.
    # Keep some of the original colour. Heavy run-off would turn into
    # high contrast verticals behind the men.
    name='S3_Washed '+code
    m=bpy.data.materials.get(name)
    if m:return m
    import region_town as town
    m=_plaster(code).copy()
    m.name=name
    tile=code=='B57A5E'
    if tile:town.kiln(m,'new')
    else:town.age_plaster(m,'cream')
    nt=m.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    base=bs.inputs['Base Color']
    part=nt.nodes.new('ShaderNodeMixRGB')
    part.location=bs.location+V((-220,360))
    part.inputs[0].default_value=.79 if tile else .54
    part.inputs[1].default_value=m.diffuse_color
    nt.links.new(base.links[0].from_socket,part.inputs[2])
    nt.links.new(part.outputs[0],base)
    return m


def _walls(ob,code,tiles=False,shared=False):
    # Override slots on the instance only so the eastern houses keep
    # their original plaster and tile, as do the moving green tanks.
    colour=_plaster if shared else _weathered
    for i,slot in enumerate(ob.material_slots):
        name=slot.material.name.removeprefix('TOWN_')
        if i==0 or name in {'cream','chalk','rose','sage','butter','buff','sand','fade'}:
            mat=colour(code)
        elif tiles and name in {'pot','old','new','terracotta','calce','pantile','pitch'}:
            mat=colour('B57A5E')
        else: continue
        slot.link='OBJECT'
        slot.material=mat


class Blockwork:
    def __init__(self):
        self.v=[]
        self.faces=[]
        self.materials=[]
        self.slots={}
    def box(self,xyz,dim,material):
        ix=len(self.v)
        centre=V(xyz)
        h=V(dim)*.5
        for z in (-h.z,h.z):
            for x,y in ((-h.x,-h.y),(h.x,-h.y),(h.x,h.y),(-h.x,h.y)):
                self.v.append(centre+V((x,y,z)))
        for ids in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            self.faces.append(tuple(i+ix for i in ids))
            self.materials.append(self.slots.setdefault(material,len(self.slots)))
    def place(self,sc,name,parent=None):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.faces)
        for mat in self.slots:mesh.materials.append(mat)
        mesh.polygons.foreach_set('material_index',self.materials)
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        sc.collection.objects.link(ob)
        ob.parent=parent
        return ob


def _windows(sc,ob,name,source,scale,code):
    from region_town import BLOCKS,OPENINGS
    w,d=BLOCKS[source][3:5]
    casing=_plaster(code)
    sill=_plaster('BEAC99')
    shade=_plaster('303332')
    panels=Blockwork()
    for row in range(3 if name=='B265' else 2):
        h=-1.65-row*3.14/scale
        for j in (-1,0,1):
            if row==0 and (j==0 or OPENINGS[source]>1):continue
            if row==1 and j>0 and name in ('A287','A305'):continue
            y=-d/2
            x=j*w*.29
            a=.45/scale
            b=.6/scale
            panels.box((x,y-.014,h),(2*a,.036,2*b),shade)
            for sign in (-1,1):
                panels.box((x+sign*(a+.049),y-.084,h),(.102,.188,2*b),casing)
            panels.box((x,y-.12,h-b-.051),(2*a+.36,.26,.109),sill)
            panels.box((x,y-.073,h+b+.082),(2*a+.2,.18,.17),casing)
    if panels.v:panels.place(sc,'S3_Shutters_'+name,ob)


def _town(sc):
    from region_town import BLOCKS,PITCHES
    objs=bpy.data.objects
    for key in ['TOWN_steps_18','TOWN_steps_22','TOWN_steps_26','MOTION_Fan behind grille']:
        if key in objs:objs[key].hide_render=True
    for i,code in [(16,'E2D2C4'),(19,'E2D2C4'),(24,'E2D2C4'),(17,'D9CFC0'),
                   (20,'CDB59B'),(23,'CDB59B'),(21,'DDB9A6'),(25,'DDB9A6')]:
        _walls(objs['TOWN_steps_%02d'%i],code)
    _walls(objs['TOWN_turquoise_roof'],'E2D2C4')
    for name,x,y,z,a,w,k,code,shared in _HOUSES:
        mesh=objs['TOWN_steps_%02d'%k].data
        ob=bpy.data.objects.new('S3_House_'+name,mesh)
        sc.collection.objects.link(ob)
        ob.location=(x,y,z)
        ob.rotation_euler.z=math.radians(a)
        s=shared or w/BLOCKS[k][3]
        ob.scale=(s,)*3
        _walls(ob,code,k in PITCHES,shared)
        if not shared and (name.startswith('A') or name=='B265'):
            _windows(sc,ob,name,k,s,code)
        if not shared:_roof_details(sc,ob,name,BLOCKS[k][3],BLOCKS[k][4])


def _roof_details(sc,ob,key,w,d):
    # Isolated flues set through the tile, a few louvres in the gables.
    parts={'A263':(-.32,.15,3.26,1),'B272':(.29,-.19,2.94,0),
           'C270':(.14,-.28,2.32,0),'A279':(-.21,.21,2.59,1),
           'A305':(.191,-.28,2.24,0),'A271':(-.35,.31,1.29,1)}
    if key not in parts:return
    x,y,top,capped=parts[key]
    soot=_plaster('484746')
    pot=_plaster('996044')
    x*=w
    y*=d
    q=Blockwork()
    wall=ob.material_slots[0].material
    trim=_plaster('BAAD94')
    if capped:
        cap=top-.32
        q.box((x,y,cap*.5),(.51,.45,cap),wall)
        q.box((x,y,cap-.048),(.57,.54,.096),trim)
        for sign in (-1,1):q.box((x+sign*.21,y,cap+.12),(.091,.397,.245),wall)
        q.box((x,y,cap+.12),(.33,.25,.24),soot)
        q.box((x,y,cap+.26),(.68,.61,.13),pot)
    else:
        cap=top-.42
        q.box((x,y,cap*.5),(.41,.36,cap),trim)
        q.box((x,y,cap+.175),(.24,.24,.35),pot)
        q.box((x,y,cap+.38),(.31,.31,.086),pot)
    if key in ('A279','C270','A305'):
        z=.81 if key=='A279' else .59
        q.box((0,-d/2-.031,z),(.47,.065,.56),soot)
        q.box((0,-d/2-.072,z-.29),(.66,.18,.066),trim)
        for h in (-.16,0.,.16):
            q.box((0,-d/2-.072,z+h),(.47,.041,.047),trim)
    if key=='A263':
        q.box((0,-d*.5-.138,-.075),(w+.18,.11,.114),_plaster('776859'))
        q.box((.421*w,-d*.5-.14,-3.13),(.104,.107,6.27),_plaster('776859'))
    q.place(sc,'S3_Chimney_'+key,ob)


def _slope(sc):
    # Continuous land directly under the three streets. Let the west
    # end of the bay stay open around the southern return.
    mesh=bpy.data.meshes.new('S3_Hillside')
    v,f=[],[]
    for a in range(222,321):
        for r,z in [(60,-8),(215,8)]:
            p=B.heading(a)*r
            p.z=z
            v.append(p)
        i=len(v)-4
        if i>=0:f.append((i,i+2,i+3,i+1))
    mesh.from_pydata(v,[],f)
    mesh.materials.append(bpy.data.materials['TOWN_slope'])
    mesh.update()
    sc.collection.objects.link(bpy.data.objects.new(mesh.name,mesh))


def _city(sc):
    # The distant houses sit on the actual folds of the western ridge.
    ridge=bpy.data.objects['TOWN_western_ridge']
    rock=BVHTree.FromObject(ridge,bpy.context.evaluated_depsgraph_get())
    rng=random.Random(207938)
    stone=[_plaster(code) for code in ('AA9F9B','C4B3A5','B1ACAA','ADA6A0')]
    for mat,light in zip(stone,(1.01,1.27,1.20,1.07)):
        _haze(mat,.596,light*1.31)
    # All four edges sink into the rock. Sample candidate plots along
    # each street, following the ledges of the ridge. Reject plots where
    # an existing house would occupy the same ground.
    placed=[]
    def terrain(p):return rock.ray_cast(p+V((0,0,160)),(0,0,-1))[0].z
    for a0,depth,n in [(257.4,385,4),(262.5,382,6),(266.3,395,4),
                       (270.7,396,6),(275.1,385,5),(278.1,368,4),(282.,374,6)]:
        for j in range(n):
            w=rng.uniform(8.,10.3)
            h=rng.uniform(8.,15.)
            d=rng.uniform(8.,10.1)
            angle=a0+(j-(n-1)/2)*1.31
            r=math.radians(360-angle+rng.uniform(17,34)*(-1 if a0>270 else 1))
            roof=rng.uniform(21.,37.)-(2.6 if angle<260 or 267.<angle<272. or 275.<angle<278.5 else 0.)
            # The last street drops back along a shallow saddle.
            if a0==282. and j==0:roof=18.
            options=[]
            radius=.5*math.hypot(w,d)
            for _ in range(140):
                a=angle+rng.uniform(-2.15,2.15)
                if not 255<a<285:continue
                depth_shift=rng.uniform(-31.,31.)
                pos=B.heading(a)*(depth+depth_shift)
                if any((pos-p).length<radius+rd for p,rd in placed):continue
                z=terrain(pos)+h
                score=(z-roof)**2+4.*(angle-a)**2+.008*depth_shift**2
                options.append((score,pos,z))
            _,pos,top=min(options,key=lambda q:q[0])
            placed.append((pos,radius))
            u,v=V((math.cos(r),math.sin(r),0)),V((-math.sin(r),math.cos(r),0))
            base=min(terrain(pos+i*u+k*v) for i in (-w/2,w/2) for k in (-d/2,d/2))-1.2
            block=Blockwork()
            block.box((0,0,(base+top)*.5),(w,d,top-base),rng.choice(stone))
            ob=block.place(sc,'S3_Upland_%03d_%02d'%(a0,j))
            ob.location=pos
            ob.rotation_euler.z=r
    slot=ridge.material_slots[0]
    air=slot.material.copy()
    air.name='S3_High ground'
    slot.link='OBJECT'
    slot.material=air
    _haze(air,.63,.736,rock=True)


def apply(sc):
    if bpy.data.objects.get('TOWN_steps_00') is None:return
    _town(sc)
    _slope(sc)
    _city(sc)
    _stair(sc)
    _reflected_sun(sc)


def _stair(sc):
    # The tall pink house has a square stair head opening to its terrace.
    # The room is set back to leave a walk inside the coping.
    ob=bpy.data.objects['S3_House_B265']
    q=Blockwork()
    wall=_weathered('DDB9A6')
    cap=_weathered('E8CDBB')
    q.box((.52,-1.42,1.39),(4.62,4.14,2.78),wall)
    q.box((.52,-1.42,2.85),(4.87,4.37,.19),cap)
    q.box((-.28,-3.50,1.19),(1.21,.06,2.37),_plaster('948474'))
    for side in (-1,1):
        q.box((-.28+side*.62,-3.61,1.2),(.085,.25,2.46),cap)
    q.box((-.28,-3.6,2.40),(1.56,.29,.14),cap)
    q.place(sc,'S3_Stairs_B265',ob)


def _reflected_sun(sc):
    # Two banks of plaster returning light to the shaded east sides of
    # the houses. Sunlight reaches the two streets in succession as the
    # clouds clear. Leave the lighting on the actual terrace alone.
    lit=bpy.data.collections.new('S3_Terraces')
    for o in sc.objects:
        if (o.name.startswith(('S3_House_','S3_Stairs_','S3_Shutters_',
                               'S3_Chimney_','TOWN_turquoise_')) or
            (o.name.startswith('TOWN_steps_') and int(o.name[-2:])>=16)):
            lit.objects.link(o)
    def street(name,pos,direction,width,height,tint,energy):
        lamp=bpy.data.lights.new(name,'AREA')
        lamp.shape='RECTANGLE'
        lamp.size=width
        lamp.size_y=height
        lamp.color=tint
        lamp.cycles.max_bounces=0
        ob=bpy.data.objects.new(name,lamp)
        sc.collection.objects.link(ob)
        ob.location=pos
        ob.rotation_euler=V(direction).to_track_quat('-Z','Y').to_euler()
        ob.light_linking.receiver_collection=lit
        for f in range(8,51):
            lamp.energy=B.at(energy,f)[0]
            lamp.keyframe_insert('energy',frame=f)
        B.linear(lamp)
    street('S3_Western street',(5.,-10.,2.),(-1.,.095,.02),158.,72.,
           (1.,.66,.426),[(8,0.),(13,8500.),(16,44000.),(21,75500.),
                          (26,122000.),(29,112000.),(34,88000.),(42,35500.),(49,22000.)])
    street('S3_Upper street',(-58.,-28.,12.),(-1.,.47,-.21),132.,54.,
           (1.,.794,.675),[(8,0.),(13,4500.),(16,16000.),(21,38000.),
                           (26,59000.),(29,70000.),(34,72000.),(42,61000.),(49,57500.)])


def _haze(mat,opacity,strength,rock=False):
    # Additional aerial perspective on the high city, behind the
    # overlaid mist which already reaches full density at 143 m.
    nt=mat.node_tree
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    if nt.nodes.get('S3_Upland air'):return
    view=nt.nodes.new('ShaderNodeLightPath')
    view.location=(60,-300)
    amount=nt.nodes.new('ShaderNodeMath')
    amount.operation='MULTIPLY'
    amount.inputs[1].default_value=opacity
    if rock:
        # The storm is already veiled by the film mist. Let the high
        # ground catch the clearer, blue sky through the tilt.
        for f,k in [(1,0.),(30,0.),(41,.665),(50,opacity)]:
            amount.inputs[1].default_value=k
            amount.inputs[1].keyframe_insert('default_value',frame=f)
    amount.location=(320,-300)
    nt.links.new(view.outputs['Is Camera Ray'],amount.inputs[0])
    sky=nt.nodes.new('ShaderNodeEmission')
    sky.name='S3_Upland air'
    sky.location=(385,32)
    sky.inputs['Strength'].default_value=strength
    if rock:
        # More air over the seaward shoulder. Anchor the falloff to
        # the land so both crests hold against the changing sky.
        point=nt.nodes.new('ShaderNodeNewGeometry')
        point.location=(-530,64)
        coords=nt.nodes.new('ShaderNodeSeparateXYZ')
        coords.location=(-335,64)
        nt.links.new(point.outputs['Position'],coords.inputs[0])
        ramp=nt.nodes.new('ShaderNodeMapRange')
        ramp.location=(-105,64)
        ramp.interpolation_type='SMOOTHERSTEP'
        ramp.inputs[1].default_value=-159.
        ramp.inputs[2].default_value=-111.
        for f,south,north in [(30,1.37,1.076),(41,1.37,1.076),(50,1.116,strength)]:
            for socket,value in zip((ramp.inputs[3],ramp.inputs[4]),(south,north)):
                socket.default_value=value
                socket.keyframe_insert('default_value',frame=f)
        nt.links.new(coords.outputs['Y'],ramp.inputs[0])
        # Denser air low down among the houses, less over the crest.
        # Keep the changing angle of the sunlit folds legible through it.
        height=nt.nodes.new('ShaderNodeMapRange')
        height.location=(-105,320)
        for socket,value in zip(height.inputs[1:5],(34.,74.,1.056,.887)):
            socket.default_value=value
        nt.links.new(coords.outputs['Z'],height.inputs[0])
        veil=nt.nodes.new('ShaderNodeMath')
        veil.operation='MULTIPLY'
        veil.location=(135,140)
        nt.links.new(height.outputs[0],veil.inputs[0])
        nt.links.new(ramp.outputs[0],veil.inputs[1])
        nt.links.new(veil.outputs[0],sky.inputs['Strength'])
        # The distant scrub takes the cool colour of the clearing sky.
        # Only affect the direct view, and only after the fruit closeup.
        rock_color=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color']
        cool=nt.nodes.new('ShaderNodeMixRGB')
        cool.blend_type='MULTIPLY'
        cool.location=(-250,-480)
        cool.inputs[2].default_value=(.28,.56,1.35,1.)
        nt.links.new(amount.outputs[0],cool.inputs[0])
        nt.links.new(rock_color.links[0].from_socket,cool.inputs[1])
        nt.links.new(cool.outputs[0],rock_color)
    daylight=V((.566,.712,.764)) if rock else V((.624,.65,.63))
    for f in range(8,32):
        clear=B.clearing(B.gf(f))
        sky.inputs['Color'].default_value=(*V((.098,.152,.203)).lerp(daylight,clear),1.)
        sky.inputs['Color'].keyframe_insert('default_value',frame=f)
    B.linear(nt)
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.location=(610,210)
    nt.links.new(amount.outputs[0],mix.inputs[0])
    nt.links.new(out.inputs[0].links[0].from_socket,mix.inputs[1])
    nt.links.new(sky.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])
    out.location=(855,215)
