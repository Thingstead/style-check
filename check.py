"""Run project-owned formatters and linters in check mode."""

import argparse
import subprocess
import sys
from pathlib import Path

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


def run_check(name):
    command = COMMANDS[name].copy()
    if name in ("ruff", "ruff-format") and Path(".venv/bin/ruff").is_file():
        command[0] = ".venv/bin/ruff"
    if name in TRACKED:
        paths = subprocess.check_output(
            ["git", "ls-files", "-z", "--", *TRACKED[name]], text=True
        )
        files = ["./" + path for path in paths.split("\0") if path]
        if not files:
            print("No matching tracked files", file=sys.stderr)
            return False
        command.extend(files)
    if name == "gofmt":
        # gofmt -l exits successfully even when files would change.
        result = subprocess.run(command, check=False, stdout=subprocess.PIPE, text=True)
        print(result.stdout, end="")
        return result.returncode == 0 and not result.stdout
    return subprocess.run(command, check=False).returncode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checks", nargs="+", help=", ".join(COMMANDS))
    names = " ".join(parser.parse_args().checks).split()
    if not names or set(names) - COMMANDS.keys():
        parser.error("Choose checks from " + ", ".join(COMMANDS))
    failures = []
    for name in dict.fromkeys(names):
        print(f"Running {name}", flush=True)
        try:
            if run_check(name):
                continue
        except (OSError, subprocess.CalledProcessError) as error:
            print(error, file=sys.stderr)
        failures.append(name)
    if failures:
        print("Failed checks: " + ", ".join(failures), file=sys.stderr)
        return 1
    print("All selected checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
