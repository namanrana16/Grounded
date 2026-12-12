"""Exercise the public site builder without downloading a runtime or reading a key."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from grounded import check
from tools.build_pages import build


class PagesTests(unittest.TestCase):
    @patch("tools.build_pages.runtime")
    def test_public_bundle_only_includes_offline_checker(self, runtime):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "site"
            build(target)
            runtime.assert_called_once_with(target / "runtime")
            files = {path.name for path in target.iterdir()}
            self.assertEqual(
                files,
                {
                    ".nojekyll",
                    "style.css",
                    "index.html",
                    "app.js",
                    "pages.js",
                    "check-worker.js",
                    "checker.json",
                    "examples.json",
                },
            )
            code = json.loads((target / "checker.json").read_text(encoding="utf8"))
            self.assertEqual(
                set(code), {"__init__", "rules", "hours", "limits", "modality", "roles", "split"}
            )
            html = (target / "index.html").read_text(encoding="utf8")
            self.assertLess(html.index('src="pages.js"'), html.index('src="app.js"'))
            data = json.loads((target / "examples.json").read_text(encoding="utf8"))
            self.assertFalse(data["jev_available"])
            for example in data["examples"]:
                self.assertEqual(
                    example["report"],
                    check(example["reference"], example["answer"], example["required"]),
                )

    def test_build_refuses_to_mix_in_existing_files(self):
        with TemporaryDirectory() as tmp, self.assertRaises(FileExistsError):
            build(Path(tmp))
