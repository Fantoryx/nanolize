"""Small changes of plane over a child's knuckles, elbow and bent wrist.
Dimensions here are in mm on the rest mesh. Leave the contact pads alone.
"""
import numpy as np
from region_boy_cast import hk
from region_boy_tools import vertex_field
from region_boy_skin import soft, reshape


def joints(arm):
    ob=hk.parts(arm)['body']
    rig=hk._rig(arm)
    p=hk._np_co(ob.data)*1000.
    normal=np.zeros_like(p,dtype='f')
    ob.data.vertices.foreach_get('normal',normal.ravel())
    offset=np.zeros_like(p)
    red=np.zeros(len(p))
    clear=np.zeros(len(p))
    cool=np.zeros(len(p))
    # Longitudinal distance from the nearest knuckle, with a separate
    # coordinate across it, for the changing radius of a flexion crease.
    marks=np.zeros_like(p)
    nails=hk._vgroups(ob,['fingernails'])['fingernails']>.5
    gauss=lambda q,r: np.exp(-(q/r)**2)
    for side in 'LR':
        h=rig.hand[side]
        n=-np.array(h['pn0'])
        root=np.array(h['W0'])*1000
        elb=np.array(rig.head['lowerarm01.'+side])*1000.
        vec=root-elb
        L=np.linalg.norm(vec)
        vec/=L
        # Reflecting skin over the point of the elbow and cooler colour
        # in the hollow of the bend.
        ridge=np.array([1 if side=='L' else -1,1.3,-.54])
        ridge-=vec*np.dot(ridge,vec)
        ridge/=np.linalg.norm(ridge)
        m=p-elb
        le=m@vec
        dx=m@ridge
        distance=np.linalg.norm(m,axis=1)
        hollow=gauss(distance,44)*soft((-dx+24)/54)
        point=gauss(distance,49)*soft((dx+5)/27)
        red+=1.37*point+.39*hollow
        clear+=.1*hollow
        cool+=.55*hollow
        offset+=normal*(1.04*point*gauss(le,18))[:,None]
        # Wrist tendons sink back in over the forearm.
        d=np.linalg.norm(m-le[:,None]*vec,axis=1)
        forearm=soft((le-14)/57)*soft((L-le+5)/37)*soft((55-d)/19)
        u=(p-root)@np.array(h['a0'])
        back=(p-root)@n
        dorsal=soft((back+1)/13)
        cord=gauss(u-2.6+(le-L)*.04,4.2)
        second=gauss(u+12.+.07*(le-L),5.2)
        offset+=normal*(dorsal*forearm*(.43*cord+.45*second))[:,None]
        cool+=.27*forearm*(.46+cord+.71*second)
        clear+=forearm*dorsal*(.31+.22*cord)
        q=p-root
        f=q@np.array(h['f0'])
        ulna=gauss(f+8,10)*gauss(u+17.,7.5)
        radius=gauss(f+9,12)*gauss(u-19.,9.5)
        wrist=soft((62.-np.linalg.norm(q,axis=1))/20.)
        red+=wrist*(.48*ulna+.29*radius+.15*gauss(f,8.))
        offset+=normal*(wrist*dorsal*(.94*ulna+.69*radius))[:,None]
        for i,name in enumerate(hk._FINGERS):
            bones=rig.fingers[side][name]
            kn=np.array([rig.head[b] for b in bones]+[rig.tail[bones[-1]]])*1000.
            # The carpometacarpal joint of the thumb sits deep in the heel.
            for j,k in enumerate(kn[:-1]):
                if i==0 and j==0:continue
                delta=p-k
                a=kn[j+1]-k
                if j:a+=k-kn[j-1]
                a/=np.linalg.norm(a)
                b=np.array(h['dorsal'][name])
                b-=np.dot(b,a)*a
                b/=np.linalg.norm(b)
                s=delta@a
                t=delta@np.cross(a,b)
                up=delta@b
                reach=soft((16.-np.abs(up))/4.)
                crown=soft((up+1.8)/7.3)*reach*soft((normal@b+.36)/.85)
                width=(7.7,6.7,5.2)[j]*(.84 if i==4 else 1.)
                mask=gauss(t,width)*gauss(s,width*1.24)
                top=mask*crown
                # An oval head and narrow hollows before and after it.
                sides=gauss(t,width*.90)*gauss(abs(s)-width*1.37,width*.53)
                relief=(1.78,1.06,.67)[j]*top-.32*crown*sides
                if i==0:relief*=.74
                offset+=normal*(relief*(~nails))[:,None]
                red+=mask*reach*(.61+.46*crown)
                clear+=.37*top+.26*gauss(t,width*.65)*gauss(s+width*1.82,width)*crown
                replace=(mask*crown>marks[:,0])
                marks[replace]=np.stack([top,s,t],1)[replace]
            # Blanching just below the free edge and a little red on the tips.
            tip=np.linalg.norm(p-kn[3],axis=1)
            red+=.74*gauss(tip,10.)
            clear+=.91*gauss(tip,6.6)
    vertex_field(ob,'BOY_flush',np.stack([red,clear,cool],1))
    vertex_field(ob,'BOY_knuckle',marks)
    reshape(ob,offset*.001)


def tint(g,col,small,local):
    # Subtle transfer of colour where bones sit just below the skin.
    red,clear,cool=g.xyz(g.attr('BOY_flush'))
    col=g.mix(g.mul(.61,cool),col,(.78,.95,1.075),'MULTIPLY')
    col=g.mix(g.mul(.84,red),col,(1.015,.594,.555),'MULTIPLY')
    col=g.mix(g.mul(.66,clear),col,(1.18,1.29,1.34),'MULTIPLY')
    top,s,t=g.xyz(g.attr('BOY_knuckle'))
    s=g.mad(g.mul(t,t),.031,s)
    s=g.add(s,g.mad(small,1.3,-.65))
    distance=g.math('ABSOLUTE',s)
    creases=g.ramp(g.mul(distance,.139),(0.,.76),(.033,.15),(.09,.0),(.194,.03),(.226,1.),(.278,.035),(.43,.10),(.48,.44),(.543,.05),(.776,.0))
    line=g.mul(creases,g.mul(top,g.mad(local,1.1,.58)))
    col=g.mix(line,col,(.59,.36,.29),'MULTIPLY')
    g.set('Normal',g.bump(g.mul(line,-1.),.46,.00027,g.old('Normal')))
    old=g.old('Roughness')
    g.set('Roughness',g.math('MAXIMUM',.25,g.mad(clear,-.112,g.mad(top,-.041,old))))
    return col
