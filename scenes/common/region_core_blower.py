"""Intake bearing, guard and radiator of RED's 240 mm air mover.
All dimensions in millimetres, measured from the blower axis in Chest.
Only the spinner and blade hardware rotate. A three-point pressed steel
spider supports the front bearing, with clearance below the door saddle.
"""
from math import sin, cos, pi, tau
import random
from mathutils import Vector as V
from region_core_parts import X,Y,Z, PAINT
from region_core_finish import finish, Shader, srgb
from region_core_service import torque, chip


def radial(a):
    return Y*cos(a)+Z*sin(a)


def finishes():
    # Heat from the root of the blades has drawn the temper locally. Retain a
    # narrow, polished leading edge. The tip has less oxide from dust erosion.
    sh=Shader('Burnished turbine')
    coords=sh.node('TexCoord',-1260,600).outputs['Object']
    yz=sh.node('VectorMath',-1010,600)
    yz.operation='MULTIPLY'
    sh.link(coords,yz.inputs[0]);sh.link((0,1,1),yz.inputs[1])
    mag=sh.node('VectorMath',-760,600);mag.operation='LENGTH'
    sh.link(yz.outputs[0],mag.inputs[0])
    r=mag.outputs['Value']
    salt=sh.node('NewGeometry',-1000,-190).outputs['Random Per Island']
    cloud=sh.noise(coords,94.,4,-760,310)
    fine=sh.noise(coords,862.,2,-760,-30)
    patch=sh.mul(cloud,.48,-390,490,add=sh.mul(salt,.12,-752,-368))
    amount=sh.mul(r,8.1,-229,720,True,add=sh.mul(patch,1.,-290,490,add=-.475))
    cu=sh.mix(sh.mul(amount,3.1,20,680,True,add=-.1),srgb('55332A'),srgb('373135'),229,655)
    base=sh.mix(sh.mul(amount,1.9,211,366,True,add=-.89),cu,srgb('7F8181'),470,694)
    grit=sh.mul(cloud,-.24,-231,-15,add=sh.mul(fine,.35,-475,80,add=.245))
    sh.color(base)
    sh.link(grit,sh.bs.inputs['Roughness'])
    sh.link(.79,sh.bs.inputs['Metallic'])
    sh.bump(fine,.000095,.43)
    PAINT['temper']=sh.mat
    for key,col,rough,m in (
            ('gunblue','35383E',.34,.81), ('drawn','7C746B',.288,.84),
            ('hotbrass','AA6339',.295,.77),('nickel','AEB2B8',.255,.85),
            ('soot','1D1918',.585,.26)):
        PAINT[key]=finish(key,col,rough,m)


def radiator(p):
    # Backlit corrugated copper webs behind the ceramic loops. A few bent
    # sections break up radial regularity. Each web stops at the lower
    # side of the feed tube. Width and pitch vary with the radius.
    rng=random.Random(12158)
    for i in range(108):
        a=tau*i/108+.02
        b=a+rng.uniform(-.005,.005)
        if i in (18,21,23,74): b+=.012
        off=rng.uniform(-.12,.12)
        w=rng.uniform(.22,.41)
        u=X.cross(radial(a))
        # A shallow V folded in each rib catches the filament under one lip.
        for start,end in ((38.2,42.6),(47.4,57.8),(69.1,79.5),(91.1,101.45),(113.,119.5)):
            front=rng.uniform(91.67,92.04)+off
            def section(r):
                j=radial(a+(b-a)*(r-40)/79.+.09*sin(.015*r-.7))*r
                return p.verts(j+X*x+u*y for x,y in ((90.7,-w),(front,-.7*w),
                    (front+.28,.55*w),(front+.15,1.1*w),(90.7,.87*w)))
            inner=section(start);outer=section(end)
            p.bridge(inner,outer,'hotbrass' if i%5 else 'cu')
            p.face(inner[::-1],'soot');p.face(outer,'cu')
    # Short metal saddles hold the four hot tubes down on the ceramic.
    for order in range(4):
        radius=45+order*21.85
        for k in range(6):
            a=tau*(k+.21+.061*order)/6
            n=radial(a)
            mid=n*radius
            loop=[(91.5,-4.51),(92,-3.27),(94.53,-2.52),(95.12,-1.2),
                (95.09,1.53),(94.27,2.49),(92,3.31),(91.3,4.18)]
            p.tube([mid+X*x+n*z for x,z in loop],.9,'hotbrass',7,2)
            for sign in (-1,1):
                p.cyl(mid+X*91.6+n*(sign*4.51),X,1.59,1.46,'gunblue',.3,10)


def guard(p):
    # No overlap with the high-speed rotor. Blade face ends before X=120.
    # Case ID 51.6, 1.8 mm radial clearance over the 48 mm spinner.
    # Max X=135.0, closed door saddle begins at X=138.
    p.lathe((0,0,0),X,[(124.8,33.9),(125.6,35.4,'dark'),(128.65,35.4,'drawn'),
         (129.65,34.6,'gunblue'),(130.3,33.3,'gunblue'),(130.3,30.8,'iron'),
         (130.12,30.4,'dark'),(130.12,28.5,'nickel'),(131.1,27.95,'drawn'),
         (131.1,26.3,'grease'),(130.28,25.8,'oil'),(125.55,25.8,'oil'),
         (124.8,26.6)],'iron',72,closed=True)
    p.bead((130.59,0,0),X,34.45,.53,'gunblue',72)
    p.bead((130.23,0,0),X,29.32,.44,'oil',64)
    # Three pressed mounts, two pairs in the vertical opening at full
    # extension and a stay running behind the striped leaf. Stagger screws
    # so the stop faces can be taken off with a hex key.
    for k in range(3):
        ang=.04+k*tau/3
        n=radial(ang);v=X.cross(n)
        c=X*130+n*31.6
        p.cyl(c,X,3.74,1.5,'dark',.46,20)
        p.screw(c+X*.8,X,2.55,'zn' if k==2 else 'drawn')
        if k==1: torque(p,c+.84*X,X,2.63,-.76,'dye')
        for s in [-1,1]:
            foot=radial(ang+.178*s)
            mid=radial(ang+.132*s)
            # Hairpin guard and the stamped wrap at its foot.
            p.tube([n*33.61+v*s*5+X*128,n*37+v*s*5.27+X*128.5,
                mid*46+X*129.45,foot*111+X*128.75,
                foot*116.3+X*129.5,foot*120.7+X*130],1.21,'drawn',9,2)
            p.cyl(n*37+v*s*5.27+X*128.5,mid,1.83,5.,'iron',.39,12)
            p.cyl(n*39.4+v*s*5.6+X*128.9,mid,1.98,1.25,'nickel',.21,12)
            p.cyl(foot*123.7+X*128.3,X,4.52,2.83,'iron',.6,16)
            p.cyl(foot*123.7+X*129.81,X,3.48,.91,'oil',.21,16)
            p.screw(foot*123.7+X*130.1,X,2.6,'drawn' if s<0 else 'zinc')
            # Weld nugget on the draw wire.
            p.cyl(foot*120.4+X*129.7,foot,1.75,3.44,'gunblue',.44,10)
        # A keeper clipped over the split retaining ring
        for m in (1,2):
            g=radial(ang+m*tau/9)
            p.cyl(g*32.4+X*130.2,X,1.73,.56,'grease',.17,16)
            p.screw(g*32.4+X*130.53,X,1.16,'zinc' if k else 'old_nut')
    # Lockring gap and plier eyes, with a short bare-metal patch from a tool.
    a=-1.456
    dots=[radial(a+.094+(tau-.188)*j/93)*29.48+130.52*X for j in range(94)]
    p.tube(dots,.59,'drawn',8,1)
    for d in dots[0],dots[-1]:
        p.cyl(d,X,1.5,1.05,'drawn',.17,12,.63)
    p.tube(dots[54:57],.66,'rod',6,1)


def spinner(p):
    # The red cap turns with the impeller. Domed red finish is crimped over
    # a dark washer, with a cut annular tool track under the centring nut.
    p.cyl((98.6,0,0),X,6.98,2.,'rod',.24,28)
    p.lathe((0,0,0),X,[(99,30),(103,34),(118,34,'zinc'),(121,32,'oil'),(121,27),
            (122.3,25),(123,22)],'dark',64)
    p.bead((121,0,0),X,32,1.22,'old_nut',48)
    p.lathe((0,0,0),X,[(119,21),(122,23,'ox'),(124,24,'ruby'),(128,24,'red',.81),
         (129.7,23.1,'red',.22),(130.2,22.1,'ox'),(130.24,21.5,'ruby'),
         (130.6,20.8,'red'),(131.1,19.2,'red'),(131.29,14.15,'ox'),
         (131.11,13.53,'ruby'),(130.2,12.65,'ox'),(130.13,11.72,'grease'),
         (130.13,9.8,'iron'),(131,8.5)],'red',64)
    p.bead((130.01,0,0),X,22.31,.36,'ruby',64)
    p.bead((130.47,0,0),X,11.63,.71,'oil',56)
    p.lathe((0,0,0),X,[(130,10.8,'iron'),(131,10.67,'drawn'),(131.3,10.18,'gunblue'),
        (131.3,9.32,'nickel'),(131.51,8.75,'gunblue'),(131.53,7.74,'grease'),
        (131.22,7),(130,7)],'gunblue',48,closed=True)
    p.cyl((131,0,0),X,7,.85,'oil',.2,32)
    p.screw((131.31,0,0),X,5.61,'drawn')
    p.bead((131.45,0,0),X,7.13,.59,'zinc',48)
    for y in [-16.64,16.64]:
        c=131*X+Y*y
        p.cyl(c,X,2.42,1,'oil',.27,16)
        p.screw(c+X*.53,X,1.94,'gunblue' if y<0 else 'drawn')
    p.tube([X*131.45+V((0,2.3,13.6)),(131.49,2.9,16),(131.3,3.45,19.9),
        (130.39,3.68,21.92)],.88,'dye',7,2)
    chip(p,(131.3,10,-12.5),X,5.7,1.55,.72,312,'ox','drawn',4)


def tab(p,xyz,j):
    # Sheet-metal balance weights. Bent over the rolled trailing lip.
    if j in (0,4,5,7):
        pts=[]
        for t in (.885,.901,.917,.933):
            loop=[xyz(t,u,b) for u,b in ((.79,1.06),(.96,1.53),(1,1.7),(1.04,1.31),
                    (1.063,-1.49),(.99,-2.),(.86,-1.8))]
            ids=p.verts(loop)
            if pts:p.bridge(pts,ids,'hotbrass' if j in (0,7) else 'drawn',True)
            else:p.face(ids,'iron')
            pts=ids
        p.face(ids[::-1],'iron')
    # Blunt white nicks on the spun edge, sparse and differently placed.
    rng=random.Random(332+j)
    for i in range(3):
        s=rng.uniform(.24,.80)
        f=rng.uniform(.02,.09)
        p.tube([xyz(s,1.,.53),xyz(s+f*.5,1.,.91),xyz(s+f,1.,.78)],.71,'nickel',6,1)


def reflector(p):
    # The bright aperture ends in a spun return. Radius is measured here
    # from the turbine axis. Leave 0.9 mm to the outer shroud of the rotor.
    p.lathe((0,0,0),X,[(120.4,120.1,'hotbrass'),(121.1,118.92,'drawn'),
        (122.2,117.1,'hot'),(124.2,116.7,'hot'),(125.4,117.27,'cu'),
        (126.,117.25,'hotbrass'),(128.7,119.8,'nickel'),
        (128.83,120.4,'iron'),(127.4,121.6,'oil'),(125.1,121.3,'gunblue'),
        (120.3,121.2)],'gunblue',128,closed=True)
    # Burnt enamel and the interruptions between individual sectors.
    for i in range(11):
        a=tau*(i+.43)/11
        vec=radial(a)
        p.tube([vec*119+X*121.33,vec*116.8+X*122.14,vec*116.4+X*124.1,
                vec*116.85+X*125.87,vec*120.12+X*128.63],.89,'gunblue',8,2)


def apron(p):
    # Return flares on the heat shield, immediately below the two slides.
    # A second fold facing the same ceramic turn reflects the coil out onto
    # the inner side of the rail and the edges of the cover.
    for side in [-1,1]:
        def loc(t,r,x):
            return X*x+radial(side*pi/2+t)*r
        previous=None
        section=[(131.7,114.),(133.48,114.),(133.5,126.8),(132.9,129.9),
            (132.23,130.4),(131.64,129.7),(130.4,127.2),
            (129.5,126.84),(129.4,124.7),(130.8,118.)]
        mats=['iron','dark','gunblue','drawn','tin','rubbed','iron','oil','gunblue','iron']
        for j in range(43):
            t=-.604+1.208*j/42
            ids=p.verts(loc(t,r,x) for r,x in section)
            if previous:
                for i in range(len(section)):
                    p.face((previous[i-1],previous[i],ids[i],ids[i-1]),mats[i-1],i not in (1,8))
            else:p.face(ids[::-1],'dark')
            previous=ids
        p.face(ids,'iron')
        p.tube([loc(-.586+j*.0293,129.27,128.81) for j in range(41)],.83,'heat',8,1)
        for i in range(5):
            a=(i-2)*.252
            p.tube([loc(a,126.2,127.2),loc(a,127.3,128.35),
                    loc(a,129.53,130.02),loc(a,131.5,128.92)],.87,'gunblue',8,2)
        for a in (-.319,.401):
            p.cyl(loc(a,131.73,130.08),X,1.93,1.52,'park',.29,16)
            p.screw(loc(a,131.73,130.8),X,1.42,'drawn')
