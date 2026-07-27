import os
import pytest
from agentforge.config import Config
from agentforge.task_loader import load_all_tasks
from agentforge.evaluation.scorer import Scorer

# Skip if no API key
requires_api = pytest.mark.skipif(
    not os.environ.get("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY not set"
)


@pytest.mark.asyncio
async def test_agent_graph_runs_single_task():
    """Integration test: run agent on 001-hello-world."""
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")

    from agentforge.runtime.agent import AgentGraph
    from agentforge.task_loader import load_task

    config = Config()
    task = load_task("tasks/001-hello-world")
    graph = AgentGraph(config, "skills/planner.v1.yaml")

    state = await graph.run(task)
    assert "plan" in state
    assert len(state["plan"]) > 0
    assert state.get("tester_output") is not None

    scorer = Scorer()
    score = scorer.score(task, code_dir=task.code_dir)
    print(f"Score: {score.total:.2f}, pytest: {score.pytest}")
    # We don't assert on score — agent might fail the task


def test_all_tasks_load():
    tasks = load_all_tasks("tasks")
    assert len(tasks) == 25
    types = {t.eval_config.type for t in tasks}
    assert "implementation" in types
    assert "bugfix" in types or "review" in types
