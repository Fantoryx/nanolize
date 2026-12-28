# Derived from nano code2video. Adapted for standalone Blender scene builds.
"""Streamed checksum for texture validation."""
import hashlib


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()
