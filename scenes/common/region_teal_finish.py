"""Face and finger silhouette detail. Spend subdivisions in close view only.
Split on fixed rest-space edges so the tessellation never changes over time.
"""
import bpy
import numpy as np

PREFIX='TEAL_'
SHOE_RATIO=.032
MASK_HAND=.420
MASK_FACE=-.110

def shoe_mesh(o):
    # The source pattern has a very dense sole grid. Simplify in the
    # neutral pose before deformation, never repartition moving triangles.
    dec=o.modifiers.new(PREFIX+'Flats','DECIMATE')
    dec.ratio=SHOE_RATIO
    o.modifiers.move(len(o.modifiers)-1,0)

def adaptive(o):
    me=o.data
    co=np.empty(len(me.vertices)*3,np.float32)
    me.vertices.foreach_get('co',co)
    co=co.reshape(-1,3)
    a=np.asarray([p.vertices[:] for p in me.polygons])
    x,y,z=co[a].mean(1).T
    high=(abs(x)>MASK_HAND)|((y<MASK_FACE)&(z>1.461)&(z<1.643))
    # Keep the left calf rounded inside the swinging hem as she passes the board.
    level=np.where(z<np.where(x>0,.335,.526),0,np.where(high,2,1)).astype(np.float32)
    def attr(domain,name,val):
        at=me.attributes.new(PREFIX+name,'FLOAT',domain)
        at.data.foreach_set('value',np.asarray(val,np.float32).ravel())
        return at.name
    name=attr('FACE','Detail',level)
    minimum=np.full(len(co),2.,np.float32)
    maximum=np.zeros(len(co),np.float32)
    np.minimum.at(minimum,a.ravel(),np.repeat(level,4))
    np.maximum.at(maximum,a.ravel(),np.repeat(level,4))
    boundary=(minimum!=maximum)&(minimum<=maximum)
    ends=np.empty(len(me.edges)*2,np.int32)
    me.edges.foreach_get('vertices',ends)
    cpt=attr('POINT','Ends',boundary)
    ced=attr('EDGE','Selvage',boundary[ends.reshape(-1,2)].all(1))
    # Both sides of the transition share the original control edge.
    o.modifiers.remove(o.modifiers['Subdivision'])
    md=o.modifiers.new(PREFIX+'Close_detail','NODES')
    nt=bpy.data.node_groups.new(PREFIX+'Close_detail','GeometryNodeTree')
    md.node_group=nt
    for io in ('INPUT','OUTPUT'):
        nt.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    node=nt.nodes.new
    link=nt.links.new
    def field(label):
        x=node('GeometryNodeInputNamedAttribute')
        x.data_type='FLOAT'
        x.inputs['Name'].default_value=label
        return x.outputs[0]
    def select(src,test,threshold):
        cond=node('ShaderNodeMath');cond.operation='GREATER_THAN'
        link(test,cond.inputs[0])
        cond.inputs[1].default_value=threshold
        x=node('GeometryNodeSeparateGeometry');x.domain='FACE'
        link(src,x.inputs[0]);link(cond.outputs[0],x.inputs[1])
        return x.outputs[0],x.outputs[1]
    detail=field(name);v=field(cpt);e=field(ced)
    src=node('NodeGroupInput').outputs[0]
    upper,legs=select(src,detail,.5)
    close,main=select(upper,detail,1.5)
    join=node('GeometryNodeJoinGeometry')
    link(legs,join.inputs[0])
    for part,n in [(main,1),(close,2)]:
        s=node('GeometryNodeSubdivisionSurface')
        link(part,s.inputs['Mesh'])
        s.inputs['Level'].default_value=n
        link(v,s.inputs['Vertex Crease'])
        link(e,s.inputs['Edge Crease'])
        link(s.outputs[0],join.inputs[0])
    weld=node('GeometryNodeMergeByDistance')
    link(join.outputs[0],weld.inputs[0])
    link(v,weld.inputs['Selection'])
    weld.inputs['Distance'].default_value=.000001
    link(weld.outputs[0],node('NodeGroupOutput').inputs[0])

def make(P):
    shoe_mesh(P['toigo_flats'])
    adaptive(P['body'])
