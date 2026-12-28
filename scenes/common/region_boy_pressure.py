"""Compression at the finger pads against timber and the can.

FK places each joint. A last pass over the subdivided skin flattens only the
contact patch against a rounded lip or a handle. The two signed distances for
the disc are radial and axial, in board space. The field travels with the
shared track including the motion blur samples. No prop geometry is imported.
"""
import bpy
import base as B
from region_boy_cast import hk

class Press:
    def __init__(self,body):
        self.node=bpy.data.node_groups.new('BOY_Contact patch','GeometryNodeTree')
        self.node.is_modifier=True
        for k in ('INPUT','OUTPUT'):
            self.node.interface.new_socket(name='Geometry',in_out=k,socket_type='NodeSocketGeometry')
        self.n=0
        self.pos=self.new('GeometryNodeInputPosition').outputs[0]
        self.obj=body

    def new(self,id):
        n=self.node.nodes.new(id)
        n.location=((self.n//6)*238,-(self.n%6)*260)
        self.n+=1
        return n
    def wire(self,slot,x):
        if isinstance(x,(int,float)):slot.default_value=x
        else:self.node.links.new(x,slot)
    def m(self,op,*args):
        n=self.new('ShaderNodeMath');n.operation=op
        for s,x in zip(n.inputs,args):self.wire(s,x)
        return n.outputs[0]
    def v(self,op,*args):
        n=self.new('ShaderNodeVectorMath');n.operation=op
        for i,x in enumerate(args):
            self.wire(n.inputs['Scale'] if i==1 and op=='SCALE' else n.inputs[i],x)
        return n.outputs[1 if op in ('DOT_PRODUCT','LENGTH') else 0]
    def add(self,x,y):return self.m('ADD',x,y)
    def mul(self,x,y):return self.m('MULTIPLY',x,y)
    def clip(self,x):return self.m('MINIMUM',1,self.m('MAXIMUM',0,x))
    def sub(self,x,y):return self.v('SUBTRACT',x,y)
    def plus(self,x,y):return self.v('ADD',x,y)
    def scale(self,x,s):return self.v('SCALE',x,s)
    def length(self,x):return self.v('LENGTH',x)
    def unit(self,x):return self.v('NORMALIZE',x)
    def track(self,desc,func):
        n=self.new('FunctionNodeInputVector')
        n.label=desc
        for f,g in B.frames():
            n.vector=func(g)
            n.keyframe_insert('vector',frame=f)
        return n.outputs[0]
    def coordinate(self,origin,axis):
        pos=self.sub(self.pos,origin)
        h=self.v('DOT_PRODUCT',pos,axis)
        d=self.sub(pos,self.scale(axis,h))
        return self.length(d),self.unit(d),h

    def settle(self,dist,normal,margin):
        # Taper the compressed pad back into the natural curve of the skin.
        # Keep non-contacting surfaces clear. The final offset is in metres.
        t=self.clip(self.add(1.51,self.mul(-.65/margin,dist)))
        smooth=self.mul(self.mul(t,t),self.add(3,self.mul(-2,t)))
        return self.scale(normal,self.mul(-1,self.mul(smooth,dist)))

    def handle(self,inv,side):
        ax=self.unit(self.track(side+' handle axis',lambda g:inv.to_3x3()@B.axis(B.can(g),(1,0,0))))
        c=self.track(side+' handle',lambda g:inv@B.can_grip(side,g))
        r,n,h=self.coordinate(c,ax)
        displacement=self.settle(self.add(r,-.011),n,.00091)
        return self.scale(displacement,self.clip(self.add(6.,self.mul(-108.,self.m('ABSOLUTE',h)))))

    def rim(self,inv):
        ax=self.unit(self.track('Deck normal',lambda g:inv.to_3x3()@B.board_up(g)))
        c=self.track('Board centre',lambda g:inv@B.pt(B.board(g)))
        r,n,h=self.coordinate(c,ax)
        radius=.0011
        radial=self.add(r,radius-B.BOARD_R)
        top=self.add(h,self.mul(-.012,self.m('GREATER_THAN',r,.155)))
        foot=self.add(self.mul(-1,h),-.018)
        cap=self.add(self.m('MAXIMUM',top,foot),radius)
        vertical=self.scale(ax,self.m('SIGN',self.m('SUBTRACT',top,foot)))
        q=self.plus(self.scale(n,self.m('MAXIMUM',0,radial)),self.scale(vertical,self.m('MAXIMUM',0,cap)))
        both=self.m('MAXIMUM',radial,cap)
        inside=self.m('MINIMUM',0,both)
        dist=self.add(self.add(self.length(q),inside),-radius-.00013)
        # The inner region has a bevel at 45 degrees to keep the web of the
        # thumb off the outer corner even when the board changes direction.
        blend=self.clip(self.add(.5,self.mul(260.,self.m('SUBTRACT',cap,radial))))
        fallback=self.plus(self.scale(n,self.add(1,self.mul(-1,blend))),self.scale(vertical,blend))
        direction=self.unit(self.plus(q,self.scale(fallback,self.add(.00018,self.mul(-1,inside)))))
        return self.settle(dist,direction,.00138)

    def pulp(self,inv):
        """Press the thumb against the skin, two fingers against the flat.
        In the local fruit meridian the profile is a linear spline. Its
        slope gives the fingertip normal even near the pear's round base.
        """
        c=self.track('Flat of cheek B',lambda g:inv@B.pt(B.cheek_b(g)))
        def axis(d):return self.unit(self.track('Cheek B axis',lambda g:inv.to_3x3()@B.axis(B.cheek_b(g),d)))
        x=axis((1,0,0));z=axis((0,0,1))
        flat=self.v('DOT_PRODUCT',self.sub(self.pos,c),x)
        radius,radial,height=self.coordinate(self.plus(c,self.scale(x,B.CUT_X)),z)
        h=self.add(height,.0475)
        skin=B.PEAR_PROFILE[0][1]
        slope=diff=0.
        for (a,r),(b,s) in zip(B.PEAR_PROFILE,B.PEAR_PROFILE[1:]):
            if a>.065:break
            m=(s-r)/(b-a)
            u=self.add(h,-a)
            skin=self.add(skin,self.mul(m-diff,self.m('MAXIMUM',0.,u)))
            slope=self.add(slope,self.mul(m-diff,self.m('GREATER_THAN',u,0.)))
            diff=m
        soft=self.plus(radial,self.scale(z,self.mul(-1.,slope)))
        peel=self.m('DIVIDE',self.m('SUBTRACT',radius,skin),self.length(soft))
        dist=self.add(self.m('MAXIMUM',peel,flat),-.000081)
        # Never displace the lips. They yield independently around the bite.
        gate=self.mul(self.clip(self.add(1.98,self.mul(-135.,height))),self.clip(self.mul(800.,h)))
        nearest=self.clip(self.add(.5,self.mul(476.,self.m('SUBTRACT',peel,flat))))
        normal=self.plus(self.scale(x,self.add(1.,self.mul(-1.,nearest))),self.scale(self.unit(soft),nearest))
        return self.scale(self.settle(dist,self.unit(normal),.00125),gate)

    def finish(self,offset):
        a=self.new('NodeGroupInput')
        p=self.new('GeometryNodeSetPosition')
        b=self.new('NodeGroupOutput')
        self.wire(p.inputs['Offset'],offset)
        self.wire(p.inputs['Geometry'],a.outputs[0])
        self.wire(b.inputs[0],p.outputs[0])
        self.obj.modifiers.new('Soft fingertips','NODES').node_group=self.node
        B.linear(self.node)

def pads(arm):
    if B.STATE!='A' and B.END<625:return
    body=hk.parts(arm)['body']
    field=Press(body)
    inv=body.matrix_world.inverted()
    if B.STATE=='A':
        field.finish(field.plus(field.handle(inv,'R'),field.handle(inv,'L')))
    else:field.finish(field.plus(field.rim(inv),field.pulp(inv)))
