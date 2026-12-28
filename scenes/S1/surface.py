"""Surface continuity for S1. Metres, linear light, in the survey frame.

A layer reads the existing sockets, including all of the builders' painted
masks. Only its completed outputs go back into the graph. Geometry, actions,
light transport settings and the atmosphere remain with their authors.
"""
from collections import defaultdict
import re
import bpy


def _read(sock):
    if sock.is_linked:
        return sock.links[0].from_socket
    value = sock.default_value
    return tuple(value) if hasattr(value, '__len__') else value


def _plug(tree, value, sock):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, sock)
    else:
        if sock.is_linked:
            tree.links.remove(sock.links[0])
        if sock.type == 'VECTOR' and isinstance(value, tuple) and len(value)==4:
            value=value[:3]
        if sock.type == 'RGBA' and len(value) == 3:
            value = (*value, 1.)
        sock.default_value = value


class _Layer:
    """Small isolated edit. Build additions before replacing any sockets."""
    def __init__(self, mat, title):
        self.tree = mat.node_tree
        self.old = list(self.tree.nodes)
        self.by = defaultdict(list)
        for n in self.old:
            self.by[n.type].append(n)
        self.bs = next(iter(self.by['BSDF_PRINCIPLED']), None)
        self.title = title
        self.plan = {}
        self.new = []
        self.depth = {}
        self.inputs = {}

    def node(self, kind, *values, label='', **kwargs):
        n = self.tree.nodes.new('ShaderNode'+kind)
        self.new.append(n)
        n.label = label
        for k,v in kwargs.items():
            setattr(n,k,v)
        for i,x in enumerate(values):
            if x is not None:
                _plug(self.tree,x,n.inputs[i])
        return n

    def source(self, typ):
        if typ not in self.inputs:
            self.inputs[typ] = next(iter(self.by[typ]), None)
            if self.inputs[typ] is None:
                self.inputs[typ] = self.node({'NEW_GEOMETRY':'NewGeometry',
                    'TEX_COORD':'TexCoord','OBJECT_INFO':'ObjectInfo','LIGHT_PATH':'LightPath'}[typ])
        return self.inputs[typ].outputs

    def geo(self, name='Position'):
        return self.source('NEW_GEOMETRY')[name]

    def coord(self, name):
        return self.source('TEX_COORD')[name]

    def rand(self):
        return self.source('OBJECT_INFO')['Random']

    def math(self, op, *values, sat=False, label=''):
        return self.node('Math', *values, operation=op, use_clamp=sat, label=label).outputs[0]

    def mad(self, a, b, c, sat=False, label=''):
        return self.math('MULTIPLY_ADD', a,b,c,sat=sat,label=label)

    def mul(self,a,b):
        return self.math('MULTIPLY',a,b)

    def add(self,a,b):
        return self.math('ADD',a,b)

    def vec(self,op,a,b):
        n = self.node('VectorMath', a, operation=op)
        _plug(self.tree, b, n.inputs['Scale' if op=='SCALE' else 1])
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]

    def tint(self,a,b):
        return self.vec('MULTIPLY',a,b)

    def scale(self,a,b):
        return self.vec('SCALE',a,b)

    def mix(self,f,a,b,label='',op='MIX'):
        return self.node('MixRGB',f,a,b,blend_type=op,label=label).outputs[0]

    def remap(self,x,a,b,lo=0.,hi=1.,label=''):
        return self.node('MapRange',x,a,b,lo,hi,clamp=True,label=label).outputs[0]

    def sep(self,v):
        return self.node('SeparateXYZ',v).outputs

    def field(self,p,f,detail=2.,label=''):
        n = self.node('TexNoise',p,label=label)
        n.inputs['Scale'].default_value=f
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.61
        return n.outputs

    def scan(self,asset,key,p,box=False):
        import assets
        tex = assets.image(assets.path(asset,key),'sRGB' if key=='color' else 'Non-Color')
        n = self.node('TexImage',p,image=tex,label=asset+' · '+key)
        if box:
            n.projection='BOX'
            n.projection_blend=.30
        return n.outputs[0]

    def get(self,key='Base Color'):
        return _read(self.bs.inputs[key])

    def set(self, key, value):
        self.plan[self.bs.inputs[key] if isinstance(key,str) else key] = value

    def bump(self,h,distance,strength):
        n=self.node('Bump',label='Broken crust')
        _plug(self.tree,h,n.inputs['Height'])
        _plug(self.tree,distance,n.inputs['Distance'])
        _plug(self.tree,strength,n.inputs['Strength'])
        if self.bs.inputs['Normal'].is_linked:
            _plug(self.tree,self.get('Normal'),n.inputs['Normal'])
        self.set('Normal',n.outputs[0])

    def finish(self):
        if not self.plan:
            self.discard()
            return False
        # Keep additions in a labelled frame, clear of original node positions.
        if self.new:
            rows = defaultdict(int)
            frame = self.tree.nodes.new('NodeFrame')
            frame.label = 'S1  /  '+self.title
            frame.location = (self.bs.location.x-500 if self.bs else 0,
                              min(n.location.y for n in self.old)-990)
            def at(n):
                if n not in self.depth:
                    self.depth[n] = 0
                    for s in n.inputs:
                        for link in s.links:
                            if link.from_node in self.new:
                                self.depth[n]=max(self.depth[n],at(link.from_node)+1)
                return self.depth[n]
            last=max(at(n) for n in self.new)
            for n in self.new:
                x=at(n)
                n.parent=frame
                n.location=(288*(x-last),-rows[x])
                rows[x]+=510 if n.type in ('TEX_IMAGE','TEX_NOISE','NEW_GEOMETRY','LIGHT_PATH') else 335
            self.new.append(frame)
        restore={}
        try:
            for s,x in self.plan.items():
                restore[s] = _read(s)
                _plug(self.tree,x,s)
        except Exception:
            for s,x in restore.items():
                _plug(self.tree,x,s)
            raise
        return True

    def discard(self):
        for n in reversed(self.new):
            self.tree.nodes.remove(n)
        self.new.clear()


def _shelf(g):
    # The plateau has different grades of lag, uncemented sand and calcareous
    # bedrock. Preserve all path, wind shadow and draughted drainage colours.
    p=g.geo()
    z=g.sep(p)[2]
    up=g.sep(g.geo('Normal'))[2]
    attrs={a.attribute_name.lower():a for a in g.by['ATTRIBUTE']}
    soil=next((a for name,a in attrs.items() if 'mineral' in name),None)
    if soil:
        lag,ribs,traffic=g.sep(soil.outputs['Vector'])
    else:
        lag,ribs,traffic=.27,.35,0.
    relief=next((a for key,a in attrs.items() if 'beds' in key),None)
    far=g.sep(relief.outputs['Vector'])[2] if relief else .34
    renewed=any('paths' in key for key in attrs)

    # A 50 m aerial rock survey gives jointed scars in ground which previously
    # had only very fine grains and very broad colour changes. Read occlusion
    # alone so the source vegetation and colour never become part of the desert.
    drift=g.field(g.tint(p,(1.,.64,.83)),.042,3.25,'Moving sand over fixed rock')
    dist=g.vec('ADD',p,g.scale(drift[1],10.3))
    surface=g.scale(dist,.02)
    fissures=g.scan('aerial_rocks_02','ao',surface)
    grade=g.remap(up,.982,.724)
    thin=g.mad(lag,.73,g.mad(grade,.58,g.mad(drift[0],2.55,-.98)),True)
    thin=g.mul(thin,g.mad(traffic,-.88,1.,True))
    cracks=g.remap(fissures,.94,.53,0.,1.,'Weathered joints')
    chalk=g.mul(thin,cracks)
    salting=g.mad(drift[0],1.43,g.mad(lag,-.58,-.2),True)
    patina=g.mix(salting,(.889,.85,.802),(1.079,1.021,.848),'Windblown ochre')
    tint=g.mix(chalk,patina,(.50,.46,.43),'Varnish in exposed beds')
    c=g.tint(g.get(),tint)

    # Weak beds weather in sheets towards the cultivated margin. Bedding
    # follows the regional dip. It tails away under the rounded crest and
    # again under the fans at the bottom of the escarpment.
    flanks=g.mul(grade,g.mul(g.remap(z,-26.,-19.),g.remap(z,1.,-4.)))
    dip=g.vec('DOT_PRODUCT',p,(.036,-.03,1.))
    stratum=g.mad(drift[0],3.3,dip)
    coord=g.node('CombineXYZ',g.mul(.066,g.sep(p)[0]),g.mul(.089,g.sep(p)[1]),stratum).outputs[0]
    beds=g.field(coord,.82,3.1,'Iron crust and ledges')[0]
    rind=g.remap(beds,.54,.32)
    edge=g.remap(beds,.60,.692)
    breaks=g.mad(rind,-.49,g.mad(edge,.179,.88))
    c=g.mix(flanks,c,breaks,'Gully sidewalls','MULTIPLY')

    # Replace most of the regular sinusoidal interferences with real forked
    # wind ribs, only where the survey marks loose sand. Physical pitch of
    # the scan is 30 m, crests run across the prevailing wind.
    uv=g.scale(g.vec('ADD',p,g.scale(drift[1],5.2)),1/30)
    dune=g.scan('aerial_beach_01','disp',uv)
    crest=g.mad(dune,.49,.755)
    color=g.mix(ribs,c,crest,'Sand in the swales','MULTIPLY')
    # Ease the pass to zero over the existing dark silt at the joint.
    veil=g.mad(far,-.49,.735 if renewed else .961,True)
    weight=g.mul(veil,g.remap(z,-25.,-21.))
    g.set('Base Color',g.mix(weight,g.get(),color,'Apron'))
    # Use the builder's single bump differential. Soften the old crosshatch
    # only if it still has the narrow wave term, not the whole rock texture.
    for n in g.by['MATH']:
        if (n.operation=='MULTIPLY' and not n.inputs[1].is_linked
                and abs(n.inputs[1].default_value-.0104)<.00002
                and n.inputs[0].is_linked and not renewed):
            g.set(n.inputs[1],.0031)
    if g.by['BUMP']:
        n=g.by['BUMP'][-1]
        if not n.inputs['Distance'].is_linked and .8 <= n.inputs['Distance'].default_value <= 1.2:
            h=_read(n.inputs['Height'])
            h=g.mad(g.mul(ribs,dune),.031 if renewed else .059,h)
            h=g.mad(g.mul(veil,chalk),-.072,h)
            g.set(n.inputs['Height'],g.mad(g.mul(breaks,flanks),.114,h))
    g.set('Roughness',g.mad(chalk,.092,g.get('Roughness'),True))


def _crown(g):
    # Lower the abrupt change of material at the 198/199 joint. The pavement
    # polish survives, while the tawny sheltered risers carry retained rind.
    p=g.coord('Object')
    rand=g.geo('Random Per Island')
    q=g.vec('ADD',g.scale(p,1/2.7),g.scale((.733,2.117,1.63),rand))
    ao=g.scan('rock_face_03','ao',q,True)
    scale=g.scan('rock_face_03','color',q,True)
    clean=g.remap(ao,.763,.976)
    crack=g.remap(ao,.947,.65)
    dust=g.remap(g.sep(g.geo('Normal'))[2],.56,.958)
    skin=g.remap(scale,.064,.289,.73,1.128,'Iron and shell bands')
    ash=g.mix(rand,(.782,.735,.665),(1.014,1.03,1.047),'Mineral stock')
    fade=g.mix(dust,(.901,.852,.787),(1.05,1.048,1.02),'Scoured tops')
    patina=g.mad(crack,-.385,skin)
    g.set('Base Color',g.scale(g.tint(g.tint(g.get(),ash),fade),patina))
    g.set('Roughness',g.mad(clean,-.096,g.mad(crack,.077,g.get('Roughness')),True))
    g.bump(ao,.0085,.55)


def _limestone(g,kind):
    # Broad masses of harder white stone interrupting darker iron-bearing beds.
    # An inclined bed visible on the plateau continues through the outcrop.
    p=g.geo()
    z=g.sep(p)[2]
    if kind=='outcrop':
        p=g.tint(p,(.144,.124,1.54))
        mineral=g.field(p,.625,3.2,'Deep beds')[0]
        g.set('Base Color',g.tint(g.get(),g.mix(g.remap(mineral,.34,.57),
              (.565,.491,.421),(1.12,1.06,.975),'Bands of chalk')))
        return
    if kind=='court':
        drift=g.field(g.tint(p,(.627,.682,.13)),.83,2.3,'Old sheltered crust')[0]
        tone=g.mix(g.remap(drift,.36,.59),(.672,.664,.651),(1.14,1.084,.988))
        g.set('Base Color',g.tint(g.get(),tone))
        return
    # Long streaks in the fall line. The ridge and faces have two independent
    # mineral sources, decimetre scouring in the builder layer, metre runs here.
    x,y,_=g.sep(p)
    a=g.math('ABSOLUTE',x)
    b=g.math('ABSOLUTE',y)
    if kind=='near':
        a1=g.math('GREATER_THAN',a,b)
        lateral=g.mad(g.math('SUBTRACT',y,x),a1,x)
        zf=g.mad(z,.104,1.37)
        v=g.node('CombineXYZ',g.mul(lateral,.238),zf,g.mul(a1,15.)).outputs[0]
        stains=g.field(v,1.,3.2,'Fall line')[0]
        iron=g.mix(g.remap(stains,.278,.604),(.643,.585,.542),(1.127,1.15,1.237))
        washed=g.remap(g.sep(g.geo('Normal'))[2],.61,.978)
        iron=g.mix(washed,iron,(1.08,1.091,1.124),'Bleached tread')
        toe=g.remap(z,.1,6.,.744,1.)
    else:
        # A slightly deeper honey colour distinguishes the core from Tura
        # above it. The low, regularly dressed footing darkens towards dust.
        v=g.tint(p,(.073,.079,.32))
        stains=g.field(v,1.,3.25,'Local core limestone')[0]
        iron=g.mix(g.remap(stains,.348,.657),(.669,.581,.511),(.998,.958,.909))
        toe=g.remap(z,4.,14.,.80,1.)
    g.set('Base Color',g.scale(g.tint(g.get(),iron),toe))


def _shadows(g,transparency):
    """Allow a fraction of incident light through overlapping vanes.
    If the asset already models this, retain its own shaft occlusion."""
    if g.by['BSDF_TRANSPARENT']:
        if g.by['LIGHT_PATH']:
            for path in g.by['LIGHT_PATH']:
                for link in path.outputs['Is Shadow Ray'].links:
                    n=link.to_node
                    if n.type=='MATH' and n.operation=='MULTIPLY':
                        other=n.inputs[int(link.to_socket==n.inputs[0])]
                        g.set(other,g.remap(_read(other),0.,.52,.0,.74))
        return
    out=next((n for n in g.by['OUTPUT_MATERIAL'] if n.is_active_output),None)
    if not out or not out.inputs['Surface'].is_linked:
        return
    light=g.source('LIGHT_PATH')['Is Shadow Ray']
    passing=g.node('BsdfTransparent',(.985,.977,.958)).outputs[0]
    old=g.plan.get(out.inputs['Surface'],_read(out.inputs['Surface']))
    g.set(out.inputs['Surface'],g.node('MixShader',g.mul(light,transparency),
        old,passing,label='Light through the vane').outputs[0])


def _transmission(g,extra,bias,albedo):
    """Adjust an existing thin sheet. Keep each maker's density masks."""
    for n in g.by['BSDF_TRANSLUCENT']:
        old=_read(n.inputs[0])
        g.set(n.inputs[0],g.vec('MINIMUM',g.tint(old,albedo),(.91,.91,.895)))
        for link in n.outputs[0].links:
            m=link.to_node
            if m.type=='MIX_SHADER' and m.inputs[2]==link.to_socket:
                g.set(m.inputs[0],g.mad(_read(m.inputs[0]),extra,bias,True))


def _vane(g,contour):
    # The authored barb map carries closely spaced actual pigment changes,
    # even within one web. Broken buff fringes gather at the ends of the
    # coverts. Random Per Island follows the same feather through each bank.
    col=g.get()
    noise=g.geo('Random Per Island')
    worn=g.remap(noise,.24,.95)
    grain=next((_read(n.inputs['Height']) for n in g.by['BUMP'] if n.inputs['Height'].is_linked),.5)
    if contour:
        if not g.by['TEX_IMAGE']:
            return
        x,t,_=g.sep(g.coord('UV'))
        across=g.math('ABSOLUTE',g.mad(x,2.,-1.))
        lip=g.mad(across,.061,g.mad(grain,.091,t))
        lip=g.remap(lip,.93,1.058)
        smoky=g.remap(col,.018,.111)
        tracery=g.mul(smoky,g.mul(lip,g.mad(worn,.163,.024)))
        # Keep cream and the fine black facial pattern intact.
        grey=g.mul(smoky,g.remap(col,.29,.099))
        tint=g.mix(grey,(1.,1.,1.),(.938,1.,1.147))
        c=g.mix(tracery,g.tint(col,tint),(.47,.335,.201),'Buff tips')
        gain=g.mad(grain,.357,g.mad(noise,.245,.713))
        g.set('Base Color',g.scale(c,gain))
        g.set('Sheen Weight',g.mad(worn,.074,.059))
        g.set('Roughness',g.mad(grain,-.128,g.get('Roughness')))
        _shadows(g,g.mad(lip,.23,.114))
    else:
        # Split vanes have a smooth, slightly cool upper face. The worn
        # underside scatters more of the warm light in the unpigmented bands.
        shade=g.mix(g.geo('Backfacing'),(.932,1.01,1.153),(1.092,1.132,1.154))
        tint=g.mix(worn,(.943,.926,.908),(1.131,1.136,1.123))
        gain=g.mad(grain,.225,.899)
        g.set('Base Color',g.scale(g.tint(col,g.tint(shade,tint)),gain))
        g.set('Roughness',g.mad(grain,-.156,g.get('Roughness')))
        g.set('Sheen Weight',.088)
        _transmission(g,1.32,.043,(1.38,1.43,1.58))
        _shadows(g,g.remap(col,.038,.52,.112,.49))
    g.set('Sheen Tint',(.56,.605,.707,1.))
    g.set('Sheen Roughness',.51)
    g.set('Specular IOR Level',.317 if contour else .367)
    g.set('Tangent',g.node('Tangent',direction_type='UV_MAP',label='Cross vane').outputs[0])
    g.set('Anisotropic',.51)
    g.set('Anisotropic Rotation',.25)


def _eye(g):
    # Pigmented iris below a smooth tear film. Leave the moving nictitating
    # membrane independent. Both the sky and the catchlight are real reflections.
    g.set('Roughness',.082)
    g.set('Coat IOR',1.376)
    g.set('Coat Weight',.636)
    g.set('Coat Roughness',.047)
    g.set('Specular IOR Level',.55)
    g.set('Base Color',g.tint(g.get(),(1.48,1.29,1.17)))


def _egret(g):
    # Custom quill coordinates are in mm. The feather narrows towards t=1.
    # Stagger exposure and translucency while keeping the core a denser white.
    q=next((a for a in g.by['ATTRIBUTE'] if 'quill' in a.attribute_name.lower()),None)
    if q is None:
        return
    x,y,t=g.sep(q.outputs['Vector'])
    off=g.math('ABSOLUTE',x)
    spine=g.remap(off,.25,1.75)
    edge=g.remap(off,5.,11.)
    loose=g.mul(spine,g.mad(t,.47,g.mad(edge,.32,.2)))
    shade=g.mad(g.geo('Random Per Island'),.111,.893)
    back=g.mad(loose,-.102,shade)
    color=g.scale(g.get(),back)
    g.set('Base Color',g.tint(color,(1.,1.022,1.045)))
    g.set('Sheen Weight',.153)
    g.set('Sheen Tint',(.79,.879,.93,1))
    _transmission(g,1.69,.074,(1.105,1.19,1.324))
    if not g.by['BSDF_TRANSPARENT']:
        short=g.remap(y,24.,69.,1.,.42)
        _wing_pad(g,g.mul(short,g.remap(t,.56,1.,.323,.077)))
    _shadows(g,g.mad(loose,.29,.488))


def _wing_pad(g,weight):
    # The egret arm carries a dense, white down layer under several
    # overlapping rows. Model diffuse transport across this thin pad, using
    # a fraction of the incident sun, only where coverts are present.
    out=next((n for n in g.by['OUTPUT_MATERIAL'] if n.is_active_output),None)
    if out and out.inputs[0].is_linked:
        col=g.vec('MINIMUM',g.tint(g.get(),(1.161,1.207,1.24)),(.899,.926,.94))
        scatter=g.node('SubsurfaceScattering',col,.024,(.955,.985,1.),1.45,.68,
                       falloff='BURLEY',label='White underdown').outputs[0]
        g.set(out.inputs[0],g.node('MixShader',weight,_read(out.inputs[0]),scatter).outputs[0])


def _down(g):
    g.set('Sheen Weight',.205)
    g.set('Sheen Roughness',.638)
    g.set('Sheen Tint',(.745,.819,.905,1.))
    g.set('Base Color',g.vec('MINIMUM',g.tint(g.get(),(1.028,1.058,1.097)),(.86,.865,.86)))
    nap=next((a for a in g.by['ATTRIBUTE'] if 'nap' in a.attribute_name.lower()),None)
    if nap:
        span=g.math('ABSOLUTE',g.sep(nap.outputs['Vector'])[0])
        _wing_pad(g,g.remap(span,.064,.133,0.,.285))
        _shadows(g,g.remap(span,.064,.158,0.,.685,'Opaque at shoulder'))


def _water(g):
    # Homogeneous extinction in the existing water column. Keep specular
    # reflection, ripples, refraction and the bow-wave normal exactly as built.
    # Two trips through the water make the blue and green changes quite visible.
    if not g.by['BSDF_GLASS']:
        return
    for n in g.by['VOLUME_ABSORPTION']:
        k=n.inputs['Density']
        c=n.inputs['Color']
        if not k.is_linked and .86 < _read(k) < 1.13 and not c.is_linked:
            r,green,b,a=_read(c)
            if green > r and b > green:
                g.set(k,.705)
                g.set(c,(r+.018,min(.72,green+.038),min(.8,b+.081),a))
                for silt in g.by['VOLUME_SCATTER']:
                    d=silt.inputs['Density']
                    if not d.is_linked and .093 < _read(d) < .127:
                        g.set(d,.162)


def _bars(g):
    sand=next((a for a in g.by['ATTRIBUTE'] if 'shoal' in a.attribute_name.lower()),None)
    if not sand:
        return
    for bed in g.by['BSDF_DIFFUSE']:
        color=bed.inputs['Color']
        old=_read(color)
        light=g.remap(old,.136,.399)
        shoal=g.remap(sand.outputs['Fac'],.275,.914)
        crest=g.mul(light,shoal)
        pigment=g.mix(crest,(.906,1.015,1.13),(1.385,1.271,1.094),'Sun over the sandbar')
        g.set(color,g.vec('MINIMUM',g.tint(old,pigment),(.78,.718,.543)))


def _fronds(g,palm):
    # Lighter transmitted green in the live shoots. Preserve the ochres
    # already painted onto fruit, dry strands, and the oldest frond tips.
    if not g.by['BSDF_TRANSLUCENT']:
        return
    old=g.get()
    r,green,_=g.sep(old)
    living=g.remap(g.math('SUBTRACT',green,r),-.057,.03)
    family=g.rand()
    # The banks receive groups of reeds sharing soil and water depth.
    # Vary in clumps rather than pixels. Each palm is a separate rosette.
    if palm:
        chlorophyll=g.mix(family,(.968,1.142,.883),(1.22,1.268,1.012),'Dates')
        _transmission(g,1.104,.008,(1.169,1.293,.964))
    else:
        z=g.sep(g.geo())[2]
        fresh=g.remap(z,-28.06,-26.71)
        tip=g.mad(family,.574,g.mul(fresh,.426))
        if g.bs.inputs['Roughness'].is_linked:
            # These plots already have the second, varied cuticle pass.
            chlorophyll=g.mix(tip,(.96,1.016,1.042),(1.189,1.211,.958),'Warm tips')
            _transmission(g,1.052,.004,(1.32,1.355,1.102))
        else:
            chlorophyll=g.mix(tip,(.886,1.063,1.046),(1.358,1.417,.906),'Sun and flood')
            _transmission(g,1.184,.009,(1.558,1.694,1.18))
        g.set('Roughness',g.mad(fresh,.115,g.mad(family,-.081,g.get('Roughness')),True))
        g.set('Sheen Weight',g.mad(fresh,.046,.022))
        g.set('Sheen Tint',(.572,.64,.273,1))
    g.set('Base Color',g.tint(old,g.mix(living,(1.092,1.067,.94),chlorophyll)))


def _adobe(g):
    # The warm old plinth stays dark and the pale lime wash is strongest
    # above the reach of damp. Shift the clay mix at the scale of the house.
    z=g.sep(g.coord('Object'))[2]
    head=g.remap(z,.63,3.08)
    batch=g.mix(g.rand(),(.89,.82,.781),(1.235,1.182,1.114),'Fired colour')
    tint=g.mix(head,batch,g.tint(batch,(1.13,1.203,1.272)),'Lightening towards parapet')
    clean=g.mad(head,.068,.017)
    g.set('Base Color',g.mix(clean,g.tint(g.get(),tint),(.483,.39,.269),'Lime in the daub'))


def _strakes(g):
    # A planked hull is worked from the gunwale. Light ash shows through
    # deteriorating pitch high and on rubbed areas. The soaked olive stripe
    # and the newer pitch remain dense. Coordinates follow roll with the hull.
    old=g.get()
    xyz=g.coord('Object')
    z=g.sep(xyz)[2]
    board=g.geo('Random Per Island')
    dry=g.remap(z,.069,.536)
    exposed=g.remap(old,.025,.118)
    stripe=g.field(g.tint(xyz,(2.68,.71,14.3)),2.9,2.3,'Raised grain')[0]
    worn=g.remap(g.mad(board,.169,stripe),.33,.795)
    fibre=g.mul(dry,g.mul(g.mad(exposed,.57,.43),worn))
    boardwax=g.mix(fibre,(1.,1.,1.),(1.84,1.96,2.18),'Sun struck')
    drytone=g.mix(g.mul(fibre,.391),g.tint(old,boardwax),(.522,.319,.15),'Worn pitch')
    g.set('Base Color',g.vec('MINIMUM',drytone,(.632,.548,.37)))
    g.set('Roughness',g.mad(fibre,.12,g.get('Roughness'),True))
    g.set('Coat Weight',g.mad(dry,-.341,.419))
    g.set('Coat IOR',1.362)
    g.set('Coat Roughness',g.mad(stripe,.28,.079))


def _rail(g):
    old=g.get()
    rubbed=g.remap(old,.081,.322)
    pale=g.mad(rubbed,.424,.083)
    g.set('Base Color',g.mix(pale,old,(.811,.678,.435),'Exposed timber'))
    g.set('Roughness',g.mad(rubbed,-.106,g.get('Roughness'),True))
    g.set('Coat Weight',g.mad(rubbed,.088,.044))
    g.set('Coat Roughness',.326)
    g.set('Coat IOR',1.472)


def _canvas(g):
    # Luminous unbleached cotton between the doubled strips. Keep the
    # thick doublets, leech, stitches and crease pattern in the original UVs.
    _transmission(g,1.135,-.029,(1.141,1.078,.981))
    g.set('Sheen Tint',(.96,.914,.782,1))


def _robes(g):
    old=g.get()
    # Increase the contrast between the rich indigo and the white folds.
    ink=g.remap(old,.186,.044)
    new=g.tint(old,g.mix(ink,(1.129,1.139,1.19),(1.117,1.452,1.665)))
    g.set('Base Color',g.vec('MINIMUM',new,(.872,.853,.802)))
    g.set('Sheen Weight',g.mad(ink,-.094,.333))
    g.set('Sheen Roughness',.495)
    if not g.by['BSDF_TRANSLUCENT']:
        out=next((n for n in g.by['OUTPUT_MATERIAL'] if n.is_active_output),None)
        if out and out.inputs[0].is_linked:
            light=g.node('BsdfTranslucent',new).outputs[0]
            g.set(out.inputs[0],g.node('MixShader',.136,_read(out.inputs[0]),light).outputs[0])


def _buffalo(g):
    # Older herds share a polished top coat. Leave individually dressed
    # guard hairs alone when a builder has already supplied the damp zones.
    if any('coat' in a.attribute_name.lower() for a in g.by['ATTRIBUTE']):
        return
    if not (g.by['BUMP'] and g.bs.inputs['Roughness'].is_linked):
        return
    up=g.sep(g.geo('Normal'))[2]
    rough=g.remap(up,-.2,.845,.023,.103)
    g.set('Coat Weight',g.mul(g.get('Coat Weight'),.74))
    g.set('Roughness',g.add(g.get('Roughness'),rough))
    g.set('Coat Roughness',g.add(g.get('Coat Roughness'),rough))


def _rules():
    return [
        ('Tarred planking','sail',r'strakes|planks|carvel',_strakes),
        ('Handrails','sail',r'rubbing band|gunwale|worn teak',_rail),
        ('Lateen cotton','sail',r'strip cotton|canvas|sail cloth',_canvas),
        ('Crew clothing','sail',r'ivory|bone|indigo|midnight|fawn|khaki|coffee|ochre',_robes),
        ('Wet coats','life',r'basalt|cow|\box\b|silver|iron|buffalo hide',_buffalo),
        ('River column','river',r'fresh water|river water|water surface',_water),
        ('Sandbars','river',r'alluvium|river bed|shoal',_bars),
        ('Palm crowns','palms',r'pinnae|frond|leaflet',lambda g:_fronds(g,True)),
        ('Reed beds','banks',r'frond|leaves|reeds',lambda g:_fronds(g,False)),
        ('Earthen render','village',r'silt and straw|plaster|adobe',_adobe),
        ('Contour feathers','falcon',r'contour|covert|mantle',lambda g:_vane(g,True)),
        ('Flight feathers','falcon',r'remiges|remex|primar|wing vane|rectri',lambda g:_vane(g,False)),
        ('Lanner eye','falcon',r'cornea|iris|eye globe',_eye),
        ('Egret wings','egret',r'covert|remiges|wing vane|primar',_egret),
        ('Egret mantle','egret',r'winter|mantle|body white',_down),
        ('Desert pavement', 'desert', r'pavement|shelf|aeolian|desert sand|mineral bed',_shelf),
        ('Summit limestone','summit',r'limestone|chalk|honey|deck stone',_crown),
        ('Lower courses','ridge',r'mokattam|limestone|riser|course stone',lambda g:_limestone(g,'near')),
        ('Distant cores','far',r'weathered|nummulitic|core|local stone',lambda g:_limestone(g,'far')),
        ('Outcrop','bluff',r'limestone|scarp|chalk|bedrock',lambda g:_limestone(g,'outcrop')),
        ('Court walls','ruins',r'rind|chalk|masonry',lambda g:_limestone(g,'court')),
    ]


def _signature(m):
    """A second way to identify the major surfaces, even on renamed copies.
    These hints are only used in the object's own package."""
    attrs=set()
    types=set()
    maps=[]
    for n in m.node_tree.nodes:
        types.add(n.type)
        if n.type=='ATTRIBUTE':
            attrs.add(n.attribute_name.lower())
        elif n.type=='TEX_IMAGE' and n.image:
            maps.append(n.image.name.lower())
    if {'VOLUME_ABSORPTION','BSDF_GLASS'} <= types:
        return 'river water'
    if 'shoal' in attrs and 'BSDF_DIFFUSE' in types:
        return 'river bed'
    if {'desert_minerals','desert_beds'} <= attrs:
        return 'shelf'
    if 'ridge_scar' in attrs and 'BUMP' in types:
        return 'course stone'
    if 'BSDF_TRANSLUCENT' in types:
        if {'sail_lap','sail_double'} <= attrs:
            return 'sail cloth'
        if any('quill' in a for a in attrs):
            return 'wing vane'
        if any('mantle' in a for a in attrs):
            return 'body white'
        if 'palms_bloom' in attrs:
            return 'pinnae'
        if 'VERTEX_COLOR' in types and not attrs:
            return 'leaves'
    if 'sail_in use' in attrs and 'BUMP' in types:
        return 'planks'
    if 'sail_chafe' in attrs and 'BUMP' in types:
        return 'rubbing band'
    if 'pigment' in attrs and 'BUMP' in types:
        if any('split_vane' in i for i in maps):
            return 'wing vane'
        if any('barbs' in i for i in maps):
            return 'contour'
    return ''


def apply():
    """Improve the materials of the set that is in the scene."""
    users=defaultdict(set)
    for ob in bpy.data.objects:
        if ob.type not in ('MESH','CURVE','SURFACE','CURVES','FONT'):
            continue
        for slot in ob.material_slots:
            if slot.material:
                users[slot.material].add(ob)
    seen=set()
    hints={}
    for title,package,pattern,fn in _rules():
        reached=set()
        nr=0
        try:
            for m,objects in users.items():
                if m in seen or not m.use_nodes or not m.node_tree:
                    continue
                name=m.name.lower().replace('_',' ').replace('-',' ')
                if not (name.startswith(package+' ') or
                        any(ob.name.lower().startswith(package+'_') for ob in objects)):
                    continue
                if not re.search(pattern,name):
                    if m not in hints:
                        hints[m]=_signature(m)
                    if not re.search(pattern,hints[m]):
                        continue
                if any(n.type=='FRAME' and n.label.startswith('S1  /  ') for n in m.node_tree.nodes):
                    seen.add(m)
                    continue
                layer=_Layer(m,title)
                if not layer.bs and package!='river':
                    continue
                try:
                    fn(layer)
                    if layer.finish():
                        reached.update(objects)
                        seen.add(m)
                        nr+=1
                except Exception as exc:
                    layer.discard()
                    print('SURFACE skipped',m.name,str(exc))
        except Exception as exc:
            print('SURFACE skipped',title,str(exc))
        print('SURFACE',title,'·',len(reached),'objects,',nr,'materials')
    print('SURFACE unrecognised or left as supplied:',', '.join(sorted(m.name for m in users if m not in seen)))
