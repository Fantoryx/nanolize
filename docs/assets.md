# Court, players and textures

Blender builds the court, robots, shuttlecock and rackets from Python. The
[region list](../scenes/common/regions.json) gives the assembly order. Each
`region_*.py` module places parts in the coordinate system defined in
[`base.py`](../scenes/common/base.py). The shot folders supply local motion,
camera paths and lighting.

## The overhead miss and the return

The overhead swing passes the shuttle in S5 at local frame 118. The next
shot follows the same falling shuttle until the racket lifts it at local
frame 25 of S6. These are frames 416 and 457 on the film clock, counting
from one. The stroke modules for [S5](../scenes/S5/shot_s5_stroke.py)
and [S6](../scenes/S6/shot_s6_stroke.py) solve the arms, racket and cork
together. Their `check()` functions test reach, the pose and velocity across
the cut, and the clearance between the cork and the string bed.

## Material library

The 18 texture sets below contain 84 image files in [`assets/pbr/`](../assets/pbr).
The [catalog](../assets/index.json) records the available maps and their scale.
Each of the 14 [region records](../assets/supply) selects a material or its
procedural fallback. Some shaders also read maps directly from the catalog.
Keep both the records and the textures in place when building offline.

To verify the image files on Linux, run this from the project root.

```sh
(cd assets && sha256sum -c SHA256SUMS)
```

The textures are available under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
See the license terms from [ambientCG](https://docs.ambientcg.com/license/)
and [Poly Haven](https://polyhaven.com/license). Each link below opens the
source page for that texture set.

| Texture set | Source | Image files |
| --- | --- | ---: |
| [`acg_concrete035`](https://ambientcg.com/a/Concrete035) | ambientCG (Lennart Demes) | 4 |
| [`acg_leaking001`](https://ambientcg.com/a/Leaking001) | ambientCG (Lennart Demes) | 5 |
| [`acg_paintedmetal004`](https://ambientcg.com/a/PaintedMetal004) | ambientCG | 6 |
| [`acg_paintedmetal014`](https://ambientcg.com/a/PaintedMetal014) | ambientCG (Lennart Demes) | 6 |
| [`acg_paintedmetal016`](https://ambientcg.com/a/PaintedMetal016) | ambientCG (Lennart Demes) | 6 |
| [`acg_paintedwood008c`](https://ambientcg.com/a/PaintedWood008C) | ambientCG | 5 |
| [`acg_scratches003`](https://ambientcg.com/a/Scratches003) | ambientCG (Lennart Demes) | 3 |
| [`acg_scratches005`](https://ambientcg.com/a/Scratches005) | ambientCG (Lennart Demes) | 3 |
| [`acg_surfaceimperfections003`](https://ambientcg.com/a/SurfaceImperfections003) | ambientCG | 3 |
| [`acg_surfaceimperfections008`](https://ambientcg.com/a/SurfaceImperfections008) | ambientCG (Lennart Demes) | 3 |
| [`acg_surfaceimperfections009`](https://ambientcg.com/a/SurfaceImperfections009) | ambientCG (Lennart Demes) | 3 |
| [`acg_surfaceimperfections014`](https://ambientcg.com/a/SurfaceImperfections014) | ambientCG (Lennart Demes) | 5 |
| [`green_metal_rust`](https://polyhaven.com/a/green_metal_rust) | Poly Haven | 5 |
| [`leather_white`](https://polyhaven.com/a/leather_white) | Poly Haven | 5 |
| [`oak_veneer_01`](https://polyhaven.com/a/oak_veneer_01) | Poly Haven | 5 |
| [`painted_concrete`](https://polyhaven.com/a/painted_concrete) | Poly Haven | 5 |
| [`rusty_metal_04`](https://polyhaven.com/a/rusty_metal_04) | Amal Kumar via Poly Haven | 6 |
| [`wood_peeling_paint_weathered`](https://polyhaven.com/a/wood_peeling_paint_weathered) | Poly Haven | 6 |
