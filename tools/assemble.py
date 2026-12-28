"""Build shots in separate working directories so they can render independently."""

import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def workdir(shot):
    return ROOT / "build" / shot["sid"] / "work" / "out"


def invoke(blender, threads, out, script, args, scene=None):
    home = out.parents[1]
    keep = ("PATH", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "CUDA_VISIBLE_DEVICES", "TMPDIR", "TZ", "FFMPEG")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(
        HOME=str(home), FILM_ROOT=str(ROOT), C2V_ASSETS=str(ROOT / "assets"),
        C2V_ASSETS_ALLOWED="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0", PYTHONNOUSERSITE="1",
    )
    if scene and not scene.is_file():
        raise FileNotFoundError(f"Build the shot first. Missing {scene}")
    subprocess.run(
        [blender, "-b", "--disable-autoexec", "--factory-startup", "-t", str(threads),
         *([scene] if scene else []), "--python-exit-code", "1", "--python-use-system-env",
         "-P", script, "--", *map(str, args)], cwd=out, env=env, check=True,
    )


def stage(shot):
    out = workdir(shot)
    home = out.parents[1]
    if home.exists():
        raise FileExistsError(f"Move the previous build out of {home} before rebuilding")
    out.mkdir(parents=True)
    for link, target in [("kit", "kit"), ("assets", "assets"), ("work/supply", "assets/supply")]:
        (home / link).symlink_to(ROOT / target, target_is_directory=True)
    common = ROOT / "scenes" / "common"
    if common.is_dir():
        shutil.copytree(common, out, dirs_exist_ok=True)
    shutil.copytree(ROOT / "scenes" / shot["sid"], out, dirs_exist_ok=True)
    return out


def build(shot, blender, threads):
    sid = shot["sid"]
    out = stage(shot)
    invoke(blender, threads, out, out / "build.py", ["--shot", sid, "--save"])
    report = json.loads((out / "preview/build_report.json").read_text())
    missing = [item["id"] for item in report["packages"] if item["status"] != "loaded"]
    for key in ("base", "finish", "surface", "motion", "look", "cams", "shot"):
        if report.get(key) and report[key].get("ok") is False:
            missing.append(key)
    if missing or not report.get("saved") or not report["shot"]["ok"]:
        raise RuntimeError(f"{sid} incomplete {missing}. See {out}/preview/build_report.json")
    final = out / "final.blend"
    target = out / "lit.blend" if shot["grade"] else final
    invoke(blender, threads, out, ROOT / "tools/finalize.py", [json.dumps(shot), target], out / report["saved"])
    if shot["grade"]:
        invoke(blender, threads, out, ROOT / "kit/lookpass.py",
               [json.dumps(shot["grade"]), final, sid, 3840, 2160], target)
        grade = json.loads((out / "final.blend.json").read_text())
        if grade["errors"] or not grade["optics_verified"]:
            raise RuntimeError(f"Grade failed. See {final}.json")
    return final


def render(shot, blender, threads, folder, frames, preview=False):
    out = workdir(shot)
    invoke(blender, threads, out, ROOT / "tools/render.py",
           [json.dumps(shot), folder.resolve(), json.dumps(list(frames)), int(preview)], out / "final.blend")
