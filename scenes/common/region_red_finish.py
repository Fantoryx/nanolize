"""Lacquer, down to the rolled edge. No world-space noise on moving parts."""
import bpy, os, math
import base as B
import region_red_patina as patina

FILAMENT_POWER=7.5
MARKER_POWER=2.0
def colour(h):
    srgb=(int(h[k:k+2],16)/255 for k in (0,2,4))
    return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in srgb)+(1.,)

def mill():
    """Use the relief of flaked steel only. The supplied hazard stripes do not belong to 09."""
    def rolled():
        return {}
    if not os.path.exists(os.path.join(os.environ['FILM_ROOT'], 'assets/supply/RED.json')):return rolled()
    import assets, supplied
    def library(name):
        if name!='acg_paintedmetal016':raise ValueError('unreviewed finish')
        data={}
        for key in ('disp','rough'):
            im=assets.image(assets.path(name,key),'Non-Color')
            if not im.users:im.name='RED_Lacquer_'+key
            data[key]=im
        return data
    return supplied.take('RED',library,rolled)

class Finish:
    def __init__(self,name,c,r=.46,metal=.0):
        mat=bpy.data.materials.new('RED_'+name)
        mat.diffuse_color=colour(c)
        mat.use_nodes=True
        self.mat=mat
        self.nt=mat.node_tree
        self.bs=self.nt.nodes['Principled BSDF']
        self.feed(colour(c),self.bs.inputs['Base Color'])
        self.feed(r,self.bs.inputs['Roughness'])
        self.feed(metal,self.bs.inputs['Metallic'])
        self.i=0
        self.uv=self.node('TexCoord').outputs['Object']
    def feed(self,a,b):
        if isinstance(a,bpy.types.NodeSocket):self.nt.links.new(a,b)
        else:b.default_value=a
    def node(self,kind):
        n=self.nt.nodes.new('ShaderNode'+kind)
        n.location=(-2200+self.i//6*210,640-(self.i%6)*350)
        self.i+=1
        return n
    def math(self,op,a,b,clamp=False):
        n=self.node('Math')
        n.operation=op
        self.feed(a,n.inputs[0])
        self.feed(b,n.inputs[1])
        n.use_clamp=clamp
        return n.outputs[0]
    def attr(self,name): 
        n=self.node('Attribute')
        n.attribute_name='RED_'+name
        return n.outputs['Fac']
    def add(self,a,b):return self.math('ADD',a,b)
    def sub(self,a,b):return self.math('SUBTRACT',a,b)
    def mul(self,a,b):return self.math('MULTIPLY',a,b)
    def ramp(self,v,lo,hi):
        return self.math('MULTIPLY',self.sub(v,lo),1/(hi-lo),True)
    def mix(self,v,a,b,mode='MIX'):
        n=self.node('MixRGB')
        n.blend_type=mode
        for i,k in enumerate((v,a,b)):
            if isinstance(k,str):k=colour(k)
            elif i and isinstance(k,(int,float)):k=(k,k,k,1.)
            self.feed(k,n.inputs[i])
        return n.outputs[0]
    def noise(self,scale,detail=4,rough=.61,uv=None):
        n=self.node('TexNoise')
        self.feed(self.uv if uv is None else uv,n.inputs['Vector'])
        self.feed(scale,n.inputs['Scale'])
        self.feed(detail,n.inputs['Detail'])
        self.feed(rough,n.inputs['Roughness'])
        return n.outputs['Fac']
    def mapped(self,image,scale):
        n=self.node('TexImage')
        n.image=image
        n.projection='BOX'
        n.projection_blend=.17
        tc=self.node('VectorMath')
        tc.operation='SCALE'
        self.feed(self.uv,tc.inputs[0])
        self.feed(scale,tc.inputs['Scale'])
        self.feed(tc.outputs[0],n.inputs['Vector'])
        return n.outputs[0]
    def bump(self,v,h,st):
        n=self.node('Bump')
        self.feed(v,n.inputs['Height'])
        self.feed(h,n.inputs['Distance'])
        self.feed(st,n.inputs['Strength'])
        self.feed(n.outputs[0],self.bs.inputs['Normal'])
    def prop(self,name,v):self.feed(v,self.bs.inputs[name])

def paint(key,c,r=.44,metal=.1,*,flaked=None,wear=.8,inscription=None,marks=None):
    """Enamel over zinc-rich primer. Roll chips around edges. Separate scuffed
    paint, exposed primer, bright cuts, oxide and carbonised steel."""
    f=Finish(key,c,r,metal)
    field=f.noise(24.,5,.63)
    flakes=f.noise(176.,5,.72)
    fine=f.noise(1450.,3,.68)
    if flaked:
        chip=f.mapped(flaked['disp'],3.25)
        scuff=f.mapped(flaked['rough'],3.25)
    else:chip,scuff=f.noise(117,3),field
    edge=f.attr('Edge')
    heat=f.attr('Heat')
    broad=f.sub(field,.5)
    detail=f.sub(flakes,.5)
    sand=f.sub(fine,.5)
    weargrain=f.add(f.mul(detail,1.23),f.add(f.mul(sand,.75),f.mul(broad,.78)))
    tooth=f.add(f.mul(f.sub(chip,.32),.62),weargrain)
    dirt=f.add(f.mul(.4,broad),f.mul(.61,detail))
    score=f.mul(edge,.62*wear)
    lid=key=='Service vermilion'
    if marks:
        pits,wash,bright=patina.read(f,marks,roof=lid)
        front=f.attr('Front')
        pits=f.mul(pits,front)
        wash=f.mul(wash,front)
        bright=f.mul(bright,front)
        dirt=f.add(dirt,wash)
        score=f.add(score,f.add(f.mul(pits,.92),f.mul(bright,.73)))
    base=c
    if inscription:
        # The stencil and its bridges are a second paint pass on the pressing.
        ink=f.add(f.attr('Paint'),f.add(f.mul(weargrain,.82),f.mul(sand,.72)))
        if marks:
            ink=f.sub(ink,f.add(f.mul(pits,1.9),f.mul(bright,.91)))
        spray=f.ramp(ink,-.98,0.)
        core=f.ramp(ink,-.12,.11)
        mask=f.mix(f.ramp(tooth,.26,.59),core,f.mul(.13,spray))
        base=f.mix(spray,c,inscription)
        base=f.mix(.8,base,f.mix(mask,c,inscription))
        score=f.add(score,f.mul(f.attr('Wear'),.7))
        dirt=f.add(dirt,f.attr('Dirt'))
    dust=f.ramp(dirt,-.09,1.1)
    # A little more specular definition in the clean, rubbed arc.
    wipe=f.ramp(dirt,-.08,-.79)
    brightness=f.add(.86,f.add(f.mul(broad,.94),f.add(f.mul(detail,.53),f.mul(f.sub(scuff,.5),.28))))
    if marks:
        # Differentiate the dusty sun-bleached ivory, stove enamel and
        # chemically blackened covers. The paint is thinner on raised edges.
        brightness=f.mul(brightness,{'Kiln ivory':.79,'Gill covers':.72}.get(key,.91))
        brightness=f.mul(brightness,f.add(1,f.mul(weargrain,.48)))
    if lid:
        # Grimy old oxide on the horizontal panel remains visible through
        # the newer stencil coat, most strongly at breaks in the clear film.
        veil=f.ramp(f.add(weargrain,f.mul(f.sub(scuff,.54),.73)),-.4,.45)
        loss=f.add(f.mul(.12,veil),f.mul(.18,f.sub(1.,mask)))
        brightness=f.sub(brightness,loss)
    base=f.mix(1,base,brightness,'MULTIPLY')
    silt='432817'
    if inscription:
        # Dust in the recesses is a mixture of oxide, grit and oil. A
        # dark nucleus remains after a lighter wash has drained away.
        bank=f.add(f.mul(f.sub(scuff,.54),.34),f.mul(weargrain,.51))
        ochre={'Kiln ivory':'67523E','Gill covers':'4B433A',
               'Lower pressing':'6B4841','Service vermilion':'5C4037'}.get(key,'5A321F')
        silt=f.mix(f.ramp(f.add(bank,f.mul(dirt,.32)),.19,.58),ochre,'271C18')
        dust=f.ramp(f.add(dirt,f.mul(bank,.37)),-.112,1.03)
    base=f.mix(dust,base,silt)
    base=f.mix(f.mul(.067 if marks else .16,wipe),base,c,'ADD')
    # Close loss follows the scratch, pitted rust behind the primer lip.
    acc=f.add(f.add(score,f.mul(heat,.93)),tooth)
    worn=f.ramp(acc,.506,.578)
    bare=f.ramp(acc,.59,.639)
    oxide=f.ramp(f.add(field,f.mul(scuff,.32)),.47,.86)
    corrosion=f.mix(oxide,'291C19','955338')
    alloy=f.mix(flakes,'423D38','AAA59A')
    patch=f.ramp(f.add(f.sub(field,f.mul(.12,heat)),f.mul(.5,detail)),.43,.52)
    layer=f.mix(patch,corrosion,alloy)
    layer=f.mix(f.ramp(f.add(heat,weargrain),.7,1.28),layer,'180F0C')
    coat=f.mix(worn,base,'AE9174')
    coat=f.mix(bare,coat,layer)
    metallic=f.mix(bare,metal,f.mix(patch,.29,.84))
    rough=f.add(r,f.add(f.mul(broad,.29),f.add(f.mul(f.sub(scuff,.5),.18),f.mul(detail,.3))))
    rough=f.add(rough,f.sub(f.mul(.18,dust),f.mul(.12,wipe)))
    rough=f.mix(bare,rough,f.mix(patch,.69,.33))
    if inscription or key=='Thermal hood':
        # Scale on the burned periphery has lost the shine of the bare, 
        # freshly cut steel visible further down the same scratch.
        drying=f.ramp(f.add(heat,f.mul(detail,.86)),.28,.86)
        fan=(key=='Thermal hood')
        gloss=.081 if lid else (.28 if fan else .38)
        f.prop('Specular IOR Level',f.mix(drying,gloss,.095))
        metallic=f.mix(drying,metallic,.05)
        rough=f.mix(drying,rough,.76)
        coat=f.mix(f.mul(drying,.93 if fan else .47),coat,'251310')
    if marks:
        # Iron oxide eats through in islands. It clings under a rolled
        # edge but gives way to silver scuffs in the stroke's direction.
        salts=f.noise(648.,4,.74)
        clump=f.add(f.mul(detail,.83),f.mul(f.sub(salts,.5),.77))
        scab=f.ramp(f.add(f.add(pits,f.mul(.65,heat)),clump),.41,.56)
        scab=f.mul(scab,f.ramp(f.add(pits,heat),.035,.32))
        depth=f.add(f.mul(heat,.48),f.add(f.mul(pits,.48),clump))
        corrosion=f.mix(f.ramp(depth,.21,.69),'754128','291D19')
        corrosion=f.mix(f.ramp(f.add(fine,clump),.48,.83),corrosion,'150F0E')
        coat=f.mix(scab,coat,corrosion)
        rough=f.mix(scab,rough,f.add(.41,f.mul(.59,fine)))
        metallic=f.mix(scab,metallic,.17)
        steel=f.ramp(f.add(bright,f.mul(1.14,clump)),.21,.63)
        steel=f.mul(steel,f.ramp(bright,.03,.29))
        coat=f.mix(steel,coat,f.mix(salts,'3C3633','BBB8B5'))
        metallic=f.mix(steel,metallic,.92)
        rough=f.mix(steel,rough,f.add(.221,f.mul(.26,fine)))
        if key=='Gill covers':
            burnished=f.ramp(f.add(edge,f.add(f.mul(detail,.72),broad)),.42,.95)
            burnished=f.mul(burnished,.81)
            coat=f.mix(burnished,coat,f.mix(fine,'565552','969591'))
            metallic=f.mix(burnished,metallic,.92)
            rough=f.mix(burnished,rough,.265)
    if key in ('Service vermilion','Rolled cheeks','Folded ivory','Thumb catch','Kiln red'):
        # A varied glaze over the intact enamel. The flattened upper face
        # of the lid is the dullest part, side returns still take a polish.
        gloss=f.mul(f.sub(1.,worn),f.ramp(f.add(dirt,f.mul(weargrain,.43)),.56,-.19))
        if lid:
            # Preserve the worn matte area under the numerals. The thin
            # polish left at the return catches a moving reflection.
            coords=f.node('SeparateXYZ')
            f.feed(f.uv,coords.inputs[0])
            y=f.math('ABSOLUTE',coords.outputs[1],0.)
            gloss=f.mul(gloss,f.ramp(y,.083,.103))
        f.prop('Coat Weight',f.mul(gloss,.16 if lid or key=='Thumb catch' else .28))
        f.prop('Coat Roughness',f.add(.103,f.mul(.28,flakes)))
    if key=='Thermal hood':
        # Return on the stamped slots is rubbed down to dark steel.
        contact=f.ramp(f.add(edge,f.add(detail,broad)),.51,.97)
        contact=f.mul(contact,f.ramp(heat,.84,.18))
        coat=f.mix(contact,coat,f.mix(scuff,'56504E','8D8B87'))
        rough=f.mix(contact,rough,.26)
        metallic=f.mix(contact,metallic,.81)
    f.prop('Base Color',coat)
    f.prop('Metallic',metallic)
    f.prop('Roughness',rough)
    bump=f.add(f.add(f.mul(chip,.33),f.mul(fine,.24)),f.mul(flakes,.47))
    if inscription:bump=f.add(bump,f.mul(.16,mask))
    if marks:
        bump=f.add(bump,f.mul(scab,f.mul(clump,1.9)))
        bump=f.sub(bump,f.add(f.mul(pits,.31),f.mul(bright,.52)))
        bump=f.add(bump,f.mul(wash,.117))
    f.bump(f.sub(bump,f.mul(worn,.32)),.00066 if marks else .00057,.58 if marks else .5)
    return f.mat

def stock(key,c,r,z):
    f=Finish(key,c,r,z)
    p=f.noise(113,5,.69)
    g=f.noise(1150,2,.68)
    f.prop('Base Color',f.mix(1,c,f.add(.02,f.add(p,f.mul(.82,g))),'MULTIPLY'))
    f.prop('Roughness',f.add(r-.33,f.add(f.mul(.40,p),f.mul(.26,g))))
    f.bump(f.add(g,p),.00012,.32)
    return f.mat

def pitted(key,c,r,z,data):
    # Zinc over low-carbon stampings. Orange oxidation shows through pinholes
    # on parts that have lost the plate and are beginning to pit.
    f=Finish(key,c,r,z)
    fine=f.noise(1131.,2,.67)
    crust=f.noise(204.,5,.69)
    patches=f.noise(44.,4,.68)
    grit=f.mapped(data['rough'],5.11) if data else patches
    height=f.mapped(data['disp'],5.11) if data else crust
    dirt=f.add(f.sub(crust,.5),f.mul(.38,f.sub(fine,.5)))
    fall=f.add(f.add(f.mul(patches,.69),f.mul(grit,.32)),dirt)
    oxide=f.ramp(fall,.724,.84)
    tint=f.mix(f.ramp(crust,.28,.72),'473828','8C857C')
    col=f.mix(.31,c,tint)
    col=f.mix(1,col,f.add(.95,dirt),'MULTIPLY')
    patina=f.mix(fall,'8A5A39','34201C')
    f.prop('Base Color',f.mix(oxide,col,patina))
    f.prop('Metallic',f.mix(oxide,z,.21))
    gloss=f.add(r,f.add(f.mul(dirt,.51),f.mul(.23,f.sub(grit,.67))))
    f.prop('Roughness',f.mix(oxide,gloss,.69))
    height=f.add(f.add(f.mul(fine,.37),f.mul(crust,.4)),f.mul(height,.75))
    f.bump(f.sub(height,f.mul(oxide,.33)),.00027,.53)
    return f.mat

def cover(marks):
    f=Finish('Fumed silica','CFAF8B',.19,.01)
    # Lightly rolled glass. The optical path is guarded by the steel grid.
    streak=f.noise(93.,4,.67)
    p=f.noise(603.,2,.7)
    # Dry grit on the lower seal. A low angle picks up the wiped dome.
    grit=f.noise(1730.,2,.69)
    bank=f.add(f.attr('Heat'),f.sub(f.add(p,streak),1.))
    _,deposit,cut=patina.read(f,marks)
    # Fine scores are on the outside of the window.
    cut=f.mul(cut,f.attr('Edge'))
    bank=f.add(bank,f.mul(deposit,.58))
    dust=f.ramp(f.add(bank,f.mul(f.sub(grit,.5),1.15)),.49,1.19)
    f.prop('Base Color',f.mix(f.ramp(dust,0,.57),'FFFAEF','40261D'))
    f.prop('Transmission Weight',f.sub(1.,f.mul(.31,dust)))
    f.prop('IOR',1.5)
    frost=f.add(f.mul(dust,.29),f.mul(cut,.55))
    f.prop('Roughness',f.add(f.add(.128,f.mul(.292,streak)),frost))
    height=f.add(f.add(streak,f.mul(p,.32)),f.mul(dust,.51))
    f.bump(f.sub(height,f.mul(cut,1.95)),.00011,.27)
    # Cycles can't directly sample the source through the two refracting
    # surfaces. Approximate the nearly parallel sheet for shadow rays only.
    passing=f.node('BsdfTransparent')
    f.feed(f.mix(dust,'FAF7EF','A7775F'),passing.inputs[0])
    mix=f.node('MixShader')
    f.feed(f.node('LightPath').outputs['Is Shadow Ray'],mix.inputs[0])
    f.feed(f.bs.outputs[0],mix.inputs[1])
    f.feed(passing.outputs[0],mix.inputs[2])
    f.feed(mix.outputs[0],f.nt.nodes['Material Output'].inputs['Surface'])
    return f.mat

def gauze():
    # Steel wire, copper flash exposed on the inside of the bend. A worn
    # oxide skin faces out, so a fine warm line survives on the far edge.
    f=Finish('Drawn wire','45251A',.3,.94)
    grit=f.noise(735.,3)
    edge=f.node('LayerWeight').outputs['Facing']
    plating=f.ramp(f.add(edge,f.mul(f.sub(grit,.5),.27)),.09,.53)
    f.prop('Base Color',f.mix(plating,'362C2A','E59D60'))
    f.prop('Roughness',f.add(.16,f.mul(grit,.22)))
    f.bump(grit,.00008,.29)
    return f.mat

def edging():
    """Folded brass with much of its nickel worn through in the middle."""
    f=Finish('Polished return','A57543',.19,.94)
    worn=f.attr('Heat')
    pits=f.noise(237.,5,.72)
    wear=f.ramp(f.add(f.mul(f.sub(pits,.5),1.38),worn),.22,.81)
    f.prop('Base Color',f.mix(wear,'53514D','A16037'))
    f.prop('Roughness',f.add(.111,f.mul(.283,pits)))
    f.bump(pits,.00015,.35)
    return f.mat

def guide():
    f=Finish('Ground pin','AFAAA1',.22,.93)
    v=f.node('VectorMath')
    v.operation='MULTIPLY'
    f.feed(f.uv,v.inputs[0])
    f.feed((1.,1.,.039),v.inputs[1])
    track=f.noise(1450.,2,.63,v.outputs[0])
    wash=f.noise(133.,4)
    f.prop('Roughness',f.add(.066,f.add(f.mul(.13,wash),f.mul(.153,track))))
    f.prop('Base Color',f.mix(f.ramp(f.add(wash,track),.71,1.39),'77685D','CCCAC8'))
    f.bump(track,.000045,.29)
    return f.mat

def cold_steel():
    # Where a file ran down the edges of the link, there is a narrow
    # polished bevel. In the pits the old blackening is largely intact.
    f=Finish('Cotter steel','6F7074',.31,.77)
    tool=f.noise(750.,4,.65)
    stain=f.noise(131.,5,.67)
    rubbed=f.ramp(f.add(f.attr('Edge'),f.sub(stain,.51)),.26,.97)
    rust=f.ramp(f.add(stain,f.mul(.42,tool)),.77,.93)
    bed=f.mix(stain,'343338','908B7F')
    colour=f.mix(rubbed,bed,'BCB5A3')
    f.prop('Base Color',f.mix(rust,colour,'4A2B1D'))
    f.prop('Metallic',f.mix(rust,.88,.2))
    f.prop('Roughness',f.add(f.mix(rubbed,.26,.125),f.add(f.mul(tool,.23),f.mul(rust,.33))))
    f.bump(f.sub(f.add(tool,stain),f.mul(rust,.55)),.00025,.59)
    return f.mat

def live(name,c,pulse=True):
    f=Finish('EMIT_'+name,'672815',.31,.38)
    if name=='Emitter':
        face=f.node('LayerWeight').outputs['Facing']
        # Hot centre with an orange envelope and darker ends where the
        # ceramic end caps take heat away from the tube.
        hot=f.mix(f.ramp(face,.005,.202),'FFD05A','FB8913')
        hot=f.mix(f.ramp(face,.145,.47),hot,'A33303')
        tube=f.mix(f.attr('Heat'),hot,'B84705')
        f.prop('Emission Color',tube)
    elif name=='Sodium':
        # The turns farther from the cathode cool off first.
        t=f.ramp(f.add(f.attr('Heat'),f.mul(f.sub(f.noise(136.,2),.5),.49)),.0,1.)
        f.prop('Emission Color',f.mix(t,'451707','C65A10'))
    else:
        f.prop('Emission Color',colour(c))
    power=f.bs.inputs['Emission Strength']
    power.default_value=MARKER_POWER
    if pulse:
        f.mat.cycles.emission_sampling='FRONT'
        for frame,t in B.frames():
            power.default_value=FILAMENT_POWER*B.eye(t)**2
            power.keyframe_insert('default_value',frame=frame)
        f.nt.animation_data.action.name='RED_EMIT_'+name+'_drive'
        B.linear(f.nt)
    return f.mat

def materials():
    red,ox,ivory,iron,amber=B.PALETTE[B.RED]
    millscale=mill()
    damage=patina.make()
    return dict(glass=cover(damage),red=paint('Kiln red',red,.47,.19,flaked=millscale),
        cap=paint('Cooling cover','9A2225',.42,.21,flaked=millscale,inscription='9A2225'),
        stripe=paint('Cheek stripe',ox,.47,.16,flaked=millscale,inscription=ivory),
        case=paint('Rolled cheeks','AA2229',.37,.15,flaked=millscale,inscription=red),
        visor=paint('Kiln ivory','BEB494',.396,.1,flaked=millscale,inscription='991819',marks=damage),
        lid=paint('Service vermilion','A82025',.465,.038,flaked=millscale,inscription='CBBF9F',marks=patina.make(True)),
        release=paint('Thumb catch','802123',.484,.14,flaked=millscale,inscription='CFC29F'),
        chin=paint('Lower pressing','A7262C',.366,.14,flaked=millscale,inscription='D8CAAC',marks=damage),
        jaw=paint('Gill covers','484D51',.358,.62,flaked=millscale,inscription='302A2C',wear=.53,marks=damage),
        vent=paint('Thermal hood','5F171C',.36,.26,flaked=millscale),
        dark=paint('Oxide',ox,.5,flaked=millscale),cream=paint('Cab enamel',ivory,.43,flaked=millscale),
        hem=paint('Folded ivory',ivory,.483,.08,flaked=millscale,inscription=ivory,wear=.65),
        gun=paint('Parkerised',iron,.43,.55,wear=.56),
        steel=pitted('Cast steel','676863',.39,.83,millscale), 
        black=stock('Lamp black','17181B',.49,.24),
        tape=stock('Cloth repair','66443C',.73,.016),
        silk=stock('Neoprene','242326',.64,.06),
        zinc=pitted('Dull zinc','9C9891',.34,.82,millscale),
        oil=stock('Spent oil','422410',.23,.12),
        witness=stock('Nut seal','D5C592',.56,.06),
        bright=stock('Ram chrome','BFC4C1',.20,.94),
        wire=gauze(),
        lip=edging(),
        link=cold_steel(),
        drawn=guide(),
        recess=stock('Blackened brass','42322A',.295,.72),
        reflector=stock('Burnt copper','832F17',.29,.7),
        copper=stock('Copper oxide','653D2D',.3,.83),
        soot=stock('Coke','32201D',.69,.14),
        amber=live('Sodium',amber),bar=live('Emitter','FFAC51'),
        marker=live('Witness',amber,False))
