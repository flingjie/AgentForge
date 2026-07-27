import pytest
from agentforge.runtime.tester import TesterNode


@pytest.mark.asyncio
async def test_tester_no_tests_dir():
    from agentforge.types import Task, EvalConfig
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        task = Task(
            id="001", slug="test", problem_path=f"{tmp}/problem.md",
            code_dir=tmp, tests_dir=f"{tmp}/nonexistent",
            eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6, "code_quality": 0.4})
        )
        node = TesterNode()
        result = await node({"task": task, "plan": "do nothing", "coder_steps": []})
        assert result["tester_output"].result == "fail"
