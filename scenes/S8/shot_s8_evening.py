"""Shared supper specifications for S8. World distances in metres, board shader in mm."""
from math import radians, degrees, asin
import bpy
import numpy as np
import base as B
from region_fruit_tools import rgb

def _match(a, b):
    return abs(a-b)<1.e-5

def _ramp(tree, stops, hues):
    for n in tree.nodes:
        if n.type!='VALTORGB':
            continue
        elements=n.color_ramp.elements
        if len(elements)==len(stops) and all(_match(e.position,p) for e,p in zip(elements,stops)):
            for e,c in zip(elements,hues):
                e.color=rgb(c)
            return
    raise LookupError((tree.name,stops))

def _dyes(material, table):
    # Preserve yarn noise, seam masks, wear and the material pass.
    dyes={k:(rgb(k),rgb(v)) for k,v in table.items()}
    for node in material.node_tree.nodes:
        if node.type not in ('MIX_RGB','MIX'):
            continue
        for socket in node.inputs:
            if socket.type=='RGBA' and not socket.is_linked:
                for k,(old,new) in list(dyes.items()):
                    if all(_match(a,b) for a,b in zip(socket.default_value,old)):
                        socket.default_value=new
                        del dyes[k]
    if dyes:
        raise LookupError((material.name,tuple(dyes)))

def _map(tree, a, b):
    return next(n for n in tree.nodes if n.type=='MAP_RANGE' and
                _match(n.inputs[1].default_value,a) and _match(n.inputs[2].default_value,b))

def _math(tree,op,a,b):
    n=tree.nodes.new('ShaderNodeMath')
    n.operation=op
    tree.links.new(a,n.inputs[0])
    if isinstance(b,float):
        n.inputs[1].default_value=b
    else:
        tree.links.new(b,n.inputs[1])
    return n.outputs[0]

def _sky(scene):
    if scene.world and scene.world.name=='LOOK_Gulf':
        t=scene.world.node_tree
        n=t.nodes
        n['LOOK_Open_violet'].inputs[1].default_value=(.045,.040,.085)
        n['LOOK_Stretch'].inputs[1].default_value=(1.47,.40,.92)
        clouds=n['LOOK_Cirrus'].inputs
        clouds['Detail'].default_value=2.
        clouds['Roughness'].default_value=.45
        n['LOOK_Fibres'].inputs[1].default_value=.46
        n['LOOK_Fibres'].inputs[2].default_value=.80
        ice=n['LOOK_Lit_ice']
        ice.inputs[2].default_value=(1.25,.86,.52,1.)
        view=n['LOOK_Direct_view'].outputs
        visible=_math(t,'MAXIMUM',view['Is Camera Ray'],view['Is Glossy Ray'])
        # The shared sunset. Only reflected and direct views see this addition.
        west=_math(t,'POWER',n['LOOK_Gold_air'].outputs[0],3.)
        bands=_math(t,'ADD',west,n['LOOK_Long_cloud'].outputs[0])
        sunward=_math(t,'MULTIPLY',bands,visible)
        west.node.location=(-345,-880)
        bands.node.location=(0,-880)
        n['LOOK_Sky_print'].inputs[1].default_value=-.36
        glow=n.new('ShaderNodeMixRGB')
        glow.name=glow.label='S8_Gulf sunset'
        glow.blend_type='ADD'
        glow.use_clamp=False
        t.links.new(sunward,glow.inputs[0])
        t.links.new(ice.outputs[0],glow.inputs[1])
        glow.inputs[2].default_value=(2.8,1.4,.25,1.)
        t.links.new(glow.outputs[0],n['LOOK_Sky'].inputs[0])
        visible.node.location=(155,-630)
        sunward.node.location=(370,-620)
        glow.location=(790,530)
        n['LOOK_Sky'].location.x=1010
        n['LOOK_World'].location.x=1230
    if scene.node_tree and 'LOOK_Horizon' in scene.node_tree.nodes:
        scene.node_tree.nodes['LOOK_Horizon'].inputs[2].default_value=(.86,.58,.50,1.)
    for bird in bpy.data.objects:
        if bird.name.startswith('MOTION_Bay gull'):
            bird.hide_render=True

def camera_air_and_focus(scene):
    """Read the final camera and eye tracks, including handheld rotation."""
    cam=scene.camera
    boy=bpy.data.objects.get('BOY_Luca')
    # Evaluate the actual keyed objects without rebuilding the town or
    # subdividing skin for every frame. Neither object is parented.
    marks=bpy.data.scenes.new('S8 camera measurements')
    marks.collection.objects.link(cam)
    marks.camera=cam
    if boy:
        marks.collection.objects.link(boy)
    measured=[]
    try:
        for f,_ in B.frames():
            marks.frame_set(f)
            dg=marks.view_layers[0].depsgraph
            c=cam.evaluated_get(dg)
            tilt=degrees(asin(-c.matrix_world[2][2]))
            focus=None
            if boy and f>80:
                actor=boy.evaluated_get(dg)
                eye=actor.matrix_world@actor.pose.bones['eye.L'].head
                depth=-(c.matrix_world.inverted()@eye).z
                # Bring the plane from the board to the nearer iris.
                w=B.ease(f,80,87)
                focus=c.data.dof.focus_distance*(1-w)+(depth-.006)*w
            measured.append((f,tilt,focus))
    finally:
        bpy.data.scenes.remove(marks)
    for f,tilt,focus in measured:
        if scene.node_tree and 'LOOK_Sea_air' in scene.node_tree.nodes:
            air=scene.node_tree.nodes['LOOK_Sea_air'].inputs[1]
            air.default_value=.35-.23*min(1.,max(0.,tilt)/16.5)
            air.keyframe_insert('default_value',frame=f)
        if focus is not None:
            cam.data.dof.focus_distance=focus
            cam.data.keyframe_insert('dof.focus_distance',frame=f)
    if scene.node_tree:B.linear(scene.node_tree)
    B.linear(cam.data)
    scene.frame_set(scene.frame_current)

def _wall():
    for name in ['ROOF_limewash','ROOF_limestone coping']:
        mat=bpy.data.materials.get(name)
        if not mat:
            continue
        t=mat.node_tree
        if name=='ROOF_limewash':
            _map(t,.058,.85).inputs[4].default_value=.35
        color=t.nodes['Principled BSDF'].inputs['Base Color']
        tint=t.nodes.new('ShaderNodeVectorMath')
        tint.operation='MULTIPLY'
        tint.label='Warm lime'
        tint.inputs[1].default_value=(1.25,1.02,.90)
        t.links.new(color.links[0].from_socket,tint.inputs[0])
        t.links.new(tint.outputs[0],color)

def _shrubs():
    for i in range(6):
        for part in ['stem','crown']:
            src=bpy.data.objects.get('GARDEN_sapling_%02d_%s'%(i,part))
            if not src:
                continue
            for j,(dx,dy,angle,k) in enumerate(((.07,.03,100,.90),(-.05,.06,-125,.80),(.02,-.07,170,.72))):
                ob=src.copy()
                ob.name='S8_plant_%02d_%d_%s'%(i,j,part)
                src.users_collection[0].objects.link(ob)
                ob.location.x+=dx
                ob.location.y+=dy
                ob.rotation_euler.z+=radians(angle)
                ob.scale*=k

def _houses(scene):
    def paint(name,c):
        mat=bpy.data.materials.new('S8_'+name)
        mat.diffuse_color=rgb(c)
        mat.use_nodes=True
        p=mat.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value=rgb(c)
        p.inputs['Roughness'].default_value=.84
        return mat
    for tag,source,xyz,turn,k,col in [('A224',14,(-45.9,-50.,3.),131,.98,'E8CDBB'),
                                     ('A231',21,(-62.4,-52.7,3.5),117,1.03,'E2D2C4')]:
        src=bpy.data.objects.get('TOWN_steps_%02d'%source)
        if not src:
            continue
        house=bpy.data.objects.new('S8_House_'+tag,src.data)
        scene.collection.objects.link(house)
        house.location=xyz
        house.rotation_euler.z=radians(turn)
        house.scale=(k,)*3
        wall=paint(tag+' plaster',col)
        tiles=paint(tag+' tile','B57A5E') if tag=='A231' else None
        for slot in house.material_slots:
            name=slot.material.name
            if name=='TOWN_rose':
                slot.link='OBJECT'
                slot.material=wall
            elif tiles and name in ('TOWN_pitch','TOWN_old','TOWN_pot','TOWN_terracotta'):
                slot.link='OBJECT'
                slot.material=tiles

def _board():
    mat=bpy.data.materials.get('FRUIT_Teal on turned edge')
    if not mat:
        return
    t=mat.node_tree
    _ramp(t,[.17,.42,.62,.82],['2F4949','406260','597B7B','8B9E9C'])
    _dyes(mat,{'D1AD78':'C79A55','EEDEB1':'E2BC72'})
    # Reuse the radius of the pinstripes and its coordinate split.
    radius=next(n for n in t.nodes if n.type=='VECT_MATH' and n.operation=='LENGTH')
    xy=radius.inputs[0].links[0].from_node
    height=xy.inputs[0].links[0].from_node.outputs[2]
    def below(socket,lo,hi):
        r=t.nodes.new('ShaderNodeMapRange')
        r.clamp=True
        t.links.new(socket,r.inputs[0])
        for i,v in enumerate((lo,hi,1.,0.),1):
            r.inputs[i].default_value=v
        return r.outputs[0]
    wood=_math(t,'MAXIMUM',below(radius.outputs['Value'],157.,157.6),below(height,-7.5,-5.))
    bare=_map(t,.748,.853).outputs[0]
    destinations=[l.to_socket for l in bare.links]
    exposed=_math(t,'MAXIMUM',bare,wood)
    for dest in destinations:
        t.links.new(exposed,dest)

    me=bpy.data.objects['FRUIT_Pedestal'].data
    p=np.empty((len(me.vertices),3),'f')
    me.vertices.foreach_get('co',p.ravel())
    drum=(p[:,2]>=-.0579)&(p[:,2]<=-.017)
    p[drum,:2]*=.073/np.linalg.norm(p[drum,:2],axis=1,keepdims=True)
    me.vertices.foreach_set('co',p.ravel())
    me.update()
    foot=bpy.data.materials['FRUIT_Turned oak']
    _ramp(foot.node_tree,[0.,.205,.315,.395,.59,1.],
          ['A59495','98807D','8E766D','917D75','A4918D','A59495'])
    _dyes(foot,{'482915':'3E2C25'})
    # Broader annual rings, less contrast in the pores, unvarnished.
    t=foot.node_tree
    for op,i,old,values in [('MULTIPLY_ADD',1,.264,(.11,)),
                            ('MULTIPLY',0,2.64,(1.1,)),
                            ('MULTIPLY_ADD',1,4.3,(8.,-4.)),
                            ('MULTIPLY_ADD',1,.99,(.50,.75))]:
        n=next(n for n in t.nodes if n.type=='MATH' and n.operation==op
               and not n.inputs[i].is_linked and _match(n.inputs[i].default_value,old))
        for j,value in enumerate(values,i):
            n.inputs[j].default_value=value
    tools=next(n for n in t.nodes if n.type=='BUMP' and
               abs(n.inputs['Distance'].default_value-.000013)<1.e-8)
    tools.inputs['Strength'].default_value=0.
    rough=_map(t,.21,.73)
    rough.inputs[3].default_value=.80
    rough.inputs[4].default_value=.64
    finish=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    finish.inputs['Coat Weight'].default_value=0.
    finish.inputs['Specular IOR Level'].default_value=.2

def _shirt():
    mat=bpy.data.materials.get('BALD_Pigment washed cotton')
    if not mat:
        return
    _dyes(mat,{'2F7F86':'2C5D67','6FB0B0':'5F7776','255F63':'2A5357',
               '6D9E9C':'8A9690','5F9191':'7C8A84'})
    pitch=next(n for n in mat.node_tree.nodes if n.type=='MATH' and n.operation=='MULTIPLY'
               and _match(n.inputs[1].default_value,50.))
    pitch.inputs[1].default_value=31.25

def _pocket():
    mat=bpy.data.materials.get('BOY_aubergine and carmine plaid')
    if mat:
        # Feed a single dye into the existing woven cotton shader.
        t=mat.node_tree
        check=next(n for n in t.nodes if n.type=='MIX_RGB' and
                   all(n.inputs[i].is_linked and n.inputs[i].links[0].from_node.type=='VALTORGB'
                       for i in (1,2)))
        for link in list(check.outputs[0].links):
            socket=link.to_socket
            t.links.remove(link)
            socket.default_value=rgb('6F2532')

def _can():
    for name in ['Cobalt','Thinned_enamel','Footing','Spout','Socket']:
        mat=bpy.data.materials.get('LIFE_'+name)
        if not mat:
            continue
        t=mat.node_tree
        _ramp(t,[.12,.49,.82],['226487','3186AD','4A99B4'])
        _ramp(t,[.28,.43,.53,.64],['5A3F24','8F6633','B98B4E','D9B87E'])
        for a,b,u,v in [(.669,.683,.639,.653),(.706,.759,.676,.729)]:
            n=_map(t,a,b)
            n.inputs[1].default_value=u
            n.inputs[2].default_value=v
    for ob in bpy.data.objects:
        if ob.name.startswith('LIFE_Can_fill_shoulder'):
            lid=bpy.data.materials['LIFE_Thinned_enamel'].copy()
            lid.name='S8_Lid enamel'
            ob.material_slots[0].material=lid
            t=lid.node_tree
            p=t.nodes['Principled BSDF']
            coat=p.inputs['Coat Weight']
            t.links.new(_math(t,'MULTIPLY',coat.links[0].from_socket,.2),coat)
            rough=p.inputs['Roughness']
            for link in list(rough.links):
                t.links.remove(link)
            rough.default_value=.5

def apply(scene):
    _sky(scene)
    _wall()
    _shrubs()
    _houses(scene)
    _board()
    _shirt()
    _pocket()
    _can()
