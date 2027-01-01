"""Exercise the actual shell pipeline with faulty exports in isolated copies."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPORTS = Path(os.environ.get("WIRING_REPORTS", ROOT / "reports"))
# Replay the saved KiCad files instead of editing them or calling a real exporter.
CLI = r'''#!/usr/bin/env bash
set -eu
[[ $1 == version ]] && exit 0
while [[ $1 != -o ]]; do shift; done
out=$2
file=${out##*/}
case "$FAULT:$file" in
    missing:Hub.rpt) exit 0 ;;
    command:Pod.xml) exit 42 ;;
    extra:Pod.rpt)
        cat "reports/$file" > "$out"
        echo '[unexpected]: additional error' >> "$out"
        echo '    ; error' >> "$out" ;;
    wrong:Hub.rpt) sed 's/U1 Pin 15/U1 Pin 13/' "reports/$file" > "$out" ;;
    *) cp "reports/$file" "$out" ;;
esac
'''


class Pipeline(unittest.TestCase):
    def run_case(self, fault):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("tests", "docs", "tools"):
                shutil.copytree(ROOT / name, root / name)
            (root / "reports").mkdir()
            files = [REPORTS / f"{name}.{ext}" for name in ("Pod", "Hub")
                     for ext in ("pdf", "rpt", "xml")]
            for saved in files:
                shutil.copyfile(saved, root / "reports" / saved.name)
            cli = root / "kicad-cli"
            cli.write_text(CLI)
            cli.chmod(0o755)
            result = subprocess.run(
                ["bash", "tests/verify.sh"], cwd=root, capture_output=True, text=True,
                env=dict(os.environ, FAULT=fault, PATH=folder + os.pathsep + os.environ["PATH"]))
            for saved in files:
                self.assertEqual(saved.read_bytes(), (root / "reports" / saved.name).read_bytes())
            return result

    def test_valid_replay(self):
        result = self.run_case("none")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_report(self):
        result = self.run_case("missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Hub.rpt", result.stderr)

    def test_failed_export(self):
        self.assertEqual(self.run_case("command").returncode, 42)

    def test_extra_finding_and_wrong_pin(self):
        for fault in ("extra", "wrong"):
            with self.subTest(fault=fault):
                result = self.run_case(fault)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("FAIL: test_erc_findings", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
