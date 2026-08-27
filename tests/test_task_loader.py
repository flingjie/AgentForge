import tempfile
from pathlib import Path
from agentforge.task_loader import load_task, load_all_tasks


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


def test_load_task_with_task_md():
    with tempfile.TemporaryDirectory() as tmp:
        eval_yaml = "type: review\nscoring:\n  issues_found: 0.5\n  suggestion_quality: 0.5\n"
        task_path = make_task_dir(tmp, "review-security", "024", eval_yaml)
        (Path(task_path) / "Task.md").write_text("# Task Spec\n")
        task = load_task(task_path)
        assert task.spec_path == str(Path(task_path) / "Task.md")


def test_load_task_without_task_md_spec_path_none():
    with tempfile.TemporaryDirectory() as tmp:
        eval_yaml = "type: bugfix\nscoring:\n  pytest: 0.6\n"
        task_path = make_task_dir(tmp, "fix", "001", eval_yaml)
        task = load_task(task_path)
        assert task.spec_path is None
