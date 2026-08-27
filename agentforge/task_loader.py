import yaml
import re
from pathlib import Path
from agentforge.types import Task, EvalConfig


def load_task(task_dir: str) -> Task:
    p = Path(task_dir)
    dirname = p.name
    match = re.match(r"^(\d+)-(.+)$", dirname)
    if not match:
        raise ValueError(f"Task directory name must be '<id>-<slug>', got: {dirname}")
    task_id, slug = match.group(1), match.group(2)

    with open(p / "eval.yaml", "r") as f:
        eval_data = yaml.safe_load(f)

    spec_path = p / "Task.md"

    return Task(
        id=task_id,
        slug=slug,
        problem_path=str(p / "problem.md"),
        code_dir=str(p / "code"),
        tests_dir=str(p / "tests"),
        eval_config=EvalConfig(
            type=eval_data["type"],
            scoring=eval_data["scoring"],
        ),
        spec_path=str(spec_path) if spec_path.exists() else None,
    )


def load_all_tasks(tasks_dir: str) -> list[Task]:
    p = Path(tasks_dir)
    tasks = []
    for d in sorted(p.iterdir()):
        if d.is_dir() and re.match(r"^\d+-", d.name):
            tasks.append(load_task(str(d)))
    return tasks
