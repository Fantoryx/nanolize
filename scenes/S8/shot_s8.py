"""S8, The first piece. Local frames with handles for the shared turn."""
import math
import numpy as np
import base as B

# Reference move for the locked iris and handheld layer. Keep the old
# focal lengths here as tremble uses them for the angular scale. The new
# camera move and focus pull are in shot_s8_stage.camera.
_MARKS = [
    (  7, *B.camera_at(611)),
    ( 12, -5.8610, -0.6460, 1.2420, -175.855,   1.960, 37.27, 1.762,  5.53),
    ( 18, -5.9670, -0.6650, 1.2490, -178.100,   0.215, 37.75, 1.721,  5.88),
    # Cross to the west as the smaller thumbs close on the rim.
    ( 25, -6.0410, -0.7481, 1.2920, -180.820,  -4.810, 40.23, 1.553,  5.85),
    ( 34, -6.2420, -0.8640, 1.3120, -184.320, -10.440, 43.50, 1.425,  6.31),
    ( 41, -6.3810, -0.8730, 1.2500, -186.120,  -8.350, 44.91, 1.364,  6.80),
    ( 49, -6.5290, -0.8680, 1.1390, -188.110,  -5.190, 45.49, 1.270,  8.42),
    ( 58, -6.6071, -0.8783, 1.0590, -188.680,  -2.953, 45.06, 1.189, 10.45),
    # Catch the knock and keep the foot in frame through the pinch.
    ( 63, -6.6181, -0.8944, 1.0290, -189.140,  -2.030, 44.34, 1.146, 10.66),
    ( 70, -6.5792, -0.9158, 1.0060, -187.130,  -0.200, 42.50, 1.114, 10.33),
    ( 78, -6.5100, -0.9410, 1.0060, -181.120,  -0.200, 40.71, 1.040,  9.67),
    ( 85, -6.4626, -0.9778, 1.0140, -177.600,  -0.715, 39.28, 0.979,  8.80),
    ( 88, -6.4416, -1.0127, 1.0150, -177.100,  -0.350, 39.35, 0.972,  8.25),
    # Hold the original aperture through the last look.
    ( 91, -6.4265, -1.0650, 1.0160, -177.280,   1.780, 41.10, 1.063,  7.40),
    ( 95, -6.4138, -1.1349, 1.0190, -178.150,   4.790, 45.20, 1.142,  6.54),
    ( 99, -6.4068, -1.1910, 1.0210, -178.640,   5.910, 47.97, 1.090,  6.57),
    (104, -6.3990, -1.2440, 1.0220, -177.950,   6.830, 50.12, 1.004,  7.40),
    (111, -6.3890, -1.2810, 1.0230, -176.990,   7.650, 52.07, 0.970,  8.85),
    (119, -6.3860, -1.2940, 1.0230, -176.520,   7.810, 53.16, 0.964,  9.69),
]

def _curvatures():
    """Second derivatives for one C2 spline. Match incoming velocity at f7."""
    rows = np.array(_MARKS)
    h = np.diff(rows[:, 0])
    sec = np.diff(rows[:, 1:], axis=0) / h[:, None]
    start = (np.array(B.camera_at(611.01)) - np.array(B.camera_at(610.99))) * 50
    A = np.diag(2 * np.r_[h[0], h[1:] + h[:-1], h[-1]])
    A += np.diag(h, 1) + np.diag(h, -1)
    rhs = 6 * np.vstack((sec[0] - start, np.diff(sec, axis=0), np.zeros_like(start)))
    return rows, np.linalg.solve(A, rhs)

_ROWS, _D2 = _curvatures()

def rail(f):
    if f <= 7:
        return B.camera_at(604 + f)
    i = next(i for i in range(len(_ROWS)-1) if f <= _ROWS[i+1, 0])
    a, b = _ROWS[i:i+2]
    h = b[0] - a[0]
    u = (f-a[0])/h
    v = 1-u
    return v*a[1:] + u*b[1:] + h*h/6 * ((v**3-v)*_D2[i] + (u**3-u)*_D2[i+1])

# Bake the rail and the lighting into ordinary F-curves.
import bpy
from mathutils import Vector
import filmlook
import tremble


def _camera(scene):
    cam = scene.camera
    data = cam.data
    for f in range(8, 119):
        x,y,z,b,p,l,d,n = rail(f)
        cam.location = (x,y,z)
        cam.rotation_euler = (math.radians(90+p),0,math.radians(-b))
        data.lens = l
        data.dof.focus_distance = d
        # Once the platter is close, allow the extra stop of depth to
        # read the pear and his downward gaze in the same exposure.
        dof = filmlook.dof(cam, 'medium' if f < 46 else 'close', fstop=n)
        for prop in ('location', 'rotation_euler'):
            cam.keyframe_insert(data_path=prop, frame=f)
        for prop in ('lens', 'dof.focus_distance', 'dof.aperture_fstop'):
            data.keyframe_insert(data_path=prop, frame=f)
        if f in (35,58,85,96,116):
            print('S8', f, dof)
    B.linear(cam)
    B.linear(data)
    # Keep the hand-held camera motion and its settling envelope.
    import craft
    if not any(c.data_path.startswith('delta_') for c in craft.curves(cam)):
        move = tremble.bake(cam, frames=116, seed=514, preset='handheld',
                            peak_px=5.5, envelope=lambda t: B.ease(t,7,26)*(1-.48*B.ease(t,85,116)))
        print('S8', move['say'])


def _west_net(scene):
    """Feather the low sunlight on Salvo as his head bows past the west wall."""
    y,z=np.meshgrid(np.linspace(-3.13,-2.33,49),np.linspace(1.7,2.29,37))
    q=((y+2.748)/.19)**2+((z-2.003+.28*(y+2.748))/.131)**2
    mesh=bpy.data.meshes.new('S8_West net')
    verts=np.stack([np.full_like(y,-8.25),y,z],2).reshape(-1,3)
    row=y.shape[1]
    i=np.arange(y.size).reshape(y.shape)[:-1,:-1].ravel()
    mesh.from_pydata(verts.tolist(),[],np.stack((i,i+1,i+row+1,i+row),1).tolist())
    mesh.update()
    att=mesh.attributes.new('S8_shade','FLOAT','POINT')
    att.data.foreach_set('value',np.float32(np.exp(-q**1.65)).ravel())
    net=bpy.data.objects.new(mesh.name,mesh)
    scene.collection.objects.link(net)
    net.visible_camera=net.visible_glossy=net.visible_diffuse=False
    net.visible_transmission=net.visible_volume_scatter=False
    mat=bpy.data.materials.new(mesh.name)
    mesh.materials.append(mat)
    mat.use_nodes=True
    t=mat.node_tree
    t.nodes.clear()
    a=t.nodes.new('ShaderNodeAttribute')
    a.attribute_name=att.name
    shade=t.nodes.new('ShaderNodeMixRGB')
    t.links.new(a.outputs['Fac'],shade.inputs[0])
    shade.inputs[1].default_value=(1.,1.,1.,1.)
    for f,rgb in [(27,(.31,.40,.54,1.)),(40,(1.,1.,1.,1.))]:
        shade.inputs[2].default_value=rgb
        shade.inputs[2].keyframe_insert('default_value',frame=f)
    bs=t.nodes.new('ShaderNodeBsdfTransparent')
    t.links.new(shade.outputs[0],bs.inputs[0])
    t.links.new(bs.outputs[0],t.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    for f in (40,41):
        net.hide_render=f==41
        net.keyframe_insert('hide_render',frame=f)


def _lighting(scene):
    """Low sun from the west. Broad returns from the lime wall and table."""
    def cue(item, prop, start, end, until=41):
        for t in (7, until):
            setattr(item, prop, start if t==7 else end)
            item.keyframe_insert(data_path=prop, frame=t)

    def bounce(name, pos, aim, width, height, color, power, spec=False):
        data = bpy.data.lights.new('S8_'+name, 'AREA')
        ob = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        data.shape = 'ELLIPSE'
        data.size, data.size_y = width, height
        data.color = color
        data.cycles.max_bounces = 0 if spec else 1
        if spec:
            ob.visible_diffuse = ob.visible_volume_scatter = False
        else:
            ob.visible_glossy = False
        cue(data,'energy',0,power)

    vs = scene.view_settings
    cue(vs,'exposure',vs.exposure,vs.exposure-.49)
    # De-emphasize reflections of distant panes. Save one for where he looks.
    # Keep S7's return ratios, allowing for the stronger skylight here.
    _west_net(scene)
    incoming={lamp:k*.41 for lamp,k in
              {'Enamel':.60, 'Lime':.34, 'West_lime':.40, 'Clay':.84}.items()}
    for light,k in {'Sun':.90,'Jug':.045,'Casement':.063,'Window':.066,'Enamel':.44,
                    'Balcony':.22,'West_lime':.63,'Clay':.53,'Lime':.74}.items():
        ob = bpy.data.objects.get('LOOK_'+light)
        if ob and ob.type == 'LIGHT':
            cue(ob.data,'energy',ob.data.energy*incoming.get(light,1.),ob.data.energy*k,24)

    bounce('Open_loggia', (-5.79,-1.59,1.85), (-6.56,-2.26,1.15),
           1.09,.84,(.49,.735,1.),8.85)
    bounce('Porcelain', (-6.06,-1.522,.936), (-6.54,-2.16,1.17),
           .61,.26,(.67,.819,1.),2.43)
    bounce('Honey', (-7.244,-2.71,1.82), (-6.5,-2.24,1.16),
           .81,.69,(1.,.68,.328),15.6)
    bounce('Plaster', (-7.26,-1.83,1.22), (-6.55,-2.24,1.097),
           .89,.64,(1.,.793,.651),2.76)
    bounce('Glaze', (-6.165,-1.73,.874), (-6.52,-2.2,1.17),
           .143,.073,(1.,.912,.829),.89,True)
    bounce('Shutter_glass', (-5.27,-1.51,1.88), (-6.56,-2.25,1.15),
           .17,.22,(1.,.928,.82),1.74,True)


def _relief():
    from region_boy_tools import Graph, vertex_field
    from region_boy_skin import soft
    from region_boy_cast import hk
    body=bpy.data.objects['BOY_Luca.body']
    g=Graph(body.data.materials[0])
    x,y,z=(hk._np_co(body.data)*1000).T
    # Facial skin, tapering out past the edge of the cheekbone.
    patch=soft((-y-48)/36)*soft((z-1122)/35)*soft((1241-z)/21)
    # The heaviest grit lodges beside the joints. Rub off some on the
    # raised surface, where he has been moving his hands over the wood.
    grain=body.data.attributes['BOY_roll']
    a=np.empty((len(grain.data),3),'f')
    grain.data.foreach_get('vector',a.ravel())
    a[:,1]*=1.-soft((x-90)/100)*(.105+.17*a[:,2])
    grain.data.foreach_set('vector',a.ravel())
    # Warm transmission through the thin rim and lobe.
    ear=soft((abs(x)-61)/10)*soft((26-abs(y+42))/12)*soft((36-abs(z-1185))/12)
    vertex_field(body,'BOY_S8_detail',np.stack([patch,ear,np.zeros_like(ear)],1))
    face=g.xyz(g.attr('BOY_S8_detail'))[0]
    # Shorter scattering length over the fine features. Let the film of
    # moisture under his eyes and at his nose break up the diffuse return.
    g.set('Subsurface Scale',g.mul(g.old('Subsurface Scale'),g.mad(face,-.10,1.)))
    sheen=g.xyz(g.attr('BOY_malar'))[2]
    g.set('Coat Weight',g.mad(sheen,.087,g.old('Coat Weight')))
    for n in list(g.nt.nodes):
        if n.type!='BUMP':continue
        feed=n.inputs['Height'].links[0].from_node
        dist=n.inputs['Distance']
        if feed.type in ('TEX_VORONOI','TEX_NOISE','RGBTOBW') or abs(dist.default_value-.00051)<1.e-6:
            h=dist.default_value
            g.put(dist,g.mad(face,h*.35,h))

    # Restrict shadow transmission to skin faces bordering the shell.
    # Leave the rest of the boy opaque for the shadow pass.
    slot=len(body.data.materials)
    thin=g.m.copy()
    thin.name='BOY_Luca.ear'
    body.data.materials.append(thin)
    for poly in body.data.polygons:
        if poly.material_index==0 and any(ear[i]>.001 for i in poly.vertices):
            poly.material_index=slot
    g=Graph(thin)
    return g,g.xyz(g.attr('BOY_S8_detail'))[1]

def _ear(g,pinna):
    old=g.p.outputs[0]
    target=[l.to_socket for l in list(old.links)]
    through=g.node('BsdfTransparent')
    g.put(through.inputs[0],(1.,.865,.57,1.))
    thin=g.node('MixShader')
    thin.label='Through the shell of the ear'
    g.put(thin.inputs[0],g.mul(g.node('LightPath').outputs['Is Shadow Ray'],g.mul(pinna,.035)))
    g.put(thin.inputs[1],old)
    g.put(thin.inputs[2],through.outputs[0])
    for socket in target:g.put(socket,thin.outputs[0])

    # Section 5 of the S8 fit notes. The very low sun draws a ruler-
    # straight line below the lobe even with the ear opaque. Widen its
    # penumbra on Luca's skin, keeping exactly one source per receiver.
    # The linked copy shares the original direction and energy curve.
    sun=bpy.data.objects.get('LOOK_Sun')
    if sun:
        shell=sun.copy()
        shell.name='S8_Ear penumbra'
        shell.data=sun.data.copy()
        shell.data.name=shell.name
        shell.data.angle=math.radians(5.)
        sun.users_collection[0].objects.link(shell)
        for lamp,mode in ((sun,'EXCLUDE'),(shell,'INCLUDE')):
            receivers=bpy.data.collections.new('S8_Ear '+mode.lower())
            receivers.objects.link(bpy.data.objects['BOY_Luca.body'])
            receivers.collection_objects[0].light_linking.link_state=mode
            lamp.light_linking.receiver_collection=receivers

def _fit_boy(arm):
    from region_boy_pressure import pads
    from region_boy_cast import hk
    from region_boy_skin import soft, reshape
    body=hk.parts(arm)['body']

    # Tuck just the far lobule behind the jaw. Work in rest coordinates
    # so the contour follows his head at every instant of the turn.
    x,y,z=(hk._np_co(body.data)*1000).T
    lobe=soft((-x-61)/10)*soft((1181-z)/17)*soft((z-1137)/14)*soft((27-abs(y+42))/12)
    reshape(body,lobe[:,None]*np.array([.005,.002,.002]))

    # Replace the field in situ. It must see the new meridian of the fruit,
    # the subdivided fingertips, and the same board as the original solve.
    mods=body.modifiers
    index=mods.find('Soft fingertips')
    if index>=0:
        original=mods[index].node_group
        mods.remove(mods[index])
        if not original.users:
            bpy.data.node_groups.remove(original)
        pads(arm)
        if index!=len(mods)-1:
            mods.move(len(mods)-1,index)

def apply():
    import shot_s8_castboy, shot_s8_castpear, shot_s8_castbald
    import shot_s8_evening
    shot_s8_castboy.apply()
    shot_s8_castpear.apply()
    scene = bpy.context.scene
    samples = scene.cycles.samples
    filmlook.quality(scene,'medium',threshold=.028)
    scene.cycles.samples = samples
    filmlook.motion_blur(scene,shutter=.5)
    _camera(scene)
    _lighting(scene)
    if bpy.data.objects.get('BOY_Luca'):
        _fit_boy(bpy.data.objects['BOY_Luca'])
        _ear(*_relief())
    shot_s8_evening.apply(scene)
    stage(scene)
    shot_s8_castbald.apply()
    shot_s8_evening.camera_air_and_focus(scene)

def stage(scene,debug=False):
    import shot_s8_stage as blocking
    import shot_s8_cast as cast
    blocking.camera(scene.camera)
    blocking.lighting()
    blocking.crumbs()
    blocking.material()
    blocking.rekey()
    result={}
    for name in ['BOY_Luca','BALD_Salvo']:
        actor=bpy.data.objects.get(name)
        if actor:
            result[name]=cast.bake(actor,name=='BOY_Luca',debug)
    if 'BOY_Luca' in result:
        blocking.pressure(bpy.data.objects['BOY_Luca.body'])
    scene.frame_set(scene.frame_current)
    return result
