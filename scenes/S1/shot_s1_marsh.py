"""Open fronds, reed margin and low floodplain beyond the inhabited islands."""
import math
from random import Random
import numpy as np
import base, bpy
from shot_s1_stone import _read, _write

W=base.WATER_Z


def crowns():
    """Work along each rachis in the existing palm library. Gather the
    leaflets into narrower sprays and let the outer fronds fall unevenly.
    The root collars and all three wind displacements remain in place.
    """
    import sky
    from shot_s1_morning import _value
    from region_palms import RIB_SEGMENTS
    m=bpy.data.materials.get('PALMS_Glaucous pinnae')
    if not m:return
    t=sky._T(m.node_tree,'Date_')
    for n in list(t.nt.nodes):
        if n.type not in ('BSDF_PRINCIPLED','BSDF_TRANSLUCENT'):continue
        if n.type=='BSDF_PRINCIPLED':
            n.inputs['Specular IOR Level'].default_value=.134
            n.inputs['Sheen Weight'].default_value=.049
        t.link(t.vmath('MULTIPLY',_value(n.inputs[0]),(.435,.577,.649)),n.inputs[0])
    # The strips carry low reed cover above the muddy high-water
    # line. Only tint the exposed soil of the offshore bars.
    for key in ('Levee','Far_tilth'):
        m=bpy.data.materials.get('BANKS_'+key)
        if not m:continue
        t=sky._T(m.node_tree,'Reed_mat_')
        bs=next(n for n in t.nt.nodes if n.type=='BSDF_PRINCIPLED')
        x,y,z=t.sep(t.new('ShaderNodeNewGeometry').outputs['Position'])[:3]
        mask=t.math('MULTIPLY',t.ramp(x,213.,261.),t.ramp(z,W+.04,W+.57))
        a=bs.inputs['Base Color']
        gain=t.mix(mask,(1.,1.,1.),(.451,1.03,.786))
        t.link(t.vmath('MULTIPLY',_value(a),gain),a)
    count=0
    for me in bpy.data.meshes:
        if not me.shape_keys or not me.name.startswith('PALMS_Fronds_'):continue
        kind=me.name.split('_')[2]
        if kind not in ('fan','horizon','gap','heart','storm'):continue
        idx=int(me.name.split('_')[3].split('.')[0])
        nr=RIB_SEGMENTS[0 if kind=='horizon' else 2 if idx<3 else 1]
        keys=me.shape_keys.key_blocks
        basis=_read(keys[0].data,'co',3)
        shift=np.zeros_like(basis)
        # At the start of each rachis is the open triangular ring.
        # Its first side is the only quad with this winding whose
        # previous ring is absent. Leaflets have a different section.
        vi=np.empty(len(me.loops),'i')
        me.loops.foreach_get('vertex_index',vi)
        first=np.empty(len(me.polygons),'i')
        me.polygons.foreach_get('loop_start',first)
        a=first[first+3<len(vi)]
        points=vi[a+1]
        ribs=points[(vi[a]==points+2)&(vi[a+2]==points+3)&(vi[a+3]==points+5)]
        starts=ribs[~np.isin(ribs-3,ribs)]
        starts=starts[np.isin(starts+3*(nr-1),ribs)]
        if not len(starts):continue
        for i,(lo,hi) in enumerate(zip(starts,(*starts[1:],len(basis)))):
            xyz=basis[lo:hi]
            center=xyz[:3*(nr+1)].reshape(-1,3,3).mean(axis=1)
            root=center[0]
            outer=center[np.argmax(np.sum(center[:,:2]**2,axis=1)),:2]-root[:2]
            length=np.linalg.norm(outer)
            if length<.44:continue
            ray=outer/length
            lateral=np.array([-ray[1],ray[0]])
            delta=xyz[:,:2]-root[:2]
            progress=np.clip((delta@ray)/length,0,1)
            # Narrow across the rib. Give alternating sprays different
            # reach and droop instead of rounding them to one radius.
            amount=.54+.46*math.sin(i*3.267+idx*1.413)
            reach=-.179+.385*amount
            if kind=='heart':reach*=.61
            change=shift[lo:hi]
            change[:,:2]=(progress*length*reach)[:,None]*ray
            change[:,:2]-=(np.clip(progress*5.,0.,1.)*(delta@lateral)*.375)[:,None]*lateral
            change[:,2]-=(.048+.093*amount)*length*progress**2.2
            count+=1
        for key in keys:
            _write(key.data,'co',_read(key.data,'co',3)+shift)
        _write(me.vertices,'co',basis+shift)
        me.update()
    print('S1 swept fronds',count)


def banks(Spit,shoots,palm,records):
    from shot_s1_reach import Shore
    import region_banks as bank
    r=Random(121070)
    u=r.uniform
    rng=np.random.default_rng(1619)
    # Reeds colonising the northern shallows. The two tongues follow
    # the actual shore and leave a winding, sheltered runnel between.
    fingers=(
        ((216,-44),(224,-47),(225,-52),(222,-66),(221,-77),(219,-85),
         (221,-96),(218,-106),(214,-117),(217,-129),(212,-138),
         (204,-137),(205,-103),(211,-75)),
        ((226,-68),(229,-54),(238,-42),(246,-47),(246,-87),
         (252,-128),(246,-141),(232,-133),(218,-113),(223,-106),
         (225,-96),(223,-86),(225,-78)))
    for i,line in enumerate(fingers):
        patch=Spit(line,False,rng)
        patch.ground('Runnel%d'%i,.64)
        patch.grasses(shoots,r,2.27)
    # Evergreen scrub at gaps between palms. Stay on land, behind
    # the edge used by the flock and below the village windows.
    for tag in ('B','C'):
        soil=Shore('Island_'+tag)
        s=base.ISLANDS[tag]
        for i in range(210):
            y=u(s[0][0]+3.,s[-1][0]-3.)
            a,b=base.island_edges(tag,y)
            x=(a+u(1.,8.)) if r.random()<.78 else b-u(1.,9.)
            for j in range(r.randrange(6,27)):
                X,Y=r.gauss(x,2.4),r.gauss(y,3.7)
                if tag=='B' and X<306.:continue
                if not base.house_clear(X,Y,1.4):continue
                z=soil.z(X,Y)
                if z<W-.02:continue
                sc=u(.61,1.32)
                shoots.plant(r,r.choice(('Shrub','Sedge','Scrub','Shrub')),
                             (X,Y,z-.17),sc*u(1.3,2.34),sc*u(.79,1.87),.07)
    # Low, narrow bars run obliquely across the distant reflections.
    # Endpoints are inside the floodplain and past the boat channel.
    beds=[(107,-575,161,-737,16),(109,-639,84,-777,11),
          (186,-656,215,-784,16),(134,-714,175,-894,23),
          (298,-690,278,-865,14),(317,-797,388,-965,22),
          (386,-622,425,-799,15),(462,-573,539,-819,18),
          (528,-396,578,-667,21),(537,-246,646,-419,16),
          (115,-926,250,-1083,14),(125,-992,358,-1192,29),
          (252,-906,399,-1122,19),(310,-878,477,-1096,13),
          (69,-1216,365,-1334,25),(392,-934,526,-1118,28),
          (343,-1233,553,-1386,32)]
    for i in range(32):
        x=u(550.,1470.)
        y=u(-1290.,99.)
        length=u(114.,469.)
        dx=length*u(-.26,.55)
        beds.append((x,y,max(526.,x+dx),y-length,u(9.,39.)))
    patches=bank.Patch()
    stations=[]
    for j,(x,y,x1,y1,width) in enumerate(beds):
        dx,dy=x1-x,y1-y
        length=math.hypot(dx,dy)
        ox,oy=dy/length,-dx/length
        amplitude=u(.28,1.26)*width
        h=u(.43,.88)
        phase=u(-2.,3.)
        nodes=max(22,round(length/4.8))
        last=None
        for k in range(nodes+1):
            t=k/nodes
            bow=amplitude*math.sin(t*3.88+phase)+width*.23*math.sin(t*11.+.2*phase)
            a,b=x+t*dx+bow*ox,y+t*dy+bow*oy
            w=width*.49*(1.-abs(2*t-1.)**2.6)**.61
            w*=u(.81,1.16)*(.94+.23*math.sin(t*15.+phase)+.19*math.sin(t*7.))
            z=h*(.82+.14*math.cos(t*19.-phase)+u(-.14,.12))
            if k%2==0 and w>3.:stations.append((a,b,j,k/nodes))
            row=[]
            for step in (-1.18,-.95,-.62,0.,.54,.95,1.18):
                d=(w+1.)*step
                f=min(1.,max(0.,(1.-abs(step))*2.9))
                level=z*f-.4*max(0.,(abs(step)-.82)*3.)
                if k==0 or k==nodes:level=-.32
                m=u(.53,1.17)*(.81+.21*math.sin(phase+8.*t+step*.7))
                col=(m*(.088-.058*f),m*(.073+.017*f),m*(.028-.006*f))
                row.append(patches.pt((a+d*ox,b+d*oy,W+level),col))
            if last:patches.strip(last,row)
            last=row
    patches.emit('S1_braided_bars')
    shore=Shore('S1_braided_bars')
    sites=[]
    for a,b,j,s in stations:
        z=shore.z(a,b)
        if z<W+.05:continue
        if j%3==1 and abs(s-.41-.176*math.sin(j))<.134:
            sites.append((a,b,u(7.,14.2)))
        if j<19 or r.random()<.42:
            for k in range(r.randint(3,12)):
                x,y=r.gauss(a,2.67),r.gauss(b,4.7)
                h=shore.z(x,y)
                if h<=W:continue
                shoots.plant(r,r.choice(('Shrub','Swale','Scrub')),(x,y,h-.14),
                             u(1.2,2.69),u(.83,2.09),.065)
    Spit.trees(shore,sites,r,palm,records,1520,.78)
    print('S1 floodplain strips and distant palms',len(beds),len(sites))


def river_lean(palm):
    """The near date on the margin grows out from the thicket, then
    rights itself. Keep the surveyed root, bend the stipe and take
    both generations of fronds and the fruit with the terminal bud."""
    from mathutils import Vector
    stem=palm.objects.get('PALMS_S1_reach_865')
    if not stem:return
    delta=Vector((-1.32,-1.31,-.298))
    stem.data=stem.data.copy()
    stem.data.name='S1_Edge_stipe'
    jump=stem.rotation_euler.to_matrix().inverted()@delta
    for i in range(3):jump[i]/=stem.scale[i]
    for p in stem.data.vertices:
        height=p.co.z*stem.scale.z
        s=min(1.,max(0.,height/6.48))
        p.co+=jump*(s*(1.5-.5*s*s))
    stem.data.update()
    for ob in palm.objects:
        if ob.name.startswith(stem.name+'_Fruit'):
            ob.location+=delta
        if ob.type!='MESH':continue
        me=ob.data
        site=me.attributes.get('PALMS_site')
        if not site:continue
        for j,idx in enumerate(site.data):
            if idx.value!=865:continue
            me.vertices[j].co+=delta
            me.attributes['PALMS_station'].data[j].vector+=delta
            me.update()
