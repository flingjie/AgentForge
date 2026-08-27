import tempfile
from pathlib import Path
from agentforge.evaluation.scorer import Scorer
from agentforge.types import Task, EvalConfig

def test_scorer_all_tests_pass():
    with tempfile.TemporaryDirectory() as tmp:
        tests_dir = Path(tmp) / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_pass.py").write_text(
            "def test_one(): assert True\n"
            "def test_two(): assert True\n"
        )
        task = Task(
            id="001", slug="test", problem_path=f"{tmp}/p.md",
            code_dir=tmp, tests_dir=str(tests_dir),
            eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6, "code_quality": 0.4})
        )
        scorer = Scorer()
        score = scorer.score(task, code_dir=tmp)
        assert score.pytest == 1.0
        assert score.total == 0.6

def test_scorer_some_fail():
    with tempfile.TemporaryDirectory() as tmp:
        tests_dir = Path(tmp) / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_mix.py").write_text(
            "def test_pass(): assert True\n"
            "def test_fail(): assert False\n"
        )
        task = Task(
            id="002", slug="test", problem_path=f"{tmp}/p.md",
            code_dir=tmp, tests_dir=str(tests_dir),
            eval_config=EvalConfig(type="bugfix", scoring={"pytest": 0.6, "code_quality": 0.4})
        )
        scorer = Scorer()
        score = scorer.score(task, code_dir=tmp)
        assert score.pytest == 0.5
        assert score.total == 0.3


import pytest
from unittest.mock import AsyncMock, MagicMock

@pytest.mark.asyncio
async def test_score_with_quality_implementation():
    import json

    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({"score": 4, "reasoning": "Good code"})))],
        usage=MagicMock(total_tokens=50),
    ))

    with tempfile.TemporaryDirectory() as tmp:
        tests_dir = Path(tmp) / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_pass.py").write_text(
            "def test_one(): assert True\n"
            "def test_two(): assert True\n"
        )
        (Path(tmp) / "solution.py").write_text("def solve(): return 42\n")
        task = Task(
            id="003", slug="quality", problem_path=f"{tmp}/p.md",
            code_dir=tmp, tests_dir=str(tests_dir),
            eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6, "code_quality": 0.4})
        )
        scorer = Scorer(judge_client=judge)
        score = await scorer.score_with_quality(task, code_dir=tmp)
        assert score.pytest == 1.0
        assert score.code_quality == (4 - 1) / 4
        assert score.total == 0.6 * 1.0 + 0.4 * score.code_quality


@pytest.mark.asyncio
async def test_score_with_quality_review_reads_task_md():
    import json

    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({"issues_found": 2, "suggestion_quality": 4, "reasoning": "ok"})))],
        usage=MagicMock(total_tokens=50),
    ))
    with tempfile.TemporaryDirectory() as tmp:
        code_dir = Path(tmp) / "code"
        code_dir.mkdir()
        (code_dir / "review.md").write_text("1. hardcoded creds\n2. sql injection\n")
        (Path(tmp) / "Task.md").write_text(
            "# Task Spec\n\n## Known Issues\n\n1. Hardcoded credentials\n2. SQL injection\n3. Missing authz\n"
        )
        task = Task(
            id="005", slug="review", problem_path=f"{tmp}/problem.md",
            code_dir=str(code_dir), tests_dir=f"{tmp}/tests",
            eval_config=EvalConfig(type="review", scoring={"issues_found": 0.5, "suggestion_quality": 0.5}),
            spec_path=f"{tmp}/Task.md",
        )
        scorer = Scorer(judge_client=judge)
        score = await scorer.score_with_quality(task, code_dir=str(code_dir))
        assert score.issues_found == 2 / 3
        assert score.suggestion_quality == (4 - 1) / 4
        assert score.total == 0.5 * (2 / 3) + 0.5 * (3 / 4)


@pytest.mark.asyncio
async def test_score_with_quality_review_missing_task_md_raises():
    with tempfile.TemporaryDirectory() as tmp:
        code_dir = Path(tmp) / "code"
        code_dir.mkdir()
        task = Task(
            id="005", slug="review", problem_path=f"{tmp}/problem.md",
            code_dir=str(code_dir), tests_dir=f"{tmp}/tests",
            eval_config=EvalConfig(type="review", scoring={}),
            spec_path=None,
        )
        scorer = Scorer()
        with pytest.raises(ValueError):
            await scorer.score_with_quality(task, code_dir=str(code_dir))


def test_parse_known_issues_no_section_raises():
    import pytest
    from agentforge.evaluation.scorer import _parse_known_issues
    with pytest.raises(ValueError):
        _parse_known_issues("# No issues here\n\nSome prose.\n")


def test_parse_known_issues_empty_section():
    from agentforge.evaluation.scorer import _parse_known_issues
    text, count = _parse_known_issues("## Known Issues\n")
    assert count == 1


def test_parse_known_issues_no_enumerated_entries():
    from agentforge.evaluation.scorer import _parse_known_issues
    text, count = _parse_known_issues("## Known Issues\n\nJust prose, no numbered list.\n")
    assert count == 1


def test_parse_known_issues_does_not_count_other_sections():
    from agentforge.evaluation.scorer import _parse_known_issues
    spec = (
        "## Other Section\n\n1. First step\n2. Second step\n\n"
        "## Known Issues\n\n1. Real issue\n"
    )
    text, count = _parse_known_issues(spec)
    assert count == 1
    assert "Real issue" in text
