"""Finish of the fixed collar and the service rack, near RED's face.
Small losses of enamel on the open ends expose the dark undercoat and a
cut face. All details share the static mount of the socket or the rack.
"""
from math import sin,cos,tau,atan2,exp
import random
from mathutils import Vector as V
from region_core_parts import X,Z,basis,PAINT
from region_core_finish import Shader,srgb


def race_stock():
    # Small islands of lubricant on the thrust race and streaks dragged
    # azimuthally by the rotating turret. Roughness breaks the reflection.
    sh=Shader('Oiled bearing')
    ps=sh.bs.inputs
    tex=sh.node('TexCoord',-1462,620).outputs['Object']
    streak=sh.node('VectorMath',-1070,750)
    streak.operation='MULTIPLY'
    sh.link(tex,streak.inputs[0])
    sh.link((1.,1.,11.),streak.inputs[1])
    marks=sh.noise(streak.outputs[0],38.,2,-801,712)
    deposit=sh.noise(tex,36.,4,-830,285)
    grit=sh.noise(tex,311.,3,-773,-80)
    patina=sh.mul(deposit,.59,-534,300,add=sh.mul(marks,.26,-533,577,
                        add=sh.mul(grit,.15,-547,-48)))
    grease=sh.mul(patina,9.,-233,280,True,add=-4.75)
    scraped=sh.mix(marks,srgb('565150'),srgb('AAA9A2'),77,632)
    sh.color(sh.mix(grease,scraped,srgb('402D24'),512,570))
    sh.link(sh.mul(grease,-.39,226,121,True,add=.89),ps['Metallic'])
    sh.link(sh.mul(patina,.94,297,-74,True,add=-.175),ps['Roughness'])
    sh.bump(sh.mul(grit,.76,323,-390,add=marks),.000097,.39)
    PAINT['race']=sh.mat


def shade_rim(p,top,a,s,i,row,face):
    u,v,a=basis(a)
    # Each sleeve has a different service history, including recent
    # replacement and two old ones scorched down into the bore.
    wear=((.48,.05,.86,.69),(.13,.79,.28,.47),(.14,.66,.25,.79),(.54,.13,.88,.32))
    age=wear[(2 if s>0 else 0)+row][i]
    rng=random.Random(73568+10*row+104*s+i)
    start=atan2(v.x,u.x)+rng.uniform(-1.75,1.79)
    for k in range(36):
        phi=(k-.5)*tau/36
        phi2=phi-start
        broad=cos(phi2)*.52+.47+cos(phi2*3-.46)*.16
        loss=(broad+.06*sin(7*phi2))*age+.1*rng.random()
        for r in range(7,18):
            hit=loss+rng.uniform(-.08,.08)
            stripe=hit+(.197 if r in (11,12,10) else .07 if r in (7,8,14) else 0.)
            if stripe>.722 and r in (7,8,9,10,11,12,13):
                m='grit' if stripe<.834 else 'drawn' if stripe<.88 else 'park'
                if rng.random()<.14:m='tin'
                p.m[face+36*r+k]=p.slots.setdefault(m,len(p.slots))
            elif hit>.453 and r in (13,14,15,16,17):
                p.m[face+36*r+k]=p.slots.setdefault('soot' if r in (14,15) else 'oil',len(p.slots))
            elif hit>.38 and r in (7,9,10,11,12):
                p.m[face+36*r+k]=p.slots.setdefault('transfer',len(p.slots))
    if age>.61:
        # Oxide has interrupted the raised witness lip along one sector.
        path=[top+(u*cos(t)+v*sin(t))*15.66-a*.67 for t in
                  [start-.74+.107*k for k in range(12)]]
        p.tube(path,.76,'grit',7,1)
    if (s,i,row) in [(-1,2,0),(1,3,1),(-1,1,1)]:
        # Bright spring clip on a replacement ferrule. Both ears are
        # reachable from outside the bank.
        b=atan2(v.x,u.x)
        band=[top-a*5.55+(u*cos(t)+v*sin(t))*16.54 for t in
               [b+.22+(tau-.44)*k/33 for k in range(34)]]
        p.tube(band,1.11,'tin',7,1)
        mid=top+(u*cos(b)+v*sin(b))*16.93-a*5.62
        across=a.cross((u*cos(b)+v*sin(b)))
        for end in (-1,1):
            p.cyl(mid+across*(3.4*end),across,2.16,3.01,'drawn',.4,12)
        p.rod(mid+across*6.08,mid-across*6.08,.94,'tin',.15,10)
        p.cyl(mid+across*5.66,across,1.83,2.44,'plate',.15,6)


def handrail(p,x,z,r,mat,seed):
    # Directional loss along the upper outside of the rack where it has
    # been lifted on hooks. Flats of intact enamel on the underside.
    rng=random.Random(seed)
    prev=None
    u=Z
    v=X
    n=28
    offset=0 if mat=='red' else 22
    zones=[(-94,35,1.08),(-49,19,1.14),(4+offset,11,.72),(42,19,1.09),(133,15,.78)]
    for j in range(102):
        y=-164+j*328/101.
        patches=max(k*exp(-((y-y0)/width)**2) for y0,width,k in zones)
        row=[]; materials=[]
        for k in range(n):
            a=k*tau/n
            d=cos(a)*u+sin(a)*v
            hot=.61*cos(a-.91-.004*y)+.39
            wear=hot*patches+.46*rng.random()+.09*sin(5*a+.13*y)
            radius=r-.25*max(0.,wear-.47)-.44*max(0.,wear-1.1)
            row.append(V((x,y,z))+d*radius)
            material=mat
            if wear>.86:material='ox'
            if wear>.95:material='grit'
            if wear>1.03:material='gunblue'
            if wear>1.1:material='drawn'
            if wear>1.29:material='tin'
            materials.append(material)
        ids=p.verts(row,patches*.66)
        if prev:
            for k in range(n):p.face((prev[k-1],prev[k],ids[k],ids[k-1]),materials[k],True)
        else:p.face(ids[::-1],mat)
        prev=ids
    p.face(ids,mat)


def turntable(p):
    # Grease under the thrust flange, two unpainted drive flats and a
    # dull crescent on the old outer race. Free aperture stays 152 mm.
    rng=random.Random(825735)
    for theta,span,z,r in [(-.81,.54,246.9,92.),(.38,.39,246.9,92.07),
                                 (-1.18,.42,252.2,89.34),(.15,.62,257.,87.98)]:
        t=[theta+span*k/19 for k in range(20)]
        p.tube([V((r*cos(a),r*sin(a),z+rng.uniform(-.31,.24))) for a in t],.86,
               'grease' if z<250 else 'park',7,1)
    for ang in (-.69,.88):
        d=V((cos(ang),sin(ang),0));t=Z.cross(d)
        pt=V((0,0,241.06))+92*d
        p.cyl(pt,d,4.32,2.1,'oil',.57,20)
        p.screw(pt+d*.93,d,2.91,'drawn')
        if ang>0:p.tube([pt+d*2.45+t*1.47,pt+d*2.25+t*2.84,pt+d*.36+t*5.9],.44,'dye',6,2)
