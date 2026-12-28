"""Small shader utilities and printed/dyed fibre finishes."""
import math
import numpy as np
import bpy, assets, supplied
from region_guests import GARDENER, HOST, GRAN, PREFIX, TEES, DENIM, hk, rgb, material
from region_guests_fabric import vertex_float, fade

PRINT_SIZE=512
PRINT_SEED=445

class Shader:
    def __init__(self,m):
        self.m=m
        self.N=m.node_tree.nodes
        self.L=m.node_tree.links
        self.p=hk._principled(m)
        self.rest=self.attr('rest_position','Vector')

    def node(self,k):
        return self.N.new('ShaderNode'+k)

    def put(self,a,b):
        if hasattr(a,'node'):self.L.new(a,b)
        else:
            if isinstance(a,str):a=(*rgb(a),1.)
            if isinstance(a,(tuple,list)) and len(a)==3 and b.type=='RGBA':a=(*a,1.)
            b.default_value=a

    def into(self,k,value):
        self.put(value,self.p.inputs[k])

    def get(self,k):
        i=self.p.inputs[k]
        return i.links[0].from_socket if i.links else i.default_value

    def attr(self,name,socket='Fac'):
        a=self.node('Attribute');a.attribute_name=name
        return a.outputs[socket]

    def math(self,op,a,b=0,c=0,clamp=False):
        m=self.node('Math');m.operation=op;m.use_clamp=clamp
        for i,x in enumerate((a,b,c)):self.put(x,m.inputs[i])
        return m.outputs[0]

    def blend(self,f,a,b,mode='MIX'):
        m=self.node('MixRGB');m.blend_type=mode
        for i,x in enumerate((f,a,b)): self.put(x,m.inputs[i])
        return m.outputs[0]

    def times(self,a,b):
        return self.math('MULTIPLY',a,b)

    def add(self,a,b):
        return self.math('ADD',a,b)

    def lin(self,a,b,c,clamp=False):
        return self.math('MULTIPLY_ADD',a,b,c,clamp)

    def map(self,val,a,b,c=0,d=1):
        return self.lin(self.math('MULTIPLY_ADD',val,1/(b-a),-a/(b-a),True),d-c,c)

    def scale(self,v,s):
        m=self.node('VectorMath');m.operation='MULTIPLY'
        self.put(v,m.inputs[0]);self.put(s,m.inputs[1])
        return m.outputs[0]

    def noise(self,scale,vec=None,detail=3.):
        n=self.node('TexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        self.put(self.rest if vec is None else vec,n.inputs[0])
        return n.outputs['Fac']

    def bump(self,height,distance,strength=.3):
        m=self.node('Bump')
        self.put(height,m.inputs['Height'])
        m.inputs['Strength'].default_value=strength
        m.inputs['Distance'].default_value=distance
        if self.p.inputs['Normal'].is_linked:self.put(self.get('Normal'),m.inputs['Normal'])
        self.into('Normal',m.outputs[0])

    def image(self,img,uv):
        t=self.node('TexImage');t.image=img
        self.put(uv,t.inputs[0])
        return t.outputs['Color']

    def uv(self,scale):
        v=self.node('UVMap');v.uv_map='hk_metric'
        return self.scale(v.outputs[0],(1/scale,1/scale,1))

def block_print():
    """Original two-way cream boteh, florets and broken block-print borders.
    The 98 mm repeat is generated in memory and packed with the shot.
    """
    rng=np.random.default_rng(PRINT_SEED)
    n=PRINT_SIZE
    yy,xx=np.mgrid[:n,:n].astype(float)/n
    out=np.zeros_like(xx)
    def mark(d,ink=1):
        np.maximum(out,ink*np.clip(.5-d*470,0,1),out=out)
    def daisy(u,v,r):
        a=np.arctan2(v,u)
        l=np.hypot(u,v)
        mark(abs(l-.29*r)-.08*r,.84)
        mark(np.hypot(l-.67*r,r*.22*np.sin(a*4))-.176*r,.73)
        mark(l-.10*r,.97)
    for row in range(2):
        for col in range(2):
            x=(xx-.24-col*.5+.5)%1-.5
            y=(yy-.253-row*.5+.5)%1-.5
            t=math.pi*(row+col)+(-.48 if col else .52)
            u=x*math.cos(t)-y*math.sin(t)
            v=x*math.sin(t)+y*math.cos(t)
            # Twisted tapered silhouette, tiny inset scrolled border.
            q=np.maximum(v+.018,0)
            du=u-3.0*q*q
            w=np.clip(.13-.34*v,.051,.18)
            a=np.arctan2(v/.182,du/w)
            d=np.hypot(du/w,v/.182)
            mark(abs(d-1.0)*w-.0065,.83)
            mark(abs(d-.83)*w-.0027,.87)
            mark(np.hypot((d-1.14)*w,.014*np.sin(16*a))-.007,.84)
            daisy(u,v+.045,.090)
            daisy(u-.016,v-.064,.035)
            daisy(x-.216,y-.211,.048)
            mark(np.hypot(x-.21,y+.07)-.009,.71)
            mark(np.hypot(x+.193,y-.057)-.006,.71)
            mark((abs(np.hypot(u-.135,v-.136)-.044)+np.maximum(.115-v,0))-.004,.78)
    img=bpy.data.images.new(PREFIX+'Boteh print',width=n,height=n,alpha=False)
    img.colorspace_settings.name='Non-Color'
    data=np.ones((n,n,4),dtype='f')
    data[:,:,:3]=(out*(.82+.18*rng.random((n,n))))[:,:,None]
    img.pixels.foreach_set(data.ravel());img.update();img.pack()
    return img

def cotton(w,ob):
    ob.add_rest_position_attribute=True
    c={GARDENER:'D79A30',HOST:'472322',GRAN:'732A2A'}[w]
    m=material(w+' cotton',c,.76,Sheen_Weight=.186,Sheen_Roughness=.54,IOR=1.46)
    a=Shader(m)
    source=c
    if w==HOST:
        a.into('Sheen Weight',.071)
        a.into('Specular IOR Level',.293)
    elif w==GARDENER:
        a.into('Sheen Weight',.111)
    big=a.noise(18,detail=5)
    if w==GRAN:
        tex=supplied.take('GUESTS',lambda name: assets.image(assets.path(name,'color')),block_print)
        ink=a.image(tex,a.uv(.098))
        source=a.blend(a.times(ink,a.map(big,.23,.68,.53,.83)),c,'C69E75')
    if w==HOST:
        source=a.blend(a.attr('hk_part'),c,'3A2E28')
        wet=a.map(a.add(a.attr('Sweat'),a.times(big,.38)),.47,.82)
        source=a.blend(wet,source,(.61,.55,.56),'MULTIPLY')
    # A worn heather knit, retaining the photographic slubs. Re-dye from
    # intensity so the colour stays distinct under different skies.
    tex='jersey_melange'
    im=assets.image(assets.path(tex,'color'))
    yarn=a.image(im,a.uv(assets.info(tex)['size_m']))
    bw=a.node('RGBToBW')
    a.put(yarn,bw.inputs[0])
    fac=a.map(bw.outputs[0],.045,.56,.848,1.25)
    value=a.times(fac,a.map(big,.18,.81,.88,1.11))
    value=a.times(value,a.lin(a.attr('FoldLight'),.43,.782))
    if w==GARDENER:
        edge=a.attr('TopStitch')
        source=a.blend(a.attr('Turnup'),source,'E1A63C')
        value=a.times(value,a.map(edge,.12,.82,1.,.62))
    # Signed distances across armhole and sleeve. The sculpted welt is
    # picked out by one line of thread and an inset shadow.
    if w!=GRAN:
        over=a.attr('Seam')
        def side(d,c,r):
            return a.map(a.math('ABSOLUTE',a.add(d,-c)),r*1.4,r*.36)
        stitch=a.times(side(over,.004,.00075),a.attr("SleeveHead"))
        shade=a.times(side(over,0,.00183),a.attr("SleeveHead"))
        if w==GARDENER:
            hem=a.attr('Hem')
            stitch=a.add(stitch,a.times(side(hem,.013,.00064),a.attr("SleeveEnd")))
            shade=a.add(shade,a.times(side(hem,.004,.00156),a.attr("SleeveEnd")))
        fray=a.noise(329,detail=2.)
        stitch=a.times(stitch,a.map(fray,.29,.66,.32,1.))
        value=a.times(value,a.lin(shade,-.189,1.))
        value=a.times(value,a.lin(stitch,.43,1.))
        a.bump(a.math('SUBTRACT',stitch,shade),.0013,.7)
    # Shadowed return of each tuck. The signed fabric relief is attached
    # before the rig so the shading travels with the compressed cloth.
    valley=a.attr('Seated folds')
    bank=a.attr('Fold return')
    value=a.times(value,a.lin(valley,-.53 if w==GRAN else -.32,1.))
    value=a.times(value,a.lin(bank,.52,.74) if w==GRAN else a.lin(bank,.319,.84))
    a.bump(bank,.0031,.48)
    a.into('Base Color',a.blend(1,source,value,'MULTIPLY'))
    a.into('Roughness',a.map(bw.outputs[0],.06,.62,.86,.6))
    a.bump(fac,.00046,.45)
    wrinkle=a.noise(84,a.scale(a.rest,(.84,1.1,.57)))
    a.bump(wrinkle,.0014,.38)
    ob.data.materials[0]=m

def jeans(ob):
    ob.add_rest_position_attribute=True
    co=hk._np_co(ob.data)
    x,y,z=co.T
    dust=np.exp(-((z-.469)/.078)**2-((x+.120)/.075)**2)*fade(.018,-.092,y)
    vertex_float(ob,'Knee',dust)
    mat=material('Indigo warp','2B3A55',.71,Sheen_Weight=.204)
    a=Shader(mat)
    m='denim_fabric_03'
    fibre=a.image(assets.image(assets.path(m,'color')),a.uv(assets.info(m)['size_m']))
    base=a.blend(.94,'2E405E',a.lin(fibre,5.42,.66),'MULTIPLY')
    crease=a.noise(51,detail=5)
    selvedge=a.attr('Outer leg')
    d=a.attr('Outseam')
    def line(at,r):
        return a.map(a.math('ABSOLUTE',a.add(d,-at)),r,.149*r)
    lines=a.times(selvedge,a.add(line(-.0044,.0013),line(.0038,.00117)))
    fold=a.times(selvedge,line(0,.012))
    base=a.blend(a.attr('Weather knees'),base,(1.63,1.57,1.44),'MULTIPLY')
    shade=a.attr('Stack shade')
    ridge=a.attr('Stack ridge')
    base=a.blend(1,base,a.lin(ridge,.63,.70),'MULTIPLY')
    base=a.blend(shade,base,(.462,.458,.559),'MULTIPLY')
    a.bump(ridge,.0036,.54)
    wear=a.map(a.math('ABSOLUTE',a.add(a.attr('Hem level'),-.008)),.008,.0011)
    base=a.blend(wear,base,(1.58,1.54,1.41),'MULTIPLY')
    a.bump(wear,.0019,.48)
    base=a.blend(1.,base,a.lin(a.attr('Denim crease'),.71,.69),'MULTIPLY')
    base=a.blend(fold,base,(1.52,1.4,1.2),'MULTIPLY')
    base=a.blend(a.times(lines,.53),base,'987B56')
    grain=a.noise(293,detail=3)
    base=a.blend(1.,base,a.map(grain,.19,.75,.71,1.29),'MULTIPLY')
    dust=a.times(a.attr('Knee'),a.map(a.add(crease,a.times(grain,.36)),.485,.914,.16,.79))
    a.into('Base Color',a.blend(dust,base,'998970'))
    a.bump(fibre,.0015,.32)
    a.bump(lines,.00076,.71)
    a.bump(crease,.0019,.44)
    ob.data.materials[0]=mat

def dye(arm,w):
    parts=hk.parts(arm)
    cotton(w,parts[TEES[w]])
    if w==GARDENER:jeans(parts[DENIM])
