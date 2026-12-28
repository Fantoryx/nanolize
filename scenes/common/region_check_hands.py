"""Hand and forearm landmarks on the carrier's own articulated skin.

Knuckles, tendons and the folds beneath them share a frame attached to the
resting digits. A second morph tightens the thumb and the four metacarpals
while he takes the weight, without shifting the working pads.
"""
import numpy as np
import base as B
import humankit as hk
from region_check_skin import ramp,blend,mathnode

def model(a,b):
    m=b.data
    rig=hk._rig(a)
    co=hk._np_co(m)
    norm=np.empty_like(co,dtype=np.float32)
    m.vertices.foreach_get('normal',norm.ravel())
    skin=hk._vgroups(b,['body','fingernails'])
    body=skin['body']>.5
    relief=np.zeros(len(co))
    lift=np.zeros(len(co))
    colour=np.ones((len(co),4),np.float32)
    colour[:,3]=0
    def bell(x):return np.exp(-x*x)
    for S in 'LR':
        H=rig.hand[S]
        palm=np.array([H['f0'],H['a0'],H['pn0']])
        p=(co-np.array(H['W0']))@palm.T*1000
        x,y,z=p.T
        dorsal,radial=-norm@palm[2],norm@palm[1]
        active=body&(abs(y)<100)&(abs(z)<98)&(x>-305)&(x<215)
        t=ramp(-297,-180,x)*ramp(29,-8,x)*active
        # Radial styloid on the thumb side. Subtler, more proximal ulna.
        bone=bell((x+8)/11)*ramp(.42,.91,radial)*2.45+bell((x+17)/10)*ramp(-.11,-.86,radial)*2.3
        relief+=active*(bone+1.54*bell((x+14)/31)+.62*bell((x-29)/26))
        back=ramp(-.24,.56,dorsal)
        # Directed ridges and branching vein on the back of the wrist.
        near=active*ramp(-184,-26,x)*ramp(95,47,x)
        line=y-(9+.064*x+3.4*np.sin(x*.108)+2.1*np.cos(.159*x+.9))
        vein=(bell(line/3.4)+.62*bell((line+(.39*x-6))/3.4)*ramp(-60,3,x))
        relief+=near*back*(vein*.85+.91*bell((y+12+.065*x)/5))
        colour[:,0]-=.21*near*back*vein
        colour[:,1]-=.034*near*back*vein
        # Two muscle bellies, hollows at the elbow and the taut flexors
        # on the inside of the bracing left arm.
        relief+=t*(1.8*bell((y-19+.037*x)/13)+1.35*bell((y+9+.08*x)/10)
                   +ramp(-.17,-.69,dorsal)*(1.86*bell((y+6)/5.6)-.88*bell((y-6)/7)))
        colour[:,0]+=.034*t
        colour[:,2]+=.06*t
        hand=active*ramp(-79,-9,x)
        colour[:,3]+=hand*.074+.041*t
        # Preserve medium brown along the heel of the hand and let the
        # unpigmented area ease towards the pads.
        palm_mask=hand*ramp(0.,-.76,dorsal)*ramp(152,95,x)
        colour[:,:3]-=palm_mask[:,None]*np.array([.162,.269,.297])
        grp=hk._vgroups(b,[u for chain in rig.fingers[S].values() for u in chain])
        for i,name in enumerate(['thumb','index','middle','ring','pinky']):
            chain=rig.fingers[S][name]
            tip=np.array(rig.tail[chain[-1]])
            base=np.array(rig.head[chain[0]])
            direction=(tip-base)/np.linalg.norm(tip-base)
            d=np.array(H['dorsal'][name])
            d-=direction*d.dot(direction)
            d/=np.linalg.norm(d)
            side=np.cross(direction,d)
            # Protect the palm and pads. The deformation decays before
            # the nail fold, and never contributes to the contact solve.
            w=ramp(.02,.89,sum(grp[u] for u in chain))*active*(1-skin['fingernails'])
            cap=norm@d
            back_side=ramp(-.12,.48,cap)
            for j,bone in enumerate(chain):
                delta=(co-np.asarray(rig.head[bone]))*1000
                u=delta@direction
                v=delta@side
                size=[1.09,.98,1.,.94,.82][i]
                r=(10.,6.,4.7)[j]*size
                k=bell((u+.45*v)/r)
                joint=k*w*back_side
                # The prominence on either side of a bent joint is
                # broader than the shaft. Keep a narrow line across it.
                ridge=joint*(.76+.26*abs(norm@side))
                relief+=ridge*(1.88,1.31,.99)[j]
                relief-=w*back_side*(.54,.45,.34)[j]*bell((u+1.3*v*.13+1.3)/2.4)
                relief-=w*back_side*(.4,.41,.14)[j]*bell((u-10)/5.1)
                colour[:,0]+=.148*joint
                colour[:,1]+=.051*joint
                colour[:,2]+=.043*joint
                colour[:,3]+=.078*joint
                if j==2:
                    pad=ramp(0,12,u)*w
                    colour[:,0]+=.053*pad
                    colour[:,1]-=.098*pad
                    colour[:,2]-=.032*pad
            if i==0:
                ball=bell((x-49)/24)*bell((y-38)/19)*active*ramp(.2,.92,radial)
                relief+=1.9*ball
                if S=='L':lift+=ball*1.32
                continue
            k=(base-np.array(H['W0']))@palm.T*1000
            alpha=x/k[0]
            centre=k[1]*(.22+.78*alpha)+[0,1.6,-1,1,2.2][i]
            span=active*ramp(-6,43,x)*ramp(1.13,.86,alpha)*back
            valley=(y-centre)/(3.1+1.9*alpha.clip(0.,1.))
            ext=span*(bell(valley)-.42*bell((valley-1.8)*.87))
            relief+=ext*1.32
            if S=='L':lift+=ext*1.43
            if S=='R':relief+=ext*.63
        # Flatten the glossy scan halo over the nail margins.
        mask=skin['fingernails']*active
        colour[:,:3]-=mask[:,None]*np.array([.12,.11,.1])

    def sculpt(name,disp):
        key=b.shape_key_add(name='CHECK_'+name,from_mix=False)
        key.data.foreach_set('co',np.ascontiguousarray(co+norm*(disp*.001)[:,None],dtype=np.float32).ravel())
        return key
    sculpt('Metacarpals',relief).value=1.
    key=sculpt('Thumb_load',lift)
    for f,g in B.frames():
        if B.STATE=='C':
            amount=B.at([(137,.76),(187,.82),(195,.92),(202,.41),(213,.78),(223,.94),(229,.44),(236,.17)],g)[0]
        else:
            amount=B.at([(463,0),(470,.21),(475,.38),(481,.55),(486,1),(493,.83),(505,.72),
                         (517,.9),(526,1),(533,.66),(537,.28),(541,0)],g)[0]
        key.value=amount
        key.keyframe_insert('value',frame=f)
    attr=m.color_attributes.new(name='CHECK_Hand_tone',type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set('color',colour.ravel())
    mat=m.materials[0]
    nt=mat.node_tree
    p=hk._principled(mat)
    at=nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name=attr.name
    c=p.inputs['Base Color']
    nt.links.new(blend(nt,'MULTIPLY',1,c.links[0].from_socket,at.outputs['Color']),c)
    r=p.inputs['Roughness']
    nt.links.new(mathnode(nt,'SUBTRACT',r.links[0].from_socket,at.outputs['Alpha']),r)
