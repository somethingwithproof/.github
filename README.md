# Shared GitHub Actions workflows

Reusable workflows for the somethingwithproof repositories. Each repository
keeps a short caller that sets its own triggers and grants permissions; the
logic lives here.

Pin callers to a full commit SHA of this repository, never `@main`, so a push
here cannot change CI everywhere at once. Dependabot's `github-actions`
updates move the pin.

## Dependabot auto-merge

Merges open Dependabot pull requests when every check passes and every update
is a semver patch or minor. A 0.x minor bump counts as major.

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
