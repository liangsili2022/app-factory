"""Gate 3: Adversarial Review & CSO Security Gate (gstack /review & /cso style).

Performs:
1. CSO Secret & Credential Leak Scan (OWASP / Zero-Leak Red Line).
2. Code review document inspection (ensures no unaddressed Critical/High issues).
"""

import os
import re
from typing import List, Tuple


# Regex patterns for detecting potential credential leaks.
# Hyphen in the Google class is literal so the range cannot be misread.
SECRET_PATTERNS = [
    (r"sk-[a-zA-Z0-9]{20,}", "OpenAI/CPA Secret Key"),
    (r"ghp_[a-zA-Z0-9]{36,}", "GitHub Personal Access Token"),
    (r"xox[baprs]-[0-9a-zA-Z]{10,}", "Slack Token"),
    (r"AIza[0-9A-Za-z_\-]{35}", "Google API Key"),
    (r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", "Private Key Header"),
]

SCAN_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".swift", ".dart",
    ".yaml", ".yml", ".json", ".toml", ".sh", ".bash", ".zsh", ".rb", ".go",
    ".rs", ".gradle", ".plist", ".xml", ".env",
}

SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", ".superpowers", ".gstack",
    "__pycache__", "dist", "build", ".tox", ".mypy_cache", ".pytest_cache",
    "coverage", "htmlcov", "target", ".next", "Pods", "vendor",
}

_MAX_SCAN_BYTES = 1_000_000
_EMPTY_FINDINGS = {"none", "none.", "n/a", "na", "no", "-", "无", "无。"}


def _should_scan(filename: str) -> bool:
    name = filename.lower()
    if name.endswith((".example", ".sample", ".template")):
        return False
    if name.startswith(".env") and "example" in name:
        return False
    if name == ".env" or name.startswith(".env."):
        return True
    return any(name.endswith(ext) for ext in SCAN_EXTENSIONS)


def scan_for_secrets(project_dir: str) -> List[str]:
    """Scan source and env files for secret-shaped tokens.

    Findings name the file and the pattern. They do not include the matched text.
    """
    findings = []
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(root, d))]
        for filename in files:
            if not _should_scan(filename):
                continue
            path = os.path.join(root, filename)
            if os.path.islink(path):
                continue
            try:
                if os.path.getsize(path) > _MAX_SCAN_BYTES:
                    continue
                with open(path, "r", encoding="utf-8", errors="ignore") as handle:
                    content = handle.read()
            except OSError:
                continue
            rel_path = os.path.relpath(path, project_dir)
            for pattern, name in SECRET_PATTERNS:
                try:
                    matched = re.search(pattern, content)
                except re.error as exc:
                    findings.append(f"Security scanner pattern error ({name}): {exc}")
                    continue
                if matched:
                    findings.append(f"Security Alert: {name} found in {rel_path}")
    return findings


def _review_errors(review_text: str) -> List[str]:
    """Read docs/REVIEW.md in the shape written by templates/REVIEW.template.md."""
    errors = []
    if "[passed | failed]" in review_text.lower():
        errors.append("docs/REVIEW.md status is still the template placeholder [PASSED | FAILED]")

    normalized = re.sub(r"[*_`]", "", review_text.lower()).replace("[passed | failed]", "")
    if re.search(r"status\s*:\s*failed\b", normalized):
        errors.append("docs/REVIEW.md status is FAILED")

    section = None
    for line in review_text.splitlines():
        heading = re.match(r"^#{1,6}\s+(.*)$", line.strip())
        if heading:
            title = heading.group(1).strip().lower()
            if title.startswith("critical"):
                section = "Critical"
            elif title.startswith("high"):
                section = "High"
            else:
                section = None
            continue
        bullet = re.match(r"^[-*]\s+(.*)$", line.strip())
        if section and bullet:
            item = bullet.group(1).strip()
            if item and item.lower() not in _EMPTY_FINDINGS:
                errors.append(f"Unresolved {section} finding in docs/REVIEW.md: {item}")

    lowered = review_text.lower()
    for tag in ("[critical]", "[high]"):
        if tag in lowered:
            errors.append(f"Unresolved {tag} marker in docs/REVIEW.md")
    return errors


def run_gate3(project_dir: str) -> Tuple[bool, List[str]]:
    """Execute Gate 3 security audit and review validation."""
    errors = []
    secret_issues = scan_for_secrets(project_dir)
    if secret_issues:
        errors.append("Gate 3 CSO audit failed: Potential secret leaks detected:")
        errors.extend(["  - " + issue for issue in secret_issues])

    review_path = os.path.join(project_dir, "docs", "REVIEW.md")
    if os.path.isfile(review_path):
        with open(review_path, "r", encoding="utf-8") as handle:
            errors.extend(_review_errors(handle.read()))

    return len(errors) == 0, errors
