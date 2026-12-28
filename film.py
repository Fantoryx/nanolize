"""Build Blender shots, render numbered frames and encode the complete film."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil

from tools import assemble, encode

ROOT = Path(__file__).resolve().parent


def project():
    data = json.loads((ROOT / "project.json").read_text())
    start = 1
    for number, shot in enumerate(data["shots"], 1):
        if shot["sid"] != f"S{number}" or shot["first"] != start or shot["length"] < 1:
            raise ValueError("Non-contiguous timeline in project.json")
        start += shot["length"]
    return data


def check(data):
    for row in (ROOT / "SHA256SUMS").read_text().splitlines():
        digest, path = row.split("  ", 1)
        if encode.sha(ROOT / path) != digest:
            raise ValueError(f"Checksum mismatch for {path}")
    common = ROOT / "scenes/common"
    for shot in data["shots"]:
        folder = ROOT / "scenes" / shot["sid"]
        config = folder / "contracts.json"
        if not config.exists():
            config = common / "contracts.json"
        contract = json.loads(config.read_text())
        plan = next(s for s in contract["shots"] if s["id"] == shot["sid"])
        if contract["fps"] != 24 or plan["frames"] != shot["length"]:
            raise ValueError(f"Timing mismatch for {shot['sid']}")
        if not (folder / f"shot_{shot['sid'].lower()}.py").is_file():
            raise FileNotFoundError(f"Missing shot module in {folder}")
        print(f"{shot['sid']}  {shot['first']:04d}–{shot['first'] + shot['length'] - 1:04d}  {plan['title']}")
    print("Source and timeline verified.")


def selection(text, length):
    if not text:
        return range(1, length + 1)
    if not re.fullmatch(r"[0-9]+(?::[0-9]+)?", text):
        raise ValueError("Use a shot-local frame or inclusive range, e.g. 1:12")
    values = [int(part) for part in text.split(":")]
    if not 1 <= values[0] <= values[-1] <= length:
        raise ValueError(f"Frames must be in 1..{length}")
    return range(values[0], values[-1] + 1)


def main():
    data = project()
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Verify the bundled files and shot timeline")
    build = commands.add_parser("build", help="Assemble and finalize Blender scenes")
    render = commands.add_parser("render", help="Render from built scenes")
    for p in (build, render):
        p.add_argument("--shot", choices=[s["sid"] for s in data["shots"]], help="Default: every shot")
        p.add_argument("--blender", default=os.environ.get("BLENDER", "blender"))
        p.add_argument("--threads", type=int, default=8)
    render.add_argument("--frame", help="Shot-local frame or inclusive range, e.g. 1:12")
    render.add_argument("--preview", action="store_true", help="384 × 216, four samples per pixel")
    render.add_argument("--frames", type=Path, help="Destination for numbered PNGs")
    movie = commands.add_parser("encode", help="Encode a complete sequence of 4K frames")
    movie.add_argument("--frames", type=Path, default=ROOT / "build/frames")
    movie.add_argument("--output", type=Path, default=ROOT / "output")
    movie.add_argument("--audio", type=Path, help="Copy the first audio stream from a matching MP4 or M4A")
    movie.add_argument("--format", choices=[f[0] for f in data["formats"]], help="Default: every format")
    args = parser.parse_args()
    if args.command == "check":
        check(data)
        return
    if args.command == "encode":
        formats = [args.format] if args.format else None
        result = encode.encode(data, args.frames, args.output, args.audio, formats)
        print(json.dumps(result, indent=2))
        return
    if args.command == "render" and args.frame and not args.shot:
        parser.error("--frame requires --shot")
    exe = shutil.which(args.blender)
    if not exe or args.threads < 1:
        parser.error("Set --blender to an executable and use a positive thread count")
    for s in data["shots"]:
        if args.shot and args.shot != s["sid"]:
            continue
        if args.command == "build":
            print(assemble.build(s, Path(exe).resolve(), args.threads))
        else:
            folder = args.frames or ROOT / "build" / ("preview" if args.preview else "frames")
            frames = selection(args.frame, s["length"])
            assemble.render(s, Path(exe).resolve(), args.threads, folder, frames, args.preview)


if __name__ == "__main__":
    main()
