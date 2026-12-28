"""Aeolian sand and broken limestone in the surveyed plateau mesh.
All distances are metres in world space. The river seam, caravan's
footprints, foundations and line of the quarry remain surveyed seats.
"""
import bpy, base, math, random
import numpy as np
from mathutils import Vector, Euler
from mathutils.bvhtree import BVHTree
from region_desert_ground import s, field
from shot_s1_stone import _read, _write, _grade

# x, y, height, half-length, lee aspect, curvature, slope
CRESTS=(
    (97,-177,3.44,79,324,16,23.7),(48,-152,1.13,38,309,12,27.8),
    (9.8,-128.,1.32,23.,330,6.2,32.8),(-78,-158,.64,60,300,14,20),
    (51,-259,4.36,83,312,16,25),(-20,-272,.91,80,298,20,21),
    (34,-338,.83,72,304,16,21),(-38,-347,2.57,89,291,21,19),
    (-122,-352,1.2,80,302,20,20),(62,-398,.79,50,304,12,18),
    (-30,-418,.7,60,300,14,19),(-103,-243,2.4,73,320,17,24),
    (-190,-210,1.24,85,300,22,21),(-176,-110,2.5,70,306,18,29),
    (-224,-19,4.7,89,296,26,31),(-230,-400,2.8,80,300,20,24),
    (76,-313,1.3,28,204,5,30),(43,-378,.8,32,207,7,30),
    (110,-280,1.1,29,211,7,30))
TOMBS=((2,-150,0,12,27,3.92),(-26,-152,0,12,40,3.73),(-49,-149,0,12,40,3.59),
       (-72,-152,0,12,40,3.95),(-95,-150,0,12,40,3.64))
# The bed disappears below the sand in between the exposed ribs.
PAVEMENT=((104,-204,72,-202,6.),(67,-198,24,-207,8.3),(-12,-197,-89,-202,5.7),
          (12,-228,-24,-245,6.),(179,-4,151,-23,7.3),(150,-21,126,-22,5.2),
          (138,-143,119,-131,4.8),(149,-103,169,-105,5.),(147,-148,160,-144,3.6),
          (-417,85,-424,144,9.),(-351,142,-322,198,10.),(-266,111,-241,160,8.5),
          (-227,65,-216,94,4.5),(-162,-57,-154,-13,7.1),
          (86,-229,62,-244,6.4),(46,-212,34,-215,4.7))
WALLS=((86,-278,16,30,2.34),(80,-284,12,118,1.55),(108,-246,14,40,2.23),
       (103,-252,11,125,1.66),(40,-352,14,20,5),(34,-360,10,110,4),
       (20,-392,12,30,5),(58,-322,10,100,4))
OUTCROPS=((-1140,-181,145,40),(-763,-471,96,32),(-545,-521,62,25),
          (-618,-152,91,29),(-771,105,73,38),(-350,177,92,38),
          (-1366,360,117,39),(-550,33,74,29),(-974,-671,144,54),
          (-384,-640,92,39),(-156,-978,143,64),(-94,-1160,123,42),
          (-151,-621,71,25),(-59,-559,72,31))


def profile(y,col=1):
    vals,inv=np.unique(y,return_inverse=True)
    return np.array([base.section(float(a))[col] for a in vals])[inv]

def terrace(y):
    return 5.6*np.sin(.065*y+.79)+3.7*np.cos(.115*y)+1.2*np.sin(.235*y+.3)

def dunes(x,y):
    air=np.zeros_like(x)
    for j,(a,b,h,length,angle,bend,grade) in enumerate(CRESTS):
        i=np.flatnonzero((abs(x-a)<length*1.17+h*7)&(abs(y-b)<length*1.17+h*7))
        if not len(i):continue
        ex,ey=x[i]-a,y[i]-b
        c,d=math.cos(math.radians(angle)),math.sin(math.radians(angle))
        u=(ex*c-ey*d)/length
        phase=.9+1.73*j
        bow=bend*u*u*(1.+.105*np.sin(6.*u+phase))
        w=ex*d+ey*c-bow+length*(.027*np.sin(4.2*u+phase)+.008*np.sin(11*u+.4*j))
        w+=.124*np.sin(.415*ey+.12*ex)+.21*np.sin(.27*ex+.086*ey)
        H=h*s((1.-abs(u))/(.84+.10*np.sin(phase)))*(1.+.103*np.sin(5.*u+j*1.3)+.024*np.cos(11.*u-2*j))
        if j==1:
            w=ex*d+ey*c-bend*u*u+.31*np.sin(4.81*u+.2)+.095*np.cos(12.9*u)
            H=h*np.maximum(0.,1.-(u-.07)**2)**1.53*(1.+.075*np.cos(8.*u+.4))
        if j==2:
            # The western dune has a single sweeping slip face. A
            # gentler stoss slope feeds both of the tapered horns.
            w=ex*d+ey*c-bend*u*u+.12*np.sin(5.4*u+.2)+.057*np.cos(13.1*u+.5)
            H=h*(np.maximum(0.,1.-u*u)**1.62)*(1.+.037*np.cos(8.1*u+.32))
        scale=.23*h+.77*H
        v=w*math.tan(math.radians(grade))/scale
        # Below the sharp break, the slip face merges gradually into
        # the swept surface. The wings die out in softer shoulders.
        if (grade>=24 and h>=1.82) or grade>=30:v*=.77+.24*s((.81-abs(u))/.42)
        apron=.61*scale+.47*h
        ramp=s(1.+w*(.094+.009*np.sin(4*u+j))/apron)
        if (grade>=24 and h>=1.82) or grade>=30:
            # A narrow crest with a planar slip and a rounded toe.
            lee=1.-np.sqrt(np.maximum(0.,v)**2+.0016)+.04
            lee=np.where(lee<.15,(np.maximum(0.,lee+.15)**2)/.6,lee)
        else:lee=s(1.-v/1.5)
        if j in (0,1):
            # On the long eastern lip, the avalanche face flattens
            # smoothly into the spreading foot. A few grains creep
            # down in narrow tongues at the outer margin of the slip.
            windward=s(1.+w*(.092+.013*np.sin(4.*u+j))/apron)
            ramp=.67*windward+.33*np.clip(1.+.13*w/apron,0.,1.)**2
            drop=np.maximum(v,0.)
            breadth=1.62+.19*np.sin(11.*u)+.11*np.cos(17.*u+.84)
            lee=np.maximum(0.,1.-drop/breadth)**breadth
        bank=H*np.where(w<0.,ramp,lee)
        old=air[i]
        # A sand tongue laps over the foot of the preceding swell.
        overlap=np.clip(1.-abs(bank-old)/1.6,0.,1.)**2
        air[i]=np.maximum(bank,old)+.4*overlap*s(np.minimum(old,bank)/.8)
    return air


def reshape(x,y,z,edge,coarse,fine):
    d=edge-x
    d1=np.maximum(abs(x),abs(y))-115.
    d2=np.maximum(abs(x+340.),abs(y+300.))-107.5
    keep=s((d1-.8)/16.)*s((d2-.8)/17.)*s((d-4.)/17.)
    keep*=s((y-base.scarp_y(x)-34.)/18.)*s((161.-y)/39.)*s((x+355.)/39.)
    for a,b,_,w,l,_ in (base.STEP,base.RUBBLE,*base.TWINS):
        gap=np.maximum(abs(x-a)-w/2,abs(y-b)-l/2)
        keep*=s((gap-(1.8 if b>-145 else 5.2))/12.)
    along=(x-y-328.)*.707107
    across=(x+y+8.)*.707107
    dist=np.hypot(np.maximum(abs(along)-18,0.),across)
    keep*=s((dist-5.4)/11.)*s((np.hypot(x-161.2,y+174.75)-4.)/12.)
    # Lay the scarp back only on the village reach. The last dry strip
    # runs exactly to the original contour of the cultivated land.
    # The upper bench sweeps round the eastern end of the necropolis,
    # behind the caravan and down towards the paired courts. The old
    # abrupt drop survived in this return when seen from the water.
    reach=s((y+436.)/30.)*s((-y-169.)/60.)*s((146.-d)/32.)*keep
    w=d-terrace(y)*s(d/31.)*(.76+.24*np.cos(.093*d))
    ledge=np.interp(w,(0,8,30,35,62,67,112,135),(-25,-23.2,-17.5,-14.8,-10.2,-7.6,-2.2,0))
    ledge+=(profile(y,2)+25.)*s((24.-d)/24.)+.29*coarse+.095*fine
    # Rounded lips are exposed at the two bands of stone. The
    # smoother alluvial ramps between them carry thin ribs of drift.
    steps=np.exp(-((w-33.)/7.)**2)+np.exp(-((w-65.)/7.)**2)
    ledge+=steps*(.67*coarse+.26*fine+.23*np.cos(.33*y-.17*x))
    ledge+=.36*np.cos(.151*y+.254*x+.76*coarse)*s((w-10.)/13.)
    smooth=s((d-47.)/24.)*keep*s((y+451.)/43.)*s((151.-x)/15.)
    # Flatten old wind arcs and channels under this drift, leaving a
    # little of the underlying stone and preserving all bearing pads.
    surface=z+smooth*(.28*coarse+.093*fine-np.clip(z,-1.,8.))*.94
    surface+=(ledge-surface)*reach
    hummock=dunes(x,y)
    # Only stray drift enters the surviving courts. Accumulate deeper
    # lobes at individual east jambs and broken corners.
    apron=np.ones_like(x)
    fills=np.zeros_like(x)
    for j,(a,b,_,width,length,_) in enumerate((*TOMBS,base.SHRINE)):
        dx,dy=x-a,y-b
        gap=np.maximum(abs(dx)-width*.5,abs(dy)-length*.5)
        if j<5:
            # Bearings are level across each seat, with an apron of
            # blown sand up against the damaged outer corners.
            pad=s((3.6-gap)/2.5)
            surface*=1.-pad
            apron*=s((gap-.17)/4.)
            lip=(.31+.126*coarse+.11*fine+.092*np.cos(.37*dy+j))
            lee=np.exp(-((dx-5.)/5.8)**2-((dy-(-1)**j*length*.415)/8.4)**2)
            fills=np.maximum(fills,s((6.3-gap+coarse)/6.7)*(lip+.63*lee))
            continue
        apron*=s((gap-.25)/14.)
        lip=1.13+.42*np.cos(.23*dy+j)+.23*coarse
        lee=np.exp(-((dx-5.)/7.2)**2-((dy-(1 if j%2 else -1)*17.)/10.8)**2)
        height=lip+(1.94 if j in (1,2,4) else .77)*lee
        fills=np.maximum(fills,s((10.-gap+1.72*coarse+.55*fine)/10.)*height)
    h=np.maximum(hummock*apron,fills)*keep
    h=np.where(h>8.56,8.56+.53*np.tanh((h-8.56)/.53),h)
    surface+=h
    # The low drift at the scarp must bury the inland end of the
    # projecting limestone shelves, including their northern return.
    shoulder=s((y+436.)/20.)*s((-y-382.)/19.)*s((x-27.)/19.)*s((94.-x)/20.)
    toe=-1.08-.046*(y+408.)-.016*np.maximum(0.,x-60.)**1.82+.31*coarse+.09*fine
    surface+=shoulder*np.maximum(0.,toe-surface)
    return surface,reach,h

def sediments(me,x,y,z,edge,rise,riser):
    from region_desert_surface import SOIL,BED,RELIEF,TRAIL
    coarse=field(x,y,39,21)
    grain=field(x,y,6.7,11)
    seam=s((edge-x-.75)/8.)
    near=s((x+421.)/165.)*s((y+561.)/172.)*s((202.-y)/102.)
    far=1.-near
    # Irregular islands of desert varnish. Independent strata cross
    # under the plain. Soften their edges in the distant uplands.
    patches=field(x+coarse*22.,y+coarse*16.,121,97)+.51*field(y,x,73.,4)+.14*grain
    scuffs=field(x*1.33+y*.84,y*1.74,56.,14)+.63*field(x,y,16.,112)
    haze=s((np.hypot(x+80.,y+120.)-545.)/1250.)
    reg=s((patches+.204-.14*coarse+.19*scuffs)*1.94)*far*(1.-.42*haze)
    foot=np.maximum(abs(x+340.),abs(y+300.))-107.5
    reg*=.24+.76*s((foot-6.+coarse*5.)/31.)
    # Finer quartz and pale shell grit climb the windward ramps.
    mobile=s(.25+rise*.117+.19*coarse+.092*grain)
    pale=np.array((.423,.271,.151))+mobile[:,None]*(.161,.123,.074)
    pale*=1.+(.109*coarse+.042*grain)[:,None]
    # The lee bank has a coarser, slightly deeper iron stain.
    pale+=riser[:,None]*(-.024,-.014,-.006)
    pale+=(np.array((.498,.336,.222))-pale)*far[:,None]
    pale+=(np.array((.164,.140,.123))-pale)*reg[:,None]
    pale*=1.+(.216*scuffs*far)[:,None]
    flats=s((32.-x)/127.)*s((y+436.)/137.)*(1.-far)
    old=s(.42+.53*scuffs+.18*grain-.48*s(rise/4.))
    pale+=(np.array((.208,.157,.129))-pale)*(.77*flats*old)[:,None]
    band=np.zeros_like(x)
    for a,b,c,d,r in PAVEMENT:
        dx,dy=c-a,d-b
        u=np.clip(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy),0,1)
        dist=np.hypot(x-a-u*dx,y-b-u*dy+2.5*coarse+1.2*grain)
        band=np.maximum(band,s(1.19-dist/r+.31*grain+.36*coarse))
    toe=s((13.-(np.maximum(abs(x),abs(y))-115.))/14.+.29*grain)
    band=np.maximum(band,.42*toe*s(.27+scuffs+.38*grain))
    inset=edge-x-terrace(y)*(.76+.24*np.cos(.093*(edge-x)))
    for j,level in enumerate((33.,65.,112.)):
        erosion=s(1.21-abs(inset-level-1.8*coarse-1.35*grain)/12.+.29*grain)
        erosion=np.maximum(erosion*.67,s(1.05-abs(inset-level+.47+grain)/6.8+.313*grain))
        tint=s(.82+.28*coarse+.25*np.cos(.171*y+j))
        band=np.maximum(band,erosion*riser*tint*(.997 if j<2 else .46))
    # Patches of uncemented quarry fines reach down the aprons.
    debris=field(x*.93+.48*y,y*1.43-.13*x,9.1,24)
    talus=s(.33+.77*debris+.53*grain)*s(.24+.67*band)
    band=np.maximum(band,.72*talus*riser)
    # Thin sheets of wind-blown sand cut across gravelly old rock.
    wash=field(x*2.12+y*.47,y*.442-x*.05,13.,297)
    chalk=(.24*grain+.33*wash+.19*coarse)*s((rise-.15)/1.43)
    pale*=1.+.175*chalk[:,None]
    pale+=(np.array((.193,.154,.129))-pale)*band[:,None]
    dust=me.attributes.new('S1_Drift','FLOAT_VECTOR','POINT')
    _write(dust.data,'vector',np.stack((seam*(1.-band)*near,seam*far,flats+reg),axis=1))
    for label in (SOIL,BED,RELIEF,TRAIL):
        a=me.attributes[label]
        v=_read(a.data,'vector',3)
        if label==TRAIL:
            v[:,2]*=1.-seam
        elif label==SOIL:
            v[:,0]+=seam*(.17*reg+.68*band-.89*v[:,0])
            v[:,1]=np.maximum(v[:,1],.58*seam*near*s(.28+coarse+.12*grain))
            v[:,2]*=1.-seam
        elif label==BED:
            v+=(pale-v)*seam[:,None]*(.96+.032*far[:,None])
            # Windblown fines reach just past the bottom terrace. The
            # last half metre is level and catches more raking light.
            d=edge-x
            veil=_village(y)*s((4.28-d+.65*grain)/5.33)
            v+=veil[:,None]*((.096,.066,.036)-s(1.-abs(d[:,None])/.63)*(.046,.030,.017))
        else:
            v[:,1]+=seam*(.16*reg+.62*band-.83*v[:,1])
            v[:,0]*=1.-seam*.69
        _write(a.data,'vector',v)

def _village(y):
    return s((y+461.)/42.)*s((-y-197.)/36.)

def _orchard():
    # Continue this thin dust layer across the shared edge. Here it is
    # over the much darker bank shader and fades into the first furrows.
    bank=bpy.data.objects.get('BANKS_West_bank')
    if not bank or 'BANKS_albedo' not in bank.data.attributes:return
    me=bank.data
    x,y,z=_read(me.vertices,'co',3).astype(float).T
    ys=np.asarray(base.SEAM_YS)
    d=x-np.interp(y,ys,[base.seam_x(k) for k in ys])
    veil=_village(y)*s(1.-abs(d)/.01)*s((z+27.)/1.5)
    data=me.attributes['BANKS_albedo'].data
    col=_read(data,'color',4)
    col[:,:3]+=veil[:,None]*(.18,.116,.068)
    _write(data,'color',col)
    me.update()

def drift(material):
    # On the mobile sand only, let the gusts comb longer ribbons
    # through the coarser ground. Continue the fine structure of the
    # desert pavement far beyond the small cells of the near survey.
    import sky
    from shot_s1_stone import _principled
    from region_desert_surface import BED
    t=sky._T(material.node_tree,'S1_Drift_')
    p=t.new('ShaderNodeNewGeometry').outputs['Position']
    near,far,stony=t.sep(t.new('ShaderNodeAttribute',attribute_name='S1_Drift').outputs['Vector'])[:3]
    bed=t.new('ShaderNodeAttribute',attribute_name=BED).outputs['Vector']
    target=_principled(material).inputs['Base Color']
    old=target.links[0].from_socket
    gust=t.noise(p,.025,detail=2.2,rough=.49).outputs['Color']
    bent=t.vmath('ADD',p,t.vmath('SCALE',gust,scale=8.25))
    x,y,z=t.sep(bent)[:3]
    # Northerly gusts fan a little in the lee. Two widths of sand
    # stream at the same angle, broken up by patches of coarse grit.
    axis=t.math('MULTIPLY_ADD',y,-.238,x)
    axis=t.math('MULTIPLY_ADD',t.noise(p,.009,detail=1.33).outputs[0],14.,axis)
    along=t.xyz(axis,t.math('MULTIPLY',y,.063),t.math('MULTIPLY',z,.14))
    wind=t.noise(along,.242,detail=2.4,rough=.52).outputs['Fac']
    hairs=t.noise(along,.783,detail=1.63,rough=.45).outputs['Fac']
    dye=t.math('MULTIPLY_ADD',wind,.72,t.math('MULTIPLY',hairs,.28))
    veil=t.math('MULTIPLY',near,t.ramp(dye,.28,.72,.105,.45))
    skin=t.mix(veil,old,t.vmath('SCALE',bed,scale=.92))
    tint=t.math('MULTIPLY_ADD',near,t.ramp(dye,.31,.692,-.167,.191),1.)
    swept=t.vmath('SCALE',skin,scale=tint)
    # Iron-darkened stone that breaks through the sheets. Thin
    # pale streaks run down the exposed slopes.
    q=t.vmath('MULTIPLY',bent,(.95,1.09,1.41))
    flint=t.noise(q,.108,detail=4.3,rough=.68).outputs[0]
    rock=t.mix(t.ramp(flint,.314,.633),(.696,.69,.694),(1.25,1.21,1.16))
    strength=t.math('MULTIPLY_ADD',far,.45,t.math('MULTIPLY',stony,.585),clamp=True)
    t.link(t.vmath('MULTIPLY',swept,t.mix(strength,(1.,1.,1.),rock)),target)

def ripples(material):
    """A second, transverse grain where bare sand has room to gather.
    Fade the relief once ripple spacing falls below a couple of pixels."""
    import sky
    from shot_s1_stone import _principled
    t=sky._T(material.node_tree,'S1_Saltation_')
    p=t.new('ShaderNodeNewGeometry').outputs['Position']
    x,y,z=t.sep(p)[:3]
    mobile=t.sep(t.new('ShaderNodeAttribute',attribute_name='S1_Drift').outputs['Vector'])[0]
    reach=t.ramp(t.new('ShaderNodeCameraData').outputs['View Distance'],43.,104.,1.,0.)
    cross=t.math('MULTIPLY_ADD',x,.238,y)
    ripple=t.math('MULTIPLY_ADD',t.noise(p,.38,detail=1.64,rough=.51).outputs[0],.31,cross)
    v=t.xyz(t.math('MULTIPLY',x,.147),ripple,t.math('MULTIPLY',z,.21))
    fine=t.noise(v,3.35,detail=1.04,rough=.343).outputs[0]
    gust=t.noise(p,.082,detail=2.6,rough=.62).outputs[0]
    weight=t.math('MULTIPLY',mobile,t.math('MULTIPLY',reach,t.ramp(gust,.365,.637,.036,.619)))
    bump=t.new('ShaderNodeBump')
    target=_principled(material).inputs['Normal']
    if target.is_linked:t.link(target.links[0].from_socket,bump.inputs['Normal'])
    bump.inputs['Distance'].default_value=.032
    t.link(weight,bump.inputs['Strength'])
    t.link(fine,bump.inputs['Height'])
    t.link(bump.outputs[0],target)

def relief(me,verts):
    x,y,z=verts.astype(float).T
    edge=profile(y)
    swell=field(x,y,21.,11)
    fine=field(x,y,5.,35)
    selected=(x>-364)&(y>-493)&(y<166)&(x<203)&(z>-27.99)
    dune=np.zeros_like(x)
    step=dune.copy()
    z[selected],step[selected],dune[selected]=reshape(x[selected],y[selected],z[selected],
                edge[selected],swell[selected],fine[selected])
    # Loess lies against the lowest pale course, thinning to isolated
    # pockets around the side facing the wind. Retain exposed headers.
    dx,dy=x-base.P2[0],y-base.P2[1]
    foot=np.maximum(abs(dx),abs(dy))-.5*base.P2_BASE
    toe=s((foot+13.)/8.)*s((14.-foot+2.6*swell)/15.)
    pile=.33+2.67*s(.51+.56*swell+.125*fine+.139*np.sin(.099*dx+.082*dy))
    z+=toe*np.minimum(3.45,pile)
    for j,(a,b,r,l) in enumerate(OUTCROPS):
        near=(abs(x-a)<r*1.8)&(abs(y-b)<l*1.7)
        u,v=(x[near]-a)/r,(y[near]-b)/l
        dist=np.hypot(u,v+.38*u)+.31*swell[near]
        z[near]+=s((1.-dist)*2.26)*(2.86+1.13*math.sin(j)+.9*fine[near])
    sediments(me,x,y,z,edge,dune,step)
    new=verts.copy()
    new[:,2]=z
    print('S1 aeolian relief',round(dune.max(),2),round(step.max(),2))
    return new

def surface(me,verts):
    me.calc_loop_triangles()
    indices=np.empty((len(me.loop_triangles),3),dtype='i')
    me.loop_triangles.foreach_get('vertices',indices.ravel())
    return BVHTree.FromPolygons(verts.tolist(),indices.tolist(),all_triangles=True)

def slip_faces(me,verts):
    # The south survey is a 1.6 m grid. At the lip a single cell
    # formerly cast a stair-step shadow. Split only the exposed sand
    # before evaluating the analytic heights, including the soft toe.
    import bmesh
    x,y,z=verts.T
    mark=(x>-61.)&(x<117.)&(y<-117.)&(y>-184.)
    ids=np.empty((len(me.edges),2),'i')
    me.edges.foreach_get('vertices',ids.ravel())
    bm=bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    edges=[bm.edges[int(k)] for k in np.flatnonzero(mark[ids].all(axis=1))]
    bmesh.ops.subdivide_edges(bm,edges=edges,cuts=3,use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return _read(me.vertices,'co',3)

def seat(lo,hi):
    for ob in bpy.data.collections['DESERT'].all_objects:
        if ob.type!='MESH' or not ob.data.attributes.get('DESERT_size'):continue
        me=ob.data
        verts=_read(me.vertices,'co',3)
        for pt in verts:
            ray=(pt[0],pt[1],70)
            a=lo.ray_cast(ray,(0,0,-1))[0]
            b=hi.ray_cast(ray,(0,0,-1))[0]
            if a is not None and b is not None:
                pt[2]+=b.z-a.z
        _write(me.vertices,'co',verts)
        me.update()


def mastabas():
    # Set both the loose outer skin and the rubble heart down on
    # the same pad. Preserve the actual broken corners and recesses.
    import region_ruins
    lids=Scree(None)
    lids.r=random.Random(77024)
    u=lids.r.uniform
    for j,(x,y,z,width,length,height) in enumerate(TOMBS):
        for part in ('Fill','Stones'):
            ob=bpy.data.objects.get('RUINS_Mastaba_%02d_%s'%(j+1,part))
            if not ob:continue
            ob.location=(x,y,-.034)
            ob.rotation_euler.z=math.radians((2.1,-1.82,2.65,-.84,-3.24)[j])
            ob.scale=(1.,length/40.,height/base.MASTABAS[j][5])
            if part=='Fill':
                # Wind-packed rubble in the collapsed shafts. The
                # irregular perimeter and broken corners stay exposed.
                xyz=_read(ob.data.vertices,'co',3)
                dx,dy,h=xyz.T
                H=base.MASTABAS[j][5]
                rim=s((4.95-abs(dx))/1.08)*s((18.74-abs(dy))/1.75)
                cap=H-.551+.101*field(dx,dy,3.42,81+j)+.042*field(dx,dy,1.26,61+j)
                h+=np.maximum(0,cap-h)*rim*s((h+.22)/.42)
                _write(ob.data.vertices,'co',xyz)
                ob.data.update()
                bench=surface(ob.data,xyz)
                # Rebuild a portion of the top bed in broken runs of
                # squared rubble, down into the new seat. Each chip
                # has the same limestone and wear as the faces.
                (a,b,_),_=region_ruins.TOMBS[j]
                l,w,_,_=region_ruins.ROOF_MEASURES[j]
                c,d=math.cos(ob.rotation_euler.z),math.sin(ob.rotation_euler.z)
                row=-16.9
                while row<16.6:
                    depth=u(.772,1.081)
                    t=row+.5*depth
                    row+=depth
                    along=-3.85+u(-.48,.18)
                    while along<3.62:
                        width=u(.78,1.22)
                        dx=along+.5*width
                        along+=width
                        # Ragged patches of exposed stone at old breaks,
                        # with longer runs disappearing under the drift.
                        wear=region_ruins.grit(dx,t,.289,j+1.72)
                        drop=max(abs(dx-a)/w,abs(t-b)/l)
                        chance=.373+.623*wear+.37*base.ease(1.49-drop)
                        if abs(dx)>3.8 or lids.r.random()>chance:continue
                        dy=t*length/40.
                        size=(width-.039,depth*length/40.-.028,u(.465,.672))
                        level=height-u(.348,.557)
                        hit=bench.ray_cast((dx,t,H+1.),(0.,0.,-1.))[0]
                        if hit is None or hit.z<H-1.03:continue
                        level=min(level,hit.z*height/H-.034+.064*size[2])
                        pos=(x+dx*c-dy*d,y+dx*d+dy*c,level)
                        angle=(u(-.13,.13),u(-.116,.087),ob.rotation_euler.z+u(-.06,.081))
                        lids.add(pos,size,angle,lids.r.choice((0,0,1)),u(.289,.562))
            if part=='Stones':
                marl=ob.data.attributes.new('S1_Marl','FLOAT','POINT')
                stain=_read(ob.data.attributes['RUINS_lime'].data,'value',1)
                _write(marl.data,'value',np.clip(.527-.297*stain,.12,.62))
            ob.data.update()
    lids.out('Limestone flags')


class Scree:
    """Use the chipped limestone and the very same course instancer as
    the courts. Sample the remeshed bed before each deposit."""
    def __init__(self,bed):
        self.bed=bed
        self.r=random.Random(20946)
        self.reset()
    def reset(self):
        self.points=[]
        self.scale=[]
        self.rot=[]
        self.molds=[]
        self.coat=[]
    def out(self,label):
        if not self.points:return
        me=bpy.data.meshes.new('S1_'+label)
        me.from_pydata(self.points,[],[])
        for key,data,kind in (('RUINS_index',self.molds,'INT'),('RUINS_lime',self.coat,'FLOAT'),
                              ('RUINS_size',self.scale,'FLOAT_VECTOR'),('RUINS_attitude',self.rot,'FLOAT_VECTOR')):
            attr=me.attributes.new(key,kind,'POINT')
            if kind=='INT':attr.data.foreach_set('value',np.array(data,'i'))
            else:_write(attr.data,'vector' if kind=='FLOAT_VECTOR' else 'value',data)
        tone=me.attributes.new('S1_Marl','FLOAT','POINT')
        stain=np.asarray(self.coat)
        soil=.785 if label=='Quarry returns' else .723 if label=='Limestone flags' else 1.037
        _write(tone.data,'value',np.clip(soil*(1.36-1.36*stain),.16,1.))
        me.update()
        ob=bpy.data.objects.new(me.name,me)
        bpy.data.collections['DESERT'].objects.link(ob)
        ob.modifiers.new('S1_Detritus','NODES').node_group=bpy.data.node_groups['RUINS_Lay masonry']
        print('S1',label,len(self.points))
        self.reset()

    def add(self,p,dim,rot,kind,coat):
        self.points.append(tuple(p))
        self.scale.append(dim)
        self.rot.append(tuple(rot))
        self.molds.append(self.r.randrange(*((0,19),(19,57),(57,89),(89,110),(110,134))[kind]))
        self.coat.append(coat)

    def land(self,x,y):
        return self.bed.ray_cast((x,y,55.),(0.,0.,-1.))[:2]

    def fall(self,x,y,length,cream=False):
        r=self.r
        u=r.uniform
        if max(abs(x),abs(y))<115.76+.64*length:return
        if -132.<y<-112. and 120.<x<138. and length>.29:return
        if -180.<y<-122.:
            for a,b,_,w,d,_ in TOMBS:
                if abs(a-x)<.5*w+.72 and abs(b-y)<.5*d+.36:return
        for a,b,_,w,d,_ in (base.STEP,base.RUBBLE,*base.TWINS):
            if max(abs(a-x)-.5*w,abs(y-b)-.5*d)<.58*length:return
        if abs(x+y+8)<7.6 and abs(x-y-328)<28:return
        p,n=self.land(x,y)
        if p is None or n.z<.44 or p.z<-24.35:return
        worn=y<-235.
        size=length*(u(.394,1.03) if worn else u(.49,1.08))
        h=size*(u(.34,.91) if worn else u(.44,.93))
        shape=r.choice(((1,4,2,2) if worn else (1,1,2,4)) if cream else (1,2,2,2,3))
        # Old, near-horizontal bedding shows through some of the
        # slumped banks. The loose chips lie closer to the gradient.
        tilt=.39 if worn else .24
        normal=n.lerp(Vector((0,0,1)),.47 if worn and length>1.2 else 0.).normalized()
        q=Vector((0,0,1)).rotation_difference(normal)@Euler((u(-tilt,tilt),u(-tilt*.79,tilt*.79),u(-3.14,3.14))).to_quaternion()
        # The mobile crests engulf stone from the pyramid's foot.
        # Elsewhere bury at least the bottom quarter of each piece.
        seat=u(.035,.229)
        if -185.<y<-115. and x<117.:
            seat-=.53*base.ease((p.z-.73)/3.44)*base.ease((-y-117.)/11.)
        self.add(p+n*(h*seat),(length,size,h),q.to_euler(),shape,
                 u(.34,.83) if cream else u(.06,.38))
    def spalls(self):
        r=self.r
        u=r.uniform
        for side in (0,1):
            # Sparse apron except where a fall has come off a course.
            feet=[(u(-103,115),u(2,13),u(1.6,6.4)) for j in range(14)]
            for i in range(1390):
                a,d,sigma=r.choice(feet)
                a=r.gauss(a,sigma)
                d=115.8+abs(r.gauss(d*.58,2.39))
                if r.random()<.087:a,d=u(-102,121.),u(116.,138.)
                x,y=(d,-a) if side else (a,-d)
                size=.15+1.69*r.random()**2.46
                self.fall(x,y,size,r.random()<.34)
                if size>.92 and r.random()<.78:
                    for _ in range(r.randint(3,9)):
                        self.fall(x+r.gauss(0,1.41),y+r.gauss(0,1.3),size*r.uniform(.087,.393))
        # Wind reveals the old broken beds in knots. The slow change in
        # strike belongs to the outcrop, the loose ejecta spill past it.
        for a,b,c,d,width in PAVEMENT:
            l=math.hypot(c-a,d-b)
            co,si=(c-a)/l,(d-b)/l
            huge=a<-150
            phase=u(-3.,3.)
            for j in range(int(l*.133)+3):
                t=u(0,1)
                offset=math.sin(7*t+phase)*.28*width+r.gauss(0.,width*.165)
                span=u(.37,.88)*width
                height=2.14 if huge else 1.
                form=u(.76,1.22)
                for i in range(r.randint(94,190) if not huge else r.randint(54,91)):
                    # Gradation toward the fractured margins.
                    u0,v=r.gauss(0.,span*.81),r.gauss(0.,span*.371)
                    rad=math.hypot(u0*.65,v)/span
                    if rad>1.5:continue
                    drape=offset+v+.08*u0
                    x=a+co*(l*t+u0)-si*drape
                    y=b+si*(l*t+u0)+co*drape
                    size=(.185+form*(1.51 if i>5 else 3.47)*r.random()**1.73)
                    self.fall(x,y,height*size*max(.32,1.15-.57*rad),r.random()<.269)
        for j,(x,y,*_) in enumerate(TOMBS):
            for i in range(225):
                a,b=u(-1,1),r.choice((-1,1))
                l=14 if j==0 else 20
                d=.62+8.9*r.random()**2.8
                dx,dy=((6+d)*b,l*a) if i<165 else (6*a,(l+d)*b)
                self.fall(x+dx,y+dy,.36+1.15*r.random()**2.,r.random()<.43)
        # Every few surviving slabs mark an old spill of smaller
        # chert fragments. They collect in the lee of the heavier rock.
        stream=self.r
        self.r=random.Random(47711)
        q=self.r
        for (x,y,z),(l,w,h) in list(zip(self.points,self.scale)):
            dist=max(abs(x),abs(y))-115.
            if l<.89 or dist>35. or q.random()>.61:continue
            for j in range(q.randint(7,19)):
                scale=q.uniform(.35,1.24)
                self.fall(q.gauss(x-.46,.94*scale),q.gauss(y-.29,1.5*scale),
                          .087+(.147+.167*l)*q.random()**2.18,q.random()<.29)
        for a,b,c,d,width in PAVEMENT:
            for j in range(61):
                t=q.uniform(-.25,1.18)
                x=a+t*(c-a)+q.gauss(0.,3.47)
                y=b+t*(d-b)+q.gauss(0.,width*.86)
                for i in range(q.randint(10,24)):
                    X,Y=q.gauss(x,2.13),q.gauss(y,1.86)
                    if any(abs(X-x0)<6.4 and abs(Y-y0)<20.32 for x0,y0,*_ in TOMBS):continue
                    self.fall(X,Y,.13+1.08*q.random()**3.18,q.random()<.24)
        self.r=stream
        self.out('Bedded debris')

    def pavement(self):
        # Short outcrops run along old bedding planes. The dark
        # wind-scoured edges project through the far sand sheets.
        self.r=random.Random(73742)
        r=self.r
        u=r.uniform
        up=Vector((0,0,1))
        for a,b,width,depth in OUTCROPS:
            for j in range(r.randint(5,13)):
                t=u(-.84,.82)
                cx=a+t*width
                cy=b+depth*(u(-.64,.57)-t*.38)
                axis=u(-.438,.272)
                co,si=math.cos(axis),math.sin(axis)
                for k in range(r.randint(28,62)):
                    x0,y0=r.gauss(0.,.123*width),r.gauss(0.,.116*depth)
                    x,y=cx+x0*co-y0*si,cy+x0*si+y0*co
                    if x>base.seam_x(y)-24. or (-278.<x<123. and abs(y-base.scarp_y(x))<52.):continue
                    if max(abs(x+340.),abs(y+300.))<135. or max(abs(x+545.),abs(y+728.))<70.:continue
                    hit,n=self.land(x,y)
                    if not hit or n.z<.72 or hit.z<-8.:continue
                    l=.52+4.95*r.random()**1.79
                    w=l*u(.41,.97)
                    h=w*u(.29,.77)
                    q=up.rotation_difference(n)@Euler((u(-.32,.36),u(-.22,.22),axis+u(-1.41,1.12))).to_quaternion()
                    self.add(hit+n*(h*u(-.076,.17)),(l,w,h),q.to_euler(),r.choice((2,2,3)),u(.02,.53))
        self.out('Weathered reg')
    def benches(self):
        r=self.r
        drift=random.Random(1721)
        for inset,count in ((33,1040),(65,1006),(112,491)):
            groups=15 if inset==33 else 12
            toes=[(r.uniform(-406,-247),r.gauss(.76,1.84),r.uniform(1.07,5.56),r.uniform(.86,1.12))
                  for _ in range(groups)]
            for j in range(count):
                y,drop,span,form=r.choice(toes)
                y=r.gauss(y,span)
                if r.random()<.17:y=r.uniform(-404,-250)
                if y<-414 or y>-242 or (inset==112 and math.cos(.098*y)<0):continue
                a=terrace(y)*(.76+.24*math.cos(.093*inset))
                x=base.seam_x(y)-inset-a+drop+r.gauss(0,1.97)+6.3*r.random()**3
                size=(.652+2.04*r.random()**1.58)*form
                # Sand covers part of the quarry rim. Stones run out
                # downhill in fans interrupted by long bare patches.
                gap=max(math.exp(-((y-yy)/w)**2) for yy,w in
                      (((-370,7),(-323,8),(-279,8.4)) if inset==33 else
                       ((-390,8),(-345,9),(-308,6.2),(-264,6))))
                size*=1.-.68*gap
                tongue=.5+.5*math.cos(y*.239+inset)
                x+=drift.gauss(.36,1.31)+tongue*drift.uniform(-1.7,8.1)
                self.fall(x,y,size,r.random()<.28)
                if size>1.7:
                    for _ in range(r.randint(1,4)):
                        self.fall(x+r.gauss(0,1.73),y+r.gauss(0,2.3),r.uniform(.19,.71))
        self.out('Stepped limestone')
    def fines(self):
        # Wind winnows the sand between rocks, leaving drifts of
        # smaller fragments on the downhill side of the heavier pieces.
        # Sample once in world coordinates. The bench surfaces are rigid.
        self.r=random.Random(91181)
        r=self.r
        u=r.uniform
        for inset,quantity in ((33.,224),(65.,192),(112.,124)):
            for i in range(quantity):
                b=u(-411,-203)
                if inset>90 and b>-225:continue
                a=base.seam_x(b)-inset-terrace(b)*(.76+.24*math.cos(.093*inset))
                a+=r.gauss(1.61,3.67)
                if b>-255 and inset<100:
                    for j in range(r.randint(3,9)):
                        self.fall(r.gauss(a,2.38),r.gauss(b,3.11),.46+1.73*r.random()**1.37,r.random()<.33)
                if inset>100 and math.cos(.098*b)<0:continue
                for j in range(r.randint(7,24)):
                    self.fall(r.gauss(a,2.19),r.gauss(b,3.02),.11+.71*r.random()**2.16,r.random()<.43)
        self.out('Apron chips')

    def settle(self):
        # Each block has chipped arrises and the joint is rarely flat.
        # Test against the hulls below in laying order. Let any unseated
        # block slip down until it finds actual stone or sand.
        from region_ruins_stone import triangles
        from mathutils import Matrix
        molds=[([v.co.copy() for v in o.data.vertices],triangles(o.data))
               for o in sorted(bpy.data.collections['RUINS_Courses'].objects,key=lambda o:o.name)]
        support=[]
        for i in sorted(range(len(self.points)),key=lambda j:self.points[j][2]):
            x,y,z=self.points[i]
            w,d,h=self.scale[i]
            shape,faces=molds[self.molds[i]]
            m=Matrix.Translation((x,y,z)) @ Euler(self.rot[i]).to_matrix().to_4x4() @ Matrix.Diagonal((w,d,h,1))
            pts=[m@v for v in shape]
            def make():return BVHTree.FromPolygons(pts,faces,all_triangles=True)
            block=make()
            if z>self.land(x,y)[0].z and not block.overlap(self.bed):
                below=[b for a,c,k,b in support if abs(a-x)<3.9 and abs(c-y)<3.9 and k<z-.18]
                if not any(block.overlap(t) for t in below):
                    fall=12.
                    for p in pts:
                        if p.z>z:continue
                        for t in (self.bed,*below):
                            q=t.ray_cast(p,(0.,0.,-1.),fall+.01)[0]
                            if q is not None:fall=min(fall,p.z-q.z)
                    if fall<12.:
                        z-=fall+.027
                        self.points[i]=(x,y,z)
                        for p in pts:p.z-=fall+.027
                        block=make()
            support.append((x,y,z,block))

    def remnants(self):
        r=self.r
        u=r.uniform
        for j,(x,y,l,yaw,h) in enumerate(WALLS):
            a=math.radians(yaw)
            co,si=math.sin(a),math.cos(a)
            def at(t,d):
                return x+t*co-d*si,y+t*si+d*co
            grade=self.land(x,y)[0].z
            # Stretcher bond in half-buried returns, broken down more at
            # one end. The lowest horizontal courses enter the sand.
            b=(.67,.74,.81,.81,.765,.66,.695,.65)[j]
            for row in range(-9,round(h/b)):
                z=grade+(row+.5)*b
                left=-.5*l+u(-.64,.28)
                right=.5*l+u(-.27,.68)
                while left<right-.1:
                    w=min(u(1.02,2.65),right-left)
                    if right-left-w<.72:w=right-left
                    t=left+.5*w
                    left+=w
                    px,py=at(t,u(-.146,.146))
                    ground=self.land(px,py)[0]
                    rift=2.05*math.exp(-((t-.18*l)/1.38)**2) if j in (1,2,4) else 0.
                    peak=(.23,-.12,-.27,.03,.16,-.25,.23,-.15)[j]
                    crest=h*(1.-.71*abs(2*t/l-peak)**2.1)+.52*math.sin(1.04*t+j)+u(-.33,.4)-rift
                    if z<ground.z-1.77 or z-grade>crest:continue
                    toe=.72*max(0.,min(1.,1.-(z-grade)/h))
                    tilt=.093 if crest+grade-z<.69 else .038
                    self.add((px,py,z),(w*1.008,u(1.6,2.02)+toe,b*u(1.054,1.102)),
                             (u(-tilt,tilt),u(-tilt,tilt),math.atan2(si,co)+u(-tilt,tilt)),
                             r.choice((1,1,4)),u(.27,.76))
        self.settle()
        for j,(x,y,l,yaw,h) in enumerate(WALLS):
            a=math.radians(yaw)
            co,si=math.sin(a),math.cos(a)
            def at(t,d):
                return x+t*co-d*si,y+t*si+d*co
            for i in range(119):
                px,py=at(u(-.73,.73)*l,r.choice((-1,1))*(1.28+5.45*r.random()**3))
                self.fall(px,py,.36+1.58*r.random()**1.77,r.random()<.39)
                if i%3==0:
                    for _ in range(4):
                        self.fall(r.gauss(px,.92),r.gauss(py,1.27),.1+.55*r.random()**2.4)
        self.out('Quarry returns')


def bank():
    mastabas()
    wash()
    def chalk(t):
        # Lighter, shell-rich upper beds in the eroded head. The
        # eastern scarp carries pale grey mineral streaks down to the
        # flood stain, distinct from the wind-scoured upper shelves.
        g=t.new('ShaderNodeNewGeometry').outputs
        z=t.sep(g['Position'])[2]
        head=t.ramp(z,-1.95,2.9)
        east=t.ramp(t.sep(g['True Normal'])[0],.08,.69)
        face=t.mix(east,(1.583,1.693,1.862),(1.317,1.471,1.849))
        crest=t.mix(east,(1.796,2.203,2.597),(1.476,1.87,2.368))
        return t.mix(head,face,crest)
    for name,amount in (('RUINS_Chalk',(1.63,1.74,1.86)),('RUINS_Rind',(1.64,1.79,1.95)),
                       ('RUINS_Core',(1.43,1.56,1.67)),('BLUFF_Nummulitic_limestone',chalk),
                       ('BLUFF_Pitted_chalk',chalk)):
        mat=bpy.data.materials.get(name)
        _grade(mat,amount)
        if name.startswith('RUINS_') and mat:
            # Local desert varnish on fallen blocks and lower wall tops.
            # The courtyards still have their own chalk and powder.
            def desert(t):
                dirt=t.new('ShaderNodeAttribute',attribute_type='INSTANCER',attribute_name='S1_Marl').outputs['Fac']
                return t.mix(dirt,(1.,1.,1.),(.185,.223,.282))
            _grade(mat,desert)
    wadi()
    ob=bpy.data.objects.get('DESERT_Shelf')
    if not ob:return
    me=ob.data
    before=_read(me.vertices,'co',3)
    lo=surface(me,before)
    after=relief(me,slip_faces(me,before))
    _write(me.vertices,'co',after)
    me.update()
    hi=surface(me,after)
    drift(ob.active_material)
    ripples(ob.active_material)
    _orchard()
    seat(lo,hi)
    if bpy.data.node_groups.get('RUINS_Lay masonry'):
        work=Scree(hi)
        work.spalls()
        work.benches()
        work.remnants()
        work.fines()
        work.pavement()


def wadi():
    """The lower deposits carry a darker mineral fraction. Run small
    streaks of it down each fan, ending below the chalk of the head."""
    def stain(t,sand):
        p=t.new('ShaderNodeNewGeometry').outputs['Position']
        z=t.sep(p)[2]
        low=t.ramp(z,-.8,-7.)
        gust=t.noise(p,.132,detail=1.65,rough=.45).outputs['Color']
        path=t.vmath('ADD',p,t.vmath('SCALE',gust,scale=3.66))
        coarse=t.noise(path,.265,detail=3.6,rough=.614).outputs[0]
        slope=t.vmath('MULTIPLY',path,(.66,1.5,.29))
        wash=t.noise(slope,1.158,detail=2.8,rough=.57).outputs[0]
        vein=t.math('MULTIPLY_ADD',wash,.44,t.math('MULTIPLY',coarse,.56))
        if sand:
            gain=t.mix(t.ramp(vein,.325,.648),(.446,.469,.485),(.851,.868,.913))
        else:
            gain=t.mix(t.ramp(coarse,.212,.737),(.63,.65,.666),(.941,.964,.99))
        return t.mix(low,(1.,1.,1.),gain)
    for name in ('BLUFF_Nummulitic_limestone','BLUFF_Pitted_chalk','BLUFF_Wadi_drift'):
        _grade(bpy.data.materials.get(name),lambda t:stain(t,name.endswith('drift')))

def wash():
    """Fill gullies with sloping fans of sand. Follow the actual spurs
    and bedding, leaving shelves, rockfall and the brow of the head."""
    from region_bluff import Stone,RIVER_RANGES
    wall=bpy.data.objects.get('BLUFF_River_shelves')
    if not wall:return
    for obj in (wall,bpy.data.objects.get('BLUFF_Broken_lips')):
        if not obj:continue
        me=obj.data
        color=me.color_attributes['BLUFF_Marl'].data
        rgb=_read(color,'color',4)
        x,y,z=_read(me.vertices,'co',3).T
        # Windblown material packs the low joints. Leave the wet
        # margin and the upper head alone.
        fill=s((-z-1.)/3.)*s((z+26.)/4.)
        c=.64+.062*np.sin(.436*y+.23*z)*np.sin(.177*y-.21*z)
        target=np.array([.383,.264,.178])*c[:,None]
        rgb[:,:3]+=fill[:,None]*(target-c[:,None]*rgb[:,:3])
        _write(color,'color',rgb)
        me.update()
    v=_read(wall.data.vertices,'co',3).reshape(1+sum(n for a,b,n in RIVER_RANGES),-1,3)
    # Sample the ledges at common heights across the river face. A
    # narrow colluvial apron on either side of the hard central nose.
    z=np.linspace(-1.9,-27.36,107)[None,:]
    y=v[:,0,1:2].astype(float)
    x=np.array([np.interp(-z[0],-r[3:,2],r[3:,0]) for r in v])
    def diffuse(a,axis,n):
        for _ in range(n):
            b=np.moveaxis(a,axis,0)
            b[1:-1]=.5*b[1:-1]+.25*(b[2:]+b[:-2])
        return a
    ledge=diffuse(diffuse(x.copy(),0,29),1,49)
    cap=diffuse(v[:,3,2:3].astype(float),0,9)
    tongue=np.zeros_like(x)
    for a,b,w,run,drift in ((-516,-13,10,15,3.7),(-507,-8,4.,19,-2.),
            (-493,-15,5.5,12,3.4),(-485,-11,5.8,15,-4.3),
            (-474,-8.,8.,18,4.8),(-462,-15.,5.7,13,1.6),
            (-451,-10,9,15,-6.4),(-440,-8.,3.7,11,-2.3),
            (-434,-13,7.9,17,2.5)):
        t=(b-z)/run
        cut=y-a-drift*t+.59*np.sin(.57*z+.7*a)+.44*np.sin(y*.48+z*.3)
        breadth=w*(.42+.76*np.clip(t,0,1))
        foot=s((1.17-t)/.31)*s((t+.12)/.34)
        lobe=foot*s((1.31-abs(cut)/breadth)/1.11)
        tongue=np.maximum(tongue,lobe)
    grain=.105*np.sin(.78*y+.46*z)*np.cos(z*.86-y*.481)+.083*np.sin(.51*y-1.28*z)
    mask=s((cap-z-1.)/2.9)*s((z+27.)/2.)*s((y+529)/7.)*s((-418-y)/8.)
    # Sink the margins inside the original rock, including the top
    # of each gully. Do not move any of its attached broken blocks.
    # Let the lip of the harder beds project intermittently through
    # the deposits. On the lower skirts a weak fall line carries the
    # sand past them towards the seam with the palm bank.
    upper=s((z+24.)/10.)
    notch=field(y+z*.18,z*2.4,3.2,1130)
    hard=s((x-ledge+.245*notch+.12)/.77)
    drift=ledge+grain-1.47+(3.32-.514*upper)*tongue
    drift+=.225*notch-(.63+.395*upper)*hard
    cap=profile(y[:,0])[:,None]-.29
    cap=cap-.435*np.maximum(0.,z+24.8)-.151*grain
    drift=np.minimum(drift,cap)
    drift=drift*mask+(x-1.61)*(1.-mask)
    col=(.93+.063*np.cos(y*.53-z*.191)+.076*grain+.109*tongue)
    sand=Stone()
    prev=None
    for i in range(len(y)):
        row=[]
        for j in range(z.shape[1]):
            row.append(sand.point((drift[i,j],y[i,0],z[0,j]),col[i,j]*np.array((.426,.318,.221))))
        if prev:
            for j in range(1,len(row)):
                if not mask[i-1:i+1,j-1:j+1].any():continue
                sand.face((prev[j],row[j],row[j-1],prev[j-1]),smooth=True)
        prev=row
    sand.finish('S1_Scree_fans',bpy.data.materials['BLUFF_Wadi_drift'])
