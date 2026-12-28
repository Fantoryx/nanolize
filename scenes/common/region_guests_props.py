"""Thrown slipware, travelling menisci and split-palm weaving."""
import math
from math import exp, sin, cos, pi, sqrt
import numpy as np
import bpy
from mathutils import Vector as V
import region_guests as G
from region_guests import PREFIX, B, mesh, material, lathe, attach, tube, E
from region_guests_material import Shader

CHIP_LOCI=((.021,.048,.1081,.00415),(-.032,.042,.1069,.00304))
GLAZE_EDGE=.093
MENISCUS_MEMORY=39

def glaze():
    """A spun pale blue glaze and a second dip, in white slip. Leave
    the edges of the two nicks rough and the dry foot unglazed."""
    m=material('Mist glaze','8FA6AE',.26,Coat_Weight=.34,Coat_Roughness=.21)
    a=Shader(m)
    p=a.node('TexCoord').outputs['Object']
    sep=a.node('SeparateXYZ');a.put(p,sep.inputs[0]);x,y,z=sep.outputs
    big=a.noise(29,p)
    pin=a.noise(692,p,detail=2.)
    lines=a.noise(43,a.scale(p,(.42,.42,5.4)),detail=2)
    glaze=a.blend(a.map(big,.24,.74),'718F9B','9EB5B8')
    flow=a.noise(27,a.scale(p,(3.1,3.1,.69)),detail=4)
    blush=a.map(flow,.691,.823)
    glaze=a.blend(a.times(blush,.28),glaze,'AAA884')
    glaze=a.blend(a.map(z,-.043,-.094,0,.33),glaze,'436979')
    glaze=a.blend(1.,glaze,a.map(lines,.18,.84,.91,1.068),'MULTIPLY')
    dust=a.map(pin,.245,.157)
    glaze=a.blend(dust,glaze,'6E584A')
    # One broad run on the camera side. The lower end wells into a bead.
    drip=a.math('ABSOLUTE',a.add(a.add(x,a.times(big,.015)),a.lin(z,.13,-.033)))
    hoard=a.map(a.math('ABSOLUTE',a.add(z,-.045)),.006,.002)
    width=a.add(.0031,a.add(a.times(hoard,.00203),a.map(z,.057,.096,0,.0088)))
    tongue=a.map(a.math('SUBTRACT',width,drip),-.0013,.0009)
    below=a.math('MAXIMUM',0.,a.add(.045,a.times(z,-1)))
    edge=a.math('SQRT',a.add(a.times(below,below),a.times(drip,drip)))
    tongue=a.times(tongue,
           a.math('MAXIMUM',a.map(z,.043,.046),a.map(edge,.0063,.0044)))
    tongue=a.times(tongue,a.map(y,.012,.034))
    crown=a.map(a.add(z,a.lin(big,.024,-.012)),GLAZE_EDGE-.001,GLAZE_EDGE+.001)
    slip=a.math('MAXIMUM',crown,tongue)
    albedo=a.blend(slip,glaze,a.blend(big,'DFDBCC','FFF5DF'))
    chip=0.
    for cx,cy,cz,r in CHIP_LOCI:
        d=a.node('VectorMath');d.operation='DISTANCE'
        a.put(p,d.inputs[0]);a.put((cx,cy,cz),d.inputs[1])
        q=a.add(d.outputs['Value'],a.lin(pin,.003,-.0015))
        chip=a.math('MAXIMUM',chip,a.map(q,r,r-.00051))
    clay=a.blend(pin,'986C4A','CEAB8E')
    a.into('Base Color',a.blend(chip,albedo,clay))
    a.into('Roughness',a.add(a.map(big,.246,.72,.241,.412),a.times(chip,.33)))
    a.into('Coat Weight',a.lin(chip,-.265,.265))
    a.into('Coat Roughness',a.map(flow,.23,.71,.181,.264))
    a.bump(flow,.00081,.59)
    a.bump(lines,.00111,.31)
    a.bump(pin,.00021,.31)
    a.bump(a.add(slip,a.times(chip,-1)),.0014,.71)
    a.into('Coat Normal',a.get('Normal'))
    return m

def moving_surface(ob,w,track,z,r,n):
    """Drive a narrow ring of water from horizontal vessel acceleration.
    The centre is level at all times. Integrate from global time at every cut."""
    water=w==G.HOST
    amount=.0044 if water else .0028
    width=.011 if water else .008
    pos=np.array([v.co[:] for v in ob.data.vertices])
    ob.shape_key_add(name='Level')
    k=[]
    x,y,h=pos.T
    dr=np.maximum(0,r-np.hypot(x,y))
    near=(h>z-.003)
    for coord,d in enumerate([x,y]):
        key=ob.shape_key_add(name=('Along','Across')[coord])
        key.slider_min=-1.
        new=pos.copy()
        new[:,2]+=amount*near*np.exp(-(dr/width)**2)*(d/r)
        key.data.foreach_set('co',np.ascontiguousarray(new,dtype='f').ravel())
        k.append(key)
    # Deep-water first mode of a circular vessel, with viscous decay.
    omega=sqrt(9.81*1.841/r)/24
    mem={g:track(g) for g in range(B.START-MENISCUS_MEMORY-3,B.END+4)}
    for f,g in B.frames():
        q=V((0.,0.,0.))
        for j in range(MENISCUS_MEMORY):
            frame=g-j
            acc=mem[frame+1]+mem[frame-1]-2*mem[frame]
            q-=acc*(exp(-.124*j)*sin((j+.5)*omega))
        for key,value in zip(k,q):
            key.value=math.tanh(value*(28 if water else 57))
            key.keyframe_insert('value',frame=f)
    B.linear(ob.data.shape_keys)

def pitcher():
    o=B.bake(attach('Pitcher',None,None),lambda g:B.tr(B.pitcher(g)))
    blue=glaze()
    clay=material('Fired clay','A97557',.71)
    water=material('Spring water','FAFCFF',.012,Transmission_Weight=1.,IOR=1.333)
    # East shoulder is tangent to the pressed glass at g271. The pinched
    # pouring lip is off-axis to leave the glass an unobstructed approach.
    def warp(v,i,a):
        x,y,z=v
        tip=exp(-25*(1-cos(a+1.045)))
        t=E(z,.058,.112)
        pinch=1+.009*sin(3*a+.41)+.005*cos(5*a-1.3)
        irregular=1+(pinch-1)*E(z,.044,.098)
        # Slightly off round, with two indentations in the dry exposed
        # edge. Keep the cylinder tangent to the glass at +X, z = 40 mm.
        rim=sum(exp(-((x-cx)**2+(y-cy)**2+(z-cz)**2)/(r*r)) for cx,cy,cz,r in CHIP_LOCI)
        irregular-=.022*rim
        if i in range(8,13):
            irregular+=E(.039-z,0,.046)*(.007*sin(3*a+.6+z*19)+.0037*cos(5*a-1.3))
        return (x*irregular+.012*tip*t,y*irregular-.021*tip*t,
                z+.008*t*tip+.00071*t*sin(3*a)-.0019*rim)
    rz=[(.027,-.106),(.030,-.107),(.031,-.109),(.034,-.110),(.046,-.110),(.047,-.109),
        (.047,-.103),(.049,-.101),(.06,-.096),(.067,-.085),(.071,-.067),(.073,-.035),
        (.074,.009),(.075,.04),(.07445,.046),(.073,.05),(.069,.057),(.06,.063),(.049,.069),(.043,.078),
        (.042,.086),(.043,.094),(.047,.100),(.052,.103),(.054,.106),(.053,.109),(.05,.110),
        (.047,.109),(.046,.106),(.043,.104),(.039,.097),(.037,.088),(.038,.077),(.044,.067),
        (.056,.059),(.064,.052),(.069,.041),(.069,.01),(.066,-.066),(.063,-.077),(.059,-.085),
        (.054,-.09),(.043,-.095),(.027,-.096)]
    ob=lathe('Pitcher thrown body',rz,blue,o,G.PITCHER_SEGMENTS,warp)
    ob.data.materials.append(clay)
    for p in ob.data.polygons:
        if p.index<6*G.PITCHER_SEGMENTS:p.material_index=1
    d=V(B.PITCHER_R);d.z=0;d.normalize()
    handle=[(*tuple(d*r+G.UP*z),w) for r,z,w in
        [(.041,.078,1.43),(.067,.084,1.22),(.101,.081,1.14),(.113,.067,1.03),
         (.11477,.042,1.),(.11477,.014,1.),(.11477,-.02,1.),(.109,-.048,1.02),(.088,-.062,1.16),(.066,-.069,1.42)]]
    # Tessellate the rounded handle once. The same surface drives the
    # highlight, the thumb bearing down on top, and all four fingertips.
    temporary=tube('Handle path',handle,.011,blue,o)
    dg=bpy.context.evaluated_depsgraph_get()
    ear=bpy.data.meshes.new_from_object(temporary.evaluated_get(dg),depsgraph=dg)
    bpy.data.objects.remove(temporary,do_unlink=True)
    attach('Pitcher pulled ear',ear,o)
    if not ear.materials:ear.materials.append(blue)
    fill=lathe('Pitcher water',[(.04,-.0954),(.0594,-.085),(.0664,-.066),(.0694,.01),(.0694,.041),
          (.0644,.052),(.0564,.059),(.0444,.067),(.039,.077),(.038,.082),(.036,.0808),
          (.034,.0806),(.030,.0806),(.025,.0806),(.018,.0806)],water,o)
    moving_surface(fill,G.HOST,B.pitcher,.0806,.038,64)
    ref=attach('Jug grip centre',None,o)
    ref.location=B.PITCHER_R
    return ref

def tumbler():
    o=B.bake(attach('Lemon glass',None,None),lambda g:B.tr(G.toast(g)))
    glass=material('Glass','F9FDFF',.053,IOR=1.523,Transmission_Weight=1)
    # Let the light reach the lemon pulp on the sun side of the tumbler.
    # Caustics off at the farm otherwise makes this into a dark cavity.
    ga=Shader(glass)
    out=next(n for n in ga.N if n.type=='OUTPUT_MATERIAL')
    transparent=ga.node('BsdfTransparent')
    transparent.inputs['Color'].default_value=(.93,.965,.972,1)
    mix=ga.node('MixShader')
    ga.put(ga.node('LightPath').outputs['Is Shadow Ray'],mix.inputs[0])
    ga.put(ga.p.outputs[0],mix.inputs[1])
    ga.put(transparent.outputs[0],mix.inputs[2])
    ga.put(mix.outputs[0],out.inputs[0])
    juice=material('Lemon granita','D9B23A',.209,IOR=1.333,Transmission_Weight=.104,Coat_Weight=.28,
           Subsurface_Weight=.53,Subsurface_Scale=.009,Subsurface_Radius=(1.,.65,.24))
    a=Shader(juice)
    bits=a.noise(265,a.node('TexCoord').outputs['Object'])
    a.into('Base Color',a.blend(a.map(bits,.29,.73),'ECB931','FFE27C'))
    def warp(v,i,a):
        x,y,z=v
        return x+.00137*E(z,-.029,-.039),y,z
    lathe('Tumbler',[(.018,-.038),(.023,-.039),(.024,-.04),(.028,-.04),(.03,-.039),
          (.0305,-.037),(.03065,-.032),(.03072,-.029),(.0325,.038),(.032,.0395),(.031,.04),(.030,.0395),(.0295,.038),
          (.0275,-.029),(.026,-.031),(.023,-.032),(.017,-.032)],glass,o,G.TUMBLER_SEGMENTS,warp)
    fill=lathe('Yellow drink',[(.022,-.03225),(.02635,-.03125),(.02775,-.029),(.02908,.015),(.02868,.0152),
          (.0278,.0134),(.025,.013),(.023,.013),(.019,.013),(.016,.013)],juice,o,G.TUMBLER_SEGMENTS)
    moving_surface(fill,G.GARDENER,G.toast,.013,.029,G.TUMBLER_SEGMENTS)
    return o

def cushions(arm,w,prop):
    """Compress the soft pads around a round grip in prop space. This comes
    after the deform rig and subdivision, so nail and skin travel together.
    Only the tiny volume immediately around a grip affects the hand."""
    ob=G.hk.parts(arm)['body']
    radius,length={G.HOST:(.011,.057),G.GARDENER:(.0315,.046),G.GRAN:(.009,.072)}[w]
    tree=bpy.data.node_groups.new(PREFIX+w+' grip compression','GeometryNodeTree')
    tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    nodes=tree.nodes;link=tree.links.new
    info=nodes.new('GeometryNodeObjectInfo')
    info.transform_space='RELATIVE'
    info.inputs['Object'].default_value=prop
    def put(val,p):
        if hasattr(val,'node'):link(val,p)
        else:p.default_value=val
    def math(op,x,y):
        a=nodes.new('ShaderNodeMath');a.operation=op
        put(x,a.inputs[0]);put(y,a.inputs[1])
        return a.outputs[0]
    def vec(op,x,y=None):
        a=nodes.new('ShaderNodeVectorMath');a.operation=op
        put(x,a.inputs[0])
        if y is not None:put(y,a.inputs[3] if op=='SCALE' else a.inputs[1])
        return a.outputs['Value' if op in ('DOT_PRODUCT','LENGTH') else 'Vector']
    axis=nodes.new('ShaderNodeVectorRotate')
    axis.rotation_type='EULER_XYZ';axis.inputs[0].default_value=(0,0,1)
    put(info.outputs['Rotation'],axis.inputs['Rotation'])
    up=axis.outputs[0]
    q=vec('SUBTRACT',nodes.new('GeometryNodeInputPosition').outputs[0],info.outputs['Location'])
    z=vec('DOT_PRODUCT',q,up)
    d=vec('SUBTRACT',q,vec('SCALE',up,z))
    normal=vec('NORMALIZE',d)
    surface=radius+(.00043 if w!=G.GRAN else .00029)
    if w==G.GARDENER:
        # The pressed foot is off centre by 1.37 mm. Transition to
        # that flare only on the lowest, outside finger.
        foot=math('MINIMUM',1.,math('MAXIMUM',0.,math('MULTIPLY',-100.,math('ADD',z,.028))))
        surface=math('ADD',surface,math('ADD',math('MULTIPLY',z,.0266),math('MULTIPLY',foot,.00131)))
    pen=math('MAXIMUM',0.,math('SUBTRACT',surface,vec('LENGTH',d)))
    depth=math('SUBTRACT',length,math('ABSOLUTE',z,0.))
    mask=math('MINIMUM',1.,math('MULTIPLY',math('MAXIMUM',0.,math('ADD',depth,.001)),168.))
    moved=vec('SCALE',normal,math('MULTIPLY',pen,mask))
    if w==G.HOST:
        # Carry the weight on the heel of the left hand. The narrow annulus
        # of the foot presses into the mound below the thumb. Blend it away
        # outside the rising profile, letting thumb and fingers cradle it.
        root=nodes.new('GeometryNodeObjectInfo')
        root.transform_space='RELATIVE'
        root.inputs['Object'].default_value=prop.parent
        q=vec('SUBTRACT',nodes.new('GeometryNodeInputPosition').outputs[0],root.outputs['Location'])
        z=vec('DOT_PRODUCT',q,up)
        r=vec('LENGTH',vec('SUBTRACT',q,vec('SCALE',up,z)))
        def plus(x,y):return math('ADD',x,y)
        def times(x,y):return math('MULTIPLY',x,y)
        def high(x):return math('MAXIMUM',x,0.)
        def smooth(x,a,b):
            return math('MINIMUM',1.,high(times(plus(x,-a),1/(b-a))))
        # An outside envelope fitted to the dry foot, rising through the
        # lower heel of the pitcher. Blend the steps over the skin.
        # Stay flat across the annulus and the first skin quad beyond
        # its edge. Otherwise a sloping quad cuts the corner of the foot.
        h=plus(-.11033,times(.00742,smooth(r,.0491,.0555)))
        h=plus(h,times(.00614,smooth(r,.051,.060)))
        h=plus(h,times(.01091,smooth(r,.0602,.0673)))
        h=plus(h,times(.01765,smooth(r,.0671,.071)))
        active=times(smooth(z,-.048,-.071),smooth(r,.075,.071))
        moved=vec('SUBTRACT',moved,vec('SCALE',up,times(high(math('SUBTRACT',z,h)),active)))
    points=nodes.new('GeometryNodeSetPosition')
    link(nodes.new('NodeGroupInput').outputs[0],points.inputs[0])
    link(moved,points.inputs['Offset'])
    geom=points.outputs[0]
    if w==G.HOST:
        geom=pad_surface(tree,geom,bpy.data.objects[PREFIX+'Pitcher pulled ear'],.00080)
        geom=pad_surface(tree,geom,bpy.data.objects[PREFIX+'Pitcher thrown body'],.00033)
    if w==G.GARDENER:
        geom=pad_surface(tree,geom,G.hk.parts(arm)[G.DENIM],.00031)
    link(geom,nodes.new('NodeGroupOutput').inputs[0])
    md=ob.modifiers.new('Pad pressure','NODES')
    md.node_group=tree

def pad_surface(tree,source,target,offset):
    """Seat finger pads on a curved support. Account for sagitta across
    the knuckle quads on the small-radius handle. Query only the hands."""
    link=tree.links.new
    new=tree.nodes.new
    support=new('GeometryNodeObjectInfo')
    support.transform_space='RELATIVE'
    support.inputs['Object'].default_value=target
    geo=support.outputs['Geometry']
    p=new('GeometryNodeInputPosition').outputs[0]
    nearest=new('GeometryNodeProximity')
    nearest.target_element='FACES'
    link(geo,nearest.inputs['Geometry'])
    link(p,nearest.inputs['Sample Position'])
    norm=new('GeometryNodeSampleNearestSurface')
    norm.data_type='FLOAT_VECTOR'
    link(geo,norm.inputs['Mesh'])
    link(p,norm.inputs['Sample Position'])
    link(new('GeometryNodeInputNormal').outputs['Normal'],norm.inputs['Value'])
    def fn(kind,x,y,vectors=False):
        nd=new('ShaderNodeVectorMath' if vectors else 'ShaderNodeMath')
        nd.operation=kind
        link(x,nd.inputs[0])
        port=nd.inputs[3 if kind=='SCALE' else 1]
        if isinstance(y,(float,int)):port.default_value=y
        else:link(y,port)
        return nd.outputs['Value' if vectors and kind=='DOT_PRODUCT' else 0]
    n=norm.outputs['Value']
    d=fn('SUBTRACT',p,nearest.outputs['Position'],True)
    gap=fn('DOT_PRODUCT',d,n,True)
    move=fn('MAXIMUM',fn('ADD',fn('MULTIPLY',gap,-1.),offset),0.)
    near=fn('LESS_THAN',nearest.outputs['Distance'],.009)
    dp=fn('SCALE',n,fn('MULTIPLY',near,move),True)
    hand=new('GeometryNodeInputNamedAttribute')
    hand.data_type='FLOAT'
    hand.inputs['Name'].default_value='Hand colour'
    deform=new('GeometryNodeSetPosition')
    link(source,deform.inputs['Geometry'])
    link(fn('GREATER_THAN',hand.outputs['Attribute'],.16),deform.inputs['Selection'])
    link(dp,deform.inputs['Offset'])
    return deform.outputs[0]

RAFFIA_TONES=('D7C8A0','C9AF80','B79B6F','DECCA1','D4C296')
FAN_HUB=.183
WEAVE_STEP=.00535
WEAVE_ANGLE=.628
HEM_TURNS=94
SEED=85213

def bast(n,c):
    m=material(n,c,.69,Sheen_Weight=.18)
    a=Shader(m)
    coord=a.node('TexCoord').outputs['Object']
    ridges=a.noise(158,a.scale(coord,(1.,.71,.26)),detail=2.)
    a.into('Base Color',a.blend(1,c,a.map(ridges,.24,.72,.77,1.19),'MULTIPLY'))
    a.bump(ridges,.00054,.53)
    return m

def flex(ob):
    # Thin blades of palm cup under drag and spring behind the hand.
    co=np.array([v.co[:] for v in ob.data.vertices])
    x,y,z=co.T
    def shape(name,dist):
        key=ob.shape_key_add(name=name)
        key.slider_min=-1.
        p=co.copy()
        p[:,1]+=dist
        key.data.foreach_set('co',np.ascontiguousarray(p,dtype='f').ravel())
        return key
    ob.shape_key_add(name='Woven')
    u=np.clip((z-.07)/.222,0.,1.)
    key=shape('Drag',u**2*.0091+x*u*.012)
    for f,g in B.frames():
        a=(g-245.6)*2*pi/G.FAN_PERIOD+.29*sin(.068*(g-.6))
        dip=E(g,536,555)-E(g,587,606)
        key.value=(-.65*cos(a)+.31*sin(a))*(1-.68*dip)
        key.keyframe_insert('value',frame=f)
    B.linear(ob.data.shape_keys)

def weave(parent):
    """Cross two sets of split leaves, one over, one under. Taper each
    blade independently and clip its two cut ends inside the hoop."""
    rng=np.random.default_rng(SEED)
    vv=[];ff=[];colour=[]
    c=cos(WEAVE_ANGLE);s=sin(WEAVE_ANGLE)
    R=(G.FAN_R-.0015)/WEAVE_STEP
    for cross in (0,1):
        for i in range(-G.FAN_BINDINGS//2,G.FAN_BINDINGS//2+1):
            w=rng.uniform(.456,.493)
            stop=sqrt(R*R-(abs(i)-w)**2)
            pigment=int(rng.integers(0,len(RAFFIA_TONES)))
            if abs(i)==3 and cross:pigment=2
            steps=int(math.ceil(3*stop))
            for j in range(-steps,steps+1):
                for side in (-1,1):
                    v=i+side*(w-.018*sin(i*3+j*.041))
                    extent=sqrt(max(.001,R*R-v*v))
                    q=j/steps*extent
                    a,b=(v,q) if cross else (q,v)
                    x=(a*c+b*s)*WEAVE_STEP
                    z=(b*c-a*s)*WEAVE_STEP
                    h=(-1)**(i+cross)*.00087*cos(pi*q)
                    y=.0021*(x/.11)**2-.0017*(z/.11)**2+.00047*sin(x*56+z*39)
                    vv.append((x,y+h,FAN_HUB+z))
                if j>-steps:
                    k=len(vv)-4
                    face=(k,k+1,k+3,k+2)
                    ff.append(face if cross else face[::-1])
                    colour.append(pigment)
    m=[bast('Sun-dried palm '+str(i),v) for i,v in enumerate(RAFFIA_TONES)]
    ob=mesh('Palm weave',vv,ff,m[0],parent)
    for mat in m[1:]:ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',np.array(colour,dtype='i'))
    flex(ob)
    # Spiral binding over a split reed on the edge.
    vv=[];ff=[];idx=[]
    def loop(radius,offset,turns,n,sides,pigment):
        start=len(vv)
        for i in range(n):
            a=2*pi*i/n
            for j in range(sides):
                t=2*pi*j/sides
                x,z=.1086*cos(a),.1086*sin(a)
                y=.0021*(x/.11)**2-.0017*(z/.11)**2+.00047*sin(x*56+z*39)
                r=offset*cos(a*turns)+radius*cos(t)
                h=offset*sin(a*turns)+radius*sin(t)
                vv.append((x+r*cos(a),y+h,FAN_HUB+z+r*sin(a)))
                k=start+i*sides
                l=start+(i+1)%n*sides
                m=(j+1)%sides
                ff.append((k+j,k+m,l+m,l+j))
                idx.append(pigment)
    loop(.0025,0,0,128,8,0)
    loop(.00074,.00254,HEM_TURNS,HEM_TURNS*6,4,1)
    edge=mesh('Bound edge',vv,ff,bast('Cane edge','AD7E48'),parent)
    edge.data.materials.append(bast('Cord','D8BC80'))
    edge.data.polygons.foreach_set('material_index',np.array(idx,dtype='i'))
    flex(edge)
    # A fraying cord springs out from near the 3 o'clock position.
    vv=[];ff=[]
    for i in range(14):
        u=i/13
        p=(.1042+.022*sin(u*2.1),-.001-.0049*sin(3.3*u)-.006*u,.208+.025*u+.0063*sin(4*u))
        for q in (-1,1):
            vv.append((p[0]+q*.00124*(1.-.74*u),p[1],p[2]-q*.00041))
        if i:
            k=2*i
            ff.append((k-2,k-1,k+1,k))
    loose=mesh('Loose end',vv,ff,edge.data.materials[1],parent)
    flex(loose)

def palm_fan():
    o=B.bake(attach('Palmetto',None,None),G.fan)
    cane=bast('Cane','A47A49')
    lathe('Fan haft',[(.006,-.051),(.008,-.050),(.009,-.048),(.009,.054),(.008,.069),
           (.006,.083),(.003,.114)],cane,o,24)
    weave(o)
    lathe('Handle binding',[(.0065,.067),(.0087,.068),(.0088,.071),(.0083,.072),(.0086,.073),
            (.008,.074),(.0085,.076),(.0079,.077),(.007,.080)],bast('Rattan','D8BC80'),o,24)
    return o
