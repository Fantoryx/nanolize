"""Fit pigmentation, folds and nail detail on each individual kit mesh."""
import math
from math import sin,cos,pi
import bpy
import numpy as np
from mathutils import Vector as V
import region_guests as G
from region_guests import PREFIX, GARDENER, GRAN, HOST, SEEDS, hk, B
from region_guests_fabric import vertex_float, fade
from region_guests_material import Shader
import region_guests_portrait as portrait

FACE_PIXELS=640
MAP_EDGE=.232
# Three characteristic crease lengths per eye and their fainter neighbours.
LAUGH_LINES=((.043,-.002,.060,.005,.00081),(.044,-.004,.059,-.004,.00084),(.042,-.006,.062,-.016,.00072))
SUN_SPOTS={GARDENER:24,HOST:66,GRAN:117}
# The kit's skin photographs have quite different white balance. Measurements
# on untoned cheek texels set these per-channel gains, independent of light.
GAIN={GARDENER:(2.10,3.18,3.02),HOST:(.88,1.09,1.39),GRAN:(1.28,2.89,3.41)}

def face_map(w,face):
    """Coordinates are in the rest face, measured from the eyes. Red stores
    sculpted furrows, green pigment and blue a burnish on the raised bank."""
    n=FACE_PIXELS
    u=(np.arange(n,dtype=np.float32)+.5)/n-.5
    x,y=np.meshgrid(u*MAP_EDGE,u*MAP_EDGE)
    nrm=np.ones_like(x)
    furrow=np.zeros_like(x); pigment=furrow.copy();bank=furrow.copy()
    rng=np.random.default_rng(SEEDS[w])
    depth={GARDENER:.31,HOST:.68,GRAN:1.18}[w]
    ds=face['eye'][0]/.03
    dh=(face['eye'][2]-face['mouth_z'])/.063
    x=x/ds;y=y/dh
    def line(a,b,c,d,curv,width,strength):
        dx=c-a;dy=d-b
        t=((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy)
        z=(dx*(y-b)-dy*(x-a))/math.hypot(dx,dy)
        r=z-curv*4*t*(1-t)
        K=fade(0,.26,t)*fade(1,.63,t)*strength*depth
        if w==GRAN:
            # The brow furrows taper where the frontalis tensions vary.
            # Keep the irregularities coarser on the longer brow lines.
            length=math.hypot(dx,dy)
            phase=a*751-b*424+curv*670
            r+=np.minimum(.00048,length*.009)*(.9*np.sin(360*length*t+phase)+.46*np.cos(718*length*t+.27*phase))
            K*=.87+.14*np.sin(521*length*t+phase)+.138*np.cos(246*length*t-1.2*phase)
        np.maximum(furrow,K*np.exp(-(r/width)**2),out=furrow)
        np.maximum(bank,K*np.exp(-((r-1.9*width)/(width*1.42))**2),out=bank)
    for sign in (-1,1):
        off=rng.uniform(-.001,.001)
        # Nasolabial folds and a small dimple.
        line(sign*.014,-.037,sign*.034,-.069,-sign*.0035,.00132,.87)
        line(sign*.026,-.065,sign*.032,-.052,sign*.002,.00095,.65)
        line(sign*.028,-.064,sign*.033,-.083,-sign*.0009,.0011,.72 if w==GRAN else .29)
        # Bags below the lower lid. Leave the sclera clear.
        line(sign*.013,-.004,sign*.049,-.006,-sign*.0063,.00083,.86)
        line(sign*.012,-.009,sign*.044,-.014,-sign*.0067,.0011,.67 if w!=GARDENER else .25)
        for i,(a,b,c,d,width) in enumerate(LAUGH_LINES):
            line(sign*a,b,sign*(c+off),d+off,.0007*i,width,.82)
        line(sign*.014,.009,sign*.045,.006,sign*.0064,.00098,.91)
        line(sign*.006,.012,sign*.009,.029,-sign*.0017,.00078,.72)
    if w!=GARDENER:
        for j in range(4):
            z=.024+j*.006
            line(-.044+.006*(j%3),z,.041-.003*((j+1)%3),z+.003,-.0025+.0006*j,.00074,.64-.078*j)
    # Asymmetric pin-sized macules with a few recognisable marks.
    for k in range(SUN_SPOTS[w]):
        s=rng.choice([-1.,1.]);u=rng.uniform(.014,.065)*s
        v=rng.uniform(-.047,.044)
        if abs(v)<.011: v-=.021
        r=rng.lognormal(np.log(.00066),.42)
        if k==0:u,v,r=(-.034,-.027,.00132)
        ix=int((u*ds/MAP_EDGE+.5)*n);iy=int((v*dh/MAP_EDGE+.5)*n)
        size=max(7,int(r*n*3/MAP_EDGE))
        sl=np.s_[iy-size:iy+size,ix-size:ix+size]
        Q=((x[sl]-u)/r)**2+((y[sl]-v)/(.88*r))**2
        pigment[sl]=np.maximum(pigment[sl],np.exp(-Q**1.2)*rng.uniform(.36,.92))
    img=bpy.data.images.new(PREFIX+w+' Expression creases',width=n,height=n,alpha=False)
    img.colorspace_settings.name='Non-Color'
    pix=np.stack([furrow,pigment,bank,nrm],axis=2).astype(np.float32)
    img.pixels.foreach_set(pix.ravel());img.update();img.pack()
    return img

def brow_groom(curves,w):
    # Thin the inner brow, taper into the arch. Keep a scatter of coarse
    # hairs at the tail where the growth pattern reverses.
    n=len(curves.points)
    co=np.empty((n,3),dtype='f')
    curves.points.foreach_get('position',co.ravel())
    r=np.empty(n,dtype='f')
    curves.points.foreach_get('radius',r)
    roots=co.reshape((len(curves.curves),-1,3))[:,0]
    seed=np.random.default_rng(SEEDS[w]+BROW_SEED)
    scale=seed.uniform(.44,.98,len(roots))
    scale*=.55+.45*fade(.013,.037,np.abs(roots[:,0]))
    scale*=np.where(seed.random(len(roots))<.19,.12,1.)
    r*=np.repeat(scale,n//len(roots))
    curves.points.foreach_set('radius',r)
    curves.update_tag()

def complexion(arm,w):
    parts=hk.parts(arm)
    body=parts['body'];surf=hk._Surface(body);face=hk._face_frame(surf,arm)
    portrait.portrait(body,w,surf,face)
    portrait.enamel(parts['teeth'],w)
    cx,cy,cz=face['eye']
    x,y,z=surf.co.T
    front=fade(cy+.069,cy+.008,y)
    facearea=front*fade(.082,.066,np.abs(x))*fade(.108,.079,np.abs(z-cz))
    vertex_float(body,'Forehead',facearea)
    if w==HOST:
        # Shaved this morning. The follicles still tint the temples and
        # the nape. Keep the silhouette clean and vary the sheen.
        shade=hk._hair_region(surf,hk._Head(surf,arm),.38)
        cropped=np.zeros(len(x))
        for j in range(3):
            np.maximum.at(cropped,surf.tv[:,j],shade)
        vertex_float(body,'Shave',cropped)
    if w==GARDENER:brow_groom(parts['brows'].data,w)
    if w==GRAN:
        # Grey undercoat follows the strand roots. Leave the first few
        # millimetres mostly bare and allow the skin to show between hairs.
        field=body.data.color_attributes.get('hk_mask1')
        if field:
            arr=np.empty((len(field.data),4),'f')
            field.data.foreach_get('color',arr.ravel())
            arr[:,3]*=.09
            field.data.foreach_set('color',arr.ravel())
    # Wrist to nail colouring, real fingertip locations from the fitted rig.
    rig=hk._rig(arm)
    import region_guests_hands as hands
    hands.hand_fields(arm,w,body,surf)
    knuckle=0.*x
    for side in 'LR':
        for k in range(1,6):
            f=rig.fingers[side][['thumb','index','middle','ring','pinky'][k-1]]
            p0=np.array(rig.head[f[0]])
            base=np.linalg.norm(surf.co-p0,axis=1)
            if w==GRAN and k>1:
                np.maximum(knuckle,fade(.026,.014,base),out=knuckle)
    vertex_float(body,'Knuckle',knuckle)
    for m in list(body.data.materials):
        skin=m.name.endswith('.skin');nail=m.name.endswith('.nails')
        a=Shader(m)
        # Retain the human kit's lips, eye margins, SSS and joint masks.
        for node in a.N:
            if node.label=='hk_tone':node.inputs['Saturation'].default_value=.97
        colour=a.get('Base Color')
        colour=a.blend(.41 if nail else 1,colour,GAIN[w],'MULTIPLY')
        if skin:
            if w==GRAN:
                # Keep silver hairs neutral over a warm scalp. The cheek
                # white balance would otherwise turn the grey undercoat blue.
                scalp=a.map(a.add(a.attr('hk_scalp'),a.times(a.noise(173),.48)),.59,1.27)
                scatter=a.noise(272,detail=2)
                colour=a.blend(scalp,colour,a.blend(scatter,'513C33','827369'))
            mask=a.attr('Forehead')
            split=a.node('SeparateXYZ');a.put(a.rest,split.inputs[0])
            uv=a.node('CombineXYZ')
            a.put(a.lin(split.outputs['X'],1/MAP_EDGE,.5),uv.inputs['X'])
            a.put(a.lin(split.outputs['Z'],1/MAP_EDGE,.5-cz/MAP_EDGE),uv.inputs['Y'])
            tex=a.image(face_map(w,face),uv.outputs[0])
            ch=a.node('SeparateColor');a.put(tex,ch.inputs[0])
            furrows,spots,bank=[a.times(o,mask) for o in list(ch.outputs)[:3]]
            colour=a.blend(furrows,colour,(.46,.38,.34),'MULTIPLY')
            colour=a.blend(spots,colour,(.36,.33,.31),'MULTIPLY')
            colour=a.blend(bank,colour,(1.21,1.15,1.1),'MULTIPLY')
            a.bump(a.add(a.times(furrows,-1),a.times(bank,.44)),.001,.65)
            # Colour variation at scales big enough to remain in the frame.
            dermis=a.noise(85,detail=4)
            pores=a.noise(413,detail=3)
            warmth=a.map(dermis,.24,.76)
            colour=a.blend(warmth,colour,(1.09,.94,.86),'MULTIPLY')
            colour=a.blend(1.,colour,a.map(pores,.27,.73,.895,1.109),'MULTIPLY')
            rough=a.get('Roughness')
            if w==HOST:
                crown=a.map(a.add(a.attr('Shave'),a.times(dermis,.38)),.28,1.13)
                pepper=a.times(crown,a.map(pores,.37,.65,.92,.06))
                colour=a.blend(pepper,colour,(.53,.66,.78),'MULTIPLY')
                rough=a.add(rough,a.times(crown,a.map(dermis,.34,.67,-.151,-.033)))
                a.bump(pepper,.000061,.36)
            a.into('Roughness',a.add(rough,a.map(dermis,.25,.75,-.085,.045)))
            a.p.inputs['Subsurface Weight'].default_value=.67
            colour=hands.colour(a,colour,w)
            colour=portrait.colour(a,w,colour)
        elif m.name.endswith('.lips'):
            colour=portrait.lip_colour(a,w,colour)
        if nail:
            # Translucent nail bed and a modest whitening towards the tip.
            edge=a.map(a.attr('Along palm'),1.56,1.91)
            colour=a.blend(1,colour,(.756,.596,.536) if w!=HOST else (.652,.532,.466),'MULTIPLY')
            colour=a.blend(a.times(edge,.094),colour,'CBB798')
            a.into('Roughness',a.map(edge,.12,.84,.366,.491))
        if w==GARDENER and B.STATE=='B' and (skin or nail):
            colour=hands.earth(a,colour,nail)
        a.into('Base Color',colour)
    # The iris and tear film remain entirely lit by the set. At a grazing
    # angle the meniscus catches a broader piece of the overcast sky.
    for eye in parts['eyes'].data.materials:
        p=hk._principled(eye)
        if eye.name.endswith('.eyeball'):
            for node in eye.node_tree.nodes:
                if node.type=='MAP_RANGE':
                    node.inputs['To Max'].default_value=.611 if w==GARDENER else .568
                if node.type=='HUE_SAT':
                    node.inputs['Value'].default_value=.829 if w==GARDENER else .841
                    node.inputs['Saturation'].default_value=.81
        if eye.name.endswith('.cornea'):
            p.inputs['Coat Weight'].default_value=.632 if w==GARDENER else .82
            p.inputs['Coat Roughness'].default_value=.078 if w==GARDENER else .039
            p.inputs['Coat IOR'].default_value=1.468
    return surf,face

# Fine lifted hairs originate at actual strand roots. Only the untied ends
# move independently of the head. The hair Curves of the main mass continue
# to use humankit's surface attachment on the deforming scalp.
TEMPLE_LOCKS=5
TEMPLE_VISIBLE=14
STRAYS=77
KNOT_LOOSE=850
BROW_SEED=1
HAIR_SEED=339
POINTS=13

def knot_coils(arm,w):
    parts=hk.parts(arm)
    cu=parts['hair'].data
    n=len(cu.curves); count=len(cu.points)//n
    if n*count!=len(cu.points):return
    pts=np.empty((n,count,3),np.float32)
    cu.points.foreach_get('position',pts.ravel())
    rng=np.random.default_rng(SEEDS[w]+HAIR_SEED)
    t=np.linspace(0,1,count)[None,:]
    # Mould a twist into the bun instead of imposing a round silhouette.
    if w==GARDENER:
        knot=pts[G.KNOT_STRANDS:]
        mid=np.mean(knot[:,3:],axis=(0,1))
        radial=knot-mid
        ang=np.arctan2(radial[:,:,1],radial[:,:,0])
        strength=.046*np.cos(4*ang+radial[:,:,2]*138)+.115*np.sin(3*ang+radial[:,:,2]*63)
        knot+=fade(0,.13,t)[:,:,None]*(strength[:,:,None]*radial+np.array([-.0054,.002,.004]))
        knot[:,:,2]+=.11*radial[:,:,2]*fade(0,.21,t)
        draw=pts[:G.KNOT_STRANDS]
        origin=np.mean(draw[:,0],axis=0)
        radial=draw-origin
        angle=np.arctan2(radial[:,:,1],radial[:,:,0])
        spread=np.sin(pi*t)**1.3
        lift=(.018+.025*np.sin(angle*18+radial[:,:,2]*9)+.011*np.cos(angle*38+radial[:,:,2]*14))
        draw+=spread[:,:,None]*lift[:,:,None]*radial
        stray=rng.choice(G.KNOT_STRANDS,KNOT_LOOSE,replace=False)
        draw[stray]+=radial[stray]*rng.random((KNOT_LOOSE,1,1))*.18*spread[:,:,None]
        portrait.gather(pts,cu,arm,t,np.random.default_rng(4257))
    else:
        # Compact ringlets gathering into small irregular groups.
        ringlets(pts,t,rng)
    cu.points.foreach_set('position',pts.ravel())
    cu.update_tag()
    if w!=GARDENER:return
    eye=np.array(arm.data.bones['eye.L'].head_local)
    roots=pts[:G.KNOT_STRANDS,0]
    vv=[];ff=[];wind=[]
    def add(path,r,phase):
        path=np.array(path)
        n=len(path)
        for i,p in enumerate(path):
            t=i/(n-1)
            tangent=V(path[min(n-1,i+1)]-path[max(0,i-1)]).normalized()
            perp=tangent.orthogonal().normalized()
            bitan=perp.cross(tangent)
            for k in range(3):
                angle=k*(2*pi/3)
                j=len(vv)
                vv.append(p+r*(1-.86*t*t)*np.array(cos(angle)*perp+sin(angle)*bitan))
                wind.append(t*t*np.array([.0023*phase,-.0045,.0017*phase]))
                if i:
                    l=j+1 if k<2 else j-2
                    ff.append((j-3,l-3,l,j))
    for i in range(TEMPLE_LOCKS):
        side=1 if i in (2,4) else -1
        vert=[.029,.003,.019,.041,.034][i]
        possible=roots[(np.sign(roots[:,0])==side)&(abs(roots[:,2]-eye[2]-vert)<.004)]
        if len(possible)==0:continue
        p=possible[np.argmin(possible[:,1])]
        for j in range(TEMPLE_VISIBLE):
            t=np.linspace(0,1,POINTS)
            uvw=rng.normal(0,.00065,3)
            root=p+uvw
            h=rng.uniform(.018,.032)
            bend=.42 if side>0 else 1.
            f=rng.uniform(.67,1.14)
            path=root+np.stack([side*bend*(.007*np.sin(t*pi*f)+.0046*t+.0031*np.sin(8*t*f)),
                    bend*(-.0061*np.sin(pi*t*f)-.001*t),t*(-h)+.003*sin(f)*np.sin(5*t)],axis=1)
            add(path,rng.uniform(.000081,.000163),rng.uniform(.5,1.35))
    for i in range(STRAYS):
        ix=rng.integers(0,n)
        path=pts[ix].copy()
        lift=rng.uniform(.002,.011)
        t=np.linspace(0,1,len(path))
        d=path-np.array([0.,eye[1]+.071,eye[2]+.024])
        path+=lift*np.sin(t*pi)[:,None]*d/np.maximum(np.linalg.norm(d,axis=1)[:,None],.01)
        add(path,rng.uniform(.000055,.000105),rng.uniform(.24,1.52))
    m=G.material('Fine temple hairs','201616',.36,Sheen_Weight=.28)
    ob=G.mesh('W_YELLOW lifted hairs',vv,ff,m,arm)
    vg=ob.vertex_groups.new(name='head')
    vg.add(list(range(len(vv))),1,'REPLACE')
    md=ob.modifiers.new('Head','ARMATURE')
    md.object=arm
    ob.shape_key_add(name='Still')
    key=ob.shape_key_add(name='Air')
    key.slider_min=-1
    key.data.foreach_set('co',np.ascontiguousarray(np.array(vv)+np.array(wind),dtype='f').ravel())
    for f,g in B.frames():
        gust=B.at([(83,-.5),(100,.15),(106,.74),(111,.98),(116,.25),(120,-.95),(129,.63),
                  (136,-.19),(244,.29),(261,.87),(277,-.44),(420,.35),(464,-.23),(590,.26),(717,-.6)],g)[0]
        key.value=.78*gust+.185*sin(g*.58)
        key.keyframe_insert('value',frame=f)

CURL_GROUPS=356

def ringlets(pts,t,rng):
    """Group short hair around a few hundred loose coils. Vary the pitch and
    direction by lock, then leave a much finer layer of unbound wisps."""
    p=pts[:,0].astype(float)
    n=len(p)
    # Farthest-point sampling follows the asymmetric hairline.
    inds=[int(rng.integers(0,n))]
    sep=np.full(n,1.e3)
    group=np.zeros(n,dtype=int)
    for i in range(CURL_GROUPS):
        v=p-p[inds[-1]]
        dist=np.einsum('ij,ij->i',v,v)
        group[dist<sep]=i
        np.minimum(sep,dist,out=sep)
        if i+1<CURL_GROUPS:inds.append(np.argmax(sep))
    base=p[inds]
    center=p.mean(axis=0)-np.array([0,.014,.040])
    def unit(d):return d/np.maximum(.0001,np.linalg.norm(d,axis=1)[:,None])
    normal=unit(base-center)
    # Keep curls back from the ears and round the temples.
    top=fade(-.04,.068,base[:,2]-center[2])
    fall=unit(np.array([0.,.9,-.3])+normal*.25)
    direction=unit(normal+fall*(.17+.57*top[:,None]))
    T=unit(np.cross(direction,rng.normal(size=base.shape)))
    U=unit(np.cross(direction,T))
    def noise(a,b):
        return rng.uniform(a,b,len(base))
    L=(.020+.015*top)*noise(.75,1.25)
    R=(.0059+.0037*top)*noise(.78,1.12)
    L=L[group,None]*rng.uniform(.89,1.12,(n,1))
    R=R[group,None]*rng.uniform(.83,1.24,(n,1))
    turns=(noise(1.04,1.69)*rng.choice([1.,-1.],len(base)))[group,None]
    phase=noise(0.,2*pi)[group,None]+rng.normal(0,.17,(n,1))
    phase=phase+2*pi*turns*t
    amp=R*fade(0,.21,t)
    coil=(amp*np.cos(phase))[:,:,None]*T[group,None,:]+(amp*np.sin(phase))[:,:,None]*U[group,None,:]
    mass=p[:,None,:]+direction[group,None,:]*(t*L)[:,:,None]+coil
    mass+=(base[group]-p)[:,None,:]*(.61*fade(0,.41,t))[:,:,None]
    # Retain the wisps of the kit's surface-fitted hair along the cut edges.
    strength=rng.uniform(.73,.98,(n,1,1))
    strength[rng.random(n)<.137]*=.245
    # Scattered fine curls close to the forehead interrupt the edge.
    face=fade(center[1]-.039,center[1]-.081,p[:,1])*fade(.09,.017,p[:,2]-center[2])
    strength*=1-.52*face[:,None,None]
    mass+=rng.normal(0,.00048,pts.shape)*t[:,:,None]
    pts+=(mass-pts)*strength
