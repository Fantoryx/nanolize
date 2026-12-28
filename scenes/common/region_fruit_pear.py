"""A single pear surface, split along the two paths of the knife. Mesh coordinates in mm.
Each part stays in whole-pear space. Analytic skin normals continue across both splits.
"""
from math import tau, pi, sin, cos, hypot, sqrt, exp, radians
import random
import numpy as np
import base as B
from region_fruit_tools import (Shell, Shader, link, material, ellipsoid,
                                smoothstep as smooth, mm, board_at_shutter)

SKIN_SEED = 173
STEM_SEGMENTS = 52
SEPALS = 5
STYLES = 11
CELL_COUNTS={1:1731,-1:1810,0:723}
BEAD_SIDES=6
BEAD_PROFILE=((-0.08,1.),(.68,.656),(.96,.275))
LONGITUDES = 216
PROFILE_STEP = .78
PEEL = .14
SLICE = B.CUT_X*1000
# y,z, length, breadth, lean of the tip
PIPS = ((-4.23,35.21,8.5,4.7,.235),(3.7,37.15,7.86,4.34,-.33))
# y,z of the chamber is on the face of C which ends up uppermost.
NAMES = {1:'Cheek_A',-1:'Cheek_B',0:'Core_C'}

# Scratch positions in azimuth and height, length and thickness, angle from horizontal.
SCUFFS=((81.,55.,9.2,1.09,-.193),(82.,18.35,12.3,.52,.27),(133.,43.,7.4,1.06,-.31))

def tissue(name,colour,rough):
    """Work in the fruit's undeformed coordinates. A pore on either side of
    the knife travels with the peel when the edge pushes the tissue aside."""
    s=Shader(name,colour,rough)
    attr=s.node('Attribute','Before cutting')
    attr.attribute_name='FRUIT_tissue_mm'
    s.xyz=attr.outputs['Vector']
    return s

def cells(s,size,title):
    v=s.node('TexVoronoi',title)
    s.put(v.inputs['Vector'],s.xyz)
    v.inputs['Scale'].default_value=1/size
    return v.outputs['Distance'],v.outputs['Color']

def damage(s,n,grain,z):
    """Healed scuffs follow the curvature, not projected through opposite side of fruit."""
    scratches=0.
    for az,h,length,thickness,lean in SCUFFS:
        a=radians(az)
        u=s.vec('DOT_PRODUCT',s.xyz,(-sin(a),cos(a),0))
        v=s.sub(s.sub(z,h),s.mul(lean,u))
        v=s.add(v,s.mad(n,2.5,-1.25))
        along=s.mul(s.ab(u),1.95/length)
        groove=s.add(s.mul(s.ab(v),1.53/thickness),s.mul(along,along))
        groove=s.add(groove,s.mad(grain,2.,-1.))
        side=s.vec('DOT_PRODUCT',s.xyz,(cos(a),sin(a),0))
        scratch=s.mul(s.remap(groove,.28,1.7,1,0),s.remap(side,0,9))
        scratches=s.calc('MAXIMUM',scratch,scratches)
    return scratches

def cut_lip(s,x,z,grain,patch):
    """A narrow ridge of fluid held at the tear in the cuticle. z is a
    material coordinate, so the advancing front stays on the affected cells."""
    if B.END<365: return 0.,0.
    from region_fruit_board import animated
    pressed=0.
    for sign,touch in ((1,365),(-1,401)):
        phase=1.
        if B.START<=touch:
            keys=[(touch-1,0.)]
            for g in range(touch,touch+17):
                edge=(B.knife(g).translation.z-B.board(g).translation.z)*1000.
                keys.append((g,1.-max(edge,0.)*.01))
            phase=s.remap(s.add(z,s.mad(animated(s,'Peel pressure '+str(sign),keys),100.,-100.)),.0,2.54)
        dist=s.ab(s.sub(x,sign*SLICE))
        width=s.add(dist,s.mad(patch,.78,-.39))
        roll=s.mul(phase,s.remap(width,.091,.92,1.,0.,'SMOOTHSTEP'))
        pressed=s.calc('MAXIMUM',pressed,roll)
    wet=s.mul(s.remap(grain,.34,.64,.45,1.),pressed)
    return pressed,wet

def skin_material():
    s=tissue('Sun cheek and bloom','B9B646',.43)
    x,y,z=s.sep()
    pools=s.noise(27,3,.52,title='Gold above the green ground')
    small=s.noise(4.6,4,.57,title='Mottling')
    fine=s.noise(.74,2,.6,title='Bloom')
    # Golden shoulders, a trace of green around the stem, thin wrinkled red stripes.
    hue=s.add(s.mul(pools,.66),s.mul(small,.34))
    hue=s.add(hue,s.mad(s.remap(z,67,95),-.114,.047))
    gold=s.ramp(hue,[(.22,'55671F'),(.40,'99A12B'),(.54,'C4BA31'),(.72,'F3CE4C')],'EASE')
    streak=s.noise(2.1,3,.51,v=s.vec('MULTIPLY',s.xyz,(1.,1.,.26)),dist=.46,
                   title='Vertical breaks in cheek')
    hot=s.sub(s.mul(y,.62),x)
    hot=s.add(hot,s.mad(small,27,-13.5))
    hot=s.add(hot,s.mad(streak,42,-21))
    hot=s.sub(hot,s.mul(19,s.remap(z,26,1)))
    hot=s.sub(hot,s.mul(7,s.remap(z,66,87)))
    flame=s.remap(hot,4,32,0,1,'SMOOTHSTEP')
    blush=s.ramp(s.add(s.mul(pools,.43),s.mul(small,.57)),
                 [(.2,'722115'),(.45,'AD321A'),(.57,'D65022'),(.72,'EF742B')])
    col=s.mix(gold,blush,flame)
    col=s.mix(col,s.remap(fine,.26,.74,.51,1.18),.9,'MULTIPLY')
    # Lenticular pores: a darker centre in a diffuse light halo, interrupted by wax.
    d,rand=cells(s,1.51,'Unevenly distributed lenticels')
    a,b,c=s.sep(rand)
    d=s.add(d,s.mad(fine,.142,-.071))
    size=s.add(s.mad(a,.135,.105),s.remap(z,31.,10.,0.,.019))
    v=s.sub(d,size)
    dark=s.remap(v,-.045,.063,1,0)
    vis=s.remap(b,.1,.79,.37,.948)
    halo=s.mul(s.remap(v,-.033,.152,.78,0),vis)
    # Tiny buff islands where the cheek never reddened, some of them
    # ruptured to dark pinpricks. The shadier flank has mostly brown pores.
    col=s.mix(col,s.mix('C38B25','FFC149',flame),halo)
    dotcol=s.mix('552E0E',s.mix('512307','FFE18A',s.remap(c,.54,.79)),flame)
    col=s.mix(col,dotcol,s.mul(dark,vis))
    eye=s.mul(s.remap(v,-.108,-.046,1,0),s.remap(c,.68,.78,1.,.06))
    col=s.mix(col,'29180A',s.mul(eye,.63))
    # Tiny haloes of discoloured tissue around a few larger breathing pores.
    spot,scatter=cells(s,4.51,'Old corked pores')
    q,r,p=s.sep(scatter)
    wiggle=s.add(spot,s.mad(fine,.17,-.085))
    sparse=s.remap(q,.44,.78,.02,.976)
    bruise=s.mul(s.remap(wiggle,.05,.376,1.,0.),sparse)
    col=s.mix(col,'82511B',s.mul(bruise,.80))
    abscess=s.mul(s.remap(wiggle,.074,.149,1.,0.),sparse)
    col=s.mix(col,s.mix('2C1709','9A5920',p),abscess)
    # Rough cork around the eye, a few sparse ruptures along the shoulders.
    base=s.add(z,s.mad(small,23,-11.5))
    edge=s.calc('MAXIMUM',s.remap(base,2,14,1,0),s.remap(base,90,98))
    cork=s.add(s.mul(fine,.28),s.mul(small,.72))
    flags=s.remap(cork,.626,.722,0,.77)
    russet=s.calc('MAXIMUM',s.mul(edge,s.remap(fine,.22,.67,.38,1)),flags)
    # Scab edges follow the grain of a healed cuticle.
    patch=s.noise(1.01,4,.62,v=s.vec('MULTIPLY',s.xyz,(1.,1.,.34)),dist=.42)
    stripe=damage(s,small,fine,z)
    scar=s.mul(s.remap(stripe,.05,.79),s.remap(patch,.31,.58,.61,1.))
    damage_mask=s.calc('MAXIMUM',scar,russet)
    amber=s.ramp(fine,[(.25,'40190B'),(.49,'79350D'),(.72,'C99341')])
    col=s.mix(col,amber,damage_mask)
    col=s.mix(col,'331C0B',s.remap(stripe,.65,1,0,.87))
    collar=s.vec('DISTANCE',s.xyz,(.132,3.1,94.6))
    close=s.add(collar,s.mad(streak,6.7,-3.35))
    close=s.add(close,s.mad(patch,2.6,-1.30))
    dapple=s.remap(close,3.21,7.28,.95,0.)
    col=s.mix(col,s.mix('4E230D','B88137',fine),dapple)
    wrinkle=s.add(s.mul(small,.46),s.mul(s.noise(1.72,3,.62),.52))
    wrinkle=s.sub(wrinkle,s.mul(dapple,s.remap(patch,.33,.61,.18,.68)))
    pores=s.sub(fine,s.mul(dark,.69))
    pores=s.sub(pores,s.mul(abscess,.82))
    pores=s.sub(pores,s.mul(scar,.79))
    if B.SID=='S8':
        from region_fruit_board import animated
        time=animated(s,'Peel broken at bite',[(700,.0),(700.5,.38),(701,.97),(702,1.)])
        revealed=s.mul(s.attr('tooth'),time)
        col=s.mix(col,s.mix('E1BF81','FFFAEB',s.remap(fine,.29,.66,.39,1.)),revealed)
    pressed,wet=cut_lip(s,x,z,fine,patch)
    col=s.mix(col,s.mix('8B651C','D3A836',patch),s.mul(.47,pressed))
    s.set('Base Color',col)
    corky=s.calc('MAXIMUM',damage_mask,s.calc('MAXIMUM',abscess,dark))
    sheen=s.add(s.remap(hue,.36,.65,.522,.325),s.mul(corky,.23))
    s.set('Roughness',s.sub(sheen,s.mul(wet,.168)))
    rough=s.bump(wrinkle,.48,.82)
    peel=s.bump(pores,.115,.81,normal=rough,coat=True)
    if B.END>=365:
        s.bump(s.mad(wet,.47,s.mul(pressed,-1.)),.351,.92,normal=peel,coat=True)
    bloom=s.mul(s.remap(patch,.28,.68,.02,.176),s.sub(1.,corky))
    s.set('Coat Weight',s.mad(wet,.92,bloom,clip=True))
    s.set('Coat Roughness',s.remap(pools,.26,.68,.304,.183))
    s.set('Subsurface Weight',.229)
    s.set('Subsurface Scale',.00136)
    s.set('Subsurface Radius',(1.0,.66,.29))
    return s.finish()

def seed_bundle(s,col,y,z,axis,grain,clear):
    """The vascular trace forks around the chambers, then tapers back to the eye."""
    axis=s.add(axis,s.mad(clear,.86,-.43))
    v=s.ab(axis)
    length=s.mad(z,.056,-1.975)
    height=s.mul(length,length)
    u=s.mul(v,.075)
    ellipse=s.add(height,s.mul(u,u))
    band=s.ab(s.sub(ellipse,.92))
    ring=s.remap(band,.018,.19,.265,0)
    cloud=s.remap(ellipse,.22,1.08,.31,0)
    col=s.mix(col,'D4AB5F',s.add(ring,cloud))
    # Continuous fibres from stem to calyx, slightly splayed around the chambers.
    streak=s.noise(.93,3,.57,v=s.pack(axis,s.mul(z,.14),.0),dist=.14,title='Vascular fibres')
    inside=s.remap(z,88,56)
    width=s.add(s.remap(height,.14,.8,5.8,1.04),s.mul(inside,.56))
    trace=s.remap(s.sub(v,width),-1.05,1.72,1.,0.)
    stem=s.remap(z,58,89,.51,.85)
    col=s.mix(col,s.mix('AF813A','F7DF95',streak),s.mul(trace,stem))
    thread=s.remap(s.add(v,s.mad(grain,1.71,-.855)),.13,.68,.65,0)
    col=s.mix(col,'986337',s.mul(thread,stem))
    pit=s.attr('chamber')
    cross=s.add(pit,s.mad(grain,.23,-.115))
    col=s.mix(col,'EFD89B',s.remap(cross,.09,.33))
    col=s.mix(col,'9D6738',s.remap(cross,.23,.575))
    return s.mix(col,'593317',s.remap(cross,.43,.89))

def cheek_grain(s,col,y,z,inside,clear,grain):
    """Most of the cheek is plain juice-bearing flesh. A few arcs of
    compact pale cells under the rind run down from the stalk and thin
    towards the eye. No centre trace, chamber or pips here."""
    near=s.add(inside,s.mad(clear,3.4,-1.7))
    path=s.add(near,s.mad(grain,1.6,-.8))
    # Follow the actual cut boundary, varying depth and width.
    ch=s.noise(1.04,2,.62,v=s.pack(s.mul(z,.136),path,s.mul(y,.137)),dist=.34,
               title='Fibres below the skin')
    arc=s.remap(s.ab(s.sub(path,7.6)),.47,1.6,.81,0.)
    soft=s.remap(near,.53,18.,1.,0.)
    lateral=s.mul(s.remap(ch,.492,.67),s.add(arc,soft))
    col=s.mix(col,'9E8039',s.mul(.33,lateral))
    # Clusters of the ivory stone cells, resting in translucent juice.
    clearpath=s.add(s.mul(.58,clear),s.mul(.42,ch))
    clump=s.mul(s.remap(clearpath,.478,.387),s.remap(near,1.,8.))
    grit=s.noise(.98,2,.57,title='Pale granular bundles')
    split=s.remap(s.add(grit,s.mad(grain,.72,-.36)),.434,.62)
    col=s.mix(col,'BD9F55',s.mul(clump,.37))
    col=s.mix(col,'FFFCDB',s.mul(clump,split))
    return col

def flesh_material(core):
    """Wet, ivory, granular. Both cheeks are plain. Only C gets the fibre and chambers."""
    s=tissue('Seedbed' if core else 'Flesh','EFE9D2',.24)
    x,y,z=s.sep()
    grain=s.noise(.58,3,.6,title='Grit cells')
    clear=s.noise(5.78,4,.61,dist=.31,title='Translucent patches')
    masses=s.noise(21,4,.54,title='Clouded pulp')
    d=s.add(s.attr('inside'),s.mad(clear,2.1,-1.05))
    edge=s.remap(d,.14,6.42,1,0,'SMOOTHSTEP')
    tint=s.add(s.mul(clear,.46),s.mul(masses,.54))
    col=s.ramp(tint,[(.23,'C69D46'),(.385,'E9D365'),(.49,'FAF19F'),(.664,'FFFFD6')])
    # Denser green-gold band under the skin. On the south cheek, ochre and pink.
    sun=s.remap(s.sub(s.mul(y,.77),x),3,24)
    rim=s.mix('9EAD20','D68D16',sun)
    col=s.mix(col,rim,s.mul(edge,.83))
    col=s.mix(col,'73621D',s.remap(d,.06,1.21,.95,0))
    white_cells=s.remap(grain,.23,.74,.72,1.26)
    col=s.mix(col,white_cells,.86,'MULTIPLY')
    # Small, uneven clusters of opaque stone cells in translucent flesh.
    sugar,rand=cells(s,.975,'Stone-cell clusters')
    alpha,clearance,r=s.sep(rand)
    size=s.mad(alpha,.178,.136)
    v=s.add(s.sub(sugar,size),s.mad(grain,.78,-.39))
    center=s.mul(s.remap(v,-.061,.13),s.remap(clearance,.24,.76,.45,1.))
    cloud=s.remap(clear,.43,.59,.9,.17)
    specks=s.mul(s.remap(v,-.086,.143,1.,0.),cloud)
    col=s.mix(col,s.mix('FFEBAB','FFFDD7',alpha),specks)
    # Small isolated brown flecks close to the peel, no seeds on a cheek.
    grains=s.mul(s.remap(grain,.647,.732),s.remap(r,.65,.88))
    col=s.mix(col,'8D5718',s.mul(grains,s.mad(edge,.63,.27)))
    # Discontinuous lines of denser cells running up from the eye under the peel.
    axis=s.add(d,s.mad(clear,.98,-.49))
    fibres=s.noise(.91,3,.53,v=s.pack(x,axis,s.mul(z,.27)),dist=.31,title='Fibrous inner rind')
    pith=s.mul(s.remap(fibres,.51,.76,0.,.66),s.remap(d,.4,10.6,1.,0.))
    col=s.mix(col,s.mix('AB913F','CE9751',sun),pith)
    if core:
        line=s.mad(masses,4.2,-2.1)
        axis=s.sub(s.add(y,line),s.remap(z,54,89,0,2.85))
        col=seed_bundle(s,col,y,z,axis,grain,clear)
    else:
        col=cheek_grain(s,col,y,z,d,clear,grain)
    # Clear honey-coloured flesh around crisp white stone cells,
    # especially along the boundary of the thin peel.
    inner=s.remap(d,.24,1.18)
    ivory=s.mul(s.remap(grain,.593,.714),s.mul(inner,s.mad(edge,.61,.39)))
    col=s.mix(col,'FFFFE7',ivory)
    s.set('Base Color',col)
    s.set('Roughness',s.remap(clear,.31,.62,.096,.241))
    s.set('IOR',1.407)
    s.set('Subsurface Weight',s.remap(specks,.03,.79,.422,.206))
    s.set('Subsurface Scale',.00385)
    s.set('Subsurface Radius',(1.,.90,.59))
    saturation=s.remap(clear,.28,.68,1.,.74)
    s.set('Coat Weight',saturation)
    s.set('Coat Roughness',s.remap(grain,.27,.7,.052,.162))
    s.set('Coat IOR',1.365)
    normal=s.bump(clear,.24,.92)
    pulp=s.bump(s.sub(grain,s.mul(center,.43)),.237,.92,normal)
    # Rounded liquid menisci follow a different topography from the cell structure.
    shine=s.noise(1.17,2,.57,dist=.55,title='Broken film of juice')
    furrows=s.noise(.69,2,.58,v=s.pack(x,s.add(y,s.mul(z,.226)),s.mul(z,.14)),
                    dist=.12,title='Drag of the edge')
    grooves=s.mul(s.remap(furrows,.53,.735),s.remap(clear,.35,.72,.03,.33))
    pooled=s.remap(clear,.39,.59,.49,1.38)
    film=s.mul(s.add(shine,grooves),pooled)
    s.set('Coat Normal',s.bump(film,.91,.97,pulp))
    s.set('Normal',pulp)
    return s.finish()

def profile():
    """Rounded lower lobes, the shared measured contour, shallow socket round pedicel."""
    base=[(z*1000,r*1000) for z,r in B.PEAR_PROFILE]
    rings=[(3.86,1.15),(3.67,2.3),(3.13,3.6),(2.34,4.8),(1.34,6.3),
           (.57,7.8),(.13,9.1),(0.,10.15),(0.,11.)]
    for (z,r),(h,r2) in zip(base,base[1:]):
        k=int((h-z)/PROFILE_STEP)+1
        for step in range(1,k+1):
            t=z+(h-z)*step/k
            rings.append((t,B.at(base,t)[0]))
    rings.extend([(94.98,2.51),(94.76,1.97),(94.48,1.53),(94.3,.92)])
    return rings

def pear_point(theta,r,h):
    """Unequal basal lobes, flattened cheek and a short crooked neck.
    The support of a rolling cheek is most sensitive to the X extrema at mid-height.
    """
    a=theta
    c,s=cos(a),sin(a)
    lobe=.55*sin(5*a+.4)+.22*sin(3*a-1.67)+.14*cos(2*a+.9)+.095*sin(7*a-1.36)
    waist=smooth(51,87,h)
    end=smooth(21,2,h)
    t=h*.08
    pr=.50*sin(3*a+.57*t)+.30*sin(4*a-.76*t)+.36*cos(2*a-.12*t+.4)
    k=smooth(0.,6.,r)
    ripple=(.077*sin(13*a+t)+.052*cos(17*a-2*t)+.049*sin(6*a+5.4*t))*k
    # Very small height changes at the underside, no change to contact at the edge.
    z=h+end*(lobe+.89)*k*.80+smooth(84,95,h)*(.56*pr-.43)*k
    radius=r+k*(end*lobe*.96+.61*pr+.17*sin(9*a-.67*t))+ripple
    # A thumb of growth at the left shoulder, one shallow dimple below.
    # Stay clear of the two areas supporting the fruit after the cuts.
    arch=.91*exp(-((h-61.)/9.7)**2)
    radius+=arch*(sin(2.*a+.65)+.27*cos(5.*a+1.4))
    radius-=.67*exp(-((h-48.)/4.5)**2-14*(1.-cos(a+.28)))
    radius+=.87*exp(-((h-18.)/8.1)**2-11*(1.-cos(a+.39)))
    radius+=.38*exp(-((h-8.)/5.2)**2-16*(1.-cos(a-2.4)))
    # One more millimetre on the side of the neck the boy bites.
    radius+=.443*exp(-((h-76.)/6.2)**2-7.3*(1.-cos(a+2.96)))
    x=radius*c-.96*waist+1.092*smooth(64,86,h)-.61*exp(-((h-66.)/8.)**2)
    support=exp(-((h-38)/13)**2)*c*c
    x=x+(r*c-x)*support
    y=radius*s*(1-.02*smooth(16,33,h))+.52*sin(h*.08)*k+3.1*waist-.98*exp(-((h-57.)/9.4)**2)
    # Low points of two lobes share the resting plane either side of the eye.
    support=exp(-((abs(x)-11.)/4.2)**2-(y/6.2)**2)
    z=max(0., z - (.071+.83*support)*smooth(4.,1.,z))
    return x,y,z

def orchard():
    """Generate one watertight, dimpled surface. Keep its normals through clipping."""
    pp=profile()
    loops=np.asarray([[pear_point(tau*j/LONGITUDES,r,z) for j in range(LONGITUDES)] for z,r in pp])
    dt=np.roll(loops,-1,axis=1)-np.roll(loops,1,axis=1)
    dh=np.gradient(loops,axis=0)
    normals=np.cross(dt,dh)
    normals/=np.linalg.norm(normals,axis=2)[:,:,None]
    points=np.concatenate([loops,normals],axis=2).reshape((-1,6)).tolist()
    n=LONGITUDES
    ng=len(points)
    quads=[tuple(range(n))[::-1],tuple(range(ng-n,ng))]
    quads.extend((j-1 if j%n else j+n-1,j,j+n,j+n-1 if j%n else j+2*n-1) for j in range(ng-n))
    return points,quads

def clip(poly, x, sign):
    out=[]
    p=poly[-1]
    for q in poly:
        a=sign*(p[0]-x)>=0
        b=sign*(q[0]-x)>=0
        if a!=b:
            u=(x-p[0])/(q[0]-p[0])
            out.append([x]+[p[j]+u*(q[j]-p[j]) for j in range(1,6)])
        if b: out.append(q)
        p=q
    return out

def pit(y,z):
    depth=0
    for cy,cz,h,w,lean in PIPS:
        dz=z-cz
        v=(y-cy-dz*lean)/(w*.75)
        u=dz/(h*.71)
        depth+=3.5*exp(-.86*(v*v+u*u)**1.52)
    return depth

def _cap(b, rim, side, plane, attr,inside):
    """Follow the outline of the actual cut, including an exceedingly fine strip of peel."""
    x=plane*SLICE
    cy,cz=.06,37.1
    prev=rim
    res=42 if side==0 and x<0 else 21
    for j in range(res):
        row=[]
        for i in rim:
            _,y,z=b.v[i]
            d=hypot(y-cy,z-cz)
            k=(1.-PEEL/d)*(1.-j/res)
            y=cy+(y-cy)*k
            z=cz+(z-cz)*k
            depth=pit(y,z) if x<0 and side==0 else 0.
            row.append(b.point((x+depth,y,z)))
            attr.append(depth*.24)
            inside.append(d*(1-k))
        # rim traverses edges in the desired order for cap.
        b.span(prev,row,1 if j==0 else 2)
        prev=row
    centre=b.point((x+(pit(cy,cz) if x<0 and side==0 else 0.),cy,cz))
    attr.append(0.)
    inside.append(35.)
    for k in range(len(prev)): b.face((prev[k-1],prev[k],centre),2)

def slice_fruit(side, whole, mats, parent):
    """Clip in the same direction for all of A, B, C. No coincident overlays on the peel."""
    verts,faces=whole
    b=Shell()
    ids={}
    normals=[]
    planes=[(side,side)] if side else [(1,-1),(-1,1)]
    edge={s:{} for s,d in planes}
    def vertex(p):
        # Only intersections made from opposite edge orientations need rounding.
        key=tuple(round(x,7) for x in p[:3]) if abs(abs(p[0])-SLICE)<1e-7 else tuple(p[:3])
        if key not in ids:
            ids[key]=b.point(p[:3])
            normals.append(p[3:])
        return ids[key]
    # The whole surface is common. Pre-classify its uncut faces for each piece.
    region=[1 if p[0]>SLICE else -1 if p[0]<-SLICE else 0 for p in verts]
    for f in faces:
        code=region[f[0]]
        if len(f)==4 and code==region[f[1]]==region[f[2]]==region[f[3]]:
            if code==side:b.face(tuple(vertex(verts[j]) for j in f))
            continue
        ps=[verts[j] for j in f]
        for s,d in planes:
            ps=clip(ps,s*SLICE,d)
            if not ps: break
        if not ps: continue
        ix=list(dict.fromkeys(vertex(p) for p in ps))
        if len(ix)<3: continue
        b.face(ix)
        for j,k in enumerate(ix):
            a=ix[j-1]
            if abs(abs(b.v[k][0])-SLICE)<1e-7 and abs(b.v[a][0]-b.v[k][0])<1e-7:
                edge[1 if b.v[k][0]>0 else -1][k]=a
    nskin=len(b.f)
    attr=[0.]*len(b.v)
    inside=[0.]*len(b.v)
    for s,loop in edge.items():
        rim=[next(iter(loop))]
        while loop[rim[-1]]!=rim[0] and len(rim)<len(loop):
            rim.append(loop[rim[-1]])
        if len(rim)!=len(loop): raise ValueError('Open pear cut')
        _cap(b,rim,side,s,attr,inside)
    o=b.mesh(NAMES[side],mats,parent)
    me=o.data
    # Custom loop normals keep light continuous across cuts until the blade arrives.
    ln=[normals[i] if j<nskin else (0.,0.,0.) for j,f in enumerate(b.f) for i in f]
    for p in list(me.polygons)[nskin:]:
        if p.material_index==1: p.use_smooth=False
    me.normals_split_custom_set(ln)
    a=me.attributes.new("FRUIT_tissue_mm","FLOAT_VECTOR","POINT")
    a.data.foreach_set("vector",np.asarray(b.v,dtype=np.float32).ravel())
    a=me.attributes.new("inside","FLOAT","POINT")
    a.data.foreach_set("value",np.asarray(inside,dtype=np.float32))
    if side==0:
        a=me.attributes.new('chamber','FLOAT','POINT')
        a.data.foreach_set('value',np.asarray(attr,dtype=np.float32))
    return o

def pip_material():
    s=Shader('Toasted pips','442414',.285)
    x,y,z=s.sep()
    streak=s.noise(.95,3,.53,v=s.pack(x,y,s.mul(.21,z)),dist=.18)
    kernel=s.ramp(streak,[(.19,'160E0A'),(.46,'39190E'),(.59,'572C13'),(.76,'8A501E')])
    s.set('Base Color',kernel)
    s.set('Roughness',s.remap(streak,.31,.76,.315,.215))
    s.set('Coat Weight',.26)
    s.set('Coat Roughness',.16)
    s.bump(streak,.067,.67,coat=True)
    return s.finish()

def pips(root):
    m=pip_material()
    for i,(cy,cz,h,w,lean) in enumerate(PIPS):
        def F(x,y,z):
            # Pips have a flattened, lightly ridged hull and a more acute upper end.
            factor=1.-.29*z-.26*z*z*z
            x=x*(1.-.22*z)*(1.+.072*cos(y*8.2-z))
            return x,y*factor+lean*z*h/w+.097*z*z,z+.07*y
        o=ellipsoid('Pip_%d'%(i+1),root,m,(-9.14,cy,cz),(1.59,w*.47,h*.536),
                    n=28,rings=18,shape=F)
        open_cut(o,0,True)

def stem_material():
    s=Shader('Stalk','765428',.51)
    x,y,z=s.sep()
    u=s.attr('rib')
    surface=s.noise(.67,2,.63)
    bark=s.noise(2.9,3,.61,dist=.43,title='Weathering')
    streak=s.add(s.mul(bark,.73),s.mul(u,.27))
    deep=s.ramp(streak,[(.22,'291608'),(.39,'432309'),(.49,'5B370F'),
                         (.63,'90652D'),(.76,'AD8644')])
    tip=s.remap(z,114,119.9,.0,.5)
    yellow=s.mix(deep,'4C2511',tip)
    low=s.remap(z,94,103,.48,0)
    green=s.mix(yellow,'6D701E',s.mul(low,s.remap(bark,.32,.63)))
    line=s.noise(.68,3,.54,v=s.pack(x,y,s.mul(z,.239)),dist=.18)
    flecks=s.remap(surface,.619,.736,.0,.81)
    green=s.mix(green,'D0AF66',flecks)
    scale=s.noise(1.14,3,.55,dist=.24)
    barkflake=s.remap(s.add(scale,s.mad(surface,.48,-.24)),.582,.76,0.,.78)
    skin=s.mix(green,'CB9E60',barkflake)
    skin=s.mix(skin,s.remap(line,.26,.73,.27,1.35),.93,'MULTIPLY')
    s.set('Base Color',skin)
    s.set('Roughness',s.remap(bark,.28,.73,.404,.704))
    normal=s.bump(s.mad(line,.63,scale),.214,.92)
    s.bump(s.add(surface,s.mul(flecks,.68)),.133,.76,normal)
    return s.finish()

def pedicel(root):
    """A bent, ribbed stalk. The irregular break tapers to the actual attachment point."""
    shaft=stem_material()
    broken=Shader('Torn attachment','C9AB66')
    fibres=broken.noise(.4,3,.57)
    broken.set('Base Color',broken.mix('79511A','F0DB90',broken.remap(fibres,.26,.68)))
    broken.bump(fibres,.127,.79)
    fresh=broken.finish()
    profile=[(93.1,2.53),(94.16,2.26),(95.4,1.88),(97.9,1.64),
             (102.6,1.55),(109.2,1.46),(114.7,1.49),(116.5,1.68),
             (117.17,2.025),(118.45,2.32),(119.16,2.24),(119.67,1.98)]
    b=Shell()
    vals=[]
    def contour(t,r,h,i,record=True):
        u=(h-94.)/26.
        curl=.13*sin(u*5.41)*cos(3.*t)
        rib=.47+.244*cos(6*t+.6*u+curl)+.19*cos(9*t+1.6*u)+.124*sin(15*t-.75*u)
        if record: vals.append(rib)
        knot=smooth(114.,118.7,h)
        peg=exp(-2.71*(1.-cos(2.*t-.13))-((h-117.8)/1.63)**2)
        peel=.052*sin(19.*t-h*3.8)+.068*sin(t*7.-h)+.048*cos(2.*h-4*t)
        uneven=knot*(.23*sin(t*3+.3)+.101*cos(4*t-1.2))
        size=smooth(0.,2.17,r)
        radius=r*(1.+.094*(rib-.5)+.031*sin(3.*t+h*.8))
        radius+=size*(peel+uneven+.357*peg)
        # Healed bud scars leave slight ridges on one side, thinning at
        # the crook where the weight of the pear has bent the stalk.
        radius+=size*(.31*exp(-((h-102.45-.28*cos(t))/1.34)**2-3.*(1.+cos(t-.2)))
                    +.25*exp(-((h-113.41-.54*cos(t))/.67)**2-2.1*(1.-cos(t-.6))))
        x=.132*(1.-u)-3.21*sin(pi*u)+.314*sin(2*pi*u)+.219*sin(5*pi*u)*sin(pi*u)
        y=3.1*(1.-u)+1.79*sin(pi*u)+.202*sin(2*pi*u)-.11*sin(6*pi*u)*sin(pi*u)
        # One side broke shorter. Short, lifted shreds of bark round the break.
        split=(.43*sin(t+.37)-.55+.151*sin(8.*t+1.11)+.116*sin(13.*t-.61))
        z=min(h+smooth(116.2,119.25,h)*size*split,119.978)
        z+=.077*(1.-knot)*cos(t*3.-.91+h*.71)
        return x+radius*cos(t),y+radius*sin(t),z
    rings=[(B.at(profile,z)[0],z,0) for z in np.linspace(93.1,119.67,83)]
    rings.extend([(1.76,119.89,0),(1.48,119.93,1),(.94,119.91,1),(.48,119.98,1)])
    b.lathe(rings,STEM_SEGMENTS,contour)
    # The centre of the broken spur is common with TREE up to the twist.
    last=b.f.pop()
    b.mi.pop()
    tip=b.point((0.,0.,(B.PEAR_H+B.STEM_H)*1000))
    vals.append(.5)
    for i,k in enumerate(last):b.face((last[i-1],k,tip),1)
    o=b.mesh('Pedicel',[shaft,fresh],root)
    a=o.data.attributes.new('rib','FLOAT','POINT')
    a.data.foreach_set('value',np.asarray(vals,dtype=np.float32))
    # Narrow, raised remnants of the cork layer, still attached along one
    # edge. Each is sunk back into its own section of the bent pedicel.
    dry=Shader('Flaked stalk','875731',.66)
    grit=dry.noise(.44,2,.53)
    dry.set('Base Color',dry.ramp(grit,[(.28,'392009'),(.47,'865422'),(.69,'DBAF5B')]))
    dry.bump(grit,.075,.86)
    skin=dry.finish()
    flake=Shell()
    rng=random.Random(9081)
    groups=[(95.3,1.7,6),(102.54,2.9,6),(107.8,1.1,3),(113.66,.28,5),
            (117.12,2.5,10),(118.31,1.24,8)]
    for h,a,count in groups:
        for _ in range(count):
            start=h+rng.uniform(-.91,.58)
            length=min(119.46-start,rng.uniform(.51,1.81))
            angle=a+rng.gauss(.0,.618)
            height=rng.uniform(.13,.34)
            width=rng.uniform(.061,.18)
            taper=rng.uniform(-.21,.22)
            for j in range(5):
                fraction=j/4.
                z=start+length*fraction
                r=B.at(profile,z)[0]
                rise=height*(1.-(1.-fraction)**3)-.066
                span=width*(1.-.781*fraction*fraction)
                row=[]
                for f,dr in ((-1,-.06),(-.63,rise*.7),(0.,rise),(.84,rise*.82),(1.,-.054),(0.,-.14)):
                    ang=angle+fraction*taper+f*span
                    xyz=contour(ang,r,z,0,False)
                    row.append(flake.point((xyz[0]+dr*cos(ang),xyz[1]+dr*sin(ang),xyz[2]+f*.048)))
                if j: flake.span(prev,row)
                else: flake.face(row[::-1])
                prev=row
            flake.face(prev)
    flake.mesh('Stalk_scales',skin,root)

def calyx(root):
    """Five folded remnants round a dried eye, tucked into the basal hollow."""
    rng=random.Random(SKIN_SEED-48)
    deep=material('Eye','291709',.72)
    lace=Shader('Sepals','633C1B',.66)
    dust=lace.noise(.43,3,.57)
    lace.set('Base Color',lace.ramp(dust,[(.21,'281409'),(.5,'573114'),(.77,'B68549')]))
    lace.bump(dust,.13,.63)
    dried=lace.finish()
    ellipsoid('Calyx',root,deep,(0,0,3.65),(3.74,3.63,1.63),
              shape=lambda x,y,z:(x+.045*sin(y*9.),y,z+.107*cos(x*11.+y*6.)))
    bracts=Shell()
    for i in range(SEPALS):
        t=tau*i/SEPALS+rng.uniform(-.17,.16)
        length=rng.uniform(3.24,4.53)
        twist=rng.uniform(-.72,.72)
        dip=rng.uniform(.0,.55)
        for j in range(11):
            u=j/10
            a=t+twist*u
            r=3.95-length*u
            w=(1.-u**1.55)*1.053+.044
            h=3.34-2.8*sin(u*pi*.72)+.61*u+dip*sin(u*pi)
            dz=-2.8*pi*.72*cos(u*pi*.72)+.61+dip*pi*cos(u*pi)
            dn=hypot(length,dz)
            ex,ez=.148*dz/dn,.148*length/dn
            v=bracts.ring(((r+ex*cos(b))*cos(a)-w*sin(b)*sin(a),
                           (r+ex*cos(b))*sin(a)+w*sin(b)*cos(a),
                           h+.41*sin(b)**2+ez*cos(b)+.18*sin(a+u*7))
                          for b in (tau*k/10 for k in range(10)))
            if j:bracts.span(last,v)
            else:bracts.face(v[::-1])
            last=v
        bracts.face(last)
    bracts.mesh('Star',dried,root)
    # The small, uneven remaining styles.
    pins=Shell()
    for j in range(STYLES):
        t=rng.random()*tau
        r=rng.uniform(.41,1.96)
        height=rng.uniform(.21,1.34)
        for i in range(5):
            u=i*.25
            x=r*cos(t)+.38*cos(t+u*2.4)
            y=r*sin(t)+.27*sin(t+u*2.4)
            h=height+(2.67-height)*u
            row=pins.ring((x+.09*cos(a),y+.09*sin(a),h) for a in (tau*k/6 for k in range(6)))
            if i:pins.span(prev,row)
            else:pins.face(row[::-1])
            prev=row
        pins.face(prev)
    pins.mesh('Styles',deep,root)

# Measured from the actual clipped mesh. Retain just its silhouette in the roll plane.
ROLL_SUPPORT={}
LOWER_PROFILE={}
CUT_FRAME={1:381, -1:417}
# Lead of heel and delayed weight transfer. Each displacement is in board mm.
# A and C ride together until A slips free. The free wet cheek takes up slightly later.
FOOTFALLS=((456,0,0),(461,-.45,.5),(466,.81,-.92),(470,.21,.37),(476,0,0),
           (481,-.83,.41),(486,.42,-.23),(489,0,0),(494,1.28,.18),(498,.56,-.72),
           (503,-.93,-.84),(506,.42,.41),(510,-.16,-.16),(514,0,0),
           (537,0,0),(541,.96,.71),(545,-.21,-.12),(549,-1.14,.63),(553,.43,.41),
           (556,.18,.03),(561,-.4,.83),(566,.94,-.28),(569,-.32,.34),(574,0,0),
           (579,.67,.27),(582,-.36,-.12),(587,0,0),(594,-.87,1.23),(598,.64,-.23),
           (602,-.13,.26),(607,-.38,.65),(610,.46,-.31),(614,-.27,.04),(617,0,0),
           (622,.66,1.09),(627,-1.,-.26),(631,.39,.18),(635,0,0),(639,.5,.56),
           (644,-.72,-.14),(648,.31,.19),(651,0,0),(656,.74,.52),(661,-.11,-.07),
           (664,0,0),(667,.39,-.3),(669,-.36,.51),(672,.11,-.14),(676,0,0))

def roll_support(o,s):
    """2-D convex hull in millimetres. Only the outer hull can touch the wood."""
    a=np.empty(3*len(o.data.vertices),np.float32)
    o.data.vertices.foreach_get('co',a)
    vv=a.reshape(-1,3)*1000.
    # Only the low lip may still touch both deck and edge in the roll.
    LOWER_PROFILE[s]=vv[vv[:,2]<21.].astype(np.float64)
    xz=sorted((float(x),float(z)) for x,y,z in vv)
    def chain(vertices):
        lo=[]
        for x,z in vertices:
            while len(lo)>=2:
                i,j=lo[-2]
                a,b=lo[-1]
                if (a-i)*(z-b)>(b-j)*(x-a):break
                lo.pop()
            lo.append((x,z))
        return lo
    ROLL_SUPPORT[s]=np.asarray(chain(xz)+chain(reversed(xz))).T

def hanging_piece(s,g):
    """Whole-fruit local space to world. Only the free parts get small settling offsets."""
    if s==0:
        M=B.core(g)
        if g<=456 or g>=676:return M
    else:
        if g<=CUT_FRAME[s]:return B.pear(g)
        M=(B.cheek_a(g) if s>0 else B.cheek_b(g)) @ B.tr((-s*B.CUT_X,0,-.0475))
        if g>=676:return M
    dx,dy=B.at(FOOTFALLS,g-(.49 if s==-1 else .16 if s==0 and g>536 else 0.))
    if s==-1:dx,dy=1.14*dx,.94*dy
    if s==0 and g>536:dx,dy=.71*dx,.87*dy
    dz=0.
    deck=B.board(g)
    if s:
        # Close the quarter-mm gap to the sprung edge on A. Rebound off the
        # turned fillet on impact. The pinching hand uses the exact shared track.
        if s>0: dx-=.244*B.ease(g,392,401)*(1.-B.ease(g,517,520))
        touch=B.ease(g,521,526)*(1.-B.ease(g,526,528))
        travel=touch*(2.258 if s==1 else -.225)
        # B's broader shoulder stays very close to the turned inner fillet.
        # Carry inertia tangentially there and ease off the outward component.
        if s<0 and g>=536:
            toward=-.39*dx-.921*dy
            if toward>0:
                stop=toward-.103*(1.-exp(-toward/.103))
                dx+=.39*stop
                dy+=.921*stop
        dx+=travel*(.496 if s==1 else -.39)
        dy-=travel*(.869 if s==1 else .921)
        if s in ROLL_SUPPORT:
            x,z=ROLL_SUPPORT[s]
            row=(deck.inverted()@M)[2]
            dz=-(row.x*x+row.z*z).min()-row.w*1000
            if 0.<g-CUT_FRAME[s]<3.:
                # At first the blade displaces the very lip of the fruit.
                # Include that compression in the board contact until it lets go.
                p=LOWER_PROFILE[s]
                z0=p[:,0]*row.x+p[:,1]*row.y+p[:,2]*row.z+row.w*1000
                for _ in range(3):
                    m=M.copy()
                    m.translation+=B.axis(deck,mm((0.,0.,dz)))
                    d=slit_mm(p,s,s,g,m)
                    dz=max(dz,-(z0+row.x*d).min())
    # A short free rebound as the foot seats on the door.
    if 667<g<669:
        t=(g-667)/2
        dz+=(.48 if s==0 else .87 if s==1 else .73)*4*t*(1.-t)
    M.translation+=B.axis(deck,mm((dx,dy,dz)))
    return M

def roll_keys(root,s):
    """Four samples per frame through the rolls to keep the skin resting on its changing pivot."""
    ranges=[(519,535)] if not s else [(CUT_FRAME[s],CUT_FRAME[s]+20),(523,532)]
    ranges.append((456,676))
    root.rotation_mode='QUATERNION'
    prev=None
    for f,g in B.frames():
        n=4 if any(a<=g<b for a,b in ranges) else 1
        for i in range(n):
            t=g+i/n
            m=hanging_piece(s,t)
            if i and t>456:
                # Apply the relative motion from base to the deck actually rendered
                # by its linear f-curves, including shutter times in fast turns.
                m=board_at_shutter(t) @ (B.board(t).inverted() @ m)
            q=m.to_quaternion()
            if prev is not None and q.dot(prev)<0: q.negate()
            root.location=m.translation
            root.rotation_quaternion=q
            for k in ('location','rotation_quaternion'):
                root.keyframe_insert(k,frame=f+i/n)
            prev=q
    B.linear(root)

def slit_mm(vertices,side,plane,g,frame):
    """Elastic opening on either side of the steel.

    The centre of the edge follows the shared knife track exactly. Separate only
    the band of cells touching the wedge. Behind the spine leave a small open cut.
    The pressure relaxes as soon as the cheek's roll clears the blade.
    """
    from region_fruit_knife import HARDENED_BAND,spine
    direction=side if side else -plane
    inv=np.asarray(steel_frame(g).inverted() @ frame)
    # Project each vertex *from its cutting plane* to the corresponding station on the blade.
    p=vertices[:,1:] @ inv[:3,1:3].T + (SLICE*plane*inv[:3,0]+1000.*inv[:3,3])
    x,y,z=p.T
    dist=(vertices[:,0]-plane*SLICE)*direction
    w=np.clip(1.-dist/6.55,0.,1.)
    falloff=w*w*(3.-2.*w)
    h=spine(np.clip(y,-75.,75.))
    e=HARDENED_BAND+.264*np.sin(.084*y)+.086*np.cos(.31*y)
    band=.122+np.clip((z-.31)/(e-.31),0.,1.)*.886
    edge=np.clip(.068+z*.21,0.,.122)
    half=np.where(z<.31,edge,band+np.clip((z-e)/(h-e),0.,1.)*.244)
    # Allow for the curvature at the two shoulders of the grind, even on oblique triangles.
    half+=.032*np.clip((z+1.2)/1.8,0.,1.)
    half+=.151*np.exp(-((z-e)/2.89)**2)+.055*np.exp(-((z-.41)/1.32)**2)
    relief=np.clip((z-h-1.61)/12.4,0.,1.)
    # The compressed cells just behind the spine recover part of the
    # width of the kerf. The outside piece starts levering away at its
    # thin end under its own weight, still borne on the steel below.
    half*=1.-(.34 if side else .65)*relief*relief*(3.-2.*relief)
    if side:
        separation=np.clip((z-h-6.4)/44.,0.,1.)
        half+=1.15*separation*separation*(3.-2.*separation)
    amount=np.maximum(0.,half-x*direction)
    amount*=np.clip((z+1.36)*1.17,0.,1.)*np.clip((75.-np.abs(y))/3.,0.,1.)
    amount*=falloff*direction/max(.1,inv[0,0])
    return amount

def steel_frame(g):
    """The blade is keyed at integer times. Match Blender interpolation between frames."""
    a=int(g)
    if g==a:return B.knife(a)
    mat=B.knife(a)
    other=B.knife(a+1)
    mat.translation=mat.translation.lerp(other.translation,g-a)
    return mat   # orientation held during both cuts

def open_cut(o,side,pip=False):
    """Local compression near the blade only. Never separate the three solids early.
    Absolute shape keys live on S6. The basis and last key reproduce the adjacent shots.
    """
    if B.SID!='S6': return
    coords=np.empty(len(o.data.vertices)*3,dtype=np.float32)
    o.data.vertices.foreach_get('co',coords)
    coords=coords.reshape(-1,3)*1000.
    first_key=o.shape_key_add(name='Intact',from_mix=False)
    first_key.interpolation='KEY_LINEAR'
    keys=o.data.shape_keys
    keys.name=o.name+'_Cut'
    keys.use_relative=False
    passes=[side] if side else ([-1] if pip else [1,-1])
    first=365 if 1 in passes else 401
    keys.eval_time=0.
    keys.keyframe_insert('eval_time',frame=B.lf(first-1))
    for plane in passes:
        touch=365 if plane==1 else 401
        end=touch+(19 if side else 26)
        # Outside the thin zone by the active plane the remainder is rigid.
        active=np.abs(coords[:,0]-SLICE*plane)<6.56
        band=coords[active]
        # Sample twice during the draw, and more densely as the blade comes free.
        # The shoulder at the grind and the radius at the spine must clear
        # the flesh even halfway between two samples.
        for t in range(touch-1,end+1):
            if t==first-1:continue
            n=1
            if touch<=t<end:
                n=2
                if t>=touch+16 and side: n=4
                if t>=touch+18 and not side:
                    dz=abs(B.knife(t+1).translation.z-B.knife(t).translation.z)
                    n=max(n,int(dz/.00345)+1)
            for i in range(n):
                g=t+i/n
                k=o.shape_key_add(name='Blade_%07.3f'%g,from_mix=False)
                k.interpolation='KEY_LINEAR'
                new=coords.copy()
                if touch<=g<end:
                    new[active,0]+=slit_mm(band,side,plane,g,hanging_piece(side,g))
                k.data.foreach_set('co',(new*.001).ravel())
                keys.eval_time=k.frame
                keys.keyframe_insert('eval_time',frame=B.lf(g))
    B.linear(keys)

def incision(x,y):
    """Oblique bite through B's thin end. Two shallow rounded impressions and torn tissue."""
    u=x+14.8+.403*y
    v=y-.403*(x+14.8)
    plane=69.24+.233*(u-.45)**2-.156*v
    slope=76.29-.23*v
    tip=(slope+plane-sqrt((slope-plane)**2+.84))*.5
    # Two incisors enter at slightly different heights. The enamel edge scores the flesh.
    tooth=.61*cos(.95*u+.52)+.27*cos(.92*v+.61*u)
    fracture=.214*sin(v*1.3+u*.54)+.11*sin(2.9*x-1.4*y)+.083*sin(4.39*y)
    return 66.07+.5*((tip-67.4)+sqrt((tip-67.4)**2+1.4))+tooth+fracture

def bite(o):
    if B.END<700: return
    # The upper peel folds inward along the original contours onto a fresh bite face.
    # Use the original vertex indices all the way through the change of silhouette.
    o.shape_key_add(name='Whole')
    o.data.shape_keys.name='FRUIT_At_the_lips'
    key=o.shape_key_add(name='Bite')
    a=o.data.attributes.new('tooth','FLOAT','POINT')
    amount=[]
    for p in key.data:
        x,y,z=p.co*1000
        d=max(0.,z-incision(x,y)) if z>65 else 0.
        amount.append(smooth(.04,.76,d))
        p.co.z-=d*.000885
    a.data.foreach_set('value',np.asarray(amount,dtype=np.float32))
    for g,v in [(700,0.),(700.56,.51),(701,.93),(702,1.)]:
        key.value=v
        key.keyframe_insert('value',frame=B.lf(g))
    B.linear(o.data.shape_keys)
# Short-lived surface tension. Very low, irregular domes of juice on ruptured cells.
def wet_film():
    """Only the specular interface is separate from the flesh at this scale."""
    m=material('Exuded juice','FFFEF7',.181)
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    p.inputs['Metallic'].default_value=1.
    mix=t.nodes.new('ShaderNodeMixShader'); mix.location=(400,200)
    tr=t.nodes.new('ShaderNodeBsdfTransparent'); tr.location=(0,500)
    f=t.nodes.new('ShaderNodeFresnel'); f.location=(-330,420)
    f.inputs['IOR'].default_value=1.38
    t.links.new(f.outputs[0],mix.inputs[0])
    t.links.new(tr.outputs[0],mix.inputs[1])
    t.links.new(p.outputs[0],mix.inputs[2])
    out=t.nodes.get('Material Output')
    out.location=(650,200)
    t.links.new(mix.outputs[0],out.inputs[0])
    return m

def glisten(o,side,m):
    """Restrict the film to the interiors of the three upward-facing cuts."""
    rng=random.Random(SKIN_SEED+side)
    plane=side or -1
    sign=-side if side else -1
    cut_time=381 if plane>0 else 417
    # Sample from YZ at a safe distance from the peel. Suppress juice in the bite zone.
    centres=[]
    for j in range(CELL_COUNTS[side]):
        y=rng.uniform(-25.,25.)
        z=rng.uniform(8,73 if side>=0 else 70)
        if j and centres and rng.random()<.46:
            yy,zz=centres[rng.randrange(len(centres))]
            y,z=yy+rng.gauss(.0,1.37),zz+rng.gauss(0,1.44)
        if not 7<z<(77 if side>=0 else 65): continue
        if not side and pit(y,z)>.004: continue
        if side==-1 and z>incision(-11.,y)-2.:continue
        radius=B.at(B.PEAR_PROFILE,z/1000.)[0]*1000.
        offset=3.1*smooth(51,87,z)
        if (abs(y-offset)+2.64)**2+(SLICE+2.9)**2>(radius-1.3)**2: continue
        centres.append((y,z))
    # Finer pinpricks of juice near the peel. These come from a second
    # population of very small cells ruptured during the same stroke.
    # Keep them inside the fruit until the surfaces part.
    ordinary=len(centres)
    micro=random.Random(SKIN_SEED+41+side)
    want={1:484,0:167,-1:332}[side]
    for j in range(want*5):
        if len(centres)>=ordinary+want: break
        z=micro.uniform(6.,65 if side<0 else 75)
        radius=B.at(B.PEAR_PROFILE,z/1000.)[0]*1000.
        extent=sqrt(max(0.,(radius-2.3)**2-(SLICE+2.87)**2))-1.61
        if extent<1.:continue
        offset=3.1*smooth(51,87,z)
        y=offset+micro.choice((-1.,1.))*extent*(1.-micro.random()**1.81)
        if not side and pit(y,z)>.004: continue
        if side<0 and z>incision(-11.,y)-2.:continue
        centres.append((y,z))
    b=Shell()
    for j,(y,z) in enumerate(centres):
        r=(.226+.744*rng.random()**1.46 if j<ordinary else .135+.343*micro.random()**.83)
        d=r*rng.uniform(.76,1.48)
        a=rng.random()*tau
        k=rng.uniform(.572,1.116)*r
        n=BEAD_SIDES
        for i,(h,size) in enumerate(BEAD_PROFILE):
            row=[]
            for j in range(n):
                t=tau*j/n
                dy=r*size*cos(t)
                dz=d*size*sin(t)*sign
                row.append(b.point((sign*k*h,y+dy*cos(a)-dz*sin(a),z+dy*sin(a)+dz*cos(a))))
            if i: b.span(prev,row)
            prev=row
        b.face(row)
    cell=b.mesh('Moisture_'+NAMES[side],m,o.parent)
    # The film bows more near cell walls than over a cell. Mix each facet
    # normal with its neighbours to keep a broken, softly rounded reflection.
    film=cell.data
    def read(seq,key,size,dtype):
        a=np.empty(len(seq)*size,dtype)
        seq.foreach_get(key,a)
        return a
    faces=read(film.polygons,'normal',3,np.float32).reshape(-1,3)
    lengths=read(film.polygons,'loop_total',1,np.int32)
    vertices=read(film.vertices,'normal',3,np.float32).reshape(-1,3)
    vid=read(film.loops,'vertex_index',1,np.int32)
    # One curvature per bead. A few broad patches of juice, mostly small lenses.
    rng=np.random.default_rng(SKIN_SEED+side)
    curvature=rng.uniform(.11,.45,len(centres)).astype(np.float32)
    # Preserve a few shallow shelves that catch the low sun on the last pass.
    curvature[::2]*=.066
    blend=curvature[vid//(BEAD_SIDES*len(BEAD_PROFILE)),None]
    soft=np.repeat(faces,lengths,axis=0)*(1.-blend)+vertices[vid]*blend
    soft/=np.linalg.norm(soft,axis=1)[:,None]
    film.normals_split_custom_set(soft.tolist())
    cell.location.x=plane*B.CUT_X
    cell.visible_shadow=False
    cell.visible_diffuse=False
    cell.visible_transmission=False
    # Recession inside own piece until the blade leaves, then grow above the surface.
    for g,h,scale in [(cut_time,-1.76,.04),(cut_time+1,-.86,.15),
                      (cut_time+3,-.115,.67),(cut_time+6,-.012,1.)]:
        cell.scale.x=scale
        cell.keyframe_insert('scale',index=0,frame=B.lf(g))
        cell.location.x=(plane*SLICE+sign*h)*.001
        cell.keyframe_insert('location',index=0,frame=B.lf(g))
    B.linear(cell)

def pear():
    skin=skin_material()
    peel=material('Peel edge','A29141',.34)
    flesh=flesh_material(False)
    core=flesh_material(True)
    wet=wet_film()
    whole=orchard()
    pieces={}
    for side in (1,0,-1):
        root=link('Motion_'+NAMES[side])
        pieces[side]=o=slice_fruit(side,whole,[skin,peel,core if side==0 else flesh],root)
        if side:roll_support(o,side)
        roll_keys(root,side)
        if side==0:
            pedicel(root)
            calyx(root)
            pips(root)
        open_cut(o,side)
        glisten(o,side,wet)
        if side==-1: bite(o)
    return pieces
