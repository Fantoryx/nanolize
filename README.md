# Flight over the Pyramids

![A falcon turns toward the camera with the Nile floodplain and the pyramids behind it, film frame 363](assets/cover.jpg)

A falcon banks over the limestone blocks at the summit of a pyramid. The camera turns with the bird, drops toward a sailboat on the Nile and looks back at Giza from just above the water.

**1 continuous shot, 696 frames, 29 seconds.** Python builds and animates the scene.
Blender Cycles renders at 3840 × 2160 and 24 fps. FFmpeg encodes the film.

[Quick start](#quick-start) · [The shots](#the-shots) · [Full render](#how-to-reproduce-the-film) · [Assets and credits](docs/assets.md)

## Quick start

- Linux and Python 3.11 or later for the command line and offline checks.
- Blender 4.5.17 LTS with its bundled Python and NumPy, plus an NVIDIA GPU with CUDA for rendering.
- FFmpeg with libx264 and ffprobe for encoding.

The repository includes all textures needed to build the scene offline.
If Blender is outside your `PATH`, set `BLENDER` to its executable path.

```bash
git clone --single-branch --branch code2video-pyramids \
    https://github.com/NVlabs/nanolize.git code2video-pyramids
cd code2video-pyramids
python3 film.py check
python3 film.py build --shot S1
python3 film.py render --shot S1 --frame 363 --preview
```

This renders the **cover frame** at 384 × 216 to `build/preview/000363.png`.
Omit `--preview` for 4K. Open `build/S1/work/out/final.blend` to inspect the scene in Blender.

## The shots

![The summit, the falcons, the descent to the Nile and a view back across the water in twelve frames from the 4K film](assets/shots.jpg)

All twelve frames come from [one continuous shot](scenes/S1/shot_s1.py). The [flight path](scenes/S1/shot_s1_flight.py)
and the direction of the camera are animated separately. As the camera rolls toward the river, the sailboat
moves from a point of light in the distance to the foreground.

The [camera settings](scenes/S1/contracts.json) store one exposure value per frame in `exposure_ev`.
To meter a new lighting setup, remove that field before building. Automatic metering samples as many
frames as the GPU can process within its time limit.

| Film frame | View | Source |
| ---: | --- | --- |
| 127 | The camera clears the summit stones. | [Summit](scenes/S1/shot_s1_summit.py) |
| 363 | A falcon turns toward the lens. | [Falcons](scenes/S1/shot_s1_lanners.py) |
| 491 | The camera descends toward the sailboat. | [River](scenes/S1/shot_s1_current.py) |
| 688 | The pyramids come back into view across the river. | [Camera](scenes/S1/shot_s1_flight.py) |

## How to reproduce the film

The preview builds the only shot, so the same scene is ready for the full render.
If you skipped the preview, run `python3 film.py build` first.
Each build creates a new directory. Move `build/S1/` aside before rebuilding S1.

```bash
(
    set -e
    python3 film.py render
    python3 film.py encode
)
```

The encoder reads 696 numbered PNGs from `build/frames/` and writes `output/pyramid_4k.mp4`
and the other [output formats](project.json). Use `--format 4k` to export only the full 4K version.

`4k` 3840 × 2160 · `4k_2x1` 3840 × 1920 · `preview` 1920 × 960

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
in an MP4 or M4A, starting at zero and lasting exactly 29 seconds.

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

Third-party assets and dependencies retain their [own terms](docs/assets.md).
When distributing a combined work with GPL components, follow the applicable GPL terms.
See [Blender’s licensing FAQ](https://www.blender.org/support/faq/) for Python scripts.
