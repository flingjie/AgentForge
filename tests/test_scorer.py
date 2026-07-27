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
