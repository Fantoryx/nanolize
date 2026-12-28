"""Individual surface marks in skin coordinates.

Six packed local projections, in millimetres. R is local reflectance, G is
relief and B is fresh pink skin. Projections use the undeformed palm axes
and facial planes and remain fixed to the actor across every pose.
"""
from math import pi
import numpy as np
import bpy
import humankit as hk
from region_check_skin import unit,ramp,mathnode,blend
from region_check_cloth import rgb

TILE=1024
DERMIS_SEED=19720
ARM_HAIRS=6100
VELVET=5400
ABRASIONS=[('R',142,34,-.31,5.1),('R',154,-8,.26,3.8),('L',108,26,-.9,4.9)]
SPECKS=49
REGIONS=[(-26,-95,240,190),(-26,-95,240,190),(-99,1570,198,222),
         (-26,-95,240,190),(-26,-95,240,190),(-305,-88,320,220)]

def atlas():
    # A narrow raised lip at either side of an impressed line, and a
    # separate pigment channel: different marks survive at different scales.
    pixels=np.empty((2*TILE,3*TILE,4),np.float32)
    pixels[:]=(.5,.5,0,1)
    rng=np.random.default_rng(DERMIS_SEED)
    def line(x,y,dx,dy,width,albedo,height,pink=0,curve=0,rough=.1):
        x0,y0,s,t=REGIONS[tile]
        w=np.hypot(dx,dy)
        c=dx/w;sn=dy/w
        border=abs(curve)+width*4+1.5
        l=max(0,int((x-x0-abs(dx)-border)*TILE/s))
        r=min(TILE,int((x-x0+abs(dx)+border)*TILE/s)+1)
        b=max(0,int((y-y0-abs(dy)-border)*TILE/t))
        h=min(TILE,int((y-y0+abs(dy)+border)*TILE/t)+1)
        if l>=r or b>=h:return
        xx=((np.arange(l,r)+.5)*s/TILE+x0-x)[None,:]
        yy=((np.arange(b,h)+.5)*t/TILE+y0-y)[:,None]
        u=(c*xx+sn*yy)/w
        v=(c*yy-sn*xx-curve*u*u)/width
        v+=rough*(np.sin(u*8.7+1.12)+.59*np.cos(24.6*u))
        fade=np.maximum(1-u**2,0)**.81
        strength=fade*np.exp(-v*v)
        strength*=np.clip(1+rough*rng.standard_normal(u.shape)*.8,.05,1.95)
        a=pixels[b+TILE*(tile//3):h+TILE*(tile//3),l+TILE*(tile%3):r+TILE*(tile%3)]
        a[:,:,0]+=albedo*strength
        a[:,:,1]+=height*(strength-.39*fade*np.exp(-.49*(1.8-abs(v))**2))
        if pink:a[:,:,2]+=pink*strength
    for j,side in enumerate(['R','L']):
        for palm in [False,True]:
            tile=j+3*int(palm)
            # The two sets of transverse skin folds don't line up across
            # the hand. Register each over its own knuckle.
            for row,(x,y,k) in enumerate([(109,29,1),(112,1,1),(107,-24,.98),(95,-43,.77),
                                          (145,34,.76),(151,-5,.89),(139,-32,.77),(118,-52,.71),
                                          (166,36,.69),(178,-7,.73),(164,-38,.71),(132,-58,.62),
                                          (56,51,.94),(83,71,.86)]):
                angle=(.035,.033,-.14,-.21,.11,-.11,-.29,-.29,.093,-.12,-.3,-.43,.74,.53)[row]
                ca,sa=np.cos(angle),np.sin(angle)
                # Patch of thicker, slightly darker cuticle around each crease.
                line(x,y,6*k,1.4,5*k,-.043,.048,.068,rough=.31)
                n=3 if palm else 5
                for i in range(n):
                    offset=(i-.5*(n-1))*1.13*k+rng.uniform(-.36,.36)
                    extent=rng.uniform(4.9,10.8)*k
                    line(x+offset,y+rng.uniform(-1,1),-sa*extent,ca*extent,rng.uniform(.21,.49),
                         rng.uniform(-.125,-.021),rng.uniform(-.234,-.11),0,rng.uniform(-1.48,-.43),.28)
            if palm:
                # A warm blush under the thenar eminence and a few
                # shorter running folds at the heel of the hand.
                line(46,21,38,11,19.5,-.081,.007,.069,2,.036)
                line(44,-22,37,3,20.6,-.089,.005,.063,6,.072)
                for x,y,dx,dy,curve in [(85,-13,5,34,3.6),(77,12,-6,21,-3),(47,9,26,3,12),
                                         (57,-14,-7,21,4),(3,3,2,28,-6),(-1,6,1,23,-3)]:
                    line(x,y,dx,dy,.84,-.081,-.178,.11,curve,.22)
                    line(x+1.4,y+1,dx*.93,dy*.93,.45,-.036,-.118,.04,curve*.8)
                for i in range(25):
                    line(rng.uniform(24,88),rng.uniform(-26,24),rng.uniform(-6,5),rng.uniform(3,14),
                         rng.uniform(.17,.43),-.035,-.072,0,rng.uniform(-1.4,1.4),.23)
            else:
                for i in range(4):
                    y0=[22,6,-17,-33][i]
                    line(56,y0,42,[7,-1,-9,-13][i],3,-.031,.19,curve=2,rough=.04)
                line(34,6,31,8,1.45,-.081,.21,0,2.1)
                line(46,13,15,9,1,-.044,.114,0,-2.5)
                for sd,X,Y,ang,length in ABRASIONS:
                    if side!=sd:continue
                    dx,dy=length*np.sin(ang),length*np.cos(ang)
                    line(X,Y,dx,dy,2.87,-.12,.067,.5,.4,.41)
                    line(X,Y,dx,dy,1.13,-.24,-.16,.69,.36,.39)
                    line(X+.42,Y,dx*.73,dy*.73,.57,.08,-.041,.87,.24,.46)
                    line(X-1.52,Y+.25,dx*.64,dy*.64,.47,.18,.16,.04,.2,.34)
    tile=2
    # Opposing laugh lines. A few shallow ones run into the crow's feet.
    for side in (-1,1):
        for i in range(4):
            line(side*(49+.44*i),1701-1.64*i,side*(5.6+i*1.15),2.4-i*1.43,.49,
                  -.116,-.2,0,.53,.19)
        for i in range(2):
            line(33*side,1695-i*2.18,12.4*side,.42,.53,-.088,-.165,0,2.64,.11)
        line(24.6*side,1643,7.7*side,-15.1,1.52,-.046,-.109,0,-3.53,.21)
        line(32.9*side,1639,3.4*side,-6.5,.91,-.049,-.077,0,-.5,.16)
        line(38.4*side,1641,3.2*side,-2.7,2.85,-.042,-.061,.018,.5)
        line(8*side,1733,1.3*side,6,.79,-.063,-.12,0,-.49)
        for i in range(SPECKS):
            x=rng.normal(32,12)*side
            y=rng.normal(1681,8)
            r=.25+.92*rng.random()**3
            line(x,y,r,.23,r*.48,rng.uniform(-.18,-.051),rng.uniform(.02,.076),rough=.39)
    for x,y,w in [(-44.6,1671.3,1.14),(-42.2,1673,.68),(20,1743,.73),(-53,1691,1),(28,1661,.77)]:
        line(x,y,w,.37,w*.71,-.36,.21,0,0,.23)
    for i in range(3):
        line((-9.3,8,-2.2)[i],1735+i*5.6,(18,24.4,31.5)[i],(.71,-1.8,1.79)[i],.68,
             -.035,-.042,0,(-1.3,-2.7,-3.9)[i],.36)
    tile=5
    for i in range(3):
        line(-225+i*5,26,8,32,1.18,-.042,-.072,.006,-8,.21)
    for i in range(4):
        line(-51-i*11,14-6*i,49+i*8,.1-4*i,2.84,-.03,.15,0,1.41-i,.14)
    for i in range(140):
        line(rng.uniform(-269,-18),rng.uniform(-20,54),rng.uniform(.24,1.73),.23,.61,
             rng.uniform(-.15,.04),rng.uniform(-.029,.05),rough=.29)
    # Smaller lines fan across each pad and peter out toward the wrist.
    for tile in [3,4]:
        for x,y,dx,dy,curve in [(41,13,19,6,6.6),(59,6,17,16,2.5),(48,-16,-9,20,4),
                    (58,-18,13,12,3.5),(33,-23,-2,10,-2),(28,-12,-6,8,2)]:
            line(x,y,dx,dy,.73,-.036,-.087,.023,curve,.3)
            line(x+1,y-.74,dx*.58,dy*.58,.46,.042,.089,.014,.39*curve,.28)
        for _ in range(110):
            x=rng.uniform(16,91)
            y=rng.uniform(-42,39)
            line(x,y,rng.uniform(-6,6),rng.uniform(1.5,7.1),rng.uniform(.29,.81),
                 rng.uniform(-.049,.018),-.039,.019,rng.uniform(-1.6,1.1),.34)
    # Fine intersecting folds and scattered variations in pigment fade
    # from the knuckles towards the back of each hand. Keep the bony
    # landmark, break up the flat dark scan band on a bent digit.
    for tile in [0,1]:
        for x,y,a in [(145,34,.13),(151,-5,-.17),(139,-32,-.24),(118,-52,-.3),
                      (166,36,.15),(178,-7,-.1),(164,-38,-.26),(132,-58,-.35)]:
            for j in range(8):
                angle=a+rng.normal(0,.46)
                L=rng.uniform(1.25,4.9)
                line(x+rng.normal(0,2.8),y+rng.normal(0,3.7),
                     -np.sin(angle)*L,np.cos(angle)*L,rng.uniform(.21,.51),
                     rng.uniform(-.064,.017),rng.uniform(-.1,.034),0,rng.normal(0,.47),.28)
            line(x+1.4,y-.5,5.2,1.3,4.14,.067,.01,.05,1.7,.41)
        for i in range(245):
            x=rng.uniform(-10,174)
            y=rng.uniform(-60,68)
            L=rng.uniform(.34,2.31)
            line(x,y,L,rng.normal(0,.64),.62*L,rng.uniform(-.073,.041),
                 rng.uniform(-.048,.033),.013,rng.normal(0,.3),.34)
    img=bpy.data.images.new('CHECK_Fine_lines',width=TILE*3,height=TILE*2,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(np.clip(pixels,0,1).ravel())
    img.pack()
    return img

def map_skin(a,b):
    m=b.data
    old=m.uv_layers.active_index
    uv=m.uv_layers.new(name='CHECK_dermis',do_init=False)
    m.uv_layers.active_index=old
    m.uv_layers[old].active_render=True
    loops=np.empty(len(m.loops),np.int32)
    m.loops.foreach_get('vertex_index',loops)
    co=hk._np_co(m)
    pos=co[loops]
    layers=np.full((len(pos),2),.0001,dtype=np.float32)
    count=np.empty(len(m.polygons),np.int32)
    m.polygons.foreach_get('loop_total',count)
    origins=np.empty((len(m.polygons),3),np.float32)
    normals=np.empty_like(origins)
    m.polygons.foreach_get('center',origins.ravel())
    m.polygons.foreach_get('normal',normals.ravel())
    cent=origins.repeat(count,axis=0)
    norm=normals.repeat(count,axis=0)
    def project(tile,sel,x,y):
        x0,y0,w,h=REGIONS[tile]
        layers[sel,0]=((tile%3)+np.clip((x[sel]-x0)/w,.003,.997))/3
        layers[sel,1]=((tile//3)+np.clip((y[sel]-y0)/h,.003,.997))/2
    face=(cent[:,1]<-.084)&(cent[:,2]>1.578)
    project(2,face,pos[:,0]*1000,pos[:,2]*1000)
    for i,S in enumerate('RL'):
        h=hk._rig(a).hand[S]
        frame=np.array([h['f0'],h['a0'],h['pn0']])
        p=(pos-np.asarray(h['W0']))@frame.T*1000
        dk=(cent-np.asarray(h['W0']))@frame.T*1000
        up=(norm@frame[2])>0
        ok=(cent[:,0]*(1 if S=='L' else -1)>.294)&(abs(dk[:,2])<.13*1000)
        front=ok&(dk[:,0]>-15)
        project(i,front&~up,p[:,0],p[:,1])
        project(i+3,front&up,p[:,0],p[:,1])
        project(5,ok&~front,p[:,0],p[:,1])
    uv.data.foreach_set('uv',layers.ravel())

def detail(a,P):
    b=P['body']
    map_skin(a,b)
    mat=b.data.materials[0]
    nt=mat.node_tree
    p=hk._principled(mat)
    uv=nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map='CHECK_dermis'
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=atlas()
    nt.links.new(uv.outputs[0],tex.inputs['Vector'])
    channels=nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tex.outputs['Color'],channels.inputs[0])
    tone,h,scar=channels.outputs
    col=p.inputs['Base Color']
    c=blend(nt,'MULTIPLY',1,col.links[0].from_socket,mathnode(nt,'MULTIPLY',tone,1.99))
    c=blend(nt,'MIX',mathnode(nt,'MULTIPLY',scar,.56),c,rgb('B26044'))
    nt.links.new(c,col)
    n=p.inputs['Normal']
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00092
    bump.inputs['Strength'].default_value=.69
    nt.links.new(h,bump.inputs['Height'])
    nt.links.new(n.links[0].from_socket,bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],n)

def fuzz(a,P,coll):
    b=P['body']
    surf=hk._Surface(b)
    rng=np.random.default_rng(DERMIS_SEED+13)
    def attach(name,pts,uv,rad,rscale,colour):
        mat=hk._hair_material('CHECK_'+name,colour,.0,.56)
        ob=hk._curves_object('CHECK_'+name,b,pts,uv,rad,.17*rad,mat,rscale)
        coll.objects.link(ob)
        bpy.context.scene.collection.objects.unlink(ob)
    xyz=surf.co[surf.tv].mean(1)
    x,y,z=xyz.T
    # Only along the outer arm and the back of the hands. Roots clear the
    # hidden triangles under the hem, even with the work sleeves lifted.
    wt=surf.body_tri*ramp(.334,.395,abs(x))*ramp(1.317,1.256,z)*ramp(-.31,-.227,y)
    norm=surf.nrm[surf.tv].mean(1)
    d=norm[:,0]*np.sign(x)*.75+.66*norm[:,2]
    wt*=ramp(-.37,.58,d)
    rt,n,uv,*_=surf.sample(wt,ARM_HAIRS,rng)
    direction=np.stack([np.sign(rt[:,0])*.45,np.full(len(rt),-.71),np.full(len(rt),-.55)],axis=1)
    direction+=rng.normal(0,.24,direction.shape)
    direction=unit(direction-n*np.sum(n*direction,axis=1)[:,None])
    t=np.linspace(0,1,4)[None,:,None]
    length=rng.uniform(.002,.008,(len(rt),1,1))*ramp(-.29,-.14,rt[:,1])[:,None,None]
    pts=rt[:,None,:]+length*(t*direction[:,None,:]+n[:,None,:]*(.064+.26*t+.135*np.sin(t*pi)))
    attach('Arm_down',pts,uv,.000028,rng.uniform(.38,1.12,len(rt)),'dark_brown')
    cheek=surf.body_tri*ramp(.015,.044,abs(x))*ramp(-.054,-.119,y)*ramp(1.635,1.662,z)*ramp(1.72,1.687,z)
    cheek*=1-np.exp(-(((abs(x)-.031)/.023)**2+((z-1.703)/.012)**2))
    rt,n,uv,*_=surf.sample(cheek,VELVET,rng)
    length=rng.uniform(.0005,.0022,(len(rt),1,1))
    flow=unit(n*.52+np.array([0,.28,-.93])+rng.normal(0,.1,n.shape))
    pts=rt[:,None,:]+t*length*flow[:,None,:]
    attach('Down',pts,uv,.000016,rng.uniform(.31,1.08,len(rt)),'light_brown')

def nails(a,P):
    b=P['body'];m=b.data
    rig=hk._rig(a)
    coords=np.zeros((len(m.vertices),4),np.float32)
    co=hk._np_co(m)
    which=hk._vgroups(b,['fingernails','body'])
    nail=(which['fingernails']>.5)&(which['body']>.5)
    # Assign an individual bed frame to each distal phalanx. Mark the
    # cuticle, lunula and a narrow irregular free edge in that frame.
    for S in 'LR':
        fields=hk._vgroups(b,['finger%d-3.'%k+S for k in range(1,6)])
        for j,k in enumerate(['thumb','index','middle','ring','pinky']):
            bone='finger%d-3.'%(j+1)+S
            finger=fields[bone]>.076
            valid=finger&nail
            along=rig.tail[bone]-rig.head[bone]
            d=along.normalized()
            side=d.cross(rig.hand[S]['dorsal'][k]).normalized()
            u=co@np.array(side)
            v=co@np.array(d)
            for i,col in enumerate((u,v)):
                low,high=col[valid].min(),col[valid].max()
                coords[finger,i]=(col[finger]-low)/(high-low)
            coords[finger,2]=(.11,.07,.09,.081,.14)[j]
    # The cuticle on the skin side of the nail bed catches less light
    # than the keratin. Soften the pale band in the underlying scan.
    coords[nail,3]=1.
    attr=m.color_attributes.new(name='CHECK_nail_bed',type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set('color',coords.ravel())
    skin=m.materials[0]
    nt=skin.node_tree
    edge=nt.nodes.new('ShaderNodeAttribute')
    edge.attribute_name=attr.name
    cuticle=mathnode(nt,'MULTIPLY',edge.outputs['Alpha'],.85)
    base=hk._principled(skin).inputs['Base Color']
    c=blend(nt,'MULTIPLY',cuticle,base.links[0].from_socket,(.67,.58,.54))
    nt.links.new(c,base)
    mat=m.materials[2]
    nt=mat.node_tree
    pos=nt.nodes.new('ShaderNodeAttribute')
    pos.attribute_name=attr.name
    sep=nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(pos.outputs['Color'],sep.inputs[0])
    u,v,w=sep.outputs
    p=hk._principled(mat)
    def op(k,*args):return mathnode(nt,k,*args)
    t=op('SUBTRACT',u,.5)
    t2=op('MULTIPLY',t,t)
    bed=op('MULTIPLY_ADD',t2,.44,v)
    ms=nt.nodes.new('ShaderNodeMapRange')
    ms.interpolation_type='SMOOTHSTEP'
    nt.links.new(op('ADD',bed,w),ms.inputs[0])
    ms.inputs[1].default_value=.908
    ms.inputs[2].default_value=.966
    line=ms.outputs[0]
    root=op('MAXIMUM',0,op('MINIMUM',1,op('MULTIPLY_ADD',op('MULTIPLY_ADD',t2,1.41,v),-13,3.96)))
    stain=op('MULTIPLY_ADD',op('SINE',op('MULTIPLY',u,169)),.068,.934)
    base=p.inputs['Base Color']
    c=blend(nt,'MULTIPLY',1,base.links[0].from_socket,stain)
    c=blend(nt,'MIX',op('MULTIPLY',root,.17),c,rgb('DEBBA0'))
    wall=op('MULTIPLY',t2,3.42)
    c=blend(nt,'MULTIPLY',wall,c,(.78,.65,.55))
    c=blend(nt,'MIX',op('MULTIPLY',line,.46),c,rgb('D1AD8F'))
    nt.links.new(c,base)
    # Dry, short working nails have shallow ridges and a much
    # broader reflected sky than the wet glass in the same hand.
    weight=p.inputs['Coat Weight']
    for link in list(weight.links):nt.links.remove(link)
    weight.default_value=.055
    p.inputs['Coat Roughness'].default_value=.34
    p.inputs['Specular IOR Level'].default_value=.33
    rough=p.inputs['Roughness']
    nt.links.new(op('ADD',rough.links[0].from_socket,.145),rough)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000098
    bump.inputs['Strength'].default_value=.52
    nt.links.new(stain,bump.inputs['Height'])
    nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])

def eyebrow(a,P,coll):
    # Sparser, less directed hairs soften the two ends of each brow.
    n=1200
    rng=np.random.default_rng(9275)
    b=P['body'];s=hk._Surface(b)
    x,y,z=s.co[s.tv].mean(1).T
    ideal=np.interp(abs(x),[.011,.020,.033,.041,.047,.055],
                    [1.711,1.713,1.715,1.717,1.717,1.713])
    w=np.exp(-((z-ideal)/.0026)**2)*ramp(.008,.017,abs(x))*ramp(.057,.046,abs(x))
    w*=s.body_tri*ramp(-.115,-.146,y)
    rt,norm,uv,*_=s.sample(w,n,rng)
    across=np.sign(rt[:,0])
    flow=np.stack([across,np.zeros(n),.19+.56*ramp(.043,.018,abs(rt[:,0]))],axis=1)
    flow+=rng.normal(0,.32,(n,3))
    flow=unit(flow-norm*np.sum(norm*flow,axis=1)[:,None])
    t=np.linspace(0,1,5)[None,:,None]
    length=rng.uniform(.0031,.0074,(n,1,1))
    pts=rt[:,None,:]+length*(t*flow[:,None,:]+norm[:,None,:]*(.06+.13*np.sin(2.68*t)))
    hair=hk._hair_material('CHECK_Brow_fuzz','dark_brown',0,.49)
    ob=hk._curves_object('CHECK_Fine_brow',b,pts,uv,.000054,.000014,hair,rng.uniform(.52,1.19,n))
    coll.objects.link(ob)
    bpy.context.scene.collection.objects.unlink(ob)
