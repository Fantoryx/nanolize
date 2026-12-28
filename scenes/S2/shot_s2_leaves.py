"""The last rise carries the lens underneath a pendant pear spray."""
from math import radians, sin, cos
import bpy
from mathutils import Vector, Matrix, Euler
import base as B


def _green(tone):
    # These blades are well inside the near field of the lens. Use
    # an average reflectance per blade and retain the transmitted light.
    mat=bpy.data.materials.new('S2_Overhanging pear')
    mat.use_nodes=True
    t=mat.node_tree
    t.nodes.clear()
    top=t.nodes.new('ShaderNodeBsdfDiffuse')
    top.location=(-400,100)
    through=t.nodes.new('ShaderNodeBsdfTranslucent')
    through.location=(-400,-100)
    m=t.nodes.new('ShaderNodeMixShader')
    m.inputs[0].default_value=.49
    top.inputs['Color'].default_value=tuple(v*tone for v in (.0287,.04335,.02175))+(1.,)
    through.inputs['Color'].default_value=tuple(min(.0881,v*tone) for v in (.03326,.05126,.02412))+(1.,)
    out=t.nodes.new('ShaderNodeOutputMaterial')
    out.location=(230,0)
    t.links.new(top.outputs[0],m.inputs[1])
    t.links.new(through.outputs[0],m.inputs[2])
    t.links.new(m.outputs[0],out.inputs['Surface'])
    return mat


def bough(rail,area):
    O=bpy.data.objects
    if not O.get('TREE_Spur_leaf_2_00'):
        return
    # Layout in the plane of the last mark, in mm. Each leaf grows
    # out from its petiole along local X, normal to local Z. The breeze
    # is baked into the linked blades, with a common drift at the wood.
    coll=B.collection('S2_Spray')
    x,y,z,az,p,*_=rail[51]
    orient=Euler((radians(p+90),0.,radians(-az))).to_matrix()
    hub=bpy.data.objects.new('S2_Pendant',None)
    coll.objects.link(hub)
    rest=Vector((x,y,z))+orient@Vector((-.128,.153,-.142))
    # The incoming shot takes up the same sweep. Lift the whole spray,
    # including its twig, in the plane of the final mark (centimetres).
    for f,right,up in ((48,-1.6,3.5),(49,-1.4,3.2),(50,-1.4,3.1),
                       (51,-1.35,3.),(52,-.5,1.2),(52.5,-.3,.6)):
        hub.location=rest+orient@Vector((.01*right,.01*up,0.))
        hub.keyframe_insert('location',frame=f)
    hub.rotation_mode='QUATERNION'
    import region_garden as garden
    for f,g in B.frames():
        off=Matrix.Rotation(.014*garden.air(g,8312,11),3,'Z') @ Matrix.Rotation(.023*garden.air(g,775,8),3,'X')
        hub.rotation_quaternion=(orient@off).to_quaternion()
        hub.keyframe_insert('rotation_quaternion',frame=f)
    B.linear(hub)
    # Centre, bearing of the blade in the plane, foreshortening and roll.
    layout=[
        (-32, -8,104, -57, -4,  7, 1),
        (  3, 10,108,-111,  4, -9, 7),
        ( 34,  5,102, -62, -8, 14, 6),
        ( -7,-16,126, -16,-10, -7, 3),
        (-21, 12,138, -94,  4, 10, 0),
        (-24, 23,129, -15,  0,  5, 5),
        ( 23,-24,128, -78,  0,-10, 2),
        (-43, 27,148, -18,  2,  8, 7),
        ( -8, 32,139, -15,  5, -5, 4),
        ( 33,-22,119, -19, -3,  6, 6),
        ( 39, 35,144, -10,  7,-13, 1),
        (-37,-25,120, -70, -4, 12, 0)]
    from region_tree import Draw
    twigs=Draw()
    root=Vector((0.,0.,0.))
    joints=[Vector((.041,.100-.153,.022)),Vector((.08,.088-.153,.003)),Vector((.129,.080-.153,-.008))]
    twigs.tube([root]+joints,[.0034,.0031,.0026,.00144],'Twig')
    shades=[_green(v) for v in (.44,.77,1.18,1.83)]
    reach=(1.23,1.165,1.165,1.20,1.,1.,1.045,1.,1.,1.27,1.,1.165)
    for i,(cx,cy,depth,angle,tilt,roll,n) in enumerate(layout):
        leaf=O['TREE_Spur_leaf_2_%02d'%n].copy()
        leaf.animation_data_clear()
        leaf.name='S2_Overhead_%02d'%i
        coll.objects.link(leaf)
        # The two crossing the open sky show the brighter underside.
        for slot in leaf.material_slots:
            slot.link='OBJECT'
            slot.material=shades[(3,2,0,3,2,2,1,2,1,2,2,1)[i]]
        leaf.parent=hub
        leaf.rotation_mode='XYZ'
        leaf.rotation_euler=Euler(tuple(map(radians,(roll,tilt,angle))))
        # The hanging leaves run a little longer than the upper row,
        # measured from the petiole, which stays fixed on the twig.
        leaf.scale=(reach[i],1.,1.)
        lamina=[v.co for v in leaf.data.vertices if abs(v.co.y)>.005]
        mid=sum(lamina,Vector())/len(lamina)
        leaf.location=Vector((.128+cx*.001,cy*.001-.153,.142-depth*.001))-leaf.rotation_euler.to_matrix()@mid
        a=joints[0 if cx<-12 else 1 if cx<23 else 2]
        b=a.lerp(leaf.location,.53)+Vector((.004,-.006,.002))
        twigs.tube([a,b,leaf.location],[.00135,.00098,.00068],'Twig')
    # Use the twig material of the assembled tree on the new wood.
    mesh=bpy.data.meshes.new('S2_Branchlet')
    mesh.from_pydata(twigs.v,[],twigs.f)
    mesh.materials.append(bpy.data.materials['TREE_Twig'])
    branch=bpy.data.objects.new(mesh.name,mesh)
    coll.objects.link(branch)
    branch.parent=hub
    # The small returns on the terrace belong to the women and bed.
    # Under this branch the only sources are overcast sky and broad cloud.
    mask=bpy.data.collections.new('S2_Spray shade')
    for ob in coll.objects:
        if ob.type=='MESH':
            mask.objects.link(ob)
    for link in mask.collection_objects:
        link.light_linking.link_state='EXCLUDE'
    for lamp in bpy.context.scene.objects:
        if lamp.type=='LIGHT' and lamp.data.type=='AREA' and max(lamp.data.size,lamp.data.size_y)<3.:
            lamp.light_linking.receiver_collection=mask
    # The gap overhead admits a broad patch of cool sky onto the spray.
    # Split its return as on the terrace. Only the wood receives the
    # smaller fill, so the foliage falls with the sky in the storm grade.
    wood=bpy.data.collections.new('S2_Branch wood')
    wood.objects.link(branch)
    returns=bpy.data.collections['S2_Returns']
    for name,w,h,share,receivers in (('Canopy',3.40,3.35,.45,coll),
                                     ('Canopy wood',2.80,2.75,.55,wood)):
        lamp=area(returns,name,(-3.42,.98,3.01),(-2.56,-.34,1.712),w,h,
                  1090.*share,(.895,.958,1.),135)
        lamp.data.cycles.max_bounces=0
        lamp.light_linking.receiver_collection=receivers
