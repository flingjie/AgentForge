# Todo List CLI

Implement a `TodoList` class in `todo.py` for a simple CLI todo app.

Methods:
- `add(task: str)` — add a task, returns its id (int, auto-incrementing)
- `list() -> list[dict]` — return all tasks as `[{"id": 1, "task": "...", "done": False}, ...]`
- `done(task_id: int)` — mark a task as done
- `remove(task_id: int)` — remove a task
- `save(filename: str)` — save to JSON file
- `load(filename: str)` — load from JSON file
