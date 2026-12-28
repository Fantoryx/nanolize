"""Pressed soda-lime, heavy base, three thumb smears and a capillary edge.
The meniscus is animated in vessel space with the first two slosh modes.
"""
import math
from math import exp,sin,cos,pi
import numpy as np
import bpy
import base as B
from region_check_cloth import geometry,plain
from region_check_act import glass_heading
import humankit as hk
FACETS=12
SECTIONS=FACETS*8
FILL=9.15  # mm above body centre, approximately half the usable volume
TOAST=271
BUBBLES=37
SMEARS=[(1.27,.035,.26,.008),(2.31,.009,.21,.01),(.78,-.018,.29,.007)]

def optical(name,water):
    mat=plain(name,'FFFFFF' if water else 'B6F1EA',.016 if water else .031)
    nt=mat.node_tree
    p=hk._principled(mat)
    p.inputs['Transmission Weight'].default_value=1
    p.inputs['IOR'].default_value=1.333 if water else 1.523
    n,L=nt.nodes,nt.links.new
    light=n.new('ShaderNodeLightPath')
    transp=n.new('ShaderNodeBsdfTransparent')
    transp.inputs[0].default_value=(.98,.991,.99,1) if water else (.69,.86,.89,1)
    mx=n.new('ShaderNodeMixShader')
    L(light.outputs['Is Shadow Ray'],mx.inputs[0])
    L(p.outputs[0],mx.inputs[1]);L(transp.outputs[0],mx.inputs[2])
    L(mx.outputs[0],next(i for i in n if i.type=='OUTPUT_MATERIAL').inputs[0])
    if not water:
        att=n.new('ShaderNodeAttribute');att.attribute_name='CHECK_patina'
        noise=n.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=415
        noise.inputs['Detail'].default_value=2
        L(n.new('ShaderNodeTexCoord').outputs['Object'],noise.inputs[0])
        ma=n.new('ShaderNodeMath');ma.operation='MULTIPLY_ADD';ma.inputs[2].default_value=.013
        L(att.outputs['Fac'],ma.inputs[0]);L(noise.outputs['Fac'],ma.inputs[1])
        L(ma.outputs[0],p.inputs['Roughness'])
        bump=n.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.000038
        bump.inputs['Strength'].default_value=.26
        L(noise.outputs['Fac'],bump.inputs['Height'])
        L(bump.outputs[0],p.inputs['Normal'])
    return mat

def rings(collection,label,profile,mat):
    v=[];faces=[];smear=[]
    for j,row in enumerate(profile):
        r,z,flute=row
        for i in range(SECTIONS):
            a=2*pi*i/SECTIONS
            shoulder=math.radians(glass_heading(TOAST))
            # Preserve the exact west tangent for the pitcher shoulder.
            a+=shoulder*exp(-((a-pi)/.38)**2)
            delta=((a+pi/FACETS)%(2*pi/FACETS))-pi/FACETS
            scale=1+flute*(cos(pi/FACETS)/cos(delta)-1)
            d=.001*r*scale
            if label=='Tumbler' and 13<=j<=22:
                edge=math.exp(-((a-pi-shoulder)/.268)**2)
                if z<0:edge*=math.exp(-(z/12.)**2)
                d+=(.035-d)*edge
            if label=='Tumbler' and j<22:
                # Blow-mould seam, soft and narrow enough to catch only a glint.
                d=min(.035,d+.00014*exp(-(sin(a+1.308)/.043)**2))
            if label=='Tumbler' and j>=25:d+=.000049*sin(13*a+z*.15)+.000041*cos(6*a-.027*z)
            v.append((cos(a)*d,sin(a)*d,.001*z))
            mask=.029
            if j<19:
                # The cold lower half carries a faint mist between the beads.
                mask+=.078*min(1.,max(0.,(10.-z)/6.))*(.81+.19*sin(11*a-.07*z))
            if r>=31 and j<24:
                for theta,h,w,k in SMEARS:
                    e=(a-theta+pi)%(2*pi)-pi
                    mask+=.59*exp(-((e/w)**2+((.001*z-h+.009*e)/k)**2))
            smear.append(mask)
            if j:
                a=j*SECTIONS+i;b=j*SECTIONS+(i+1)%SECTIONS
                faces.append((a-SECTIONS,b-SECTIONS,b,a))
    faces.append(tuple(range(SECTIONS-1,-1,-1)))
    faces.append(tuple(range(len(v)-SECTIONS,len(v))))
    o=geometry(label,collection,v,faces,[mat])
    if label=='Tumbler':
        attr=o.data.attributes.new('CHECK_patina','FLOAT','POINT')
        attr.data.foreach_set('value',np.float32(smear))
    return o

def slosh(o):
    o.shape_key_add(name='Basis')
    def offset(g):
        x,y,z=B.glass(g-1)-B.glass(g)*2+B.glass(g+1)
        # Inertial response of the free surface to the horizontal shove.
        return np.array((x,y))*B.FPS**2
    def ripple(g):
        value=np.zeros(2)
        for k in range(25):
            value-=offset(g-k)*.022*math.sin((k+.4)*.94)*exp(-.17*k)
        value/=1+np.linalg.norm(value)/.12
        return value
    for i in range(2):
        key=o.shape_key_add(name='Swell_'+str(i),from_mix=False)
        key.slider_min=-1
        for p in key.data:
            x,y,z=p.co
            if z<-.008:continue
            r=(x*x+y*y)**.5
            p.co.z+=.135*p.co[i]*(1.45-.45*(r/.031)**2)
        for f,g in B.frames():
            x,y=ripple(g)
            angle=math.radians(-glass_heading(g))
            key.value=((x*cos(angle)+y*sin(angle)) if i==0 else (y*cos(angle)-x*sin(angle)))/.135
            key.keyframe_insert('value',frame=f)

def build(coll):
    profile=[(7,-53.9,0),(21,-54,0),(24,-54.5,.35),(25,-55,.55),
       (28,-55,.89),(29.6,-54.2,.94),(30.5,-52.8,1),(30.7,-50,1),
       (30.8,-47,.75),(31,-45,.71),(31.5,-44,.84),(31.9,-41,1),
       (32.6,-30,1),(33.1,-22,1),(33.6,-17,1),(34,-9,1),(34.4,0,.96),
       (34.6,9,.94),(34.9,18,.91),(35,24,.71),(35,30,.34),
       (35,35,.0),(35,42,.0),(35,52.8,0),(34.9,54.1,0),
       (34.3,54.85,0),(33.7,55,0),(33.02,54.8,0),(32.58,54.24,0),
       (32.45,53,0),(32.4,43,0),(32.2,21,0),(31.5,3,0),(30,-20,0),(28.3,-38,0),
       (27.7,-42,0),(26.8,-44,0),(24.7,-45.1,.0),(21.6,-45.8,0),(7,-46.1,0)]
    vessel=rings(coll,'Tumbler',profile,optical('SeaGlass',False))
    surface=[(7,-46.15,0),(21.6,-45.86,0),(24.7,-45.16,0),(26.8,-44.1,0),(27.8,-42,0),
           (28.42,-38,0),(30.1,-20,0),(31.75,5.1,0),(31.28,4.84,0),(30.72,4.32,0),
           (29.8,4.04,0),(28,3.85,0),(23,3.80,0),(18,3.8,0),(12,3.8,0),(6,3.8,0),(2,3.8,0)]
    # The inside flares slightly and the heel is thick. Half the
    # usable volume sits above the geometric midpoint.
    surface=[(r+(.16 if j==7 else 0),z+(FILL-3.80 if j>=7 else 0.),k)
             for j,(r,z,k) in enumerate(surface)]
    water=rings(coll,'Meniscus',surface,optical('Water',True))
    water.parent=vessel
    inclusions(coll,vessel)
    slosh(water)
    B.bake(vessel,lambda g:B.tr(B.glass(g))@B.rot('Z',-glass_heading(g)))
    return vessel


def inclusions(coll,vessel):
    # Sparse air entrained in the thick foot. Optical interface read from
    # the glass side, the normals point towards the air inclusions.
    rng=np.random.default_rng(6201)
    mat=plain('Air_in_glass','F9FFFF',.041)
    p=hk._principled(mat)
    p.inputs['Transmission Weight'].default_value=1
    p.inputs['IOR'].default_value=1.51
    v=[];faces=[]
    for j in range(BUBBLES):
        a=rng.uniform(-pi,pi)
        r=rng.uniform(.012,.026)
        z=rng.uniform(-.052,-.048)
        size=rng.uniform(.000058,.00052)
        base=len(v)
        for k in range(5):
            phi=(k+.02)*pi/4.04
            for i in range(7):
                dx,dy,dz=cos(2*pi*i/7)*sin(phi),sin(2*pi*i/7)*sin(phi),cos(phi)
                v.append((cos(a)*r+dx*size,sin(a)*r+dy*size,z+.87*dz*size))
                if k:
                    u=base+k*7+i
                    b=base+k*7+(i+1)%7
                    faces.append((u-7,b-7,b,u))
    ob=geometry('Seeds_in_glass',coll,v,faces,[mat])
    ob.parent=vessel


def dew(coll, vessel,arm,body):
    """Scattered condensation gathered below the fill height.

    Keep the wiped lanes clear where the fingers encircle the tumbler.
    Shoot each patch against the pressed facets, so it sits on the glass
    even over the narrow flutes. All positions local to the keyed glass.
    """
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.kdtree import KDTree
    import region_check_contact as contact
    import region_check_act as act
    ids,skin,_,_=contact.reference(arm,body,'R',act.GLASS)
    active=hk._vgroups(body,['body'])['body'][ids]>.5
    tree=KDTree(int(active.sum()))
    for i,(x,y,z) in enumerate(skin[active]):
        tree.insert((-z,x,-y),i)
    tree.balance()
    hull=BVHTree.FromPolygons([v.co*1000. for v in vessel.data.vertices],
                [f.vertices[:] for f in vessel.data.polygons])
    rng=np.random.default_rng(57252)
    verts=[];faces=[];spots=[]
    # Cool water and warm sea air. A few larger beads feed smaller,
    # patchier trails down the outside of the thick base.
    for j in range(1700):
        a=rng.uniform(-.7,2.86)
        z=rng.uniform(-49,9)
        r=.32+1.09*rng.random()**3
        if len(spots)<7:
            r*=1.5
        if len(spots)>13 and rng.random()<.61:
            q=rng.integers(0,len(spots))
            a=spots[q][0]+rng.normal(0,.067)
            z=spots[q][1]+rng.normal(1.6,3.8)
            if z>10 or z<-48:continue
            r*=.67
        n=Vector((cos(a),sin(a),0))
        p,normal,_,_=hull.ray_cast(n*42+Vector((0,0,z)),-n,16.)
        if p is None or tree.find(p)[2]<r+3.15:continue
        if any((z-h)**2+((a-u)*32)**2<(r+sz+.16)**2 for u,h,sz in spots):continue
        spots.append((a,z,r))
        up=Vector((0,0,1))
        t=up.cross(normal).normalized()
        v=normal.cross(t)
        start=len(verts)
        ratio=rng.uniform(.97,1.21)+r*.16
        for i,(width,depth) in enumerate(((.89,-.14),(1.,.06),(.91,.36),(.6,.57),(.17,.68))):
            for k in range(9):
                angle=2*pi*k/9
                yy=width*sin(angle)
                xx=width*cos(angle)*(1.-.15*yy)
                point=p+r*(xx*t+(yy*ratio-.12*depth)*v+normal*depth)
                verts.append(point*.001)
                if i:
                    f=start+9*i+k
                    b=start+9*i+(k+1)%9
                    faces.append((f-9,b-9,b,f))
        faces.append(tuple(range(start+8,start-1,-1)))
        faces.append(tuple(range(start+36,start+45)))
        if len(spots)>=98:break
    if not verts:return
    print('CHECK condensation',len(spots))
    ob=geometry('Dew',coll,verts,faces,[optical('Condensation',True)])
    ob.parent=vessel
