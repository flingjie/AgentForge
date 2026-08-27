"""Routing and reporting for non-agent (task/verifier/infra) failures.

Reflection now emits an 8-category taxonomy. Failures whose root cause is a
defective task, verifier, leakage, or infrastructure must NOT become planner
rules — they are routed to a human-reviewable defect report instead. This
report is also the raw material the future task generator (SP3) will consume.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from agentforge.types import NON_AGENT_CATEGORIES


def partition_reflections(reflections):
    """Split reflections into (agent, non_agent) lists by category."""
    agent = [r for r in reflections if r.category not in NON_AGENT_CATEGORIES]
    defects = [r for r in reflections if r.category in NON_AGENT_CATEGORIES]
    return agent, defects


def write_defect_report(defects, reports_dir, skill_version: str) -> str:
    """Write non-agent failures to data/reports/task-defects.json. Returns the path."""
    reports_path = Path(reports_dir)
    reports_path.mkdir(parents=True, exist_ok=True)
    out = reports_path / "task-defects.json"
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "skill_version": skill_version,
        "defects": [
            {
                "task_id": d.task_id,
                "category": d.category,
                "root_cause": d.root_cause,
                "suggested_fix": d.suggested_fix,
            }
            for d in defects
        ],
    }
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    return str(out)
