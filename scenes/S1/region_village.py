"""Riverside hamlets, late in the inundation. Metres, scene frames at 24 fps.

A building's local +X,+Y follow its surveyed CCW heading. Numbering starts at
zero, in the order of base.HOUSES, e.g. A10 is the southeast corner house.
Façades count counterclockwise from the south, with u increasing to a viewer's
right and b increasing OUT of the wall. All standing meshes share one shader
per material family, with face pigments mixed in the linear domain.
"""
import math
from math import sin, cos, pi, radians, hypot
from random import Random
from array import array
import bpy
from mathutils import Vector
import base

SEED = 1865
PREFIX = 'VILLAGE_'
N_DOMES, N_MINARETS = 1,1
N_HOUSES = {'A':11,'B':12,'C':8}
N_WALLS, N_SHADES, N_JARS, N_LADDERS = 16,3,12,5
N_JOISTS, N_STAIRS, N_RESIDENTS = 14,3,2
N_BREACHES, N_PATCHES, N_RUNS, N_KINKS, N_FILLED = 8,4,10,5,7
N_MENDS, N_SPALLS, N_PROPS, N_LOOSE, N_STAINS = 6,3,6,3,5
# House by house, so a change to an island yard doesn't move the neighbours.
YARDS = {'A0':2,'A2':2,'A3':1,'A4':3,'A5':1,'A6':0,'A7':0,'A8':0,
         'A10':1,'B0':3,'B2':2,'B4':3,'B8':3,'C0':3,'C3':0,'C6':3}
BEAMS = {'A0':2,'A1':2,'A2':1,'A3':1,'A5':1,'A6':1,'A8':0,'A9':0,
         'A10':1,'B0':2,'B4':3,'B6':2,'C4':3,'C6':0}
LADDERS = {'A2':2,'A3':0,'A8':0,'A10':1,'B2':3}
BREACH = {'A1':2,'A2':2,'A3':0,'A6':1,'A8':0,'A10':1,'B2':3,'C4':3}
PATCHES = {'A3':2,'A6':1,'A8':0,'A10':1}
RUNS = {'A0':2,'A1':2,'A2':2,'A3':1,'A5':1,'A6':0,'A8':1,'A10':0,'B4':3,'C3':3}
BENT = ('A1','A3','A6','A9','B0')
FILLED = {'A1':2,'A3':1,'A5':0,'A7':0,'A9':0,'B6':2,'C2':0}
MENDED = ('A1','A2','A6','A7','B0','C4')
SPALLED = ('A1','A6','A10')
PROPS = {'A1':2,'A3':0,'A6':1,'A8':0,'A10':0,'B0':3}
STAINS = ('A3','A6','A7','A8','A10')
SHADES = ('A2','A8','B4')
STAIRS = ('A3','A5','C4')
JARS = {'A1':2,'A3':3,'A6':2,'A8':1,'A10':3,'B0':1}
DWELLERS = 'A10'
# Stepped units still occupy their original pads. Main core and attached bay
# dimensions are (centre x, centre y, width, depth, local top [, door side]).
# A5's stairhead sits to the SW, clear of the line to the domed shrine.
BAYS={
    'A3': (1,5.05,3.26,.18),
    'A7': (0,5.3,2.67,.4),
    'B3': (2,5.48,2.58,-.32),
    'B4': (3,5.24,3.30,.28),
    'B6': (2,4.62,2.99,-.27),
    'C2': (0,5.08,2.95,.4),
    'C6': (3,5.67,2.83,.21)}
UPPER = {'A5':(3.12,-1.85,-1.03,3.73,3.46,1),'C4':(3.04,-1.53,1.35,4.26,4.58,0)}
# Roof clearance under the top course. The low parapets are about two
# courses, the sitting ledges up to seven.
COPING = {'A0':.27,'A1':.52,'A2':.34,'A3':.58,'A4':.18,'A5':.3,'A6':.42,
          'A7':.41,'A8':.21,'A9':.59,'A10':.38,'C4':.25}
N_UPPER, N_BAYS = len(UPPER), len(BAYS)
DOOR_POS={'A0':-.29,'A1':.29,'A2':-.32,'A3':-.15,'A4':.15,
          'A5':.35,'A6':-.31,'A7':-.08,'A8':.17,'A9':0,'A10':-.19,'C6':.045}
# Fraction across the wall, starting at its middle. 1 = right corner.
LADDER_AT={'A2':.44,'A3':.42,'A8':-.18,'A10':.43,'B2':.61}
RECESS = {'A10':(0,1.41),'A4':(2,1.55),'B8':(3,1.95),'C3':(0,1.49)}
# All of these are local to a single pad.
DOORS = {'A':[2,2,2,1,1,0,1,0,1,1,0],
         'B':[2,2,3,2,3,0,2,3,3,3,0,1], 'C':[3,0,2,3,3,1,3,3]}
MUD = [(0.238,.133,.081),(.314,.188,.117),(.197,.122,.089),
       (.358,.244,.184),(.165,.102,.074),(.261,.158,.112),
       (.261,.158,.113),(.172,.121,.086)]
LIME = (.666,.589,.444)
STRATA = {'A':[3,2,1,6,4,0,3,4,5,2,1],
          'B':[4,2,0,6,4,1,2,7,0,3,2,7],'C':[2,4,3,0,6,4,7,0]}
TIMBER=(.102,.052,.024)
REED=(.396,.246,.109)
POT=(.325,.114,.052)
SILT=(.132,.083,.053)
FLAX=(.56,.485,.342)
BRICK=(.187,.101,.056)
EARTH,WOOD,CLOTH,CERAMIC,WHITE=range(5)
ATTR=PREFIX+'pigment'
SKIM=PREFIX+'lime_left'
# Surviving lime and fine chaff in the last coat. Thickest in the lane
# below the tomb, worn nearly through on the south wall beside the landing.
# Values refer to the exposed faces (S E N W), not the mud in the reveals.
COATS={
    'A0':(.24,.38,.51,.41), 'A1':(.05,.07,.13,.08),
    'A2':(.08,.14,.23,.21), 'A3':(.17,.114,.247,0),
    'A3_Bay':(.04,0,.08,.17),'A4':(.03,.09,.12,.08),
    'A5':(.34,.16,.27,.12),'A6':(.36,.42,.17,.11),
    'A7':(.12,.18,0,.07),'A8':(.11,.22,.14,.07),
    'A9':(.31,.24,.06,.04),'A10':(.10,.34,.14,.11),
    'B0':(.18,.10,.46,.39),'B4':(.05,.04,.26,.31),
    'C3':(.30,.17,.18,.29),'C6':(.42,.25,.12,.27)}


def tone(color, amount):
    return tuple(a*amount for a in color)


def mix(a,b,t):
    return tuple(base.mix(x,y,t) for x,y in zip(a,b))


def material(name, roughness):
    m=bpy.data.materials.new(PREFIX+name)
    m.use_nodes=True
    t=m.node_tree
    bs=t.nodes.get('Principled BSDF')
    bs.inputs['Roughness'].default_value=roughness
    attr=t.nodes.new('ShaderNodeVertexColor')
    attr.layer_name=ATTR
    attr.location=(-990,340)
    t.links.new(attr.outputs[0],bs.inputs[0])
    return m


def plaster(photo=None):
    m=material('Silt and straw',.91)
    nt=m.node_tree
    N,L=nt.nodes,nt.links
    bs=N.get('Principled BSDF')
    pig=bs.inputs[0].links[0].from_socket
    def add(t,x,y):
        n=N.new('ShaderNode'+t)
        n.location=(x,y)
        return n
    geo=add('NewGeometry',-1560,0)
    noise=add('TexNoise',-1310,0)
    L.new(geo.outputs['Position'],noise.inputs[0])
    noise.inputs['Scale'].default_value=1.12
    noise.inputs['Detail'].default_value=4.35
    noise.inputs['Roughness'].default_value=.737
    noise.inputs['Distortion'].default_value=.128
    def mapped(src,a,b,x,y):
        n=add('MapRange',x,y)
        n.inputs[1].default_value=.25
        n.inputs[2].default_value=.75
        n.inputs[3].default_value=a
        n.inputs[4].default_value=b
        L.new(src,n.inputs[0])
        return n.outputs[0]
    trowel=noise.outputs[0]
    value=mapped(trowel,.736,1.207,-710,150)
    L.new(mapped(trowel,.74,.96,-510,-250),bs.inputs['Roughness'])
    if photo is not None:
        import assets
        tex=add('TexImage',-910,-595)
        tex.image=bpy.data.images.load(assets.path(photo,'color'),check_existing=False)
        tex.image.name=PREFIX+'Crumbling skim'
        tex.projection='BOX'
        tex.projection_blend=.19
        # Preserve the 1.50 m measured scale. Offset peeling with the plaster.
        bend=add('VectorMath',-1280,-420)
        bend.operation='SCALE'
        bend.inputs['Scale'].default_value=.29
        L.new(noise.outputs[1],bend.inputs[0])
        shift=add('VectorMath',-1090,-420)
        shift.operation='ADD'
        L.new(geo.outputs[0],shift.inputs[0])
        L.new(bend.outputs[0],shift.inputs[1])
        unit=add('VectorMath',-1090,-624)
        unit.operation='SCALE'
        unit.inputs['Scale'].default_value=1./assets.info(photo)['size_m']
        L.new(shift.outputs[0],unit.inputs[0])
        L.new(unit.outputs[0],tex.inputs[0])
        remap=add('Math',-610,-560)
        remap.operation='MULTIPLY_ADD'
        remap.inputs[1].default_value=1.876
        remap.inputs[2].default_value=.604
        L.new(tex.outputs[0],remap.inputs[0])
        total=add('Math',-407,170)
        total.operation='MULTIPLY'
        L.new(remap.outputs[0],total.inputs[0])
        L.new(value,total.inputs[1])
        value=total.outputs[0]
    # Long pale wash from dry silt leaching through softer outer plaster.
    # Tie the wet line to the local footing height of each building.
    def mul(a,b,x,y):
        n=add('Math',x,y)
        n.operation='MULTIPLY'
        L.new(a,n.inputs[0])
        L.new(b,n.inputs[1])
        return n.outputs[0]
    stretch=add('VectorMath',-1690,710)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(3.47,3.16,.679)
    L.new(geo.outputs['Position'],stretch.inputs[0])
    wash=add('TexNoise',-1480,710)
    wash.inputs['Scale'].default_value=1.086
    wash.inputs['Detail'].default_value=2.7
    wash.inputs['Distortion'].default_value=.425
    L.new(stretch.outputs[0],wash.inputs[0])
    chalk=mapped(wash.outputs[0],.741,1.236,-1240,734)
    value=mul(value,chalk,-426,399)
    uv=add('TexCoord',-1690,1037)
    sep=add('SeparateXYZ',-1480,993)
    L.new(uv.outputs['Object'],sep.inputs[0])
    tide=add('Math',-1260,991)
    tide.operation='ADD'
    L.new(sep.outputs['Z'],tide.inputs[0])
    L.new(mapped(trowel,-.283,.284,-993,-69),tide.inputs[1])
    # Plinths and repairs were made at different water levels. Let the
    # irregular high-water stain cross several patches of the newer skim.
    lot=add('ObjectInfo',-1660,1410)
    high=add('MapRange',-1420,1410)
    high.inputs['To Min'].default_value=.69
    high.inputs['To Max'].default_value=1.32
    L.new(lot.outputs['Random'],high.inputs[0])
    z_wet=mul(tide.outputs[0],high.outputs[0],-1130,1310)
    salt=add('ValToRGB',-864,980)
    L.new(z_wet,salt.inputs[0])
    ramp=salt.color_ramp
    ramp.elements[0].color=(.433,.392,.364,1)
    for at,col in ((.262,(.565,.523,.536)),(.509,(.713,.688,.647)),(.624,(.504,.476,.429)),
                   (.688,(1.194,1.213,1.314)),(.763,(1.102,1.164,1.218)),(.889,(.978,.969,.964))):
        ramp.elements.new(at).color=(*col,1.)
    # A different scale from the 1.5 m photographed, broken plaster.
    # Long islands of the original sandy whitewash survive above the
    # splash line, broken at their edges by the coarse mud underneath.
    strata=add('VectorMath',-1940,1968)
    strata.operation='MULTIPLY'
    strata.inputs[1].default_value=(.207,.207,.402)
    L.new(geo.outputs[0],strata.inputs[0])
    coat=add('TexNoise',-1709,1972)
    L.new(strata.outputs[0],coat.inputs[0])
    coat.inputs['Scale'].default_value=1.03
    coat.inputs['Roughness'].default_value=.692
    coat.inputs['Detail'].default_value=5.64
    coat.inputs['Distortion'].default_value=.277
    patch=add('MapRange',-1470,1980)
    patch.inputs[1].default_value=.444
    patch.inputs[2].default_value=.523
    L.new(coat.outputs[0],patch.inputs[0])
    adhesion=add('MapRange',-1159,1660)
    adhesion.inputs[1].default_value=.62
    adhesion.inputs[2].default_value=.929
    adhesion.inputs[3].default_value=.073
    L.new(z_wet,adhesion.inputs[0])
    painted=add('Attribute',-1150,1955)
    painted.attribute_name=SKIM
    remnant=mul(patch.outputs[0],painted.outputs['Fac'],-876,1883)
    skim=add('MixRGB',-594,1426)
    L.new(mul(remnant,adhesion.outputs[0],-836,1603),skim.inputs[0])
    L.new(pig,skim.inputs[1])
    skim.inputs[2].default_value=(.589,.531,.476,1)
    deposited=add('VectorMath',-440,752)
    deposited.operation='MULTIPLY'
    L.new(skim.outputs[0],deposited.inputs[0])
    L.new(salt.outputs[0],deposited.inputs[1])
    pig=deposited.outputs[0]
    # Scaly skim polished off in small patches. At grazing angles the
    # remaining upper coat catches the sun along its worn edge.
    flake=add('TexNoise',-1470,-854)
    flake.inputs['Scale'].default_value=4.96
    flake.inputs['Detail'].default_value=3.48
    flake.inputs['Roughness'].default_value=.597
    flake.inputs['Distortion'].default_value=.176
    L.new(geo.outputs['Position'],flake.inputs[0])
    boundary=add('ValToRGB',-1128,-918)
    L.new(flake.outputs[0],boundary.inputs[0])
    worn=boundary.color_ramp
    worn.elements[0].color=(.777,.715,.692,1)
    worn.elements[1].color=(1.032,1.063,1.117,1)
    for at,col in ((.409,(.817,.752,.719)),(.478,(1.027,1.011,.988)),
                   (.58,(1.042,1.057,1.094)),(.605,(1.161,1.196,1.263))):
        worn.elements.new(at).color=(*col,1)
    dry=add('VectorMath',-178,693)
    dry.operation='MULTIPLY'
    L.new(boundary.outputs[0],dry.inputs[0])
    L.new(pig,dry.inputs[1])
    pig=dry.outputs[0]
    relief=add('Bump',-494,-874)
    relief.inputs['Strength'].default_value=.356
    relief.inputs['Distance'].default_value=.018
    L.new(boundary.outputs[0],relief.inputs['Height'])
    tint=add('VectorMath',-181,320)
    tint.operation='SCALE'
    L.new(pig,tint.inputs[0])
    L.new(value,tint.inputs['Scale'])
    L.new(tint.outputs[0],bs.inputs[0])
    bump=add('Bump',-175,-258)
    bump.inputs['Strength'].default_value=.618
    bump.inputs['Distance'].default_value=.053
    L.new(relief.outputs[0],bump.inputs['Normal'])
    L.new(trowel,bump.inputs['Height'])
    L.new(bump.outputs[0],bs.inputs['Normal'])
    return m


def clay_without_map():
    return plaster()


def materials():
    import supplied
    wall=supplied.take('VILLAGE',plaster,clay_without_map)
    return (wall,material('Palm and rushes',.82),
            material('Flax and cotton',.92),material('Fired clay',.68),lime_surface())


class Batch:
    """Local vertex welding, material slots and per-face colour for a single site."""
    def __init__(self):
        self.vertices=[]
        self.lookup={}
        self.faces=[]
        self.pigments=array('f')
        self.skim=array('f')
        self.amount=0.
        self.slots=[]
        self.smooth=[]

    def vertex(self,p):
        p=tuple(p)
        i=self.lookup.get(p)
        if i is None:
            i=len(self.vertices)
            self.lookup[p]=i
            self.vertices.append(p)
        return i

    def face(self,pts,c,k=EARTH,smooth=False):
        ids=tuple(dict.fromkeys(self.vertex(p) for p in pts))
        if len(ids)<3:return
        self.faces.append(ids)
        self.skim.append(self.amount)
        self.slots.append(k)
        self.smooth.append(smooth)
        self.pigments.extend((*c,1.)*len(ids))

    def join(self,a,b,c,k=EARTH,smooth=False,closed=True):
        for i in range(len(a) if closed else len(a)-1):
            j=(i+1)%len(a)
            self.face((a[i],a[j],b[j],b[i]),c,k,smooth)

    def solid(self,a,b,c,k=EARTH):
        self.face(reversed(a),c,k)
        self.join(a,b,c,k)
        self.face(b,c,k)

    def box(self,x,y,z,w,d,h,c,k=EARTH,angle=0,taper=1.,bias=(0,0)):
        def loop(scale,b):
            co,si=cos(angle),sin(angle)
            return [(x+scale*(co*i-si*j)+b*bias[0],y+scale*(si*i+co*j)+b*bias[1],z+b*h)
                    for i,j in ((-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2))]
        self.solid(loop(1,0),loop(taper,1),c,k)

    def lathe(self,x,y,z,profile,c,k=EARTH,n=16,angle=0,flat=False):
        a=None
        for h,r in profile:
            b=[(x+r*cos(angle+i*2*pi/n),y+r*sin(angle+i*2*pi/n),z+h) for i in range(n)]
            if a is None:self.face(reversed(b),c,k)
            else:self.join(a,b,c,k,not flat)
            a=b
        self.face(a,c,k)

    def pole(self,a,b,r,c=TIMBER,rb=None,n=6,k=WOOD):
        a,b=Vector(a),Vector(b)
        axis=(b-a).normalized()
        helper=Vector((0,0,1) if abs(axis.z)<.86 else (1,0,0))
        p=axis.cross(helper).normalized()
        q=axis.cross(p)
        ring=[p*cos(i*2*pi/n)+q*sin(i*2*pi/n) for i in range(n)]
        if rb is None:rb=r*.89
        self.solid([a+v*r for v in ring],[b+v*rb for v in ring],c,k)

    def cane(self,pts,radii,c,n=3):
        """Continuous bent stem. Share rings so no internal caps remain."""
        pts=[Vector(p) for p in pts]
        last=None
        u=Vector((0,0,1)) if abs((pts[-1]-pts[0]).normalized().z)<.92 else Vector((1,0,0))
        for i,(p,rad) in enumerate(zip(pts,radii)):
            along=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            v=along.cross(u).normalized()
            u=v.cross(along).normalized()
            ring=[p+rad*(u*cos(j*2*pi/n)+v*sin(j*2*pi/n)) for j in range(n)]
            if last:self.join(last,ring,c,WOOD)
            else:self.face(reversed(ring),c,WOOD)
            last=ring
        self.face(last,c,WOOD)

    def finish(self,site,name,loc=(0,0,0),angle=0,parent=None):
        name=PREFIX+name
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices,[],self.faces)
        for slot in site.mats:mesh.materials.append(slot)
        mesh.polygons.foreach_set('material_index',array('i',self.slots))
        mesh.polygons.foreach_set('use_smooth',array('b',self.smooth))
        pigments=mesh.color_attributes.new(name=ATTR,type='FLOAT_COLOR',domain='CORNER')
        pigments.data.foreach_set('color',self.pigments)
        if any(self.skim):
            skim=mesh.attributes.new(name=SKIM,type='FLOAT',domain='FACE')
            skim.data.foreach_set('value',self.skim)
        mesh.update()
        obj=bpy.data.objects.new(name,mesh)
        site.collection.objects.link(obj)
        obj.parent=parent
        obj.location=loc
        obj.rotation_euler.z=angle
        site.count+=len(self.faces)
        return obj


class Village:
    def __init__(self):
        self.collection=bpy.data.collections.new('VILLAGE')
        bpy.context.scene.collection.children.link(self.collection)
        self.mats=materials()
        self.count=0


class House:
    """A single volume. Local z=0 is the pad, or the floor of a rooftop room."""
    def __init__(self,site,group,index,pad,label='',offset=(0.,0.,0.)):
        x,y,w,d,h,angle=pad
        self.site=site
        self.name=group+str(index)+label
        self.group=group
        self.i=index
        self.angle=radians(angle)
        self.xyz=self.relative((x,y,base.land_z(x,y)),*offset)
        self.w,self.d,self.h=w,d,h
        self.up=label=='_Loft'
        self.attach=label=='_Bay'
        self.seed=SEED+1000*ord(group)+31*index+int(self.attach)*719+int(self.up)*838
        self.front=DOORS[group][index]
        self.clay=MUD[STRATA[group][index]]
        # The darker clay belongs to the high house at the bend. Its
        # neighbouring store room was replastered more recently.
        if self.name=='A3':self.clay=(.22,.125,.076)
        if self.name=='A6':self.clay=(.294,.214,.171)
        if self.name=='A2':self.clay=(.326,.195,.091)
        if self.name=='A8':self.clay=(.162,.109,.075)
        if self.name=='A10':self.clay=(.279,.179,.116)
        # Island C faces the backlight. The western walls of its two outer
        # compounds have a pale coat of lime beaten into the mud.
        if self.name in ('C6','C0'):
            self.clay=mix(self.clay,LIME,.257 if self.name=='C6' else .18)
        self.roof=h-COPING.get(self.name,self.rng(0).uniform(.215,min(.54,h-2.37)))
        self.chamfer=self.rng(1).uniform(.108,.228)
        self.closed=set()
        # Batter measured as horizontal retreat in metres per metre up.
        slopes=self.rng(73)
        self.batter=[slopes.uniform(.006,.048) for _ in range(4)]
        self.extension=0.
        self.m=Batch()

    def rng(self,n):return Random(self.seed+n)
    def span(self,side):return self.d if side%2 else self.w
    def relative(self,origin,u,v,z):
        c,s=cos(self.angle),sin(self.angle)
        x,y,t=origin
        return x+c*u-s*v,y+s*u+c*v,z+t
    def world(self,u,v,z):return self.relative(self.xyz,u,v,z)

    def at(self,side,u,b,z):
        t=self.span(side+1)*.5+b
        return ((u,-t,z),(t,u,z),(-u,t,z),(-t,-u,z))[side]

    def box(self,side,u,b,z,w,d,h,c,k=EARTH,**kw):
        self.m.box(*self.at(side,u,b,z),w,d,h,c,k,angle=side*pi/2,**kw)

    def weathered(self,p):
        x,y,z=p
        def pull(t,a,s):
            q=.5+t/a
            neg=0. if s in self.closed else self.batter[s]
            pos=0. if (s+2)%4 in self.closed else self.batter[(s+2)%4]
            return t+((1.-q)*neg-q*pos)*max(0,z)
        return pull(x,self.w,3),pull(y,self.d,0),z

    def batter_walls(self):
        # Taper walls, plaster, doors, lintels, pegs and jambs together. A
        # party wall keeps its plane so the junction can't open up at the top.
        self.m.vertices=[self.weathered(p) for p in self.m.vertices]
        self.m.lookup={p:i for i,p in enumerate(self.m.vertices)}

    def finish(self):
        return self.m.finish(self.site,self.name+'_Walls',self.xyz,self.angle)


def volumes(site,group,index,pad):
    x,y,w,d,h,angle=pad
    H=House(site,group,index,pad)
    n=H.name
    if n in UPPER:
        lower,ox,oy,uw,ud,door=UPPER[n]
        H=House(site,group,index,(x,y,w,d,lower,angle))
        U=House(site,group,index,(x,y,uw,ud,h-H.roof,angle),'_Loft',(ox,oy,H.roof))
        U.front=door
        U.clay=mix(H.clay,LIME,.178) if n=='C4' else mix(H.clay,MUD[1],.55)
        yield H
        yield U
    elif n in BAYS:
        side,width,height,stagger=BAYS[n]
        ax,ay=((0,-1),(1,0),(0,1),(-1,0))[side]
        over=H.span(side+1)-width
        main=House(site,group,index,(x,y,w-abs(ax)*over,d-abs(ay)*over,h,angle),
                   offset=(ax*over/2,ay*over/2,0))
        # The two skins overlap a hand's breadth at the party wall.
        dx,dy=-ax*(width/2-.031)-ay*stagger,-ay*(width/2-.031)+ax*stagger
        annex=House(site,group,index,(x,y,w-abs(ax)*width-abs(ay*stagger*2),
                    d-abs(ay)*width-abs(ax*stagger*2),height,angle),'_Bay',(dx,dy,0))
        annex.front=(side+2)%4
        annex.clay=(.316,.236,.18) if n=='A3' else mix(H.clay,MUD[(index+2)%len(MUD)],.65)
        annex.closed.add(side)
        main.closed.add(annex.front)
        if main.front in main.closed:main.front=(side+1)%4
        main.bay_roof=annex.roof
        yield main
        yield annex
    elif n in RECESS:
        side,offset=RECESS[n]
        ax,ay=((0,-1),(1,0),(0,1),(-1,0))[side]
        H=House(site,group,index,(x,y,w-abs(ax)*offset,d-abs(ay)*offset,h,angle),
                offset=(-ax*offset/2,-ay*offset/2,0))
        H.extension=offset
        yield H
    else:yield H


def door_center(H,s):
    return (H.span(s)/2-H.chamfer)*DOOR_POS.get(H.name,H.rng(18).uniform(-.42,.39))


def aperture_plan(H,s):
    """Mix high vents, storage openings, timber shutters and deep doorways."""
    r=H.rng(21+s)
    name=H.name
    if s in H.closed:return []
    openings=[]
    a=H.span(s)/2-H.chamfer
    if s==H.front:
        u=door_center(H,s)
        z=.158 if name in STAINS else .106
        w,h=r.uniform(.92,1.105),r.uniform(1.89,2.018)
        openings.append((u,w,z,h,True,False))
    limited=H.span(s)<4.55
    if H.up or limited:count=r.choice((1,1,2))
    elif H.group=='A':count=r.choice((1,2,2,2,3))
    else:count=r.choice((0,1,1,2,2,3))
    if name in FILLED and FILLED[name]==s:count=max(2,count)
    if name=='A3' and s==2:count=2
    if name=='A3_Bay' and s==2:return [(.413,.443,1.51,.736,False,False)]
    if name=='C6' and s==0:return [(-1.53,.711,1.48,.776,False,False)]
    if name=='C6' and s==3:
        return openings+[(-1.52,.69,1.911,.647,False,False),
                         (2.485,.446,2.089,.533,False,False)]
    if name=='A10' and s==1:count=2
    if name=='A6' and s==1:count=2
    if H.group=='C' and s in (0,3):count=max(count,1)
    if name=='A0' and s==0:count=3
    if name=='A0' and s==2:
        # A pair of high lights over the passage and one later opening
        # above the yard, recently enlarged and framed for a shutter.
        return openings+[(-2.184,.393,3.688,.424,False,False),
                         (-1.005,.466,3.574,.448,False,False),
                         (1.283,.711,3.018,.791,False,False)]
    size=r.uniform(.37,.68)
    level=H.roof-r.uniform(.86,1.23)
    if H.h<3.7 and r.random()<.46:level=r.uniform(1.31,1.52)
    for j in range(count):
        u=(j+.5)*1.55*a/count-.775*a+r.uniform(-.14,.14)
        if count==1 and s==H.front:
            u=a*(.563 if openings[0][0]<0 else -.563)
        z=level+r.uniform(-.062,.05)
        w=size*r.uniform(.91,1.18)
        h=min(H.roof-z-.195,size*r.uniform(.89,1.29))
        if z<1.10:z=1.1
        if min(w,h)<.295:continue
        # Do not cut a new aperture through an old reveal or through a ladder.
        if any(abs(u-v)<(w+vw)*.5+.265 and t+vh>z-.24 for v,vw,t,vh,*_ in openings):continue
        if LADDERS.get(name)==s and abs(u-LADDER_AT[name]*H.span(s)*.5)<w*.5+.42:continue
        if PROPS.get(name)==s and abs(u+a*.81)<.64 and z<H.h*.76:continue
        openings.append((u,w,z,h,False,False))
    if FILLED.get(name)==s:
        assert openings and not openings[-1][4],name
        openings[-1]=(*openings[-1][:-1],True)
    return openings


# Fraction of each shuttered entrance still covered in frontal projection.
# Hang the entire leaf on the jamb, swinging it inward into the passage.
DOOR_SWING={'A0':.84,'A1':.71,'A2':.414,'A3':.949,'A8':.677,'A10':.35}
N_DOOR_LEAVES=len(DOOR_SWING)


def plank_door(H,s,u,w,z,h):
    m,r=H.m,H.rng(693)
    frac=DOOR_SWING[H.name]
    a=math.acos(frac)
    width=w-.17
    height=h-.161
    def p(x,d,y):
        return H.at(s,u-width*.5+x*cos(a)+d*sin(a),
                    -.292-x*sin(a)+d*cos(a),z+.031+y-.011*x)
    timber=mix(TIMBER,REED,.08)
    paint=mix(timber,(.108,.146,.133),.82 if H.name in ('A8','A3') else .22)
    n=5 if width>.861 else 4
    # Dark foot ends and old colour bleached off the thumb side. Vary the
    # thickness of the boards as well as their width and length.
    cuts=[0]+[width*(i+r.uniform(-.116,.087))/n for i in range(1,n)]+[width]
    for j,(left,right) in enumerate(zip(cuts,cuts[1:])):
        col=tone(paint,r.uniform(.732,1.273))
        d=r.uniform(.032,.052)
        section=[(left+.004,-.038),(right-.004,-.038),(right-.004,d-.011),
                 (right-.015,d),(left+.017,d),(left+.004,d-.009)]
        bottom=r.uniform(.018,.048)
        loop=None
        for i,y in enumerate((bottom,r.uniform(.143,.298),height+r.uniform(-.006,.025))):
            ring=[p(x,b,y+r.uniform(-.009,.012)) for x,b in section]
            if not i:m.face(reversed(ring),col,WOOD)
            else:m.join(loop,ring,col if i>1 else mix(tone(col,.573),SILT,.38),WOOD)
            loop=ring
        m.face(loop,col,WOOD)
    for high in (.278,.782):
        zz=high*height
        line=[(.012,.019),(width-.029,.019),(width-.043,.095),(.013,.101)]
        m.solid([p(x,b,zz-.046) for x,b in line],[p(x,b,zz+.042) for x,b in line],
                tone(timber,.846),WOOD)
        # Fixed pivot and a wooden pin driven through the crosspiece.
        m.pole(p(.003,.004,zz),H.at(s,u-w*.52,-.266,z+zz),.037,timber,n=5)
        for x in (.049,width-.111):
            m.pole(p(x,.08,zz),p(x,.127,zz),.019,tone(timber,1.716),n=5)
    # Worn latch and horizontal slide at the hand.
    x=width-.086
    m.pole(p(x,.013,.841),p(x,.113,.866),.033,timber,n=6)
    m.pole(p(x,.11,.854),p(x-.128,.105,.942),.031,tone(timber,1.745),n=6)


def door_leaf(H,s,u,w,z,h,r):
    c=H.clay
    # A palm lintel with a separate cap bearing on each jamb.
    lift=r.uniform(.087,.143)
    H.box(s,u,.018,z+h-.032,w+.44,.199,lift,tone(TIMBER,.9),WOOD)
    if H.name in ('A3','A6','A0','B4','C4','A1'):
        H.box(s,u,.093,z+h+lift-.03,w+.53,.34,.085,tone(c,1.07))
    H.box(s,u,.145,z-.143,w+.36,.613,.161,tone(c,.69),taper=.937)
    H.box(s,u-.083,.368,z-.255,w+.49,.39,.16,tone(c,.72),taper=.945)
    if H.name in DOOR_SWING:plank_door(H,s,u,w,z,h)
    if H.name in ('A1','A6','B2','C4'):
        H.box(s,u+w*.5+.16,.128,z+h*.31,.12,.294,.114,TIMBER,WOOD)


# Short, cool passage behind the outer skin, shaded by a lintel. The deep wall
# is actually several metres behind the reveal, out of the grazing sunlight.
def passage(H,s,u,w,z,h,inset,depth,r):
    m=H.m
    c=tone(H.clay,.682)
    limit=min(H.span(1+s)-.313,r.uniform(2.49,3.71))
    def rectangle(center,half,b,bottom,top):
        rim=[H.at(s,center+x*half,-b,zz) for x,zz in ((-1,bottom),(1,bottom),(1,top),(-1,top))]
        if len(inset)>4:
            rim.extend(H.at(s,center-half,-b,base.mix(bottom,top,t)) for t in (.55,.43,.30,.185))
        return rim
    # The inside face of a door jamb opens onto a wider space.
    reach=rectangle(u,w*.773,depth+.086,z-.014,z+h+.163)
    rear=rectangle(u-.136,w*.815,limit,z-.034,z+h+.227)
    m.join(inset,reach,c)
    m.join(reach,rear,c)
    m.face(rear,tone(H.clay,.571))
    if H.group=='A':
        # Two pieces of hewn palm let in to stiffen the reveal.
        for sign in (-1,1):
            H.box(s,u+sign*(w*.5-.065),-.34,z+.02,.073,.163,h-.008,
                  tone(TIMBER,.864),WOOD)
        # A split plank behind the lintel, and a dusty worn sill.
        H.box(s,u,-.302,z+h-.103,w-.03,.258,.123,tone(TIMBER,.754),WOOD)
        H.box(s,u+.017,.263,z+.012,w+.08,.297,.047,mix(H.clay,SILT,.531),EARTH,taper=.965)


def reed_screen(H):
    """A half withdrawn mat behind the east entrance, tied up at the jamb."""
    if H.name not in ('A6','A9','C4','B0'):return
    s=H.front
    m=H.m
    u,w,z,h=aperture_plan(H,s)[0][:4]
    count=13 if H.group=='A' else 8
    tint=mix(REED,SILT,.734) if H.name!='A6' else (.169,.138,.093)
    for j in range(count):
        f=j/(count-1)
        def rib(t):
            right=u+w*.425
            return H.at(s,right-f*w*(.43-.167*sin(pi*t)), -.231+.061*sin(t*pi)+.015*cos(f*11.7),
                        z+h-.065-t*(h-.176)+f*t*.193)
        last=rib(0)
        for k in range(4):
            q=rib((k+1)/4)
            m.pole(last,q,.026,tone(tint,.84+.283*(j%3)/2),.024,4)
            last=q
    for dy in (.591,.633):
        H.box(s,u+w*.274,-.148,z+h*dy,w*.346,.116,.046,tone(TIMBER,1.363),WOOD)


# The narrow shutters turn on two pegs embedded in the jamb. These are
# pulled open out of the passage and sit at different angles to the sun.
# Values are wall number, opening centre, hinge side, angle off the reveal.
SHUTTERS={'A3':(2,-.86,-1,133),'A10':(0,1.6,1,147),'A0':(2,1.283,1,124),
          'B0':(2,-1.75,-1,164),'C6':(0,-1.53,-1,116)}
N_SHUTTERS=len(SHUTTERS)


def shutter(H,s,u,w,z,h):
    if H.name not in SHUTTERS:return
    side,anchor,hand,degrees=SHUTTERS[H.name]
    if s!=side or abs(u-anchor)>.1:return
    a=radians(degrees)
    pivot=u+hand*w*.517
    r,m=H.rng(666),H.m
    core=mix(TIMBER,(.128,.134,.105),r.uniform(.191,.76))
    def plan(distance,off,dz):
        return H.at(s,pivot+hand*(-cos(a)*distance+sin(a)*off),
                    .05+sin(a)*distance+cos(a)*off,z+dz-.046*distance)
    def board(x1,x2,b1,b2,z0,z1,col):
        def rim(at):
            pts=[plan(x,b,at) for x,b in ((x1,b1),(x2,b1),(x2,b2),(x1,b2))]
            return pts if hand<0 else pts[::-1]
        m.solid(rim(z0),rim(z1),col,WOOD)
    for j in range(3):
        board((j-.023)*w/3,(j+.948)*w/3,-.021,.022,-r.uniform(0,.025),
              h+r.uniform(.011,.041),tone(core,r.uniform(.84,1.512)))
    for t in (.149,.799):
        height=t*h
        board(.011,w*.96,-.061,-.012,height-.016,height+.024,tone(core,.68))
        H.box(s,pivot,.034,z+height-.027,.068,.163,.073,TIMBER,WOOD)
    H.box(s,u,.029,z-.068,w+.195,.181,.081,tone(H.clay,.837))


def opening(H,s,u,w,z,h,door,blocked):
    m=H.m
    name=H.name
    c=H.clay
    r=H.rng(29+s+int(41*(u+9.1)))
    depth=r.uniform(.425,.543) if door else r.uniform(.446,.607)
    def frame(b,shrink):
        return [H.at(s,u+i*(.5*w-shrink),b,z+(h-2*shrink)*j+shrink)
                for i,j in ((-1,0),(1,0),(1,1),(-1,1))]
    lip=frame(0,0)
    bevel=frame(-.056,.042 if door else .027)
    inset=frame(-depth,.072 if door else .04)
    if not door and not blocked:
        # The back of each reveal is narrower by a thumb on either side,
        # with a roughly struck sill and a timber head seated at a slight tilt.
        for rim in (bevel,inset):
            for j,(x,y,t) in enumerate(rim):
                tilt=r.uniform(-.015,.015)
                rim[j]=(x+tilt*(1-s%2),y+tilt*(s%2),t+r.uniform(-.034,.02))
    if door and name in SPALLED:
        # Break a fist-sized clod out of the lower outer corner. Dark clay
        # runs right through the depth of the broken plaster.
        for ring,out,d in ((lip,0.,0),(bevel,.025,-.114),(inset,.065,-depth)):
            ring.extend(H.at(s,u-w*.5+out+(r.uniform(.02,.145) if ring is bevel else 0),
                             d,z+t*h) for t in (.55,.43,.30,.185))
        m.join(lip,bevel,BRICK)
    else:m.join(lip,bevel,tone(c,.904))
    m.join(bevel,inset,tone(c,.73))
    if not door:
        m.face(inset,tone(TIMBER,.63),WOOD)
        if not blocked:shutter(H,s,u,w,z,h)
    if door:
        passage(H,s,u,w,z,h,inset,depth,r)
        door_leaf(H,s,u,w,z,h,r)
    elif blocked:
        H.box(s,u,-.231,z+.015,w-.03,.143,h-.025,tone(SILT,.806))
        for i in range(4):
            H.box(s,u+r.uniform(-.009,.016),-.108,z+.027+i*(h-.054)/4,w-.059,.158,
                  (h-.054)*.227,tone(mix(BRICK,H.clay,.263),r.uniform(.81,1.357)))
    elif H.group=='A':
        n=r.choice((0,0,1,2,3)) if w>.48 else 0
        if n:
            for j in range(n):
                H.box(s,u+w*((j+1)/(n+1)-.5),-.126,z-.021,.042,.078,h+.041,TIMBER,WOOD)
        if h>.63:
            H.box(s,u,.034,z-.042,w+.244,.226,.104,tone(TIMBER,1.49),WOOD)


def facade(H,s):
    r=H.rng(1+s)
    m=H.m
    a=H.span(s)/2-H.chamfer
    c=H.clay
    holes=aperture_plan(H,s)
    base_z=-.034 if H.up else -.28
    # Lower walls thicken where they've been replastered many times.
    def panel(x0,x1,z0,z1):
        if x1<=x0 or z1<=z0:return
        m.amount=COATS.get(H.name,(0.,)*4)[s]
        m.face([H.at(s,u,0,z) for u,z in ((x0,z0),(x1,z0),(x1,z1),(x0,z1))],c)
        m.amount=0.
    def patch(x0,x1,z0,z1):
        if PATCHES.get(H.name)==s:
            left,right,low,high=scar_bounds(H.name)
            # Leave a seat for the old masonry below the last coat of mud.
            if left<x1 and right>x0 and z1>low and z0<high:
                panel(x0,x1,z0,low)
                panel(x0,x1,high,z1)
                panel(x0,left,max(z0,low),min(z1,high))
                panel(right,x1,max(z0,low),min(z1,high))
                return
        panel(x0,x1,z0,z1)
    cuts={base_z,H.roof}
    for hole in holes:
        u,w,z,h=hole[:4]
        opening(H,s,*hole)
        cuts.update((z,z+h))
    cuts=sorted(cuts)
    for lo,hi in zip(cuts,cuts[1:]):
        start=-a
        for u,w,z,h,d,b in sorted(holes):
            if z<hi and z+h>lo:
                patch(start,u-w/2,lo,hi)
                start=u+w/2
        patch(start,a,lo,hi)
    # A rounded, slightly kicked-out return on each corner.
    t=(s+1)%4
    w=H.chamfer
    q=H.span(t)/2-w
    lifts=(base_z,H.roof*.34,H.roof*.81,H.roof) if H.group=='A' else (base_z,H.roof)
    prev=None
    m.amount=sum(COATS.get(H.name,(0.,)*4)[j] for j in (s,t))*.5
    for h in lifts:
        k=1-base.clamp(h/H.roof)
        ring=[H.at(s,a,0,h),H.at(s,a+w*(.71+.39*k),w*(-.29+.38*k),h),
              H.at(t,-q,0,h)]
        if prev:m.join(prev,ring,tone(c,.923),closed=False)
        prev=ring
    m.amount=0.


def parapet(H):
    m,r=H.m,H.rng(8)
    a=H.chamfer
    crest=H.h-H.roof
    depth=r.uniform(.237,.38)
    edges=[]
    corners=[r.uniform(-.064,.072) for _ in range(4)]
    for s in range(4):
        last=None
        breach=BREACH.get(H.name)==s
        if H.name=='A3' and s==2:H.mat_bearing=[]
        count=(18 if H.group=='A' else 7)
        center=LADDER_AT.get(H.name,r.uniform(-.67,.60))
        half=H.span(s)/2
        for j in range(count+1):
            v=j/count
            t=2*v-1
            height=H.h+base.mix(corners[s],corners[(s+1)%4],v)
            height+=sin(v*pi)*(.098*sin(t*5+s)+r.uniform(-.116,.12))
            if breach:height-=crest*1.14*(1-base.ease((abs(t-center)-.122)/.224))
            # Rebuilt sills are lower across the stair landings.
            for name,side,centre,width in (('A3',3,-.576,.77),('A3_Bay',1,.396,.82),('C4_Loft',1,.72,.971)):
                if H.name==name and side==s:
                    height=base.mix(H.roof+.042,height,base.ease((abs(centre-t*(half-a))-width)/.271))
            height=max(height,H.roof+.031)
            wear=min(height-H.roof,r.uniform(.039,.095))
            b=sin(v*pi)*r.uniform(-.055,.035)
            u=t*(half-a)
            arch=[H.at(s,u,0,H.roof),H.at(s,u,b,height-wear),
                  H.at(s,u,-.071+b,height),H.at(s,t*(half-depth),-depth,height-.02),
                  H.at(s,t*(half-depth),-depth,H.roof-.03)]
            if H.name=='A3' and s==2:H.mat_bearing.append(arch)
            if last:
                m.amount=COATS.get(H.name,(0.,)*4)[s]*.68
                m.join(arch,last,H.clay,closed=False)
                m.amount=0.
            else:edges.append(arch)
            last=arch
        edges.append(last)
    for s in range(4):
        # Join coping stones across the rounded corner, no daylight through.
        first,last=edges[(s*2+2)%8],edges[s*2+1]
        mid=[mix(p,q,.5) for p,q in zip(first,last)]
        bump=((1,-1),(1,1),(-1,1),(-1,-1))[s]
        for i in (0,1,2):
            x,y,z=mid[i]
            mid[i]=(x+bump[0]*a*.21,y+bump[1]*a*.21,z)
        m.join(first,mid,H.clay,closed=False)
        m.join(mid,last,H.clay,closed=False)


def house_body(H):
    m=H.m
    # A single roof with a proper inset behind the coping.
    m.box(0,0,H.roof-.167,H.w-.172,H.d-.172,.167,tone(H.clay,1.12))
    plinth(H)
    for s in range(4):facade(H,s)
    reed_screen(H)
    parapet(H)


# Yard wall start and end (fractions of half the frontage), height, throw
# and side that returns to the main building. A10's silt line drops almost
# 90 cm before reaching the path, so sample grade all along that footing.
WALL_RUNS={
    'A0':(.09,.97,1.24,.69,1),  'A2':(-.96,-.62,.85,.68,-1),
    'A3':(.27,.97,.94,.66,1),   'A4':(-.85,.46,1.51,.72,-1),
    'A5':(-.97,.23,.82,.645,-1),'A6':(-.63,.895,1.31,.701,1),
    'A7':(.27,.95,.79,.69,1),   'A8':(.11,.931,.695,.63,1),
    'A10':(-.91,.012,1.1,.65,-1),'B0':(.08,.94,1.16,.701,1),
    'B2':(-.96,.56,.8,.63,-1),  'B4':(.234,.915,1.31,.66,1),
    'B8':(-.92,-.31,.91,2.42,-1),'C0':(-.98,-.024,.76,.7,-1),
    'C3':(-.64,.958,1.12,1.87,1),'C6':(-.94,-.17,.89,.69,-1)}


def coping_block(H,s,u,b,z,w,d,h,r,c,returning=False):
    """A hand-sized lump in the top of a wall, corners worn in plan."""
    if returning:w,d=d,w
    pts=[(u+du*w,b+dv*d) for du,dv in ((-.45,.5),(.422,.5),(.5,.303),(.5,-.48),(-.5,-.48))]
    foot=[H.at(s,x,y,z-.024) for x,y in pts]
    upper=[H.at(s,x+r.uniform(-.023,.025),y+r.uniform(-.021,.021),z+h+r.uniform(-.016,.015)) for x,y in pts]
    H.m.solid(foot,upper,c)


def grade(H,s,u,b):
    x,y,z=H.world(*H.at(s,u,b,0))
    return base.land_z(x,y)-z


def yard_brick(H,s,u,b,z,w,d,h,col,r):
    """A chipped stretcher with corners worn round, viewed up the landing."""
    cut=r.uniform(.051,.195)
    pts=[(-.5,.19),(-.489,.5-cut),(-.403,.5),(.351,.469),(.493,.32),
         (.483,-.294),(.366,-.494),(-.5,-.477)]
    ends=[]
    for x in (-.5,.5):
        ends.append([H.at(s,u+w*(x+(.045 if x<0 else -.045)*abs(q)),
                          b+d*t+r.uniform(-.014,.014),z+h*q+r.uniform(-.009,.009))
                     for t,q in pts])
    H.m.solid(*ends,col)


def battered_foot(H,s,tops,th):
    """A coursed repair runs out where the low wall meets higher ground."""
    m,r=H.m,H.rng(224)
    prev=None
    c=mix(H.clay,SILT,.504)
    for j,(u,d) in enumerate(tops):
        edge=d+th*.5
        foot=grade(H,s,u,edge+.06)-.153
        z=base.mix(.045,-.221,j/(len(tops)-1))+r.uniform(-.091,.137)
        rim=[H.at(s,u,d-.08,foot-.17),H.at(s,u,edge+.089,foot-.154),
             H.at(s,u,edge+.072,z-.098),H.at(s,u,edge+.036,z),
             H.at(s,u,d-.08,z+.043)]
        if prev:
            m.join(rim,prev,c)
            midpoint=.5*(u+tops[j-1][0])
            for k in range(9):
                y=-.073-k*.135+.031*sin(j+k*.772)
                if y<foot-.042:break
                if y>z+.06:continue
                depth=min(.901,edge+.019+r.uniform(-.009,.023))
                yard_brick(H,s,midpoint+.084*(k%2),depth,y,r.uniform(.231,.289),
                           .103,.137,tone(c,r.uniform(.709,1.008)),r)
        else:m.face(reversed(rim),c)
        prev=rim
    m.face(prev,c)


def yard(H):
    name=H.name
    s=YARDS.get(name)
    if s is None:return
    m,r=H.m,H.rng(12)
    a=H.span(s)*.5
    l,t,h,distance,direction=WALL_RUNS[name]
    left,right=l*a,t*a
    c=mix(H.clay,SILT,r.uniform(.13,.67))
    th=r.uniform(.276,.398)
    wear=H.rng(227)
    # The return keys the loose end into the house. A dipped, scuffed corner
    # faces the pathway. Blocks on it sit lower than the wall cap further back.
    u=(right-.14) if direction==1 else (left+.14)
    H.box(s,u,(distance-.115)/2,min(-.44,grade(H,s,u,distance+.2)-.31),th,distance+.17,
          h+max(.44,.31-grade(H,s,u,distance+.2)),tone(c,.91),taper=.924)
    n=max(5,round((right-left)/.275))
    prev=None
    heights=[]
    tops=[]
    for j in range(n+1):
        u=base.mix(left,right,j/n)
        d=distance+.025*sin(4.4*u)+r.uniform(-.018,.018)
        foot=min(-.35,grade(H,s,u,d+th*.5)-.42)
        scuff=base.ease(1.21-((n-j) if direction<0 else j)*.38)
        top=h*(1-scuff*.265)+.071*sin(5.8*j/n)+r.uniform(-.044,.028)
        heights.append(top)
        shape=[H.at(s,u,d+th/2+.046,foot),H.at(s,u,d+th/2,top-.065),
               H.at(s,u,d+th/2-.055,top),H.at(s,u,d-th/2,top-.012),
               H.at(s,u,d-th/2-.024,foot)]
        if prev:
            m.join(shape,prev,tone(c,r.uniform(.933,1.034)))
        else:m.face(reversed(shape),c)
        prev=shape
        tops.append((u,d))
    m.face(prev,c)
    # Eroded bonding course and a few exposed stretchers on the river side.
    if H.group=='A':
        for j,((u,d),z) in enumerate(zip(tops,heights)):
            if j>=n:break
            w=(right-left)/n
            zz=.5*(z+heights[j+1])
            if r.random()<.8:
                coping_block(H,s,u+w/2,d,zz-.049,w*.967,th*.914,r.uniform(.069,.176),
                             r,tone(c,r.uniform(.83,1.23)))
            if (j<n*.43 or name=='A10') and j>0:
                for k in range(1,r.randint(2,6)):
                    if zz-.124*k<.165:break
                    width=r.uniform(.91,.976)
                    depth=r.uniform(.142,.188)
                    shade=mix(tone(c,r.uniform(.64,.976)),SILT,.116)
                    yard_brick(H,s,u+.5*w-(k%2)*w*.46,d+th*.5-.053,
                               zz-.124*k-.002,w*width,depth,.115,shade,wear)
    if name=='A10':battered_foot(H,s,tops,th)


def plinth(H):
    """Low mud and reed footing. Five waterfront homes carry a high flood mark."""
    if H.up:return
    wet=H.name in STAINS
    m,r=H.m,H.rng(27)
    c=tone(H.clay,.698 if wet else .817)
    edges={}
    m.box(0,0,-.756,H.w+.173,H.d+.173,.816,c,taper=.982)
    for s in range(4):
        if s in H.closed:continue
        if H.group!='A':
            H.box(s,0,.021,-.295,H.span(s)-.143,.134,.452,tone(c,.922))
            continue
        mid=door_center(H,s)
        a=H.span(s)/2-.09
        count=max(6,round(a*3.9))
        prev=None
        for j in range(count+1):
            u=-a+2*a*j/count
            water= .364+.069*sin(u*1.786+s)+r.uniform(-.058,.05) if wet else r.uniform(.119,.209)
            if s==H.front:water=base.mix(.087,water,base.ease((abs(u-mid)-.68)/.392))
            h=max(.084,water)
            d=r.uniform(.072,.145)
            foot=min(-.301,grade(H,s,u,d)-.235)
            profile=[H.at(s,u,d+.052,foot),H.at(s,u,d,h*.59),
                     H.at(s,u,d*.755,h),H.at(s,u,.018,h+r.uniform(.012,.041)),
                     H.at(s,u,-.036,h+r.uniform(.02,.114))]
            if prev:
                for k,col in enumerate([tone(c,.76),c,tone(c,1.09),tone(H.clay,.83)]):
                    m.face([profile[k],profile[k+1],prev[k+1],prev[k]],col)
            else:edges[s,0]=profile
            prev=profile
        edges[s,1]=prev
    for s in range(4):
        first=edges.get((s,1))
        last=edges.get(((s+1)%4,0))
        if first and last:
            # Wrap the last coat of plaster around the exposed corner.
            mid=[]
            dx,dy=((1,-1),(1,1),(-1,1),(-1,-1))[s]
            for k,b in enumerate((.069,.055,.041,.012,-.046)):
                x,y,z=mix(first[k],last[k],.5)
                mid.append((x+b*dx,y+b*dy,z))
            for p,q in ((first,mid),(mid,last)):
                for k,tint in enumerate((tone(c,.76),c,tone(c,1.09),tone(H.clay,.83))):
                    m.face((q[k],q[k+1],p[k+1],p[k]),tint)
        elif first:m.face(first,c)
        elif last:m.face(reversed(last),c)


def palm_end(m,p0,p1,radius,color,r):
    """Split outer end of a palm joist, with a rough adzed bearing surface."""
    p0,p1=Vector(p0),Vector(p1)
    axis=(p1-p0).normalized()
    u=Vector((0,0,1)).cross(axis).normalized()
    v=axis.cross(u)
    n=9
    c=[tone(color,r.uniform(.676,1.254)) for _ in range(n)]
    radial=[]
    for i in range(n):
        a=i*2*pi/n+r.uniform(-.071,.095)
        x,y=cos(a),sin(a)
        y=max(-.796,y*.927)
        radial.append((u*x+v*y)*radius*r.uniform(.851,1.138))
    end_slope=r.uniform(-.32,.342)
    wear=[axis*(r.uniform(-.019,.031)+end_slope*d.z) for d in radial]
    middle=p0.lerp(p1,.644)+u*r.uniform(-.014,.021)+v*r.uniform(-.022,.008)
    first=[p0+d*1.101 for d in radial]
    mid=[middle+d*r.uniform(.937,1.081) for d in radial]
    last=[p1+d*.935+dw for d,dw in zip(radial,wear)]
    core=[p1+d*.696+dw*.647+axis*.008 for d,dw in zip(radial,wear)]
    split=r.randrange(n)
    core[split]=p1+radial[split]*.25-axis*.019
    m.face(reversed(first),color,WOOD)
    for i in range(n):
        j=(i+1)%n
        for a,b in ((first,mid),(mid,last)):
            m.face((a[i],a[j],b[j],b[i]),c[i],WOOD)
        m.face((last[i],last[j],core[j],core[i]),
               tone(c[i],.612 if i==split else 1.152),WOOD)
    m.face(core,mix(color,REED,r.uniform(.143,.474)),WOOD)


def clay_socket(H,s,u,z,radius,r):
    """Packer's thumbprints around a pole where the render has been remade."""
    shade=tone(H.clay,r.uniform(.743,1.11))
    last=None
    for b,f in ((-.029,2.063),(.032,1.726),(.065,1.247),(.032,.968)):
        ring=[]
        for j in range(8):
            a=j*pi*.25
            k=f*radius*r.uniform(.912,1.138)
            ring.append(H.at(s,u+k*cos(a),b+r.uniform(-.013,.012),
                             z+k*sin(a)*.836-.261*radius))
        if last:H.m.join(last,ring,shade)
        last=ring


def joists(H):
    n=H.name
    s=BEAMS.get(n)
    if s is None:return
    r=H.rng(13)
    fiber=H.rng(739)
    count=r.randint(5,9)
    # Cut joist ends emerging through plaster with an occasional kink.
    # Keep one rung's width clear on either side of a ladder.
    bent=False
    for j in range(count):
        u=H.span(s)*(.782*(j/(count-1)-.5))+r.uniform(-.092,.093)
        z=H.roof-r.uniform(.107,.181)
        ra=r.uniform(.063,.109)
        if LADDERS.get(n)==s and abs(u-LADDER_AT[n]*H.span(s)/2)<.531:continue
        if any(abs(u-x)<w/2+.09 and zz+hh>z-.09 for x,w,zz,hh,*_ in aperture_plan(H,s)):continue
        if n=='A6' and j==1:continue
        start=H.at(s,u,-.251,z)
        end=H.at(s,u+r.uniform(-.093,.098),r.uniform(.246,.658),z+r.uniform(-.086,.042))
        color=tone(TIMBER,r.uniform(.77,1.717))
        if n in BENT and not bent and j>=2:
            bend=H.at(s,u,.327,z-.048)
            H.m.pole(start,bend,ra,color)
            start=bend
            end=H.at(s,u+.172,.884,z-.299)
            bent=True
        if H.group=='A':
            palm_end(H.m,start,end,ra,color,fiber)
            if fiber.random()<.541:clay_socket(H,s,u,z,ra,fiber)
        else:H.m.pole(start,end,ra,color,rb=ra*.954,n=7)
    if n in BENT:assert bent


def ladder(H):
    s=LADDERS.get(H.name)
    if s is None:return
    m,r=H.m,H.rng(16)
    u=H.span(s)*.5*LADDER_AT[H.name]
    at=r.uniform(.709,.884)
    foot=min(-.019,grade(H,s,u,at)-.073)
    lean=r.uniform(-.137,.182)
    if H.name=='A2':lean=.397
    if H.name=='A10':lean=-.339
    depth=r.uniform(.261,.314)
    color=tone(TIMBER,r.uniform(.87,1.28))
    bow=r.uniform(-.059,.07)
    def locator(z,i):
        f=(z-foot)/(H.roof-foot)
        t=math.sin(pi*f)
        x=u+lean*(1-f)+i*depth*(1.1-.157*f)+t*bow
        b=base.mix(at,.039,f)+t*(.035*i+.021)
        return Vector(H.weathered(H.at(s,x,b,z)))
    for side in (-1,1):
        extension=r.uniform(.49,.856)
        rail=[locator(base.mix(foot,H.roof+extension,i/5),side) for i in range(6)]
        for i,(a,b) in enumerate(zip(rail,rail[1:])):
            m.pole(a,b,.068-.004*i,color,.065-.004*i,n=7)
    n=round((H.roof-foot)/.31)
    for i in range(1,n+1):
        rise=(i+r.uniform(-.106,.105))/n
        z=base.mix(foot,H.roof-.051,rise)
        begin,end=locator(z,-1),locator(z+r.uniform(-.033,.029),1)
        direction=(end-begin).normalized()
        new=r.random()<.147
        stain=tone(TIMBER,r.uniform(1,1.593)) if not new else tone(REED,.702)
        m.pole(begin-direction*r.uniform(.097,.143),end+direction*r.uniform(.079,.156),.045,
               stain,rb=.043,n=6)
        if i in (2,n-1):
            for pt in (begin,end):
                m.pole(pt-Vector((0,0,.081)),pt+Vector((0,0,.055)),.081,tone(REED,.646),rb=.08,n=7)


# Debris-free scars where the outer mud and straw render has fallen away.
# Centre, nominal width, first course, count. Narrow bricks are 28 x 14 x 8 cm.
BRICK_LOSSES={'A3':(.631,2.896,.275,14),'A6':(1.947,2.184,.308,12),
              'A8':(1.37,3.914,.232,13),'A10':(-.201,3.747,.193,17)}
LIME_LOSSES={'A0':(.766,1.31,2.68),'A1':(-.736,.785,1.49),'A2':(-.015,.728,1.74),
             'A3':(.027,.928,1.609),'A5':(-.169,.647,1.46),'A6':(.357,.784,1.936),
             'A8':(2.377,1.043,1.434),'A10':(-1.831,.742,1.812),
             'B4':(1.16,1.182,1.965),'C3':(-1.971,1.327,1.681)}
# Buttress position, base width, depth & share of wall height.
FOOTINGS={'A1':(-2.772,.94,.531,.688),'A3':(-1.786,.742,.739,.621),
          'A6':(-2.551,.86,.738,.889),'A8':(-2.64,.62,.515,.72),
          'A10':(-2.89,.941,.759,.78),'B0':(-2.333,.837,.71,.719)}


def scar_bounds(name):
    u,w,z,rows=BRICK_LOSSES[name]
    return u-w*.5,u+w*.5,z,z+rows*.096


def exposed_brick(H):
    """An irregular, recessed loss of the plaster skin, down to mud brick.

    Each strip runs from full plaster to dust, over the broken return to
    the bedding. Lay the courses behind it so no brick floats on the wall.
    """
    r=H.rng(61)
    m=H.m
    s=PATCHES[H.name]
    u,w,z,rows=BRICK_LOSSES[H.name]
    left,right,bottom,top=scar_bounds(H.name)
    def rectangle(b):
        return [H.at(s,x,b,h) for x,h in ((left,bottom),(right,bottom),(right,top),(left,top))]
    bed=mix(SILT,BRICK,.29)
    # Most of the old pale skim has stayed in the sheltered joints on A3.
    if H.name=='A3':bed=mix(bed,H.clay,.14)
    backing=rectangle(-.117)
    m.face(backing,bed)
    m.join(rectangle(0),backing,H.clay)
    # Long blown-out edge at the bottom, thinning irregularly towards
    # the upper courses. The rough middle coat is lighter at the break.
    random_side=r.choice((-1,1))
    phase=r.uniform(0,5)
    margin=mix(H.clay,SILT,.33)
    coat=mix(H.clay,LIME,.096)
    extents=[]
    prev=[None,None]
    n=3*rows
    for j in range(n+1):
        y=j/n
        low=.87+.082*cos(8*y+phase)
        upper,rate={'A3':(.518,.765),'A6':(.661,.618),
                    'A8':(.298,.57),'A10':(.952,.268)}[H.name]
        fade=1-upper*base.ease((y-rate)/(1.046-rate))
        if H.name=='A6':fade*=1-.17*base.ease((.48-y)/.471)
        width=.481*w*low*fade
        center=u+random_side*w*(.158*y*y+.054*sin(11*y))
        h=base.mix(bottom,top,y)
        ext=[]
        for k,dir in enumerate((-1,1)):
            d=r.uniform(-.089,.088)+.081*sin(y*25+phase+2*k)
            boundary=left if k==0 else right
            end=center+dir*width+d
            end=max(left+.101,min(right-.101,end))
            ext.append(end)
            lip=end+dir*r.uniform(.039,.086)
            thickness=r.uniform(.023,.043)
            band=[H.at(s,boundary,0,h),H.at(s,lip,0,h),
                  H.at(s,end+dir*.02,-.008,h),H.at(s,end,-thickness,h),
                  H.at(s,end+dir*.026,-.118,h)]
            if j:
                for a,tint in enumerate((H.clay,margin,coat,bed)):
                    if a>0:tint=tone(tint,r.uniform(.868,1.128))
                    q=[prev[k][a],prev[k][a+1],band[a+1],band[a]]
                    m.face(q if k==0 else reversed(q),tint)
            prev[k]=band
        extents.append(ext)
    # Broken headers interleave with stretchers. Lose corners and a little
    # height where the previous season's water reached the bedding.
    n=math.ceil(w/.286)+2
    brick=mix(BRICK,H.clay,.31 if H.name=='A3' else .178)
    for j in range(rows):
        b=bottom+j*.096
        near=extents[3*j:3*j+4]
        x0=min(a for a,_ in near)
        x1=max(a for _,a in near)
        for i in range(n):
            x=left+.286*(i-.5*(j%2))
            if x<x0-.196 or x>x1+.197:continue
            x+=r.uniform(-.008,.008)
            size=r.uniform(.255,.279)
            ht=r.uniform(.077,.093)
            drift=r.uniform(-.009,.009)+.006
            depth=r.uniform(.042,.079)
            loss=r.uniform(.005,.051)
            tint=tone(brick,r.uniform(.781,1.263))
            if r.random()<.172:
                loss+=.042
                depth+=.021
                tint=mix(tint,bed,.45)
            polygon=[(-size*.5,.01),(size*.482,.002),(size*.493,ht*.773),
                     (size*.5-loss,ht),(-size*.466,ht*.976)]
            inset=[H.at(s,x+dx,-.122,b+drift+dz) for dx,dz in polygon]
            outer=[H.at(s,x+dx+r.uniform(-.006,.006),-depth+r.uniform(-.009,.009),
                        b+drift+dz+r.uniform(-.005,.006)) for dx,dz in polygon]
            m.join(inset,outer,tone(tint,.938))
            m.face(outer,tint)


def whitewash(H):
    r=H.rng(62)
    s=RUNS[H.name]
    u,w,length=LIME_LOSSES[H.name]
    top=H.roof-.072
    c=mix(H.clay,LIME,.72 if H.name=='A0' else r.uniform(.432,.609))
    steps=22 if H.group=='A' else 11
    prev=None
    for i in range(steps+1):
        t=i/steps
        x=u+w*(t-.5)
        # Broad handspan above, two or three longer finger-width tails below.
        span=(.35+.158*sin(14*t+1.26)+.211*sin(30*t-.9)+r.uniform(-.107,.163))*sin(pi*t)**.66
        length_here=length*(.127+span)
        depth=r.uniform(.009,.014)
        trace=[H.at(s,x+.028,-.012,top+.059),
               H.at(s,x+.028,depth,top+r.uniform(-.124,.037)),
               H.at(s,x+.014,depth,top-length_here*.424),
               H.at(s,x-.031,depth*.871,top-length_here*.81),
               H.at(s,x-.022,.004,top-length_here)]
        if prev:
            tint=mix(c,H.clay,.302 if i%6 else .136)
            H.m.join(prev,trace,tint,closed=False)
            if i%5==1:
                H.m.face((trace[-1],prev[-1],H.at(s,x-.048,.004,top-length_here-r.uniform(.087,.348))),mix(c,H.clay,.531))
        prev=trace


def buttress(H):
    r=H.rng(65)
    n=H.name
    s=PROPS[n]
    u,w,b,h=FOOTINGS[n]
    level=grade(H,s,u,b)
    base_z=min(-.23,level-.241)
    height=h*H.h
    lean=r.uniform(-.16,.183)
    m=H.m
    last=None
    for j,(z,scale,depth) in enumerate([(base_z,1.1,1.032),(.209,1.,1.),(.712,.92,.93),
                   (height*.739,.714,.581),(height,.568,.338),(height+.105,.458,.032)]):
        ring=[]
        for x,y in ((-.5,.84),(-.323,1),(.367,1),(.489,.838),(.44,-.29),(-.47,-.258)):
            ring.append(H.at(s,u+w*x*scale+lean*z/height+r.uniform(-.032,.036),
                        b*y*depth+r.uniform(-.023,.017),z+r.uniform(-.041,.041)))
        col=mix(H.clay,SILT,.61 if j<=1 else .145)
        if last:m.join(last,ring,col)
        else:m.face(reversed(ring),col)
        last=ring
    m.face(ring,mix(H.clay,SILT,.31))


def defects(H):
    n=H.name
    if n in PATCHES:exposed_brick(H)
    if n in RUNS:whitewash(H)
    if n in PROPS:buttress(H)
    if n in JAMBS:renewed_jambs(H)


# Breadth of the old coat on either side, spread above the head,
# lime content. The tomb entrance is still washed every spring. At
# the landing, the jambs have been touched up with silty marl.
JAMBS={'A0':(.433,.309,.44,.751),
       'A6':(.224,.366,.335,.337),
       'A10':(.378,.255,.192,.396)}


def renewed_jambs(H):
    s=H.front
    left,right,rise,level=JAMBS[H.name]
    u,w,z,h=aperture_plan(H,s)[0][:4]
    m,r=H.m,H.rng(1219)
    coat=mix(H.clay,(.697,.586,.454),level)
    # Run the new plaster out into an uneven feather edge. The old
    # exposed reveal stays visible inside the repaired area.
    for side,breadth in ((-1,left),(1,right)):
        edge=u+w*.5*side
        last=None
        phase=r.uniform(-2.,1.)
        for j in range(23):
            t=j/22
            y=z+h*t
            wide=breadth*(.92+.14*sin(5*t+phase)+.137*sin(15*t)+r.uniform(-.116,.115))
            lost=base.ease((.38-t)/.337)*(.37+.46*(side<0))
            contact=base.ease((.245-abs(t-.49))/.175) if side==1 else 0.
            wide*=1-lost-.31*contact
            depth=r.uniform(.025,.049)
            gap=.016+.061*contact+.027*lost
            wide=max(wide,gap+.121)
            rim=[(gap,-.013),(gap+.022,depth*.8),(.5*(wide+gap),depth),
                 (wide-.03,.024),(wide,.009),(wide+.009,-.012)]
            xsec=[H.at(s,edge+a*side,b,y) for a,b in rim]
            if last:
                tint=mix(coat,SILT,.163*contact+.218*lost)
                for i,value in enumerate((.714,.834,.993,.827,.776)):
                    quad=[last[i],last[i+1],xsec[i+1],xsec[i]]
                    m.face(quad if side>0 else quad[::-1],tone(tint,value*r.uniform(.907,1.075)))
            last=xsec
    # Above the door the brush followed the top of the hewn lintel.
    last=None
    for j in range(22):
        t=j/21
        x=u-.5*w-left+(left+w+right)*t
        width=rise*(.983+.12*sin(t*12.724)+r.uniform(-.11,.097))
        y=z+h
        high=y+width
        strip=[H.at(s,x,-.032,y-.014),H.at(s,x,.033,y-.006),
               H.at(s,x,.046+.018*sin(t*11),high-.059),
               H.at(s,x,.01,high),H.at(s,x,-.019,high+.014)]
        if last:m.join(strip,last,tone(coat,r.uniform(.946,1.063)),closed=False)
        last=strip


# Earth only within the apron of the wall. BANKS supplies all open ground.
# The raised side of the threshold faces the room and the outer lip feathers
# into the actual grade. Don't bridge the path, the lane, or a neighbour's pad.
APRONS={
    'A0':(1,2),'A1':(2,),'A2':(2,),'A3':(0,1,2),'A3_Bay':(2,),
    'A4':(1,2),'A5':(0,1),'A6':(0,1),'A7':(0,1),'A8':(0,1),
    'A9':(0,1),'A10':(0,1),'B0':(2,3),'B1':(2,),'B4':(3,),
    'B8':(3,),'C0':(3,),'C3':(0,3),'C6':(0,3),'C7':(0,)}
# Core of material washed down from an exposed base: wall, centre, span,
# distance off the house. Avoid the passages and new brickwork.
DEBRIS= {
    'A0':(2,-2.695,1.184,.418),'A1':(2,-2.262,.853,.51),
    'A3':(1,-2.43,1.55,.385),'A3_Bay':(2,.422,.936,.43),
    'A5':(0,-1.785,2.061,.37),'A6':(1,2.277,1.421,.45),
    'A7':(0,-1.946,.743,.416),'A8':(0,-2.462,1.406,.442),
    'A9':(0,.428,1.873,.385),'A10':(0,-2.996,1.359,.732),
    'B0':(2,-2.791,1.547,.531),'C6':(0,-1.296,2.059,.409)}
N_DEBRIS=len(DEBRIS)


def toe_of_wall(H,s):
    r=H.rng(91+s)
    stretch=H.span(s)-.09
    n=round(stretch*(2.89 if H.group=='A' else 1.54))
    y=door_center(H,s)
    prev=None
    c=mix(H.clay,SILT,r.uniform(.333,.63))
    for j in range(n+1):
        u=stretch*(j/n-.5)
        deep=base.ease((abs(u-y)-.519)/.41) if s==H.front else 1.
        width=r.uniform(.346,.652) if deep>.5 else .298
        # A pinched gap near the shrine only takes a narrow fillet of mud.
        if H.name=='A0' and s==1:width=min(.279,width)
        depth=deep*(.124+.048*sin(3.06*u)+r.uniform(.015,.09))
        z=grade(H,s,u,.058)
        toe=grade(H,s,u,width)
        nodes=[H.at(s,u,width*.83,toe-.312),
               H.at(s,u,width,toe-r.uniform(.035,.079)),
               H.at(s,u,width*.719,base.mix(z,toe,.681)+depth*.203),
               H.at(s,u,.154,z+depth*.666),
               H.at(s,u,.069,z+depth),
               H.at(s,u,-.048,z+depth*.64),
               H.at(s,u,-.04,min(z,toe)-.319)]
        if prev:
            for i in range(len(nodes)-1):
                shade=mix(c,H.clay,base.clamp(.61-.184*i))
                H.m.face((nodes[i],nodes[i+1],prev[i+1],prev[i]),
                         tone(shade,r.uniform(.908,1.104)))
        else:
            H.m.face(reversed(nodes),c)
        prev=nodes
    H.m.face(nodes,c)


def chip(H,s,u,b,radius,r):
    """A broken brick end rolled down into the earth, tilted at the silt line."""
    x,y,z=H.at(s,u,b,grade(H,s,u,b))
    tilt=r.uniform(-.064,.054)
    n=r.randint(5,7)
    angle=r.uniform(-1,1)
    scale=r.uniform(.494,.928)
    h=r.uniform(.398,1.063)*radius
    col=tone(mix(H.clay,SILT,r.random()*.753),r.uniform(.611,1.301))
    last=None
    for dz,f in ((-.654,.836),(.477,1),(.943,.68)):
        ring=[]
        for j in range(n):
            phi=2*pi*j/n+angle
            q=r.uniform(.924,1.108)
            ring.append((x+cos(phi)*radius*q*f,y+sin(phi)*radius*scale*q*f,
                         z+h*(dz+r.uniform(-.21,.11))+tilt*cos(phi)*radius*3))
        if last:H.m.join(last,ring,col)
        else:H.m.face(reversed(ring),col)
        last=ring
    H.m.face(last,tone(col,1.084))


def footwork(H):
    for s in APRONS.get(H.name,()):toe_of_wall(H,s)
    if H.name not in DEBRIS:return
    r=H.rng(95)
    s,u,span,b=DEBRIS[H.name]
    n=r.randint(9,14)
    for i in range(n):
        x=u+span*(.55*r.random()-.27+.315*cos(pi*i/n))
        d=b+r.uniform(-.15,.171)
        radius=r.uniform(.078,.178) if i>2 else r.uniform(.143,.251)
        chip(H,s,x,d,max(.037,min(radius,.914-d)),r)
    if H.name=='A10':
        # The return down to the water is shored with clods from the wall.
        for j in range(14):
            d=r.uniform(.824,.932)
            radius=min(.989-d,r.uniform(.036,.154))
            x=r.choice((-2.64,-2.136,-.487))+r.uniform(-.323,.152)
            chip(H,1,x,d,radius,r)
        for j in range(12):
            chip(H,1,r.uniform(-3.087,-2.657),r.uniform(.205,.667),r.uniform(.062,.254),r)
        hold_bank(H)


def hold_bank(H):
    """A salvaged palm rib revetment below the eroded head of the landing.

    Key the timbers into the toe of the existing yard wall. Stop at the
    high ground before the ladder. The lower pieces have darkened in mud.
    """
    r,m=H.rng(708),H.m
    s=1
    for i in range(5):
        left=-2.598+r.uniform(-.151,.079)
        right=.054-.244*i+r.uniform(-.026,.088)
        pts=[]
        for j in range(5):
            t=j/4
            u=base.mix(left,right,t)
            b=.86+.023*sin(i+u*4.28)+r.uniform(-.017,.023)
            z=.081-.166*i+.156*t-.078*sin(pi*t)+r.uniform(-.031,.021)
            pts.append(H.at(s,u,b,z))
        m.cane(pts,[.087,.09,.085,.076,.061],
               tone(mix(TIMBER,REED,.28),1.-.121*i),6)
    for u,head,lean in ((-2.312,.37,.047),(-1.743,.143,-.059),(-.716,.394,.094),(-.314,.298,.031)):
        z=grade(H,s,u,.916)-.094
        m.cane([H.at(s,u,.916,z),H.at(s,u+.034,.901,base.mix(z,head,.43)),
                H.at(s,u+lean,.887,head)],(.069,.078,.057),tone(TIMBER,r.uniform(.673,1.182)),6)


# Low sitting ledges of packed silt. The front has been built up in
# successive repairs. Keep the steps and the ladder feet unobstructed.
# Side, centre, width, height above local pad, depth from original wall.
SEATS={'A2':(2,.497,1.487,.456,.689),
       'A3':(1,-2.29,1.688,.407,.673),
       'A9':(0,-.552,3.518,.493,.772)}


def sitting_ledge(H):
    if H.name not in SEATS:return
    s,u,w,h,d=SEATS[H.name]
    m,r=H.m,H.rng(809)
    earth=mix(SILT,H.clay,.457)
    seat=mix(earth,FLAX,.216 if H.name=='A9' else .339)
    n=math.ceil(w/.249)
    last=None
    for j in range(n+1):
        t=j/n
        x=u+w*(t-.5)
        worn=base.ease((t-.71)/.29)+base.ease((.183-t)/.183)
        top=h-worn*.083+.028*sin(t*7.1)+r.uniform(-.018,.018)
        b=d+r.uniform(-.048,.039)-worn*.144+.042*sin(t*5.27)
        z=grade(H,s,x,b)-.199
        section=[(-.064,z),(b+.064,z),(b+.023,top-.165),
                 (b-.014,top-.089),(b-.057,top-.021),
                 (b-.151,top),(.136,top+.019),(-.072,top+.094)]
        strip=[H.at(s,x,p,q) for p,q in section]
        if last:
            for i,c in enumerate((SILT,earth,earth,mix(earth,seat,.64),seat,seat,seat)):
                m.face((last[i],strip[i],strip[i+1],last[i+1]),tone(c,r.uniform(.911,1.11)))
            if j not in (1,n) and (j<4 or j>n-3):
                coping_block(H,s,x-.44*w/n,b-.054,top-.214,.93*w/n,.139,.125,r,
                             tone(BRICK,r.uniform(.88,1.16)))
        else:m.face(strip,earth)
        last=strip
    m.face(reversed(strip),earth)


def fuel_rack(H):
    """The shaded north face of the end house.

    A strip of cut date branches kept up off wet ground under a narrow
    rain hood. The transverse bearers are bedded in the wall. The right
    ends of the sticks jut over a pair of rough uprights. Split reeds
    lean against the left bay. All of it fits in the one metre verge.
    """
    if H.name!='A3':return
    s=2
    m,r=H.m,H.rng(944)
    left,right=-2.108,.991
    def p(x,b,z):return Vector(H.at(s,x,b,z))
    def crown(x,b):
        return 2.487-.082*x-.238*b-.08*cos(1.81*x)
    def stake(a,b,d):
        m.pole(a,b,d,tone(TIMBER,r.uniform(.699,1.476)),.854*d,n=6)
    for x in (left+.219,right-.16):
        pos=x+r.uniform(-.173,.127)
        low=p(pos,.649,grade(H,s,pos,.649)-.135)
        top=p(x,.671,crown(x,.671)+.149)
        m.cane([low,low.lerp(top,.417)+Vector((.046,.013,0)),top],
               [.104,.085,.067],tone(TIMBER,1.218),6)
        stake(p(x,.656,crown(x,.65)-.53),p(x,-.034,crown(x,0)-.045),.046)
        stake(p(x,.663,crown(x,.664)-.154),p(x,.664,crown(x,.664)-.042),.114)
    # Recessed shelf, then three uneven tiers of wood. The shelf ends
    # extend into the posts but don't touch the shutter above.
    for x in (left+.211,right-.151):
        stake(p(x,-.081,.428),p(x,.776,.362),.084)
    for i in range(6):
        d=.079+i*.109
        stake(p(left,d,.511-d*.099),p(right,d,.504-d*.105),.062)
    for j in range(4):
        for i in range(5-j):
            b=.134+.12*i+.042*j
            z=.613+.124*j-.082*b
            z0=z+r.uniform(-.052,.018)
            start=p(left+.437+r.uniform(-.19,.297),b,z0)
            end=p(right+r.uniform(-.322,.28)-.134*j,b+r.uniform(-.061,.041),z+r.uniform(.01,.176))
            middle=start.lerp(end,.56)+Vector((.012,.017,r.uniform(-.044,.027)))
            m.cane((start,middle,end),(.092,.067,.047),straw_color(r),5)
    # Bent split canes loosely collected at shoulder height. A bare end
    # of the rack leaves the old exposed brickwork visible behind.
    for j in range(22):
        t=(j+r.random())/22
        x=left+.024+1.178*t
        b=r.uniform(.759,.887)
        z=r.uniform(1.486,2.217)
        deep=.707+.087*cos(8*t)
        points=(p(x,b,-.072),p(x+.123,b+.035,.613),
                p(x+.254,.838,1.354),p(x+.46+.102*cos(t*17),deep,z))
        m.cane(points,[.046,.045,.042,.027],straw_color(r),4)
    stake(p(left+.165,.918,1.157),p(left+1.515,.876,1.286),.034)
    # Out-of-square roof sticks, a thin mat below the thatch, then
    # individual bunches. Parts of the eave have shed nearly all their tips.
    for q in range(5):
        x=base.mix(left+.178,right-.1,q/4)
        stake(p(x,-.215,crown(x,0)),p(x,.877,crown(x,.877)),.075)
    for b in (.048,.646):
        xs=[base.mix(left-.118,right+.118,j/5) for j in range(6)]
        m.cane([p(x,b,crown(x,b)-.092) for x in xs],[.076]*6,TIMBER,5)
    last=None
    for j in range(19):
        x=base.mix(left,right,j/18)
        b=.726+.049*cos(4.612*x)
        w=r.uniform(.164,.249)
        profile=[p(x,-.041,crown(x,0)+.042),p(x,b,crown(x,b)+.033),
                 p(x,b+.041,crown(x,b)+w*.66),p(x,.415,crown(x,.415)+w),
                 p(x,-.032,crown(x,0)+w*.731)]
        if last:m.join(profile,last,tone(TIMBER,1.236),WOOD)
        else:m.face(profile,TIMBER,WOOD)
        last=profile
    m.face(reversed(last),TIMBER,WOOD)
    for j in range(93):
        x=base.mix(left-.135,right+.103,(j+r.random())/93)
        b=r.uniform(.702,.904)
        fall=r.uniform(.086,.394)*(.756+.557*sin(x*4.806))
        if r.random()<.128:fall+=.382
        x0=x+r.uniform(-.163,.193)
        z=crown(x,b)
        pts=[p(x0,-.042,crown(x0,0)+.122),p(x,.34,crown(x,.34)+r.uniform(.178,.307)),
             p(x,b,z+r.uniform(.081,.174)),p(x+r.uniform(-.079,.064),b+.047,z-fall)]
        m.cane(pts,[.062,.05,.047,.014],straw_color(r))
    # The two crooked lengths of old branch laid across the mat keep
    # the short stalks from lifting in the breeze.
    for i in range(2):
        xs=[base.mix(left+.026,right-.038,j/4) for j in range(5)]
        pts=[]
        for x in xs:
            b=.145+.402*i+.101*sin(x*3.75+i*.38)
            pts.append(p(x,b,crown(x,b)+.249+.036*sin(x*5.432)))
        m.cane(pts,[.062,.054,.049,.043,.036],tone(TIMBER,1.176),5)


# Split palm ribs air out against the lee wall before being tied into hurdles.
# Side, foot location on that wall, height and lean parallel to the wall.
SHEAVES={'A1':(1,3.316,2.588,-.333),
         'A10':(0,1.392,1.965,.286),'A3_Bay':(2,-.695,1.658,-.102),
         'B0':(2,2.641,1.82,-.325),'C3':(3,.779,2.041,-.272)}
N_SHEAVES=len(SHEAVES)


def drying_ribs(H):
    if H.name not in SHEAVES:return
    s,u,height,lean=SHEAVES[H.name]
    m,r=H.m,H.rng(235)
    n=19 if H.group=='A' else 12
    w=r.uniform(.282,.373)
    base_z=grade(H,s,u,.588)-.056
    def position(t,x,y):
        # Two tight waists under the lashings. The cut ends splay out.
        spread=1.+.53*max(0.,(.28-t)/.28,(t-.657)/.41)
        return H.weathered(H.at(s,u+lean*t+x*spread,.611-.416*t+y*spread,base_z+t*height))
    color=mix(REED,TIMBER,r.uniform(.43,.588))
    if H.attach:color=mix(color,SILT,.488)
    for j in range(n+4):
        a=j*2*pi/n+r.uniform(-.042,.053)
        breadth=r.uniform(.865,1.008) if j<n else r.uniform(.231,.653)
        x,y=w*breadth*cos(a),.152*breadth*sin(a)
        fin=r.uniform(.845,1.086)
        radius=r.uniform(.035,.052)
        tint=tone(color,r.uniform(.625,1.379))
        skew=r.uniform(0,pi)
        last=None
        for t,scale in ((0,1),(.28,.976),(.657,.843),(fin,.418)):
            spread=r.uniform(-.069,.069) if t==fin else 0.
            rim=[position(t,x+spread+radius*scale*cos(skew+.5*pi*i),
                          y+radius*scale*sin(skew+.5*pi*i)) for i in range(4)]
            if last:m.join(last,rim,tint,WOOD)
            last=rim
        m.face(rim,REED,WOOD)
    # The lower binding has an extra turn. Leave the short end hanging.
    for t0 in (.261,.288,.637):
        phase=r.uniform(-pi,pi)
        def turn(d):
            return [position(t0+d+.017*sin(a+phase),(w+.037)*cos(a),.184*sin(a))
                    for a in (2*pi*j/15 for j in range(15))]
        m.join(turn(0),turn(.026),tone(TIMBER,.702),WOOD)
    m.pole(position(.665,.081,.146),position(.467,.127,.23),.024,TIMBER,.018,n=4)


# Stacked portable hurdles. These lean below a window, in the shade behind
# the return, leaving the path over the landing free.
HURDLES={'C6':(3,1.987,2.017,1.563,.718,.187),
         'A7':(0,-2.177,1.637,1.798,.658,-.129),
         'A1':(1,1.137,2.151,1.293,.816,-.263),
         'B4':(3,-2.518,1.742,1.363,.619,.216)}
N_HURDLES=len(HURDLES)


def hurdle(H):
    if H.name not in HURDLES:return
    s,u,w,h,tilt,lean=HURDLES[H.name]
    m,r=H.m,H.rng(492)
    z=grade(H,s,u,tilt)
    color=mix(TIMBER,REED,r.uniform(.202,.34))
    def local(t,y,b):
        x=u+w*(t-.5)+lean*y
        at=tilt*(1-y)+.061*sin(pi*y)-.003+.026*(t-.5)
        return H.weathered(H.at(s,x,at+b,z+y*(h+.065*(t-.51))))
    # Five stakes with thin split cane woven over and under them.
    for i in range(5):
        x=i*.25
        a=local(x,-.027,0)
        b=local(x,.523,0)
        c=local(x,1 if i%2==0 else r.uniform(.879,.97),0)
        m.pole(a,b,.045,tone(color,.831),.041,5)
        m.pole(b,c,.041,color,.029,5)
    for j in range(15):
        t=.071+.053*j
        tint=tone(mix(color,REED,r.uniform(.03,.53)),r.uniform(.87,1.241))
        if j in (1,12):tint=mix(tint,SILT,.765)
        last=None
        for k in range(11):
            x=(k-1)/8 if k not in (0,10) else (-.034 if k==0 else 1.046)
            y=t+r.uniform(-.011,.011)+.013*sin(.6*k+.43*j)
            d=.054*cos(pi*((k-1)/2+j))
            q=[local(x,y+offset,d+side) for offset,side in
               ((-.022,0),(-.003,.019),(.022,0),(.017,-.016))]
            if last:m.join(last,q,tint,WOOD)
            else:m.face(reversed(q),tint,WOOD)
            last=q
        m.face(last,tint,WOOD)


# Flat roofs are working surfaces. A worn band of dried mud-rich reed
# sheeting gets repaired one strip at a time with overlapping sections.
REPAIRS={
    'A1':(-.927,-1.06,3.47,2.672,-.139),
    'A2':(1.389,1.784,3.07,1.726,-.06),
    'A6':(-1.171,.603,3.644,2.919,.09),
    'A7':(-1.41,.86,3.11,1.65,.015),
    'B0':(-1.67,-1.16,3.759,2.021,.06),
    'C4':(-1.18,-2.48,2.677,1.409,.034)}
RIB_STACKS={
    'A1':(2.221,-.964,3.02,1.637),
    'A3_Bay':(-.161,-1.473,1.723,.181),
    'A6':(-1.381,2.621,3.483,.014),
    'A9':(.441,1.729,2.191,-.226),
    'A10':(-1.692,1.639,2.82,.048),
    'B1':(1.863,.517,3.316,.705),
    'B7':(1.038,-2.724,3.43,.149),
    'C0':(.071,.466,4.353,-.616)}
N_STACKS=len(RIB_STACKS)


def local_roof(H,x,y,a):
    return lambda u,v,z:(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),H.roof+z)


def aired_mat(H):
    """One sun-faded loom mat, out to air above the wood store.

    Sample the actual chipped crest at the north wall. The deck end is
    weighted. Only the free hem below the rounded lip can move.
    """
    if H.name!='A3':return
    edge=H.mat_bearing
    r=H.rng(891)
    m=Batch()
    w=1.531
    pigment=(.398,.201,.083)
    selvedge=(.133,.065,.036)
    weft=(.476,.327,.176)
    cols=14
    grid=[]
    def section(i):
        t=i/cols
        u=.497+w*t
        # The run is measured along the outside face, before batter.
        along=(.5+.5*u/(H.w*.5-H.chamfer))*(len(edge)-1)
        left=int(along)
        row=[mix(p,q,along-left) for p,q in zip(edge[left],edge[left+1])]
        crown=row[2][2]+.018
        lip=row[1][1]-H.d*.5
        rear=row[3][1]-H.d*.5
        h=H.roof
        rib=.019*sin(19.257*t+.557)+.009*sin(t*38.9)
        start=-1.736-.193*t+.037*sin(t*16)
        end=.719+.289*t+.081*sin(7.34*t)
        rests=[(start,h+.021),(-1.53,h+.024),(-1.38,h+.029),
               (-1.17,h+.027),(-.921,h+.058),(-.754,h+.102),
               (rear-.227,base.mix(h,crown,.465)),
               (rear-.128,crown-.112),(rear-.069,crown-.025),
               (rear+.011,crown+.019),((rear+lip)*.5,crown+.025),
               (lip-.062,crown+.029),(lip-.002,crown+.014),
               (lip+.062,crown-.075)]
        out=[]
        for j,(b,z) in enumerate(rests):
            off=base.clamp((8-j)/6)
            out.append(H.weathered(H.at(2,u-.107*off,b,z+(rib*.42+.012)*off)))
        for j in range(1,8):
            q=j/7
            b=.073+rib*(1+1.1*q)+.049*q+.041*sin(4.677*t+q)
            out.append(H.weathered(H.at(2,u+.071*q+.029*q*sin(t*6),b,
                        crown-.075-(end-.075)*q+.048*sin(t*4.5)*q)))
        return [Vector(p) for p in out]
    grid=[section(i) for i in range(cols+1)]
    rows=len(grid[0])-1
    # Form both faces, including the rolled edges. The cloth is most
    # worn on the fold and at the left corner.
    lining=[]
    for line in grid:
        inner=[]
        for j,p in enumerate(line):
            tangent=(line[min(j+1,rows)]-line[max(j-1,0)]).normalized()
            inner.append(p+Vector((0,tangent.z,-tangent.y))*.018)
        lining.append(inner)
    for i in range(cols):
        for j in range(rows):
            color=pigment
            if i in (1,cols-2) or j in (1,16,18):color=selvedge
            if i in (0,cols-1) or j in (2,17,19):color=weft
            if j in (10,11,12):color=mix(color,FLAX,.183)
            m.face([grid[i][j],grid[i][j+1],grid[i+1][j+1],grid[i+1][j]],
                   tone(color,r.uniform(.843,1.108)),CLOTH,True)
            m.face([lining[i][j],lining[i+1][j],lining[i+1][j+1],lining[i][j+1]],
                   tone(color,.742),CLOTH)
        for j in (0,rows):
            side=[grid[i][j],grid[i+1][j],lining[i+1][j],lining[i][j]]
            m.face(side if not j else side[::-1],weft,CLOTH)
        if i in (1,2,12) or r.random()<.24:continue
        for k in range(3):
            p=grid[i][-1].lerp(grid[i+1][-1],(k+.338)/3)
            q=p+Vector((r.uniform(-.036,.024),r.uniform(-.024,.02),-r.uniform(.073,.211)))
            m.pole(p,q,.015,weft,.009,n=3,k=CLOTH)
    m.join(lining[0],grid[0],selvedge,CLOTH,closed=False)
    m.join(grid[cols],lining[cols],selvedge,CLOTH,closed=False)
    # Two fragments of old mud coping pin the end that's on the deck.
    for x,w0,a in ((-.659,.309,-.315),(-1.68,.392,.218)):
        H.m.box(x,1.917,H.roof+.022,w0,.184,.127,tone(H.clay,1.11),
                angle=a,taper=.84,bias=(.021,.013))
    ob=m.finish(H.site,H.name+'_Mat',H.xyz,H.angle)
    rest=ob.shape_key_add(name='On coping')
    k=ob.shape_key_add(name='Fringe')
    for b,p in zip(k.data,rest.data):
        x,y,z=p.co
        free=base.ease((H.h-.198-z)/.786)*base.ease((y-3.212)/.222)
        # A north breeze presses this hem against the wall. In the lull
        # the heavier worn corner drops away again.
        b.co=p.co+Vector((.062,-.039,.017))*free*(.74+.281*cos(x*8.36))
    t=-18
    while t<base.FRAMES+58:
        k.value=r.uniform(.059,.979)
        k.keyframe_insert('value',frame=t)
        t+=r.randint(11,26)
    shapes=ob.data.shape_keys
    shapes.name=PREFIX+H.name+'_Mat'
    shapes.animation_data.action.name=PREFIX+H.name+'_Hem'


def patchwork(H):
    if H.name not in REPAIRS:return
    x,y,w,d,a=REPAIRS[H.name]
    r,m=H.rng(74),H.m
    place=local_roof(H,x,y,a)
    count=r.choice((3,4,4))
    bed=tone(H.clay,.69)
    m.box(x,y,H.roof-.061,w*.985,d*.96,.079,bed,angle=a)
    for strip in range(count):
        u0=w*(strip/count-.5)
        u1=u0+w/count+.06
        start,end=-d*.5+r.uniform(-.125,.118),d*.5+r.uniform(-.121,.072)
        worn=r.random()<.37
        col=mix(H.clay,REED,r.uniform(.235,.85))
        col=tone(col,r.uniform(.684,1.189))
        if worn:end-=.255
        left=r.uniform(-.158,.05)
        prev=None
        for i in range(7):
            v=base.mix(start,end,i/6)
            bias=(left*i/6)+r.uniform(-.032,.029)
            height=r.uniform(.046,.084)
            pts=[place(u0+bias,v,-.011),place(u0+bias,v,height),
                 place(u1+bias,v,height+r.uniform(-.014,.03)),place(u1+bias,v,-.019)]
            if prev:m.join(pts,prev,col)
            else:m.face(reversed(pts),col)
            prev=pts
        m.face(prev,col)
        if worn:
            for j in range(10):
                u=base.mix(u0,u1,j/10)
                m.pole(place(u+left,end-.131,.033),place(u+left-.074,end+r.uniform(.092,.304),.017),
                       .026,straw_color(r),n=4)


def palm_ribs(H):
    if H.name not in RIB_STACKS:return
    x,y,l,a=RIB_STACKS[H.name]
    m,r=H.m,H.rng(80)
    place=local_roof(H,x,y,a)
    # Bottom tier beds into the dry mud, upper ribs lie in the gaps of
    # the tier below. Bound near one end, left loose at the other.
    for row,n in enumerate((6,5,3,2)):
        for j in range(n):
            u=r.uniform(-.105,.129)
            v=.114*(j-.5*(n-1))
            z=.034+.081*row
            col=mix(REED,TIMBER,r.uniform(.294,.949))
            r0=r.uniform(.053,.076)
            left=place(u-l*r.uniform(.37,.589),v+r.uniform(-.078,.064),z+r.uniform(-.027,.029))
            mid=place(u,v,z)
            right=place(u+l*r.uniform(.348,.54),v+r.uniform(-.084,.071),z+r.uniform(-.062,.061))
            m.pole(left,mid,r0,col,rb=.057,n=5)
            m.pole(mid,right,.057,col,rb=r.uniform(.02,.046),n=5)
    for t in (-.258,.215):
        last=None
        for i in range(8):
            p=place(t*l+.032*i/8,cos(i*pi/7)*.358,.067+.274*sin(i*pi/7))
            if last:m.pole(last,p,.024,mix(TIMBER,SILT,.44),n=4)
            last=p


def grain_silo(H,x,y,radius,height,cap):
    """Low, round household grain bins of Nile mud. Leave one empty."""
    m,r=H.m,H.rng(78)
    col=mix(H.clay,SILT,.353)
    last=None
    profile=[(-.039,1.06),(.094,1.01),(.577,.975),(.835,.856),(.904,.53),
             (.981,.501),(1,.352),(.861,.35),(.573,.72),(.08,.79)]
    for i,(z,rad) in enumerate(profile):
        outer=[(x+radius*rad*cos(t*pi/7)+.031*z,
                y+radius*rad*sin(t*pi/7),
                H.roof+height*z+r.uniform(-.021,.026)) for t in range(14)]
        if last:m.join(last,outer,tone(col,.817 if i>7 else 1.),EARTH,smooth=True)
        last=outer
    m.face(last,SILT)
    if cap:
        m.lathe(x+.035,y,H.roof+height-.048,[(0,radius*.524),(.084,radius*.587),(.157,radius*.032)],
                tone(REED,.847),WOOD,n=11,flat=True)


BINS={'A1':((-2.356,1.61,.686,1.093,True),),
      'A6':((1.645,2.056,.721,1.183,False),(2.981,2.467,.492,.85,True)),
      'B2':((2.945,.67,.889,1.34,True),),
      'C3':((1.616,-2.079,.768,1.145,False),)}
N_BINS=sum(len(s) for s in BINS.values())


def roof_stores(H):
    patchwork(H)
    palm_ribs(H)
    for bin_spec in BINS.get(H.name,()):grain_silo(H,*bin_spec)
    for n,load in enumerate(HARVEST.get(H.name,())):cane_load(H,n,*load)


# Cane and brush stored on low roofs. The narrow ends lie under bindings.
# x, y, length, bearing in plan, diameter, height of lower seat, free end.
HARVEST={
    'A6':((-1.29,-1.698,3.381,.101,.63,0,.184),
          (-1.71,-1.17,2.662,-.082,.54,.043,.317)),
    'B0':((2.16,.141,3.412,1.393,.894,0.,.617),),
    'B4':((-.05,-2.625,2.97,-.103,.872,0.,.264),
          (.244,-1.982,2.694,.061,.659,0.,.636)),
    'C4_Loft':((.665,.218,2.592,1.338,.589,0.,.341),),
    'C6':((1.226,-.874,3.482,-1.409,.951,0.,.668),
          (.575,-.87,2.933,-1.636,.719,0.,.426)),
    'C7':((-.927,-1.881,3.831,.079,.635,0.,.544),)}


def cane_load(H,n,x,y,length,bearing,diameter,seat,horn):
    """Tied brush, a broad belly and a loose, springing end."""
    r=H.rng(1205+82*n)
    local=local_roof(H,x,y,bearing)
    m=H.m
    def point(t,a,q=1.):
        # The centre of gravity rests between the lacings. At either
        # end dry twigs curl up. One side has settled onto the deck.
        f=max(0,(t-.668)/.368)
        radius=diameter*(.41+.074*cos((t-.5)*13)+.127*f)
        level=seat+diameter*.359+horn*f*f
        v=radius*q*cos(a)+.092*sin(t*3.7)
        z=level+radius*q*sin(a)*.938
        return local((t-.5)*length,v,max(.006,z))
    # Five octagons form the dark, compressed inner mass.
    last=None
    for t in (.039,.247,.495,.741,.936):
        layer=[point(t,j*pi/4,.939) for j in range(8)]
        if last:m.join(last,layer,mix(REED,TIMBER,.62),WOOD)
        else:m.face(reversed(layer),tone(REED,.631),WOOD)
        last=layer
    m.face(layer,tone(REED,.517),WOOD)
    for t in (.256,.701):
        a,b=[ [point(f,j*pi/5,1.141) for j in range(10)] for f in (t-.012,t+.012)]
        m.join(a,b,tone(TIMBER,.771),WOOD)
    # On the exposed side, several projecting ends catch the light.
    for i in range(14):
        a=(i+r.uniform(-.313,.319))*pi/12-.106
        start=point(r.uniform(-.068,.064),a,r.uniform(1.023,1.37))
        mid=point(.504,a+.118,1.032)
        neck=point(.702,a-.061,1.01)
        end=point(r.uniform(.925,1.127),a+r.uniform(-.441,.391),r.uniform(.86,1.29))
        m.cane([start,mid,neck,end],[.061,.054,.044,.021],straw_color(r))


# x, y, height, on the roof. Leave the passage and the loose straw clear.
JAR_SITES={
    'A1':((1.77,1.94,.847,True),(-2.39,4.369,.625,False)),
    'A3':((1.465,-.78,.861,True),(.44,-.561,.488,True),(3.116,.449,.694,False)),
    'A6':((4.412,.337,.825,False),(4.377,.989,.561,False)),
    'A8':((-1.144,-1.52,.663,True),),
    'A10':((-2.857,-1.975,.832,True),(-2.216,-1.763,.654,True),
           (.346,-3.464,.683,False)),
    'B0':((1.562,-1.291,.713,True),)}


def jars(H):
    m,r=H.m,H.rng(15)
    for j,(x,y,h,roof) in enumerate(JAR_SITES.get(H.name,())):
        z=H.roof if roof else base.land_z(*H.world(x,y,0)[:2])-H.xyz[2]-.045
        col=mix(POT,(.423,.241,.147),r.uniform(.185,.964))
        col=tone(col,r.uniform(.658,.989))
        if H.name=='A3':col=mix(col,SILT,.321)
        if H.name=='A10' and not roof:col=mix(col,(.254,.218,.165),.69)
        angle=r.uniform(-3,3)
        rad=r.uniform(.286,.386)
        shoulders=r.uniform(.465,.615)
        mouth=r.uniform(.096,.179)
        # Lower rings are darkened by water seeping through the porous clay.
        prof=[(-.02,.143),(.061,.161),(.166,rad*.715),(.327,rad*.923),
              (shoulders,rad),(.727,rad*.898),(.793,rad*.702),(.844,mouth),
              (.934,mouth*.843),(.938,mouth*1.111),(.991,mouth*1.049),
              (1,mouth*.768),(.834,mouth*.762),(.732,mouth*1.301)]
        n=10 if H.group=='A' else 8
        last=None
        for q,(height,span) in enumerate(prof):
            loop=[(x+cos(i*2*pi/n+angle)*span*h+.012*height,
                   y+sin(i*2*pi/n+angle)*span*h,z+height*h) for i in range(n)]
            if last:
                value=.59 if q<3 else .87 if q==3 else .5 if q>=12 else 1.128 if q in (7,9) else 1.
                m.join(last,loop,tone(col,value),CERAMIC,smooth=True)
            else:m.face(reversed(loop),col,CERAMIC)
            last=loop
        m.face(last,SILT,CERAMIC)
        if j==0:
            for sign in (-1,1):
                line=[(.671,.856*rad),(.711,.428),(.827,.411),(.919,.275),(.894,.083)]
                points=[(x+sign*size*h*cos(angle),y+sign*size*h*sin(angle),z+height*h) for height,size in line]
                for a,b in zip(points,points[1:]):
                    m.pole(a,b,.041*h,col,.039*h,n=5,k=CERAMIC)


def dovecote(H):
    """The upper room of A5. A working loft with clay pots bedded in mud.

    The narrowing wall is built around each pot mouth so the morning sun
    catches the rim and the hollow stays shaded. Keep the surveyed wall top.
    """
    m=H.m
    r=H.rng(46)
    clay=mix(H.clay,BRICK,.39)
    weather=mix(clay,LIME,.153)
    h=H.h
    radius=.318
    half=[H.span(s)/2-radius for s in range(4)]
    def point(s,u,b,z):
        x,y,_=H.at(s,u,b,z)
        return (x*(1-.121*z/h)-.047*z/h,y*(1-.124*z/h)+.033*z/h,z)

    def rectangle(s,left,right,bottom,top,col):
        m.face([point(s,u,0,z) for u,z in ((left,bottom),(right,bottom),(right,top),(left,top))],col)

    def aperture(s,xl,xh,zl,zh,peg=False):
        u=(xl+xh)*.5
        z=(zl+zh)*.5
        mid=u+r.uniform(-.03,.03)
        ctr=z+r.uniform(-.023,.019)
        rad=r.uniform(.101,.132)
        bundle=[(xh,z),(xh,zh),(u,zh),(xl,zh),(xl,z),(xl,zl),(u,zl),(xh,zl)]
        far=[point(s,x,0,y) for x,y in bundle]
        tilt=r.uniform(-.14,.14)
        def ring(k,off):
            return [point(s,mid+rad*k*cos(i*pi/4+tilt),off,ctr+rad*k*sin(i*pi/4+tilt)) for i in range(8)]
        outer=ring(1.365,.014)
        rim=ring(1,.047)
        back=ring(.773,-.321)
        m.join(far,outer,mix(clay,weather,r.random()*.51))
        m.join(outer,rim,tone(mix(POT,clay,.57),r.uniform(.85,1.24)),CERAMIC)
        m.join(rim,back,tone(BRICK,.646))
        m.face(back,tone(SILT,.65))
        if peg:
            m.pole(point(s,u,-.081,z-.198),point(s,u+r.uniform(-.044,.043),r.uniform(.194,.39),z-.233),
                   .037,tone(TIMBER,1.464),n=5)

    floor=-.057
    rows=[floor,.374,.924,1.42,1.93,2.467,h-.152]
    for s in range(4):
        a=half[s]
        count=5
        for j,(zl,zh) in enumerate(zip(rows,rows[1:])):
            for i in range(count):
                xl=base.mix(-a,a,i/count)
                xh=base.mix(-a,a,(i+1)/count)
                if s==1 and i in (1,2) and 1<=j<4:continue
                if j>=2 and not ((i==3 and j==3 and s==2) or (j==2 and s==1)):
                    aperture(s,xl,xh,zl,zh,j in (2,4) and (s+i)%2==0)
                else:
                    rectangle(s,xl,xh,zl,zh,tone(clay,r.uniform(.935,1.072)))
        if s==1:
            def frame(b):
                return [point(s,u,b,z) for u,z in ((-.6*a,rows[1]),(.2*a,rows[1]),(.2*a,rows[4]),(-.6*a,rows[4]))]
            m.join(frame(0),frame(-.393),tone(clay,.69))
            m.face(frame(-.393),TIMBER,WOOD)
            m.pole(point(s,-.69*a,.008,1.96),point(s,.374*a,.018,1.96),.074)
            m.pole(point(s,.135*a,.033,.37),point(s,.129*a,-.04,1.92),.039)
        # The rounding of successive skins of clay is strongest at the crown.
        t=(s+1)%4
        last=None
        for z in rows:
            band=[point(s,a+radius*sin(k*pi/6),radius*(cos(k*pi/6)-1),z) for k in range(4)]
            if last:m.join(last,band,clay,smooth=True,closed=False)
            last=band
    skirt=[]
    inner=[]
    last=None
    first=None
    for s in range(4):
        a=half[s]
        for i in range(14):
            if i<=10:u,b=base.mix(-a,a,i/10),0
            else:u,b=a+radius*sin((i-10)*pi/8),radius*(cos((i-10)*pi/8)-1)
            crest=h+r.uniform(-.042,.054)
            inner_pt=point(s,u,b-.148,crest)
            section=[point(s,u,b,rows[-1]-.018),point(s,u,b+.038,crest-.046),inner_pt]
            if last:m.join(section,last,weather,closed=False)
            else:first=section
            last=section
            inner.append(inner_pt)
            skirt.append(point(s,u,b,-.021))
    m.join(first,last,weather,closed=False)
    m.face(inner,tone(clay,.943))
    m.face(reversed(skirt),clay)


def stairs(H):
    if H.name not in STAIRS:return
    if H.name=='A3':
        # From the lower bay to a gap on the tall core's west side.
        lower=H.bay_roof
        count=7
        for j in range(count):
            H.m.box(-H.w/2-.15-(count-j-1)*.286,.576,lower-.071,.321,1.054,
                    .071+(H.roof-lower)*(j+1)/count,tone(H.clay,.904+.014*j))
        return
    if H.name=='A5':
        for j in range(3):
            H.m.box(.183+.286*(2-j),-1.326,H.roof-.071,.31,1.073+.12*(2-j),.074+.125*(j+1),
                    tone(H.clay,.88+.023*j))
        return
    # An exterior flight built against the occupied room on C4.
    landing=H.roof+2.678
    H.m.box(.948,2.585,landing-.216,1.232,.822,.216,tone(H.clay,.918))
    for j in range(13):
        H.m.box(1.074,-2.21+j*.35,H.roof-.062,1.02,.369,(landing-H.roof)*(j+1)/13+.061,
                tone(H.clay,.883+j*.011))


def dome(H):
    """A small renewed lime dome on an older drum at the head of the lane."""
    if H.xyz[:2]!=base.DOME:return
    m=H.m
    z=H.roof
    r=H.rng(82)
    basecoat=mix(H.clay,LIME,.439)
    # Square to the room below, chamfered at the springing of the cap.
    def plinth(w,e,h):
        return [(a,b,z+h) for a,b in [(-w+e,-w),(w-e,-w),(w,-w+e),(w,w-e),
                                      (w-e,w),(-w+e,w),(-w,w-e),(-w,-w+e)]]
    lower=plinth(2.154,.22,-.072)
    ledge=plinth(2.128,.299,.302)
    neck=plinth(2.011,1.096,.569)
    m.solid(lower,ledge,basecoat)
    m.join(ledge,neck,mix(basecoat,LIME,.21))
    m.face(neck,basecoat)
    drum=mix(LIME,H.clay,.221)
    tower_storey(m,0,8,z+.546,z+1.106,2.117,2.036,drum,
                  {i:(.255,z+.606,.384) for i in (0,2,4,6)})
    m.lathe(0,0,z,[(1.052,1.941),(1.129,1.997),(1.156,1.99),(1.198,1.82)],
            tone(LIME,.812),WHITE,n=24,flat=True)
    # Slightly sprung dome. Small variations in radius are coherent through
    # each course, strongest near the patchy older coat at the bottom.
    n=32
    sizes=[r.uniform(-.032,.037) for i in range(n)]
    last=None
    for j in range(16):
        t=j/15
        h=1.151+1.98*(sin(t*pi/2)*.827+.173*t)
        radius=1.844*(cos(t*pi/2)**1.074) if j<15 else 0.
        ring=[]
        for i in range(n):
            a=i*pi/16
            radius_i=radius*(1+sizes[i]*.35+.004*sin(a*3+t*4))
            ring.append((radius_i*cos(a)-.036*t,radius_i*sin(a)+.017*t,z+h))
        if last:
            for k in range(n):
                p=(k+1)%n
                amount=1-r.uniform(.243,.447) if j<=r.choice((1,2,3)) else r.uniform(.953,1.024)
                col=tone(mix(LIME,(.602,.529,.417),.812),amount)
                m.face((last[k],last[p],ring[p],ring[k]),col,WHITE,True)
        last=ring


def lime_surface():
    m=material('Slaked lime',.926)
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    bs=n.get('Principled BSDF')
    geo=n.new('ShaderNodeNewGeometry')
    geo.location=(-1324,-249)
    pits=n.new('ShaderNodeTexNoise')
    pits.location=(-963,-260)
    pits.inputs['Scale'].default_value=3.631
    pits.inputs['Detail'].default_value=3.44
    link(geo.outputs['Position'],pits.inputs[0])
    strength=n.new('ShaderNodeMapRange')
    strength.location=(-648,113)
    strength.inputs['From Min'].default_value=.243
    strength.inputs['From Max'].default_value=.751
    strength.inputs['To Min'].default_value=.764
    strength.inputs['To Max'].default_value=1.077
    link(pits.outputs[0],strength.inputs[0])
    tint=n.new('ShaderNodeVectorMath')
    tint.location=(-319,287)
    tint.operation='SCALE'
    link(bs.inputs[0].links[0].from_socket,tint.inputs[0])
    link(strength.outputs[0],tint.inputs['Scale'])
    link(tint.outputs[0],bs.inputs[0])
    bump=n.new('ShaderNodeBump')
    bump.location=(-352,-151)
    bump.inputs['Strength'].default_value=.467
    bump.inputs['Distance'].default_value=.028
    link(pits.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    return m


# Centre in roof plan, dimensions between ties, clear height, CCW angle
# and which southern corner has worked loose. V=1 faces the wind.
AWNING={
    'A2':(.736,-.796,3.867,2.642,2.507,-4.4,1),
    'A8':(-1.168,.425,3.682,2.882,2.331,5.6,0),
    'B4':(-.173,.87,3.276,3.337,2.486,-7.0,1)}
# Height relative to the nominal tie at the four corners, SW, SE, NW, NE.
TIE_LEVELS={'A2':(-.018,-.361,.146,-.119),
            'A8':(-.604,.205,-.279,.164),
            'B4':(-.237,.152,.347,-.143)}


def anchor(H,foot,top,r):
    """Rough timber, a chafed lighter collar, and a little material above it."""
    m=H.m
    mid=mix(foot,top,.47)
    mid=(mid[0]+r.uniform(-.052,.044),mid[1]+r.uniform(-.051,.047),mid[2])
    c=tone(TIMBER,r.uniform(.75,1.54))
    dia=r.uniform(.063,.081)
    tip=Vector(top)+Vector((.01,-.017,r.uniform(.116,.275)))
    m.pole(foot,mid,dia,c,rb=dia*.876,n=7)
    m.pole(mid,tip,dia*.912,c,rb=.043,n=7)
    m.pole(Vector(top)-Vector((0,0,.063)),Vector(top)+Vector((0,0,.053)),.081,
           tone(REED,.74),rb=.077,n=8)
    m.pole(foot,Vector(foot)+Vector((0,0,.172)),.092,SILT,rb=.088,n=7)


def tie(H,a,b,radius,color,sag):
    a,b=Vector(a),Vector(b)
    points=[a.lerp(b,t/4)-Vector((0,0,sag*t*(4-t)*.25)) for t in range(5)]
    for p,q in zip(points,points[1:]):H.m.pole(p,q,radius,color,radius,n=4)


def animate_mat(H,obj,loose_corner,wx,wy,pins,edge):
    """A gust crosses the middle of the mat, then spills off the loose edge.

    The displacement vanishes at the actual ties in 3D. A crease below the
    last tie lets the free end turn out without drawing the line through it.
    """
    basis=obj.shape_key_add(name='Rest')
    shapes=obj.data.shape_keys
    shapes.name=PREFIX+H.name+'_Reed shade'
    bow=obj.shape_key_add(name='Wind crosses mat')
    pull=obj.shape_key_add(name='Slack corner lifts')
    r=H.rng(58)
    anchors=[Vector(p) for p in pins]
    tail=Vector(edge)
    # The breeze goes south even on a mat that faces slightly west.
    speed=Vector(base.WIND)
    lag=base.FPS*wy*.515/speed.length
    downwind=around(speed.normalized(),-obj.rotation_euler.z)
    up=Vector((0,0,1))
    for j,pt in enumerate(basis.data):
        here=pt.co
        x,y,z=here
        u=base.clamp(x/wx+.5)
        v=base.clamp(y/wy+.5)
        if loose_corner==0:u=1-u
        slack=base.ease(min((p-here).length for p in anchors)/.321)
        loose=base.ease((u-.575)/.412)*base.ease((.919-(y-tail.y))/.867)
        belly=(4*u*(1-u))*(4*v*(1-v))
        flutter=base.ease((.149-v)/.133)*base.ease((u-.13)/.49)
        # The tassels below the edge trail farther than the rolled border.
        tassel=base.ease((tail.z-z)/.253)
        bow.data[j].co=here+(up*.106+downwind*.046)*belly*slack
        lift=.209*loose+.039*flutter+.032*tassel
        distance=.117*loose+.042*flutter+.103*tassel
        pull.data[j].co=here+(downwind*distance+up*lift)*slack
    # Advect the pressure change over half the depth between the two poses.
    # Vary the arrival time and strength, with a quicker rebound of the fringe.
    t=-69-r.randint(2,23)
    while t<=base.FRAMES+51:
        gap=r.randint(32,72)
        amount=r.uniform(.384,.951)
        for dt,v in ((0,.056),(.34*gap,amount),(.75*gap,.206*amount)):
            bow.value=v
            bow.keyframe_insert('value',frame=t+dt)
        for dt,v in ((0,.078),(.32*gap,amount),(.51*gap,.29*amount),(.672*gap,.508*amount),
                     (.84*gap,.127*amount)):
            pull.value=v
            pull.keyframe_insert('value',frame=t+dt+lag)
        t+=gap
    shapes.animation_data.action.name=PREFIX+H.name+'_Breeze'


def shade(H):
    if H.name not in SHADES:return
    r=H.rng(56)
    x,y,w,d,h,angle,loose=AWNING[H.name]
    a=radians(angle)
    ox,oy,oz=H.world(x,y,H.roof)
    def to_house(p):
        u,v,z=p
        return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),H.roof+z
    stretch=r.uniform(.232,.31)+(.107 if H.name=='A8' else .026)
    roll=r.uniform(.09,.25)
    def level(u,v):
        sw,se,nw,ne=TIE_LEVELS[H.name]
        return h+base.mix(base.mix(sw,se,u),base.mix(nw,ne,u),v)
    def cloth(u,v):
        span=base.clamp(u if loose else 1-u)
        tab=base.ease((.194-v)/.194)*base.ease((span-.59)/.41)
        # Shallow parabolas where the mat hangs between rails. A small
        # accordion of folds runs away from the slipped lashing.
        belly=4*u*(1-u)
        length=4*v*(1-v)
        xx=(u-.5)*w+length*(.096*(1-2*u)+.061*v)
        yy=(v-.5)*d+.091*belly*(1-2*v)+.26*tab
        zz=level(u,v)-.039-.455*tab
        zz-=stretch*belly+roll*length
        zz+=sin(28*u+.762*v)*(.041*length+.022*belly)+.037*tab*cos(28*span)
        zz+=.023*sin(55*u+.315)*belly*(1-v)
        return xx,yy,zz
    mounts={}
    footings={}
    for i in (0,1):
        for j in (0,1):
            hung_loose=(i==loose and j==0)
            # Last 1/6 of the south edge flaps free beyond the last tie.
            p=to_house(cloth(i,1/6 if hung_loose else j))
            x1,y1,z1=to_house(((i-.5)*(w+.292),(j-.5)*(d+.066),level(i,j)))
            eye=x1,y1,z1
            mounts[i,j]=Vector(eye)
            foot=x1+r.uniform(-.12,.13),y1+r.uniform(-.124,.156),H.roof-.081
            footings[i,j]=foot
            anchor(H,foot,eye,r)
            tie(H,p,eye,.024,tone(REED,.78),.021)
    for j in (0,1):
        a0,b0=mounts[0,j],mounts[1,j]
        line=(b0-a0).normalized()
        if j or H.name!='A8':
            H.m.pole(a0-line*.184,b0+line*.169,.047,tone(TIMBER,1.323),.039,n=6)
    for i in (0,1):
        a0,b0=mounts[i,0],mounts[i,1]
        H.m.pole(a0,b0,.046,tone(TIMBER,1.147),.043,n=6)
        foot_point=a0.lerp(Vector(footings[i,0]),.235)
        H.m.pole(foot_point,a0.lerp(b0,.216),.042,tone(TIMBER,1.21),n=5)
        tie(H,a0,b0,.022,tone(REED,.78),.129)
    panels=Batch()
    ns,nt=(24,18) if H.group=='A' else (16,12)
    grid=[[cloth(i/ns,j/nt) for i in range(ns+1)] for j in range(nt+1)]
    dye=mix(FLAX,REED,.31)
    if H.name=='A8':dye=mix((.383,.219,.114),SILT,.353)
    elif H.name=='B4':dye=mix(FLAX,REED,.77)
    for j in range(nt):
        for i in range(ns):
            u=i/ns
            color=tone(dye,(.816 if u<.25 else (1 if u<.57 else .928))*r.uniform(.92,1.021))
            if H.name=='A2' and i in (1,ns-3,ns-2):color=mix(color,TIMBER,.339)
            if H.name=='A8' and j>11 and i<9:color=mix(color,FLAX,.363)
            if H.name=='A2' and i in range(13,17) and j in range(2,8):color=mix(dye,BRICK,.63)
            panels.face((grid[j][i],grid[j][i+1],grid[j+1][i+1],grid[j+1][i]),
                        color,CLOTH,True)
    # A narrow rolled seam where the two woven widths meet, stitched
    # over in the middle on A2, where the mat has been lengthened.
    for i in ([5,14] if H.name=='A2' else [ns//2]):
        for j in range(nt):
            a0,b0=grid[j][i],grid[j+1][i]
            col=tone(dye,.637 if i==5 else .748)
            panels.pole(a0,b0,.023,col,.024,n=4,k=CLOTH)
    # Rolled selvedge and the worn fringe of split rushes.
    for j in (0,nt):
        rim=[]
        for i in range(ns+1):
            u=i/ns
            lift=base.ease(((u if loose else 1-u)-.469)*2)
            over=(.154 if not j else .061)+r.uniform(.008,.052)
            if H.name=='A2' and not j:over+=.23*lift+.052*sin(9*u)
            if H.name=='A8':
                if not j:over+=.404*(1-lift)+.066*sin(13*u)
                else:over+=.239*lift+.034*sin(17*u)
            if H.name=='B4':
                over+=.29*lift+.17*(1-u)*sin(9.331*u)**2
            bend=.057*sin(29*u)
            rim.append(Vector(grid[j][i])+Vector((-.013,bend-.096, -over)))
        for i in range(ns):
            q0,q1=grid[j][i],grid[j][i+1]
            panels.pole(q0,q1,.026,mix(dye,TIMBER,.56),.025,n=4,k=CLOTH)
            # Split the frayed border at the actual attachment points so
            # that the straw and the cloth share vertices while in motion.
            loose_border=[rim[i],mix(rim[i],rim[i+1],.397),mix(rim[i],rim[i+1],.77),rim[i+1]]
            panels.face((q0,q1,*reversed(loose_border)),tone(dye,r.uniform(.67,.932)),CLOTH,True)
            if j==0 and r.random()<.817:
                for x1,y1,z1 in loose_border[:-1]:
                    panels.face(((x1,y1,z1),(x1+.038,y1,z1+.005),
                                (x1+r.uniform(-.041,.068),y1-r.uniform(.029,.117),z1-r.uniform(.054,.209))),
                                straw_color(r),WOOD)
    out=panels.finish(H.site,H.name+'_Shade',(ox,oy,oz),H.angle+a)
    pins=[grid[nt//6 if i==loose else 0][i*ns] for i in (0,1)]
    pins.extend([grid[nt][0],grid[nt][ns]])
    animate_mat(H,out,loose,w,d,pins,grid[0][ns*loose])


def tower_storey(m,course,sides,z0,z1,r0,r1,c,openings):
    """A battered shaft, its entry and stair lights cut through the outer skin.
    r0,r1 are the two enclosing radii, not the across-flats dimensions.
    """
    a=pi/sides
    def radius(z):return base.mix(r0,r1,(z-z0)/(z1-z0))
    def surface(j,u,z,d=0.):
        theta=j*2*a
        r=radius(z)
        f=r*cos(a)+d
        t=u*r*sin(a)
        return (f*cos(theta)-t*sin(theta),f*sin(theta)+t*cos(theta),z)
    def facet(j,x0,x1,b,t,col):
        m.face((surface(j,x0,b),surface(j,x1,b),surface(j,x1,t),surface(j,x0,t)),col)
    for i in range(sides):
        if i not in openings:
            facet(i,-1,1,z0,z1,c)
            continue
        width,z,h= openings[i]
        half=.5*width/(radius(z)*sin(a))
        arch=min(h*.214,width*.55)
        top=z+h
        if z>z0:facet(i,-1,1,z0,z,c)
        facet(i,-1,-half,z,top,c)
        facet(i,half,1,z,top,c)
        facet(i,-1,1,top,z1,c)
        def form(depth,expand):
            w=half*expand
            return [surface(i,u,v,depth) for u,v in
                   [(-w,z),(w,z),(w,top-arch),(.62*w,top-arch*.299),
                    (0,top),(-.62*w,top-arch*.299),(-w,top-arch)]]
        lip=form(0,1)
        mid=form(-.045,.885)
        deep=form(-min(.58,.121+width*.472),.764)
        m.face([lip[2],surface(i,half,top),lip[4],lip[3]],c)
        m.face([lip[4],surface(i,-half,top),lip[6],lip[5]],c)
        m.join(lip,mid,mix(c,LIME,.603))
        m.join(mid,deep,tone(c,.72))
        m.face(deep,tone(TIMBER,.674),WOOD)
        if h>1.5:
            for x in [-.57,-.173,.247,.674]:
                m.pole(surface(i,x*half,z,-.269),surface(i,x*half,top-arch,-.255),width*.111,tone(TIMBER,.852),n=6)
        if course:
            a0=surface(i,-half-.16,z,.018)
            b0=surface(i,half+.16,z,.018)
            m.pole(a0,b0,.051,tone(c,.803),rb=.055,k=EARTH,n=5)
    top=[surface(i,-1,z1) for i in range(sides)]
    m.face(top,c)


def balcony(m):
    """One ring. A stepped corbel, cantilevered posts and a pierced dark rail."""
    r=Random(SEED+91)
    lime=mix(LIME,SILT,.109)
    def p(i,radius,z):
        t=i*pi/8
        return radius*cos(t),radius*sin(t),z
    m.lathe(0,0,13.67,[(0,1.182),(.086,1.256),(.181,1.262),
             (.331,1.452),(.394,1.459),(.421,1.527),(.701,1.68),
             (.72,1.782),(.846,1.817)],lime,n=16,flat=True)
    for i in range(16):
        # Chamfered blocks kick out from the wall behind each post.
        low=[p(i+d,rho,13.951) for d,rho in ((-.229,1.241),(-.229,1.473),(.229,1.473),(.229,1.241))]
        high=[p(i+d,rho,14.519) for d,rho in ((-.351,1.35),(-.351,1.94),(.351,1.94),(.351,1.35))]
        m.solid(low,high,tone(lime,r.uniform(.8,1.146)))
    m.lathe(0,0,14.419,[(0,1.79),(.086,2.008),(.235,2.013),(.294,1.942)],
            (.146,.083,.043),WOOD,n=16,flat=True)
    for i in range(16):
        def rail(t,z):return p(i+t,1.896,14.684+z)
        c=tone(TIMBER,r.uniform(.7,1.24))
        # Windboard let into the lower part of the handrail. The pierced
        # crosses above it stay open against the river glare.
        lip=r.uniform(.434,.523)
        lower=[p(i+t,rad,14.669) for t,rad in
               ((.047,1.795),(.047,1.871),(.953,1.871),(.953,1.795))]
        upper=[(x,y,z+lip) for x,y,z in lower]
        m.solid(lower,upper,tone(c,.683),WOOD)
        m.pole(rail(0,-.086),rail(0,1.073),.072,c,.063,n=6)
        m.pole(rail(0,.944),rail(1,.944),.101,c,.097,n=7)
        m.pole(rail(0,.128),rail(1,.128),.063,c,.067,n=5)
        m.pole(rail(0,.149),rail(1,.931),.045,c,.046,n=5)
        m.pole(rail(1,.149),rail(0,.931),.043,c,.046,n=5)


def spire(m):
    """Low-gloss seamed cap on a pale drip mould. The metal tip fixes total height."""
    c=(.111,.096,.079)
    end=base.MINARET_H
    m.lathe(0,0,18.109,[(0,.914),(.224,.953),(.287,1.036),(.397,1.046),(.482,.96)],LIME,n=16,flat=True)
    m.lathe(0,0,18.504,[(0,1.109),(.117,1.129),(.327,.995),
                        (2.571,.162),(end-18.874,.059)],c,WOOD,n=16,flat=True)
    for j in range(8):
        a=pi*j*.25
        m.pole((1.095*cos(a),1.095*sin(a),18.659),
               (.146*cos(a),.146*sin(a),21.121),.038,tone(c,1.646),rb=.01,n=4)
    bronze=(.311,.174,.059)
    m.lathe(0,0,end-.675,[(0,.073),(.194,.082),(.26,.145),(.327,.141),(.396,.061),(.675,0)],
            bronze,WOOD,n=10)


def minaret(site):
    m=Batch()
    x,y,_=base.MINARET
    base_color=mix(LIME,SILT,.361)
    m.box(0,0,-.614,3.996,3.996,.849,mix(base_color,BRICK,.613),taper=.984)
    m.box(-1.945,0,-.213,.678,1.457,.418,base_color,taper=.91)
    tower_storey(m,0,4,.144,6.87,2.536,2.104,base_color,
                 {1:(.389,4.584,1.294),2:(1.051,.228,2.288),3:(.422,3.147,1.27)})
    m.box(0,0,6.565,3.109,3.109,.199,mix(base_color,LIME,.541),taper=1.053)
    m.box(0,0,6.741,3.284,3.284,.151,LIME,taper=.972)
    m.lathe(0,0,6.84,[(0,1.764),(.348,1.511),(.465,1.526),(.536,1.415)],LIME,n=8,angle=pi/8,flat=True)
    tower_storey(m,1,8,7.361,13.714,1.427,1.137,mix(LIME,SILT,.119),
                 {0:(.296,8.044,1.24),2:(.354,9.347,1.349),3:(.352,10.848,1.257),
                  5:(.264,12.477,.872),7:(.304,8.04,1.225)})
    balcony(m)
    tower_storey(m,2,8,14.571,18.241,1.023,.829,LIME,
                 {1:(.266,16.259,.869),2:(.334,16.343,1.15),
                  3:(.68,14.703,2.287),5:(.241,16.329,.877)})
    spire(m)
    m.finish(site,'B_Minaret',(x,y,base.land_z(x,y)),radians(8))


# Store of fuel and roofing. (side, centre along that wall, width, projection,
# height). Keep an unbroken gap between the two people and the stairhead.
STORES={
    'A1':(2,-1.994,2.44,.67,.28),
    'A2':(2,-2.461,2.543,.627,.611),
    'A3':(1,1.698,3.362,.777,.662),
    'A6':(1,-1.624,3.522,.746,.383),
    'A7':(1,.95,2.502,.435,.281),
    'A8':(1,-1.473,3.213,.518,.232),
    'A9':(0,-.169,3.798,.698,.681),
    'A10':(1,-1.832,1.487,.582,.312),
    'B0':(2,.274,3.096,.585,.28),
    'B4_Bay':(2,.12,1.945,.501,.23),
    'B6':(3,.032,3.34,.55,.34),
    'C3':(3,1.965,2.927,.711,.712),
    'C4_Loft':(3,-.839,2.041,.372,.268),
    'C6':(3,-1.153,3.691,.73,.745)}
N_STORES=len(STORES)


def straw_color(r):
    return tone(mix(TIMBER,REED,r.uniform(.23,1)),r.uniform(.781,1.559))


def frond(H,s,r,u,length,reach,lift,density,slipped=None):
    """One dead date frond, bent where it lies over the coping."""
    m=H.m
    cant=r.uniform(-.41,.41)
    belly=r.uniform(-.064,.081)
    peak=.43
    z0=H.h+lift
    fall=r.uniform(.237,.672)
    if slipped:
        cant,fall=slipped
    def p(t):
        x=u+cant*t+belly*sin(pi*t)
        if t<peak:
            f=t/peak
            y=-length*(1-f)-.14
            z=base.mix(H.roof-.028,z0,1-(1-f)**2)
        else:
            f=(t-peak)/(1-peak)
            y=base.mix(-.14,reach,1-(1-f)**1.64)
            z=z0-f*f*fall
        return Vector(H.at(s,x,y,z))
    nodes=[p(i/5) for i in range(6)]
    m.cane(nodes,[.042-.0057*j for j in range(6)],tone(REED,.762),4)
    for i in range(density):
        t=(i+r.uniform(.4,.98))/density*.69+.302
        width=r.uniform(.021,.06)*(1.13-.57*t)
        along=(p(min(t+.02,1))-p(t-.02)).normalized()
        for sign in (-1,1):
            if r.random()<.124:continue
            segment=min(4,int(t*5))
            a=nodes[segment].lerp(nodes[segment+1],t*5-segment)
            side=Vector(H.at(s,sign,0,0))-Vector(H.at(s,0,0,0))
            l=(1-.48*t*t)*r.uniform(.235,.65)
            dr=side*r.uniform(.55,1.23)*l+along*l*r.uniform(.57,1.143)
            dr.z+=r.uniform(-.039,.044)
            b=a+.53*dr
            c=a+dr
            fall2=r.uniform(.046,.23)+.092*t
            b.z-=fall2*.196
            c.z-=fall2
            col=straw_color(r)
            m.face((a-along*width*.421,a+along*width*.47,b+along*width*.433,b-along*width*.51),col,WOOD)
            m.face((b-along*width*.51,b+along*width*.433,c),tone(col,.906),WOOD)


# A few crooked ribs sit across the top, keeping the overhanging fronds down.
# The older piles have settled flat, and A9 has a loose armful on top.
UNBOUND={'A2':(14,.234),'A3':(15,.222),'A6':(7,.113),'A7':(4,.079),'A8':(6,.066),
         'A9':(29,.246),'A10':(5,.111),'B0':(6,.158),'C3':(6,.158)}


def loose_reeds(H,s,center,width,lift):
    if H.name not in UNBOUND:return
    n,high=UNBOUND[H.name]
    m,r=H.m,H.rng(361)
    for j in range(n):
        x=r.uniform(-.46,.46)
        y=r.uniform(.18,1.124)
        span=r.uniform(.41,.962)
        left,right=max(-.688,x-.53*span),min(.7,x+.61*span)
        fall=r.uniform(.036,.192)
        cross=r.uniform(-.443,.696)
        bend=r.uniform(-.133,.101)
        z0=lift+high*r.uniform(.068,.873)
        color=straw_color(r)
        # A dry midrib is rounded on the underside, split and paler at its end.
        pts=[]
        for i in range(6):
            t=i/5
            u=base.mix(max(left,-.492),min(right,.485),t)
            b=-y+cross*(t-.421)+sin(pi*t)*bend
            height=z0-.263*u**2-.17*y**2+fall*(cos(t*pi)-.876)
            if i in (0,5):height=min(lift*.22,height)
            pts.append(H.at(s,center+width*u,b,H.h+height))
        m.cane(pts,[.049-.0052*i for i in range(6)],color)


def cut_stems(H,s,u,width,bank):
    """Clipped ends and long sloping ribs lie against the back of a pile."""
    density={'A9':32,'A3':11,'A8':17,'A6':14,'A10':16,'C6':8}.get(H.name)
    if not density:return
    r=H.rng(539)
    n=len(bank)-1
    edge=Vector(H.at(s,1,0,0))-Vector(H.at(s,0,0,0))
    for j in range(int(width*density)):
        x=r.uniform(.014,.986)
        k=int(x*n)
        t=x*n-k
        high,back=[base.mix(p,q,t) for p,q in zip(bank[k],bank[k+1])]
        a=u+width*(x-.5)
        base_z=H.roof
        height=H.h+high*.746-base_z
        drift=r.uniform(-.231,.277)
        b=back*r.uniform(.96,1.088)
        kick=r.uniform(0,.296)
        col=straw_color(r)
        rad=r.uniform(.016,.057)
        last=None
        pts=[(0,-.29*back,height*.862),
             (.087,-.525*back,height*r.uniform(.982,1.171)),
             (.383,-.743*b,height*r.uniform(.619,.893)),
             (.868,-b,height*r.uniform(.083,.288)),
             (1.,-b-kick,r.uniform(-.018,.049))]
        for i,(q,d,h) in enumerate(pts):
            p=Vector(H.at(s,a+q*drift,d,base_z+h))
            w=rad*(1.19-q*.519)
            ring=[p-edge*w,p+Vector((0,0,w*.716)),p+edge*w]
            if last:H.m.join(last,ring,col,WOOD,closed=False)
            last=ring


def store_roof(H):
    if H.name not in STORES:return
    s,u,width,reach,h=STORES[H.name]
    m,r=H.m,H.rng(49)
    a=H.group=='A'
    first=len(m.vertices)
    # Core of dry straw, sitting on the deck and pushed out across the parapet.
    angle=H.rng(362).uniform(.424,.909)
    steps=13 if a else 9
    bank=[]
    prev=None
    for j in range(steps+1):
        x=j/steps
        du=(x-.5)*width
        edge=sin(pi*x)**angle
        ht=h*(.179+.841*edge)+r.uniform(-.067,.086)
        back=(1.06+.56*edge+.39*angle)*r.uniform(.813,1.056)
        l=reach*r.uniform(.52,.89)
        bank.append((ht,back))
        profile=[H.at(s,u+du,l,H.h+ht*.36),
                 H.at(s,u+du,-.026,H.h+ht),H.at(s,u+du,-.469*back,H.h+ht*.66),
                 H.at(s,u+du,-.763*back,base.mix(H.roof,H.h+ht*.77,.472)),
                 H.at(s,u+du,-.993*back,H.roof+.039),H.at(s,u+du,-.926*back,H.roof-.024),
                 H.at(s,u+du,-.19,H.roof-.014),H.at(s,u+du,.038,H.h-.043)]
        if prev:
            m.join(profile,prev,mix(straw_color(r),SILT,.526),WOOD)
        else:m.face(reversed(profile),tone(REED,.57),WOOD)
        prev=profile
    m.face(prev,tone(REED,.62),WOOD)
    cut_stems(H,s,u,width,bank)
    # Split reed ends and several long bent ribs project past the bundle.
    for j in range(int(width*(22 if a else 9))):
        x=r.uniform(-.53,.53)
        ht=h*(1-.97*abs(x))
        u0=u+width*x
        # Cut heads hang in bunches where a few of the old ties still
        # hold. They lean south in the prevailing wind, particularly at
        # the loose ends. Give each heap its own torn edge.
        tuft=.5+.5*sin(31.6*x+angle*9+1.08*sin(19*x))
        out=reach*r.uniform(.72,1.41)*(.762+.353*tuft)
        slant=r.uniform(-.156,.16)+.133*sin(11.39*x+angle*17)
        if s==1:slant-=.094
        za=H.h+ht*r.uniform(.614,1.131)
        zb=za-r.uniform(.021,.152)
        fall=r.uniform(.063,.556) if r.random()>.21 else r.uniform(.48,1.312)
        fall*=.54+tuft*.74
        if H.name in ('A2','A3','A8','A10'):
            fall*=.86+base.ease((x+.28)/.273)*.419
        start=H.at(s,u+width*x*.857,-.516,H.h-.045)
        bed=H.at(s,u0,.314*out,za-.019)
        tip=H.at(s,u0+slant,out,zb)
        end=H.at(s,u0+slant*1.61,out+r.uniform(.022,.22),zb-fall)
        mat=straw_color(r)
        # A wedge catches sunlight even when tilted edge-on.
        w=r.uniform(.029,.07)
        side=Vector(H.at(s,w,0,0))-Vector(H.at(s,0,0,0))
        last=None
        for k,p in enumerate((start,bed,tip,end)):
            wing=side*(.626 if k<3 else .157)
            ring=[Vector(p)-wing,Vector(p)+(Vector((0,0,w*.391))),Vector(p)+wing]
            if last:m.join(last,ring,mat,WOOD,closed=False)
            last=ring
    n=max(2,int(width*1.485)) if a else 2
    for j in range(n):
        ux=u+(.76*((j+.5)/n-.5))*width
        frond(H,s,r,ux,r.uniform(1.56,2.13),min(.64,reach*r.uniform(.864,1.271)),
              h*r.uniform(.825,1.14),18 if a else 8)
    # Palm ribs thrown crosswise on the pile weigh it down against the wind.
    for j in range(5 if a else 2):
        b=r.uniform(-.62,.11)
        z=H.h+h*r.uniform(.617,.899)
        m.pole(H.at(s,u-width*r.uniform(.46,.61),b-.159,z-.091),
               H.at(s,u+width*r.uniform(.51,.663),b+.208,z+.034),.036,straw_color(r),n=4)


    loose_reeds(H,s,u,width,h)

    # Longer stems hang free where the roof pile has slipped in the rain.
    # Their bases are buried in the stack. Two bare ribs curled round a
    # joist have lost all their leaflets.
    if H.name in ('A3','A6'):
        slip=H.rng(1716)
        if H.name=='A3':
            frond(H,s,slip,u-1.252,1.288,.632,h*.649,21,(-.763,2.047))
            frond(H,s,slip,u-.936,1.431,.628,h*.714,15,(-.467,1.548))
            for j in range(2):
                x=u-.691+.126*j
                z=H.h+h*.513
                m.cane([H.at(s,x+.283,-1.171,z-.247),
                        H.at(s,x,-.13,z),H.at(s,x-.191,.503,z-.047),
                        H.at(s,x-.336,.676,z-.533),
                        H.at(s,x-.467,.636,z-1.282),
                        H.at(s,x-.711+.253*j,.55,z-2.133+.301*j)],
                       (.063,.056,.049,.043,.034,.019),tone(REED,.672+.583*j),5)
        else:
            frond(H,s,slip,u+.677,1.58,.682,h*.984,21,(.624,1.718))

    # The slighter fronds curl down under their own weight outside the cap.
    # The outermost tips stay within the same metre of repose as the yard.
    def tip_bend(x,radius):
        rest=abs(x)-radius-.689
        if rest<0:return x,0
        travel=.268*(1-math.exp(-rest/.268))
        return math.copysign(radius+.689+travel,x),rest-travel
    for i in range(first,len(m.vertices)):
        x,y,z=m.vertices[i]
        # At the inhabited terrace the long bases have been cut short,
        # keeping the standing area clear even when a hem lifts in the wind.
        if H.name==DWELLERS and x<3.73:x=3.73+(x-3.73)*.654
        x,dx=tip_bend(x,H.w*.5)
        y,dy=tip_bend(y,H.d*.5)
        m.vertices[i]=(x,y,z-dx-dy)
    m.lookup={p:i for i,p in enumerate(m.vertices)}


# Lean side, body heading and gaze are independent. A turns first and raises
# a hand against the low sun. B follows a little later. Feet stay planted.
# Leave the line past the north palm open all the way through the drift.
WATCH_SITES=((.134,-1.284,1.754), (.985,-.638,1.638))
TURN_FIRST, TURN_LAST=643,668


def around(p,angle):
    x,y,z=p
    return Vector((x*cos(angle)-y*sin(angle),x*sin(angle)+y*cos(angle),z))


def shell(m,rings,c,k=CLOTH,smooth=True):
    """Stack of ordered sections, beginning at the foot."""
    m.face(reversed(rings[0]),c,k)
    for a,b in zip(rings,rings[1:]):m.join(a,b,c,k,smooth)
    m.face(rings[-1],c,k)


def limb(m,a,b,profile,c,n=8):
    ab=b-a
    axis=ab.normalized()
    # Project a fixed direction to keep a consistent seam throughout a pose.
    v=axis.cross(Vector((.862,.363,-.117))).normalized()
    w=axis.cross(v)
    ring=[v*cos(j*2*pi/n)+w*sin(j*2*pi/n) for j in range(n)]
    sections=[[a+ab*t+q*r for q in ring] for t,r in profile]
    shell(m,sections,c)


def response(i,f):
    # Angles in plan from +X. From this terrace the climbing birds drift
    # from -23 to -17 degrees, the low stragglers from -19 to -9 degrees.
    def ramp(a,b):return base.ease((f-a)/(b-a))
    talk=ramp(263,328)-ramp(365,418)
    listen=ramp(349,363)-ramp(371,392)
    if i==0:
        look=ramp(643,653)
        shift=ramp(645,660)
        follow=ramp(658,696)
        body=34+6*talk-61*shift+9*follow
        head=47-7*talk-70*look+6*follow
        pitch=-4-6*listen+10*look+2*follow
        lean=.057-.161*shift+.036*follow
        salute=ramp(647,663)
    else:
        look=ramp(648,661)
        shift=ramp(650,668)
        follow=ramp(665,700)
        body=-105-6*talk+76*shift+11*follow
        head=-134+9*listen+114*look+12*follow
        pitch=4+5*talk-4*listen-5*look+5*follow
        lean=-.078+.181*shift-.034*follow
        salute=0.
    return radians(body),radians(head),radians(pitch),lean,salute,listen,shift


def head_and_wrap(m,i,neck,angle,tilt,body,skin,cloth):
    def local(x,y,z):
        return neck+around((x*cos(tilt)-z*sin(tilt),y,z*cos(tilt)+x*sin(tilt)),angle)
    def section(z,x,rx,ry,slant):
        return [local(x+rx*cos(k*pi/8),ry*sin(k*pi/8),z+slant*sin(k*pi/8+.442)) for k in range(16)]
    # The base of the neck stays inside the gown when he lifts his chin.
    base_of_neck=neck+around((-.059,0,-.113),body)
    limb(m,base_of_neck,local(-.019,0,.122),[(0,.087),(.38,.08),(.693,.061),(1,.072)],skin,12)
    face=[section(*row) for row in (
        (.048,.071,.039,.043,0),(.061,.064,.052,.052,-.008),(.079,.048,.072,.065,-.004),
        (.094,.039,.081,.072,0),(.123,.026,.099,.081,0),(.147,.021,.099,.079,0),
        (.167,.015,.112,.082,0),(.202,.008,.111,.088,0),(.228,.002,.097,.086,0),
        (.256,0,.07,.06,0))]
    shell(m,face,skin)
    # Low relief only. The line from the brow to the lips should survive as
    # a silhouette against the sky when the turn is seen end on.
    nose=[section(*row) for row in ((.104,.119,.014,.013,0),
          (.112,.129,.017,.021,0),(.12,.134,.017,.016,0),
          (.146,.118,.017,.011,0),(.165,.115,.011,.012,0))]
    shell(m,nose,tone(skin,1.035))
    for sign in (-1,1):
        limb(m,local(.005,.071*sign,.095),local(-.005,.081*sign,.152),
             [(0,.009),(.312,.016),(.813,.014),(1,.01)],tone(skin,.82))
        for z,x,c in ((.154,.122,.42),(.139,.117,.33)):
            limb(m,local(x,.017*sign,z),local(x-.022,.062*sign,z-.006),
                 [(0,.004),(.49,.006),(1,.003)],tone(skin,c),6)
    limb(m,local(.115,-.027,.089),local(.115,.027,.089),
         [(0,.003),(.48,.006),(1,.003)],tone(skin,.52),6)
    # An older companion with a little stubble on his chin.
    if not i:
        shell(m,[section(*row) for row in ((.038,.069,.036,.036,-.004),
                 (.048,.062,.053,.049,-.001),(.063,.046,.074,.064,-.004),
                 (.079,.035,.081,.071,0))],tone(skin,.34))
    # Two sun-bleached cloth wraps and a loose end tucked behind one ear.
    wrap=mix(FLAX,LIME,.64) if not i else (.57,.457,.308)
    shell(m,[section(*p) for p in ((.163,0,.12,.104,.009),(.184,.006,.142,.123,-.012),
              (.217,.005,.14,.12,.011),(.245,-.002,.127,.111,.012),
              (.261,-.007,.118,.105,.006),(.276,-.011,.079,.075,0))],wrap)
    shell(m,[section(*p) for p in ((.167,.003,.129,.113,.017),(.18,.004,.147,.124,.019),
              (.205,-.002,.133,.119,.02))],tone(wrap,.814))
    shell(m,[section(*p) for p in ((.202,.002,.132,.124,-.007),(.213,.004,.15,.127,-.018),
              (.246,-.002,.132,.116,-.017))],tone(wrap,.944))
    a=local(-.081,.061,.215)
    b=local(-.114,.064,.046)
    limb(m,a,b,[(0,.033),(.56,.03),(1,.038)],wrap,8)
    c=base_of_neck+around((-.118,.081,-.071),body)
    limb(m,b,c,[(0,.042),(.61,.054),(1,.029)],tone(wrap,.91),8)
    # Flattened band at the throat and a turn of cloth falling away over the
    # collarbone. Their orientation follows the shoulders rather than the chin.
    band=[]
    for lift,dx,w,d in ((.034,0,.109,.136),(.074,.011,.136,.145),
                         (.113,.024,.132,.141),(.132,.019,.103,.114),(.118,.009,.067,.071)):
        ring=[]
        for j in range(22):
            a=j*pi/11
            dz=lift+.014*sin(2*a+.63)-.02*cos(a-.13)+.007*sin(7*a-.51)
            ring.append(base_of_neck+around((dx+w*cos(a),d*sin(a),dz),body))
        band.append(ring)
    collar=tone(cloth,1.372) if not i else mix(wrap,SILT,.572)
    shell(m,band,collar)


def hand(m,tip,direction,body,reach,side,color):
    """One joined palm, a thumb held out, and a slight curl at the knuckles."""
    along=direction.normalized()
    thumb=around((1,0,0),body).lerp(Vector((0,0,1)),reach**2)
    thumb=(thumb-along*along.dot(thumb)).normalized()
    face=along.cross(thumb)
    def p(d,x=0,y=0):return tip+along*d+thumb*x+face*y
    rings=[]
    for d,width,depth in ((-.016,.032,.029),(.021,.038,.023),(.06,.043,.024),(.091,.039,.018)):
        rings.append([p(d,width*cos(j*pi/4),depth*sin(j*pi/4)) for j in range(8)])
    shell(m,rings,color)
    for j in range(4):
        x=.028-.019*j
        a=p(.069,x)
        b=p(.112,x*1.07,side*.002)
        c=p((.148,.156,.149,.133)[j],x*(.98+.124*reach),side*(.016-.01*reach))
        limb(m,a,b,[(0,.011),(.879,.011),(1.09,.01)],color,5)
        limb(m,b,c,[(-.12,.011),(.73,.009),(1,.006)],color,5)
    a=p(.019,.024)
    b=p(.057,.055,side*.009)
    c=p(.086,.058,side*(.019+.01*reach))
    limb(m,a,b,[(0,.019),(.83,.017),(1.09,.014)],color,6)
    limb(m,b,c,[(-.17,.015),(.83,.012),(1,.008)],color,6)


def gathered_sleeve(m,upper,elbow,tip,side,color,reach):
    arm=(elbow-upper).normalized()
    fore=(tip-elbow).normalized()
    normal=arm.cross(fore).normalized()
    rings=[]
    # Shoulder easing, a tucked crease inside the elbow and an open cuff.
    for t,rad in ((-.172,.048),(-.109,.079),(.104,.101),(.447,.093),
                  (.63,.09),(.714,.096),(.834,.083),(1,.086),(1.163,.093),
                  (1.282,.079),(1.553,.077),(1.753,.079),(1.798,.085),
                  (1.817,.082),(1.825,.062),(1.65,.054)):
        axis=arm.lerp(fore,base.ease((t-.642)/.721)).normalized()
        across=axis.cross(normal)
        anchor=elbow.lerp(tip,t-1) if t>1 else upper.lerp(elbow,t)
        anchor+=(fore-arm)*(.023*max(0,1-abs(t-1)*3.71))
        pts=[]
        for j in range(14):
            angle=2*pi*j/14
            outward=normal*cos(angle)+across*sin(angle)
            puff=.006*sin(angle*4+1.337*t)+.003*cos(angle*6+t+side)
            drape=max(0,-outward.z)*(.023+.055*reach)
            pinch=.027*max(0,(1-abs(t-1)*2.98)*outward.dot((fore-arm).normalized())) if .706<t<1.32 else 0
            dz=.007*cos(angle*3+2*t)+.007*sin(2*angle+t)
            pts.append(anchor+outward*(rad+puff+drape-pinch)+axis*dz)
        rings.append(pts)
    m.face(reversed(rings[0]),color,CLOTH)
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        col=mix(color,FLAX,.217) if i in (11,12) else color
        m.join(a,b,col,CLOTH,True)
    m.face(rings[-1],color,CLOTH)


def sleeve(m,upper,side,body,tip,hand_direction,color,skin,reach):
    """Two-bone arm, preserving segment lengths under the loose cuff."""
    d=tip-upper
    if d.length>.565:tip=upper+d.normalized()*.565
    d=tip-upper
    pole=around((-.429+.693*reach,side*(.481+reach*1.041),-.585+.46*reach),body)
    off=(pole-d.normalized()*pole.dot(d.normalized())).normalized()
    radius=(d.length**2+.311**2-.26**2)/(2*d.length)
    elbow=upper+d.normalized()*radius+off*math.sqrt(max(0,.311**2-radius**2))
    gathered_sleeve(m,upper,elbow,tip,side,color,reach)
    limb(m,elbow,tip,[(.512,.052),(.896,.038),(1,.033)],skin)
    hand(m,tip,hand_direction,body,reach,side,skin)


def resident_pose(i,f):
    m=Batch()
    body,head,tilt,lean,salute,listen,turn=response(i,f)
    feet=radians((9,-65)[i])
    color=((.036,.057,.078),(.122,.056,.034))[i]
    skin=((.193,.091,.051),(.231,.119,.062))[i]
    for sign in (-1,1):
        toe=around((sign*.091,sign*.144,.049),feet)
        ankle=toe+around((-.06,0,.004),feet)
        limb(m,ankle,ankle+Vector((0,0,.201)),[(0,.042),(1,.051)],skin)
        limb(m,toe+around((-.102,0,0),feet),toe+around((.134,0,0),feet),
             [(0,.033),(.18,.052),(.78,.049),(1,.034)],tone(TIMBER,.762))
    # Weight moves onto one knee, then the shoulders catch up. The darker
    # robed figure straightens from a slight stoop when he hears the first.
    response_time=(f-(650 if i else 645))/(18 if i else 15)
    load=4.*turn*(1.-turn)
    settle=base.ease((response_time-1.)/.83)
    def spine(z):
        a=base.ease(z/1.26)
        q=base.ease((z-.581)/.894)
        x=.009*a+.026*turn*a
        if i:
            x+=(-.063+.148*turn-.029*settle)*q
            bend=-.065*(1.-turn)*q-.034*a*load
        else:
            x+=(.039-.073*turn+.041*settle)*q
            bend=(-.019-.042*load+.018*turn)*a
        return Vector((x,lean*(.57*a+.43*q),z+bend))
    # A loose gallabiya. The hem stays with the feet, the shoulders initiate
    # the turn. Fold direction follows the changing bias through the hips.
    profile=[(.094,.206,.243),(.142,.213,.248),(.401,.194,.207),(.65,.164,.188),(.79,.157,.18),
             (.973,.153,.181),(1.098,.151,.18),(1.154,.143,.181),(1.265,.149,.211),(1.335,.148,.218),
             (1.393,.106,.222),(1.453,.091,.091)]
    rings=[]
    for z,rx,ry in profile:
        angle=base.mix(feet,body,base.ease((z-.217)/1.062))
        points=[]
        for k in range(26):
            theta=k*pi/13
            dr=(.016+.011*(1-z/1.46))*sin(9*theta+z+.35*i)+.009*cos(6*theta-z)
            dr+=.009*sin(4*theta+10*z+.53*i)*base.ease((1.4-z)/.44)
            dr+=.021*(.56+.44*cos(theta-.263))*base.ease((z-.431)/.288)*i
            offset=.033*max(0,1-2*z)*sin(3*theta+.6)
            p=spine(z)+around(((rx+dr)*cos(theta),(ry+dr)*sin(theta),offset),angle)
            p.y-=(.039+.058*load+.021*turn)*max(0,1-1.28*z)
            points.append(p)
        rings.append(points)
    shell(m,rings,color)
    neck=spine(1.451)+around((.032+.012*turn,0,.002),body)
    head_and_wrap(m,i,neck,head,tilt,body,skin,color)
    for side in (-1,1):
        upper=spine(1.361)+around((0,side*.182,0),body)
        reach=salute if side<0 else 0.
        if i==1 and side==1:
            tip=spine(1.067)+around((.217+.075*load,.044+.204*turn,.047-.191*turn),body)
            direction=around((.115,-.87+.75*turn,-.437-.392*turn),body)
        else:
            tip=spine(.851)+around((.121+.037*listen,side*(.249+.013*turn),.016*listen),body)
            direction=around((.151,0,-1),body)
        if i==0 and side<0:
            gaze=neck+around((.176,-.162,.204),head)
            arc=around((.273,-.286,.033),body)*4*reach*(1-reach)
            tip=tip.lerp(gaze,reach)+arc
            direction=direction.lerp(around((.107,1,-.021),head),reach)+Vector((.81,0,0))*4*reach*(1-reach)
        sleeve(m,upper,side,body,tip,direction,color,skin,reach)
    return m


def residents(H):
    if H.name!=DWELLERS:return
    import craft
    for i,(x,y,h) in enumerate(WATCH_SITES):
        # Bake the FK/IK solve as sparse shape keys, sampling every other frame
        # during the turn. Blending between poses doesn't move the feet.
        samples=[-2,252,282,309,329,346,355,362,371,379,389,407,423,618]
        samples+=list(range(TURN_FIRST-2,TURN_LAST+4,2))+[678,686,695,701]
        posed=resident_pose(i,samples[0])
        ob=posed.finish(H.site,H.name+'_Watcher_'+str(i+1),H.world(x,y,H.roof-.011))
        ob.scale=(h/1.733,)*3
        ob.shape_key_add(name='Feet on terrace')
        mesh=ob.data
        sk=mesh.shape_keys
        sk.name=ob.name+'_Turn'
        for j in range(1,len(samples)):
            frame=samples[j]
            pose=resident_pose(i,frame)
            if pose.faces!=posed.faces:raise ValueError('Robe topology changed')
            k=ob.shape_key_add(name='Pose %03d'%frame,from_mix=False)
            k.data.foreach_set('co',array('f',(t for p in pose.vertices for t in p)))
            for s in samples[j-1:j+2]:
                k.value=float(s==frame)
                k.keyframe_insert('value',frame=s)
        sk.animation_data.action.name=ob.name+'_Follow the birds'
        for fc in craft.curves(sk):
            for key in fc.keyframe_points:key.interpolation='LINEAR'


def build():
    """One mesh per built volume plus separate meshes for animated cloth and people.

    Apply the batter before placing props. Geometry added before batter_walls
    shares the retreat of the outer skin, while loose items on the roof
    or at ground level have their own gravity-aligned supports.
    """
    site=Village()
    for group,pads in base.HOUSES.items():
        for i,pad in enumerate(pads):
            for H in volumes(site,group,i,pad):
                if H.name=='A5_Loft':
                    dovecote(H)
                    H.finish()
                    continue
                house_body(H)
                yard(H)
                defects(H)
                dome(H)
                joists(H)
                fuel_rack(H)
                sitting_ledge(H)
                H.batter_walls()
                footwork(H)
                drying_ribs(H)
                hurdle(H)
                roof_stores(H)
                aired_mat(H)
                store_roof(H)
                ladder(H)
                stairs(H)
                jars(H)
                shade(H)
                H.finish()
                residents(H)
    minaret(site)
    print('VILLAGE',site.count,'polygons')
