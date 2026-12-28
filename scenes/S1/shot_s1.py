"""One flight • S1, 24 Hz. World-space flight and the pilot's look are independent.

All crossings share the same map and clock. The opening takes a curved
line inside the camera boundary. The bake includes both shutter handles.
"""
import base

def _flock(scene):
    # Give the free birds the downwind component of the channel breeze.
    # Preserve all six wet launches. The new group is solved separately.
    import craft
    for ob in scene.objects:
        if not (ob.name.startswith('EGRET_') and ob.name.endswith('_Breast')):
            continue
        i=int(ob.name.split('_')[1][-3:])
        start=max(547,base.ROOST[i][0]+4,571 if i>=115 else 0)
        distance=5.78 if i==9 else (7.39 if i==4 else 7.04)
        for fc in craft.curves(ob):
            if fc.data_path=='location' and fc.array_index==1:
                for pt in fc.keyframe_points:
                    pt.co.y -= distance*base.ease((pt.co.x-start)/47.)
                fc.update()


def _bounce(scene, name, pos, target, w, h, power, color):
    """Broad return from a sunlit bank. No second glint on the river."""
    import bpy
    from mathutils import Vector
    lamp = bpy.data.lights.new('S1_'+name, 'AREA')
    ob = bpy.data.objects.new(lamp.name, lamp)
    scene.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = w,h
    lamp.energy = power
    lamp.color = color
    lamp.cycles.max_bounces = 1
    ob.visible_glossy = ob.visible_transmission = ob.visible_volume_scatter = False
    return ob

def _morning(scene):
    import bpy
    sun = bpy.data.objects.get('LOOK_Morning')
    if sun and sun.type == 'LIGHT':
        # Broad daylight, raking light off the eastern faces. One solar disc.
        sun.data.energy = 5.24
        sun.data.color = (1.,.844,.687)
    # Sunlit shallows return a little warm light into the helmsman's
    # white wrap and the backs of the hands on the starboard sweep.
    return_light = _bounce(scene,'Sand return',(257,-292,-25.1),(268,-287.7,-26.5),
                           11,5.4,192,(1.,.938,.848))
    sail=bpy.data.collections.get('SAIL')
    if sail:
        return_light.light_linking.receiver_collection=sail
    # Diffuse return off the broad sunlit apron. This source is almost
    # horizontal. The risers can see it, the tops of the steps cannot.
    ridge=bpy.data.collections.get('RIDGE')
    if ridge:
        sand=_bounce(scene,'South apron',(9.,-223.,1.85),(8.,-213.,200.),
                     334.,189.,315000.,(1.,.939,.849))
        sand.visible_camera=False
        sand.light_linking.receiver_collection=ridge
    # Small reflection of the light northern sky in the shaded cornea.
    # Leave the water and the plateau lit by the original sky alone.
    birds = bpy.data.collections.get('FALCON')
    if birds:
        sky = _bounce(scene,'North sky',(154,-136,33),(161,-172,26),3.3,3.3,2460,(.89,.95,1.))
        sky.data.shape = 'DISK'
        sky.light_linking.receiver_collection = birds
        sky.visible_glossy = True

def apply():
    import bpy, camlike, filmlook
    from flora import scatter
    scene = bpy.context.scene
    import shot_s1_flight as flight, shot_s1_lanners as lanners
    import shot_s1_forelands as forelands, shot_s1_flush as flush
    import shot_s1_stone as stone, shot_s1_morning as morning
    import shot_s1_current as current, shot_s1_beds as beds
    _flock(scene)
    flush.bake(scene)
    flush.stagger(scene)
    _loft(scene)
    lanners.bake(scene)
    flight.write_camera(scene)
    _morning(scene)
    _surfaces()
    stone.apply()
    beds.apply()
    forelands.build()
    morning.apply(scene)
    current.apply(scene)
    lanners.mantle(scene)
    samples = scene.cycles.samples
    filmlook.quality(scene, 'wide', threshold=.0305)
    scene.cycles.samples = samples
    rec = camlike.apply(scene, scene.camera, 'action', lens_mm=base.LENS_MM,
        shutter=base.SHUTTER, light='sun', nd=4.5,
        exposure=dict(bias=.39, dead=.056, step=1/96, tau_bright=.38, tau_dark=.82),
        process=dict(contrast=1.14, saturation=1.055, sharpen=.32, lift=.278,
                     noise=.008, floor=.00075, fringe=.86, shoulder=.64))
    morning.trim(scene)
    print('S1', rec['say'])
    scene.frame_set(scene.frame_current)
    fields = scatter.fields(scene)
    if fields:
        scatter.keep(fields,scene.camera)
        scatter.check(scene.camera, of=fields)

def _loft(scene):
    """Slightly different recoveries as the pigeons bank down to the river."""
    import craft, math
    from mathutils import Quaternion
    for ob in scene.objects:
        if not ob.name.startswith("MOTION_Loft "):continue
        idx=int(ob.name.split()[-1])
        # The little group is confined to the passage above the village.
        # Both visibility keys fall behind the pilot or well above the gate.
        ob.hide_render=True
        if idx not in (0,1,3,6,9):continue
        for f,h in ((0,True),(255,False),(490,True)):
            ob.hide_render=h
            ob.keyframe_insert('hide_render',frame=f)
        angle=(17,-13,6,-21,11,-5,27,-16,9,5,-13)[idx%11]
        keys=sorted([fc for fc in craft.curves(ob) if fc.data_path=='rotation_quaternion'],
                    key=lambda fc:fc.array_index)
        if len(keys)!=4:continue
        for pts in zip(*(fc.keyframe_points for fc in keys)):
            f=pts[0].co.x
            w=base.ease((f-311-idx)/23)*base.ease((380+idx-f)/31)
            if not w:continue
            q=Quaternion(tuple(pt.co.y for pt in pts))
            q @= Quaternion((0,1,0),math.radians(w*angle))
            for pt,a in zip(pts,q):pt.co.y=a
        for fc in keys:fc.update()

def _surfaces():
    import bpy
    # Retain the different grey webs and the fine bars. Limit the narrow
    # peaks on the raised shafts and the pale outlines on each covert.
    for name,spec in (('Contour',.245),('Remiges',.28),('Rachis',.20)):
        mat=bpy.data.materials.get('FALCON_'+name)
        if not mat or not mat.use_nodes:continue
        for n in mat.node_tree.nodes:
            if n.type=='BSDF_PRINCIPLED':
                n.inputs['Specular IOR Level'].default_value=spec
                if name=='Remiges':n.inputs['Sheen Weight'].default_value=.057
            elif n.label=='Buff tips' and n.type=='MIX_RGB':
                n.inputs[2].default_value=(.429,.307,.196,1)
            elif n.type=='BUMP':
                n.inputs['Strength'].default_value=.52
    # Reduce the blur lobe at grazing angles, leaving the moving wave
    # normals to break up the inverted palms. Keep the lee wave strength.
    river=bpy.data.materials.get('RIVER_Fresh water')
    if river:
        for n in river.node_tree.nodes:
            if n.type=='MAP_RANGE' and abs(n.inputs[4].default_value-.115)<1e-5:
                n.inputs[4].default_value=.063
            if n.type=='VECT_MATH' and n.operation=='SCALE':
                s=n.inputs['Scale']
                if not s.is_linked and any(abs(s.default_value-a*8)<1.e-6 for a in (.0179,.0128,.0078)):
                    s.default_value*=1.09
    import shot_s1_marsh
    shot_s1_marsh.crowns()
    if river:_lee(river.node_tree)

def _lee(nt):
    """The long bars beyond the bend break the fetch into short sheltered
    reaches. Attenuate the long waves here, not the wake or toe impulses."""
    water=next((n for n in nt.nodes if n.label=='Air / water interface'),None)
    if water is None:return
    norm=water.inputs['Normal'].links[0].from_node
    summed=norm.inputs[0].links[0].from_node
    base_normal=summed.inputs[0].links[0].from_node
    drift=base_normal.inputs[1]
    if base_normal.type!='VECT_MATH' or base_normal.operation!='ADD':return
    position=next(n for n in nt.nodes if n.type=='NEW_GEOMETRY').outputs['Position']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(position,sep.inputs[0])
    lee=nt.nodes.new('ShaderNodeMapRange')
    lee.label='Sheltered braids'
    lee.interpolation_type='SMOOTHSTEP'
    lee.clamp=True
    nt.links.new(sep.outputs['Y'],lee.inputs[0])
    for i,v in enumerate((-532.,-408.,.314,1.),1):
        lee.inputs[i].default_value=v
    slope=nt.nodes.new('ShaderNodeVectorMath')
    slope.operation='SCALE'
    nt.links.new(drift.links[0].from_socket,slope.inputs[0])
    nt.links.new(lee.outputs[0],slope.inputs['Scale'])
    nt.links.new(slope.outputs[0],drift)
