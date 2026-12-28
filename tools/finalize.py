"""Set the camera shutter and Cycles limits before saving a renderable shot."""

import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kit"))
import cuda_setup
import shutter

args = sys.argv[sys.argv.index("--") + 1:]
shot = json.loads(args[0])
scene = bpy.context.scene
cuda_setup.enable_cuda(scene)
scene.frame_start, scene.frame_end = 1, shot["length"]
r, c = scene.render, scene.cycles
r.fps, r.fps_base = 24, 1.0
r.resolution_x, r.resolution_y, r.resolution_percentage = 3840, 2160, 100
r.compositor_device = "CPU"
r.use_persistent_data = True
r.use_border = r.use_crop_to_border = False
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
r.image_settings.color_depth = "8"
r.image_settings.compression = 15
c.denoising_use_gpu = True
contracts = json.loads(Path("contracts.json").read_text())
shutter.decide(scene, contracts, shot["sid"])
if r.use_motion_blur != shot["blur"] or abs(r.motion_blur_shutter - shot["shutter"]) > 1e-6:
    raise ValueError("Shutter differs from project.json")
c.samples, c.time_limit = shot["samples"], shot["time_limit"]
scene.update_tag()
scene.frame_set(1)
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=args[1], compress=True, copy=True):
    raise RuntimeError("Could not save the finished shot")
