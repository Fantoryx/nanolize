"""Small marks that follow the skin, from projecting the forearms and hands in the rest pose."""
import numpy as np
from mathutils import Vector as V
import bpy
import base as B
from region_green_person import hk, rgb
from region_green_face import ARM_FRECKLES

ARM_SEED=135
WEAR_RES=1536
WEAR_WIDTH_MM=700
DIRTY_NAILS={'R':('thumb','index'),'L':('index','middle')}
SOIL_FLECKS={'R':('index','middle','pinky'),'L':('thumb','middle','ring')}

def contour(body,r):
    """Move the dorsal skin in the local frame of each metacarpal. The
    palmar pads of the terminal phalanges keep their grip coordinates."""
    co=hk._np_co(body.data)
    normal=np.zeros_like(co,dtype=np.float32)
    body.data.vertices.foreach_get('normal',normal.ravel())
    def gauss(v,c,w):return np.exp(-((v-c)/w)**2)
    d=np.zeros(len(co),np.float64)
    heat=np.zeros_like(d)
    stained=np.zeros_like(d)
    for S in ('R','L'):
        h=r.hand[S]
        w=h['W0']
        rel=(co-np.array(w))*1000
        u,v,t=rel@h['a0'],rel@h['f0'],rel@h['pn0']
        volar=hk._smooth(-.25,.54,normal@h['pn0'])
        gate=hk._smooth(82,59,abs(u))*hk._smooth(61,34,abs(t))*hk._smooth(-36,3,v)
        # Thenar eminence and fold where it meets the hollow of the palm.
        d+=gate*volar*(1.58*gauss(u,18,14)*gauss(v,36,24)
            -1.16*gauss(u,1,13)*gauss(v,49,24)+.85*gauss(u,-26,16)*gauss(v,33,25)
            -.51*gauss(v,.0027*u*u+11,2.24)*gauss(u,2,21))
        heat+=gate*volar*gauss(u,-23,21)*gauss(v,39,33)*.53
        for i,nm in enumerate(hk._FINGERS):
            bones=r.fingers[S][nm]
            fac=hk._vgroups(body,bones)
            member=sum(fac.values())
            q,p,a=[r.head[n] for n in bones]
            axis=np.array((a-q).normalized())
            n0=np.array(h['dorsal'][nm])
            k=1000*np.array(q-w)
            knuck=rel-k
            along=knuck@axis
            across=knuck@np.cross(axis,n0)
            dorsal=hk._smooth(-.23,.45,normal@n0)
            if i!=0:
                pos=np.asarray(k)@h['a0']
                length=np.asarray(k)@h['f0']
                line=pos*(.52+.48*v/length)
                gate2=gate*(1-volar)*gauss(v,length-30,37)
                d+=gate2*(1.01*gauss(u,line,4.14)-.32*gauss(u,line-7.41,3.35))
                joint=gauss(v,length-4,8.04)*gauss(u,pos,7.1)*gate*dorsal
                d+=joint*2.15
                heat+=joint*.94
                d+=volar*gate*gauss(v,length-11,9)*(.63*gauss(u,pos,7)-.53*gauss(u,pos-10,3.1))
            l1=1000*(p-q).length;l2=1000*(a-p).length
            # Damp potting soil from the plug rubs off most on the sides
            # and undersides of the working fingertips.
            if B.STATE=='B':
                tip=np.array(r.tail[bones[-1]])
                under=hk._smooth(.72,-.52,normal@n0)
                reach=(co-tip)@axis*1000
                smear=hk._smooth(-22,-2,reach+.34*across)
                stained+=member*smear*(.48+.56*under)*(.72,.96,.86,.65,.57)[i]
            mid=gauss(along,l1,4.6)
            upper=gauss(along,l1+l2,3.33)
            # Full joint heads taper into the narrower shaft. Leave a
            # softer plane above and below each flexion crease.
            shelf=.19+.81*hk._smooth(-.62,.24,normal@n0)
            shape=1.04*mid+.73*upper-.47*gauss(along,l1*.61,6.3)-.56*gauss(along,l1+l2*.58,5.77)
            d+=shape*shelf*member
            heat+=member*(.90*mid+.68*upper+.31*gauss(along,l1+l2+9,5))
    shift=.001*d[:,None]*normal
    for k in body.data.shape_keys.key_blocks:
        p=np.empty_like(co,dtype=np.float32)
        k.data.foreach_get('co',p.ravel())
        k.data.foreach_set('co',(p+shift).astype(np.float32).ravel())
    body.data.vertices.foreach_set('co',(co+shift).astype(np.float32).ravel())
    body.data.attributes.new('GREEN_joint','FLOAT','POINT').data.foreach_set('value',np.clip(heat,0,1).astype(np.float32))
    if B.STATE=='B':
        body.data.attributes.new('GREEN_stain','FLOAT','POINT').data.foreach_set('value',np.clip(stained,0,1).astype(np.float32))
    body.data.update()

def wear(body,r):
    """A packed UV sheet in millimetres with one channel each for pigment, earth and creases."""
    rng=np.random.default_rng(ARM_SEED)
    n=WEAR_RES;s=n/WEAR_WIDTH_MM
    sheet=np.zeros((n,n,4),np.float32)
    sheet[:,:,3]=1.
    def spot(x,y,radius,tone,k=0,aspect=1.,tilt=0.):
        d=radius*max(1,aspect)*s*2.44
        l,b=max(0,int(x*s-d)),max(0,int(y*s-d))
        h,t=min(n,int(x*s+d+1)),min(n,int(y*s+d+1))
        if h<=l or t<=b:return
        yy,xx=np.mgrid[b:t,l:h]
        x0=((xx+.5)/s-x)/radius
        y0=((yy+.5)/s-y)/radius
        dx=x0*np.cos(tilt)+y0*np.sin(tilt)
        dy=(-x0*np.sin(tilt)+y0*np.cos(tilt))/aspect
        rr=(dx+.093*np.sin(dy*4))**2+(dy+.075*np.sin(dx*6))**2
        irr=rng.normal(1,.08 if not k else .31,rr.shape)
        v=tone*np.exp(-np.maximum(rr*irr,0)**1.18)
        sheet[b:t,l:h,k]+=v
    me=body.data
    co=hk._np_co(me)
    idx=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',idx)
    p=co[idx]
    normals=np.empty_like(co,dtype=np.float32)
    me.vertices.foreach_get('normal',normals.ravel())
    uvs=np.zeros((len(idx),2),np.float32)
    x,y,z=p.T
    # The chest directly above the collar line.
    m=(abs(x)<.18)&(z>1.25)&(z<1.438)&(y<-.04)
    uvs[m]=np.column_stack([350+1000*x[m],110+1000*(z[m]-1.345)])
    for i in range(10):
        spot(350+rng.uniform(-49,45),rng.uniform(50,143),rng.uniform(.6,1.9),rng.uniform(.23,.49),0,rng.uniform(.65,1.55))
    nail=hk._vgroups(body,['fingernails'])['fingernails']>.4
    colour=np.zeros(len(co),np.float32)
    edge=np.zeros_like(colour)
    for j,S in enumerate('RL'):
        fg=r.fingers[S];H=r.hand[S]
        arm=r.arms[S]
        sign=-1 if S=='R' else 1
        u=175+j*350
        w=r.head[arm['hand']]
        elbow=r.head[arm['lower']]
        axis=(w-elbow).normalized()
        N=V((0,-1,0));T=N.cross(axis).normalized()
        N=axis.cross(T)
        rel=(p-np.asarray(elbow))*1000
        lateral=rel@T
        ang=np.arctan2(lateral,rel@N)
        h=rel@axis
        use=(x*sign>.265)&(h>-24)&(h<218)
        uvs[use]=np.column_stack([u+46*ang[use],263+h[use]])
        # Sixteen distinct moles and sun spots, plus scattered faint pinpoints.
        for i in range((ARM_FRECKLES-10)//2):
            spot(u+rng.uniform(-90,94),rng.uniform(278,454),rng.uniform(.65,1.68),
                 rng.uniform(.19,.53),0,rng.uniform(.77,1.62),rng.uniform(-2,2))
        for i in range(122):
            spot(u+rng.uniform(-132,130),rng.uniform(254,440),rng.uniform(.3,.68),rng.uniform(.13,.35))
        # Use only dorsal skin for the high contrast deposits.
        f=H['f0'];a=H['a0'];pn=H['pn0']
        proj=(p-np.asarray(w))*1000
        h=proj@f
        hand=(x*sign>.35)&(h>-.9)&(normals[idx]@pn<.36)
        def mapping(pts):
            return np.column_stack([u+pts@a,514+pts@f])
        uvs[hand]=mapping(proj[hand])
        ids=np.where(nail&(co[:,0]*sign>0))[0]
        tip=np.stack([r.tail[fg[nm][2]] for nm in hk._FINGERS])
        digit=np.argmin(((co[ids,None,:]-tip)**2).sum(2),1)
        for i,nm in enumerate(hk._FINGERS):
            q=r.head[fg[nm][0]]
            ses=ids[digit==i]
            # A short, uneven free edge. Soil lodges under four of the nails.
            if len(ses):
                vec=V(tip[i])-r.head[fg[nm][-1]]
                vec.normalize()
                t=co[ses]@vec
                across=co[ses]@vec.cross(H['dorsal'][nm])
                t+=.00066*np.sin(across*494+3.1*j)+.00043*np.sin(1431*across)
                edge[ses]=np.clip((t-t.min())/max(1e-5,t.max()-t.min()),0,1)
                if nm in DIRTY_NAILS[S]:
                    colour[ses]=edge[ses]
            if nm in SOIL_FLECKS[S]:
                joint=r.head[fg[nm][1 if i%2==0 else 0]]
                point=mapping(np.asarray((joint-w)*1000)[None,:])[0]
                cx,cy=point+rng.normal(0,1.35,2)
                spot(cx,cy,1.34,.72,1,.76,rng.uniform(-1,1))
                for k in range(7):
                    spot(cx+rng.normal(0,1.82),cy+rng.normal(0,1.47),rng.uniform(.24,.96),rng.uniform(.24,1.02),1)
                spot(cx,cy,4.6,.29,1)
            # Twin transverse creases at each finger joint.
            for idx2,bn in enumerate(fg[nm]):
                pt=mapping(np.asarray((r.head[bn]-w)*1000)[None,:])[0]
                for k in range(2):
                    spot(pt[0]+rng.normal(),pt[1]+k*1.2,4-.56*idx2,.53,2,.14,.08*np.sin(i+3*idx2)+.12*k)
                spot(*pt,5,.145,0,.92)
    # Prevent UVs crossing the boundaries between projections.
    start=np.empty(len(me.polygons),np.int32)
    me.polygons.foreach_get('loop_start',start)
    uvz=np.maximum.reduceat(uvs[:,1],start)-np.minimum.reduceat(uvs[:,1],start)
    uvs[np.repeat(uvz>67,np.diff(np.r_[start,len(idx)]))]=0
    uv=me.uv_layers.new(name='GREEN_care',do_init=False)
    uv.data.foreach_set('uv',(uvs/WEAR_WIDTH_MM).ravel())
    me.uv_layers.active_index=0
    me.attributes.new('GREEN_under_nail','FLOAT','POINT').data.foreach_set('value',colour)
    me.attributes.new('GREEN_keratin','FLOAT','POINT').data.foreach_set('value',edge)
    plate=bpy.data.images.new('GREEN_soil',width=n,height=n,alpha=False)
    plate.colorspace_settings.name='Non-Color'
    plate.pixels.foreach_set(np.clip(sheet,0,1).ravel());plate.update();plate.pack()
    return plate


PALM_RES=794
def palm_lines(body,r):
    """Fold lines on the volar side, where sun spots and soil thin away.
    Projection in the local wrist frame. Each line is drawn once in mm."""
    me=body.data
    points=hk._np_co(me)
    normal=np.empty(points.shape,dtype=np.float32)
    me.vertices.foreach_get('normal',normal.ravel())
    uv=np.zeros((len(points),2))
    light=np.zeros(len(points))
    n=PALM_RES
    axis=(np.arange(n)+.5)*(192/n)
    x=axis[None,:]-96
    y=axis[:,None]-10
    data=np.zeros((n,n,4),np.float32)
    data[:,:,3]=1.
    def line(a,b,c,d,width=.49,ink=.8):
        a,b,c,d=map(np.asarray,(a,b,c,d))
        path=lambda t:a*(1-t)**3+b*(3*t*(1-t)**2)+c*(3*t*t*(1-t))+d*t**3
        t=np.linspace(0,1,max(15,int(np.linalg.norm(d-a)*2)))[:,None]
        for (q,r),power in zip(path(t),ink*(np.sin(t[:,0]*np.pi)**.54)):
            sl=np.s_[max(0,int((r+10-3*width)*n/192)):int((r+10+3*width)*n/192),
                     max(0,int((q+96-3*width)*n/192)):int((q+96+3*width)*n/192)]
            q+=.132*np.sin(r*1.75)+.06*np.cos(r*.79+q*.381)
            r+=.123*np.sin(q*1.17)+.045*np.cos(q*1.2+r*.9)
            z=data[sl[0],sl[1],0]
            kernel=((y[sl[0]]-r)**2+(x[:,sl[1]]-q)**2)/(width**2)
            np.maximum(z,power*np.exp(-kernel),out=z)
    line((-44,68),(-19,65),(5,71),(18,80),.60)
    line((-38,65),(-23,65),(-5,65),(13,77),.33,.39)
    line((-26,47),(-2,48),(9,59),(32,67),.68)
    line((-19,44),(-14,49),(5,54),(14,60),.38,.48)
    line((33,66),(8,63),(-3,41),(-9,8),.74)
    line((14,54),(3,46),(.1,27),(-3,19),.41,.47)
    line((-13,16),(-6,51),(-3,53),(3,89),.34,.29)
    line((-21,8),(-4,12),(11,8),(33,10),.54,.52)
    line((-17,4),(-6,7),(11,4),(20,5),.36,.42)
    # Tiny crease forks and pads at the finger joints.
    for u,h,theta in ((26,91,-.05),(1,90,.065),(-20,85,.21),(-38,76,.34),
               (27,122,-.08),(-4,128,.04),(-27,118,.27),(-45,101,.4),
               (30,141,-.08),(-6,152,.09),(-32,139,.19),(-50,113,.41),
               (44,46,-.84),(61,70,-.50)):
        for j in range(2):
            def q(t,k):
                return (u+t,h+theta*t+.7*k+1.8*j)
            w=9 if h<95 else 7
            line(q(-w,0),q(-.35*w,-1),q(.24*w,-1),q(w,0),.59-.17*j,.73-.27*j)
    for u,h,w,t in ((23,38,20,23),(-27,33,15,23),(-29,76,13,14),
                 (-9,84,13,9),(17,85,12,8),(-54,124,7,7),(31,158,8,8),
                 (-8,169,9,8),(-37,156,8,9),(67,88,7,7)):
        data[:,:,1]+=np.exp(-((x-u)/w)**2-((y-h)/t)**2)*.31
    # Break the ridge up into little interrupted catches of skin.
    rng=np.random.default_rng(ARM_SEED+72)
    for i in range(37):
        q=rng.uniform(-35,30);h=rng.uniform(17,84)
        l=rng.uniform(5,15);d=rng.uniform(-9,9)
        line((q,h),(q+.36*l,h+d*.15),(q+.65*l,h+d*.7),(q+l,h+d),.33,.144)
    data[:,:,0]*=np.clip(rng.normal(.304,.13,(n,n)),.12,.69)
    for S in 'RL':
        h=r.hand[S]
        f,a,pn=h['f0'],h['a0'],h['pn0']
        local=(points-np.asarray(h['W0']))*1000
        X,Y,D=local@a,local@f,local@pn
        # Blend only on the exposed palm. Nails share the topology.
        wt=hk._smooth(-.46,.75,normal@pn)*hk._smooth(-9,19,Y)
        inside=(np.abs(D)<85)&(np.abs(X)<95)&(Y>=-10)&(Y<182)
        light[inside]=wt[inside]
        uv[inside]=np.column_stack([X[inside]+96,Y[inside]+10])/192
    vi=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',vi)
    me.attributes.new('GREEN_palm','FLOAT','POINT').data.foreach_set('value',light.astype(np.float32))
    layer=me.uv_layers.new(name='GREEN_crease',do_init=False)
    layer.data.foreach_set('uv',uv[vi].astype(np.float32).ravel())
    me.uv_layers.active_index=0
    im=bpy.data.images.new('GREEN_palmar',width=n,height=n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel());im.update();im.pack()
    return im

def patina(r,parts):
    body=parts['body']
    contour(body,r)
    im=wear(body,r)
    lines=palm_lines(body,r)
    for i in (0,2):
        m=body.data.materials[i]
        nt=m.node_tree;new=nt.nodes.new;link=nt.links.new
        bsdf=hk._principled(m)
        raw=bsdf.inputs['Base Color'].links[0].from_socket
        def paint(col,fac,hex,op='MIX'):
            mix=new('ShaderNodeMixRGB')
            mix.blend_type=op
            link(fac,mix.inputs[0]);link(col,mix.inputs[1]);mix.inputs[2].default_value=(*rgb(hex),1)
            return mix.outputs[0]
        if i:
            # The thin, translucent plate should still show the colour of its
            # bed in cool skylight. Keep the soft nail fold distinct from soil.
            bsdf.inputs['Subsurface Weight'].default_value=.48
            depth=bsdf.inputs['Subsurface Scale']
            for connection in list(depth.links):nt.links.remove(connection)
            depth.default_value=.00089
            # Worn nail plates have a broad, subdued sky reflection.
            lustre=bsdf.inputs['Coat Weight']
            for edge_link in list(lustre.links):nt.links.remove(edge_link)
            lustre.default_value=.173
            bsdf.inputs['Specular IOR Level'].default_value=.327
            bsdf.inputs['Coat Roughness'].default_value=.405
            nail_rough=new('ShaderNodeMath');nail_rough.operation='ADD'
            link(bsdf.inputs['Roughness'].links[0].from_socket,nail_rough.inputs[0])
            nail_rough.inputs[1].default_value=.131
            link(nail_rough.outputs[0],bsdf.inputs['Roughness'])
            pink=new('ShaderNodeValue');pink.outputs[0].default_value=.348
            raw=paint(raw,pink.outputs[0],'D4947F')
            free=new('ShaderNodeAttribute');free.attribute_name='GREEN_keratin'
            margin=new('ShaderNodeMapRange')
            link(free.outputs['Fac'],margin.inputs['Value'])
            margin.inputs['From Min'].default_value=.737
            margin.inputs['From Max'].default_value=.881
            margin.inputs['To Max'].default_value=.486
            raw=paint(raw,margin.outputs[0],'E5CAAB')
            attr=new('ShaderNodeAttribute');attr.attribute_name='GREEN_under_nail'
            ramp=new('ShaderNodeMapRange')
            link(attr.outputs['Fac'],ramp.inputs['Value'])
            ramp.inputs['From Min'].default_value=.773
            ramp.inputs['From Max'].default_value=.92
            ramp.inputs['To Max'].default_value=.55
            earth=ramp.outputs[0]
        else:
            tex=new('ShaderNodeTexImage');tex.image=im;tex.extension='CLIP'
            a=new('ShaderNodeUVMap');a.uv_map='GREEN_care'
            link(a.outputs['UV'],tex.inputs[0])
            c=new('ShaderNodeSeparateColor');link(tex.outputs['Color'],c.inputs[0])
            raw=paint(raw,c.outputs[0],'7A4335','MULTIPLY')
            raw=paint(raw,c.outputs[2],'9F6440','MULTIPLY')
            earth=c.outputs[1]
            volar=new('ShaderNodeAttribute');volar.attribute_name='GREEN_palm'
            mapping=new('ShaderNodeUVMap');mapping.uv_map='GREEN_crease'
            vein=new('ShaderNodeTexImage');vein.image=lines;vein.extension='CLIP'
            link(mapping.outputs['UV'],vein.inputs[0])
            values=new('ShaderNodeSeparateColor');link(vein.outputs['Color'],values.inputs[0])
            def palm(v):
                mul=new('ShaderNodeMath');mul.operation='MULTIPLY'
                link(volar.outputs['Fac'],mul.inputs[0])
                if isinstance(v,float):mul.inputs[1].default_value=v
                else:link(v,mul.inputs[1])
                return mul.outputs[0]
            crease=palm(values.outputs[0])
            raw=paint(raw,palm(.418),'F1AB94')
            raw=paint(raw,palm(values.outputs[1]),'B96354')
            joint=new('ShaderNodeAttribute');joint.attribute_name='GREEN_joint'
            raw=paint(raw,joint.outputs['Fac'],'F6C5AC','MULTIPLY')
            raw=paint(raw,crease,'784439','MULTIPLY')
            dry=new('ShaderNodeMath');dry.operation='MAXIMUM'
            link(c.outputs[2],dry.inputs[0]);link(crease,dry.inputs[1])
            micro=new('ShaderNodeMath');micro.operation='SUBTRACT'
            link(earth,micro.inputs[0]);link(dry.outputs[0],micro.inputs[1])
            bump=new('ShaderNodeBump')
            link(micro.outputs[0],bump.inputs['Height'])
            link(bsdf.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
            bump.inputs['Strength'].default_value=.62
            bump.inputs['Distance'].default_value=.00084
            link(bump.outputs[0],bsdf.inputs['Normal'])
        if B.STATE=='B':
            dirt=new('ShaderNodeAttribute');dirt.attribute_name='GREEN_stain'
            rest=new('ShaderNodeAttribute');rest.attribute_name='rest_position'
            chips=new('ShaderNodeTexNoise');link(rest.outputs['Vector'],chips.inputs[0])
            chips.inputs['Scale'].default_value=536
            chips.inputs['Detail'].default_value=3.
            thresh=new('ShaderNodeMapRange');link(chips.outputs['Fac'],thresh.inputs[0])
            thresh.inputs[1].default_value=.34;thresh.inputs[2].default_value=.635
            thresh.inputs[3].default_value=.09;thresh.inputs[4].default_value=1.31
            dot=new('ShaderNodeMath');dot.operation='MULTIPLY'
            link(thresh.outputs[0],dot.inputs[0]);link(dirt.outputs['Fac'],dot.inputs[1])
            out=new('ShaderNodeMath');out.operation='MAXIMUM'
            link(earth,out.inputs[0]);link(dot.outputs[0],out.inputs[1]);out.use_clamp=True
            earth=out.outputs[0]
        link(paint(raw,earth,'543525' if i else '392314'),bsdf.inputs['Base Color'])
        rough=new('ShaderNodeMath');rough.operation='MAXIMUM'
        link(earth,rough.inputs[0]);link(bsdf.inputs['Roughness'].links[0].from_socket,rough.inputs[1])
        link(rough.outputs[0],bsdf.inputs['Roughness'])
