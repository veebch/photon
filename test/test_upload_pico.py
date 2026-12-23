import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import upload_pico
from tools.upload_pico import PROJECT_ITEMS, build_upload_commands, copy_project

ROOT = Path(__file__).resolve().parent.parent


class BuildUploadCommandsTest(unittest.TestCase):
    def test_builds_recursive_and_file_copy_commands_for_auto_connection(self):
        root = Path("/project")

        commands = build_upload_commands(root, "auto")

        self.assertEqual(
            commands,
            [
                ["connect", "auto", "fs", "cp", "-r", "/project/drivers", ":"],
                ["connect", "auto", "fs", "cp", "-r", "/project/gui", ":"],
                ["connect", "auto", "fs", "cp", "-r", "/project/photon", ":"],
                ["connect", "auto", "fs", "cp", "/project/color_setup.py", ":color_setup.py"],
                ["connect", "auto", "fs", "cp", "/project/battery.py", ":battery.py"],
                ["connect", "auto", "fs", "cp", "/project/config.py", ":config.py"],
                ["connect", "auto", "fs", "cp", "/project/main.py", ":main.py"],
                ["connect", "auto", "reset"],
            ],
        )

    def test_uses_an_explicit_serial_port(self):
        commands = build_upload_commands(Path("/project"), "/dev/cu.usbmodem101")

        self.assertTrue(all(command[1] == "/dev/cu.usbmodem101" for command in commands))

    def test_every_project_item_is_copied(self):
        copied = [Path(c[-2]).name for c in build_upload_commands(ROOT, "auto")[:-1]]

        self.assertEqual(copied, list(PROJECT_ITEMS))
        self.assertTrue(all((ROOT / name).exists() for name in PROJECT_ITEMS))

    def test_the_copy_holds_every_import_and_no_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            clean = Path(folder)
            copy_project(ROOT, clean)
            files = {str(p.relative_to(clean)) for p in clean.rglob("*") if p.is_file()}

        self.assertFalse([f for f in files if "__pycache__" in f or f.endswith(".pyc")])
        self.assertIn("photon/state.py", files)
        self.assertNotIn("settings.json", files)
        for name in ["main.py"] + [f for f in files if f.startswith("photon/")]:
            text = (ROOT / name).read_text()
            for module in re.findall(r"^(?:from|import) (photon[.\w]*|gui[.\w]*|config|battery)", text, re.M):
                path = module.replace(".", "/")
                self.assertTrue({path + ".py", path + "/__init__.py"} & files, (name, module))

    def test_main_runs_checked_commands_from_the_clean_copy(self):
        seen = []

        def run(command, check):
            self.assertTrue(check)
            seen.append(command[3:])
            if "-r" in command:
                folder = Path(command[-2])
                self.assertTrue(folder.is_dir())
                self.assertNotEqual(folder.parent, ROOT)
                self.assertFalse(list(folder.rglob("__pycache__")))

        (ROOT / "photon" / "__pycache__").mkdir(exist_ok=True)
        with mock.patch.object(upload_pico.subprocess, "run", run), mock.patch("builtins.print"):
            with mock.patch.object(upload_pico.sys, "argv", ["upload_pico.py", "--port", "COM5"]):
                self.assertEqual(upload_pico.main(), 0)
        self.assertEqual(len(seen), 8)
        self.assertEqual(seen[-1], ["connect", "COM5", "reset"])


if __name__ == "__main__":
    unittest.main()
