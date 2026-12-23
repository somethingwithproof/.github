# SPDX-FileCopyrightText: 2026 Thomas Vincent <thomasvincent@gmail.com>
# SPDX-License-Identifier: MIT

"""Run the reusable auto-merge script offline against a mock gh."""

import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github/workflows/dependabot-auto-merge.yml"
)

MOCK_GH = """#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path
args = sys.argv[1:]
case = os.environ['MOCK_CASE']
if args[:2] == ['pr', 'list']:
    print(json.dumps([{
        'number': 17, 'isDraft': False, 'mergeable': 'MERGEABLE',
        'title': os.environ['MOCK_TITLE'],
        'body': '', 'headRefName': 'dependabot/pip/example-1.2.4',
        'headRefOid': 'a' * 40, 'isCrossRepository': False,
    }]))
elif args[:2] == ['pr', 'checks']:
    states = [] if case == 'empty' else case.split(',')
    print(json.dumps([{'state': state} for state in states]))
    sys.exit(int(os.environ['MOCK_CHECK_EXIT']))
elif args[:2] == ['pr', 'merge']:
    Path(os.environ['MOCK_MERGE_LOG']).write_text(json.dumps(args))
elif args[0] == 'api' and args[1].endswith('/commits/HEAD'):
    print('b' * 40)
elif args[0] == 'api' and 'head_sha=' + 'b' * 40 in args[1]:
    if os.environ['MOCK_RUNS'] == 'error':
        sys.exit(1)
    print(os.environ['MOCK_RUNS'])
elif args[:2] == ['workflow', 'run']:
    if args[3:] != ['--repo', 'offline/fixture']:
        sys.exit(2)
    with open(os.environ['MOCK_DISPATCH_LOG'], 'a') as log:
        log.write(args[2] + '\\n')
    if os.environ['MOCK_DISPATCH_EXIT'] != '0':
        print('HTTP 422: no workflow_dispatch trigger', file=sys.stderr)
        sys.exit(1)
else:
    sys.exit(2)
"""


def script():
    """The Python program embedded in the workflow's run step."""
    match = re.search(r"<<'PY'\n(.*?)\n[ \t]*PY\n", WORKFLOW.read_text(), re.S)
    assert match, "no <<'PY' heredoc in the workflow"
    return textwrap.dedent(match.group(1))


class AutoMerge(unittest.TestCase):
    def run_script(
        self, case, title, check_exit=0, workflows="ci.yml", dispatch_exit=0,
        runs="0",
    ):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            gh = folder / "gh"
            gh.write_text(MOCK_GH)
            gh.chmod(0o700)
            log = folder / "merge.json"
            env = {
                **os.environ,
                "PATH": str(folder) + os.pathsep + os.environ["PATH"],
                "MOCK_CASE": case,
                "MOCK_CHECK_EXIT": str(check_exit),
                "MOCK_TITLE": title,
                "MOCK_MERGE_LOG": str(log),
                "MOCK_DISPATCH_LOG": str(folder / "dispatch"),
                "MOCK_DISPATCH_EXIT": str(dispatch_exit),
                "CI_WORKFLOWS": workflows,
                "MOCK_RUNS": runs,
                "GITHUB_REPOSITORY": "offline/fixture",
            }
            env.pop("DAB_TEST", None)
            result = subprocess.run(
                [sys.executable, "-c", script()],
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            merge = json.loads(log.read_text()) if log.exists() else []
            sent = folder / "dispatch"
            self.dispatched = sent.read_text().split() if sent.exists() else []
            return result, merge

    def test_merges_only_when_every_check_passes(self):
        title = "build(deps): bump example from 1.2.3 to 1.2.4"
        for case in ["SUCCESS", "PENDING", "FAILURE", "ERROR", "CANCELLED",
                     "empty", "SKIPPED", "NEUTRAL", "SKIPPED,NEUTRAL",
                     "SUCCESS,FAILURE", "SUCCESS,PENDING", "SUCCESS,SKIPPED,NEUTRAL"]:
            with self.subTest(case=case):
                result, merge = self.run_script(case, title)
                self.assertEqual(result.returncode, 0, result.stderr)
                if case in ("SUCCESS", "SUCCESS,SKIPPED,NEUTRAL"):
                    index = merge.index("--match-head-commit")
                    self.assertEqual(merge[index + 1], "a" * 40)
                else:
                    self.assertEqual(merge, [])

    def test_rejects_unsuccessful_check_command_even_with_success_output(self):
        for code in (1, 8):
            with self.subTest(code=code):
                result, merge = self.run_script(
                    "SUCCESS", "bump example from 1.2.3 to 1.2.4", check_exit=code
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(merge, [])

    def test_merges_only_patch_and_minor_bumps(self):
        cases = {
            "bump example from 1.2.3 to 1.2.4": True,
            "bump example from 1.2.3 to 1.3.0": True,
            "bump example from 1.2 to 1.2.0.1": True,
            "bump example from 1.2.3 to 2.0.0": False,
            "bump example from 0.4.1 to 0.5.0": False,
            "bump example from 1.2.0 to 1.2": False,
            "bump example from 1.2.4 to 1.2.3": False,
        }
        for title, merged in cases.items():
            with self.subTest(title=title):
                result, merge = self.run_script("SUCCESS", title)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(bool(merge), merged)

    def test_runs_ci_on_the_default_branch_after_a_merge(self):
        title = "bump example from 1.2.3 to 1.2.4"
        result, merge = self.run_script(
            "SUCCESS", title, workflows="ci.yml codeql.yml"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(merge)
        self.assertEqual(self.dispatched, ["ci.yml", "codeql.yml"])

    def test_starts_ci_for_an_untested_head_without_a_new_merge(self):
        result, merge = self.run_script(
            "FAILURE", "bump example from 1.2.3 to 1.2.4"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((merge, self.dispatched), ([], ["ci.yml"]))

    def test_leaves_a_tested_head_alone(self):
        result, _ = self.run_script(
            "FAILURE", "bump example from 1.2.3 to 1.2.4", runs="1"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.dispatched, [])

    def test_fails_when_existing_runs_cannot_be_read(self):
        result, _ = self.run_script(
            "FAILURE", "bump example from 1.2.3 to 1.2.4", runs="error"
        )
        self.assertEqual((result.returncode, self.dispatched), (1, []))

    def test_workflow_passes_its_input_and_permission(self):
        text = WORKFLOW.read_text()
        self.assertIn("CI_WORKFLOWS: ${{ inputs.ci-workflows }}", text)
        self.assertIn("actions: write", text)
        self.assertIn("default: ci.yml", text)

    def test_fails_when_ci_cannot_start_after_a_merge(self):
        result, merge = self.run_script(
            "SUCCESS", "bump example from 1.2.3 to 1.2.4", dispatch_exit=1
        )
        self.assertTrue(merge)
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 422", result.stdout)

    def test_refuses_to_merge_without_a_valid_ci_workflow(self):
        for workflows in ["", "  ", "--ref=other", "../ci.yml", "ci"]:
            with self.subTest(workflows=workflows):
                result, merge = self.run_script(
                    "SUCCESS", "bump example from 1.2.3 to 1.2.4",
                    workflows=workflows,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((merge, self.dispatched), ([], []))


if __name__ == "__main__":
    unittest.main()
