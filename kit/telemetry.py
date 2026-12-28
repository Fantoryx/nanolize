# Derived from nano code2video. Adapted for standalone Blender scene builds.
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Write lossless texture crops from NumPy arrays."""
import os
import struct
import zlib

import numpy as np


def png_bytes(img, level=6):
    """The PNG file of a picture: (H, W) grey, or (H, W, 1|2|3|4) for grey, grey with alpha, RGB, RGBA; 8 bits."""
    a = np.asarray(img)
    if a.dtype != np.uint8:
        a = np.clip(np.rint(a), 0, 255).astype(np.uint8)
    if a.ndim == 2:
        a = a[:, :, None]
    h, w, c = a.shape
    kind = {1: 0, 2: 4, 3: 2, 4: 6}[c]
    raw = np.zeros((h, 1 + w * c), np.uint8)               # every row begins with its filter byte: 0, no filter
    raw[:, 1:] = a.reshape(h, w * c)

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, kind, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw.tobytes(), level)) + chunk(b'IEND', b''))


def write_png(path, img, level=6):
    tmp = '%s.tmp%d' % (path, os.getpid())
    with open(tmp, 'wb') as f:
        f.write(png_bytes(img, level))
    os.replace(tmp, path)
