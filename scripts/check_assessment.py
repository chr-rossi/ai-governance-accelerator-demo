"""CI compliance gate: the impact assessment must be approved and not past its review date.

Reads governance/ai_system.yaml; exits 1 (blocking the deploy job) otherwise.
"""
import sys
from datetime import date
from pathlib import Path

import yaml


def main() -> int:
    meta = yaml.safe_load(Path("governance/ai_system.yaml").read_text(encoding="utf-8"))
    ia = meta["impact_assessment"]
    report = Path(ia["report"])
    problems = []
    if ia["status"] != "approved":
        problems.append(f"impact assessment status is {ia['status']!r}, not 'approved'")
    if date.fromisoformat(str(ia["next_review"])) < date.today():
        problems.append(f"impact assessment review overdue since {ia['next_review']}")
    if not report.exists() or report.stat().st_size < 500:
        problems.append(f"impact assessment report {report} missing or empty")
    for p in problems:
        print(f"compliance gate: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
