"""Nile flood, the Horizon of Khufu. Metres, east/north, Z up.

One dielectric interface. Surface coordinates, the banks' submerged slope
and all moving disturbances share the survey in base. Data textures contain
computed physical fields and are packed at build time.

For the look pass, the exposed grain of the glint lives in breeze(), the
shelter map in wind_chart(), and colour through the water in interface().
The air-cell and toe impulse images hold scalar masks. The wind, swell,
channel and backwash groups contain signed optical slopes. Wash, skiff trains and wading waves
are displacements of the same mesh. All timing survives --disable-autoexec.
"""
from os import environ as _film_env
import math
from pathlib import Path
import numpy as np
import bpy
import base as B

Z = B.WATER_Z
SEED = 18650215
IOR = 1.333
# Wind fetches. Centre east, north, cross / along radii and shear.
CATSPAWS = (
    (291,-65, 42,28,-.34), (348,-159,73,32,.40),
    (228,-217,24,19,.64), (256,-228,39,12,-.66),
    (235,-251,11,15,-.36), (241,-262,20,8,.47),
    (252,-279,22,10,-.99), (259,-295,10,13,-.21),
    (266.4,-314.0,7.15,9.4,-.27), (290,-303,9,12,-.23),
    (248,-330,17,5,.58), (270,-337,5,6,-.38))
SHELTER = ((201,-320,35,53,-.25),(214,-373,49,59,-.08),
           (251,-360,25,44,-.37),(280,-355,12,32,-.25),
           (311,-290,25,50,-.13))
# Shoal crests elongated with the current. Keep the 0.66 m keel clear.
# Each carries a small, fluted trailing tongue.
BARS = ((213,-252,8,26,.24,.75), (232,-274,11,35,.37,.86),
        (282,-282,8,34,-.26,.72), (249,-301,10,24,-.10,.99),
        (264,-321,8,27,.27,1.15), (272.5,-338,10,24,.10,1.15),
        (249,-349,11,24,-.52,.70))
HOLLOWS = ((224,-278,6,14,-.51), (259,-330,4,18,.31),(248,-338,4,13,-.40))
PLUMES = ((207,-264,11,24,-.38), (224,-292,12,20,-.24),
          (196,-314,15,31,-.16), (307,-277,14,38,.30),
          (276,-345,9,29,.31), (267,-370,11,25,-.21))
WEED = ((210,-247,4,24,.13), (225,-273,3,17,-.21), (219,-295,5,15,.35),
        (249,-282,2,12,.37), (264,-326,3,23,.36), (278,-337,5,12,-.2),
        (254,-340,3,14,-.45), (263,-356,5,18,.01))
# width, median crest spacing, bearing, spread (degrees), strength
BANDS = ((47.,1.13,171.,29.,.26),(13.7,.32,210.,39.,.50),
         (5.6,.145,151.,38.,.61),(2.1,.06,193.,48.,.45))
LONG_SWELL = ((32.7,1.34,177.,21.,.00108),(14.61,.46,141.,13.,.00217))
# Wind waves on the broad open fetch have a much longer scale than the
# capillaries in the lee. The second group refracts into the island channel.
CHANNEL = ((109.,3.03,181.,13.,.0179),(64.,1.49,151.,19.,.0128),
           (22.,.71,207.,26.,.0078))
# A short cross-ripple where moving water crosses the wading shelf.
BACKWASH = ((10.83,.275,117.,23.,.025),(4.1,.104,84.,19.,.032))
# Slack water behind the two projecting spits. Film collects there and
# suppresses high frequencies first. Coordinates stay in river space.
BACKWATERS = ((218.,-365.,9.6,22.,-.12),(201.,-390.,9.,19.,.04),
              (231.,-372.,11.7,21.,.25),(202.,-345.,9.,14.,.19))
FETCHES = ((254.,-387.,25.,56.,.02),(224.,-422.,46.,49.,-.14),
           (288.,-461.,46.,61.,-.7),(228.,-321.,24.,27.,.27),
           (244.,-348.,14.,34.,.12),(215.,-301.,16.,23.,-.29),
           (296.,-546.,74.,78.,.5),(215.,-248.,17.,52.,.19))
WAVE_SIZE = 384
SEDIMENT = .105
ASYMMETRY = .445

# Root x, y, along-channel length, width, number of root clumps. These sit on
# the serrated flank of a shoal, not the trough immediately behind it.
TANGLES=((215.2,-260.2,4.5,1.65,16), (229.3,-273.2,6.2,1.7,18),
         (243.7,-286.2,3.7,1.25,11),(254.7,-300.5,3.2,1.36,18),
         (264.8,-314.3,3.8,1.24,19),(268.1,-324.5,5.1,1.64,27),
         (271.8,-336.,6.7,2.05,14))
LEAF_STEPS=7

# Current sweeping small clouds away from each eroding bank. A long, ragged
# wedge thins to a film at the edge. The brown stain remains on the bed.
SILT_STEPS=19
SILT_SIDES=10
SILT_DENSITY=.286

# A few centimetres of leaf here and there, drawn into lines by the current.
# East, north at time of first contact, length of drift line, count.
RAFTS=((255.1,-297.8,1.85,9),(257.3,-302.7,1.9,7),
       (273.7,-318.2,2.67,14),(265.1,-318.65,2.42,13),
       (267.21,-322.0,1.87,6),(274.4,-343.1,3.47,15),
       (269.7,-351.,2.13,10),(263.1,-355.5,2.88,9),
       (211.04,-365.2,3.2,14))
# A few lines of pith, split reeds and chaff caught by the point. Keep the
# middle of the channel clear. Local secondary currents turn at the point.
WRACK=((195.97,-380.32,1.43,11),(197.66,-377.82,1.62,17),
       (201.9,-374.26,2.59,23),(205.81,-372.81,1.48,8),
       (206.25,-368.41,2.37,20),(206.07,-365.89,2.18,10),
       (210.64,-374.90,1.33,7),(215.05,-378.56,2.02,4),
       (221.8,-346.22,1.93,10),(230.32,-361.18,1.59,8))
REED_STEPS=6

WAKE_SPACING = 2.50
HALF_ANGLE = math.asin(1/3)
CRESTLETS = ((.54,-1,.12),(.81,1,.18),(1.40,1,.23),(1.71,-1,.10),
             (2.12,1,.20),(2.72,-1,.47),(3.51,1,.43),(4.66,-1,.42),(6.74,1,.37))
SLICK_BREAKS = ((.15,-7.65,.46,.62,.25),(-.32,-9.45,1.07,.86,-.33),
                (.33,-13.46,1.36,.76,.80),(.05,-17.61,.98,1.66,-.31))
FIRST, LAST = -2, B.FRAMES+3

# ~8 cm edge length, with 6-9 edges per gravity wave near the five
# shoulders. Fine ripples and the much smaller toe waves are optical normals.
WADE_GRID=(198,276)
TOE_DURATION=2.32
TOE_RADIUS=.77

DROPS_PER_TOUCH=(26,21,28,19,27,24)

# Material coefficients and resolution of the moving lattices.
ABSORPTION_RGB = (.178,.567,.611)
SILT_RGB = (.731,.959,.802)
BEER_DENSITY = .987
SKIFF_GRID = (42,65)
HULL_STEPS = (.045,.080,.17,.09)
BOW_ROWS = 92
SPRAY_FRAMES = 14
TOE_SAMPLES = (320,256)
WIND_SAMPLES = (768,896)
AIR_SIZE = 512
AIR_CELLS = 5200
AIR_EXTENT = 1.42


# ---- Geometry and node helpers ------------------------------------------------
def linear(action,name):
    """Set the interpolation for a translating mesh or a sampled movement."""
    action.name='RIVER_'+name
    for fc in action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation='LINEAR'


def smooth(x,a=0.,b=1.):
    q=np.clip((x-a)/(b-a),0,1)
    return q*q*(3.-2.*q)


def lobe(x,y,shape):
    cx,cy,rx,ry,k=shape
    return np.exp(-((x-cx-(y-cy)*k)/rx)**2-((y-cy)/ry)**2)


def peak(x,y,spots):
    a=0.
    for shape in spots:
        a=np.maximum(a,lobe(x,y,shape))
    return a


def grid(name,coll,xs,ys,z):
    """Connected bed on rectilinear cuts with uneven spacing."""
    nx,ny=len(xs),len(ys)
    n=nx*ny
    x,y=np.meshgrid(xs,ys)
    p=np.stack((x.ravel(),y.ravel(),np.broadcast_to(z,x.shape).ravel()),axis=-1)
    i=np.arange(n).reshape(ny,nx)[:-1,:-1].ravel()
    q=(i[:,None]+np.array([0,1,nx+1,nx])).tolist()
    verts=p.tolist()
    me=bpy.data.meshes.new('RIVER_'+name)
    me.from_pydata(verts,[],q)
    me.update()
    ob=bpy.data.objects.new(me.name,me)
    coll.objects.link(ob)
    return ob


def attr(obj,name,data):
    me=obj.data
    a=me.attributes.new('RIVER_'+name,'FLOAT','POINT')
    v=np.zeros(len(me.vertices),np.float32)
    v[:data.size]=data.ravel()
    a.data.foreach_set('value',v)


def packed(name,r,g,b):
    """Bind the sampled field to the blend. RGB data, independent of the film grade."""
    h,w=r.shape
    im=bpy.data.images.new('RIVER_'+name,width=w,height=h,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    ar=np.ones((h,w,4),np.float32)
    ar[:,:,0]=r
    ar[:,:,1]=g
    ar[:,:,2]=b
    im.pixels.foreach_set(np.clip(ar,0.,1.).ravel())
    im.update()
    im.pack()
    return im


class Graph:
    def __init__(self,name):
        m=self.mat=bpy.data.materials.new('RIVER_'+name)
        m.use_nodes=True
        self.nt=m.node_tree
        self.nt.nodes.clear()
        self.out=self.node('OutputMaterial')
        self.geo=self.node('NewGeometry').outputs
        self.p=self.geo['Position']

    def node(self,kind,*args,**props):
        n=self.nt.nodes.new('ShaderNode'+kind)
        for key,value in props.items(): setattr(n,key,value)
        for i,v in enumerate(args):
            if v is not None:self.put(n.inputs[i],v)
        return n

    def put(self,target,value):
        if isinstance(value,bpy.types.NodeSocket):self.nt.links.new(value,target)
        elif target.type=='RGBA' and len(value)==3: target.default_value=(*value,1.)
        else:target.default_value=value

    def math(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]
    def add(self,x,y):return self.math('ADD',x,y)
    def mul(self,x,y):return self.math('MULTIPLY',x,y)
    def mad(self,x,y,z):return self.math('MULTIPLY_ADD',x,y,z)
    def vec(self,op,*args):
        return self.node('VectorMath',*args,operation=op).outputs[1 if op in ('LENGTH','DOT_PRODUCT','DISTANCE') else 0]
    def scale(self,v,s):return self.vec('SCALE',v,None,None,s)
    def sum(self,*vs):
        ans=vs[0]
        for v in vs[1:]:ans=self.vec('ADD',ans,v)
        return ans
    def xyz(self,*args):return self.node('CombineXYZ',*args).outputs[0]
    def sep(self,v):return self.node('SeparateXYZ',v).outputs
    def read(self,name):
        return self.node('Attribute',attribute_name='RIVER_'+name).outputs['Fac']
    def ramp(self,x,a,b,lo=0.,hi=1.):
        return self.node('MapRange',x,a,b,lo,hi,clamp=True,interpolation_type='SMOOTHSTEP').outputs[0]
    def mix(self,f,a,b,op='MIX'):
        return self.node('MixRGB',f,a,b,blend_type=op).outputs[0]
    def noise(self,v,s,d=2):
        return self.node('TexNoise',v,None,s,d,.53).outputs['Fac']
    def image(self,im,v,extend='REPEAT'):
        return self.node('TexImage',v,image=im,extension=extend,interpolation='Linear').outputs['Color']
    def clock(self):
        s=self.node('Value',label='Elapsed seconds').outputs[0]
        for f in (FIRST,LAST):
            s.default_value=B.sec(f)
            s.keyframe_insert(data_path='default_value',frame=f)
        linear(self.nt.animation_data.action,self.mat.name[6:]+' drift')
        return s

    def arrange(self):
        # Arrange from dependencies to output to leave the node tree editable.
        ns=self.nt.nodes
        levels={self.out:0}
        for _ in range(len(ns)):
            done=True
            for link in self.nt.links:
                if link.to_node in levels and levels.get(link.from_node,-1)<=levels[link.to_node]:
                    levels[link.from_node]=1+levels[link.to_node]
                    done=False
            if done:break
        used={}
        for n in ns:
            k=levels.get(n,0)
            n.location=(500-290*k,350-used.get(k,0))
            used[k]=used.get(k,0)+(480 if n.type in ('TEX_NOISE','TEX_IMAGE','NEW_GEOMETRY','LIGHT_PATH') else 315)
    def finish(self,obj):
        self.arrange()
        obj.data.materials.append(self.mat)


# ---- Sediment, vegetation and currents ---------------------------------------
def shoals(x,y):
    """Major bed forms are in the mesh. A surveyed wading path overrides the sand."""
    z=np.array([B.bed_z(xx,yy) for xx,yy in zip(x.flat,y.flat)]).reshape(x.shape)
    bare=1.-smooth(z,Z-1.66,Z-1.6)
    xx=x+.59*np.sin(x*.33+y*.31)+.58*np.sin(y*.63-.197*x)
    yy=y+1.45*np.sin(.22*x+.18*y)
    dunes=0.
    for cx,cy,w,h,k,rise in BARS:
        t=(yy-cy)/h
        u=(xx-cx-k*(yy-cy)-.24*w*np.sin(5*t))/w
        a=u*(1+.52*t*t)
        ripple=.94+.06*np.cos(18.*a-2.7*t)
        height=rise*np.exp(-a*a-t*t)*ripple
        dunes=np.maximum(dunes,height)
    pits=peak(xx,yy,HOLLOWS)
    z+=bare*(dunes-.32*pits)
    # Stay outside the vessel envelope throughout the shot.
    cx,cy,_=B.BOAT_AT_PASS
    rx,ry,_=B.bearing(B.BOAT_AZ+90)
    beam=np.abs((x-cx)*rx+(y-cy)*ry)
    z=np.minimum(z,Z-1.12+.91*smooth(beam,2.5,6.5))
    # Exposed ochre and gravel on the shallow, trampled reach. Use a
    # separate material attribute so hooves still meet the surveyed bed.
    wade=peak(xx,yy,((202.,-388.,11.,18.,.12),(210.,-372.,7.,16.,.13),
                     (204.,-350.,19.,36.,-.12),(219.,-288.,6.,27.,.11)))
    dunes=np.maximum(dunes,.46*wade)
    # Ribs of lighter alluvium in the shallows. Restrict the colour
    # variation to the bed and let absorption govern its visibility.
    clay=peak(xx,yy,((213.,-368.,3.1,16.,-.35),(218.4,-355.,2.5,18.,-.25),
                     (219.6,-377.,3.8,14.,-.16),(213.3,-390.,2.8,8.,-.39)))
    dunes=np.maximum(dunes,.58*clay)
    stain=peak(xx,yy,PLUMES)
    weed=peak(xx,yy,WEED)
    return z,dunes,weed,stain


# ---- Vegetation, just below the surface --------------------------------------
def drowned_grass(coll,xs,ys,z):
    def root_z(x,y):
        i=np.searchsorted(xs,x)-1
        j=np.searchsorted(ys,y)-1
        u=(x-xs[i])/(xs[i+1]-xs[i])
        v=(y-ys[j])/(ys[j+1]-ys[j])
        # Use the same triangular decomposition as the bed, with a little burial.
        l=z[j,i]; r=z[j,i+1]; f=z[j+1,i]; h=z[j+1,i+1]
        return min(l+u*(r-l)+v*(h-r) if u>v else l+v*(f-l)+u*(h-f),
                   l+u*(r-l)+v*(f-l) if u+v<1 else h+(1-u)*(f-h)+(1-v)*(r-h))-.016
    g=Graph('Ribbon grass')
    hue=g.geo['Random Per Island']
    c=g.mix(hue,(.026,.061,.018),(.144,.173,.044))
    c=g.mix(g.ramp(hue,.88,.995),c,(.32,.211,.072))
    g.put(g.out.inputs['Surface'],g.node('BsdfDiffuse',c,.44).outputs[0])
    rng=np.random.default_rng(SEED+101)
    u=rng.uniform
    for patch,(cx,cy,long,wide,count) in enumerate(TANGLES):
        pts=[]; faces=[]; swing=[]
        for _ in range(count):
            k=u(-.5,.5)
            x0=cx+wide*(u(-.22,.22)+.22*math.sin(k*6.))
            y0=cy+k*long
            a0=u(-.5,.5)
            base_length=u(.29,.74)
            for blade in range(rng.integers(6,14)):
                x=x0+u(-.057,.057)
                y=y0+u(-.067,.067)
                zn=root_z(x,y)
                h=min((Z-zn)*.85,base_length*u(.45,1.03))
                lean=u(.43,.81)
                yaw=a0+u(-1.24,1.24)
                phi=u(0,6.28)
                w=u(.005,.018)
                curr=u(.21,.65)
                for j in range(LEAF_STEPS+1):
                    q=j/LEAF_STEPS
                    a=yaw*(1.-q*.66)+.2*math.sin(phi+4.*q)
                    dx=h*lean*q*math.sin(a)
                    dy=h*(lean*q*math.cos(a)+curr*q*q)
                    dz=h*(q-lean*.61*q*q+.051*q*math.sin(5.*q+phi))
                    v=1.-.86*q**4
                    turn=yaw+q*1.86*math.cos(phi)+.3*q*math.sin(8*q+phi)
                    dd=v*w*math.cos(turn)
                    ee=v*w*math.sin(turn)
                    i=len(pts)
                    for sign in (-1.,1.):
                        pts.append((x+dx+dd*sign,y+dy-ee*sign,zn+dz+.66*sign*ee*q))
                        swing.append((q*q*h*(.045+.052*math.sin(phi)),.054*q*q*h,.018*math.cos(phi)*q*h))
                    if j:faces.append((i-2,i-1,i+1,i))
        me=bpy.data.meshes.new('RIVER_Weed %02d'%patch)
        me.from_pydata(pts,[],faces)
        me.update()
        me.materials.append(g.mat)
        ob=bpy.data.objects.new(me.name,me)
        coll.objects.link(ob)
        ob.shape_key_add(name='RIVER_Rooted')
        key=ob.shape_key_add(name='RIVER_Flow')
        me.shape_keys.name='RIVER_Sway %02d'%patch
        key.slider_min=-1.
        key.data.foreach_set('co',np.asarray(np.add(pts,swing),np.float32).ravel())
        for frame in range(-36,B.FRAMES+62,31):
            key.value=u(-1.,1.)
            key.keyframe_insert(data_path='value',frame=frame)
        me.shape_keys.animation_data.action.name='RIVER_Reed current %02d'%patch
    g.arrange()


def suspension(coll):
    g=Graph('Suspended loam')
    g.mat.cycles.homogeneous_volume=True
    cloud=g.node('VolumeScatter',(.852,.727,.481),SILT_DENSITY,.34)
    g.put(g.out.inputs['Volume'],cloud.outputs[0])
    g.arrange()
    rng=np.random.default_rng(SEED+516)
    u=rng.uniform
    for i,(x,y,w,h,k) in enumerate(PLUMES):
        for j in range(2):
            verts=[]; faces=[]
            p0=u(-3.14,3.14)
            p1=u(-3.14,3.14)
            branch=(-1 if i%2 else 1)*j
            top=u(.26,.52)
            sign=(-1 if i<3 else 1)
            for n in range(SILT_STEPS):
                a=n/(SILT_STEPS-1)
                q=a*2.-1.
                l=h*(q*(.86-.24*j)+.27*j)
                v=y+l
                shape=(.54*q*q-.34*math.cos(1.4*q+.48)) * sign
                bend=.22*math.sin(p0+6*a)+.060*math.cos(p1+22*a)+.058*math.cos(37*a+p0)
                cx=x+l*k+w*(bend+shape+.45*branch)
                rad=(.025+math.sin(math.pi*a))**.77
                rx=w*rad*(.58-.29*j)*(.59+.22*q+.16*math.cos(21*a+p0)+u(-.085,.085))
                rx=max(rx,w*rad*.108)
                z=Z-.6-.05*math.sin(15.*a+p1)
                rz=top*rad*(.95-.24*j)*u(.7,1.)
                for m in range(SILT_SIDES):
                    # Winding on the section goes from x to z, normal -y.
                    ang=math.tau*m/SILT_SIDES
                    co,si=math.cos(ang),math.sin(ang)
                    xx=cx+rx*co
                    zz=z+rz*(si*(1.-.38*co**2)+co*.10)
                    verts.append((xx,v,zz))
                    if n:
                        r=n*SILT_SIDES
                        p=(m+1)%SILT_SIDES
                        faces.append((r-SILT_SIDES+p,r-SILT_SIDES+m,r+m,r+p))
            end=SILT_SIDES*(SILT_STEPS-1)
            faces.extend([tuple(range(SILT_SIDES)),tuple(reversed(range(end,end+SILT_SIDES)))])
            me=bpy.data.meshes.new('RIVER_Plume %02d.%d'%(i,j))
            me.from_pydata(verts,[],faces)
            me.update()
            me.materials.append(g.mat)
            ob=bpy.data.objects.new(me.name,me)
            coll.objects.link(ob)
            for f in (FIRST,LAST):
                # Eddy centres drift more slowly than the individual particles.
                ob.location=B.scaled(B.CURRENT,(B.sec(f)-21.)*(.41+.29*j))
                ob.keyframe_insert(data_path='location',frame=f)
            linear(ob.animation_data.action,'Mud drift %02d.%d'%(i,j))


def hoof_silt(coll):
    """A fan of bottom mud behind each crossing. The cloud grows away
    from the forefeet along the track relative to the current. Close the
    whole section below the troughs. The sand bed itself stays surveyed."""
    g=Graph('Resuspended marl')
    g.mat.cycles.homogeneous_volume=True
    cloud=g.node('VolumeScatter',(.93,.772,.493),2.62,.24)
    g.put(g.out.inputs['Volume'],cloud.outputs[0])
    g.arrange()
    rng=np.random.default_rng(SEED+137)
    u=rng.uniform
    rows=27
    sides=9
    for i,(_,_,az,speed) in enumerate(B.HERD):
        forward=B.bearing(az)
        track=B.unit(B.minus(B.scaled(forward,speed),B.CURRENT))
        lateral=(track[1],-track[0],0.)
        a0=u(0.,math.tau)
        length=u(4.05,5.25)
        width=u(.78,1.06)
        pts=[];faces=[];swing=[]
        for n in range(rows):
            s=n/(rows-1.)
            d=length*s
            # Start low in the stone-free channel and reach up toward
            # the surface behind the animal. Ruffled, ragged section.
            reach=(.018+math.sin(math.pi*s**.69))**.48
            half=reach*width*(.43+1.04*s)*(.94+.24*math.cos(24*s+a0)+u(-.10,.10))
            xoff=width*(.13*math.cos(1.61*d+a0)+.12*math.sin(5.18*d+a0))
            centre=B.plus(B.scaled(forward,.956),B.scaled(track,-d))
            for k in range(sides):
                theta=math.tau*k/sides
                w=xoff+half*math.cos(theta)*u(.83,1.06)
                h=reach*(.171+.035*math.cos(2.*d+theta+a0))*math.sin(theta)
                z=min(-.108,-.331-.061*math.cos(2.72*d+a0)+h)
                x,y,_=B.plus(centre,B.scaled(lateral,w))
                pts.append((x,y,z))
                wander=.175*reach*math.cos(7.91*d+theta+a0)
                swing.append((lateral[0]*wander,lateral[1]*wander,.021*reach*math.sin(6.4*d+a0)))
                if n:
                    p=n*sides+k
                    q=n*sides+(k+1)%sides
                    faces.append((p-sides,q-sides,q,p))
        end=(rows-1)*sides
        faces.extend([tuple(reversed(range(sides))),tuple(range(end,end+sides))])
        me=bpy.data.meshes.new('RIVER_Hoof silt %02d'%i)
        me.from_pydata(pts,[],faces)
        me.update()
        me.materials.append(g.mat)
        ob=bpy.data.objects.new(me.name,me)
        coll.objects.link(ob)
        ob.shape_key_add(name='RIVER_Marl')
        key=ob.shape_key_add(name='RIVER_Diffusion')
        key.slider_min=-1.
        key.data.foreach_set('co',np.asarray(np.add(pts,swing),np.float32).ravel())
        for f in range(-24,B.FRAMES+34,23):
            key.value=u(-1.,1.)
            key.keyframe_insert(data_path='value',frame=f)
        me.shape_keys.name='RIVER_Mud %02d'%i
        me.shape_keys.animation_data.action.name='RIVER_Spreading mud %02d'%i
        for f in (FIRST,LAST):
            ob.location=(*B.buffalo_pos(i,f)[:2],Z)
            ob.keyframe_insert(data_path='location',frame=f)
        linear(ob.animation_data.action,'Silt trail %02d'%i)


def flotsam(coll):
    """Small folded, split fragments gather in short streaks. The submerged
    edge is a few mm under the waterline. No cutout textures or planes."""
    rng=np.random.default_rng(SEED+124)
    u=rng.uniform
    g=Graph('Shed leaf')
    hue=g.geo['Random Per Island']
    edge=g.read('vein')
    c=g.mix(hue,(.017,.028,.013),(.233,.135,.040))
    c=g.mix(g.ramp(hue,.61,.84),c,(.083,.115,.032))
    c=g.mix(edge,c,(.525,.352,.128))
    blade=g.node('BsdfPrincipled')
    g.put(blade.inputs['Base Color'],c)
    g.put(blade.inputs['Roughness'],g.mad(hue,.19,.24))
    g.put(blade.inputs['Coat IOR'],IOR)
    g.put(blade.inputs['Coat Weight'],g.mad(hue,.29,.52))
    g.put(blade.inputs['Coat Roughness'],.097)
    g.put(g.out.inputs['Surface'],blade.outputs[0])
    g.arrange()
    for i,(x0,y0,length,count) in enumerate(RAFTS+WRACK):
        pts=[]; faces=[]; vein=[]
        near=i>=len(RAFTS)
        skew=u(-.54,.54) if not near else u(.39,1.27)
        if near:
            phase=u(-2.,2.)
            drift_angle=u(-.25,.46)
        for j in range(count):
            q=u(-.50,.50)
            x=q*skew+u(-.20,.20)+.12*math.sin(9.2*q)
            y=q*length
            phi=u(-1.47,1.47)
            radius=.010+.052*u(0.,1.)**2.4
            w=min(u(.0012,.0078),radius*.31)
            if near:
                phi=drift_angle+u(-.90,.90)
                x+=.21*math.cos(4.1*q+phase)
                radius*=u(1.39,2.53)
                w*=u(1.56,2.45)
                if j%4==0:
                    radius=max(.084,radius*1.25)
                    w=max(.012,w*1.8)
                elif j%2:
                    w*=1.34
            bend=u(-.21,.24)
            twist=u(-.33,.29)
            curl=u(-.113,.25)
            bob=u(-.0021,.0031)
            if near:
                bob+=.004
                curl*=.71
            for k in range(REED_STEPS+1):
                t=k/REED_STEPS
                a=2.*t-1.
                v=a*radius
                droop=bob+radius*(a*a*curl+bend*a*.51)
                mw=w*(1.-.71*a**4)*u(.82,1.15)
                p=len(pts)
                for side in (-1,0,1):
                    across=mw*side+a*a*bend*radius
                    vv=v+side*w*(.42*(-1 if j%2 else 1) if k==0 else -.13)
                    dx=math.cos(phi)*across+math.sin(phi)*vv
                    dy=math.cos(phi)*vv-math.sin(phi)*across
                    z=droop+mw*(twist*side*a+.24*(1.-abs(side)))+u(-.0006,.0006)
                    pts.append((x+dx,y+dy,z))
                    vein.append(.23 if side==0 else u(.005,.08))
                if k:
                    faces.extend(((p-3,p-2,p+1,p),(p-2,p-1,p+2,p+1)))
        me=bpy.data.meshes.new('RIVER_Chaff %02d'%i)
        me.from_pydata(pts,[],faces)
        me.update()
        me.materials.append(g.mat)
        ob=bpy.data.objects.new(me.name,me)
        coll.objects.link(ob)
        attr(ob,'vein',np.array(vein))
        spin=u(-.028,.033)
        vel=B.plus(B.CURRENT,B.scaled(B.WIND,u(.003,.013)))
        if near:vel=(u(.007,.049),u(.073,.134),0.)
        for f in (FIRST,LAST):
            dt=B.sec(f)-B.sec(B.EGRET_TOUCH[0][0])
            ob.location=B.plus((x0,y0,Z),B.scaled(vel,dt))
            ob.rotation_euler.z=spin*dt
            for path in ('location','rotation_euler'):
                ob.keyframe_insert(data_path=path,frame=f)
        linear(ob.animation_data.action,'Chaff drift %02d'%i)


def floor(coll):
    # Concentrate samples beneath the five tracks and the boat pass.
    def cuts(steps):
        return np.concatenate([np.linspace(a,b,n,endpoint=False) for a,b,n in steps])
    xs=np.r_[-100.,60.,cuts(((143.,191.,24),(191.,211.,51),(211.,243.,34),
                             (243.,281.,74),(281.,328.,23))),328.,375.,600.,11900.]
    ys=np.r_[-6200.,-565.,cuts(((-425.,-403.,10),(-403.,-375.,62),(-375.,-346.,24),
                                (-346.,-289.,83),(-289.,-240.,49),(-240.,-186.,16))),
             -186.,0.,6200.]
    z,dunes,weed,stain=shoals(*np.meshgrid(xs,ys))
    obj=grid('Bed',coll,xs,ys,z)
    obj.data.polygons.foreach_set('use_smooth',np.ones(len(obj.data.polygons),bool))
    attr(obj,'shoal',dunes)
    attr(obj,'weed',weed)
    attr(obj,'cloud',stain)
    g=Graph('Alluvium')
    striae=g.vec('MULTIPLY',g.p,(1.6,.65,.34))
    eddy=g.noise(striae,.38,4)
    s=g.ramp(g.add(g.read('shoal'),g.mad(eddy,.71,-.26)),.16,1.04)
    mud=g.mix(g.read('cloud'),(.097,.117,.087),(.175,.157,.081))
    # Flood-borne sand accretes in pale, higher ribbons alternating with
    # darker scour lines. Lateral excursions follow the same fluted tongues.
    flowing=g.noise(striae,.13,3)
    path=g.mad(g.read('shoal'),19.,g.mad(flowing,26.,g.mul(eddy,10.7)))
    ripple=g.math('SINE',path)
    contour=g.ramp(ripple,.26,.98)
    # Muddy and dark below the herd, paler on raised sand.
    flutes=g.mix(contour,(.277,.252,.156),(.506,.396,.203))
    broken=g.ramp(g.add(eddy,g.mad(contour,.19,-.1)),.35,.66,.51,1.)
    c=g.mix(g.mul(s,broken),mud,flutes)
    wrack=g.ramp(g.mul(g.read('weed'),g.noise(striae,2.4,4)),.12,.58)
    c=g.mix(wrack,c,(.051,.079,.026))
    c=g.mix(.59,c,g.mad(eddy,1.6,.2),'MULTIPLY')
    def sand(name):
        import assets
        prior=set(bpy.data.images)
        im=assets.image(assets.path(name,'color'))
        if im not in prior: im.name='RIVER_Damp sand'
        m=assets.info(name)['size_m']
        return g.scale(g.image(im,g.scale(g.sum(g.p,g.scale(eddy,.25)),1./m)),6.)
    def sediment():
        return g.mad(g.noise(g.p,14.,3),1.4,.3)
    if (Path(_film_env["FILM_ROOT"])/'assets/supply/RIVER.json').exists():
        import supplied
        grain=supplied.take('RIVER',sand,sediment)
    else:grain=sediment()
    c=g.mix(.27,c,grain,'MULTIPLY')
    g.put(g.out.inputs[0],g.node('BsdfDiffuse',c,.55).outputs[0])
    g.finish(obj)
    drowned_grass(coll,xs,ys,z)


# ---- Travelling waves --------------------------------------------------------
def spectrum(i,width,wavelength,heading,spread):
    """Gaussian random sea, narrow band of spatial frequencies in cycles/m.
    The two channels store Cartesian slopes, scaled by their RMS."""
    rng=np.random.default_rng(SEED+i)
    nd=WAVE_SIZE
    kx,ky=np.meshgrid(np.fft.fftfreq(nd,width/nd),np.fft.fftfreq(nd,width/nd))
    freq=np.hypot(kx,ky)
    hx,hy,_=B.bearing(heading)
    co=np.abs((hx*kx+hy*ky)/np.maximum(freq,1.e-8))
    theta=np.arccos(np.minimum(co,1.))
    p=np.log(np.maximum(1.e-6,freq*wavelength))
    energy=np.exp(-.5*((p/.35)**2+(theta/math.radians(spread))**2))
    # Normalise slope energy per octave. Suppress the grid's Nyquist edge.
    energy*=1.-smooth(freq,.35*nd/width,.46*nd/width)
    amp=np.fft.fft2(rng.standard_normal((nd,nd)))*np.sqrt(energy)/np.maximum(freq**2,.01)
    dx=-np.fft.ifft2(1j*kx*amp).real
    dy=-np.fft.ifft2(1j*ky*amp).real
    dev=np.sqrt(np.mean(.5*(dx**2+dy**2)))
    return packed('Wind field %02d'%i,.5+dx/(8*dev),.5+dy/(8*dev),0.)


def wave_train(g,t,bands,offset=0):
    """A narrow group travels with the current and its own phase velocity."""
    n=(0.,0.,0.)
    for i,(width,wave,h,spread,strength) in enumerate(bands,offset):
        im=spectrum(i,width,wave,h,spread)
        v=math.sqrt(9.81*wave/math.tau)
        flow=B.plus(B.scaled(B.bearing(h),v),B.CURRENT)
        uv=g.scale(g.vec('SUBTRACT',g.p,g.scale(flow,t)),1./width)
        slope=g.vec('SUBTRACT',g.image(im,uv),(.5,.5,0.))
        n=g.sum(n,g.scale(slope,strength*8.))
    return n


def breeze(g,t):
    n=wave_train(g,t,BANDS)
    # Longer waves persist into the lee. They serrate the silhouettes
    # in horizontal strips when we look back towards the bank.
    swell=wave_train(g,t,LONG_SWELL,len(BANDS))
    # Capillary wrinkles switch on in patches; nearly none in the wind shadow.
    u=g.vec('SUBTRACT',g.p,g.scale(B.WIND,t))
    speckle=g.ramp(g.noise(g.vec('MULTIPLY',u,(.7,1.26,1.)),.25,2),.28,.70,.47,1.08)
    gust,open_sky,lee,reach,still,rim=wind_chart(g)
    # Intermittent gravity waves with calm intervals on shallow shelves.
    channel=wave_train(g,t,CHANNEL,len(BANDS)+len(LONG_SWELL))
    # Catspaws travel across the sheltered reach below the islet in
    # separated fingers. Smooth ribbons between them carry the rigging.
    train=g.vec('SUBTRACT',g.p,g.scale((.07,-.68,0.),t))
    fetchlets=g.ramp(g.noise(g.vec('MULTIPLY',train,(.81,1.52,1.)),1.22,1),.355,.63,.145,1.05)
    curl=g.mad(g.add(fetchlets,-1.),lee,1.)
    slick=g.mad(g.read('slick'),-.84,1.)
    fetch=g.mul(g.mul(gust,speckle),g.mul(slick,curl))
    stir=g.read('stir')
    fetch=g.add(fetch,g.mul(stir,.80))
    # Water returning from the grass crosses the shins at a shallow angle.
    # Dampen the unresolved slopes here. Resolved fine crests, about
    # a hand apart, cut through the silhouettes beyond the two leg wakes.
    churn=g.read('wade')
    backwash=wave_train(g,t,BACKWASH,len(BANDS)+len(LONG_SWELL)+len(CHANNEL))
    pressure=g.mad(speckle,.60,.55)
    wrinkles=g.mad(speckle,.023,.002)
    # Toward the sheltered margin, organic surface films travel with
    # the current. Wrinkles are most apparent between smoother streaks.
    back=g.vec('SUBTRACT',g.p,g.scale(B.CURRENT,t))
    streak=g.noise(g.vec('MULTIPLY',back,(1.16,.58,1.)),.37,3)
    protected=g.add(1.,g.mul(open_sky,-1.))
    mix=g.mul(protected,g.ramp(streak,.312,.695,-.85,1.16))
    wrinkles=g.mad(g.mul(wrinkles,mix),1.05,wrinkles)
    pressure=g.mad(mix,.208,pressure)
    # The windswept channel has wide curved ridges that survive distance.
    # Small-scale waves are a separate train and can die between the ridges.
    wind=g.ramp(streak,.264,.67,.53,1.20)
    reach=g.mul(reach,wind)
    lens=g.mad(still,-.34,1.)
    pressure=g.mul(pressure,g.mul(lens,g.mad(rim,1.21,1.)))
    wrinkles=g.mul(wrinkles,g.mad(still,-.31,1.))
    normal=g.scale(g.vec('MULTIPLY',n,(.099,.054,0.)),g.add(fetch,wrinkles))
    normal=g.sum(normal,g.scale(swell,pressure),g.scale(channel,reach))
    normal=g.sum(normal,g.scale(backwash,g.mul(churn,g.mad(fetchlets,.96,.58))))
    # Let very fine structure appear between smooth regions in the wind
    # shadows, in particular the arms of the diffusely spreading bowlets.
    ruffles=g.mul(rim,g.mul(wind,g.ramp(fetchlets,.31,.86,.026,.37)))
    normal=g.sum(normal,g.scale(backwash,ruffles))
    # Where current flares past reeds it wrinkles some narrow ribbons.
    # A thin surface film in the slack water damps nearby capillary waves.
    fleck=g.noise(g.vec('MULTIPLY',back,(.86,1.88,.0)),.77,2)
    film=g.mul(still,g.ramp(fleck,.27,.56,.94,.19))
    normal=g.scale(normal,g.mad(film,-.74,1.))
    lines=g.mul(still,g.mul(g.ramp(fleck,.54,.71),g.ramp(streak,.38,.62)))
    normal=g.sum(normal,g.scale(swell,g.mul(lines,1.6)),g.scale(channel,g.mul(lines,.23)))
    roughness=g.ramp(fetch,0.,1.,.008,.115)
    return normal,roughness


# ---- moving mesh inserts in a continuous river ---------------------------------
# Only the inner lattice follows the vessel. A coplanar collar joins it back
# to the fixed sheet. The same vertices are present at every shutter sample.
def wash(x,y):
    """Wave resistance of the 11 m hull, in the boat's water frame.

    Long transverse and short divergent branches of the stationary-phase
    wake join at tan(theta)=1/sqrt(2). Smooth across the cusp on the
    scale of the entry width. Under the stern the slick damps short waves.
    """
    tip=B.BOAT_LENGTH*.5
    s=tip-y
    # The current also moves a wake sideways. Subtract the velocity of the
    # water projected onto the beam from the wake axis.
    skew=B.dot(B.CURRENT,B.bearing(B.BOAT_AZ+90))/B.BOAT_SPEED
    cross=x-skew*s
    absx=np.hypot(cross,.052)
    run=np.maximum(s,.01)
    beam=.075+run*math.tan(HALF_ANGLE)+.57*(1.-np.exp(-run*.77))
    d=absx-beam+.034*np.sin(6.3*y+4*x)
    d+=smooth(run,.4,2.5)*(.085*np.sin(3.3*x+1.61*run)+.039*np.sin(6.4*x-3.7*run))
    e=.183+run*.044
    entry=smooth(s,-.39,.15)*np.exp(-run*.162)
    nose=np.exp(-((s-.08)/.27)**2-(x/.18)**2)
    bow=(.079*np.exp(-(d/e)**2)-.024*np.exp(-((d+.38)/(e*1.4))**2))*entry+.041*nose
    # Short fingers are lopsided on opposite sides of the wave.
    lip=np.zeros_like(x)
    for a,sign,w in CRESTLETS:
        lip+=np.exp(-((s-a)/w)**2-((d-.008)/(.09+.014*a))**2)*(x*sign>0.)
    # Successive curls behind the stem. Their outer edge sheds tracer
    # bubbles in the depression below the crest.
    catch=smooth(s,.2,.9)*smooth(s,8.8,4.4)
    bow+=(.028*lip+.017*catch*np.exp(-((d+.31)/.14)**2)*np.sin(s*5.-3.2*x))
    bow*=1.+.21*catch*np.cos(s*2.13+x*1.84)
    # The smaller capillary return outside the main ridge.
    bow+=.011*np.cos(18.6*d-.16*run)*np.exp(-((d-.43)/.44)**2)*entry
    # Radiated waves. Taper the short solution near the keel where its
    # wavenumber runs out of the resolved band.
    u=s+.18
    r=absx/np.maximum(u,.1)
    root=np.sqrt(np.maximum(1.-8*r*r,.004))
    ta=2*r/(1.+root)
    tb=(1.+root)/np.maximum(4*r,.001)
    k=math.tau/WAKE_SPACING
    def phi(a):
        return k*np.hypot(1.,a)*(u-absx*a)
    wings=smooth(d,.53,-.54)*smooth(u,1.,5.1)*np.exp(-run*.063)
    ca=np.cos(phi(ta)+.53)
    cb=np.cos(phi(tb)-.47)
    radiated=wings*(.015*ca*(.58+.42*smooth(r,.05,.32))+
                    .026*cb*smooth(r,.15,.30))
    stern=-tip-y
    v=np.maximum(stern,0.)
    tail_centre=skew*stern+.15*np.sin(stern*1.7)*smooth(stern,0.,5.)
    mid=x-tail_centre
    u2=np.hypot(mid,.22)
    shoulder=u2-(.75+v*math.tan(HALF_ANGLE))
    drag=smooth(stern,-.86,.11)*np.exp(-v*.156)
    wave=drag*(.022*np.exp(-(shoulder/(.26+.035*v))**2)
               -.016*np.cos(k*stern-.16*mid*mid)*smooth(shoulder,.48,-.25))
    # Steering blade, at its shared immersed point.
    test=B.BOAT_TIME*B.FPS+1.
    p=B.minus(B.oar_tip(test),B.boat_pos(test))
    bx=B.dot(p,B.bearing(B.BOAT_AZ+90))
    by=B.dot(p,B.bearing(B.BOAT_AZ))
    radius=np.hypot(x-bx,y-by)
    trail=by-y
    eddy=np.exp(-((x-bx-.12*np.sin(3*trail))/(.21+.11*np.maximum(trail,0.)))**2)
    eddy*=smooth(trail,-.24,.1)*np.exp(-np.maximum(trail,0.)*.63)
    blade=.027*np.cos(19*radius)*np.exp(-radius*2)+.014*eddy*np.sin(16*x+9*y)
    envelope=smooth(y,-28.,-21.)*smooth(y,6.7,6.25)*smooth(absx,10.56,8.33)
    height=envelope*(bow+radiated+wave+blade)
    slick=smooth(u2/(1.05+.027*v),1.34,.67)*smooth(stern,-.45,1.0)*smooth(stern,21.,10.)
    slick*=1.-peak(x,y,SLICK_BREAKS)
    # Taper the white crests away from the hull. Let a few entrained
    # bubbles trail after the broken crests on the inner flank.
    white=entry*np.exp(-(d/.153)**2)
    trailing=np.exp(-((d+.10)/(.24+.012*run))**2)*entry
    breaks=.28+.72*smooth(.12+np.cos(1.21*x+2.18*y)+.37*np.cos(.92*x-5.39*y),-.58,.82)
    spume=np.exp(-((d+.29)/.18)**2)*catch*(1.-breaks)
    scum=np.clip(lip*.98+(white*.7+trailing*.31)*breaks+.29*spume+.82*eddy+.58*nose,0.,1.)
    stir=eddy+smooth(d,-1.,-.4)*smooth(d,.65,0.)*entry+.19*drag*np.exp(-shoulder**2)
    return height,slick,stir*envelope,scum*envelope


def skiff_train(x,y,i):
    s=B.SKIFF_LENGTH*.5-y
    r=np.hypot(x,.06)
    opening=.26+.32*s
    off=r-opening
    a=smooth(s,-.15,.41)*np.exp(-s*.31)*smooth(s,11.5,8.)*smooth(r,2.93,2.47)
    z=.011*np.exp(-(off/.17)**2)-.006*np.exp(-((off+.28)/.24)**2)
    z+=.005*np.sin((15.-2*i)*s-2.*x*x)*smooth(off,.08,-.24)
    return a*z, np.zeros_like(x), .22*a*np.exp(-(off/.22)**2), np.zeros_like(x)


class Reach:
    """Common interface with welded, moving, non-overlapping wave lattices."""
    def __init__(self):
        self.pts=[]
        self.faces=[]
        self.motion=[]
        self.values=[]
        self.windings={}
        self.xs=(-100.,168.,226.,319.,413.,530.,11900.)
        # Raise the cross seam beyond x=413 to clear the second skiff's
        # full swept collar. All edge strips are horizontal outside it.
        self.ys=(-6200.,-420.,-323.,-180.,6200.)
        for y in self.ys:
            for x in self.xs:self.pts.append((x,-312. if x>=413 and y==-323. else y,Z))
        nx=len(self.xs)
        for j in range(len(self.ys)-1):
            for i in range(nx-1):
                a=i+j*nx
                self.windings[i,j]=(a,a+1,a+nx+1,a+nx)
        # Below the bed the surface closes, confining the water volume.
        rim=[*range(nx-1),*range(nx-1,len(self.pts)-1,nx),
             *range(len(self.pts)-1,len(self.pts)-nx,-1),*range(len(self.pts)-nx,0,-nx)]
        nr=len(rim)
        a=len(self.pts)
        self.pts.extend([(*self.pts[p][:2],Z-5.3) for p in rim])
        for i in range(nr):
            j=(i+1)%nr
            self.faces.append((rim[j],rim[i],a+i,a+j))
        self.faces.append(tuple(reversed(range(a,a+nr))))

    def tie(self,indices,outside):
        """Connect the four boundary strips, in CCW order."""
        sides=(indices[0,:],indices[:,-1],indices[-1,::-1],indices[::-1,0])
        for i,row in enumerate(sides):
            a,b=outside[i],outside[(i+1)%4]
            mid=len(row)//2
            for l,p in enumerate(row[:-1]):
                self.faces.append((int(row[l+1]),int(p),a if l<mid else b))
            self.faces.append((int(row[mid]),a,b))

    def vessel(self,cell,path,h,xs,ys,fn):
        outer=self.windings.pop(cell)
        x,y=np.meshgrid(xs,ys)
        height,slick,stir,foam=fn(x,y)
        a=len(self.pts)
        world0=np.array(path(FIRST))
        move=np.array(path(LAST))-world0
        right=np.array(B.bearing(h+90))
        ahead=np.array(B.bearing(h))
        self.pts.extend((world0+x.reshape(-1,1)*right+y.reshape(-1,1)*ahead+
                         height.reshape(-1,1)*(0,0,1)).tolist())
        indices=np.arange(a,a+x.size).reshape(x.shape)
        self.values.append((a,x.size,(slick,stir,foam)))
        self.motion.append((a,len(self.pts),move))
        ll=indices[:-1,:-1].ravel()
        self.faces.extend((ll[:,None]+np.array([0,1,len(xs)+1,len(xs)])).tolist())
        # A rectangular cuff in these same axes is large enough for the
        # swept patch. Choose its four corners in the fixed map by heading.
        xr=xs[0]-1.,xs[-1]+1.
        yr=ys[0]-1.,ys[-1]+1.+B.dot(ahead,move)
        corners=[]
        for u,v in ((0,0),(1,0),(1,1),(0,1)):
            corners.append(len(self.pts))
            self.pts.append(tuple(world0+xr[u]*right+yr[v]*ahead))
        self.tie(indices,corners)
        for i in range(4):
            j=(i-round(h/90.))%4
            a,b,c,d=corners[(i+1)%4],corners[i],outer[j],outer[(j+1)%4]
            def positive(i,j,k):
                (x,y,_),(u,v,_),(h,l,_)=[self.pts[w] for w in (i,j,k)]
                return (u-x)*(l-y)>(v-y)*(h-x)
            if positive(a,b,c) and positive(c,d,a):self.faces.extend(((a,b,c),(c,d,a)))
            else:
                assert positive(b,c,d) and positive(d,a,b)
                self.faces.extend(((b,c,d),(d,a,b)))

    def make(self,coll):
        for cell,quad in self.windings.items():
            self.faces.append(quad)
        me=bpy.data.meshes.new('RIVER_Surface')
        me.from_pydata(self.pts,[],self.faces)
        me.update()
        obj=bpy.data.objects.new(me.name,me)
        coll.objects.link(obj)
        smooth_faces=np.ones(len(me.polygons),bool)
        smooth_faces[:2*len(self.xs)+2*len(self.ys)-3]=False
        me.polygons.foreach_set('use_smooth',smooth_faces)
        for i,name in enumerate(('slick','stir','foam')):
            value=np.zeros(len(self.pts),np.float32)
            for a,n,data in self.values:value[a:a+n]=data[i].ravel()
            attr(obj,name,value)
        obj.shape_key_add(name='RIVER_Waterline')
        keys=me.shape_keys
        keys.name='RIVER_Displacement'
        k=obj.shape_key_add(name='RIVER_Hull tracks',from_mix=False)
        end=np.asarray(self.pts,dtype=np.float32)
        for start,stop,move in self.motion:end[start:stop]+=move
        k.data.foreach_set('co',end.ravel())
        for f,v in ((FIRST,0.),(LAST,1.)):
            k.value=v
            k.keyframe_insert(data_path='value',frame=f)
        linear(keys.animation_data.action,'Passage')
        return obj


# ---- Contact waves -----------------------------------------------------------
def wading_lattice(reach):
    drift=np.mean([B.minus(B.buffalo_pos(i,B.FRAMES),B.buffalo_pos(i,1))[:2]
                   for i in range(len(B.HERD))],axis=0)/(B.FRAMES-1.)
    az=math.degrees(math.atan2(*drift))
    def centre(f):
        x,y=drift*(f-B.FRAMES)
        return (204.+x,-385.+y,Z)
    def blank(x,y):
        return (np.zeros(x.shape),)*4
    n=len(reach.pts)
    reach.vessel((1,1),centre,az,np.linspace(-8.66,7.39,WADE_GRID[0]),
                 np.linspace(-11.44,10.3,WADE_GRID[1]),blank)
    return (n,n+np.prod(WADE_GRID))


class Fields(Graph):
    def __init__(self,name,wader=False):
        self.nt=bpy.data.node_groups.new('RIVER_'+name,'GeometryNodeTree')
        self.nodes=self.nt.nodes
        add=self.nt.interface.new_socket
        if wader:
            add(name='Position',in_out='INPUT',socket_type='NodeSocketVector')
            for key in ('Rise','Stir','Sweep','Lace'):
                add(name=key,in_out='OUTPUT',socket_type='NodeSocketFloat')
        else:
            for direction in ('INPUT','OUTPUT'):
                add(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
        self.gin=self.nodes.new('NodeGroupInput').outputs[0]
        self.out=self.nodes.new('NodeGroupOutput')
        self.p=self.gin if wader else self.nodes.new('GeometryNodeInputPosition').outputs[0]
        self.frame=self.nodes.new('GeometryNodeInputSceneTime').outputs['Frame']

    def finish_position(self,obj,sel,off,stir,foam,breakers,churn,air):
        # Only the wading shelf needs the leg, tail and drinking fields.
        geometry=self.gin
        for attr,field in (('stir',stir),('wade',churn),('microbubbles',air)):
            store=self.nodes.new('GeometryNodeStoreNamedAttribute')
            store.data_type='FLOAT'
            store.domain='POINT'
            self.put(store.inputs['Geometry'],geometry)
            self.put(store.inputs['Selection'],sel)
            self.put(store.inputs['Name'],'RIVER_'+attr)
            self.put(store.inputs['Value'],field)
            geometry=store.outputs[0]
        spray=self.math('GREATER_THAN',foam,.00002)
        for mask,amplitude,label in ((sel,off,'Waders'),(spray,breakers,'Bow and blade')):
            displacement=self.nodes.new('GeometryNodeSetPosition')
            displacement.label=label
            self.put(displacement.inputs['Geometry'],geometry)
            self.put(displacement.inputs['Selection'],mask)
            self.put(displacement.inputs['Offset'],self.xyz(0.,0.,amplitude))
            geometry=displacement.outputs[0]
        self.put(self.out.inputs[0],geometry)
        self.arrange()
        obj.modifiers.new('RIVER_Wading','NODES').node_group=self.nt


# Secondary disturbances on the wading shelf. Each row has the onset frame,
# side, and distance along the animal's axis in metres. Measured at the low
# lip and the tail switch of the assembled herd. No dependency on LIFE at
# build time. The impulse separates from its source and drifts downstream.
SIPS = (((565,-.16,1.47),(654,-.12,1.49)),
        ((547,.16,1.41),(625,.26,1.35),(684,.13,1.4)),
        ((507,.10,1.64),(553,.05,1.64)),
        ((542,.54,1.39),(598,.26,1.48),(671,.41,1.42)),
        ((572,-.23,1.49),(637,-.2,1.5)))
SWITCHES = (((602,.26,-1.07),(664,.36,-1.10)),
            ((584,.3,-1.08),(649,.32,-1.08),(697,.36,-1.05)),
            ((606,.41,-1.26),(685,.35,-1.13)),
            ((586,.22,-1.19),(660,.13,-1.09),(689,.13,-1.10)),
            ((565,.31,-1.04),(625,.33,-1.04),(675,.32,-1.06)))


def surface_impulse(g,i,marks,p,amplitude):
    # The disturbance dies away before the next one starts. Store the
    # discharge point and release time together, with a hold between them.
    df=B.bearing(B.HERD[i][2])
    dr=B.bearing(B.HERD[i][2]+90)
    lookup=g.node('ValToRGB',g.mul(g.frame,1./720.))
    ramp=lookup.color_ramp
    ramp.interpolation='CONSTANT'
    ramp.elements.remove(ramp.elements[1])
    for j,(f,x,y) in enumerate(marks):
        here=B.buffalo_pos(i,f)
        u,v,_=B.plus(here,B.plus(B.scaled(df,y),B.scaled(dr,x)))
        el=ramp.elements.new((f-1.)/720.) if j else ramp.elements[0]
        el.color=(u-180.,v+425.,float(f),1.)
    x,y,f=g.sep(lookup.outputs['Color'])
    t=g.mul(g.math('SUBTRACT',g.frame,f),1./B.FPS)
    centre=g.sum(g.xyz(g.add(x,180.),g.add(y,-425.),Z),g.scale(B.CURRENT,t))
    r=g.vec('DISTANCE',p,centre)
    life=g.mul(g.ramp(t,0.,.1),g.ramp(t,1.12,.41))
    group=g.math('ABSOLUTE',g.mad(t,-.43,g.add(r,-.14)))
    envelope=g.mul(g.ramp(group,.37,.064),life)
    pulse=g.math('COSINE',g.mad(r,16.24,g.mad(t,-12.62,-1.3)))
    wave=g.mul(g.mul(envelope,pulse),amplitude)
    air=g.mul(g.ramp(r,.31,.081),life)
    return wave,air


def hoof(g,rel,dr,df,i,phase,end,side):
    """Pressure cuff on the entering surface of a shin, as its leg swings.
    The leg at the waterline moves less far than the foot on the ground."""
    fore=end==0
    cycle=g.math('FRACT',g.add(phase,(.75 if fore else 0.)+(.5 if side>0 else 0.)))
    slip=g.math('SUBTRACT',g.ramp(cycle,.746,.955),cycle)
    base=(.46,.46,.53,.56,.47)[i] if fore else (-.55,-.54,-.63,-.75,-.56)[i]
    travel=(.29,.33,.36,.48,.35)[i] if fore else (.19,.27,.29,.52,.26)[i]
    fwd=g.mad(g.add(slip,.35),travel,base)
    across=(.193,.184,.208,.208,.193)[i]*side
    r=g.vec('DISTANCE',rel,g.sum(g.scale(df,fwd),B.scaled(dr,across)))
    # At toe-off the moving leg entrains a little air. Froth remains
    # broken, darker and much less dense than on the felucca's cutwater.
    load=g.mul(g.ramp(cycle,.68,.84),g.ramp(cycle,.997,.905))
    pressure=g.mad(load,.82,.47)
    h=g.mul(g.ramp(r,.28,.124,.0,.025),pressure)
    collar=g.math('ABSOLUTE',g.add(r,-.172))
    flecks=g.mul(g.ramp(collar,.126,.023),pressure)
    return h,flecks


def wading_pressure(parent,coords,i):
    """One field group per wader. Read Scene Time, so no frame handler or
    geometric dependency on an armature is required."""
    g=Fields('Buffalo %d'%(i+1),wader=True)
    t=g.mul(g.add(g.frame,-1.),1./B.FPS)
    p=g.p
    z=stir=air=0.
    _,_,az,speed=B.HERD[i]
    start=(*B.buffalo_pos(i,1)[:2],Z)
    df=B.bearing(az)
    dr=B.bearing(az+90.)
    centre=g.sum(start,g.scale(B.scaled(df,speed),t))
    speed_rel=B.minus(B.scaled(df,speed),B.CURRENT)
    rel=g.vec('SUBTRACT',p,centre)
    gait=(44,38,45,42,52)[i]
    phase=(.105,.244,.378,.396,.544)[i]
    step=g.mad(g.frame,2.*math.tau/gait,(phase-.85)*2.*math.tau)
    cycle=g.mad(g.frame,1./gait,phase)
    for marks,power in ((SIPS[i],.016),(SWITCHES[i],.011)):
        wave,flecks=surface_impulse(g,i,marks,p,power)
        z=g.add(z,wave)
        air=g.mad(flecks,.20,air)
    # Short chop left by adjacent animal movements overlaps in the
    # centre of the group, but not in the still pool beyond the tracks.
    radius=g.vec('LENGTH',rel)
    churn=g.ramp(radius,3.56,1.44)
    # The water pushed away by the barrel forms a larger residual wake.
    # Two or three crests survive farther astern than the inner bowlets.
    u=g.vec('DOT_PRODUCT',rel,df)
    v=g.vec('DOT_PRODUCT',rel,dr)
    u=g.mul(u,.76)
    rho=g.vec('LENGTH',g.xyz(u,v,0.))
    rho=g.mad(g.vec('DOT_PRODUCT',rel,speed_rel),.37,rho)
    wavelength=(.93,.81,.89,.845,.961)[i]
    omega=math.sqrt(9.81*math.tau/wavelength)
    q=g.mad(rho,math.tau/wavelength,g.mad(t,-omega,2.43*i))
    profile=g.mad(g.math('COSINE',g.mad(q,2.,.48)),.216,g.math('SINE',q))
    front=g.mul(g.ramp(rho,.38,1.22),g.ramp(rho,3.21,1.52))
    # The impulse changes with the step. Avoid a continuous, unvarying
    # train all the way round the barrel.
    falloff=g.mad(g.math('COSINE',g.mad(v,1.85,g.mad(rho,-4.64,step))),.41,.854)
    front=g.mul(front,falloff)
    z=g.mad(g.mul(front,profile),.0081,z)
    for j,(forward,across) in enumerate(((.62,.116),(-.64,-.121))):
        for side in (-1,1):
            cuff,flecks=hoof(g,rel,dr,df,i,cycle,j,side)
            z=g.add(z,cuff)
            air=g.mad(flecks,.29,air)
        contact=B.plus(B.scaled(df,forward),B.scaled(dr,across*(-1 if i%2 else 1)))
        ray=g.vec('SUBTRACT',rel,contact)
        r=g.vec('LENGTH',ray)
        # Elongate the trailing side, bowlet steep on the leading face.
        r=g.mad(g.vec('DOT_PRODUCT',ray,speed_rel),.51,r)
        wavelength=(.65 if not j else .54)+.024*math.sin(31*i+11*j)
        omega=math.sqrt(math.tau*9.81/wavelength)
        ph=math.tau*(i*.397+j*.26)
        # An outward group travelling at half the speed of a crest.
        # Excite the front train with the forefeet, the aft with the hind.
        delay=-2.*math.tau*B.FPS/gait/(omega*wavelength/(2*math.tau))
        stroke=g.mad(r,delay,g.add(step,0. if j else math.pi))
        envelope=g.mad(g.math('COSINE',stroke),.46,.88)
        clock=g.mad(t,-omega,ph)
        pulse=g.math('SINE',g.mad(r,math.tau/wavelength,clock))
        # A changing arc on the keels of the hoof eddies persists after
        # the bubble train subsides. Let the waves cross, with no seam.
        fall=g.mul(g.ramp(r,3.31,.51),g.ramp(r,.0,.37))
        fall=g.mul(fall,envelope)
        z=g.mad(g.mul(fall,pulse),.0148 if not j else .0106,z)
        z=g.mad(g.ramp(r,.57,.11),.015 if not j else .01,z)
        stir=g.add(stir,g.ramp(r,2.55,.28,.0,.47))
    for socket,field in enumerate((z,stir,churn,air)):
        g.put(g.out.inputs[socket],field)
    g.arrange()
    w=parent.nodes.new('GeometryNodeGroup')
    w.node_tree=g.nt
    parent.put(w.inputs[0],coords)
    return w.outputs[:4]


def herd_waves(obj,span):
    """Continuous wind/current coordinates for repeated bowlets and residual
    rings in the wading water. Evaluate only at vertices of the herd lattice."""
    sel=obj.data.attributes.new('RIVER_wading','BOOLEAN','POINT')
    a=np.zeros(len(obj.data.vertices),bool)
    a[slice(*span)]=True
    sel.data.foreach_set('value',a)
    # Bring the displaced waves level with the smooth connecting collar.
    # At least two flat border rows, even at the longest trailing eddy.
    nx,ny=WADE_GRID
    x=np.minimum(np.arange(nx),np.arange(nx)[::-1])
    y=np.minimum(np.arange(ny),np.arange(ny)[::-1])
    mask=np.zeros(span[1],dtype=np.float32)
    mask[slice(*span)]=(smooth(x,1.,12.)*smooth(y[:,None],1.,12.)).ravel()
    attr(obj,'margin',mask)
    g=Fields('Wading')
    selection=g.nodes.new('GeometryNodeInputNamedAttribute')
    selection.data_type='BOOLEAN'
    g.put(selection.inputs['Name'],'RIVER_wading')
    sel=selection.outputs['Attribute']
    t=g.mul(g.add(g.frame,-1.),1./B.FPS)
    z=stir=churn=air=0.
    # Each disturbance drifts with the channel after leaving the feet.
    water_coords=g.vec('SUBTRACT',g.p,g.scale(B.CURRENT,t))
    micro=g.node('TexNoise',water_coords,None,1.32,2.,.5).outputs['Color']
    p=g.sum(g.p,g.vec('MULTIPLY',g.vec('SUBTRACT',micro,(.5,.5,.5)),(.213,.213,0.)))
    # Measured walking cycles and contact offsets of the five LIFE buffalo.
    # Two footfalls per stride in each train, hind lags by a quarter.
    for i in range(len(B.HERD)):
        shift,chop,rim,lace=wading_pressure(g,p,i)
        z=g.add(z,shift)
        stir=g.add(stir,chop)
        churn=g.math('MAXIMUM',churn,rim)
        air=g.add(air,lace)
    edge=g.nodes.new('GeometryNodeInputNamedAttribute')
    edge.data_type='FLOAT'
    g.put(edge.inputs['Name'],'RIVER_foam')
    # Centimetric fragments at crests and the vortex, driven by new water
    # passing through the lattice.
    curl=g.mad(g.noise(water_coords,6.41,1),.126,-.063)
    curl=g.mad(g.noise(water_coords,2.39,2),.095,g.add(curl,-.0475))
    breakers=g.mul(edge.outputs['Attribute'],curl)
    margin=g.nodes.new('GeometryNodeInputNamedAttribute')
    margin.data_type='FLOAT'
    g.put(margin.inputs['Name'],'RIVER_margin')
    taper=margin.outputs['Attribute']
    g.finish_position(obj,sel,g.mul(z,taper),g.mul(stir,taper),edge.outputs['Attribute'],
                      breakers,g.mul(churn,taper),air)


def toe_pulse():
    # Radial derivative of a spreading dispersive impulse. Radius in columns,
    # age in rows. The group moves more slowly than individual waves. Cover
    # the first asymmetric capillary splash and the return train in one table.
    r,t=np.meshgrid(np.linspace(0.,TOE_RADIUS,TOE_SAMPLES[0]),np.linspace(0.,TOE_DURATION,TOE_SAMPLES[1]))
    lead=(r-.068-.39*t)/(.068+.094*t)
    carrier=math.tau*(r/(.184+.037*t)-2.72*t)
    z=.0086*np.cos(carrier)*np.exp(-lead*lead)/(1.+.4*t)
    # The following trough leaves a few bright slivers among the long
    # reflections of the bank. Give them time to separate on the retreat.
    z-=.004*np.cos(carrier*.71+.46)*np.exp(-((lead+1.2)/1.13)**2)/(1.+.33*t)
    z+=.011*np.exp(-(r/.075)**2-(t/.129)**2)
    z*=smooth(t,0.,.045)*smooth(t,TOE_DURATION,1.42)*smooth(r,TOE_RADIUS,.635)
    slope=-np.gradient(z,TOE_RADIUS/(TOE_SAMPLES[0]-1),axis=1)*smooth(r,.0,.05)
    # A little entrained air from the initial cavity. Use the same
    # coordinates so the bubbles and impulse advect together.
    bubbles=(.87*np.exp(-(r/(.092+.154*t))**2-1.24*t) +
             .53*np.exp(-lead*lead*1.84-1.31*t)) *smooth(t,0.,.051)*smooth(t,1.69,.82)
    return packed('Toe impulse',128/255.+slope,bubbles,0.)


def egret_rings(g,t):
    """The contacts are separated in northing by at least 1.98 m. Index
    the six exact locations by northing, correcting first for advection."""
    taps=sorted(B.EGRET_TOUCH,key=lambda a:a[2])
    ref=B.sec(taps[0][0])
    stream=g.vec('SUBTRACT',g.p,g.scale(B.CURRENT,g.add(t,-ref)))
    y=g.sep(stream)['Y']
    ya,yb=taps[0][2]-2.,taps[-1][2]+2.
    index=g.mad(y,1./(yb-ya),-ya/(yb-ya))
    stops=g.node('ValToRGB',index,label='Toe positions and launch times')
    ramp=stops.color_ramp
    ramp.interpolation='CONSTANT'
    ramp.elements.remove(ramp.elements[1])
    prev=None
    for mark in taps:
        f,x0,y0=mark
        dt=B.sec(f)-ref
        x0-=B.CURRENT[0]*dt
        y0-=B.CURRENT[1]*dt
        k=ramp.elements[0] if prev is None else ramp.elements.new(((prev+y0)*.5-ya)/(yb-ya))
        # Slight contacts give less spray and a smaller ripple. Keep the
        # strength with the measured position and time in the fourth channel.
        load=(DROPS_PER_TOUCH[B.EGRET_TOUCH.index(mark)]/max(DROPS_PER_TOUCH))**1.8
        k.color=(x0-270.,y0+370.,dt+1.,load)
        prev=y0
    x0,y0,dt=g.sep(stops.outputs['Color'])
    strength=stops.outputs['Alpha']
    rel=g.vec('SUBTRACT',stream,g.xyz(g.add(x0,270.),g.add(y0,-370.),Z))
    seconds=g.math('SUBTRACT',g.add(t,1.-ref),dt)
    r=g.vec('LENGTH',rel)
    r=g.mul(r,g.mad(strength,-.29,1.29))
    uv=g.xyz(g.mul(r,1./TOE_RADIUS),g.mul(seconds,1./TOE_DURATION),0.)
    impulse,air,_=g.sep(g.image(toe_pulse(),uv,'EXTEND'))
    slope=g.add(impulse,-128/255.)
    return g.scale(g.vec('NORMALIZE',rel),g.mul(slope,strength)),g.mul(air,strength)


def hydraulics(coll):
    reach=Reach()
    du,dv,dy,dx=HULL_STEPS
    side=np.r_[np.arange(0.,2.27,du),np.arange(2.30,4.51,dv),np.linspace(4.61,11.1,46)]
    fore=np.r_[np.arange(-28.,-10.,dy),np.arange(-10.,3.,dx),np.linspace(3.,6.8,BOW_ROWS)]
    reach.vessel((2,2),B.boat_pos,B.BOAT_AZ,np.r_[-side[:0:-1],side],fore,wash)
    for i in range(len(B.SKIFFS)):
        reach.vessel(((3,2),(4,1),(4,0))[i],lambda f:B.skiff_pos(i,f),B.SKIFF_AZ[i],
                     np.linspace(-3.,3.,SKIFF_GRID[0]),np.linspace(-9.,3.,SKIFF_GRID[1]),lambda x,y:skiff_train(x,y,i))
    span=wading_lattice(reach)
    obj=reach.make(coll)
    herd_waves(obj,span)
    return obj


def wind_chart(g):
    x,y=np.meshgrid(np.linspace(40,535,WIND_SAMPLES[0]),np.linspace(-531.,36.,WIND_SAMPLES[1]))
    xx=x+1.73*np.sin(.29*y+.11*x)+.61*np.cos(.71*y-.44*x)
    yy=y+2.34*np.sin(.29*x-.11*y)+.73*np.cos(.46*y+.56*x)
    gust=peak(xx,yy,CATSPAWS)
    lee=peak(xx,yy,SHELTER)
    field=.065+.56*smooth(yy,-362.,-222.)
    field=np.maximum(field,smooth(x,310.,510.)*.43)
    field=np.maximum(field,smooth(-y,430.,520.)*.38)
    exposure=1.-smooth(lee,.03,.62)
    # The palm islet shelters a long, broken wind shadow. Beyond its edge
    # the cross chop opens, catching small pieces of full sun.
    slip=peak(x+.61*(xx-x),yy,((251.,-265.,10.,19.,.02),(268.,-284.,12.,19.,.14)))
    soft=smooth(slip,.08,.86)
    exposure*=1.-.24*soft
    # Water recirculates in the oval lee of the upstream spit.
    inlet=peak(xx,yy,((255.,-286.,5.3,8.8,-.06),))
    fetch=.002+np.maximum(gust,field)*exposure*(1.-.42*inlet)
    chart=packed('North breeze',fetch,exposure,soft)
    uv=g.vec('MULTIPLY',g.sum(g.p,(-40.,531.,0.)),(1./495.,1./567.,0.))
    # Calmer behind the reeds and the tall grove. A narrow return current
    # keeps the shoal margin alive even when the centre is very still.
    still=smooth(peak(xx,yy,BACKWATERS),.06,.81)
    wide=smooth(peak(xx,yy,FETCHES),.012,.83)*(1.-still)
    # Reed Island breaks the chop and leaves a wide lane for the flock.
    open_lane=peak(xx,yy,((267.,-365.,18.,41.,-.035),(265.,-405.,21.,26.,.18)))
    wide*=1.-.89*smooth(open_lane,.17,.94)
    # The lee extends around the outer edge of the point.
    wide*=1.-.84*peak(x,y,((216.,-380.,9.2,5.4,.72),))
    # Thin tails of riffles travel east of the palm spit.
    wide*=1.-.31*peak(xx,yy,((217.,-319.,26.,25.,-.16),))
    rim=peak(xx,yy,((198.,-374.,8.,16.,.32),(203.,-396.,13.,13.,.20),
                    (212.,-380.,3.,18.,-.09),(223.,-388.,7.,11.,.11)))
    # Water skirting the point drags narrow, separated patches of ripples
    # towards the crossing. Mild refraction across the shallows breaks the
    # otherwise parallel crests even between the two groups.
    rim=np.maximum(rim,peak(xx,yy,((209.,-373.,6.,3.4,-.15),(217.,-385.,7.,3.5,-.07),
                    (239.,-356.,4.4,7.6,.06),(199.,-359.,13.,10.,.22))))
    rim*=1.-.85*smooth(peak(x,y,((201.,-388.,6.4,10.,.14),)),.10,.74)
    rim*=1.-.62*peak(x,y,((217.,-379.,8.,4.3,1.1),))
    sheet=packed('Refracted chop',wide,still,rim)
    return (*g.sep(g.image(chart,uv,'EXTEND')),*g.sep(g.image(sheet,uv,'EXTEND')))


# ---- Water optics ------------------------------------------------------------
def aeration():
    """Coverage of air cells in a fragment of breaking water, metres.
    Keep the wetted borders between cells more transparent than the centres.
    The coverage is sampled only on the bow curl, oar eddy and toe contacts.
    """
    rng=np.random.default_rng(SEED+71)
    u=rng.random
    n=AIR_SIZE
    cells=np.zeros((n,n),np.float32)
    scale=n/AIR_EXTENT
    q=np.arange(-10,11)
    x,y=np.meshgrid(q,q)
    for _ in range(AIR_CELLS):
        ix,iy=rng.integers(0,n,2)
        radius=(.0016+.014*u()**3)*scale
        d=np.hypot(x+u(),y+u())/radius
        value=np.minimum(1.,np.maximum(0.,(1.-d)*radius+.5))
        value*=(.55+.45*u())*(1.-.59*np.exp(-d*d*3.))
        p=np.ix_((iy+q)%n,(ix+q)%n)
        cells[p]=np.maximum(cells[p],value)
    return packed('Entrained air',cells,0.,0.)


def air_fraction(g,t,foam):
    # The moving pressure field sets the envelope. Cells shear off the
    # passing crest and are left floating in the river frame.
    p=g.vec('SUBTRACT',g.p,g.scale(B.CURRENT,t))
    flecks=g.sep(g.image(aeration(),g.scale(p,1./AIR_EXTENT)))['X']
    rims=g.ramp(g.noise(p,18.,2),.39,.645,.04,.93)
    streak=g.ramp(g.noise(p,4.2,2),.34,.64,.37,1.09)
    broken=g.math('MINIMUM',1.,g.add(g.mul(streak,rims),g.mul(flecks,1.15)))
    # A few eddies of entrained air, small enough to catch only on
    # occasional wavelets around the legs, muzzle or tail.
    cuff=g.mul(g.read('microbubbles'),g.ramp(broken,.57,.93))
    return g.add(cuff,g.mul(broken,g.add(foam,g.read('foam'))))


def interface(coll):
    obj=hydraulics(coll)
    g=Graph('Fresh water')
    t=g.clock()
    drift,rough=breeze(g,t)
    toe,foam=egret_rings(g,t)
    normal=g.vec('NORMALIZE',g.sum(g.geo['Normal'],drift,toe))
    water=g.node('BsdfGlass',(.995,1.,1.),rough,IOR,normal,distribution='GGX')
    water.label='Air / water interface'
    # Direct illumination can pass through to the bed. The reflected branch
    # stays fully specular, so shadow only takes from light returning through silt.
    froth=air_fraction(g,t,foam)
    bubbles=g.node('BsdfDiffuse',(.716,.783,.724),.22)
    lip=g.node('MixShader',froth,water.outputs[0],bubbles.outputs[0])
    sh=g.node('LightPath').outputs['Is Shadow Ray']
    pass_light=g.node('BsdfTransparent',(.91,.96,.96))
    opt=g.node('MixShader',sh,lip.outputs[0],pass_light.outputs[0])
    g.put(g.out.inputs['Surface'],opt.outputs[0])
    # A homogeneous suspension inside the closed mesh. Beer attenuation
    # applies on both the illuminating and refracted paths. The warm column
    # and sail shadow arise from scattering the actual sunlight under water.
    beer=g.node('VolumeAbsorption',ABSORPTION_RGB,BEER_DENSITY)
    silt=g.node('VolumeScatter',SILT_RGB,SEDIMENT,ASYMMETRY)
    beer.label='Beer attenuation'
    silt.label='Ambient silt'
    g.mat.cycles.homogeneous_volume=True
    g.put(g.out.inputs['Volume'],g.node('AddShader',beer.outputs[0],silt.outputs[0]).outputs[0])
    g.finish(obj)
    return obj


# ---- The small amounts of water thrown by six pairs of wet toes ---------------
def toe_beads(coll):
    g=Graph('Air in spray')
    clear=g.node('BsdfGlass',(.998,1.,1.),.07,IOR)
    air=g.node('BsdfDiffuse',(.71,.79,.78),.28)
    g.put(g.out.inputs['Surface'],g.node('MixShader',.46,clear.outputs[0],air.outputs[0]).outputs[0])
    g.arrange()
    rng=np.random.default_rng(SEED+372)
    u=rng.uniform
    for tap,((f,x,y),count) in enumerate(zip(B.EGRET_TOUCH,DROPS_PER_TOUCH)):
        # Sharp bead at the head, drawn tail to the ligament just breaking.
        pts=[]; faces=[]; info=[]
        vel=B.velocity(lambda t:B.egret_pos(tap,t),f)
        direction=math.atan2(vel[1],vel[0])
        for j in range(count):
            a=direction+u(-1.41,1.41)
            co,si=math.cos(a),math.sin(a)
            spread=u(.19,1.48)
            vz=u(.67,2.02)
            r=u(.002,.0085)*(1.68 if j<8 else 1.)
            offx=u(-.096,.064)
            offy=u(-.06,.06)
            info.append((len(pts),u(.0,.046),spread*co,spread*si,vz,r,offx,offy))
            for k,(dz,rad) in enumerate(((-1.82,.16),(-.13,1.),(.71,.8),(1.,.21))):
                for w in range(5):
                    ang=math.tau*w/5.
                    pts.append((rad*math.sin(ang),rad*math.cos(ang),dz))
                    if k:
                        b=len(pts)-1-w
                        s=(w+1)%5
                        faces.append((b-5+s,b-5+w,b+w,b+s))
            o=info[-1][0]
            faces.append(tuple(range(o,o+5)))
            faces.append(tuple(reversed(range(o+15,o+20))))
        # Between impulses the tiny beads lie below the optical surface.
        # Retain non-degenerate triangles for the deformation blur BVH.
        shape=np.array(pts)
        rest=shape*.00018
        for j,_,_,_,_,_,x0,y0 in info:
            rest[j:j+20]+=np.array((x0,y0,-.086))
        me=bpy.data.meshes.new('RIVER_Toe splash %02d'%tap)
        me.from_pydata(rest.tolist(),[],faces)
        me.update()
        me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
        me.materials.append(g.mat)
        ob=bpy.data.objects.new(me.name,me)
        ob.location=(x,y,Z)
        coll.objects.link(ob)
        ob.shape_key_add(name='RIVER_Under water')
        keys=me.shape_keys
        keys.name='RIVER_Ejection %02d'%tap
        # Local keys with fixed topology. No visibility switches at the cut-in.
        for n in range(SPRAY_FRAMES):
            cloud=rest.copy()
            for j,t0,vx,vy,vz,r,x0,y0 in info:
                t=n/B.FPS-t0
                h=vz*t-4.905*t*t
                if h<-.07:continue
                radius=max(.00018,r*smooth(h,-.056,0.))
                bead=shape[j:j+20]*radius
                bead[:,2]*=1.+1.15*max(0.,1.-t*10.)
                bead[:,0]+=bead[:,2]*vx*.52
                bead[:,1]+=bead[:,2]*vy*.52
                cloud[j:j+20]=bead+(x0+t*vx,y0+t*vy,h)
            k=ob.shape_key_add(name='RIVER_Throw %02d'%n,from_mix=False)
            k.data.foreach_set('co',np.asarray(cloud,np.float32).ravel())
            for j,v in ((-1,0.),(0,1.),(1,0.)):
                k.value=v
                k.keyframe_insert(data_path='value',frame=f+n+j)
        linear(keys.animation_data.action,'Egret %02d'%tap)


def build():
    coll=bpy.data.collections.new('RIVER')
    bpy.context.scene.collection.children.link(coll)
    floor(coll)
    interface(coll)
    suspension(coll)
    hoof_silt(coll)
    flotsam(coll)
    toe_beads(coll)
