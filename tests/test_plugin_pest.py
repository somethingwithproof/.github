# SPDX-FileCopyrightText: 2026 Thomas Vincent <thomasvincent@gmail.com>
# SPDX-License-Identifier: MIT

"""Run the shared Pest installation step offline with a mock Composer."""

import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ACTION = Path(__file__).resolve().parents[1] / "actions/plugin-pest/action.yml"

MOCK_COMPOSER = """#!/bin/bash
set -eu
harness="$RUNNER_TEMP/cacti-plugin-harness"
[[ "$1" == "--working-dir=$harness" ]]
for file in composer.json composer.lock; do
    cmp "ci-tools/tests/tools/plugin-harness/$file" "$harness/$file"
done
shift
echo "$1" >> "$RUNNER_TEMP/calls"
case "$1" in
    validate) [[ "$2" == --strict ]] ;;
    install) ;;
    *) exit 2 ;;
esac
if [[ "$1" == "$FAIL_AT" ]]; then exit 17; fi
if [[ "$1" == install ]]; then
    mkdir -p "$harness/vendor/bin"
    touch "$harness/vendor/bin/pest"
fi
"""


class PluginPest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="pest action ")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.runner = root / "runner temp"
        self.runner.mkdir()
        self.checkout = root / "checkout"
        self.output = root / "step output"
        self.output.touch()
        source = self.checkout / "ci-tools/tests/tools/plugin-harness"
        source.mkdir(parents=True)
        (source / "composer.json").write_text('{"name":"test/harness"}')
        (source / "composer.lock").write_text('{"packages":[]}')
        composer = self.runner / "composer"
        composer.write_text(MOCK_COMPOSER)
        composer.chmod(0o700)

    def run_step(self, fail_at="", expected_status=0):
        match = re.search(
            r"^      id: install\n      shell: bash\n      run: \|\n"
            r"((?:        .*\n?|\n)+)",
            ACTION.read_text(),
            re.M,
        )
        self.assertIsNotNone(match, "missing install step")
        result = subprocess.run(
            ["bash", "-c", textwrap.dedent(match[1])],
            cwd=self.checkout,
            env={
                "PATH": f"{self.runner}:/usr/bin:/bin",
                "RUNNER_TEMP": str(self.runner),
                "GITHUB_OUTPUT": str(self.output),
                "FAIL_AT": fail_at,
            },
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, expected_status, result.stderr)
        self.assertFalse((self.checkout / "vendor").exists())
        return (self.runner / "calls").read_text().splitlines()

    def test_installs_locked_harness_outside_checkout(self):
        self.assertEqual(self.run_step(), ["validate", "install"])
        pest = self.runner / "cacti-plugin-harness/vendor/bin/pest"
        self.assertTrue(pest.is_file())
        self.assertEqual(self.output.read_text(), f"bin={pest}\n")

    def test_failed_validation_prevents_install(self):
        self.assertEqual(self.run_step("validate", 17), ["validate"])
        self.assertEqual(self.output.read_text(), "")

    def test_failed_install_does_not_publish_pest(self):
        self.assertEqual(self.run_step("install", 17), ["validate", "install"])
        self.assertEqual(self.output.read_text(), "")


if __name__ == "__main__":
    unittest.main()
