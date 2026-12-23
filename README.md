# Shared GitHub Actions workflows

Reusable workflows for the somethingwithproof repositories. Each repository
keeps a short caller that sets its own triggers and grants permissions; the
logic lives here.

Pin callers to a full commit SHA of this repository, never `@main`, so a push
here cannot change CI everywhere at once. Dependabot's `github-actions`
updates move the pin.

## Dependabot auto-merge

Merges open Dependabot pull requests only when the check command succeeds,
at least one check reports success, and all other checks succeed, skip, or
report a neutral result. Every update must be a semver patch or minor.
A 0.x minor bump counts as major.

GitHub does not start push workflows for merges made with `GITHUB_TOKEN`, so
the merged commit would otherwise reach the default branch untested. Each
scheduled run therefore starts any file in `ci-workflows` (default `ci.yml`)
that has no run for the default branch head. Each one needs a
`workflow_dispatch` trigger. The job fails until CI starts, but it still merges
pull requests that pass. A run with any outcome counts, so a commit whose CI
failed or was cancelled is not started again.

Version 2 requires `actions: write` in the caller. A version 1 caller that
moves its pin without adding the permission fails at startup.

```yaml
name: Dependabot auto-merge
"on":
  schedule:
    - cron: "17,47 * * * *"
  workflow_dispatch:
permissions: {}
concurrency:
  group: dependabot-auto-merge
  cancel-in-progress: false
jobs:
  merge:
    permissions:
      contents: write
      pull-requests: write
      checks: read
      actions: write
    uses: somethingwithproof/.github/.github/workflows/dependabot-auto-merge.yml@<sha> # v2.0.0
    with:
      ci-workflows: ci.yml
```

## CodeQL

Interpreted languages and Rust run with `build-mode: none`; other compiled ones use
autobuild. Pass `runs-on: macos-latest` for Swift.

```yaml
name: CodeQL
"on":
  push:
    branches: [main]
  pull_request:
  schedule:
    - cron: "30 1 * * 1"
permissions: {}
jobs:
  codeql:
    permissions:
      actions: read
      contents: read
      security-events: write
    uses: somethingwithproof/.github/.github/workflows/codeql.yml@<sha> # main
    with:
      languages: '["python"]'
```

## Scorecard

Call `scorecard.yml` from a job with `contents: read`, `actions: read`,
`security-events: write` and `id-token: write`. Keep the schedule and default
branch filter in the caller. The job publishes results to OpenSSF and uploads
SARIF to GitHub.

## Rust analysis

Call `rust-sonar.yml` with `contents: read` and pass only the `SONAR_TOKEN`
secret. The workflow skips Dependabot and fork pull requests. It runs Clippy
and collects workspace coverage with the committed Cargo lockfile.

## Cacti plugins

Call `plugin-workflow-lint.yml` to run the plugin's `tests/lint-workflows.sh`
and `plugin-reuse.yml` to check licensing. Both jobs need `contents: read`.

After checkout, use `actions/plugin-lint` with a space-separated `paths`
input such as `*.php include/*.php`. Each pattern must match a file.
The action installs PHP 8.0 for the lint step.

After PHP and Composer setup, use `actions/plugin-pest` with `id: pest`.
It checks out the pinned Cacti harness in `ci-tools` and installs it under
the runner's temporary directory. Pass `${{ steps.pest.outputs.bin }}` to
test steps as the `CACTI_PEST_BIN` environment variable.

### Community plugin decisions

Keep the seven plugins below in their SomethingWithProof repositories.
Use the listed slug for the Cacti installation directory and keep each
plugin's existing PHP namespace, database names and graph identifiers.
A future rename needs a migration plan for existing installations.
Cacti maintainers decide whether to adopt a plugin and which name and
test harness to use upstream. Those decisions remain open.

Use the [shared Pest action](actions/plugin-pest/action.yml) for the
community builds. Its [pinned Composer lockfile](https://github.com/Cacti/cacti/blob/f3ff777992875740e4665fedfe2eff8335f5b894/tests/tools/plugin-harness/composer.lock)
keeps the test tools independent of the Cacti version under test.
Check the PHP 8.2 through 8.5 jobs on both Cacti 1.2.31 and 1.2.x before
changing the harness. The linked runs show the combinations tested
for each plugin.

| Installation slug | Name decision | Harness decision | Proposal tracker | Example run |
|---|---|---|---|---|
| [`cloud`](https://github.com/somethingwithproof/plugin_cloud) | [#11](https://github.com/somethingwithproof/plugin_cloud/issues/11) | [#12](https://github.com/somethingwithproof/plugin_cloud/issues/12) | [#15](https://github.com/somethingwithproof/plugin_cloud/issues/15) | [CI](https://github.com/somethingwithproof/plugin_cloud/actions/runs/49700600959) |
| [`fabric`](https://github.com/somethingwithproof/plugin_fabric) | [#10](https://github.com/somethingwithproof/plugin_fabric/issues/10) | [#11](https://github.com/somethingwithproof/plugin_fabric/issues/11) | [#27](https://github.com/somethingwithproof/plugin_fabric/issues/27) | [CI](https://github.com/somethingwithproof/plugin_fabric/actions/runs/49728298106) |
| [`gpu`](https://github.com/somethingwithproof/plugin_gpu) | [#11](https://github.com/somethingwithproof/plugin_gpu/issues/11) | [#12](https://github.com/somethingwithproof/plugin_gpu/issues/12) | [#28](https://github.com/somethingwithproof/plugin_gpu/issues/28) | [CI](https://github.com/somethingwithproof/plugin_gpu/actions/runs/49715196541) |
| [`hpcsched`](https://github.com/somethingwithproof/plugin_hpcsched) | [#10](https://github.com/somethingwithproof/plugin_hpcsched/issues/10) | [#11](https://github.com/somethingwithproof/plugin_hpcsched/issues/11) | [#28](https://github.com/somethingwithproof/plugin_hpcsched/issues/28) | [CI](https://github.com/somethingwithproof/plugin_hpcsched/actions/runs/49703147957) |
| [`pfs`](https://github.com/somethingwithproof/plugin_pfs) | [#9](https://github.com/somethingwithproof/plugin_pfs/issues/9) | [#10](https://github.com/somethingwithproof/plugin_pfs/issues/10) | [#29](https://github.com/somethingwithproof/plugin_pfs/issues/29) | [CI](https://github.com/somethingwithproof/plugin_pfs/actions/runs/49726856224) |
| [`redfish`](https://github.com/somethingwithproof/plugin_redfish) | [#12](https://github.com/somethingwithproof/plugin_redfish/issues/12) | [#13](https://github.com/somethingwithproof/plugin_redfish/issues/13) | [#43](https://github.com/somethingwithproof/plugin_redfish/issues/43) | [CI](https://github.com/somethingwithproof/plugin_redfish/actions/runs/49730031547) |
| [`smokeping`](https://github.com/somethingwithproof/plugin_smokeping) | [#11](https://github.com/somethingwithproof/plugin_smokeping/issues/11) | [#12](https://github.com/somethingwithproof/plugin_smokeping/issues/12) | [#13](https://github.com/somethingwithproof/plugin_smokeping/issues/13) | [CI](https://github.com/somethingwithproof/plugin_smokeping/actions/runs/49088232957) |

Run `python3 -m unittest discover -s tests -p test_plugin_pest.py -v`
from this repository to check the installation step offline. A Composer
stand-in checks that both manifest files reach the temporary directory.
The tests also check that a failed validation or install leaves the Pest
output unset. The hosted jobs exercise the real installation.
