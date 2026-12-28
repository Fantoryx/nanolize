"""Finishes of machine 09. Object space in metres, fixed to each moving shell."""
import os
from pathlib import Path
import bpy
import base as B
from region_core_parts import PAINT

def srgb(h):
    if not isinstance(h,str):return (*h[:3],1.)
    rgb=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple((x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4) for x in rgb)+(1.,)

def packed_mask(tag,source,channel):
    # Never let a material on another machine change our data texture into
    # sRGB, or reuse that machine's colour plate as our linear mask. Keep
    # the original JPEG bytes. No JPEG recompression at build time.
    import assets
    name='CORE_'+tag
    im=bpy.data.images.get(name)
    if im is None:
        filename=assets.path(source,channel)
        im=bpy.data.images.load(filename,check_existing=False)
        im.name=name
        im.colorspace_settings.name='Non-Color'
        im.pack()
        im.filepath_raw='//'+name+Path(filename).suffix
    return im

def scratches():
    def take(name):
        return packed_mask('Scuffed_enamel',name,'opacity')
    def tool_marks():
        # Local edge wear, directional scours and the gouge are independent
        # of this coat of fine scratches.
        return None
    if not (Path(os.environ['FILM_ROOT'])/'assets/supply/CORE.json').exists():return tool_marks()
    import supplied
    return supplied.take('CORE',take,tool_marks)

class Shader:
    def __init__(self,name):
        self.mat=bpy.data.materials.new('CORE_'+name)
        self.mat.use_nodes=True
        self.nt=self.mat.node_tree
        self.bs=self.nt.nodes.get('Principled BSDF')
        self.bs.location=(1320,360)
        self.nt.nodes.get('Material Output').location=(1630,360)
    def node(self,kind,x,y):
        n=self.nt.nodes.new('ShaderNode'+kind);n.location=(x,y);return n
    def link(self,val,inp):
        if isinstance(val,bpy.types.NodeSocket):self.nt.links.new(val,inp)
        else:inp.default_value=val
    def noise(self,v,scale,detail,x,y,rough=.6):
        n=self.node('TexNoise',x,y)
        self.link(v,n.inputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]
    def mul(self,u,v,x,y,c=False,op='MULTIPLY',add=None):
        n=self.node('Math',x,y)
        n.operation=op;n.use_clamp=c
        self.link(u,n.inputs[0]);self.link(v,n.inputs[1])
        if add is not None:n.operation='MULTIPLY_ADD'; self.link(add,n.inputs[2])
        return n.outputs[0]
    def mix(self,t,lo,hi,x,y,mode='MIX'):
        n=self.node('MixRGB',x,y)
        n.blend_type=mode
        for inp,v in zip(n.inputs,(t,lo,hi)):self.link(v,inp)
        return n.outputs[0]
    def color(self,value):self.link(value,self.bs.inputs['Base Color'])
    def bump(self,h,dist,amt,normal=None):
        n=self.node('Bump',1050,-540)
        self.link(h,n.inputs['Height'])
        self.link(dist,n.inputs['Distance'])
        self.link(amt,n.inputs['Strength'])
        if normal:self.link(normal,n.inputs['Normal'])
        self.link(n.outputs[0],self.bs.inputs['Normal'])
        return n.outputs[0]

def finish(name,col,rough,metal,coat=False,texture=None):
    sh=Shader(name)
    ps=sh.bs.inputs
    rgb=srgb(col)
    xy=sh.node('TexCoord',-1570,220).outputs['Object']
    low=sh.noise(xy,15,4,-1270,720)
    med=sh.noise(xy,104,4,-1270,380,.67)
    grit=sh.noise(xy,735,2,-1270,-80)
    base=sh.mix(sh.mul(low,2.5,-1000,720,True,add=-.75),srgb([a*.46 for a in rgb]),srgb([a*1.21 for a in rgb]),-710,790)
    dust=sh.mul(med,.53,-950,500,False,add=rough-.265)
    h=sh.mul(med,.46,-950,-100,False,add=grit)
    if texture:
        vec=sh.node('VectorMath',-1270,-490)
        vec.operation='SCALE'
        sh.link(xy,vec.inputs[0]);sh.link(2.,vec.inputs['Scale'])
        sc=sh.node('TexImage',-950,-500)
        sc.image=texture; sc.projection='BOX';sc.projection_blend=.22
        sh.link(vec.outputs[0],sc.inputs[0])
        scratch=sc.outputs[0]
        dust=sh.mul(scratch,.29,-580,200,add=dust)
        h=sh.mul(scratch,-1.85,-580,-130,add=h)
    if coat:
        edge=sh.node('Attribute',-1290,987);edge.attribute_name='CORE_rub'
        val=sh.mul(med,.64,-680,433,add=sh.mul(low,.28,-910,255,add=sh.mul(grit,.18,-905,24)))
        val=sh.mul(edge.outputs['Fac'],.235 if name=='casing' else .206,-462,540,add=val)
        chip=sh.mul(val,20,-242,340,True,add=-14.26)
        nick=sh.mul(val,25,-242,130,True,add=-18.91)
        if texture:
            scratch=sh.mul(scratch,.17 if name in ('iron','dark') else .25,-350,-175,True)
            nick=sh.mul(nick,scratch,0,60,True,'MAXIMUM')
        under=sh.mix(sh.mul(low,4,-472,1090,True,add=-1.42),srgb('432820'),srgb('865442'),-175,930)
        base=sh.mix(chip,base,under,135,770)
        bare=sh.mix(sh.mul(grit,3,-577,1210,True,add=-1.),srgb('463831'),srgb('C5B8A4'),-130,1220)
        base=sh.mix(nick,base,bare,530,710)
        metal=sh.mul(nick,.82,380,230,True,add=metal)
        dust=sh.mul(nick,-.085,530,45,True,add=dust)
        h=sh.mul(chip,-1.85,347,-380,add=h)
        ps['Coat Weight'].default_value=.196 if name in ('red','ox','ruby','dark') else .12
        ps['Coat Roughness'].default_value=.222 if name!='ivory' else .36
    if name=='gum':
        sep=sh.node('SeparateXYZ',-974,-901);sh.link(xy,sep.inputs[0])
        bottom=sh.mul(sep.outputs['Z'],-37,-612,-897,True,add=.96)
        muck=sh.mul(med,1.74,-613,-1140,add=sh.mul(low,.67,-850,-1185))
        muck=sh.mul(muck,1.38,-267,-990,True,add=-1.11)
        base=sh.mix(bottom,base,srgb('665942'),447,964)
        base=sh.mix(muck,base,srgb('504537'),715,883)
        dust=sh.mul(bottom,-.18,274,-1147,add=dust)
        h=sh.mul(muck,-.73,185,-918,add=h)
    if name=='transfer':
        broken=sh.mul(med,.61,0,-720,add=sh.mul(low,.44,0,-960))
        broken=sh.mul(broken,24,240,-720,True,add=-15.38)
        base=sh.mix(broken,base,srgb('9A2329'),722,930)
    if name in ('dark','iron','red','ruby','ox','ivory','transfer','old_nut','casing'):
        # Poly Haven industrial can, used only for the measured pattern of
        # blistering and sheen. Read channel separation to find oxide without
        # transferring any photographed green pigment onto RED.
        vec=sh.node('VectorMath',-1720,-972)
        vec.operation='SCALE'
        sh.link(xy,vec.inputs[0]);sh.link(1/0.72,vec.inputs['Scale'])
        add=sh.node('VectorMath',-1500,-974);add.operation='ADD'
        sh.link(vec.outputs[0],add.inputs[0])
        info=sh.node('NewGeometry',-1800,-1360)
        sh.link(info.outputs['Random Per Island'],add.inputs[1])
        def photograph(channel,y):
            image=packed_mask('Feathered_'+channel,'green_metal_rust',channel)
            photo=sh.node('TexImage',-1220,y)
            photo.image=image;photo.projection='BOX';photo.projection_blend=.18
            sh.link(add.outputs[0],photo.inputs[0])
            return photo.outputs[0]
        measured=photograph('rough',-862)
        patina=photograph('color',-1230)
        split=sh.node('SeparateXYZ',-909,-1296);sh.link(patina,split.inputs[0])
        stain=sh.mul(split.outputs[0],split.outputs[1],-710,-1210,op='SUBTRACT')
        stain=sh.mul(stain,10,-426,-1210,True,add=.463)
        pits=sh.mul(split.outputs[1],-12,-710,-1460,True,add=3.23)
        variation=sh.mul(measured,2.56,-740,-947,add=-1.28)
        if name=='casing':
            # Burnished legs. Hot specular breaks up along each casting's
            # rolled edge. Chalk has dulled the clearcoat on the big faces.
            edge_wear=edge.outputs['Fac']
            variation=sh.mul(variation,.33,241,-1004,add=sh.mul(edge_wear,-.084,70,-867))
            ps['Coat Weight'].default_value=.086
            sh.link(sh.mul(edge_wear,-.139,348,-714,add=.321),ps['Coat Roughness'])
            sh.link(sh.mul(edge_wear,.305,357,-596,add=.231),ps['Specular IOR Level'])
        dust=sh.mul(dust,variation,554,-207,True,op='ADD')
        val=sh.mul(stain,pits,-210,-1050,True,op='ADD')
        base=sh.mix(val,base,sh.mix(pits,srgb('885637'),srgb('321C14'),54,-1297),896,550)
        h=sh.mul(val,-1.42,319,-969,add=h)
        h=sh.mul(variation,2.51,622,-940,add=h)
    sh.color(base)
    sh.link(metal,ps['Metallic']);sh.link(dust,ps['Roughness'])
    normal=sh.bump(h,.00031 if coat else (.000035 if rough<.25 else .00013),.56)
    if coat:sh.link(normal,ps['Coat Normal'])
    return sh.mat

def fire(name,col,intensity):
    sh=Shader('EMIT_'+name)
    sh.color(srgb('54261A'))
    # Ceramic darkens at the rim and the outer edge discolours between turns.
    # The helical wire keeps its own hotter centre colour.
    v=sh.node('TexCoord',-1393,700).outputs['Object']
    sc=sh.node('VectorMath',-1132,717)
    sc.operation='MULTIPLY'
    sh.link(v,sc.inputs[0]);sh.link((0,1.,1.),sc.inputs[1])
    rr=sh.node('VectorMath',-949,773);rr.operation='LENGTH'
    sh.link(sc.outputs[0],rr.inputs[0])
    d=sh.mul(rr.outputs['Value'],1.,-718,688,op='ADD',add=-.0785)
    d=sh.mul(d,d,-465,708)
    cloud=sh.noise(v,53,3,-1098,442)
    surface=sh.noise(v,423,3,-1098,94)
    h=sh.mul(surface,.46,-332,260,add=sh.mul(cloud,1.28,-525,341,add=.015))
    if name=='Burner':
        wash=sh.noise(v,18.63,2,-776,-250)
        wash=sh.mul(wash,.47,-391,-115,add=-.267)
        h=sh.mul(h,.673,-201,188,add=wash)
    else:
        h=sh.mul(h,.84,-201,188,add=.077)
    h=sh.mul(d,-428 if name=='Burner' else -264,-59,681,True,add=h)
    hot=sh.mix(h,srgb('732706') if name=='Burner' else srgb('C6530C'),srgb(col),402,698)
    sh.link(hot,sh.bs.inputs['Emission Color'])
    sh.bump(surface,.00024,.67)
    sh.link(.44,sh.bs.inputs['Roughness'])
    s=sh.bs.inputs['Emission Strength']
    for f,t in B.frames():
        s.default_value=intensity*(.005+.995*B.ramp(t,B.T(276),B.T(288)))
        s.keyframe_insert(data_path='default_value',frame=f)
    B.linear(sh.nt)
    sh.nt.animation_data.action.name='CORE_EMIT_'+name+'_Heat'
    return sh.mat

def materials():
    red,ox,iv,blk,amber=B.PALETTE['RED']
    tex=scratches()
    for name,c,r,m,w in (
        ('red',red,.331,.162,1),('ox',ox,.402,.213,1),('ruby','9D2624',.352,.186,1),
        ('casing','A11E20',.303,.155,1),
        ('ivory',iv,.472,.1,1),('iron','585A5E',.301,.73,1),('dark','32363A',.327,.54,1),
        ('grease','231C18',.168,.25,0),('oil','211D1C',.30,.39,0),('zinc','939088',.351,.8,0),('zn','B9AE9A',.31,.74,0),
        ('rod','C3C6C7',.199,.95,0),('cu','A86437',.364,.74,0),('grit','6A402E',.76,.1,0),
        ('old_nut','988575',.478,.6,0),('dye','BF8C39',.52,.11,0),('gash','674C39',.445,.61,0),('vane','51392A',.31,.65,0),('transfer','C7B999',.565,.08,1),('rubber_dirt','756249',.739,.035,0),('gum','BEB398',.68,.0,0),('rubber','242326',.574,.04,0),('seal','17191A',.37,.045,0)):
        PAINT[name]=finish(name,c,r,m,w,tex if w else None)
    PAINT['heat']=fire('Burner','F57911',4.94)
    PAINT['hot']=fire('Filament','FFA137',7.84)
    return tex
