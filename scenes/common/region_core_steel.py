"""Pressed door blanks and turned fixings for RED. Units are mm.

The outer sheets have a broad turned-over edge, with a harder line where
the two lips meet. Interior vertices follow the draw of the original press
and the deformation around subsequent strikes. The bolt pockets, rear,
runner seats and relief cut keep their machined planes.
"""
import random
from math import sin, cos, sqrt, tau, pi, exp, ceil
from mathutils import Vector as V, geometry
from region_core_parts import X,Y,Z, PAINT, _area, _inset, round2, ring2
from region_core_service import torque, chip


def smooth(z):
    a=min(1.,max(0.,z))
    return a*a*(3-2*a)


def deform(x,y,sg,main,bolts):
    # Leave the machined bolt seats and latch flange flat.
    if not main:
        return (.61+.19*sin(.064*x))*smooth((y-127)/20)*smooth((183-y)/15)*smooth((x-36)/32)*smooth((171-x)/30)
    die=smooth((x-8)/27)*smooth((201-x)/34)*smooth((114-y)/38)*smooth((y+179)/34)
    if die==0:return 0
    bore=min((x-u)**2+(y-v)**2 for u,v in bolts)
    lip=smooth((sqrt(bore)-17)/16)
    # Inner recess has been driven in by the same strike as the exposed steel.
    if sg>0:
        d2=(max(0,abs(x-81)-47.5))**2+(y+.143*(x-81)-29)**2
        lip*=smooth((sqrt(d2)-17.3)/22)
        r=y+.917*x-45
        impact=2.49*exp(-((x-102)/59)**2-(r/22)**2)
        impact+=.66*exp(-((x-97)/35)**2-((r+38)/8.1)**2)
    else:
        impact=1.86*exp(-((x-98)/46)**2-((y+1.11*x-26)/17)**2)
        impact+=.57*exp(-((x-53)/26)**2-((y-91)/11)**2)
    return die*lip*(1.33+.26*cos(y*.046+x*.013)+.16*sin(.046*x-.031*y)-impact)


def face_sheet(p,loops,bound,front,sg,main,bolts):
    # Constrained triangulation. The lip is shared with the rolled bevel.
    points=[]; rims=[]
    for a in loops:
        ids=list(range(len(points),len(points)+len(a)))
        rims.append(ids if _area(a)>0 else ids[::-1])
        points.extend(a)
    n=len(points)
    rng=random.Random(4281+sg+2*int(main))
    for z in range(-182 if main else 113,130 if main else 185,5):
        for y in range(7,246 if main else 218,5):
            points.append(V((sg*(y+rng.uniform(-1.77,1.77)),z+rng.uniform(-1.85,1.85))))
    verts,_,faces,orig,_,sf=geometry.delaunay_2d_cdt(points,[],rims,1,.0001)
    lookup={}
    for i,fac in enumerate(faces):
        if sf[i]!=[0]:continue
        fi=[]
        for j in fac:
            if j not in lookup:
                if orig[j] and orig[j][0]<n:
                    lookup[j]=bound[orig[j][0]]
                else:
                    u,v=verts[j]
                    f=deform(abs(u),v,sg,main,bolts)
                    lookup[j]=p.verts([(front+f,u,v)])[0]
            fi.append(lookup[j])
        p.face(fi,'skin',True)


def rolled_blank(p,shape,cutouts,front,thickness,sg,main,relief,bolts):
    def handed(loop,positive):
        a=[V(pt) for pt in loop]
        if (_area(a)>0)!=positive:a.reverse()
        return a
    raw=handed(shape,True)
    # Sample the straight runs as well as the corners to keep the sheet
    # normal continuous across the boundary of the stamping.
    def outside(d,z):
        corner=round2(_inset(raw,d),max(2.15,10.3-.77*d),5)
        pts=[]
        for i,a in enumerate(corner):
            b=corner[(i+1)%len(corner)]
            steps=max(1,ceil((raw[(i//6+1)%len(raw)]-raw[i//6]).length/6)) if i%6==5 else 1
            for j in range(steps):
                v=a+(b-a)*(j/steps)
                if main and sg<0:v=V(relief(*v,z+thickness/2))
                pts.append(v)
        return pts
    front_ids=[];rear_ids=[];front_path=[];rear_path=[]
    paths=[raw]+[handed(h,False) for h in cutouts]
    for k,path in enumerate(paths):
        # Rear face and side wall. Cross sections are (axial offset, setback).
        w=5.4 if k==0 else 3.77
        back=3.06
        if k and len(path)>48:
            w=1.13;back=1.01
        band=[(-thickness,back),(-thickness+.3*back,.32*back),
              (-thickness+back,0),(-thickness+back+2.,0),
              (-13.5,0),(-w,0),(-.78*w,.042*w),(-.44*w,.194*w),
              (-.174*w,.411*w),(-.041*w,.74*w),(0,w)]
        prev=None
        for j,(z,cut) in enumerate(band):
            if not k:ls=outside(cut,z)
            elif len(path)>48:
                # Keep the opening cut at a constant radial trim even on the
                # folded metal along its ragged lower edge.
                ls=[]
                for u,v in path:
                    direc=V((u-max(33.5,min(u,128.5)),v-29+.143*(u-81))).normalized()
                    ls.append(V((u,v))+direc*cut)
            else:ls=_inset(path,cut)
            if not k and main and j>=4:
                # A wider return along the hot edge of each leaf. Its centre
                # is turned inward and bright from repeated contact with the
                # brass wiper. Soften the ends into the standard radius.
                verts=[]
                for idx,(u,v) in enumerate(ls):
                    df=smooth((v+144)/16)*smooth((95-v)/17)
                    df*=smooth((8-abs(u)+cut)/6.4)
                    # Dress the long inside arris to a shallow chamfer.
                    # Over its polished middle the return faces the other
                    # half of the hot annulus, across the centre bearing.
                    run=(0,0,0,0,0,0,.59,3.52,6.02,8.22,10.14)[j]
                    height=(0,0,0,0,-20,-17.5,-15,-8.7,-3.9,-.86,0)[j]
                    u+=sg*df*(run-cut)
                    ls[idx]=V((u,v))
                    verts.append((front+z+df*(height-z),u,v))
                ids=p.verts(verts,.77 if j in (5,6) else .12)
            else:
                ids=p.verts(((front+z,u,v) for u,v in ls),.84 if j in (2,5,6) else .12)
            if not prev:
                rear_ids.extend(ids);rear_path.append(ls)
            else:
                for i in range(len(ids)):
                    mat='ruby' if j<=5 else 'skin'
                    if len(path)>48 and k:mat='gash' if j>5 else 'ox'
                    elif k and j in (5,6):mat='oil'
                    elif not k and main and abs(ls[i][0])<10 and -145<ls[i][1]<94:
                        # The wiping faces are bright metal. The 60 degree
                        # facet faces the amber source when the leaves open.
                        if j in (6,7,8):mat='rubbed'
                        elif j==5:mat='drawn'
                    p.face((prev[i-1],prev[i],ids[i],ids[i-1]),mat,j!=4)
            prev=ids
        front_path.append(ls)
        front_ids.extend(ids)
    face_sheet(p,front_path,front_ids,front,sg,main,bolts)
    coords=[v for ls in rear_path for v in ls]
    for a,b,c in geometry.tessellate_polygon(rear_path):
        if (coords[b]-coords[a]).cross(coords[c]-coords[a])<0:b,c=c,b
        p.face((rear_ids[c],rear_ids[b],rear_ids[a]),'ruby')


def screw_stock():
    from region_core_finish import finish
    # Different ages of the same plated steel. Fresh zinc under a spanner
    # nick has a much lower roughness than the oxidised radial forging.
    for key,col,rough,m in (
        ('park','48423B',.34,.86),('plate','776F63',.393,.82),
        ('oxidised','695245',.499,.6),('passivated','907F66',.36,.76),
        ('tin','9E9486',.274,.92),('rubbed','BCB1A6',.184,.966)):
        PAINT[key]=finish(key,col,rough,m)


def hexseat(p,o,turn,finish,rng,s,j):
    # Cold-headed six-flat fixing. Run the conical chamfer into the flats
    # and turn the face down inside a burnished circular rim.
    wedge=tau/6
    arc=[.031,.152,.355,.5,.645,.848,.969]
    rays=[];local=[]
    for k in range(6):
        for fraction in arc:
            a=(fraction+k)*wedge+turn
            rays.append(Y*cos(a)+Z*sin(a))
            local.append(cos(.5*wedge)/cos((fraction-.5)*wedge))
    zone=[(-2.73,7.68,0,'park'),(-1.67,9.28,1,'park'),
          (.18,9.28,1,'plate'),(.77,9.09,1,finish),
          (1.48,7.44,0,'drawn'),(1.64,6.95,0,'plate'),
          (1.64,6.72,0,finish),(1.45,6.32,0,finish),
          (1.41,5.92,0,finish)]
    last=None
    chipped=rng.choice(range(6))
    for level,(z,r,hexagonal,mat) in enumerate(zone):
        contour=[o+z*X+d*r*(w if hexagonal else 1.) for d,w in zip(rays,local)]
        ids=p.verts(contour)
        if last:
            for i in range(len(ids)):
                k=(i//len(arc))
                metal=previous
                if level==4:
                    if k==chipped:metal='rubbed'
                    elif (s+j+k)%5==0:metal='oxidised'
                    elif k%3==0:metal='plate'
                    elif k%3==2:metal='tin'
                if level==5:metal='park' if k==chipped else 'tin'
                if level==6:metal='park'
                p.face((last[i-1],last[i],ids[i],ids[i-1]),metal,level in (5,7,8))
        else:p.face(ids[::-1],'park')
        previous=mat;last=ids
    p.face(last,finish)
    # Grade stamp. Rolled short and long ribs surround the press dimple.
    if (s,j) in ((-1,1),(1,2),(1,4)):
        p.lathe(o,X,[(1.395,2.37,'park'),(1.69,2.23,'plate'),(1.69,1.95,'iron'),
                  (1.39,1.64)],'iron',18)
        p.cyl(o+X*1.46,X,1.01,.145,'park',.09,14)
    else:p.cyl(o+X*1.457,X,1.13,.148,'park' if j==0 else finish,.08,12)
    for n in range(3 if j%2 else 6):
        a=turn+.53+tau*n/(3 if j%2 else 6)
        vec=Y*cos(a)+Z*sin(a)
        r1=2.98+rng.uniform(0.,.88)
        start=o+X*1.395+vec*r1
        p.rod(start,o+X*1.4+vec*5.63,.366,'park',.14,7)
        p.rod(start+X*.155,o+X*1.56+vec*5.42,.226,'plate',.08,6)
    if j in (1,2,4,5):
        a=chipped*wedge+.18+turn
        vec=Y*cos(a)+Z*sin(a)
        chip(p,o+X*1.399+vec*4.3,X,4.34,.79,a+.534,rng.randint(2,799),'park','tin',3)
    # Cracked ochre locking paint across a pair of heads.
    if (s,j) in ((-1,1),(1,4)):
        a=3.08 if s<0 else .978
        vec=Y*cos(a)+Z*sin(a)
        t=X.cross(vec)
        p.tube([o+X*z+vec*r+t*d for z,r,d in (
            (1.57,2.9,.14),(1.63,4.7,.35),(1.89,6.45,.16),(1.59,7.38,0),
            (.39,8.25,-.16),(-1,8.71,-.38),(-1.83,9.26,-.46))],
            .69,'dye' if s<0 else 'ruby',8,2)
        p.tube([o-X*1.87+vec*9.95,o-X*1.66+vec*12,o+X*.02+vec*15.47,
                o+vec*18.1+t*.46],.71,'dye' if s<0 else 'ruby',7,2)


def fixing(p,front,u,v,s,j):
    o=V((front,s*u,v));rng=random.Random(1916+32*j+s)
    turn=rng.uniform(-pi,pi)
    rep=s<0 and j==5
    if s<0 and j==3:
        # Hidden under the service escutcheon. Flush plug in the relieved wing.
        p.cyl(o-X*4,X,7.22,6.1,'oil',.47,24)
        p.screw(o-X*1.71,X,3.66,'iron')
        return
    p.lathe(o,X,[(-27,11.95),(-4,11.95,'seal'),(-3,11.8,'oil'),(-3,5,'oil'),(-22,5)],'dark',32,closed=True)
    p.cyl(o-X*2.8,X,10.97,1.72,'drawn' if rep else 'park',.41,36,5)
    p.bead(o-X*1.98,X,10.1,.51,'cu' if j==2 else 'grease',36)
    if rep:
        prof=[(-2.36,8.61,'iron'),(1.2,8.61,'drawn'),(2.11,8.16,'tin'),
              (2.29,7.47,'drawn'),(2.29,6.52,'nickel'),(2.36,6.18,'nickel'),
              (2.39,5.17,'tin'),(2.18,4.78,'iron'),(-1.71,4.78)]
        p.lathe(o,X,prof,'iron',36,start=turn)
        p.lathe(o,X,[(-1.7,5.6),(2.1,5.6,'plate'),(2.1,4.91,'drawn'),(1.79,4.28,'oil'),
                     (-1.5,4.28)],'park',6,start=turn,smooth=False)
        p.cyl(o-X*1.35,X,4.24,.38,'grease',.15,6,start=turn)
        chip(p,o+V((2.31,-2.93,5.44)),X,3.65,1.24,.46,2711,'iron','rubbed',3)
    else:
        finish=(('plate','passivated','oxidised','park','drawn','tin') if s<0
                else ('plate','oxidised','plate','park','park','passivated'))[j]
        hexseat(p,o,turn,finish,rng,s,j)


def return_spring(s,track,z):
    # Two open-biased die springs bear on the inboard carriage. The
    # transverse contraction is solved from the fixed wire length. Store
    # extension and radius separately to avoid stretching the wire.
    from region_core_parts import Part
    import base as B
    axis=V((track,s*29.505,z))
    w=.969
    n=144;turns=6.
    angle0=1.45*s+1.25
    rest=14.44
    r0=7.99
    length=64.
    def helical(extension,radius,kick=0.):
        p=Part('Chest_Spring_'+('L' if s>0 else 'R'),'CHEST',axis)
        prev=None
        for j in range(n+1):
            u=j/n
            # Seat the squared end turns on the thrust washers.
            q=sin(pi*u)
            t=angle0+turns*tau*u
            rise=extension*(u-sin(tau*u)/tau*.78)+q*kick
            normal=X*cos(t)+Z*sin(t)
            # Grind the ends flat against the thrust faces, retaining a common
            # radial section between all shape keys. Tangent is the only axis
            # that changes appreciably on extension.
            gap=u*(rest-2*(w-.21))+w-.21
            ring=[normal*(radius+sx*w)+s*Y*(rise+min(rest,max(0.,gap+s*sy*w)))
                    for sx,sy in ring2(1.,10)]
            ids=p.verts(ring)
            if prev:p.bridge(prev,ids,'drawn' if s>0 else 'plate',True)
            else:p.face(ids[::-1],'plate')
            prev=ids
        p.face(ids,'plate')
        return p
    base=helical(0.,r0)
    o=base.finish()
    o.shape_key_add(name='Nested')
    o.data.shape_keys.name=o.name+'_Bends'
    keys=[]
    for name,target in (('Lift',helical(length,r0)),('Contraction',helical(0,r0-1.)),
                        ('Compression wave',helical(0.,r0,1.))):
        key=o.shape_key_add(name=name)
        for pt,v in zip(key.data,target.v):pt.co=V(v)*.001
        key.slider_min=-2.;key.slider_max=2.;keys.append(key)
    for j in range(4*(B.N+1)+1):
        f=j/4
        t=B.now(f)
        x=B.door(t)*1000.
        # Hold the line length at the neutral value. Integrate arc length
        # at 16 points and take two radial corrections per distinct stroke.
        spoke=2*n*sin(pi*turns/n)
        pitch=rest-2*(w-.21)
        neutral=sqrt((spoke*r0)**2+pitch*pitch)
        r=r0
        recoil=B.curve(t,(283,0.),(285,-1.28),(286.7,.69),(288.1,-.38),(290,.19),(292,0.))
        if x>0:
            for it in range(3):
                total=0.
                for m in range(16):
                    u=(m+.5)/16
                    d=pitch+x*(1.-.78*cos(tau*u))+pi*recoil*cos(pi*u)
                    total+=sqrt((spoke*r)**2+d*d)
                r+=(neutral-total/16.)/spoke
        for key,v in zip(keys,(x/length,r0-r,recoil)):
            key.value=v;key.keyframe_insert('value',frame=f)
    B.linear(o.data.shape_keys)
    o.data.shape_keys.animation_data.action.name=o.name+'_Stroke'


def slide_seat(p,sg,x,z,moving):
    # Only the upper guide uses springs. Greased lower guides double as
    # wiper lands. All parts are carried in one of the two mount frames.
    a=Y*sg
    section=V((x,0,z))
    if z>0:
        seat=section+a*(44.92 if moving else 28.53)
        p.cyl(seat,a,9.49,1.95,'iron',.35,28,5.34)
        p.bead(seat,a,9.31,.47,'passivated',24,5)
        p.cyl(seat+a*(1. if moving else -1.),a,8.57,1.5,'park',.25,24,5.36)
    elif not moving:
        # A grease ring, a retaining nut, then the untouched rail.
        p.cyl(section+a*28.1,a,7.26,3.33,'plate',.41,12,5.36)
        p.bead(section+a*29.91,a,6.27,.77,'oil',28)
        p.bead(section+a*31.25,a,5.73,.53,'grease',28)
        p.cyl(section+a*34.13,a,5.32,2.55,'drawn',.24,24,5.2)
        p.cyl(section+a*38.76,a,5.28,.85,'old_nut',.11,24)


def keybarrel(p,s):
    # True screwdriver slot in the quarter-turn lock behind the sliding
    # escutcheon. Steel dies back where a key has scraped off the paint.
    center=V((183.2,227*s,38))
    angle=.67 if s>0 else .276
    p.lathe(center,X,[(-.84,6.52,'gunblue'),(.33,6.52,'drawn'),(1.31,6.18,'tin'),
        (1.31,5.41,'park'),(.57,5.14,'oil'),(.53,4.84,'oil'),
        (-.41,4.84)],'oil',32,closed=True)
    p.cyl(center+.12*X,X,4.85,1.16,'gunblue',.21,24)
    for k in (-1,1):
        shape=[]
        for t in range(13):
            phase=.19+(pi-.38)*t/12+angle
            shape.append((k*4.67*cos(phase),k*4.67*sin(phase)))
        p.plate(center+.91*X,X,shape,1.21,'plate' if s<0 else 'drawn',.26,.3,
                side='tin')
    if s<0:
        chip(p,(184.864,s*234.63,26.54),X,5.42,2.62,.76,776,'grit','plate',4)
        chip(p,(184.864,s*221.36,55.26),X,7.26,1.44,-.26,78,'park','tin',4)
    else:
        chip(p,(184.864,s*227.52,53.74),X,9.6,2.64,.39,257,'ox','tin',6)
        chip(p,(184.864,s*234.62,17.58),X,6.38,1.61,-.85,258,'ox','plate',3)
    # A flattened skid where the key handle rubbed the outer fixing.
    p.tube([center+V((.65,s*13.56,12)),center+V((.72,s*14.36,11.7)),
            center+V((.79,s*17.31,11.14)),center+V((.53,s*20.2,9.84))],
            .37,'nickel',6,2)
    for z in (-11,73):
        p.bead((183.99,s*227,z),X,8.74,.47,'grease',24,6)
        if z<0 and s==1: torque(p,(184.6,227,z),X,5.43,-1.17,'ox')
