#!/usr/bin/env python3
"""set_app_build.py keeps every field of the catalog's meta. No network."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import set_app_build


class SetAppBuildTests(unittest.TestCase):
    def test_keeps_the_rest_of_meta(self):
        meta = {"version": 7, "publishedAt": "2026-12-24T00:00:00Z", "iosBuild": 1, "iosUpdateUrl": "https://a.example/x",
                "updatesPushed": True, "macBuild": 3, "paused": False}
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "config.json")
            Path(path).write_text(json.dumps({"meta": meta, "festivals": []}, indent=2) + "\n")
            before = set_app_build.PATH, sys.argv
            set_app_build.PATH, sys.argv = path, ["set_app_build.py", "ios", "2"]
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(set_app_build.main(), 0)
            finally:
                set_app_build.PATH, sys.argv = before
            after = json.loads(Path(path).read_text())["meta"]
        changed = {"version": 8, "iosBuild": 2, "publishedAt": after["publishedAt"], "iosUpdateUrl": set_app_build.LINKS["ios"]}
        self.assertEqual(after, {**meta, **changed})


if __name__ == "__main__":
    unittest.main()
