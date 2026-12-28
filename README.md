# Robot Badminton

![A red robot in midair winds up for a smash as the shuttle drops through a shaft of light, film frame 391](assets/cover.jpg)

Two robots face off in a sunlit badminton hall. The red player leaps for a smash, misses, then slips the racket under the falling shuttle for a soft backhand.

**7 shots, 720 frames, 30 seconds.** Python builds and animates the scene.
Blender Cycles renders at 3840 × 2160 and 24 fps. FFmpeg encodes the film.

[Quick start](#quick-start) · [The shots](#the-shots) · [Full render](#how-to-reproduce-the-film) · [Assets and credits](docs/assets.md)

## Quick start

- Linux and Python 3.11 or later for the command line and offline checks.
- Blender 4.5.17 LTS with its bundled Python and NumPy, plus an NVIDIA GPU with CUDA for rendering.
- FFmpeg with libx264 and ffprobe for encoding.

The repository includes all textures needed to build the scene offline.
If Blender is outside your `PATH`, set `BLENDER` to its executable path.

```bash
git clone --single-branch --branch code2video-robot-badminton \
    https://github.com/NVlabs/nanolize.git code2video-robot-badminton
cd code2video-robot-badminton
python3 film.py check
python3 film.py build --shot S5
python3 film.py render --shot S5 --frame 93 --preview
```

This renders the **cover frame** at 384 × 216 to `build/preview/000391.png`.
Omit `--preview` for 4K. Open `build/S5/work/out/final.blend` to inspect the scene in Blender.

## The shots

![The serve, the rally, the missed smash and the backhand return in twelve frames from the 4K film](assets/shots.jpg)

The last frame in the middle row and the first frame in the bottom row show the same shuttle on its way down.
At **frame 416**, the strings pass just short of the cork. At **frame 457**, they lift it over the net.
The [overhead swing](scenes/S5/shot_s5_stroke.py) and the [backhand](scenes/S6/shot_s6_stroke.py) share a flight path across the cut.

| Shot | Film frames | Scene |
| --- | ---: | --- |
| [S1](scenes/S1/shot_s1.py) | 1–50 | The number on the crown |
| [S2](scenes/S2/shot_s2.py) | 51–110 | Offered on two fingers |
| [S3](scenes/S3/shot_s3.py) | 111–265 | Five strokes in one breath |
| [S4](scenes/S4/shot_s4.py) | 266–298 | Heat under armour |
| [S5](scenes/S5/shot_s5.py) | 299–432 | The weight of the stroke |
| [S6](scenes/S6/shot_s6.py) | 433–652 | A handspan to spare |
| [S7](scenes/S7/shot_s7.py) | 653–720 | Still a pair |

## How to reproduce the film

Continue from the cover preview by building the remaining shots. After preparing assets in a fresh checkout,
replace the loop with `python3 film.py build` to build every shot once.
Each build creates a new directory. Move `build/S5/` aside before rebuilding S5.

```bash
(
    set -e
    for shot in S1 S2 S3 S4 S6 S7; do
        python3 film.py build --shot "$shot"
    done
    python3 film.py render
    python3 film.py encode
)
```

The encoder reads 720 numbered PNGs from `build/frames/` and writes `output/robot_4k.mp4`
and the other [output formats](project.json). Use `--format 4k` to export only the full 4K version.

`4k` 3840 × 2160 · `4k_2x1` 3840 × 1920 · `preview` 1920 × 960

<details>
<summary><strong>Frame ranges, multiple GPUs and audio</strong></summary>

`--frame` counts from 1 within a shot. Output filenames count from 1 across the film.
To split a render, give each GPU a separate range and point all workers at the same
`--frames` directory. The last frame in the range is included.

```bash
python3 film.py render --shot S5 --frame 1:12 --frames build/frames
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

Third-party assets and dependencies retain their [own terms](docs/assets.md).
When distributing a combined work with GPL components, follow the applicable GPL terms.
See [Blender’s licensing FAQ](https://www.blender.org/support/faq/) for Python scripts.
