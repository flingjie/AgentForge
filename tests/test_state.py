"""Tests for per-task state persistence."""
import json
from pathlib import Path
import tempfile
from agentforge import state as task_state


def test_load_state_no_file():
    result = task_state.load_state("nonexistent-task")
    assert result["task_slug"] == "nonexistent-task"
    assert result["failures"] == []
    assert result["run_count"] == 0


def test_save_and_load_failure():
    with tempfile.TemporaryDirectory() as tmp:
        # Override STATE_DIR
        orig = task_state.STATE_DIR
        task_state.STATE_DIR = Path(tmp)

        try:
            task_state.save_failure("task-001", "Test failed: expected 5, got 4")
            task_state.save_failure("task-001", "Planner skipped reading tests")

            state = task_state.load_state("task-001")
            assert state["run_count"] == 2
            assert len(state["failures"]) == 2
            assert "expected 5" in state["failures"][0]["reason"]

            ctx = task_state.failure_context("task-001")
            assert "expected 5" in ctx
            assert "Planner skipped" in ctx
            assert "Previous Failures" in ctx
        finally:
            task_state.STATE_DIR = orig


def test_record_run_clears_failures():
    with tempfile.TemporaryDirectory() as tmp:
        orig = task_state.STATE_DIR
        task_state.STATE_DIR = Path(tmp)

        try:
            task_state.save_failure("task-002", "Some failure")
            task_state.record_run("task-002", passed=True)

            state = task_state.load_state("task-002")
            assert state["failures"] == []
            assert state["run_count"] == 2
        finally:
            task_state.STATE_DIR = orig


def test_failure_context_empty():
    with tempfile.TemporaryDirectory() as tmp:
        orig = task_state.STATE_DIR
        task_state.STATE_DIR = Path(tmp)

        try:
            assert task_state.failure_context("fresh-task") == ""
        finally:
            task_state.STATE_DIR = orig


def test_max_failures_cap():
    with tempfile.TemporaryDirectory() as tmp:
        orig = task_state.STATE_DIR
        task_state.STATE_DIR = Path(tmp)

        try:
            for i in range(10):
                task_state.save_failure("task-003", f"Failure {i}")
            state = task_state.load_state("task-003")
            assert len(state["failures"]) == task_state.MAX_FAILURE_ENTRIES
        finally:
            task_state.STATE_DIR = orig
