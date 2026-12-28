"""S1 assembly. Carry the plateau's silt to the shared bank edge."""


def finish():
    import bpy
    import numpy as np
    import base

    shelf = bpy.data.objects.get('DESERT_Shelf')
    bank = bpy.data.objects.get('BANKS_West_bank')
    if not all(o and o.type == 'MESH' for o in (shelf, bank)):
        return
    if shelf.matrix_world != bank.matrix_world or bank.data.users != 1:
        return
    soil = shelf.data.attributes.get('DESERT_ochre')
    mud = bank.data.attributes.get('BANKS_albedo')
    if not (soil and soil.domain == 'POINT' and soil.data_type == 'FLOAT_VECTOR'
            and mud and mud.domain == 'POINT' and mud.data_type == 'FLOAT_COLOR'):
        return

    # The bank has extra stations between the surveyed ends of each segment.
    # Match by position, so neither vertex ordering nor the skirt count matters.
    ys = np.asarray(base.SEAM_YS)
    xs = np.array([base.seam_x(y) for y in ys])
    zs = np.array([base.seam_z(y) for y in ys])

    def boundary(mesh):
        xyz = np.empty((len(mesh.vertices), 3), np.float32)
        mesh.vertices.foreach_get('co', xyz.ravel())
        x, y, z = xyz.T
        idx = np.flatnonzero((np.abs(x - np.interp(y, ys, xs)) < .0002)
                             & (np.abs(z - np.interp(y, ys, zs)) < .0002))
        return idx, y[idx]

    src, sy = boundary(shelf.data)
    order = sy.argsort()
    if not np.array_equal(sy[order], ys):
        return
    dst, by = boundary(bank.data)
    # Keep the separate vertical seal below the bank untouched.
    top = np.array([bank.data.vertices[i].normal.z > .5 for i in dst], dtype=bool)
    if not top.any():
        return
    dst, by = dst[top], by[top]
    silt = np.array([soil.data[i].vector[:] for i in src[order]])
    match = np.column_stack([np.interp(by, ys, channel) for channel in silt.T])
    # Skip a later asset that already continues the same strip of silt.
    if np.median([mud.data[i].color[0] for i in dst]) < 1.5 * np.median(match[:, 0]):
        return
    for i, rgb in zip(dst, match):
        mud.data[i].color = (*rgb, mud.data[i].color[3])
    bank.data.update()
    print('S1 matched silt at', len(dst), 'west bank edge vertices')
