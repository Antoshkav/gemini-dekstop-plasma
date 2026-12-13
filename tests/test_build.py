"""Checks that run on a clean checkout without the client, network or display."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("builder", ROOT / "gemini-linux.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class BuildTests(unittest.TestCase):
    def setUp(self):
        disposable = tempfile.TemporaryDirectory()
        self.addCleanup(disposable.cleanup)
        self.tmp = Path(disposable.name)
        env = patch.dict(os.environ, HOME=str(self.tmp), XDG_DATA_HOME=str(self.tmp / "xdg"))
        env.start()
        self.addCleanup(env.stop)
        self.shortcut = self.tmp / "xdg/applications/local.gemini.Linux.desktop"

    def asar(self, name="main.js", data=b"hello", **overrides):
        entry = dict(size=len(data), offset="0",
                     integrity={"algorithm": "SHA256", "hash": digest(data)})
        entry.update(overrides)
        header = json.dumps({"files": {name: entry}}).encode()
        padding = bytes(-len(header) % 4)
        size = len(header) + len(padding)
        path = self.tmp / "app.asar"
        path.write_bytes(struct.pack("<4I", 4, size + 8, size + 4, len(header)) +
                         header + padding + data)
        return path

    def test_exact_patch_anchors(self):
        self.assertEqual(builder.change("abc", "b", "D"), "aDc")
        for text in ("abc", "xx"):
            with self.assertRaises(ValueError):
                builder.change(text, "x", "z")

    def test_valid_asar_and_skip_native_files(self):
        dest = self.tmp / "out"
        builder.unpack_asar(self.asar(), dest)
        self.assertEqual((dest / "main.js").read_bytes(), b"hello")
        for name in ("unsafe.exe", "module.NODE", "sdk.dll", "image.ico"):
            builder.unpack_asar(self.asar(name), dest)
            self.assertFalse((dest / name).exists())

    def test_invalid_asar_entries(self):
        cases = [{"name": n} for n in ("..", ".", "../foo", "/a", "foo\\bar", "a\0b")]
        cases.extend([{"link": "outside"}, {"offset": "-1"}, {"size": 20},
                      {"integrity": {"algorithm": "SHA256", "hash": digest(b"other")}}])
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                builder.unpack_asar(self.asar(**case), self.tmp / "out")

    def test_offline_missing_and_bad_input(self):
        info = ("fixture.bin", "https://example.invalid/", digest(b"correct"))
        with patch.object(builder, "urlopen", side_effect=AssertionError("network")), \
                patch.object(shutil, "which", return_value=None):
            with self.assertRaises(FileNotFoundError):
                builder.obtain(info, self.tmp, self.tmp, True)
            local = self.tmp / info[0]
            local.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                builder.obtain(info, self.tmp, self.tmp, False)
            local.write_bytes(b"correct")
            self.assertEqual(builder.obtain(info, self.tmp, self.tmp, True), local)

    def test_modified_manifest_stops_before_execution(self):
        (self.tmp / "checksums.json").write_text("{}")
        with patch.object(subprocess, "run") as run, self.assertRaises(ValueError):
            builder.verify(self.tmp)
        run.assert_not_called()

    def test_untracked_files_or_symlinks_are_rejected(self):
        (self.tmp / "gemini").write_bytes(b"test")
        manifest = self.tmp / "checksums.json"
        manifest.write_text(json.dumps({"gemini": digest(b"test")}))
        with patch.object(builder, "MANIFEST_SHA256", builder.sha(manifest)):
            extra = self.tmp / "unexpected"
            extra.write_text("test")
            with self.assertRaisesRegex(ValueError, "Состав"):
                builder.verify(self.tmp)
            extra.unlink()
            extra.symlink_to(self.tmp / "gemini")
            with self.assertRaisesRegex(ValueError, "Состав"):
                builder.verify(self.tmp)

    def test_safe_desktop_entry(self):
        root = self.tmp / 'путь с пробелами и 10% $x'
        builder.shortcut(root)
        text = self.shortcut.read_text()
        self.assertIn("10%%", text)
        self.assertEqual(sum(line.startswith('Exec="') for line in text.splitlines()), 4)
        self.assertIn(" --login\n", text)
        self.assertIn(" --chat\n", text)
        if shutil.which("desktop-file-validate"):
            subprocess.run(["desktop-file-validate", self.shortcut], check=True)
        with self.assertRaises(FileExistsError):
            builder.shortcut(self.tmp / "other", remove=True)
        builder.shortcut(root, remove=True)
        self.assertFalse(self.shortcut.exists())
        with self.assertRaises(ValueError):
            builder.desktop_entry(self.tmp / "path\nExec=unexpected")

    def test_leave_unmanaged_shortcut_alone(self):
        self.shortcut.parent.mkdir(parents=True)
        self.shortcut.write_text("mine")
        for remove in (True, False):
            with self.assertRaises(FileExistsError):
                builder.shortcut(self.tmp, remove)
        self.assertEqual(self.shortcut.read_text(), "mine")
        self.shortcut.unlink()
        self.shortcut.symlink_to(self.tmp / "elsewhere")
        with self.assertRaises(FileExistsError):
            builder.shortcut(self.tmp)

    def test_pkgbuild_uses_the_same_inputs(self):
        result = subprocess.run(
            ["bash", "-c", 'source ./PKGBUILD && printf "%s\\n" "${source[@]}" "${sha256sums[@]}"'],
            cwd=ROOT, check=True, text=True, capture_output=True)
        sources = (builder.WIN, builder.LIN)
        self.assertEqual(result.stdout.splitlines(),
                         [url + name for name, url, _ in sources] + [sha for _, _, sha in sources])


if __name__ == "__main__":
    unittest.main()
