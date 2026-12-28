"""Copper cut. Short layers grow over the centre part, turn behind one ear,
and swing on a keyed, point-weighted bend in head space."""
import numpy as np
import bpy
from math import sin,cos,pi
from mathutils import Vector as V, Matrix
from region_green_person import NAME,hk
import base as B

HAIR_SEED=23991
FRINGE_BUNDLES=24
TEMPLE_BUNDLES=31
CROWN_LOCKS=17
NAPE_BUNDLES=36
STRAY_CURLS=12
FINE_LOCKS=12
TENDRILS=6
SWEPT_LOCKS=8
RES=21
E=B.ease

def sample(v,t):
    q=np.concatenate([v[:1],v,v[-1:]])
    t=np.minimum(len(v)-1.00001,np.maximum(0,t*(len(v)-1)))
    i=np.floor(t).astype(int)
    u=(t-i)[...,None]
    a,b,c,d=[q[i+j] for j in range(4)]
    return b+.5*u*((c-a)+u*((2*a-5*b+4*c-d)+u*(3*(b-c)+d-a)))

def layers():
    rng=np.random.default_rng(HAIR_SEED)
    groups=[];radii=[]
    def bundle(points,n,width,frizz=.8,slope=.12,loose=.06):
        guide=np.asarray(points,dtype=float)
        t=np.linspace(0,1,RES)[None,:]
        q=np.minimum(1.,t*rng.normal(.966,.051,(n,1))+.034*t)
        # Clump cores break up into smaller wavy locks and individual stray hairs.
        loose_strand=rng.random((n,1,1))<loose
        lift=rng.uniform(.4,1.4,(n,1,1))*(1+loose_strand*2.5)
        guide+=rng.normal(0,1.2,guide.shape)
        u=t[:,:,None]
        lock=sample(guide,q)
        # Bend the high, lifted segments over the skull without a hinge
        # at a guide point. Leave the ringlets and flyaways below loose.
        crown=hk._smooth(1588.,1645.,lock[:,1:-1,2])[:,:,None]
        for _ in range(3):
            lock[:,1:-1]+=.211*crown*(lock[:,2:]+lock[:,:-2]-2*lock[:,1:-1])
        r0=rng.normal(0,width,(n,1,3))
        r1=rng.normal(0,width*.80,(n,1,3))
        lock+=(r0*(1-.9*u)+r1*u)
        phases=rng.uniform(-pi,pi,(n,1,3))
        lock+=lift*frizz*(np.cos(phases+u*8)*1.44+np.sin(phases*3.1+15*u)*.73)
        lock+=rng.normal(0,.16,lock.shape)
        lock[:,:,2:]+=rng.normal(0,4.6,(n,1,1))*u**4
        lock+=loose_strand*rng.normal(0,5.1,(n,1,3))*u
        groups.append(lock*.001)
        radii.append(np.clip(rng.normal(.89,.16,n),.46,1.27))
    for i in range(FRINGE_BUNDLES):
        t=(i+rng.random())/FRINGE_BUNDLES
        s=-1 if t<.36 else 1
        d=(.36-t)/.36 if s<0 else (t-.36)/.64
        x=-12+s*d*69
        y=-159+.0058*x*x
        z=1598-14*d**2+8*sin(d*7.1+s)*.6+rng.uniform(-5,7)
        # Short waves across forehead, leave a notch over the inside of one brow.
        crown=-14+s*(9+d*21)
        bundle([(crown,-83,1650),(crown-s*6,-106,1665-4*d),
           (crown+s*5,-132,1666-10*d),(.42*x+.58*crown,-153+14*d*d,1653-6*d),
           (.80*x+.20*crown,y-1,1636),(x+s*1.9,y-5,1617),
           (x+s*6,y-6.5,z+8),(x+s*10,y-1,z)],rng.integers(89,182),3.5,.73,loose=.09)
    for i in range(TEMPLE_BUNDLES):
        s=1 if i%2 else -1
        t=(i+rng.random())/TEMPLE_BUNDLES
        y=-136+t*105
        tipy=y+17+21*t+rng.uniform(-6,8)
        h=1462+12*sin(3*t+1.9)+rng.uniform(-5,18)
        r=95+7*sin(t*7)+rng.uniform(-3,4)
        z=1667-11*t-7*(1-t)**3
        bundle([(-12+s*9,-98+56*t,1654),(-12+s*(18+16*t),-111+73*t,z+9),
               (s*51,-125+73*t,z-1),(s*77,y-2+9*t,1630+6*sin(t*11)),
               (s*r,y+4,1596),(s*(r-5),y+22,1561),
               (s*(r+2),y+28,1531),(s*(r+6),tipy+10,1498),
               (s*(r-4),tipy,h+6),(s*(r-16),tipy-11,h)],
               rng.integers(94,206),4.6,1.11,loose=.064)
    # Round the ends of the bob around the nape.
    for i in range(NAPE_BUNDLES):
        t=(i+rng.random())/NAPE_BUNDLES
        a=pi*t
        x=cos(a)
        y=sin(a)
        h=1454+7*cos(3*a+.2)+rng.uniform(-10,9)
        bend=rng.uniform(0,7)
        bundle([(46*x,-23,1636),(53*x,-25+31*y,1655),
              (79*x,-27+57*y,1637),(97*x,-28+74*y,1608),
              (92*x,-21+72*y,1570),(101*x,-24+82*y,1539),
              ((109-bend)*x,-27+84*y,1509),(105*x,-20+77*y,h+21),
              (92*x,-28+62*y,h),(79*x,-31+49*y,h+2)],
              rng.integers(98,182),4.9,1.04,loose=.12)
    for i in range(STRAY_CURLS):
        s=1 if i%2 else -1
        y=rng.uniform(-135,-67)
        x=rng.uniform(78,99)
        a=rng.uniform(-21,28)
        bundle([(s*41,y+11,1637),(s*74,y-8,1632+a),(s*104,y-19,1611+a),
               (s*(x+23),y-20,1578+a),(s*x,y-26,1549+a),
               (s*(x+10),y-32,1529+a),(s*(x+26),y-32,1502+a),
               (s*(x+16),y-24,1482+a)],rng.integers(6,20),1.65,1.15,loose=.07)
    # Small overlaid clumps over the parting. A few separate into grey, steeply
    # curling guard hairs, breaking the repeated wave of the underlayer.
    for i in range(CROWN_LOCKS):
        s=1 if i%3 else -1
        t=(i+rng.uniform(.1,.9))/CROWN_LOCKS
        x=-17+rng.uniform(-3,4)
        q=x+s*(9+42*t)
        h=1596-7*t+6*sin(8*t+s)+rng.uniform(-2,10)
        y=-164+.0043*q*q
        bundle([(x,-77+12*t,1644),(x-2*s,-105+9*t,1669),
            (x+6*s,-133+17*t,1672-rng.uniform(-3,4)),(x+(q-x)*.43,-152+11*t,1657),
            (x+(q-x)*.78,y-3,1636+t*7),
            (q+4*s,y-6,h+24),(q+s*7,y-5,h+8),(q+s*14,y+1,h)],rng.integers(80,173),2.67,.62,loose=.045)
    # Behind one ear, broader S-shaped waves turn back onto the nape.
    for i in range(24):
        s=1 if i%2 else -1
        t=(i+rng.uniform(.1,.9))/24
        root=-8+s*rng.uniform(1,39)
        y=-125+58*t
        h=1456+28*t+rng.uniform(-10,11)
        bundle([(root,-66,1642),(root+21*s,-98,1663-5*t),
                (s*70,y,1644),(s*86,y-8,1611),(s*86,y+13,1580),
                (s*78,y+26,1543),(s*89,y+18,1512),(s*83,y+29,h+18),
                (s*75,y+38,h+2),(s*68,y+43,h)],rng.integers(70,120),3.38,.69,loose=.048)
    for i in range(29):
        # Individual dry, short, less obedient hairs across the top of the cut.
        s=-1 if i%4==0 else 1
        t=rng.uniform(-1,1)
        z=1668+rng.uniform(-2,10)
        x=-13+rng.uniform(-15,9)
        u=-67+t*49
        bundle([(x,u,1645),(x+s*2,u-30,z-7),(x+s*19,u-48,z+7),
                (x+s*39,u-50,z+5),(x+s*56,u-50,z-2),(x+s*67,u-57,z-26),
                (x+s*72,u-61,z-34)],rng.integers(1,6),2.11,.8,loose=.1)

    # Strands that escaped the comb. Split the fringe, then pull two locks
    # out and around the temples. Most of the weight stays behind the eyes.
    for i in range(FINE_LOCKS):
        bias=i/(FINE_LOCKS-1)
        x=-31+72*bias
        q=-10+.32*x
        z=1581+11*sin(2.78*bias)+rng.uniform(-5,4)
        bundle([(q,-114,1654),(q-3,-141,1664),(q-2,-161,1651),
                (.8*q+.2*x,-171+x*x*.004,1629),
                (x*.84,-170+x*x*.006,1605),(x,-163+x*x*.005,z+7),
                (x+8,-158+x*x*.005,z),(x+14,-154+x*x*.005,z+1)],
                rng.integers(20,39),.98,.39,loose=.06)
    for s in (-1,1):
        for i in range(TENDRILS):
            u=i/TENDRILS
            d=rng.uniform(-4,4)
            v=1641+13*sin(u*5.2)
            bundle([(s*28,-106,1656),(s*52,-147+u*21,1650),(s*(74+d),-151+u*25,v-7),
                    (s*95,-141+u*21,1602),(s*(85+d),-149+u*24,1579),
                    (s*81,-143+u*33,1557),(s*(84+d),-140+u*29,1534),
                    (s*(98+d),-124+u*24,1515),(s*(94+d),-115+u*16,1506)],
                   rng.integers(18,35),1.18,.67,loose=.11)

    # Fine hairs crossing the part, caught above the inner right brow.
    for i in range(SWEPT_LOCKS):
        u=i/SWEPT_LOCKS
        x=-24+22*u
        bundle([(x,-89,1646),(x-4,-111,1664),(x-2,-139,1664+5*u),
                (x+4,-155,1657),(x+14,-170,1635),(x+20,-172,1619),
                (x+23,-168,1598+13*u),(x+32,-155,1591+14*u)],
               rng.integers(23,52),1.43,.51,loose=.035)
    return np.concatenate(groups,axis=0).astype(np.float32),np.concatenate(radii).astype(np.float32)

def spring():
    ng=bpy.data.node_groups.new('GREEN_hair_swing','GeometryNodeTree')
    ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    new=ng.nodes.new;link=ng.links.new
    src=new('NodeGroupInput');out=new('NodeGroupOutput')
    dyn=new('GeometryNodeSetPosition')
    link(src.outputs['Geometry'],dyn.inputs['Geometry'])
    link(dyn.outputs['Geometry'],out.inputs['Geometry'])
    at=new('GeometryNodeInputNamedAttribute')
    at.data_type='FLOAT';at.inputs['Name'].default_value='GREEN_flex'
    off=new('ShaderNodeVectorMath');off.operation='SCALE'
    link(at.outputs['Attribute'],off.inputs['Scale'])
    st=new('GeometryNodeInputNamedAttribute')
    st.data_type='FLOAT_VECTOR';st.inputs['Name'].default_value='GREEN_swivel'
    turn=new('ShaderNodeVectorMath');turn.operation='SCALE'
    link(st.outputs['Attribute'],turn.inputs[0])
    add=new('ShaderNodeVectorMath');add.operation='ADD'
    link(off.outputs['Vector'],add.inputs[0]);link(turn.outputs['Vector'],add.inputs[1])
    link(add.outputs['Vector'],dyn.inputs['Offset'])
    for f,g in B.frames():
        dx,dy,dz,rot=B.at([
            (80,1,-3,1,-.02),(94,-3,-6,.3,-.04),(101,0,-5,.5,.0),
            (107,3,-9,1,.045),(119,1,-12,1,.035),(123,-1,-10,2,.015),
            (128,6,-6,4,.117),(132,4,8,2,-.053),(137,-2,-5,.8,.026),
            (235,2,0,.4,.008),(253,-1,-2,0,-.031),(266,3,1,.7,.023),(276,-1,2,.3,-.025),
            (304,4,-2,.8,.041),(370,-2,2,1,-.025),(410,1,0,0,.013),
            (447,3,1,1.3,.04),(471,6,-4,1.4,.074),(489,12,-6,2.1,.116),
            (500,-4,5,-.5,-.07),(509,1,6,-2,.018),(516,3,-5,3,.029),
            (523,-5,-10,2,-.052),(530,-2,-7,-1,-.02),(537,1,-4,0,.01),
            (543,-7,-6,1.7,-.083),(549,-14,2,4.1,-.205),(554,-6,6,1.3,-.081),
            (559,9,-3,1,.112),(565,-4,-6,1,-.047),(571,3,-4,.5,.032),
            (579,-1,-6,0,-.011),(588,-3,-3,1.7,-.035),(595,3,4,1,.05),
            (602,-1,-1,0,-.021),(639,2,-2,.7,.022),(685,-2,-2,1,-.04),
            (704,2,0,1,.02),(724,1,0,.2,0)],g)
        inp=off.inputs[0];inp.default_value=(dx*.001,dy*.001,dz*.001)
        inp.keyframe_insert('default_value',frame=f)
        inp=turn.inputs['Scale'];inp.default_value=rot
        inp.keyframe_insert('default_value',frame=f)
    return ng

def rig_hair(arm,ob,points,ng,weight):
    # Follow rigid skull. The keyed deformer is local, weighted away from roots.
    for md in list(ob.modifiers):ob.modifiers.remove(md)
    cu=ob.data
    cu.surface=None
    bone=arm.data.bones['head']
    ob.parent=arm;ob.parent_type='BONE';ob.parent_bone='head'
    ob.matrix_parent_inverse=(bone.matrix_local @ B.tr((0,bone.length,0))).inverted()
    ob.matrix_basis=Matrix.Identity(4)
    x,y,z=points.reshape(-1,3).T
    f=np.tile(np.linspace(0,1,points.shape[1]),len(points))
    t=hk._smooth(.14,1,f)
    w=hk._smooth(1.602,1.471,z)*.74+hk._smooth(1.67,1.58,z)*.26
    fall=t*w*weight
    attr=cu.attributes.new('GREEN_flex','FLOAT','POINT')
    attr.data.foreach_set('value',fall.astype(np.float32))
    attr=cu.attributes.new('GREEN_swivel','FLOAT_VECTOR','POINT')
    a=np.column_stack((-y-.045,x,x*.11))
    attr.data.foreach_set('vector',(a*fall[:,None]).astype(np.float32).ravel())
    md=ob.modifiers.new('GREEN_swing','NODES');md.node_group=ng
    cu.update_tag()

def tuck(points):
    # A short cut falling over the left ear and tucked away from the right cheek.
    x,y,z=points.reshape(-1,3).T
    t=np.tile(np.linspace(0,1,points.shape[1]),len(points))
    tip=hk._smooth(.28,.85,t)
    side=hk._smooth(.048,.081,abs(x))
    pull=tip*side*hk._smooth(1.568,1.469,z)
    x+=np.where(x<0,.012*pull,-.005*pull)
    y-=pull*.0045
    x+=np.sign(x)*.0035*tip*np.cos(y*50+z*41)
    # Sweep back along her left temple. Keep the fine wisps at the fringe.
    q=hk._smooth(1.624,1.540,z)*hk._smooth(.055,.091,x)
    q*=hk._smooth(-.012,-.066,y)*tip
    y+=q*.032
    z+=.013*q

def wisps(arm,base,ng):
    """Escaped locks. Some wisps catch the sun along their lengths, some
    turn back towards the roots. All coordinates in the head rest frame."""
    rng=np.random.default_rng(17301)
    u=rng.uniform
    strands=[]
    radius=[]
    tint=[]
    t=np.linspace(0.,1.,26)
    for i in range(93):
        s=1 if i%2 else -1
        v=u(0,1)
        if i<36:
            # Sweep over the parietal ridge, then break forward off the ear.
            # The two sides are cut at different lengths.
            side=-139+98*v
            x=-21+u(-4,11)
            bend=u(6,24)
            lift=u(-4,14)
            height=u(1490,1547)+13*s
            d=u(-12,19)
            path=[(x,-93+58*v,1643),(x+14*s,-116+76*v,1670+lift),
                  (57*s,side-12,1654+lift),(94*s,side-14,1622+lift),
                  (s*(99+bend),side-3,1585+d),(s*(102+bend*.36),side+10,1556+d),
                  (s*(92+bend*.39),side+23,height+16),(s*(75+bend),side+u(2,38),height)]
            if i%3==0:path=path[:6]
            w=u(.38,1.38)
        elif i<64:
            # Spiralling ends come loose from the waves at the nape.
            side=-22-78*v
            h=1466+u(-17,20)
            b=u(-13,9)
            turn=u(-8,15)
            path=[(s*75,side-14,1611),(s*91,side-18,1590),
                  (s*(104+b),side-17,1556+turn),(s*(116+b),side-10,1529+turn),
                  (s*(119+b),side+5,h+32),(s*(110+b),side+6,h+10),
                  (s*(93+b),side,h+2),(s*(78+b),side-11,h+9)]
            if i%4==0:path=path[:5]+[(s*122,side,h+7)]
            w=u(.53,1.1)
        elif i<82:
            # Stray forelocks curl back towards the part.
            b=u(-20,8)
            a=u(-18,25)
            d=u(-4,13)
            stop=1586+u(0,21)
            path=[(b,-118,1644),(b+a*.23,-145,1657+d),(b+a*.5,-168,1643+d),
                  (b+a,-180,1621),(b+a+s*13,-179,stop+11),
                  (b+a+s*18,-169,stop),(b+a+s*24,-154,stop-1)]
            w=u(.37,.93)
        else:
            b=u(-112,-74)
            a=u(-36,4)
            h=u(2,14)
            path=[(a,b,1646),(a+s*3,b-11,1674),
                  (a+s*16,b-30,1674+h),(a+s*47,b-31,1675+h*.4),
                  (a+s*75,b-32,1650),(a+s*91,b-28,1621)]
            w=u(.22,1.72)
        path=np.array(path,dtype=float)
        path+=rng.normal(0,1.38,path.shape)
        k=2 if i%9==1 else 1 if i%4==0 else 0
        for j in range(rng.integers(3,13)):
            r=u(.72,1.24)
            q=t*u(.84,1.04)
            p=sample(path,q)
            for _ in range(6):
                p[1:-1]+=.34*(p[:-2]+p[2:]-2*p[1:-1])
            p+=rng.normal(0,w,(1,3))+rng.normal(0,w*1.2,(1,3))*t[:,None]**3
            p+=np.sin(u(-pi,pi,(1,3))+t[:,None]*u(8,17))*u(.25,.80)*w
            p+=rng.normal(0,.061,p.shape)
            strands.append(p*.001)
            radius.append(.000077*r*(1-.91*t**2))
            tint.append(k)
    pts=np.array(strands,np.float32)
    cu=bpy.data.hair_curves.new('GREEN_halo')
    cu.add_curves([len(t)]*len(pts))
    cu.points.foreach_set('position',pts.ravel())
    cu.points.foreach_set('radius',np.asarray(radius,np.float32).ravel())
    for label,tone,rough in [('russet','red',.31),('sienna','auburn',.35),('honey','ginger',.27)]:
        mat=hk._hair_material('GREEN_'+label+'_wisps',tone,.015,rough)
        cu.materials.append(mat)
    idx=cu.attributes.new('material_index','INT','CURVE')
    idx.data.foreach_set('value',np.array(tint,np.int32))
    ob=bpy.data.objects.new('GREEN_windblown',cu)
    base.users_collection[0].objects.link(ob)
    rig_hair(arm,ob,pts,ng,1.185)

def separate(pts,strength):
    # Correlate by root position so fibres travel in small locks with distinct
    # ends. Preserve the part, open a little air around one temple.
    x,y,z=pts.transpose(2,0,1)
    u=np.linspace(0,1,pts.shape[1])[None,:]
    p=np.sin(197*x[:,1:2]-146*y[:,1:2]+87*z[:,1:2])
    b=np.sin(-88*x[:,1:2]+211*y[:,1:2]+111*z[:,1:2])
    side=hk._smooth(.052,.091,abs(x))*hk._smooth(1.65,1.552,z)
    tip=hk._smooth(.27,.97,u)
    x+=np.sign(x)*strength*side*(.006*p+.003*np.cos(79*z+23*y+3*b))-.008*side*hk._smooth(.055,.083,x)
    y+=strength*(.005*p*tip+.007*b*side)
    z+=strength*(.006*p+.005*b)*u**2
    x+=strength*.004*tip*np.cos(7*u+3*b)
    # The fringe breaks at the parting. Leave a short wedge of forehead
    # visible above the raised eyebrows as the longer pieces sweep sideways.
    bangs=hk._smooth(-.117,-.158,y)*hk._smooth(1.648,1.582,z)*hk._smooth(1.522,1.567,z)
    notch=np.exp(-((x+.009)/.032)**2)*bangs
    z+=bangs*(.0025+.0021*b)+notch*(.013+.0023*p)
    x+=notch*np.tanh((x+.009)*121)*.011
    y-=notch*.003

def cut(arm,parts):
    ng=spring()
    base=parts['hair']
    pts=np.empty((len(base.data.points)//16,16,3),np.float32)
    base.data.points.foreach_get('position',pts.ravel())
    # Roll the old straight tips inward and soften the underlayer around the neck.
    x,y,z=pts.reshape(-1,3).T
    w=hk._smooth(1.51,1.45,z)
    x*=1-.10*w;y+=w*.006
    tuck(pts)
    separate(pts,.77)
    base.data.points.foreach_set('position',pts.ravel())
    rig_hair(arm,base,pts,ng,.59)
    pts,rs=layers();n,k=pts.shape[:2]
    tuck(pts)
    separate(pts,1.)
    cu=bpy.data.hair_curves.new('GREEN_lifted_bob')
    cu.add_curves([k]*n)
    cu.points.foreach_set('position',pts.ravel())
    radii=np.linspace(.000064,.000017,k)[None,:]*rs[:,None]
    cu.points.foreach_set('radius',radii.astype(np.float32).ravel())
    mat=hk._hair_material('GREEN_sunlit_copper','red',.016,.339)
    hair=next(nd for nd in mat.node_tree.nodes if nd.type=='BSDF_HAIR_PRINCIPLED')
    # Midsummer bleaching is most visible along the outer layers of the bob.
    # The pale inner wisps stay distinct from the darker auburn roots.
    info=next(nd for nd in mat.node_tree.nodes if nd.bl_idname=='ShaderNodeHairInfo')
    mel=hair.inputs['Melanin']
    scale=mat.node_tree.nodes.new('ShaderNodeMapRange')
    scale.inputs['To Min'].default_value=1.015
    scale.inputs['To Max'].default_value=.794
    mat.node_tree.links.new(info.outputs['Intercept'],scale.inputs['Value'])
    burn=mat.node_tree.nodes.new('ShaderNodeMath')
    burn.operation='MULTIPLY'
    mat.node_tree.links.new(mel.links[0].from_socket,burn.inputs[0])
    mat.node_tree.links.new(scale.outputs[0],burn.inputs[1])
    mat.node_tree.links.new(burn.outputs[0],mel)
    hair.inputs['Tint'].default_value=(.98,.586,.414,1)
    hair.inputs['Random Color'].default_value=.207
    hair.inputs['Random Roughness'].default_value=.23
    cu.materials.append(mat)
    ob=bpy.data.objects.new('GREEN_tousled',cu)
    base.users_collection[0].objects.link(ob)
    rig_hair(arm,ob,pts,ng,1.0)
    wisps(arm,base,ng)
