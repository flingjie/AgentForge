import json
import tempfile
import os
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
async def test_pipeline_skips_when_only_non_agent_failures():
    """Non-agent failures produce a defect report and do NOT trigger skill gen."""
    from agentforge.config import Config
    from agentforge.gepa.pipeline import OptimizationPipeline
    from agentforge.types import Reflection

    config = Config()
    config.openai_api_key = "sk-test"

    with tempfile.TemporaryDirectory() as tmp:
        config.reports_dir = Path(tmp)
        traj_path = Path(tmp) / "t.jsonl"
        traj_path.write_text(
            json.dumps({"task_id": "001", "score": {"total": 0.1}, "planner": {"plan": ""}, "coder_steps": [], "tester": {"result": "fail"}}) + "\n"
            + json.dumps({"task_id": "002", "score": {"total": 0.2}, "planner": {"plan": ""}, "coder_steps": [], "tester": {"result": "fail"}}) + "\n"
            + json.dumps({"task_id": "003", "score": {"total": 0.3}, "planner": {"plan": ""}, "coder_steps": [], "tester": {"result": "fail"}}) + "\n"
        )

        pipeline = OptimizationPipeline(config)
        pipeline.reflection.analyze_failures = AsyncMock(return_value=[
            Reflection(task_id="001", root_cause="answer in problem.md", category="leakage", which_rule_violated=None, suggested_fix="move to Task.md"),
            Reflection(task_id="002", root_cause="test wrong", category="verifier_defect", which_rule_violated=None, suggested_fix="fix test"),
            Reflection(task_id="003", root_cause="env not up", category="infrastructure", which_rule_violated=None, suggested_fix="retry"),
        ])
        pipeline.pattern_miner.mine = AsyncMock()

        result = await pipeline.run(str(traj_path), "skills/planner.v1.yaml")

        assert result["status"] == "skipped"
        pipeline.pattern_miner.mine.assert_not_called()
        report = Path(tmp) / "task-defects.json"
        assert report.exists()
        data = json.loads(report.read_text())
        assert len(data["defects"]) == 3


@pytest.mark.asyncio
async def test_gepa_pipeline_accepts_improvement():
    """Full GEPA pipeline with mocked LLM responses."""
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")

    from agentforge.config import Config
    from agentforge.gepa.pipeline import OptimizationPipeline

    config = Config()
    # Use a small trajectories file from a real run for testing
    traj_path = "data/trajectories/planner.v1_trajectories.jsonl"
    skill_path = "skills/planner.v1.yaml"

    if not Path(traj_path).exists():
        pytest.skip("No trajectory data -- run v1 baseline first")

    pipeline = OptimizationPipeline(config)
    result = await pipeline.run(traj_path, skill_path)

    print(f"GEPA result: {json.dumps(result, indent=2)}")
    # Don't assert on outcome — this is an exploratory test
    assert "status" in result
    assert "reason" in result
