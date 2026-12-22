import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import automatic_mode as mode  # noqa: E402
import install  # noqa: E402


class SetupTests(unittest.TestCase):
    def setUp(self):
        lab = tempfile.TemporaryDirectory()
        self.addCleanup(lab.cleanup)
        self.root = Path(lab.name) / "测试 帐户"
        self.root.mkdir()
        self.home = self.root / ".codex"
        self.global_file = self.home / "AGENTS.md"
        self.db = self.root / ".business-memory"
        mock = patch.object(Path, "home", return_value=self.root)
        mock.start()
        self.addCleanup(mock.stop)

    def test_new_default_home_and_duplicate_install(self):
        install.install(self.home)
        install.install(self.home)
        target = self.root / ".agents/skills/business-memory"
        self.assertTrue((target / "SKILL.md").exists())
        self.assertFalse(self.global_file.exists())
        self.assertFalse(self.db.exists())
        self.assertEqual(len(install.FILES), len([p for p in target.rglob("*") if p.is_file()]))

    def test_legacy_path_wins(self):
        target = self.home / "skills/business-memory"
        target.mkdir(parents=True)
        self.assertEqual(mode.skill_path(self.home), target)
        (self.root / ".agents/skills/business-memory").mkdir(parents=True)
        with self.assertRaises(ValueError):
            install.install(self.home)

    def test_reversible(self):
        install.install(self.home)
        self.home.mkdir(exist_ok=True)
        for original in ("已有规则", "保留\r\n", ""):
            self.global_file.write_bytes(original.encode())
            mode.configure(self.home, True)
            mode.configure(self.home, True)
            self.assertEqual(self.global_file.read_text(encoding="utf8").count(mode.START), 1)
            mode.configure(self.home, False)
            self.assertEqual(self.global_file.read_bytes(), original.encode())

    def test_unknown_settings_are_not_overwritten(self):
        install.install(self.home)
        self.home.mkdir(exist_ok=True)
        (self.home / "AGENTS.override.md").write_text("override", encoding="utf8")
        with self.assertRaises(ValueError):
            mode.configure(self.home, True)
        self.assertFalse(self.global_file.exists())

    def test_check_isolated_and_detects_missing_files(self):
        install.install(self.home)
        mode.configure(self.home, True)
        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.dict(os.environ, {"BUSINESS_MEMORY_HOME": str(self.db)}),
        ):
            self.assertTrue(install.check(self.home))
            self.assertFalse(self.db.exists())
            (mode.skill_path(self.home) / "scripts/auto.py").unlink()
            with self.assertRaises(ValueError):
                install.check(self.home)

    def test_windows_line_endings_are_not_a_custom_version(self):
        install.install(self.home)
        file = mode.skill_path(self.home) / "SKILL.md"
        file.write_bytes(file.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assertIn("Same version", install.install(self.home))

    def test_modified_copy_survives_upgrade(self):
        install.install(self.home)
        file = mode.skill_path(self.home) / "SKILL.md"
        file.write_bytes(b"custom")
        with self.assertRaises(FileExistsError):
            install.install(self.home, True)
        self.assertEqual(file.read_bytes(), b"custom")

    def test_menu_and_cli(self):
        env = dict(
            os.environ, CODEX_HOME=str(self.root / "custom"), BUSINESS_MEMORY_HOME=str(self.db)
        )

        def run(*args, option=""):
            result = subprocess.run(
                [sys.executable, "-X", "utf8", str(ROOT / "install.py"), *args],
                env=env,
                encoding="utf8",
                input=option + "\n",
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

        run("--menu", option="5")
        target = self.root / "custom/AGENTS.md"
        self.assertFalse(target.exists())
        run("--menu", option="1")
        self.assertIn(mode.START, target.read_text(encoding="utf8"))
        self.assertIn("enabled", run("--check"))
        run("--menu", option="4")
        self.assertNotIn(mode.START, target.read_text(encoding="utf8"))
        self.assertFalse(self.db.exists())
