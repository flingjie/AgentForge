import tempfile
import os
from pathlib import Path
from agentforge.task_loader import load_task, load_all_tasks
from agentforge.types import Task, EvalConfig


def make_task_dir(base: str, slug: str, task_id: str, eval_yaml: str):
    task_dir = Path(base) / f"{task_id}-{slug}"
    (task_dir / "code").mkdir(parents=True)
    (task_dir / "tests").mkdir(parents=True)
    (task_dir / "problem.md").write_text("# Fix the bug")
    (task_dir / "eval.yaml").write_text(eval_yaml)
    (task_dir / "code" / "app.py").write_text("# skeleton")
    return str(task_dir)


def test_load_task():
    with tempfile.TemporaryDirectory() as tmp:
        eval_yaml = "type: bugfix\nscoring:\n  pytest: 0.6\n  code_quality: 0.4\n"
        task_path = make_task_dir(tmp, "fix-login", "001", eval_yaml)
        task = load_task(task_path)
        assert task.id == "001"
        assert task.slug == "fix-login"
        assert task.eval_config.type == "bugfix"
        assert task.eval_config.scoring["pytest"] == 0.6
        assert task.eval_config.scoring["code_quality"] == 0.4


def test_load_all_tasks():
    with tempfile.TemporaryDirectory() as tmp:
        make_task_dir(tmp, "task-a", "001", "type: implementation\nscoring:\n  pytest: 0.6\n  code_quality: 0.4\n")
        make_task_dir(tmp, "task-b", "002", "type: bugfix\nscoring:\n  pytest: 0.6\n  code_quality: 0.4\n")
        tasks = load_all_tasks(tmp)
        assert len(tasks) == 2
        ids = {t.id for t in tasks}
        assert ids == {"001", "002"}
