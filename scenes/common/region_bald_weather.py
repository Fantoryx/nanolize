"""Small surface fields in material space, transferred to the neutral
head and hand surfaces. Coordinates and relief in millimetres."""
import math
import numpy as np
import bpy, humankit as hk, assets
from region_bald_tailor import attr,feed,source,rgb,scalar
SEED=71822
SS=4.5
E=hk._smooth
gauss=lambda d,w: np.exp(-((d/w)**2))
# Salvo's sun marks, in the same place in both seasons. The arc past
# the forehead runs from 1660 at eye level to 1800 on the crown.
SPOTS=[(-42.7,1700.1,1.56,2.3,.76),(-37.9,1699,.86,1.1,.58),(-54,1722,3.,1.95,.67),
       (-21,1735.3,1.9,2.4,.78),(-17.8,1750.2,2.,1.6,.91),(-8.2,1786,3.9,2.7,.58),
       (22.6,1720,1.8,1.3,.82),(37,1711,3.3,1.9,.66),(41,1714,1.2,1.1,.68),
       (35,1752,2.2,2.8,.89),(6.4,1706,1.7,2.2,.51)]
FOREHEAD=[(1653.,41,.69),(1659,53,.84),(1667,42,.74),(1673,46,.77),(1682.,29,.48)]

class Field:
    def __init__(self,lo,hi,scale=SS):
        self.lo=np.array(lo);self.hi=np.array(hi);self.size=self.hi-self.lo
        self.scale=scale
        w,h=np.round(scale*self.size).astype(int)
        self.p=np.zeros((h,w,4),'f')
        self.W=w;self.H=h
    def rect(self,x1,x2,y1,y2):
        x,y=self.lo
        a,b=max(0,int((x1-x)*self.scale)),min(self.W,math.ceil((x2-x)*self.scale))
        c,d=max(0,int((y1-y)*self.scale)),min(self.H,math.ceil((y2-y)*self.scale))
        if a>=b or c>=d:return None,None,None
        return self.p[c:d,a:b],x+(np.arange(a,b)[None,:]+.5)/self.scale,y+(np.arange(c,d)[:,None]+.5)/self.scale
    def mark(self,x,y,w,h,dye,rough=.17,depth=0,red=0):
        f,u,v=self.rect(x-w*1.65,x+w*1.65,y-h*1.65,y+h*1.65)
        if f is None:return
        d=(u-x)/w;e=(v-y)/h
        a=np.arctan2(d,e)
        r=1+rough*(.67*np.sin(4*a+x)+.51*np.cos(7*a+2.7*y)+.53*np.sin(3*a-y))
        rad=np.hypot(d,e)/r
        s=E(1.44,.44,rad)*(.92+.08*np.sin(2.7*u+np.sin(v*5)))
        f[:,:,0]+=depth*s
        f[:,:,1]+=dye*s
        f[:,:,2]+=red*s
    def line(self,pts,w,amp,tone=0,red=0,vein=0,axis=0,curl=0,lift=0):
        # Sample the stroke with Hermite tangents, tapering the ends.
        inp=np.asarray(pts)
        x,y=inp[:,axis],inp[:,1-axis]
        if x[-1]<x[0]:x=x[::-1];y=y[::-1]
        deriv=np.gradient(y,x)
        ext=max(4*w,1)
        f,u,v=self.rect(inp[:,0].min()-ext,inp[:,0].max()+ext,inp[:,1].min()-ext,inp[:,1].max()+ext)
        if f is None:return
        if axis==1:u,v=v,u
        i=np.clip(np.searchsorted(x,u)-1,0,len(x)-2)
        dx=x[i+1]-x[i]
        t=(u-x[i])/dx
        k=t*t*(3-2*t)
        a=y[i]*(1-k)+y[i+1]*k+t*(1-t)*dx*(deriv[i]*(1-t)-deriv[i+1]*t)
        a+=curl*(.47*np.sin(u*.68+y[0])+.31*np.cos(u*.923+x[0])+.22*np.sin(u*2.63))
        d=(v-a)/np.sqrt(1+((y[i+1]-y[i])/dx)**2)
        fade=min((x[-1]-x[0])*.35,7.)
        fade=E(x[0],x[0]+fade,u)*E(x[-1],x[-1]-fade,u)
        r=gauss(d,w)*fade
        f[:,:,0]+=amp*r
        if lift:f[:,:,0]+=lift*gauss(d-w*1.84,1.42*w)*fade
        f[:,:,1]+=tone*r
        f[:,:,2]+=red*gauss(d,w*2.5)*fade
        f[:,:,3]+=vein*gauss(d,w*.84)*fade
    def apply(self,mesh,name,coords,mask):
        # Seal the RGBA channels into the file so no generated map needs
        # to be rebuilt on the farm. All channels are linear data.
        self.p[:,:,0]=.5+self.p[:,:,0]*.25
        self.p[:,:,2]=.5+self.p[:,:,2]*.5
        im=bpy.data.images.new('BALD_'+name,self.W,self.H,alpha=True)
        im.colorspace_settings.name='Non-Color';im.alpha_mode='CHANNEL_PACKED'
        im.pixels.foreach_set(np.clip(self.p,0,1).ravel());im.update();im.pack()
        coords=np.clip((coords-self.lo)/self.size,.0001,.9999)
        atlas=np.c_[coords,mask].astype('f')
        link='BALD_'+name
        att=mesh.attributes.new(link,'FLOAT_VECTOR','POINT')
        att.data.foreach_set('vector',atlas.ravel())
        return im,link

def headfield(body):
    m=body.data
    f=Field((-104,1490),(104,1950))
    rng=np.random.default_rng(SEED)
    X,Y,Z=hk._np_co(m).T*1000
    x=X*(1+.22*(X/72.)**4)
    z=np.where(Z<1660,Z,1660.+94.*np.arctan2(Z-1660,-Y-50))
    gate=E(1504,1532,Z)*E(77,68,np.abs(X))
    gate*=np.maximum(E(-66,-116,Y),E(1663,1716,Z))
    # Weathering and fine broken pigmentation, denser at the temples
    # and the high portion of the cheek.
    for k in range(740):
        a=rng.uniform(-78,78);b=rng.uniform(1541,1820)
        if abs(a)<32 and b<1645:continue
        r=.24+min(2.77,rng.exponential(.46))
        f.mark(a,b,r,r*rng.uniform(.52,1.2),rng.uniform(.125,.54))
    for spot in SPOTS:f.mark(*spot)
    for a,b,w,h,amp in [(-48,1603,1.55,1.87,.84),(63,1648,2.21,1.76,.69),(61,1646,.95,.85,.55),
                        (55,1592,1.6,1.24,.7),(62.6,1588,1.,.78,.67),(-63,1645,2.,2.,.68)]:
        f.mark(a,b,w,h,amp,.21,.09,.054)
    for i,(b,w,d) in enumerate(FOREHEAD):
        path=[]
        for u in np.linspace(-w,w,19):
            a=u+[-.6,3,-4,5.2,9][i]
            path.append((a,b+math.cos(.117*a+i*1.09)*1.37-(.0006+.00045*i)*u*u+.44*math.sin(a*.169+i)+rng.normal(0,.315)))
        f.line(path,.61+.16*(i%2),-.385*d,.364*d,.087,curl=.24,lift=.21*d)
        f.line([(a,b+1.8) for a,b in path[2:-4]],.37,-.078*d,.149*d,curl=.24)
    for side in (-1,1):
        # Nasolabial fold curves around the side of the moustache.
        path=[(19,1597),(19.4,1591),(22,1584),(29,1577),(33.3,1571),
              (36,1565),(37,1558),(36,1552),(37,1548)]
        path=[(side*a+(1.2 if side>0 else 0),b) for a,b in path]
        f.line(path,1.31,-1.,.65,.23,axis=1,curl=.24,lift=.55 if side>0 else .22)
        f.line([(a+side*1.25,b+.2) for a,b in path],2.96,-.44,.14,.07,axis=1,lift=.32)
        f.line([(a+side*2.13,b+.6) for a,b in path[2:]],.39,-.24,.29,axis=1,curl=.12)
        f.line([(side*29,1559),(side*31,1553),(side*32.1,1544),(side*30,1536)],.85,-.51,.38,.16,axis=1,lift=.16)
        f.line([(side*31,1552),(side*36,1548),(side*39.5,1542)],.56,-.23,.31,.21,axis=1,lift=.12)
        # Two vertical furrows above the nose and the fan outwards from each eye.
        for j in (0,1):
            path=[(side*(4+j*3.7+h),1640+v) for v,h in [(0,.1),(6,0),(12,.73),(17,3.71),(24,5.32+j*1.45)]]
            # One glabella fold on each side, with much shorter branches.
            if j:
                path=path[:3] if side>0 else path[1:4]
            path=[(x+.71*math.sin(.14*z+side),z+1.84*side+j*1.2) for x,z in path]
            f.line(path,1.11-.58*j,-.24+j*.14,.16-j*.064,.083,axis=1,curl=.31,lift=.151-.092*j)
        for j,q in enumerate([.25,.10,-.08,-.27,-.41,-.59,-.81]):
            path=[(side*(43+l+j*.83),1630.4+l*q-1.3*math.sin(.17*l+j)+rng.normal(0,.23)-j*.46) for l in np.linspace(0,18+rng.uniform(0,10),10)]
            f.line(path,.4+.22*(j%2),-.25-.08*(j%2),.32,.12,curl=.18,lift=.17)
        for j in range(3):
            path=[(a*side,b-j*(1.72+.083*(a-17))) for a,b in [(16,1627),(22,1623),(28,1621),(34,1620.5),(41,1622.5),(48,1626)]]
            f.line(path,.61+.23*j,-.23-.15*j,.22+.13*j,.15,curl=.12,lift=.25)
        f.mark(side*49,1602,18,12,.03,.08,0,.52)
        f.mark(side*30,1621,14,5.8,.18,.065,0,-.23)
        f.mark(side*16,1628,5,4,.13,.052,0,.48)
        f.mark(side*42,1629,6.1,4,.19,.12,0,.39)
    f.mark(0,1589,11,9,.046,.022,0,.52)
    return f.apply(m,'Sun and smile',np.c_[x,z],gate)

def neckfield(body):
    """The skin below the jaw folds away from the chin as he bends."""
    m=body.data
    X,Y,Z=hk._np_co(m).T*1000
    uv=np.arctan2(X,-Y-22)*61.
    wt=E(1402,1450,Z)*E(1567,1522,Z)*E(44,-7,Y)*E(104,76,np.abs(X))
    f=Field((-194,1400),(194,1580),3.5)
    rng=np.random.default_rng(7360)
    for i in range(430):
        w=min(rng.exponential(.59),2.35)+.22
        f.mark(rng.uniform(-131,131),rng.uniform(1448,1555),w,w*rng.uniform(.57,1.18),rng.uniform(.119,.57))
    for j,(z0,wid) in enumerate([(1454,86),(1476,108),(1498,83),(1507,121),(1511,110)]):
        path=[]
        for u in np.linspace(-wid,wid,31):
            a=abs(u)
            v=z0+.00175*a*a+.054*u+2.6*math.sin(.076*u+j+.5)+rng.normal(0.,.56)
            path.append((u,v))
        k=rng.uniform(.55,.99)
        f.line(path,k,-.24,.16,.065,curl=.33,lift=.09)
        f.line(path[4:-6],3*k,-.21,.06,.06,curl=.37,lift=.24)
    for side in (-1,1):
        for j in range(15):
            u=side*rng.uniform(33,94)
            v=rng.uniform(1477,1550)
            path=[(u+x,v-.14*side*x-1.23*math.sin(.15*x+v)) for x in np.arange(-10,12,3)]
            f.line(path,.48,-.17,.14,.026,curl=.35,lift=.05)
    return f.apply(m,'Jaw and neck',np.c_[uv,Z],wt)

def age_shape(body,amount=.001):
    """Hollows and ridges modelled on the actual jaw, nose and temple.
    These are additive offsets, retaining the full set of facial actions."""
    m=body.data
    neutral=hk._np_co(m)
    X,Y,Z=neutral.T*1000
    x=np.abs(X)
    g=E(-79,-128,Y)*E(1514,1528,Z)
    def lobe(u,v,w,h):
        return gauss(x-u,w)*gauss(Z-v,h)
    # Upper cheek pad, lower cheek and a second softer pad by the jaw.
    fld=np.interp(Z,[1542,1556,1567,1575,1583,1592],[33,35,34,29,22,18])
    t=E(1541,1555,Z)*E(1598,1589,Z)
    furrow=t*(2.25*gauss(x-fld,3.37)-1.95*gauss(x-fld-6.3,6.45))
    glabella=(1.6*gauss(x-4.35,2.3)-.4)*gauss(Z-1647,11)
    cheek=2.5*lobe(45,1599,17,14)+3.4*lobe(43,1544,15,18)
    eye=1.85*lobe(33,1618.6,11.5,3.9)-1.*lobe(31,1614,13,2.4)
    tip=lobe(0,1584,14,14)*E(-146,-167,Y)
    crow=lobe(0,1650,55,15)
    ear=E(65,78,x)*gauss(Y+45,24)*gauss(Z-1587,41)
    amt=2.6*gauss(Z-1548,19)*E(27,58,x)*E(68,55,x)
    dz=(-1.32*lobe(43,1544,14,19)-1.*lobe(42,1572,15,9)+tip*1.6)*g-1.9*ear
    dx=(amt+1.76*tip*E(0,5,x)+.25*crow)*np.sign(X)*g+1.84*np.sign(X)*ear
    dy=(furrow+glabella-cheek-eye+4.3*tip-1.25*crow)*g
    # Slack skin below the chin, over two flexors converging just
    # above the breastbone. Leave the shirt neckline on its own pattern.
    vf=E(-52,-95,Y)*E(1417,1460,Z)*E(1530,1504,Z)
    tend=gauss(x-(Z-1408)*.36-10,9.7)
    throat=gauss(Z-1479,14)*gauss(x,15)
    fold=gauss(Z-1503+x*.29,4.7)*gauss(x,47)
    dy+=vf*(-3.05*tend-2.92*throat+2.1*fold)
    n=np.empty(len(X)*3,'f')
    m.vertex_normals.foreach_get('vector',n)
    # The softer lobe below the antitragus rounds back behind the jaw.
    ear_pad=ear*(1.82*gauss(Z-1586.,6.78)-.65*gauss(Z-1596.2,4.))
    ear_pad+=gauss(Z-1603,9.)*gauss(Y+49,8.)*E(73,80,x)*.56
    fold=E(1466,1498,Z)*E(1553,1525,Z)*E(82,61,x)
    throat=gauss(x-54.,12.4)*gauss(Y+32+(Z-1505)*.41,14.5)*3.18
    dx+=fold*throat*np.sign(X)
    # Give the back of the jaw its turn in towards the neck. Relief
    # over the mastoid falls into the groove behind the jaw as he looks down.
    angle=gauss(Z-1543.,16.)*gauss(Y+70,16.)*E(42.,61.,x)
    tendon=gauss(Z-1542.,28.)*gauss(Y+38+.52*(1542.-Z),12.5)*E(38.,58.,x)*E(76.,66.,x)
    dx+=(-1.84*angle+4.34*tendon)*np.sign(X)
    dz-=.71*angle+1.21*ear_pad
    aged=neutral+(np.stack((dx,dy,dz),1)+n.reshape(-1,3)*ear_pad[:,None])*amount
    key=body.shape_key_add(name='BALD_Jowls',from_mix=False)
    key.data.foreach_set('co',aged.astype('f').ravel())
    key.value=1.
    # With the smile the pad below each eye rises towards the orbital rim.
    # Compress the cheek over the fold and draw the corner of the mouth
    # back. A small asymmetry is strongest on the side nearest the child.
    laugh=body.shape_key_add(name='BALD_Cheeks lift',from_mix=False)
    sweet=(1.+.14*np.sign(X))*g
    lift=lobe(41,1594,17.5,16.)
    corner=lobe(30,1564,10.,11.)
    trough=lobe(41,1614,16.,5.)
    dz=(2.24*lift+1.5*corner+.63*trough)*sweet
    dx=(1.44*lift+1.6*corner-.46*trough)*sweet*np.sign(X)
    dy=(-2.11*lift+.87*corner-.95*trough+.58*furrow)*sweet
    pos=neutral+.001*np.stack((dx,dy,dz),1)
    laugh.data.foreach_set('co',pos.astype('f').ravel())
    import base as B
    from region_bald_act import FACE_C, FACE_D
    track=FACE_C if B.STATE=='C' else FACE_D
    for f,frame in B.frames():
        laugh.value=B.at(track,frame+1)[0]
        laugh.keyframe_insert('value',frame=f)


def add_weather(body,maps):
    m=body.data.materials[0]
    nt=m.node_tree;p=hk._principled(m);N=nt.nodes
    op=lambda mode,*a,**kw: assets._math(nt,mode,*a,**kw)
    mix=lambda mode,*a:assets._mix(nt,mode,*a)
    rest=attr(nt,'rest_position','Vector')
    noise=lambda s,d=3:assets._noise(nt,rest,s,d).outputs[0]
    col=p.inputs['Base Color']
    bump=p.inputs['Normal']
    rough=p.inputs['Roughness']
    cc=source(col);normal=source(bump);r=source(rough)
    topo=noise(149)
    fine=noise(790)
    # The stock map includes dark stubble. Replace the tone in the
    # receded zone, retaining relief, sheen and variation in blood supply.
    Z=hk._np_co(body.data)[:,2]
    Y=hk._np_co(body.data)[:,1]
    scalar(body.data,'BALD_crown',E(1.684,1.725,Z)*.91)
    bald=attr(nt,'BALD_crown')
    scalp=mix('MIX',op('MULTIPLY_ADD',noise(56),1.7,c=-.4,clamp=True),rgb('AF6E4B'),rgb('CA9473'))
    scalp=mix('MULTIPLY',topo,scalp,(.79,.75,.69))
    cc=mix('MIX',bald,cc,scalp)
    for im,name in maps:
        uv=attr(nt,name,'Vector')
        fac=N.new('ShaderNodeSeparateXYZ');feed(nt,fac.inputs[0],uv)
        w=fac.outputs[2]
        tex=N.new('ShaderNodeTexImage');tex.image=im
        tex.extension='EXTEND';tex.interpolation='Cubic';feed(nt,tex.inputs[0],uv)
        sep=N.new('ShaderNodeSeparateColor');feed(nt,sep.inputs[0],tex.outputs[0])
        h=op('MULTIPLY',w,op('SUBTRACT',sep.outputs[0],.5))
        bruise=op('MULTIPLY',w,op('MULTIPLY_ADD',sep.outputs[2],2.,c=-1.))
        dye=op('MULTIPLY',w,sep.outputs[1])
        vein=op('MULTIPLY',w,tex.outputs['Alpha'])
        cc=mix('MULTIPLY',dye,cc,(.445,.27,.21))
        cc=mix('MULTIPLY',op('MAXIMUM',0.,bruise),cc,(1.,.65,.58))
        cc=mix('MULTIPLY',op('MAXIMUM',0.,op('MULTIPLY',bruise,-1.)),cc,(.66,.75,1.06))
        cc=mix('MULTIPLY',vein,cc,(.58,.924,1.14))
        b=N.new('ShaderNodeBump');b.inputs['Distance'].default_value=.004
        b.inputs['Strength'].default_value=.86
        feed(nt,b.inputs['Height'],h);feed(nt,b.inputs['Normal'],normal);normal=b.outputs[0]
    cc=mix('MULTIPLY',op('MULTIPLY_ADD',topo,1.47,c=-.2),cc,(.91,.823,.782))
    cc=mix('MULTIPLY',op('MULTIPLY_ADD',fine,1.51,c=-.27),cc,(1.12,1.16,1.135))
    # Keep some of the cooler tone of weathered olive skin in shade.
    neutral=N.new('ShaderNodeHueSaturation')
    neutral.inputs['Saturation'].default_value=.948
    neutral.inputs['Value'].default_value=1.013
    feed(nt,neutral.inputs['Color'],cc);cc=neutral.outputs[0]
    r=op('MULTIPLY_ADD',op('SUBTRACT',topo,.48),.27,c=r)
    r=op('SUBTRACT',r,op('MULTIPLY',bald,.075))
    feed(nt,col,cc);feed(nt,bump,normal);feed(nt,rough,r)
    # Thin skin over the jaw and the soft lobes transmits more
    # long wavelengths than the heavier skin on the hands.
    X=hk._np_co(body.data)[:,0]
    side=E(.04,.076,np.abs(X))*E(1.465,1.53,Z)*E(1.648,1.606,Z)
    scalar(body.data,'BALD_translucency',side)
    f=attr(nt,'BALD_translucency')
    dist=p.inputs['Subsurface Scale']
    feed(nt,dist,op('MULTIPLY',source(dist),op('MULTIPLY_ADD',f,.41,c=1.)))
    feed(nt,p.inputs['Subsurface Weight'],op('MULTIPLY_ADD',f,.158,c=.82))
    p.inputs['Specular IOR Level'].default_value=.54
    p.inputs['IOR'].default_value=1.43

def weather(arm,parts):
    body=parts['body']
    age_shape(body)
    face=headfield(body)
    import region_bald_hands as hands
    add_weather(body,[face,neckfield(body)]+hands.detail(arm,body))
    eye=parts['eyes'].data.materials[0]
    for n in eye.node_tree.nodes:
        if n.type=='HUE_SAT':
            n.inputs['Value'].default_value=1.082
            n.inputs['Saturation'].default_value=.86
        if n.type=='MAP_RANGE':n.inputs['To Max'].default_value=.655
    shell=hk._principled(parts['eyes'].data.materials[1])
    shell.inputs['Specular IOR Level'].default_value=.86
    shell.inputs['Roughness'].default_value=.021
