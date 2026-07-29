import json


class TodoList:
    def __init__(self):
        self._tasks = {}
        self._next_id = 1

    def add(self, task: str) -> int:
        task_id = self._next_id
        self._tasks[task_id] = {"id": task_id, "task": task, "done": False}
        self._next_id += 1
        return task_id

    def list(self) -> list:
        return list(self._tasks.values())

    def done(self, task_id: int) -> None:
        if task_id in self._tasks:
            self._tasks[task_id]["done"] = True

    def remove(self, task_id: int) -> None:
        if task_id in self._tasks:
            del self._tasks[task_id]

    def save(self, filename: str) -> None:
        data = {
            "tasks": self._tasks,
            "next_id": self._next_id
        }
        with open(filename, "w") as f:
            json.dump(data, f)

    def load(self, filename: str) -> None:
        with open(filename, "r") as f:
            data = json.load(f)
        self._tasks = data["tasks"]
        self._next_id = data["next_id"]
