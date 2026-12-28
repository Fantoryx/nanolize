"""South continuation of the stepped town. Linked buildings, same air."""
from math import radians
from random import Random
import bpy
import base as B

# East, north, width, ridge (or terrace), bearing of street, matching
# building on the existing lanes, plaster. Spaces follow the hillside.
_STREETS = (
    (10.0,-28.15,8.8, .42, 154, 4, 0),
    (11.75,-44.90,10.25,6.5, 298, 10, 3),
    (-1.86,-38.95, 8.5, 4.62, 192, 14, 2),
    (-7.45,-48.85,8.3, 7.6, 193, 19, 0),
    (-16.25,-42.3,8.6,7., 185, 16, 1),
    (-26.95,-46.55,9., 6.5, 224, 17, 2),
    (26.85,-33.5,7.4,3.1,140,  3, 0),
    (-31.1,-37.2,8., 5.2, 216,  0, 0),
    (25.8,-45.35,10.75, 4.2, 156,  6, 1),

    (42.8,-54.6,10., 6.7, 154, 12, 1),
    (30.2,-55.9,10.,9.4, 134, 18, 0),
    (27.3,-68.6,10.,14.2, 163, 25, 1),
    (13.7,-67., 10.,12.3, 181, 14, 0),
    (5.4,-79., 11.,15.4, 156, 21, 1),
    (-4.,-67.,   9.,11.7, 189,  8, 2),
    (-16.,-75.8,11.,13.4, 203, 26, 0),
    (-28.6,-68.2,10.,11.3,193, 11, 1),
    (-45.2,-68.8,11.,10.3,207, 13, 0),

    (68.53,-102.1,15.35,19.75,149, 7, 0),
    (51.35,-105.2,13.,21.9, 134, 24, 2),
    (39.5,-123.9,14.,24.5,169,  4, 1),
    (18.6,-110.9,13.,22., 168, 22, 0),
    (5.7,-122.7, 14.,25.,189, 19, 0),
    (-8.6,-110.8,13.,22.2,164, 23, 2),
    (-25.,-127.1,14.,24.,182, 15, 1),
    (-38.3,-110.4,14.,21.5,193,16, 2),
    (-63.8,-115.8,15.,19.9,219, 9, 0),
)


def _earth(town):
    """Terraces fill the glimpses between blocks down to the old roof."""
    q=town.Part('bank')
    q.name='S2_Hill_Terraces'
    grade=[(25,-7.2),(28,-6.),(45,-3.5),(60,0.),(75,2.5),(90,4.9),
           (110,8.2),(125,11.2),(140,13.6),(180,20.8)]
    def level(a,d):
        end=max(B.ease(a,164,143), B.ease(a,188,208))
        return B.at(grade,d)[0]-4.8*end*B.ease(d,85,118)
    def pos(a,d,z):
        x,y,_=B.heading(a)*d
        return (-2.8+x,-1.+y,z)
    # The last shutter opens at 51.75. The eastern edge of the bank and
    # the ends of the garden walls must already be out of that frustum.
    q.grid([[pos(a,d,level(a,d)) for a in range(134,223)] for d,z in grade],
           'grove',smooth=True)
    rng=Random(427)
    for d in (36,56,85,96):
        a=138.
        while a<220:
            step=rng.uniform(3.,8.)
            span=step*d*.0175
            h=level(a,d)+rng.uniform(.45,1.15)
            q.box(pos(a,d,h-1.),(span*1.1,.52,2.),'tufo',(0,0,-a))
            q.box(pos(a,d,h), (span*1.1,.64,.15),'stone',(0,0,-a))
            for k in range(rng.randrange(5)):
                r=rng.uniform(.42,1.25)
                pt=pos(a+rng.uniform(-step*.51,step*.51),d+1.3,h-.32)
                q.lathe(pt,[(r*.68,-1.3),(r,.26),(.83*r,r*.85),(.28*r,r*1.1)],
                        rng.choice(('sageleaf','holm','laurel')),7)
            a+=step
    q.finish()


def _openings(town,i,house,w,d,idx,shade):
    """Continue the existing upper windows down the exposed façades."""
    q=town.Part('storey')
    q.name='S2_Hill_Sills_%02d'%i
    if i==2:
        # Back of the party wall on the shaded terrace. The side lane
        # has an older coat. This corner passes between the two faces.
        e=w*.5
        q.box((e+.008,0,-6.8),(.033,d,13.6),'mortar')
        for j in (-1,1):
            q.box((j*(e-.105),0,-.08),(.34,d+.09,.145),'stone')
            q.box((0,j*(d*.5-.10),-.08),(w-.55,.34,.145),'stone')
        obj=q.finish()
        obj.data.materials[0]=shade
        obj.parent=house
        q=town.Part('lane')
        q.name='S2_Hill_Casements'
        for j in (-1,0,1):
            town.opening(q,j*d*.304,-e-.039,-1.84,31+j,w=1.03,h=1.47)
            town.opening(q,j*d*.304,-e-.039,-4.97,14-j,w=1.03,h=1.47)
        obj=q.finish()
        obj.rotation_euler.z=radians(90)
        obj.parent=house
        return
    rng=Random(291+i)
    y=-d*.5
    def light(x,z,width,height):
        # Deep returns, cill and a pair of inset dark casements.
        for s in (-1,1):
            q.box((x+s*(width+.1)/2,y-.085,z),(.12,.20,height+.19),'stone')
            q.box((x+s*width*.25,y-.026,z),(width*.51,.06,height),
                  rng.choice(('soot','night','glass','iron')))
        q.box((x,y-.070,z),(.055,.091,height),'farsill')
        q.box((x,y-.122,z-height*.5),(width+.39,.27,.107),'coping')
        q.box((x,y-.093,z+height*.5),(width+.25,.21,.15),'mortar')
    bays=town.OPENINGS[idx]
    xs=[3.1*(n-(bays-1)*.5) for n in range(bays)]
    if bays==1 and i not in (2,3,8):
        for s in (-1,1):
            x=s*min(w*.31,3.19)
            xs.append(x)
            light(x,-1.63,1.,1.42)
    for x in sorted(xs):
        light(x,-4.72,rng.uniform(.94,1.18),rng.uniform(1.34,1.55))
        if i in (2,4,5,6):light(x,-7.78,1.0,1.44)
    if i in (2,4,5,7,9):
        town.downpipe(q,-.43*w,y,.08,8.8,r=.059)
    obj=q.finish()
    obj.parent=house


def build():
    for boat in ('MOTION_Crossing','MOTION_Bow wave','TOWN_launch',
                 'TOWN_chimney_stack','TOWN_chimney_flues'):
        obj=bpy.data.objects.get(boat)
        if obj: obj.hide_render=True
    if not bpy.data.objects.get('TOWN_steps_00'):
        return
    import region_town as town
    hill=B.collection('S2_Hill')
    def linked(src,label):
        ob=bpy.data.objects[src].copy()
        ob.name='S2_Hill_'+label
        hill.objects.link(ob)
        return ob
    ridge=linked('TOWN_western_ridge','Mountain')
    ridge.scale=(-1.,1.,.80)
    ridge.rotation_euler.z=radians(-104.)
    def wash(label,hexcode,weather,base=None):
        mat=town.plain(label,hexcode,.86)
        mat.name='S2_Hill_'+label
        # Less warmth in the limewash toward the shadowed side of the hill.
        shader=mat.node_tree.nodes.get('Principled BSDF')
        color=shader.inputs['Base Color']
        tint={'Lime':(1.53,1.33,.937),'Mauve':(1.83,1.34,1.008),'Shade':(1.38,1.08,.904),
              'Rose':(1.52,1.15,.905),'Brown clay':(1.72,1.32,.87)}[base or label]
        color.default_value=tuple(min(.95,u*v)*k for u,v,k in zip(mat.diffuse_color,tint,weather))+(1.,)
        if label!='Brown clay':
            # Soft vertical rain marks in local metres. Keep their scale
            # coarse enough to read through the haze and defocus.
            t=mat.node_tree
            def node(kind,x):
                n=t.nodes.new('ShaderNode'+kind)
                n.location=(shader.location.x+x,shader.location.y)
                return n
            xyz=node('TexCoord',-910)
            freq=node('VectorMath',-710)
            freq.operation='MULTIPLY'
            freq.inputs[1].default_value=(1.06,1.14,.63)
            stain=node('TexNoise',-520)
            stain.inputs['Scale'].default_value=1.15
            stain.inputs['Detail'].default_value=2.4
            stuc=node('MixRGB',-245)
            stuc.inputs[1].default_value=tuple(.66*k for k in color.default_value[:3])+(1.,)
            stuc.inputs[2].default_value=tuple(min(1.,1.31*k) for k in color.default_value[:3])+(1.,)
            t.links.new(xyz.outputs['Object'],freq.inputs[0])
            t.links.new(freq.outputs[0],stain.inputs[0])
            t.links.new(stain.outputs[0],stuc.inputs[0])
            t.links.new(stuc.outputs[0],color)
        return mat
    deep=(.358,.429,.57)
    cool=(.71,.755,.87)
    facade=[wash('Lime','C9C2B8',cool),wash('Rose','C6B2AB',(.63,.60,.68)),
            wash('Mauve','A9A3A8',(1.,1.,1.)),wash('Slate','C9C2B8',deep,'Lime')]
    tile=wash('Brown clay','8D7468',(.63,.66,.78))
    shade=wash('Shade','C9C2B8',deep,'Lime')
    glass=town.plain('Shaded panes','7C7C76',.45)
    glass.name='S2_Hill_Dark glass'
    tile2=tile.copy()
    tile2.name='S2_Hill_Earlier clay'
    tint=tile2.node_tree.nodes['Principled BSDF'].inputs['Base Color']
    tint.default_value=tuple(k*.70 for k in tint.default_value[:3])+(1.,)
    for i,(x,y,width,z,az,idx,c) in enumerate(_STREETS,1):
        ob=linked('TOWN_steps_%02d'%idx,'%02d'%i)
        w,d=town.BLOCKS[idx][3:5]
        ob.rotation_euler.z=radians(-az)
        ob.scale=(width/w,min(1.,width/d),1.)
        # Gabled houses use eaves as their origin.
        rise=max(v[2] for v in ob.bound_box) if idx in town.PITCHES else .37
        if z>1.1:
            z=1.1+.6*(z-1.1)
        if i in (9,10,11,13,22):
            c=3
        ob.location=(x,y,z-rise)
        for slot in ob.material_slots:
            k=slot.material.name.removeprefix('TOWN_')
            if k in ('chalk','butter','cream','sand','buff','rose','fade','sage'):
                slot.link='OBJECT'
                slot.material=facade[c]
            elif k in ('soot','night') or (i==3 and k in ('iron','shutter','slat','fadedgreen','glass')):
                slot.link='OBJECT'
                slot.material=glass
            elif k in ('pot','calce','pantile','pitch'):
                slot.link='OBJECT'
                slot.material=tile2
            elif k in ('old','terracotta'):
                slot.link='OBJECT'
                slot.material=tile
        if i<=16:
            _openings(town,i,ob,w,d,idx,shade)
    _earth(town)
