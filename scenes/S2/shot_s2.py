"""Hands in earth · B03. All times in this file are local to S2."""
from math import radians
import bpy
from mathutils import Vector, Quaternion
import base as B
import craft
import filmlook

# The iris follows the scene clock. Sample both envelopes
# independently of the rail, including the samples either side of it.
def _iris(f):
    keys=[(6,B.camera_at(B.gf(6))[-1]),(7,B.camera_at(B.gf(7))[-1]),
          (10,3.64),(13,3.78),(17,3.95),(21,4.4),(26,4.96),(30,5.02),
          (34,4.48),(38,4.15),(41,4.22),(43,4.36),(44,4.4),
          (46,B.camera_at(B.gf(46))[-1]),(47,B.camera_at(B.gf(47))[-1])]
    return B.at(keys,f)[0]*B.at([(7,1.),(10,.99),(17,.89),(23,.84),
            (27,.83),(31,.81),(36,.83),(41,.93),(44,.99),(46,1.)],f)[0]


# The 36 mm gate and 53.18 mm long end are fixed for this roof.
# Bring the tree, pot and the starting mark closer to the bed as a
# single foreground setup. Open on the same ridge, looking along the
# same axis from 33 mm farther back. The tree itself never moves.
_FOREGROUND = Vector((-.415,-1.071,0.))


def _foreground():
    pot=('ROOF_planter','LIFE_Loam','LIFE_Bed_skirt','LIFE_Slivers',
         'LIFE_Stones','LIFE_Clods','LIFE_Grit','LIFE_Spent_fibre')
    for ob in bpy.context.scene.objects:
        if ob.parent or ob.name.startswith('TREE_Foliage_bud'):
            continue
        if ob.name.startswith(('TREE_',*pot)) or ob.name=='S2_Trunk':
            ob.delta_location+=_FOREGROUND
    _bark()


def _bark():
    # Photographed fracture walls inside the larger modelled scales.
    # Reuse the height scan at a finer scale for the dry outer crust,
    # keeping the grain attached to the tree's existing UVs.
    stock=bpy.data.materials.get('TREE_Grafted_stock')
    if not stock:
        return
    t=stock.node_tree
    p=t.nodes['ASSET_bsdf']
    link=t.links.new
    def make(kind,label,x,y):
        node=t.nodes.new('ShaderNode'+kind)
        node.location=(p.location.x+x,p.location.y+y)
        node.label='S2  '+label
        return node
    scale=make('VectorMath','Grain size',-1200,610)
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(7.34,8.53,1.)
    link(t.nodes['ASSET_mapping'].outputs[0],scale.inputs[0])
    offset=make('VectorMath','Offset',-1000,610)
    offset.operation='ADD'
    offset.inputs[1].default_value=(.413,.657,0.)
    link(scale.outputs[0],offset.inputs[0])
    fibre=make('TexImage','Fissures',-795,610)
    fibre.image=t.nodes['ASSET_disp'].image
    link(offset.outputs[0],fibre.inputs['Vector'])
    contrast=make('MapRange','Relief',-500,610)
    for i,k in enumerate((.46,.96,.4725,1.2545),1):
        contrast.inputs[i].default_value=k
    link(fibre.outputs[0],contrast.inputs[0])
    ash=make('VectorMath','Ash',-300,610)
    ash.operation='SCALE'
    ash.inputs[0].default_value=(.87,.947,1.)
    link(contrast.outputs['Result'],ash.inputs['Scale'])
    cork=make('VectorMath','Cork',-200,310)
    cork.operation='MULTIPLY'
    link(ash.outputs[0],cork.inputs[1])
    link(p.inputs['Base Color'].links[0].from_socket,cork.inputs[0])
    link(cork.outputs[0],p.inputs['Base Color'])
    bump=make('Bump','Dry scales',-200,80)
    bump.inputs['Strength'].default_value=.57
    bump.inputs['Distance'].default_value=.00044
    link(fibre.outputs[0],bump.inputs['Height'])
    link(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Normal'])


# XYZ, compass, pitch, focal length, focus in metres. The arc makes
# the push to the two women while the trunk is still passing. Pick
# up the shared camera path at 20 and keep both shutter handles.
_CRANE = [
    ( -0.56408,  -0.81481,   1.10200, 169.40000,   0.50000,  39.70000,   0.09465),  # 01
    ( -0.53300,  -0.67300,   1.09500, 177.65000,  -0.11000,  34.10000,   0.23900),  # 02
    ( -0.47000,  -0.49100,   1.08300, 183.39000,  -0.48000,  36.81000,   0.41900),  # 03
    ( -0.40000,  -0.33900,   1.07600, 188.56000,  -0.72000,  39.30000,   0.57600),  # 04
    ( -0.34600,  -0.20100,   1.06800, 193.72000,  -1.18000,  43.25000,   0.71100),  # 05
    ( -0.31300,  -0.12700,   1.06300, 197.89000,  -1.54000,  46.50000,   1.29000),  # 06
    ( -0.32700,  -0.12500,   1.06200, 199.92000,  -1.61000,  48.26000,   2.48000),  # 07
    ( -0.35900,  -0.15700,   1.06200, 200.97000,  -1.37000,  50.25000,   3.50000),  # 08
    ( -0.40820,  -0.21400,   1.06500, 201.50000,  -0.97000,  51.85000,   4.10000),  # 09
    ( -0.46935,  -0.28600,   1.06800, 201.62000,  -0.41000,  52.38000,   4.04000),  # 10
    ( -0.52800,  -0.37200,   1.07100, 201.65000,   0.10000,  52.64000,   3.91000),  # 11
    ( -0.58100,  -0.45800,   1.07300, 201.53000,   0.48600,  52.74000,   3.80000),  # 12
    ( -0.62770,  -0.55100,   1.07400, 201.19000,   0.76900,  52.72600,   3.65000),  # 13
    ( -0.66160,  -0.63600,   1.07400, 200.64700,   0.91800,  52.37000,   3.54000),  # 14
    ( -0.75000,  -0.68600,   1.07300, 199.24900,   0.92000,  51.89000,   3.42500),  # 15
    ( -0.89100,  -0.69300,   1.07200, 196.65000,   0.84000,  51.85000,   3.38000),  # 16
    ( -1.07600,  -0.65600,   1.07200, 193.12000,   0.68000,  51.98300,   3.37000),  # 17
    ( -1.26900,  -0.58900,   1.07300, 189.55800,   0.45000,  52.41100,   3.37000),  # 18
    ( -1.44100,  -0.52800,   1.07500, 186.48500,   0.20500,  52.95600,   3.39000),  # 19
    ( -1.57046,  -0.49150,   1.07930, 184.19421,  -0.10730,  53.18000,   3.39897),  # 20
    ( -1.65908,  -0.49484,   1.08183, 182.60142,  -0.54391,  53.18000,   3.37894),  # 21
    ( -1.72800,  -0.50227,   1.08633, 181.41436,  -1.10397,  53.18000,   3.35775),  # 22
    ( -1.78283,  -0.51368,   1.09274, 180.47762,  -1.75827,  53.18000,   3.33241),  # 23
    ( -1.82823,  -0.52476,   1.10005, 179.67083,  -2.46124,  53.18000,   3.30983),  # 24
    ( -1.86858,  -0.53191,   1.10941, 178.92684,  -3.14238,  53.18000,   3.28513),  # 25
    ( -1.90557,  -0.53371,   1.12045, 178.21554,  -3.77062,  53.18000,   3.26736),  # 26
    ( -1.94337,  -0.53200,   1.13412, 177.53026,  -4.35399,  53.18000,   3.24684),  # 27
    ( -1.98225,  -0.53240,   1.14931, 176.84702,  -4.93052,  53.18000,   3.23032),  # 28
    ( -2.02166,  -0.53339,   1.16690, 176.15581,  -5.50647,  53.18000,   3.21096),  # 29
    ( -2.06181,  -0.53423,   1.18516, 175.44863,  -6.07124,  53.18000,   3.19400),  # 30
    ( -2.10128,  -0.53481,   1.20462, 174.73455,  -6.61995,  53.18000,   3.18116),  # 31
    ( -2.14027,  -0.53479,   1.22602, 174.03544,  -7.15268,  53.18000,   3.16621),  # 32
    ( -2.17986,  -0.53372,   1.24896, 173.35593,  -7.67093,  53.18000,   3.15810),  # 33
    ( -2.21884,  -0.53048,   1.27444, 172.69331,  -8.17828,  53.18000,   3.15734),  # 34
    ( -2.25782,  -0.52364,   1.30125, 172.01991,  -8.68481,  53.18000,   3.15948),  # 35
    ( -2.29750,  -0.51375,   1.32968, 171.33579,  -9.21314,  53.18000,   3.16363),  # 36
    ( -2.33731,  -0.50225,   1.35882, 170.65020,  -9.76191,  53.18000,   3.17489),  # 37
    ( -2.37684,  -0.48864,   1.38984, 169.97715, -10.30479,  53.18000,   3.18936),  # 38
    ( -2.41637,  -0.47376,   1.42181, 169.29552, -10.79971,  53.17478,   3.20357),  # 39
    ( -2.45410,  -0.45785,   1.45523, 168.56392, -11.18901,  53.14243,   3.21230),  # 40
    ( -2.49095,  -0.44064,   1.48956, 167.82281, -11.46016,  53.06817,   3.22831),  # 41
    ( -2.52658,  -0.42136,   1.52575, 167.08036, -11.65048,  52.95781,   3.25200),  # 42
    ( -2.55881,  -0.39881,   1.56225, 166.34286, -11.79657,  52.82106,   3.28107),  # 43
    ( -2.58690,  -0.37235,   1.59706, 165.62627, -11.92417,  52.66840,   3.32319),  # 44
    ( -2.60820,  -0.34707,   1.62869, 164.92987, -12.05320,  52.51043,   3.37107),  # 45
    ( -2.62460,  -0.32413,   1.65889, 164.21226, -12.18267,  52.35778,   3.43344),  # 46
    ( -2.63116,  -0.30497,   1.68535, 163.50594, -12.19689,  52.22108,   3.49132),  # 47
    ( -2.63821,  -0.28731,   1.69582, 162.80093, -12.11348,  52.10284,   3.55046),  # 48
    ( -2.63846,  -0.26831,   1.70576, 162.14293, -11.90885,  51.84748,   3.56279),  # 49
    ( -2.62151,  -0.25078,   1.72604, 161.85170, -11.81995,  51.50000,   3.57661),  # 50
    ( -2.60234,  -0.24179,   1.74520, 161.81597, -11.82812,  51.38000,   3.58027),  # 51
    ( -2.60159,  -0.24169,   1.74586, 161.76200, -11.80700,  51.34000,   3.57583),  # 52
    ( -2.60084,  -0.24159,   1.74652, 161.70797, -11.78595,  51.30000,   3.57139),  # 53
    ( -2.60009,  -0.24149,   1.74718, 161.65393, -11.76481,  51.26000,   3.56696),  # 54
]

def _camera(camera):
    data=camera.data
    for f in (-1,0):
        camera.location=Vector(B.camera_at(B.gf(f))[:3])+_FOREGROUND
        camera.keyframe_insert('location',frame=f)
    data.dof.focus_distance=.075
    data.keyframe_insert('dof.focus_distance',frame=0)
    # Round the opening turn at the graft. At the second bend the lens
    # lengthens in step with the pull back, keeping the nearest ridge
    # in register as the terrace continues past it.
    bends = ((.75, (-.57181,-.82116,1.1022,163.92,.616,39.68,.0925)),
             (1.25,(-.55955,-.80743,1.1019,173.05,.385,39.46,.0997)),
             (1.75,(-.545,-.713,1.0977,176.11,.01,32.39,.199)),
             (2.25,(-.520,-.631,1.0922,179.16,-.23,35.15,.281)),
             (2.75,(-.490,-.534,1.086,182.06,-.391,35.28,.378)),
             (3.25,(-.450,-.447,1.0802,184.69,-.58,38.16,.466)),
             (3.75,(-.4168,-.3655,1.07675,187.30,-.82,37.43,.548)),
             (4.25,(-.3832,-.3125,1.07525,189.82,-.62,41.17,.606)),
             (4.75,(-.365,-.230,1.0695,192.635,-1.11,41.80,.680)),
             (5.25,(-.329,-.176,1.0665,194.785,-1.25,44.60,.739)))
    for f,(x,y,z,b,p,l,d) in sorted((*enumerate(_CRANE,1), *bends)):
        camera.location = (x,y,z)
        camera.rotation_euler = (radians(p+90), 0, radians(-b))
        data.lens = l
        data.dof.focus_distance = d
        for prop in ('location','rotation_euler'):
            camera.keyframe_insert(prop,frame=f)
        for prop in ('lens','dof.focus_distance'):
            data.keyframe_insert(prop,frame=f)
        if 8 <= f <= 45:
            filmlook.dof(camera,'medium',fstop=_iris(f))
            data.keyframe_insert('dof.aperture_fstop',frame=f)
    # Ease into the final drift before the shutter for 51 opens.
    # The near leaves magnify even a millimetre of travel.
    for f,x,y,z in ((50.25,-2.61396,-.24604,1.73332),
                    (50.50,-2.60630,-.24298,1.74122),
                    (50.75,-2.60253,-.24182,1.74504)):
        camera.location=(x,y,z)
        camera.keyframe_insert('location',frame=f)
    B.linear(camera)
    B.linear(data)
    # Small operator corrections inside the move. Ease clear of both joins.
    import tremble
    tremble.bake(camera,52,seed=4769,preset='handheld',peak_px=7.,
                 envelope=lambda f:B.ease(f,4,15)*(1.-B.ease(f,39,47)))


def _aim(lamp, position, target, w, h, tint):
    lamp.location=position
    lamp.rotation_euler=(Vector(target)-lamp.location).to_track_quat('-Z','Y').to_euler()
    lamp.data.size,lamp.data.size_y=w,h
    lamp.data.color=tint


def _return(coll, name, position, target, w, h, watts, tint, spread):
    # Cloud reflected from the bay and the white surfaces of the terrace.
    d = bpy.data.lights.new('S2_'+name,'AREA')
    lamp = bpy.data.objects.new(d.name,d)
    coll.objects.link(lamp)
    d.shape = 'RECTANGLE'
    _aim(lamp,position,target,w,h,tint)
    d.spread = radians(spread)
    d.energy = watts
    d.cycles.max_bounces = 1
    return lamp


def _sky(scene):
    """Keep the same overcast EXR, sharing its light for the final print."""
    if not scene.world or not scene.world.use_nodes:
        return
    t=scene.world.node_tree
    sky=t.nodes.get('LOOK_Sky')
    if not sky:
        return
    # Hold the sky return on the women and plaster. Print the cloud
    # deck itself a little heavier ahead of the storm.
    tint=t.nodes['LOOK_B_balance'].inputs[1]
    tint.default_value=tuple(k*v for k,v in zip(tint.default_value,(1.13,1.012,.855)))
    gain=t.nodes['LOOK_Sky_print']
    gain.inputs[2].default_value=1.69
    gain.inputs[1].default_value=.76-1.69
    clear=t.nodes.new('ShaderNodeEmission')
    clear.label='S2  Cloud return'
    clear.location=(810,110)
    for i in (0,1):
        t.links.new(sky.inputs[i].links[0].from_socket,clear.inputs[i])
    blend=t.nodes.new('ShaderNodeMixShader')
    blend.label='S2  Overcast sky'
    blend.location=(1040,310)
    blend.inputs[0].default_value=.55
    out=t.nodes['LOOK_World']
    out.location.x=1260
    t.links.new(sky.outputs[0],blend.inputs[1])
    t.links.new(clear.outputs[0],blend.inputs[2])
    t.links.new(blend.outputs[0],out.inputs['Surface'])


def _light(scene):
    _sky(scene)
    coll=B.collection('S2_Returns')
    # The open sky now carries both faces and the wall. Two soft patches
    # of sky, the pale plaster and a little warmth from the tiles remain.
    for name,watts in (('Back_cloud',86.),('North_cloud',18.),('Apron',10.9),
                       ('West_window',15.),('Window',11.5)):
        lamp=bpy.data.objects.get('LOOK_'+name)
        if not lamp:
            continue
        d=lamp.data
        if name=='Back_cloud':
            d.color=(.895,.95,1.)
        if name=='Window':
            # The window at the far parapet catches in the wet eyes
            # as she looks past the other gardener.
            _aim(lamp,(.36,-2.08,1.335),(-1.9,-3.68,1.15),.48,.37,(.86,.96,1.))
        d.energy=watts
        if max(d.size,d.size_y)>=3.:
            d.energy*=.45
            other=lamp.copy()
            other.data=d.copy()
            other.name='S2_'+name
            coll.objects.link(other)
            other.data.size=2.88
            other.data.size_y=min(d.size_y,2.8)
            other.data.energy=watts*.55
    _return(coll,'West_lime',(-4.42,-5.28,2.68),(-2.18,-3.8,.98),
            1.72,1.05,6,(.76,.865,1.),110)
    _return(coll,'Cloud_edge',(-.32,-3.87,1.94),(-2.04,-3.61,.715),
            2.18,1.49,8,(.873,.934,1.),90)
    _return(coll,'Tiles',(-1.86,-2.99,.81),(-1.71,-3.97,1.),
            1.1,.49,1.10,(1.,.918,.863),105)
    bark=_return(coll,'Trunk',(-.037,.272,1.145),(-.132,.157,1.10),
                 .070,.118,.064,(.82,.90,1.),100)
    for f,energy in ((0,.064),(1,.064),(3,.069),(5,.073),(7,.068),(9,.033),(11,0.)):
        bark.data.energy=energy
        bark.data.keyframe_insert('energy',frame=f)
    B.linear(bark.data)


def _shade():
    """Flag the warm terrace bounce under the tree.

    Use the same patch of open sky reflected in the apron, filtered
    in shade. Keep the ordinary apron return on the bed, plaster and
    clothing. The two receivers are mutually exclusive.
    """
    objects=bpy.data.objects
    apron=objects.get('LOOK_Apron')
    if not apron or 'GREEN_Livia.body' not in objects:
        return
    shaded=bpy.data.collections.new('S2_Under the tree')
    flag=apron.light_linking.receiver_collection
    flag=flag.copy() if flag else bpy.data.collections.new('S2_Terrace bounce')
    flag.name='S2_Terrace bounce'
    for name in ('GREEN_Livia.body','GREEN_Livia.lashes','GREEN_Livia.brows','GREEN_velvet'):
        ob=objects.get(name)
        if ob:
            shaded.objects.link(ob)
            flag.objects.link(ob)
    # Keep the low reflected patches off the crown. Let the main sky
    # describe the parting and shade it from the back and edge patches.
    hair=[objects.get(n) for n in ('GREEN_Livia.hair','GREEN_tousled','GREEN_windblown')]
    for ob in hair:
        if ob:
            flag.objects.link(ob)
    flags={}
    for name in ('LOOK_Back_cloud','S2_Back_cloud','S2_Cloud_edge'):
        lamp=objects.get(name)
        if not lamp:
            continue
        src=lamp.light_linking.receiver_collection
        if src not in flags:
            sky=src.copy() if src else bpy.data.collections.new('S2_Canopy shade')
            sky.name='S2_Canopy shade'
            for ob in hair:
                if ob:
                    sky.objects.link(ob)
            for link in sky.collection_objects:
                link.light_linking.link_state='EXCLUDE'
            flags[src]=sky
        lamp.light_linking.receiver_collection=flags[src]
    for link in flag.collection_objects:
        link.light_linking.link_state='EXCLUDE'
    apron.light_linking.receiver_collection=flag
    # Leave a neutral return in her eyes and on her teeth.
    low=flag.copy()
    low.name='S2_Shade from the planter'
    for part in ('eyes','teeth','tongue'):
        ob=objects.get('GREEN_Livia.'+part)
        if ob:
            low.objects.link(ob)
    for link in low.collection_objects:
        link.light_linking.link_state='EXCLUDE'
    objects['S2_Tiles'].light_linking.receiver_collection=low
    cool=apron.copy()
    cool.data=apron.data.copy()
    cool.name=cool.data.name='S2_Apron in shade'
    bpy.data.collections['S2_Returns'].objects.link(cool)
    cool.light_linking.receiver_collection=shaded
    _aim(cool,(-2.17,-3.145,.581),(-2.31,-3.81,1.178),1.49,.82,(.261,.445,1.))
    cool.data.energy=14.60


def _cotto():
    obj=bpy.data.objects.get('ROOF_cotto')
    if not obj:
        return
    for mat in obj.data.materials:
        tree=mat.node_tree
        bsdf=craft.principled(mat)
        color,rough=(bsdf.inputs[k] for k in ('Base Color','Roughness'))
        def insert(kind,label,dy):
            n=tree.nodes.new('ShaderNode'+kind)
            n.label=label
            n.location=bsdf.location+Vector((-235,dy))
            return n
        mix=insert('MixRGB','S2  Sun-bleached clay',0)
        mix.blend_type='MIX'
        mix.inputs[0].default_value=.5
        firing=insert('Attribute','ROOF_firing',180)
        firing.name=firing.attribute_name='ROOF_firing'
        # Each slab is made from the same clay. Only its value changes
        # with the firing, using the common response of the terrace.
        firing.location.x-=1470
        luma=insert('VectorMath','S2  Firing lightness',180)
        luma.location.x-=1260
        luma.operation='DOT_PRODUCT'
        luma.inputs[1].default_value=(.2126,.7152,.0722)
        tree.links.new(firing.outputs['Color'],luma.inputs[0])
        wire=luma.outputs['Value']
        for i,(op,value) in enumerate((('DIVIDE',.301),('POWER',1.5))):
            n=insert('Math','S2  Firing variation',180)
            n.location.x-=210*(5-i)
            n.operation=op
            n.inputs[1].default_value=value
            tree.links.new(wire,n.inputs[0])
            wire=n.outputs[0]
        clay=insert('VectorMath','S2  Clay',180)
        clay.location.x-=630
        clay.operation='SCALE'
        clay.inputs[0].default_value=(.6105,.4793,.3813)
        tree.links.new(wire,clay.inputs['Scale'])
        wire=clay.outputs[0]
        for i,(op,v) in enumerate((('MINIMUM',.90),('MAXIMUM',.05))):
            n=insert('VectorMath','S2  Firing limit',180)
            n.location.x-=210*(2-i)
            n.operation=op
            n.inputs[1].default_value=(v,v,v)
            tree.links.new(wire,n.inputs[0])
            wire=n.outputs[0]
        tree.links.new(wire,mix.inputs[2])
        tree.links.new(color.links[0].from_socket,mix.inputs[1])
        tree.links.new(mix.outputs[0],color)
        add=insert('Math','S2  Dry tile',-250)
        add.operation='ADD'
        add.inputs[1].default_value=.12
        stop=insert('Math','S2  Limit',-450)
        stop.operation='MINIMUM'
        stop.inputs[1].default_value=.95
        tree.links.new(rough.links[0].from_socket,add.inputs[0])
        tree.links.new(add.outputs[0],stop.inputs[0])
        tree.links.new(stop.outputs[0],rough)


def _round_clods(ob):
    # Round the crust of each organic example once, before it is instanced.
    # Ease the now earth-coloured crocks too, leaving broken charcoal planes.
    mesh=ob.data
    group=ob.vertex_groups.new(name='Damp earth')
    recipe=mesh.attributes['GARDEN_recipe'].data
    group.add([i for i,r in enumerate(recipe) if 0<=r.value<10 or 16<=r.value<28],1.,'REPLACE')
    bevel=ob.modifiers.new('Weather the clods','BEVEL')
    bevel.limit_method='VGROUP'
    bevel.vertex_group=group.name
    bevel.offset_type='PERCENT'
    bevel.width_pct=24.
    bevel.segments=1
    ob.modifiers.move(len(ob.modifiers)-1,0)


def _earth():
    """Broken earth on the bed. The scoop starts on the return stroke.
    All distances here are metres, including the scan's original UV scale."""
    import numpy as np
    from random import Random
    bed=bpy.data.objects.get('GARDEN_S1_soil')
    if not bed or not bed.data.shape_keys:
        return
    import region_garden as garden
    from shot_s2_wardrobe import multiply
    # The weaker returns also fall on the pale plaster. Hold the old
    # value of the wall behind the gardeners.
    multiply(bpy.data.materials.get('ROOF_limewash'),(1.20,1.17,1.15))
    for part in ('pine','end'):
        multiply(bpy.data.materials.get('GARDEN_'+part),(.222,.385,.434))

    def xyz(mesh):
        p=np.empty((len(mesh.vertices),3),'f')
        mesh.vertices.foreach_get('co',p.ravel())
        return p

    me=bed.data
    points=xyz(me)
    # Restrain the warp in the top-down scan between the coarser chips.
    # Keep it bound to the same moving corners under the gardener's pads.
    if me.uv_layers.active:
        uv=me.uv_layers.active.data
        st=np.empty((len(uv),2),'f')
        uv.foreach_get('uv',st.ravel())
        idx=np.empty(len(me.loops),'i')
        me.loops.foreach_get('vertex_index',idx)
        straight=points[idx,:2]@np.array([[.944,.33],[-.33,.944]],'f')/garden.SOIL_WIDTH
        st[:]=.16*st+.84*straight
        uv.foreach_set('uv',st.ravel())
        me.update()
    mat=bpy.data.materials.get('GARDEN_tilth')
    if mat:
        nodes=mat.node_tree.nodes
        normal=nodes.get('ASSET_normal_map')
        if normal:
            normal.inputs['Strength'].default_value=.77
        # Retain the fine granulation while taming the large ridges.
        for node in nodes:
            if node.type=='BUMP':
                node.inputs['Distance'].default_value=.00112
            elif node.type=='TEX_NOISE':
                scale=node.inputs['Scale']
                if abs(scale.default_value-167)<.1:
                    scale.default_value=332.
            elif node.type=='MIX_RGB' and node.blend_type=='MULTIPLY':
                tint=node.inputs[2]
                if not tint.is_linked and abs(tint.default_value[0]-1.17)<.01:
                    tint.default_value=(.44,.48,.47,1.)
    for name in ('loose_mix','fines'):
        # Smooth the organic part of the instance library, retaining
        # broken planes among the finest grit.
        mesh=bpy.data.objects['GARDEN_S1_'+name].data
        organic=np.array([m.name in ('GARDEN_humus','GARDEN_humus_wet','GARDEN_loam','GARDEN_rock') for m in mesh.materials])
        idx=np.empty(len(mesh.polygons),'i')
        smooth=np.empty(len(idx),bool)
        mesh.polygons.foreach_get('material_index',idx)
        mesh.polygons.foreach_get('use_smooth',smooth)
        mesh.polygons.foreach_set('use_smooth',smooth|organic[idx])
        mesh.update()

    _round_clods(bpy.data.objects['GARDEN_S1_loose_mix'])

    # Smaller aggregates sheltered in the hollows. Sample the same
    # triangles as the main planting bed so no stones float at grazing angles.
    r=Random(91425)
    m=garden.Mesh()
    nx=int(np.flatnonzero(points[:,1]!=points[0,1])[0])
    ny=int(np.flatnonzero(points[:,2]<.1)[0])//nx
    def height(x,y):
        u=(nx-1)*(x-points[0,0])/(points[nx-1,0]-points[0,0])
        v=(ny-1)*(y-points[0,1])/(points[nx*ny-1,1]-points[0,1])
        i,j=int(u),int(v)
        a,b=u-i,v-j
        k=i+nx*j
        return (1.-max(a,b))*points[k,2]+min(a,b)*points[k+nx+1,2]+abs(a-b)*points[k+(1 if a>b else nx),2]
    grit=('humus','humus','rock','humus_wet','rock','dust','humus','shale')
    def add(x,y,size,up=.11):
        z=height(x,y)
        garden.grain(m,r,(x,y,z+size*up),size,r.choice(grit))
    for _ in range(198):
        x0,y0=r.uniform(-2.83,-1.01),r.uniform(-3.87,-3.31)
        for j in range(r.randrange(5,15)):
            x,y=r.gauss(x0,.025),r.gauss(y0,.024)
            if -3.92<y<-3.26 and (y>-3.53 or x<-2.32 or x>-1.44):
                add(x,y,.0011+.0047*r.random()**2)
    # A few small, raised collars at the established stems break the
    # straight soil line. Keep the young stems' wind keys intact.
    for name,x,y in (('tall_stem',.309,-.08),('garlic_chives',.338,-.018),('silverbeet',.36,0)):
        obj=bpy.data.objects.get('GARDEN_'+name)
        if obj:
            obj.location+=Vector((x,y,0.))
    for x0,y0 in ((-2.677,-3.79),(-.71,-3.511)):
        for i in range(75):
            a=r.uniform(0.,6.283)
            radius=.006+.030*r.random()**1.8
            offset=garden.aim(a)*radius
            add(x0+offset.x,y0+offset.y,r.uniform(.003,.009),.52-.39*radius/.036)
        for i in range(19):
            offset=garden.aim(r.uniform(0.,6.283))*r.uniform(.008,.017)
            add(x0+offset.x,y0+offset.y,r.uniform(.006,.011),r.uniform(.4,.86))
    import shot_s2_plant
    shot_s2_plant.aggregates(m,height)
    dressing=m.emit('S2_crumbs')
    dressing.name='S2_crumbs'
    field=dressing.data.attributes.new('GARDEN_rest_m','FLOAT_VECTOR','POINT')
    field.data.foreach_set('vector',xyz(dressing.data).ravel())

    # Follow the first little heap on the way back to the board, then
    # carry it inward in two stages. Large fragments must travel as solids.
    for ob in list(garden.C.objects):
        if ob.type!='MESH' or not ob.data.shape_keys or not ob.data.shape_keys.key_blocks.get('Rake'):
            continue
        if not ob.name.startswith('GARDEN_S1_'):
            continue
        mesh=ob.data
        pos=xyz(mesh)
        if ob is bed:
            ind=np.arange(len(pos))
        else:
            # Find each aggregate, including isolated instance seats.
            edges=np.empty((len(mesh.edges),2),'i')
            mesh.edges.foreach_get('vertices',edges.ravel())
            root=np.arange(len(pos),dtype='i')
            for i in range(12):
                prev=root.copy()
                w=root[edges].min(axis=1)
                np.minimum.at(root,edges[:,0],w)
                np.minimum.at(root,edges[:,1],w)
                root=root[root]
                if np.array_equal(prev,root):
                    break
            _,ind,n=np.unique(root,return_inverse=True,return_counts=True)
            pos=np.array([np.bincount(ind,row)/n for row in pos.T]).T
        x,y,z=pos.T
        def group(h,k,w,d,slope=0.):
            return np.exp(-((x-h)/w)**2-((y-k+(x-h)*slope)/d)**2)*(z>.44)
        pull=group(-1.692,-3.767,.096,.048,.47)
        push=group(-1.612,-3.808,.066,.050)
        cut=group(-1.725,-3.773,.077,.044,.21)
        if (pull+push+cut).max()<.01:
            continue
        def shape(name,dx,dy,dz,keys):
            delta=np.column_stack((dx,dy,dz))
            garden.flex(ob,name,delta[ind],[(B.gf(f),h) for f,h in keys])
        scale=1. if ob is bed else 1.13
        ridge=group(-1.607,-3.818,.031,.048)
        shape('Draw back',.018*scale*pull,-.009*scale*pull,.010*ridge-.004*pull,
              [(15,0.),(17,.24),(19,.86),(20,1.),(24,1.)])
        mound=group(-1.684,-3.781,.033,.045)
        shape('Gather',-.023*scale*push,.006*scale*push,.009*mound-.009*ridge-.003*push,
              [(24,0.),(25,.09),(27,.68),(28,1.)])
        shape('Carry',-.020*scale*cut,.007*scale*cut,.009*group(-1.811,-3.746,.036,.039)-.010*mound-.003*cut,
              [(27,0.),(29,.4),(31,.93),(32,1.)])
        B.linear(mesh.shape_keys)
    moving=shot_s2_plant.near_fingers(bed,points,nx,ny,height)
    earth_tone=(.985,1.04,1.04)
    multiply(mat,earth_tone)
    shot_s2_plant.mulch(dressing,moving,earth_tone)


def _incline(arm, name, angles):
    """Offset an existing rotation in anatomical axes, preserving the FK bake."""
    bone = arm.pose.bones.get(name) if arm and arm.pose else None
    if not bone or bone.rotation_mode != 'QUATERNION':
        return
    path = bone.path_from_id('rotation_quaternion')
    curves = sorted((c for c in craft.curves(arm) if c.data_path == path),
                    key=lambda c:c.array_index)
    if len(curves) != 4:
        return
    # Only work with complete rotations keyed on the same frames.
    rows = list(zip(*(c.keyframe_points for c in curves)))
    if any(len(c.keyframe_points) != len(rows) for c in curves):
        return
    if any(len({k.co.x for k in row}) != 1 for row in rows):
        return
    rest = bone.bone.matrix_local.to_quaternion()
    for row in rows:
        f = row[0].co.x
        if angles[0][0] < f < angles[-1][0]:
            nod,turn = B.at(angles,f)
            delta = Quaternion((0,0,1),radians(turn)) @ Quaternion((1,0,0),radians(nod))
            q = Quaternion(tuple(k.co.y for k in row)) @ rest.inverted() @ delta @ rest
            for k,y in zip(row,q):
                k.co.y = y
    for fc in curves:
        fc.update()


def _face(arm, gaze, smile=None):
    # The eyelids travel with the eye. HumanKit uses 30 degrees vertically
    # and 40 horizontally for a unit of lid travel. Share each correction
    # with the lashes, teeth and tongue wherever those channels exist.
    if not arm:
        return
    for part in ('body','lashes','teeth','tongue'):
        obj = bpy.data.objects.get(arm.name+'.'+part)
        keys = getattr(obj.data,'shape_keys',None) if obj else None
        if not keys:
            continue
        channels = {k.path_from_id('value'):k.name for k in keys.key_blocks}
        for fc in craft.curves(keys):
            name = channels.get(fc.data_path,'')
            amount = next((v for k,v in (smile or {}).items() if name.startswith(k)),0.)
            if not (amount or name.startswith(('eyeLookDown','eyeLookInLeft','eyeLookOutRight'))):
                continue
            for pt in fc.keyframe_points:
                f = pt.co.x
                if amount:
                    envelope = B.ease(f,19,25) * (1-B.ease(f,29,39))
                    pt.co.y *= 1.-amount*envelope
                elif gaze and gaze[0][0] < f < gaze[-1][0]:
                    down,turn = B.at(gaze,f)
                    pt.co.y = min(1.,pt.co.y + (down/30 if 'Down' in name else -turn/40))
            fc.update()


def _support():
    """Roll the palm under the nursery plug. Slide the last two fingers out
    just before they would touch the dug lip, then open the hand to firm."""
    import sys
    hk=sys.modules.get('humankit')
    arm=bpy.data.objects.get('GREEN_Livia')
    if not arm or hk is None:
        return
    tracks=hk._goals(arm)['ch']
    if any(len(tracks.get(ch,()))!=B.N+2 for ch in ('hand_L','fingers_L')):
        return
    import region_green_act as act
    for f in range(35):
        g=B.gf(f)
        hand=dict(tracks['hand_L'][f][1])
        # Keep the distal pads about the same contact as the palm rolls.
        turn=Quaternion((0.,0.,1.),radians(-29+11*B.ease(g,95,113)))
        pivot=B.plug(g)+turn@Vector((-.066,.019,-.016))
        if 25 < f < 35:
            # Reuse the existing placement and press poses, with a later release.
            t=25+10*max(0.,(f-27.)/8.)
            prev,_=act.planting(g,'L')
            hold,fingers=act.planting(B.gf(t),'L')
            shift=hand['at']-prev['at']
            hold['at']+=shift+(B.plug(g)-B.plug(B.gf(t)))*(1.-B.ease(t,25,35))
            hold['elbow']=hand['elbow']
            hand=hold
        else:
            fingers=tracks['fingers_L'][f][1]
        s=1.-B.ease(f,25.5,28.75)
        q=Quaternion(turn@Vector((0,1,0)),radians(-7*s))
        hand['at']=pivot+q@(hand['at']-pivot)
        hand['fingers']=q@hand['fingers']
        hand['palm']=q@hand['palm']
        delta=dict(index=(-1.65,0,0,0),middle=(-2.65,0,0,0),ring=(-1.,0,0,0),
                   pinky=(8.,5.,3.,-23.5),thumb=(0.,0,0,0,0))
        digits={n:[u+s*v for u,v in zip(row,delta[n])] for n,row in fingers.items()}
        digits["pinky"][3]-=B.at([(22,0.),(25,5.),(26,8.),(27,12.),(28,0.)],f)[0]
        hk.key(arm,f,hand_L=hand,fingers_L=digits)
    hk.bake_keys(arm,0,B.N+1)


def _work():
    """Lean onto the brace, release, then draw the compost towards the plug.
    Each goal is baked into the gardener before adjusting her expression."""
    import sys
    from math import sin, cos
    arm = bpy.data.objects.get('GUESTS_W_YELLOW')
    hk = sys.modules.get('humankit')
    if arm is None or hk is None:
        return
    tracks = hk._goals(arm)['ch']
    if not all(len(tracks.get(k, ())) == B.N + 2 for k in ('hand_L','fingers_L','hand_R','fingers_R','bow','side')):
        return
    rake = [(14,-1.771,-3.800,.560, .52,   .14, -.235, .99),
            (16,-1.766,-3.798,.560, .50,   .13, -.240, 1.0),
            (19,-1.667,-3.857,.563, .46,   .06, -.195, .86),
            (21,-1.586,-3.961,.570, .505,   .04, -.052, .82),
            (22,-1.576,-3.982,.5574, .48,   .02, -.014, .80),
            (23,-1.580,-3.980,.5584, .42,   .01, -.015, .72),
            (24,-1.593,-3.937,.583, .27,  -.08, -.12, .58),
            (25,-1.615,-3.891,.577, .02,   .03, -.23, .36),
            (26,-1.640,-3.870,.5585,-.09,  .04, -.223, .37),
            (28,-1.705,-3.860,.562, .01,   .08, -.240, .55),
            (30,-1.766,-3.850,.564, .17,   .10, -.240, .49),
            (31,-1.793,-3.847,.562, .22,   .12, -.235, .21),
            (32,-1.817,-3.841,.554, .27,   .14, -.235, .06),
            (33,-1.835,-3.825,.555, .27,   .14, -.235, .09)]
    for f in range(B.N+2):
        kw={}
        def field(k):
            return tracks[k][f][1]
        def blend(old,new,t):
            return {n:[v+t*(w-v) for v,w in zip(row,new[n])] for n,row in old.items()}
        w=1.-B.ease(f,29,34)
        if w>0:
            alpha = radians(-19.)
            hand = dict(field('hand_R'))
            hand['at']=Vector(hand['at'])-Vector((0.,0.,.00132*w))
            hand['fingers']=Vector(hand['fingers']).lerp(Vector((sin(alpha),cos(alpha),0.)),w)
            load=B.at([(5,.26),(15,.55),(19,.98),(23,.21),(27,.98),(29,.73),(33,0.)], f)[0]
            # Let the index pad roll back in and the outer fingers trail.
            angles=dict(index=[10+4*load,44+10*load,28+5*load,2.5],
                        middle=[8,41+6*load,26,1.25],
                        ring=[13,34+3*load,17,-2.0],
                        pinky=[11,22,12,-13],thumb=[-24,-6,15,5,4])
            kw.update(hand_R=hand,fingers_R=blend(hk._finger_angles(field('fingers_R')),angles,w))
        w=B.ease(f,14,17)*(1.-B.ease(f,31,33))
        if w>0:
            x,y,z,dirx,a,b,fold=B.at(rake,f)
            hand=dict(field('hand_L'))
            for k,goal in (('at',(x,y,z)),('fingers',(dirx,1,b)),('palm',(a,b,-1))):
                hand[k]=Vector(hand[k]).lerp(Vector(goal),w)
            grip=B.ease(f,19,22)*(1.-B.ease(f,23,26))
            plant=B.ease(f,22,26)*(1.-B.ease(f,26,29))
            angles=dict(index=[5+6*fold,10+12*fold,5+4*fold,1],
                        middle=[-4+8*fold,10+19*fold,6+6*fold,1.2],
                        ring=[-1+8*fold,10+19*fold,8+7*fold,0],
                        pinky=[3+8*fold+7*plant,14+8*fold+4*plant,11,-3.5],
                        thumb=[-3-9*plant,-6-6*plant,14,6,7])
            hold=dict(index=[10,16,6,2],middle=[11,19,8,0],ring=[9,23,11,-.5],
                        pinky=[18,19,10,-5],thumb=[-25,-8,15,2,3])
            kw.update(hand_L=hand,fingers_L=blend(hk._finger_angles(field('fingers_L')),blend(angles,hold,grip),w))
            # Pass the weight to the supporting arm as the other hand lifts.
            kw['side']=field('side')-B.at([(17,0.),(21,1.75),(25,5.85),(27,5.25),(30,2.),(33,0.)],f)[0]
            kw['bow']=field('bow')+B.at([(18,0),(21,1.),(23,1.),(26,4.),(28,3.),(31,1.5),(33,0.)],f)[0]
        if 16 < f < 35:
            # Acknowledge her neighbour, then lead the head down to the root with the eyes.
            target=Vector(B.plug(B.gf(f))) + Vector((0.,0., B.at([(21,.35),(24,.29),(26,.18),(29,.07),(32,.0)], f)[0]))
            v=B.ease(f,21,26)*(1.-B.ease(f,29,34))
            kw["look"]=Vector(field("look")).lerp(target,v)
            yaw,pitch,tilt=field("head")
            kw["head"]=(yaw+B.at([(17,0),(21,3),(24,8),(26,6),(29,3),(32,0)],f)[0],pitch-3*v,tilt-4*v)
        if kw:
            hk.key(arm, f, **kw)
    hk.bake_keys(arm,0,B.N+1)


def _glance():
    # Look across to her neighbour, then follow the plug down with the smile.
    # Preserve the palm targets, the existing blinks and the last look at the tree.
    yellow = bpy.data.objects.get('GUESTS_W_YELLOW')
    green = bpy.data.objects.get('GREEN_Livia')
    _incline(green,'head',[(6,0.,0.),(16,-1.,0.),(23,-5.,-1.),(26,-7.,-1.),
                           (30,-6.,0.),(35,0.,0.)])
    # The yellow gardener already tracks the plug with the baked eye rig.
    g = [(12,0.,0.),(19,2.,-2.),(26,4.,-3.),(30,3.,-5.),(34,0.,0.)]
    for eye in ('eye.L','eye.R'):
        _incline(green,eye,g)
    _face(green,g)
    # Keep the lift in the cheeks, relax the corners of the mouth.
    _face(yellow,None,dict(mouthSmileLeft=.49,mouthSmileRight=.54,mouthDimple=.42,
                        mouthUpperUp=.82,mouthLowerDown=.85,jawOpen=.91,
                        browInnerUp=.35,eyeSquint=.50,eyeBlink=.55))


def _features():
    # Balance the lip and eye maps in the reflected light below the brow.
    # Only change the existing printed colours, keep the clear coat.
    lips=bpy.data.materials.get('GUESTS_W_YELLOW.lips')
    eyes=bpy.data.materials.get('GUESTS_W_YELLOW.eyeball')
    if lips:
        for n in lips.node_tree.nodes:
            if n.type=='MIX_RGB' and n.blend_type=='MULTIPLY' and not n.inputs[2].is_linked:
                pigment=n.inputs[2]
                if abs(pigment.default_value[0]-1.15)<.005:
                    pigment.default_value=(1.,.731,.676,1.)
                if abs(pigment.default_value[0]-1.28)<.005:
                    pigment.default_value=(1.17,1.14,1.12,1.)
    if eyes:
        for n in eyes.node_tree.nodes:
            if n.type=='HUE_SAT' and not n.inputs['Value'].is_linked:
                n.inputs['Value'].default_value=1.02


def _spring():
    # Carry the lateral flex already on the shoot a little farther as she
    # tips the plug. Open a gap under each chin in turn. Yield 0 is the
    # builder's X bend, 16 mm per unit at the tip and zero at the root.
    # Both halves have to bend together. Keep all the free rebound on landing.
    curves = []
    for name in ('GARDEN_seedling_stem','GARDEN_seedling_leaves'):
        obj = bpy.data.objects.get(name)
        keys = getattr(obj.data, 'shape_keys', None) if obj else None
        if not keys or not keys.key_blocks.get('Yield 0'):
            return
        path = keys.key_blocks['Yield 0'].path_from_id('value')
        fc = next((c for c in craft.curves(keys) if c.data_path == path), None)
        if fc is None:
            return
        curves.append(fc)
        bow=keys.key_blocks['Bow above grip'].path_from_id('value')
        for curve in craft.curves(keys):
            if curve.data_path==bow:
                for k in curve.keyframe_points:
                    k.co.y*=1.155
                curve.update()
    # Ease upright by 30. The index finger rolls inward just before then.
    lean = [(1,.08),(9,.35),(12,.28),(17,.56),(20,.91),
            (25,-.64),(27,-.38),(30,.03),(33,-.19),(36,-.87),(40,-1.51),(52,-1.47)]
    for fc in curves:
        for point in fc.keyframe_points:
            point.co.y += B.at(lean,point.co.x)[0]
        fc.update()


def apply():
    import shot_s2_castgreen
    shot_s2_castgreen.apply()
    scene = bpy.context.scene
    _camera(scene.camera)
    _light(scene)
    _cotto()
    import shot_s2_hill
    shot_s2_hill.build()
    import shot_s2_plant, shot_s2_wardrobe, shot_s2_leaves
    shot_s2_wardrobe.apply()
    shot_s2_plant.seedling()
    _spring()
    _work()
    _support()
    import shot_s2_stance,sys
    shot_s2_stance.apply(sys.modules.get("humankit"))
    _earth()
    shot_s2_leaves.bough(_CRANE,_return)
    _shade()
    _foreground()
    _glance()
    _features()
    samples = scene.cycles.samples
    filmlook.quality(scene,'medium',threshold=.028)
    scene.cycles.samples = samples
    # Preserve the green bottle's transmission path. The two broad
    # returns model the main bounce from the sky-lit lime and terrace.
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 1
    scene.cycles.transmission_bounces = 5
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.glossy_bounces = 3
    filmlook.motion_blur(scene,shutter=.5)
    # Retain the same grain distribution and phase on the shared end frames.
    grain=scene.node_tree.nodes.get('FILM_lens_grain') if scene.use_nodes else None
    if grain:
        for frame,gain in ((7,1.),(16,.77),(38,.77),(46,1.)):
            grain.inputs[0].default_value=gain
            grain.inputs[0].keyframe_insert('default_value',frame=frame)
    scene.frame_set(scene.frame_current)
