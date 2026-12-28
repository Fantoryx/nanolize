"""Lacquer, rubber, oil and brushed flats for region_grip.

Textures are sampled in unscaled metric assembly space. The GRIP_wear
attribute follows the rims of pressings and the contact side of a tool.
"""
from pathlib import Path
import os
import bpy


def srgb(hexcol):
    def channel(c):
        x=int(c,16)/255
        return x/12.92 if x<.04045 else ((x+.055)/1.055)**2.4
    return tuple(channel(hexcol[i:i+2]) for i in range(0,6,2))+(1.,)

def scratches():
    def scored_alloy():
        # Nodes will substitute elongated mill marks if the map isn't available.
        return None
    def stock(name):
        import assets
        old=set(bpy.data.images)
        it=assets.info(name)
        picture=assets.image(it['files']['opacity'],'Non-Color')
        if picture not in old:picture.name='GRIP_drawn_alloy'
        return picture
    if (Path(os.environ['FILM_ROOT'])/'assets/supply/GRIP.json').exists() and os.environ.get('C2V_ASSETS_ALLOWED')=='1':
        import supplied
        return supplied.take('GRIP',stock,scored_alloy)
    return scored_alloy()


class Surface:
    def __init__(self,key,colour,met,rough,score):
        m=bpy.data.materials.new('GRIP_'+key)
        self.m=m
        m.diffuse_color=srgb(colour)
        m.use_nodes=True
        self.tree=m.node_tree
        self.grid={}
        p=self.tree.nodes.get('Principled BSDF')
        p.location=(1260,0)
        self.tree.nodes.get('Material Output').location=(1590,0)
        paint=key in ('enamel','deep','ivory','repair','mint','lacquer')
        turned=key in ('lapped','case','bright','satin','bronze','cr','copper')
        vec=self.node('TexCoord',-8,'Part coordinates').outputs['Object']
        # Same wear pattern across adjacent materials, different phase per object
        random=self.node('ObjectInfo',-8,'Tool register').outputs['Random']
        off=self.node('VectorMath',-7)
        off.operation='SCALE'
        off.inputs[0].default_value=(.14,.347,.071)
        self.plug(off.inputs['Scale'],random)
        loc=self.node('VectorMath',-6)
        loc.operation='ADD'
        self.plug(loc.inputs[0],vec)
        self.plug(loc.inputs[1],off.outputs[0])
        coord=loc.outputs[0]
        dirt=self.noise(coord,32,4,.65,-5,'Old oil')
        grit=self.noise(coord,1340,2,.59,-5,'Fine casting')
        if paint or turned:
            n=self.node('Attribute',-4,'Raised edges')
            n.attribute_name='GRIP_wear'
            edge=n.outputs['Fac']
            beach=self.noise(coord,215,4,.65,-5,'Bites')
            streak=self.score(coord,score)
            # Macro exposure works together with smaller irregularities.
            roughcast=self.sum([(dirt,.83),(beach,.55),(grit,.27)],-4)
            scuff=self.add(self.mul(streak,.19,-3),self.mul(edge,.244,-3),-2)
            wear=self.add(roughcast,scuff,-1)
            # Base ~.825, exposed radius ~1.07.
            wear=self.mul(wear,.734,-1)
            if paint:
                # Fading and chalking beside the cuts in the top coat.
                # Where the primer is gone a dark key line precedes the bare edge.
                chalk=self.ramp(dirt,.29,.75,.0,1.,-3)
                c=self.mix(chalk,self.tint(colour,.51),self.tint(colour,1.21),-2)
                c=self.mix(self.ramp(wear,.656,.79,0,.32,0),c,srgb('ACB0A0'),1)
                primer='765231' if key=='ivory' else 'A69571'
                c=self.mix(self.ramp(wear,.778,.789,0,1,0),c,srgb(primer),2)
                old=self.mix(self.ramp(beach,.42,.65,0,1,0),srgb('302B26'),srgb('80402A'),1)
                c=self.mix(self.ramp(wear,.806,.818,0,1,0),c,old,3)
                shine=self.ramp(wear,.869,.904,0,1,0)
                c=self.mix(shine,c,srgb('B1AB9F'),4)
                metall=self.ramp(wear,.834,.898,met,.85,2)
                roughn=self.sum([(beach,.15),(dirt,.34),(streak,.27),(grit,.11),
                            (self.ramp(wear,.75,.84,0,1,0),.18),(shine,-.31)],1,bias=rough-.28)
                if key=='lacquer':
                    # Unbroken baked clear coat remains on the curved arm
                    # pressing. Reflections scatter where it has been scuffed.
                    self.plug(p.inputs['Coat Weight'],self.ramp(wear,.664,.773,.96,0,1))
                    gloss=self.ramp(dirt,.37,.68,.092,.223,0)
                    self.plug(p.inputs['Coat Roughness'],self.add(gloss,self.mul(streak,.21,1),2))
                    p.inputs['Coat IOR'].default_value=1.54
                    self.bump(p,self.add(self.mul(grit,.18,0),self.ramp(wear,.78,.804,.8,.18,1),2),.00012,.46)
                else:
                    self.plug(p.inputs['Coat Weight'],self.ramp(wear,.614,.743,.18,0,1))
                    p.inputs['Coat Roughness'].default_value=.29
                    self.bump(p,self.add(self.mul(grit,.32,0),self.ramp(wear,.78,.804,.8,.18,1),2),.000158,.52)
            else:
                c=self.mix(self.ramp(dirt,.29,.73,0,1,-1),self.tint(colour,.46),self.tint(colour,1.19),0)
                c=self.mix(self.ramp(wear,.85,.93,0,.74,0),c,srgb('9F744F') if key=='bronze' else srgb('ACA295'),1)
                pit=self.ramp(beach,.625,.745,0,.8,1)
                c=self.mix(pit,c,srgb('3A2920'),2)
                metall=self.ramp(beach,.63,.741,met,.36,2)
                roughn=self.sum([(dirt,.33),(beach,.19),(streak,.29),(edge,-.056)],0,bias=rough-.21)
                if key=='cr':
                    # Wiping and handling leave the dark chrome less brilliant in patches.
                    c=self.mix(self.ramp(dirt,.56,.72,0,.51,0),c,srgb('50443B'),3)
                    roughn=self.add(roughn,self.mul(pit,.21,2),3)
                cut=self.add(self.mul(grit,.49,0),self.mul(streak,-.65,1),2)
                if key=='lapped':
                    # The flat is honed along the jaw, with narrow polished
                    # lands at its edges. Keep one cut direction over the mitres.
                    tangent=self.node('VectorTransform',3,'Long axis')
                    tangent.vector_type='VECTOR'
                    tangent.convert_from='OBJECT'
                    tangent.convert_to='WORLD'
                    tangent.inputs[0].default_value=(1.,0.,0.)
                    self.plug(p.inputs['Tangent'],tangent.outputs[0])
                    self.plug(p.inputs['Anisotropic'],.51)
                    v=self.node('VectorMath',-5,'Stone direction')
                    v.operation='MULTIPLY'
                    self.plug(v.inputs[0],coord)
                    v.inputs[1].default_value=(99,1220,104)
                    hone=self.noise(v.outputs[0],1.,2,.56,-4,'Honing lines')
                    roughn=self.add(roughn,self.ramp(hone,.27,.71,-.04,.116,1),2)
                    stopped=self.ramp(edge,.25,.89,1.,0.,1)
                    roughn=self.add(roughn,self.mul(stopped,.17,2),3)
                    c=self.mix(self.mul(stopped,.58,2),c,srgb('4B4238'),3)
                    # Old manganese phosphate survives where the stone
                    # skipped over the pits. Patchy finish tames the sun
                    # streak without softening the turned flanks.
                    dull=self.ramp(self.sum([(dirt,.36),(beach,.52),(hone,.12)],0),.50,.585,0,1,1)
                    c=self.mix(self.mul(dull,.79,2),c,srgb('302A25'),3)
                    roughn=self.add(roughn,self.mul(dull,.185,2),3)
                    cut=self.add(cut,self.mul(hone,1.9,1),3)
                self.bump(p,cut,.000081,.42)
        else:
            c=self.mix(self.ramp(dirt,.29,.73,0,1,-1),self.tint(colour,.55),self.tint(colour,1.43),0)
            roughn=self.ramp(grit,.27,.78,rough-.13,rough+.13,-1)
            metall=met
            if key=='pad':
                dust=self.noise(coord,520,3,.58,-4,'Rubber pores')
                c=self.mix(self.ramp(dust,.56,.77,0,.67,-2),c,srgb('3A2D20'),1)
                mask=self.node('Attribute',-4,'Rubbed smooth')
                mask.attribute_name='GRIP_wear'
                wiped=self.sum([(mask.outputs['Fac'],.84),(dust,.48)],-3)
                w=self.ramp(wiped,.46,.879,0,1,-2)
                c=self.mix(w,c,srgb('A77450'),2)
                speck=self.ramp(grit,.56,.713,0,.66,-1)
                c=self.mix(self.mul(w,speck,1),c,srgb('D6C3A1'),3)
                roughn=self.add(roughn,self.mul(w,-.112,0),1)
                self.bump(p,self.sum([(grit,.53),(dust,.91),(speck,-.34)],0),.00023,.53)
            else:
                self.bump(p,grit,.00009,.49)
        self.plug(p.inputs['Base Color'],c)
        self.plug(p.inputs['Roughness'],roughn)
        self.plug(p.inputs['Metallic'],metall)

    def plug(self,input_socket,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,input_socket)
        else:input_socket.default_value=value

    def tint(self,col,a):
        return tuple(c*a for c in srgb(col)[:3])+(1.,)

    def node(self,kind,col,title=''):
        n=self.tree.nodes.new('ShaderNode'+kind)
        if title:n.label=title
        n.location=(col*250,-self.grid.get(col,0))
        self.grid[col]=self.grid.get(col,0)+(350 if kind in ('TexNoise','TexImage','MapRange') else 230)
        return n
    def mix(self,fac,a,b,x):
        n=self.node('MixRGB',x)
        for i,v in enumerate((fac,a,b)): self.plug(n.inputs[i],v)
        return n.outputs[0]
    def ramp(self,a,x0,x1,y0,y1,col):
        n=self.node('MapRange',col)
        for i,v in enumerate((a,x0,x1,y0,y1)):self.plug(n.inputs[i],v)
        return n.outputs[0]
    def add(self,a,b,col):
        n=self.node('Math',col); n.operation='ADD'
        self.plug(n.inputs[0],a); self.plug(n.inputs[1],b)
        return n.outputs[0]
    def mul(self,a,b,col):
        n=self.node('Math',col); n.operation='MULTIPLY'
        self.plug(n.inputs[0],a); self.plug(n.inputs[1],b)
        return n.outputs[0]
    def sum(self,pairs,col,bias=0):
        result=bias
        for a,b in pairs:
            n=self.node('Math',col)
            n.operation='MULTIPLY_ADD'
            self.plug(n.inputs[0],a); self.plug(n.inputs[1],b); self.plug(n.inputs[2],result)
            result=n.outputs[0]
        return result
    def noise(self,coords,scale,detail,rough,col,title):
        n=self.node('TexNoise',col,title)
        self.plug(n.inputs['Vector'],coords)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']
    def score(self,coords,img):
        n=self.node('VectorMath',-6,'Machining direction')
        n.operation='MULTIPLY'
        self.plug(n.inputs[0],coords)
        if img is not None:
            # CC0 scratch sheet is 2k, most scratches 1–2 texels wide.
            n.inputs[1].default_value=(3.65,3.65,3.65)
            tex=self.node('TexImage',-5,'Draw marks')
            tex.image=img
            tex.projection='BOX'
            tex.projection_blend=.23
            self.plug(tex.inputs[0],n.outputs[0])
            return tex.outputs['Color']
        n.inputs[1].default_value=(68,1720,1735)
        fac=self.noise(n.outputs[0],1,2,.52,-5,'Mill marks')
        return self.ramp(fac,.55,.82,0,.71,-5)
    def bump(self,p,h,scale,strength):
        n=self.node('Bump',4)
        n.inputs['Distance'].default_value=scale
        n.inputs['Strength'].default_value=strength
        self.plug(n.inputs['Height'],h)
        self.plug(p.inputs['Normal'],n.outputs['Normal'])
