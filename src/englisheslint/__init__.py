"""EnglishEslint — deterministic linter for clear, human academic English."""

from englisheslint.config import LintConfig, get_profile
from englisheslint.engine import lint_file, lint_text
from englisheslint.models import Issue, LintReport, Severity

__version__ = "0.3.0"

__all__ = [
    "__version__",
    "Issue",
    "LintConfig",
    "LintReport",
    "Severity",
    "get_profile",
    "lint_file",
    "lint_text",
]
