"""The lower garments, work pockets with separate flaps, leather wear."""
import bpy
import numpy as np
import humankit as hk
from math import sin,cos,exp,pi,atan2
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from region_check_skin import blend,noise,mathnode,rest,ramp
from region_check_cloth import rgb,geometry,armature,plain
from base import ease,frames,at
CARGO_POCKETS=2
PATCH_WIDTH=.145
PATCH_HEIGHT=.169

def wear(o,weight,tint,label,contrast=2.2,grain=.26,shine=.67):
    o.add_rest_position_attribute=True
    attr=o.data.attributes.new('CHECK_'+label,'FLOAT','POINT')
    attr.data.foreach_set('value',np.float32(weight))
    mat=o.data.materials[0]
    nt=mat.node_tree
    p=hk._principled(mat)
    uv=rest(nt)
    mask=nt.nodes.new('ShaderNodeAttribute')
    mask.attribute_name=attr.name
    stain=mathnode(nt,'MULTIPLY_ADD',noise(nt,uv,43,5),contrast,-.38*contrast)
    grit=mathnode(nt,'MULTIPLY_ADD',noise(nt,uv,730),grain*4,1-2*grain)
    val=mathnode(nt,'MULTIPLY',mathnode(nt,'MULTIPLY',stain,grit),mask.outputs['Fac'])
    val=mathnode(nt,'MINIMUM',1,mathnode(nt,'MAXIMUM',0,val))
    base=p.inputs['Base Color']
    nt.links.new(blend(nt,'MIX',val,base.links[0].from_socket,rgb(tint)),base)
    rough=p.inputs['Roughness']
    r=rough.links[0].from_socket if rough.links else rough.default_value
    roughness=mathnode(nt,'MULTIPLY_ADD',val,mathnode(nt,'SUBTRACT',shine,r),r)
    nt.links.new(roughness,rough)

def texture(o,tone,rough,coarse,small,height,strength):
    # Independent of the garment's stock artwork, anchored in metres.
    o.add_rest_position_attribute=True
    mat=o.data.materials[0]
    p=hk._principled(mat)
    nt=mat.node_tree
    uv=rest(nt)
    thread=noise(nt,uv,small,2)
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=height
    b.inputs['Strength'].default_value=strength
    nt.links.new(thread,b.inputs['Height'])
    nt.links.new(b.outputs['Normal'],p.inputs['Normal'])
    pal=blend(nt,'MULTIPLY',1,rgb(tone),mathnode(nt,'MULTIPLY_ADD',noise(nt,uv,coarse,4),1.28,.396))
    pal=blend(nt,'MULTIPLY',1,pal,mathnode(nt,'MULTIPLY_ADD',thread,.67,.664))
    nt.links.new(pal,p.inputs['Base Color'])
    nt.links.new(mathnode(nt,'MULTIPLY_ADD',thread,.26,rough-.13),p.inputs['Roughness'])

def shoes(a,o,coll):
    texture(o,'865737',.46,21,1120,.00051,.46)
    for v in o.data.vertices:
        x,y,z=v.co
        t=.25*ease(z,.096,.156)
        v.co.x-=t*(x-(.208 if x>0 else -.208))
        v.co.y-=t*(y+.022)
        v.co.z+=.009*(1-ease(z,.012,.098))
    x,y,z=hk._np_co(o.data).T
    toe=ramp(-.149,-.224,y)*ramp(.021,.037,z)
    seam=ramp(.036,.028,z)*(1-ramp(.016,.009,z))
    wear(o,.87*toe+.42*seam,'B88A60','Abrasion',contrast=3.05,grain=.38,shine=.69)
    p=hk._principled(o.data.materials[0])
    p.inputs['Coat Weight'].default_value=.10
    p.inputs['Coat Roughness'].default_value=.31
    soles(a,o,coll)

def soles(a,o,coll):
    rubber=plain('Crepe','312722',.7)
    welt=plain('Stacked_heel','633F2F',.58)
    piping=plain('Welt','916446',.57)
    lace=plain('Cord','463123',.7)
    thread=plain('Waxed_yarn','AC7853',.7)
    vv=[];ff=[];slots=[];weights=[]
    # Draw the asymmetric last, including ball width and toe spring.
    last=[(-.237,.201,.001),(-.233,.201,.019),(-.221,.203,.034),(-.202,.209,.049),
          (-.175,.213,.058),(-.136,.214,.061),(-.098,.215,.059),(-.062,.216,.053),
          (-.03,.213,.05),(.003,.212,.049),(.027,.212,.043),(.046,.211,.034),
          (.055,.211,.022),(.059,.21,.001)]
    def pt(q):
        w=ease(-q.y,.117,.165)
        weights.append({'foot.'+S:1-w,'toe1-1.'+S:w})
        vv.append(q)
        return len(vv)-1
    def join(p,q,slot,flip=False):
        for i in range(len(p)):
            ids=(p[i-1],p[i],q[i],q[i-1])
            ff.append(ids[::-1] if flip else ids)
            slots.append(slot)
    def cord(pts,r,slot):
        last=None
        for i,c in enumerate(pts):
            d=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            n=d.cross(V((0,0,1))).normalized()
            t=d.cross(n)
            ring=[pt(c+r*(sin(j*pi/3)*n+cos(j*pi/3)*t)) for j in range(6)]
            if last:join(last,ring,slot,True)
            last=ring
    m=o.data
    surface=BVHTree.FromPolygons([v.co for v in m.vertices],[p.vertices[:] for p in m.polygons])
    for S,sg in [('L',1),('R',-1)]:
        prev=None
        for z,shrink,material in [(0,.065,0),(.002,.017,0),(.008,0,0),(.009,.018,0),
                      (.01,.015,1),(.014,.011,1),(.015,.022,1),(.016,.002,2),(.018,.012,2),(.019,.09,1)]:
            ring=[]
            for j in range(64):
                ang=j*pi/32
                y=-.089-.148*cos(ang)
                x,r=at(last,y)
                r*=1-shrink
                h=z+.011*ease(-y,.17,.236)+.005*exp(-((y+.056)/.025)**2)*(1-z/.019)
                ring.append(pt(V(((x+r*(1 if j<32 else -1))*sg,y+.148*shrink*.33*cos(ang),h))))
            if prev:join(prev,ring,material,sg<0)
            else:
                ff.append(ring[::-1] if sg==1 else ring)
                slots.append(0)
            prev=ring
        def top(x,y,h):
            q,n,j,d=surface.ray_cast(V(((.214+x)*sg,y,.204)),V((0,0,-1)))
            return q+V((0,0,h)) if q is not None else V(((.214+x)*sg,y,.081))
        for k in range(4):
            for sign in (-1,1):
                path=[]
                for t in np.linspace(0,1,10):
                    u=(t-.5)*.047*sign
                    y=-.149+.013*k+t*.014-.002*sin(t*pi)
                    path.append(top(u,y,.0012+.002*sin(t*pi)+(.0017 if sign==1 else 0)))
                cord(path,.00156,3)
        for y0 in (-.175,-.18):
            path=[top(u,y0-.009*(u/.053)**2,.0001) for u in np.linspace(-.044,.044,22)]
            cord(path,.00063,4 if y0<-.175 else 3)
    ob=geometry('Welt_and_laces',coll,vv,ff,[rubber,welt,piping,lace,thread])
    ob.data.polygons.foreach_set('material_index',np.asarray(slots,np.int32))
    armature(ob,a,weights)

def sleeves(o):
    x,y,z=hk._np_co(o.data).T
    distal=.657*(abs(x)-.197)-.753*(z-1.462)
    sleeve=ramp(.192,.256,abs(x))*ramp(.062,.157,distal)*ramp(1.227,1.306,z)
    wear(o,sleeve*.62,'A58C6B','WorkDust',contrast=2.87,grain=.36,shine=.84)

def trousers(a,o,coll,work):
    hk.restyle(o,colour=rgb('6E6A45' if work else '5E5A45'),keep_shading=.11 if work else .24)
    # Densify the rest garment only. This gives each compressed knee room to
    # buckle while keeping the same rig, metric UVs and weight distribution.
    rig=next(m for m in o.modifiers if m.type=='ARMATURE')
    sub=next(m for m in o.modifiers if m.type=='SUBSURF')
    rig.show_viewport=False
    sub.levels=2 if work else 1
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    orig=o.data
    me=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
    o.data=me
    rig.show_viewport=True
    sub.levels=1
    sub.render_levels=1
    if orig.users==0:bpy.data.meshes.remove(orig)
    legline=[(.022,.219,-.037),(.295,.197,-.031),(.548,.15,-.037),(.795,.116,-.036),(.926,.092,-.018)]
    for v in me.vertices:
        x,y,z=v.co
        sx=1 if x>0 else -1
        cx,cy=at(legline,z)
        a0=atan2(abs(x)-cx,cy-y)
        # Deliberately different folds in front and behind the knee.
        knee=exp(-((z-.548)/.098)**2)
        hem=exp(-((z-.166)/.088)**2)
        ankle=.0048*sin(79*z+2*a0+sx+3*cos(3*a0+7*z))
        knee_fold=.0068*sin(98*z-3.1*sin(2*a0-17*z)-a0*2+.92*sx)
        knee_fold+=.0035*sin(65*z+4*a0+1.5*sin(21*z+sx))
        fl=.004*sin(5*a0+2.17*sx+2.7*sin(5*z))+.0021*sin(a0*8-1.5*cos(z*21))
        fl+=.0038*sin(43*z+3*a0+1.7*cos(4*a0+sx))+.0021*sin(82*z-4*sin(a0*3+z*5))
        fl+=hem*ankle+knee*knee_fold
        fl+=.012 if work else .004
        fl*=1-ease(z,.683,.939)
        fl*=1-ease(.16-abs(x),.119,.159)
        v.co.x+=sx*fl*sin(a0)
        v.co.y-=fl*cos(a0)
        v.co.z+=.006*sin(3*a0+sx)*hem+.0025*sin(4*a0+14*z)
    me.update()
    texture(o,'6E6A45' if work else '5E5A45',.68,24,1270,.00042,.36)
    x,y,z=hk._np_co(me).T
    fades=np.exp(-((z-.55)/.063)**2)*ramp(-.031,-.091,y)
    wear(o,(.6*fades+.44*ramp(.236,.104,z))*(.92 if work else .33),
         'A79574' if work else '958366','Knees',grain=.21)
    if work:pockets(a,o,coll)

def pockets(a,o,coll):
    # Sample each pattern piece against the actual thigh and interpolate its
    # three nearest skin weights. The seams move with the trousers.
    m=o.data
    m.calc_loop_triangles()
    tv=[t.vertices[:] for t in m.loop_triangles]
    tree=BVHTree.FromPolygons([q.co[:] for q in m.vertices],tv,all_triangles=True)
    w=[{o.vertex_groups[g.group].name:g.weight for g in v.groups if g.weight>.002} for v in m.vertices]
    textile=plain('Duck','6D6743',.71)
    hb=hk._principled(textile)
    hb.inputs['Sheen Weight'].default_value=.23
    khaki=plain('Webbing','80784F',.69)
    press=plain('Snap','69553A',.43,.69)
    vv=[];ff=[];uv=[];groups=[];slots=[];shifts=[]
    def point(s,u,h,r,flex=0):
        z=.706+h
        normal=V((s*cos(u),sin(u),0))
        origin=V((s*(.124-(z-.71)*.103),-.034,z))
        location,n,j,d=tree.ray_cast(origin+.16*normal,-normal,.125)
        if j is None:
            location,n,j,d=tree.find_nearest(origin+.088*normal)
        tri=tv[j]
        area=[(m.vertices[tri[k-1]].co-location).cross(m.vertices[tri[k-2]].co-location).length for k in range(3)]
        blend={}
        for a0,idx in zip(area,tri):
            for k,val in w[idx].items():blend[k]=blend.get(k,0)+val*a0/max(1e-12,sum(area))
        groups.append(blend)
        vv.append(location+normal*r)
        shifts.append(normal*flex)
        return len(vv)-1
    def panel(s,flap):
        prev=None
        for j in range(17):
            v=j/16
            row=[]
            for i in range(21):
                u=i/20
                ang=(u-.5)*PATCH_WIDTH/.088-.09
                hem=sin(pi*u)**.54
                tuck=.0023*sin(13*u+s+2.8*v)+.0013*cos(23*u+7*v)
                if flap:
                    h=.028+.071*v+.012*abs(2*u-1)*(1-v)+.005*cos(6*u+s)*(1-v)
                    r=.005+.017*(1-v)**.69+.007*hem*(1-v)+tuck
                    flex=.008*(1-v)**1.55*(.9+.23*sin(9*u))
                else:
                    h=(v-.5)*PATCH_HEIGHT+.006*sin(4*u+s)*sin(pi*v)
                    r=.0015+.013*hem*sin(pi*v)**.4+.003*hem*v+tuck
                    r-=.0045*exp(-((u-.51)/.052)**2)*sin(pi*v)
                    flex=.0018*hem*sin(pi*v)
                if i in (1,19) or j in (1,15):r-=.0018
                row.append(point(s,ang,h,r,flex))
            if prev:
                for i in range(20):
                    face=(prev[i],prev[i+1],row[i+1],row[i])
                    ff.append(face if s==1 else face[::-1])
                    slots.append(1 if i in (0,19) or j in (1,16) else 0)
                    uv.extend([(i/20,v),(i/20+.05,v),(i/20+.05,v+.06),(i/20,v+.06)])
            prev=row
    for s in (1,-1)[:CARGO_POCKETS]:
        panel(s,False);panel(s,True)
        prev=None
        for r,off in [(.0046,.021),(.0057,.025),(.005,.027),(.003,.0275),(.0001,.027)]:
            row=[point(s,-.09+r/.088*cos(i*pi/7),.044+r*sin(i*pi/7),off,.006) for i in range(14)]
            if prev:
                for i in range(14):
                    face=(prev[i-1],prev[i],row[i],row[i-1])
                    ff.append(face if s==1 else face[::-1])
                    slots.append(2)
                    uv.extend([(0,0)]*4)
            prev=row
    ob=geometry('Cargo_flaps',coll,vv,ff,[textile,khaki,press],uv)
    ob.data.polygons.foreach_set('material_index',np.asarray(slots,np.int32))
    armature(ob,a,groups,1)
    texture(ob,'6E6A45',.69,24,1270,.00042,.36)
    ob.shape_key_add(name='Basis')
    key=ob.shape_key_add(name='Fold')
    key.slider_min=-1
    for i,delta in enumerate(shifts):key.data[i].co+=delta
    for f,g in frames():
        key.value=at([(137,.08),(181,.17),(196,-.21),(207,.46),(216,-.25),(224,.84),(230,-.22),(236,.31)],g)[0]
        key.keyframe_insert('value',frame=f)
