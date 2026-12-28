"""Keep the aperture fixed. Give only the background the softness
of the close-focus shot, with a coverage pass through the moving lens.
"""
import bpy
import base as B


def apply(sc):
    if not sc.use_nodes or not sc.node_tree.nodes.get('LOOK_Horizon'):return
    # Record coverage, including the partially covered pixels along a
    # shaking stem. No secondary render, and no hand-drawn holdout.
    group=('TREE_Growth_','TREE_Dry_eye_','TREE_Dew_','TREE_Stalk_',
           'TREE_Fruitwood_','TREE_Spur_leaf_','S3_Passing leaf')
    mats={slot.material for ob in sc.objects if ob.name.startswith(group)
          for slot in ob.material_slots if slot.material}
    if not mats:return
    layer=sc.view_layers[0]
    aov=layer.aovs.add()
    aov.name='S3_Fruit plane'
    aov.type='VALUE'
    for mat in mats:
        nt=mat.node_tree
        view=nt.nodes.new('ShaderNodeCameraData')
        view.location=(-560,-1810)
        near=nt.nodes.new('ShaderNodeMath')
        near.operation='LESS_THAN'
        near.inputs[1].default_value=1.3
        near.location=(-345,-1810)
        nt.links.new(view.outputs['View Distance'],near.inputs[0])
        out=nt.nodes.new('ShaderNodeOutputAOV')
        out.aov_name=aov.name
        out.location=(-140,-1810)
        nt.links.new(near.outputs[0],out.inputs['Value'])
    layer.update_render_passes()
    nt=sc.node_tree
    def node(k,name,loc):
        n=nt.nodes.new('CompositorNode'+k)
        n.name=n.label='S3_'+name
        n.location=loc
        return n
    src=nt.nodes['LOOK_Horizon'].outputs[0]
    feeds=[c.to_socket for c in src.links]
    coverage=next(n for n in nt.nodes if n.type=='R_LAYERS').outputs[aov.name]
    # Normalised convolution. The fruit does not bleed out into the town
    # and a blurred near leaf never reveals a dark ring of empty pixels.
    weight=node('Math','Behind fruit',(210,-650))
    weight.operation='MULTIPLY_ADD'
    weight.inputs[1].default_value=-1.7
    weight.inputs[2].default_value=1.
    weight.use_clamp=True
    nt.links.new(coverage,weight.inputs[0])
    rgb=node('SetAlpha','Background',(420,-495))
    rgb.mode='APPLY'
    nt.links.new(src,rgb.inputs[0])
    nt.links.new(weight.outputs[0],rgb.inputs[1])
    soft=node('Blur','Soft fork',(640,-495))
    soft.filter_type='GAUSS'
    # Measure from the full gate even on a cropped check render. Blender's
    # Relative to Pixel would measure the width of the cropped buffer.
    # Two single-property drivers, both native. No scripted expressions.
    dims=node('Math','Frame width',(205,-911))
    dims.operation='MULTIPLY'
    for i,key in enumerate(('resolution_x','resolution_percentage')):
        drive=dims.inputs[i].driver_add('default_value').driver
        drive.type='AVERAGE'
        var=drive.variables.new()
        var.name=key
        var.type='SINGLE_PROP'
        slot=var.targets[0]
        slot.id_type='SCENE'
        slot.id=sc
        slot.data_path='render.'+key
    scale=node('Math','Circle of confusion',(417,-827))
    scale.operation='MULTIPLY'
    nt.links.new(dims.outputs[0],scale.inputs[0])
    nt.links.new(scale.outputs[0],soft.inputs['Size'])
    nt.links.new(rgb.outputs[0],soft.inputs[0])
    # Added variance of two defocus discs, expressed in full-width pixels.
    marks=[(1,0),(6,0),(7,4),(8,16),(9,21),(14,21.5),(21,23.),(25,24.5),
           (29,21.5),(33,21),(34,15),(35,6),(36,0)]
    for f in range(1,38):
        sd=B.at(marks,f)[0]
        k=sd*3.
        size=scale.inputs[1]
        size.default_value=k/(3840.*100.)
        size.keyframe_insert('default_value',frame=f)
    straight=node('PremulKey','Divide by coverage',(860,-495))
    straight.mapping='PREMUL_TO_STRAIGHT'
    nt.links.new(soft.outputs[0],straight.inputs[0])
    mix=node('MixRGB','Bring back the fruit',(1075,-400))
    nt.links.new(weight.outputs[0],mix.inputs[0])
    nt.links.new(src,mix.inputs[1])
    nt.links.new(straight.outputs[0],mix.inputs[2])
    for socket in feeds:nt.links.new(mix.outputs[0],socket)
