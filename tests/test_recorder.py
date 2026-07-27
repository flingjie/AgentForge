import tempfile
from pathlib import Path
from agentforge.trajectory.recorder import TrajectoryRecorder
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
