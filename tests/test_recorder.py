import tempfile
from pathlib import Path
from agentforge.trajectory.recorder import TrajectoryRecorder
from agentforge.trajectory.snapshot import compute_final_diff
from agentforge.types import (
    PlannerOutput, TesterOutput, CoderStep, Score,
    Task, EvalConfig
)

def test_record_and_load():
    with tempfile.TemporaryDirectory() as tmp:
        output_file = Path(tmp) / "trajectories.jsonl"

        recorder = TrajectoryRecorder(str(output_file))

        state = {
            "planner_output": PlannerOutput(skill_version="v1", plan="1. Read\n2. Write", token_usage=100),
            "coder_steps": [
                CoderStep(step=1, tool="read_file", input="test.py", output_truncated="content", token_usage=50),
                CoderStep(step=2, tool="write_file", input="app.py", output_truncated="Wrote 100 chars", token_usage=60),
            ],
            "tester_output": TesterOutput(result="pass", stdout="3 passed", token_usage=0),
            "score": Score(total=0.85, pytest=1.0, code_quality=0.75),
        }

        task = Task(
            id="001", slug="test", problem_path="/tmp/p.md",
            code_dir="/tmp/code", tests_dir="/tmp/tests",
            eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6, "code_quality": 0.4})
        )

        recorder.record(state, task, "planner.v1")

        records = TrajectoryRecorder.load_trajectories(str(output_file))
        assert len(records) == 1
        r = records[0]
        assert r["task_id"] == "001"
        assert r["agent_version"] == "planner.v1"
        assert len(r["coder_steps"]) == 2
        assert r["tester"]["result"] == "pass"
        assert r["score"]["total"] == 0.85


def test_record_includes_final_diff():
    with tempfile.TemporaryDirectory() as tmp:
        output_file = Path(tmp) / "trajectories.jsonl"
        recorder = TrajectoryRecorder(str(output_file))
        state = {
            "planner_output": PlannerOutput(skill_version="v1", plan="1. x", token_usage=10),
            "coder_steps": [],
            "tester_output": TesterOutput(result="pass", stdout="ok", token_usage=0),
            "score": Score(total=0.5),
            "snapshot_before": {"code/a.py": "def f(): return 1\n"},
            "snapshot_after": {"code/a.py": "def f(): return 2\n"},
        }
        task = Task(id="001", slug="t", problem_path="/tmp/p.md", code_dir="/tmp/code",
                    tests_dir="/tmp/tests", eval_config=EvalConfig(type="implementation", scoring={}))
        recorder.record(state, task, "planner.v1")
        r = TrajectoryRecorder.load_trajectories(str(output_file))[0]
        assert r["final_diff"]["changed_files"] == ["code/a.py"]
        assert r["final_diff"]["tests_changed"] is False
