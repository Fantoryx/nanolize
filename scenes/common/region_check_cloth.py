"""Cut and sew the linen from metric panels. The seam around each armhole
is shared topology. Warp runs along the arm, the collar is cut on the bias.
"""
import bpy, math, os, sys
import numpy as np
from math import pi, cos, sin, exp, atan2, sqrt
from mathutils import Vector as V
import humankit as hk
import base as B
from base import ease,at
import assets, supplied

CHEQUER=.025
BUTTONS=3
COLUMNS=80
TWO=pi*2

def rgb(s):
    return tuple(((int(s[n:n+2],16)/255+.055)/1.055)**2.4 for n in (0,2,4))

def plain(label,col,rough=.6,metal=0):
    mat=bpy.data.materials.new('CHECK_'+label)
    mat.use_nodes=True
    p=hk._principled(mat)
    p.inputs['Base Color'].default_value=(*rgb(col),1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return mat

def geometry(label,collection,verts,faces,mats,uv=None):
    m=bpy.data.meshes.new('CHECK_'+label)
    m.from_pydata(verts,[],faces)
    for mat in mats:m.materials.append(mat)
    m.update()
    m.polygons.foreach_set('use_smooth',np.ones(len(faces),np.bool_))
    if uv is not None:
        attr=m.uv_layers.new(name="CHECK_warp")
        attr.data.foreach_set("uv",np.asarray(uv,np.float32).ravel())
    ob=bpy.data.objects.new(m.name,m)
    collection.objects.link(ob)
    return ob

def armature(ob,a,weights,level=0):
    ob.parent=a
    gr={}
    for i,w in enumerate(weights):
        for name,val in w.items():
            if val<.0001:continue
            if name not in gr:gr[name]=ob.vertex_groups.new(name=name)
            gr[name].add([i],float(val),'REPLACE')
    md=ob.modifiers.new('CHECK_fitting','ARMATURE')
    md.object=a
    md.use_deform_preserve_volume=True
    if level:
        md=ob.modifiers.new('CHECK_pressed','SUBSURF')
        md.levels=level
        md.render_levels=level
    return ob

def retone(nt,inp,source,colors):
    shade=nt.nodes.new('ShaderNodeValToRGB')
    ramp=shade.color_ramp
    ramp.elements.remove(ramp.elements[1])
    for i,(p,hue) in enumerate(colors):
        elt=ramp.elements.new(p) if i else ramp.elements[0]
        elt.position=p
        elt.color=(*rgb(hue),1)
    nt.links.new(source,shade.inputs[0])
    nt.links.new(shade.outputs[0],inp)
    return shade

def linen():
    mat=plain('Shirt_base','E3D3A8',.76)
    nt=mat.node_tree
    p=hk._principled(mat)
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    waves=[]
    for axis in ('X',) if B.STATE=='C' else ('X','Y'):
        w=nt.nodes.new('ShaderNodeTexWave')
        w.bands_direction=axis
        w.inputs['Scale'].default_value=.31416/(.014 if B.STATE=='C' else 2*CHEQUER)
        nt.links.new(uv,w.inputs[0])
        waves.append(w.outputs[0])
    if len(waves)>1:
        add=nt.nodes.new('ShaderNodeMixRGB')
        nt.links.new(waves[0],add.inputs[1])
        nt.links.new(waves[1],add.inputs[2])
        retone(nt,p.inputs['Base Color'],add.outputs[0],[(.2,'A87A45'),(.3,'C79A55'),(.7,'C79A55'),(.8,'E6D3A8')])
    else:
        retone(nt,p.inputs['Base Color'],waves[0],[(.045,'B89A6A'),(.075,'E3D3A8'),(.23,'E3D3A8'),(.28,'D5BD93'),(.32,'E3D3A8')])
    p.inputs['Sheen Weight'].default_value=.22
    hk._cloth_patch(mat,.0006,.32)
    return mat

def gingham(name):
    # 18 yarn squares across the supplied patch. A 45 cm repeat on the cut.
    mat=assets.pbr('CHECK_Gingham',name,mapping='uv',repeat=1/(18*CHEQUER),per_object=False,
             break_tiling=0,variation=.08,metallic=0,bump_strength=.32,relief_mm=.38)
    nt=mat.node_tree
    p=hk._principled(mat)
    inp=p.inputs['Base Color']
    retone(nt,inp,inp.links[0].from_socket,[(.0,'7C5331'),(.059,'A87A45'),(.235,'C79A55'),(.76,'E6D3A8'),(1,'F2E4BD')])
    p.inputs['Sheen Weight'].default_value=.19
    p.inputs['Specular IOR Level'].default_value=.34
    return mat

# Rest cross sections at the cloth, in XYZ metres. Front and back have different fullness.
ROWS=[(.894,.224,-.173,.131),(.948,.218,-.178,.136),(1.021,.205,-.176,.126),
      (1.131,.173,-.163,.091),(1.217,.164,-.159,.081),(1.308,.177,-.17,.099),
      (1.363,.194,-.176,.103),(1.427,.207,-.152,.104),(1.477,.223,-.133,.094),
      (1.51,.23,-.114,.089),(1.531,.199,-.108,.075),(1.546,.153,-.1,.066),
      (1.555,.084,-.096,.048)]
def wblend(a,b,u):
    return {k:(1-u)*a.get(k,0)+u*b.get(k,0) for k in a.keys()|b.keys()}

def body_w(v):
    x,y,z=v
    d=abs(x)
    side='.L' if x>0 else '.R'
    leg=ease(1.064-z,.008,.196)*(.33+.35*ease(d,.027,.18))
    group=wblend({'root':1.},{'upperleg01'+side:.78,'upperleg02'+side:.22},leg)
    for name,lo,hi in [('spine05',.988,1.09),('spine04',1.048,1.175),('spine03',1.129,1.24),
                       ('spine02',1.195,1.294),('spine01',1.278,1.409)]:
        group=wblend(group,{name:1},ease(z,lo,hi))
    group=wblend(group,{'clavicle'+side:.64,'shoulder01'+side:.36},ease(d,.057,.209)*ease(z,1.3,1.512))
    return wblend(group,{'upperarm01'+side:1},.44*ease(d,.14,.242)*ease(z,1.307,1.44))

def pos(h,a,side=0):
    xrad,front,back=at(ROWS,h)
    sa,ca=sin(a),cos(a)
    t=ease(h,1.354,1.557)
    hem=1-ease(h,.90,1.13)
    f=.003*sin(a*4.26-7*h)*sin(3*a)+.0022*sin(18*a+sin(9*h+a))
    f+=.0049*sin(12*a+2.1*sin(5*h+2*a)+a)*ease(1.44-h,.01,.28)
    f+=.0042*sin(21*a+cos(h*9))*hem
    f+=.0031*sin(44*h+3*sin(2*a)+a*2+1.8*cos(5*a-h*5))*ease(1.45-h,0,.45)
    f+=.0016*sin(a*38+5*sin(5*h+a))*(1-ease(h,1.3,1.52))
    f+=.0025*sin(h*77+4*a+sin(h*28+6*a))*abs(sa)**4
    # Let two broad panels relax between the underarm pull and the
    # fastening. Preserve the compression near the elbow and loose hem.
    f*=1-.51*max(0.,ca)*ease(h,1.006,1.178)*(1-ease(h,1.37,1.46))
    # Several shorter buckles terminate at a dart. Let their crests
    # die in the panel. Stretched front from shoulder to opposite hip.
    def crease(mid,slope,start,end,w,amp):
        b=atan2(sa,ca)
        d=(h-mid-slope*b-.007*sin(7*b+2.9*h))/w
        return amp*exp(-d*d)*(1.4*exp(-.95*(d+.61)**2)-.73)*ease(b,start,start+.23)*(1-ease(b,end-.26,end))
    f+=crease(1.156,.117,-.42,1.64,.018,.019)
    f+=crease(1.063,.097,.08,1.71,.02,.017)
    f+=crease(1.034,-.052,-1.8,-.21,.028,.019)
    f+=crease(1.11,-.072,-1.8,-.1,.032,.024)
    f+=crease(1.219,-.085,-1.38,.06,.016,.013)
    f+=crease(1.304,.131,.12,1.32,.019,.014)
    f+=crease(1.321,-.15,-1.5,-.14,.019,.025)
    f+=crease(1.32,-.097,-1.6,.12,.015,.011)
    f+=.0042*sin(20*a+2.9*sin(h*8-1.4*a))*(1-ease(h,1.002,1.216))
    f*=1-.38*t
    x=(xrad+f)*sa*(1+.124*ca**2)
    y=(back+front)/2-((back-front)/2+f)*ca*(1+.185*sa**2)
    z=h+hem*(.013*sin(a+.19)+.007*cos(a*5+.8)+.006*sin(3*a-.7))
    z-=t*(.068*max(0,ca)**4+.012*sa**4)
    z+=.01*t*max(0,-ca)**3
    z+=.004*sin(4*a+9*h)*(1-t)
    gap=ease(h,1.393,1.555)*(.039+.004*sin(2*a+23*h))
    x+=side*gap*max(ca,0)**4
    y-=gap*.37*max(ca,0)**5
    return V((x,y,z))

def henley(a,P,coll):
    import region_check_tailor as tailor
    import region_check_folds as folds
    cap={}
    seams=[]
    work=(B.STATE=='C')
    textile=linen() if work else supplied.take('CHECK',gingham,linen)
    corozo=plain('Corozo','B09A70' if work else '896644',.31)
    thread=plain('Topstitch','D3BE95' if work else 'B59668')
    v=[];faces=[];uv=[];wg=[];slot=[]
    def vert(p,w=None):
        v.append(p)
        wg.append(w if w is not None else body_w(p))
        return len(v)-1
    def face(t,c,mat=0):
        faces.append(tuple(t));uv.extend(c);slot.append(mat)
    def quad(va,vb,vc,vd,x,y,X,Y,flip=False,mat=0):
        t=[va,vb,vc,vd];c=[(x,y),(X,y),(X,Y),(x,Y)]
        face(t[::-1] if flip else t,c[::-1] if flip else c,mat)
    heights=[.893,.898,.904,.909]+[.92+.012*i for i in range(50)]+[1.518,1.528,1.535,1.542,1.547,1.551,1.555]
    n=COLUMNS
    lo=38;hi=56;half=9
    rows={}
    for j,h in enumerate(heights):
        for i in range(n+1):
            if i==n and h<1.395:
                rows[j,i]=rows[j,0]
                continue
            if lo<j<hi and abs(i%(n//2)-n//4)<half:continue
            ang=i*TWO/n
            p=pos(h,ang,1 if i<n//2 else -1)
            if j in (0,2):
                p+=V((sin(ang),-cos(ang),0))*(.002 if j==0 else -.002)
            rows[j,i]=vert(p)
    def u(i):
        return .164*i*TWO/n+.007*sin(2*i*TWO/n)
    # At the neck the fabric has been cut away, not gathered. Continue
    # warp threads from the waist straight up over the chest and turn
    # them at the point where the seam passes the top of the shoulder.
    def panel(i,j,d):
        h=heights[j];theta=i*TWO/n
        ang=atan2(sin(theta),abs(cos(theta)))
        isback=cos(theta)<-.0001
        p=v[rows[j,i]]
        full=ease(h,1.235,1.488)
        U=u(i)+d
        H=h
        if full>0:
            frac=abs(sin(theta))
            scale=.99+.127*frac**2+.062*frac**6
            x=(p.x+(.004 if p.x>0 else -.004)*frac**4)*scale
            if isback:x=-x+(u(n//2)+d)
            add=0 if isback else .009*ease(p.y,-.173,-.094)
            H1=p.z+add+ease(h,1.475,1.573)*(.058-.029*max(0,cos(theta))**3)
            # A softened fold running into the collar band.
            H1+=.003*cos(theta*4+2*h)+.002*sin(theta*11-9*h)
            U+=(x-U)*full
            H+=(H1-H)*full
        return U,H
    for j,h in enumerate(heights[:-1]):
        for i in range(n):
            if lo<=j<hi and abs((i+.5)%(n//2)-n//4)<half:continue
            d=0 if i<n//2 else -u(n)
            face([rows[j,i],rows[j,i+1],rows[j+1,i+1],rows[j+1,i]],
                 [panel(i,j,d),panel(i+1,j,d),panel(i+1,j+1,d),panel(i,j+1,d)])
    # Curved band at neck. Rolled top edge and a little break at the front.
    prev=[rows[len(heights)-1,i] for i in range(n+1)]
    start=prev
    collar=[]
    for h,r in [(.003,.002),(.009,.001),(.019,.003),(.022,.004),(.025,.003),(.026,0),(.022,-.002)]:
        nex=[]
        for i,b in enumerate(start):
            ang=i*TWO/n
            rscale=.42 if work else .69
            flare=max(0,cos(ang))**3
            fold=(.003*sin(7*ang+1.7)+.0022*sin(11*ang))*ease(h,0,.022)
            corner=1-ease(abs(atan2(sin(ang),cos(ang))),0,.32)
            radius=.76*r+fold+.005*(.62+flare)*ease(h,0,.023)
            radius-=corner*(.001+.002*ease(h,0,.023))
            p=v[b]+V((radius*sin(ang),-radius*cos(ang),h*rscale*(1-.35*flare)+.0018*sin(5*ang)))
            p.z+=.004*sin(3*ang+.6)*ease(h,0,.025)
            p.x+=h*.17*max(0,cos(ang))**4*(1 if i<n//2 else -1)
            p.z-=corner*h*.42
            nex.append(vert(p))
        for i in range(n):
            quad(prev[i],prev[i+1],nex[i+1],nex[i],.521*i/n,h,.521*(i+1)/n,h+.003)
        collar.append(nex)
        prev=nex
    seams.append((collar[2],False,0))
    # Each rectangular armhole is sewn directly to its sleeve cap.
    for S,sg in [('L',1),('R',-1)]:
        c=n//4 if sg==1 else 3*n//4
        idx=[(lo,t) for t in range(-half,half)]+[(j,half) for j in range(lo,hi)]
        idx+=[(hi,t) for t in range(half,-half,-1)]+[(j,-half) for j in range(hi,lo,-1)]
        base=[rows[j,c+sg*d] for j,d in idx]
        cap.update({i:.81 for i in base})
        prev=base
        pa=V((sg*.197,-.021,1.462))
        along=V((sg*.171,.002,-.196)).normalized()
        up=V((sg*.196,0,.171)).normalized()
        m=len(idx)
        last=0
        cuff=[(.169,.072),(.172,.073),(.174,.072),(.176,.065)] if work else [
            (.161,.074),(.164,.074),(.166,.078),(.166,.081),(.163,.085),(.158,.086),
            (.15,.084),(.14,.085),(.133,.087),(.13,.086),(.13,.081)]
        for k,(d,r) in enumerate([(.007,.108),(.018,.105),(.032,.102),(.047,.096),(.062,.091),
                    (.076,.088),(.087,.086),(.1,.082),(.114,.08),(.13,.077),(.141,.075),(.156,.074)]+cuff):
            nex=[]
            for i,q in enumerate(base):
                ang=i*TWO/m-pi*.25
                normal=V((0,sin(ang),0))-up*cos(ang)
                offset=(.004*sin(3*ang+sg)+.004*sin(ang*2+sg*.3))*ease(d,.1,.16)
                wave=.0031*sin(8*ang+.7*sin(d*35)+sg)+.002*sin(11*ang+12*d)
                wave+=.0035*sin(65*d+2*ang+1.3*sin(4*ang))*sin(ang)**2
                wave+=.0063*sin(75*d+4*ang+sin(5*ang+sg))*ease(.154-d,0,.049)*ease(d,.002,.039)
                wave+=.0036*sin(4*ang+2.1*sg+14*d)+.0021*sin(17*ang+sg+22*d)
                offset+=.005*sin(ang+sg)*ease(d,.086,.16)*sg
                sleeve_ease=ease(d,0,.11)
                shrink=.011*sleeve_ease+.004*(1-sleeve_ease)
                offset+=sg*.005*ease(d,.08,.16)
                goal=pa+along*(d+offset)+normal*(r+wave-shrink)+V((0,-.002,-.006*ease(d,0,.152)))
                if not work and k>16:
                    goal+=along*(.003*sin(5*ang+sg)+.004*sg*(1-ease(d,.13,.14)))
                t=ease(k,-1,6)
                p=v[q].lerp(goal,t)
                w=wblend(wg[q],{'upperarm01.'+S:1},ease(k,-2,6))
                w=wblend(w,{'upperarm02.'+S:1},.76*ease(d,.06,.165))
                nex.append(vert(p,w))
                if k<6:cap[nex[-1]]=.83-.066*k
            for i in range(m):
                b=(i+1)%m
                quad(prev[i],prev[b],nex[b],nex[i],i*.545/m,last,(i+1)*.545/m,d,flip=sg<0)
            if k==(12 if work else 18):seams.append((nex,True,.0001))
            if k==2:seams.append((nex,True,.0002))
            prev=nex;last=d
    tailor.blend_cap(v,wg,faces,cap)
    # Lapped facings and three open buttons.
    buttons=[];holes=[]
    for sg in (-1,1):
        prev=None
        last=0
        facing=[]
        for j in range(38,len(heights)):
            h=heights[j]
            p=v[rows[j,0 if sg==1 else n]]
            nex=[]
            for dx,dy in [(-.003,-.001),(-.003,-.005),(.001,-.006),(.013,-.006),(.017,-.005),(.019,0)]:
                tail=ease(h,1.526,1.555)
                base_turn=ease(h,1.375,1.394)
                q=p+V((dx*sg*(1-.24*tail),(.38+.36*base_turn)*dy+.00049*sin(31*h)+(.0011 if sg==-1 else 0),.0045*tail))
                nex.append(vert(q))
            if prev:
                for i in range(5):
                    quad(prev[i],prev[i+1],nex[i+1],nex[i],i*.004,last,(i+1)*.004,h,flip=sg==-1)
            facing.append(nex)
            prev=nex;last=h
        seams.append(([indices[2] for indices in facing],False,0))
        seams.append(([indices[3] for indices in facing],False,0))
        seams.append((facing[0][1:5],False,.0011))
        for k in (3,8,13):
            left=facing[k][2];right=facing[k][3]
            p=v[left].lerp(v[right],.59)
            w=wblend(wg[left],wg[right],.59)
            y=(v[facing[k+1][3]]-v[facing[k-1][3]]).normalized()
            out=V((1,0,0)).cross(y).normalized()
            x=y.cross(out).normalized()
            (buttons if sg==1 else holes).append((p,x,y,out,w))
    for j,(p,x,y,out,w) in enumerate(buttons[:BUTTONS]):
        prev=[]
        for rr,d in [(.002,.0005),(.005,.001),(.0053,.0024),(.005,.0033),(.004,.0038),(.0036,.0027),(.001,.0026),(.0001,.0028)]:
            ring=[vert(p+out*d+x*(rr*cos(i*pi/8))+y*(rr*sin(i*pi/8)),w) for i in range(16)]
            if prev:
                for i in range(16):
                    b=(i+1)%16
                    quad(prev[i],prev[b],ring[b],ring[i],0,0,1,1,False,1)
            prev=ring
    folds.cloth(v,wg,faces,uv,slot)
    ob=geometry('WorkHenley' if work else 'SupperHenley',coll,v,faces,[textile,corozo,thread],uv)
    ob.data.polygons.foreach_set('material_index',np.asarray(slot,np.int32))
    armature(ob,a,wg,1)
    tailor.finish(ob)
    stitching=tailor.trim(a,coll,ob,v,wg,thread,seams,buttons,holes)
    base=ob.shape_key_add(name='Basis')
    for s,new in enumerate(['Breeze','Turn','Drop']):
        key=ob.shape_key_add(name=new)
        key.slider_min=-1
        for i,p in enumerate(v):
            x,y,z=p
            w=1-ease(z,.89,1.195)
            if w<=0:continue
            ang=atan2(x,-y-.024)
            dv=(V((.011*sin(ang*2+.2)-.007,-.007*cos(ang*5),.005*sin(ang*4))),
                V((-(y+.02)*.126+.012,x*.116-.004,.011*sin(3*ang))),
                V((0,-.043*max(cos(ang),0),-.017*cos(ang))))[s]
            if s==2 and work:
                front=ease(cos(ang),-.28,.74)
                dv+=V((.022*sin(ang)*front,-.019*front-.037*max(0,-cos(ang)),.060*front))
            key.data[i].co+=dv*w
        for f,g in B.frames():
            if s==0: val=at([(137,.0),(191,.5),(221,-.24),(236,.11),(254,.63),(277,-.4),(304,.22),
                (336,-.18),(385,.5),(431,-.45),(468,.53),(491,.07),(513,-.38),(542,.54),(588,-.34),
                (640,.47),(685,-.38),(725,.49)],g)[0]
            if s==1: val=at([(237,0),(269,.16),(282,-.18),(339,0),(431,0),(459,.21),(477,.37),(486,.07),
                (498,-.95),(506,-.68),(514,.31),(524,-.14),(537,.14),(558,0)],g)[0]
            if s==2: val=ease(g,190,220) if work else 0
            key.value=val;key.keyframe_insert('value',frame=f)
    # Cotton bunches diagonally under either arm as the shoulders rise.
    # Each set of local pressure folds dies out before reaching a seam.
    for sign,spec in [(-1,[(137,.39),(186,.46),(201,.72),(214,.12),(222,.43),(235,.51),(237,.28),
               (264,.31),(270,.95),(277,.55),(309,.18),(389,.33),(462,.48),(482,.19),
               (493,.32),(507,1),(520,.91),(543,.52),(558,.17),(573,.35)]),
            (1,[(137,.81),(186,.72),(203,.53),(209,.37),(214,.55),(226,.73),(236,.63),(237,.18),
               (263,.39),(273,.12),(340,.21),(390,.32),(446,.23),(464,.61),(477,.84),
               (493,.63),(501,.28),(518,.61),(531,.81),(549,.32),(573,.14)])]:
        sk=ob.shape_key_add(name='Lift'+str(sign),from_mix=False)
        for idx,p in enumerate(v):
            x,y,z=p
            if sign*x<.018 or abs(x)>.18 or z>1.41 or z<1.026:continue
            t=ease(abs(x),.019,.085)*(1-ease(abs(x),.142,.18))
            t*=ease(z,1.03,1.17)*(1-ease(z,1.265,1.39))
            u=z-.68*abs(x)
            w=.0095*sin(81*u+1.7*sin(27*x))+.0041*sin(117*u+31*x+5*y)
            sk.data[idx].co+=V((.38*w*sign,w*(-1 if y<0 else .57),.014+.16*w))*t
        for f,g in B.frames():
            sk.value=at(spec,g)[0]
            sk.keyframe_insert('value',frame=f)
    if not work and B.SID=='S4':
        lift_cuff(ob,stitching)
    # Keep shoulders and exposed neck. Cull only the skin beneath opaque cloth.
    b=P['body']
    # Retract hidden deltoids under the collar. Maintain continuous skin
    # between the base of the neck and the neckline even when twisting.
    tuck=b.shape_key_add(name='CHECK_collar_clearance',from_mix=False)
    for pt in tuck.data:
        x,y,z=pt.co
        weight=ease(abs(x),.046,.094)*ease(z,1.483,1.536)*(1-ease(z,1.565,1.603))
        pt.co.y+=.03*ease(abs(x),.046,.099)*ease(z,1.278,1.345)*(1-ease(z,1.48,1.542))*(1-ease(y,-.055,.04))
        pt.co.z-=.034*weight
        pt.co.x-=.008*weight*(1 if x>0 else -1)
    folds.throat(tuck)
    tuck.value=1
    gr=b.vertex_groups.new(name='CHECK_covered')
    mask=[]
    for vp in b.data.vertices:
        x,y,z=vp.co; x=abs(x)
        if (.155<z<1.564 and x<(.2 if z>1.112 else .325) and (z<1.354 or x>(.073+.039*ease(z,1.455,1.538)) or y>-.045 and z<1.48)) or (.17<x and 1.29<z<1.576 and (.657*(x-.197)-.753*(z-1.462))<.105):
            mask.append(vp.index)
    gr.add(mask,1,'REPLACE')
    md=b.modifiers.new('CHECK_inside','MASK');md.vertex_group=gr.name;md.invert_vertex_group=True
    b.modifiers.move(len(b.modifiers)-1,len(b.modifiers)-2)
    return ob
def settle_hem(ob,trousers):
    # Keep the lower panel outside the moving trousers in a deep hinge.
    # The first solve spreads pressure through neighbouring cloth, the
    # second holds a narrow clearance before the final subdivision.
    z=hk._np_co(ob.data)[:,2]
    mask=ob.data.attributes.new('CHECK_skirt','FLOAT','POINT')
    mask.data.foreach_set('value',np.float32([1-ease(h,1.045,1.132) for h in z]))
    nt=bpy.data.node_groups.new('CHECK_Hem_contact','GeometryNodeTree')
    nt.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    nt.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    L=nt.links.new
    def node(kind,**kw):
        obj=nt.nodes.new(kind)
        for k,v in kw.items():setattr(obj,k,v)
        return obj
    def calc(op,*args,vector=False):
        nd=node('ShaderNodeVectorMath' if vector else 'ShaderNodeMath',operation=op)
        for i,val in enumerate(args):
            ip=nd.inputs['Scale' if op=='SCALE' and i==1 else i]
            if isinstance(val,(float,int)):ip.default_value=val
            else:L(val,ip)
        return nd.outputs[1 if op=='DOT_PRODUCT' else 0]
    info=node('GeometryNodeObjectInfo',transform_space='RELATIVE')
    info.inputs['Object'].default_value=trousers
    nearest=node('GeometryNodeProximity')
    L(info.outputs['Geometry'],nearest.inputs['Geometry'])
    nrm=node('GeometryNodeSampleNearestSurface',data_type='FLOAT_VECTOR')
    L(info.outputs['Geometry'],nrm.inputs['Mesh'])
    L(node('GeometryNodeInputNormal').outputs[0],nrm.inputs['Value'])
    pos=node('GeometryNodeInputPosition').outputs[0]
    delta=calc('SUBTRACT',pos,nearest.outputs['Position'],vector=True)
    distance=calc('DOT_PRODUCT',delta,nrm.outputs[0],vector=True)
    weight=node('GeometryNodeInputNamedAttribute',data_type='FLOAT')
    weight.inputs['Name'].default_value=mask.name
    cloth=node('NodeGroupInput').outputs[0]
    for iterations,d in [(4,.012),(1,.007)]:
        amount=calc('MULTIPLY',weight.outputs[0],calc('MAXIMUM',0,calc('SUBTRACT',d,distance)))
        amount=calc('MULTIPLY',amount,calc('LESS_THAN',nearest.outputs['Distance'],.115))
        dv=calc('SCALE',nrm.outputs[0],amount,vector=True)
        blur=node('GeometryNodeBlurAttribute',data_type='FLOAT_VECTOR')
        L(dv,blur.inputs['Value'])
        blur.inputs['Iterations'].default_value=iterations
        sp=node('GeometryNodeSetPosition')
        L(cloth,sp.inputs[0]);L(blur.outputs[0],sp.inputs['Offset'])
        cloth=sp.outputs[0]
    L(cloth,node('NodeGroupOutput').inputs[0])
    md=ob.modifiers.new('CHECK_Contact_with_thighs','NODES')
    md.node_group=nt
    ob.modifiers.move(len(ob.modifiers)-1,len(ob.modifiers)-2)


def lift_cuff(shirt,stitching):
    # During the anticipation for the clink the rolled sleeve rides up
    # inside the crooked elbow. Keep its topstitch attached.
    axis=V((-.171,.002,-.196)).normalized()
    origin=V((-.197,-.021,1.462))
    for part in (shirt,stitching):
        if not part.data.shape_keys:part.shape_key_add(name='Basis')
        sk=part.shape_key_add(name='CHECK_Bunched',from_mix=False)
        for v in sk.data:
            p=v.co-origin
            h=p.dot(axis)
            if p.x>-.03 or h<.052 or p.y>0:continue
            dist=abs(p.dot(V((-.196,0,.171)).normalized()))
            mask=ease(-p.y,.014,.059)*(1-ease(dist,.033,.07))
            mask*=ease(h,.063,.15)
            v.co+=(-axis*.023+V((0,.005+.0027*sin(175*h+dist*41),0)))*mask
        for f,g in B.frames():
            sk.value=at([(252,0),(259,.13),(263,.72),(264,1),(265,.9),(267,.25),(272,0)],g)[0]
            sk.keyframe_insert('value',frame=f)
