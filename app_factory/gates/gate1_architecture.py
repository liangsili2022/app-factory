"""Gate 1: Requirement & Architecture Gate (gstack office-hours & autoplan style).

Verifies that PRD and atomic task breakdown exist with required forcing sections:
- Target User
- Core Value / Problem Statement
- Out of Scope (What NOT to build)
- Measurable Acceptance Criteria
"""

import os
import re
from typing import List, Optional, Tuple


REQUIRED_PRD_SECTIONS = [
    "Target User",
    "Core Value",
    "Out of Scope",
    "Acceptance Criteria",
]

_HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*$")

# Bodies written by `app-factory init`. A heading alone is not a decision.
_PLACEHOLDERS = {
    "target user": "[describe exactly who this app or feature is built for]",
    "core value": "[single, crisp statement of the user problem solved]",
    "out of scope": "[explicit list of features and tangents we will not build in this release]",
}


def _section_body(content: str, title: str) -> Optional[str]:
    """Return the text under a markdown heading, or None when the heading is absent."""
    lines = content.splitlines()
    start = None
    for index, line in enumerate(lines):
        match = _HEADING.match(line.strip())
        if match and match.group(1).strip().lower() == title.lower():
            start = index + 1
            break
    if start is None:
        return None
    body: List[str] = []
    for line in lines[start:]:
        if _HEADING.match(line.strip()):
            break
        body.append(line)
    return "\n".join(body).strip()


def _unfilled(title: str, body: str) -> bool:
    normalized = " ".join(body.lower().split())
    if not normalized:
        return True
    expected = _PLACEHOLDERS.get(title.lower())
    return bool(expected and normalized == expected)


def run_gate1(project_dir: str) -> Tuple[bool, List[str]]:
    """Validate Gate 1 artifacts (docs/PRD.md and docs/TASKS.md)."""
    errors = []
    prd_path = os.path.join(project_dir, "docs", "PRD.md")
    tasks_path = os.path.join(project_dir, "docs", "TASKS.md")

    if not os.path.isfile(prd_path):
        errors.append("Missing docs/PRD.md. Run Gate 1 to generate architectural spec.")
    else:
        with open(prd_path, "r", encoding="utf-8") as handle:
            content = handle.read()
        for section in REQUIRED_PRD_SECTIONS:
            body = _section_body(content, section)
            if body is None:
                errors.append(f"PRD is missing required forcing section: '{section}'")
            elif _unfilled(section, body):
                errors.append(f"PRD section '{section}' is still the unfilled template")

    if not os.path.isfile(tasks_path):
        errors.append("Missing docs/TASKS.md. Run Gate 1 task decomposition.")
    else:
        with open(tasks_path, "r", encoding="utf-8") as handle:
            tasks_content = handle.read()
        if "- [ ]" not in tasks_content and "- [x]" not in tasks_content:
            errors.append("docs/TASKS.md contains no verifiable checkbox tasks (- [ ]).")

    return len(errors) == 0, errors
