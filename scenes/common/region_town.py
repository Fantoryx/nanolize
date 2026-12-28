"""The bay, roofs and slopes seen from the pear-tree terrace. Metres, z up.

Local building axes are X along the facade, -Y out of the windows, Z up.
The chart at the top is also the sight-line plan. Preserve open water in
the south, a window onto the dome and the slot to the 255-degree sun.

The entry point is build(). The six neighbours and
the tank anchors come from base. Step numbers index BLOCKS below. Roof
types, repairs, additions and household equipment use the same indices.
For the slumped spans see spans(), for the wind see seawater(),
spice_corner() and low_blind(). There are no script dependencies after saving.
"""
import math
from math import sin, cos, pi, radians as rad, tan, sqrt
from random import Random
from pathlib import Path

import bpy
from mathutils import noise
from mathutils import Vector as V, Matrix, Euler
import assets, supplied
import base as B

SEED = 28061
COAST_SEED = 1692
PLASTER_SEED = 9
BAY_STEPS = 33
# The short view between the end of the point and the pear tree in S1.
BOAT_START = B.heading(140.7)*312.
BOAT_YAW = 24.
BOAT_V = 2.35
BOAT_AXIS = V((cos(rad(BOAT_YAW)),sin(rad(BOAT_YAW)),0.))
CAPE_STEPS = 331
# Metres inland, metres above roof datum, proportion of local hill height.
CLIFF_PROFILE = ((-.3,-19.5,0),(0,-15.3,0),(2.7,-13.9,.01),(4.8,-9.1,.19),
                 (5.8,-5.55,.28),(8.7,-3.66,.32),(11.6,-2.3,.52),
                 (19.3,-.12,.69),(39.,.23,.74),(67.,.02,.9),(96.,0.,1.))
TERRAIN_STEPS = (280, 338)
SLOPE_ROWS = (14,37)
# Bearing, distance, houses along hillside lane, rotation from the contour.
UPLANDS = ((261.7,372,4,-9),(267.4,377,2,6),(270.7,391,3,4),
           (275.,369,2,11),(280.4,366,4,-7),(284.6,375,2,13))
WINDOW_COUNT = 8
ARCH_SEGMENTS = 12
DRUM_DIRECTION = 155
TANK_YAWS = (163, 60, -61, 16, 34)
TANK_COUNT = len(TANK_YAWS)
SPARE_COPPI = 3
SPUR_CLUMPS = (133, 144, 148, 163, 173)
POT_COUNT = 3
BLOCK_COUNT = 27
PITCHES = (0, 4, 8, 11, 16, 19, 21, 25)
STAIR_HEADS = (1, 5, 12, 17, 23)
AWNINGS = (1, 6, 9, 13, 18, 22)
ADDITIONS = (3, 7, 15, 24)
AERIALS = (2, 9, 14, 22)
VENTS = (0, 3, 6, 12, 16, 18, 20, 23)
PATCH_RUNS = (4, 11, 19)
CROOKED = (1, 4, 19, 28, 34)
REPAIRS = (0, 5, 9, 14, 19, 23)
FADED = (1, 3, 6, 7, 12, 16, 22)
ROOF_PATCHES = ('dark', 'pink')
DECKS = ('dark','chimney')
RUSTED = (0, 2, 3)
CABLE_COUNTS = (2, 2, 1)
# Centre XY, roofline, width along facade, depth, yaw in degrees, wall.
# Adjacent party walls overlap slightly. In front of S. Maria the roofline
# stays below 1 + .035 * distance. Farther south the houses step down.
BLOCKS = (
    (20.5,-8.0,-.57, 7.4, 8.2, -86,'butter'),
    (27.6, 2.2, 1.92, 9.0, 8.3, -94,'chalk'),
    (29.0,10.9, 2.7, 8.6,10.1, -92,'buff'),
    (31.1,-6.6,  .22, 9.4, 9.3, -82,'sage'),
    (29.5,-16.,  .12, 8.4,10.8, -96,'rose'),
    (34.2,-24.,  .2, 8.6, 8.5,-136,'chalk'),
    (48.6,-11., 3.1,11.3, 8.3,-106,'butter'),
    (53.3,  .6, 3.48,13.5,15.2,-104,'chalk'),
    (56.2,-21., 1.65, 9.7,13.2,-110,'cream'),
    (56.8,-32., 1.8,10.6,10.5,-110,'buff'),
    (60.2,-43., 2.1,12.4,10.9,-116,'sage'),
    (82.0,-38., 2.39, 9.8,13.0,-117,'cream'),
    (92.4,-59., 2.5,12.1,14.3,-130,'rose'),
    (112.,-54., 5.6,14.8,11.2,-136,'butter'),
    (125.,-89., 5.7,10.2,14.0,-109,'rose'),
    (127.,-103, 3.2,12.9,18.3,-123,'buff'),
    (-26.8,-14.4, 1.48, 8.1, 7.3, 115,'cream'),
    (-27.3,-7.3,  .03, 6.7, 8.3, 103,'chalk'),
    (-25., -.9, 1.31, 8.1, 9.9,  90,'buff'),
    (-24., 7.1, 1.65, 8.4,10.1,  96,'cream'),
    (-36.,-17., 1.72,11.2,12.7, 122,'sand'),
    (-39.,-5.6,  .86,10.7,10.8,  91,'rose'),
    (-38., 4.8, 2.56,10.1,10.2,  83,'sage'),
    (-45., 14., 3.2,11.3,12.6,  78,'buff'),
    (-55.,-16., 2.2,14.0,13.1, 112,'cream'),
    (-63.,-34., 3.3,10.1, 8.7, 116,'rose'),
    (-66., -2., 4.2,16.7,12.3,  94,'chalk'),
)
# Non-uniformly spaced, keyed by block. Two-storey pink building has four.
OPENINGS = tuple([2, 2, 1, 2, 1, 1, 2, 1, 1, 1, 1, 1, 1, 1, 1, 1,
                  1, 1, 2, 2, 1, 1, 1, 1, 1, 1, 1])
PALETTE = {
    'chalk':'D5CCB7','cream':'E6D8BE','rose':'C48976','butter':'D1AE6E',
    'sand':'AB9073','sage':'9DA99B','buff':'B8AAA0','fade':'D2B39A',
    'terracotta':'A07563','calce':'9D8A77','pantile':'79584C',
    'pot':'AA6D52','new':'BE7957','old':'966956','coping':'CDC4AF',
    'pitch':'835F4F','mortar':'92857B','flashing':'7D807F','brass':'8C663D',
    'iron':'4B4C48','rust':'814A30','wire':'353938','soot':'3E3933',
    'shutter':'455E53','slat':'657961','night':'303332','glass':'566464',
    'ochre':'F2B242','stone':'E3D6BA','shell':'B9B3A3','rib':'635F53','limewash':'EDE6CF',
    'peach':'D2A592','dark':'3D4142','turquoise':'608D8F','pink':'D3C8AC','tankcap':'3D4341','tankband':'555C56',
    'slope':'838994','east':'8292A5','promontory':'555D4A','tuff':'A89F8A',
    'tufello':'C09567','tufo':'959286','lime':'AEA999','terra':'998777','farsill':'6B6B61',
    'leaf':'607441','laurel':'495B35','sageleaf':'6C7951','silver':'869577',
    'grove':'666A5A','cypress':'565F54','maquis':'616C53','holm':'525F4D','strand':'696D67','cloth':'DED1AE','fadedgreen':'809885'
}


# Surfaces in metres. Keep the water independent of the world lighting.
def color(h):
    def chan(v):
        c = int(v, 16) / 255
        return c/12.92 if c < .04045 else ((c+.055)/1.055)**2.4
    return tuple(chan(h[i:i+2]) for i in (0,2,4)) + (1.,)

def plain(key, h, rough=.79, metal=0):
    m = bpy.data.materials.new('TOWN_'+key)
    m.diffuse_color = color(h)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    return m

def worn_house():
    def limewash():
        return plain('salmon', 'BE8D79')
    def photo(name):
        imgs = set(bpy.data.images)
        mat = assets.pbr('TOWN_salmon', name, scale_m=2., saturation=.76,
                         value=1.34, relief_mm=5., variation=.16, seed=PLASTER_SEED)
        for im in set(bpy.data.images) - imgs:
            im.name = 'TOWN_render_'+Path(im.filepath).stem
        return mat
    if (Path.home()/'work/supply/TOWN.json').exists():
        return supplied.take('TOWN', photo, limewash)
    return limewash()

class Paint:
    """Compact helpers for surface and water shaders. All noise in metres."""
    def __init__(self, m):
        self.m = m
        self.nt = m.node_tree
        self.surf = next(n for n in self.nt.nodes if n.type=='BSDF_PRINCIPLED')
        self.geo = self.node('NewGeometry')
        self.p = self.node('TexCoord').outputs['Object']
        self.z = self.node('SeparateXYZ',self.p).outputs[2]
        inp = self.surf.inputs['Base Color']
        self.base = inp.links[0].from_socket if inp.is_linked else tuple(inp.default_value)
    def link(self,v,s):
        if isinstance(v,bpy.types.NodeSocket):
            self.nt.links.new(v,s)
        else:
            s.default_value = v[:3] if isinstance(v,tuple) and s.type=='VECTOR' else v
    def node(self,kind,*args,**settings):
        node = self.nt.nodes.new('ShaderNode'+kind)
        for k,v in settings.items():
            setattr(node,k,v)
        for j,value in enumerate(args):
            if value is not None:
                self.link(value,node.inputs[j])
        return node
    def write(self,prop,value):
        self.link(value,self.surf.inputs[prop])
    def noise(self,p,scale,detail=3,rough=.6):
        n = self.node('TexNoise',p)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']
    def math(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]
    def mul(self,x,y):
        return self.math('MULTIPLY',x,y)
    def add(self,x,y):
        return self.math('ADD',x,y)
    def vec(self,op,*args):
        return self.node('VectorMath',*args,operation=op).outputs[0]
    def ramp(self,x,a,b,c,d):
        return self.node('MapRange',x,a,b,c,d).outputs[0]
    def mix(self,x,a,b,mode='MIX'):
        return self.node('MixRGB',x,a,b,blend_type=mode).outputs[0]
    def bump(self,v,strength,dist):
        b=self.node('Bump')
        for k,value in (('Height',v),('Strength',strength),('Distance',dist)):
            self.link(value,b.inputs[k])
        self.write('Normal',b.outputs[0])
    def tidy(self):
        # Arrange nodes in dependency order.
        nodes=self.nt.nodes
        cols={}
        def place(n,x):
            if n in cols and cols[n]>=x: return
            cols[n]=x
            for i in n.inputs:
                if i.is_linked: place(i.links[0].from_node,x+1)
        place(next(n for n in nodes if n.type=='OUTPUT_MATERIAL'),0)
        ys={}
        for n in list(nodes):
            if n not in cols:
                self.nt.nodes.remove(n)
                continue
            x=cols[n]
            n.location=(520-x*226,ys.get(x,310))
            ys[x]=n.location.y-(245+len(n.inputs)*18)

def age_plaster(m, key):
    t=Paint(m)
    h=t.math('ABSOLUTE', t.z)
    if key in ('ochre','shell','rib'):
        h=t.math('ABSOLUTE',t.add(t.z,-(12.9 if key=='ochre' else 14.6)))
    base = t.base
    # Old pigment on lime, partial cover, pale bloom at islands of salt.
    weather = t.noise(t.p,.58,5,.62)
    bloom = t.noise(t.p,3.14,4,.68)
    fine = t.noise(t.p,30.,3,.66)
    shade = t.ramp(t.add(weather,t.mul(.34,bloom)),.39,.93,.62,1.13)
    patch = t.ramp(t.add(bloom,t.mul(.32,weather)),.742,.891,0,.27)
    # A little more salt and dirt near the exposed arrises of coping.
    runs = t.noise(t.vec('MULTIPLY',t.p,(6.2,6.2,.57)),1,4)
    wet = t.ramp(h,0.,1.92,1.,.22)
    streak = t.mul(wet,t.ramp(t.add(runs,t.mul(.25,bloom)),.588,.863,0.,.58))
    col=t.mix(patch,base,color('DFD2BB'))
    stain = t.node('Attribute',attribute_name='TOWN_runoff').outputs['Fac']
    seepage = t.mul(stain,t.ramp(bloom,.28,.72,.20,.58))
    col=t.mix(t.add(t.mul(.82,streak),seepage),col,color('584C41'))
    weight=t.ramp(fine,.28,.72,.87,1.07)
    col=t.vec('SCALE',col,None,None,t.mul(shade,weight))
    if key=='salmon':
        # The iron leaders occupy the western face of the nearest house.
        # Behind them the old damp render was never reached by the brush.
        # Continue the same stain across the wall, returns and cap courses.
        xy=t.node('SeparateXYZ',t.p).outputs
        width,depth=B.NEIGHBOURS['shutters'][1][::-1]
        front=t.ramp(xy[1],-depth*.5,-depth*.5+.24,1.,0.)
        x=t.add(xy[0],t.mul(.093,t.add(runs,-.5)))
        a=t.math('ABSOLUTE',t.add(x,width*.5-.38))
        b=t.math('ABSOLUTE',t.add(x,-width*.5+.34))
        dist=t.math('MINIMUM',a,b)
        pocket=t.ramp(t.z,-.36,.17,.26,.86)
        shelter=t.mul(t.ramp(dist,.04,.31,1.,0.),pocket)
        rain=t.ramp(dist,.05,.158,1.,0.)
        mass=t.mul(front,t.add(t.mul(.56,rain),t.mul(.45,shelter)))
        col=t.mix(t.ramp(weather,.3,.73,.11,.28),col,color('DD9579'))
        col=t.mix(mass,col,color('372B25'))
    if key=='ochre':
        # The most recent yellow coat stops short of the weathered stone at
        # the shoulder. Preserve the local contrast with the open lancets.
        col=t.mix(.62,col,base)
    if key in ('shell','rib'):
        # The cement coat is fairly smooth here. Long lime sweeps matter more
        # at this distance than individual pits in the lapilli.
        col=t.mix(.44,col,base)
        # Rainwater converges as it leaves the small upper lantern and fans
        # out on the curved shell. A light vegetable stain grows at its foot.
        lon=t.vec('NORMALIZE',t.vec('MULTIPLY',t.p,(1.,1.,0.)))
        scale=t.vec('SCALE',lon,None,None,7.03)
        bend=t.vec('ADD',scale,t.vec('MULTIPLY',t.p,(0.,0.,.127)))
        weep=t.noise(bend,1.12,4,.57)
        tracks=t.ramp(t.add(weep,t.mul(.34,weather)),.642,.882,0.,.33)
        low=t.ramp(t.z,14.74,20.3,1.,.18)
        col=t.mix(t.mul(low,tracks),col,color('766E52'))
    t.write('Base Color',col)
    t.write('Roughness',t.ramp(bloom,.22,.74,.64,.93))
    if key!='salmon':
        t.bump(t.add(fine,t.mul(.62,bloom)),.31,.007)
    t.tidy()

def kiln(m,key):
    """Mineral blooms, worn lips, and the wider damp/salt pattern inherited by
    neighbouring tiles. Keep stronger changes along repaired runs."""
    t=Paint(m)
    island=t.geo.outputs['Random Per Island']
    p=t.p
    local=t.noise(p,1.03,3,.69)
    speck=t.noise(p,15.6,3,.64)
    age=t.add(local,t.mul(speck,.57))
    crust=t.add(age,t.mul(island,.15))
    # Weather a few contiguous stretches to a cooler ash-grey.
    wash=t.noise(t.vec('MULTIPLY',p,(.74,.517,.22)),1.,4,.66)
    body=t.mix(t.ramp(age,.48,.95,.28,0),t.base,color('533D35'))
    greybed=t.ramp(t.add(wash,t.mul(.21,local)),.594,.766,0.,.26 if key=='new' else .68)
    body=t.mix(greybed,body,color('655E50'))
    fresher=key in ('new','pot')
    dust=t.ramp(crust,.805,1.103,0.,.24 if fresher else .59)
    lime=t.mix(dust,body,color('BDAB93'))
    grey=t.mix(t.ramp(crust,.913,1.2,0.,.32),lime,color('888377'))
    # Salt bleaches the crown. Slower drying sheltered roll edges and the
    # receiving end of a tile rust brown under the one that laps it.
    lip=t.node('Attribute',attribute_name='TOWN_coppo').outputs['Fac']
    side=t.node('Attribute',attribute_name='TOWN_valley').outputs['Fac']
    grey=t.mix(t.ramp(side,.19,.96,0.,.53),grey,color('694738'))
    edge=t.ramp(t.add(lip,t.mul(.065,speck)),.77,.962,1.,.32)
    mult=t.mul(t.ramp(island,.03,.93,.77,1.138),t.ramp(speck,.25,.69,.72,1.14))
    mult=t.mul(mult,t.mul(edge,t.ramp(side,.08,.99,1.,.53)))
    t.write('Base Color',t.vec('SCALE',grey,None,None,mult))
    t.write('Roughness',t.ramp(age,.41,1.18,.64,.98))
    t.bump(t.noise(p,49.,2,.66),.44,.0052)
    t.tidy()


def age_detail(m,key):
    t=Paint(m)
    d=t.noise(t.p,7,3,.69)
    speck=t.noise(t.p,21,3,.63)
    v = t.ramp(t.geo.outputs['Random Per Island'],0,1,.90,1.11)
    k=t.ramp(t.add(d,t.mul(.46,speck)),.42,1.02,.64,1.19)
    col=t.vec('SCALE',t.base,None,None,t.mul(v,k))
    if key=='shutter':
        # The lower lip of a tilted louvre has the most sun and water.
        age=t.noise(t.vec('MULTIPLY',t.p,(1.51,1.51,29.)),1.,3,.63)
        tilt=t.node('SeparateXYZ',t.geo.outputs['Normal']).outputs[2]
        sun=t.ramp(tilt,-.34,.72,.07,.31)
        patina=t.mul(t.ramp(t.add(age,t.mul(.36,speck)),.581,.926,0.,1.),sun)
        col=t.mix(patina,col,color('B7AF86'))
    if key in ('flashing','iron','brass','rust'):
        f=t.ramp(t.add(d,t.mul(.5,speck)),.825,1.,0,.73)
        col=t.mix(f,col,color('8C4B32'))
        t.write('Metallic',t.ramp(d,.36,.78,.61,.13))
    t.write('Base Color',col)
    r=t.surf.inputs['Roughness'].default_value
    t.write('Roughness',t.ramp(speck,.17,.80,r-.14,min(.97,r+.12)))
    t.bump(speck,.27,.0035)
    t.tidy()

def scale_at_inlet(t,key,col,rough):
    """Minerals immediately below the brass fill fitting on the tanks.
    Run over the outside of the collar, with a dry centre and broken tails."""
    axes=t.node('SeparateXYZ',t.p)
    u=axes.outputs[1]
    local=t.ramp(axes.outputs[0],.31,.4,0.,1.)
    lo,hi={'dark':(.359,.79),'turquoise':(.473,.896),'pink':(.549,.88)}[key]
    down=t.mul(local,t.mul(t.ramp(t.z,lo,hi,.0,1.),t.ramp(t.z,hi-.02,hi+.027,1.,0.)))
    creep=t.ramp(t.z,lo,hi,.044,.0)
    bend=t.add(t.add(u,creep),t.mul(.067,t.add(rough,-.5)))
    width=t.math('ABSOLUTE',bend)
    scale=t.ramp(width,.014,.079,1.,0.)
    halo=t.ramp(width,.039,.106,1.,0.)
    chips=t.ramp(rough,.34,.626,.17,1.)
    col=t.mix(t.mul(t.mul(.225,halo),down),col,color('594B30'))
    cusp=t.mul(t.mul(scale,down),chips)
    return t.mix(t.mul(.363 if key=='dark' else .252,cusp),col,color('D5C8AC'))


def age_tank(m,key):
    t=Paint(m)
    p=t.p
    oxidation=t.noise(p,2.5,5,.69)
    salt=t.noise(t.vec('MULTIPLY',p,(14.,14.,1.68)),1,3)
    # Sun chalks the shoulder and the lid, road dirt settles at the foot.
    shoulder=t.ramp(t.add(t.z,t.mul(.21,oxidation)),.89,1.36,0.,
                    .182 if key in ('dark','tankcap') else .32)
    col=t.mix(shoulder,t.base,color('C9C7B6'))
    if key in ('turquoise','dark','tankcap'):
        chalk=t.node('Attribute',attribute_name='TOWN_chalk').outputs['Fac']
    if key=='dark':
        saltcoat=t.mul(chalk,t.ramp(salt,.32,.77,.063,.205))
        col=t.mix(saltcoat,col,color('9D9987'))
    if key=='turquoise':
        # The tank closer to the sea was in service years before its
        # companion. The rib below its shoulder has shaded the older teal.
        wear=t.add(t.mul(.56,salt),t.mul(.44,oxidation))
        wear=t.ramp(wear,.29,.74,.31,.72)
        upper=t.ramp(t.z,.642,.757,.82,1.)
        col=t.mix(t.mul(chalk,t.mul(upper,wear)),col,color('ABAEA1'))
    band=t.ramp(t.z,.0,.39,.46,.045)
    col=t.mix(band,col,color('423C35'))
    col=t.mix(t.ramp(salt,.553,.82,0,.19),col,color('6B5842'))
    col=t.vec('SCALE',col,None,None,t.ramp(oxidation,.23,.77,.71,1.11))
    # Fine mineral deposits appear in the paths of overflow. Fade the tails.
    rough=t.noise(t.vec('MULTIPLY',p,(37.,37.,7.3)),1.,3,.65)
    streak=t.ramp(t.add(salt,t.mul(.51,rough)),.888,1.063,0.,.174)
    col=t.mix(t.mul(streak,t.ramp(t.z,.16,.96,.14,1)),col,color('C0B59C'))
    if key != 'tankcap':
        col=scale_at_inlet(t,key,col,rough)
    d=t.ramp(t.node('ObjectInfo').outputs['Random'],0.,1.,.912,1.12)
    t.write('Base Color',t.vec('SCALE',col,None,None,d))
    gloss=t.ramp(t.add(oxidation,t.mul(rough,.45)),.41,.937,.217,.55)
    if key=='turquoise':
        gloss=t.add(gloss,t.mul(.182,chalk))
    if key in ('dark','tankcap'):
        gloss=t.add(gloss,t.mul(t.add(.078,t.mul(.224,chalk)),t.ramp(t.z,.68,1.04,0.,1.)))
    if key=='pink':
        # The original cream lid has chalked in the sun.
        gloss=t.add(gloss,t.mul(.246,t.ramp(t.z,1.,1.13,0.,1.)))
    t.write('Roughness',gloss)
    t.bump(t.noise(p,18,2),.28,.0032)
    t.tidy()

def volcanic_beds(t,c,relief,grove,up):
    """A few ledges of bare stone across the distant ash slopes. Strata dip
    slightly along the coast, broken by watercourses running down the hill."""
    # Weathering follows the softer material between the hard layers.
    tr = t.noise(t.p,.013,3,.57)
    tilt=t.node('VectorMath',t.p,(-.027,.07,0.),operation='DOT_PRODUCT').outputs['Value']
    s=t.add(tilt,t.add(t.mul(tr,21.),t.mul(grove,4.19)))
    plane=t.vec('ADD',t.p,t.vec('SCALE',(0.,0.,1.),None,None,s))
    bed=t.vec('MULTIPLY',plane,(.033,.054,.273))
    striae=t.noise(bed,1.,3,.56)
    long=t.noise(bed,.31,4,.59)
    ash=t.ramp(t.add(t.mul(.53,long),t.mul(.47,striae)),.51,.625,.0,1.)
    # Dark incisions on the face, leaving patches of cream rock.
    water=t.vec('MULTIPLY',t.p,(.038,.048,.052))
    cuts=t.noise(water,1.,5,.64)
    gully=t.ramp(t.add(cuts,t.mul(.187,grove)),.449,.591,1.,.0)
    strength=t.ramp(t.add(t.add(long,t.mul(.44,grove)),t.mul(-.26,up)),.51,.656,.21,.9)
    e=t.mul(strength,ash)
    c=t.mix(t.mul(.523,e),c,color('ADA58E'))
    c=t.mix(t.mul(.469,gully),c,color('455052'))
    rough=t.add(t.mul(relief,.858),t.mul(.53,e))
    return c,t.add(rough,t.mul(-.36,gully))


def rock(m,key):
    t=Paint(m)
    v=t.noise(t.p,.041,5,.58)
    w=t.noise(t.p,.44,3,.69)
    shade=t.ramp(t.add(v,t.mul(.54,w)),.46,1.11,.72,1.16)
    c=t.vec('SCALE',t.base,None,None,shade)
    c=t.mix(t.ramp(w,.47,.74,0,.14),c,color('6C6550'))
    if key in ('maquis','holm','promontory','tuff','strand'):
        # Patches of surviving scrub on ledges, darker rock by the water.
        cracks=t.noise(t.vec('MULTIPLY',t.p,(.31,.31,.096)),1.,4,.63)
        blot=t.add(cracks,t.mul(.39,w))
        if key=='tuff':
            c=t.mix(t.ramp(blot,.72,.808,0.,.85),c,color('525D4D'))
            bedding=t.noise(t.vec('MULTIPLY',t.p,(.033,.033,.78)),1.,2,.57)
            c=t.vec('SCALE',c,None,None,t.ramp(bedding,.28,.74,.77,1.16))
        elif key=='promontory':
            c=t.mix(t.ramp(blot,.476,.68,.76,0),c,color('868261'))
        c=t.vec('SCALE',c,None,None,t.ramp(w,.29,.67,.76,1.13))
        if key in ('tuff','strand','promontory'):
            height=t.add(t.z,t.mul(.19,w))
            wet=t.ramp(height,B.SEA_Z+.11,B.SEA_Z+.92,.62,.0)
            c=t.mix(wet,c,color('363931'))
        if key in ('holm','maquis'):
            branch=t.noise(t.p,1.771,2,.64)
            c=t.vec('SCALE',c,None,None,t.ramp(branch,.312,.704,.52,1.45))
            t.bump(t.add(branch,w),.79,.55)
        else:
            t.bump(t.add(w,cracks),.72,.86)
    elif key in ('grove','cypress'):
        colour=t.ramp(w,.31,.77,.4,1.62)
        c=t.vec('SCALE',c,None,None,colour)
        t.bump(w,.7,1.56)
    elif key in ('slope','east'):
        # Dry upper ridge, bands of low woodland contouring the foothills.
        # The gullies cut across them. Expose rock according to slope.
        near=key=='slope'
        streak=t.noise(t.vec('MULTIPLY',t.p,(.027,.037,.052) if near else (.016,.069,.021)),1.,5,.63)
        ledges=t.noise(t.vec('MULTIPLY',t.p,(.023,.017,.121)),1.,4,.61)
        grove=t.noise(t.p,.092,5,.62)
        up=t.node('SeparateXYZ',t.geo.outputs['Normal']).outputs[2]
        field=t.add(t.mul(.67,streak),t.mul(.33,grove))
        dry=t.add(t.ramp(ledges,.34,.68,0.,.17),t.ramp(t.z,30.,100.,0.,.13))
        stone=t.ramp(t.add(t.mul(-.36,up),field),.225,.414,0.,.84)
        wood=t.mix(t.ramp(v,.32,.68,.0,1.),color('677068'),color('505E55'))
        crops=t.mix(t.ramp(grove,.37,.65,.0,1.),color('81816D'),color('9A916D'))
        cover=t.mix(t.ramp(t.add(field,dry),.599,.74,0.,1.),wood,crops)
        cover=t.mix(stone,cover,color('A8A08D'))
        fine=t.add(t.mul(.67,grove),t.mul(.33,w))
        cover=t.vec('SCALE',cover,None,None,t.ramp(fine,.36,.61,.65,1.12))
        # Irregular crowns from 1 to 4 metres across. Patchy, better defined
        # on the lower slopes. The rock remains bare on the ridges.
        tree=t.node('TexVoronoi',feature='F1')
        tree.inputs['Scale'].default_value=.49
        warp=t.noise(t.p,.151,2)
        p=t.vec('ADD',t.p,t.mul(3.3,warp))
        t.link(p,tree.inputs['Vector'])
        dome=t.ramp(tree.outputs['Distance'],.06,.68,1.,0.)
        canopy=t.add(t.mul(dome,.43),t.mul(w,.57))
        falloff=t.ramp(t.z,28.,84.,.96,.17)
        damp=t.add(t.mul(streak,.76),t.mul(.24,ledges))
        forest=t.ramp(damp,.388,.589,1.,.18)
        occ=t.mul(falloff,forest)
        dapple=t.mix(t.ramp(canopy,.25,.71,0,1),color('364638'),color('788066'))
        cover=t.mix(occ,cover,dapple)
        c=t.mix(.56 if near else .32,c,cover)
        relief=t.add(t.mul(w,.36),t.add(t.mul(grove,.74),t.mul(.77,t.mul(canopy,occ))))
        if near:
            c,relief=volcanic_beds(t,c,relief,grove,up)
            # Where the slope meets the roofs, a bright band of sun-dried
            # tuff below higher, cooler scrub. Let the strata follow the
            # contour across the gullies rather than stripe the entire slope.
            contour=t.add(t.z,t.mul(26.,t.add(t.noise(t.p,.011,2),-.5)))
            foot=t.ramp(contour,7.,74.,.94,.05)
            bank=t.mix(t.ramp(ledges,.36,.74,0,1),color('8B9290'),color('ACAB9B'))
            c=t.mix(foot,c,bank)
            relief=t.mul(relief,t.ramp(contour,7.,65.,.16,.87))
        t.bump(relief,.37 if near else .29,.87)
    else:
        t.bump(w,.15,.42)
    t.write('Base Color',c)
    t.tidy()

def lime_deck(key):
    """Unpaved, rolled terrace coating on the two lower southern buildings.
    Lime blooms at old leaks. Fine silt catches along the upstand at the heel
    of the parapet and in patches beside the tank and flue footings."""
    origin,(w,d)=B.NEIGHBOURS[key]
    dark=key=='dark'
    m=plain(key+'_deck','B6A690' if dark else 'C2B9A4',.86)
    t=Paint(m)
    sp=t.node('SeparateXYZ',t.p)
    px=t.math('ABSOLUTE',sp.outputs[0])
    py=t.math('ABSOLUTE',sp.outputs[1])
    mx=t.add((d if dark else w)/2-.2,t.mul(-1.,px))
    my=t.add((w if dark else d)/2-.2,t.mul(-1.,py))
    edge=t.math('MINIMUM',mx,my)
    leak=t.noise(t.p,1.49,5,.71)
    grain=t.noise(t.p,16.4,3,.68)
    worn=t.add(leak,t.mul(.35,grain))
    dirt=t.add(t.mul(.52,worn),t.ramp(edge,.01,.38,.59,0.))
    if dark:
        for p in B.TANKS['dark'][0]:
            dx,dy,dz=V(p)-V(origin)
            dist=t.node('VectorMath',t.p,(-dy,dx,dz),operation='DISTANCE').outputs['Value']
            ring=t.ramp(t.add(dist,t.mul(.406,leak)),.75,1.26,.52,0)
            dirt=t.add(dirt,ring)
    else:
        x,y,z=V(B.CHIMNEY)-V(origin)
        dist=t.node('VectorMath',t.p,(x,y,0),operation='DISTANCE').outputs['Value']
        dirt=t.add(dirt,t.ramp(dist,.43,1.1,.59,0))
    scar=t.ramp(worn,.739,.895,0.,.71)
    base=t.mix(scar,t.base,color('D5CDBB'))
    base=t.mix(t.ramp(dirt,.411,.942,0.,.82),base,color('665E50'))
    aged=t.vec('SCALE',base,None,None,t.ramp(worn,.37,.93,.53,1.19))
    t.write('Base Color',aged)
    t.bump(worn,.25,.017)
    t.tidy()
    return m

def materials():
    mats = {}
    for key, h in PALETTE.items():
        metal = key in {'iron','flashing','brass'}
        gloss = key in {'dark','turquoise','pink','tankcap','glass'}
        mats[key] = plain(key,h,.51 if metal else .38 if gloss else .79,.52 if metal else 0.)
    mats['salmon'] = worn_house()
    for k,m in mats.items():
        if k in ('salmon','peach','chalk','cream','rose','butter','sand','sage','buff',
                 'fade','coping','ochre','stone','shell','rib','mortar'):
            age_plaster(m,k)
        elif k in ('pot','new','old','calce','terracotta','pitch','pantile'):
            kiln(m,k)
        elif k in ('turquoise','dark','pink','tankcap'):
            age_tank(m,k)
        elif k in ('slope','east','promontory','tuff','strand','maquis','holm','grove','cypress'):
            rock(m,k)
        elif k not in ('wire','soot','night','glass'):
            age_detail(m,k)
    for key,col in (('linen','C1AF92'),('oat','C2B9AA'),('worn','B59C7F'),
                    ('duck','494D43'),('flax','646855')):
        mat=plain(key,col,.9)
        t=Paint(mat)
        dust=t.noise(t.p,.86,3,.57)
        creases=t.noise(t.vec('MULTIPLY',t.p,(8.,2.,1.4)),1.,2,.51)
        dim=t.ramp(t.add(dust,t.mul(.3,creases)),.35,.91,.81,1.04)
        t.write('Base Color',t.vec('SCALE',t.base,None,None,dim))
        t.surf.inputs['Sheen Weight'].default_value=.053 if key in ('duck','flax') else .113
        t.bump(creases,.17,.008)
        t.tidy()
        mats[key]=mat
    mats['muslin']=plain('muslin','988F75',.91)
    mats['oldglass']=plain('oldglass','BDC3BE',.109)
    glass=mats['oldglass'].node_tree.nodes['Principled BSDF']
    glass.inputs['IOR'].default_value=1.487
    glass.inputs['Transmission Weight'].default_value=.89
    mats['inox'] = plain('inox','C4C7C5',.223,.86)
    for roof in DECKS:
        mats[roof+'_deck']=lime_deck(roof)
    mats['bay'] = seawater()
    return mats


# Local mesh builder. A whole block, tank or hill becomes one mesh.
def pose(p, yaw=0):
    return Matrix.Translation(p) @ Matrix.Rotation(rad(yaw),4,'Z')

class Part:
    """Small batches of real geometry with shared shaders, in local metres."""
    def __init__(self, name, p=(0,0,0), yaw=0):
        self.name = 'TOWN_'+name
        self.rain = []
        self.tiles = []
        self.origin = pose(p,yaw)
        self.v, self.f, self.mid, self.smooth, self.slots = [], [], [], [], {}
    def face(self, m, f, smooth=False):
        self.f.append(tuple(f))
        self.mid.append(self.slots.setdefault(m, len(self.slots)))
        self.smooth.append(smooth)
    def add(self, vs, fs, m, smooth=False):
        start = len(self.v)
        self.v.extend(vs)
        for f in fs:
            self.face(m, (start+i for i in f), smooth)
    def panel(self, pts, m):
        pts = list(pts)
        self.add(pts,[range(len(pts))],m)
    def box(self, p, dim, m, rot=None, top=None):
        x,y,z = (d*.5 for d in dim)
        vs = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
              (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
        if rot is not None:
            R = Euler(tuple(map(rad,rot))).to_matrix()
            vs = [R @ V(v) for v in vs]
        self.add([(p[0]+a,p[1]+b,p[2]+c) for a,b,c in vs],
                 [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
        if top is not None:
            self.mid[-5] = self.slots.setdefault(top, len(self.slots))
    def grid(self, rows, m, closed=False, smooth=False, cap=False):
        start, n = len(self.v), len(rows[0])
        for row in rows:
            self.v.extend(row)
        for i in range(len(rows)-1):
            for j in range(n if closed else n-1):
                a,b = start+i*n+j, start+i*n+(j+1)%n
                self.face(m, (a,b,b+n,a+n), smooth)
        if cap:
            self.face(m,reversed(range(start,start+n)))
            self.face(m,range(len(self.v)-n,len(self.v)))
    def lathe(self, p, rz, m, n=24, smooth=True, cap=True):
        self.grid([[(p[0]+r*cos(i*2*pi/n),p[1]+r*sin(i*2*pi/n),p[2]+z)
                    for i in range(n)] for r,z in rz],m,True,smooth,cap)
    def rod(self, a,b,r,m,n=8):
        self.pipe([a,b],r,m,n)
    def pipe(self, path,r,m,n=8):
        pts,rows = list(map(V,path)), []
        u = None
        for i,p in enumerate(pts):
            t = (pts[min(len(pts)-1,i+1)] - pts[max(0,i-1)]).normalized()
            u = t.orthogonal().normalized() if u is None else (u-u.dot(t)*t).normalized()
            v = t.cross(u)
            rows.append([p + r*(u*cos(j*2*pi/n)+v*sin(j*2*pi/n)) for j in range(n)])
        self.grid(rows,m,True,True,True)
    def finish(self, bevel=0):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for k in self.slots:
            me.materials.append(MAT[k])
        me.polygons.foreach_set("material_index",self.mid)
        me.polygons.foreach_set("use_smooth",self.smooth)
        if self.rain:
            wet = me.attributes.new('TOWN_runoff','FLOAT','POINT')
            values=[0.0]*len(self.v)
            for vi,w in self.rain:
                values[vi]=w
            wet.data.foreach_set('value',values)
        if self.tiles:
            lip = me.attributes.new('TOWN_coppo','FLOAT','POINT')
            values=[0.0]*len(self.v)
            sides=[0.0]*len(self.v)
            for start,n in self.tiles:
                for i in range(n):
                    values[start+i]=1.
                    sides[start+i]=sides[start+n+i]=abs(2*i/(n-1)-1)**1.6
            lip.data.foreach_set('value',values)
            me.attributes.new('TOWN_valley','FLOAT','POINT').data.foreach_set('value',sides)
        me.update()
        obj = bpy.data.objects.new(self.name,me)
        ROOT.objects.link(obj)
        obj.matrix_world = self.origin
        if bevel:
            b = obj.modifiers.new('TOWN_eased edges','BEVEL')
            b.width, b.segments, b.angle_limit = bevel, 1, rad(35)
            b.harden_normals = True
        return obj


# Water and terrain
def submerged_ledge(t,fetch):
    """Pale seagrass and tuff glimpsed under the shallow water beside the
    eastern point. Work in metres along and across the wave-cut platform."""
    a=rad(B.RIDGES[0][1]-1.30)
    along=V((sin(a),cos(a),0.))
    across=V((cos(a),-sin(a),0.))
    origin=along*382.
    uv=t.vec('SUBTRACT',t.p,tuple(origin))
    d=t.node('VectorMath',uv,tuple(along),operation='DOT_PRODUCT').outputs['Value']
    w=t.node('VectorMath',uv,tuple(across),operation='DOT_PRODUCT').outputs['Value']
    d=t.mul(t.math('ABSOLUTE',d),.31)
    w=t.math('MAXIMUM',w,-.5)
    edge=t.add(t.add(w,d),t.mul(27.,t.add(fetch,-.5)))
    return t.ramp(edge,5.,47.,1.,0.)


def slipstream(t,w,chop):
    """Two spreading wave fronts and a churned strip off the stern. Change
    the actual water roughness instead of overlaying a second surface."""
    p=t.vec('SUBTRACT',t.p,tuple(BOAT_START))
    def along(v):
        return t.node('VectorMath',p,tuple(v),operation='DOT_PRODUCT').outputs['Value']
    back=t.add(t.mul(w,BOAT_V),t.mul(-1.,along(BOAT_AXIS)))
    across=t.math('ABSOLUTE',along((-BOAT_AXIS.y,BOAT_AXIS.x,0)))
    aft=t.ramp(back,-2.57,-.34,0.,1.)
    tail=t.ramp(back,3.45,21.,1.,0.)
    d=t.add(across,t.add(t.mul(-.296,back),t.mul(.53,chop)))
    fan=t.math('ABSOLUTE',t.add(d,-1.15))
    lines=t.ramp(fan,.07,.63,1.,0.)
    wash=t.mul(t.ramp(back,1.7,3.4,0.,1.),t.ramp(d,-.38,.83,.57,0.))
    return t.mul(t.mul(aft,tail),t.add(lines,wash))


def seawater():
    """At these grazing angles we see wind streaks, not individual wave crests.
    Combine the reflected sky with colour from the body of the bay. Cross two
    short trains of ripples over a slow wind pattern. No foam in this weather.
    One global seconds track including the two handles for shutter continuity."""
    m = plain('bay_surface','1B5971',.32)
    t = Paint(m)
    t.write('IOR',1.333)
    time=t.node('Value')
    time.label='Seconds from first frame of film'
    w=time.outputs[0]
    for f in (0, B.N+1):
        w.default_value = (B.gf(f)-1)/B.FPS
        w.keyframe_insert('default_value',frame=f)
    B.linear(t.nt)
    t.nt.animation_data.action.name = 'TOWN_breeze'
    def drift(scale,velocity,detail):
        offset=t.vec('SCALE',velocity,None,None,w)
        v=t.vec('ADD',t.p,offset)
        return t.noise(t.vec('MULTIPLY',v,scale),1.,detail,.57)
    # Slow darkening patches where a cat's-paw roughens the surface and
    # spreads sky reflection. Ripples travel west with the easterly breeze.
    # The visible water begins several hundred metres out. At that angle the
    # narrowest ripples are integrated into patches of rougher water, separated
    # by long smooth lanes where the reflection of the sky stays intact.
    # Z changes the pressure field on a long (~7 s) time scale. The
    # roughened patches grow, pass and die down as the ripple trains cross.
    lanes=drift((.009,.019,.17),(1.75,-.57,.81),2.3)
    bands=drift((.034,.065,.42),(2.03,-.59,.356),2.4)
    fetch=drift((.061,.125,1.),(1.23,-.44,.137),2.8)
    swell=drift((.094,.238,1.),(.84,-1.07,.096),3.)
    chop=drift((.74,.34,1.),(.47,-.046,.21),2.)
    energy=t.add(t.mul(.25,lanes),t.add(t.mul(.42,bands),t.mul(.33,fetch)))
    flow=t.ramp(energy,.42,.59,.17,1.4)
    wave=t.add(t.mul(.69,swell),t.mul(.31,chop))
    # The coast shelters the innermost strip of the bay. Near or far,
    # receding streaks must never pull the eye behind the gardeners.
    y=t.node('SeparateXYZ',t.p).outputs[1]
    wind=t.ramp(y,B.SEA_Y-151.,B.SEA_Y,1.,.654)
    horizon=t.ramp(y,-330.,-1960.,0.,1.)
    strength=t.mul(wind,t.add(1.,t.mul(-.69,horizon)))
    wake=slipstream(t,w,chop)
    crest=t.mul(t.mul(strength,flow),t.add(-.49,wave))
    t.bump(t.add(crest,t.mul(wake,.49)),.88,.38)
    gust=t.add(energy,t.mul(.224,wave))
    shoal=submerged_ledge(t,fetch)
    r=t.ramp(gust,.535,.688,.064,.56)
    rough=t.add(t.mul(.052,shoal),t.add(r,t.mul(horizon,t.add(.167,t.mul(-1.,r)))))
    t.write('Roughness',t.add(rough,t.mul(wake,.24)))
    blue=t.mix(t.ramp(energy,.427,.592,0,1),color('3686AA'),color('0B4063'))
    blue=t.mix(t.mul(horizon,.73),blue,color('407B97'))
    water=t.mix(shoal,blue,color('14534E'))
    t.write('Base Color',t.mix(t.mul(wake,t.mul(.65,chop)),water,color('BFD3C9')))
    channel=t.ramp(t.add(lanes,t.mul(.93,bands)),.80,1.17,1.,.13)
    t.write('Specular Tint',t.mix(t.mul(channel,t.ramp(y,-920.,-218.,0.,1.)),
                                  color('F0F9FE'),color('6191A6')))
    t.tidy()
    return m

def sea():
    # Tangent level at the water's edge. Drop away to the true curved horizon.
    q = Part('bay')
    arr = [12000*(j/BAY_STEPS)**2.1 for j in range(BAY_STEPS+1)]
    xs = [-x for x in arr[:0:-1]] + arr
    ys = [B.SEA_Y+x*(1+B.SEA_Y/12000)*-1 for x in arr[::-1]]
    q.grid([[(x,y,B.SEA_Z-(x*x+(y-B.SEA_Y)**2)/12742000)
             for x in xs] for y in ys],'bay',smooth=True)
    q.finish()


def launch():
    """Small fishing launch on the way back round the point. About 45 px
    from stern to stem. Its low wheelhouse hides the cockpit from shore."""
    q=Part('launch')
    # Stations from the transom to the high stem. A dark rub rail above a
    # water-stained green boot stripe and a pale timber upper hull.
    hull=[(-2.65,.48,.53),(-2.21,.91,.49),(-1.47,1.,.46),(-.35,1.047,.45),
          (.93,.986,.51),(1.86,.71,.66),(2.56,.32,.84),(2.88,.029,.98)]
    rings=[]
    for h,width,l in ((-.63,.44,.73),(-.04,.82,.87),(.14,.91,.941),
                      (.84,.995,.99),(.94,1.009,1.),(1.,1.,1.)):
        sides=[[(x*l,sign*y*width,h*z) for x,y,z in hull] for sign in (-1,1)]
        rings.append(sides[0]+sides[1][::-1])
    for j,m in enumerate(('iron','shutter','chalk','rust','coping')):
        q.grid(rings[j:j+2],m,True,True)
    q.panel(rings[-1],'sand')
    q.box((-.42,0,.619),(2.063,1.61,.54),'chalk')
    q.box((-.44,0,1.204),(1.87,1.56,.741),'glass')
    q.box((-.463,0,1.59),(2.19,1.82,.11),'stone')
    for x in (-1.362,-.239,.478):
        for side in (-1,1):
            q.box((x,side*.772,1.182),(.083,.095,.765),'cream')
    q.rod((-.71,-.17,1.61),(-.819,-.17,2.48),.044,'iron',6)
    q.rod((.05,0,1.62),(.05,0,1.77),.116,'chalk',10)
    for side in (-1,1):
        for x in (-1.66,-.33,.74):
            q.lathe((x,side*.97,.059),[(.079,0),(.144,.096),(.136,.298),(.051,.417)],'dark',7)
    obj=q.finish()
    p=BOAT_START
    sea_z=B.SEA_Z-(p.x**2+(p.y-B.SEA_Y)**2)/12742000.
    swell=relief1(SEED+61)
    def crossing(g):
        # Sample the same long swell at the bow, stern and centre of buoyancy.
        t=(g-1)/B.FPS
        a=t*.58
        pitch=(swell(a-.26)-swell(a+.26))*.88
        heave=.071*swell(a)
        centre=p+BOAT_AXIS*(BOAT_V*t)+V((0,0,sea_z+heave))
        return B.pose(centre,(1.38*swell(a+.97),pitch,BOAT_YAW))
    B.bake(obj,crossing)
    obj.animation_data.action.name='TOWN_rounding_the_point'

def relief1(seed):
    """Continuous one-dimensional value noise in bearing or distance."""
    rng = Random(seed)
    a = [rng.uniform(-1.,1.) for i in range(719)]
    def sample(x):
        i = math.floor(x)
        t = x-i
        return a[i%719]+(a[(i+1)%719]-a[i%719])*t*t*(3-2*t)
    return sample

def slope_normals(mesh,n,m):
    """The western massif has crenellations along the skyline. At 400 m
    we see slopes through air. Average across a ~23 m stand of scrub to
    keep narrow radial facets from shading entire ridges like pleats.
    Leave the silhouette, the back of the hill and the steep bluffs alone."""
    import numpy as np
    buf=np.empty(len(mesh.vertices)*3,dtype=np.float32)
    mesh.vertices.foreach_get('normal',buf)
    front=buf[:3*n*m].reshape(m,n,3)
    width=10
    pad=np.pad(front,((0,0),(width,width),(0,0)),mode='edge')
    avg=np.zeros_like(front)
    for i in range(2*width+1):
        avg+=pad[:,i:i+n]*(1+width-abs(i-width))/(width+1)**2
    blend=np.clip((front[:,:,2:3]-.13)*1.55,0.,.92)
    front[:]=avg*blend+front*(1-blend)
    front/=np.maximum(1e-5,np.linalg.norm(front,axis=2,keepdims=True))
    mesh.normals_split_custom_set_from_vertices(buf.reshape(-1,3).tolist())
    mesh.update()

def mountains():
    # The eastern headland falls into the water behind the church. To the west
    # the long inlet in front of the mountain leaves a saddle open to the sun.
    contours = (
        [(85,0),(87,.88),(89,1.6),(94,1.88),(99,2.53),(102,3.1),(109,2.95),
         (112,3.44),(117,3.67),(118,4.),(120,3.79),(122,2.85),(125,2.2),
         (127,2.48),(130.1,1.63),(131.8,1.7),(132.42,1.3),
         (133.19,1.25),(134.1,.77),(135.25,.87),(135.6,.69),(136.5,.56),
         (137.1,.28),(137.82,.19),(138,0.)],
        [(234,0),(238,1.55),(241,2.67),(244,3.05),(248,4.56),(250,4.23),
         (253,3.),(255,3.4),(257,4.3),(261,7.12),(264,8.26),(266,9.77),
         (267,10.85),(269,10.45),(272,11.63),(275,12.44),(277,13.5),(278,14),
         (281,12.55),(284,11.07),(286,11.49),(289,8.55),(292,5.78),(295,0)])
    for i,(a,b,peak) in enumerate(B.RIDGES):
        q = Part(('east_hills','western_ridge')[i])
        n = relief1(COAST_SEED+i)
        radius = (1300,518)[i]
        steps = TERRAIN_STEPS[i]
        m = ('east','slope')[i]
        cols = []
        for k in range(steps+1):
            az = a+(b-a)*k/steps
            t = az-a
            h = B.at(contours[i],az)[0]
            h += min(.092*h,.43)*(.72*n(.32*t)+.46*n(1.43*t+51)+.25*n(3.7*t+154)
                             +.11*n(8*t+179)+.05*n(13*t-6))
            h = min(h,peak+.16)
            nr = 1.+.038*n(t*.12)+.013*n(t*.36)
            cols.append((V((sin(rad(az)),cos(rad(az)),0.)),nr,t,h))
        rows=[]
        # Broad coastal slopes. Sample ridged noise in metres in the horizontal
        # plane, at three wavelengths, so the gullies turn as they descend.
        def ground(x,y,size):
            return noise.noise((x/size,y/size,91.23),noise_basis='PERLIN_NEW')
        for j in range(SLOPE_ROWS[i]+1):
            f = j/SLOPE_ROWS[i]
            row=[]
            for k,(d,nr,t,h) in enumerate(cols):
                # Only the crest carries the high frequency skyline. Smooth the
                # height field across the slopes or it looks like vertical pleats.
                seg = cols[max(0,k-8):k+9]
                h0 = sum(r[-1] for r in seg)/len(seg)
                h = h0+(h-h0)*f**12
                dist = radius*nr*(.61+.39*f)
                x,y,_ = d*dist
                scale = (2.2,1.0)[i]
                x/=scale
                y/=scale
                broad = ground(x,y,79)
                fold = .32-abs(ground(x+.7*broad,y,40))
                ravine = .2-abs(ground(x,y,16))
                offset = 25.8*broad+9.6*fold+4.12*ravine+1.64*ground(x,y,6)
                altitude = tan(rad(h))*radius*nr
                z = altitude*f**1.33 - 17*(1-f)**3
                z += min(1,altitude/38.) * (4*f*(1-f))**.63*offset
                edge = min(t,b-a-t)
                if i:
                    z-=23*(1.-B.ease(edge,.01,2.3))**2
                else:
                    # The far cape enters the sea in several little fingers.
                    # Tilt the gullies towards shore and let the lower beds
                    # stand out as worn terraces on the last three bearings.
                    z+=B.ease(t,42,48)*(1.-f)*(
                        4.9*n(t*1.34+4.9*f)+2.1*n(t*5.6+2.6*f)+1.109*n(t*8.3-3*f))
                    # Two lower shelves and a small incised inlet break the
                    # smooth arc of the end of the cape as it enters the bay.
                    shore=B.ease(t,48.,51.)*(1.-B.ease(f,.61,.94))
                    notch=shore*(.57*n(f*6.56+2.4)+.24*n(f*13.11+.2))
                    fall=1.-B.ease(edge,.011,.804+1.48*(1.-f)+notch)
                    z-=24*fall**2
                    z+=shore*(1.-B.ease(edge,.68,4.))*(4.1*n(t*4.8+2.11*f)+1.76*n(t*5.4+f*12))
                row.append(d*dist+V((0,0,z)))
            rows.append(row)
        q.grid(rows,m,smooth=True)
        # Rear slope prevents razor-thin crests and opens to the same sky.
        top = rows[-1]
        q.grid([top,[V((v.x*1.067,v.y*1.067,v.z*.63-5.3)) for v in top]],m,smooth=True)
        mountain=q.finish()
        if i:
            slope_normals(mountain.data,steps+1,SLOPE_ROWS[i]+1)
            upland_houses(q)
    headlands()

def upland_houses(terrain):
    """The populated terraces below the western ridge. A handful of houses
    climbing behind the 27 foreground blocks. Each step is on the measured
    bedrock of the hillside. Nothing is a card, including the windbreaks."""
    from mathutils.bvhtree import BVHTree
    hillside=BVHTree.FromPolygons(terrain.v,terrain.f)
    rng=Random(COAST_SEED+70)
    for i,(azimuth,depth,n,a) in enumerate(UPLANDS):
        base=B.heading(azimuth)*depth
        angle=360-azimuth+a
        q=Part('hillside_%02d'%i,base,angle)
        def ground(x,y):
            start=q.origin @ V((x,y,150))
            return hillside.ray_cast(start,(0,0,-1))[0].z
        def shrub(x,y,h,tree=False):
            p=V((x,y,ground(x,y)-.34))
            coast_stone(q,p,0,(.12 if tree else .85)*h,h,'cypress' if tree else 'grove',rng,True)
        # A narrow path across a made ledge with old tuff retaining wall.
        w0 = -.5*n*7
        for j in range(n):
            w=rng.uniform(4.7,8.7)
            x,y=w0+w*.5,rng.uniform(-.55,.75)
            w0+=w+rng.choice((.14,.18,2.8))
            d=rng.uniform(5.,8.5)
            z=ground(x,y-d/2)
            h=z+rng.choice((4.14,4.17,5.4,6.86))+rng.uniform(-.19,.19)
            col=rng.choice(('tufo','tufo','lime','lime','terra'))
            q.box((x,y,h-6.15),(w,d,12.3),col)
            q.box((x,y,h+.093),(w+.31,d+.39,.211),'lime')
            q.box((x-.07,y+.11,h+.22),(w-.62,d-.96,.12),'tufo')
            if rng.random()<.49:
                q.box((x-.22*w,y+.21*d,h+.94),(2.94,2.55,1.53),'terra')
                q.box((x-.22*w,y+.21*d,h+1.78),(3.13,2.71,.17),'lime')
            left,right=x-.5*w,x+.5*w
            v=y-d*.5
            low=z-4.1
            q.box((x,v-.87,low+2.2),(w-.061,1.81,4.4),'tufo')
            cols=2 if w<6.4 else 3
            for k in range(cols):
                u=left+w*(k+.5)/cols+rng.uniform(-.18,.18)
                for l in range(1 if h-z<4.9 else 2):
                    e=h-1.72-2.93*l
                    shade='farsill' if rng.random()<.79 else 'terra'
                    q.box((u,v-.047,e),(rng.uniform(.78,1.23),.13,1.34),shade)
                    if l==0 and k==0 and rng.random()<.41:
                        q.box((u,v-.48,e-.84),(1.91,1.05,.19),'lime')
                        q.box((u,v-.85,e-.47),(1.89,.12,.64),'tufo')
            if j==0 and i in (0,2):
                shrub(left-1.8,v-1.55,rng.uniform(4.4,6.14),True)
                shrub(left-3.32,v-1.21,rng.uniform(3.3,5.1),True)
                shrub(left-4.3,v-1.94,1.77)
            elif j==n-1 and i in (0,3):
                shrub(right+1.83,v+2.35,4.81,True)
            for k in range(rng.randint(3,6)):
                shrub(x+w*rng.uniform(-.49,.49),v-rng.uniform(2.4,5.49),rng.uniform(.9,1.69))
        q.finish()


def coast_stone(q,p,az,r,h,m,rng,leaf):
    """Boulders on the wave-cut platform, or cushions of low maquis. Embed
    their roots deeply so a steeply sloping cliff never leaves one afloat."""
    along=V((cos(az),-sin(az),0))
    across=V((sin(az),cos(az),0))
    lip=math.degrees(az)>127 and q.name=='TOWN_coast_00'
    count=5 if leaf else 6
    phase=rng.uniform(0,1.1)
    tilt=along*rng.uniform(-.24,.24) + across*rng.uniform(-.24,.24)
    rows=[]
    width=rng.uniform(.57,1.07)
    profile=((.96,-1.2),(1.12,.25),(.48,.91)) if leaf else ((1.,-1.7),(.96,.43),(.75,1.))
    for coeff,elev in profile:
        row=[]
        for j in range(count):
            a=phase+2*pi*j/count
            delta=r*(coeff*rng.uniform(.8,1.2)*(along*cos(a)+width*across*sin(a))+tilt*elev)
            delta.z=h*elev*rng.uniform(.83,1.18)
            row.append(p+delta)
        rows.append(row)
    if lip and leaf:
        # Lower branches breaking the silhouette at the point. Give large
        # bushes a rough crown while preserving the seed of adjacent groups.
        wig=Random(int(45*p.x+829*p.y+19*h))
        rows=[]
        for fill,elev in ((.84,-1.1),(1.,.14),(.86,.67),(.28,.949)):
            row=[]
            for j in range(7):
                a=phase+(.74*elev+2*pi*j)/7
                shape=along*cos(a)+width*across*sin(a)
                v=r*(fill*wig.uniform(.67,1.24)*shape+tilt*elev)
                v.z=h*elev*wig.uniform(.78,1.19)
                row.append(p+v)
            rows.append(row)
    q.grid(rows,m,True,leaf,True)

def olive_scrub(q,rows):
    """Clumps of low grey-green foliage on the saddle below the hill houses.
    Nothing reaches the bare slopes above them."""
    rng=Random(COAST_SEED+13)
    for centre in SPUR_CLUMPS:
        row=rows[9]
        for j in range(7):
            f=centre+rng.uniform(-3.,3.)
            n=int(f)
            p=row[n].lerp(row[n+1],f-n)
            p=p.lerp(rows[8 if j%2 else 10][n],rng.uniform(.02,.2))
            p.z-=.48
            h=rng.uniform(1.53,3.35)
            r=rng.uniform(1.04,2.89)
            for k in range(2):
                drift=V((r*rng.uniform(-.51,.45),r*rng.uniform(-.65,.71),0))
                coast_stone(q,p+drift,0,r*.91,h*rng.uniform(.71,1.),'grove',rng,True)


def headlands():
    """At the nose of each cape the sea has cut away the lower beds of tuff.
    The slope above has bands of low scrub lapping over bare, dry rock."""
    for i,(a,b,hmax) in enumerate(B.RIDGES):
        q=Part('coast_%02d'%i)
        n=relief1(COAST_SEED+i+93)
        rng=Random(COAST_SEED+i+221)
        rows=[]
        for j,(dr,cliff,slope) in enumerate(CLIFF_PROFILE):
            f=j/(len(CLIFF_PROFILE)-1)
            row=[]
            for k in range(CAPE_STEPS+1):
                t=k/CAPE_STEPS
                u=48*t
                az=rad(a+(b-a)*t)
                # Buttresses at several scales. Strongest on the exposed face.
                scallop=(455,301)[i]*(.785+.045*n(7*t+11)+.024*n(u*.9+4))
                gullies=(1-.88*f)*(2.4*n(u*3+f)+1.65*n(5.*u-f)+rng.uniform(-.85,.85))
                r=scallop+dr*(1.-.28*i)+gullies
                envelope=min(1,t*6.,(1-t)*4.8)
                height=1.19+.57*n(4*t)+.17*n(14*t+41)+.045*n(1.72*u)
                if i:
                    height+=1.34+.91*n(3.64*t+38)
                h0=r*tan(rad(height))*envelope
                toe=B.ease(min(t,1-t),.0,.118)
                z=h0*slope+cliff-(1-toe)**2*21.
                z+=n(3.91*u+2*f)*.9+n(1.5*u+f)*1.12+.42*n(5*u-2*f)
                row.append(V((r*sin(az),r*cos(az),z)))
            rows.append(row)
        q.grid(rows[:3],'strand',smooth=True)
        q.grid(rows[2:6],'tuff',smooth=False)
        q.grid(rows[5:],'promontory',smooth=True)
        # The rocky margins show through the gaps on either side of town.
        for k in range(5,CAPE_STEPS-3):
            t=k/CAPE_STEPS
            az=rad(a+(b-a)*t)
            if i or t<.55:continue
            d=V((sin(az),cos(az),0))
            if rng.random()<.22+.29*n(16*t) and rows[2][k].z>B.SEA_Z-2.:
                p=rows[1][k]-rng.uniform(.2,2.24)*d
                p.z=B.SEA_Z-.29
                coast_stone(q,p,az,rng.uniform(.8,2.79),rng.uniform(.59,2.14),
                            rng.choice(('strand','tuff','strand')),rng,False)
            scar=n(t*22+1.9)
            if scar>.08 and rng.random()<.50:
                p=rows[4][k]
                coast_stone(q,p,az,rng.uniform(1.3,3.1),rng.uniform(1.85,4.81),'tuff',rng,False)
            if rows[5][k].z < B.SEA_Z+1. or rng.random()>.58-.4*scar:continue
            j=rng.choice((5,5,6,6,7,8,9))
            p=rows[j][k]
            r=rng.uniform(.93,2.26)
            m=rng.choice(('maquis','maquis','holm','promontory'))
            coast_stone(q,p,az,r,r*rng.uniform(.67,1.24),m,rng,True)
            if rng.random()<.33:
                coast_stone(q,rows[j][k+1],az,r*.7,r*.72,'holm',rng,True)
        if not i:
            scrub(q,rows,a,b)
        else:
            olive_scrub(q,rows)
        q.finish()

def scrub(q,rows,a,b):
    # Small overlapping crowns give a continuous vegetated lip. The eroding
    # face on the south of the point is mostly bare below the lip.
    rng=Random(COAST_SEED*7)
    start=int(.72*CAPE_STEPS)
    for j in range(5,10):
        for k in range(start,CAPE_STEPS-2):
            t=k/CAPE_STEPS
            az=rad(a+(b-a)*t)
            p=rows[j][k]
            if p.z < B.SEA_Z+1.54:continue
            if j in (7,8) and rng.random()<.58:continue
            if j==5 and (rng.random()<.38 or (t<.892 and t>.85)): continue
            if j!=6 and t<.82: continue
            factor=rng.uniform(.42,1.23)*(.65 if j==5 else 1.)
            h=1.23*factor*(1.17+.53*sin(168*t)+.12*sin(525*t))
            m=rng.choice(('maquis','maquis','holm','promontory'))
            coast_stone(q,p,az,1.88*factor,h,m,rng,True)
    # A scatter of detached blocks below the nose and a dark, shallow
    # shelf near the waterline. Use small irregular clusters in the coves.
    rng=Random(COAST_SEED*47)
    for k in range(int(.826*CAPE_STEPS),CAPE_STEPS):
        p=rows[1][k]
        az=rad(a+(b-a)*k/CAPE_STEPS)
        if p.z<B.SEA_Z-6.3:continue
        d=V((sin(az),cos(az),0))
        r=1.75+.68*sin(.36*k)+.25*cos(3.23*k)
        v=p-rng.uniform(.02,2.87)*d
        v.z=B.SEA_Z-.35
        if k%4==1:continue
        coast_stone(q,v,az,r,rng.uniform(.63,1.2)*r,rng.choice(('tuff','strand')),rng,False)
        if k%3==1:
            coast_stone(q,v-1.84*d,az,r*.76,.83,'strand',rng,False)
    # At the far end the erosion cuts across the grain. Follow the actual
    # sea-level contour down each strip, including the return around the cape.
    margin=[]
    for row in rows:
        for k in range(len(row)-1,267,-1):
            right,left=row[k],row[k-1]
            if left.z>B.SEA_Z and right.z<=B.SEA_Z:
                margin.append(left.lerp(right,(left.z-B.SEA_Z)/(left.z-right.z)))
                break
    for v0,v1 in zip(margin,margin[1:]):
        span=v1-v0
        az=math.atan2(v0.x,v0.y)
        step=V((cos(az),-sin(az),0.))
        count=math.ceil(span.length/2.21)
        for j in range(count):
            p=v0+span*(j/count)+step*rng.uniform(-.8,1.5)
            p.z=B.SEA_Z-.49
            m=rng.choice(('tuff','strand','strand'))
            coast_stone(q,p,az,rng.uniform(1.39,3.68),rng.uniform(1.08,4.11),m,rng,False)
            if j%3!=0:
                coast_stone(q,p+3.39*step,az,rng.uniform(1.31,2.14),
                            rng.uniform(.7,1.48),'strand',rng,False)
    # A row of windbreak cypresses, set back from the edge on a higher bench.
    for k,h in [(268,3.7),(273,4.8),(275,5.75),(277,5.15),(287,3.8)]:
        az=rad(a+(b-a)*k/CAPE_STEPS)
        p=rows[8][k]
        coast_stone(q,p,az,h*.123,h,'holm',rng,True)


# Dome and bell opening
def rose_window(q,angle):
    """Eight deep, three-lobed openings, with a curved reveal and a lime surround.
    Coordinates on the cylinder unroll to x across the opening, z up."""
    R, zc = 6.76,10.21
    def wall(x,z,off=0):
        a = angle + x/R
        return ((R+off)*cos(a),(R+off)*sin(a),zc+z)
    outline = [(0,1.7),(.32,1.66),(.57,1.53),(.74,1.32),(.81,1.07),
               (.79,.75),(.815,.46),(.94,.10),(1.19,-.32),(1.32,-.64),
               (1.36,-.94),(1.31,-1.21),(1.16,-1.43),(.94,-1.58),
               (.65,-1.63),(.37,-1.56),(.13,-1.4),(0,-1.37)]
    edge = R*pi/WINDOW_COUNT
    out = [(edge*i/4,2.46) for i in range(5)]
    out += [(edge,2.46-4.92*i/8) for i in range(1,9)]
    out += [(edge*(5-i)/5,-2.46) for i in range(1,6)]
    def mirror(coords):
        return coords+[(-x,z) for x,z in reversed(coords[1:-1])]
    def ring(scale,off):
        return [wall(x*scale,z*scale,off) for x,z in mirror(outline)]
    q.grid([ring(1,-.91),ring(1,.065)],'buff',True)
    q.grid([ring(1,.065),ring(1.04,.163),ring(1.15,.163),ring(1.18,.04),
            ring(1.18,0)],'limewash',True)
    q.grid([ring(1.18,0),[wall(x,z) for x,z in mirror(out)]],'ochre',True,True)
    q.panel(reversed(ring(1,-.88)),'night')
    # Transom inside the depth, beneath the hood. Fine old metal glazing bars.
    for h,w in ((.48,.82),(-.09,1.04),(-1.,1.34)):
        q.rod(wall(-w,h,-.26),wall(w,h,-.26),.041 if h>.4 else .022,'flashing')
    for x in (-.58,0,.58):
        q.rod(wall(x,-1.55,-.32),wall(x,1.58,-.32),.033,'iron')
    for x in (-.44,.18):
        q.panel([wall(x,-1.46,-.85),wall(x+.26,-1.41,-.85),
                 wall(x+.26,.43,-.85),wall(x,.43,-.85)],'soot')
    # Twin pilaster in sun-worn arris.
    ang = angle+pi/WINDOW_COUNT
    for off in (-.17,.17):
        a = ang+off/R
        for r,w,z,h in ((.23,.30,10.18,4.94),(.32,.316,12.42,.34),(.36,.326,8.01,.5)):
            q.box((R*cos(a),R*sin(a),z),(r,w,h),'ochre',(0,0,math.degrees(a)))
    a = angle+pi/WINDOW_COUNT
    # Thin shadow-casting courses run out at the pilasters.
    for w,z in ((1.02,12.23),(.91,12.07),(.76,8.41),(.85,8.31)):
        q.box((6.895*cos(a),6.895*sin(a),z),(.142,w,.082),'stone',(0,0,math.degrees(a)))
    q.box((6.86*cos(a),6.86*sin(a),12.34),(.23,1.009,.193),'ochre',(0,0,math.degrees(a)))

def medallion(q,i,ang):
    """Ochre hood, a small lime bead, and the reveal behind its drip."""
    def p(x,z,r):
        a=ang+x/7
        return (r*cos(a),r*sin(a),14.74+z)
    def ring(r,w,h,half=False):
        n=2*ARCH_SEGMENTS
        return [p(w*cos(2*pi*k/n),h*sin(2*pi*k/n),r)
                for k in range(n//2+1 if half else n)]
    q.grid([ring(6.84,1.483,1.36,True),ring(7.083,1.493,1.36,True),
            ring(7.139,1.401,1.247,True),ring(7.086,1.071,.914,True)],'ochre')
    q.grid([ring(6.98,1.099,.957),ring(7.079,1.109,.948),
            ring(7.112,1.043,.882),ring(7.104,.981,.816),
            ring(6.902,.943,.754)],'stone',True)
    q.grid([ring(6.902,.943,.754),ring(6.875,.549,.441),
            ring(6.878,.345,.28)],'limewash',True,True)
    q.panel(ring(6.878,.345,.28),'limewash')
    if i==0:
        # The same pale blemish on the central inset in both day and dusk.
        q.panel([p(x,z,6.888) for x,z in ((-.369,.051),(-.18,-.041),(-.224,-.176),
                   (.11,-.153),(.263,.015),(.48,.149),(.159,.112),(-.071,.194),(-.11,.092))],'calce')
        q.panel([p(x,z,6.892) for x,z in ((-.21,.037),(-.058,-.089),(.106,-.08),
                   (.244,.043),(.099,.072),(-.014,.128),(-.093,.081))],'stone')

def shell(q):
    """The round reveals straddle the spring line. Cut them out of both the
    lower cylindrical band and the upper skin, keeping the angle divisions
    matched to the profile used by medallion()."""
    cols=[]
    n=ARCH_SEGMENTS
    edge=7*pi/WINDOW_COUNT
    for j in range(WINDOW_COUNT):
        a=rad(DRUM_DIRECTION)+2*pi*j/WINDOW_COUNT
        xs=[(-edge+(edge-1.014)*i/4,0) for i in range(4)]
        xs+=[(-1.014*cos(k*pi/n),.857*sin(k*pi/n)) for k in range(n+1)]
        xs+=[(edge-(edge-1.014)*i/4,0) for i in (3,2,1)]
        cols.extend((cos(a+x/7),sin(a+x/7),h) for x,h in xs)
    belt=[]
    for t in (0.,.62,1.):
        belt.append([(7.05*c,7.05*s,13.23+t*(1.51-h)) for c,s,h in cols])
    q.grid(belt,'ochre',True,True)
    rows=[]
    for j in range(27):
        row=[]
        for c,s,h in cols:
            if j<5:
                z=14.74+h+(1.52-h)*j/5
                tilt=math.asin((z-14.56)/6.94)
            else:
                t=(j-5)/21
                theta=math.asin(1.7/6.94)
                tilt=theta+t*(1.357-theta)
                z=14.56+6.94*sin(tilt)
            r=7.03*cos(tilt)
            row.append((r*c,r*s,z))
        rows.append(row)
    q.grid(rows,'shell',True,True)

def lantern(q):
    q.lathe((0,0,0),[(1.92,20.58),(1.88,20.92),(1.65,21.17),(1.66,24.04),
                      (1.81,24.14),(1.81,24.29),(2.,24.37),(2.,24.58)],'ochre',24)
    for k in range(WINDOW_COUNT):
        a=rad(143)+2*pi*k/WINDOW_COUNT
        q.box((1.62*cos(a),1.62*sin(a),22.58),(.14,.84,2.42),'cream',(0,0,math.degrees(a)))
        q.box((1.65*cos(a+.36),1.65*sin(a+.36),22.59),(.22,.2,2.95),'ochre',
              (0,0,math.degrees(a+.36)))
    q.lathe((0,0,0),[(1.98,24.54),(1.98,24.70),(1.66,24.76),(1.63,25.01),
                      (1.34,25.41),(.71,25.95),(.31,26.46),(.28,26.62)],'shell',32)
    q.lathe((0,0,0),[(.14,26.36),(.16,26.67),(.21,26.78),(.16,26.97),
                      (.075,26.99),(.057,28)],'brass',16)
    q.box((0,0,27.54),(.93,.09,.10),'iron',(0,0,58))
    q.box((0,0,27.44),(.095,.10,1.12),'iron')

def bell_volutes(q):
    """Two curved cheeks of ochre stucco over the little side opening."""
    for s in (-1,1):
        profile = [(.17,1.49),(.31,1.34),(.34,1.04),(.42,.69),(.54,.46),
                   (.71,.29),(.94,.22),(1.17,.19),(1.28,.03)]
        rows=[[(8.57+s*u,v,9.55+z) for u,z in profile] for v in (-2.91,-1.09)]
        q.grid(rows,'butter',smooth=True)
        for edge in rows:
            q.panel(edge+[(8.57,edge[0][1],9.56)],'ochre')
            q.pipe(edge,.045,'stone',6)
        for z in (6.69,8.71):
            q.box((8.57+s*.76,-2,z),(.69,1.93,.149),'stone')
        q.box((8.57+s*.76,-2.83,7.69),(.21,.106,1.97),'stone')
    q.lathe((8.57,-2,10.84),[(.26,0),(.35,.21),(.28,.34),(.125,.53),(.08,.81)],'stone',12)
    q.box((8.56,-2,8.82),(1.19,.31,.24),'iron')
    q.rod((8.57,-2,6.55),(8.57,-2,7.27),.041,'wire')

def flanks(q):
    # Short sections of shallow lead-coloured vault, with a repaired strip.
    for k, (x,d,r) in enumerate(((-5.3,3.2,1.79),(-1.36,2.71,2.22),(3.23,2.54,2.37))):
        def rib(y):
            return [(x+r*(j/5-1),y,7.36+.36*(1-(1-j/5)**2)) for j in range(11)]
        q.grid([rib(-7.82),rib(-7.82+d)],'rib' if k!=1 else 'flashing',smooth=True)
        q.panel(rib(-7.825),'mortar')
        q.pipe(rib(-7.81),.035,'coping',5)
    # Eroded lime around the little oval grille below the drum.
    y=-7.812
    q.box((-.92,y-.018,5.83),(3.04,.146,2.38),'sand')
    q.box((-.92,y-.087,5.85),(2.98,.085,2.31),'butter')
    def oval(off,scale):
        return [(-.83+scale*.97*cos(v),y-off,5.88+scale*.63*sin(v))
                for v in [i*pi/12 for i in range(24)]]
    q.grid([oval(.12,1.0),oval(.21,.97),oval(.18,.85)],'stone',True)
    q.panel(oval(.144,.9),'night')
    q.box((-.83,y-.183,5.88),(1.71,.055,.054),'iron')
    for k in (-1,0,1):
        q.box((-.83+.34*k,y-.193,5.88),(.059,.064,1.07),'flashing')
    q.pipe([(-6.74,-8.,6.88),(-4.1,-8.03,6.64),(-1.,-8.02,6.6),
            (2.05,-7.96,6.72),(6.02,-7.99,7.14)],.031,'iron',5)

def broken_render(q):
    """The right-hand edge below the dome. Where rain comes between the
    lead and the cement, ochre lime has come away from courses of yellow
    tuff. The remaining coat overlaps the exposed stones by a few cm."""
    y=-7.8
    rng=Random(SEED+410)
    def outline(cx,z,width,height,mat,drift):
        r = width*.5
        t = height*.5
        contour=[(-.98,-.59),(-.72,-.93),(.56,-.88),(.91,-.64),(.957,.6),
                 (.68,.936),(-.79,.93),(-.988,.36)]
        w=rng.uniform(.81,1.02)
        ring=[(u+rng.uniform(-.064,.06),v+rng.uniform(-.054,.057)) for u,v in contour]
        def layer(k,d):
            return [(cx+u*r*k,y-d,z+k*(v*t*w+u*drift)) for u,v in ring]
        front=rng.uniform(.023,.036)
        # Omit the stones that stay behind the plaster.
        if any(a[0]-r<=cx<=b[0]+r for a,b in zip(left,right) if abs(z-a[2])<t+.12):
            q.grid([layer(1,.005),layer(.934,front)],mat,closed=True,cap=True)
    # Zigzag fall of the two torn edges of the lime coat.
    left,right=[],[]
    profile=((2.,4.09,6.79),(3.12,4.63,6.74),(3.89,4.37,6.77),(4.04,5.01,6.732),
             (4.31,4.796,6.52),(4.53,5.16,6.77),(4.87,5.16,6.23),(5.34,5.68,6.63),
             (5.43,5.52,6.67),(5.54,5.528,6.48),(5.64,5.26,6.39),(6.03,5.16,6.41),
             (6.12,5.56,6.09),(6.24,5.42,6.24),(6.49,5.70,6.01),(6.88,5.85,5.97))
    for j in range(67):
        z=2.+4.88*j/66
        a,b=B.at(profile,z)
        def step(): return rng.uniform(-.18,.202) * min(1.,(b-a)*2.)
        left.append((a+step(),y-.043,z))
        right.append((b-step(),y-.043,z))
    # White mortar bed with individual rough blocks beside a split joint.
    q.box((5.33,y-.0045,4.445),(3.488,.013,4.92),'sand')
    z=2.
    while z<6.80:
        h=min(6.9-z,rng.uniform(.169,.263))
        x=3.636
        while x<6.969:
            span=min(7.081-x,rng.uniform(.337,.582))
            outline(x+span/2,z+h*.5,span,h,rng.choice(('sand','tufello','tufello','ochre','sand','tufello','butter')),rng.uniform(-.013,.016))
            x+=span
        z+=h
    for i,edge in enumerate((left,right)):
        x=7.1 if i else .54
        seal=[(x,y-.043,z) for _,_,z in edge]
        q.grid([seal,edge] if i else [edge,seal],'butter')
        side=1 if i else -1
        worn=[(u-side*rng.uniform(.036,.179)*min(1,(b[0]-a[0])),y-.039,z)
              for (u,_,z),a,b in zip(edge,left,right)]
        q.grid([edge,worn] if i else [worn,edge],'sand')
        q.grid([worn,[(u+side*.018,y-.01,z) for u,_,z in worn]],'terra')
    for x,w,l in ((1.32,.271,1.59),(2.04,.155,1.13),(3.96,.621,2.366),
                  (4.96,.107,1.112),(5.283,.086,.643),(6.91,.136,1.64)):
        drips(q,x,y-.043,6.90,w,l,'butter',rng,weight=1.11)


def storm_wire(q,t):
    # Ground conductor following one rib, reappearing below the upper cornice.
    u=V((cos(t),sin(t),0))
    a=V((-sin(t),cos(t),0))
    z=V((0,0,1))
    pts=[(7.158*cos(v)+.11)*u+.075*a+(14.62+7.01*sin(v))*z
         for v in [j*.076 for j in range(18)]]
    q.pipe(pts,.026,'iron',6)
    for v in pts[1::4]:
        q.rod(v-u*.205,v+.034*u,.035,'rust',5)
    path=[7.31*u+14.72*z,7.39*u+14.49*z,7.34*u+14.18*z,7.12*u+14.06*z,
          7.26*u+13.62*z,7.53*u+13.34*z,7.55*u+12.98*z,7.21*u+12.44*z,
          7.06*u+12.23*z,7.05*u+8.23*z,7.34*u+7.83*z,7.75*u+7.56*z]
    q.pipe(path,.031,'rust',6)
    for h in (9.5,11.6,13.9):
        q.rod(6.76*u+z*h,7.13*u+z*h,.037,'iron',5)


def church_base(p):
    # The crossing rests in a set of lime-vaulted volumes, with a little
    # twin pier bell opening to one side. Local -Y points WNW.
    q=Part('dome_basilica',p,240)
    q.box((0,3.7,-3.62),(14.2,23,21.76),'butter')
    q.box((0,0,-4.2),(20.2,10.3,20.3),'sand')
    q.box((0,3.7,7.18),(14.68,23.5,.34),'coping')
    q.box((-5.4,-2.7,1.43),(4.4,11,9.1),'ochre')
    q.lathe((0,0,0),[(6.96,5.38),(6.96,7.21),(7.22,7.43),(7.22,7.68),
                      (6.76,7.83)],'ochre',80)
    # Small side bell opening.
    q.box((8.57,-2,1.42),(2.04,2.16,10.24),'ochre')
    for s in (-1,1):
        q.box((8.57+s*.76,-2,7.67),(.52,1.62,2.87),'butter')
    for z,dim in ((6.34,2.31),(9.14,2.23),(9.46,2.42)):
        q.box((8.57,-2,z),(dim,dim-.3,.3),'stone')
    q.lathe((8.57,-2,7.14),[(.55,0),(.48,.13),(.33,.45),(.31,.87),(.13,1.02),(.1,1.96)],'iron',16)
    bell_volutes(q)
    flanks(q)
    broken_render(q)
    q.finish()

def dome():
    """Church diameters in nominal 14 m drum widths, with finial at DOME."""
    p = (B.DOME[0], B.DOME[1], B.DOME[2]-28)
    q = Part('dome',p)
    for i in range(WINDOW_COUNT):
        a = rad(DRUM_DIRECTION)+2*pi*i/WINDOW_COUNT
        rose_window(q,a)
        medallion(q,i,a)
        t = a+pi/WINDOW_COUNT
        q.pipe([((7.024*cos(v)+.046)*cos(t),(7.024*cos(v)+.046)*sin(t),
                 14.56+6.94*sin(v)) for v in [j*.071 for j in range(20)]],.139,'rib',8)
    q.lathe((0,0,0),[(6.77,7.76),(7.12,7.92),(7.09,8.09),(6.77,8.16)],'stone',72)
    q.lathe((0,0,0),[(6.76,12.35),(6.97,12.49),(6.97,12.61),(7.16,12.82),
                     (7.16,12.97),(7.45,13.04),(7.45,13.27),(7.03,13.36)],'limewash',80)
    shell(q)
    # The edge trim stops at each medallion.
    for i in range(WINDOW_COUNT):
        a=rad(DRUM_DIRECTION)+2*pi*i/WINDOW_COUNT
        b=a+2*pi/WINDOW_COUNT
        q.pipe([(7.087*cos(t),7.087*sin(t),14.752) for t in
                [a+.193+(b-a-.386)*k/9 for k in range(10)]],.045,'rib',6)
    q.lathe((0,0,0),[(7.33,13.194),(7.51,13.215),(7.48,13.352),(6.925,13.387)],'rib',80)
    q.lathe((0,0,0),[(6.814,8.245),(6.865,8.259),(6.86,8.305),
                      (6.771,8.338),(6.798,8.391),(6.852,8.396),(6.844,8.45)],'stone',80)
    q.lathe((0,0,0),[(6.899,12.59),(7.09,12.635),(7.078,12.718)],'ochre',80)
    storm_wire(q,rad(DRUM_DIRECTION)+pi/WINDOW_COUNT)
    lantern(q)
    q.lathe((0,0,0),[(1.759,23.919),(1.855,24.036),(1.855,24.14)],'stone',32)
    q.lathe((0,0,0),[(1.731,21.18),(1.808,21.32),(1.799,21.415)],'rib',32)
    q.v = [(x*B.DOME_D/14,y*B.DOME_D/14,z) for x,y,z in q.v]
    q.finish()
    church_base(p)


# Upper town, tile roofs, fenestration and service connections
def terrace(q,w,d,m,h=.54,t=.2):
    q.box((0,0,-7),(w,d,14),m)
    for sign in [-1,1]:
        q.box((0,sign*(d/2-.1),h/2),(w,.2,h),m)
        q.box((sign*(w/2-t/2),0,h/2),(t,d-.4,h),m)
        q.box((0,sign*(d/2-.1),h+.035),(w+.09,.29,.07),'coping')
        q.box((sign*(w/2-t/2),0,h+.035),(t+.07,d-.49,.07),'coping')
    q.box((0,0,-.17),(w+.11,d+.11,.13),'mortar')

def shutter(q,x,y,z,s,angle,w,h,m,tilt,rng,near):
    """A pair of stiles, three rails and shaded banks of louvres. Hinge at x."""
    R = Euler((0,rad(tilt),rad(s*angle))).to_matrix()
    def board(u,v,d,L,D,H,col,slant=0.):
        pt = V((x,y,z)) + R @ V((-s*u,v,d))
        q.box(pt,(L,D,H),col,(slant,tilt,s*angle))
    stile = min(.061, .10*w)
    deep = .053
    board(w/2,0,0,w-.027,.035,h-.025,'soot' if near else m)
    for u in (stile/2,w-stile/2):
        board(u,0,0,stile,deep,h,m)
    for d in ((h-.083)/2, -(h-.083)/2, -.021):
        board(w/2,0,d,w-2*stile,.049,.083,m)
    if near:
        side = -1 if angle < 90 else 1
        for bottom,top in ((-h*.5+.087,-.063),(.022,h*.5-.087)):
            count = round((top-bottom)/.06)
            for j in range(count):
                board(w/2,side*.023,bottom+(top-bottom)*(j+.45)/count,
                      w-2*stile,.022,.047,m,side*rng.uniform(-39,-24))
        for ht in (h/2-.215,-h/2+.215):
            board(.033,side*.032,ht,.10,.015,.048,'iron')
    else:
        for d in (.29*h,.19*h,.09*h,-.14*h,-.24*h,-.34*h):
            board(w/2,(-1 if angle < 90 else 1)*.026,d,w-2*stile,.017,.037,'slat')

def opening(q,x,y,z,idx,mode=None,w=None,h=None):
    rng = Random(SEED+idx*533)
    near = (idx>=33 or idx<6 or idx in (22,23,24,25,26,27))
    w = w or rng.uniform(.93,1.31)
    h = h or rng.uniform(1.32,1.81)
    sill = rng.choice(('coping','stone','buff'))
    m = rng.choice(('shutter','slat','fadedgreen','iron','shutter','shutter'))
    if idx>=33: m='shutter'
    if mode=='hut': m='fadedgreen'
    # Projecting surround with the glazing set 13 cm behind the hinge plane.
    q.box((x,y-.015,z),(w,.04,h),'night')
    for s in (-1,1):
        if rng.random()<.69:
            back=rng.choice(('glass','soot','mortar'))
            if idx!=33:
                q.box((x+s*w*.242,y-.04,z),(.449*w,.024,h-.109),back)
        q.box((x+s*(w+.092)*.5,y-.079,z),(.113,.18,h+.17),sill)
        q.box((x+s*(w-.029)*.5,y-.075,z),(.047,.06,h),'flashing')
    q.box((x,y-.091,z),(.045,.068,h),'flashing')
    q.box((x,y-.094,z+.18*h),(w,.058,.048),'iron')
    q.box((x,y-.15,z-h/2-.051),(w+.32,.36,.102),sill)
    q.box((x,y-.093,z+h/2+.046),(w+.24,.224,.107),sill)
    if mode=='hut':
        angles = (1.,3.)
    elif idx==33:
        muslin(q,x,y,z,w,h)
        angles = (173,133)
    elif idx==35:
        angles = (3,0)
    else:
        angles = rng.choice(((.5,2),(173,175),(82,174),(114,35),(32,163),(0,0)))
    for s,deg in zip((-1,1),angles):
        tilt = (3.3 if idx%2 else -4.6) if idx in CROOKED and s==1 else rng.uniform(-.7,.7)
        shutter(q,x+s*w*.50,y-.222,z,s,deg,.491*w,h-.012,m,tilt,rng,near)

def wall_repair(q,x,y,z,w,h,m,rng):
    # Uneven trowel edges of a rectangular repair on an old wall.
    pts=[]
    for i in range(4):
        for j in range(6):
            t = j/6
            u = (t,1,1-t,0)[i]
            v = (0,t,1,1-t)[i]
            pts.append((x+w*(u-.5+rng.uniform(-.042,.042)), y-.006,
                        z+h*(v-.5+rng.uniform(-.079,.079))))
    q.panel(pts,m)

def roof_patch(q,x,y,w,h,seed):
    rng=Random(seed)
    pts = [(x+u*w+rng.uniform(-.058,.058),y+v*h+rng.uniform(-.058,.058),.007) for u,v in
           [(0,0),(.27,.01),(.45,-.25),(.82,-.21),(1.,0),(.96,.62),(1.,.96),(.33,.8),(-.01,.95),(.11,.3)]]
    q.panel(pts,'mortar')

def downpipe(q,x,y,z,h,dent=False,r=.044):
    """Zinc drain with a dogleg around the cornice and a buckled middle section."""
    path=[(x,y+.013,z),(x,y-.254,z-.04),(x,y-.308,z-.136),(x,y-.296,z-.33),
          (x,y-.12,z-.54),(x,y-.12,z-h)]
    q.pipe(path,r,'flashing',10)
    for t in (.16,.35,.66,.92):
        z1=z-h*t
        q.box((x,y-.061,z1),(.056,.16,.054),'iron')
        q.lathe((x,y-.12,z1),[(r+.012,-.042),(r+.012,.032)],'iron' if t>.2 else 'rust',10)
    if dent:
        # Hose clamp partly pulled off the wall at a compressed seam.
        rows=[]
        for f,defl in [(-.35,0),(-.154,.21),(-.118,.4),(-.088,-.08),(-.025,.5),(.18,0)]:
            rows.append([(x+cos(a)*r*(1.66-defl)+defl*.074,
                          y-.119+sin(a)*r*(1.37-.89*defl),z-1.23+f+.015*sin(a))
                          for a in (2*pi*j/12 for j in range(12))])
        q.grid(rows,'rust',True,True,True)

def muslin(q,x,y,z,w,h):
    """The only open shutters near enough for glass to show. Leave a gap
    where one leaf of the two muslin panels is pinned up. The drawn side
    is gathered in the rebate. X is across the casement."""
    rng=Random(SEED+403)
    for k in (-1,1):
        c=x+w*.246*k
        q.box((c,y-.069,z),(w*.467,.005,h-.033),'oldglass')
        for side in (-1,1):
            q.box((c+side*w*.222,y-.076,z),(.027,.039,h-.035),'fadedgreen')
        q.box((c,y-.083,z-h*.177),(w*.453,.043,.029),'fadedgreen')
        rows=[]
        n=24
        for j in range(7):
            t=j/6
            row=[]
            for a in range(n+1):
                u=a/n
                v=t*(1-t)
                stretch=1.-.84*v*t*(1 if k==1 else 3.51)
                stain=.0013*rng.uniform(-1,1)
                pleat=.0063*sin(36*u+.44*t+stain*431)+.002*sin(18*u+3*t)
                row.append((x+w*k*(.48-.43*u*stretch),y-.051+pleat,z+h*(.469-t*.956)+stain*3))
            rows.append(row if k==1 else row[::-1])
        q.grid(rows,'muslin',smooth=True)
    for dz in (.446*h,-.444*h):
        q.box((x,y-.079,z+dz),(.939*w,.032,.036),'fadedgreen')

def rosette(q,x,y,z,r):
    """Old painted air brick, cut in the stucco above the lane."""
    p=V((x,y,z))
    axis=V((0,-1,0))
    q.rod(p+axis*.002,p+axis*.028,r,'buff',20)
    q.rod(p+axis*.022,p+axis*.041,r*.834,'iron',18)
    for j in range(-4,5):
        dz=j*r*.17
        span=math.sqrt((.818*r)**2-dz*dz)
        q.box((x,y-.046,z+dz),(2*span,.024,.009),'sand',(-24,0,0))

def wall_service(q,w,d):
    """Porcelain service clamp, insulated lead clipped under the coping,
    and the wall box it enters. The long span belongs to cables()."""
    y=-d/2
    x=.35*w
    p=V((x,y-.119,-.374))
    q.rod(p+V((0,.074,0)),p+V((0,-.058,0)),.031,'buff',10)
    q.rod(p+V((0,-.036,0)),p+V((0,-.051,0)),.047,'coping',10)
    u=x+.239
    q.box((u,y-.05,-.51),(.138,.103,.225),'calce')
    q.box((u,y-.11,-.51),(.153,.024,.188),'sand')
    q.box((u,y-.124,-.51),(.09,.009,.122),'mortar')
    for s in (1,-1):
        q.rod((u,y-.116,-.51+s*.075),(u,y-.128,-.51+s*.075),.011,'iron',6)
    q.pipe([p,(x+.116,y-.16,-.441),(x+.117,y-.16,-.596),
            (x+.184,y-.10,-.659),(u,y-.069,-.66),(u,y-.069,-.595)],.013,'wire',6)
    # A fine galvanised cable continues along the fascia. Three wall clips and
    # the small vertical drop by the old ventilation register.
    path=[(u,y-.059,-.405),(u,y-.057,-.329),(u-.052,y-.051,-.292)]
    pts=[u-.052,x-.226,x-1.38,x-2.347]
    for k,(a,b) in enumerate(zip(pts,pts[1:])):
        for j in range(1,9):
            t=j/8
            path.append((a+(b-a)*t,y-.043-.012*t*(1-t),-.292-(.062+.063*k)*t*(1-t)))
        q.box((b,y-.022,-.295),(.031,.078,.044),'rust')
    b=pts[-1]
    path.extend([(b-.041,y-.043,-.32),(b-.048,y-.042,-.39),(b-.042,y-.03,-.563),(b-.042,y+.018,-.59)])
    q.pipe(path,.009,'iron',5)
    q.rod((b-.042,y-.002,-.585),(b-.042,y-.029,-.585),.029,'calce',10)
    rosette(q,b-.275,y,-.829,.107)
    for u,z,wide in ((x+.222,-.616,.078),(x,-.593,.045),(b-.042,-.594,.031)):
        drips(q,u,y,z,wide,.788,'salmon',Random(SEED+int(u*12)),weight=.88)
    for u in (-w*.5+.38,w*.5-.34):
        q.rod((u,y+.008,.235),(u,y-.067,.235),.114,'mortar',13)
        q.rod((u,y-.059,.235),(u,y-.094,.235),.094,'calce',13)
        drips(q,u-.136,y,-.278,.098,.59,'salmon',Random(SEED+115),weight=.78)
    # A scored return and the rebuilt lower band along the eave.
    q.box((0,y-.046,-.087),(w-.029,.017,.034),'mortar')
    for u in (-2.41,-.907,1.03,2.168):
        q.box((u,y-.16,-1.46),(.078,.346,.057),'iron')

def house_pipes(q,w,d,z):
    x, y = -w*.5+.38, -d*.5
    downpipe(q,x,y,z,5.9,True,.064)
    downpipe(q,x+w-.72,y,z-.06,5.7,False,.05)
    # Wide cemented collar at the old wall outlet. Anchor band over the
    # bend and two short threaded tails where it is secured to the wall.
    q.box((x,y-.019,z-.084),(.303,.052,.23),'calce',(0,-2,0))
    q.rod((x,y+.014,z-.01),(x,y-.094,z-.01),.111,'iron',16)
    q.rod((x,y-.088,z-.01),(x,y-.106,z-.01),.115,'rust',16)
    q.lathe((x,y-.302,z-.183),[(.065,-.039),(.083,-.032),(.084,-.004),(.068,.002)],'iron',12)
    for side in (-1,1):
        u=x+.099*side
        q.box((u,y-.282,z-.2),(.057,.051,.031),'rust')
        q.rod((u,y-.293,z-.2),(u,y+.014,z-.158),.015,'iron',6)
        q.rod((u,y-.318,z-.2),(u,y-.332,z-.2),.022,'rust',6)
    for j in range(2):
        u=x+.18+j*.081
        q.pipe([(u,y-.062,z-5.3),(u,y-.06,z-1.27+.081*j),
                (u+.10,y-.06,z-1.17+.081*j),(x+.91,y-.06,z-1.17+.081*j)],.027,'iron')
    q.box((x+.98,y-.082,z-1.1),(.21,.19,.34),'flashing')

def spans():
    def point(key,fx,fy,h):
        (x,y,z),(w,d)=B.NEIGHBOURS[key]
        return V((x+fx*w,y+fy*d,z+h))
    # On the shorter second span the wire has to climb above the coping
    # of a considerably higher house before reaching its weatherhead.
    return [(point('laundry',.38,-.46,1.14),point('shutters',-.512,-.35,-.38),.05),
            (point('laundry',.38,-.46,1.05),point('dark',.38,.46,.681),.084),
            (point('turquoise',.12,.45,1.17),V((-20.84,4.18,2.8)),.039)]

def cables():
    """Three separate lane crossings. Each service terminates in a loose bend."""
    q=Part('service_wires')
    for ix,(A,C,sag) in enumerate(spans()):
        for p in ([C] if ix==1 else [A,C]):
            wall=ix==0 and p==C
            dz=(1.25 if wall else 1.14 if ix==0 else .681 if ix==1
                else .709 if p==C else 1.17)
            q.rod(p-V((0,0,dz+.034)),p+V((0,0,.08)),.026,'rust')
            q.box(p,(.12,.113,.082),'iron')
            if wall:
                for dist in (.21,1.12):
                    q.box(p+V((.063,0,-dist)),(.133,.085,.053),'iron')
                    q.lathe(p,[(.036,-dist-.022),(.036,-dist+.022)],'rust',9)
            else:
                if ix==2 and p==C:
                    # A small flashed boot where the rod rises through the
                    # slope of the pantiled roof, bedded across two rolls.
                    a=BLOCKS[19][5]
                    q.box(p-V((0,0,dz+.021)),(.39,.491,.074),
                          'flashing',(0,-21.405,a))
                    q.lathe(p,[(.123,-dz-.09),(.112,-dz+.039),(.051,-dz+.134)],'iron',10)
                else:
                    q.lathe(p,[(.118,-dz-.014),(.109,-dz+.036),(.043,-dz+.11)],'mortar',10)
                q.rod(p+V((.038,.018,-.019)),p+V((.038,.018,-dz-.014)),.013,'wire',6)
                for dist in (.177,.71*dz):
                    q.lathe(p,[(.048,-dist-.021),(.048,-dist-.006)],'flashing',10)
        if ix==1:
            q.box(A,(.118,.112,.073),'iron')
        D=C-A
        pts=[A+D*f-V((0,0,sag*D.length*4*f*(1-f))) for f in [j/22 for j in range(23)]]
        q.pipe(pts,.014,'wire',6)
        for j in range(CABLE_COUNTS[ix]):
            origin=(C,A)[j]
            p=origin+V((0,0,-.035))
            t=D.normalized()*(1 if j else -1)
            lateral=V((-t.y,t.x,0))
            loop=[p+t*(.096*sin(a)+.012*a)+lateral*.061*(1-cos(a))
                  +V((0,0,(.191+.049*j)*(cos(a)-1))) for a in [k*pi/9 for k in range(19)]]
            q.pipe(loop,.012,'wire',6)
            tip=origin.lerp(pts[1] if j else pts[-2],.86)
            q.rod(origin.lerp(tip,.63),tip,.023,'tankcap',7)
    q.finish()

def pantiles(q, length, depth, rise, sign, roof_id):
    """Coppi: each patch is a contiguous run of caps, each exposed end a lip.
    On the most distant roofs the upper courses merge into a continuous roll."""
    rng = Random(SEED+390*roof_id+sign)
    L = math.hypot(length,rise)
    y0,y1 = -depth/2-.154, depth/2+.154
    slope = math.degrees(math.atan2(rise,length))
    s = sign
    dark = 'pantile' if roof_id%3 else 'pitch'
    q.box((s*length*.5,0,rise*.5-.028),(L+.32,depth+.29+.003*s,.159),dark,(0,s*slope,0))
    # unit coordinates measured down from the ridge
    def point(d,y,z):
        return (s*(length*d+rise*z)/L, y, rise+(length*z-rise*d)/L)
    count = round((y1-y0)/.264)
    pitch = (y1-y0)/count
    edge = L+.19
    n = round(edge/.365)
    lap = edge/n
    fine = roof_id in (0,4,8,11,16,19)
    col = {4:'old',8:'calce',11:'old',16:'terracotta',19:'pot',21:'old',
           25:'terracotta',0:'terracotta'}[roof_id]
    # Repaired strips interrupt older oxidised clay.
    patch = roof_id in PATCH_RUNS and s==-1
    start = int(count*rng.uniform(.22,.42))
    finish = start+rng.randint(5,10)
    # The ends of a relaid strip undulate where an old roof has dipped.
    # Widen occasional rolls where one cap rests on the next channel.
    line=relief1(SEED+247*roof_id+sign)
    def settle(u,v):
        k=.024 if roof_id in (0,4,8,11,16) else .017
        return k*line(v*.358+u*.25)+.01*line(u*.88+14.3)+.007*line(v*.78+17)
    # Short courses of channel tiles under the half rounds. A raised nib on
    # each course catches a line of light without a noisy checkered pattern.
    if fine and s<0:
        for k in range(n):
            u1 = edge-k*lap
            u0 = u1-lap-.033
            pts=[point(u0,y0,.049),point(u1,y0,.075),point(u1,y1,.075),point(u0,y1,.049)]
            q.panel(pts if s==1 else reversed(pts),dark)
            q.panel([point(u1,y0,.05),point(u1,y1,.05),point(u1,y1,.075),point(u1,y0,.075)],'pitch')
    for j in range(count):
        y = y0+pitch*(j+.5)+rng.uniform(-.014,.014)+.024*line(.42*j)
        bow = rng.uniform(-.015,.015)
        bed = rng.uniform(-.007,.006)
        m = 'new' if patch and start<=j<finish else col
        if roof_id==19:
            # Original, deeply weathered tiles either side of a local renewal.
            if not start<=j<finish:
                m='pot' if line(.35*j)>.15 else 'old'
            if j in (2,3,finish,finish+1): m='calce'
        elif roof_id==16:
            m='calce' if j<6 else 'pantile' if j<17 else 'terracotta'
            if 20<=j<24: m='pot'
        elif roof_id==0:
            m='pitch' if j<5 or 12<=j<18 else 'calce' if j in (5,18,19,20) else 'pot'
        elif roof_id==4 and not start<=j<finish:
            m='pitch' if line(.3*j+173)<-.2 else 'old'
        elif roof_id==8:
            m='pitch' if 3<=j<=8 or 17<=j<20 else 'old' if j<12 else 'calce'
        elif roof_id==11 and not start<=j<finish:
            m='pot' if 0<=j<6 else 'pitch' if j<14 else 'old'
        if rng.random()<.062: m='old'
        visible=fine and s<0
        # Clock the cap tiles independently of the channels below so the
        # weathered lower edges drift a few centimetres out of register.
        if visible:
            # At 55 and 90 metres a four-sided arc has the same external
            # radius. Keep the full section for the shorter sightlines.
            div=4 if roof_id in (8,11) else 6
            shape=[(-cos(pi*u/div),.975*sin(pi*u/div)) for u in range(div+1)]
        else:
            shape=[(-1,0),(-.59,.76),(.52,.82),(1,0)]
        if s>0:shape.reverse()
        # The rear courses are hidden except at the rake and at the eaves.
        lim=n if visible or (fine and j==0) else (2 if fine else 1)
        start_line=rng.uniform(-.041,.041)+.053*line(.261*j-9.6)
        for k in range(lim):
            creep=bow*4*k/n*(1-k/n)
            dislodged=.037 if k>2 and rng.random()<.013 else 0.
            lap_error=rng.uniform(-.011,.011)+start_line+creep+dislodged
            if abs(lap_error)<.0018:
                lap_error=.0019
            d1=edge-k*lap+lap_error
            if roof_id in (0,4,8,11,16) and k>0:
                # Mixed lengths among the old, hand-shaped pantiles.
                d1+=.124*line(1.72*j+.1*k)*sin(pi*k/n)
            d0=d1-lap-.081 if k<lim-1 else 0.
            patch_end=start<=j<finish and patch and k>n-3 and rng.random()<.29
            tone=col if patch_end else m
            if rng.random()<.077:
                tone=rng.choice(('old','calce','terracotta','pot'))
            if roof_id==16 and j in range(6,14) and k>n*.45+2.38*line(2.3*j):
                # New caps side by side with salvaged ochre ones at the
                # ragged end of the patch above the dinner table.
                tone='new' if line(k*.78+j*1.62)>.16 else ('old' if j in (7,10,12) else 'pot')
            if roof_id==0 and 5<=j<=10 and k>n*.57+line(1.2*j):
                tone='new' if j!=7 or k>n-3 else 'calce'
            if roof_id==4 and 15<=j<=18 and k>n*.47:
                tone='pantile' if j!=16 else 'pitch'
            if roof_id==8 and 9<=j<15 and k>=n*.54+line(1.61*j):
                tone='pot' if j in (10,14) and k<n-3 else 'new'
            off=rng.uniform(-.004,.004)
            heavy=roof_id==19
            outer=rng.uniform(.092,.101) if heavy else rng.uniform(.083,.091)
            top_r=rng.uniform(.071,.078)
            height=(.074 if heavy else .064)+bed+off*.35+dislodged*.19
            cy=y+creep
            cant=rng.uniform(-.007,.007)
            if roof_id in (0,4,8,11,16):
                # Shims left beneath the rows that were lifted and relaid.
                shim=line(.8*j+133.)
                outer+=.009*shim
                top_r+=.007*shim
                height+=.006*shim
                cy+=.019*line(j*1.7+k*.36)
                cant+=.008*line(117.1+j+k*.67)
            # The attribute follows the shadow from the previous lap and
            # catches the small change in angle at the head of each tile.
            q.tiles.append((len(q.v),len(shape)))
            dip0=settle(d0,j)
            dip1=settle(d1,j)
            top=[point(d0,cy+u*top_r,.061+top_r*v+bed+dip0) for u,v in shape]
            end=[point(d1,cy+u*outer+off,height+outer*v+u*cant+dip1) for u,v in shape]
            q.grid([top,end],tone,smooth=True)
            if visible:
                rim=.018 if heavy else .013
                inner=[point(d1-.004,cy+u*(outer-rim)+off,height+(outer-rim)*v+u*cant+dip1)
                       for u,v in reversed(shape)]
                q.panel(end+inner,'old' if rng.random()<.11 else 'pitch' if heavy else tone)
                if k==0:
                    q.panel([point(d1-.045,cy+u*(outer-.015)+off,
                                   height+(outer-.015)*v+u*cant-.003+dip1) for u,v in shape],'soot')
            else:
                q.panel(end,'soot' if k==0 else col)
        if j==0:   # last tile over the gable
            q.box(point(L/2,y0,.04),(L+.34,.109-.003*s,.14),dark,(0,s*slope,0))
            # Gable edge protected with separate slips over a rake board.
            if fine:
                for k in range(n):
                    q.box(point((k+.5)*lap,y0,.099),(lap-.005,.133-.002*s,.091),
                          col if k%9 else 'old',(0,s*slope+rng.uniform(-1.,1.),0))
            q.box(point(L/2,y0,-.054),(L+.24,.093-.003*s,.082),'mortar',(0,s*slope,0))
    # Hollow gutter, two different rolled edges, rust at the end flanges.
    path = ((.07,.041),(.057,-.034),(.024,-.066),(-.027,-.069),(-.055,-.036),(-.07,.029))
    q.grid([[point(edge+du,y,dz-.034) for du,dz in path] for y in (y0,y1)],'flashing',smooth=True)
    q.rod(point(edge+.07,y0,.009),point(edge+.07,y1,.009),.014,'flashing',6)
    for j in range(round(depth)):
        q.box(point(edge-.03,y0+j+.18,-.107),(.19,.036,.034),'iron')
    for y in (y0,y1):
        q.panel([point(edge+du,y,dz-.034) for du,dz in path],'rust')
    if fine:
        x,y,z=point(edge,y0+.41,-.076)
        q.pipe([(x,y,z),(x,y,z-.108),(x-.09*s,y,z-.205),
                (s*(length+.095),y,z-.316),(s*(length+.095),y,z-4)],.056,'flashing',9)
        for off in (.62,1.29,2.9):
            q.box((s*(length+.06),y,z-off),(.18,.14,.041),'iron')
    if s<0 and roof_id==4:
        # A fired-clay vent through a soft lead apron. The long lower
        # edge is dressed over the caps on either side of the penetration.
        u=1.68
        v=y0+16.5*pitch
        apron=[]
        for du in (-.35,-.225,.18,.42):
            row=[]
            for j in range(-9,10):
                dv=pitch*j/6
                crown=max(0,cos(2*pi*j/6))
                drape=.057*crown**.5
                if du==-.35: z=.073
                elif du==.42: z=.106+drape
                else: z=.181+.01*line(11*j+du)
                row.append(point(u+du,dv+v,z))
            apron.append(row)
        q.grid(apron,'flashing',smooth=True)
        x,y,z=point(u,v,.184)
        q.lathe((x,y,z),[(.196,-.142),(.188,.056),(.15,.078),(.142,.10)],'flashing',14)
        q.lathe((x,y,z),[(.126,.08),(.123,.305),(.151,.313),(.153,.362)],'old',16)
        q.lathe((x,y,z),[(.102,.352),(.093,.434)],'soot',14)
        q.lathe((x,y,z),[(.195,.428),(.191,.461),(.036,.519)],'pot',16)

def tile_roof(q,w,d,i,m):
    """A few pitched roofs among the terraces. Several turn across the street."""
    first = len(q.v)
    across = i in (0,16,8,11)
    if across:
        w,d = d,w
    rise = w*({4:.163,8:.159,11:.185,16:.156,19:.196,21:.171,25:.188,0:.155}[i])
    q.add([(-w/2,-d/2,0),(w/2,-d/2,0),(0,-d/2,rise),
           (-w/2,d/2,0),(w/2,d/2,0),(0,d/2,rise)],
          [(0,1,2),(3,5,4)],m)
    for s in (-1,1):
        pantiles(q,w/2,d,rise,s,i)
    cap_count = round((d+.39)/.366)
    pitch = (d+.39)/cap_count
    rng = Random(SEED+i)
    q.rod((0,-d/2-.17,rise+.099),(0,d/2+.17,rise+.099),.119,'mortar',12)
    for j in range(cap_count):
        y = -d/2-.19+j*pitch
        z = rise+.085+rng.uniform(-.008,.009)+.023*math.sin(6*j/cap_count)
        cap_color='new' if i in PATCH_RUNS and 6<=j<=12 else ('old' if rng.random()<.66 else 'pot')
        q.grid([[(cos(a)*r,v,z+sin(a)*r) for a in (k*pi/7 for k in range(7,-1,-1))]
                for v,r in ((y,.159),(y+pitch+.04,.116))],
               cap_color,smooth=True)
        arcs=[k*pi/7 for k in range(8)]
        q.panel([(cos(a)*r,y,z+sin(a)*r) for r,section in
                 ((.159,arcs),(.129,arcs[::-1])) for a in section],cap_color)
    if across:
        q.v[first:] = [(-y,x,z) for x,y,z in q.v[first:]]

def lattice(q,x,y,z,w,h,material='flashing',density=.115):
    q.box((x,y,z),(w,.044,h),'night')
    for s in (-1,1):
        q.box((x+s*w*.5,y-.01,z),(.065,.072,h+.045),material)
    n = math.ceil(h/density)
    for j in range(n):
        q.box((x,y-.044,z+h*((j+.44)/n-.5)),(w-.014,.061,h*.68/n),material,(-22,0,0))

def service_head(q,i,w,d):
    """Stair headhouses. Older roofs have a short flight up to the sill."""
    n=STAIR_HEADS.index(i)
    x=(-.29,-.245,.19,-.163,.14)[n]*w
    y=(.14,.1,-.13,.21,.069)[n]*d
    H=(2.36,2.21,2.63,2.32,2.84)[n]
    W=(2.4,2.63,3.01,2.47,3.2)[n]
    D=(3.5,3.27,4.15,2.84,3.81)[n]
    m=('cream','buff','chalk','sand','sage')[n]
    door=('fadedgreen','iron','shutter','buff','mortar')[n]
    q.box((x,y,H*.5-.008),(W,D,H+.016),m)
    q.box((x,y,H-.042),(W+.211,D+.242,.154),'coping')
    q.box((x-.016,y+.016,H+.046),(W+.144,D+.18,.049),'mortar')
    # Small, slightly raised landing and a side light beside the door.
    a,b=x-W*.17,y-D*.5
    dh=min(H-.24,2.1)
    q.box((a,b-.134,.069),(1.25,.54,.146),'coping')
    q.box((a,b-.023,.133+dh/2),(.963,.062,dh+.024),'night')
    q.box((a,b-.071,.145+dh/2),(.84,.069,dh-.118),door)
    q.box((a-.336,b-.14,.98),(.16,.097,.043),'brass')
    q.box((a,b-.11,dh+.154),(1.27,.3,.074),'stone')
    if n in (1,3):
        lattice(q,a,b-.134,dh-.243,.68,.39,door)
    else:
        q.box((a,b-.114,dh-.38),(.57,.033,.59),'glass')
        q.box((a,b-.138,dh-.38),(.037,.038,.616),door)
    lattice(q,x+W*.293,b-.031,H*.707,.43,.34,'flashing')
    downpipe(q,x+W*.41,b,H-.071,H-.044,r=.038)

def balustrade(q,x,y,z,w,h,m='iron'):
    n=max(2,round(w/.145))
    q.box((x,y,z+h-.011),(w+.046,.059,.054),m)
    q.box((x,y,z+.021),(w,.042,.042),m)
    for k in range(n+1):
        r=.031 if k%9==0 or k==n else .017
        q.box((x+w*(k/n-.5),y,z+h/2),(r,r,h-.038),m)

def apartment(q,i,w,d):
    """One later room, built back from the parapet. Recessed glazed loggia
    with roll-down canvas blinds at a mix of heights behind the iron rail."""
    j=ADDITIONS.index(i)
    x=(.04,-.097,-.06,-.085)[j]*w
    y=(.17,.12,.064,.16)[j]*d
    W=(.67,.63,.74,.73)[j]*w
    D=d*.54
    H=(2.57,3.12,2.83,2.97)[j]
    col=('buff','chalk','butter','cream')[j]
    q.box((x,y+.36,H*.49),(W,D-.72,H*.98),col)
    q.box((x,y,H-.02),(W+.27,D+.43,.203),'coping')
    q.box((x-.03,y+.02,H+.1),(W+.201,D+.26,.043),'flashing')
    inset=y-D*.5+.712
    for side in (-1,1):
        q.box((x+side*(W*.5-.157),inset-.33,H*.49),(.304,.714,H*.97),col)
    n=round((W-.64)/1.57)
    step=(W-.64)/n
    rng=Random(SEED+32*i)
    for k in range(n):
        c=x+step*(k+.5-.5*n)
        z=.495*H
        q.box((c,inset-.028,z),(step,.082,H*.76),'glass' if k%3 else 'night')
        q.box((c-.5*step,inset-.069,z),(.077,.157,H*.84),'stone')
        q.box((c,inset-.089,z-.113),(.037,.046,H*.674),'flashing')
        q.box((c,inset-.081,z+.156*H),(step-.034,.043,.064),'flashing')
        # Small roller at the lintel and the weighted hem. One blind has gone.
        b=inset-.251
        top=H-.236
        q.rod((c-step*.463,b,top),(c+step*.463,b,top),.057,'buff',8)
        if (k+2*j)%5==3:continue
        material=('linen','linen','worn','oat','linen')[(k+j)%5]
        dz=rng.choice((.152,.21,.348,.571,.68))*H
        end=top-dz
        def curtain(s,t):
            billow=.077*(dz/H)*sin(pi*t)*(1-4*s*s)
            edge=.01*t*sin(7*s+1.4*k)
            pleat=.009*sin(17*s+3*t+k)*sin(pi*t)
            return (c+s*step*.918,b-.052-billow-pleat,top-t*dz+edge)
        q.grid([[curtain(.5-u/8,v/5) for u in range(9)] for v in range(6)],material,smooth=True)
        q.box((c,b-.069,end),(.926*step,.049,.045),'fadedgreen' if j==2 else 'calce')
        for s in (-1,1):
            u=c+step*.454*s
            q.rod((u,b-.067,end-.006),(u,b-.07,.229),.009,'iron',5)
    q.box((x,inset-.57,.121),(W-.4,1.18,.24),'stone')
    balustrade(q,x,inset-1.034,.22,W-.29,.947,'flashing')
    q.box((x-.18*W,y+.036,H+.32),(.68,1.13,.407),'coping')
    if i==24:
        # Two old window boxes and a flower pot left to stand on the floor.
        for k in (-1,0):
            u=x+.33*W+k*.883
            q.box((u,inset-1.122,.92),(.71,.22,.189),'pot' if k else 'calce')
            q.box((u,inset-1.124,1.018),(.74,.236,.032),'old')
            for side in (-1,1):
                q.box((u+.243*side,inset-1.122,.952),(.029,.248,.214),'iron')
            for z0 in range(9):
                s0=rng.uniform(-.279,.279)
                coast_stone(q,V((u+s0,inset-1.161,1.037)),0,.113,rng.uniform(.087,.217),
                            rng.choice(('leaf','sageleaf','holm')),rng,True)
        planter(q,(x-.306*W,inset-.681,.241),.525,.29,'terracotta')

def awning(q,i,x,y):
    """Faded canvas held at the corners by steel outriggers. The valance
    gathers along the lower rod, the panels bellied gently in between."""
    k=AWNINGS.index(i)
    z=(-.68,-.47,-.363,-.51,-.353,-.474)[k]
    w=(2.27,3.94,2.91,2.55,2.4,2.87)[k]
    depth=(1.103,1.46,.766,1.19,.97,1.43)[k]
    fall=(.4,.65,.26,.43,.28,.52)[k]
    m=('cloth','cloth','fadedgreen','cloth','old','flax')[k]
    other=('sage','cloth','fadedgreen','terracotta','old','duck')[k]
    poles='iron' if k in (0,2) else 'flashing'
    q.rod((x-w*.5-.066,y-.093,z),(x+w*.5+.066,y-.093,z),.072,poles)
    q.rod((x-w*.5-.02,y-depth,z-fall),(x+w*.5+.02,y-depth,z-fall),.033,poles)
    for sign in (-1,1):
        a=x+sign*(w*.5-.071)
        q.rod((a,y,z-.75),(a,y-depth,z-fall),.022,poles)
        q.rod((a,y,z),(a,y-depth,z-fall),.021,poles)
        q.box((a,y-.038,z-.75),(.098,.15,.22),'rust')
    n=round(w/.17)*2
    def point(r,t):
        sag=.097*4*t*(1-t)*(1.-(r-.5)**2*4)
        fold=(.012*sin(37*r)+.006*sin(65*r))*(.05+t)
        return (x+w*(r-.5), y-.085-(depth-.085)*t, z-fall*t-sag+fold+.04)
    for j in range(n):
        a=j/n
        b=(j+1)/n
        col= m if int(j/2)%2 else other
        layer=[[point(u,k/4) for u in (b,a)] for k in range(5)]
        q.grid(layer,col,smooth=True)
        q.grid([layer[-1],[(px,py-.027,pz-.137-.013*j%0.014) for px,py,pz in layer[-1]]],col)

def aerial(q,i,w,d):
    """Four rooftop TV aerials. Split feeds, tapered directors and a bent mast."""
    j=AERIALS.index(i)
    x=(-.27,.175,-.314,-.12)[j]*w
    y=(.18,-.149,.13,.32)[j]*d
    z=(2.35,2.18,2.96,1.97)[j]
    dx=(-.081,.03,.026,-.055)[j]
    a=rad((-18,14,21,13)[j])
    u=V((cos(a),sin(a),0))
    v=V((-sin(a),cos(a),0))
    p=V((x+dx,y,z))
    q.box((x,y,.25),(.22,.24,.51),'mortar')
    q.rod((x,y,.1),p+V((0,0,.129)),.021,'iron')
    if i==22:
        # The boom sags fractionally towards the nose. The longest element
        # at the back has slipped further round its clamp than its neighbours.
        u.z=-.046
        q.box(p+u*.19-V((0,0,.042)),(.122,.092,.079),'buff')
    q.rod(p-u*.49,p+u*.87,.02,'flashing',6)
    for k in range(7):
        pt=p+u*(-.46+.216*k)
        tilt=(-.07,.17,.03,.121)[j]
        if i==22 and k==0: tilt=.23
        side=(v+V((0,0,tilt)))*(.609-.056*k)
        q.rod(pt-side,pt+side,.014,'iron',5)
    f=p-u*.26
    q.pipe([f,f+V((.0,.0,-.15)),p+V((-.1,0,-.441)),p+V((-.04,.014,-.712)),
            (x+.04,y,.16)],.011,'wire',5)
    q.box(p,(.145,.08,.109),'iron')

def flue(q,i,w,d):
    k=VENTS.index(i)
    x=(.307,.39,.37,.238,.338,.29,.33,.36)[k]*w
    y=(.13,-.27,.21,.34,.331,.10,.31,-.11)[k]*d
    H=(1.15,.97,.84,.96,2.05,.81,1.43,1.16)[k]
    # Masonry vents in old pairs, with different cap and iron replacements.
    if k%2==0:
        W=(.54,.64,.45,.56)[k//2]
        col=('buff','pot','cream','chalk')[k//2]
        q.box((x,y,H/2),(W,.475,H),col)
        q.box((x,y,H-.055),(W+.112,.575,.103),'coping')
        for s in (-1,1):
            q.box((x+s*(W*.5-.038),y,H+.114),(.084,.421,.245),col)
        q.box((x,y,H+.11),(W-.086,.28,.204),'soot')
        q.box((x,y,H+.287),(W+.163,.637,.123),'old' if k==4 else 'stone')
    else:
        q.box((x,y,.17),(.43,.53,.361),'mortar')
        m='flashing' if k in (1,7) else 'pot'
        q.lathe((x,y,0),[(.156,.32),(.162,.39),(.113,.46),(.113,H-.035),
                          (.14,H-.025),(.14,H)],m,14)
        q.lathe((x,y,0),[(.108,H),(.096,H+.118)],'soot',12)
        q.lathe((x,y,0),[(.19,H+.108),(.196,H+.14),(.041,H+.209)],'iron',14)
        if k==3:
            q.rod((x+.243,y,.025),(x+.243,y,H-.08),.059,'iron')
            q.rod((x+.243,y-.19,H-.074),(x+.243,y+.16,H-.074),.071,'iron')

def dish(q,x,y):
    """A small unmarked offset dish on an old mast. Facing SSE and tilted up.
    The feed and its support rod follow the axis of the reflector."""
    center=V((x,y,1.244))
    n=V((-.934,-.42,.596)).normalized()
    e=V((-n.y,n.x,0.)).normalized()
    v=n.cross(e)
    def ring(r,z):
        return [center+r*(e*cos(a)+1.1*v*sin(a))+n*z for a in
                [2*pi*j/24 for j in range(24)]]
    q.grid([ring(.036,-.016),ring(.17,.004),ring(.299,.054),
            ring(.314,.073),ring(.323,.063)],'buff',True,True)
    q.panel(ring(.036,-.016),'calce')
    q.pipe(ring(.317,.067)+ring(.317,.067)[:1],.012,'coping',5)
    v0=center-v*.292+n*.061
    feed=center+n*.409-v*.139
    q.rod(v0,feed,.014,'iron',6)
    q.rod(feed-.049*n,feed+.062*n,.029,'calce',8)
    q.rod(feed-.069*n,feed-.042*n,.048,'chalk',10)
    p=center-n*.07
    foot=V((p.x,p.y,0))
    q.box(foot+V((0,0,.133)),(.44,.41,.267),'mortar')
    q.rod(foot+V((0,0,.148)),p,.027,'iron',8)
    q.box(p,(.171,.139,.152),'flashing',(0,0,31))
    q.pipe([feed,v0-.019*v,v0-.1*v,foot+V((.041,0,.762)),
            foot+V((.035,.01,.159))],.009,'wire',5)

def condenser(q,x,y,z):
    """A domestic unit on a pair of rusty wall brackets under the overhang."""
    for s in (-1,1):
        u=x+s*.27
        q.box((u,y-.21,z-.297),(.061,.399,.047),'iron')
        q.box((u,y-.033,z-.188),(.064,.061,.335),'rust')
        q.rod((u,y-.29,z-.29),(u,y-.038,z-.37),.018,'iron',5)
    v=y-.254
    q.box((x,v,z),(.842,.329,.536),'coping')
    q.box((x,v-.009,z+.261),(.864,.357,.036),'buff')
    q.box((x+.289,v-.159,z),(.226,.038,.482),'buff')
    q.box((x+.175,v-.181,z),(.012,.014,.478),'flashing')
    q.box((x+.288,v-.184,z-.102),(.167,.021,.218),'coping')
    for k in range(6):
        q.box((x+.29,v-.182,z+.048+k*.027),(.134,.017,.01),'flashing')
    drips(q,x+.126,v-.165,z+.239,.067,.372,'coping',Random(SEED+146),weight=1.27)
    drips(q,x-.377,v-.165,z+.23,.031,.276,'coping',Random(SEED+148),weight=1.36)
    # Pressed grille, coarse square wire, vertical supports and blade hub.
    a=x-.109
    b=v-.171
    q.rod((a,b+.02,z),(a,b-.008,z),.216,'iron',24)
    # Rolled edge of the perforated cover. Dark interior, sun-faded rim.
    def rim(r,d):
        return [(a+r*cos(k*pi/16),b-d,z+r*sin(k*pi/16)) for k in range(32)]
    q.grid([rim(.231,-.009),rim(.229,.017),rim(.215,.027),rim(.212,.002)],
           'sand',True,True)
    q.rod((a,b-.006,z),(a,b-.021,z),.069,'calce',14)
    for j in range(-6,7):
        h=.031*j
        span=2*sqrt(.218**2-h*h)
        q.box((a,b-.026,z+h),(span,.009,.013),'sand')
        if j%4==0:
            q.box((a+h,b-.03,z),(.011,.018,span),'mortar')
    q.pipe([(x+.403,v,z-.085),(x+.501,v,z-.096),(x+.551,v+.058,z-.139),
            (x+.589,v+.197,z-.228),(x+.605,y-.046,z-.418),
            (x+.677,y-.047,z-.483),(x+.705,y+.031,z-.483)],.034,'sand',8)
    q.pipe([(x+.244,v+.073,z-.245),(x+.306,v+.12,z-.41),(x+.355,y-.071,z-.487),
            (x+.416,y-.058,z-1.33),(x+.372,y-.075,z-2.08)],.016,'buff',6)

def rail_piers(q,x,y,h,w):
    """Bright stucco piers, a handrail and fine iron sticks between them."""
    for s in (-1,1):
        u=x+w*.5*s
        q.box((u,y,h+.297),(.248,.203,.614),'chalk')
        q.box((u,y,h+.647),(.297,.251,.094),'coping')
    balustrade(q,x,y,h-.009,w-.19,.538,'iron')

def extras(q,i,w,d,h,m):
    """Small concentrations of apparatus on the party walls facing the roof.
    The centre of the tank house and both edges of the bay stay clear."""
    y=-d*.5
    if i==22:
        dish(q,-.366*w,y+.588)
        scupper(q,.282*w,y,.093,.061)
        downpipe(q,-w/2+.861,y,.124,4.06,r=.052)
        drips(q,-w/2+1.033,y,-.289,.201,1.206,m,Random(SEED+22))
        drips(q,.282*w,y,.04,.18,.261,m,Random(SEED+120))
        drips(q,.282*w,y,-.239,.32,1.95,m,Random(SEED+121))
    elif i==18:
        condenser(q,w*.409,y,-.609)
        u=.426*w
        drips(q,u,y,-.273,.308,1.55,m,Random(SEED+18),weight=1.24)
    elif i==26:
        rail_piers(q,-.039*w,y+.122,h+.063,3.43)
    elif i==10:
        rail_piers(q,.226*w,y+.122,h+.063,3.04)
        downpipe(q,.422*w,y,.061,4.18,r=.056)
    elif i==13:
        # A single run of iron between the corner masonry and a short,
        # broken continuation of the terrace wall, with a central upright.
        x=-.207*w
        u=y+.125
        rail_piers(q,x,u,h+.062,5.71)
        q.box((x+.267,u,h+.326),(.103,.074,.581),'iron')
        for side,span,rise in ((-1,.83,.58),(1,2.168,.33)):
            edge=x+side*(3.008+span/2)
            q.box((edge,u,h+.05+rise*.5),(span,.189,rise),'butter')
            q.box((edge,u,h+.076+rise),(span+.049,.237,.08),'stone')
        downpipe(q,-.41*w,y,.189,4.078,r=.049)
    elif i==9:
        downpipe(q,.43*w,y,.145,5.13,r=.051)


def town():
    rng = Random(SEED)
    for i,(x,y,z,w,d,a,m) in enumerate(BLOCKS):
        q = Part('steps_%02d'%i,(x,y,z),a)
        if i in FADED: m='fade'
        if i in PITCHES:
            q.box((0,0,-7),(w,d,14),m)
            tile_roof(q,w,d,i,m)
        else:
            h=rng.uniform(.26,.79)
            terrace(q,w,d,m,h)
            extras(q,i,w,d,h,m)
        if i in REPAIRS:
            wall_repair(q,-w*.32,-d/2,-.84,1.64,.96,'coping',Random(SEED+i))
        for j in range(OPENINGS[i]):
            opening(q,(j-.5*(OPENINGS[i]-1))*3.1,-d/2,-1.65,sum(OPENINGS[:i])+j)
        if i in STAIR_HEADS: service_head(q,i,w,d)
        if i in ADDITIONS: apartment(q,i,w,d)
        if i in AWNINGS: awning(q,i,-1.55 if OPENINGS[i]>1 else 0,-.5*d)
        if i in AERIALS: aerial(q,i,w,d)
        if i in VENTS: flue(q,i,w,d)
        q.finish()


# Buildings in NEIGHBOURS and their fixtures
def scupper(q,x,y,z,r):
    """A downturned, low fired ceramic waterspout with an unglazed lip."""
    def hoop(d,h,angle,width):
        # Lip progressively curls toward the street. Local Z is up.
        return [(x+width*cos(a),y-d-width*sin(rad(angle))*sin(a),z+h+width*cos(rad(angle))*sin(a))
                for a in [2*pi*j/16 for j in range(16)]]
    q.box((x,y-.011,z),(2.98*r,.064,2.91*r),'mortar')
    q.grid([hoop(.014,.003,4,r),hoop(.134,-.009,9,r*.96),
            hoop(.184,-.031,34,r),hoop(.218,-.069,61,r),
            hoop(.229,-.097,72,r*1.102),hoop(.236,-.121,72,r*1.09),
            hoop(.236,-.121,72,r*.783)],'calce',True,True)
    q.grid([hoop(.236,-.121,72,r*.783),hoop(.218,-.066,66,r*.763)],'soot',True,True)
    q.panel(hoop(.214,-.063,60,r*.81),'calce')

def tank_roof_detail(p,w,d):
    """The east wall of the high western roof is seen just above the door.
    Coat of render and patched-in services, with space around the tanks."""
    q=Part('turquoise_drain',p,90)
    y=-w/2
    x=-d/2+.47
    rng=Random(SEED+505)
    drips(q,x,y,-.276,.13,1.26,'cream',rng,weight=1.21)
    drips(q,x-.179,y,-.278,.04,.813,'cream',rng,weight=.94)
    x=d/2-.58
    q.box((x,y-.041,.094),(.249,.092,.192),'coping')
    downpipe(q,x,y,.124,5.7,r=.053)
    q.rod((x,y-.043,.119),(x,y-.159,.104),.073,'sand',10)
    drips(q,x+.085,y,-.273,.125,1.53,'cream',rng,weight=1.15)
    # The slightly crooked line of a later boxed-in feed. Rust only at clamps.
    u=x-.13
    q.pipe([(u-.46,y+.011,-.34),(u-.46,y-.046,-.34),
            (u-.378,y-.048,-.342),(u-.053,y-.043,-.36),
            (u,y-.043,-.418),(u,y-.046,-2.638)],.019,'calce',7)
    for z in (-.62,-1.1,-2.361):
        q.box((u,y-.031,z),(.051,.071,.027),'rust')
    q.finish()

def bypass(p):
    """A return line visible in the gap between the two tank shoulders."""
    q=Part('turquoise_return',p)
    x=-.88
    q.pipe([(x,-1.12,-.017),(x,-1.12,.437),(x,-1.081,.481),
            (x,-1.03,.51),(x,.463,.51),(x,.52,.45),(x,.52,-.014)],.032,'iron')
    for y in (-.32,.32):
        q.rod((x,y-.049,.51),(x,y+.049,.51),.048,'flashing',9)
    q.rod((x,-.192,.51),(x,-.118,.51),.059,'brass',8)
    q.rod((x,-.154,.497),(x,-.154,.629),.019,'brass',7)
    q.box((x,-.154,.632),(.057,.198,.028),'old',(0,0,16))
    q.finish()


def tank_plinth(q,i,r):
    """Short base of rolled angle over a concrete pad. Rust blooms at joints."""
    corroded = i in RUSTED
    metal = 'rust' if corroded else 'iron'
    q.lathe((0,0,0),[(r+.077,-.01),(r+.077,.042),(r+.066,.055)],'mortar',32)
    q.lathe((0,0,0),[(r+.042,.054),(r+.042,.071),(r+.019,.082),(r+.014,.11)],metal,40)
    for k in range(4):
        a=k*pi/2+.73
        x,y=(r+.012)*cos(a),(r+.012)*sin(a)
        q.box((x,y,.078),(.082,.126,.038),metal,(0,0,math.degrees(a)))
        q.lathe((x,y,0),[(.017,.09),(.017,.122)],'iron',6,False)
        if corroded and k!=1:
            q.box((x,y,.006),(.18,.147,.021),'rust',(0,0,math.degrees(a)))

def lid_boss(q,r,z,h):
    """Moulded ribs and the thickened neck of the pale tank. The lid
    otherwise disappears against reflected water in the low afternoon light."""
    q.lathe((0,0,0),[(.226,h-.102),(.224,h-.072),(.207,h-.055),
                      (.183,h-.051)],'pink',40)
    for k in range(6):
        a = 2*pi*k/6 + .23
        def row(d,z,w,lift):
            return [(d*cos(a)-s*w*sin(a),d*sin(a)+s*w*cos(a),z+v*lift)
                    for s,v in ((1.,-.4),(.87,.43),(.6,.87),(0.,1.),(-.6,.87),(-.87,.43),(-1.,-.4))]
        q.grid([row(.199,h-.084,.024,.019),row(.25,h-.10,.049,.034),
                row(r-.166,z+.068,.054,.048),row(r-.077,z+.058,.046,.025),
                row(r-.017,z+.033,.024,.014)],'pink',smooth=True)


def lifting_shackle(q,r,z):
    """A small galvanised bow shackle left through one lifting eye. The bow
    lies over the ear of the lug with its pin through the bore."""
    a=pi/4
    u=V((cos(a),sin(a),0.))
    v=V((-sin(a),cos(a),0.))
    def pt(x,y,h):
        return (r+x)*u+y*v+V((0.,0.,z+h))
    q.rod(pt(-.068,0,.071),pt(.034,0,.071),.008,'iron',9)
    q.rod(pt(-.071,0,.071),pt(-.06,0,.071),.015,'rust',8)
    q.rod(pt(.022,0,.071),pt(.039,0,.071),.013,'inox',8)
    # The two legs go over the rim, then round the lug.
    bow=[(-.057,0,.071),(-.064,0,.102),(-.06,0,.123),(-.039,0,.14),
         (-.008,0,.14),(.009,0,.132),(.021,0,.106),(.019,0,.071)]
    q.pipe([pt(x,(h-.071)*-.17,h) for x,y,h in bow],.009,'inox',8)
    q.rod(pt(.033,-.003,.052),pt(.033,.003,.084),.005,'brass')


def moulding(q,i,r,h,group):
    """Rolled shoulder, dark access hatch and lifting lugs on rotomoulded PE."""
    rings=40
    z1 = h-(.245 if group=='turquoise' else .189 if group=='dark' else .214)
    rz = [(r-.047,.079),(r-.018,.114),(r,.144)]
    # Compression ribs. Match stock within a pair but vary the supplier by house.
    ts = {'dark':(.183,.348,.647,.788),'turquoise':(.23,.58),'pink':(.22,.45,.70)}
    if i==2: ts[group]=(.17,.402,.675)
    for t in ts[group]:
        z=.145+t*(z1-.145)
        rz += [(r,z-.046),(r,z-.03),(r-.011,z-.017),(r-.011,z+.009),
               (r,z+.021),(r,z+.041)]
    rz += [(r,z1-.062),(r-.009,z1-.011)]
    q.lathe((0,0,0),rz,group,rings)
    q.lathe((0,0,0),[(r+.001,z1-.026),(r+.008,z1-.023),(r+.008,z1-.011)],'tankband',rings)
    over = .009 if group=='dark' else .021
    q.lathe((0,0,0),[(r-.012,z1-.01),(r+over,z1-.012),(r+over,z1+.019),
                     (r+over-.015,z1+.033),(r-.047,z1+.064),
                     (.196,h-.079),(.159,h-.062),(.158,h-.046)],group,rings)
    q.lathe((0,0,0),[(.186,h-.061),(.192,h-.052),(.192,h-.018),
                      (.176,h-.005),(.154,h),(.047,h-.004)],'tankcap',32)
    if group=='pink':
        lid_boss(q,r,z1,h)
    # Wrench ribs cast into the lid. Each cap is screwed to a different stop.
    for j in range(15):
        a=2*pi*j/15+rad(27*i)
        q.box((.191*cos(a),.191*sin(a),h-.035),(.017,.022,.04),'tankcap',(0,0,math.degrees(a)))
    for k in range(4):
        a = pi*.25+k*pi/2
        t = math.degrees(a)
        # Moulded feet of the ribs fade into the shoulder. Dark bores for lifting.
        q.box(((r-.015)*cos(a),(r-.015)*sin(a),z1-.056),(.053,.105,.17),group,(0,0,t))
        for j in (-1,1):
            q.box(((r-.013)*cos(a)-sin(a)*j*.029,(r-.013)*sin(a)+cos(a)*j*.029,
                   z1+.055),(.058,.02,.097),group,(0,-24,t))
        q.box(((r-.034)*cos(a),(r-.034)*sin(a),z1+.097),(.073,.074,.019),group,(0,-24,t))
        q.box((.181*cos(a),.181*sin(a),h-.033),(.036,.052,.042),'tankcap',(0,0,t))
    if group=='dark' and i==1:
        lifting_shackle(q,r,z1)
    if i in (1,2,3):
        q.lathe((0,0,0),[(r+.006,z1-(.073 if i==2 else .058)),(r+.006,z1-.032)],
                'tankband' if i==2 else 'flashing',rings)
        q.box((r+.012,0,z1-.047),(.018,.041,.046),'iron')
        q.lathe((0,0,0),[(r+.006,z1-.042),(r+.008,z1-.034),(r+.006,z1-.031)],'inox',rings)
        q.box((r+.022,0,z1-.043),(.012,.032,.027),'inox')

def tank_plumbing(q,i,r,h):
    """High fill and lower draw-off with collars, stop valve, and a clipped return."""
    metal = 'flashing' if i in (0,2,4) else 'tankband'
    z=h-(.43,.40,.48,.39,.41)[i]
    q.box((r-.025,0,z),(.073,.124,.119),('dark','dark','turquoise','turquoise','pink')[i])
    q.rod((r-.02,0,z),(r+.041,0,z),.046,'brass',12)
    q.rod((r+.032,0,z),(r+.072,0,z),.035,'iron',6)
    q.rod((r+.061,0,z),(r+.073,0,z),.033,'inox',10)
    x=r+.18
    q.pipe([(r+.061,0,z),(x-.048,0,z),(x-.021,0,z-.008),(x-.006,0,z-.024),
            (x,0,z-.047),(x,0,.139),(x-.008,0,.088),(x-.058,0,.031),(x-.058,0,-.021)],
           .021,metal,9)
    # Junctions and repair clamps
    for zv in (z-.093,.178):
        q.lathe((x,0,zv),[(.029,-.027),(.029,.026)],'brass',10)
        q.lathe((x,0,zv),[(.031,.009),(.031,.025)],'inox',10)
        q.box((x+.027,-.012,zv+.014),(.017,.021,.013),'iron')
    q.rod((r,0,.432),(x,0,.432),.012,'iron',6)
    q.lathe((x,0,.43),[(.030,-.014),(.030,.017)],'rust' if i in RUSTED else 'iron',10)
    # Independent draw off, entering the deck at the inside of the service block.
    q.rod((r-.075,-.21,.205),(r+.13,-.21,.205),.027,'tankband',10)
    q.rod((r-.02,-.21,.205),(r+.065,-.21,.205),.043,'brass',8)
    q.box((r+.03,-.21,.271),(.024,.021,.092),'brass')
    q.box((r+.04,-.21,.312),(.132,.036,.018),'pot' if i%2 else 'iron',(0,0,i*18))
    q.pipe([(r+.129,-.21,.205),(r+.163,-.21,.193),
            (r+.171,-.21,.153),(r+.171,-.21,-.025)],.028,'iron',8)
    q.box((r+.13,-.084,.022),(.215,.414,.063),'mortar')

def tank(group,i,p,d,h):
    q = Part('tank_%s_%s'%(group,i),p,TANK_YAWS[i])
    r=d/2
    tank_plinth(q,i,r)
    moulding(q,i,r,h,group)
    tank_plumbing(q,i,r,h)
    obj=q.finish()
    if i in (1,2):
        chalk=obj.data.attributes.new('TOWN_chalk','FLOAT','POINT')
        chalk.data.foreach_set('value',[1.0]*len(q.v))

def drips(q,x,y,z,w,depth,m,rng,side=-1,weight=1.):
    """Fan out below a particular weep, fastening or damaged joint. Continue
    the same material and coordinates across its edges. Only stain changes."""
    bend=rng.uniform(-.26,.32)
    rows=[]
    profile=[(-1,0),(-.64,.25),(-.41,.19),(-.31,.49),(-.09,.77),
             (.12,.91),(.31,.46),(.53,.19),(.66,.26),(1,0)]
    for t in (1.,.63,.21,0):
        row=[]
        for a,k in (profile if side==-1 else reversed(profile)):
            u=x+w*(a*(.61+t*.35)+t*bend+.021*rng.uniform(-1.,1.))
            row.append((u,y+.0018*side,z-t*depth))
            value=weight*k*(1-t)**.88*rng.uniform(.77,1.1)
            q.rain.append((len(q.v)+len(rows)*len(profile)+len(row)-1,value))
        rows.append(row)
    q.grid(rows,m)

def chimney():
    q=Part('chimney_stack',B.CHIMNEY)
    bottom=B.NEIGHBOURS['chimney'][0][2]-B.CHIMNEY[2]
    q.box((0,0,bottom/2-.06),(1.08,.49,-bottom-.12),'cream')
    q.box((0,.006,bottom+.091),(1.23,.65,.19),'mortar')
    q.box((0,.003,-.19),(1.146,.55,.073),'chalk')
    q.box((0,.007,-.124),(1.124,.53,.081),'stone')
    q.box((0,-.012,-.052),(1.21,.62,.104),'coping')
    q.box((0,.304,-.065),(1.11,.017,.038),'mortar')
    # Lead soakers around one corner of the stack, old iron clips and a tie.
    q.pipe([(-.527,.256,bottom+.18),(-.537,.259,-.68),(-.537,.259,-.30),
            (-.449,.259,-.265),(-.11,.259,-.257),(-.071,.233,-.258)],.017,'flashing',8)
    for x,z in ((-.533,-.62),(-.526,-1.74),(-.269,-.261)):
        q.box((x,.253,z),(.055,.048,.053),'iron')
        q.rod((x,.269,z),(x,.283,z),.014,'rust',7)
    # Seams, mortar spill and flue-specific rain staining.
    s=Part('chimney_flues',B.CHIMNEY)
    rng=Random(SEED+90)
    for x,wide,h,amount in [(-.418,.078,1.32,1.04),(-.269,.034,.68,1.03),
                             (-.016,.112,.84,.59),(.287,.093,.92,1.39),(.46,.039,1.58,.99)]:
        drips(s,x,.245,-.215,wide,h,'cream',rng,1,amount)
    # One flue has a rebuilt throat, bedded on two courses of brick.
    # The upper mortar pad and its spalled corner catch the evening rim.
    x=.354
    for j in range(2):
        s.box((x,.021,.014+.058*j),(.331,.355,.044),'old' if j else 'calce',
              (0,0,-2.2+1.7*j))
        s.box((x,.021,.044+.058*j),(.341,.361,.019),'buff')
    s.box((x,.021,.112),(.368,.386,.037),'stone',(0,0,-1.65))
    s.box((-.132,.298,-.046),(.018,.009,.101),'calce',(0,5,0))
    drips(s,-.128,.298,-.012,.104,.106,'coping',rng,1,1.42)
    drips(s,.283,.298,-.009,.097,.1,'coping',rng,1,1.16)
    for i in range(POT_COUNT):
        x=(-.388,-.058,.354)[i]
        y=(-.071,.052,.018)[i]
        base=(.006,0,.128)[i]
        k=(1.07,.89,1)[i]
        tilt=(.037,-.062,-.013)[i]
        z=.35
        start=len(s.v)
        # Masons trowel a fillet around each bore, leaving the edges uneven.
        rings=[]
        for r,v in ((.154,-.008),(.146,.032),(.121,.047)):
            ring=[]
            for j in range(18):
                a=j*2*pi/18
                b=r*rng.uniform(.95,1.049)
                ring.append((x+b*cos(a),y+b*sin(a),v+rng.uniform(-.009,.008)))
            rings.append(ring)
        s.grid(rings,'buff',True,True,True)
        rings=[]
        # Retain all three 35 cm clay pots. One short flared mouth, one
        # reclaimed straight liner and a wide collar on the renewed flue.
        profiles=(
            [(.125,.025),(.127,.071),(.107,.081),(.089,.198),(.092,.25),
             (.128,.315),(.131,.337),(.126,z),(.101,z),(.083,z-.051)],
            [(.126,.025),(.125,.07),(.103,.09),(.094,.159),(.110,.17),
             (.109,.202),(.094,.21),(.093,.327),(.098,z),(.074,z),(.073,z-.067)],
            [(.126,.025),(.128,.072),(.099,.088),(.096,.194),
             (.099,.264),(.121,.274),(.121,.328),(.111,.332),(.11,z),
             (.084,z),(.078,z-.048)])
        for r,v in profiles[i]:
            ring=[]
            for j in range(22):
                a=j*2*pi/22
                b=k*r*(1.0+.016*cos(2*a+i)+rng.uniform(-.008,.009))
                # Nick in the sunward lip of the oldest pot.
                chip=.028 if i==1 and j in (3,4,5,6,7) and v==z else 0
                ring.append((x+v*tilt+b*cos(a),y+b*sin(a),v+rng.uniform(-.002,.002)-chip))
            rings.append(ring)
        s.grid(rings,('old','pot','new')[i],True,True)
        s.lathe((x+.31*tilt,y,0),[(.079*k,z-.155),(.079*k,z-.028)],'soot',20)
        if i==0:
            s.lathe((x+.23*tilt,y,0),[(.091*k,.206),(.096*k,.21),(.096*k,.229)],'pitch',18,True,False)
        s.v[start:]=[(u,v,h+base) for u,v,h in s.v[start:]]
    q.finish(.004)
    s.finish()

def hut():
    # Facing the boy. Restrict strong detail to the edge away from his head.
    p,(w,d,h) = B.HUT
    q = Part('hut',p,180)
    q.box((0,0,h/2-.041),(w,d,h-.082),'peach')
    q.box((0,0,h-.06),(w+.23,d+.24,.12),'stone')
    q.box((0,0,h-.123),(w+.12,d+.126,.049),'buff')
    q.box((0,0,.071),(w+.064,d+.054,.141),'mortar')
    q.finish(.009)
    s=Part('hut_edges',p,180)
    opening(s,.23,-d*.5,1.10,37,'hut',.91,1.23)
    y=-d*.5
    # Hairline joints where stone caps meet. Weep stains start at the joints.
    rng=Random(SEED+91)
    for j,x in enumerate((-1.176,-.402,.482,1.166)):
        s.box((x,y-.097,h-.062),(.009,.052,.117),'mortar',(0,rng.uniform(-2.,2.),0))
        drips(s,x,y,h-.14,.14,(.86,.55,.28,1.31)[j],'peach',rng,weight=.78)
    for x in (-.324,.783):
        drips(s,x,y,.406,.07,.36,'peach',rng)
    # An old ceramic rainwater spout feeding a painted downpipe. The near wall
    # is quiet in S8, at the boy's eye line, so the pipe follows the far jamb.
    x=w*.5-.162
    z=h-.252
    s.lathe((x,y-.104,0),[(.054,.004),(.054,z-.174),(.064,z-.165),
             (.064,z-.088),(.058,z-.062),(.082,z),(.082,z+.046),(.09,z+.057),
             (.09,z+.072),(.078,z+.074)],'sand',14)
    s.pipe([(x,y-.104,z+.043),(x,y-.104,z+.095),(x,y-.077,z+.125),
            (x,y+.01,z+.136)],.049,'calce',10)
    for zv in (.38,1.47):
        s.box((x,y-.051,zv),(.085,.128,.048),'calce')
        s.lathe((x,y-.104,zv),[(.064,-.019),(.064,.019)],'flashing',12)
    # Two lime-filled service chases in the east return. The low ferrules are
    # under the tank outlet, well below a standing figure.
    for j in range(2):
        x=-w*.5-.046
        v=.22+.093*j
        z=.68-.09*j
        s.pipe([(x,v,-.012),(x,v,z),(x,v+.08,z+.079),(x,v+.61,z+.079),
                (x+.046,v+.63,z+.079)],.017,'buff',8)
        s.box((x+.013,v,.38),(.081,.061,.035),'calce')
    # Air brick, faded infill and overflow. Only the upper metre of the
    # hut shows above the parapet. Let a stain continue down from its cap
    # on both faces. The patch is an older coat of warm lime, well dulled.
    # Horizontal terracotta grille, bedded in the original wall plaster.
    x=-.744
    z=h-.424
    s.box((x,y-.007,z),(.333,.039,.151),'fade',(0,-1.,0))
    for j in range(5):
        u=x+.057*(j-2)
        for k in (-1,1):
            s.box((u,y-.029,z+k*.029+.017*(u-x)),(.041,.009,.041),'old')
    drips(s,x,y,h-.504,.089,.611,'peach',rng,weight=.87)
    k=len(s.v)
    y=-w*.5
    wall_repair(s,-.59,y,h-.536,.78,.633,'fade',rng)
    for u,depth,width in ((-.814,.49,.129),(.101,1.27,.24),(.911,.98,.174)):
        s.box((u,y-.092,h-.055),(.014,.055,.121),'mortar',(0,rng.uniform(-2.,2.),0))
        drips(s,u,y,h-.143,width,depth,'peach',rng,weight=1.46)
    scupper(s,.101,y,h-.284,.055)
    s.v[k:]=[(y,-x,z) for x,y,z in s.v[k:]]
    s.finish()

def terrace_edge(q,P,w,t,h,m,rng,side):
    """A flared drip edge, mitred at corners, with an uneven seam every 80 cm.
    TOWN_runoff is interpolated on the render below the coping, not a painted
    plane. Each fan starts directly under a bad joint."""
    a = -w/2
    count = round(w/rng.uniform(.69,.91))
    pitch = w/count
    joints = [a]+[a+j*pitch+rng.uniform(-.09,.09) for j in range(1,count)]+[-a]
    stain = [rng.choice((.53,.72,.15,.08,.42,.68,.82,.94)) for j in joints]
    def p(x,y,z): return P @ V((x,y,z))
    depth = t/2+.028
    for j,(l,r) in enumerate(zip(joints,joints[1:])):
        l = l + (-.031 if not side and j==0 else .006)
        r = r + (.031 if not side and j==count-1 else -.006)
        z = h+rng.uniform(.049,.066)
        bias = rng.uniform(-.007,.007)
        dz = rng.uniform(-.004,.004)
        c = rng.uniform(.007,.014)
        m1 = rng.choice(('stone','coping','coping','coping','mortar','buff'))
        chip = rng.uniform(.019,.074) if rng.random()<.11 else .011
        def ring(d,k):
            return [p(x,y,k+bias*(x-l)+dz*y/depth) for x,y in
                    ((l+d+chip,-depth+d),(r-d-c,-depth+d),(r-d,-depth+d+c),
                     (r-d,depth-d),(l+d,depth-d),(l+d,-depth+d+chip))]
        q.grid([ring(0,h-.003),ring(.0,z-.008),ring(.009,z)],m1,closed=True,cap=True)
    q.box(P @ V((0,0,h+.015)), (w-.006,t+.01,.031),'mortar',(0,0,math.degrees(P.to_euler().z)))
    # Narrow dark runs and their softer edges splay toward the foot.
    cols=[]
    for j,(x,k) in enumerate(zip(joints,stain)):
        size = rng.uniform(.55,1.12)
        bend = rng.uniform(-.033,.033)
        for u,r in ((-.177,0),(-.049,.38),(-.013,.89),(.011,1),(.043,.39),(.153,0)):
            if not j and u<0 or j==count and u>0:continue
            cols.append((x,u*size,k*r,bend))
    for direction in (-1,1):
        verts=[]
        for f in (1.,.39,.09,0):
            row=[]
            for x,u,k,b in (cols if direction==-1 else reversed(cols)):
                px = max(-w/2,min(w/2,x+u*(1.02+f*.19)+b*f))
                y = direction*(t/2+.002)
                row.append(p(px,y,h*(1-f)))
                value = max(0,k*(1-f*rng.uniform(.52,1.53)))
                q.rain.append((len(q.v)+len(verts)*len(cols)+len(row)-1,value))
            verts.append(row)
        q.grid(verts,m)

def stack(q,x,y,z):
    """Coppi nested upside down. At both ends the outer curve bears on
    each lip below it. The two radii require different amounts of lift."""
    P=pose((x,y,z),-23.8)
    for i in range(SPARE_COPPI):
        rows=[]
        for radius,L in ((.106,-.206),(.082,.212),(.068,.212),(.092,-.206),(.106,-.206)):
            row=[]
            outer=.106 if L<0 else .082
            lift=sqrt(outer**2-(outer-.014)**2)
            for j in range(13):
                a=j*pi/12
                row.append(P@V((radius*cos(a),L,outer+i*lift-radius*sin(a))))
            rows.append(row)
        q.grid(rows,('old','terracotta','calce')[i%3],smooth=True)
    # Cut-down bricks for the weight. Broken ends and traces of old mortar.
    for k,(X,Y,h,length,a) in enumerate(((-.267,.014,.082,.311,-7),(-.257,.012,.072,.234,2))):
        M=pose((x+X,y+Y,z+.082*k),a)
        b=length/2
        end=.052 if k else .013
        outer=[(-.079,-b+end),(-.053,-b),(.069,-b),(.077,-b+.008),
               (.075,b-end),(.063,b-.014),(.048,b-.019),(.032,b-.011),(.021,b-.007),
               (-.03,b),(-.074,b-.009)]
        def ring(size,Z):
            return [M@V((u*size,v*size,Z)) for u,v in outer]
        q.grid([ring(.98,0),ring(1.,h-.007),ring(.948,h)],
               'buff' if k else 'mortar',True,False,True)
        if k:
            q.panel([M@V((u,v,h+.002)) for u,v in ((-.059,-.089),(-.021,-.084),
                     (-.014,-.063),(.059,-.067),(.037,-.031),(-.029,.063),(-.061,.081))],'coping')

def roof_footing(q,key,w,d):
    """A triangular fillet of hard cement around the deck, broken at weeps."""
    y=d/2-.202
    x=w/2-.202
    for k in (-1,1):
        for n in (0,1):
            L=x if not n else y
            b=y if not n else x
            def profile(u):
                return [(u,v*k,z) if not n else (v*k,u,z)
                        for v,z in [(b-.094,.001),(b-.052,.022),(b+.003,.117)]]
            q.grid([profile(-L-.003),profile(L+.003)],'mortar',smooth=True)
    if key=='dark':
        # On the rear ledge, to one side of the tank valves.
        q.box((-.98,.935,.039),(.783,.523,.079),'buff',(0,0,-3))
        spare=Part('reserve')
        spare.origin=q.origin.copy()
        stack(spare,-.872,.923,.0785)
        spare.finish()
    else:
        # Warm-toned square flashings with dark holes at the foot of the wall.
        for k in (-1,1):
            q.box((x*k*.814,-y+.021,.132),(.217,.057,.171),'mortar')
            q.box((x*k*.814,-y+.054,.117),(.147,.02,.082),'calce')

def neighbour_terrace(q,key,p,yaw,w,d,m,h,t):
    """Far side of the party wall. The wettest courses are sheltered by caps."""
    salt = Part(key+'_caps',p,yaw)
    rng = Random(SEED+list(B.NEIGHBOURS).index(key)*105)
    deck=key+'_deck' if key in DECKS else None
    q.box((0,0,-7),(w,d,14),m,top=deck)
    if deck:
        roof_footing(q,key,w,d)
    q.box((0,0,-.144),(w+.088,d+.077,.142),'coping')
    q.box((0,0,-.254),(w+.032,d+.038,.034),'buff')
    for i in range(4):
        if i in (0,2):
            P = pose((0,(-1 if i==0 else 1)*(d/2-.1),0),i*90)
            l,b=w,.2
        else:
            P = pose(((1 if i==1 else -1)*(w/2-t/2),0,0),i*90)
            l,b=d-.46,t
        q.box(P@V((0,0,h/2)),(l+(.058 if i%2 else 0),b,h),m,(0,0,i*90))
        terrace_edge(salt,P,l,b,h,m,rng,i%2)
    salt.finish()


def planter(q,p,h,r,m):
    """Hand-thrown and chalked inside the rim, with a little earth showing."""
    q.lathe(p,[(r*.69,0),(r*.71,.024),(r*.93,h-.074),(r,h-.061),(r,h-.011),
               (r*.962,h),(r*.86,h-.002),(r*.85,h-.071)],m,20,True,False)
    q.lathe(p,[(r*.86,h-.103),(r*.86,h-.044)],'soot',16)

def rosette_plant(q,p,rng):
    """The low, spreading succulent beside the herb pot."""
    for i in range(18):
        a=i*2.399+rng.uniform(-.29,.29)
        d=V((cos(a),sin(a),0))
        side=V((-sin(a),cos(a),0))
        t=i/18
        width=.022+rng.random()*.014
        r=rng.uniform(.92,1.16)
        rows=[]
        for f,w in ((0,.47),(.35,.96),(.67,.82),(.94,.28),(1,.025)):
            offset=d*r*(f*(.216-.18*t)+.013)
            offset.z=r*(.186+.204*t)*f-.11*f*f
            rows.append([p+offset+w*width*(k*side+V((0,0,abs(k)*.38))) for k in (-1,0,1)])
        q.grid(rows,rng.choice(('sageleaf','silver','sageleaf')),smooth=True)

def laurel(q,p,rng):
    """Bay leaves cluster towards the ends of lignified stems. Soft growth on
    top. A few of the lowest leaves have dried back from the tip."""
    for i in range(9):
        a=i*2.39+rng.uniform(-.38,.38)
        d=V((cos(a),sin(a),0))
        v=V((-sin(a),cos(a),0))
        h=rng.uniform(.248,.438)+.088*(i==8)
        span=rng.uniform(.15,.261) if i<7 else .079
        def main(f):
            o=d*(span*(.11+f*(1.31-.5*f)))+.033*v*(f-f*f)
            o.z=h*(.54*f+.46*f*f)
            return p+o
        q.pipe([main(j/4) for j in range(5)],.0049,'calce',5)
        for j in range(3):
            f=.3+.243*j
            start=main(f)
            b=a+rng.choice((-1.35,1.35))+rng.uniform(-.63,.63)
            delta=V((.109*cos(b),.109*sin(b),rng.uniform(.048,.15)))
            if j==2:
                delta=main(1)-start
            else:
                q.rod(start,start+delta,.0034,'grove',5)
            for k in range(9):
                t=.11+.108*k
                root=start+delta*t
                c=b+2.39*k+rng.uniform(-.369,.369)
                s=V((-sin(c),cos(c),rng.uniform(-.51,.51)))
                size=rng.uniform(.053,.106)*(1.-.457*t*t)
                width=rng.uniform(.013,.022)*(1.-.26*t)
                ray=V((cos(c),sin(c),rng.uniform(.4,.78)+.41*t))*size
                tip=root+ray-V((0,0,size*rng.uniform(.39,.75)))
                centre=root+.54*ray-V((0,0,.115*size))
                col=rng.choice(('laurel','laurel','leaf','leaf','sageleaf'))
                if k<2 and rng.random()<.09:col='tufo'
                # Alternate the fold so each leaf catches the sun differently.
                mid=centre-V((0,0,.004*(1 if k%2 else -1)))
                q.add([root,centre-width*s,tip,centre+width*s,mid],[(0,1,2,4),(0,4,2,3)],col)

def spice_corner(p,w,d,yaw):
    """Two pots tucked into the sunny corner of the house with green shutters."""
    rng=Random(SEED+303)
    x=w/2-1.49
    y=-d/2+.53
    q=Part('terrace_herbs',p,yaw)
    planter(q,(x,y,0),.321,.187,'pot')
    planter(q,(x+.418,y+.021,0),.283,.165,'old')
    rosette_plant(q,V((x+.418,y+.021,.219)),rng)
    start=len(q.v)
    laurel(q,V((x,y,.256)),rng)
    obj=q.finish()
    # Only the supple stems can yield. The easterly breeze in the shot
    # description blows towards local -Y on this roof. Tips travel ~1 cm.
    obj.shape_key_add(name='TOWN_still')
    key=obj.shape_key_add(name='TOWN_stir')
    keys=obj.data.shape_keys
    keys.name='TOWN_herbs'
    for vert in list(key.data)[start:]:
        r=vert.co
        f=B.ease(r.z,.305,.884)
        r.y-=.023*f
        r.x+=f*(.005+(r.x-x)*.019)
        r.z+=.024*f*(r.y-y)
        vert.co=r
    n=relief1(SEED+371)
    for f,g in B.frames():
        key.value=.49+.319*n(g/10.89)+.126*n(g/4.91+114)
        key.keyframe_insert('value',frame=f)
    B.linear(keys)
    keys.animation_data.action.name='TOWN_herbs_in_east_wind'

def low_blind(p,d,yaw):
    """Canvas shade of the inhabited window. Fixed roller and hinged stays,
    an eased belly between them, a turned edge and a free scalloped hem."""
    q=Part('window_shade',p,yaw)
    x,y=-1.64,-d*.5
    a,b=x-1.03,x+1.03
    for u in (a,b):
        drop=.042 if u==a else 0.
        q.box((u,y-.021,.18),(.08,.061,.161),'rust')
        q.box((u,y-.068,.193),(.041,.144,.084),'flashing')
        q.box((u,y-.032,-.306),(.078,.08,.111),'iron')
        q.rod((u,y-.062,-.327),(u,y-1.112,-.105-drop),.022,'flashing',8)
        q.rod((u,y-.091,-.273),(u,y-.414,-.249-.33*drop),.021,'iron',7)
        q.rod((u-.025,y-1.111,-.104-drop),(u+.025,y-1.111,-.104-drop),.032,'rust',9)
    q.rod((a-.03,y-.119,.20),(b+.028,y-.119,.20),.044,'linen',12)
    q.rod((a-.021,y-1.114,-.146),(b+.035,y-1.114,-.104),.024,'iron',9)
    # Bias stitching across the turned flap. Anchor both sections of the
    # moving fabric to the same fixed outer bar.
    widths=54
    modifiers=[]
    wave=relief1(SEED+345)
    first=len(q.v)
    for j in range(15):
        for i in range(widths+1):
            u=i/widths
            X=a+.02+(b-a-.04)*u
            phase=wave(u*21.1)
            if j<6:
                v=(1.,.94,.81,.62,.33,.12)[j]
                cuff=.139+.037*sin(pi*(i%6)/6)+.009*phase
                Y=y-1.139-v*(.023+.026*phase)-.012*sin(v*pi)
                Z=-.099-cuff*v-.042*(1-u)
                wind=V((.007*v,-.064*v**1.5,.025*v*v))
            else:
                v=(j-6)/8
                k=4*v*(1-v)
                Y=y-1.138+1.032*v
                Z=-.097+.34*v-k*(.019+.054*4*u*(1-u)-phase*.009)-.042*(1-u)*(1-v)
                wind=V((.003*phase,-.011,.043))*k
            q.v.append(V((X,Y,Z)))
            modifiers.append((u,wind))
            if i and j:
                r=len(q.v)-1
                m='duck' if j==1 or (i-1)//6 in (1,3,5,7) else 'flax'
                q.face(m,(r-widths-2,r-widths-1,r,r-1),j!=6)
    obj=q.finish()
    obj.shape_key_add(name='TOWN_slack')
    for j in range(2):
        key=obj.shape_key_add(name='TOWN_lift_%s'%j)
        for k,(u,delta) in enumerate(modifiers):
            key.data[first+k].co+=delta*((1-u if j==0 else u)+.1*wave(9*u+j))
        gust=relief1(SEED+371)
        for f,g in B.frames():
            t=g-4.3*j
            key.value=.50+.349*gust(t/10.89)+.131*gust(t/4.91+114)
            key.keyframe_insert('value',frame=f)
    keys=obj.data.shape_keys
    keys.name='TOWN_canvas'
    B.linear(keys)
    keys.animation_data.action.name='TOWN_canvas_in_east_wind'

def neighbours():
    for key,(p,(w,d)) in B.NEIGHBOURS.items():
        yaw = -90 if key in ('shutters','dark') else 0
        q = Part(key+'_roof',p,yaw)
        if key in ('shutters','dark'):
            w,d = d,w
        neighbour_terrace(q,key,p,yaw,w,d,dict(laundry='buff',dark='sand',pink='rose',chimney='chalk',
                       turquoise='cream',shutters='salmon')[key],
            dict(laundry=.32,dark=.21,pink=.43,chimney=.51,turquoise=.41,shutters=.35)[key],.095 if key=='laundry' else .20)
        if key in ROOF_PATCHES:
            roof_patch(q,-2.07,.33,1.,1.52,SEED+ROOF_PATCHES.index(key))
        if key=='turquoise':
            tank_roof_detail(p,w,d)
            bypass(p)
        if key=='shutters':
            house_pipes(q,w,d,.317)
            wall_service(q,w,d)
            spice_corner(p,w,d,yaw)
            low_blind(p,d,yaw)
            for a in (-1,1):
                for b in (0,1):
                    opening(q,a*1.64,-d/2,-1.23-b*3.1,34+a+b,w=1.16,h=1.55)
        q.finish(.007 if key!='shutters' else 0.)
    idx=0
    for key,(points,d,h) in B.TANKS.items():
        for p in points:
            tank(key,idx,p,d,h)
            idx+=1
    hut()
    cables()
    chimney()

def build():
    """Build the same piece of coast for each shot with local motion handles."""
    global ROOT, MAT
    ROOT = B.collection('TOWN')
    MAT = materials()
    sea()
    launch()
    mountains()
    dome()
    town()
    neighbours()
