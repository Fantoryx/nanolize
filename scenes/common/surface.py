"""Final surface work for the terrace. Operate upstream of the existing BSDFs.

The UVs of the tailoring are cut in metres. Where they aren't available, use
the existing rest position controls of the actors. Never project dirt or
fabric from world space onto moving objects.
"""
import re
import time
from collections import defaultdict
import bpy


def _wire(t, dest, src):
    if isinstance(src, bpy.types.NodeSocket):
        t.links.new(src, dest)
    else:
        dest.default_value = src


class _Layer:
    def __init__(self, mat, bsdf):
        self.mat = mat
        self.tree = mat.node_tree
        self.b = bsdf
        self.old_nodes = list(self.tree.nodes)
        self.inputs = bsdf.inputs
        self.label = 'Terrace'
        self.count = 0
        self.nodes = []
        self.values = {}

    def n(self, kind, label='', *sources):
        n = self.tree.nodes.new('ShaderNode' + kind)
        self.nodes.append(n)
        n.label = self.label + ' · ' + (label or kind)
        n.location = (self.b.location.x - 1400 + 212 * (self.count % 6),
                      self.b.location.y - 1200 - 360 * (self.count // 6))
        n.hide = True
        self.count += 1
        for dest, src in zip(n.inputs, sources):
            _wire(self.tree, dest, src)
        return n

    def get(self, name='Base Color'):
        i = self.inputs[name]
        if i.is_linked:
            return i.links[0].from_socket
        x = i.default_value
        return tuple(x) if hasattr(x,'__len__') else x

    def put(self, val, name='Base Color'):
        # Commit input replacements together after preparing the subgraph.
        self.values[name] = val

    def commit(self):
        for name, val in self.values.items():
            _wire(self.tree, self.inputs[name], val)

    def math(self, op, *args, clamp=False):
        n = self.n('Math', op, *args)
        n.operation = op
        n.use_clamp = clamp
        return n.outputs[0]

    def mult(self, a, b):
        return self.math('MULTIPLY', a, b)

    def mad(self, a, b, c, clamp=False):
        return self.math('MULTIPLY_ADD', a, b, c, clamp=clamp)

    def vec(self, op, *args):
        n = self.n('VectorMath', op, *args)
        n.operation = op
        return n.outputs[1 if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT') else 0]

    def xyz(self, v):
        return self.n('SeparateXYZ', 'Components', v).outputs

    def coord(self, name='Object'):
        return self.n('TexCoord', name).outputs[name]

    def noise(self, v, scale, detail=2, rough=.57):
        n = self.n('TexNoise', 'Fibre or mineral', v)
        for key, x in [('Scale', scale),('Detail',detail),('Roughness',rough)]:
            n.inputs[key].default_value = x
        return n.outputs['Fac']

    def ramp(self, f, a, b, low=0., high=1.):
        n = self.n('MapRange', 'Falloff', f,a,b,low,high)
        n.clamp = True
        n.interpolation_type = 'SMOOTHSTEP'
        return n.outputs[0]

    def mix(self, f, a, b, mode='MIX'):
        n = self.n('MixRGB', mode, f,a,b)
        n.blend_type = mode
        return n.outputs[0]

    def dye(self, a, b, amount=1.):
        return self.mix(amount, a, b, 'MULTIPLY')

    def bump(self, height, depth_mm, strength=.6):
        n = self.n('Bump', 'Relief')
        n.inputs['Strength'].default_value = strength
        n.inputs['Distance'].default_value = depth_mm * .001
        _wire(self.tree, n.inputs['Height'], height)
        if self.inputs['Normal'].is_linked:
            _wire(self.tree, n.inputs['Normal'], self.get('Normal'))
        self.put(n.outputs['Normal'], 'Normal')

    def attr(self, name, out='Vector'):
        for n in self.old_nodes:
            if n.type == 'ATTRIBUTE' and n.attribute_name == name:
                return n.outputs[out]
        return None

    def picture(self, image, uv, width, offset=None):
        v = self.vec('MULTIPLY', uv, (1/width,)*3)
        if offset:
            v = self.vec('ADD', v, offset)
        n = self.n('TexImage', image.name, v)
        n.image = image
        return n.outputs[0]


def _photo(name, key='color'):
    """Scalar data only. Never change the interpretation of a cast member's image."""
    import assets
    path = assets.path(name, key)
    for im in bpy.data.images:
        if im.filepath == path and im.colorspace_settings.name == 'Non-Color':
            return im
    im = bpy.data.images.load(path, check_existing=False)
    im.colorspace_settings.name = 'Non-Color'
    return im


def _cloth_height():
    """One repeat, about half a metre. Crushed folds taper to fine offshoots.

    Bake the height and cavity fields on the CPU. Sampling them costs just
    one filtered fetch even under a raking key. The non-repeating folds, seams
    and prints still come from each individual costume.
    """
    import numpy as np
    name = 'Terrace · cotton folds'
    if name in bpy.data.images:
        return bpy.data.images[name]
    rng = np.random.default_rng(72741)
    n = 1024
    relief = np.zeros((n,n),np.float32)
    def stroke(x,y,t,w,r,amp,bend):
        c,s = np.cos(t),np.sin(t)
        dx,dy = int(abs(c)*r+abs(s)*w*6+2),int(abs(s)*r+abs(c)*w*6+2)
        u,v = np.ogrid[-dy:dy+1,-dx:dx+1]
        a,b = (v*c+u*s)/r,(u*c-v*s)/w
        b = (b-bend*(a*a-.23))/(1.08-.52*np.minimum(1.,a*a))
        tip = np.square(np.maximum(1-a*a,0))
        # A narrow valley with one higher bank, as on a laundered sleeve.
        shape = .57*np.exp(-.78*(b-1.7)**2) + .19*np.exp(-.64*(b+1.84)**2) - np.exp(-1.28*b*b)
        relief[(y+u)%n,(x+v)%n] += amp*tip*shape
    for count, length, width, strength in [(77,112,6.7,.26),(250,56,3.7,.13),(472,25,1.8,.056)]:
        for _ in range(count):
            x,y = rng.integers(n,size=2)
            t = rng.normal(0,.43)+rng.choice([0,np.pi/2,np.pi,3*np.pi/2],p=[.3,.25,.25,.2])
            w,r = width*rng.uniform(.58,1.5),length*rng.uniform(.38,1.3)
            amp = strength*rng.uniform(.33,1.18)
            bend = rng.uniform(-2.4,2.4)
            stroke(x,y,t,w,r,amp,bend)
            if rng.random() < .43:
                stroke(round(x+r*.53*np.cos(t)),round(y+r*.53*np.sin(t)),
                       t+rng.choice([-1.,1.])*.34,w*.61,r*.62,amp*.66,-bend*.71)
    pixels = np.ones((n,n,4),np.float32)
    pixels[:,:,0] = .5+relief
    pixels[:,:,1] = np.maximum(-relief,0)*1.84
    pixels[:,:,2] = np.maximum(relief,0)*2.
    im = bpy.data.images.new(name,width=n,height=n,alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.clip(pixels,0,1).ravel())
    im.update()
    im.pack()
    return im


def apply():
    """Improve the materials of the set that is in the scene."""
    _run()



def _metric_uv(g, obs):
    """Require an actual dressmaking UV, or use deformer-stable local space."""
    uvsets = [set(x.name for x in o.data.uv_layers) for o in obs if o.type == 'MESH']
    layers = set.intersection(*uvsets) if uvsets else set()
    for name in sorted(layers):
        if re.search('metric|warp|BALD_grain', name, re.I):
            uv = g.n('UVMap', 'Dressmaking pattern')
            uv.uv_map = name
            return uv.outputs[0]
    # The boy's shirt is striped in a 3D rest pattern.
    pos = g.attr('BOY_grain')
    if pos is None:
        pos = g.attr('rest_position')
    if pos is None:
        return None
    across = g.vec('DOT_PRODUCT', pos, (1., .57, 0.))
    up = g.vec('DOT_PRODUCT', pos, (.08, -.17, 1.))
    return g.n('CombineXYZ', 'Cloth panel', across, up).outputs[0]


def _textiles(g, obs, who):
    uv = _metric_uv(g, obs)
    if uv is None:
        return False
    g.label = 'Laundered fabric'
    linen = who in ('GREEN', 'CHECK', 'TEAL')
    trouser = bool(re.search('trouser|denim|jean|sailcloth|pinstripe|pant', g.mat.name, re.I))
    # Distinct repeats, tight knitted ridges on the lighter jersey.
    width = dict(BOY=.359, GREEN=.49, CHECK=.521, TEAL=.431, BALD=.562).get(who,.45)
    bias = sum(ord(c) for c in g.mat.name)
    field = g.picture(_cloth_height(), uv, width, ((bias%47)/47., (bias%67)/67., 0.))
    wrinkle, low, high = g.xyz(field)
    # Old dye leaves the high fibres first. Slightly fuller colour in the trough.
    faded = g.dye(g.get(), g.mad(low,-.47,1.))
    faded = g.dye(faded, g.mad(high,.353,1.))
    if linen:
        # Coupled optical density and relief across the printed motifs.
        yarn = g.picture(_photo('rough_linen','disp'),uv,.245)
        faded = g.dye(faded, g.mad(yarn,.72,.64))
        wrinkle = g.mad(yarn,.046,wrinkle)
    # Keep the roll-off at glancing angles close to the dyed cloth, especially
    # on rust and gingham where a white rim makes the cloth look stiff.
    g.put(g.dye(faded, (.96,.967,.97,1.)))
    g.put(g.mad(low,.112,g.get('Roughness'),True), 'Roughness')
    g.put(g.mult(g.get('Specular IOR Level'),.79), 'Specular IOR Level')
    g.put(g.mad(g.get('Sheen Weight'),.8,.057), 'Sheen Weight')
    g.put(g.mix(.39, (1.,.95,.9,1.),faded), 'Sheen Tint')
    g.bump(wrinkle, 3.4 if trouser else (3.2 if linen else 2.18), .75)


def _skin(g, obs, who):
    rest = g.attr('rest_position')
    masks = g.attr('hk_mask1', 'Color')
    fine = g.attr('hk_mask2', 'Color')
    if rest is None or masks is None or fine is None:
        return False
    g.label = 'Skin undertones'
    oil, flush, wet = g.xyz(masks)
    crease = g.xyz(fine)[0]
    # Work over the individual, painted complexions. Cool flecks between
    # groups of capillaries break up long unbroken highlights. No world noise.
    pigment = g.noise(rest, 87., 3,.6)
    pores = g.noise(rest, 344., 2,.61)
    mottling = g.mad(pores,.53,g.mult(.47,pigment))
    tone = {'TEAL':(.958,.886,.851,1.), 'BOY':(.986,1.016,1.035,1.),
            'GREEN':(.979,.971,.946,1.)}.get(who,(1.012,.992,.982,1.))
    base = g.dye(g.get(),tone)
    # Raised, warm knuckles, fine shadowing in the joint creases.
    base = g.dye(base,(1.024,.894,.875,1.),flush)
    base = g.dye(base,(.836,.72,.67,1.),crease)
    base = g.dye(base, g.mix(g.ramp(mottling,.29,.71),(.982,.940,.933,1.),(1.018,1.045,1.048,1.)))
    # Preserve the dorsal skin texture. The palm next to it
    # is free of that stronger pigmentation. Leave both nail masks alone.
    back = g.attr('TEAL_Dorsal')
    palms = next((n.image and n.outputs[0] for n in g.old_nodes
                  if n.type == 'TEX_IMAGE' and n.image and 'teal_palms' in n.image.name.lower()), None)
    if back is not None and palms is not None:
        dorsal = g.xyz(back)[2]
        pink, line, _ = g.xyz(palms)
        vein = g.mult(g.mad(pink,-4.12,.91,clamp=True),dorsal)
        knuckle = g.mult(g.mad(pink,1.44,-.32,clamp=True),dorsal)
        base = g.dye(base,(.949,.923,.914,1.),dorsal)
        base = g.dye(base,(.813,.973,1.03,1.),vein)
        base = g.dye(base,(1.018,.726,.685,1.),knuckle)
        base = g.dye(base,(.772,.649,.576,1.),g.mult(dorsal,line))
    g.put(base)
    # Restore broad diffuse detail under the delicate oil and wet lid masks.
    rough = g.mad(pores,.27,-.103)
    rough = g.mad(oil,-.025,rough)
    g.put(g.math('MAXIMUM',.092,g.math('ADD',g.get('Roughness'),rough)),'Roughness')
    g.put(g.mult(g.get('Specular IOR Level'),.91),'Specular IOR Level')
    g.put(g.mult(g.get('Subsurface Weight'),.89),'Subsurface Weight')
    # Fine peach fuzz catches low light. Leave the eyelids glossy.
    g.put(g.mad(wet,-.032,.038,True),'Sheen Weight')
    g.put((.99,.56,.39,1.),'Sheen Tint')
    g.put(.53,'Sheen Roughness')


def _eyes(g, obs, who):
    g.label = 'Inner eye'
    # Lift the middle of the iris under the brow. Keep the pupil and the
    # whites, and allow the sky to supply the glint on the original shell.
    col = g.get()
    value = g.n('RGBToBW','Iris',col).outputs[0]
    mid = g.mult(g.ramp(value,.009,.052),g.ramp(value,.41,.11))
    g.put(g.dye(col,g.mad(mid,.54 if who=='BOY' else .285,1.)))


def _nails(g, obs, who):
    g.label = 'Unpolished nail'
    # Keratin is satin when it hasn't been buffed. Keep the dirt round the
    # edges and remove only the plastic-like second reflection.
    g.put(g.mad(g.get('Roughness'),.78,.14), 'Roughness')
    g.put(g.mult(g.get('Coat Weight'),.52),'Coat Weight')

def _hair(g, obs, who):
    g.label = 'Sun lightening'
    h = g.n('HairInfo','Follicle')
    # Do not touch eyebrows, lashes, vellus or the silver sides of the old head.
    if not g.inputs['Melanin'].enabled:
        return False
    root = g.ramp(h.outputs['Intercept'], .56, .012)
    change = g.mad(h.outputs['Random'],.052,-.026)
    if who == 'BOY':
        # Both the combed mass and the looser foreground locks.
        change = g.mad(root,.041,g.math('ADD',change,-.002))
    elif who == 'GREEN':
        change = g.mad(root,.057,g.math('ADD',change,.013))
    else:
        change = g.mad(root,.074,g.math('ADD',change,-.024))
    g.put(g.math('ADD',g.get('Melanin'),change,clamp=True),'Melanin')
    g.put(g.mad(h.outputs['Random'],.086,g.math('ADD',g.get('Roughness'),-.058)), 'Roughness')
    g.put(g.mad(h.outputs['Intercept'],.14,.34),'Radial Roughness')


def _pavement(g, obs, who):
    g.label = 'Firing and use'
    pos = g.coord()
    age = g.attr('ROOF_age')
    if age is None:
        return False
    edge, traffic, damp = g.xyz(age)
    fired = g.attr('ROOF_firing','Color')
    # Make the existing firing lots more legible. Colour travels in runs
    # across the roof, while the high points of individual tiles are rubbed.
    cloud = g.noise(pos, .63, 3)
    burnt = g.ramp(cloud,.28,.71)
    tint = g.mix(burnt, (.92,.891,.836,1.), (.798,.656,.6,1.))
    col = g.dye(g.get(),tint)
    if fired is not None:
        col = g.dye(col, g.ramp(fired,.132,.386,.76,1.125))
    path = g.ramp(traffic,.004,.32)
    silt = g.ramp(edge,-.71,.26)
    dust = g.mult(silt, g.ramp(cloud,.23,.74,.69,.099))
    col = g.dye(col,(.803,.755,.719,1.), dust)
    # Add short-range changes of sheen to the existing broad stain atlas.
    rough = g.mad(dust,.088,g.get('Roughness'))
    g.put(g.mad(path,-.066,rough,True),'Roughness')
    g.put(g.mad(path,.067,.36),'Specular IOR Level')
    g.put(col)


def _lime(g, obs, who):
    g.label = 'Chalk and old plaster'
    x,y,z = g.xyz(g.coord())
    u = g.math('ADD',x,y)
    v = g.mad(u,.103,z)
    # Drift the photographed run-off vertically as it follows the coping.
    # The original painted stains remain underneath, aligned to the joints.
    stain = g.picture(_photo('acg_surfaceimperfections003'),
                      g.n('CombineXYZ','Wall',u,v).outputs[0],1.96)
    cloud = g.noise(g.coord(),1.47,4)
    lost = g.mult(g.ramp(cloud,.343,.63,.27,.96),g.ramp(stain,.056,.341))
    shade = g.mix(g.ramp(cloud,.29,.69),(.93,.901,.869,1.),(1.095,1.093,1.055,1.))
    c = g.dye(g.get(),shade)
    g.put(g.dye(c,(.635,.592,.54,1.),lost))
    g.put(g.mad(lost,.067,g.get('Roughness'),True),'Roughness')


def _terra(g, obs, who):
    g.label = 'Terracotta planter'
    pos = g.coord()
    n = g.noise(pos,5.8,3)
    z = g.xyz(pos)[2]
    # The band toward the soil line is a little darker and less dusty.
    peak = g.ramp(z,.41,.504)
    damp = g.mult(peak,g.ramp(n,.53,.286))
    g.put(g.dye(g.dye(g.get(),(.91,.836,.77,1.)),(.64,.56,.519,1.),damp))
    g.put(g.mad(damp,-.104,g.get('Roughness'),True),'Roughness')


def _door(g, obs, who):
    field = g.attr('DOORS_field','Fac')
    if field is None:
        return False
    g.label = 'Oil paint and lime'
    # Respect the builder's exposed primer and wood. Couple colour and
    # sheen to the paint condition, even as the door goes from vertical to flat.
    flakes = next((n.outputs[0] for n in g.old_nodes
                   if n.type=='MAP_RANGE' and 'broken paint' in n.label.lower()),None)
    grime = next((n.outputs[0] for n in g.old_nodes
                   if n.type=='MAP_RANGE' and 'accumulated grime' in n.label.lower()),None)
    film = g.mad(flakes,-1.,1.) if flakes is not None else 1.
    pos = g.coord()
    n = g.noise(pos, 3.73, 3)
    haze = g.ramp(n,.326,.64)
    tint = {'blue':(.754,.773,.702,1.),'red':(.733,.984,1.06,1.),
            'yellow':(.918,.853,.755,1.)}
    tone = next((v for k,v in tint.items() if k in g.mat.name.lower()),(.91,.895,.86,1.))
    col = g.dye(g.get(),tone,film)
    # A fine chalky drag along the grain. Variation follows each rail's
    # own orientation. Shorter, brighter crests show through the matte film.
    uv = g.coord('UV')
    v = g.vec('MULTIPLY',uv,(.42,1.39,1.))
    scuff = g.picture(_photo('acg_surfaceimperfections014'),v,.69)
    powder = g.mult(film, g.ramp(scuff,.228,.481))
    powder = g.mult(powder,g.mad(haze,.82,.18))
    col = g.mix(g.mult(powder,.106), col, (.539,.431,.321,1.))
    col = g.dye(col,g.mad(haze,.24,.857))
    col = g.dye(col, g.mad(field,-.092,1.))
    if grime is not None:
        col = g.dye(col,g.mad(grime,-.206,1.))
    g.put(col)
    rough = g.mad(haze,.135,g.get('Roughness'))
    g.put(g.mad(powder,.097,rough,True),'Roughness')
    g.put(g.mad(haze,-.145,.474),'Specular IOR Level')


def _timber(g, obs, who):
    g.label = 'Damp ends and joints'
    pos = g.n('NewGeometry','Fixed wood').outputs['Position']
    z = g.xyz(pos)[2]
    # The bed was left out during the rains. Water wicks into timber nearest
    # the floor, high boards have bleached. Trestles are brought out for supper.
    wet = g.noise(g.vec('MULTIPLY',pos,(1.,1.,.51)),5.4,3)
    threshold = g.mad(wet,.202,-.101)
    low = g.ramp(g.math('ADD', z,threshold), .46 if who=='GARDEN' else .23, .026)
    wash = g.mix(g.ramp(wet,.302,.66),(.993,.997,.988,1.),(.825,.872,.937,1.))
    col = g.dye(g.get(),wash)
    if who == 'GARDEN':
        col = g.dye(col,(.612,.55,.481,1.),low)
    else:
        col = g.dye(col,(.716,.634,.562,1.),low)
    g.put(col)
    g.put(g.mad(low,-.096,g.get('Roughness'),True),'Roughness')


def _metal(g, obs, who):
    g.label = 'Handling'
    p = g.coord()
    if who=='GARDEN':
        z = g.xyz(g.n('NewGeometry','Bands').outputs['Position'])[2]
        wet = g.ramp(z,.54,.096)
        g.put(g.dye(g.get(),(.657,.488,.371,1.),g.mad(wet,.66,.21)))
        g.put(g.mad(wet,.124,g.get('Roughness'),True),'Roughness')
    else:
        # Small polished handles carry the print of a thumb. Roughness only.
        n = g.picture(_photo('acg_fingerprints009'),p,.148)
        n.node.projection = 'BOX'
        n.node.projection_blend = .19
        g.put(g.mad(n,.49,g.get('Roughness'),True),'Roughness')


def _board(g, obs, who):
    g.label = 'Oak in use'
    pos = g.coord()
    d = g.vec('LENGTH',pos)
    centre = g.ramp(d,.14,.063)
    wetgrain = g.noise(g.vec('MULTIPLY',pos,(1.,.62,1.)),29,3,.611)
    depth = g.ramp(wetgrain,.32,.637)
    # A slightly greyer, rougher middle, richer colour under the raised lip.
    oil = g.mix(centre,(.684,.575,.492,1.),(.927,.926,.923,1.))
    c = g.dye(g.get(), oil)
    c = g.dye(c, g.mad(depth,.291,.839))
    rough = g.mad(centre,.102,g.get('Roughness'))
    old = next((n.outputs[0] for n in g.old_nodes if n.type=='TEX_IMAGE' and
                n.image and 'marks_in_oak' in n.image.name.lower()),None)
    if old is not None:
        groove, lip, stain = g.xyz(old)
        c = g.dye(c,(.531,.412,.316,1.),groove)
        c = g.mix(g.mult(.371,lip),c,(.628,.423,.213,1.))
        rough = g.mad(groove,.132,rough)
    g.put(c)
    g.put(rough,'Roughness')


def _peel(g, obs, who):
    g.label = 'Autumn colour'
    # Stronger russet flecks against the gold. Do not project a mask from
    # the camera or from a different origin for each slice.
    small = next((n.outputs['Fac'] for n in g.old_nodes
                  if n.type=='TEX_NOISE' and 'mottling' in n.label.lower()), None)
    if small is None:
        return False
    depth = g.ramp(small,.276,.655)
    c = g.dye(g.get(),g.mix(depth,(.936,.892,.796,1.),(1.05,1.022,.937,1.)))
    g.put(c)
    g.put(g.mad(depth,.047,g.math('ADD',g.get('Roughness'),-.012)),'Roughness')

def _find(mat, obs):
    """Name families plus node attributes and the receiving geometry."""
    n = mat.name.lower()
    nodes = list(mat.node_tree.nodes) if mat.use_nodes and mat.node_tree else []
    attrs = {x.attribute_name for x in nodes if x.type == 'ATTRIBUTE'}
    owner = next(iter(obs)).name.split('_',1)[0].upper()
    part = mat.name.split('_',1)[0].upper()
    if part not in ('ROOF','GARDEN','DOORS','FRUIT','SUPPER','LIFE',
                    'TEAL','BOY','CHECK','GREEN','GUESTS','BALD'):
        part = owner
    hair = next((x for x in nodes if x.type=='BSDF_HAIR_PRINCIPLED'),None)
    if hair and part in ('TEAL','BOY','GREEN','CHECK') and re.search(r'\.hair\b|straw|sunlit.copper|sun.bleached.ends|temple.silk',n):
        return _hair, part, hair
    b = next((x for x in nodes if x.type=='BSDF_PRINCIPLED' and x.outputs[0].is_linked),None)
    if not b:
        return None
    fn = None
    textured = b.inputs['Base Color'].is_linked
    if 'hk_mask1' in attrs and 'hk_mask2' in attrs and re.search(r'[._ ]skin\b|complexion|epidermis',n):
        fn = _skin
    elif part in ('BOY','TEAL','CHECK','GREEN','BALD','GUESTS'):
        if re.search(r'eyeball|inner.eye|[._]iris\b',n) and textured and b.inputs['Transmission Weight'].default_value < .1:
            fn = _eyes
        elif re.search(r'\.nails\b|keratin|nail.plate',n) and textured:
            fn = _nails
        elif textured and re.search('cotton|gauze|denim|gingham|shirt|_print|woven|linen|wool.pants|casualsuit|blouse|_dress|pear.yellow',n):
            if not re.search('thread|cord|lace|stitch|button',n):
                fn = _textiles
    elif part == 'ROOF' and textured:
        if 'ROOF_age' in attrs and re.search('unglazed|floor.tile|paving|pavement',n):
            fn = _pavement
        elif re.search('limewash|stucco|plaster',n):
            fn = _lime
        elif re.search('fatto|planter|fired.clay',n):
            fn = _terra
    elif part == 'DOORS':
        if 'DOORS_field' in attrs and textured:
            fn = _door
        elif 'DOORS_arris' in attrs and textured:
            fn = _timber
        elif re.search('brass|antique',n):
            fn = _metal
    elif part == 'GARDEN' and textured:
        if 'saw_tone' in attrs or ('edge' in attrs and 'to_outlet' in attrs):
            fn = _timber
        elif re.search('iron|zinc|_bloom|galvan',n):
            fn = _metal
    elif part == 'LIFE' and re.search('buffed.brass|spun.brass|cobalt|_spout',n):
        fn = _metal
    elif part == 'FRUIT' and textured:
        if re.search('oiled.oak|board.top|cutting.surface',n):
            fn = _board
        elif re.search('sun.cheek|pear.skin|blush',n):
            fn = _peel
    return (fn,part,b) if fn else None


def _run():
    start = time.monotonic()
    owners = defaultdict(set)
    for ob in bpy.context.scene.objects:
        if ob.type in {'MESH','CURVE','SURFACE','CURVES'}:
            for slot in ob.material_slots:
                if slot.material:
                    owners[slot.material].add(ob)
    todo = defaultdict(list)
    skipped = []
    for m,obs in owners.items():
        try:
            match = _find(m,obs)
            if match:
                fn, part, b = match
                todo[fn].append((m,obs,part,b))
            else:
                skipped.append(m.name)
        except Exception as ex:
            skipped.append(m.name)
            print('SURFACE lookup',m.name,str(ex))
    for fn, items in todo.items():
        reached = set()
        used = 0
        try:
            for mat, obs, part, b in items:
                try:
                    g = _Layer(mat,b)
                    if fn(g,obs,part) is False:
                        skipped.append(mat.name)
                        continue
                    g.commit()
                    reached.update(obs)
                    used += 1
                except Exception as ex:
                    print('SURFACE skipped',mat.name,str(ex))
                    skipped.append(mat.name)
        except Exception as ex:
            print('SURFACE family',fn.__name__,str(ex))
        print('SURFACE',fn.__name__.strip('_'),len(reached),'objects,',used,'materials')
    print('SURFACE unmatched or deliberately preserved', ', '.join(sorted(skipped)))
    print('SURFACE elapsed %.3f s' % (time.monotonic()-start))
