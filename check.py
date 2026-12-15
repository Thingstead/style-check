"""Run project-owned formatters and linters in check mode."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from selection import changed_paths, detect, full_scope, git_paths

COMMANDS = {
    "prettier": ["node_modules/.bin/prettier", "--check", "--ignore-unknown"],
    "eslint": ["node_modules/.bin/eslint", "--no-fix"],
    "ruff-format": ["ruff", "format", "--check", "."],
    "ruff": ["ruff", "check", "--no-fix", "."],
    "actionlint": ["actionlint"],
    "terraform": ["terraform", "fmt", "-check", "-recursive"],
    "tofu": ["tofu", "fmt", "-check", "-recursive"],
    "rustfmt": ["cargo", "fmt", "--all", "--", "--check"],
    "gofmt": ["gofmt", "-l"],
    "shellcheck": ["shellcheck"],
    "shfmt": ["shfmt", "-d"],
}
TRACKED = {
    "prettier": ["*", ":(exclude)**/coverage/**", ":(exclude)**/dist/**"],
    "eslint": ["*.js", "*.jsx", "*.ts", "*.tsx", "*.mjs", "*.cjs"],
    "gofmt": ["*.go", ":(exclude)**/vendor/**"],
    "shellcheck": ["*.sh", "*.bash"],
    "shfmt": ["*.sh", "*.bash"],
}


DIFF_PATTERNS = {
    "ruff": ["*.py", "*.pyi", "*.ipynb"],
    "ruff-format": ["*.py", "*.pyi", "*.ipynb"],
    "actionlint": [".github/workflows/*.yml", ".github/workflows/*.yaml"],
    "rustfmt": ["*.rs"],
    "terraform": ["*.tf", "*.tfvars", "*.tftest.hcl"],
    "tofu": ["*.tf", "*.tfvars", "*.tofu", "*.tofutest.hcl", "*.tftest.hcl"],
}


def run_check(name, changed=None):
    command = COMMANDS[name].copy()
    if name in ("ruff", "ruff-format") and Path(".venv/bin/ruff").is_file():
        command[0] = ".venv/bin/ruff"
    if name in TRACKED or changed is not None:
        patterns = TRACKED.get(name) or DIFF_PATTERNS[name]
        paths = git_paths("ls-files", "-z", "--", *patterns)
        if changed is not None:
            paths = [p for p in paths if p in changed and Path(p).is_file()]
            if not paths:
                return None
        if not paths:
            print("No matching tracked files", file=sys.stderr)
            return False
        files = ["./" + path for path in paths]
        if name in TRACKED or name == "actionlint":
            command.extend(files)
        elif name.startswith("ruff"):
            command[-1:] = ["--force-exclude", *files]
        elif name in ("terraform", "tofu"):
            results = [
                subprocess.run([name, "fmt", "-check", path], check=False).returncode
                for path in files
            ]
            return not any(results)
        # Cargo owns module discovery. Check the workspace after a Rust change.
    if name == "gofmt":
        # gofmt -l exits successfully even when files would change.
        result = subprocess.run(command, check=False, stdout=subprocess.PIPE, text=True)
        print(result.stdout, end="")
        return result.returncode == 0 and not result.stdout
    return subprocess.run(command, check=False).returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checks", nargs="*", help=", ".join(COMMANDS))
    parser.add_argument(
        "--base",
        help="Compare the working tree with the merge base of this revision and HEAD",
    )
    args = parser.parse_args()
    names = " ".join(args.checks).split() or ["auto"]
    try:
        if names == ["auto"]:
            names = list(detect())
            if not names:
                parser.error("No checks detected. Specify checks explicitly.")
        if set(names) - COMMANDS.keys():
            parser.error("Choose checks from " + ", ".join(COMMANDS))
        changed = changed_paths(args.base) if args.base else None
        if changed is not None and full_scope(changed):
            print("Configuration changed. Running full checks.")
            changed = None
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    failures = []
    rows = []
    skipped = 0
    for name in dict.fromkeys(names):
        print(f"Running {name}", flush=True)
        try:
            result = run_check(name, changed)
        except (OSError, subprocess.CalledProcessError) as error:
            print(error, file=sys.stderr)
            result = False
        status = {None: "Skipped (no changes)", True: "Passed", False: "Failed"}[result]
        print(f"{name}: {status}", flush=True)
        rows.append(f"| {name} | {status} |")
        if result is None:
            skipped += 1
        if result is False:
            failures.append(name)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as output:
            print(
                "### Thingstead style check",
                "",
                "| Check | Result |",
                "| --- | --- |",
                *rows,
                sep="\n",
                file=output,
            )
    if failures:
        print("Failed checks: " + ", ".join(failures), file=sys.stderr)
        return 1
    print(f"{len(rows) - skipped} passed, {skipped} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
