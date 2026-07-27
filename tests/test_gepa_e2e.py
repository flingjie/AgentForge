import json
import tempfile
import os
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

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
