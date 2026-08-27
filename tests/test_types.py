from agentforge.types import (
    Task, Trajectory, EvalConfig, PlannerOutput, TesterOutput, Score,
    NON_AGENT_CATEGORIES,
)


def _make_task(**overrides):
    base = dict(
        id="001",
        slug="hello-world",
        problem_path="tasks/001-hello-world/problem.md",
        code_dir="tasks/001-hello-world/code",
        tests_dir="tasks/001-hello-world/tests",
        eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6}),
    )
    base.update(overrides)
    return Task(**base)


def test_task_spec_path_defaults_to_none():
    assert _make_task().spec_path is None


def test_task_accepts_spec_path():
    t = _make_task(spec_path="tasks/001-hello-world/Task.md")
    assert t.spec_path == "tasks/001-hello-world/Task.md"


def test_trajectory_final_diff_defaults_to_empty():
    traj = Trajectory(
        task_id="001",
        agent_version="planner.v1",
        timestamp="2026-08-27T00:00:00Z",
        planner=PlannerOutput(skill_version="v1", plan="", token_usage=0),
        coder_steps=[],
        tester=TesterOutput(result="pass", stdout="", token_usage=0),
        score=Score(total=0.0),
    )
    assert traj.final_diff == {}


def test_non_agent_categories_constant():
    assert set(NON_AGENT_CATEGORIES) == {
        "task_defect", "verifier_defect", "leakage", "infrastructure",
    }
