import os
import subprocess
import sys
import unittest
from pathlib import Path


class StoreEncodingTest(unittest.TestCase):
    def run_with_locale(self, script, locale_name):
        source_path = Path(__file__).resolve().parents[1] / "src"
        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                "-X",
                "utf8=0",
                "-c",
                script,
                str(source_path),
            ],
            check=False,
            text=True,
            capture_output=True,
            env=dict(os.environ, LC_ALL=locale_name, PYTHONCOERCECLOCALE="0"),
        )
        if proc.returncode == 77:
            self.skipTest("Requested test locale is not installed")
        self.assertEqual(proc.returncode, 0, proc.stderr)

    @unittest.skipIf(sys.platform == "win32", "C locale encoding is platform-specific")
    def test_explicit_utf8_under_ascii_locale(self):
        self.run_with_locale(
            r"""
import locale, pathlib, sys
from tempfile import TemporaryDirectory
sys.path.insert(0, sys.argv[1])
import json_store
if locale.getencoding().lower() not in ("ascii", "us-ascii", "ansi_x3.4-1968"):
    sys.exit(77)
with TemporaryDirectory() as d:
    path = pathlib.Path(d) / "data.json"
    store = json_store.open(path, {"ensure_ascii": False}, encoding="utf-8")
    store["\u4e2d\u6587"] = "caf\u00e9"
    assert store.sync()
    assert b'caf\xc3\xa9' in path.read_bytes()
    assert json_store.open(path, encoding="utf-8") == store
    assert store.sync() is False
    escaped = json_store.open(path.with_name("escaped.json"))
    escaped["\u4e2d"] = "plain"
    assert escaped.sync()
    assert json_store.open(escaped.path) == escaped
    assert b'\\u4e2d' in pathlib.Path(escaped.path).read_bytes()
""",
            "C",
        )

    def test_explicit_cp1252_existing_store_and_migration(self):
        import json
        from tempfile import TemporaryDirectory

        import json_store

        with TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.json"
            value = {"city": "München", "cost": "10€"}
            original = json.dumps(value, ensure_ascii=False).encode("cp1252")
            path.write_bytes(original)
            store = json_store.open(path, {"ensure_ascii": False}, encoding="cp1252")
            self.assertEqual(store, value)
            store.sync(force=True)
            self.assertEqual(path.read_bytes(), original)
            # Migrate explicitly, leaving the original file compatible.
            target = Path(folder) / "utf8.json"
            new = json_store.open(target, {"ensure_ascii": False}, encoding="utf-8")
            new.update(store)
            new.sync()
            self.assertEqual(json_store.open(target, encoding="utf-8"), value)
            self.assertEqual(path.read_bytes(), original)

    @unittest.skipIf(sys.platform == "win32", "locale name is POSIX-specific")
    def test_default_preserves_ambiguous_bytes(self):
        self.run_with_locale(
            r"""
import locale, pathlib, sys
from tempfile import TemporaryDirectory
sys.path.insert(0, sys.argv[1])
import json_store
if locale.getencoding().lower() not in ("iso8859-1", "iso-8859-1"):
    sys.exit(77)
with TemporaryDirectory() as d:
    path = pathlib.Path(d) / "legacy.json"
    original = b'{"city": "M\xc3\xbcnchen"}'
    path.write_bytes(original)
    default = json_store.open(path, {"ensure_ascii": False})
    assert default["city"] == "M\u00c3\u00bcnchen"
    default.sync(force=True)
    assert path.read_bytes() == original
""",
            "en_US.ISO8859-1",
        )
