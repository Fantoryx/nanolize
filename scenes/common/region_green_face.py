"""Livia. Brow groom, weathering, movements of lip and jaw, sun spots."""
import math
import numpy as np
from math import cos,sin,pi
from mathutils import Vector as V, Matrix
import bpy
import base as B
from region_green_person import NAME, SEED, hk, rgb

BROW_HAIRS=799
FRECKLES=62
ARM_FRECKLES=42
BROW_SEED=520
MARKS_SEED=2198
N_SPOTS=768

def brows(arm,parts):
    # A softer, broken arch with sparse red tails. Project into the rig's non-overlapping skin UVs.
    rng=np.random.default_rng(BROW_SEED)
    base=parts['body']
    surf=hk._Surface(base)
    bvh=surf.bvh()
    coords=[];uvs=[];sc=[]
    def norm(x):return x/max(1e-12,np.linalg.norm(x))
    for sign in (-1,1):
        for i in range(BROW_HAIRS):
            t=rng.uniform(.0,1)**1.26
            x=sign*(.0123+t*.0416)
            z=1.5728+.0046*sin(pi*(t-.14))-.0062*t**4+.00038*sign
            z+=np.clip(rng.normal(),-2.15,2.15)*(.00193-.0014*t**2)
            root,_,j,_=bvh.ray_cast(V((x,-.294,z)),V((0,1,0)))
            if root is None:continue
            tri=surf._bvh_tris[j]; vi=surf.tv[tri]
            a,b,c=surf.co[vi]
            r=np.asarray(root)
            area=np.linalg.norm(np.cross(b-a,c-a))
            w1=np.linalg.norm(np.cross(a-r,c-r))/area
            w2=np.linalg.norm(np.cross(a-r,b-r))/area
            bc=np.array([1-w1-w2,w1,w2])
            uv=bc@surf.uv[surf.tl[tri]]
            normal=norm(bc@surf.nrm[vi])
            v=np.array([sign,.0,.21+.84*max(0,1-6*t)-.59*t**3+rng.normal(0,.23)])
            v=norm(v-normal*v.dot(normal))
            q=np.linspace(0,1,5)[:,None]
            length=rng.uniform(.0035,.007)
            points=r+length*(v*q+normal*(.27*q-.17*q*q))
            points[:,2]-=.00125*q[:,0]**2
            coords.append(points+rng.normal(0,.00005,points.shape)*q)
            uvs.append(uv);sc.append(rng.uniform(.72,1.22))
    mat=hk._hair_material('GREEN_ochre_brows','auburn',.022,.49)
    hair=hk._curves_object(NAME+'.brows',base,np.asarray(coords),np.asarray(uvs),
                            .000040,.000010,mat,np.asarray(sc))
    for coll in list(hair.users_collection):coll.objects.unlink(hair)
    base.users_collection[0].objects.link(hair)
    parts['brows']=hair
    import json
    arm['hk_parts']=json.dumps(dict(json.loads(arm['hk_parts']),brows=hair.name))

def makeup(arm,parts):
    # Support real facial motion with a separate lip curl during the gasp.
    o=parts['body']
    p=hk._np_co(o.data)
    x,y,z=p.T
    sk=o.data.shape_keys.key_blocks
    for nm,scale in [('browInnerUp',1.42),('browOuterUpLeft',1.13),('browOuterUpRight',1.13)]:
        k=sk[nm]
        co=np.empty_like(p,dtype=np.float32)
        k.data.foreach_get('co',co.ravel())
        d=(co-p)*scale
        if nm=='browInnerUp':
            pulse=np.exp(-((z-1.575)/.011)**2-((abs(x)-.021)/.019)**2)*hk._smooth(-.094,-.134,y)
            d[:,2]+=.0021*pulse*hk._smooth(-.078,.041,x)+.0011*pulse
            d[:,1]-=.00088*pulse
        k.data.foreach_set('co',(p+d).astype(np.float32).ravel())
    def bell(v,mu,tau):return np.exp(-((v-mu)/tau)**2)
    # The upper lip draws down over the front teeth. Corners gather in slightly.
    top=bell(z,1.500,.008)*bell(x,0,.023)*hk._smooth(-.122,-.151,y)
    corner=bell(z,1.492,.013)*bell(np.abs(x),.023,.011)*hk._smooth(-.117,-.151,y)
    k=sk['mouthFunnel']
    co=np.empty_like(p,dtype=np.float32)
    k.data.foreach_get('co',co.ravel())
    co[:,2]-=.0032*top
    co[:,2]-=.0043*corner
    co[:,0]-=.0048*np.sign(x)*corner
    co[:,1]-=.002*corner
    k.data.foreach_set('co',co.ravel())
    # Tooth wear differs from incisor to incisor. Move incisors a hair back in their arch.
    teeth=parts['teeth'];p=hk._np_co(teeth.data);delta=np.zeros_like(p)
    x,y,z=p.T
    delta[:,1]=-.0009*hk._smooth(-.112,-.137,y)
    for comp in hk._components(teeth.data):
        a=p[comp]; center=a.mean(0)
        if len(a)>125 or center[1]>-.115:continue
        upper=center[2]>1.4958
        off=(.00027*sin(983*center[0]))
        if upper:
            # Flatten incisal surfaces. Blend the roll into the side teeth.
            reach=hk._smooth(.022,.011,abs(center[0]))
            wear=(z[comp]-z[comp].min())
            delta[comp,2]+=off+.00178*hk._smooth(1.505,1.495,z[comp])
            delta[comp,2]-=reach*.89*np.minimum(wear,.00144)*hk._smooth(.004,.001,wear)
            delta[comp,0]+=reach*.112*(x[comp]-center[0])
            delta[comp,1]+=.00054*reach
        else:delta[comp,2]+=off-.00065*hk._smooth(1.488,1.496,z[comp])
        delta[comp,0]+=.00013*sin(515*center[0])+(x[comp]-center[0])*.033
        if not upper:delta[comp,1]+=.0011
    nt=teeth.data.materials[0].node_tree
    if nt.nodes.get("hk_white"):
        nt.nodes["hk_white"].inputs['Value'].default_value=1.23
    for k in teeth.data.shape_keys.key_blocks:
        co=np.empty_like(p,dtype=np.float32)
        k.data.foreach_get('co',co.ravel())
        k.data.foreach_set('co',(co+delta).astype(np.float32).ravel())
    teeth.data.vertices.foreach_set('co',(p+delta).astype(np.float32).ravel())

def ink():
    # Parametric pigment layers on a 184mm square in the face rest frame.
    n=N_SPOTS
    rng=np.random.default_rng(MARKS_SEED)
    j=(np.arange(n)+.5)*184/n
    x=j[None,:]-92
    z=j[:,None]-110
    pigment=np.zeros((n,n))
    relief=np.zeros_like(pigment)
    flush=np.zeros_like(pigment)
    def gaussian(cx,cz,w,h):
        return np.exp(-((x-cx)/w)**2-((z-cz)/h)**2)
    def freckle(cx,cz,r,v):
        dx,dy=x-cx,z-cz
        i=np.where(abs(dy[:,0])<3*r)[0]
        k=np.where(abs(dx[0])<3*r)[0]
        if not (len(i) and len(k)):return
        sl=np.s_[i[0]:i[-1]+1,k[0]:k[-1]+1]
        a=dx[:,k]/r;b=dy[i]/(r*rng.uniform(.73,1.41))
        dist=(a+.11*np.sin(b*3))**2+(b+.12*np.sin(a*4))**2
        pigment[sl]+=v*(np.exp(-dist**1.5)*.6+np.exp(-dist*.68)*.4)
    for side in (-1,1):
        # Sun on the tops of the cheeks, desaturated at the beard line.
        flush+=gaussian(42*side,-23+side*1.35,22,18)*(.78 if side<0 else .66)
        flush+=gaussian(14*side,-14,26,8)*.27
        flush+=gaussian(31*side,-9,19,6)*.22
        pigment+=gaussian(34*side,-6,13,6)*.116
        pigment+=gaussian(32*side,9,16,5)*.112
        # Nasal fold, lower lids, two small fans of creases. Units are millimetres.
        for v in range(3):
            q=side*x
            curve=-8.2+v*2.45+(q-31)**2*.011
            line=np.exp(-((z-curve)/.49)**2-((q-34)/(12-v*2))**2)
            relief+=line*.61; pigment+=line*.201
            a=(.22-v*.34)*(q-45)-1+v*.29
            line=np.exp(-((z-a)/.32)**2-((q-49-v*1.9)/5.5)**2)
            relief+=line*.78; pigment+=line*.367
        u=side*x
        line=np.exp(-((u-18+(z+31)*.39+.0047*(z+31)**2)/1.36)**2-((z+47)/15)**2)
        relief+=.64*line; pigment+=.136*line
        # Warm folds at nose, lower lip, outer eye and the inner sockets.
        pigment+=gaussian(side*10.38,-34.52,4.12,1.8)*.66
        # The dark fold around the outside of the nostril hooks inward
        # as it runs up the wing.
        alar=gaussian((18.46-.133*(z+32)**2)*side,-31.12,1.26,4.41)
        pigment+=alar*.392
        relief+=alar*.61
        pigment+=gaussian(side*12.07,-27.17,3.9,1.38)*.23
        pigment+=gaussian(side*28.5,-62.55,2.46,6.16)*.21
        pigment+=gaussian(side*8.06,-74.97,9.4,2.48)*.23
        pigment+=gaussian(side*17,3.9,5.8,7.2)*.16
        fold=18.4-.37*(z+37)-.0023*(z+37)**2
        d=np.exp(-((q-fold)/1.74)**2-((z+48)/14.5)**2)
        pigment+=.226*d
        lid=6.4-.0173*(q-30)**2
        line=np.exp(-((z-lid)/.83)**2-((q-32)/13.9)**2)
        relief+=line*.67; pigment+=line*.26
        line=np.exp(-((z-lid+2.82)/.81)**2-((q-32)/11.9)**2)
        pigment+=line*.49
        # Soft, uneven shadow under the bag, deepest towards the inside.
        lower=np.exp(-((z+10.3-.013*(q-29)**2)/1.47)**2-((q-29)/10.75)**2)
        pigment+=.246*lower
        # Small uneven fans at the outer corners and a line running down
        # from one corner of the mouth, softened by the overlying cheek.
        for i in range(2):
            edge=-6.3-(q-47)*(.33+i*.18)+1.12*np.sin(.28*q+i)
            line=np.exp(-((z-edge)/(.43+i*.17))**2-((q-50.3)/7.7)**2)
            pigment+=line*.214;relief+=line*.54
        line=np.exp(-((q-28-.11*(z+62))/.62)**2-((z+67)/5.9)**2)
        relief+=line*.43; pigment+=line*.114
        # Uneven opening of the little folds above the cheek pad.
        fold=1.5*np.sin(.17*q+.33*side)-.46*(q-44)
        for j in range(3):
            band=fold-9.3-2.53*j
            ridge=np.exp(-((z-band)/(.51+.077*j))**2-((q-48.5-2*j)/(10.1-.61*j))**2)
            relief+=.62*ridge; pigment+=.145*ridge
        pigment+=.1*gaussian(45*side,-10,16,6)
        pigment+=.085*gaussian(24*side,-11,8,4)
        pigment+=.126*gaussian(28*side,-52,3.4,13)
        # Fleeting folds in the soft tissue under the eye and the little
        # wrinkle between the raised brows. End short of the lash roots.
        g=gaussian(21.3*side,-14.43-.57*(q-21.3),8.46,1.39)
        relief+=.66*g; pigment+=.19*g
        shade=gaussian(46*side,-15,15,11)
        pigment+=shade*.05
        furrow=gaussian((11.3-.08*(z-20)+.52*np.sin(.49*z))*side,23.5,1.33,6.34)
        pigment+=.27*furrow; relief+=.56*furrow
        pigment+=gaussian(25*side,-67,4.84,10)*.14
        relief+=.31*gaussian((23.1-.13*(z+70))*side,-69.2,1.2,6.9)
    for i in range(FRECKLES):
        cx=rng.uniform(-52,57)
        cz=rng.normal(-15-abs(cx)*.055,5.8)
        freckle(cx,cz,rng.uniform(.38,1.39),rng.uniform(.21,.46))
    for i in range(105):
        freckle(rng.uniform(-56,55),rng.uniform(-47,33),rng.uniform(.24,.72),rng.uniform(.09,.36))
    flush+=gaussian(-.5,-27,15,12)*.51+gaussian(-.5,-80,21,12)*.31
    for i in range(3):
        line=np.exp(-((z-26.6-i*4.24-.9*np.sin(.13*x+.4*i)-.003*x*x)/.41)**2-(x/(25+i*3))**2)
        relief+=line*.74
        pigment+=line*.301
    # A handful of paler sun spots around the temples and weathered skin
    # low on the cheek. Break the continuous edge of the flushed patch.
    for i in range(73):
        side=1 if i%2 else -1
        freckle(side*rng.uniform(14,62),rng.uniform(-61,11),rng.uniform(.36,1.54),rng.uniform(.09,.24))
    relief*=np.clip(rng.normal(.97,.23,pigment.shape),.11,1.36)
    pigment*=np.clip(.94+.12*np.sin(.84*x+np.cos(.53*z))+.08*np.sin(.52*z-.15*x),.63,1.24)
    rgba=np.ones((n,n,4),np.float32)
    rgba[:,:,0]=np.clip(pigment,0,.97)
    rgba[:,:,1]=np.clip(flush*(1+rng.normal(0,.07,pigment.shape)),0,1)
    rgba[:,:,2]=np.clip(relief,0,1)
    im=bpy.data.images.new('GREEN_terra_rossa',width=n,height=n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel());im.update();im.pack()
    return im

def complexion(parts):
    o=parts['body']
    # Skin above the lashes is dry. Keep a narrow tear line along the
    # lid margin instead of a second corneal reflection over the eye.
    mask=o.data.color_attributes["hk_mask1"]
    buf=np.empty((len(mask.data),4),np.float32)
    mask.data.foreach_get("color",buf.ravel())
    buf[:,2]*=.23
    mask.data.foreach_set("color",buf.ravel())
    m=o.data.materials[0]
    p=hk._principled(m)
    nt=m.node_tree;new=nt.nodes.new;link=nt.links.new
    def mix(a,b,f,op='MULTIPLY'):
        c=new('ShaderNodeMixRGB');c.blend_type=op
        link(a,c.inputs[1]);c.inputs[2].default_value=b
        link(f,c.inputs[0])
        return c.outputs[0]
    def mul(a,b):
        s=new('ShaderNodeMath');s.operation='MULTIPLY'
        link(a,s.inputs[0]);link(b,s.inputs[1])
        return s.outputs[0]
    # Pin the pigment and relief to skin before expression shape keys.
    a=o.data.attributes.new('GREEN_skin_space','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',hk._np_co(o.data).astype(np.float32).ravel())
    ra=new('ShaderNodeAttribute');ra.attribute_name=a.name
    xyz=new('ShaderNodeSeparateXYZ');link(ra.outputs['Vector'],xyz.inputs[0])
    src=new('ShaderNodeCombineXYZ')
    for i,j,start in [(0,0,-.092),(1,2,1.444)]:
        mp=new('ShaderNodeMapRange')
        mp.clamp=False
        mp.inputs['From Min'].default_value=start
        mp.inputs['From Max'].default_value=start+.184
        link(xyz.outputs[j],mp.inputs[0]);link(mp.outputs[0],src.inputs[i])
    mp=new('ShaderNodeMapRange')
    mp.inputs['From Min'].default_value=-.079;mp.inputs['From Max'].default_value=-.119
    link(xyz.outputs['Y'],mp.inputs[0])
    im=new('ShaderNodeTexImage');im.image=ink();im.extension='CLIP'
    link(src.outputs[0],im.inputs[0])
    c=new('ShaderNodeSeparateColor');link(im.outputs[0],c.inputs[0])
    pigment,flush,wrinkle=[mul(c.outputs[i],mp.outputs[0]) for i in range(3)]
    raw=p.inputs['Base Color'].links[0].from_socket
    warm=mix(raw,(1.03,.662,.719,1),flush)
    brown=mix(warm,(.233,.123,.104,1),pigment)
    link(brown,p.inputs['Base Color'])
    orig=p.inputs['Normal'].links[0].from_socket
    b=new('ShaderNodeBump');b.invert=True
    b.inputs['Strength'].default_value=.46;b.inputs['Distance'].default_value=.00051
    link(wrinkle,b.inputs['Height']);link(orig,b.inputs['Normal'])
    link(b.outputs[0],p.inputs['Normal'])
    p.inputs['Subsurface Weight'].default_value=.61

def refine(arm,parts):
    from region_green_skin import sculpt,vellus,matte_lips
    sculpt(parts["body"])
    brows(arm,parts)
    vellus(parts["body"])
    matte_lips(parts)
    makeup(arm,parts)
    complexion(parts)
