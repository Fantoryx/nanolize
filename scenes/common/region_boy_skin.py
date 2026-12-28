"""Jack of the garden. A UV-stable film of sun, dust and dried mud.
The colour masks are computed during building, stored inside the .blend.
"""
import numpy as np
import bpy
from region_boy_tools import *
from region_boy_cast import SEED
import base as B

FRECKLES=31
LEFT_PATCHES=7
RIGHT_CLUMPS=12
N=1280
def sat(t):return np.clip(t,0,1)
def soft(t):
    w=sat(t)
    return w*w*(3-2*w)

def cloud(rng,n,h,w):
    """A softly interpolated octave at n samples across."""
    a=rng.uniform(-1,1,(max(2,round(n*h/w))+1,n+1)).astype('f')
    X=np.linspace(0,n,w,endpoint=False,dtype='f')
    Y=np.linspace(0,len(a)-1,h,endpoint=False,dtype='f')
    ix=X.astype(int);iy=Y.astype(int)
    u=soft(X-ix).astype('f')
    v=soft(Y-iy)[:,None].astype('f')
    line=a[:,ix]*(1-u)+a[:,ix+1]*u
    return line[iy,:]*(1-v)+line[iy+1,:]*v

def paint(im,x,y,r,amp=1,h=None,exp=.95):
    h=h or r
    i,j=int(max(0,x-r*2.4)),int(max(0,y-h*2.4))
    a=im[j:int(y+h*2.4)+1,i:int(x+r*2.4)+1]
    py,px=np.ogrid[:a.shape[0],:a.shape[1]]
    d=((px+i-x)/r)**2+((py+j-y)/h)**2
    a+=amp*np.exp(-d**exp)

def packed(name,chan):
    h,w=chan[0].shape
    im=bpy.data.images.new('BOY_'+name,width=w,height=h,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    v=np.ones((h,w,4),'f')
    for j,c in enumerate(chan):v[:,:,j]=sat(c)
    im.pixels.foreach_set(v.ravel())
    im.update();im.pack()
    return im

def face_map():
    r=np.random.default_rng(SEED+7)
    h=w=N
    y,x=np.mgrid[:h,:w].astype('f')*.125
    x-=80;y-=80 # height zero at middle nose
    def octave(n):return cloud(r,n,h,w)
    low=octave(21);fibres=octave(116);pore=octave(455)
    def bell(u,v,a,b):return np.exp(-((x-u)/a)**2-((y-v)/b)**2)
    flush=.79*bell(40,-6,21,18)+.72*bell(-39,-6,23,19)+.30*bell(1,-3,14,10)+.22*bell(0,-53,23,13)
    flush+=.26*bell(0,4,53,16)+.13*bell(0,48,43,28)
    flush+=.18*bell(53,-18,11,27)+.22*bell(-58,-20,11,26)
    flush*=.80+.26*low+.17*fibres+.16*pore
    dots=np.zeros_like(x)
    for j in range(FRECKLES+92):
        xx=r.uniform(-21,22) if j<FRECKLES else r.choice([-1.,1.])*r.uniform(18,57)
        yy=r.normal(5-.20*abs(xx),5.3)
        a=r.uniform(.32,.98)
        amp=r.uniform(.26,.91) if j<FRECKLES else r.uniform(.18,.66)
        paint(dots,(80+xx)*8,(80+yy)*8,a*8,amp,a*r.uniform(5.,8.),1.6)
        paint(dots,(80+xx)*8,(80+yy)*8,a*13,amp*.24)
    dots*=1+.27*pore+.17*fibres
    dots+=.16*soft((fibres*.48+low*.4+pore*.26-.13)*2)
    # Older faint freckles over the high outer cheeks. Irregular edges
    # of the new sun freckles lie over this base.
    r2=np.random.default_rng(SEED+192)
    for j in range(172):
        u=r2.choice([-1.,1.])*r2.uniform(25,65)
        v=r2.normal(-5-.12*abs(u),10.)
        a=r2.uniform(.26,1.13)
        paint(dots,(80+u)*8,(80+v)*8,a*7,r2.uniform(.11,.4),a*r2.uniform(3.,10.),1.5)
    dots*=1+.35*octave(647)
    # Diffuse sun spots fading up into the temples and under the hair.
    for j in range(48):
        u=r2.choice([-1.,1.])*r2.uniform(39.,68.)
        v=r2.normal(11.,18.)
        a=r2.uniform(.45,1.19)
        paint(dots,(80+u)*8,(80+v)*8,a*7.4,r2.uniform(.22,.67),a*r2.uniform(4.,11.),1.4)
    dust=np.zeros_like(x)
    if B.STATE=='D':
        # A light diagonal sweep from the heel of a dusty hand, and small dry crumbs.
        # A rubbed diagonal print. The thumb has left three narrow
        # streaks along one edge and a trace on the chin.
        u=x-40.+low*.4
        v=y+16.-.32*u+.008*u*u+low*.81+fibres*.26
        t=np.exp(-(u/15.2)**2)
        streak=.50*np.exp(-((v+1.0)/3.1)**2)+.23*np.exp(-((v-5)/1.7)**2)
        streak+=.39*np.exp(-((v+6.2)/1.08)**2)+.30*np.exp(-((v+4.7)/.45)**2)
        direction=cloud(r,27,h,w)
        imp=t*streak
        texture=.67+.36*low+.51*fibres+.25*pore+.35*octave(260)
        chalk=.47*bell(11,-54,11,3.9)+.27*bell(21,-50,7,2.2)
        dust=imp*texture+sat(imp*(.41+low+fibres+pore)-.46)
        dust+=.34*t*np.exp(-(v/6.3)**2)*(.69+direction*.25+fibres*.2)
        dust+=chalk*(.59+.22*low+.51*fibres+.38*pore+.4*octave(209))
        for j in range(182):
            if j<27:a,b=r.normal(12,6.7),r.normal(-54,2.4)
            else:
                a=r.normal(40,8.3)
                b=r.normal(-16+.28*(a-40),3.6)
            d=r.uniform(.09,.50)
            paint(dust,(80+a)*8,(80+b)*8,d*10,r.uniform(.23,1.13),d*5.8,1.65)
        dust*=.48*soft((63-x)/13)
    return packed('sun and dust',[dots,flush,dust])

def portrait_relief():
    """Fine folds carried by the cheeks. The map is sampled in the same
    head space as the freckles. Upper lid folds stay with the levator."""
    h=w=N
    r=np.random.default_rng(SEED+163)
    y,x=np.mgrid[:h,:w].astype('f')*.125-80
    l=abs(x)
    low=cloud(r,19,h,w)
    mid=cloud(r,93,h,w)
    small=cloud(r,480,h,w)
    # Several short overlapping folds, tapered at their ends.
    dz=.11*low+.069*mid+.033*small
    side=np.sign(x)
    lid=y-13.2-.0148*(l-30)**2+.048*(l-30)-dz
    lower=np.exp(-((l-31.)/13)**2)
    g=lambda d,r: np.exp(-(d/r)**2)
    margin=g(lid,.40)*lower
    lowerroll=g(lid-1.3,1.12)*lower
    crow=y-19.68+.164*(l-42)+dz
    edge=g(crow,.39)*g(l-44,5.9)
    outside=g(crow+2.45-.28*(l-42),.29)*g(l-47,4.1)
    line1=g(lid+1.95-.044*(l-33),.29)*g(l-36,8.7)
    # Oblique crease that deepens as the boy smiles.
    branch=l-26.4+.33*(y+35)+.008*(y+35)**2+dz*1.42+side*.87
    flank=g(y+25.8,13.5)*soft((y+44.)/6.8)
    nasolabial=g(branch,1.19)*flank
    dimple=g(branch-.18,1.6)*g(y+39,3.3)
    fold=.67*margin+.39*line1+.63*edge+.33*outside+.62*nasolabial+.5*dimple
    rise=.51*lowerroll+.69*g(branch-3.6,2.64)*flank
    upper=y-32.54+.022*(l-29.)**2+.013*(l-28)+dz
    uppercrease=g(upper,.53)*g(l-30,12.7)
    return packed('creases around smile',[fold*(.94+.16*mid),rise,uppercrease])

def hand_map():
    r=np.random.default_rng(SEED+31)
    w=1536;h=1024
    y,x=np.mgrid[:h,:w].astype('f')*.15625
    x-=90;y-=80
    def octave(n):return cloud(r,n,h,w)
    broad,coarse,med,fine,dust=(octave(i) for i in [12,30,84,231,522])
    # Wrist is just to the right of centre. Left hand has mucky backs and rubbed tips.
    left=soft((x+34+14*broad+6*coarse)/28)*(.68+.69*broad+.39*coarse+.48*med+.26*fine+.37*dust)
    left*=.32+.68*soft((np.abs(y-9-8*broad-5*med)-.7)/14)
    left*=1-.73*soft((x-87+28*coarse+10*med)/28)
    left+=.25*soft((x-81)/37)*sat((med+dust+fine)*2)
    right=soft((x+35+14*broad+8*coarse)/39)*soft((.43*broad+.6*coarse+.52*med+.42*fine+.38*dust-.41)*3)
    right*=.28+.5*soft((x+20)/76)
    for i in range(RIGHT_CLUMPS):
        u=r.uniform(20,124);v=r.uniform(-31,35)
        for _ in range(r.integers(7,37)):
            paint(right,(90+r.normal(u,4.5))*6.4,(80+r.normal(v,3))*6.4,r.uniform(.7,6.2),r.uniform(.44,1.25),None,1.8)
        paint(right,(90+u)*6.4,(80+v)*6.4,r.uniform(11,31),.63,r.uniform(12,23),1.1)
    # Dry shrinkage cracks on the heavier coat, broken into seven irregular fields.
    crack=np.zeros_like(left)
    for i in range(LEFT_PATCHES):
        u,v=[(-8,1),(20,-14),(32,9),(50,-6),(67,22),(76,-18),(92,2)][i]
        dist=(x-u)**2+(y-v)**2
        region=dist<380
        q=x[region]+.79*med[region]+.27*fine[region]
        p=y[region]+.86*med[region]+.23*dust[region]
        d1=np.full_like(q,60);d2=d1.copy()
        for _ in range(32):
            d=np.hypot(q-r.uniform(u-16,u+16),p-r.uniform(v-16,v+16))
            d2=np.minimum(d2,np.maximum(d1,d));d1=np.minimum(d,d1)
        crack[region]+=soft((.68-d2+d1)*2)*soft((310-dist[region])/190)
    left=sat(left)*(1-.76*crack)
    return packed('clods and fissures',[left,right,.5+coarse*.19+med*.19+dust*.36+fine*.28])

def channels(g,im,uv):
    a=g.node('TexImage');a.image=im;a.extension='CLIP'
    g.put(a.inputs['Vector'],uv)
    return g.xyz(a.outputs[0])

def juice(g,p,w,crease):
    """A rubbed film and three little lenses of juice on the lower lip."""
    film=g.node('Value').outputs[0]
    for f,gf in B.frames():
        film.default_value=B.at([(699,0),(701,.76),(707,.62),(721,.50)],gf)[0]
        film.keyframe_insert('default_value',frame=f)
    bead=0.
    for x,z,r,h in ((-.0034,1.1426,.00087,.00052),(-.0022,1.14249,.00032,.00028),
                    (.00135,1.14194,.00066,.0004)):
        q=g.vec('SUBTRACT',p,(x,-.137,z))
        q=g.vec('MULTIPLY',q,(1/r,162.,1/h))
        d=g.node('VectorMath');d.operation='DOT_PRODUCT'
        g.put(d.inputs[0],q);g.put(d.inputs[1],q)
        bead=g.add(bead,g.math('MAXIMUM',0.,g.mad(d.outputs['Value'],-1.,1.)))
    band=g.ramp(crease,(.10,.33),(.45,.61),(.76,1.))
    moisture=g.mul(film,g.add(g.mul(band,.66),bead))
    g.set('Coat Normal',g.bump(g.add(g.mul(film,bead),g.mul(crease,.18)),.81,.00032))
    g.set('Coat Roughness',g.math('MAXIMUM',.026,g.mad(moisture,-.135,.131)))
    return g.add(w,moisture)

def skin(arm):
    o=hk.parts(arm)['body'];co=hk._np_co(o.data)
    x,y,z=co.T
    uv=np.stack([x/.16+.5,(z-1.18)/.16+.5,np.zeros_like(z)],1)
    uv[y>-.055,1]=-.5
    vertex_field(o,'BOY_cheeks',uv)
    vertex_field(o,'BOY_complexion',co)
    redness=soft((abs(x)-.066)/.013)*soft((.023-abs(y+.042))/.012)*soft((.032-abs(z-1.186))/.013)
    vertex_field(o,'BOY_cartilage',np.stack([redness,redness,redness],1))
    # Complexion zones. Work in rest coordinates to keep each pigment
    # patch with the moving cheek or eyelid.
    a,b,c=abs(x)*1000,y*1000,z*1000
    def patch(u,v,h,w):
        return np.exp(-((a-u)/h)**2-((c-v)/w)**2)*soft((-b-62)/31)
    cheek=patch(54,1170,20,32)
    eye=patch(31,1195,18,4.9)
    side=soft((a-42)/22)*soft((1237-c)/25)*soft((c-1102)/45)*soft((-b-15)/50)
    nose=patch(7,1174,14,8)+.48*patch(5,1188,6,12)
    neck=soft((1134-c)/39)*soft((c-1020)/37)*soft((70-a)/26)
    # Deeper tan towards his parting, lighter against the right sideburn.
    flush=(side*.83+cheek*.25)*(.47+.53*soft((x+.03)/.09))+neck*.18
    vertex_field(o,'BOY_malar',np.stack([flush,eye,nose+.68*patch(35,1182,16,11)],1))
    fm=face_map()
    rig=hk._rig(arm)
    # Rest coordinates down each nail. Both colour and relief stay with the
    # nail bed and the free edge even at the tightest bend of the knuckle.
    nails=hk._vgroups(o,['fingernails'])['fingernails']>.5
    field=np.zeros_like(co)
    for s in 'RL':
        bones=[rig.fingers[s][n][-1] for n in hk._FINGERS]
        tips=np.array([rig.tail[b] for b in bones])
        reach=np.array([rig.head[b] for b in bones])
        dist=np.linalg.norm(co[:,None]-tips[None,:],axis=2)
        for j,b in enumerate(bones):
            sel=nails&(np.argmin(dist,axis=1)==j)&(dist[:,j]<.017)
            p=co[sel]
            if not len(p):continue
            d=p@(tips[j]-reach[j])
            field[sel,0]=(d-d.min())/(np.ptp(d)+1.e-10)
            field[sel,1]=1
    vertex_field(o,'BOY_keratin',field)
    if B.STATE=='D':
        hm=hand_map()
        huv=np.full_like(co,-1);hside=huv.copy()
        normals=np.zeros_like(co,'f')
        o.data.vertices.foreach_get('normal',normals.ravel())
        grade=np.zeros_like(co)
        # The projection is attached to the hands in their flat, undeformed state.
        for s in 'RL':
            H=rig.hand[s]
            q=co-np.array(H['W0'])
            p=q@np.stack([H['f0'],H['a0'],H['pn0']]).T
            sel=(p[:,0]>-.086)&(np.linalg.norm(p,axis=1)<.16)
            huv[sel,0]=(p[sel,0]+.09)/.24
            huv[sel,1]=(p[sel,1]+.08)/.16
            huv[sel,2]=0 if s=='R' else 1
            # Tangent projection for the sides of the fingers with a small
            # bias so that the same clumps do not continue round the back.
            hside[sel,0]=(p[sel,0]+.096)/.24
            hside[sel,1]=(.086-p[sel,2]+p[sel,1]*.29)/.16
            hside[sel,2]=huv[sel,2]
            incidence=np.abs(normals[sel]@H['pn0'])
            grade[sel,0]=soft((.78-incidence)/.53)
            grade[sel,1]=soft((p[sel,0]+.044)/.05)
            grade[sel,2]=soft((p[sel,0]-.011)/.058)
        vertex_field(o,'BOY_roll',grade)
        vertex_field(o,'BOY_side',hside)
        vertex_field(o,'BOY_muck',huv)
    for i,mat in enumerate(o.data.materials):
        g=Graph(mat)
        orig=g.old('Base Color')
        v=g.attr('BOY_complexion')
        tiny=g.noise(v,840.,3.,.64)
        specks,blush,smudge=channels(g,fm,g.attr('BOY_cheeks'))
        col=g.mix(g.mul(.69,blush),orig,(1.05,.52,.44),'MULTIPLY')
        col=g.mix(g.mul(.63,specks),col,(.57,.34,.24),'MULTIPLY')
        # Break up the flush with smaller areas of olive-gold and plum.
        vascular=g.noise(v,162.,3.8,.63)
        local=g.add(g.mul(vascular,.62),g.mul(tiny,.38))
        freckles=g.ramp(local,(.16,'B17959'),(.50,'EDDFD0'),(.78,'FFF4EF'))
        col=g.mix(.27,col,freckles,'MULTIPLY')
        if i==0:
            col=g.mix(.16,col,(1.32,1.38,1.54),'MULTIPLY')
            flush,orbit,malar=g.xyz(g.attr('BOY_malar'))
            patches=g.noise(v,57.,4.5,.72)
            clouded=g.add(g.mul(local,.37),g.mul(patches,.63))
            tan=g.ramp(clouded,(.16,'905B4B'),(.4,'B77555'),(.53,'EFC5A9'),(.62,'FFDDD4'),(.89,'FFEFE0'))
            col=g.mix(g.mul(flush,.65),col,tan,'MULTIPLY')
            col=g.mix(g.mul(orbit,.54),col,(.72,.74,.95),'MULTIPLY')
            broken=g.ramp(local,(.26,(.74,.61,.55)),(.48,(.95,.933,.958)),(.63,(1.10,1.16,1.12)),(.81,(1.28,1.25,1.12)))
            col=g.mix(.237,col,broken,'MULTIPLY')
            gloss=g.ramp(clouded,(.22,.23),(.38,.15),(.52,.08),(.66,.005),(.8,.01))
            old=g.old('Roughness')
            rough=g.add(old,g.mad(patches,.31,-.126))
            g.set('Roughness',g.math('MAXIMUM',.31,g.mad(gloss,g.mul(malar,-.71),rough)))
            g.set('Coat Weight',g.add(g.mul(g.old('Coat Weight'),.44),g.mul(malar,g.mul(gloss,.46))))
            g.set('Coat Roughness',.255)
            # Thin ear rims go warmer in the low, backlit angles.
            rim=g.xyz(g.attr('BOY_cartilage'))[0]
            col=g.mix(rim,col,(1.17,.82,.75),'MULTIPLY')
            g.set('Subsurface Scale',g.add(g.mul(g.old('Subsurface Scale'),.95),g.mul(rim,.0021)))
            # Preserve the scanned relief but take down the adult pores.
            # The scanned map supplies broader relief. The fine surface comes
            # from individual pores with gently varying spacing.
            warp=g.node('TexNoise')
            g.put(warp.inputs['Vector'],v)
            g.put(warp.inputs['Scale'],184.)
            g.put(warp.inputs['Detail'],2.)
            field=g.vec('ADD',v,g.vec('MULTIPLY',warp.outputs['Color'],(.0017,.0018,.0021)))
            for n in list(g.nt.nodes):
                if n.bl_idname=='ShaderNodeBump':
                    lum=any(t.from_node.bl_idname=='ShaderNodeRGBToBW' for t in n.inputs['Height'].links)
                    pores=any(t.from_node.bl_idname=='ShaderNodeTexVoronoi' for t in n.inputs['Height'].links)
                    n.inputs['Strength'].default_value*=.32 if lum else (.44 if pores else .63)
                if n.bl_idname=='ShaderNodeTexImage':n.interpolation='Cubic'
                if n.bl_idname=='ShaderNodeTexVoronoi':
                    n.inputs['Scale'].default_value=2210.
                    g.put(n.inputs['Vector'],field)
            # Form the shallow depressions as the muscle pulls. Short,
            # finer wrinkles don't persist when the smile drops.
            from region_boy_play import expression
            smile=g.node('Value').outputs[0]
            smile.node.label='BOY_zygomatic pull'
            for f,gf in B.frames():
                e=expression(gf)
                smile.default_value=min(1.,.66*e['mouthSmileLeft']+.86*e['cheekSquintLeft'])
                smile.keyframe_insert('default_value',frame=f)
            fold,ridge,upper=channels(g,portrait_relief(),g.attr('BOY_cheeks'))
            depth=g.add(g.mul(upper,.87),g.mul(smile,fold))
            hill=g.mul(smile,ridge)
            col=g.mix(g.mul(.68,depth),col,(.55,.38,.34),'MULTIPLY')
            col=g.mix(g.mul(.42,hill),col,(1.21,1.22,1.17),'MULTIPLY')
            g.set('Normal',g.bump(g.mad(depth,-1,hill),.58,.00051,g.old('Normal')))
            from region_boy_joint import tint
            col=tint(g,col,tiny,local)
        if i==1:
            # Fine irregular furrows and a little moisture, especially where
            # the pinched cheek meets the inner part of the lower lip.
            w=g.vec('MULTIPLY',v,(1310.,258.,403.))
            crease=g.ramp(g.noise(w,1,3.4),(.12,.12),(.36,.34),(.46,.79),(.8,.95))
            flat=g.mix(.49,col,'D38F85')
            flat=g.mix(.395,flat,crease,'MULTIPLY')
            col=g.mix(g.mul(.18,local),flat,'F1A3A2')
            # The more exposed lower lip stays wet and pink.
            z=g.xyz(v)[2]
            curve=g.ramp(g.mad(z,100.,-113.9),(.09,0.),(.28,.88),(.55,.82),(.65,.04),(.77,0.))
            col=g.mix(curve,col,(1.24,.96,1.08),'MULTIPLY')
            g.set('Normal',g.bump(crease,.51,.00029))
            moisture=g.mad(tiny,.22,.14)
            g.set('Coat Roughness',g.mad(crease,.13,.038))
            if B.START<=700<=B.END:
                moisture=juice(g,v,moisture,crease)
            g.set('Coat Weight',g.mul(moisture,g.mad(curve,.62,.73)))
            g.set('Roughness',g.mad(crease,.195,.241))
            g.set('Subsurface Scale',.00139)
        if i==2:
            reach,bed,_=g.xyz(g.attr('BOY_keratin'))
            c=g.add(reach,g.mul(tiny,.075))
            tone=g.ramp(c,(.04,'C17D70'),(.22,'E4AD9A'),(.33,'D9867C'),
                    (.76,'E99F8F'),(.86,'DE8D7D'),(.91,'E8C4A8'),(1,'E5CCB1'))
            col=g.mix(g.mul(.66,bed),col,tone)
            g.set('Roughness',g.mad(tiny,.22,.195))
            g.set('Coat Weight',g.mad(vascular,.28,.27))
            g.set('Normal',g.bump(g.noise(v,1370.,2.4),.22,.000082))
        if B.STATE=='D':
            p=g.attr('BOY_muck');_,_,lhs=g.xyz(p)
            roll,wrist,distal=g.xyz(g.attr('BOY_roll'))
            # Blend both projections at the edges over a three-dimensional
            # grain of dry potting soil. The right hand was wiped on the tee.
            left,right,grit=channels(g,hm,p)
            l2,r2,d2=channels(g,hm,g.attr('BOY_side'))
            heavy=g.mix(roll,left,l2)
            light=g.mix(roll,right,r2)
            film=g.noise(v,98,4.5,.71)
            granules=g.noise(v,395,3.4,.67)
            fine=g.noise(v,1084,2.7,.62)
            dust3=g.add(g.mul(fine,.28),g.mad(granules,.45,g.mul(film,.27)))
            rubbed=g.ramp(film,(.05,.096),(.25,.12),(.43,.18),(.49,.51),(.56,1.),(.92,1.))
            high=g.mul(g.mul(heavy,.74),rubbed)
            soil=g.mix(lhs,g.mul(light,.41),high)
            crumbs=g.add(g.mul(granules,.36),g.mad(fine,.19,g.mul(film,.45)))
            little=g.ramp(crumbs,(.17,0),(.536,.0),(.597,.045),(.645,.78),(.67,.97))
            flake=g.ramp(dust3,(.23,.024),(.35,.18),(.42,.46),(.54,.94),(.7,1.4))
            bits=g.mul(g.add(.35,distal),g.mul(little,.89))
            soil=g.add(g.mul(soil,flake),bits)
            soil=g.add(soil,g.mad(film,.35,-.143))
            soil=g.mul(wrist,soil)
            if i==2:
                grime=g.ramp(c,(.2,.12),(.65,0),(.805,.16),(.88,.87),(.94,.21))
                soil=g.add(g.mul(soil,.44),g.mul(grime,g.mul(bed,film)))
            cover=g.math('MAXIMUM',soil,g.mul(smudge,.77))
            actual=g.mul(cover,g.mad(tiny,.84,.64))
            dust=g.ramp(dust3,(.1,'34271F'),(.48,'503B2D'),(.57,'6F523E'),(.74,'A88765'))
            strength=g.ramp(actual,(0,0),(.09,.145),(.32,.67),(.595,.95),(.84,1.))
            col=g.mix(strength,col,dust)
            g.set('Roughness',g.mix(strength,g.old('Roughness'),.81))
            # Restrict fragment relief to the dirt. This also avoids a second
            # layer of high-frequency bump on clean, directly lit skin.
            height=g.mul(g.mul(actual,dust3),g.ramp(cover,(.012,0.),(.15,.71),(.27,1.)))
            g.set('Normal',g.bump(height,.43,.00068,g.old('Normal')))
            g.set('Subsurface Weight',g.mix(strength,.958,.01))
            g.set('Coat Weight',g.mix(strength,g.old('Coat Weight'),0.))
        g.set('Base Color',col)

def reshape(o,offset):
    me=o.data
    for k in me.shape_keys.key_blocks:
        co=np.empty(offset.shape,'f')
        k.data.foreach_get('co',co.ravel())
        k.data.foreach_set('co',(co+offset).astype('f').ravel())
    me.vertices.foreach_set('co',np.asarray(hk._np_co(me)+offset,'f').ravel())

def teeth(arm):
    o=hk.parts(arm)['teeth'];me=o.data
    co=hk._np_co(me)
    comp=hk._components(me)
    after=co.copy()
    for i in range(1,len(comp)):
        ids=comp[i];p=co[ids]*1000
        centre=p.mean(0);x,y,z=centre;sg=1 if x>0 else -1
        q=p-centre
        if i in (24,32):
            # New larger permanent central incisors, minute three-lobed cutting edge.
            q[:,0]*=1.145
            q[:,2]*=1.174
            centre[0]=sg*(4.62+.064*sg)
            centre[2]-=.42 if sg<0 else .04
            # A straighter new edge than the worn primary teeth beside it.
            cutting=soft((-q[:,2]-1.95)/1.31)
            q[:,0]-=.058*q[:,2] if sg>0 else .024*q[:,2]
            q[:,2]=q[:,2]*(1.-.61*cutting)+cutting*(-2.39-.125*np.cos(q[:,0]*2.63))
            q[:,2]+=q[:,0]*(.094 if sg>0 else .043)
            q[:,1]-=q[:,0]*.055*sg+.28*cutting
            q[:,0]*=1+.047*cutting
        elif i in (23,31):
            centre[0]+=sg*1.73
            centre[2]+=.48*sg-.25
            q[:,0]*=.931;q[:,2]*=1.01
            q[:,2]-=.16*q[:,0]*sg
            q[:,1]-=.104*q[:,0]
        elif i in (22,30):
            centre[0]+=sg*.63
            centre[2]-=.01
        elif i<=16:
            q[:,2]+=.035*sg*q[:,0]
        centre[1]+=.21*sin(i*7.53)
        after[ids]=(q+centre)/1000
    x,y,z=co.T
    front=soft((-y-.091)/.031)
    top=soft((z-1.144)/.005)
    for i in range(1,len(comp)):top[comp[i]]=int(i>16)
    after[:,1]-=front*(.0015+top*.00275)
    after[:,0]+=np.sign(x)*.0015*soft((abs(x)-.007)/.01)
    # Slight differences in colour and polish, the new teeth cooler at
    # the translucent ends. Do not change the bite transfer to the gum.
    fields=np.zeros_like(after)
    for i,ids in enumerate(comp[1:],1):
        q=after[ids]
        fields[ids,0]=((q[:,2]-q[:,2].min())/np.ptp(q[:,2])) if i>16 else 1.-(q[:,2]-q[:,2].min())/np.ptp(q[:,2])
        fields[ids,1]=.33+.18*np.sin(i*2.5)+.28*(i in (22,24,30,32))
    reshape(o,after-co)
    vertex_field(o,'BOY_incisors',fields)
    enamel=Graph('young ivory')
    enamel.set('Subsurface Weight',.23);enamel.set('Subsurface Scale',.00089)
    enamel.set('Coat Weight',.64);enamel.set('Coat Roughness',.10)
    enamel.set('Roughness',.265)
    vertex_field(o,'BOY_dentin',after)
    p=enamel.attr('BOY_dentin')
    grain=enamel.noise(p,367.)
    x,y,z=enamel.xyz(p)
    relief=enamel.noise(enamel.vec('MULTIPLY',p,(850.,750.,184.)),1.,2.5)
    ivory=enamel.mix(grain,'EAE0D2','FFFDF5')

    ht,tint,_=enamel.xyz(enamel.attr('BOY_incisors'))
    tone=enamel.ramp(ht,(0.,'8A7972'),(.105,'C6CFD6'),(.255,'FFFAEB'),(.50,'DFB99C'),(.95,'A6795B'))
    glaze=enamel.mix(tint,ivory,(.96,.88,.78),'MULTIPLY')
    enamel.set('Base Color',enamel.mix(.74,glaze,tone))
    enamel.set('Roughness',enamel.mad(grain,.21,.116))
    enamel.set('Normal',enamel.bump(relief,.34,.000195))
    me.materials.append(enamel.m)
    gum=set(comp[0])
    root=Graph(me.materials[0])
    root.set('Base Color',root.mix(.51,root.old('Base Color'),'943C3D'))
    root.set('Roughness',.43)
    root.set('Coat Weight',.11)
    for f in me.polygons:
        f.use_smooth=True
        if f.vertices[0] not in gum:f.material_index=1
    # Keep the front incisal line from disappearing under subdivision.
    central=set(comp[24])|set(comp[32])
    crease=me.attributes.new('crease_edge','FLOAT','EDGE')
    for e in me.edges:
        a,b=e.vertices
        if a in central and max(after[a,2],after[b,2])<1.14545:
            crease.data[e.index].value=.35
    m=o.modifiers.new('Enamel','SUBSURF');m.levels=0;m.render_levels=1

def eyes(arm):
    r=hk.parts(arm)
    brows=r['brows'].data
    for n in brows.materials[0].node_tree.nodes:
        if n.bl_idname=='ShaderNodeBsdfHairPrincipled':
            n.inputs['Melanin'].default_value=.26
    rad=brows.attributes.get('radius')
    if rad:
        a=np.empty(len(rad.data),'f');rad.data.foreach_get('value',a)
        rad.data.foreach_set('value',a*.68)
    c=Graph(r['eyes'].data.materials[0])
    c.set('Base Color',c.mix(.36,c.old('Base Color'),(.71,1.06,1.21),'MULTIPLY'))
    c.set('Roughness',.36)
    mat=r['lashes'].data.materials[0]
    for n in mat.node_tree.nodes:
        if n.type=='MATH' and n.operation=='MULTIPLY':n.inputs[1].default_value=.31
