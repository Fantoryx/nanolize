"""Lacquer map for both matching leaves. The masks are constructed once at build
time from the actual dimensions, at a quarter millimetre per texel. The packed
images travel with the file. The stripe runs through the knock zones, underneath
the chips. All subject coordinates in mm on the sheet before the rails part.
"""
import numpy as np
import bpy
from region_core_parts import PAINT
from region_core_finish import Shader
DOTS=4
EXTENT=(540,392)
SEED=91617

def sat(x):
    return np.clip(x,0.,1.)
def lerp(a,b,t):
    return a+(b-a)*t
def ramp(x,a,b):
    t=sat((x-a)/(b-a))
    return t*t*(3-2*t)
def field(shape,pitch,rng):
    h,w=shape
    if pitch<=.3:return rng.standard_normal(shape,dtype=np.float32)
    def axis(n):
        f=np.arange(n,dtype=np.float32)/(pitch*DOTS)
        ix=f.astype('i');s=f-ix.astype('f')
        return ix,s*s*(3-2*s)
    x,tx=axis(w);y,ty=axis(h)
    v=rng.standard_normal((y[-1]+2,x[-1]+2),dtype=np.float32)
    rows=lerp(v[:,x],v[:,x+1],tx)
    return lerp(rows[y],rows[y+1],ty[:,None])

def groove(x,y,p,q):
    px,py=p; dx=q[0]-px;dy=q[1]-py
    t=sat(((x-px)*dx+(y-py)*dy)/max(.01,dx*dx+dy*dy))
    return np.sqrt((x-px-t*dx)**2+(y-py-t*dy)**2)

def contour_distance(x,y,points):
    edge=np.full((len(y),x.size),500.,dtype='f')
    # Work only in the bounding rectangle of each edge for the local rim wear
    for p,q in zip(points,points[1:]+points[:1]):
        a,b=np.searchsorted(x[0],(min(p[0],q[0])-26,max(p[0],q[0])+26))
        c,d=np.searchsorted(y[:,0],(min(p[1],q[1])-26,max(p[1],q[1])+26))
        sub=edge[c:d,a:b]; np.minimum(sub,groove(x[:,a:b],y[c:d],p,q),out=sub)
    return edge

def score_lines(mask,x,y,traces,gen,fine):
    for x0,y0,x1,y1,count,width,spread in traces:
        for j in range(count):
            s=gen.uniform(-spread,spread); k=gen.uniform(-.06,.7)
            t=gen.uniform(k+.1,1.07)
            u=lerp(x0,x1,k)+s*.7;v=lerp(y0,y1,k)+s
            u1=lerp(x0,x1,t)+s*.7;v1=lerp(y0,y1,t)+s+gen.uniform(-1.8,1.8)
            a,b=np.searchsorted(x[0],(min(u,u1)-4,max(u,u1)+4))
            c,d=np.searchsorted(y[:,0],(min(v,v1)-4,max(v,v1)+4))
            f=fine[c:d,a:b]
            dist=groove(x[:,a:b],y[c:d],(u,v),(u1,v1))
            r=gen.uniform(.08,1.)*width
            fades=np.sin((x[:,a:b]*.39+2.5*np.sin(y[c:d]*.29)+s)*.64)
            detail=ramp(dist+f*.125+.11*fades,r+.16,r*.19)*gen.uniform(.13,.71)
            detail*=sat(.82+.39*fades-.36*f)
            np.maximum(mask[c:d,a:b],detail,out=mask[c:d,a:b])

def enamel(side,profiles,bolts,inset):
    shape=(EXTENT[1]*DOTS,EXTENT[0]*DOTS//2)
    y=(np.arange(shape[0],dtype='f')[:,None]+.5)/DOTS-EXTENT[1]*.5
    x=(np.arange(shape[1],dtype='f')[None,:]+.5)/DOTS
    gen=np.random.default_rng(SEED+side)
    def tex(p):return field(shape,p,gen)
    broad=tex(43); roll=tex(17); m=tex(6.8); coarse=tex(2.3)
    grit=tex(.8);fine=tex(.25); flakes=tex(.45)
    # Old enamel. The brush-polished area of the repeated right-side repair
    # is a little darker and the non-matching left upper panel is unfaded.
    a=tex(85)*.04+broad*.046+roll*.044+m*.025+coarse*.025+grit*.033+fine*.035
    a+=np.where(y>117,.024*side,-.009)-.04*ramp(y,-20,-172)
    tint=(.543 if side<0 else .571)+a*.34
    col=np.empty((*shape,3),dtype='f')
    col[:,:,0]=tint
    col[:,:,1]=.093+a*.213+roll*.004
    col[:,:,2]=.112+a*.21+roll*.006+m*.006
    rough=.293+.009*side+broad*.043+roll*.034+m*.035+coarse*.024+fine*.034
    height=.645+m*.016+coarse*.016+grit*.018+fine*.022
    metal=np.full(shape,.085,dtype='f')
    def wash(t,c):
        for i,h in enumerate(c):
            col[:,:,i]=lerp(col[:,:,i],h,t)
    grain=coarse*.45+grit*.66+flakes*.48+fine*.27
    # Rolled stripe was masked by eye. Left half was stripped for a repair.
    # Remnant of a safety chevron on the strip along the top hinge.
    fieldmask=ramp(y,108,120)*ramp(x,203,172)
    bars=ramp(np.abs(np.mod(x-y*side+23+m*.4+fine*.23,81)-40.),19.,20.)
    wash(fieldmask*bars*sat(.31+.046*grain+.045*m+.026*roll),(.27,.037,.031))
    offset=y-(.457*x-34)+.36*m+.14*grit+.11*fine
    if side<0:
        band=ramp(abs(offset),7.65,7.12)*.81*ramp(x,222,198)
        band*=ramp((.77*m+grain)+.7*roll-.32,-1.94,-.53)
        # Dragged adhesive at the top, bare islands where chalk could not hold.
        band*=.7+.3*ramp(offset+grit*.92,-8.,-2.)
        wash(band,(.782+a*.45,.703+a*.45,.542+a*.45))
        rough+=band*.112
        height+=band*.10
    else:
        band=ramp(abs(y+.44*x-3)+m*.61+grit*.32,8.55,7.61)
        band*=ramp(coarse+roll+m+grain,1.,2.9)
        wash(band*.72,(.81,.72,.55))
        height+=band*.08
    edge=np.minimum(*[contour_distance(x,y,points) for points in profiles])
    # Heat shadow and chipped countersinks at the six pins. Oxide wicked down
    # from two of the bosses on each leaf along the direction of gravity.
    screws=np.full(shape,999.,dtype='f'); rust=np.zeros_like(fine)
    for j,(u,v) in enumerate(bolts):
        r=np.sqrt((x-u)**2+(y-v)**2)-12
        np.minimum(screws,r,out=screws)
        if j not in ((0,4) if side<0 else (1,5)):continue
        depth=v-y
        size=gen.uniform(63,117)
        xc=x-u-gen.uniform(-7,6)-.013*depth+roll*.81+.42*coarse+.21*grain
        strand=np.exp(-.5*(xc/(.46+sat(1.-depth/size)*1.91))**2)
        rust+=strand*ramp(depth,size,17)*ramp(depth,1,13)
        rust+=np.exp(-.69*(xc+3.1)**2)*ramp(depth,size+6,24)*ramp(depth,1,15)*.54
        rust+=np.exp(-.015*(xc+.42*grit)**2)*ramp(depth,size*.93,13)*ramp(depth,1,13)*.23
    # Heat and grease from the escutcheon, whose lower edge holds chalk dust
    patch=contour_distance(x+inset,y,[(201,84),(245,95),(255,76),(255,-20),(199,-33)])
    grime=sat(np.exp(-edge*.077)*.36+np.exp(-np.maximum(0,screws)*.075)*.87+np.exp(-patch*.11)*.95)
    dirt=sat(grime*(.75+.08*m+.11*coarse+.12*grit)+.32*rust+.11*ramp(roll+m+grain,1.64,2.99))
    wash(dirt,(.13,.077,.065))
    wash(sat(rust*(.91-.1*coarse-.12*grain)),(.367+.076*coarse,.144+.04*grain,.059))
    rough+=.109*dirt+.014*rust
    # The corner took a heavy sliding blow. Marks continue past the broad
    # wound in groups, skipping in and out of softer paint.
    if side<0:
        knocks=[(42,-28,132,-114,15,1.21),(68,-52,139,-144,11,1.06),
                (86,128,19,71,8,1.14),(187,93,155,64,9,.85),(95,82,66,58,9,.96),
                (56,-97,66,-110,14,1.04),(202,-130,171,-171,7,1.05),
                (39,174,98,126,11,1.17),(93,-14,127,-53,4,.65)]
        traces=[(15,42,129,-67,8,.53,7),(34,0,182,-152,21,.62,18),
                (168,-155,76,-33,13,1.1,12),(99,104,47,61,9,.59,8),
                (231,2,98,-62,7,.52,3),(109,107,26,171,16,.98,14),
                (241,-14,196,-166,7,.68,5),(19,-102,98,-168,4,.31,3)]
    else:
        knocks=[(39,9,134,-87,24,1.2),(17,11,162,-123,13,1.17),(66,6,183,-110,11,.89),
                (62,-59,114,-120,21,1.025),(141,-59,182,-99,13,1.076),
                (119,-91,135,-126,13,1.22),(13,-54,70,-103,10,.89),
                (177,-137,191,-150,17,.92),(155,14,117,46,9,.95),
                (173,138,144,180,6,.82),(135,65,164,18,7,.7)]
        traces=[(43,20,175,-121,26,1.05,22),(37,-130,186,10,13,.48,5),
                (185,-159,78,-20,18,.65,18),(11,23,128,-15,22,.96,6),
                (64,59,167,29,17,.63,3),(146,36,57,67,12,.44,4),
                (18,-65,145,-168,9,.55,18),(217,33,94,-120,6,.38,2)]
    impact=np.zeros_like(grit)
    for u,v,du,dv,r,force in knocks:
        echo=force*sat(1.09-(groove(x,y,(u,v),(du,dv))+m*3.1+roll*2.97+coarse*1.62+grain*.62)/r*.74)
        impact=np.maximum(impact,echo)
    if side>0:
        dent=np.sqrt(np.maximum(0,abs(x-81)-47.5)**2+(y+.143*(x-81)-29)**2)-16.
        band=ramp(abs(dent)+np.maximum(0,75-x)*.037,21,0)
        impact=np.maximum(impact,band*(1.25+.17*roll)+.09*m)
        wash(band*.79,(.14,.079,.058))
        height-=.25*band
    score=np.zeros_like(fine)
    score_lines(score,x,y,traces,gen,flakes)
    # Striations follow the travel of the blow. A low-frequency variation
    # across each strip is stretched in the direction of the polishing cut.
    def streak(slope,size,along):
        transverse=(y+slope*x+.31*coarse+.11*grit+1.05*m)/size
        local=(x-1.01*y)/along
        def split(v):
            k=np.floor(v).astype('i'); a=v-k.astype('f')
            return k,a*a*(3-2*a)
        i,a=split(transverse); j,b=split(local)
        grid=gen.standard_normal((int(j.max()-j.min()+3),int(i.max()-i.min()+3)),dtype=np.float32)
        i=i-i.min(); j=j-j.min()
        return lerp(lerp(grid[j,i],grid[j,i+1],a),lerp(grid[j+1,i],grid[j+1,i+1],a),b)
    slope=1.05 if side<0 else .936
    drag=streak(slope,1.61,31.)
    file=streak(slope,.41,13.)
    if side<0:
        long=(x-51.)/96
        swath=ramp(long,-.31,.10)*ramp(long,1.,.58)
        wear=swath*ramp(abs(y+slope*x-15+3*roll+1.23*coarse),20,7)
        other=ramp(abs(y-.81*x-87+coarse+.86*m),14,2)*ramp(y,125,145)
        wear=np.maximum(wear,other*.62)
    else:
        long=(x-36.)/129
        swath=ramp(long,-.24,.12)*ramp(long,1.21,.56)
        wear=swath*ramp(abs(y+slope*x-44+1.8*roll+1.2*coarse),28,10)
        wear=np.maximum(wear,swath*.75*ramp(abs(y+.99*x-8+2.8*m+.37*grain),21,4))
    bucket=impact+.057*drag*wear+.028*file*wear
    # Scars skip the low spots in the sheet. Abrasion spreads over the lip
    # and two lower corners but is scarce along protected upper edges.
    corner=sat(np.exp(-((x-193)/52)**2-((y+172)/31)**2)
                +.72*np.exp(-((x-51)/57)**2-((y+173)/21)**2))
    # Knocked-back lower folds, including a short, fresh skid across one
    # outside corner. Adjacent flats have escaped contact with the floor.
    rolled=ramp(edge,9.2,-.2)*(.99+.68*corner+.121*m+.132*roll+.112*grit)
    edge_drag=np.maximum(ramp(abs(y+178+coarse),6.7,2.1)*ramp(x,131,192),
        ramp(abs(y-2.98*x+795+1.4*m),13.2,4.6)*ramp(x,246,202))
    rolled=np.maximum(rolled,edge_drag*(1.09+.074*grit+.056*m))
    seats=ramp(screws,7.8,.28)*(1.04+.12*coarse+.12*roll)
    stress=np.maximum.reduce([bucket,seats,rolled,ramp(patch,4,.2)])
    # The scar centre was scraped twice. Along each edge an older iron oxide
    # border clings to the broken primer. Sheet metal catches light through
    # the wide cut, leaving muted scratches in the adjacent intact enamel.
    shear=.068*m+.061*roll+.048*grain+.061*coarse
    stressed=stress+shear
    edgehit=np.maximum(rolled,seats)
    oxide=ramp(stressed,.793,.923)
    chip=ramp(stressed,.973,1.057)
    delam=stressed+.052*tex(9.4)+.055*tex(3.31)+.029*flakes+.025*fine
    bare=ramp(delam,.99,1.112)
    lip=(ramp(delam,.897,.926)-ramp(delam,.945,.985))*ramp(grain+coarse*.21,-.79,.74)
    streaks=sat(.47+.18*drag+.08*file+.17*roll-.08*coarse)
    polish=ramp(delam+wear*(.16*drag+.07*file),1.05,1.18)
    # A continuous silver core catches the whole roof opening. Old scabs
    # survive between the hits and along the rough edges of the swath.
    stroke=wear*ramp(bucket+.078*drag+.036*file,.93,1.12)
    raw=sat(polish*(.14+wear*.41)+stroke*.83+ramp(edgehit+.16*grain+.11*m,.93,1.29))
    if side>0:
        # Fresh steel of the folded slot. The gash is brighter underneath,
        # oily where it has begun to rust along the top of the torn edge.
        raw=np.maximum(raw,ramp(abs(dent)+coarse+.72*grain,5.9,.3)*sat(.65+.18*m+.23*grit))
    nick=sat(score*1.15+lip*.67+.192*raw*streaks)
    stain=ramp(stressed,.59,.956)
    wash(stain*.7,(.231+.023*m,.085+.023*m,.061+.013*roll))
    wash(oxide,(.37+.05*coarse+.045*grain,.234+.04*coarse+.044*grain,.156+.034*coarse+.035*grain))
    wash(chip,(.195+grain*.031,.128+grain*.03,.083+grain*.025))
    wash(bare,(.237+grain*.019+.055*m,.178+grain*.018+.044*m,.15+grain*.017+.031*m))
    steel=.354+.23*streaks+.035*m+.016*grit+.026*file
    wash(raw,(steel,steel-.016,steel-.031))
    wash(nick,(.706+.082*grain,.651+.087*grain,.553+.099*grain))
    rough=lerp(rough,.57+.046*grain,oxide)
    rough=lerp(rough,.438+.04*grain+.055*roll,bare)
    rough=lerp(rough,.305-.16*streaks+.031*file+.024*grit,raw)
    rough=lerp(rough,.275+.09*grit+.052*fine,nick)
    metal=lerp(metal,.14,oxide)
    metal=lerp(metal,.71,chip)
    metal=lerp(metal,.65,bare)
    metal=lerp(metal,.94,raw)
    metal=lerp(metal,.9,nick)
    # The oil line wicks out of the narrow ring of grit under the washer.
    muck=sat(np.exp(-np.maximum(screws,0)*.18)*sat(.7+.16*m+.14*grit))
    wash(muck*.81,(.102,.065,.043))
    wash(sat(rust*(.36+.161*grit)),(.348+.031*grit,.135+.022*coarse,.042))
    tip=ramp(rust+.087*grit+.042*m,.48,1.23)
    wash(tip*.76,(.189,.079+.026*grain,.045))
    rough=lerp(rough,.233+.061*coarse,sat(rust*.97+muck))
    height+=sat(rust)*.031
    height-=.14*oxide+.128*chip+.37*score
    height+=stain*(1-oxide)*.125+.025*grain*chip+.079*lip-.068*bare
    height=lerp(height,.217+.02*drag+.019*file+.012*grit+.012*fine-.132*score,raw)
    if side<0:
        # Broken pressure-test transfer, yellowed varnish over a black check
        # symbol and fragments of the ruling. Kept clear of the two bolt heads.
        u=x-113;v=y-157-.044*(x-113)
        rag=.31*m+.4*grit+.25*fine
        label=ramp(abs(v)+rag,10.,9.75)*ramp(abs(u)+rag,20.5,20)
        label*=ramp(x+rag*3.-y*.25,56,56.8)
        label*=1-ramp(x+1.44*y+2.53*grain,351.,353.)
        label*=ramp(.84*coarse+.43*grit+.47*flakes+m*.41,-1.38,-.99)
        rule=np.maximum.reduce([ramp(abs(v-k+rag*.21),.68,.34) for k in (-5.,-2.,1.)])
        symbol=ramp(abs(u-10)+abs(v)+rag*.5,7.4,6.98)-ramp(abs(u-10)+abs(v)+rag*.5,4.42,3.9)
        marking=sat((rule+ramp(abs(v-4.3),1.85,1.44))*ramp(u,2,1.7)*ramp(u,-18,-17.5)+symbol)
        wash(label*.83,(.82+.04*grain,.756+.062*grain,.602+.042*grain))
        wash(label*marking*.81,(.161,.128,.09))
        rough+=label*.077
        height+=.095*label
    layers=np.stack((np.clip(rough,.19,.89),sat(metal),sat(height)),axis=2)
    return np.clip(col,.038,.96),layers

def pack(name,arr):
    h,w=arr.shape[:2]
    im=bpy.data.images.new('CORE_'+name,width=w,height=h,alpha=False,float_buffer=False,is_data=True)
    rgba=np.ones((h,w,4),dtype=np.float32)
    rgba[:,:,:3]=arr
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im

def apply(profiles,bolts,inset,scratch):
    right=enamel(-1,profiles(-1),bolts(-1),inset)
    left=enamel(1,profiles(1),bolts(1),0.)
    sh=Shader('Salvaged lacquer')
    tex=sh.node('TexCoord',-1460,700).outputs['Object']
    xyz=sh.node('SeparateXYZ',-1200,660)
    sh.link(tex,xyz.inputs[0])
    uv=sh.node('CombineXYZ',-777,730)
    for j in range(2):sh.link(sh.mul(xyz.outputs[j+1],1000/EXTENT[j],-1010,770-j*193,add=.5),uv.inputs[j])
    maps=[]
    for i,name in enumerate(('Signal red','Chip depth')):
        n=sh.node('TexImage',-450,740-i*360)
        n.image=pack(name,np.concatenate((right[i][:,::-1],left[i]),axis=1))
        sh.link(uv.outputs[0],n.inputs['Vector'])
        maps.append(n.outputs[0])
    ch=sh.node('SeparateXYZ',-51,330);sh.link(maps[1],ch.inputs[0])
    rough,metal,h=ch.outputs
    gamma=sh.node('Gamma',-60,760);sh.link(maps[0],gamma.inputs[0]);sh.link(2.18,gamma.inputs[1])
    base=gamma.outputs[0]
    if scratch:
        vec=sh.node('VectorMath',-1051,-231);vec.operation='SCALE'
        sh.link(tex,vec.inputs[0]);sh.link(2.,vec.inputs['Scale'])
        sc=sh.node('TexImage',-672,-261)
        sc.image=scratch;sc.projection='BOX';sc.projection_blend=.05
        sh.link(vec.outputs[0],sc.inputs[0]);cut=sc.outputs[0]
        h=sh.mul(cut,-.21,272,-351,add=h)
        rough=sh.mul(cut,.15,423,322,add=rough)
        base=sh.mix(sh.mul(cut,.162,160,869),base,(.49,.425,.376,1),582,716)
    sh.color(base)
    sh.link(metal,sh.bs.inputs['Metallic']);sh.link(rough,sh.bs.inputs['Roughness'])
    # The coat breaks up where steel comes through.
    coat=sh.mul(metal,-.34,691,100,True,add=.248)
    sh.link(coat,sh.bs.inputs['Coat Weight'])
    sh.link(sh.mul(rough,.85,710,-164,True,add=.015),sh.bs.inputs['Coat Roughness'])
    normal=sh.bump(h,.00085,.65)
    sh.link(normal,sh.bs.inputs["Coat Normal"])
    PAINT['skin']=sh.mat
