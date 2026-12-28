"""Tension from the sleeves, carried in the jersey's rest space.
Use the limit surface of the rigged shirt as the base for the short folds.
Each crease has a narrow return and a long shallow side. Separate banks
respond to raising the two arms and to the pull at the hem.
"""
import numpy as np
from region_boy_tools import vertex_field,Graph
from region_boy_skin import packed,soft
from region_boy_pressure import Press
import base as B


def gather_map():
    res=512
    z,x=np.mgrid[:res,:res].astype('f')+.5
    x=x*(600/res)-300.
    z=z*(480/res)+620.
    gi=lambda a,r: np.exp(-(a/r)**2)
    def dart(x0,z0,x1,z1,w,h,bow):
        dx=x1-x0
        dz=z1-z0
        length=np.hypot(dx,dz)
        u=((x-x0)*dx+(z-z0)*dz)/length
        t=u/length
        rise=soft(t/.58)*soft((1.-t)/.37)
        sway=(bow*3.5*t*(1-t)+1.7*np.sin(.041*u+z0)+.74*np.cos(.087*u+x0))
        d=((z-z0)*dx-(x-x0)*dz)/length-sway
        span=w*(.57+rise*.43)
        shoulder=gi(d,span)-.46*gi(d+.98*span,.59*span)
        return h*rise*shoulder
    # A pair pulling from the sleeve at the shoulder. Follow the ribs
    # over the back, with short, steeper creases beside the hem.
    r=dart(-152,1020,-20,947,10.2,10.7,-8)
    r+=dart(-139,993,-38,906,9.1,8.6,8)
    r+=dart(-144,969,21,841,14,13.,-8.)
    r+=dart(-126,917,-63,844,9.8,7.,5.)
    r+=dart(-122,878,-39,813,8.4,6.8,9.)
    r+=dart(-129,1012,-83,946,6.7,5.,2.)
    r+=dart(-106,1045,-39,980,8.2,6.2,-3.)
    l=dart(130,1027,41,996,9.7,7.4,-6.)
    l+=dart(160,1010,85,949,9.7,7.2,-6.)
    l+=dart(136,942,61,851,11.,9.9,-6.)
    l+=dart(135,896,47,836,10.,8.2,9.)
    l+=dart(65,1057,-5,931,11.1,5.8,9.)
    l+=dart(98,1069,55,981,7.2,5.6,6.)
    waist=dart(-135,836,31,773,13.5,10.,12.)
    waist+=dart(-140,784,-11,748,8.9,9.4,6.)
    waist+=dart(-128,760,41,703,12.,11.4,17.)
    waist+=dart(132,820,14,754,12.7,10.,-11.)
    waist+=dart(109,746,13,705,10.,6.9,9.)
    waist+=dart(-63,1040,-18,896,13.6,5.,-4.)
    waist+=dart(-25,1046,-3,955,8.2,4.3,5.)
    # Fold over the side seam into the chest. The front-view projection
    # alone would end the creases at the silhouette.
    r+=dart(-240,958,-99,872,13.2,10.3,9.)
    r+=dart(-203,898,-83,933,13.,11.,-6.)
    r+=dart(-218,901,-72,827,10.5,10.2,9.)
    r+=dart(-232,866,-108,814,12.8,9.,14.)
    r+=dart(-199,844,-78,777,12.7,8.,-6.)
    l+=dart(196,951,77,867,12.8,9.,5.)
    l+=dart(213,893,79,854,12.,9.,14.)
    l+=dart(175,834,66,762,14.,8.9,-9.)
    waist+=dart(-252,793,-94,818,11.,8.,-10.)
    waist+=dart(-206,777,-83,726,12.,13.,6.)
    waist+=dart(-247,727,-126,741,14.,10.,-7.)
    # Torsion of the neckline, above the pocket. Long pull from
    # the right shoulder and shorter breaks meeting the chest.
    r+=dart(-146,1037,-38,970,13.4,9.8,13.1)
    r+=dart(-124,1049,-88,967,9.1,9.8,-4.)
    r+=dart(-102,1050,-43,962,10.7,9.6,8.)
    r+=dart(-76,1047,-8,941,11.7,10.,7.)
    r+=dart(-50,1041,-27,986,6.8,6.,4.)
    r+=dart(-147,984,-56,1004,8.7,7.2,-5.)
    l+=dart(62,1054,14,985,10.9,9.4,5.)
    l+=dart(100,1066,46,978,10.7,10.,2.)
    l+=dart(149,985,56,1016,8.4,8.9,6.)
    l+=dart(121,1037,82,980,8.1,7.3,-4.)
    mask=1.-soft((x+4.)/19.)*soft((107.-x)/17.)*soft((z-870.)/18.)*soft((992.-z)/14.)
    # Broad enough for the subdivision edge spacing.
    return packed('compressed cotton',[.5+np.clip(c*mask,-10.5,14.)/30. for c in (r,l,waist)])


def gathers(o,grain,top,loops,bindings):
    # Keep the turned hems and the stitched yoke pinned to the sewn edge.
    x,y,z=grain.T
    mask=np.zeros_like(z)
    mask[top]=1.
    mask*=soft((1.083-z)/.066)*soft((z-.668)/.079)
    mask*=soft((.178-abs(x))/.034)
    mask*=.51+.49*soft((.064-y)/.07)
    for key in bindings:
        for row in loops[key][:4]:mask[row]=0.
    arc=.112*np.arctan2(x,-y-.006)
    u=x+(arc-x)*soft((abs(x)-.064)/.051)
    uv=np.stack([.5+u/.60,(z-.62)/.48,mask],1)
    vertex_field(o,'BOY_yoke',uv)
    nodes=Press(o)
    nodes.node.name='BOY_pull at armholes'
    coords=nodes.new('GeometryNodeInputNamedAttribute')
    coords.data_type='FLOAT_VECTOR'
    coords.inputs['Name'].default_value='BOY_yoke'
    weight=nodes.new('ShaderNodeSeparateXYZ')
    nodes.wire(weight.inputs[0],coords.outputs['Attribute'])
    tex=nodes.new('GeometryNodeImageTexture')
    im=gather_map()
    tex.inputs['Image'].default_value=im
    # The inside of the fold receives less bounce. Carry the narrow
    # returns into the normal of the fabric between subdivision points.
    g=Graph(o.data.materials[0])
    uv=g.attr('BOY_yoke')
    x,y,mask=g.xyz(uv)
    texcol=g.node('TexImage')
    texcol.image=im
    g.put(texcol.inputs['Vector'],uv)
    a,b,c=g.xyz(texcol.outputs[0])
    height=g.mul(mask,g.add(-1.50588,g.add(a,g.add(b,c))))
    tint=g.ramp(g.add(height,.5),(.16,.48),(.37,.67),(.46,.86),(.50,1.),(.67,1.09),(.96,1.11))
    g.set('Base Color',g.mix(.94,g.old('Base Color'),tint,'MULTIPLY'))
    g.set('Normal',g.bump(height,.62,.010,g.old('Normal')))
    # Folded lengths of material draw their stripes down on the bias.
    for n in list(g.nt.nodes):
        if n.bl_idname=='ShaderNodeAttribute' and n.attribute_name=='BOY_grain':
            old=[link.to_socket for link in n.outputs['Vector'].links]
            moved=g.vec('ADD',n.outputs['Vector'],g.join(0.,0.,g.mul(height,.0066)))
            for sock in old:g.put(sock,moved)
    nodes.wire(tex.inputs['Vector'],coords.outputs['Attribute'])
    pull=nodes.track('Pull in right sleeve, left sleeve, waist',lambda g:B.at([
        (1,.62,.58,.58),(31,.71,.67,.64),(43,.86,1.,.97),(55,.91,1.,.99),(67,.76,.91,.73),
        (84,.69,.61,.65),(238,.35,.43,.31),(252,.91,1.,.66),(258,1.,.9,.72),(266,.84,1.,.51),(272,1.,.88,.62),
        (313,.41,.44,.32),(485,.55,.43,.53),(553,.41,.51,.44),(610,.37,.48,.42),(622,1.,.41,.65),
        (636,.89,.93,.82),(647,.75,.95,.99),(668,.64,.76,1.06),(681,1.,.8,.91),
        (690,.97,.85,1.),(698,.8,.79,.51),(702,.61,.8,.45),(713,1.,.78,.42),(721,.94,.76,.38)],g))
    delta=nodes.new('ShaderNodeVectorMath')
    delta.operation='SUBTRACT'
    nodes.wire(delta.inputs[0],tex.outputs[0])
    delta.inputs[1].default_value=(.50196,.50196,.50196)
    h=nodes.v('DOT_PRODUCT',pull,delta.outputs[0])
    normal=nodes.new('GeometryNodeInputNormal').outputs[0]
    depth=nodes.mul(.035,nodes.mul(h,weight.outputs['Z']))
    nodes.finish(nodes.scale(normal,depth))
    o.modifiers[-1].name='Sleeve pull and gathers'
