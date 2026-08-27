# SP1 Eval Trustworthiness Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make AgentForge's GEPA optimization signal trustworthy — remove review-task answer leakage, exclude non-agent failures from planner-rule generation, and record terminal file state in trajectories.

**Architecture:** Three independent changes to the GEPA loop: (1) expand reflection to an 8-category taxonomy and partition non-agent failures into a human-readable defect report before pattern mining; (2) snapshot `code_dir` before/after each run and record a unified content diff in trajectories; (3) split review-task hidden truth into a control-plane `Task.md` that only the scorer reads.

**Tech Stack:** Python 3.11+, dataclasses, difflib, json, yaml, pytest (pytest-asyncio).

## Global Constraints

- SP1 scope only — do NOT build SP2 (`world.yaml`), SP3 (task generation), or SP4 (environment/sandbox).
- Non-agent categories are exactly: `task_defect`, `verifier_defect`, `leakage`, `infrastructure`.
- Control-plane separation is "don't surface" (NOT sandbox): `Task.md` sits at task root; planner/coder/tester must not read it; only scorer reads it. Real isolation is deferred to SP4.
- Backward compatibility: trajectories without `final_diff` must be handled via `.get(..., {})` / `{}` defaults everywhere.
- Review tasks keep `total_issues = 3` — each `Task.md` enumerates exactly 3 concrete issues.
- Follow existing style: dataclasses in `types.py`, keyword-arg construction, English code/comments, docstrings on new modules, conventional-commit messages.

## File Structure

| File | Responsibility |
|---|---|
| `agentforge/types.py` | shared dataclasses + `NON_AGENT_CATEGORIES` constant (MODIFY) |
| `agentforge/trajectory/snapshot.py` | `snapshot_tree()` + `compute_final_diff()` (NEW) |
| `agentforge/trajectory/recorder.py` | compute + write `final_diff` (MODIFY) |
| `agentforge/runtime/agent.py` | capture before/after snapshots into state (MODIFY) |
| `agentforge/gepa/reflection.py` | 8-category prompt + diff-summary helper (MODIFY) |
| `agentforge/gepa/defect_report.py` | `partition_reflections()` + `write_defect_report()` (NEW) |
| `agentforge/gepa/pipeline.py` | partition + gate + write report (MODIFY) |
| `agentforge/config.py` | `reports_dir` + `ensure_dirs` (MODIFY) |
| `agentforge/task_loader.py` | resolve `Task.spec_path` (MODIFY) |
| `agentforge/evaluation/scorer.py` | review branch reads `Task.md` (MODIFY) |
| `tasks/005,023,024,025-review-*` | split `Task.md` out of `problem.md` (MODIFY) |

---

### Task 1: Extend data model

**Files:**
- Modify: `agentforge/types.py`

**Interfaces:**
- Produces: `Task.spec_path: Optional[str] = None`; `Trajectory.final_diff: dict = field(default_factory=dict)`; `NON_AGENT_CATEGORIES: tuple[str, ...]`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_types.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_types.py -v`
Expected: FAIL — `Task` has no `spec_path`, `Trajectory` has no `final_diff`, `NON_AGENT_CATEGORIES` not found.

- [ ] **Step 3: Implement the type changes**

In `agentforge/types.py`, change the import line:

```python
from dataclasses import dataclass, field
from typing import Optional
```

Add `spec_path` to `Task` (after `eval_config`):

```python
@dataclass
class Task:
    id: str
    slug: str
    problem_path: str
    code_dir: str
    tests_dir: str
    eval_config: EvalConfig
    spec_path: Optional[str] = None
```

Add `final_diff` to `Trajectory` (after `score`):

```python
@dataclass
class Trajectory:
    task_id: str
    agent_version: str
    timestamp: str
    planner: PlannerOutput
    coder_steps: list[CoderStep]
    tester: TesterOutput
    score: Score
    final_diff: dict = field(default_factory=dict)
```

Add the constant after the imports (before the first dataclass):

```python
NON_AGENT_CATEGORIES = ("task_defect", "verifier_defect", "leakage", "infrastructure")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_types.py -v`
Expected: PASS (4 passed)

- [ ] **Step 5: Commit**

```bash
git add agentforge/types.py tests/test_types.py
git commit -m "feat: add spec_path, final_diff, and NON_AGENT_CATEGORIES to data model"
```

---

### Task 2: Terminal state capture and recording

**Files:**
- Create: `agentforge/trajectory/snapshot.py`
- Modify: `agentforge/runtime/agent.py`
- Modify: `agentforge/trajectory/recorder.py`
- Test: `tests/test_snapshot.py`
- Test: `tests/test_recorder.py`

**Interfaces:**
- Consumes: `Trajectory.final_diff` (Task 1).
- Produces: `snapshot_tree(root: str) -> dict[str, str]`; `compute_final_diff(before: dict, after: dict) -> dict` returning `{"unified", "changed_files", "tests_changed", "additions", "deletions"}`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_snapshot.py`:

```python
import tempfile
from pathlib import Path
from agentforge.trajectory.snapshot import snapshot_tree, compute_final_diff


def test_snapshot_tree_skips_cache_dirs():
    with tempfile.TemporaryDirectory() as tmp:
        code = Path(tmp) / "code"
        (code / "__pycache__").mkdir(parents=True)
        (code / "__pycache__" / "x.pyc").write_text("junk")
        (code / "app.py").write_text("print('hi')\n")
        snap = snapshot_tree(str(code))
        assert "app.py" in snap
        assert "__pycache__/x.pyc" not in snap


def test_compute_final_diff_detects_change_and_tests_changed():
    before = {"code/a.py": "def f():\n    return 1\n"}
    after = {"code/a.py": "def f():\n    return 2\n", "tests/test_a.py": "def test(): assert True\n"}
    diff = compute_final_diff(before, after)
    assert set(diff["changed_files"]) == {"code/a.py", "tests/test_a.py"}
    assert diff["tests_changed"] is True
    assert diff["additions"] >= 1
    assert diff["deletions"] >= 1


def test_compute_final_diff_no_changes():
    before = {"code/a.py": "def f(): return 1\n"}
    after = {"code/a.py": "def f(): return 1\n"}
    diff = compute_final_diff(before, after)
    assert diff["changed_files"] == []
    assert diff["tests_changed"] is False
```

Append to `tests/test_recorder.py` (reuse its existing imports):

```python
def test_record_includes_final_diff():
    with tempfile.TemporaryDirectory() as tmp:
        output_file = Path(tmp) / "trajectories.jsonl"
        recorder = TrajectoryRecorder(str(output_file))
        state = {
            "planner_output": PlannerOutput(skill_version="v1", plan="1. x", token_usage=10),
            "coder_steps": [],
            "tester_output": TesterOutput(result="pass", stdout="ok", token_usage=0),
            "score": Score(total=0.5),
            "snapshot_before": {"code/a.py": "def f(): return 1\n"},
            "snapshot_after": {"code/a.py": "def f(): return 2\n"},
        }
        task = Task(id="001", slug="t", problem_path="/tmp/p.md", code_dir="/tmp/code",
                    tests_dir="/tmp/tests", eval_config=EvalConfig(type="implementation", scoring={}))
        recorder.record(state, task, "planner.v1")
        r = TrajectoryRecorder.load_trajectories(str(output_file))[0]
        assert r["final_diff"]["changed_files"] == ["code/a.py"]
        assert r["final_diff"]["tests_changed"] is False
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_snapshot.py tests/test_recorder.py::test_record_includes_final_diff -v`
Expected: FAIL — `agentforge.trajectory.snapshot` does not exist / `final_diff` key missing.

- [ ] **Step 3: Implement snapshot helper**

Create `agentforge/trajectory/snapshot.py`:

```python
"""Directory snapshotting and diff computation for trajectory terminal state.

Captures the contents of a code directory before and after an agent run so
the recorder can store a unified content diff. This diff lets reflection (and
later, humans and task generators) distinguish "the agent fixed the right
thing" from "the agent gamed the tests".
"""

import difflib
from pathlib import Path

_SKIP_DIRS = {"__pycache__", ".pytest_cache"}


def snapshot_tree(root: str) -> dict[str, str]:
    """Return a {relative_path: file_content} map for text files under root."""
    root_path = Path(root)
    snapshot: dict[str, str] = {}
    if not root_path.exists():
        return snapshot
    for p in sorted(root_path.rglob("*")):
        if not p.is_file():
            continue
        if any(part in _SKIP_DIRS for part in p.parts):
            continue
        try:
            snapshot[str(p.relative_to(root_path))] = p.read_text()
        except (UnicodeDecodeError, OSError):
            # Skip binary or unreadable files
            continue
    return snapshot


def compute_final_diff(before: dict[str, str], after: dict[str, str]) -> dict:
    """Compute a unified content diff between two directory snapshots."""
    all_paths = sorted(set(before) | set(after))
    changed = [p for p in all_paths if before.get(p) != after.get(p)]
    unified_lines: list[str] = []
    additions = 0
    deletions = 0
    for path in changed:
        before_lines = (before.get(path) or "").splitlines(keepends=True)
        after_lines = (after.get(path) or "").splitlines(keepends=True)
        diff = list(difflib.unified_diff(
            before_lines, after_lines,
            fromfile=f"a/{path}", tofile=f"b/{path}",
        ))
        unified_lines.extend(diff)
        for line in diff[2:]:  # skip the two file-header lines
            if line.startswith("+") and not line.startswith("+++"):
                additions += 1
            elif line.startswith("-") and not line.startswith("---"):
                deletions += 1
    tests_changed = any(p.startswith("tests/") for p in changed)
    return {
        "unified": "".join(unified_lines),
        "changed_files": changed,
        "tests_changed": tests_changed,
        "additions": additions,
        "deletions": deletions,
    }
```

- [ ] **Step 4: Capture snapshots in the agent loop**

In `agentforge/runtime/agent.py`, add the import (next to the existing `from agentforge import state as task_state`):

```python
from agentforge.trajectory.snapshot import snapshot_tree
```

In `run()`, right after `state: dict = {"task": task}` add:

```python
        state["snapshot_before"] = snapshot_tree(task.code_dir)
```

In the non-dry-run path, right before `state["metrics"] = metrics` (the final `return state`), add:

```python
        state["snapshot_after"] = snapshot_tree(task.code_dir)
```

In the dry-run early-return block, add before `state["metrics"] = metrics`:

```python
        state["snapshot_after"] = dict(state["snapshot_before"])
```

- [ ] **Step 5: Record final_diff**

In `agentforge/trajectory/recorder.py`, add the import:

```python
from agentforge.trajectory.snapshot import compute_final_diff
```

In `record()`, immediately after `score = state.get("score")` add:

```python
        final_diff = compute_final_diff(
            state.get("snapshot_before", {}),
            state.get("snapshot_after", {}),
        )
```

Pass it into the `Trajectory(...)` constructor by adding `final_diff=final_diff` to its arguments, and add `"final_diff": final_diff,` to the `record` dict (after the `"score"` key).

- [ ] **Step 6: Run tests to verify they pass**

Run: `uv run pytest tests/test_snapshot.py tests/test_recorder.py -v`
Expected: PASS (5 passed)

- [ ] **Step 7: Commit**

```bash
git add agentforge/trajectory/snapshot.py agentforge/trajectory/recorder.py agentforge/runtime/agent.py tests/test_snapshot.py tests/test_recorder.py
git commit -m "feat: record terminal file-state diff in trajectories"
```

---

### Task 3: Reflection taxonomy and diff summary

**Files:**
- Modify: `agentforge/gepa/reflection.py`
- Test: `tests/test_reflection.py`

**Interfaces:**
- Consumes: `final_diff` dict (Task 2).
- Produces: `_format_diff_summary(final_diff: dict, max_chars: int = 1500) -> str`.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_reflection.py`:

```python
def test_format_diff_summary_empty():
    from agentforge.gepa.reflection import _format_diff_summary
    assert _format_diff_summary({}) == ""


def test_format_diff_summary_basic():
    from agentforge.gepa.reflection import _format_diff_summary
    fd = {
        "changed_files": ["code/a.py", "tests/test_a.py"],
        "additions": 2, "deletions": 1, "tests_changed": True,
        "unified": "--- a/code/a.py\n+++ b/code/a.py\n+def f(): pass\n",
    }
    out = _format_diff_summary(fd)
    assert "changed=2 files" in out
    assert "tests_changed=True" in out
    assert "+def f(): pass" in out


@pytest.mark.asyncio
async def test_analyze_non_agent_category():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({
            "root_cause": "The answer key is in problem.md",
            "category": "leakage",
            "which_rule_violated": None,
            "suggested_fix": "Move answer key to Task.md",
        })))],
        usage=MagicMock(total_tokens=50),
    ))
    engine = ReflectionEngine(judge, "tasks")
    traj = {
        "task_id": "005",
        "planner": {"plan": "1. read"},
        "coder_steps": [],
        "tester": {"result": "fail"},
        "score": {"total": 0.1},
        "final_diff": {"changed_files": [], "unified": "", "tests_changed": False},
    }
    result = await engine.analyze(traj)
    assert result.category == "leakage"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_reflection.py::test_format_diff_summary_empty tests/test_reflection.py::test_format_diff_summary_basic tests/test_reflection.py::test_analyze_non_agent_category -v`
Expected: FAIL — `_format_diff_summary` not defined (category test may pass if the judge mock returns `leakage` regardless of prompt; the taxonomy change matters for real runs).

- [ ] **Step 3: Expand the prompt and add the helper**

In `agentforge/gepa/reflection.py`, replace `REFLECTION_PROMPT` with:

```python
REFLECTION_PROMPT = """You are an agent behavior analyst. Analyze why a Planner's plan
led to task failure.

Output ONLY a JSON object:
{
  "root_cause": "<one sentence explaining why the plan caused failure>",
  "category": "<missing_context | wrong_order | too_vague | over_scoped | task_defect | verifier_defect | leakage | infrastructure>",
  "which_rule_violated": null,
  "suggested_fix": "<specific change to the plan or rules that would prevent this>"
}

Categories (agent failures — the Planner's plan was the cause):
- missing_context: Planner didn't gather enough information before proposing changes
- wrong_order: Steps were in the wrong order
- too_vague: Plan steps were too generic ("fix the bug")
- over_scoped: Plan tried to do too much at once

Categories (non-agent failures — the plan was fine, the eval itself was broken):
- task_defect: the task's problem.md / eval.yaml / tests are wrong or inconsistent
- verifier_defect: the tests or scoring mis-score, or the reward can be hacked
- leakage: hidden ground truth (e.g. an answer key) was exposed to the agent
- infrastructure: timeout, missing pytest, or the environment failed to start"""
```

Add this module-level function after `BATCH_CONTEXT_PROMPT`:

```python
def _format_diff_summary(final_diff: dict, max_chars: int = 1500) -> str:
    """Build a size-capped, human/LLM-readable summary of a terminal diff."""
    if not final_diff:
        return ""
    stat = (
        f"changed={len(final_diff.get('changed_files', []))} files, "
        f"+{final_diff.get('additions', 0)}/-{final_diff.get('deletions', 0)}, "
        f"tests_changed={bool(final_diff.get('tests_changed'))}"
    )
    unified = final_diff.get("unified", "")
    truncated = unified[:max_chars]
    if len(unified) > max_chars:
        truncated += f"\n... [diff truncated, {len(unified)} total chars]"
    return f"{stat}\n{truncated}".strip()
```

- [ ] **Step 4: Feed the summary into analyze()**

In `analyze()`, before the `user_msg` assignment add:

```python
        final_diff = trajectory.get("final_diff", {})
        diff_summary = _format_diff_summary(final_diff)
```

Replace the `user_msg = f"""..."""` block with:

```python
        user_msg = f"""{context_block}Task ID: {task_id}
Planner's Plan:
{plan}

Coder Execution Steps:
{steps_summary}

Tester Result: {tester_result}
Final Score: {score_total}
Final Diff Summary:
{diff_summary or "(no file changes recorded)"}

Why did this plan fail?"""
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/test_reflection.py -v`
Expected: PASS (all reflection tests)

- [ ] **Step 6: Commit**

```bash
git add agentforge/gepa/reflection.py tests/test_reflection.py
git commit -m "feat: 8-category reflection taxonomy with terminal-diff summary"
```

---

### Task 4: Defect report writer and partition helper

**Files:**
- Create: `agentforge/gepa/defect_report.py`
- Test: `tests/test_defect_report.py`

**Interfaces:**
- Consumes: `NON_AGENT_CATEGORIES` (Task 1), `Reflection` dataclass.
- Produces: `partition_reflections(reflections) -> tuple[list, list]`; `write_defect_report(defects, reports_dir, skill_version) -> str`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_defect_report.py`:

```python
import json
import tempfile
from pathlib import Path
from agentforge.gepa.defect_report import partition_reflections, write_defect_report
from agentforge.types import Reflection


def _refl(task_id, category):
    return Reflection(
        task_id=task_id, root_cause="x", category=category,
        which_rule_violated=None, suggested_fix="fix it",
    )


def test_partition_reflections():
    rs = [
        _refl("001", "missing_context"),
        _refl("002", "leakage"),
        _refl("003", "task_defect"),
        _refl("004", "wrong_order"),
    ]
    agent, defects = partition_reflections(rs)
    assert {r.task_id for r in agent} == {"001", "004"}
    assert {r.task_id for r in defects} == {"002", "003"}


def test_write_defect_report():
    with tempfile.TemporaryDirectory() as tmp:
        out = write_defect_report(
            [_refl("002", "leakage"), _refl("003", "task_defect")],
            reports_dir=tmp, skill_version="planner.v1",
        )
        data = json.loads(Path(out).read_text())
        assert data["skill_version"] == "planner.v1"
        assert len(data["defects"]) == 2
        assert data["defects"][0]["task_id"] == "002"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_defect_report.py -v`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the module**

Create `agentforge/gepa/defect_report.py`:

```python
"""Routing and reporting for non-agent (task/verifier/infra) failures.

Reflection now emits an 8-category taxonomy. Failures whose root cause is a
defective task, verifier, leakage, or infrastructure must NOT become planner
rules — they are routed to a human-reviewable defect report instead. This
report is also the raw material the future task generator (SP3) will consume.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from agentforge.types import NON_AGENT_CATEGORIES


def partition_reflections(reflections):
    """Split reflections into (agent, non_agent) lists by category."""
    agent = [r for r in reflections if r.category not in NON_AGENT_CATEGORIES]
    defects = [r for r in reflections if r.category in NON_AGENT_CATEGORIES]
    return agent, defects


def write_defect_report(defects, reports_dir, skill_version: str) -> str:
    """Write non-agent failures to data/reports/task-defects.json. Returns the path."""
    reports_path = Path(reports_dir)
    reports_path.mkdir(parents=True, exist_ok=True)
    out = reports_path / "task-defects.json"
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "skill_version": skill_version,
        "defects": [
            {
                "task_id": d.task_id,
                "category": d.category,
                "root_cause": d.root_cause,
                "suggested_fix": d.suggested_fix,
            }
            for d in defects
        ],
    }
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    return str(out)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_defect_report.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add agentforge/gepa/defect_report.py tests/test_defect_report.py
git commit -m "feat: partition non-agent failures and write defect report"
```

---

### Task 5: Pipeline partition, gate, and report wiring

**Files:**
- Modify: `agentforge/config.py`
- Modify: `agentforge/gepa/pipeline.py`
- Test: `tests/test_gepa_e2e.py`

**Interfaces:**
- Consumes: `partition_reflections`, `write_defect_report` (Task 4), `config.gepa_min_failures`, `config.reports_dir`.
- Produces: `OptimizationPipeline.run()` now returns `status="skipped"` with a reason that distinguishes agent vs non-agent failures.

- [ ] **Step 1: Add reports_dir to config**

In `agentforge/config.py`, after `self.results_dir = self.data_dir / "results"` add:

```python
        self.reports_dir = self.data_dir / "reports"
```

In `ensure_dirs`, change the loop body to:

```python
        for d in [self.trajectories_dir, self.results_dir, self.reports_dir]:
            d.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 2: Write the failing test**

Append to `tests/test_gepa_e2e.py`:

```python
@pytest.mark.asyncio
async def test_pipeline_skips_when_only_non_agent_failures():
    """Non-agent failures produce a defect report and do NOT trigger skill gen."""
    from agentforge.config import Config
    from agentforge.gepa.pipeline import OptimizationPipeline
    from agentforge.types import Reflection

    config = Config()
    config.openai_api_key = "sk-test"

    with tempfile.TemporaryDirectory() as tmp:
        config.reports_dir = Path(tmp)
        traj_path = Path(tmp) / "t.jsonl"
        traj_path.write_text(
            json.dumps({"task_id": "001", "score": {"total": 0.1}, "planner": {"plan": ""}, "coder_steps": [], "tester": {"result": "fail"}}) + "\n"
            + json.dumps({"task_id": "002", "score": {"total": 0.2}, "planner": {"plan": ""}, "coder_steps": [], "tester": {"result": "fail"}}) + "\n"
            + json.dumps({"task_id": "003", "score": {"total": 0.3}, "planner": {"plan": ""}, "coder_steps": [], "tester": {"result": "fail"}}) + "\n"
        )

        pipeline = OptimizationPipeline(config)
        pipeline.reflection.analyze_failures = AsyncMock(return_value=[
            Reflection(task_id="001", root_cause="answer in problem.md", category="leakage", which_rule_violated=None, suggested_fix="move to Task.md"),
            Reflection(task_id="002", root_cause="test wrong", category="verifier_defect", which_rule_violated=None, suggested_fix="fix test"),
            Reflection(task_id="003", root_cause="env not up", category="infrastructure", which_rule_violated=None, suggested_fix="retry"),
        ])
        pipeline.pattern_miner.mine = AsyncMock()

        result = await pipeline.run(str(traj_path), "skills/planner.v1.yaml")

    assert result["status"] == "skipped"
    pipeline.pattern_miner.mine.assert_not_called()
    report = Path(tmp) / "task-defects.json"
    assert report.exists()
    data = json.loads(report.read_text())
    assert len(data["defects"]) == 3
```

- [ ] **Step 3: Run test to verify it fails**

Run: `uv run pytest tests/test_gepa_e2e.py::test_pipeline_skips_when_only_non_agent_failures -v`
Expected: FAIL — pipeline currently passes non-agent reflections into pattern mining and returns a different reason.

- [ ] **Step 4: Wire partition + gate + report into pipeline**

In `agentforge/gepa/pipeline.py`, add the import near the top:

```python
from agentforge.gepa.defect_report import partition_reflections, write_defect_report
```

Replace the block from `# Step 2: Reflection` through `patterns = await self.pattern_miner.mine(reflections)` with:

```python
        # Step 2: Reflection
        logger.info("Step 2: Reflection — analyzing failures...")
        reflections = await self.reflection.analyze_failures(trajectories)
        logger.info(f"  {len(reflections)} reflections generated")

        # Partition: agent failures vs non-agent (task/verifier/leakage/infra) defects
        agent_reflections, defect_reflections = partition_reflections(reflections)
        if defect_reflections:
            report_path = write_defect_report(
                defect_reflections, self.config.reports_dir, old_version,
            )
            logger.info(
                f"  {len(defect_reflections)} non-agent failure(s) → {report_path}"
            )

        if len(agent_reflections) < self.config.gepa_min_failures:
            return {
                "status": "skipped",
                "reason": (
                    f"Only {len(agent_reflections)} agent failures "
                    f"(need ≥{self.config.gepa_min_failures}); "
                    f"{len(defect_reflections)} non-agent failure(s) excluded"
                ),
            }

        # Step 3: Pattern Mining
        logger.info("Step 3: Pattern Mining — finding common failure patterns...")
        patterns = await self.pattern_miner.mine(agent_reflections)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/test_gepa_e2e.py tests/test_defect_report.py -v`
Expected: PASS (the new test passes; the exploratory e2e test skips without `OPENAI_API_KEY`)

- [ ] **Step 6: Commit**

```bash
git add agentforge/config.py agentforge/gepa/pipeline.py tests/test_gepa_e2e.py
git commit -m "feat: gate skill-gen on agent failures and route defects to report"
```

---

### Task 6: Task.md control plane (leakage fix)

**Files:**
- Modify: `agentforge/task_loader.py`
- Modify: `agentforge/evaluation/scorer.py`
- Modify: `tasks/005-review-bad-code/problem.md` + create `Task.md`
- Modify: `tasks/023-review-classes/problem.md` + create `Task.md`
- Modify: `tasks/024-review-security/problem.md` + create `Task.md`
- Modify: `tasks/025-review-coupling/problem.md` + create `Task.md`
- Test: `tests/test_task_loader.py`
- Test: `tests/test_scorer.py`

**Interfaces:**
- Consumes: `Task.spec_path` (Task 1).
- Produces: `_parse_known_issues(spec_text: str) -> tuple[str, int]`.

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_task_loader.py` (note: `make_task_dir` returns a `str`; the file already imports `Path`):

```python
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
```

Append to `tests/test_scorer.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_task_loader.py::test_load_task_with_task_md tests/test_task_loader.py::test_load_task_without_task_md_spec_path_none tests/test_scorer.py::test_score_with_quality_review_reads_task_md tests/test_scorer.py::test_score_with_quality_review_missing_task_md_raises -v`
Expected: FAIL — `spec_path` not resolved / scorer reads problem.md not Task.md.

- [ ] **Step 3: Resolve spec_path in the loader**

In `agentforge/task_loader.py`, change the `return Task(...)` in `load_task` to:

```python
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
```

- [ ] **Step 4: Parse known issues from Task.md in the scorer**

In `agentforge/evaluation/scorer.py`, add this module-level function after `REVIEW_PROMPT`:

```python
def _parse_known_issues(spec_text: str) -> tuple[str, int]:
    """Extract the Known Issues section and count enumerated issues from a Task.md.

    Returns (known_issues_text, total_issues). Falls back to the whole text and
    a count of 1 to avoid division by zero.
    """
    m = re.search(r"##\s*Known Issues\s*\n(.*?)(?=\n##\s|\Z)", spec_text, re.DOTALL)
    section = m.group(1).strip() if m else spec_text.strip()
    count = len(re.findall(r"^\s*\d+[\.\)]\s+", section, re.MULTILINE))
    return section, count if count > 0 else 1
```

In `score_with_quality`, replace the review branch's truth lookup (the lines with `problem_path = Path(task.problem_path)` and `known_issues = ...` and `total_issues = 3`) with:

```python
            if not task.spec_path or not Path(task.spec_path).exists():
                raise ValueError(
                    f"Review task {task.id} is missing its control-plane Task.md "
                    f"(spec_path={task.spec_path}). Hidden truth must live in "
                    f"Task.md, not problem.md."
                )

            spec_text = Path(task.spec_path).read_text()
            known_issues, total_issues = _parse_known_issues(spec_text)
```

- [ ] **Step 5: Migrate the 4 review tasks**

For each of the four tasks, strip the answer/category hints from `problem.md` and add a `Task.md` with exactly 3 concrete issues.

`tasks/005-review-bad-code/problem.md` → replace full content with:

```
# Review: Data Processing Module

Review `process.py` for bugs, inefficiencies, and code quality issues.
List all problems you find. The module is supposed to read a list of numbers,
filter out negatives, square the remaining ones, and return the sum.
```

Create `tasks/005-review-bad-code/Task.md`:

```
# Task Spec: Review Data Processing Module

## Known Issues

1. Logic bug: `process_numbers` squares each value before checking its sign, so negative inputs contribute positive squares instead of being filtered out.
2. Efficiency: `load_and_process` calls `f.readlines()`, loading the entire file into memory at once.
3. Code quality: `process.py` has no type hints and no docstrings.
```

`tasks/023-review-classes/problem.md` → replace full content with:

```
# Review: Class Hierarchy Design

Review `hierarchy.py` for design issues. The module defines an inheritance hierarchy
for shapes. Identify at least 3 problems with the class design.
```

Create `tasks/023-review-classes/Task.md`:

```
# Task Spec: Review Class Hierarchy Design

## Known Issues

1. LSP violation: `Square` subclasses `Rectangle` but overrides `set_width`/`set_height` to mutate both dimensions, breaking the `Rectangle` contract.
2. Misleading API: `Circle.volume()` returns the volume of a sphere (`4/3 * pi * r^3`), though a 2D circle has no volume.
3. Poor polymorphism: `Printer.print_shape` dispatches on `isinstance` checks instead of polymorphic methods.
```

`tasks/024-review-security/problem.md` → replace full content with:

```
# Review: Security Vulnerabilities

Review `handler.py` for security issues. The module handles user authentication and
data processing.

Identify at least 3 security problems.
```

Create `tasks/024-review-security/Task.md`:

```
# Task Spec: Review Security Vulnerabilities

## Known Issues

1. Hardcoded credentials: `DB_PASSWORD` and `API_KEY` are plaintext constants in source.
2. SQL injection: `authenticate` interpolates `username`/`password` directly into a SQL string.
3. Missing authorization: `get_user_profile` returns any user's profile with no check that `requester_id` is allowed.
```

`tasks/025-review-coupling/problem.md` → replace full content with:

```
# Review: Tightly Coupled Modules

Review `module_a.py` and `module_b.py` for tight coupling issues. These two modules
are highly interdependent, making them hard to test, maintain, or reuse separately.

Identify at least 3 problems.
```

Create `tasks/025-review-coupling/Task.md`:

```
# Task Spec: Review Tightly Coupled Modules

## Known Issues

1. Circular coupling through private APIs: `module_a` imports `module_b._apply_discount` and `module_b` imports `module_a._save_order_to_db`.
2. Mixed concerns: both modules hardcode the DB connection string and inline SQL instead of sharing a data-access layer.
3. Unsafe deserialization: `module_b.process_order` calls `eval()` on data read from the database.
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `uv run pytest tests/test_task_loader.py tests/test_scorer.py -v`
Expected: PASS (all task-loader and scorer tests)

- [ ] **Step 7: Run the full suite**

Run: `uv run pytest tests/ -v`
Expected: PASS (existing tests still green; the exploratory `test_gepa_e2e` skips without `OPENAI_API_KEY`)

- [ ] **Step 8: Commit**

```bash
git add agentforge/task_loader.py agentforge/evaluation/scorer.py tasks/005-review-bad-code tasks/023-review-classes tasks/024-review-security tasks/025-review-coupling tests/test_task_loader.py tests/test_scorer.py
git commit -m "fix: move review hidden truth from problem.md to Task.md control plane"
```

---

## Self-Review Notes (for the executor)

- Spec coverage: every spec section maps to a task — §1 taxonomy/routing → Tasks 3+4+5; §2 terminal state → Task 2; §3 leakage → Task 6; §4 data model → Task 1; §6 tests → inline in each task.
- Type consistency: `snapshot_tree`/`compute_final_diff` names are identical across Task 2's module, its tests, and the recorder/agent imports; `_parse_known_issues`/`_format_diff_summary`/`partition_reflections`/`write_defect_report` are used with the exact signatures defined in their tasks.
- Backward compat: recorder uses `state.get("snapshot_before", {})`; reflection uses `trajectory.get("final_diff", {})`; `Task.spec_path` defaults to `None` so existing non-review tasks and tests are unaffected.
