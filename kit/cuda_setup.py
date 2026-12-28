# Derived from nano code2video. Adapted for standalone Blender scene builds.
"""Select the CUDA device for Cycles rendering."""
import bpy


def enable_cuda(scene=None):
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.refresh_devices()
    names = []
    for d in prefs.devices:
        d.use = d.type == "CUDA"
        if d.use:
            names.append(d.name)
    if not names:
        raise RuntimeError("no CUDA device found")
    scene = scene or bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    # One tile per frame. With automatic tiling a 3840 x 2160 frame is rendered as four tiles and the scene's time
    # limit then applies to each tile, so a frame may take four times its limit. An 80 GB card holds the frame at once.
    scene.cycles.use_auto_tile = False
    return names
