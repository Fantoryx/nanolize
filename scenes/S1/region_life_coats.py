"""The colour of a wet coat is mostly reflected light. Keep albedos low.

Rest coordinates stick to the animal as it moves. Wetness follows the
common WATER_Z with a ragged limit high above it on the recently wetted hide.
"""
import bpy
import numpy as np
import base
from math import cos
import supplied

HIDE = ('basalt','iron','ox','cow','silver')
BASE_PIGMENT = (
    (.016,.014,.013),(.022,.020,.019),(.012,.011,.011),
    (.014,.013,.012),(.021,.019,.018))
SOAK_HEIGHTS = (.225,.444,.296,.198,.405)


def coat_zones(mesh,i):
    """Rest-space changes in the coat. Keep pale guard hair on the hook
    bones, down the bridge of the nose and in the fine fur around the orbit.
    Silt collects low on the flanks. A wet streak follows each shoulder.
    """
    xyz=np.empty(len(mesh.vertices)*3,dtype=np.float32)
    mesh.attributes['LIFE_rest'].data.foreach_get('vector',xyz)
    x,y,z=xyz.reshape(-1,3).T
    def gauss(t):return np.exp(-t*t)
    def up(d,a,b):
        t=np.clip((d-a)/(b-a),0.,1.)
        return t*t*(3-2*t)
    # Pale eyebrows on the young animals. Leave the skin itself dark
    # immediately around the eyes, nostrils and at the roots of the horns.
    orbit=gauss((y-1.25)/.103)*gauss((z-1.24)/.07)
    bridge=gauss((y-1.335)/.224)*gauss((z-1.235+(y-1.335)*1.011)/.119)
    cheek=gauss((y-1.234)/.086)*gauss((z-1.075)/.092)
    # The pale ridge is broken into patches of hair rather than a stripe.
    # On the wet upper back the broad light is reflected from above.
    # Retain a narrow silver edge of guard hair on the crest of the spine.
    patina=up(z,1.194,1.373)*up(y,.839,.365)
    crest=gauss((x-.039*np.sin(6.12*y+i))/.162)*patina
    tract=gauss((z-1.263-.045*np.sin(7.32*y+1.3*i))/.062)*up(y,.63,-.167)
    shoulder=gauss((y-.466+.44*(z-1.18))/.143)*gauss((z-1.24)/.19)
    haunch=gauss((y+.62-.265*(z-1.13))/.133)*gauss((z-1.251)/.176)
    silver=(.89,.62,.61,.68,.69)[i]*(.394*bridge+1.12*orbit+.178*cheek)
    silver+=(.468,.774,.32,.474,.768)[i]*(.319*patina+.906*crest)
    silver+=.226*shoulder+.193*haunch+tract*(.131,.218,.157,.097,.182)[i]
    silty=gauss((z-.799-.042*np.cos(y*11.+i))/.125)*up(abs(x),.18,.344)
    silty*=up(y,.652,.274)*(.631,.454,.086,.704,.582)[i]
    blade=gauss((y-.519+.282*(z-1.22))/.214)*up(z,.75,1.159)
    rinse=blade*(.72,.46,.87,.36,.94)[i]+patina*(.11,.86,.55,.15,.79)[i]
    rinse+=haunch*(.719,.323,.561,.329,.771)[i]+.296*tract
    out=mesh.attributes.new('LIFE_coat','FLOAT_VECTOR','POINT')
    out.data.foreach_set('vector',np.column_stack((silver,silty,np.minimum(1.,rinse))).astype('f').ravel())



def pigment(name,col,rough=.65):
    m=bpy.data.materials.new('LIFE_'+name)
    m.use_nodes=True
    m.diffuse_color=(*col,1)
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=m.diffuse_color
    bs.inputs['Roughness'].default_value=rough
    return m


class Paint:
    def __init__(self,m):
        tree=m.node_tree
        self.nodes=tree.nodes
        self.link=tree.links.new
        self.bs=self.nodes.get('Principled BSDF')
        coord=self.node('Attribute',-1580,220)
        coord.attribute_name='LIFE_rest'
        self.src=coord.outputs['Vector']

    def node(self,kind,x,y):
        n=self.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n

    def put(self,n,key,v):
        if hasattr(v,'is_output'):self.link(v,n.inputs[key])
        else:n.inputs[key].default_value=v

    def map(self,x,y,v,a,b,c,d):
        n=self.node('MapRange',x,y)
        for i,src in enumerate([v,a,b,c,d]):self.put(n,i,src)
        return n.outputs[0]

    def math(self,x,y,op,a,b):
        n=self.node('Math',x,y)
        n.operation=op
        self.put(n,0,a)
        self.put(n,1,b)
        return n.outputs[0]

    def noise(self,x,y,freq,stretch=(1,1,1),detail=3):
        vs=self.node('VectorMath',x-196,y)
        vs.operation='MULTIPLY'
        self.put(vs,0,self.src)
        self.put(vs,1,stretch)
        n=self.node('TexNoise',x,y)
        self.put(n,'Vector',vs.outputs[0])
        self.put(n,'Scale',freq)
        self.put(n,'Detail',detail)
        self.put(n,'Roughness',.62)
        return n.outputs[0]

    def color(self,x,y,mask,c1,c2):
        n=self.node('MixRGB',x,y)
        self.put(n,0,mask)
        self.put(n,1,(*c1,1))
        self.put(n,2,(*c2,1))
        return n.outputs[0]

    def bump(self,x,y,source,distance,strength):
        n=self.node('Bump',x,y)
        self.put(n,'Strength',strength)
        self.put(n,'Distance',distance)
        self.put(n,'Height',source)
        self.put(self.bs,'Normal',n.outputs[0])


def dark_coats():
    """Directional short hair, not a continuous polished shell."""
    coats={}
    for i,(k,c) in enumerate(zip(HIDE,BASE_PIGMENT)):
        m=pigment(k,c,.48)
        p=Paint(m)
        stain=p.noise(-1160,380,2.44+i*.27,(1.49,1.48,.87))
        # The hair lies in short clumps, brushed aft. Combine this texture
        # with the larger islands of dry grey rather than an even sheen.
        hair=p.noise(-1150,-225,12.36+i,(1.512,.62,1.729),2.56)
        shade=p.math(-897,351,'ADD',stain,hair)
        light=p.map(-708,369,shade,.763,1.242,0,1)
        tone=p.color(-489,339,light,[.306*v for v in c],[1.193*v for v in c])
        zones=p.node('Attribute',-1435,1496)
        zones.attribute_name='LIFE_coat'
        strands=p.node('SeparateXYZ',-1192,1500)
        p.put(strands,0,zones.outputs['Vector'])
        silver,silt,rinse=strands.outputs[:3]
        grey=p.math(-721,1280,'MULTIPLY',silver,p.map(-949,1289,hair,.337,.67,.27,1.))
        dust=p.math(-731,1078,'MULTIPLY',silt,p.map(-946,1035,stain,.416,.633,.08,.92))
        brush=p.node('MixRGB',-480,1261)
        p.put(brush,0,grey)
        p.put(brush,1,tone)
        p.put(brush,2,(.145,.137,.122,1.) if i!=1 else (.136,.142,.155,1.))
        washed=p.node('MixRGB',-259,1108)
        p.put(washed,0,dust)
        p.put(washed,1,brush.outputs[0])
        p.put(washed,2,(.097,.063,.039,1))
        # Vertical position only sets the present water line. Splashed
        # shoulders and the upper back remain glossy as they emerge.
        xyz=p.node('SeparateXYZ',-1170,767)
        p.put(xyz,0,p.node('NewGeometry',-1400,828).outputs['Position'])
        boundary=p.map(-883,744,stain,.26,.74,-.317,.219)
        level=p.math(-669,753,'ADD',xyz.outputs[2],boundary)
        top=base.WATER_Z+SOAK_HEIGHTS[i]
        water=p.map(-447,810,level,top-.048,top+.076,1.,0.)
        wet=p.node('MixRGB',-200,680)
        wet.blend_type='MULTIPLY'
        p.put(wet,0,water)
        p.put(wet,1,washed.outputs[0])
        p.put(wet,2,(.535,.578,.643,1))
        p.put(p.bs,'Base Color',wet.outputs[0])
        p.put(p.bs,'IOR',1.285)
        dry=p.map(-717,-74,hair,.268,.759,.506,.814)
        splash=p.math(-715,-591,'MULTIPLY',rinse,p.map(-952,-633,stain,.32,.652,.38,1.))
        gloss=p.math(-502,-369,'MAXIMUM',water,splash)
        v=p.map(-454,-105,gloss,0,1,0.,.192 if i in (1,4) else .215)
        r=p.math(-213,-74,'SUBTRACT',dry,v)
        p.put(p.bs,'Roughness',r)
        coat=p.map(-223,-308,gloss,0,1,.024,.401 if i in (1,4) else .336)
        p.put(p.bs,'Coat Weight',coat)
        p.put(p.bs,'Coat Roughness',p.map(-447,-537,hair,.344,.675,.261,.527))
        p.put(p.bs,'Coat IOR',1.34)
        p.put(p.bs,'Sheen Weight',p.map(-191,-787,rinse,0.,1.,.005,.139))
        p.put(p.bs,'Sheen Roughness',.57)
        p.bump(-210,194,hair,.016,.682)
        coats[k]=m
    return coats


def patterned(name,col):
    """Weathering scales follow the rest surface, also across moving joints."""
    cloth=name in {'sash','facing','turban','flax','bone','canvas','linen','chalk','charcoal','teal','cloth','rug','madder','coffee'}
    fur=name in {'gold','umber','mane'}
    plank=name in {'tar','oak','worn','edge'}
    horn=name in {'horn','tip','hornbase','growth','canal','siltDry','poll'}
    rough=dict(eye=.137,nose=.323,lip=.453,rim=.526,skin=.592,silt=.357,siltDry=.531).get(name,.68)
    m=pigment(name,col,rough)
    if name=='cornea':
        # Smooth water film on a dark eye. The catchlight is the real sky.
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['IOR'].default_value=1.379
        bs.inputs['Roughness'].default_value=.081
        return m
    if name=='nose':
        p=Paint(m)
        texture=p.noise(-870,124,57,(1.,1.42,1.),2.73)
        gloss=p.map(-491,88,texture,.31,.701,.211,.448)
        p.put(p.bs,'Roughness',gloss)
        p.put(p.bs,'IOR',1.361)
        p.bump(-308,-202,texture,.002,.518)
        return m
    if not any((cloth,fur,plank,horn)):return m
    p=Paint(m)
    if cloth:
        base_rough=.803
        # Gently washed-out exposed fabric and threadbare sections of the rug.
        broad=p.noise(-1111,441,4.37,(.79,1.66,.7),3.8)
        fine=p.noise(-1100,-104,49,(1.,1.,.57),2.65)
        amp=.28 if name in ('chalk','linen') else (.58 if name=='cloth' else .373)
        relief=.002
        p.put(p.bs,'Sheen Weight',.132 if name in ('cloth','rug') else .087)
        p.put(p.bs,'Sheen Roughness',.663)
        p.put(p.bs,'IOR',1.36)
    elif fur:
        base_rough=.696
        broad=p.noise(-1100,442,2.51,(1.5,1.2,1.9),4.4)
        fine=p.noise(-1112,-104,22,(1.94,1.67,.62))
        amp=.539;relief=.006
        p.put(p.bs,'Sheen Weight',.174)
        p.put(p.bs,'Sheen Roughness',.587)
    elif plank:
        broad=p.noise(-1110,441,6.771,(1.73,.45,3.2))
        fine=p.noise(-1109,-112,21,(2.73,.24,2.16))
        base_rough=.524 if name=='tar' else .67
        amp=.44;relief=.003
        p.put(p.bs,'IOR',1.441)
    else:
        broad=p.noise(-1110,444,5.92,(.766,.92,2.88))
        fine=p.noise(-1101,-112,39,(1.12,1.02,1.34))
        base_rough=.454
        amp=.512;relief=.002
    shade=p.math(-847,319,'ADD',fine,broad)
    fac=p.map(-631,412,shade,.621,1.334,0,1)
    tone=p.color(-399,414,fac,[v*(1-amp) for v in col],
                       [min(.84,v*(1+amp)) for v in col])
    gloss=p.map(-667,7,broad,.244,.743,base_rough-.148,base_rough+.13)
    p.put(p.bs,'Roughness',gloss)
    p.bump(-255,-179,fine,relief,.536)
    if name in ('gold','chalk','charcoal','teal','flax','facing'):
        # Dust on the hem and legs, darker staining on the rider's tucked cloth.
        pos=p.node('SeparateXYZ',-1098,822)
        p.put(pos,0,p.src)
        z=p.math(-644,836,'ADD',pos.outputs['Z'],p.map(-851,722,broad,.284,.74,-.086,.107))
        foot={'flax':.71,'teal':.246,'charcoal':.185,'chalk':1.18,'facing':1.089,'gold':.313}[name]
        worn=p.map(-449,831,z,foot-.055,foot+.097,.31,0.)
        dust=p.node('MixRGB',-183,705)
        p.put(dust,0,worn)
        p.put(dust,1,tone)
        p.put(dust,2,(.231,.156,.097,1) if name!='chalk' else (.211,.165,.117,1))
        tone=dust.outputs[0]
    p.put(p.bs,'Base Color',tone)
    return m


def materials():
    # The directional coat shader uses procedural textures.
    p=supplied.take('LIFE',lambda _name:dark_coats(),dark_coats)
    for k,c in dict(
        gold=(.347,.179,.068), umber=(.114,.061,.033), cloth=(.321,.035,.019),
        jaw=(.09,.058,.041),rope=(.29,.168,.079),canvas=(.21,.136,.076),
        teal=(.027,.196,.246), charcoal=(.031,.031,.041),linen=(.625,.537,.409),
        chalk=(.39,.401,.378),turban=(.515,.483,.413),
        sash=(.274,.233,.172),facing=(.293,.282,.244),skin=(.172,.076,.033), eye=(.006,.004,.003),
        horn=(.073,.064,.05),tip=(.316,.271,.203), nose=(.021,.017,.017),
        nostril=(.004,.003,.003),cornea=(.0037,.002,.0014),
        edge=(.207,.128,.066),pitch=(.022,.014,.011),
        tar=(.032,.021,.016), oak=(.114,.059,.029), worn=(.269,.14,.059),
        flax=(.234,.161,.099),beard=(.026,.016,.011),bone=(.421,.372,.299),
        darn=(.078,.29,.304),slate=(.078,.067,.067),
        selvedge=(.394,.123,.05),rug=(.089,.051,.035),madder=(.168,.015,.012),
        hemp=(.127,.071,.029),band=(.517,.311,.102),harness=(.082,.036,.022),
        coffee=(.107,.085,.053),callus=(.199,.093,.044),mane=(.266,.104,.042),
        hornbase=(.048,.042,.031),growth=(.121,.103,.083),rim=(.11,.081,.06),
        hornchip=(.195,.149,.109),crease=(.012,.008,.006),
        canal=(.054,.036,.024),hock=(.054,.045,.039),
        switch=(.021,.015,.012),silt=(.061,.039,.028),siltDry=(.127,.091,.056),
        lip=(.061,.049,.044),poll=(.052,.042,.031)
    ).items():
        p[k]=patterned(k,c)
    return p
