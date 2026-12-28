"""Late sun under the edge of a west-side shade.
Distances on the scrim are expressed at the cutting surface. The
projection uses the film's fixed 255 degree, 11 degree evening sun.
"""
from math import cos, tan, radians
import numpy as np
import bpy
import base as B
from mathutils import Vector


def smooth(a,b,x):
    u=np.clip((x-a)/(b-a),0.,1.)
    return u*u*(3.-2.*u)


def scrim(scene, title, vertices, tau):
    # Real transmission of the shadow ray. No compositing, no change
    # to the skin or to the direction, width or power of the sun.
    name='S6_'+title
    cells=np.arange(tau.size).reshape(tau.shape)[:-1,:-1].ravel()
    n=tau.shape[1]
    faces=np.stack((cells,cells+1,cells+n+1,cells+n),axis=1)
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices.reshape((-1,3)).tolist(),[],faces.tolist())
    mesh.update()
    level=mesh.attributes.new(name,'FLOAT','POINT')
    level.data.foreach_set('value',np.float32(tau).ravel())
    ob=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(ob)
    ob.visible_camera=ob.visible_diffuse=ob.visible_glossy=False
    ob.visible_transmission=ob.visible_volume_scatter=False
    ob.display_type='WIRE'
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    t=mat.node_tree
    t.nodes.clear()
    a=t.nodes.new('ShaderNodeAttribute')
    a.attribute_name=level.name
    a.location=(-430,0)
    tr=t.nodes.new('ShaderNodeBsdfTransparent')
    tr.location=(-190,0)
    t.links.new(a.outputs['Fac'],tr.inputs[0])
    t.links.new(tr.outputs[0],t.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    mesh.materials.append(mat)
    return ob,tr


def west(scene):
    # Open a slot for the blade and for light grazing the table.
    u,v=np.meshgrid(np.linspace(-1.04,.12,148),np.linspace(-.19,.95,144))
    top=.077-.530*u+.009*np.sin(28*u)
    front=-.024-.002*smooth(.069,.135,v)
    side=smooth(front+.016,front-.013,u)
    under=smooth(.017,.051,v-.31*u)
    through=smooth(-.01,.025,v-top)
    sun=.003+.197*through
    sun*=1.-.86*smooth(.047,.132,v-top)
    net=side*under*smooth(-1.04,-.89,u)*smooth(.94,.78,v)
    # On the far side of the lifted arm let a little of the light through.
    # The edge breaks over the wrist as it rolls away from the blade.
    slit=smooth(.017,.003,abs(v-.085+.482*u))*smooth(-.261,-.213,u)*smooth(-.072,-.158,u)
    tau=1.-net*(1.-sun)*(1.-.285*slit)
    ob,tr=scrim(scene,'Western linen',np.stack((np.zeros_like(u),u,v),axis=2),tau)
    x=-3.39
    sx=tan(radians(15.))
    sz=-tan(radians(11.))/cos(radians(15.))
    for f,g in B.frames():
        centre=Vector(B.CUT)
        if f<13:
            from shot_s6_descent import shift
            centre=B.pear(g).translation+Vector((0,0,shift(f)))
        if f>120:
            centre=B.board(g).translation
        dx=x-centre.x
        ob.location=(x,centre.y+sx*dx+.044*B.ease(f,22,16),centre.z+sz*dx)
        ob.keyframe_insert('location',frame=f)
    B.linear(ob)
    # Let the fill come back as the board leaves the pool of sun.
    t=tr.id_data
    mix=t.nodes.new('ShaderNodeMath')
    mix.operation='MULTIPLY_ADD'
    mix.location=(-210,0)
    source=tr.inputs[0].links[0].from_socket
    tr.location=(0,0)
    tr.outputs[0].links[0].to_node.location=(210,0)
    t.links.new(source,mix.inputs[0])
    t.links.new(mix.outputs[0],tr.inputs[0])
    for f in range(124,136):
        w=B.ease(f,125,133)
        for i,value in ((1,1.-w),(2,w)):
            mix.inputs[i].default_value=value
            mix.inputs[i].keyframe_insert('default_value',frame=f)
    B.linear(t)


def returns():
    # Lamp multipliers at the cut approach the open-shade balance of S7.
    # The table's specular strips and the exposure curves have no edits.
    for name,head,cutting,tail in (
        ('Lime',.35,.30,.34),('West_lime',.39,.26,.40),
        ('Enamel',.51,.34,.60),('Bay',.77,.75,1.),('Clay',.85,.71,.84)):
        light=bpy.data.lights.get('LOOK_'+name)
        if not light: continue
        home=light.energy
        for f in range(0,136):
            amount=B.at([(0,head),(25,cutting),(113,cutting),(128,cutting),(134,tail)],f)[0]
            light.energy=home*amount
            light.keyframe_insert('energy',frame=f)
        B.linear(light)


def apply(scene):
    returns()
    west(scene)
    cover(scene)
    filtered_sun(scene)
    # Fewer paths in the out-of-focus glass. Keep the film's sampling
    # budget and adaptive threshold for skin, leaf edges and the steel.
    scene.cycles.max_bounces=5
    scene.cycles.glossy_bounces=2
    scene.cycles.transmission_bounces=4
    scene.cycles.diffuse_bounces=1


def cover(scene):
    # Broad negative fill from overhead on the house side. The aperture
    # to the west remains open to the 11 degree light across the table.
    x,y=np.meshgrid(np.linspace(-6.,2.,26),np.linspace(-5.9,-.6,71))
    canopy=smooth(-.58,-2.48,y)*smooth(-6.,-5.,x)*smooth(2.,1.,x)
    ob,tr=scrim(scene,'Awning',np.stack((x,y,np.full_like(x,2.30)),axis=2),1.-.90*canopy)
    ob.visible_diffuse=ob.visible_glossy=True
    feather(tr,overhead=True)
    x,z=np.meshgrid(np.linspace(-5.5,1.,19),np.linspace(.5,3.5,55))
    north=smooth(.62,1.24,z)*smooth(-5.5,-4.25,x)*smooth(1.,-.6,x)
    ob,tr=scrim(scene,'Back of the balcony',np.stack((x,np.full_like(x,-.64),z),axis=2),1.-.71*north)
    ob.visible_diffuse=ob.visible_glossy=True
    feather(tr)


def feather(tr,overhead=False):
    t=tr.id_data
    src=tr.inputs[0].links[0].from_socket
    m=t.nodes.new('ShaderNodeMath')
    m.operation='MULTIPLY_ADD'
    m.location=(-200,0)
    tr.location=(0,0)
    tr.outputs[0].links[0].to_node.location=(230,0)
    t.links.new(src,m.inputs[0])
    t.links.new(m.outputs[0],tr.inputs[0])
    for f,w in [(0,.40),(4,.87),(7,.83),(14,.46),(26,.43),(45,.44),(67,.52),(109,.39),
                (119,.35),(122,.34),(126,.65),(129,.87),(131,.69),(133,.30),(134,.22),(135,.16)]:
        w+=(.22 if overhead else -.12)*B.ease(f,129,134)
        for j,a in [(1,w),(2,1.-w)]:
            m.inputs[j].default_value=a
            m.inputs[j].keyframe_insert('default_value',frame=f)


def filtered_sun(scene):
    # A translucent amber hem on the west scrim. Temper the white
    # reflection without losing the directional shadow on the cut.
    u,v=np.meshgrid(np.linspace(-.15,.23,65),np.linspace(-.08,.20,52))
    mask=smooth(-.017,.012,v)*smooth(.115,.067,v)*smooth(-.058,-.019,u)*smooth(.083,.028,u)
    ob,tr=scrim(scene,'Ochre voile',np.stack((np.zeros_like(u),u,v),axis=2),mask)
    ob.parent=bpy.data.objects['S6_Western linen']
    ob.location=(.007,0.,0.)
    t=tr.id_data
    n=t.nodes.new('ShaderNodeMixRGB')
    n.inputs[1].default_value=(1.,1.,1.,1.)
    n.inputs[2].default_value=(.287,.206,.047,1.)
    n.location=(-200,0)
    tr.location=(0,0)
    tr.outputs[0].links[0].to_node.location=(225,0)
    weight=t.nodes.new('ShaderNodeMath')
    weight.operation='MULTIPLY'
    weight.location=(-403,0)
    src=tr.inputs[0].links[0].from_socket
    src.node.location=(-600,0)
    t.links.new(src,weight.inputs[0])
    t.links.new(weight.outputs[0],n.inputs[0])
    t.links.new(n.outputs[0],tr.inputs[0])
    for f,w in ((0,.45),(4,.77),(13,.88),(22,.81),(42,1.),(107,1.),(125,.90),(134,0.)):
        weight.inputs[1].default_value=w
        weight.inputs[1].keyframe_insert('default_value',frame=f)
