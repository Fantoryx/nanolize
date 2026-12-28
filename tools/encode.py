"""Conform chronological 4K PNGs to the delivery formats at 24 frames per second."""

from fractions import Fraction
from pathlib import Path
import hashlib
import json
import os
import struct
import subprocess
import tempfile

FF = os.environ.get("FFMPEG", "ffmpeg")
FP = os.environ.get("FFPROBE", "ffprobe")
DECODE = os.environ.get("AUDIO_FFMPEG", FF)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def run(*cmd):
    return subprocess.check_output([str(x) for x in cmd])


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def probe(p):
    return json.loads(run(FP, "-v", "error", "-show_streams", "-of", "json", p))["streams"]


def proofaudio(p):
    stream = next((s for s in probe(p) if s["codec_type"] == "audio"), None)
    require(stream is not None, "Missing audio stream")
    packets = run(
        FP,
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_packets",
        "-show_entries",
        "packet=pts,duration,size,side_data_list",
        "-of",
        "compact",
        p,
    )
    result = dict(
        rate=int(stream["sample_rate"]),
        channels=stream["channels"],
        codec=stream["codec_name"],
        time_base=stream["time_base"],
        start=stream["start_pts"],
        length=int(stream["duration_ts"]),
        packets=hashlib.sha256(packets).hexdigest(),
    )
    for codec in ["copy", "pcm_s16le"]:
        result[codec] = (
            run(
                DECODE,
                "-nostdin",
                "-loglevel",
                "error",
                "-i",
                p,
                "-map",
                "0:a:0",
                "-c:a",
                codec,
                "-f",
                "hash",
                "-hash",
                "sha256",
                "-",
            )
            .decode()
            .strip()
        )
    return result


def check(p, w, h, n, audio):
    st = probe(p)
    require(len(st) == (2 if audio else 1), "Unexpected stream count")
    v = next(s for s in st if s["codec_type"] == "video")
    require(
        (v["width"], v["height"], int(v["nb_frames"]), v["start_pts"]) == (w, h, n, 0),
        "Unexpected size, length or start",
    )
    require(
        v["sample_aspect_ratio"] == "1:1" and v["avg_frame_rate"] == v["r_frame_rate"] == "24/1",
        "Frame rate or pixel aspect mismatch",
    )
    require(int(v["duration_ts"]) * Fraction(v["time_base"]) == Fraction(n, 24), "Video duration mismatch")
    if audio:
        require(proofaudio(p) == audio, "Audio packets or decoded samples changed")
    frames = json.loads(
        run(
            FP,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_packets",
            "-show_entries",
            "packet=pts",
            "-of",
            "json",
            p,
        )
    )["packets"]
    require(
        sorted(int(s["pts"]) * Fraction(v["time_base"]) * 24 for s in frames) == list(range(n)),
        "Missing or duplicate frames",
    )
    run(
        FF,
        "-xerror",
        "-nostdin",
        "-loglevel",
        "error",
        "-threads",
        "8",
        "-i",
        p,
        "-map",
        "0:v",
        "-f",
        "null",
        "-",
    )
    return {"file": p.name, "width": w, "height": h, "frames": n, "fps": 24, "sha256": sha(p)}


def verify_frames(folder, n):
    for i in range(1, n + 1):
        p = folder / f"{i:06d}.png"
        with p.open("rb") as f:
            raw = f.read(24)
        require(
            raw[:8] == b"\x89PNG\r\n\x1a\n"
            and len(raw) == 24
            and struct.unpack(">II", raw[16:24]) == (3840, 2160)
            and p.stat().st_size > 1000,
            f"Expected a full-size frame at {p}",
        )
    require(len(list(folder.glob("*.png"))) == n, "Unexpected number of frames")


def encode(project, folder, output, soundtrack=None, formats=None):
    n = sum(s["length"] for s in project["shots"])
    verify_frames(folder, n)
    audio = proofaudio(soundtrack) if soundtrack else None
    if audio:
        require(
            (audio["rate"], audio["channels"], audio["start"], audio["length"], audio["time_base"])
            == (48000, 2, 0, 2000 * n, "1/48000"),
            "Expected a 48 kHz stereo track starting at zero with exact movie length",
        )
    output.mkdir(parents=True, exist_ok=True)
    reports = []
    for suffix, w, h, crop, crf in project["formats"]:
        if formats and suffix not in formats:
            continue
        vf = (
            "crop=3840:1920:0:120," if crop else ""
        ) + f"scale={w}:{h}:flags=lanczos:out_color_matrix=bt709:out_range=tv,setsar=1,format=yuv420p"
        path = output / (project["name"] + "_" + suffix + ".mp4")
        args = ["-i", soundtrack, "-map", "0:v:0", "-map", "1:a:0"] if audio else ["-map", "0:v:0", "-an"]
        with tempfile.TemporaryDirectory(dir=output) as d:
            temp = Path(d) / path.name
            run(
                FF,
                "-y",
                "-nostdin",
                "-loglevel",
                "error",
                "-xerror",
                "-framerate",
                "24",
                "-start_number",
                "1",
                "-threads",
                "6",
                "-i",
                folder / "%06d.png",
                *args,
                "-map_metadata",
                "-1",
                "-map_chapters",
                "-1",
                "-filter_threads",
                "6",
                "-vf",
                vf,
                "-c:v",
                "libx264",
                "-threads:v",
                "20",
                "-preset",
                "medium",
                "-crf",
                str(crf),
                "-colorspace",
                "bt709",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-color_range",
                "tv",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "copy",
                "-movflags",
                "+faststart",
                temp,
            )
            reports.append(check(temp, w, h, n, audio))
            temp.replace(path)
    require(reports, "Unknown output format")
    return reports
