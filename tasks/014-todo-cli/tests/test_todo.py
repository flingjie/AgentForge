import tempfile
from pathlib import Path
from todo import TodoList


def test_add_and_list():
    t = TodoList()
    tid = t.add("Buy milk")
    assert tid == 1
    tasks = t.list()
    assert len(tasks) == 1
    assert tasks[0]["task"] == "Buy milk"
    assert tasks[0]["done"] is False


def test_done():
    t = TodoList()
    tid = t.add("Write code")
    t.done(tid)
    tasks = t.list()
    assert tasks[0]["done"] is True


def test_remove():
    t = TodoList()
    t.add("Task A")
    tid = t.add("Task B")
    t.add("Task C")
    t.remove(tid)
    assert len(t.list()) == 2
    assert all(task["task"] != "Task B" for task in t.list())


def test_save_and_load():
    t = TodoList()
    t.add("Persist me")
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        tmp = f.name
    try:
        t.save(tmp)
        t2 = TodoList()
        t2.load(tmp)
        assert len(t2.list()) == 1
        assert t2.list()[0]["task"] == "Persist me"
    finally:
        Path(tmp).unlink(missing_ok=True)


def test_multiple_tasks():
    t = TodoList()
    ids = [t.add(f"Task {i}") for i in range(5)]
    assert ids == [1, 2, 3, 4, 5]
    assert len(t.list()) == 5
