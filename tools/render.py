"""Render a shot into a continuous film-wide sequence of numbered PNG files."""

import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kit"))
import cuda_setup

spec, path, selection, preview = sys.argv[sys.argv.index("--") + 1:]
shot, frames = json.loads(spec), json.loads(selection)
scene = bpy.context.scene
cuda_setup.enable_cuda(scene)
if int(preview):
    scene.render.resolution_percentage = 10
    scene.cycles.samples = 4
    scene.cycles.time_limit = 0
scene.render.use_file_extension = True
scene.render.use_persistent_data = True
scene.render.compositor_device = "CPU"
scene.update_tag()
folder = Path(path)
folder.mkdir(parents=True, exist_ok=True)
for frame in frames:
    if not 1 <= frame <= shot["length"]:
        raise ValueError(f"Frame {frame} is outside the shot")
    scene.frame_set(frame)
    dest = folder / f"{shot['first'] + frame - 1:06d}.png"
    scene.render.filepath = str(dest)
    if "FINISHED" not in bpy.ops.render.render(write_still=True) or not dest.is_file():
        raise RuntimeError(f"Render failed for {dest.name}")
