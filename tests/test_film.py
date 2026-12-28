import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import film
from tools import assemble, encode


class TestFilm(unittest.TestCase):
    def test_shots(self):
        with TemporaryDirectory() as temp, patch.object(assemble, "ROOT", Path(temp)):
            (Path(temp) / "scenes").symlink_to(film.ROOT / "scenes")
            for part in ("kit", "assets"):
                (Path(temp) / part).symlink_to(film.ROOT / part)
            for shot in film.project()["shots"]:
                out = assemble.stage(shot)
                for name in ("build.py", "base.py", "contracts.json", "regions.json",
                             f"shot_{shot['sid'].lower()}.py"):
                    self.assertTrue((out / name).is_file(), name)
                self.assertTrue((out.parent / "supply").is_dir())
                self.assertEqual(json.loads((out / "contracts.json").read_text())["fps"], 24)
                with self.assertRaises(FileExistsError):
                    assemble.stage(shot)

    def test_frames(self):
        self.assertEqual(list(film.selection("3:5", 5)), [3, 4, 5])
        self.assertEqual(list(film.selection("1", 2)), [1])
        for invalid in ("0", "6", "4:3", "1:2:3", "-1", "0:2"):
            with self.assertRaises(ValueError):
                film.selection(invalid, 5)
        timeline = []
        for s in film.project()["shots"]:
            timeline.extend(s["first"] + f - 1 for f in film.selection(None, s["length"]))
        self.assertEqual(timeline, list(range(1, len(timeline) + 1)))

    def test_encoder_rejects_bad_inputs(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            with self.assertRaises(FileNotFoundError):
                encode.verify_frames(folder, 1)
            (folder / "000001.png").write_bytes(b"not a PNG")
            with self.assertRaises(ValueError):
                encode.verify_frames(folder, 1)


if __name__ == "__main__":
    unittest.main()
