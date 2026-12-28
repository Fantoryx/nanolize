"""Shared supper specifications, sections 2, 4, 5 and 8."""
from math import radians, degrees, asin, isclose
import bpy
import numpy as np
from region_fruit_tools import Shader, rgb


def shader(nt):
    s=Shader.__new__(Shader)
    s.nt=nt
    return s


def multiply(mat, factor):
    s=shader(mat.node_tree)
    bs=next(n for n in s.nt.nodes if n.type=='BSDF_PRINCIPLED')
    col=bs.inputs['Base Color']
    if col.links:
        out=s.vec('MULTIPLY',col.links[0].from_socket,factor)
        s.nt.links.new(out,col)
    else:
        col.default_value=(*(a*b for a,b in zip(col.default_value,factor)),1.)


def color_stops(nt, positions, dyes):
    ramp=next(n.color_ramp for n in nt.nodes if n.type=='VALTORGB' and
              [round(e.position,3) for e in n.color_ramp.elements]==positions)
    for e,h in zip(ramp.elements, dyes.split()):
        e.color=rgb(h)


def dye(nt, old, new):
    changes=dict(zip(old.split(),new.split()))
    for n in nt.nodes:
        if n.type not in ('MIX_RGB','MIX'):continue
        for socket in n.inputs:
            if socket.type!='RGBA' or socket.is_linked:continue
            for a,b in list(changes.items()):
                if np.allclose(socket.default_value[:3],rgb(a)[:3],atol=1e-5):
                    socket.default_value=rgb(b)
                    del changes[a]
                    break
    if changes:raise ValueError((nt.name,changes))


def interval(nt, a, b):
    return next(n for n in nt.nodes if n.type=='MAP_RANGE' and
                abs(n.inputs[1].default_value-a)<.00001 and abs(n.inputs[2].default_value-b)<.00001)


def sea_air(sc):
    """Sample the finished camera, including its small handheld motion."""
    import craft
    nt=sc.node_tree
    if not nt or 'LOOK_Sea_air' not in nt.nodes:
        return
    gain=nt.nodes['LOOK_Sea_air'].inputs[1]
    # Link the actual keyed camera into a temporary scene so sampling
    # it doesn't also evaluate every strand of hair 136 times.
    sample=bpy.data.scenes.new('S7_Tilt')
    try:
        sample.collection.objects.link(sc.camera)
        sample.camera=sc.camera
        sample.frame_start,sample.frame_end=sc.frame_start,sc.frame_end
        sample.render.fps,sample.render.fps_base=sc.render.fps,sc.render.fps_base
        layer=sample.view_layers[0]
        for f in range(sc.frame_start-1,sc.frame_end+2):
            sample.frame_set(f)
            layer.update()
            cam=sc.camera.evaluated_get(layer.depsgraph)
            up=-cam.matrix_world.col[2].normalized().z
            tilt=degrees(asin(max(-1.,min(1.,up))))
            gain.default_value=.35-.23*min(1.,max(0.,tilt)/16.5)
            gain.keyframe_insert('default_value',frame=f)
    finally:
        bpy.data.scenes.remove(sample)
    path=gain.path_from_id('default_value')
    for curve in craft.curves(nt):
        if curve.data_path==path:
            for key in curve.keyframe_points:
                key.interpolation='LINEAR'


def sunset(sc):
    s=shader(sc.world.node_tree)
    n=s.nt.nodes
    if 'LOOK_Open_violet' in n:
        n['LOOK_Open_violet'].inputs[1].default_value=(.045,.040,.085)
        n['LOOK_Stretch'].inputs[1].default_value=(1.47,.40,.92)
        n['LOOK_Cirrus'].inputs['Detail'].default_value=2.
        n['LOOK_Cirrus'].inputs['Roughness'].default_value=.45
        n['LOOK_Fibres'].inputs[1].default_value=.46
        n['LOOK_Fibres'].inputs[2].default_value=.80
        ice=n['LOOK_Lit_ice']
        ice.inputs[2].default_value=(1.25,.86,.52,1)
        rays=n['LOOK_Direct_view'].outputs
        view=s.calc('MAXIMUM',rays['Is Camera Ray'],rays['Is Glossy Ray'])
        glow=s.calc('POWER',n['LOOK_Gold_air'].outputs[0],3.)
        sun=s.mul(s.add(glow,n['LOOK_Long_cloud'].outputs[0]),view)
        west=s.mix(ice.outputs[0],(2.8,1.4,.25,1.),sun,'ADD')
        west.node.use_clamp=False
        west.node.name='S7_Apricot'
        s.nt.links.new(west,n['LOOK_Sky'].inputs[0])
    if sc.node_tree and 'LOOK_Horizon' in sc.node_tree.nodes:
        sc.node_tree.nodes['LOOK_Horizon'].inputs[2].default_value=(.86,.58,.50,1)
    for ob in sc.objects:
        if ob.name.startswith('MOTION_Bay gull'):ob.hide_render=True
    mats=bpy.data.materials
    for name in ('ROOF_limewash','ROOF_limestone coping'):
        if name in mats:multiply(mats[name],(1.25,1.02,.90))
    if 'ROOF_limewash' in mats:
        interval(mats['ROOF_limewash'].node_tree,.058,.85).inputs[4].default_value=.35

    # Mesh data includes the animated wind shapes. Both parts turn on the
    # same pivot, at the bed surface, and use the same scale.
    for i in range(6):
        for part in ('stem','crown'):
            src=bpy.data.objects.get(f'GARDEN_sapling_{i:02d}_{part}')
            if not src:continue
            for j,(dx,dy,yaw,size) in enumerate(((.07,.03,100,.90),(-.05,.06,-125,.80),(.02,-.07,170,.72))):
                branch=src.copy()
                branch.name=src.name+'_offset'+str(j+1)
                src.users_collection[0].objects.link(branch)
                branch.location.x+=dx
                branch.location.y+=dy
                branch.rotation_euler.z+=radians(yaw)
                branch.scale*=size


def platter():
    mats=bpy.data.materials
    if 'FRUIT_Pedestal' not in bpy.data.objects:return
    s=shader(mats['FRUIT_Teal on turned edge'].node_tree)
    color_stops(s.nt,[.17,.42,.62,.82],'2F4949 406260 597B7B 8B9E9C')
    dye(s.nt,'D1AD78 EEDEB1','C79A55 E2BC72')
    # Reuse the actual millimetre coordinates of the lip.
    r=next(n.outputs[1] for n in s.nt.nodes if n.type=='VECT_MATH' and n.operation=='LENGTH')
    z=next(n.outputs[2] for n in s.nt.nodes if n.type=='SEPXYZ')
    bare=interval(s.nt,.748,.853).outputs[0]
    feeds=[link.to_socket for link in bare.links]
    exposed=s.calc('MAXIMUM',s.remap(r,157.,157.6,1.,0.),s.remap(z,-7.5,-5.,1.,0.))
    oak=s.calc('MAXIMUM',bare,exposed)
    for inp in feeds:s.nt.links.new(oak,inp)
    foot=bpy.data.objects['FRUIT_Pedestal'].data
    v=np.empty((len(foot.vertices),3),'f')
    foot.vertices.foreach_get('co',v.ravel())
    drum=(v[:,2]>=-.0579)&(v[:,2]<=-.017)
    v[drum,:2]*=(.073/np.linalg.norm(v[drum,:2],axis=1))[:,None]
    foot.vertices.foreach_set('co',v.ravel())
    foot.update()
    nt=mats['FRUIT_Turned oak'].node_tree
    color_stops(nt,[0,.205,.315,.395,.59,1],'A59495 98807D 8E766D 917D75 A4918D A59495')
    dye(nt,'482915','3E2C25')
    # The growth rings and runout use the same new pitch. Leave the
    # relief of the open pores, suppress only the lathe tool's ridges.
    def scalar(op,i,value):
        return next(n for n in nt.nodes if n.type=='MATH' and n.operation==op
                    and not n.inputs[i].is_linked and
                    isclose(n.inputs[i].default_value,value,abs_tol=1e-6))
    scalar('MULTIPLY_ADD',1,.264).inputs[1].default_value=.11
    scalar('MULTIPLY',0,2.64).inputs[0].default_value=1.1
    bends=scalar('MULTIPLY_ADD',1,4.3)
    bends.inputs[1].default_value=8.
    bends.inputs[2].default_value=-4.
    pores=scalar('MULTIPLY_ADD',1,.99)
    pores.inputs[1].default_value=.50
    pores.inputs[2].default_value=.75
    tools=next(n for n in nt.nodes if n.type=='BUMP' and
               isclose(n.inputs['Distance'].default_value,.000013,abs_tol=1e-8))
    tools.inputs['Strength'].default_value=0.
    rough=interval(nt,.21,.73)
    rough.inputs[3].default_value=.80
    rough.inputs[4].default_value=.64
    oak=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    oak.inputs['Coat Weight'].default_value=0.
    oak.inputs['Specular IOR Level'].default_value=.2


def _palm_tone():
    """Warm the two palms in Sandro's original point colours.

    The grip model marks the pale area of each palm with up to .269
    less green. Its mask extends quite far onto the forearm, where the
    skin is already brown. Fade out over each wrist in its rest frame.
    Alpha carries the pore gloss and stays separate from the pigment.
    """
    from region_check_hands import hk
    body=bpy.data.objects['CHECK_Sandro.body']
    mesh=body.data
    tone=mesh.color_attributes['CHECK_Hand_tone'].data
    rgba=np.empty((len(tone),4),np.float32)
    tone.foreach_get('color',rgba.ravel())
    rig=hk._rig(bpy.data.objects['CHECK_Sandro'])
    co=hk._np_co(mesh)
    skin=hk._vgroups(body,['body'])['body']>.5
    def ease(v):
        t=np.clip(v,0.,1.)
        return t*t*(3.-2.*t)
    wrist=np.zeros(len(tone))
    for side in 'LR':
        h=rig.hand[side]
        axes=np.array([h['f0'],h['a0'],h['pn0']])
        x,y,z=((co-np.array(h['W0']))@axes.T*1000.).T
        area=skin&(np.abs(y)<100)&(np.abs(z)<98)&(x<215)
        wrist+=area*ease((x+27.)/59.)
    weight=wrist*ease((.97-rgba[:,1])/.225)
    rgba[:,:3]*=1.+weight[:,None]*(np.array((.905,.585,.267))-1.)
    tone.foreach_set('color',rgba.ravel())
    mesh.update()


def supper():
    mats=bpy.data.materials
    if 'BALD_Pigment washed cotton' in mats:
        nt=mats['BALD_Pigment washed cotton'].node_tree
        dye(nt,'2F7F86 6FB0B0 255F63 6D9E9C 5F9191','2C5D67 5F7776 2A5357 8A9690 7C8A84')
        pitch=next(n for n in nt.nodes if n.type=='MATH' and n.operation=='MULTIPLY' and n.inputs[1].default_value==50.)
        pitch.inputs[1].default_value=31.25
    if 'CHECK_Gingham' in mats:
        nt=mats['CHECK_Gingham'].node_tree
        nt.nodes['ASSET_mapping'].inputs['Scale'].default_value=(3.268,)*3
        color_stops(nt,[0,.059,.235,.76,1],'84573C AA774D BA8955 C4A887 CFB698')
        multiply(mats['CHECK_Sandro.skin'],(1.25,1.60,1.90))
        _palm_tone()
        n=next(n for n in mats['CHECK_Sandro.hair'].node_tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED')
        n.inputs['Melanin'].links[0].from_node.inputs[0].default_value=.8
        n.inputs['Melanin Redness'].default_value=.38
