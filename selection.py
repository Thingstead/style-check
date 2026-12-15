"""Choose checks and their scope without executing repository configuration."""

import json
import os
import subprocess
from pathlib import Path


def git_paths(*args):
    result = subprocess.check_output(["git", *args])
    return [os.fsdecode(s) for s in result.split(b"\0") if s]


def changed_paths(base):
    # Resolve untrusted input as a revision before passing it to other commands.
    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", base + "^{commit}"],
        text=True,
    ).strip()
    ancestor = subprocess.check_output(
        ["git", "merge-base", commit, "HEAD"], text=True
    ).strip()
    return set(
        git_paths(
            "diff",
            "--name-only",
            "-z",
            "--relative",
            "--no-renames",
            ancestor,
            "--",
            ".",
        )
    )


def detect():
    files = git_paths("ls-files", "-z", "--", ".")
    root = {p for p in files if "/" not in p}
    package = (
        json.loads(Path("package.json").read_text()) if "package.json" in root else {}
    )
    deps = set(package.get("dependencies", {})) | set(
        package.get("devDependencies", {})
    )
    if (
        "prettier" in deps
        or "prettier" in package
        or any(p.startswith((".prettierrc", "prettier.config.")) for p in root)
    ):
        yield "prettier"
    if (
        "eslint" in deps
        or "eslintConfig" in package
        or any(p.startswith((".eslintrc", "eslint.config.")) for p in root)
    ):
        yield "eslint"
    if root & {".ruff.toml", "ruff.toml"} or (
        "pyproject.toml" in root and "ruff" in Path("pyproject.toml").read_text()
    ):
        yield "ruff-format"
        yield "ruff"
    if "go.mod" in root:
        yield "gofmt"
    if "Cargo.toml" in root:
        yield "rustfmt"
    if any(
        p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml"))
        for p in files
    ):
        yield "actionlint"
    if any(p.endswith((".sh", ".bash")) for p in files):
        yield "shellcheck"
        yield "shfmt"
    if any(p.endswith(".tofu") for p in files) or ".opentofu-version" in root:
        yield "tofu"
    elif any(p.endswith(".tf") for p in files):
        yield "terraform"


def full_scope(paths):
    # Configuration and dependency changes can affect every source file.
    return any(
        Path(p).name.startswith(
            (
                ".eslint",
                "eslint.config.",
                "prettier.config.",
                ".prettier",
                ".gitignore",
                ".editorconfig",
                ".shellcheck",
                "rustfmt.",
                ".rustfmt.",
                "actionlint.",
            )
        )
        or Path(p).name
        in {
            "pyproject.toml",
            "ruff.toml",
            ".ruff.toml",
            "package.json",
            "package-lock.json",
            "pnpm-lock.yaml",
            "yarn.lock",
            "uv.lock",
            "Cargo.toml",
            "Cargo.lock",
            "go.mod",
            "go.sum",
        }
        for p in paths
    )
