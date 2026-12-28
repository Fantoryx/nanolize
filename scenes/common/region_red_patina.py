"""A shop drawing of surface damage in head coordinates.

One packed three-channel data map for the face. The oxide, wash and polish
are separate, so the finish underneath determines how each cut reflects.
Positions in millimetres from the part drawings, positive v up.
"""
import math
import random
import numpy as np
import bpy

LEFT, BOTTOM, W, H = -144., -132., 288., 264.
SCALE=7

class Drawing:
    def __init__(self):
        self.rng=random.Random(1771209)
        self.w=int(SCALE*W)
        self.h=int(SCALE*H)
        self.uv=np.zeros((self.h,self.w,4),np.float32)
        self.uv[:,:,1]=.3
        self.uv[:,:,3]=1.
        self.ux=LEFT+(np.arange(self.w,dtype=np.float32)+.5)/SCALE
        self.vy=BOTTOM+(np.arange(self.h,dtype=np.float32)+.5)/SCALE

    def line(self,start,end,r,coating):
        # Deposit on the panel, clipped to the neighbourhood of the stroke.
        a,b=start
        c,d=end
        i=max(0,int((min(a,c)-LEFT-r)*SCALE))
        j=max(0,int((min(b,d)-BOTTOM-r)*SCALE))
        k=min(self.w,int((max(a,c)-LEFT+r)*SCALE)+1)
        l=min(self.h,int((max(b,d)-BOTTOM+r)*SCALE)+1)
        if k<=i or l<=j:return
        x=self.ux[None,i:k]-a
        y=self.vy[j:l,None]-b
        dx,dy=c-a,d-b
        t=((x*dx+y*dy)/(dx*dx+dy*dy+1e-10)).clip(0.,1.)
        strength=(1-((x-t*dx)**2+(y-t*dy)**2)/(r*r)).clip(0.,1.)
        patch=self.uv[j:l,i:k,:]
        for n,amount in enumerate(coating):
            if not amount:continue
            if n==1:
                patch[:,:,n]+=amount*strength
            else:
                np.maximum(patch[:,:,n],amount*strength,out=patch[:,:,n])

    def cluster(self,x,y,a,b,size,n,old=1.):
        # A chain of islands. The larger flakes carry both light and dark
        # satellites. The zinc stays visible on recently broken edges.
        r=self.rng
        for i in range(n):
            u=x+r.gauss(0,a)
            v=y+r.gauss(0,b)
            rad=.15+size*r.random()**3
            vec=(rad*r.uniform(-1.35,1.25),rad*r.uniform(-.7,1.42))
            wash=r.uniform(.12,.42)
            oldcut=r.random()<old
            pit=r.uniform(.54,1.09) if oldcut else .19
            fresh=.0 if oldcut else r.uniform(.43,.99)
            self.line((u,v),(u+vec[0],v+vec[1]),rad*1.6,(0,wash*.48,0))
            for j in range(1+int(rad*1.5)):
                self.line((u+r.gauss(0,.43)*rad,v+r.gauss(0,.49)*rad),
                          (u+vec[0],v+vec[1]),rad*r.uniform(.39,1.),
                          (pit,wash*.28,fresh))
    def score(self,p,q,radius,oxide=0.,strength=1.):
        # Striated cuts broken by the intermittent skip of a hard tool.
        r=self.rng
        n=max(3,round(math.dist(p,q)/1.18))
        before=p
        dx,dy=q[0]-p[0],q[1]-p[1]
        walk=0.
        for i in range(1,n+1):
            f=i/n
            walk=.68*walk+r.uniform(-.29,.29)*radius
            now=(p[0]+dx*f+walk,p[1]+dy*f+walk*.65)
            thick=max(.11,radius*(.18+.87*math.sin(f*math.pi)**.48)*r.uniform(.47,1.36))
            self.line(before,now,thick*r.uniform(1.3,2.6),(0,oxide*.17+.022,0))
            self.line(before,now,thick,(oxide,0.,(1-oxide)*strength*r.uniform(.5,1.25)))
            before=now

    def brow(self):
        # The edge of the hard strike sheds flakes. Rust creeps into a fork
        # of hairline fractures and runs away from the two recessed sockets.
        r=self.rng
        for x,y,a,b,size,n in [
            (-55,52,10,12,2.54,57),(-44,47,10,9,2.3,68),
            (-30,23,6,10,1.51,31),(-74,42,5,16,1.45,35),
            (-16,10,8,2.7,1.12,21),(-59,69,10,4,1.19,28),
            (-92,72,7,6,.77,28),(4,54,3,8,1.53,21),
            (36,18,8.3,3.2,1.75,30),(74,50,5,4,1.21,10),
            (107,64,3,5,1.1,21),(-98,25,7,3,1.85,11),
            (-36,95,6,1.4,1.2,13),(22,87,13,6,.56,10)]:
            self.cluster(x,y,a,b,size,n,.974 if -75<x<-26 else .89)
        # Tiny specks of oxidised grit. Follow the oblique trajectory
        # rather than filling the visor with uniform noise.
        for i in range(396):
            q=r.gauss(-.5,11.8)
            t=r.gauss(4.,15.)
            x=-49+.824*q+.567*t
            y=49+.567*q-.824*t
            radius=r.uniform(.12,.53)
            b=(x+.41*radius,y-r.uniform(.17,.8))
            self.line((x,y),b,1.47*radius,(.0,.22,0))
            self.line((x,y),b,radius,(.85,0,0))
        for i in range(26):
            # Grime under a split seal, scattered stiff flaky paint along
            # the exposed edge beneath it.
            x=r.choice((-108.4,108.1))+r.uniform(-.7,.7)
            y=r.uniform(27,75)
            self.line((x,y),(x,y+r.uniform(.4,10)),r.uniform(.13,.79),(.71,.23,.03))
        for x,y,a,b in [(-66,89.9,-105,89.9),(-44,97.2,-21,97.2),
                         (-108,75,-108,29),(108,80,108,59),(52,91,74,89.3),
                         (39,14.5,57,17.8),(3,6.5,26,11.9)]:
            self.line((x,y),(a,b),1.71,(.32,.18,0))
            self.score((x,y),(a,b),.55,.31)
        # Broken, oxide-stained pinstripe.
        for x in (-72,-46,21,82):
            self.cluster(x,75.91,4.1,.66,.81,8,.58)
        # Loss on the scraping side, steel with a frayed leading edge.
        for i in range(16):
            t=r.gauss(-9.,2.4)
            p=r.uniform(2,18)
            e=r.uniform(p+2,51)
            point=lambda j:(-49+.824*t+.567*j,49+.567*t-.824*j)
            self.score(point(p),point(e),r.uniform(.14,.63),r.uniform(.04,.35))
        for a,b,c,d in [(-55,57,-67,64),(-61,60,-68,60),(-45,40,-36,43),
                        (-44,51,-39,67),(-60,48,-75,50),(-47,54,-48,62),
                        (-52,57,-56,70),(-35,23,-31,15),(-64,64,-64,70),
                        (7,58,15,61),(3,60,0,68),(39,18,39,25)]:
            mid=((a+c)*.5+r.uniform(-1.,1.),(b+d)*.5+r.uniform(-1.,1.))
            self.score((a,b),mid,r.uniform(.28,.48),.93)
            self.score(mid,(c,d),r.uniform(.16,.29),.79)
        # A wiped arc with a few parallel tracks left at the dried edge.
        for i in range(31):
            radius=r.choice((88,89,105,112))+r.gauss(0,2.7)
            a=r.uniform(.1,.62)
            b=min(.88,a+r.uniform(.1,.36))
            w=r.uniform(.11,.55)
            value=r.uniform(-.08,.084)
            path=lambda h:(3+radius*math.sin(h),-46+radius*math.cos(h))
            for j in range(8):
                self.line(path(a+(b-a)*j/8),path(a+(b-a)*(j+1)/8),w,(0,value,0))
        for u,v,sign in [(-87,72,1),(87,72,-1),(-95,31,1),(95,31,-1)]:
            for i in range(6):
                length=r.uniform(8,30 if v==72 else 12)
                x=u+r.gauss(0,2.24)
                start=(x,v-r.uniform(1,3))
                end=(x+sign*r.uniform(-.4,1.07),v-length)
                self.line(start,end,r.uniform(.35,1.2),(0,r.uniform(.064,.19),0))
                self.line(end,end,.57,(.23,.13,0))
        for s in (-1,1):
            # Thumb rub round the catch. The right catch has been off twice.
            self.line((85*s,53),(85*s,31),5.75,(0,.19,0))
            self.line((93*s,25),(102*s,25),6.5,(0,.17,0))
            self.cluster(85*s,32,3.3,7.7,1.16,27 if s<0 else 14,.67)
            self.cluster(89*s,55,4.2,3.1,1.21,14,.64)
            for i in range(7 if s<0 else 3):
                u=r.uniform(85,97)*s
                h=r.uniform(35,55)
                self.score((u,h),(u-s*r.uniform(6,23),h+r.uniform(-13.,9.)),r.uniform(.16,.41),.34)
            self.line((108*s,44),(108*s,75),2.83,(0,.19,0))

    def lower(self):
        r=self.rng
        for x,y,a,b,size,n in [
              (16,-98,4,7,1.32,33),(22,-112,6.5,5,2.2,42),(-22,-119,8,2,1.1,18),
              (-40,-96,3,7,.94,11),(-29,-81,5,4,1.1,9),(-1,-67,3.2,4,1.12,11),
              (-10,-112,1.9,2,.8,7),(-92,-75,5,3,1.1,15),
              (114,-66,4.1,5,1.2,12),(65,-98,3.2,6,1.07,21)]:
            self.cluster(x,y,a,b,size,n,.66)
        for i in range(10):
            u=r.gauss(14,2.45)
            self.score((u,r.uniform(-101,-80)),(u+r.uniform(2,9),r.uniform(-125,-110)),
                       r.uniform(.11,.6),r.uniform(.03,.77))
        for i in range(9):
            v=r.gauss(-80,1.64)
            self.score((-68,v),(-r.uniform(91,104),v+r.uniform(1.32,5.7)),r.uniform(.25,.75),.09)
        for s in (-1,1):
            for i in range(6):
                u=(57.4+i*10.45)*s
                self.cluster(u,-61,1.6,.94,.73,r.randint(0,9),.85)
            self.line((s*44,-73),(s*53,-59),3.7,(0,.28,0))
            self.line((s*51,-57),(s*116,-57),4.0,(0,.32,0))
            self.line((s*74,-103),(s*74,-109),2.3,(0,.23,0))
            self.cluster(s*74,-102,4,2,1.26,9,.93)
            self.cluster(s*32,-95,4,3,.72,13,.51)
            for i in range(3 if s<0 else 1):
                self.score((s*r.uniform(14.,28.),-r.uniform(72,87)),
                           (s*r.uniform(15,47),-r.uniform(83,104)),r.uniform(.12,.25),.37)
        # One glancing blow from the edge runs up through the primer.
        for k in range(4):
            self.score((-38,-111-k),(-20+k,-122),.39,.13)

    def optics(self):
        """Mask for the flats between the upper and lower stampings.
        Old glass: most of the marks lie in a very narrow band at the
        periphery where grit is retained by a rolled edge."""
        r=self.rng
        for s in (-1,1):
            # Tracks left by the rag used to clean the lamp. Slightly
            # curved, few strong ones, broken up at the end of each pass.
            for i in range(14):
                u=r.uniform(23.,65.)
                v=r.choice((-31.,-27.,-5.))+r.gauss(0,2.18)
                d=r.uniform(3.,29.)
                point=lambda k: (s*(u+k*d),v+d*(k*.22-k*k*.38))
                w=r.uniform(.13,.31)
                for j in range(7):
                    self.line(point(j/7),point((j+1)/7),w,(0.,-.054,r.uniform(.018,.19)))
            for j in range(40):
                a=r.uniform(18.,95.)
                p=(s*a,r.uniform(-37.,-34.1))
                self.line(p,(s*(a+r.uniform(.2,3)),p[1]+r.uniform(.4,2.1)),
                          r.uniform(.31,1.5),(.0,r.uniform(.065,.49),0.))
            for j in range(19):
                a=r.uniform(9.,17.) if s<0 else r.uniform(95.,103.)
                p=(s*a,r.uniform(-29.,-2.))
                self.line(p,(s*(a+r.uniform(-.44,1)),p[1]-r.uniform(.4,4.1)),
                          r.uniform(.16,.77),(.0,r.uniform(.089,.37),0.))
        # The bent guard left two cuts in the cover at the edge of the
        # aperture and a fine, almost parallel, scuff at the lower margin.
        for a,b,w in [((-21,1),(-18.,-3.8),.33),((-18.,-3.8),(-17.4,-8.1),.17),
                        ((-20.4,-1.8),(-18.7,-4.2),.2),((-18.9,-3.2),(-23.3,-6.7),.19),
                        ((-44,-33.7),(-24.2,-29.3),.21),((-40,-33.2),(-14,-27.1),.18),
                        ((89.,-23.8),(97.,-14.7),.26),((69.4,-7.3),(79.1,-4.2),.18)]:
            self.score(a,b,w,.05)

    def roof(self):
        # Viewed in the working plane of the horizontal top pressing. Wear
        # is clustered at the two access points, one blow crossing the zero.
        r=self.rng
        for x,y,a,b,size,n in [
              (43,-48,6,6,2.3,33),(-29,-15,6,3.4,1.98,27),
              (-76,-96,6,7,1.2,19),(67,98,7,6,1.3,23),
              (-85,59,5,7,1.55,18),(92,19,4,14,.83,11),
              (-47,-91,7,12,1.4,22),(-9,-116,22,6,.94,18),
              (79,-95,5,7,1.22,18),(66,-46,7,7,.6,13)]:
            self.cluster(x,y,a,b,size,n,.79)
        for i in range(12):
            x=r.gauss(43.,4.6)
            y=r.uniform(-74,-45)
            self.score((x-5,y),(x+r.uniform(8,29),y+r.uniform(8,28)),r.uniform(.17,.58),r.uniform(.12,.68))
        for i in range(10):
            x=r.gauss(-27.,3.3)
            y=r.uniform(-11,-5)
            self.score((x,y),(x+r.uniform(1,14),y-r.uniform(9,27)),r.uniform(.14,.51),r.uniform(.13,.68))
        # Radiating specks beside the chipped stencil.
        for u,v in [(-26,-17),(43,-46)]:
            for i in range(122):
                ang=r.uniform(0.,2*math.pi)
                radius=r.uniform(1.,12.)
                x=u+math.cos(ang)*radius
                y=v+math.sin(ang)*radius
                self.line((x,y),(x+.67*math.cos(ang),y+.67*math.sin(ang)),r.uniform(.13,.42),(.79,.19,.08))
        for u,v,k in [(77,-96,1),(-77,-96,-1),(-67,99,-1),(67,99,1)]:
            # Spanner tracks where the cover has been lifted off the head.
            for i in range(5):
                a=r.uniform(0.,6.)
                rad=r.uniform(5.7,9.8)
                p=lambda h:(u+rad*math.cos(h),v+rad*math.sin(h))
                for j in range(r.randint(4,16)):
                    self.line(p(a+.09*j),p(a+.09*(j+1)),r.uniform(.13,.46),(.56,.11,.44))
            self.line((u,v),(u+1.2*k,v-7),6.51,(0,.26,0))
        for u,v,a,b in [(-88,12,-97,39),(-100,-67,-95,-9),(-77,-115,-75,-78),
                         (-91,42,-87,51),(66,84,71,78),(7,118,29,118),
                         (96,54,101,46),(106,27,106,-11),(67,-103,94,-76)]:
            self.line((u,v),(a,b),r.uniform(1.02,2.5),(.15,.27,0))
            self.score((u,v),(a,b),r.uniform(.31,.76),.62)
        for i in range(19):
            x=r.gauss(31,18.1)
            self.line((x,13),(x+2,r.uniform(-12,8)),r.uniform(.47,3.76),(0,r.uniform(.03,.16),0))

    def pack(self,name):
        im=bpy.data.images.new('RED_'+name,width=self.w,height=self.h,
                               alpha=False,float_buffer=False,is_data=True)
        im.colorspace_settings.name='Non-Color'
        np.clip(self.uv,0,1,out=self.uv)
        im.pixels.foreach_set(self.uv.ravel())
        im.update()
        im.pack()
        return im

def make(roof=False):
    drawing=Drawing()
    if roof:
        drawing.roof()
        return drawing.pack('Crown wear')
    drawing.brow()
    drawing.lower()
    drawing.optics()
    return drawing.pack('Service wear')

def read(f,im,roof=False):
    # Mesh space survives head turns and motion blur.
    sp=f.node('SeparateXYZ')
    f.feed(f.uv,sp.inputs[0])
    co=f.node('CombineXYZ')
    f.feed(f.add(f.mul(sp.outputs[1],1000./W),-LEFT/W),co.inputs[0])
    v=f.mul(sp.outputs[0],-1000./H) if roof else f.mul(sp.outputs[2],1000./H)
    f.feed(f.add(v,-BOTTOM/H),co.inputs[1])
    tex=f.node('TexImage')
    tex.image=im
    tex.extension='EXTEND'
    f.feed(co.outputs[0],tex.inputs[0])
    ch=f.node('SeparateXYZ')
    f.feed(tex.outputs[0],ch.inputs[0])
    return ch.outputs[0],f.mul(f.sub(ch.outputs[1],.3),1.79),ch.outputs[2]
