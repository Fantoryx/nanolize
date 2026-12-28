"""Short creases at the underarm and the button stand.

Refine only the sleeve fronts and pulled panels. The folds are cut on the
unposed shirt, after the armhole is sewn but before stitching, skinning
and the larger shoulder / hem actions. All coordinates below are mm.
"""
import numpy as np
from mathutils import Vector
from region_check_cloth import wblend

def ramp(a,b,v):
    q=np.clip((v-a)/(b-a),0,1)
    return q*q*(3-2*q)

def dart(x,h,start,end,width,depth,bend=0,twist=0.):
    dx=end[0]-start[0]
    dh=end[1]-start[1]
    span=np.hypot(dx,dh)
    u=(x-start[0])/span
    v=(h-start[1])/span
    t=np.clip((u*dx+v*dh)/span,0.,1.)
    mask=4*t*(1.-t)
    z=(dx*v-dh*u-bend*mask)/(width*(.38+.62*mask))
    # Narrow trough with a rolled lip on one edge. The other side
    # is in tension so the falloff is shallower there.
    ridge=np.exp(-(.71*(z+1.37+twist*t))**2)
    return depth*mask**1.26*(.66*ridge-np.exp(-(z*1.17)**2))

def cloth(v,w,faces,uv,slots):
    q=np.asarray(v)*1000.
    # One extra row in both directions in the areas of compression.
    pts=q[np.array(faces[:])].mean(axis=1)
    x,y,h=pts.T
    take=(y < -59)&(h<1498)&(h>1176)&(abs(x)>17)
    take|=(abs(x)>184)&(abs(x)<292)&(h>1305)&(h<1543)&(y<-20)
    # Avoid splitting the inside of the cuff and the button stand.
    take&=((abs(x)<187)|((abs(x)-197)*.657-(h-1462)*.753<114))
    take&=(h<1466)&(h>1222)&(abs(x)>24)&(y<-60)
    take&=np.array(slots)==0
    sub={}
    def mid(i,j):
        key=(min(i,j),max(i,j))
        if key not in sub:
            sub[key]=len(v)
            v.append((v[i]+v[j])*.5)
            w.append(wblend(w[i],w[j],.5))
        return sub[key]
    for i in np.flatnonzero(take):
        p=faces[i]
        for j in range(4):mid(p[j-1],p[j])
    tex=np.asarray(uv).reshape(-1,4,2)
    UV=[];polys=[];materials=[]
    for n,(p,t,mt) in enumerate(zip(faces,tex,slots)):
        if take[n]:
            centre=mid(p[0],p[2])
            v[centre]=sum((v[i] for i in p),Vector())*.25
            w[centre]=wblend(wblend(w[p[0]],w[p[1]],.5),wblend(w[p[2]],w[p[3]],.5),.5)
            tc=t.mean(axis=0)
            for j in range(4):
                k=(j+1)%4
                polys.append((p[j],mid(p[j],p[k]),centre,mid(p[j],p[j-1])))
                UV.extend([t[j],(t[j]+t[k])*.5,tc,(t[j-1]+t[j])*.5])
                materials.append(mt)
        else:
            ids=[]
            for j in range(4):
                i,k=p[j-1],p[j]
                m=sub.get((min(i,k),max(i,k)))
                if m is not None:
                    ids.append(m)
                    UV.append((t[j-1]+t[j])*.5)
                ids.append(k)
                UV.append(t[j])
            polys.append(tuple(ids))
            materials.append(mt)
    uv[:]=UV
    slots[:]=materials
    faces[:]=polys
    x,y,z=(np.array(v)*1000).T
    xx=abs(x)
    # Bias pulls sweep up and toward the armhole. The shorter return
    # creases change sign and pinch into the main trough.
    d=np.zeros_like(x)
    for args in [
        ((-222,1371),(-36,1449),9.,10.5,3),
        ((-181,1385),(-92,1448),5.6,-7.7,5),
        ((-170,1382),(-103,1332),7.5,10.6,-7),
        ((-196,1351),(-5,1292),8.8,12.4,7),
        ((-164,1331),(-44,1277),6.1,7.5,-4),
        ((-151,1268),(-52,1282),6.5,8.8,4),
        ((-197,1347),(-123,1214),9.5,9.,-13),
        ((-150,1272),(-78,1177),8.,6.8,-7),
        ((178,1360),(23,1410),8.3,11.,-6),
        ((187,1376),(47,1475),7.7,8.,-12),
        ((161,1369),(105,1446),6.2,6.6,5),
        ((173,1356),(21,1313),10.,12.,11),
        ((176,1357),(73,1264),6.9,8.4,9),
        ((145,1299),(66,1290),7.3,-4.6,8),
        ((179,1318),(86,1190),10.1,8.7,2),
        ((167,1256),(42,1217),6.3,6.1,10),
        ((-6,1366),(-87,1382),5.6,5.4,-2),
        ((9,1374),(86,1370),5.7,6.7,-5),
        ((12,1387),(64,1351),4.6,4.5,-3),
        ((-9,1389),(-51,1345),6.4,4.9,4),
        ((-14,1416),(-88,1436),4.9,5.,3),
        ((14,1422),(82,1457),6.3,5.5,2),
        ((-36,1433),(-51,1481),5.1,-3.6,-4),
        ((-5,1354),(18,1191),7.6,6.1,-9),
        ((-4,1359),(-69,1250),7.,-8.6,8),
        ((9,1346),(91,1240),6.,3.2,3)]:
        d+=dart(x,z,*args)
    d*=ramp(-40,-99,y)*ramp(213,154,xx)*ramp(1486,1456,z)
    # Keep the facing and buttons on their sewing plane.
    d*=ramp(15,32,xx-33*ramp(1390,1487,z))+ramp(1353,1326,z)*ramp(32,12,xx)
    # Elbow-side buckling, from the sewn-in sleeve cap to the turn of the cuff.
    l=(xx-197)*.657-(z-1462)*.753
    a=(xx-197)*.753+(z-1462)*.657
    b=np.zeros_like(x)
    s=np.sign(x)
    for args in [((-49,-70),(141,-8),7,12,12),
                 ((-20,-67),(71,40),8.6,12.,-4),
                 ((-23,-61),(34,68),7.1,-10,8),
                 ((-23,-64),(-6,63),6.,8,-6),
                 ((12,-56),(107,18),4.6,-9.,3),
                 ((118,-70),(118,47),7.,10.,-9.),
                 ((146,-43),(87,34),4.6,6.,6)]:
        b+=dart(l+s*(a*.11+5),a+s*(l*.05-4),*args)
    b*=ramp(-15,-73,y)*ramp(135,192,xx)*ramp(1325,1361,z)*ramp(146,124,l)
    d*=.84
    d+=b
    for i in np.where(abs(d)>.001)[0]:
        v[i]+=Vector((.00032*d[i]*x[i]/183,-.001*d[i],.00021*d[i]))
    print('CHECK tailored panels',int(take.sum()))

def throat(tuck):
    # Sternal notch, two separate cords running to the mastoid, heads
    # of the clavicles and the shallow recess beside the thyroid cartilage.
    xyz=np.empty((len(tuck.data),3),np.float32)
    tuck.data.foreach_get('co',xyz.ravel())
    x,y,h=(xyz*1000.).T
    d=abs(x)
    def gauss(v):
        return np.exp(-v*v)
    notch=6.8*gauss(x/17)*gauss((h-1514)/14)
    side=d-(12+.387*(h-1505))
    cord=(4.8*gauss(side/9)-2*gauss((side-11)/9))*gauss((h-1550)/57)
    collar=4.7*gauss((h-1506-.291*d+1.4*np.sin(x*.1))/6.9)*ramp(2,15,d)
    cartilage=(3.4*gauss(x/10)-1.6*gauss((d-13)/6))*gauss((h-1568)/17)
    xyz[:,1]+=(notch-cord-collar-cartilage)*ramp(-55,-90,y)*ramp(68,50,d)*.001
    tuck.data.foreach_set('co',xyz.ravel())
