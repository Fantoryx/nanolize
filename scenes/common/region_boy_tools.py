"""Common mesh, skin binding and material primitives for Luca."""
import bpy
import numpy as np
from mathutils import Vector as V
from math import sin, cos, pi
from region_boy_cast import hk
import base as B

BEAD_ANGLES=(-.31,.05,.53,1.38,1.75,2.17,2.97,4.13,4.52)
FRAYS=5

def rgb(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))

def mesh(name,verts,faces,mats,arm=None,weights=None,sub=0,indices=None):
    name='BOY_'+name
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    me.update()
    o=bpy.data.objects.new(name,me)
    bpy.data.collections['BOY'].objects.link(o)
    for m in mats:me.materials.append(m)
    if indices is not None:me.polygons.foreach_set('material_index',np.asarray(indices,'i'))
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
    if arm is not None:
        o.parent=arm
        if isinstance(weights,str):
            o.vertex_groups.new(name=weights).add(range(len(verts)),1,'REPLACE')
        else:
            gs={}
            for i,ww in enumerate(weights):
                for bone,w in ww.items():
                    if w<.0001:continue
                    if bone not in gs:gs[bone]=o.vertex_groups.new(name=bone)
                    gs[bone].add([i],w,'REPLACE')
        m=o.modifiers.new('Follow joints','ARMATURE')
        m.object=arm
    if sub:
        m=o.modifiers.new('Rolled edges','SUBSURF')
        m.levels=0;m.render_levels=sub
    return o

def skinweights(ob,idx):
    v=ob.data.vertices[idx]
    return {ob.vertex_groups[g.group].name:g.weight for g in v.groups if g.weight>0}

def vertex_field(o,name,values):
    me=o.data
    attr=me.attributes.new(name,'FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.asarray(values,'f').ravel())

def shape(o,name,offset):
    if not o.data.shape_keys:o.shape_key_add(name='Basis',from_mix=False)
    k=o.shape_key_add(name=name,from_mix=False)
    p=hk._np_co(o.data)+offset
    k.data.foreach_set('co',p.astype('f').ravel())
    k.slider_min=-2
    return k

class Pieces:
    """Merge beads and threads that share the same binding."""
    def __init__(self):
        self.v=[];self.f=[];self.w=[];self.m=[]
    def add(self,p,w=None):
        self.v.append(tuple(p));self.w.append(w)
    def face(self,vs,i):
        self.f.append(vs);self.m.append(i)
    def tube(self,points,radii,mat=0,step=6,weights=None,closed=False):
        ps=list(map(V,points))
        h=len(ps);base=len(self.v);x=None
        for j,p in enumerate(ps):
            a=ps[(j-1)%h] if closed or j>0 else ps[0]
            b=ps[(j+1)%h] if closed or j<h-1 else ps[-1]
            n=(b-a).normalized()
            if x is None:x=n.orthogonal().normalized()
            x=(x-n*x.dot(n)).normalized()
            y=n.cross(x)
            r=radii[j] if hasattr(radii,'__len__') else radii
            for i in range(step):
                th=2*pi*i/step
                self.add(p+(x*cos(th)+y*sin(th))*r,None if weights is None else weights[j])
                if j or closed:
                    k=base+step*((j-1)%h);l=base+step*j
                    u=(i+1)%step
                    self.face((k+i,k+u,l+u,l+i),mat)
    def bead(self,c,axes,radii,mat=0,n=14,m=9):
        # Turned barrel with pinhole for thread
        v,u,t=axes
        base=len(self.v)
        for j in range(m):
            a=pi*j/(m-1)
            r=cos(a)*.92
            b=.24+.76*(sin(a)**.82)
            for i in range(n):
                w=2*pi*i/n
                self.add(c+t*r*radii[2]+(v*cos(w)*radii[0]+u*sin(w)*radii[1])*b)
                k=base+j*n;l=base+(j+1)%m*n;d=(i+1)%n
                self.face((k+i,l+i,l+d,k+d),mat)
    def make(self,name,materials,arm,bone=None,sub=0):
        return mesh(name,self.v,self.f,materials,arm,bone or self.w,sub,self.m)

class Graph:
    """Small wrapper for shader links."""
    def __init__(self,m):
        if isinstance(m,str):
            m=bpy.data.materials.new('BOY_'+m)
            m.use_nodes=True
        self.m=m
        self.nt=m.node_tree
        self.p=hk._principled(m)
    def node(self,kind):return self.nt.nodes.new('ShaderNode'+kind)
    def put(self,slot,x):
        if hasattr(x,'is_linked'):self.nt.links.new(x,slot)
        else:
            for l in list(slot.links):self.nt.links.remove(l)
            if isinstance(x,str): x=rgb(x)
            if isinstance(x,(int,float)) and slot.type=='RGBA':x=(x,x,x,1.)
            if isinstance(x,(tuple,list)) and slot.type=='RGBA' and len(x)==3:x=(*x,1.)
            slot.default_value=x
    def set(self,key,x):self.put(self.p.inputs[key],x)
    def old(self,key):return self.p.inputs[key].links[0].from_socket
    def math(self,op,*args):
        n=self.node('Math');n.operation=op
        for i,v in enumerate(args):self.put(n.inputs[i],v)
        return n.outputs[0]
    def mad(self,x,a,b):return self.math('MULTIPLY_ADD',x,a,b)
    def mul(self,x,y):return self.math('MULTIPLY',x,y)
    def add(self,x,y):return self.math('ADD',x,y)
    def vec(self,op,*args):
        n=self.node('VectorMath');n.operation=op
        for i,x in enumerate(args):self.put(n.inputs[i],x)
        return n.outputs[0]
    def mix(self,t,a,b,mode='MIX'):
        n=self.node('MixRGB');n.blend_type=mode
        for i,x in enumerate((t,a,b)):self.put(n.inputs[i],x)
        return n.outputs[0]
    def noise(self,v,scale,detail=3.,rough=.55):
        n=self.node('TexNoise')
        for k,x in (('Vector',v),('Scale',scale),('Detail',detail),('Roughness',rough)): self.put(n.inputs[k],x)
        return n.outputs[0]
    def attr(self,a='BOY_grain'):
        n=self.node('Attribute');n.attribute_name=a;return n.outputs['Vector']
    def xyz(self,v):
        n=self.node('SeparateXYZ');self.put(n.inputs[0],v)
        return n.outputs[:3]
    def join(self,x,y,z):
        n=self.node('CombineXYZ')
        for i,v in enumerate((x,y,z)):self.put(n.inputs[i],v)
        return n.outputs[0]
    def ramp(self,v,*stops):
        n=self.node('ValToRGB');self.put(n.inputs[0],v)
        cr=n.color_ramp
        for j,(p,col) in enumerate(stops):
            el=cr.elements[j] if j<2 else cr.elements.new(p)
            el.position=p
            if isinstance(col,str):col=rgb(col)
            if isinstance(col,(float,int)):col=(col,)*3
            el.color=(*col,1.)
        return n.outputs[0]
    def bump(self,v,strength,depth,norm=None):
        n=self.node('Bump')
        for k,q in (('Height',v),('Strength',strength),('Distance',depth)):self.put(n.inputs[k],q)
        if norm is not None:self.put(n.inputs['Normal'],norm)
        return n.outputs[0]

def plain(name,color,rough=.53,coat=0):
    g=Graph(name);g.set('Base Color',color);g.set('Roughness',rough);g.set('Coat Weight',coat)
    return g.m

def forearms(arm):
    """Preserve the round section as the radius turns over the ulna.
    Limit the dual-quaternion blend to the forearms so the pads keep
    their original fit to the can, board and pear.
    """
    rig=hk._rig(arm)
    body=hk.parts(arm)['body']
    p=hk._np_co(body.data)
    g=body.vertex_groups.new(name='BOY_forearm roll')
    for sid in 'RL':
        w=rig.arms[sid]['c0'];e=rig.arms[sid]['b0']
        ax=(e-w).normalized()
        depth=(p-np.array(w))@np.array(ax)
        dist=np.linalg.norm(p-np.array(w)-depth[:,None]*np.array(ax),axis=1)
        for idx in np.where((depth>-.025)&(depth<.195)&(dist<.082))[0]:
            z=depth[idx]
            amount=B.ease(z,-.025,.022)*(1-B.ease(z,.13,.195))
            g.add([int(idx)],float(amount),'REPLACE')
    m=body.modifiers.new('Forearm supination','ARMATURE')
    m.object=arm
    m.use_multi_modifier=True
    m.use_deform_preserve_volume=True
    m.vertex_group=g.name
    body.modifiers.move(len(body.modifiers)-1,1)

def bracelet(arm):
    forearms(arm)
    r=hk._rig(arm)
    w=r.arms['R']['c0']
    n=(r.arms['R']['b0']-w).normalized()
    x=n.cross(V((0,0,1))).normalized();y=n.cross(x)
    c=w+.026*n+x*-.00035+y*.00117
    pieces=Pieces()
    mats=[plain('waxed cotton','AB3022',.64),plain('coral lacquer','E45B31',.28,.50),
          plain('dark coral','B7391D',.38,.32),plain('turquoise glass','149999',.19,.65),
          plain('worn ecru yarn','DE8D67',.81)]
    def circle(a):
        return c+x*(.02176*cos(a))+y*(.01991*sin(a))+n*(.0021*sin(2*a+.53)-.0013*cos(a))
    for k in (0,1):
        path=[]
        for i in range(240):
            a=2*pi*i/240
            path.append(circle(a)+.00048*(-1)**k*(n*sin(21*a)+(x*cos(a)+y*sin(a))*cos(21*a)))
        pieces.tube(path,.00077,k*4,5,closed=True)
    for j,a in enumerate(BEAD_ANGLES):
        u=x*cos(a)+y*sin(a);v=(circle(a+.02)-circle(a-.02)).normalized()
        size=.00356+.00021*cos(7*a)
        pieces.bead(circle(a),(u,v.cross(u),v),(size,size*.98,.00385),3 if j==6 else 1+j%2,16,10)
    knot=circle(3.58)
    pieces.bead(knot,(x,y,n),(.0025,.0026,.003),0)
    start=len(pieces.v)
    for j in range(FRAYS):
        d=-n*.011-x*.004+y*(.002*j-.004)
        pieces.tube([knot,knot+d*.46-.001*x,knot+d,knot+d*1.25-y*.001],
                    [.00065,.00048,.00020,.00007],0 if j!=1 else 4,5)
    ob=pieces.make('Luca.cord',mats,arm,'lowerarm02.R')
    rest=np.array(pieces.v)
    vertex_field(ob,'BOY_beads',rest)
    for i,m in enumerate(mats):
        g=Graph(m)
        p=g.attr('BOY_beads')
        grain=g.noise(p,1880.,2.6)
        dust=g.noise(p,673.,2.3)
        faded=g.ramp(dust,(.13,'764230'),(.415,'D79F72'),(.52,'F9DDAC'),(.82,'998878'))
        tone=tuple(g.p.inputs['Base Color'].default_value)
        g.set('Base Color',g.mix(.24,tone,faded,'MULTIPLY'))
        if i in (1,2,3):
            g.set('Normal',g.bump(grain,.29,.000117))
            g.set('Coat Roughness',g.mad(grain,.34,.055))
        else:
            g.set('Normal',g.bump(grain,.47,.00022))
            g.set('Sheen Weight',.22)
    # A small slide towards the elbow when he raises his hand. The loose
    # knot follows the wrist with a delay at each change of direction.
    axis=np.asarray(n)
    offset=np.repeat(axis[None],len(rest),axis=0)*.0026
    axial=np.cross(axis,rest-np.asarray(c))*.117
    slip=shape(ob,'BOY_loose bracelet',offset)
    roll=shape(ob,'BOY_bead roll',axial)
    # The cross-section changes shape as he turns his palm up. Fit the
    # cord to the ulna and the heel of his palm. Move each hard bead as
    # a unit, only the thread bends around the joint.
    vec=rest-np.array(c)
    a0=np.arctan2(vec@np.array(y)/.01991,vec@np.array(x)/.02176)
    for j,ids in enumerate(hk._components(ob.data)[2:]):
        a0[ids]=BEAD_ANGLES[j] if j<len(BEAD_ANGLES) else 3.58
    directions=np.outer(np.cos(a0),x)+np.outer(np.sin(a0),y)
    def ease_cord(name,theta,d):
        shift=np.interp(a0,theta,d,period=2*pi)
        return shape(ob,name,directions*shift[:,None]*.001)
    angle=[-.31,.05,.53,1.38,1.75,2.17,2.97,3.58,4.13,4.52,4.86,5.21,5.59]
    can=ease_cord('BOY_overhand',angle,[1.98,.29,-1.25,-.7,-.72,-.97,-1.16,-.72,.19,2.16,3.24,3.35,2.84])
    rim=ease_cord('BOY_underhand',angle,[.85,.45,-.57,-1.02,-.52,-.55,-.27,.76,1.31,1.07,.68,.52,.92])
    end=np.zeros_like(rest)
    dist=np.linalg.norm(rest[start:]-np.array(knot),axis=1)
    end[start:]=np.outer((dist/.014)**1.73,np.array((.0016*x+.0044*y+.0011*n)))
    sway=shape(ob,'BOY_tassel',end)
    track=[(1,.03,0),(30,.11,-.08),(37,-.25,.44),(44,.56,.15),(56,.58,-.1),
           (65,.42,.08),(71,-.49,-.61),(79,.22,-.04),(84,.08,.09),
           (237,.31,.19),(248,.56,-.81),(253,.83,.66),(258,.21,-.87),(265,.79,.73),
           (270,.19,-.78),(277,.84,.13),(290,.36,.07),(311,-.61,-.08),(602,-.58,-.09),
           (614,-.92,-.21),(622,.18,.55),(629,.34,.25),(639,.45,.12),(653,.62,.25),
           (663,.39,.42),(670,.11,.11),(678,.14,.07),(683,-.35,-.67),(688,.8,.67),
           (692,-.66,.48),(697,-.4,.13),(702,.91,-.73),(707,.38,-.22),(715,.8,.37),
           (721,.68,.12)]
    for f,g in B.frames():
        slip.value,roll.value=B.at(track,g)
        can.value,rim.value=B.at([(84,1,0),(236,.41,.20),(537,.36,.33),
                 (611,.37,.38),(617,0,1),(629,0,1),(651,0,.47),(677,0,.85),
                 (682,.64,.57),(686,.41,.34),(689,.57,.01),(693,.53,0),
                 (697,.11,0),(702,.07,0),(711,0,0)],g)
        a,b=B.at(track,g-1.7)
        sway.value=min(1.,.73*b+.64*a)
        for k in (slip,roll,sway,can,rim):k.keyframe_insert('value',frame=f)
    return ob
