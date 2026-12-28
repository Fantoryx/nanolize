# Rooftop Pear Tree

![A boy with a blue watering can watches a butterfly beside the pear tree, film frame 55](assets/cover.jpg)

A boy waters a pear tree on a rooftop. Two neighbors turn a blue door and a pair of trestles into a supper table. By sunset a pear has made its way from the branch to the boy’s hands.

**8 shots, 720 frames, 30 seconds.** Python builds and animates the scene.
Blender Cycles renders at 3840 × 2160 and 24 fps. FFmpeg encodes the film.

[Quick start](#quick-start) · [The shots](#the-shots) · [Full render](#how-to-reproduce-the-film) · [Assets and credits](docs/assets.md)

## Quick start

- Linux and Python 3.11 or later for the command line and offline checks.
- Blender 4.5.17 LTS with its bundled Python and NumPy, plus an NVIDIA GPU with CUDA for rendering.
- FFmpeg with libx264 and ffprobe for encoding.

The [asset installer](docs/assets.md) downloads four sky maps, MPFB and the character packs.
Allow about 2.6 GB for the downloads and installed files. The guide also covers offline setup.
If Blender is outside your `PATH`, set `BLENDER` to its executable path.

```bash
git clone --single-branch --branch code2video-pear-tree \
    https://github.com/NVlabs/nanolize.git code2video-pear-tree
cd code2video-pear-tree
python3 film.py check
python3 tools/prepare_assets.py
python3 film.py build --shot S1
python3 film.py render --shot S1 --frame 55 --preview
```

This renders the **cover frame** at 384 × 216 to `build/preview/000055.png`.
Omit `--preview` for 4K. Open `build/S1/work/out/final.blend` to inspect the scene in Blender.

## The shots

![Watering the tree, setting the table, slicing the pear and sharing the first bite in twelve frames from the 4K film](assets/shots.jpg)

Watch the blue door in the top right frame. It becomes the table under the cutting board in the second row.
The [cutting scene](scenes/S6/shot_s6.py) and the [handoff](scenes/S7/shot_s7.py) share the
[fruit geometry](scenes/common/region_fruit.py) so the slices stay in place as the board changes hands.
The first two shots also include a separate lens and exposure pass.

| Shot | Film frames | Scene |
| --- | ---: | --- |
| [S1](scenes/S1/shot_s1.py) | 1–84 | Water for the tree |
| [S2](scenes/S2/shot_s2.py) | 85–136 | Hands in earth |
| [S3](scenes/S3/shot_s3.py) | 137–236 | Two fruitlets and a door |
| [S4](scenes/S4/shot_s4.py) | 237–278 | Table for eight |
| [S5](scenes/S5/shot_s5.py) | 279–336 | At the joint |
| [S6](scenes/S6/shot_s6.py) | 337–470 | Two straight cuts |
| [S7](scenes/S7/shot_s7.py) | 471–604 | The catch |
| [S8](scenes/S8/shot_s8.py) | 605–720 | The first bite |

## How to reproduce the film

Continue from the cover preview by building the remaining shots. After preparing assets in a fresh checkout,
replace the loop with `python3 film.py build` to build every shot once.
Each build creates a new directory. Move `build/S1/` aside before rebuilding S1.

```bash
(
    set -e
    for shot in S2 S3 S4 S5 S6 S7 S8; do
        python3 film.py build --shot "$shot"
    done
    python3 film.py render
    python3 film.py encode
)
```

The encoder reads 720 numbered PNGs from `build/frames/` and writes `output/tree_4k.mp4`
and the other [output formats](project.json). Use `--format 4k` to export only the full 4K version.

`4k` 3840 × 2160 · `preview` 1920 × 1080

<details>
<summary><strong>Frame ranges, multiple GPUs and audio</strong></summary>

`--frame` counts from 1 within a shot. Output filenames count from 1 across the film.
To split a render, give each GPU a separate range and point all workers at the same
`--frames` directory. The last frame in the range is included.

```bash
python3 film.py render --shot S1 --frame 1:12 --frames build/frames
```

The default export is silent. No reference video or soundtrack is bundled.
To keep a soundtrack you have permission to use, supply a stereo 48 kHz AAC track
in an MP4 or M4A, starting at zero and lasting exactly 30 seconds.

```bash
python3 film.py encode --audio soundtrack.m4a --format 4k
```

Set `FFMPEG` and `FFPROBE` to override the executable paths. The encoder checks frame count,
timing, dimensions and any copied audio before saving each movie.

</details>

## Source and verification

[Scene scripts](scenes/) define the sets and motion. [project.json](project.json) records the timeline,
sampling limits, shutters and output sizes. The Cycles time limit can affect sampling on different GPUs.

```bash
python3 film.py check
python3 -m unittest discover -s tests
```

These commands verify [file checksums](SHA256SUMS) and shot timing, test frame selection
and check that the encoder rejects invalid input.
The cover and contact sheet use frames from the 4K render.

## License

Project source code is licensed under the [Apache License, Version 2.0](LICENSE) unless
a file specifies otherwise. See [NOTICE](NOTICE) for the adapted Nano Code2Video tools.
The [character helper](assets/human/humankit.py) retains its
[GPL-3.0-or-later license](assets/human/COPYING).

Third-party assets and dependencies retain their [own terms](docs/assets.md).
When distributing a combined work with GPL components, follow the applicable GPL terms.
See [Blender’s licensing FAQ](https://www.blender.org/support/faq/) for Python scripts.
