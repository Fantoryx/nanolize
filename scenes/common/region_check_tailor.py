"""Felled seams, topstitching, button thread and buttonholes on the shirts."""
from math import sin,cos,exp,pi
import numpy as np
from mathutils import Vector as V
import humankit as hk
from region_check_cloth import geometry,armature,wblend,rgb,plain
from region_check_skin import blend,noise,mathnode,rest

STITCH_SEED=3604
STITCH_PITCH=.0035
YARN_RADIUS=.00034

def blend_cap(coords,weights,faces,cap):
    # The set-in sleeve eases into a curved seam round the deltoid. Diffuse
    # the ease into both panels. Average weights too, to avoid a hard hinge.
    neighbours={i:set() for i in cap}
    for poly in faces:
        for j,i in enumerate(poly):
            if i in cap:neighbours[i].update((poly[j-1],poly[(j+1)%len(poly)]))
    for _ in range(5):
        changes={}
        for i,amount in cap.items():
            s=sorted(neighbours[i])
            if not s:continue
            mean=sum((coords[k] for k in s),V())/len(s)
            ave={}
            for k in s:
                for name,w in weights[k].items():ave[name]=ave.get(name,0)+w/len(s)
            changes[i]=(coords[i].lerp(mean,amount),wblend(weights[i],ave,amount))
        for i,(p,w) in changes.items():coords[i]=p;weights[i]=w

def finish(o):
    # In the gingham, broken slubs and faded ridges cross individual checks.
    o.add_rest_position_attribute=True
    mat=o.data.materials[0]
    nt=mat.node_tree
    p=hk._principled(mat)
    uv=rest(nt)
    coarse=noise(nt,uv,34,5)
    fibre=noise(nt,uv,524,2)
    uneven=mathnode(nt,'MULTIPLY_ADD',coarse,.51,.769)
    grid=mathnode(nt,'MULTIPLY_ADD',fibre,.54,.742)
    col=p.inputs['Base Color']
    c=blend(nt,'MULTIPLY',1,col.links[0].from_socket,uneven)
    c=blend(nt,'MULTIPLY',1,c,grid)
    faded=mathnode(nt,'MULTIPLY_ADD',coarse,.34,-.082)
    c=blend(nt,'MIX',faded,c,rgb('D5C198'))
    nt.links.new(c,col)
    # Fine hemp ends and the broken nap at the neck and sleeves.
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.00053
    b.inputs['Strength'].default_value=.39
    nt.links.new(fibre,b.inputs['Height'])
    if p.inputs['Normal'].links:
        nt.links.new(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    nt.links.new(b.outputs['Normal'],p.inputs['Normal'])

def trim(a,coll,o,coords,wg,thread,paths,buttons,holes):
    vv=[];weights=[];ff=[];slots=[]
    m=o.data
    rng=np.random.default_rng(STITCH_SEED)
    def pt(p,w):
        vv.append(p);weights.append(w)
        return len(vv)-1
    def join(first,last,slot):
        for i in range(len(first)):
            ff.append((first[i-1],first[i],last[i],last[i-1]))
            slots.append(slot)
    def whisker(center,u,v,length,r,w,slot=0):
        # Diamond-section cotton, bury both ends of each stitch.
        x,y=u.normalized(),v.normalized()
        up=x.cross(y).normalized()
        a0=pt(center-x*length*.5-up*.00021,w)
        a1=pt(center+x*length*.5-up*.00021,w)
        ring=[pt(center+r*d,w) for d in (y,up,-y,-up)]
        for i in range(4):
            ff.extend([(ring[i-1],ring[i],a0),(ring[i],ring[i-1],a1)])
            slots.extend([slot,slot])
    def dot(center,x,y,w,r):
        loop=[pt(center+r*(cos(j*pi/5)*x+sin(j*pi/5)*y),w) for j in range(10)]
        ff.append(loop);slots.append(1)
    # Appear on the limit surface of the subdivided panels.
    adj={}
    for e in m.edges:
        i,j=e.vertices
        adj.setdefault(i,[]).append(j);adj.setdefault(j,[]).append(i)
    def limit(i):
        n=adj[i]
        p=coords[i].lerp(sum((coords[k] for k in n),V())/len(n),.54)
        w={}
        for k in n:
            for name,value in wg[k].items():w[name]=w.get(name,0)+value/len(n)
        return p,wblend(wg[i],w,.54),V(m.vertices[i].normal)
    for path,loop,off in paths:
        data=list(map(limit,path))
        if loop:data.append(data[0])
        l0=0.
        for (p0,w0,n0),(p1,w1,n1) in zip(data,data[1:]):
            d=p1-p0
            l=d.length
            if l<.00002:continue
            while l0<l:
                t=l0/l
                up=n0.lerp(n1,t).normalized()
                y=up.cross(d).normalized()
                p=p0.lerp(p1,t)+up*.00036+y*(off+rng.normal(0,.00009))
                whisker(p,d,y,.0029+rng.normal(0,.00018),YARN_RADIUS,wblend(w0,w1,t))
                l0+=STITCH_PITCH+rng.normal(0,.00008)
            l0-=l
    for c,x,y,out,w in buttons:
        center=c+out*.00331
        for i in [-1,1]:
            attach=center+x*(i*.00153)
            dot(attach,x,y,w,.00087)
            whisker(attach+y*.00014,x,y,.0022,.00032,w)
        whisker(center+out*.00042,x,y,.0038,.00037,w)
        whisker(center+out*.0005+y*.00038,x,y,.0038,.00032,w)
    for c,x,y,out,w in holes:
        # A narrow slit in a worked surround.
        p=c+out*.00041
        whisker(p,y,-x,.013,.00091,w,1)
        for i in range(-8,9):
            offset=.0063*i/8
            for sg in (-1,1):
                loc=p+y*offset+x*(.00108*sg)
                whisker(loc,x,y,.00149,.00037,w)
    ob=geometry('Topstitch',coll,vv,ff,[thread,plain('Thread_holes','50351F')])
    ob.data.polygons.foreach_set('material_index',np.asarray(slots,np.int32))
    armature(ob,a,weights)
    return ob
