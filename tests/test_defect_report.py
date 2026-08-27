import json
import tempfile
from pathlib import Path
from agentforge.gepa.defect_report import partition_reflections, write_defect_report
from agentforge.types import Reflection


def _refl(task_id, category):
    return Reflection(
        task_id=task_id, root_cause="x", category=category,
        which_rule_violated=None, suggested_fix="fix it",
    )


def test_partition_reflections():
    rs = [
        _refl("001", "missing_context"),
        _refl("002", "leakage"),
        _refl("003", "task_defect"),
        _refl("004", "wrong_order"),
    ]
    agent, defects = partition_reflections(rs)
    assert {r.task_id for r in agent} == {"001", "004"}
    assert {r.task_id for r in defects} == {"002", "003"}


def test_write_defect_report():
    with tempfile.TemporaryDirectory() as tmp:
        out = write_defect_report(
            [_refl("002", "leakage"), _refl("003", "task_defect")],
            reports_dir=tmp, skill_version="planner.v1",
        )
        data = json.loads(Path(out).read_text())
        assert data["skill_version"] == "planner.v1"
        assert len(data["defects"]) == 2
        assert data["defects"][0]["task_id"] == "002"
