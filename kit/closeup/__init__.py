# Derived from nano code2video. Adapted for standalone Blender scene builds.
"""Geometry utilities for close-up character animation."""


def feasible(sites, *, root_m, links_m):
    """Before pinning a chain, test reach at the planned holds assuming free joints. The longest link
    can fold back no farther than the other links together. Yield site, distance, least and most, in m."""
    import math
    if not (isinstance(root_m, list) and len(root_m) == 3 and isinstance(links_m, list) and links_m
            and all(type(x) in (int, float) and math.isfinite(x) for x in root_m + links_m)
            and min(links_m) > 0):
        raise ValueError('give root_m as xyz and links_m as a list of positive link lengths')
    far = math.fsum(links_m)
    near = max(0., 2 * max(links_m) - far)
    for name, ball in sites.items():
        yield name, math.dist(root_m, ball[:3]), near, far
