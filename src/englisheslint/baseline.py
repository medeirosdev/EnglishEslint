"""Report only new problems: baseline files (--baseline) and changed lines (--diff)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path

from englisheslint.models import Issue, LintReport

_VERSION = 1


class BaselineError(Exception):
    """The baseline file or the git reference could not be used."""


def _issue_path(issue: Issue, report: LintReport, base_dir: Path) -> str:
    path = os.path.relpath(Path(issue.path or report.path).resolve(), base_dir.resolve())
    return Path(path).as_posix()


def _fingerprint(issue: Issue) -> str:
    # Line numbers and measured values change with unrelated edits, so neither is part of the identity.
    content = issue.excerpt or issue.section
    raw = "\x1f".join((issue.rule_id, issue.match.lower(), " ".join(content.split())))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def write_baseline(path: Path, reports: list[LintReport]) -> int:
    files: dict[str, Counter] = {}
    for report in reports:
        for issue in report.issues:
            counter = files.setdefault(_issue_path(issue, report, path.parent), Counter())
            counter[f"{issue.rule_id}:{_fingerprint(issue)}"] += 1
    payload = {"version": _VERSION, "files": {f: dict(sorted(c.items())) for f, c in sorted(files.items())}}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return sum(sum(c.values()) for c in files.values())


class Baseline:
    """Known issues. Each recorded occurrence hides one matching issue."""

    def __init__(self, path: Path) -> None:
        self.dir = path.parent
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["version"] != _VERSION:
                raise BaselineError(f"Unsupported baseline version in {path}")
            self.known = {f: Counter(entries) for f, entries in data["files"].items()}
        except OSError as exc:
            raise BaselineError(f"Cannot read baseline {path}: {exc.strerror}") from exc
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise BaselineError(f"Invalid baseline file {path}") from exc

    def is_new(self, issue: Issue, report: LintReport) -> bool:
        known = self.known.get(_issue_path(issue, report, self.dir))
        key = f"{issue.rule_id}:{_fingerprint(issue)}"
        if known and known[key] > 0:
            known[key] -= 1
            return False
        return True


def _git(directory: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", "-C", str(directory), *args],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as exc:
        raise BaselineError("--diff needs git, which was not found") from exc


class ChangedLines:
    """Lines that differ between the merge base with ``ref`` and the working tree."""

    def __init__(self, ref: str) -> None:
        self.ref = ref
        self._commits: dict[str, str] = {}
        self._cache: dict[Path, list[tuple[int, int]] | None] = {}

    def _commit(self, directory: Path) -> str:
        top = _git(directory, "rev-parse", "--show-toplevel")
        if top.returncode != 0:
            raise BaselineError(f"--diff: {directory} is not inside a git repository")
        root = top.stdout.strip()
        if root not in self._commits:
            commit = _git(directory, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{self.ref}^{{commit}}")
            if commit.returncode != 0:
                raise BaselineError(f"--diff: unknown git reference '{self.ref}'")
            sha = commit.stdout.strip()
            base = _git(directory, "merge-base", sha, "HEAD")
            self._commits[root] = base.stdout.strip() if base.returncode == 0 else sha
        return self._commits[root]

    def ranges(self, path: Path) -> list[tuple[int, int]] | None:
        """Changed (first, last) line ranges, or None when the whole file is new."""
        path = path.resolve()
        if path not in self._cache:
            commit = self._commit(path.parent)
            if _git(path.parent, "ls-files", "--error-unmatch", "--", path.name).returncode != 0:
                self._cache[path] = None
                return None
            diff = _git(path.parent, "diff", "--no-ext-diff", "--no-color", "-U0", commit, "--", path.name)
            if diff.returncode != 0:
                raise BaselineError(f"--diff: {diff.stderr.strip()}")
            ranges = []
            for m in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff.stdout, re.MULTILINE):
                first, count = int(m.group(1)), int(m.group(2) or 1)
                if count:
                    ranges.append((first, first + count - 1))
            self._cache[path] = ranges
        return self._cache[path]

    def is_new(self, issue: Issue, report: LintReport) -> bool:
        ranges = self.ranges(Path(issue.path or report.path))
        last = issue.end_line or issue.line
        return ranges is None or any(a <= last and issue.line <= b for a, b in ranges)
