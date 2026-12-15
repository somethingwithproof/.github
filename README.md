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
    uses: somethingwithproof/.github/.github/workflows/dependabot-auto-merge.yml@<sha> # main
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
