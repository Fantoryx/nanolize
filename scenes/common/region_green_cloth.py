"""Cut, fitting, trim and repeat print. Lengths in m in the rig's A-pose."""
from math import pi,cos,sin,exp,atan2,sqrt
import bpy,bmesh
import numpy as np
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
import base as B
from region_green_person import SEED, TEE,PANTS, hk,rgb

PRINT_PX=1024
STEMS=3
SEED_PRINT=20609
COLLAR_ROWS=12
SLEEVE_TRIM=0.038
Z=V((0,0,1))
Y=V((0,1,0))
X=V((1,0,0))
E=B.ease

def leaf_plate():
    # Inked engraving, tile with continuous vine stems. Height of repeat 0.35 m.
    n=PRINT_PX
    rng=np.random.default_rng(SEED_PRINT)
    ink=np.zeros((n,n),np.float32)
    def fill(a,b,width,shade,isleaf=False):
        x0,y0=np.asarray(a)*n
        dx,dy=(np.asarray(b)-a)*n
        width*=n
        ll=dx**2+dy**2+.001
        x=np.arange(int(x0+min(dx,0)-width*1.5-2),int(x0+max(dx,0)+width*1.5+2))[None,:]
        y=np.arange(int(y0+min(dy,0)-width*1.5-2),int(y0+max(dy,0)+width*1.5+2))[:,None]
        u=np.clip(((x-x0)*dx+(y-y0)*dy)/ll,0,1)
        v=(-(x-x0)*dy+(y-y0)*dx)/sqrt(ll)
        if isleaf:
            v+=width*.42*np.sin(3.14159*u)
            span=width*np.sin(pi*u)**.74*(1.32-.61*u)
            span*=1+.07*np.sin(42*u+v*.03)
            k=np.minimum(1,np.maximum(0,(span-abs(v))*.87))*(1-.95*np.exp(-v*v/1.2))*(.85+.15*np.tanh(v))
            k*=.90+.10*np.sin(62*u-abs(v)*.8)
        else:
            k=np.clip(width+.5-np.hypot(x-x0-u*dx,y-y0-u*dy),0,1)
        ink[y%n,x%n]=np.maximum(ink[y%n,x%n],k*shade)
    for j in range(STEMS):
        phase=rng.uniform(-2,3)
        def xy(t):
            return np.array(((j+.42)/STEMS+.056*sin(2*pi*t+phase)+.016*sin(4*pi*t+1.3*phase),t))
        for i in range(50):fill(xy(i/50),xy((i+1)/50),.0024,.96)
        for i in range(12):
            t=(i+rng.uniform(.12,.9))/12
            side=1 if (i+j)%2 else -1
            a=xy(t)
            b=a+[side*rng.uniform(.065,.141),rng.uniform(.055,.146)]
            fill(a,a*.6+b*.4,.00136,.89)
            fill(a*.83+b*.17,b,rng.uniform(.012,.026),rng.uniform(.8,1.08),True)
            if i%3:
                d=b-a
                q=a+d*.34
                fill(q,q+[side*.014,.082],.012,.84,True)
    pixels=np.ones((n,n,4),np.float32)
    pixels[:,:,:3]=ink[:,:,None]
    im=bpy.data.images.new('GREEN_press_vine',width=n,height=n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.ravel());im.update();im.pack()
    return im

def fabric(label,key,dye=None,printleaf=False,pin=False):
    m=bpy.data.materials.new('GREEN_'+label)
    m.diffuse_color=(*rgb(key),1)
    m.use_nodes=True
    nt=m.node_tree
    new=nt.nodes.new
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    def feed(inp,v):
        if isinstance(v,bpy.types.NodeSocket):link(v,inp)
        else:inp.default_value=v
    def mi(a,b,f,op='MIX'):
        nd=new('ShaderNodeMixRGB');nd.blend_type=op
        for k,v in enumerate((f,a,b)):feed(nd.inputs[k],v)
        return nd.outputs[0]
    def mul(a,v):
        nd=new('ShaderNodeVectorMath');nd.operation='MULTIPLY'
        link(a,nd.inputs[0]);nd.inputs[1].default_value=v
        return nd.outputs[0]
    def mth(op,a,b):
        nd=new('ShaderNodeMath');nd.operation=op
        feed(nd.inputs[0],a);feed(nd.inputs[1],b)
        return nd.outputs[0]
    def noise(v,s,d=2,r=.61):
        nd=new('ShaderNodeTexNoise');link(v,nd.inputs[0])
        nd.inputs['Scale'].default_value=s;nd.inputs['Detail'].default_value=d;nd.inputs['Roughness'].default_value=r
        return nd.outputs['Fac']
    uv=new('ShaderNodeUVMap');uv.uv_map='hk_metric'
    ra=new('ShaderNodeAttribute');ra.attribute_name='rest_position'
    loc=ra.outputs['Vector']
    base=(*rgb(key),1)
    if printleaf:
        im=new('ShaderNodeTexImage');im.image=leaf_plate()
        link(mul(uv.outputs['UV'],(2.9,2.9,1)),im.inputs['Vector'])
        base=mi(base,(*rgb(dye),1),mth('MINIMUM',1,mth('MULTIPLY',im.outputs[0],1.24)))
    elif pin:
        sep=new('ShaderNodeSeparateXYZ');link(uv.outputs[0],sep.inputs[0])
        u=mth('MULTIPLY',sep.outputs[0],2*pi/.0125)
        band=mth('POWER',mth('ADD',.5,mth('MULTIPLY',.5,mth('ADD',mth('COSINE',u,0),0))),22)
        base=mi(base,(*rgb(dye),1),band)
        part=new('ShaderNodeAttribute');part.attribute_name='GREEN_faded'
        base=mi(base,(*rgb('AB8C6A'),1),mth('MULTIPLY',noise(loc,109),part.outputs['Fac']))
    shade=noise(loc,21,4)
    grain=noise(loc,389,3)
    slubs=noise(mul(loc,(6,5,.5)),125,1)
    tone=mi((.54,.52,.505,1),(1.56,1.47,1.42,1),mi(shade,grain,.47))
    if not pin:
        wash=noise(mul(loc,(3.82,3.52,1.17)),24,4)
        wear=mi((.50,.61,.48,1),(1.48,1.41,1.66,1),wash)
        base=mi(base,wear,.52,'MULTIPLY')
    base=mi(base,tone,.74,'MULTIPLY')
    base=mi(base,mi((.47,.46,.45,1),(1.45,1.51,1.54,1),slubs),.76,'MULTIPLY')
    link(base,p.inputs['Base Color'])
    # Short thicker yarns cross a finer spun thread. Pattern space follows the textile.
    bump=new('ShaderNodeBump')
    link(mi(slubs,noise(loc,1730,1),.62),bump.inputs['Height'])
    bump.inputs['Strength'].default_value=.47
    bump.inputs['Distance'].default_value=.00046
    link(bump.outputs[0],p.inputs['Normal'])
    link(mth('ADD',.52,mth('MULTIPLY',grain,.41)),p.inputs['Roughness'])
    p.inputs['Sheen Weight'].default_value=.21
    p.inputs['Sheen Roughness'].default_value=.75
    p.inputs['Specular IOR Level'].default_value=.22
    return m

def seam_map(ob,rows,wrapped=False):
    # A developed length and a distance to the nearest finished edge in
    # millimetres. Both fields deform with the actual garment.
    pts=np.asarray(rows)
    if wrapped:pts=pts.transpose(1,0,2)
    pos=np.zeros(pts.shape[:2]+(3,),np.float32)
    across=np.cumsum(np.linalg.norm(pts[:,1:]-pts[:,:-1],axis=2),axis=1)*1000
    pos[:,1:,0]=across
    if wrapped:
        pos[:,:,0]=np.maximum(0,np.minimum(pos[:,:,0]-pos[:,3:4,0],pos[:,11:12,0]-pos[:,:,0]))
    else:pos[:,:,0]=np.minimum(pos[:,:,0],pos[:,-1:,0]-pos[:,:,0])
    length=np.cumsum(np.linalg.norm(pts[1:]-pts[:-1],axis=2),axis=0)*1000
    pos[1:,:,1]=length
    if not wrapped:
        d=np.minimum(pos[:,:,1],pos[-1:,:,1]-pos[:,:,1])
        pos[:,:,0]=np.minimum(d,pos[:,:,0])
    if wrapped:pos=pos.transpose(1,0,2).copy()
    ob.data.attributes.new('GREEN_hem','FLOAT_VECTOR','POINT').data.foreach_set('vector',pos.ravel())

def stitched(m,spring=False):
    """A broken line of thread in a compressed channel near a turned edge."""
    nt=m.node_tree;new=nt.nodes.new;link=nt.links.new
    p=hk._principled(m)
    raw=p.inputs['Base Color'].links[0].from_socket
    normal=p.inputs['Normal'].links[0].from_socket
    def calc(what,a,b):
        n=new('ShaderNodeMath');n.operation=what
        for i,k in enumerate((a,b)):
            if isinstance(k,(int,float)):n.inputs[i].default_value=k
            else:link(k,n.inputs[i])
        return n.outputs[0]
    def band(a,lo,hi):
        n=new('ShaderNodeMapRange');n.interpolation_type='SMOOTHSTEP'
        link(a,n.inputs[0]);n.inputs[1].default_value=lo;n.inputs[2].default_value=hi
        return n.outputs[0]
    def mix(c,tone,f,mode='MULTIPLY'):
        n=new('ShaderNodeMixRGB');n.blend_type=mode
        link(f,n.inputs[0]);link(c,n.inputs[1]);n.inputs[2].default_value=(*tone,1)
        return n.outputs[0]
    a=new('ShaderNodeAttribute');a.attribute_name='GREEN_hem'
    uv=new('ShaderNodeSeparateXYZ');link(a.outputs['Vector'],uv.inputs[0])
    x,y=uv.outputs[:2]
    # Short lockstitch with slightly wandering tension across the curved cut.
    wander=calc('MULTIPLY',calc('SINE',calc('MULTIPLY',y,.343),0),.17)
    x=calc('ADD',x,wander)
    d=calc('ABSOLUTE',calc('SUBTRACT',x,3.94 if not spring else 3.21),0)
    trough=band(d,1.94,.15)
    rim=band(x,1.62,.66)
    length=calc('SINE',calc('MULTIPLY',y,1.67),0)
    thread=calc('MULTIPLY',band(length,-.94,-.43),band(d,.72,.16))
    panel=mix(raw,(.44,.51,.33),rim)
    panel=mix(panel,(.49,.49,.32),trough)
    panel=mix(panel,rgb('D8C681' if not spring else 'B9C587'),thread,'MIX')
    link(panel,p.inputs['Base Color'])
    h=calc('SUBTRACT',calc('MULTIPLY',thread,.63),trough)
    bump=new('ShaderNodeBump')
    link(h,bump.inputs['Height']);link(normal,bump.inputs['Normal'])
    bump.inputs['Strength'].default_value=.77;bump.inputs['Distance'].default_value=.00081
    link(bump.outputs[0],p.inputs['Normal'])
    return m

def contours(o):
    me=o.data
    bm=bmesh.new();bm.from_mesh(me)
    s=set(v for e in bm.edges if e.is_boundary for v in e.verts)
    rings=[]
    while s:
        v=min(s,key=lambda v:v.index)
        indices=[]
        while v is not None:
            indices.append(v.index)
            s.remove(v)
            v=next((e.other_vert(v) for e in v.link_edges if e.is_boundary and e.other_vert(v) in s),None)
        rings.append(indices)
    bm.free()
    return rings

def shoulder(arm,sign):
    side='R' if sign==-1 else 'L'
    p=arm.data.bones['upperarm01.'+side].head_local.copy()
    d=(arm.data.bones['lowerarm01.'+side].head_local-p).normalized()
    return p,d

def position(o):
    o.add_rest_position_attribute=True
    # persistent rest position on modifiers
    att=o.data.attributes.get('rest_position') or o.data.attributes.new('rest_position','FLOAT_VECTOR','POINT')
    att.data.foreach_set('vector',hk._np_co(o.data).astype(np.float32).ravel())

def fit(arm,o):
    shp={k:shoulder(arm,k) for k in (-1,1)}
    # One permanent cut of the pattern to carry creases inside each panel.
    ss=o.modifiers.new('GREEN_cut','SUBSURF'); ss.levels=1
    o.modifiers.move(len(o.modifiers)-1,0)
    with bpy.context.temp_override(object=o,active_object=o):
        bpy.ops.object.modifier_apply(modifier=ss.name)
    for v in o.data.vertices:
        x,y,z=v.co; r=abs(x); s=1 if x>0 else -1
        p,d=shp[s]
        v0=v.co.copy()
        delta=(v.co-p)
        h=delta.dot(d)
        rad=delta-d*h
        sleeve=E(r,.147,.223)*E(h,.01,.107)*E(rad.length,.139,.093)
        # The linen sleeve cap was gathered onto a slightly smaller armhole.
        # Keep the high shoulder smooth and let the excess fold at the front.
        if B.STATE=='D' and r>.148 and .005<h<.152:
            a=atan2(-rad.y,.731*rad.x*s+.68*rad.z)
            tuck=E(r,.149,.198)*E(h,.006,.038)*E(h,.152,.102)*E(rad.length,.132,.087)
            tuck*=.31+.69*E(a,-.41,.92)
            axis=10.25*a+2.65*sin(1.73*a+11*h+s)+.88*s-28*h
            cap=.0048+.0091*sin(axis)+.0051*cos(a*15.2+26*h-1.43*s)
            v.co+=rad.normalized()*(cap*tuck)
        if sleeve:
            # Ease over elbow. Pinch twice towards the underarm.
            a=atan2(rad.y,rad.x*s+rad.z)
            c=(.0107+.0064*cos(5*a+12*h+s)+.0035*cos(8*a-19*h+2*s)
               +.002*sin(11*a+17*h)+.0049*sin(121*h+3*sin(2*a)+a+s)
               +.0038*sin(85*h+8*a+3*s)*E(h,.162,.075))
            c=.0107+(c-.0107)*(.68+.32*E(h,.164,.109))
            # Three unpressed diagonal folds, swept up over the arm with
            # a gentler ridge on the high side than at the armpit.
            under=.39+.61*E(abs(a),.09,2.51)
            ridge=h-.013*sin(a+s*1.94)+.018*cos(a*2+.64)
            gath=.0105*exp(-((ridge-.109)/.011)**2)-.0069*exp(-((ridge-.091)/.0097)**2)
            damp=E(h,.015,.061)*E(h,.17,.128)
            c+=under*damp*(gath+.0052*sin(168*h+5.3*a-2.6*sin(2*a+s)))
            # Ease over the biceps at a tight bend, especially opposite
            # the two underarm tucks. Keep some waviness at the cuff edge.
            c+=E(h,.075,.15)*(.002+.73*max(0,.055-rad.length-c))
            # The tucked seam draws the sleeve in against the arm at
            # the hem without taking the tension out of the sleeve cap.
            hem=E(h,.085,.158)
            c-=hem*min(.0058,max(0,rad.length+c-.051)*.56)
            if B.STATE=='B':c*=1-.27*hem
            v.co+=(rad.normalized()*c+d*(.016*sin(a+s)*.24+.006)-Z*.003)*sleeve
        if r<.22 and sleeve<.94:
            # Open neck both days. Cut deeper and flatter at centre front.
            spread=E(z,1.24,1.389)*E(r,.15,.043)
            bias=E(y,-.005,-.068)
            drop=spread*bias*(.046 if B.STATE=='B' else .058)*(.36+.64*E(r,.08,0))
            v.co.z-=drop
            v.co.y-=drop*.69+.0035*bias*spread
            v.co.x+=x*spread*.245
            # Blouse drapes from chest over gathered trouser waist.
            q=atan2(x,-y-.043)
            below=E(z,1.254,1.088)
            hem=E(z,.971,1.023)
            ease=.016*(1-.57*bias)*below*hem
            fold=(.0084*sin(16*q+3*s+6*z+1.22*sin(q*5+4*z))+.0055*sin(24*q-14*z)
                  +.0034*sin(37*q+32*z)+.003*sin(79*z+7*q+2*cos(3*q)))*E(z,1.29,1.018)
            diagonal=.0041*sin(85*z-68*r+11*sin(2*q)+s*2)*E(z,1.08,1.21)*E(z,1.411,1.34)
            little=.0021*sin(135*z+8*q+12*r)*E(z,1.20,1.105)
            ripple=(ease+(fold+diagonal+little)*hem+.002)*E(z,1.41,1.37)
            vec=V((sin(q),-cos(q),0))
            v.co+=vec*ripple*(1-sleeve)
            # Held in at the waist. Folds open out towards the bust.
            panel=bias*E(z,.988,1.045)*E(z,1.268,1.159)*E(r,.19,.134)
            route=167*x+5.6*sin(8.4*z+1.7*s)+.7*sin(68*x+11*z)
            v.co.y+=panel*(.0062*sin(route)+.0034*cos(1.83*route+2*z))
            front=bias*E(r,.20,.155)*E(r,.016,.071)*E(z,1.105,1.234)*E(z,1.378,1.261)
            v.co.y+=front*(.0043*sin(104*z-72*r+s+3*sin(31*r+2*z))+.0021*cos(115*r+64*z))
            # Waistband covered even as torso twists.
            waist=E(z,1.049,.991)
            v.co.x-=.013*waist*s*E(r,0,.12)
            v.co.y+=waist*.033*cos(q)
            v.co.z+=.006*sin(5*q+1.7)*E(z,1.23,1.03)
    o.data.update()
    position(o)
    # Dynamic drag over the back and compression toward the lifted arm.
    o.shape_key_add(name='Basis')
    sh=o.shape_key_add(name='GREEN_sleeve_pull')
    lag=o.shape_key_add(name='GREEN_waist_pull')
    for v in o.data.vertices:
        x,y,z=v.co
        front=E(y,-.02,-.11)
        back=E(y,-.012,.04)
        w=E(z,.996,1.119)*E(z,1.39,1.28)*E(abs(x),.19,.135)
        sh.data[v.index].co+=V((-.005*w, w*((.007+.004*sin(z*65+x*32))*back+(.007*sin(z*103-54*x))*front),
                            -.01*w*E(x,.12,-.13)))
        if abs(x)>.15:
            s=1 if x>0 else -1
            p,d=shp[s]
            h=(v.co-p).dot(d)
            radial=v.co-p-d*h
            a=atan2(radial.y,radial.x*s+radial.z)
            w=E(abs(x),.15,.218)*E(h,.017,.084)*E(h,.163,.121)*E(radial.length,.12,.071)
            sh.data[v.index].co+=w*(radial.normalized()*(.0067*sin(h*158+4.1*a+s)
                +.0041*cos(h*74-4*a+2*s))-.0031*d)
            if B.STATE=='D' and .017<h<.152:
                line=h+.37*y-.21*(abs(x)-.22)+.005*s
                pinch=(.011*exp(-((line-.066)/.013)**2)-.0068*exp(-((line-.047)/.009)**2))
                sh.data[v.index].co+=radial.normalized()*pinch*front*w
        # Diagonal drag lines leading out of the armpit.
        if abs(x)<.203 and front>0:
            tension=front*E(abs(x),.033,.121)*E(abs(x),.20,.166)*E(z,1.115,1.215)*E(z,1.43,1.277)
            r=abs(x)
            sh.data[v.index].co.y+=tension*(.0087*sin(119*z-96*r+2.4*sin(43*r+10*z))+
                                             .0058*cos(133*r+54*z+1.41*sin(78*z)))
        b=E(z,.981,1.041)*E(z,1.20,1.071)*E(abs(x),.185,.143)
        lag.data[v.index].co+=V((-.013*b,.008*sin(39*x)*b,.005*sin(47*x)*b))
    lag.slider_min=-1
    for f,g in B.frames():
        sh.value=(E(g,98,117)-.4*E(g,125,137)) if B.STATE=='B' else .18*(E(g,439,484)-E(g,492,497))+.82*(E(g,497,528)-E(g,538,555))+.49*(E(g,563,584)-E(g,590,600))
        lag.value=B.at([(95,0),(106,-.23),(122,.37),(134,.1),(232,.08),(263,-.24),(408,0),
             (485,-.34),(504,-.72),(519,.21),(537,.06),(552,.87),(564,-.43),(575,.25),(591,.32),(610,.04)],g)[0]
        for k in (sh,lag):k.keyframe_insert('value',frame=f)

def trousers(pants):
    mask=[]
    for v in pants.data.vertices:
        x,y,z=v.co
        f=E(z,.965,.992)
        v.co.x*=1+.065*f
        v.co.y=(y+.05)*(1+.07*f)-.05
        v.co.z+=.014*f
        q=atan2(x,-.06-y)
        rr=.0043*sin(35*q-7*z+3*sin(q*9))+.0032*sin(83*q+19*z)
        v.co+=V((sin(q),-cos(q),0))*rr*E(z,.752,.87)*E(z,.993,.947)
        mask.append(.77*E(abs(x-.147),.088,.03)*E(abs(z-.48),.13,.04)*E(y,-.02,-.11))
    pants.data.attributes.new('GREEN_faded','FLOAT','POINT').data.foreach_set('value',np.array(mask,np.float32))
    position(pants)
    pants.data.materials[0]=fabric('woven_pinstripe','493728','967651',pin=True)

class Trim:
    """Put the same bone influences as the underlying linen on every new point."""
    def __init__(self,o):
        self.o=o
        self.coords=[v.co.copy() for v in o.data.vertices]
        me=o.data
        me.calc_loop_triangles()
        self.tri=[tuple(t.vertices) for t in me.loop_triangles]
        self.bvh=BVHTree.FromPolygons(self.coords,self.tri,all_triangles=True)
        self.weights=[[(o.vertex_groups[g.group].name,g.weight) for g in v.groups if g.weight>.0002] for v in me.vertices]
    def create(self,name,mat,rows,loop=False,thick=0,sub=1):
        vv=[p for row in rows for p in row]
        n=len(rows[0])
        faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(rows)-1)
                for i in range(n if loop else n-1)]
        return self.surface(name,mat,vv,faces,thick,sub)
    def surface(self,name,mat,vv,faces,thick=0,sub=0):
        name='GREEN_'+name
        me=bpy.data.meshes.new(name);me.from_pydata(vv,[],faces);me.update()
        ob=bpy.data.objects.new(name,me)
        self.o.users_collection[0].objects.link(ob)
        ob.parent=self.o.parent
        ob.matrix_parent_inverse=self.o.matrix_parent_inverse
        me.materials.append(mat)
        for p in me.polygons:p.use_smooth=True
        vg={}
        transfers=[]
        for i,p in enumerate(vv):
            pos,normal,t,dist=self.bvh.find_nearest(p)
            if pos is None:raise RuntimeError('missing cloth patch')
            t=self.tri[t]
            a,b,c=[self.coords[j] for j in t]
            area=(b-a).cross(c-a).length
            u=(b-pos).cross(c-pos).length/max(area,1e-9)
            v=(a-pos).cross(c-pos).length/max(area,1e-9)
            weights={}
            transfers.append((t,(u,v,max(0,1-u-v))))
            for j,f in zip(*transfers[-1]):
                for n_,w in self.weights[j]:
                    weights[n_]=weights.get(n_,0)+w*f
            for k,w in weights.items():
                if k not in vg:vg[k]=ob.vertex_groups.new(name=k)
                vg[k].add([i],min(1,w),'REPLACE')
        position(ob)
        # The trim inherits both the armature and animated drag in its panel.
        keys=self.o.data.shape_keys
        if keys:
            idx=np.asarray([t for t,w in transfers])
            ww=np.asarray([w for t,w in transfers])
            for src in list(keys.key_blocks)[1:]:
                d=np.empty((len(self.coords),3),np.float32)
                src.data.foreach_get('co',d.ravel())
                delta=((d-np.asarray(self.coords))[idx]*ww[:,:,None]).sum(axis=1)
                if np.max(abs(delta))<.00016:continue
                if not me.shape_keys:ob.shape_key_add(name='Basis')
                key=ob.shape_key_add(name=src.name)
                key.data.foreach_set('co',(np.asarray(vv)+delta).astype(np.float32).ravel())
                key.slider_min=src.slider_min
                action=keys.animation_data.action
                curve=next(c for c in action.fcurves if c.data_path==src.path_from_id('value'))
                for f,g in B.frames():
                    key.value=curve.evaluate(f)
                    key.keyframe_insert('value',frame=f)
        am=ob.modifiers.new('GREEN_sewn','ARMATURE');am.object=self.o.parent
        am.use_deform_preserve_volume=self.o.modifiers[0].use_deform_preserve_volume
        if sub:
            ss=ob.modifiers.new('GREEN_round','SUBSURF');ss.levels=0;ss.render_levels=sub
        if thick:
            md=ob.modifiers.new('GREEN_selvedge','SOLIDIFY');md.thickness=thick;md.offset=0
        return ob

class Needle:
    """A shallow bowed stitch. The thread dips back into the cloth at its ends."""
    def __init__(self):
        self.verts=[];self.polys=[]
    def pass_through(self,a,b,n,w,relief=.00037,fine=False):
        vec=(b-a).normalized()
        t=vec.cross(n).normalized()
        off=len(self.verts)
        cols=(0,.5,1) if fine else (0,.18,.48,.81,1)
        for j,f in enumerate(cols):
            r=sin(pi*f)
            c=a.lerp(b,f)+n*((.34+r)*relief-.00045*(1-r))
            i=off+3*j
            span=t*(w*(.27+.73*r)**.45)
            self.verts.extend([c+span,c+n*w*.83,c-span])
            if j:
                self.polys.extend([(i-3,i-2,i+1,i),(i-2,i-1,i+2,i+1)])
    def make(self,trim,name,mat):
        if self.verts:return trim.surface(name,mat,self.verts,self.polys)

def sprig(trim,arm):
    """Tiny darning around a snag on the right sleeve. Red satin thread."""
    p,d=shoulder(arm,-1)
    n=V((-.51,-.72,.46))
    n=(n-d*n.dot(d)).normalized()
    t=d.cross(n)
    origin=p+d*.108+n*.18
    def pt(x,y):
        q,nn,i,_=trim.bvh.ray_cast(origin+t*(x*.001)-d*(y*.001),-n)
        return q
    def stitch(run,a,b,w):
        p1,p2=pt(*a),pt(*b)
        if p1 is not None and p2 is not None:
            run.pass_through(p1+n*.00048,p2+n*.00056,n,w*.001,.00054)
    flower=Needle()
    olive=Needle()
    thread=Needle()
    for i in range(7):
        a=i*.899+.01*i*i
        start=2.45+.58*sin(i*12)
        for j in range(8):
            v=(j-3.5)/3.8
            h=start+2.5+2.8*sqrt(1-v*v)+.87*sin(4*a+v)
            w=2.45*v
            def side(r,u):return (-1+r*cos(a)-u*sin(a),3+r*sin(a)+u*cos(a))
            stitch(flower,side(1.2+.89*abs(v),w*.25),side(h,w),.45)
    for j in range(6):
        t0=(j-2.5)*.58
        stitch(thread,(-2.42,t0+2.83),(.83,t0+3.22),.43)
    for j in range(5):
        stitch(olive,(-1+.19*j,1-2.5*j),(-.45+.19*j,-2-2.5*j),.46)
    for k in (-1,1):
        for j in range(7):
            a=j/6
            t0=-6.8-4.3*a+k*1.64
            stitch(olive,(.22,t0),(k*(5.4-4*a),t0+3.1+sin(pi*a)),.46)
    flower.make(trim,'petals',fabric('madder','AD3020'))
    olive.make(trim,'stem',fabric('sprig','495024'))
    thread.make(trim,'pollen',fabric('stamen','E7B04A'))

def backstitch(trim,row,run):
    arc=np.cumsum([0.]+[(p-q).length for p,q in zip(row,row[1:])])
    def point(s):
        i=min(len(row)-2,max(0,np.searchsorted(arc,s)-1))
        return row[i].lerp(row[i+1],(s-arc[i])/max(1e-8,(arc[i+1]-arc[i])))
    for s in np.arange(.003,arc[-1]-.003,.00368):
        a=point(s)
        b=point(s+.00283+.00021*sin(131*s))
        _,normal,_,_=trim.bvh.find_nearest(a)
        run.pass_through(a,b,normal,.000218,.00023,True)

def turnback(trim,arm,ring,mat,s,run):
    p,d=shoulder(arm,s)
    edge=[trim.coords[i] for i in ring]
    spring=B.STATE=='B'
    row=[]
    for pt in edge:
        r=pt-p
        n=(r-d*r.dot(d)).normalized()
        a=atan2(n.y,n.x*s+n.z)
        # edge roll catches the light, small double tuck at the inner seam
        width=SLEEVE_TRIM+.0022*sin(a*3+.75*s)+.0025*cos(6*a-2*s)
        if spring:width*=.51
        q=[]
        for u,h in [(0,-.002),(-.041,.0009),(-.036,.0037),(.027,.0049),(.091,.0048),(.14,.0039),
            (.39,.0058),(.61,.0053),(.82,.0052),(.915,.0048),(.964,.0058),(1,.0054),(1.006,.003),(1.002,-.002)]:
            angled=.0028*sin(5*a+s*1.2+2*u)+.003*cos(2*a-1.7*s+6*u)
            target=pt-d*(u*(width+angled))
            near,nn,_,_=trim.bvh.find_nearest(target)
            offset=h+.00235*sin(pi*max(u,0))*sin(6*a+5*u)
            offset+=.0011*sin(15*a+2*s+u*3.4)*E(u,.45,.91)
            if spring:offset*=.72
            q.append(target.lerp(near,.84*E(u,.05,.4))+n*offset)
        row.append(q)
    backstitch(trim,[q[9] for q in row]+[row[0][9]],run)
    rows=list(zip(*row))
    ob=trim.create('turned_cuff_'+('R' if s<0 else 'L'),mat,rows,True,sub=2)
    seam_map(ob,rows,True)
    return ob

def neck(trim,ring,mat,run):
    # Two rounded petals. Follow the open neckline with an exposed turn of fabric.
    rim=[trim.coords[i] for i in ring]
    center=V((0,-.028,1.38))
    # Rolled bias facing. Finish the raw edge behind the collar where
    # the low camera can see up under the pale linen.
    facing=[]
    for p in rim:
        toward=V((p.x,p.y+.028,0)).normalized()
        edge=abs(atan2(p.x,-.028-p.y))
        front=E(edge,1.69,.24)
        high=Z*(1-.60*front)+toward*.78*front
        across=toward*(1-.63*front)-Z*.88*front
        squeeze=E(edge,.18,1.18)
        verts=[]
        for h,r in ((-.002,-.001),(.004,.001),(.007,.001),(.0081,-.002),
                    (.007,-.0048),(.0053,-.0057),(.001,-.0061),
                    (-.004,-.0088),(-.012,-.0123),(-.022,-.0108)):
            q=p+high*h+across*(r*(.51+.53*squeeze))
            q.x*=1-.063*squeeze*E(h,.003,-.010)
            verts.append(q)
        facing.append(verts)
    trim.create('inside_facing',fabric('underlap','A2A65F'),list(zip(*facing)),True,sub=1)
    for s in (-1,1):
        half=[p for p in rim if p.x*s>=-.0008]
        def angle(p):
            return atan2(abs(p.x),-.028-p.y)
        half.sort(key=angle)
        half[0]=V((0,half[0].y,half[0].z))
        half[-1]=V((0,half[-1].y,half[-1].z))
        topstitch=[]
        # add a fine run around each lobe for a clean rounded edge
        full=[p.lerp(q,u) for p,q in zip(half,half[1:]) for u in (0,.3333,.6667)]+[half[-1]]
        rows=[]
        for i,p in enumerate(full):
            a=angle(p)
            fwd=E(a,1.36,.24)
            back=E(a,1.68,2.55)
            lateral=1-fwd-back
            line=V((s*(lateral+.05*fwd),-.6*fwd+.94*back,-fwd-.55*back-.28*lateral)).normalized()
            normal=V((s*.14*lateral,-.94*fwd+.6*back,.49*fwd+1.0*lateral+.76*back)).normalized()
            width=(.066*fwd+.048*lateral+.042*back)
            tip=E(i,0,14)
            width=width*(.70+.30*tip)-.004*E(i,len(full)-7,len(full))
            turn=[]
            for u in [-.036,.0,.032,.11,.25,.41,.57,.71,.84,.938,.96,.987,1]:
                # A split at the centre. Outer corner with a small asymmetric lift.
                q=p+line*(u*width)
                q.x+=s*(.0023+.003*u+.020*max(0,u)**4)*(1-tip)
                near,nn,_,dist=trim.bvh.find_nearest(q)
                q=q.lerp(near,.965*E(u,.0,.19))
                roll=.0052+.0043*exp(-((u-.061)/.096)**2)+.0014*sin(3.4*u)
                roll+=.0011*sin(a*12+s+3*u)+.0018*E(u,.40,.9)*sin(8*a-2*s)
                roll+=(.0108 if s==1 else .004)*E(u,.71,1)*(1-tip)
                # Small ridges radiate out of the seam, then relax into
                # the front. A crease runs inward from one turned tip.
                roll+=.00135*sin(a*38+2.59*s+u*6)*E(u,.44,.98)
                roll+=.0017*sin(16*a+4.19*u+2.08*s)*fwd
                roll-=.00178*exp(-((u-.910)/.038)**2)
                roll+=.00047*sin(81*a-2.1*s+.51*u)*E(u,.72,1)
                roll+=.00119*exp(-((u-.962)/.022)**2)
                turn.append(q+normal*roll)
            rows.append(turn)
            topstitch.append(turn[9]+normal*.00084)
        # Ease bends between the triangles that carried the projection.
        for _ in range(3):
            rows=[[pt if i in (0,len(rows)-1) else pt*.5+rows[i-1][j]*.25+rows[i+1][j]*.25
                   for j,pt in enumerate(row)] for i,row in enumerate(rows)]
        for i,row in enumerate(rows):
            for j,pt in enumerate(row):
                nearest,n,_,dist=trim.bvh.find_nearest(pt)
                if dist<.0031:
                    row[j]=nearest+(pt-nearest).normalized()*.0031
            topstitch[i]=row[9]+(row[9]-trim.bvh.find_nearest(row[9])[0]).normalized()*.00084
        backstitch(trim,topstitch,run)
        ob=trim.create('round_collar_'+('R' if s<0 else 'L'),mat,rows,False,.00132)
        seam_map(ob,rows)

def set_in(ob,shirt,offset,vg=None):
    """Seat the seam on the panel after subdivision, including on the lifted arms."""
    wrap=ob.modifiers.new('GREEN_fit','SHRINKWRAP')
    wrap.target=shirt
    wrap.wrap_method='NEAREST_SURFACEPOINT'
    wrap.wrap_mode='ABOVE_SURFACE'
    wrap.offset=offset
    if vg:wrap.vertex_group=vg.name

def shoulder_join(trim,arm,s,run,mat):
    """The sleeves were set in on a flat-felled seam. A little pucker either side."""
    p,d=shoulder(arm,s)
    n=V((s*.73,0,.68)).normalized()
    b=V((0,-1,0))
    rows=[]
    for i in range(67):
        theta=-1.63+3.44*i/66
        r=(n*cos(theta)+b*sin(theta)).normalized()
        seam=.044+.0064*sin(theta*2-1.1*s)-.008*cos(theta)
        roll=.00024*sin(38*theta+5*s)
        row=[]
        for k,(along,high) in enumerate(((-.008,-.001),(-.0068,.0012),(-.0053,.00154),
                  (-.0042,.00122),(-.0001,.00079),(.001,.0021),(.002,.00235),(.003,.0017),(.005,-.001))):
            q=p+d*(seam+along)
            hit,normal,_,_=trim.bvh.ray_cast(q+r*.149,-r,.14)
            if hit is None:break
            height=(roll+.68*high+.00019)*E(abs(theta),1.83,1.51)
            row.append(hit+r*height)
        if len(row)==9:
            if rows and (rows[-1][4]-row[4]).length>.023:break
            rows.append(row)
    if len(rows)>4:
        backstitch(trim,[q[3] for q in rows],run)
        ob=trim.create('felled_join_'+('R' if s<0 else 'L'),mat,rows,sub=1)
        edge=ob.vertex_groups.new(name='GREEN_fold')
        for i in range(len(rows)):
            fade=E(i,0,4)*E(i,len(rows)-1,len(rows)-6)
            for j,h in enumerate((0,.45,.61,.50,.41,.81,.98,.58,0)):
                edge.add([i*9+j],h*fade,'REPLACE')
        set_in(ob,trim.o,-.00017)
        set_in(ob,trim.o,.00195,edge)

def binding(trim,ring,m,run):
    # A turned rib neckband on the printed top.
    edge=[trim.coords[i] for i in ring]
    rows=[]
    for pt in edge:
        n=(pt-V((0,-.057,1.341))).normalized()
        vec=(pt-V((0,-.019,1.474))).normalized()
        row=[]
        for k,h in ((-.001,-.002),(-.001,.002),(.0007,.003),(.002,.0026),
                    (.009,.0024),(.011,.0021),(.012,.0026),(.013,-.001)):
            target=pt+vec*k
            near,normal,_,_=trim.bvh.find_nearest(target)
            row.append(target.lerp(near,E(k,0,.009))+n*h)
        rows.append(row)
    backstitch(trim,[row[4] for row in rows+[rows[0]]],run)
    trim.create('rib_neck',m,list(zip(*rows)),True,sub=1)

def placket(trim,rim,run):
    # The blouse buttons at the centre front. One side of the narrow
    # placket is folded over twice, the buttons are slightly off the grain.
    z0=min(trim.coords[i].z for i in rim)-.004
    def surface(x,z):
        pt,normal,_,_=trim.bvh.ray_cast(V((x,-.46,z)),Y,.51)
        return (pt,normal)
    def centre(d):
        return -.00076+.00177*sin(41*d+.27)-.00126*sin(82*d)
    rows=[]
    profile=[(-.0126,-.0004),(-.0123,.0016),(-.0113,.0029),(-.0107,.0029),
             (-.0082,.0015),(.0039,.00136),(.0084,.00116),(.0101,.0019),
             (.011,.0018),(.0114,-.00046)]
    for i in range(49):
        d=.143*i/48
        row=[]
        z=z0-d
        for offset,lift in profile:
            x=centre(d)+offset+.00054*sin(128*d+2.4*offset)
            pt,n=surface(x,z)
            if pt is None:break
            row.append(pt+n*lift)
        if len(row)!=len(profile):break
        rows.append(row)
    if len(rows)<9:return
    seam=fabric('placket','809843')
    ob=trim.create('buttonstand',seam,rows,sub=1)
    band=ob.vertex_groups.new(name='GREEN_seam_loft')
    for i in range(len(rows)):
        for j,(_,h) in enumerate(profile):
            u=E(i,0,4)*E(i,len(rows)-1,len(rows)-4)
            band.add([i*len(profile)+j],u*max(0,h/.0032+.036),'REPLACE')
    set_in(ob,trim.o,-.00012)
    set_in(ob,trim.o,.00314,band)
    # Shallow olive resin discs set on the placket with tan thread.
    green=bpy.data.materials.new('GREEN_horn')
    green.use_nodes=True
    bs=hk._principled(green)
    bs.inputs['Base Color'].default_value=(*rgb('796B3F'),1.)
    bs.inputs['Coat Weight'].default_value=.22
    bs.inputs['Roughness'].default_value=.317
    verts=[];faces=[]
    for d,ang in [(.028,.76),(.091,-.48)]:
        if d>.143*(len(rows)-3)/48:continue
        pt,n=surface(centre(d),z0-d)
        if pt is None:continue
        h=Z.cross(n).normalized()
        k=n.cross(h)
        D=h*cos(ang)+k*sin(ang)
        T=n.cross(D)
        start=len(verts)
        for j,(r,depth) in enumerate([(.0001,.0009),(.0043,.0009),(.0055,.0016),
             (.0059,.003),(.0055,.0041),(.0046,.0044),(.0036,.0034),(.0001,.0031)]):
            m=len(verts)
            for i in range(23):
                u=2*pi*i/23
                verts.append(pt+n*depth+D*(r*cos(u))+T*(r*sin(u)))
                if j:
                    i2=(i+1)%23
                    faces.append((m-23+i,m-23+i2,m+i2,m+i))
        run.pass_through(pt+n*.0031-D*.0021,pt+n*.0031+D*.0021,n,.00045,.00061)
    if verts:trim.surface('two_buttons',green,verts,faces)

def top(arm,parts):
    spring=B.STATE=='B'
    o=parts[TEE]
    fit(arm,o)
    m=fabric('press_print','C7CD91','497237',True) if spring else fabric('olive_linen','829E42')
    o.data.materials[0]=m
    trim=Trim(o)
    run=Needle()
    if not spring:
        accent=stitched(fabric('pear_yellow','B2BA69'))

        for ids in contours(o):
            center=sum((trim.coords[i] for i in ids),V())/len(ids)
            if center.z>1.31:
                neck(trim,ids,accent,run)
                placket(trim,ids,run)
            elif abs(center.x)>.17:turnback(trim,arm,ids,accent,1 if center.x>0 else -1,run)
        sprig(trim,arm)
        seam=fabric("join","799744")
        joins=Needle()
        for s in (-1,1):shoulder_join(trim,arm,s,joins,seam)
        thread=joins.make(trim,'armhole_thread',fabric('small_stitch','BDB576'))
        if thread:set_in(thread,o,.00113)
    else:
        trim_tee=stitched(fabric('double_hem','BFCB97'),True)
        for ids in contours(o):
            if abs(sum(trim.coords[i].x for i in ids)/len(ids))>.175:
                # Folded narrow binding over the sleeve opening.
                hem=[]
                s=1 if trim.coords[ids[0]].x>0 else -1
                p,d=shoulder(arm,s)
                turnback(trim,arm,ids,trim_tee,s,run)
            elif min(trim.coords[i].z for i in ids)>1.266:
                binding(trim,ids,fabric('binding','A7B074'),run)
    run.make(trim,'topstitch',fabric('ochre_thread','D9CD96'))

def waistband(pants):
    trim=Trim(pants)
    rim=max(contours(pants),key=lambda ring:sum(trim.coords[i].z for i in ring)/len(ring))
    rows=[];run=Needle()
    for i in rim:
        pt=trim.coords[i];x,y,z=pt
        outward=V((x*.72,y+.043,0)).normalized()
        theta=atan2(x,-.041-y)
        easing=.001*sin(18*theta+2)+.0007*cos(35*theta)
        line=[]
        for t,d in [(-.032,-.002),(-.032,.0016),(-.030,.0029),(-.027,.0023),
            (-.024,.0032),(-.018,.0036),(-.013,.003),(-.010,.0039),
            (-.005,.0041),(-.002,.0031),(.0001,.004),(.0027,.0031),
            (.0037,-.001),(.003,-.005),(.001,-.013),(-.005,-.026)]:
            q=pt+t*Z
            near,_,_,_=trim.bvh.find_nearest(q)
            q=q.lerp(near,E(-t,0,.019))
            q+=outward*(d+easing*.68)+Z*(easing+.00165*sin(theta*5))
            line.append(q)
        rows.append(line)
    for j in (3,9):
        backstitch(trim,[q[j] for q in rows+[rows[0]]],run)
    run.make(trim,'twin_seam',fabric('linen_thread','8A6746'))
    trim.create('gathered_band',fabric('cinnamon','543B29'),list(zip(*rows)),True,sub=1)

def seat(pants):
    """Let the gathered cloth spread onto the bench, then lift free with her weight."""
    from region_green_act import SIT
    ng=bpy.data.node_groups.new('GREEN_bench_contact','GeometryNodeTree')
    ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    new=ng.nodes.new;link=ng.links.new
    src=new('NodeGroupInput');out=new('NodeGroupOutput')
    pos=new('GeometryNodeSetPosition')
    link(src.outputs[0],pos.inputs['Geometry']);link(pos.outputs[0],out.inputs[0])
    coords=new('ShaderNodeSeparateXYZ');link(new('GeometryNodeInputPosition').outputs[0],coords.inputs[0])
    x,y,z=coords.outputs
    def op(k,a,b):
        t=new('ShaderNodeMath');t.operation=k
        for i,v in enumerate((a,b)):
            if isinstance(v,bpy.types.NodeSocket):link(v,t.inputs[i])
            else:t.inputs[i].default_value=v
        return t.outputs[0]
    def mix(a,b,c):
        nd=new('ShaderNodeMapRange');nd.interpolation_type='SMOOTHSTEP'
        link(a,nd.inputs[0])
        nd.inputs['From Min'].default_value=b;nd.inputs['From Max'].default_value=c
        return nd.outputs[0]
    # Local +Y is south, armature origin at the bench mark.
    depth=SIT[1]-B.BENCH[1]-.5*B.BENCH_SIZE[1]
    weight=op('MULTIPLY',mix(y,depth-.071,depth-.002),mix(z,.306,.373))
    ex=op('MAXIMUM',op('SUBTRACT',B.BENCH[2]+.00004,z),0)
    h=op('MULTIPLY',weight,ex)
    eff=new('ShaderNodeCombineXYZ')
    link(h,eff.inputs[2])
    link(op('MULTIPLY',op('SINE',op('MULTIPLY',x,11.),0.),op('MULTIPLY',h,.084)),eff.inputs[0])
    link(eff.outputs[0],pos.inputs['Offset'])
    md=pants.modifiers.new('GREEN_sitting','NODES')
    md.node_group=ng

def wardrobe(arm,parts):
    top(arm,parts)
    trousers(parts[PANTS])
    waistband(parts[PANTS])
    if B.STATE=='D':seat(parts[PANTS])
