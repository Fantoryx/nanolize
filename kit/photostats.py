# Derived from nano code2video. Adapted for standalone Blender scene builds.
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Decode a rendered frame and measure the texture within each tile."""
import os
import re
import subprocess

import numpy as np

WORK = 960


def ffmpeg():
    return os.environ.get('FFMPEG') or os.environ.get('C2V_FFMPEG') or 'ffmpeg'


def read(path, work=WORK, ff=None):
    """Read RGB values in [0, 1] and the original dimensions. Set work=None for native resolution."""
    # showinfo writes the size of the file's picture to the log before it is scaled: one read gives both
    vf = 'showinfo,'
    if work:
        vf += "scale=w='if(gte(iw,ih),min(iw,%d),-2)':h='if(gte(iw,ih),-2,min(ih,%d))':flags=area+accurate_rnd+full_chroma_int," % (work, work)
    p = subprocess.run([ff or ffmpeg(), '-nostdin', '-hide_banner', '-v', 'info', '-threads', '1', '-i', str(path), '-frames:v', '1', '-vf', vf + 'format=rgb24',
                        '-c:v', 'ppm', '-f', 'image2pipe', '-'], capture_output=True, timeout=180)
    if p.returncode or not p.stdout.startswith(b'P6'):
        raise ValueError('cannot read %s: %s' % (os.path.basename(str(path)), p.stderr.decode('utf-8', 'replace').strip()[-160:]))
    head = p.stdout.split(b'\n', 3)                 # P6 / W H / 255 / data
    w, h = (int(x) for x in head[1].split())
    rgb = np.frombuffer(head[3][:w * h * 3], np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0
    said = re.search(r'Parsed_showinfo.* s:(\d+)x(\d+)', p.stderr.decode('utf-8', 'replace'))
    return rgb, ((int(said.group(1)), int(said.group(2))) if said else (w, h))


def blocks(a, n):
    """[rows, cols, n * n] of the n x n blocks of a 2-D array (what does not fill a block at the right and the bottom is left out)."""
    h, w = a.shape[0] // n, a.shape[1] // n
    return a[:h * n, :w * n].reshape(h, n, w, n).swapaxes(1, 2).reshape(h, w, n * n)


def plane_rest(b, n):
    """Return the residuals and brightness range after fitting a plane to each tile."""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    x, y = (x - x.mean()).ravel(), (y - y.mean()).ravel()
    m = b.mean(axis=2, keepdims=True)
    c = b - m
    sx, sy = (c @ x) / (x @ x), (c @ y) / (y @ y)
    rest = c - sx[..., None] * x - sy[..., None] * y
    return rest, (np.abs(sx) + np.abs(sy)) * (n - 1)
