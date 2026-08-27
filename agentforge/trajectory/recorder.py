import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from agentforge.types import Trajectory
from agentforge.trajectory.snapshot import compute_final_diff

class TrajectoryRecorder:
    def __init__(self, output_path: str):
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, state: dict, task, agent_version: str) -> Trajectory:
        planner_output = state.get("planner_output")
        tester_output = state.get("tester_output")
        score = state.get("score")
        final_diff = compute_final_diff(
            state.get("snapshot_before", {}),
            state.get("snapshot_after", {}),
        )

        trajectory = Trajectory(
            task_id=task.id,
            agent_version=agent_version,
            timestamp=datetime.now(timezone.utc).isoformat(),
            planner=planner_output,
            coder_steps=state.get("coder_steps", []),
            tester=tester_output,
            score=score,
            final_diff=final_diff,
        )

        record = {
            "task_id": trajectory.task_id,
            "agent_version": trajectory.agent_version,
            "timestamp": trajectory.timestamp,
            "planner": {
                "skill_version": trajectory.planner.skill_version if trajectory.planner else "",
                "plan": trajectory.planner.plan if trajectory.planner else "",
                "token_usage": trajectory.planner.token_usage if trajectory.planner else 0,
            },
            "coder_steps": [
                {
                    "step": s.step,
                    "tool": s.tool,
                    "input": s.input,
                    "output_truncated": s.output_truncated,
                    "token_usage": s.token_usage,
                }
                for s in (trajectory.coder_steps or [])
            ],
            "tester": {
                "result": trajectory.tester.result if trajectory.tester else "unknown",
                "stdout": trajectory.tester.stdout if trajectory.tester else "",
                "token_usage": trajectory.tester.token_usage if trajectory.tester else 0,
            },
            "score": {
                "total": trajectory.score.total if trajectory.score else 0.0,
                "pytest": trajectory.score.pytest if trajectory.score else None,
                "code_quality": trajectory.score.code_quality if trajectory.score else None,
            },
            "final_diff": final_diff,
        }

        # Include loop health metrics when available
        metrics = state.get("metrics")
        if metrics is not None:
            record["metrics"] = metrics.to_dict()

        new_line = json.dumps(record, ensure_ascii=False) + "\n"

        # Atomic write: read existing, append, write to temp, then atomically replace
        existing = ""
        if self.output_path.exists():
            existing = self.output_path.read_text()

        fd, tmp_path = tempfile.mkstemp(
            dir=str(self.output_path.parent),
            prefix="." + self.output_path.name + ".",
        )
        try:
            with os.fdopen(fd, "w") as f:
                f.write(existing + new_line)
            os.replace(tmp_path, self.output_path)
        except Exception:
            # Clean up temp file on failure
            Path(tmp_path).unlink(missing_ok=True)
            raise

        return trajectory

    @staticmethod
    def load_trajectories(path: str) -> list[dict]:
        records = []
        with open(path, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records
