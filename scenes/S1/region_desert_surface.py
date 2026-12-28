"""Surface layers for the dry plateau. All wavelengths and bump
distances are expressed in world metres. No reference imagery."""
from os import environ as _film_env
import bpy
from pathlib import Path
PREFIX='DESERT_'
SOIL='DESERT_minerals'
BED='DESERT_ochre'
RELIEF='DESERT_beds'
TRAIL='DESERT_paths'
class Clay:
    """Compact shader writer. Inputs are links or constants in linear light."""
    def __init__(self,name):
        m=self.mat=bpy.data.materials.new(PREFIX+name)
        m.use_nodes=True
        self.nt=m.node_tree
        self.bs=self.nt.nodes.get('Principled BSDF')
        self.nt.nodes.get('Material Output').location=(360,0)
        self.bs.location=(0,0)
        self.bs.inputs['Roughness'].default_value=.84
        self.bs.inputs['Specular IOR Level'].default_value=.24
        self.rows={}
    def add(self,t,col,name=None):
        n=self.nt.nodes.new('ShaderNode'+t)
        n.location=(-col*227,460-self.rows.get(col,0))
        self.rows[col]=self.rows.get(col,0)+(470 if t in ('TexNoise','TexImage') else 245)
        if name:n.label=name
        return n
    def link(self,s,inp):
        if isinstance(s,bpy.types.NodeSocket): self.nt.links.new(s,inp)
        else:inp.default_value=s
    def math(self,op,x,y,col,sat=False):
        n=self.add('Math',col)
        n.operation=op
        n.use_clamp=sat
        self.link(x,n.inputs[0]);self.link(y,n.inputs[1])
        return n.outputs[0]
    def vec(self,op,x,y,col):
        n=self.add('VectorMath',col)
        n.operation=op
        self.link(x,n.inputs[0]);self.link(y,n.inputs['Scale' if op=='SCALE' else 1])
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]
    def perlin(self,p,scale,detail,col):
        n=self.add('TexNoise',col)
        self.link(p,n.inputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.64
        return n
    def bump(self,h,amount,col):
        n=self.add('Bump',col)
        self.link(h,n.inputs['Height'])
        n.inputs['Strength'].default_value=.88
        n.inputs['Distance'].default_value=amount
        self.link(n.outputs[0],self.bs.inputs['Normal'])


    def mul(self,x,y,c):
        return self.math('MULTIPLY',x,y,c)
    def plus(self,x,y,c):
        return self.math('ADD',x,y,c)
    def mad(self,x,y,b,c,sat=False):
        n=self.add('Math',c)
        n.operation='MULTIPLY_ADD'
        n.use_clamp=sat
        self.link(x,n.inputs[0]);self.link(y,n.inputs[1]);self.link(b,n.inputs[2])
        return n.outputs[0]
    def mix(self,a,b,t,col):
        n=self.add('MixRGB',col)
        self.link(t,n.inputs[0]);self.link(a,n.inputs[1]);self.link(b,n.inputs[2])
        return n.outputs[0]
    def attr(self,label,col):
        a=self.add('Attribute',col)
        a.attribute_name=label
        return a.outputs['Vector']
    def split(self,label,col):
        n=self.add('SeparateXYZ',col-1)
        self.link(self.attr(label,col),n.inputs[0])
        return n.outputs
    def image(self,asset,position,c):
        img,pitch=asset
        uv=self.vec('SCALE',position,1./pitch,c+1)
        n=self.add('TexImage',c,img.name)
        n.image=img
        self.link(uv,n.inputs[0])
        return n.outputs[0]

def load(library,key):
    import assets
    before={i.name for i in bpy.data.images}
    img=assets.image(assets.path(library,key),'sRGB' if key=='color' else 'Non-Color')
    if img.name not in before:img.name=PREFIX+library+'_'+key
    return img,assets.info(library)['size_m']

def gravel_source(name):
    return load(name,'color'),load(name,'disp')

def fill_sand():
    # Procedural grain, the same calcareous flecks and wind profiles.
    return None

def grains(g,p,uv):
    """PBR tap for the finer aggregate only. World space at 2.53 m."""
    import supplied
    a=(supplied.take('DESERT',gravel_source,fill_sand)
       if Path((_film_env["FILM_ROOT"] + "/assets/supply/DESERT.json")).exists() else fill_sand())
    if a is None:
        h=g.perlin(p,6.,4,10).outputs[0]
        return g.mad(h,1.25,.375,9),h
    albedo,height=a
    # Sample two compasses. Cross-dissolve across irregular metres of sand
    # to prevent the small scan printing periodically in the high views.
    blend=g.perlin(uv,.28,2.,17)
    r=g.add('VectorRotate',15)
    r.rotation_type='Z_AXIS'
    g.link(uv,r.inputs['Vector'])
    r.inputs['Angle'].default_value=1.013
    b=g.vec('ADD',g.vec('SCALE',blend.outputs['Color'],1.48,15),r.outputs[0],14)
    u=g.mad(blend.outputs[0],3.05,-1.,13,True)
    def photo_pair(tap):
        return g.mix(g.image(tap,uv,12),g.image(tap,b,12),u,11)
    return g.mul(photo_pair(albedo),4.71,10),photo_pair(height)

def wind_ribs(g,p,mask):
    # Elongated deflation hollows across the old north wind. Their pinched
    # sides fork, join or fade out in calm pockets. Vary separation within
    # each train, without crossing one periodic wave with another.
    gust=g.perlin(p,.183,1.35,23)
    r=g.add('VectorRotate',22)
    r.rotation_type='Z_AXIS'
    r.inputs['Angle'].default_value=-.44
    g.link(p,r.inputs['Vector'])
    bent=g.vec('ADD',r.outputs[0],g.vec('SCALE',gust.outputs[1],1.51,22),21)
    q=g.vec('MULTIPLY',bent,(.18,1.36,.36),20)
    cell=g.perlin(q,1.,.45,19).outputs[0]
    ridge=g.math('ABSOLUTE',g.plus(cell,-.506,18),0.,17)
    rib=g.mad(ridge,-6.2,.88,16,True)
    shape=g.mad(rib,rib,-.235,15)
    burst=g.mad(gust.outputs[0],6.4,-2.31,15,True)
    return g.mul(shape,g.mul(mask,burst,14),13)

def sorted_gravel(g,reg,rough,scour):
    # Separate patches of desert pavement. The large-scale survey selects
    # their places. Small roughness interrupts the fine boundary of each.
    pressure=g.mad(rough,.72,reg,12)
    pressure=g.mad(scour,.32,pressure,11)
    return g.mad(pressure,1.37,-.67,10,True)

def scuff(g,grain,swell):
    # Signed cross-track metres, divergence of branches and surviving traffic.
    x,fork,opacity=g.split(TRAIL,20)
    wind=g.mad(grain,.63,-.315,18)
    path=g.plus(x,wind,17)
    worn=g.math('ABSOLUTE',path,0.,16)
    foot=g.math('ABSOLUTE',g.plus(path,fork,16),0.,15)
    small=g.math('ABSOLUTE',g.mad(fork,-.74,path,16),0.,15)
    dust=g.mad(worn,-.96,1.48,15,True)
    reap=g.mad(foot,-1.85,1.07,14,True)
    old=g.mad(small,-2.7,1.3,14,True)
    trace=g.mad(old,.3,g.mad(reap,.52,g.mul(dust,.53,14),13),12,True)
    # Old paths disappear under drift and reappear in the next swale.
    age=g.mad(swell,2.76,-.54,12,True)
    amount=g.mul(g.mul(trace,age,11),opacity,10)
    return amount

def fresh_steps(g):
    """A linear value track times compression at each surveyed foot plant.
    Weight the time by the footprint to keep the whole print registered,
    including on triangles which meet the unpressed surface."""
    import craft, base
    time,force,depth=g.split('DESERT_pressure',14)
    clock=g.add('Value',13,'Frame of the passing caravan').outputs[0]
    for f in (-2,base.FRAMES+2):
        clock.default_value=f
        clock.keyframe_insert('default_value',frame=f)
    g.nt.animation_data.action.name=PREFIX+'Passing caravan'
    for curve in craft.curves(g.nt):
        for pt in curve.keyframe_points:pt.interpolation='LINEAR'
    now=bpy.context.scene.frame_current_final
    clock.default_value=now
    age=g.math('SUBTRACT',clock,g.math('DIVIDE',time,force,12),11)
    loaded=g.mad(age,.208,0.,10,True)
    return g.mul(loaded,force,9),g.mul(loaded,depth,9)

def wadis(g,p,far):
    # The arid plateau, looking over the distant monuments. Alluvial fines
    # stripe the slopes exposed by erosion. Fluting thins down the fans.
    broad=g.perlin(p,.013,2.,20)
    v=g.vec('ADD',p,g.vec('SCALE',broad.outputs[1],29.,19),18)
    uv=g.vec('MULTIPLY',v,(.39,1.,1.6),17)
    fine=g.perlin(uv,.082,4.2,16).outputs[0]
    cut=g.math('ABSOLUTE',g.mad(fine,1.,-.534,15),0.,14)
    lips=g.mad(cut,-8.3,.91,13,True)
    grooves=g.mad(lips,-.34,g.mad(fine,.91,-.29,13),12)
    density=g.mad(lips,.36,g.mad(fine,.46,-.355,12),11)
    coarse=g.mul(far,grooves,10)
    light=g.mad(far,g.mul(density,.64,10),1.,9)
    return coarse,light

def hardpan(g,geometry,swell,grain,p):
    """Thin chalk and varnish in steep banks where loose sand cannot
    stay. The bedding runs at the local dip, broken and muted by drift.
    The rock ledges themselves are left to BLUFF."""
    up=g.vec('DOT_PRODUCT',geometry.outputs['Normal'],(0.,0.,1.),19)
    slope=g.mad(up,-4.63,3.976,18,True)
    bed=g.vec('DOT_PRODUCT',p,(.068,-.064,1.),18)
    datum=g.mad(swell,1.19,bed,17)
    h=g.mad(grain,.13,datum,16)
    rim=g.add('TexNoise',15,'Calcareous beds')
    rim.noise_dimensions='1D'
    g.link(h,rim.inputs['W'])
    rim.inputs['Scale'].default_value=1.32
    rim.inputs['Detail'].default_value=2.5
    rim.inputs['Roughness'].default_value=.61
    flake=g.mad(rim.outputs[0],1.52,-.36,14,True)
    return slope,flake

def sand():
    g=Clay('Desert pavement and aeolian sand')
    geom=g.add('NewGeometry',20)
    p=geom.outputs['Position']
    reg,ripple,_=g.split(SOIL,17)
    scour,scree,far=g.split(RELIEF,17)
    ochre=g.attr(BED,9)
    striae,weather=wadis(g,p,far)
    # Break up periodic sampling, even on a survey hundreds of times the
    # size of a scan. Warp just enough to preserve the small angular stones.
    swell=g.perlin(p,.082,3.25,19)
    warp=g.vec('SCALE',swell.outputs['Color'],3.17,18)
    # The limestone surface pitches east into the valley. Let the photo
    # coordinates travel part of the real fall, avoiding smeared gravel on
    # the shoulder while retaining a single smooth projection onto the sand.
    z=g.vec('DOT_PRODUCT',p,(0.,0.,1.),20)
    drift=g.vec('SCALE',(-.487,.125,0.),z,19)
    slant=g.vec('ADD',p,drift,18)
    pp=g.vec('ADD',slant,warp,17)
    grain=g.perlin(pp,1.55,3.2,16).outputs[0]
    grade,layer=hardpan(g,geom,swell.outputs[0],grain,p)
    indurated=g.mul(grade,layer,12)
    scree=g.mad(indurated,.76,scree,11,True)
    ripple_mask=g.mul(ripple,g.mad(swell.outputs[0],2.61,-.42,15),14)
    trains=wind_ribs(g,p,ripple_mask)
    chips,gravel=grains(g,p,pp)
    # Angular stones appear in the mouths of wind streaks where sand
    # has thinned. Their surfaces go from pale to iron stained down dip.
    raked=g.vec('MULTIPLY',pp,(.95,.39,.71),17)
    streak=g.perlin(raked,.86,3.,16).outputs[0]
    granules=g.mad(streak,.95,g.mul(grain,.31,15),14)
    pressure=g.mul(sorted_gravel(g,reg,g.plus(granules,-.13,13),scour),g.mad(far,-.44,1.,13),9)
    pressure=g.mad(indurated,.54,pressure,8,True)
    # The second, coarser scan contributes only mineral *value*. Colours
    # of the bed and fines come from this plateau. Twice-warped projection
    # keeps one large light fragment from printing in the same place.
    v=g.vec('ADD',pp,g.vec('SCALE',g.perlin(pp,.18,1.72,16).outputs['Color'],1.16,15),14)
    grit=g.image(load('coast_sand_01','color'),v,12)
    # Mineral occlusion from stony ground, each tap in metres. Fade
    # toward quiet sand. It is strongest on the weathered pavement.
    ao=g.image(load('rocky_trail','ao'),v,12)
    rough=g.math("MAXIMUM",g.mad(ao,2.11,-.445,12),.06,11)
    stone=g.math('MAXIMUM',g.mad(grit,8.55,-.486,10),.083,9)
    disp=g.image(load('coast_sand_01','disp'),v,12)
    broad=g.image(load('rocky_terrain_02','disp'),g.vec('ADD',p,g.vec('SCALE',warp,2.6,16),15),12)
    chips=g.math("MAXIMUM",g.mad(chips,.815,.185,9),.11,8)
    filigree=g.mad(pressure,.66,g.mad(scree,.3,.196,9),8,True)
    texture=g.mix(chips,stone,filigree,7)
    # Sand and chert. Dampening at the silty toe is already in the bed.
    pav=g.mad(pressure,-.346,1.,8)
    gritstrength=g.mad(filigree,.68,.295,7)
    stone_luma=g.mix((1,1,1,1),rough,gritstrength,6)
    crust=g.mad(grain,.72,g.mad(streak,.64,.32,8),7)
    lit=g.mul(g.mul(texture,crust,6),pav,5)
    lit=g.mul(lit,g.mul(stone_luma,weather,5),4)
    lit=g.mul(lit,g.mad(grade,g.mad(layer,.405,-.23,6),1.,5),4)
    lit=g.math('MINIMUM',g.mul(lit,g.mad(trains,.274,1.,4),3),1.71,3)
    shade=g.vec('SCALE',ochre,lit,2)
    path=scuff(g,grain,swell.outputs[0])
    fresh,crush=fresh_steps(g)
    tread=g.mul(g.mad(path,.464,1.,4),g.mad(fresh,-.82,1.,4),3)
    g.link(g.vec('SCALE',shade,tread,1),g.bs.inputs['Base Color'])
    # Heights come from the matching grains, exposed knobs, interrupted
    # aeolian ribs, and the loose lag. Wind polish affects the gloss too.
    h=g.mul(g.mad(grain,.024,g.mul(trains,.022,10),9),g.mad(far,-.84,1.,10),8)
    h=g.mad(g.mul(gravel,g.mad(far,-.82,1.,9),8),.029,h,7)
    h=g.mad(chips,.0032,h,7)
    h=g.mad(g.mul(disp,filigree,8),.088,h,6)
    h=g.mad(g.mul(stone_luma,filigree,5),.014,h,4)
    h=g.mad(broad,g.mad(scree,.36,.11,7),h,3)
    h=g.mad(striae,.33,h,2)
    h=g.mad(indurated,.054,h,2)
    h=g.mad(crush,-.163,h,2)
    g.bump(g.mad(path,-.028,h,2),1.,1)
    g.link(g.mad(grain,.35,.635,2,True),g.bs.inputs['Roughness'])
    return g.mat

def stone():
    g=Clay('Broken chalk and flint')
    p=g.add('NewGeometry',8).outputs['Position']
    r=g.add('ObjectInfo',7).outputs['Random']
    n=g.add('ValToRGB',5)
    cr=n.color_ramp
    lo,hi=cr.elements
    lo.color=(.114,.074,.048,1)
    hi.color=(.68,.545,.385,1)
    cr.elements.new(.31).color=(.268,.182,.104,1)
    cr.elements.new(.77).color=(.457,.325,.199,1)
    g.link(r,n.inputs[0])
    grain=g.perlin(p,11,3,5).outputs[0]
    h=g.math('ADD',.54,grain,4)
    g.link(g.vec('SCALE',n.outputs[0],h,2),g.bs.inputs['Base Color'])
    g.link(g.math('ADD',.54,g.math('MULTIPLY',grain,.45,3),2),g.bs.inputs['Roughness'])
    g.bump(grain,.021,1)
    return g.mat


def chips_material():
    g=Clay('Weather rind')
    r=g.add('ObjectInfo',6).outputs['Random']
    n=g.add('ValToRGB',4)
    cm=n.color_ramp
    a,b=cm.elements
    a.color=(.058,.041,.031,1)
    b.color=(.709,.591,.441,1)
    cm.elements.new(.14).color=(.122,.091,.071,1)
    cm.elements.new(.67).color=(.344,.268,.192,1)
    cm.elements.new(.80).color=(.451,.322,.212,1)
    g.link(r,n.inputs[0])
    geom=g.add('NewGeometry',7)
    h=g.perlin(geom.outputs['Position'],6.7,2.,5).outputs[0]
    g.link(g.vec('SCALE',n.outputs[0],g.mad(h,.84,.56,3),2),g.bs.inputs['Base Color'])
    g.link(g.mad(r,.29,.593,2),g.bs.inputs['Roughness'])
    return g.mat
