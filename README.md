# Thingstead style check

Thingstead Style Check runs the same checks locally and in a GitHub Actions composite step.
Each project installs its pinned tools and dependencies first. Use Python 3.10+
on Linux or macOS. Run once per project directory in a monorepo.

From the Thingstead workspace, try the Python template after its usual uv sync.

```sh
cd template-mcp-python
python3 ../style-check/check.py
python3 ../style-check/check.py --base origin/main
python3 ../style-check/check.py ruff-format ruff actionlint
```

## GitHub Actions

After the first release, add this step after checkout and project setup.
For Python, install Ruff in the project's virtual environment or on PATH.
Use a job with read-only contents access and no secrets. Project plugins can
execute code. Pin the action to a reviewed release commit SHA for production.

```yaml
- uses: Thingstead/style-check@v1.0.0
  with:
    checks: ruff-format ruff
    working-directory: .
```

For an advisory pilot, add `continue-on-error: true` to the step.
Keep existing required checks until the replacement has equivalent coverage.

## Automatic detection and pull requests

Omit `checks` or use `auto` to infer tools from tracked files. In the selected
directory, package dependencies and configuration select ESLint and Prettier,
Ruff configuration or a Ruff reference in pyproject.toml selects both Python
checks, and go.mod and Cargo.toml select their respective formatters.
Workflow files select actionlint. Shell files select both shell tools.
A .tofu file or .opentofu-version selects OpenTofu, otherwise .tf files
select Terraform. For repositories that use OpenTofu with only .tf files,
set `checks: tofu`. Explicit check names replace detection. A project with
no detected checks fails so a setup mistake is visible.

For a pull request, fetch history and pass the base commit. The example
assumes Go is installed on the runner.

```yaml
- uses: actions/checkout@v6
  with:
    fetch-depth: 0
- uses: Thingstead/style-check@v1.0.0
  with:
    checks: gofmt
    base: ${{ github.event.pull_request.base.sha }}
```

The optional `base` input (CLI `--base`) compares the working tree with the
merge base of HEAD and that revision. Missing history fails the run. New
files must be staged. Deleted files are skipped. Changes to recognized
configuration or lockfiles trigger full checks in the selected directory.
Rust changes run cargo fmt across the workspace. Omit the base on main for
full coverage. Each step writes a per-check table to the GitHub job summary.

## Supported checks

| Checks | Scope and prerequisites |
| --- | --- |
| prettier, eslint | Local node_modules/.bin binaries. Prettier checks supported tracked files except coverage and dist. ESLint checks tracked JS and TS files, including tests. |
| ruff-format, ruff | Project .venv/bin/ruff or ruff on PATH. Uses project discovery. |
| gofmt | Tracked Go files outside vendor. |
| shellcheck, shfmt | Tracked .sh and .bash files. |
| actionlint | Run from the repository root. Install ShellCheck for embedded scripts. |
| terraform, tofu | Recursive fmt checks. Select the tool the project uses. |
| rustfmt | cargo fmt for the workspace. Install the rustfmt component. |

Tracked-file checks require Git and examine working tree contents. Stage new files
to include them. Other tools use their own discovery and ignore rules.
An unknown check, missing binary, empty tracked selection or violation fails the run.
The runner never requests fixes. Run project fix commands separately.

With Git and gofmt installed, run `python3 -m unittest -v` here to test the runner. The smoke workflow exercises
the composite step with a small Go fixture.

## Releases

The main branch publishes GitHub releases after the tests pass. Use a
`fix:` commit for a patch or `feat:` for a minor release. Put breaking changes
in a `BREAKING CHANGE:` footer to trigger a major release. The first feature
release is v1.0.0. The release job uses Node 24 and the repository's built-in
GitHub token. It needs permission to write tags, releases and a version commit
on main. The Python action has no Node dependency at runtime.

Semantic-release updates [the changelog](docs/CHANGELOG.md), package version
and lockfile, then publishes a full `vX.Y.Z` tag and GitHub release.
No npm package or floating major tag is published. To retry, run **Test and
release** on main after resolving the failure. Check existing tags and GitHub
releases first. If a tag already exists, complete the corresponding release
using that tag.

A Marketplace listing is a separate maintainer step. Follow
[GitHub's publication guide](https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace)
to review the listing, choose categories and publish the action.
