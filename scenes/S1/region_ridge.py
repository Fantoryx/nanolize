"""Khufu, beds 1–198. One continuous stepped envelope in survey metres.

All four corners are bonded stones. A course owns its four quoins and four
infill runs, including the repairs and exposed hearts of robbed blocks.
Local axes on a run: +X along it (CCW in plan), +Y into the pyramid.
Scatter uses named transforms stored on points, no runtime Python.
"""
from os import environ as _film_env
import math
from math import pi, sin, cos
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

import base
if (_film_env["FILM_ROOT"] + "/kit") not in sys.path:
    sys.path.append((_film_env["FILM_ROOT"] + "/kit"))
import assets, supplied

# Keep seeds independent. Changes to talus should never change the bond.
SEED_LOTS = 21077
SEED_ARRIS = 8531
SEED_BEDS = 2025
SEED_COURSE = 88919
SEED_STONE = 325666
SEED_DAMAGE = 45851
SEED_ROCKFALL = 7799
SEED_STAIN = 19021
SEED_EYRIE = 1863
SEED_PORE = 16389
COURSES = base.COURSES[:198]
LIME = (.53, .38, .23)
SOUTH, EAST, NORTH, WEST = range(4)
N_ARRIS = 13
N_CUT = 54
N_COARSE = 36
N_CLEFT = 12
N_LAMINA = 8
N_CUP = 7
N_RILL = 30
N_RUST = N_CHALK = 9
N_POCKET = 80
N_DEEP = 14
N_SPLIT = 24
N_LOOSE = 60
N_LOST = 48
N_GROOVE = 17
N_SPALL = 72
N_CRUMBLED = 19
N_WEDGE = 22
N_DEBRIS = 34
N_PLAQUES = 16
KEEP_APART = 4.95
RINDS = (0,8,24,32,40)
FISSURES = (90,80)
PINS = (.189,.146,.133,.092,.081,.062,.051)
N_TWIG = 2

def name(s):
    return 'RIDGE_' + s

def mesh(col, label, verts, faces, material=None, smooth=False):
    me = bpy.data.meshes.new(name(label))
    me.from_pydata(verts, [], faces)
    me.update()
    if material:
        me.materials.append(material)
    if smooth:
        me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons),dtype=bool))
    ob = bpy.data.objects.new(me.name, me)
    col.objects.link(ob)
    return ob

def attribute(me, key, a, tp='FLOAT'):
    at = me.attributes.new(name(key), tp, 'POINT')
    a = np.asarray(a, dtype=np.int32 if tp=='INT' else np.float32)
    at.data.foreach_set('vector' if tp=='FLOAT_VECTOR' else 'value', a.ravel())

class Quarry:
    """Variant objects in a hidden child collection, at local unit scale."""
    def __init__(self, main):
        self.col = bpy.data.collections.new(name('Quarry'))
        main.children.link(self.col)
        self.col.hide_render = True
        self.col.hide_viewport = True
        self.forms = []
        self.bvh = {}
        self.field = []
    def form(self, tag, v, f, m, smooth=True, wear=None):
        k = len(self.forms)
        ob = mesh(self.col, '%03d_%s'%(k,tag), v, f, m, smooth)
        if wear is not None:
            attribute(ob.data,'scar',wear)
        self.forms.append(ob)
        return k
    def tree(self,k):
        if k not in self.bvh:
            me = self.forms[k].data
            self.bvh[k] = BVHTree.FromPolygons([v.co.copy() for v in me.vertices],
                                                [p.vertices[:] for p in me.polygons])
        return self.bvh[k]
    def place(self,k,xyz,dim,rot):
        self.field.append((k,xyz,dim,rot))
    def emit(self, main, label):
        idx,xyz,dim,rot = list(zip(*self.field))
        self.field.clear()
        ob = mesh(main,label,xyz,[])
        ng = bpy.data.node_groups.new(ob.name,'GeometryNodeTree')
        ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
        ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
        n = ng.nodes.new
        link = ng.links.new
        gi,go = n('NodeGroupInput'),n('NodeGroupOutput')
        lib = n('GeometryNodeCollectionInfo')
        lib.inputs['Collection'].default_value = self.col
        lib.inputs['Separate Children'].default_value = True
        lib.inputs['Reset Children'].default_value = True
        inst = n('GeometryNodeInstanceOnPoints')
        inst.inputs['Pick Instance'].default_value = True
        link(gi.outputs[0],inst.inputs['Points'])
        link(lib.outputs[0],inst.inputs['Instance'])
        link(inst.outputs[0],go.inputs[0])
        gi.location = -460,210
        lib.location = -460,40
        go.location = 330,220
        inst.location = 0,220
        for j,(key,port,values,tp) in enumerate([('bed','Instance Index',idx,'INT'),
                                                    ('dip','Rotation',rot,'FLOAT_VECTOR'),
                                                    ('span','Scale',dim,'FLOAT_VECTOR')]):
            attribute(ob.data,key,values,tp)
            att = n('GeometryNodeInputNamedAttribute')
            att.data_type = tp
            att.inputs['Name'].default_value = name(key)
            att.location = -460,-220-j*170
            link(att.outputs['Attribute'], inst.inputs[port])
        ob.modifiers.new(name('Lay stone'), 'NODES').node_group = ng
        return ob

# --------------------------------------------------------- Surface
def matte(label, rgb):
    m=bpy.data.materials.new(name(label))
    m.diffuse_color=(*rgb,1)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*rgb,1)
    b.inputs['Roughness'].default_value=.81
    b.inputs['Specular IOR Level'].default_value=.27
    return m

def sample_rock(rock):
    maps={}
    before=set(bpy.data.images)
    for key in ('color','disp','rough','ao'):
        im=assets.image(assets.path(rock,key), 'sRGB' if key=='color' else 'Non-Color')
        if im not in before:
            im.name=name(rock+'_'+key)
            if not im.packed_file:im.pack()
        maps[key]=im
    return maps

def procedural_rock():
    return {}

def quarry_lots(im,h,w,height,width):
    """Quarry beds vary along a run and over several courses. Store the
    index in the unused fourth channel of the mineral map. At a corner the
    face-local variation fades away, leaving only the common bed colour."""
    rng=np.random.default_rng(SEED_LOTS)
    along=np.arange(w)+.5
    u=(along/w-.5)*width
    start=0
    level=0.
    for i,lo,hi,r in COURSES:
        stop=round(h*hi/height)
        # Some thicker courses came from a harder, iron-bearing bed.
        level=.68*level+rng.normal(0.,.081)
        tint=.59+level+rng.normal(0.,.137)+.084*(hi-lo-.661)
        ramp=np.clip((r-np.abs(u)-.30)/2.13,0,1)
        for face in range(2):
            n=rng.integers(8,22)
            curve=np.interp(along,np.linspace(0,w,n),rng.normal(0.,.193,n))
            section=im[face*h+start:face*h+stop,:,:]
            # The N wind scours windward ledges and the side returns.
            # The lee retains more of its desert varnish. Ease across the
            # corner block itself and back to neutral up at the summit.
            weather=(.27 if face else -.214)*np.clip((122-hi)/35.,0.,1.)
            section[:,:,3]=tint+ramp*(curve*.73+weather)
            section[:,:,:3]*=ramp[None,:,None]
        start=stop

def deposits(eyrie):
    """RGB survey masks: dark washes, iron leaching, chalk and salts.
    Spacing in metres. Map lower half south/north and upper half east/west.
    Kept in a packed, area-filterable image so the little fingers of a stain
    also combine into broad sweeps of tone in the returning view."""
    rng=random.Random(SEED_STAIN)
    rr=rng.uniform
    w,h=2048,1280
    width,height=240.,base.SUMMIT_Z
    im=np.zeros((h*2,w,4),np.float32)
    def brush(face,chan,u0,u1,z0,z1,breadth,amount,irregularity=.5):
        j=max(0,math.floor(z0*h/height))
        k=min(h,math.ceil(z1*h/height))
        if k<=j:return
        i=max(0,math.floor((.5+(min(u0,u1)-breadth*3.7)/width)*w))
        l=min(w,math.ceil((.5+(max(u0,u1)+breadth*3.7)/width)*w))
        z=np.arange(j,k)[:,None]*height/h+.5*height/h
        u=(np.arange(i,l)[None,:]+.5)*width/w-width*.5
        f=np.clip((z-z0)/(z1-z0),0.,1.)
        center=u0+(u1-u0)*f
        phase=rr(-12,12)
        t=phase+f*rr(7,19)
        wave=np.sin(t)+.4*np.cos(t*2.66)+.27*np.sin(7*t)
        center+=irregularity*breadth*wave
        sd=(.16+.52*np.sin(f*pi)+.34*f)
        sd*=np.maximum(.33,1.+irregularity*(.4*np.sin(1.27*t)+.37*np.sin(4.19*t)))
        strength=np.clip(np.minimum(5*f,9-9*f),0,1)**.72
        profile=np.exp(-((u-center)/np.maximum(.054,sd*breadth))**2)
        part=im[face*h+j:face*h+k,i:l,chan]
        part[:]=1.-(1.-part)*(1.-amount*strength*profile)
    # Old rain and sand wash down from the upper edge of a ruptured bed.
    for i in range(N_RILL):
        side=i%2
        if i<8:
            origin=rr(113,134.7)
            u=(i//2-1.55)*5.4+rr(-1.4,1.2)
            length=rr(24,66)
        else:
            origin=rr(18,112)
            u=rr(-1,1)*(112-109*origin/base.P1_H)
            length=rr(13,58)
        end=origin-length
        slope=rr(-.078,.078)
        w0=rr(.95,3.75)
        drift=u+length*slope
        brush(side,0,drift,u,end,origin,w0*1.46,rr(.33,.66))
        for j in range(rng.randint(4,10)):
            gap=rr(-.88,.88)*w0
            brush(side,0,drift+gap+rr(-.56,.56),u+gap,end+rr(-.09,.42)*length,
                  origin+rr(-.17,.06)*length,w0*rr(.035,.35),rr(.24,.78),.32)
    for chan,n in ((1,N_RUST),(2,N_CHALK)):
        for i in range(n):
            side=i%2
            start=rr(111.,133.4) if i<4 else rr(45,94)
            sign=1-2*side
            edge=115.-109.*start/base.P1_H
            u=sign*rr(.12,.96)*edge if i<4 else sign*(edge-rr(.5,4))
            scale=rr(1.3,6.7)
            for j in range(rng.randint(4,14)):
                off=rr(-.51,.51)
                brush(side,chan,u+off,u+off+rr(-.11,.11),
                      start-rr(.34,1.2)*scale,start+rr(-.27,.1)*scale,rr(.06,.42),rr(.34,.9),.35)
    # Old whitewash at the empty perch.
    lip=COURSES[eyrie.i-1][2]
    for j in range(8):
        u=eyrie.u+rr(-.18,.18)
        brush(0,2,u+rr(-.033,.033),u,lip-rr(.47,2.7),lip+.14,rr(.02,.072),.84,.14)
    quarry_lots(im,h,w,height,width)
    np.clip(im,0.,1.,out=im)
    img=bpy.data.images.new(name('Water_paths'),width=w,height=h*2,alpha=True)
    img.alpha_mode='CHANNEL_PACKED'
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(im.ravel())
    img.update()
    img.pack()
    return img

def fossil_grain(field):
    """Pack the pitted skin between the larger shells. Build a continuous
    grain over the 1.5 m tile so erosion softens naturally under filtering.
    Dense pinholes break into networks on bands of softer material."""
    n=len(field)
    rng=np.random.default_rng(SEED_PORE+6143)
    def band(f):
        t=np.arange(n,dtype=np.float32)*f/n
        a=t.astype(np.int32)
        t-=a
        b=(a+1)%f
        t=t*t*(3-2*t)
        data=rng.standard_normal((f,f),dtype=np.float32)
        data=data[:,a]*(1.-t)+data[:,b]*t
        return data[a,:]*(1.-t[:,None])+data[b,:]*t[:,None]
    strength=np.clip(.56+band(8)*.52+band(15)*.267,.035,1.)
    relief=band(42)*.46+band(101)*.68+band(215)*.53+band(429)*.336
    relief+=rng.standard_normal((n,n),dtype=np.float32)*.26
    cavity=np.clip(-relief*.92-.33,0,1)
    peak=np.clip(relief*.72-.49,0,1)
    field[:,:,0]+=strength*(.136*relief-.14*cavity)
    field[:,:,1]=np.maximum(field[:,:,1],strength*cavity*.72)
    field[:,:,2]=np.maximum(field[:,:,2],strength*peak*.36)
    # Etched rims around the scabs of iron-grey outer crust. Low
    # frequencies govern the outlines, the finer shells interrupt them.
    # Add relief only over the friable remnants, leaving smooth centres.
    surface=band(9)*.606+band(21)*.419+band(59)*.322+band(126)*.214
    surface+=relief*.161
    shoulder=np.clip(1.-abs(surface-.378)*1.52,0.,1.)
    cuts=shoulder*np.clip(-relief*.88-.233,0.,1.)
    field[:,:,0]+=shoulder*(relief*.183-.16*cuts)
    field[:,:,3]=np.maximum(field[:,:,3],cuts*.83)
    field[:,:,2]=np.maximum(field[:,:,2],np.clip(peak*.534*shoulder,0.,1.))

def capillaries(field):
    """Desiccation cracks crossing the weathering crust. Draw the same
    broken centerline into relief, pale fractured rim and narrow dark core.
    The fourth mask channel also carries deep, coalescing fossil moulds."""
    n=len(field)
    rng=random.Random(SEED_PORE+709)
    rr=rng.uniform
    dark=field[:,:,3]
    def segment(x,y,s,t,w,k):
        ax,ay=s-x,t-y
        span=max(.0001,ax*ax+ay*ay)
        x0=max(0,int(min(x,s)-w*2-1))
        x1=min(n,int(max(x,s)+w*2+2))
        y0=max(0,int(min(y,t)-w*2-1))
        y1=min(n,int(max(y,t)+w*2+2))
        if x0>=x1 or y0>=y1:return
        u=np.arange(x0,x1)[None,:]-x
        v=np.arange(y0,y1)[:,None]-y
        f=np.clip((u*ax+v*ay)/span,0.,1.)
        d=np.sqrt((u-f*ax)**2+(v-f*ay)**2)/w
        patch=field[y0:y1,x0:x1]
        core=np.clip((1.25-d)*1.63,0,1)
        edge=np.clip(1.-np.abs(d-1.37)*2.3,0,1)
        patch[:,:,3]=np.maximum(patch[:,:,3],k*core)
        patch[:,:,2]=np.maximum(patch[:,:,2],edge*k*.31)
    def split(x,y,theta,width,length,branch=False):
        drift=theta
        dist=0
        while dist<length and 6<x<n-6 and 6<y<n-6:
            f=dist/length
            w=width*(1-f*.8 if branch else .34+.66*math.sin(pi*f)**.56)
            step=rr(2.7,10.7)
            if rng.random()<.13:
                drift=theta+rr(-.74,.74)
            ang=drift+rr(-.5,.5)
            u=x+cos(ang)*step
            v=y+sin(ang)*step
            segment(x,y,u,v,w*rr(.73,1.25),rr(.67,1.))
            if not branch and rng.random()<.065:
                split(x,y,drift+rng.choice((-1,1))*rr(.54,1.3),w*.74,rr(46,211),True)
            dist+=step
            x,y=u,v
    for _ in range(9):
        split(rr(96,n-96),rr(96,n-96),rr(-pi,pi),rr(1.03,2.80),rr(151,545))
    # The walls between nearby holes dissolve. Break the circumference so
    # the honeycomb follows the harder shell fragments already in the skin.
    for _ in range(13):
        start=rr(.17,2*pi)
        x,y=rr(90,n-90),rr(90,n-90)
        for j in range(rng.randrange(8,25)):
            radius=rr(2,19)
            px=int(x+rr(-45,45))
            py=int(y+rr(-45,45))
            h=math.ceil(radius*1.65)
            if not h<px<n-h or not h<py<n-h:break
            zone=field[py-h:py+h,px-h:px+h]
            q=np.arange(-h,h)/radius
            a=rr(-pi,pi)
            u=q[None,:]*cos(a)+q[:,None]*sin(a)
            v=q[None,:]*sin(a)-q[:,None]*cos(a)
            d=u*u+v*v*rr(.86,4.)+.78*(zone[:,:,0]-.50)
            d+=.14*np.sin(5*u+6*v)+.12*np.cos(9*u-4*v)
            core=np.clip(1.-d,0.,1.)**.61
            zone[:,:,3]=np.maximum(zone[:,:,3],core*rr(.42,.86))
            zone[:,:,0]-=.265*core
            rim=np.clip(1.-abs(d-1.18)*2.3,0,1)
            zone[:,:,2]=np.maximum(zone[:,:,2],rim*.61)
            zone[:,:,0]+=.13*rim
            length=rr(2,21)
            x+=length*cos(start)
            y+=length*sin(start)
    field[:,:,0]-=dark*.39

def fossils():
    """A 1.50 m patch of nummulitic limestone at 0.98 mm per texel.
    R is signed relief about .5, G a cavity, B the harder fossil rims.
    Shells and weathering occur in beds instead of across the entire surface."""
    rng=random.Random(SEED_PORE)
    gen=np.random.default_rng(SEED_PORE)
    rr=rng.uniform
    n=1536
    field=np.zeros((n,n,4),dtype=np.float32)
    field[:,:,0]=.50
    def cavity(x,y,a,ratio,az,lens=False,dim=1.):
        margin=math.ceil(a*1.48)
        x0=max(0,int(x)-margin)
        x1=min(n,int(x)+margin+1)
        y0=max(0,int(y)-margin)
        y1=min(n,int(y)+margin+1)
        if x0>=x1 or y0>=y1:return
        px=np.arange(x0,x1)[None,:]-x
        py=np.arange(y0,y1)[:,None]-y
        u=(px*cos(az)+py*sin(az))/a
        v=(py*cos(az)-px*sin(az))/(a*ratio)
        rad=u*u+v*v
        patch=field[y0:y1,x0:x1]
        if lens:
            # Exposed calcite, a bright lip and, on some, a shallow hollow.
            d=np.sqrt(rad)
            wall=np.clip(1.-np.abs(d-.90)*4.7,0.,1.)
            core=np.clip(1.-d*d,0.,1.)
            lam=.54+.43*np.cos(24*d)
            patch[:,:,0]+=dim*(wall*.16+core*.076*lam)
            patch[:,:,2]=np.maximum(patch[:,:,2],dim*(wall*.77+core*.58*lam))
            patch[:,:,1]+=dim*np.clip(1-np.abs(d-1.14)*6,0,1)*.19
        else:
            rad+=gen.uniform(-.15,.15,size=rad.shape)
            if a>5:
                rad+=.15*np.sin(5*u+3*v)+.12*np.cos(5*v-3*u)
            hollow=np.clip(1.-rad,0.,1.)**.52
            crest=np.clip(1.-np.abs(rad-1.18)*2.1,0.,1.)
            patch[:,:,0]+=dim*(crest*.066-hollow*.47)
            patch[:,:,1]=np.maximum(patch[:,:,1],dim*hollow)
            patch[:,:,2]=np.maximum(patch[:,:,2],dim*crest*.49)
    for j in range(18):
        x,y=rr(24,n-24),rr(24,n-24)
        radius=rr(36,143)
        for k in range(rng.randint(28,102)):
            a=1.13+rr(0,1)**3*rr(4,17)
            cavity(x+rng.gauss(0,radius),y+rng.gauss(0,radius*.73),a,
                   rr(.48,.94),rr(-pi,pi),False,rr(.65,1.0))
    for j in range(950):
        cavity(rr(4,n-4),rr(4,n-4),rr(1.,5.),rr(.36,1.),rr(-pi,pi),False,rr(.29,.84))
    for j in range(16):
        x,y=rr(24,n-24),rr(24,n-24)
        for k in range(rng.randint(5,21)):
            a=rr(3,12.5)
            cavity(x+rng.gauss(0,51),y+rng.gauss(0,63),a,
                   rr(.34,.98),rr(-pi,pi),True,rr(.58,1.))
    # Hair fractures die against small pockets in the crust.
    for i in range(15):
        x,y=rr(160,n-160),rr(160,n-160)
        az=rr(-pi,pi)
        count=rng.randint(24,108)
        width=rr(.67,2.9)
        for j in range(count):
            d=rr(2.5,5.5)
            ang=az+rr(-.63,.63)
            w=width*(.21+.79*sin(pi*j/count))
            for step in range(3):
                x+=d*cos(ang)/3
                y+=d*sin(ang)/3
                if 6<x<n-6 and 6<y<n-6:
                    cavity(x,y,w,.79,ang,dim=rr(.66,1.))
            az+=rr(-.25,.25)
    fossil_grain(field)
    capillaries(field)
    np.clip(field,0.,1.,out=field)
    im=bpy.data.images.new(name('Calcite_inclusions'),width=n,height=n,alpha=True)
    im.alpha_mode='CHANNEL_PACKED'
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(field.ravel())
    im.update()
    im.pack()
    return im

def stone_material(paths):
    if (Path(_film_env["FILM_ROOT"])/'assets/supply/RIDGE.json').exists():
        maps=supplied.take('RIDGE',sample_rock,procedural_rock)
    else:
        maps=procedural_rock()
    m=matte('Mokattam',LIME)
    nt=m.node_tree
    b=nt.nodes.get('Principled BSDF')
    b.location=1200,200
    nt.nodes.get('Material Output').location=1550,200
    link=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    def plug(inp,val):
        if hasattr(val,'node'): link(val,inp)
        else: inp.default_value=val
    def mathop(op,a,b,x,y,clamp=False):
        n=node('Math',x,y)
        n.operation=op
        n.use_clamp=clamp
        plug(n.inputs[0],a)
        plug(n.inputs[1],b)
        return n.outputs[0]
    def vec(op,a,b,x,y):
        n=node('VectorMath',x,y)
        n.operation=op
        plug(n.inputs[0],a)
        plug(n.inputs[1],b)
        return n.outputs[0]
    def mix(f,a,b,x,y,method='MIX'):
        n=node('MixRGB',x,y)
        n.blend_type=method
        for i,t in enumerate((f,a,b)): plug(n.inputs[i],t)
        return n.outputs[0]
    def noise(v,scale,detail,x,y):
        n=node('TexNoise',x,y)
        plug(n.inputs[0],v)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.61
        return n.outputs[0]
    pos=node('NewGeometry',-2300,400).outputs['Position']
    obj=node('ObjectInfo',-2300,830)
    rand=obj.outputs['Random']
    offset=vec('MULTIPLY',rand,(9.45,16.12,6.37),-2020,780)
    metres=assets._metric_object_coords(nt,-3190,-850)
    tex=vec('ADD',vec('MULTIPLY',metres,(1/1.5,)*3,-2020,370),offset,-1750,450)
    def rock_map(key,y,coords=tex):
        n=node('TexImage',-1470,y)
        n.image=maps[key]
        n.projection='BOX'
        n.projection_blend=.28
        link(coords,n.inputs['Vector'])
        return n.outputs[0]
    if maps:
        photo=rock_map('color',530)
        depth=rock_map('disp',100)
        rough=rock_map('rough',-310)
        occlusion=rock_map('ao',-1290)
    else:
        # Preserve the warm linear mean of the limestone even on a host
        # where the supply receipt is unavailable or the hashes differ.
        depth=noise(tex,5,5,-1610,250)
        rough=noise(tex,19,3,-1610,-305)
        photo=mix(1.,depth,(.555,.421,.278,1),-1310,534,'MULTIPLY')
        occlusion=None
    # Irregular honey-grey rind, dark low bed, creamy interior of broken stone.
    albedo=mix(1,photo,(2.04,2.11,2.23,1),-1060,590,'MULTIPLY')
    albedo=mix(.241,albedo,(.561,.447,.335,1),-840,590)
    # Old sun- and rain-blackened crust alternates with much paler, newly
    # exposed shell limestone. Tie efflorescence to gravity and the upper rim.
    def ramp(source,colours,x,y):
        n=node('ValToRGB',x,y)
        cr=n.color_ramp
        cr.interpolation='EASE'
        a,b=cr.elements
        for j,(f,c) in enumerate(colours):
            pt=a if j==0 else b if j==len(colours)-1 else cr.elements.new(f)
            pt.position=f
            pt.color=(*c,1)
        link(source,n.inputs[0])
        return n.outputs[0]
    def window(source,v0,v1,x,y):
        n=node('MapRange',x,y)
        n.clamp=True
        n.inputs['From Min'].default_value=v0
        n.inputs['From Max'].default_value=v1
        link(source,n.inputs[0])
        return n.outputs[0]
    tone=ramp(rand,[(0.,(.65,.565,.492)),(.095,(.725,.769,.823)),
                    (.24,(1.074,.892,.747)),(.46,(.905,.945,1.057)),
                    (.71,(1.15,1.129,1.09)),(.925,(1.29,1.37,1.448)),
                    (1.,(.72,.654,.59))],-1150,930)
    albedo=mix(1,albedo,tone,-500,650,'MULTIPLY')
    scar=node('Attribute',-800,260)
    scar.attribute_name=name('scar')
    new=scar.outputs['Fac']
    # Patches of old patina survive a spall. Break up the long exposed
    # lip of a joint and let clean calcite interrupt the honey colour.
    fracture=window(noise(tex,16.3,3,-1700,3250),.371,.691,-1380,3270)
    reveal=mathop('ADD',.18,mathop('MULTIPLY',fracture,1.14,-1010,3250),-770,3220)
    broken=mathop('MULTIPLY',new,reveal,-460,358,True)
    albedo=mix(broken,albedo,(.695,.593,.477,1),-200,650)
    # Exposed foliation in just the weaker beds. Poised on tooth-like
    # fossil remnants, the dark rind breaks to the paler interior.
    tc=node('TexCoord',-2100,-1680)
    fraction=node('SeparateXYZ',-1780,-1650)
    link(tc.outputs['Object'],fraction.inputs[0])
    low=mathop('MULTIPLY',
        mathop('SUBTRACT',-.24,fraction.outputs['Z'],-1480,-1640),3.85,-1230,-1640,True)
    damp=mix(low,(1.,1.,1.,1),(.61,.55,.50,1),-870,-1740)
    albedo=mix(1,albedo,damp,110,320,'MULTIPLY')
    bedding=noise(vec('MULTIPLY',tex,(3.,3.,62.),-1380,-2180),1,4,-1130,-2150)
    veins=mathop('ADD',mathop('MULTIPLY',bedding,.72,-885,-2120),.63,-655,-2110)
    strength=noise(tex,4.7,4,-1550,-2670)
    strength=mathop('ADD',mathop('MULTIPLY',strength,4.88,-1200,-2650),-1.965,-930,-2570,True)
    albedo=mix(strength,albedo,veins,350,330,'MULTIPLY')
    maps['pores']=fossils()
    # Calcareous inclusions differ in size between beds. Sample the same
    # fine-grain field from alternating ends of the natural stratum.
    spread=mathop('FRACT',mathop('MULTIPLY',rand,13.46,-2900,-2600),0,-2700,-2600)
    scale=mathop('ADD',.813,mathop('MULTIPLY',spread,.436,-2490,-2600),-2270,-2600)
    flip=mathop('GREATER_THAN',rand,.55,-2580,-2880)
    flip=mix(flip,(1,1,1,1),(-1,-1,1,1),-2360,-2870)
    bedding_axes=vec('MULTIPLY',tex,vec('MULTIPLY',scale,flip,-2110,-2780),-1770,-1120)
    pores=rock_map('pores',-840,bedding_axes)
    grain=node('SeparateXYZ',-1020,-1090)
    link(pores,grain.inputs[0])
    relief,pore,lentil=grain.outputs
    bite=mathop('MULTIPLY',pore,strength,-630,-1310)
    albedo=mix(bite,albedo,(.112,.076,.056,1),520,360,'MULTIPLY')
    albedo=mix(lentil,albedo,(.697,.588,.454,1),735,370)
    # Lay a continuous layer of wash over the dressed blocks. Use local
    # metric axes for lithology, fixed world axes for gravity and drainage.
    sep=node('SeparateXYZ',-4000,1750)
    link(pos,sep.inputs[0])
    xx,yy,zz=sep.outputs
    ax=mathop('ABSOLUTE',xx,0,-3760,1900)
    ay=mathop('ABSOLUTE',yy,0,-3760,1670)
    east=mathop('GREATER_THAN',ax,ay,-3460,1850)
    xy=mathop('ADD',xx,mathop('MULTIPLY',mathop('SUBTRACT',yy,xx,-3720,1450),east,-3230,1630),-3020,1650)
    v=mathop('ADD',mathop('MULTIPLY',zz,.49995/base.SUMMIT_Z,-3200,1300),
             mathop('MULTIPLY',east,.5,-3190,2100),-2860,1950)
    u=mathop('ADD',.5,mathop('MULTIPLY',xy,1/240,-2820,1600),-2610,1600)
    comb=node('CombineXYZ',-2390,1900)
    link(u,comb.inputs['X'])
    link(v,comb.inputs['Y'])
    wash=node('TexImage',-2080,1900)
    wash.image=paths
    wash.extension='EXTEND'
    link(comb.outputs[0],wash.inputs[0])
    out=node('SeparateXYZ',-1720,1900)
    link(wash.outputs[0],out.inputs[0])
    stain,rust,chalk=out.outputs
    shade=mix(wash.outputs['Alpha'],(.61,.553,.50,1),(1.48,1.56,1.645,1),-1420,1980)
    albedo=mix(1,albedo,shade,-335,833,'MULTIPLY')
    # Channels weather at different rates inside one broad scar.
    channel=noise(vec('MULTIPLY',pos,(.39,.39,.051),-1740,1180),1,3,-1450,1170)
    tone=mathop('ADD',.568,mathop('MULTIPLY',channel,1.02,-1110,1140),-820,1150)
    albedo=mix(1,albedo,tone,-120,1060,'MULTIPLY')
    run=noise(vec('MULTIPLY',pos,(4.1,4.1,.39),-1600,2490),1,4,-1290,2490)
    ru=mathop('MULTIPLY',run,1.64,-720,2420)
    valley=mathop('MULTIPLY',stain,ru,-620,1910)
    albedo=mix(valley,albedo,(.576,.502,.478,1),120,1110,'MULTIPLY')
    albedo=mix(mathop('MULTIPLY',rust,ru,-440,2180),albedo,(.835,.587,.422,1),330,1210,'MULTIPLY')
    salt=mathop('MULTIPLY',chalk,ru,-220,2530)
    dust=mathop('MULTIPLY',relief,.58,10,2650)
    scale=window(mathop('ADD',dust,salt,206,2540),.627,1.042,397,2690)
    bloom=mathop('MULTIPLY',scale,mathop('MULTIPLY',salt,2.2,160,2120,True),588,2520)
    albedo=mix(mathop('MULTIPLY',bloom,.68,373,2400),albedo,(.69,.625,.517,1),540,1230)
    # The tops can have a very dark skin, with a pale scoured edge. Aged
    # skins and clean work lie next to one another at the same height.
    skin=window(noise(vec('MULTIPLY',pos,(1.17,1.17,2.03),-3400,3130),1.,4,-3200,3070),
                .459,.686,-2940,3010)
    sides=node('SeparateXYZ',-2900,3530)
    geo=node('NewGeometry',-3210,3690)
    link(geo.outputs['Normal'],sides.inputs[0])
    steep=window(sides.outputs['Z'],.828,.21,-2570,3520)
    natural=mathop('SUBTRACT',1.,new,-2550,2870,True)
    # Patches of a harder, greyer crust flake away in adjoining plates.
    # Follow through from the top around the end of the same block.
    patch=mathop('ADD',mathop('MULTIPLY',skin,.594,-2520,3270),
                 mathop('MULTIPLY',fracture,.39,-2070,3270),-1810,3200)
    roughness=mathop('MULTIPLY',pore,.343,-1800,2920)
    patch=mathop('ADD',patch,roughness,-1330,2990)
    rind=mathop('MULTIPLY',patch,natural,-910,2920,True)
    colour=ramp(rind,[(0.,(1.18,1.232,1.26)),(.381,(1.168,1.187,1.197)),
                      (.495,(.569,.579,.623)),(.75,(.383,.427,.523)),(1.,(.254,.277,.33))],-550,2950)
    albedo=mix(1.,albedo,colour,330,1610,'MULTIPLY')
    # A crust just beneath a dusty sill retains lines of solubles.
    strands=noise(vec('MULTIPLY',pos,(15.,15.,.89),-2390,4300),1.,3,-2110,4220)
    thin=window(strands,.56,.70,-1790,4180)
    cluster=window(run,.446,.65,-1040,3070)
    edge=window(fraction.outputs['Z'],-.41,.426,-1670,3720)
    veil=mathop('MULTIPLY',edge,steep,-1200,3780)
    fingers=mathop('MULTIPLY',thin,veil,-610,3730)
    deposit=mathop('MULTIPLY',fingers,cluster,-310,3600)
    albedo=mix(mathop('MULTIPLY',deposit,.69,-36,3520),albedo,(.74,.647,.505,1),651,1710)
    # Photographic cavities remain legible even where sand has planed
    # away much of the high surface relief.
    if occlusion is not None:
        dark=window(occlusion,.835,.454,587,2010)
        albedo=mix(dark,albedo,(.242,.214,.187,1),875,1400,'MULTIPLY')
    broken_zone=mathop('ADD',.36,mathop('MULTIPLY',strength,.782,-613,-1430),-493,-1118)
    open_cut=mathop('MULTIPLY',pores.node.outputs['Alpha'],broken_zone,-280,-1180,True)
    albedo=mix(open_cut,albedo,(.057,.039,.028,1),1010,820,'MULTIPLY')
    # The rain-hardened crust survives in patches on the outside shoulder
    # of a stone. A newer break right through it has a pale, thinner rim.
    lip_x=mathop('ABSOLUTE',fraction.outputs['X'],0,-1230,-3560)
    lip_y=mathop('MULTIPLY',fraction.outputs['Y'],-1.,-1230,-3770)
    dist=mathop('MAXIMUM',lip_x,lip_y,-1020,-3650)
    crest=mathop('ADD',dist,mathop('MULTIPLY',fracture,.129,-830,-3830),-600,-3570)
    top=window(fraction.outputs['Z'],.315,.482,-970,-4110)
    case=mathop('MULTIPLY',window(crest,.401,.552,-397,-3680),top,-160,-3830)
    remnant=mathop('MULTIPLY',natural,case,50,-3590)
    survive=mathop('MULTIPLY',remnant,
                mathop('ADD',.272,mathop('MULTIPLY',skin,.937,-425,-4220),-186,-4180),260,-3720,True)
    albedo=mix(survive,albedo,(.493,.525,.584,1),1040,1605,'MULTIPLY')
    # The last beds share the warmer quarry lot visible on the large
    # summit stones. Preserve variations within this upper stratum.
    lot=window(zz,base.SUMMIT_Z-13.,base.SUMMIT_Z-.3,702,2460)
    honey=mathop('MULTIPLY',lot,.281,966,2290)
    albedo=mix(honey,albedo,(.581,.341,.163,1),1110,1960)
    # Limit the reflectance of fresh lime. A bright mineral grain, pale
    # quarry bed and salt wash can coincide without becoming chalk white.
    tail=vec('MAXIMUM',vec('SUBTRACT',albedo,(.529,)*3,1350,1470),(0,)*3,1560,1480)
    soft=vec('DIVIDE',vec('MULTIPLY',tail,(.334,)*3,1750,1510),
             vec('ADD',tail,(.334,)*3,1760,1280),1960,1510)
    albedo=vec('ADD',vec('MINIMUM',albedo,(.529,)*3,1570,1100),soft,2180,1440)
    link(albedo,b.inputs['Base Color'])
    b.location=2440,200
    nt.nodes.get('Material Output').location=2790,200
    r=mathop('ADD',.45,mathop('MULTIPLY',rough,.34,-720,-300),-430,-480)
    link(mathop('ADD',r,mathop('MULTIPLY',strength,.146,-335,-1640),195,-560,True),b.inputs['Roughness'])
    fine=noise(pos,133,3,-1130,-3300)
    body=mathop('ADD',depth,mathop('MULTIPLY',fine,.103,-705,-3100),-210,-200)
    body=mathop('ADD',body,mathop('MULTIPLY',bedding,.089,-358,-2320),45,-210)
    body=mathop('ADD',body,mathop('MULTIPLY',relief,.479,-480,-930),410,-225)
    bump=node('Bump',810,-300)
    bump.inputs['Distance'].default_value=.025
    # Pores open preferentially in the coarse dark beds. The fine pale
    # limestone shows a more compact broken face and much less relief.
    grade=window(rand,.846,.371,55,-845)
    amplitude=mathop('ADD',.262,mathop('MULTIPLY',grade,.312,307,-833),540,-811)
    amplitude=mathop('ADD',amplitude,mathop('MULTIPLY',strength,.158,483,-1218),744,-1044)
    link(amplitude,bump.inputs['Strength'])
    link(body,bump.inputs['Height'])
    link(bump.outputs[0],b.inputs['Normal'])
    return m

# --------------------------------------------------------- Quarry
_GRIDS={}
def grid(nx,ny,nz):
    """Closed quad grid, edge vertices shared by each pair of sides."""
    counts=(nx,ny,nz)
    if counts not in _GRIDS:
        vertices={}
        faces=[]
        for i in range(3):
            j,k=(i+1)%3,(i+2)%3
            for c in (0, counts[i]):
                a=np.zeros((counts[j]+1,counts[k]+1),np.int32)
                for u in range(counts[j]+1):
                    for v in range(counts[k]+1):
                        key=[0,0,0]
                        key[i],key[j],key[k]=c,u,v
                        a[u,v]=vertices.setdefault(tuple(key),len(vertices))
                        if u and v:
                            q=(a[u-1,v-1],a[u,v-1],a[u,v],a[u-1,v])
                            faces.append(q if c else q[::-1])
        p=np.array(list(vertices),float)/counts-.5
        _GRIDS[counts]=(p,faces)
    return _GRIDS[counts]

def cloud(unit, rate, gen):
    """Continuous value noise in stone metres, shared across edges."""
    t=unit*rate
    frac=t-np.floor(t)
    tab=gen.standard_normal((31,31,31))
    i,j,k=np.floor(t).astype(np.int32).T
    x,y,z=(frac*frac*(3-2*frac)).T
    def plane(a):
        def line(b):
            return tab[i,b,a]*(1-x)+tab[i+1,b,a]*x
        return line(j)*(1-y)+line(j+1)*y
    return plane(k)*(1-z)+plane(k+1)*z

def shell_breaks(seed,p,scar,weather,crust,age,half):
    """Shear the upper outer lip. A broad shallow flake may end abruptly
    against a hard seam, with two or three smaller removals in its edge.
    Use the same solid for the return. Positions here are stone metres."""
    rng=random.Random(seed+88301)
    rr=rng.uniform
    # Direction along wall, positive out. On the quoins the right-hand end
    # of a south block is the exposed leading edge of the east wall.
    edges=[(1,-1,.62),(0,1,.66),(0,-1,.66)]
    bias=rr(-.18,.18)
    for j,(axis,s,limit) in enumerate(edges):
        if rng.random() > (.94,.91,.54)[j]:continue
        along=p[:,1-axis].copy()
        lip=p[:,axis]*s
        up=p[:,2]
        loc=rr(-.51,.52) if j==0 else rr(-.58,-.132)
        span=rr(.193,.718)
        height=rr(.019,.134)*(.45+age*.61+bias)
        reach=rr(.58,2.07)*height
        if half and s==-half and axis==0:
            # Keep the meeting faces of the crack. Small secondary chips
            # are fitted to each bank once both stones have settled.
            continue
        strength=rr(.31,.83)
        rise=rr(-.45,.54)
        # A shear plane across the lip bounded by short, oblique fractures.
        loss=np.zeros(len(p))
        pieces=rng.randint(2,5)
        for k in range(pieces):
            center=loc+rr(-.88,.84)*span if k else loc
            radius=span*rr(.14,.50) if k else span
            dz=height*rr(.31,1.17) if k else height
            inset=reach*rr(.52,1.29) if k else reach
            coord=(along-center)/radius
            clip=np.maximum(coord*rr(.79,1.42),-coord*rr(.68,1.21))
            shelf=np.minimum(1+rise*coord,rr(1.52,2.97)*(1.-clip))
            shelf+=weather*.133+crust*.063
            removed=dz*shelf-((limit-lip)*dz/inset+.355-up)
            loss=np.maximum(loss,removed/(.355+limit*dz/inset))
        p*=1-np.minimum(loss,.30)[:,None]
        scar[:]=np.maximum(scar,strength*np.clip(19.*loss,0.,1.))
    # Some ends have lost an entire wedge diagonally across both faces.
    if not half and rng.random()<.44:
        c=rr(.47,1.47)
        h=rr(.079,.61)
        dist=.66+c*.62+h*.355
        bite=rr(.136,.395)
        q=p[:,0]-c*p[:,1]+h*p[:,2]
        d=np.maximum(q-dist+bite+.020*weather+.008*crust,0.)
        p*=1.-(d/np.maximum(q,.34))[:,None]
        scar[:]=np.maximum(scar,rr(.36,.82)*np.clip(d*13.,0.,1.))

def shear_plane(rng,y,z):
    """One fault surface, sampled by both independently weathered banks.
    Step across two weaker laminae. A kink in plan becomes a deep notch."""
    rr=rng.uniform
    shift=rr(-.074,.074)
    along=rr(-.45,.45)
    dip=rr(-.15,.15)
    t=y+.082*z
    j=rr(-.28,.041)
    def walk(n,a):
        pts=[rr(-a,a) for _ in range(n)]
        return np.interp(t,np.linspace(-.6,.6,n),pts)
    delta=walk(10,.032)+walk(28,.010)
    step=rr(.014,.036)*np.clip((t-j)*16.,-1.,1.)
    rel=np.clip((z-.09)*3.,0.,1.)
    return (shift+along*y+dip*z+(.24+.76*rel)*(delta+step)+
            .005*np.sin(23*z+7*y)+.003*np.cos(39*z-19*y))

def dress_stone(seed, res, mode='plain', half=0):
    """Fit irregular arrises and cleavage planes first. Softer, exposed beds
    are eaten into under the lip. Use the cuts to reveal pale inner stone.
    Sizes in this solver are metres. Instances stretch the finished piece."""
    fault_rng=random.Random(seed+5693)
    # The seam alone is shared. Weathering of the two halves is independent.
    if half>0:seed+=80051
    rng=random.Random(seed)
    rr=rng.uniform
    prng=np.random.default_rng(seed)
    p0,f=grid(*res)
    p=p0.copy()
    p+=prng.uniform(-.235,.235,p.shape)/res*(np.abs(p)<.4999)
    p+=.092*np.sin(p*2*pi)                 # gather vertices near edges
    sizes=np.array([1.32,1.24,.71])
    p*=sizes
    raw=p.copy()
    side=np.sign(p)
    broad=cloud(p,(1.9,1.9,2.7),prng)
    weather=cloud(p,(6.5,7.6,8.1),prng)
    layers=cloud(p,(3.4,3.8,23),prng)
    crust=cloud(p,(19,19,24),prng)
    tooth=prng.uniform(-1,1,len(p))
    # Some are still relatively sound ashlars, others just the hard crust
    # over a softer bed. Millimetre bevels swell out around the weak seams.
    age=rr(.30,1.20)
    if mode=='spall':age=rr(.90,1.22)
    radius=np.clip(rr(.022,.069)*age*(1+broad*.61+weather*.42),.009,.134)[:,None]
    core=side*np.minimum(np.abs(p),sizes/2-radius)
    delta=p-core
    p=core+delta*radius/np.maximum(1.e-8,np.linalg.norm(delta,axis=1)[:,None])
    scar=np.zeros(len(p))
    # Plane of a quarried corner or of a sheared-off slab. Project radially,
    # yielding broad flat facets and a broken strip of fresher colour.
    for j in range(rng.randint(6,14)):
        axes=rng.sample(range(3),2)
        n=np.zeros(3)
        n[axes[0]]=rr(.43,1.4)*rng.choice((-1,1))
        n[axes[1]]=rr(.48,1.5)*rng.choice((-1,1))
        n[3-sum(axes)]=rr(-.64,.64)
        n/=np.linalg.norm(n)
        clip=rr(.021,.18)*age
        if j==0:
            n=np.array([rr(-.58,.58),-rr(.28,1.),rr(.4,1.)])
            n/=np.linalg.norm(n)
            if mode=='spall':clip=rr(.127,.276)
        t=np.sum(n*p,axis=1)
        gap=np.maximum(0,t-np.sum(abs(n)*sizes*.5)+clip+weather*.018+crust*.008)
        scar=np.maximum(scar,np.minimum(.67,gap*10))
        p*=1.-(gap/np.maximum(.19,t))[:,None]
    x,y,z=raw.T
    top=np.clip(2*z/.71,0,1)
    front=np.clip(-2*y/1.24,0,1)
    # Successive shallow shell-like spalls leave an irregular break on the lip.
    for j in range(rng.randint(2,7) if age>.68 else rng.randint(1,3)):
        sx=rr(-.64,.64)
        rx=rr(.042,.23)
        ry=rr(.045,.18)
        u=(x-sx)/rx
        cut=(z-.355+rr(-.024,.038))/ry
        v=(y+.62+rr(-.024,.038))/ry
        cup=np.clip(1-u*u-v*v-cut*cut+.16*crust,0,1)**.6
        p[:,1]+=cup*ry*rr(.25,.53)
        p[:,2]-=cup*ry*rr(.17,.67)
        scar=np.maximum(scar,.8*cup)
    # A recess behind the head, honeycombed by rainwater at a bedding line.
    if mode=='groove' or rng.random()<.52:
        trough=rr(-.23,.12)+broad*.024+weather*.019
        d=rr(.055,.145) if mode!='groove' else .219
        arc=np.maximum(0,1-((z-trough)/rr(.092,.28))**2-.88*((x-rr(-.38,.38))/.69)**2+crust*.11)
        arc=arc**.51*front
        p[:,1]+=d*arc
        scar=np.maximum(scar,.84*arc)
    if rng.random()<.42:
        split=rr(-.28,.23)+broad*.035+weather*.019
        joint=np.clip(1-np.abs((z-split)/rr(.02,.082)),0,1)*front
        p[:,1]+=joint*rr(.031,.088)
        scar-=joint*.47
    # Pits also occur in nested clusters on the weathered top surfaces.
    for j in range(rng.randrange(3)):
        a,b=rr(-.6,.6),rr(-.57,-.16)
        sx,sy=rr(.028,.163),rr(.04,.126)
        hollow=((x-a)/sx)**2+((y-b)/sy)**2
        depression=np.clip(1-hollow+.33*crust,0,1)**.68*top
        p[:,2]-=depression*rr(.021,.073)
        scar+=.24*np.clip(1-np.abs(hollow-1.2),0,1)*top-depression*.4
    # Tighter and sharper on the beds than on a gnawed edge.
    if res[0]>=20:
        shell_breaks(seed,p,scar,weather,crust,age,half)
    gnaw=np.clip(.38+.47*weather+.46*layers,.085,1.3)
    relief=(broad*.011+weather*.008+crust*.005+tooth*.003)*age
    relief+=gnaw*(layers*.011*front+crust*.0045+tooth*.0022)
    p+=relief[:,None]*(p/sizes*2)
    # Reproject along the unbroken stone's original rays. Vertices cannot
    # overtake a neighbour around the very narrow ledges of the gouges.
    k=np.sum(raw*p,axis=1)/np.sum(raw*raw,axis=1)
    p=raw*np.clip(k,.49,1.041)[:,None]/sizes
    if half:
        # The positive and negative half use the same irregular cleaving
        # plane in rock space. The smaller part has settled a little.
        x,y,z=p.T
        p[:,2]-=max(0,half)*rr(.019,.071)
        plane=shear_plane(fault_rng,y,z)
        w=np.minimum(.992,.5-x*half*np.where(x*half<0,.992,1.))
        # Water opens the top of a fissure in short pockets. Keep a real
        # slot at depth, and the aged, irregular crust between the pockets.
        opening=np.full(len(z),.008)
        for j in range(5):
            u=(y-rr(-.48,.25))/rr(.032,.155)
            height=(.47-z)/rr(.051,.27)
            mouth=np.clip(1.-u*u-height*height+.169*crust,0.,1.)
            opening=np.maximum(opening,.008+rr(.009,.026)*mouth**.69)
        p[:,0]=half*.50*(1-w)+w*(plane+half*(opening+.0035*np.clip(crust,-1,1)))
        pale=np.clip((opening-.012)*24+.06+.26*weather,0.,.72)
        scar=np.maximum(scar,np.clip(12*w-10.6,0,1)*pale)
    return p,f,np.clip(scar,-.74,.78)

def broken_rind(ob,seed):
    """The crust immediately above a washed-out ledge honeycombs. Carve a
    patch of linked holes in the projecting rind, leaving the rest intact.
    Work in a patch on the front face so the cuts can vary into dark grain
    on its underside without displacing the top surface or any joint."""
    import bmesh
    rng=random.Random(seed)
    rr=rng.uniform
    x0,z0=rr(-.225,.225),rr(.08,.31)
    slope=rr(-.33,.31)
    def region(p):
        x,y,z=p
        return ((x-x0)/.267)**2+((z-z0-slope*(x-x0))/.183)**2 if y<-.21 and abs(x)<.442 and z<.442 else 8.
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    layer=bm.verts.layers.float[name('scar')]
    selected=[e for e in bm.edges if all(region(v.co)<1.29 for v in e.verts)]
    if not selected:
        bm.free()
        return
    bmesh.ops.subdivide_edges(bm,edges=selected,cuts=3,use_grid_fill=True)
    # Weathering dissolves the weak particles between inclusions first.
    spots=[]
    for n in range(28):
        x=rr(-.216,.216)
        z=rng.gauss(0,.052)+slope*x
        w=rr(.009,.046)
        spots.append((x+x0,z+z0,w,w*rr(1.,2.46),w*rr(.53,1.43)))
    v=[v for v in bm.verts if region(v.co)<1.0]
    if v:
        x,y,z=np.array([tuple(a.co) for a in v]).T
        h=np.zeros(len(v))
        for cx,cz,rx,rz,h0 in spots:
            u=(x-cx)/rx
            t=(z-cz)/rz
            h=np.maximum(h,h0*np.clip(1.-u*u-t*t,0.,1.)**.62)
        for p,depth in zip(v,h):
            w=min(1.,3.4*(1.-region(p.co)))
            p.co.y+=w*(depth+rr(-.0037,.0042))
            p[layer]=max(-.56,min(.72,p[layer]+w*(rr(-.18,.13)-depth*11.3)))
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

def weathered_beds(q,m):
    """Two modes visible in the oblique photographs. A hard stratum splits
    across its bedding, or projects as an intact eave over a soft pocket."""
    for j in range(N_LAMINA):
        seed=SEED_BEDS+j*89
        rng=random.Random(seed)
        slope=rng.uniform(-.139,.126)
        dip=rng.uniform(-.094,.093)
        z0=rng.uniform(-.13,.14)
        a,b,c=[],[],[]
        for side in (-1,1):
            p,f,scar=dress_stone(seed+side,(27,24,12))
            x,y,z=p.T
            slip=rng.uniform(-.033,.033)
            p[:,1]+=slip
            # A wavy bedding break crossing the entire stone.
            seam=z0+slope*x+dip*y+.017*np.sin(12*x-8*y)
            inn=.50-side*z*np.where(side*z<0,.954,1.)
            p[:,2]=side*.50*(1-inn)+inn*(seam+side*.012)
            scar=np.maximum(scar,.48*np.clip(8*inn-7,0,1))
            base_i=len(a)
            b.extend([tuple(base_i+i for i in face) for face in f])
            a.extend(p)
            c.extend(scar)
        k=q.form('Laminated',a,b,m,True,c)
        q.forms[k].data.set_sharp_from_angle(angle=math.radians(40))
    for j in range(N_CUP):
        seed=SEED_BEDS+65537+j*83
        rng=random.Random(seed)
        rr=rng.uniform
        p,f,scar=dress_stone(seed,(39,22,33))
        x,y,z=p.T
        fault=cloud(p,(3.,0.,5.),np.random.default_rng(seed))
        cup=np.zeros(len(p))
        for l in range(rng.randint(2,4)):
            sx,sz=rr(.17,.49),rr(.19,.47)
            u=(x-rr(-.44,.44))/sx
            v=(z-rr(-.22,.12))/sz
            d=u*u+v*v+fault*.17+np.sin(z*36+x*19)*.11
            bite=np.clip(1.12-d,0,1)**.84
            cup=np.maximum(cup,rr(.18,.32)*bite)
        front=(.5-y)*np.clip(2.27-4.29*np.abs(x),0,1)
        p[:,1]+=cup*front
        scar=np.maximum(scar,np.clip(cup*front*3.77,0,.83))
        k=q.form('Hollowed',p,f,m,True,scar)
        broken_rind(q.forms[k],seed)
        q.forms[k].data.set_sharp_from_angle(angle=math.radians(41))

def weathered_key(b,k):
    """The most eroded patches occur around surviving hollows and joints."""
    if b.corner or b.state or not b.near or k>=N_CUT:
        return k
    # Adjacent damage in scarps: two on the approach, one under the hook.
    i,u=b.i,b.u
    scars=((EAST,196,-2.13),(EAST,191,-5.67),(EAST,186,2.36),(SOUTH,180,-3.6))
    severe=any(b.side==s and ((i-j)/2.8)**2+((u-v)/2.92)**2<1 for s,j,v in scars)
    rng=random.Random(SEED_BEDS+125077*i+int((u+150)*481)+b.side)
    if rng.random()<( .48 if severe else .129 if i>165 else .068 ):
        j=N_CUT+N_COARSE+N_CLEFT
        if rng.random()<.57:
            return j+rng.randrange(N_LAMINA)
        return j+N_LAMINA+rng.randrange(N_CUP)
    return k


def solution_cups(ob, seed, centers):
    """Rework the most visible deep pockets in cloven stones. The mouths
    cut across one another and preserve a narrow ring of exposed carbonate.
    Subdivide locally so their curved shadow edges resolve in the dive."""
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    rng=random.Random(seed)
    rr=rng.uniform
    layer=bm.verts.layers.float[name('scar')]
    for x,y,z,rx,ry,d in centers:
        def radius(p):
            return ((p.x-x)/rx)**2+((p.y-y)/ry)**2
        edges=[e for e in bm.edges if all(v.co.z>z-.125 and radius(v.co)<3.92 for v in e.verts)]
        if not edges:continue
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=4,use_grid_fill=True)
        # Secondary blebs of dissolution around a main solution hollow.
        cups=[(0.,0.,.89,.84,d),(-.36,.27,.59,.741,d*.79),(.21,-.58,.59,.61,d*.87),(.52,-.76,.21,.35,d*.65)]
        for j in range(14):
            a=2*pi*(j+rr(-.25,.25))/14
            t=rr(.62,1.24)
            cups.append((t*cos(a),t*sin(a),rr(.135,.42),rr(.11,.365),d*rr(.09,.61)))
        for vert in bm.verts:
            p=vert.co
            if p.z<z-.126 or radius(p)>2.8:continue
            u=(p.x-x)/rx
            v=(p.y-y)/ry
            w=max(0.,min(1.,(2.43-u*u-v*v)/.96))
            w=w*w*(3.-2.*w)
            ub=u+.057*sin(12*v+2*u)+.041*cos(7*u+7*v)
            vb=v+.054*cos(12*u-8*v)+.07*sin(6*u-2*v)
            shift=max([0.]+[h*max(0.,1-((ub-a)/r)**2-((vb-b)/s)**2)**.69 for a,b,r,s,h in cups])
            p.z+=w*(z-p.z-shift+.0075*sin(3*u+v)+rr(-.0046,.0046))
            lip=max(0.,1-abs(shift-.014)/.014)
            vert[layer]=min(.67,vert[layer]+w*(lip*.31-shift*3.))
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

def fault_rind(ob,seed,cuts):
    """Nested solution hollows at the mouth of a through-going crack.
    Refine just the two exposed upper banks. All cuts retreat from the
    cleavage plane, keeping the rock on either side independent."""
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    layer=bm.verts.layers.float[name('scar')]
    rng=random.Random(seed+79812)
    rr=rng.uniform
    def banks():
        p=[v for v in bm.verts if v.co.z>.343 and v.co.y<.244]
        x,y,z=np.array([tuple(v.co) for v in p]).T
        dist=x-shear_plane(random.Random(seed+5693),y,z)
        return {v:d for v,d in zip(p,dist) if abs(d)<.082}
    reach=banks()
    edges=[e for e in bm.edges if all(v in reach for v in e.verts)]
    bmesh.ops.subdivide_edges(bm,edges=edges,cuts=cuts,use_grid_fill=True)
    for side in (-1,1):
        bank=[(v,abs(d)) for v,d in banks().items() if side*d>0.]
        if not bank:continue
        d,y,z=np.array([(dist,v.co.y,v.co.z) for v,dist in bank]).T
        gain=np.clip((.082-d)*26,0,1)*np.clip((z-.343)*13,0,1)*np.clip((.244-y)*16,0,1)
        loss=np.zeros(len(z))
        for i in range(6):
            cy=rr(-.45,.17)
            cz=rr(.402,.481)
            for j in range(7):
                rad=rr(.008,.024)
                u=(y-cy+rr(-.048,.048))/(rad*rr(.52,1.65))
                v=(z-cz+rr(-.035,.035))/rr(.016,.063)
                loss=np.maximum(loss,rad*np.clip(1.-u*u-v*v,0,1)**.52)
        # Tighter at the root, with lobes at alternate shoulders. Distort
        # both lips relative to their shared cleavage. An old crack has
        # sheltered dark surfaces between the pale chips at its mouth.
        pin=np.clip((.029-y)*7.3,0.,1.)
        pin=np.maximum(pin,np.exp(-((y-.143)*39)**2))
        close=(.16+.565*pin)*np.maximum(d-.009,0.)
        flake=np.exp(-((y+.173*side-.019)*27)**2-((z-.452)*23)**2)
        for j,((v,_),w) in enumerate(zip(bank,gain)):
            ds=.83*loss[j]+rr(-.0006,.0029)+.025*flake[j]
            v.co.x+=side*w*(ds-close[j])
            v.co.z-=w*(ds*.75+rr(-.0042,.0064))
            v[layer]=min(.73,v[layer]*(1.-.39*w)+w*(rr(-.373,.209)+loss[j]*12.))
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

def cut_blocks(q,m):
    for j in range(N_CUT+N_COARSE+N_CLEFT):
        coarse=N_CUT<=j<N_CUT+N_COARSE
        split=j>=N_CUT+N_COARSE
        mode=('spall' if j%8==0 else 'groove' if j%11==0 else 'plain')
        res=(13,12,8) if coarse else (23,28,18) if split else (38,33,20)
        v,f,w=dress_stone(SEED_STONE+j*451,res,mode,-1 if split else 0)
        if split:
            vt,ft,wt=dress_stone(SEED_STONE+j*451,res,mode,1)
            f=f+[(a+len(v),b+len(v),c+len(v),d+len(v)) for a,b,c,d in ft]
            v=np.vstack((v,vt))
            w=np.hstack((w,wt))
        k=q.form('Cloven' if split else ('Backing' if coarse else 'Ledge')+'_'+mode,v,f,m,True,w)
        if not coarse and not split and j in RINDS:
            broken_rind(q.forms[k],SEED_BEDS+4277+j*71)
        if split and j-N_CUT-N_COARSE in (1,6,9):
            fault_rind(q.forms[k],SEED_STONE+j*451,2 if j-N_CUT-N_COARSE==9 else 1)
        if split and j-N_CUT-N_COARSE==9:
            solution_cups(q.forms[k], SEED_BEDS+441, [(-.181,-.168,.487,.074,.108,.047)])
        q.forms[k].data.set_sharp_from_angle(angle=math.radians(34 if split else 38))
    weathered_beds(q,m)

# --------------------------------------------------------- Bond and support
def world(side, u, depth, z):
    return ((u,-depth,z),(depth,u,z),(-u,depth,z),(-depth,-u,z))[side]

class Block:
    """The survey and the broken stone share this transform. u is measured
    CCW along the outside face, radially outward positive, z up."""
    __slots__=('i','side','u','r','w','d','corner','near','action','state',
               'key','loc','size','rot','matrix','inverse')
    def __init__(self,i,side,u,r,w,d,corner):
        self.i,self.side,self.u,self.r,self.w,self.d=i,side,u,r,w,d
        self.corner=corner
        dist=COURSES[i-1][3]-(u if side==SOUTH else -u if side==EAST else -200)
        self.near=(dist<15 or i>=156 or (i>112 and side==EAST))
        self.action=((dist<7.9 and 36<i<184) or (side in (SOUTH,EAST) and 181<i<198))
        self.state=''
        self.matrix=None
    def lay(self,q,key,lo,hi,dip,twist,skew):
        self.key=key
        self.loc=world(self.side,self.u,self.r-self.d/2,(lo+hi)/2)
        self.size=(self.w,self.d,hi-lo)
        self.rot=(dip,twist,self.side*pi/2+skew)
        q.place(self.key,self.loc,self.size,self.rot)
    def land(self,q,x,y):
        """Contact on the actual tessellated top. x from centre, y from lip."""
        if self.matrix is None:
            self.matrix=Matrix.LocRotScale(Vector(self.loc),Euler(self.rot),Vector(self.size))
            self.inverse=self.matrix.inverted()
        ray=self.inverse @ Vector(world(self.side,self.u+x,self.r-y,self.loc[2]+1.))
        vec=self.inverse.to_3x3() @ Vector((0,0,-1))
        p,n,_,_=q.tree(self.key).ray_cast(ray,vec)
        if p is None: return None
        n=(self.inverse.to_3x3().transposed() @ n).normalized()
        if n.z<.67 or p.z<.30:return None
        return self.matrix @ p,n

def hollow(u,r):
    """Shallow loss of the middle of the face, tapering to the last beds."""
    return .91*max(0,(r-base.RIDGE_R)/(base.P1_BASE/2-base.RIDGE_R))**1.38*(1.-(u/r)**2)**2

# On the two oblique edges, the masonry survives in runs separated by
# short scars. Most lose a hand's breadth. The NE notch starts at bed 104
# (79.08 m on the fitted survey). Its depth here is an estimate.
def edge_losses():
    rng=random.Random(SEED_ARRIS)
    rr=rng.uniform
    values=np.zeros((len(COURSES)+1,4))
    for side in (EAST,NORTH,WEST):
        for i in range(2,192):
            if rng.random()<.151:
                values[i,side]=rr(.08,.32)
        for j in range(N_ARRIS):
            i=rng.randint(9,184)
            reach=rng.randint(1,4)
            loss=rr(.225,.738)
            for k in range(-reach,reach+1):
                values[i+k,side]=max(values[i+k,side],loss*rr(.64,1.08)*(1-abs(k)/(reach+1)))
    values[104:111,EAST]=(.52,1.66,1.99,1.63,1.28,.71,.23)
    return values

ARRIS=edge_losses()

def broken_end(i,side,r,u):
    """Wrap the end of the run behind a damaged corner. Keep some of
    each original return visible and keep the infill inside the scar."""
    a=ARRIS[i,side]
    b=ARRIS[i,side-1]
    return max(0., a-.39*(r-a-u-1.1), b-.39*(r-b+u-1.1)) if a or b else 0.

def lay_core(main,mat):
    # Continuous support with a recessed broken edge. Follow the broad hollows
    # instead of cutting a flat plane off the lower runs of masonry.
    vv=[]
    ff=[]
    rng=random.Random(SEED_DAMAGE+10)
    for i,bot,top,r in COURSES:
        m=max(8,round(2*r/2.6))
        # Overlap even the lowest point of the rough crown underneath.
        low=bot-.22 if i==1 else bot-.16
        a=len(vv)
        for layer in range(2):
            for side in range(4):
                for j in range(m):
                    h=r-rng.uniform(.77,1.03)
                    u=(j*2/m-1)*(r-.91)
                    h-=hollow(u,r)
                    if j==0:
                        h=r-.91-ARRIS[i,side]
                        u=-h
                    else:
                        h-=broken_end(i,side,r,u)
                    z=top-rng.uniform(.072,.127) if layer else low
                    if i==len(COURSES) and layer:
                        z,h=base.SUMMIT_Z,base.COURSES[len(COURSES)][3]
                        u=(j*2/m-1)*h
                    vv.append(world(side,u,h,z))
        m*=4
        for j in range(m):
            l=(j+1)%m
            ff.append((a+j,a+l,a+l+m,a+j+m))
        ff.append(tuple(range(a+m-1,a-1,-1)))
        ff.append(tuple(range(a+m,a+2*m)))
    heart=mesh(main,'Heart',vv,ff,mat)
    return heart

def plan_bond():
    rows=[]
    for i,bot,top,r in COURSES:
        rng=random.Random(SEED_COURSE+47*i)
        rr=rng.uniform
        ends=[]
        row=[]
        for side in range(4):
            a,b=rr(1.345,1.62),rr(1.035,1.25)
            if (i+side)%2:a,b=b,a
            ra,rb=r+rr(-.135,.056),r+rr(-.132,.068)
            if i==len(COURSES): ra,rb=r-.027,r-.018
            ends.append((ra-a,rb-b))
            ra-=ARRIS[i,side]
            rb-=ARRIS[i,side]
            row.append(Block(i,side,ra-a*.5,rb,a,b,True))
        for side in range(4):
            lo,hi=-ends[side-1][1],ends[side][0]
            widths=[rr(1.,1.63) for _ in range(round((hi-lo)/1.34))]
            a0=lo
            prev,nxt=ARRIS[i,side-1],ARRIS[i,side]
            fit=(hi-lo)/sum(widths)
            drift=rr(-.04,.04)
            for w in widths:
                w*=fit
                a,c=lo,lo+w
                lo+=w
                # Compress only the last few joints on a scarred return.
                if prev:
                    reach=3.2+prev*4.1
                    a+=prev*max(0.,1.-(a-a0)/reach)
                    c+=prev*max(0.,1.-(c-a0)/reach)
                if nxt:
                    reach=3.2+nxt*4.1
                    a-=nxt*max(0.,1.-(hi-a)/reach)
                    c-=nxt*max(0.,1.-(hi-c)/reach)
                u,w=(a+c)*.5,c-a
                drift=.84*drift+rr(-.041,.041)
                radial=r-hollow(u,r)+drift+rr(-.079,.059)
                if i==len(COURSES):radial=r+rr(-.035,.012)
                radial=min(r+.083,radial)-broken_end(i,side,r,u)
                row.append(Block(i,side,u,radial,w-rr(.022,.048),rr(1.26,1.54),False))
        rows.append(row)
    return rows

def assign_damage(rows):
    """Counts apply to the flight corridor. Lower and hidden faces also age."""
    rng=random.Random(SEED_DAMAGE)
    candidates=[b for row in rows for b in row if b.action and not b.corner]
    eyrie=min((b for b in rows[184] if b.side==SOUTH),key=lambda b:abs(b.u+2.35))
    top=min((b for b in rows[185] if b.side==SOUTH),key=lambda b:abs(b.u-eyrie.u))
    eyrie.state='ledge'
    top.state='canopy'
    # On course 90 the camera passes directly over a split, then sees
    # another on 80. Leave the intervening courses legible under the bird.
    splits=set(rng.sample(range(22,185),N_SPLIT))
    for goal,near in zip(FISSURES[:N_SPLIT],(95,85)):
        if goal in splits:continue
        splits.remove(min(splits.difference(FISSURES),key=lambda i:(abs(i-near),i)))
        splits.add(goal)
    for i in splits:rows[i-1][SOUTH].state='split'
    def choose(tag,n,allowed=lambda b:True):
        picks=rng.sample([b for b in candidates if not b.state and allowed(b)],n)
        for b in picks:b.state=tag
    choose('deep',N_DEEP)
    choose('missing',N_LOST-N_DEEP)
    choose('loose',N_LOOSE)
    choose('flute',N_GROOVE,lambda b:b.side==EAST)
    choose('lip',N_SPALL)
    choose('collapse',N_CRUMBLED)
    choose('wedge',N_WEDGE)
    # Additional loss where the apron is farther from the viewer. Some runs
    # are shot through with scars, others almost unbroken.
    for row in rows[:-1]:
        wear=.026+rng.random()**1.55*.064
        for b in row:
            if b.corner or b.state or b.action:continue
            if rng.random()<wear:
                b.state='loose' if rng.random()<.68 else 'missing'
    return eyrie

def fit_seat(b,q,k,low,skew):
    """Keep the highest point of each last stone on the survey seat at 135.
    Cap the inner core flush under bed 199. The tread beyond the bearing
    stays individual stone, taken to the surveyed outside half-side."""
    me=q.forms[k].data
    p=np.empty(len(me.vertices)*3,dtype=np.float32)
    me.vertices.foreach_get('co',p)
    x,y,z=p.reshape(-1,3).astype(float).T
    x*=b.w
    y*=b.d
    if b.corner:
        b.u=base.RIDGE_R-np.max(cos(skew)*x-sin(skew)*y)
    b.r=base.RIDGE_R+.5*b.d+np.min(sin(skew)*x+cos(skew)*y)
    # Ten micrometres absorb the rounding of translation + scale in GN.
    return low+(base.SUMMIT_Z-low-.00001)/(.5+z.max())

def vary_bond(b,k,recent):
    """Keep two obvious copies of a notch out of the same small patch.
    Operate in metres on the finished survey, never in screen space.
    Leave the designated corner fractures and bird ledge in place."""
    if not b.near:return k
    here=world(b.side,b.u,b.r,COURSES[b.i-1][2])
    def nearest(key):
        distance=KEEP_APART**2
        for i,p in reversed(recent[key]):
            if b.i-i>10:break
            distance=min(distance,math.dist(p,here)**2)
        return distance
    best=nearest(k)
    if best<KEEP_APART**2 and b.state not in ('ledge','canopy','split'):
        cleft=N_CUT+N_COARSE
        lam=cleft+N_CLEFT
        cup=lam+N_LAMINA
        if k>=cup:pool=range(cup,cup+N_CUP)
        elif k>=lam:pool=range(lam,cup)
        elif k>=cleft:pool=range(cleft,lam)
        elif b.state=='flute':pool=[j for j in range(1,N_CUT) if j%11==0 and j%8]
        elif b.state=='lip':pool=range(0,N_CUT,8)
        else:pool=range(N_CUT)
        rng=random.Random(SEED_COURSE+4499*b.i+int(376*(b.u+149))+b.side)
        for key in rng.sample(pool,len(pool)):
            d=nearest(key)
            if d>best:
                k,best=key,d
                if d>=KEEP_APART**2:break
    recent[k].append((b.i,here))
    return k

def lay_masonry(q,rows):
    recent=[[] for _ in q.forms]
    rng=random.Random(SEED_COURSE+237)
    rr=rng.uniform
    for row in rows:
        i,bot,top,r=COURSES[row[0].i-1]
        for b in row:
            kind=b.state
            low=bot-(.14 if i==1 else rr(.019,.056))
            high=top-rr(-.014,.021)
            dip,twist,skew=rr(-.021,.021),rr(-.016,.016),rr(-.023,.023)
            if kind=='loose':
                b.r-=rr(.18,.32)
                low-=.06
                high-=rr(.07,.157)
                dip=rr(.05,.15)
                twist=rr(-.061,.079)
                skew=rr(-.088,.078)
            elif kind=='canopy':
                b.r-=.319
            elif kind=='ledge':
                b.r=r+.03
            elif kind in ('missing','deep'):
                b.r-=rr(.83,.98) if kind=='deep' else rr(.535,.713)
                low-=rr(.05,.17)
                high-=rr(.045,.20)
                twist=rr(-.1,.1)
                skew=rr(-.12,.12)
            elif kind in ('collapse','wedge'):
                b.w-=.145 if kind=='wedge' else .16
                b.u-=.074
                b.r-=.048
                dip+=.029
            if kind=='split' or (b.near and not b.corner and rng.random()<.129):
                k=N_CUT+N_COARSE+rng.randrange(N_CLEFT)
            elif b.near:k=rng.randrange(N_CUT)
            else:k=N_CUT+rng.randrange(N_COARSE)
            if kind=='flute':k=rng.choice([j for j in range(1,N_CUT) if j%11==0 and j%8])
            if kind=='lip':k=rng.randrange(0,N_CUT,8)
            k=vary_bond(b,weathered_key(b,k),recent)
            if i==len(COURSES):
                dip=twist=0.
                high=fit_seat(b,q,k,low,skew)
            b.lay(q,k,low,high,dip,twist,skew)

# --------------------------------------------------------- Spalls on the treads
def rock_chips(q,stone):
    """Convex lime flakes, wedge-shaped sherds, worn knuckles. Each contains
    a small solid keel so it seats in the host rock when tipped on a slope."""
    import bmesh
    keys=[]
    for seed in range(N_DEBRIS):
        rng=random.Random(SEED_ROCKFALL+seed*585)
        rr=rng.uniform
        l=rng.randint(5,10)
        pts=[(0,0,-.47),(0,0,.26),(.18,0,-.32),(-.18,0,-.32),(0,.18,-.32),(0,-.18,-.32)]
        a0=rr(0,pi)
        lean=rr(-.29,.28)
        for row,(z,w) in enumerate([(-.4,.8),(-.18,1),(.4,.83)]):
            for j in range(l):
                a=a0+2*pi*(j+rr(-.25,.25))/l
                wd=w*rr(.33,.57)
                x,y=cos(a)*wd,sin(a)*wd
                pts.append((x+z*lean,y,z+rr(-.195,.099)+x*lean))
        bm=bmesh.new()
        for p in pts:bm.verts.new(p)
        bmesh.ops.convex_hull(bm,input=bm.verts[:])
        bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
        if seed%3!=0:
            bmesh.ops.bevel(bm,geom=bm.edges[:],offset=rr(.013,.06),segments=1,
                            profile=.50,affect='EDGES',clamp_overlap=True)
            bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.00023)
        bm.verts.index_update()
        v=[tuple(vert.co) for vert in bm.verts]
        f=[tuple(vert.index for vert in face.verts) for face in bm.faces]
        bm.free()
        keys.append(q.form('Scales',v,f,stone,False,[rr(.02,.47) for _ in v]))
    return keys

def bearing(q,row,side,u,r):
    """Vertical contact on the block immediately below a missing one.
    The last block may be a return and therefore in a different local frame."""
    x,y,_=world(side,u,r,0.)
    for b in row:
        if abs(b.loc[0]-x)>1.04 or abs(b.loc[1]-y)>1.04:continue
        l,d=((x,-y),(y,x),(-x,y),(-y,-x))[b.side]
        hit=b.land(q,l-b.u,b.r-d)
        if hit:return hit
    return None

def grounded(q,rng,chips,hit,sizes,yaw,tilt=.06):
    p,n=hit
    rot=n.to_track_quat('Z','Y') @ Euler((rng.uniform(-tilt,tilt),rng.uniform(-tilt,tilt),yaw)).to_quaternion()
    q.place(rng.choice(chips),tuple(p+n*(sizes[-1]*.312)),sizes,tuple(rot.to_euler()))

def fallen_lip(q,row,chips,b):
    """Fans of broken crust directly below the fourteen deepest hollows."""
    rng=random.Random(SEED_ROCKFALL+157*b.i+int(173*(b.u+120)))
    rr=rng.uniform
    u0=b.u+rr(-.16,.16)
    for j in range(rng.randint(21,39)):
        u=u0+rng.gauss(0.,.216)
        if abs(u-b.u)>.5*b.w:continue
        f=rr(.16,.86)
        d=b.r+.171+f*.756
        hit=bearing(q,row,b.side,u,d)
        if not hit:continue
        s=rr(.096,.203) if j<4 else rr(.009,.109)*(1.043-.49*f)
        grounded(q,rng,chips,hit,(s,s*rr(.43,.82),s*rr(.236,.517)),rr(-pi,pi))

def rebuild_pockets(q,rows,chips):
    """Backing stone, scabbed repairs and rubble choking an open joint."""
    rng=random.Random(SEED_ROCKFALL-99)
    rr=rng.uniform
    for row in rows:
        i,bot,top,r=COURSES[row[0].i-1]
        if i==1:continue
        h=top-bot
        for b in row:
            if b.state not in ('missing','deep','wedge','collapse'):continue
            yaw=b.side*pi/2
            if b.state in ('deep','missing'):
                # In a dark recess, fragments of the softer rear filling stay
                # embedded in the core. Loose chips lie on the actual bed.
                deep=b.state=='deep'
                if deep:
                    for j in range(rng.randint(8,18)):
                        s=rr(.18,.48)
                        u=b.u+rr(-.52,.52)*b.w
                        depth=b.r+rr(-.10,.024)
                        z=bot+rr(.085,.74)*h
                        q.place(rng.choice(chips),world(b.side,u,depth,z),
                            (s*.93,rr(.38,.71),s*rr(.32,.78)),(rr(-.29,.19),rr(-.48,.37),yaw+rr(-.47,.45)))
                    fallen_lip(q,rows[i-2],chips,b)
                n=rng.randint(6,18) if b.near else rng.randint(2,5)
                for j in range(n):
                    length=rr(.12,.42) if j<3 else rr(.026,.154)
                    u=b.u+rr(-.47,.47)*b.w
                    depth=b.r+rr(.08,.62 if deep else .41)
                    hit=bearing(q,rows[i-2],b.side,u,depth)
                    if hit:
                        grounded(q,rng,chips,hit,(length,length*rr(.51,1.),length*rr(.21,.55)),rr(0,2*pi))
            else:
                wedge=b.state=='wedge'
                x=b.u+b.w*.5+.085
                n=rng.randint(2,4) if wedge else rng.randint(3,6)
                # Small angular packing pieces jammed between the adjacent
                # large stones, intact high in a repair, slumped in a failure.
                for j in range(n):
                    f=(j+.5)/n
                    y=b.r-(.21 if wedge else .22+f*f*.29)
                    z=bot+f*h*(.96 if wedge else .54)-.033
                    q.place(rng.choice(chips),world(b.side,x+rr(-.015,.015),y,z),
                            (rr(.24,.32),rr(.48,.63),h/n*(1.55 if wedge else 1.09)),
                            (rr(-.065,.13),rr(-.17,.17),yaw+rr(-.15,.15)))

def drop(q,b,chips,x,y,length,rng,flat=False,raise_by=0):
    hit=b.land(q,x,y)
    if not hit:return False
    p,n=hit
    rr=rng.uniform
    thick=length*(rr(.091,.21) if flat else rr(.182,.398))
    w=rr(.331,.76)*length
    grounded(q,rng,chips,(p+Vector((0,0,raise_by)),n),(length,w,thick),rr(-pi,pi))
    return True

def flakes(q,mat):
    """Thin, asymmetric scales of the hard outer case. A weathered upper
    surface and an abrupt, paler broken edge. Keep the centre of mass over
    a wide sole even at the thinner, pointed ends."""
    rng=random.Random(SEED_ROCKFALL+67891)
    rr=rng.uniform
    keys=[]
    for j in range(N_PLAQUES):
        count=rng.randint(6,10)
        angles=[(i+rr(-.32,.32))*2*pi/count for i in range(count)]
        # Split off a corner in plan. The short wedge carries some of the
        # crumbly lower bed, the thin sheet has lost it.
        slope=rr(-.68,.88)
        skew=rr(-.43,.41)
        v,f,w=[],[],[]
        for a in angles:
            r=rr(.36,.56)
            x=r*cos(a)
            y=r*sin(a)
            x=min(x,.296-skew*y)
            y=max(y,-.45-.32*x)
            z=.30+slope*x+rr(-.084,.13)
            s=rr(.64,.98)
            h=rr(.5,.96)
            v.extend([(x*s,y*s,-.397+rr(-.017,.015)),
                      (x,y,min(z-.067,rr(-.269,.031))),
                      (x*h,y*h,max(-.1,z))])
            w.extend([rr(.29,.62),rr(.28,.81),rr(.05,.36)])
        v.extend([(0,0,-.431),(-.038,.022,rr(.33,.58))])
        w.extend([.34,rr(-.04,.21)])
        for i in range(count):
            a=3*i
            b=3*((i+1)%count)
            f.extend([(a,3*count,b),(a,b,b+1,a+1),
                      (a+1,b+1,b+2,a+2),(a+2,b+2,3*count+1)])
        keys.append(q.form('Flake',v,f,mat,False,w))
    return keys

def spall_fans(q,rows,pieces):
    """Stone flakes below short failures of the crust. Fines sit in the
    shelter of the larger pieces. Sample the bearing surface independently
    for each one, including in the angle where the two treads meet."""
    rng=random.Random(SEED_ROCKFALL+35217)
    rr=rng.uniform
    start=len(q.field)
    packets=0
    up=Vector((0.,0.,1.))
    def packet(b,x0,y0,az,span,n):
        nonlocal packets
        x0*=b.w
        if not b.land(q,x0,y0):return
        taken=[]
        for j in range(n):
            # Broken part of the crust, a few small slivers, then gravel.
            size=span if not j else (span*rr(.25,.65) if j<4 else .007+span*rr(.04,.51)**2)
            thick=size*rr(.11,.29) if j<4 else size*rr(.26,.5)
            width=size*rr(.36,.83)
            for attempt in range(5):
                dx=rng.gauss(.026,.096) if j else 0.
                dy=rng.gauss(.003,.047) if j else 0.
                x=x0+dx*cos(az)-dy*sin(az)
                y=y0+dy*cos(az)+dx*sin(az)
                if abs(x)>.487*b.w or y<.043:continue
                if any((x-u)**2+(y-v)**2<(.39*(size+s))**2 for u,v,s in taken):continue
                hit=b.land(q,x,y)
                if not hit or hit[1].z<.91:continue
                p,norm=hit
                # The arrival angle follows the top plane. Press the keel
                # into the actual rock by about one fifth of the thickness.
                yaw=b.rot[2]+az
                yaw+=rr(-.56,.56) if j<4 else rr(-pi,pi)
                orient=up.rotation_difference(norm) @ Euler((rr(-.064,.064),rr(-.06,.06),yaw)).to_quaternion()
                q.place(rng.choice(pieces),tuple(p+norm*(thick*.216)),
                        (size,width,thick),tuple(orient.to_euler()))
                taken.append((x,y,size))
                break
        packets+=bool(taken)
    # Course 90 has a transverse fault and a solution pocket. The scale
    # shed from one bank is caught on the other, with dust at the back.
    pockets=((90,.285,.55,-1.084,.118,26),(90,-.216,.499,.266,.064,14),
             (91,.35,.374,.824,.092,26),(86,.34,.364,.47,.083,17),
             (79,.227,.395,.12,.141,29),(80,.24,.25,1.33,.069,19),
             (95,-.171,.278,-.64,.119,21),(102,.28,.402,.93,.168,23))
    for i,x,y,a,l,n in pockets:
        packet(rows[i-1][SOUTH],x,y,a,l,n)
    for i in range(47,178):
        row=rows[i-1]
        for b in row:
            if not b.action or b.corner or b.state in ('deep','loose','missing'):continue
            if rng.random()>(.19 if b.state=='lip' else .063):continue
            edge=rng.choice([-1,1])
            packet(b,edge*rr(.24,.413),rr(.142,.309),rr(-pi,pi),rr(.059,.167),rng.randint(6,26))
    print('RIDGE fallen crust',len(q.field)-start,'at',packets,'shelters')

def lodged(q,rows,chips):
    """A few shards wedged down in the open end joints. Find the two
    actual walls at each level, so chipped shoulders change the fit and a
    broad missing corner remains open. Subordinate scales sit on the sill."""
    start=len(q.field)
    rng=random.Random(SEED_ROCKFALL+727225)
    rr=rng.uniform
    def edge(b,x,y,z,sign):
        tr=Matrix.LocRotScale(Vector(b.loc),Euler(b.rot),Vector(b.size))
        it=tr.inverted()
        p=it @ Vector((x+.42*sign,y,z))
        ray=it.to_3x3() @ Vector((-sign,0.,0.))
        hit=q.tree(b.key).ray_cast(p,ray)[0]
        return (tr @ hit).x if hit is not None else None
    for i,t in [(57,.17),(66,.44),(71,.27),(76,.32),(78,.27),(82,.42),
                (84,.25),(87,.33),(90,.32),(95,.42),(98,.26),(101,.35),
                (115,.28),(118,.41),(128,.15),(132,.26),(151,.17)]:
        corner=rows[i-1][0]
        adj=max((b for b in rows[i-1] if b.side==SOUTH and not b.corner),key=lambda b:b.u)
        if adj.state or corner.state not in ('','split'):continue
        x=corner.u-corner.w*.5
        depth=min(adj.r,corner.r)-t
        roof=min(b.loc[2]+b.size[2]*.5 for b in (corner,adj))
        for j in range(4):
            y=-depth+rr(-.027,.027)+j*.061
            z=roof-rr(.08,.134)+j*.011
            a=edge(adj,x,y,z,1)
            c=edge(corner,x,y,z,-1)
            if a is None or c is None or not .016<c-a<.138:continue
            width=(c-a)*1.49+.023
            q.place(rng.choice(chips),((a+c)*.5,y,z),
                    (width,rr(.052,.146),rr(.029,.069)),
                    (rr(-.645,.63),rr(-.31,.32),rr(-.87,.69)))
        for _ in range(rng.randint(6,17)):
            b,sg=rng.choice([(corner,1),(adj,-1)])
            u=x+sg*rr(.018,.094)
            y=depth+rr(-.126,.073)
            drop(q,b,chips,u-b.u,b.r-y,rr(.007,.032),rng)
    print('RIDGE trapped clasts',len(q.field)-start)

def slip(q,b,rng,x0,y0,host,verts,faces):
    """A narrow apron of dry silt on the lee of a flake. Follow the actual
    tread at the margins and bridge only shallow pits towards the crest."""
    center,normal=host
    if normal.z<.897:return None
    rr=rng.uniform
    rx,ry=rr(.157,.307),rr(.078,.145)
    h=rr(.013,.028)
    count,rings=22,6
    wind=rr(-pi,pi)
    a0=len(verts)
    f0=len(faces)
    verts.append(center+Vector((0.,0.,h)))
    arc=[(j+rr(-.17,.17))*2*pi/count for j in range(count)]
    widths=[rr(.80,1.03)+.111*sin(3*a-wind)+.072*cos(5*a+wind) for a in arc]
    for ring in range(1,rings+1):
        for j,a in enumerate(arc):
            d=ring/rings
            x,y=rx*d*widths[j]*cos(a),ry*d*widths[j]*sin(a)
            dx,dy,_=world(b.side,x,-y,0.)
            slope=-(dx*normal.x+dy*normal.y)/normal.z
            hit=b.land(q,x+x0,y+y0)
            rise=h*(1-d*d)**2
            jitter=rr(-.0021,.0021)
            if hit:
                bed=hit[0].z-center.z
                slope=bed+max(-.004,min(.006,(slope-bed)*(.70-.6*d)))
            else:
                slope-=.077
            z=slope+rise+jitter
            if ring==rings:z-=.021
            if ring==rings-1:z-=.005
            q1=len(verts)
            verts.append(center+Vector((dx,dy,z)))
            q2=a0+1+(ring-1)*count+(j+1)%count
            if ring==1:faces.append((a0,q1,q2))
            else:faces.append((q1-count,q1,q2,q2-count))
    # A skirt into the host prevents the underside cutting back through
    # a hollow spot on a steep bed. Each apron closes below its lowest rim.
    end=len(verts)
    low=min(v.z for v in verts[a0:end])-.016
    for j in range(count):
        v=verts[end-count+j]
        verts.append(Vector((v.x,v.y,low)))
        a=end+j
        k=end+(j+1)%count
        faces.append((a,k,k-count,a-count))
    faces.append(tuple(reversed(range(end,end+count))))
    bed=BVHTree.FromPolygons(verts[a0:],[[i-a0 for i in f] for f in faces[f0:]])
    def lift(x,y):
        hit=b.land(q,x,y)
        if not hit:return 0
        p=hit[0]
        stone=bed.ray_cast((p.x,p.y,p.z+.3),(0.,0.,-1.))[0]
        return max(0.,stone.z-p.z-.001) if stone else 0.
    return lift

def wind_silt():
    """Fine ochre dust and drifts of pulverised limestone on the treads."""
    mat=matte('Silt',(.516,.374,.221))
    tree=mat.node_tree
    n=tree.nodes.new
    link=tree.links.new
    b=tree.nodes.get('Principled BSDF')
    p=n('ShaderNodeNewGeometry')
    p.location=-1210,145
    layers=[]
    for j,scale in enumerate((24.,187.)):
        g=n('ShaderNodeTexNoise')
        g.location=-960,280-j*440
        g.inputs['Scale'].default_value=scale
        g.inputs['Detail'].default_value=4.
        g.inputs['Roughness'].default_value=.67
        link(p.outputs['Position'],g.inputs['Vector'])
        layers.append(g.outputs[0])
    height=n('ShaderNodeMixRGB')
    height.location=-700,200
    height.inputs[0].default_value=.60
    for j,o in enumerate(layers):link(o,height.inputs[j+1])
    ramp=n('ShaderNodeValToRGB')
    ramp.location=-480,220
    a,c=ramp.color_ramp.elements
    a.position,a.color=.343,(.208,.117,.063,1)
    c.position,c.color=.688,(.716,.582,.391,1)
    link(height.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],b.inputs['Base Color'])
    bump=n('ShaderNodeBump')
    bump.location=-480,-130
    bump.inputs['Distance'].default_value=.013
    bump.inputs['Strength'].default_value=.48
    link(height.outputs[0],bump.inputs['Height'])
    link(bump.outputs['Normal'],b.inputs['Normal'])
    return mat

def trap_sites(rows):
    """A few deliberate traps in the lee of fractures and in open joints.
    Remaining pockets find sheltered flat beds along the whole run."""
    choices={rows[87][SOUTH]:(.173,.237),rows[77][SOUTH]:(.205,.274)}
    for i,side,u,x,y in ((196,EAST,.15,-.164,.21),(195,EAST,-2.4,.224,.242),
                         (181,SOUTH,-1.15,-.19,.293)):
        host=min((b for b in rows[i-1] if b.side==side and not b.state),
                 key=lambda b:abs(b.u-u))
        choices[host]=(x,y)
    return choices

def talus(main,q,rows,chips,mat):
    rng=random.Random(SEED_ROCKFALL)
    rr=rng.uniform
    vv,ff=[],[]
    available=[b for row in rows[:-1] for b in row if b.action and b.state not in ('deep','missing','ledge','loose')]
    rng.shuffle(available)
    targets=trap_sites(rows)
    available=list(targets)+[b for b in available if b not in targets]
    grit=random.Random(SEED_ROCKFALL+44803)
    made=0
    for b in available:
        if made>=N_POCKET:break
        side=rng.choice((-1,1))
        x0=rr(.096,.25)*b.w*side
        y0=rr(.202,.345)
        if b in targets:
            x0,y0=targets[b]
            x0*=b.w
        hit=b.land(q,x0,y0)
        if not hit:continue
        lift=slip(q,b,rng,x0,y0,hit,vv,ff)
        if not lift:continue
        # Avoid placing the same-sized stones neatly on the crest.
        made+=1
        for j in range(rng.randint(23,66)):
            x,y=x0+rng.gauss(0,.115), y0+rng.gauss(0,.062)
            if abs(x)>.46*b.w or y<.058 or y>.424:continue
            length=rr(.058,.148) if j<2 else .008+rr(0,1)**3*.073
            drop(q,b,chips,x,y,length,rng,j%4==0,lift(x,y))
        # The wind sorts out the small fragments beyond the larger rubble.
        for _ in range(grit.randint(15,39)):
            x=x0+grit.gauss(.036,.141)
            y=y0+grit.gauss(.012,.059)
            if abs(x)>.465*b.w or y<.06 or y>.47:continue
            drop(q,b,chips,x,y,grit.uniform(.004,.016),grit,False,lift(x,y))
    for row in rows[:-1]:
        for b in row:
            if not b.near or b.state in ('ledge','deep','missing'):continue
            if b.action and b.corner: count=rng.randint(3,18)
            elif b.action: count=rng.randint(0,8)
            elif rng.random()<.15: count=rng.randint(2,6)
            else:continue
            for j in range(count):
                x=rr(-.46,.46)*b.w
                y=rr(.069,.452)
                length=.011+.099*rng.random()**3.4
                drop(q,b,chips,x,y,length,rng,j%3==0)
    mesh(main,'Dust',vv,ff,mat,True)
    main['RIDGE_scree_beds']=made
    print('RIDGE scree beds',made)

# --------------------------------------------------------- Perch under bed 186
def quill(main,label,axis,radius,mat):
    v,f=[],[]
    n=6
    for i,p in enumerate(axis):
        d=(axis[min(i+1,len(axis)-1)]-axis[max(i-1,0)]).normalized()
        u=Vector((-d.y,d.x,0)).normalized()
        t=d.cross(u)
        for j in range(n):
            a=2*pi*j/n
            v.append(p+(t*cos(a)+u*sin(a))*radius*(1-.81*i/len(axis)))
            if i:
                s=i*n+j
                k=i*n+(j+1)%n
                f.append((s-n,k-n,k,s))
    f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    return mesh(main,label,v,f,mat,True)

def loose_feather(main,q,b,center,length,angle,mats,rng,index):
    m=25
    along=np.array((cos(angle),sin(angle)))
    cross=np.array((-sin(angle),cos(angle)))
    width=length*rng.uniform(.10,.14)
    path=[]
    for i in range(m+1):
        t=i/m
        x,y=center+length*((t-.45)*along+cross*.066*t**2)
        hit=b.land(q,x,y)
        if not hit:return False
        # The pin rests on the rock. The curled tip lifts away a little.
        p=hit[0]+Vector((0,0,.0017+.012*t**4))
        path.append(p)
    if any(abs(u.z-v.z)>length/m*.85 for u,v in zip(path,path[1:])):return False
    v,f,bar=[],[],[]
    for i,p in enumerate(path):
        t=i/m
        taper=max(0,sin(max(0,t-.12)*pi/.88))**.6
        for side in [-1,0,1]:
            w=side*max(.00019,taper*width*(.67 if side<0 else 1.))
            if rng.random()<.069:w*=.52
            point=p+Vector((cross[0]*w,cross[1]*w,.14*abs(w)))
            v.append(point)
        if i:
            j=i*3
            for s in range(2):
                f.append((j+s-3,j+s,j+s+1,j+s-2))
                bar.append(int(i<7 or i in (9,10,16,17,22,23)))
    ob=mesh(main,'Remex_%02d'%index,v,f,mats[0],True)
    ob.data.materials.append(mats[1])
    ob.data.polygons.foreach_set('material_index',np.asarray(bar,dtype=np.int32))
    thick=ob.modifiers.new(name('Vane'),'SOLIDIFY')
    thick.thickness=.00042
    spine=quill(main,'Rachis_%02d'%index,path,.00108,mats[2])
    if index in (0,1):
        # Wind lifts two loose vanes from their lodged pins. The second
        # catches a slightly later puff, rolling around its own shaft.
        keys=((108,0),(131,.17),(137,.02),(141,.64),(144,.43),
              (147,1.),(151,.26),(154,.37),(165,0))
        if index==1:
            keys=((111,0),(130,.08),(136,.23),(139,.02),(143,.52),
                  (145,.32),(148,.93),(151,.63),(154,.15),(168,0))
        for obj,stride in ((ob,3),(spine,6)):
            obj.shape_key_add(name=name('Quiet'))
            gust=obj.shape_key_add(name=name('Lift'))
            obj.data.shape_keys.name=name('Lift_'+obj.name)
            for j,point in enumerate(gust.data):
                f=((j//stride)/m)**2.4
                point.co+=Vector((.002,-.008,.018) if index==0 else (-.003,-.011,.021))*f
                if stride==3:
                    point.co.z+=(1-j%3)*(.006 if index==1 else -.004)*f*sin(pi*(j//stride)/m)
            for t,w in keys:
                gust.value=w
                gust.keyframe_insert('value',frame=t)
            obj.data.shape_keys.animation_data.action.name=name('Gust_'+obj.name)
    return True

def old_perch(main,q,b):
    rng=random.Random(SEED_EYRIE)
    rr=rng.uniform
    mats=(matte('Slate',(.072,.063,.057)),
          matte('Ash',(.32,.285,.236)),
          matte('Pin',(.52,.404,.276)))
    # A scraped hollowness and some loose vanes rather than a built nest.
    for i,length in enumerate(PINS):
        for attempt in range(40):
            x=rr(-.29,.26)
            y=rr(.28,.565)
            ang=rr(-pi,pi) if i else -1.3
            if loose_feather(main,q,b,np.array([x,y]),length,ang,mats,rng,i):
                break
    twig=matte('Straw',(.195,.097,.031))
    for j in range(N_TWIG):
        x,y=rr(-.28,.18),rr(.36,.54)
        axis=[]
        for step in range(10):
            hit=b.land(q,x,y)
            if hit:
                axis.append(hit[0]+Vector((0,0,.0016)))
            x+=rr(.011,.021)
            y+=rr(-.013,.014)
        if len(axis)>2:quill(main,'Windfall_%d'%j,axis,.0026,twig)


def build():
    main=bpy.data.collections.new('RIDGE')
    bpy.context.scene.collection.children.link(main)
    main['RIDGE_courses']=len(COURSES)
    main['RIDGE_seat_z']=base.SUMMIT_Z
    main['RIDGE_half_side']=base.RIDGE_R
    q=Quarry(main)
    rows=plan_bond()
    eyrie=assign_damage(rows)
    lime=stone_material(deposits(eyrie))
    cut_blocks(q,lime)
    lay_core(main,matte('Bedding',(.237,.157,.096)))
    lay_masonry(q,rows)
    main['RIDGE_bond_positions']=len(q.field)
    main['RIDGE_prototypes']=len(q.forms)
    print('RIDGE outer blocks',len(q.field))
    q.emit(main,'Khufu')

    chips=rock_chips(q,lime)
    rebuild_pockets(q,rows,chips)
    talus(main,q,rows,chips,wind_silt())
    spall_fans(q,rows,flakes(q,lime))
    lodged(q,rows,chips)
    main['RIDGE_chips']=len(q.field)
    print('RIDGE scales and chips',len(q.field))
    q.emit(main,'Talus')
    old_perch(main,q,eyrie)
