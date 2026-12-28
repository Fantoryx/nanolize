"""The storm lifting. S3 lighting and atmospheric effects."""
import bpy
import base as B
import craft
from mathutils import Vector


def rgba(hex_color):
    return (*[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
              for c in (v/255. for v in bytes.fromhex(hex_color))],1.)


def multiply(mat, rgb):
    nt=mat.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    col=bs.inputs['Base Color']
    grade=nt.nodes.new('ShaderNodeMixRGB')
    grade.location=bs.location+Vector((-215,180))
    grade.label='S3  Pigment'
    grade.blend_type='MULTIPLY'
    grade.inputs[0].default_value=1.
    grade.inputs[2].default_value=(*rgb,1.)
    if col.is_linked:
        nt.links.new(col.links[0].from_socket,grade.inputs[1])
    else:
        grade.inputs[1].default_value=col.default_value
    nt.links.new(grade.outputs[0],col)
    return bs


def _cotton(shirt):
    """The work shirt is pigment dyed through the pile.

    Keep the tailor's four dyes and the material pass's fold and wear
    maps. Reduce the white contribution of raised fibres so the sleeve
    stays rust even where the noon sun skims the shoulder.
    """
    bs=next(n for n in shirt.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    def source(name):
        return next((ln.from_node for ln in bs.inputs[name].links),None)
    tint=source('Sheen Tint')
    if tint and tint.type=='MIX_RGB' and tint.inputs[2].is_linked:
        tint.inputs[0].default_value=.83
        tint.inputs[1].default_value=(.68,.205,.206,1.)
    spec=source('Specular IOR Level')
    if spec and spec.type=='MATH' and spec.operation=='MULTIPLY':
        spec.inputs[1].default_value=.455
    body=source('Base Color')
    if body and body.type=='MIX_RGB' and body.blend_type=='MULTIPLY':
        response=body.inputs[2]
        if not response.is_linked and abs(response.default_value[1]-.967)<1.e-5:
            response.default_value=(.615,.444,.682,1.)


def _men():
    materials=bpy.data.materials
    shirt=materials.get('BALD_Pigment washed cotton')
    if shirt:
        hues=[(rgba(a),rgba(b)) for a,b in [
            ('B5492A','8E3E1E'),('742D1E','5C2616'),
            ('CB7960','A4614A'),('C57850','9C5F3E')]]
        for n in shirt.node_tree.nodes:
            for s in n.inputs:
                if s.type!='RGBA': continue
                for old,new in hues:
                    if max(abs(x-y) for x,y in zip(s.default_value,old))<1.e-5:
                        s.default_value=new
        _cotton(shirt)
    ring=bpy.data.objects.get('CHECK_Septum')
    if ring: ring.hide_render=True
    skin=materials.get('CHECK_Sandro.skin')
    if skin: multiply(skin,(1.25,1.60,1.90))
    hair=materials.get('CHECK_Sandro.hair')
    if hair:
        bs=next(n for n in hair.node_tree.nodes if n.type=='BSDF_HAIR_PRINCIPLED')
        base=bs.inputs['Melanin'].links[0].from_node
        base.inputs[0].default_value=.80
        bs.inputs['Melanin Redness'].default_value=.38


def _cotto():
    floor=bpy.data.materials.get('ROOF_unglazed cotto')
    if not floor:return
    nt=floor.node_tree
    bleach=next(n for n in nt.nodes if n.label=='Sun-bleached cotto')
    firing=nt.nodes.new('ShaderNodeAttribute')
    firing.attribute_name='ROOF_firing'
    # Shared firing response (film values §3). Keep the joints and clay
    # on the first side of the 50% mix. Only value varies on the other.
    firing.location=bleach.location+Vector((-1470,480))
    def step(i,op,src,value,scalar=False):
        n=nt.nodes.new('ShaderNodeMath' if scalar else 'ShaderNodeVectorMath')
        n.label='S3  Fired clay'
        n.operation=op
        n.location=bleach.location+Vector((-1470+210*i,480))
        if op=='SCALE':
            n.inputs[0].default_value=value
            nt.links.new(src,n.inputs['Scale'])
        else:
            nt.links.new(src,n.inputs[0])
            n.inputs[1].default_value=value
        return n.outputs['Value'] if scalar or op=='DOT_PRODUCT' else n.outputs['Vector']
    lum=step(1,'DOT_PRODUCT',firing.outputs['Color'],(.2126,.7152,.0722))
    ratio=step(2,'DIVIDE',lum,.301,True)
    gain=step(3,'POWER',ratio,1.5,True)
    clay=step(4,'SCALE',gain,(.6105,.4793,.3813))
    bounded=step(5,'MAXIMUM',clay,(.05,)*3)
    nt.links.new(step(6,'MINIMUM',bounded,(.90,)*3),bleach.inputs[2])


# Light transmitted along the line of sight. Key both the direct sky
# and its share of the veil. Leave the energy lighting the roof alone.
_SKY=[
    (1,.397,.464,.453),(9,.397,.464,.453),(21,.48,.58,.64),
    (27,.54,.67,.70),(33,.66,.80,.80),(50,.42,.46,.47),
    (75,.36,.40,.42),(100,.36,.40,.42)]


def _sky(sc):
    nt=sc.world.node_tree
    bg=nt.nodes.get('LOOK_Sky')
    if not bg:return
    sky=nt.nodes.new('ShaderNodeMixRGB')
    sky.name=sky.label='S3_Cloud cover'
    sky.location=(311,382)
    sky.blend_type='MULTIPLY'
    nt.links.new(nt.nodes['LOOK_Direct_view'].outputs['Is Camera Ray'],sky.inputs[0])
    nt.links.new(bg.inputs[0].links[0].from_socket,sky.inputs[1])
    nt.links.new(sky.outputs[0],bg.inputs[0])
    air=sc.node_tree.nodes['LOOK_Horizon'].inputs[2]
    # Sample before inserting any new key on the sky clearing curve.
    channels=sorted((fc for fc in craft.curves(sc.node_tree)
                     if fc.data_path==air.path_from_id('default_value')),key=lambda fc:fc.array_index)
    mist=[tuple(fc.evaluate(f) for fc in channels[:3]) for f in range(102)]
    for f,base in enumerate(mist):
        ratio=B.at(_SKY,f)
        sky.inputs[2].default_value=(*ratio,1.)
        sky.inputs[2].keyframe_insert('default_value',frame=f)
        air.default_value=(*(v*q for v,q in zip(base,ratio)),1.)
        air.keyframe_insert('default_value',frame=f)
    for socket in (air,sky.inputs[2]):
        for fc in craft.curves(socket.id_data):
            if fc.data_path==socket.path_from_id('default_value'):
                for point in fc.keyframe_points: point.interpolation='LINEAR'


def _direct(sc):
    # Split the direct beam by receiver so the cloud break can catch
    # the horizontal surfaces without bleaching the workers or the town.
    obs=bpy.data.objects
    sun=obs.get('LOOK_Sun')
    if not sun:return
    for name,parts,energy,tint in [
            ('S3_Cotto sun',('ROOF_cotto',),7.8,(.966,.590,.015)),
            ('S3_Blue paint sun',('DOORS_blue_fields','DOORS_blue_stiles_rails'),
             9.,(1.,.906,.680))]:
        receivers=[obs[part] for part in parts if part in obs]
        if not receivers:continue
        receiving=bpy.data.collections.new(name)
        for ob in receivers:receiving.objects.link(ob)
        d=bpy.data.lights.new(name,'SUN')
        beam=obs.new(d.name,d)
        sc.collection.objects.link(beam)
        beam.matrix_world=sun.matrix_world
        d.angle=sun.data.angle
        d.color=tint
        beam.light_linking.receiver_collection=receiving
        d.cycles.max_bounces=0
        for f in range(36,99):
            d.energy=energy*B.ease(f,36,44)*B.ease(f,98,90)
            d.keyframe_insert('energy',frame=f)
        B.linear(d)


def apply(sc):
    _men()
    _cotto()
    _direct(sc)
    _sky(sc)
