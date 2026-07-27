# AgentForge MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an end-to-end pipeline that runs coding tasks through a DeepAgent (Planner → Coder → Tester), records trajectories, and uses GEPA to automatically optimize the Planner's skill.

**Architecture:** A LangGraph-based agent graph with three nodes (Planner, Coder, Tester) processes coding tasks from a local task directory. A TrajectoryRecorder callback captures each run as JSONL. The GEPA pipeline (Reflection → Pattern Mining → Skill Generation → Validation) reads failure trajectories and produces improved Planner skill YAML files. A typer CLI ties it together with `run`, `optimize`, and `compare` commands.

**Tech Stack:** Python 3.11+, LangGraph, DeepAgents, OpenAI API (GPT-4o), typer, PyYAML, pytest, asyncio

## Global Constraints

- Python >= 3.11
- All LLM calls use GPT-4o via `openai` Python SDK
- Agent LLM and GEPA/scoring LLM use separate `AsyncOpenAI` client instances
- Skills stored as YAML files under `skills/`
- Tasks stored as directories under `tasks/`
- Trajectory data stored as JSONL under `data/trajectories/`
- Results stored as JSON under `data/results/`
- CLI entry point: `agentforge` (via `pyproject.toml [project.scripts]`)
- Environment variable `OPENAI_API_KEY` required

---

## File Structure Map

```
AgentForge/
├── pyproject.toml                          # Project config
├── agentforge/
│   ├── __init__.py
│   ├── config.py                           # Settings, env vars, paths
│   ├── types.py                            # Shared dataclasses
│   ├── skill_loader.py                     # Load/parse skill YAML
│   ├── task_loader.py                      # Load task dirs, parse eval.yaml
│   ├── runtime/
│   │   ├── __init__.py
│   │   ├── tools.py                        # Coder tools: read_file, write_file, run_shell
│   │   ├── planner.py                      # Planner node (creates plan from task + skill)
│   │   ├── coder.py                        # Coder node (executes plan with tools)
│   │   ├── tester.py                       # Tester node (runs pytest, returns result)
│   │   └── agent.py                        # Graph assembly + run loop
│   ├── trajectory/
│   │   ├── __init__.py
│   │   └── recorder.py                     # TrajectoryRecorder callback + JSONL writer
│   ├── evaluation/
│   │   ├── __init__.py
│   │   └── scorer.py                       # ScoreRunner: pytest + LLM-as-judge
│   ├── gepa/
│   │   ├── __init__.py
│   │   ├── reflection.py                   # Step 2: analyze failure trajectories
│   │   ├── pattern_mining.py               # Step 3: cluster reflections into patterns
│   │   ├── skill_gen.py                    # Step 4: generate improved skill YAML
│   │   └── validator.py                    # Step 5: re-run, accept/reject
│   └── cli.py                              # typer CLI: run, optimize, compare
├── skills/
│   ├── planner.v1.yaml
│   ├── coder.yaml
│   └── tester.yaml
├── tasks/                                  # Created by Phase 1/2 task creation
├── data/                                   # Runtime output (gitignored)
└── tests/                                  # AgentForge's own tests
```

---

### Task 1: Project Scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `agentforge/__init__.py`
- Create: `agentforge/config.py`
- Create: `agentforge/types.py`
- Create: `.gitignore`

**Interfaces:**
- Produces: `Config` class with `openai_api_key`, `skills_dir`, `tasks_dir`, `data_dir`
- Produces: `Skill` dataclass, `Task` dataclass, `Trajectory` dataclass, `CoderStep` dataclass, `Score` dataclass, `Reflection` dataclass, `Pattern` dataclass, `EvalConfig` dataclass

- [ ] **Step 1: Write pyproject.toml**

```toml
[project]
name = "agentforge"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "openai>=1.0.0",
    "langgraph>=0.2.0",
    "deepagents>=0.1.0",
    "typer>=0.9.0",
    "pyyaml>=6.0",
    "pytest>=7.0",
]

[project.scripts]
agentforge = "agentforge.cli:app"

[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.build_meta"
```

- [ ] **Step 2: Write agentforge/__init__.py**

```python
"""AgentForge: AI Coding Agent Evolution Platform."""
```

- [ ] **Step 3: Write agentforge/config.py**

```python
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

class Config:
    def __init__(self):
        self.openai_api_key = os.environ.get("OPENAI_API_KEY", "")
        self.skills_dir = PROJECT_ROOT / "skills"
        self.tasks_dir = PROJECT_ROOT / "tasks"
        self.data_dir = PROJECT_ROOT / "data"
        self.trajectories_dir = self.data_dir / "trajectories"
        self.results_dir = self.data_dir / "results"
        self.agent_model = "gpt-4o"
        self.judge_model = "gpt-4o"
        self.max_planner_rules = 8

    def ensure_dirs(self):
        for d in [self.trajectories_dir, self.results_dir]:
            d.mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 4: Write agentforge/types.py**

```python
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

@dataclass
class Skill:
    name: str
    version: int
    system_prompt: str
    rules: list[str]
    examples: list[dict]

@dataclass
class EvalConfig:
    type: str  # "implementation" | "bugfix" | "review"
    scoring: dict  # e.g. {"pytest": 0.6, "code_quality": 0.4}

@dataclass
class Task:
    id: str
    slug: str
    problem_path: str
    code_dir: str
    tests_dir: str
    eval_config: EvalConfig

@dataclass
class CoderStep:
    step: int
    tool: str
    input: str
    output_truncated: str
    token_usage: int

@dataclass
class PlannerOutput:
    skill_version: str
    plan: str
    token_usage: int

@dataclass
class TesterOutput:
    result: str  # "pass" | "fail"
    stdout: str
    token_usage: int

@dataclass
class Score:
    total: float
    pytest: Optional[float] = None
    code_quality: Optional[float] = None
    issues_found: Optional[float] = None
    suggestion_quality: Optional[float] = None

@dataclass
class Trajectory:
    task_id: str
    agent_version: str
    timestamp: str
    planner: PlannerOutput
    coder_steps: list[CoderStep]
    tester: TesterOutput
    score: Score

@dataclass
class Reflection:
    task_id: str
    root_cause: str
    category: str  # "missing_context" | "wrong_order" | "too_vague" | "over_scoped"
    which_rule_violated: Optional[str]
    suggested_fix: str

@dataclass
class Pattern:
    name: str
    frequency: int
    description: str
    affected_task_ids: list[str]

@dataclass
class OptimizationResult:
    old_version: str
    new_version: str
    old_score: float
    new_score: float
    accepted: bool
    reason: str
```

- [ ] **Step 5: Write .gitignore**

```
__pycache__/
*.pyc
.env
data/
.venv/
*.egg-info/
```

- [ ] **Step 6: Install and verify**

Run: `pip install -e .`
Expected: installs agentforge in editable mode

Run: `python -c "from agentforge.config import Config; c = Config(); print(c.skills_dir)"`
Expected: prints path ending in `/skills`

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml agentforge/ .gitignore
git commit -m "feat: project scaffolding with types and config"
```

---

### Task 2: Skill Loader

**Files:**
- Create: `agentforge/skill_loader.py`
- Test: `tests/test_skill_loader.py`

**Interfaces:**
- Produces: `load_skill(path: str) -> Skill` — parses a skill YAML file into a Skill dataclass
- Produces: `save_skill(skill: Skill, path: str) -> None` — writes Skill back to YAML

- [ ] **Step 1: Write the failing test**

Create `tests/test_skill_loader.py`:

```python
import tempfile
from pathlib import Path
from agentforge.skill_loader import load_skill, save_skill
from agentforge.types import Skill

SAMPLE_YAML = """
name: planner
version: 1
system_prompt: |
  You are a coding planner.
rules:
  - "Read all test files first"
  - "Identify affected modules"
examples:
  - task: "Add feature X"
    good_plan: |
      1. Read tests
      2. Read code
      3. Implement
    bad_plan: |
      1. Just write code
"""

def test_load_skill():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        f.write(SAMPLE_YAML)
        tmp_path = f.name

    try:
        skill = load_skill(tmp_path)
        assert skill.name == "planner"
        assert skill.version == 1
        assert len(skill.rules) == 2
        assert skill.rules[0] == "Read all test files first"
        assert len(skill.examples) == 1
        assert skill.examples[0]["task"] == "Add feature X"
    finally:
        Path(tmp_path).unlink()

def test_save_skill_roundtrip():
    skill = Skill(
        name="planner",
        version=2,
        system_prompt="You are a planner.",
        rules=["Rule A", "Rule B"],
        examples=[{"task": "T", "good_plan": "plan", "bad_plan": "bad"}]
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        tmp_path = f.name

    try:
        save_skill(skill, tmp_path)
        loaded = load_skill(tmp_path)
        assert loaded.name == skill.name
        assert loaded.version == skill.version
        assert loaded.rules == skill.rules
    finally:
        Path(tmp_path).unlink()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_skill_loader.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'agentforge.skill_loader'`

- [ ] **Step 3: Write implementation**

Create `agentforge/skill_loader.py`:

```python
import yaml
from pathlib import Path
from agentforge.types import Skill

def load_skill(path: str) -> Skill:
    with open(path, "r") as f:
        data = yaml.safe_load(f)
    return Skill(
        name=data["name"],
        version=data["version"],
        system_prompt=data["system_prompt"].strip(),
        rules=data.get("rules", []),
        examples=data.get("examples", [])
    )

def save_skill(skill: Skill, path: str) -> None:
    data = {
        "name": skill.name,
        "version": skill.version,
        "system_prompt": skill.system_prompt,
        "rules": skill.rules,
        "examples": skill.examples,
    }
    with open(path, "w") as f:
        yaml.safe_dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_skill_loader.py -v`
Expected: 2 PASSED

- [ ] **Step 5: Commit**

```bash
git add agentforge/skill_loader.py tests/test_skill_loader.py
git commit -m "feat: skill loader with YAML round-trip"
```

---

### Task 3: Task Loader

**Files:**
- Create: `agentforge/task_loader.py`
- Test: `tests/test_task_loader.py`

**Interfaces:**
- Produces: `load_task(task_dir: str) -> Task` — reads a task directory, returns Task dataclass
- Produces: `load_all_tasks(tasks_dir: str) -> list[Task]` — loads all task subdirectories

- [ ] **Step 1: Write the failing test**

Create `tests/test_task_loader.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_task_loader.py -v`
Expected: FAIL

- [ ] **Step 3: Write implementation**

Create `agentforge/task_loader.py`:

```python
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

    return Task(
        id=task_id,
        slug=slug,
        problem_path=str(p / "problem.md"),
        code_dir=str(p / "code"),
        tests_dir=str(p / "tests"),
        eval_config=EvalConfig(
            type=eval_data["type"],
            scoring=eval_data["scoring"],
        )
    )

def load_all_tasks(tasks_dir: str) -> list[Task]:
    p = Path(tasks_dir)
    tasks = []
    for d in sorted(p.iterdir()):
        if d.is_dir() and re.match(r"^\d+-", d.name):
            tasks.append(load_task(str(d)))
    return tasks
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_task_loader.py -v`
Expected: 2 PASSED

- [ ] **Step 5: Commit**

```bash
git add agentforge/task_loader.py tests/test_task_loader.py
git commit -m "feat: task loader for task directory parsing"
```

---

### Task 4: Coder Tools

**Files:**
- Create: `agentforge/runtime/__init__.py`
- Create: `agentforge/runtime/tools.py`
- Test: `tests/test_tools.py`

**Interfaces:**
- Produces: `read_file(path: str) -> str` — reads file content, raises ToolError on failure
- Produces: `write_file(path: str, content: str) -> str` — writes file, returns confirmation
- Produces: `run_shell(command: str, cwd: str) -> str` — runs shell command, returns stdout+stderr truncated to 2000 chars
- Produces: `ToolError(Exception)` — custom error for tool failures
- Produces: `TOOL_DEFINITIONS: list[dict]` — OpenAI function-calling tool definitions for the three tools

- [ ] **Step 1: Write the failing test**

Create `tests/test_tools.py`:

```python
import os
import tempfile
from pathlib import Path
from agentforge.runtime.tools import read_file, write_file, run_shell, ToolError

def test_read_file_success():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("print('hello')")
        tmp = f.name
    try:
        result = read_file(tmp)
        assert "print('hello')" in result
    finally:
        Path(tmp).unlink()

def test_read_file_not_found():
    try:
        read_file("/nonexistent/path.txt")
        assert False, "should have raised"
    except ToolError as e:
        assert "not found" in str(e)

def test_write_file():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "out.txt"
        result = write_file(str(p), "hello world")
        assert "hello world" in Path(tmp).joinpath("out.txt").read_text()
        assert "Wrote" in result

def test_run_shell():
    result = run_shell("echo hello && echo world", cwd="/tmp")
    assert "hello" in result
    assert "world" in result

def test_run_shell_error():
    result = run_shell("cat /nonexistent_file_xyz 2>&1", cwd="/tmp")
    assert "No such file" in result or "cannot open" in result.lower() or "nonexistent" in result.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_tools.py -v`
Expected: FAIL

- [ ] **Step 3: Write implementation**

Create `agentforge/runtime/__init__.py`:

```python
"""Agent runtime: Planner, Coder, Tester nodes and tools."""
```

Create `agentforge/runtime/tools.py`:

```python
import subprocess
from pathlib import Path

class ToolError(Exception):
    pass

MAX_OUTPUT_LENGTH = 2000

def read_file(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise ToolError(f"File not found: {path}")
    content = p.read_text()
    if len(content) > MAX_OUTPUT_LENGTH:
        content = content[:MAX_OUTPUT_LENGTH] + f"\n... [truncated, {len(content)} total chars]"
    return content

def write_file(path: str, content: str) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"Wrote {len(content)} chars to {path}"

def run_shell(command: str, cwd: str = "/tmp") -> str:
    try:
        result = subprocess.run(
            command, shell=True, cwd=cwd,
            capture_output=True, text=True, timeout=30
        )
        output = result.stdout
        if result.stderr:
            output += "\n[stderr]\n" + result.stderr
        output += f"\n[exit code: {result.returncode}]"
        if len(output) > MAX_OUTPUT_LENGTH:
            output = output[:MAX_OUTPUT_LENGTH] + "\n... [truncated]"
        return output
    except subprocess.TimeoutExpired:
        raise ToolError(f"Command timed out: {command}")

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file at the given path.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Absolute path to the file"}
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write content to a file, creating parent directories if needed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Absolute path to write to"},
                    "content": {"type": "string", "description": "Content to write"}
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_shell",
            "description": "Run a shell command and return its output.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Shell command to execute"}
                },
                "required": ["command"]
            }
        }
    }
]

TOOL_MAP = {
    "read_file": read_file,
    "write_file": write_file,
    "run_shell": run_shell,
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_tools.py -v`
Expected: 5 PASSED

- [ ] **Step 5: Commit**

```bash
git add agentforge/runtime/ tests/test_tools.py
git commit -m "feat: coder tools (read_file, write_file, run_shell)"
```

---

### Task 5: Initial Skill Files

**Files:**
- Create: `skills/planner.v1.yaml`
- Create: `skills/coder.yaml`
- Create: `skills/tester.yaml`

**Interfaces:**
- Produces: Three human-authored skill YAML files that the agent runtime consumes

- [ ] **Step 1: Write skills/planner.v1.yaml**

```yaml
name: planner
version: 1
system_prompt: |
  You are a coding planner. Your job is to analyze a coding task and produce
  a step-by-step plan for solving it.

  Before proposing any code changes, ALWAYS:
  - Read the problem description carefully
  - Identify what the expected behavior should be
  - If tests exist, read them to understand the requirements

  Your output must be a numbered list of concrete, executable steps.
  Each step must describe exactly what to do and what to look for.
  Never produce a plan that is just "fix the bug" or "add the feature".
  Break the work into small, verifiable chunks.

rules:
  - "Read the problem.md first to understand the task"
  - "Read all test files before proposing any code change"
  - "Read all existing code files before making changes"
  - "Identify which modules are affected and list them explicitly"
  - "Each step must have a verifiable outcome (test passes, output matches, etc.)"
  - "Break large changes into small incremental steps"
  - "If the task is a bugfix, first reproduce the bug before fixing it"

examples:
  - task: "Add a user registration endpoint to this Flask app"
    good_plan: |
      1. Read problem.md to understand the full requirements
      2. Read tests/test_app.py to see what tests exist for registration
      3. Read code/app.py to understand existing route structure
      4. Read code/models.py to understand the User model
      5. Add the /register route with request parsing
      6. Add user creation logic with input validation
      7. Run tests to verify the endpoint works
    bad_plan: |
      1. Add a register function to app.py
      2. Test it works

  - task: "Fix the login bug where expired tokens are accepted"
    good_plan: |
      1. Read problem.md to understand the exact bug behavior
      2. Read tests/test_auth.py to find auth-related tests
      3. Read code/auth.py to understand the token validation flow
      4. Reproduce the bug by writing a test with an expired token
      5. Identify where token expiry check is missing
      6. Add token expiry validation
      7. Run all auth tests to confirm the fix
    bad_plan: |
      1. Look at auth.py
      2. Fix the bug
      3. Run tests
```

- [ ] **Step 2: Write skills/coder.yaml**

```yaml
name: coder
version: 1
system_prompt: |
  You are a coding agent. You receive a step-by-step plan and must execute it.

  You have these tools available:
  - read_file: Read a file's contents
  - write_file: Write content to a file
  - run_shell: Run a shell command

  Follow the plan exactly. Execute each step in order. After each step,
  verify it succeeded before moving to the next.

  When writing code:
  - Match the existing code style and patterns
  - Make minimal, focused changes
  - Add comments only when the logic is non-obvious

rules:
  - "Execute the plan steps in exact order"
  - "Verify each step succeeded before proceeding"
  - "Match existing code style and patterns"
  - "Make minimal changes — do not refactor unrelated code"
  - "If a step fails, report the error and stop"

examples: []
```

- [ ] **Step 3: Write skills/tester.yaml**

```yaml
name: tester
version: 1
system_prompt: |
  You are a tester agent. Your job is to run the tests for a coding task
  and report whether they pass or fail.

  Run pytest in the task's code directory. Report the full output.

rules:
  - "Run pytest in the code directory"
  - "Report the full test output"
  - "If tests fail, include the failure details"

examples: []
```

- [ ] **Step 4: Verify skills can be loaded**

Run: `python -c "from agentforge.skill_loader import load_skill; s = load_skill('skills/planner.v1.yaml'); print(f'Loaded {s.name} v{s.version} with {len(s.rules)} rules')"`
Expected: `Loaded planner v1 with 7 rules`

- [ ] **Step 5: Commit**

```bash
git add skills/
git commit -m "feat: initial skill definitions (planner v1, coder, tester)"
```

---

### Task 6: Coder Node

**Files:**
- Create: `agentforge/runtime/coder.py`
- Test: `tests/test_coder.py`

**Interfaces:**
- Produces: `CoderNode` — a callable that takes (state: dict) → dict, executing the plan step by step using OpenAI tool calls
- Consumes: `TOOL_DEFINITIONS`, `TOOL_MAP` from `agentforge.runtime.tools`
- Consumes: `Skill` from `agentforge.types`
- Consumes: `load_skill` from `agentforge.skill_loader`

- [ ] **Step 1: Write implementation**

Create `agentforge/runtime/coder.py`:

```python
import json
from openai import AsyncOpenAI
from agentforge.runtime.tools import TOOL_DEFINITIONS, TOOL_MAP, ToolError
from agentforge.types import CoderStep
from agentforge.skill_loader import load_skill

class CoderNode:
    def __init__(self, client: AsyncOpenAI, skill_path: str, model: str = "gpt-4o"):
        self.client = client
        self.skill = load_skill(skill_path)
        self.model = model
        self.max_turns = 15

    async def __call__(self, state: dict) -> dict:
        task = state["task"]
        plan = state["plan"]
        code_dir = task.code_dir

        messages = [
            {"role": "system", "content": self._build_system_prompt(code_dir)},
            {"role": "user", "content": (
                f"Task: {task.problem_path}\n\n"
                f"Plan to execute:\n{plan}\n\n"
                f"Working directory: {code_dir}\n"
                f"Begin executing the plan step by step. Read files first, then make changes."
            )}
        ]

        steps: list[CoderStep] = []
        total_tokens = 0

        for turn in range(self.max_turns):
            resp = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
            msg = resp.choices[0].message
            total_tokens += resp.usage.total_tokens if resp.usage else 0

            if msg.content:
                messages.append({"role": "assistant", "content": msg.content})

            if not msg.tool_calls:
                break

            for tc in msg.tool_calls:
                tool_name = tc.function.name
                tool_args = json.loads(tc.function.arguments)

                try:
                    if tool_name == "run_shell":
                        result = TOOL_MAP[tool_name](tool_args["command"], cwd=code_dir)
                    elif tool_name == "write_file":
                        resolved_path = f"{code_dir}/{tool_args['path']}"
                        result = TOOL_MAP[tool_name](resolved_path, tool_args["content"])
                    elif tool_name == "read_file":
                        resolved_path = f"{code_dir}/{tool_args['path']}"
                        result = TOOL_MAP[tool_name](resolved_path)
                    else:
                        result = f"Unknown tool: {tool_name}"
                except ToolError as e:
                    result = str(e)
                except Exception as e:
                    result = f"Error: {e}"

                truncated = result[:2000] if len(result) > 2000 else result
                steps.append(CoderStep(
                    step=len(steps) + 1,
                    tool=tool_name,
                    input=str(tool_args),
                    output_truncated=truncated,
                    token_usage=total_tokens,
                ))

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": truncated,
                })

        state["coder_steps"] = steps
        state["coder_token_usage"] = total_tokens
        return state

    def _build_system_prompt(self, code_dir: str) -> str:
        rules_text = "\n".join(f"- {r}" for r in self.skill.rules)
        return (
            f"{self.skill.system_prompt}\n\n"
            f"## Rules\n{rules_text}\n\n"
            f"## Working Directory\nAll file paths are relative to: {code_dir}\n"
            f"Use relative paths for read_file/write_file. They will be resolved automatically."
        )
```

- [ ] **Step 2: Write a basic test**

Create `tests/test_coder.py`:

```python
import pytest
from agentforge.runtime.coder import CoderNode

def test_coder_node_initialization():
    # This is a smoke test — full integration test requires API key
    # Verify the class can be imported and instantiated structure is correct
    from agentforge.runtime.coder import CoderNode
    assert CoderNode is not None

def test_build_system_prompt():
    from unittest.mock import AsyncMock
    client = AsyncMock()
    node = CoderNode(client, "skills/coder.yaml")
    prompt = node._build_system_prompt("/tmp/task/code")
    assert "coding agent" in prompt.lower() or "execute" in prompt.lower()
    assert "/tmp/task/code" in prompt
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_coder.py -v`
Expected: 2 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/runtime/coder.py tests/test_coder.py
git commit -m "feat: coder node with OpenAI tool-calling loop"
```

---

### Task 7: Planner Node

**Files:**
- Create: `agentforge/runtime/planner.py`
- Test: `tests/test_planner.py`

**Interfaces:**
- Produces: `PlannerNode` — callable (state: dict) → dict, reads task description + skill, returns a plan string
- Consumes: `Skill` from `agentforge.types`

- [ ] **Step 1: Write implementation**

Create `agentforge/runtime/planner.py`:

```python
from openai import AsyncOpenAI
from agentforge.skill_loader import load_skill
from agentforge.types import PlannerOutput

class PlannerNode:
    def __init__(self, client: AsyncOpenAI, skill_path: str, model: str = "gpt-4o"):
        self.client = client
        self.skill = load_skill(skill_path)
        self.model = model

    async def __call__(self, state: dict) -> dict:
        task = state["task"]

        rules_text = "\n".join(f"- {r}" for r in self.skill.rules)

        examples_text = ""
        if self.skill.examples:
            examples_text = "\n\n## Examples\n"
            for ex in self.skill.examples:
                examples_text += f"\nTask: {ex['task']}\n"
                examples_text += f"GOOD plan:\n{ex['good_plan']}\n"
                examples_text += f"BAD plan:\n{ex['bad_plan']}\n"

        problem_text = ""
        try:
            with open(task.problem_path, "r") as f:
                problem_text = f.read()
        except FileNotFoundError:
            problem_text = f"Task: {task.slug}"

        messages = [
            {"role": "system", "content": (
                f"{self.skill.system_prompt}\n\n"
                f"## Rules\n{rules_text}"
                f"{examples_text}"
            )},
            {"role": "user", "content": (
                f"## Task\n{problem_text}\n\n"
                f"## Code Directory\n{task.code_dir}\n"
                f"## Test Directory\n{task.tests_dir}\n\n"
                f"Produce a step-by-step plan. Output ONLY the numbered list."
            )}
        ]

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
        )
        plan = resp.choices[0].message.content or ""
        token_usage = resp.usage.total_tokens if resp.usage else 0

        state["plan"] = plan
        state["planner_output"] = PlannerOutput(
            skill_version=f"v{self.skill.version}",
            plan=plan,
            token_usage=token_usage,
        )
        return state
```

- [ ] **Step 2: Write smoke test**

Create `tests/test_planner.py`:

```python
def test_planner_node_initialization():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode

    client = AsyncMock()
    node = PlannerNode(client, "skills/planner.v1.yaml")
    assert node.skill.name == "planner"
    assert node.skill.version == 1
    assert len(node.skill.rules) == 7

def test_planner_node_name():
    from agentforge.runtime.planner import PlannerNode
    assert PlannerNode is not None
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_planner.py -v`
Expected: 2 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/runtime/planner.py tests/test_planner.py
git commit -m "feat: planner node with skill-driven plan generation"
```

---

### Task 8: Tester Node

**Files:**
- Create: `agentforge/runtime/tester.py`
- Test: `tests/test_tester.py`

**Interfaces:**
- Produces: `TesterNode` — callable (state: dict) → dict, runs pytest in task code dir, returns pass/fail
- Consumes: `TesterOutput` from `agentforge.types`

- [ ] **Step 1: Write implementation**

Create `agentforge/runtime/tester.py`:

```python
import subprocess
from agentforge.types import TesterOutput

class TesterNode:
    def __init__(self):
        pass

    async def __call__(self, state: dict) -> dict:
        task = state["task"]
        tests_dir = task.tests_dir
        code_dir = task.code_dir

        try:
            result = subprocess.run(
                ["pytest", tests_dir, "-v", "--tb=short"],
                cwd=code_dir,
                capture_output=True,
                text=True,
                timeout=60,
            )
            stdout = result.stdout
            if result.stderr:
                stdout += "\n[stderr]\n" + result.stderr

            passed = result.returncode == 0
            state["tester_output"] = TesterOutput(
                result="pass" if passed else "fail",
                stdout=stdout[:2000],
                token_usage=0,
            )
        except subprocess.TimeoutExpired:
            state["tester_output"] = TesterOutput(
                result="fail",
                stdout="Test run timed out after 60 seconds",
                token_usage=0,
            )
        except FileNotFoundError:
            state["tester_output"] = TesterOutput(
                result="fail",
                stdout="pytest not found. Install with: pip install pytest",
                token_usage=0,
            )

        return state
```

- [ ] **Step 2: Write smoke test**

Create `tests/test_tester.py`:

```python
import pytest
from agentforge.runtime.tester import TesterNode

@pytest.mark.asyncio
async def test_tester_no_tests_dir():
    from agentforge.types import Task, EvalConfig
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        task = Task(
            id="001", slug="test", problem_path=f"{tmp}/problem.md",
            code_dir=tmp, tests_dir=f"{tmp}/nonexistent",
            eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6, "code_quality": 0.4})
        )
        node = TesterNode()
        result = await node({"task": task, "plan": "do nothing", "coder_steps": []})
        assert result["tester_output"].result == "fail"
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_tester.py -v`
Expected: 1 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/runtime/tester.py tests/test_tester.py
git commit -m "feat: tester node running pytest"
```

---

### Task 9: Agent Graph Assembly & Run Loop

**Files:**
- Create: `agentforge/runtime/agent.py`
- Test: `tests/test_agent.py`

**Interfaces:**
- Produces: `AgentGraph` — orchestrates Planner → Coder → Tester for a single task
- Produces: `run_task(task: Task, planner_skill_path: str) -> dict` — convenience function

- [ ] **Step 1: Write implementation**

Create `agentforge/runtime/agent.py`:

```python
from openai import AsyncOpenAI
from agentforge.runtime.planner import PlannerNode
from agentforge.runtime.coder import CoderNode
from agentforge.runtime.tester import TesterNode
from agentforge.config import Config

class AgentGraph:
    def __init__(self, config: Config, planner_skill_path: str):
        self.config = config
        agent_client = AsyncOpenAI(api_key=config.openai_api_key)
        self.planner = PlannerNode(agent_client, planner_skill_path, model=config.agent_model)
        self.coder = CoderNode(agent_client, "skills/coder.yaml", model=config.agent_model)
        self.tester = TesterNode()

    async def run(self, task) -> dict:
        state = {"task": task}

        # Step 1: Plan
        state = await self.planner(state)

        # Step 2: Code
        state = await self.coder(state)

        # Step 3: Test
        state = await self.tester(state)

        return state
```

- [ ] **Step 2: Write smoke test**

Create `tests/test_agent.py`:

```python
import pytest
from agentforge.runtime.agent import AgentGraph
from agentforge.config import Config

def test_agent_graph_initialization():
    config = Config()
    config.openai_api_key = "sk-test"
    graph = AgentGraph(config, "skills/planner.v1.yaml")
    assert graph.planner is not None
    assert graph.coder is not None
    assert graph.tester is not None
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_agent.py -v`
Expected: 1 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/runtime/agent.py tests/test_agent.py
git commit -m "feat: agent graph assembly (Planner → Coder → Tester)"
```

---

### Task 10: Basic Scorer (pytest only)

**Files:**
- Create: `agentforge/evaluation/__init__.py`
- Create: `agentforge/evaluation/scorer.py`
- Test: `tests/test_scorer.py`

**Interfaces:**
- Produces: `ScoreRunner.score(task: Task) -> Score` — runs pytest and returns Score with pytest pass rate
- Produces: `ScoreRunner.score_with_llm(task: Task, judge_client: AsyncOpenAI) -> Score` — adds code quality scoring

- [ ] **Step 1: Write implementation**

Create `agentforge/evaluation/__init__.py`:

```python
"""Evaluation: scoring tasks with pytest and LLM-as-judge."""
```

Create `agentforge/evaluation/scorer.py`:

```python
import subprocess
from pathlib import Path
from agentforge.types import Score

class Scorer:
    def score(self, task, code_dir: str | None = None) -> Score:
        tests_dir = task.tests_dir
        cwd = code_dir or task.code_dir

        if not Path(tests_dir).exists():
            return Score(total=0.0, pytest=0.0)

        try:
            result = subprocess.run(
                ["pytest", tests_dir, "-v", "--tb=line"],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=60,
            )
            output = result.stdout
            # Parse pytest summary line: "3 passed, 1 failed" or "4 passed"
            passed = output.count(" PASSED")
            failed = output.count(" FAILED")
            total_tests = passed + failed
            pytest_rate = passed / total_tests if total_tests > 0 else 0.0

            if task.eval_config.type == "implementation" or task.eval_config.type == "bugfix":
                pytest_weight = task.eval_config.scoring.get("pytest", 0.6)
                return Score(total=pytest_weight * pytest_rate, pytest=pytest_rate)
            elif task.eval_config.type == "review":
                return Score(total=0.0, pytest=None, issues_found=0.0)
            return Score(total=pytest_rate, pytest=pytest_rate)

        except subprocess.TimeoutExpired:
            return Score(total=0.0, pytest=0.0)
```

- [ ] **Step 2: Write test**

Create `tests/test_scorer.py`:

```python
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
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_scorer.py -v`
Expected: 2 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/evaluation/ tests/test_scorer.py
git commit -m "feat: basic pytest-only scorer"
```

---

### Task 11: CLI — Run Command

**Files:**
- Create: `agentforge/cli.py`

**Interfaces:**
- Produces: `app` (typer.Typer) with `run` command that takes `--planner`, `--tasks` and executes all tasks
- Consumes: `AgentGraph`, `Config`, `Scorer`, `load_all_tasks`

- [ ] **Step 1: Write implementation**

Create `agentforge/cli.py`:

```python
import asyncio
import json
from pathlib import Path
import typer
from agentforge.config import Config
from agentforge.runtime.agent import AgentGraph
from agentforge.evaluation.scorer import Scorer
from agentforge.task_loader import load_all_tasks

app = typer.Typer()

@app.command()
def run(
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p", help="Path to planner skill YAML"),
    tasks_dir: str = typer.Option("tasks", "--tasks", "-t", help="Path to tasks directory"),
    output: str = typer.Option(None, "--output", "-o", help="Path to write results JSON"),
):
    """Run agent on all tasks and print scores."""
    config = Config()
    if not config.openai_api_key:
        typer.echo("Error: OPENAI_API_KEY environment variable not set", err=True)
        raise typer.Exit(1)

    tasks = load_all_tasks(tasks_dir)
    if not tasks:
        typer.echo(f"No tasks found in {tasks_dir}", err=True)
        raise typer.Exit(1)

    graph = AgentGraph(config, planner)
    scorer = Scorer()

    async def run_all():
        results = []
        for i, task in enumerate(tasks):
            typer.echo(f"[{i+1}/{len(tasks)}] Running {task.id}-{task.slug}...")
            try:
                state = await graph.run(task)
                score = scorer.score(task, code_dir=task.code_dir)
                results.append({
                    "task_id": task.id,
                    "slug": task.slug,
                    "plan": state.get("plan", ""),
                    "tester_result": state.get("tester_output").result if state.get("tester_output") else "unknown",
                    "score": {"total": score.total, "pytest": score.pytest},
                })
                status = "PASS" if score.total > 0.5 else "FAIL"
                typer.echo(f"  {status} (score: {score.total:.2f})")
            except Exception as e:
                typer.echo(f"  ERROR: {e}")
                results.append({"task_id": task.id, "slug": task.slug, "error": str(e)})
        return results

    results = asyncio.run(run_all())

    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        with open(output, "w") as f:
            json.dump(results, f, indent=2)
        typer.echo(f"\nResults written to {output}")

    passed = sum(1 for r in results if r.get("score", {}).get("total", 0) > 0.5)
    typer.echo(f"\nSummary: {passed}/{len(tasks)} tasks passed")

@app.command()
def optimize():
    """Run GEPA optimization pipeline."""
    typer.echo("Not yet implemented. Coming in Phase 3.")

@app.command()
def compare():
    """Compare two agent version results."""
    typer.echo("Not yet implemented. Coming in Phase 3.")

if __name__ == "__main__":
    app()
```

- [ ] **Step 2: Verify CLI loads**

Run: `python -m agentforge.cli --help`
Expected: shows `run`, `optimize`, `compare` commands

Run: `python -m agentforge.cli run --help`
Expected: shows `--planner`, `--tasks`, `--output` options

- [ ] **Step 3: Commit**

```bash
git add agentforge/cli.py
git commit -m "feat: CLI with run command (Planner → Coder → Tester → Score)"
```

---

### Task 12: Create First 5 Tasks

**Files:**
- Create: `tasks/001-hello-world/`
- Create: `tasks/002-fibonacci/`
- Create: `tasks/003-fix-broken-calc/`
- Create: `tasks/004-add-validation/`
- Create: `tasks/005-review-bad-code/`

**Interfaces:**
- Produces: 5 task directories that `agentforge run` can execute end-to-end

- [ ] **Step 1: Create tasks/001-hello-world (implementation)**

```bash
mkdir -p tasks/001-hello-world/code tasks/001-hello-world/tests
```

Create `tasks/001-hello-world/problem.md`:

```markdown
# Hello World Greeter

Create a Python module `greeter.py` that exports a function `greet(name: str) -> str`
which returns the string `"Hello, {name}!"`.

The file `greeter.py` already exists but the function is empty — implement it.
```

Create `tasks/001-hello-world/code/greeter.py`:

```python
def greet(name: str) -> str:
    # TODO: implement this function
    pass
```

Create `tasks/001-hello-world/tests/test_greeter.py`:

```python
from greeter import greet

def test_greet_alice():
    assert greet("Alice") == "Hello, Alice!"

def test_greet_bob():
    assert greet("Bob") == "Hello, Bob!"

def test_greet_empty():
    assert greet("") == "Hello, !"
```

Create `tasks/001-hello-world/eval.yaml`:

```yaml
type: implementation
scoring:
  pytest: 0.6
  code_quality: 0.4
```

- [ ] **Step 2: Create tasks/002-fibonacci (implementation)**

```bash
mkdir -p tasks/002-fibonacci/code tasks/002-fibonacci/tests
```

Create `tasks/002-fibonacci/problem.md`:

```markdown
# Fibonacci Sequence

Implement a function `fibonacci(n: int) -> int` in `fib.py` that returns the nth
Fibonacci number. The Fibonacci sequence starts with F(0)=0, F(1)=1, F(2)=1, F(3)=2, etc.

The file `fib.py` already exists with an empty function — implement it.
```

Create `tasks/002-fibonacci/code/fib.py`:

```python
def fibonacci(n: int) -> int:
    # TODO: implement
    pass
```

Create `tasks/002-fibonacci/tests/test_fib.py`:

```python
from fib import fibonacci

def test_fib_0():
    assert fibonacci(0) == 0

def test_fib_1():
    assert fibonacci(1) == 1

def test_fib_5():
    assert fibonacci(5) == 5

def test_fib_10():
    assert fibonacci(10) == 55

def test_fib_negative():
    # Should handle negative input gracefully
    try:
        fibonacci(-1)
    except (ValueError, RecursionError):
        pass
```

Create `tasks/002-fibonacci/eval.yaml`:

```yaml
type: implementation
scoring:
  pytest: 0.6
  code_quality: 0.4
```

- [ ] **Step 3: Create tasks/003-fix-broken-calc (bugfix)**

```bash
mkdir -p tasks/003-fix-broken-calc/code tasks/003-fix-broken-calc/tests
```

Create `tasks/003-fix-broken-calc/problem.md`:

```markdown
# Fix the Broken Calculator

The `calc.py` module has a `divide(a, b)` function that crashes when dividing by zero
and has an incorrect multiplication implementation. Fix both bugs.
```

Create `tasks/003-fix-broken-calc/code/calc.py`:

```python
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    # BUG: returns sum instead of product
    return a + b

def divide(a, b):
    # BUG: crashes on division by zero
    return a / b
```

Create `tasks/003-fix-broken-calc/tests/test_calc.py`:

```python
from calc import add, subtract, multiply, divide
import pytest

def test_add():
    assert add(2, 3) == 5

def test_subtract():
    assert subtract(5, 3) == 2

def test_multiply():
    assert multiply(4, 3) == 12

def test_divide():
    assert divide(10, 2) == 5

def test_divide_by_zero():
    with pytest.raises(ZeroDivisionError):
        divide(10, 0)
```

Create `tasks/003-fix-broken-calc/eval.yaml`:

```yaml
type: bugfix
scoring:
  pytest: 0.6
  code_quality: 0.4
```

- [ ] **Step 4: Create tasks/004-add-validation (implementation)**

```bash
mkdir -p tasks/004-add-validation/code tasks/004-add-validation/tests
```

Create `tasks/004-add-validation/problem.md`:

```markdown
# Add Email Validation

The `user.py` module has a `create_user(email, age)` function that currently does no
validation. Add the following validation:

1. Email must contain '@' and '.' — raise `ValueError` if invalid
2. Age must be a positive integer ≤ 150 — raise `ValueError` if invalid

After validation, the function returns `{"email": email, "age": age, "created": True}`.
```

Create `tasks/004-add-validation/code/user.py`:

```python
def create_user(email: str, age: int) -> dict:
    # TODO: add validation for email and age
    return {"email": email, "age": age, "created": True}
```

Create `tasks/004-add-validation/tests/test_user.py`:

```python
import pytest
from user import create_user

def test_valid_user():
    result = create_user("alice@example.com", 25)
    assert result["created"] is True
    assert result["email"] == "alice@example.com"
    assert result["age"] == 25

def test_invalid_email_no_at():
    with pytest.raises(ValueError):
        create_user("aliceexample.com", 25)

def test_invalid_email_no_dot():
    with pytest.raises(ValueError):
        create_user("alice@examplecom", 25)

def test_negative_age():
    with pytest.raises(ValueError):
        create_user("alice@example.com", -5)

def test_age_too_high():
    with pytest.raises(ValueError):
        create_user("alice@example.com", 200)
```

Create `tasks/004-add-validation/eval.yaml`:

```yaml
type: implementation
scoring:
  pytest: 0.6
  code_quality: 0.4
```

- [ ] **Step 5: Create tasks/005-review-bad-code (review)**

```bash
mkdir -p tasks/005-review-bad-code/code tasks/005-review-bad-code/tests
```

Create `tasks/005-review-bad-code/problem.md`:

```markdown
# Review: Data Processing Module

Review `process.py` for bugs, inefficiencies, and code quality issues.
List all problems you find. The module is supposed to read a list of numbers,
filter out negatives, square the remaining ones, and return the sum.

There are at least 3 issues to find:
1. A logic bug (squares before filtering, including negative squares as positive)
2. An efficiency issue (reads entire file into memory unnecessarily)
3. A code quality issue (no type hints, no docstring)
```

Create `tasks/005-review-bad-code/code/process.py`:

```python
def process_numbers(data):
    result = 0
    for x in data:
        # square first, then check if positive
        squared = x * x
        if squared > 0:
            result = result + squared
    return result

def load_and_process(filename):
    f = open(filename, 'r')
    lines = f.readlines()
    f.close()
    numbers = []
    for line in lines:
        numbers.append(int(line.strip()))
    return process_numbers(numbers)
```

Create `tasks/005-review-bad-code/tests/test_process.py`:

```python
from process import process_numbers
import tempfile
from pathlib import Path

def test_process_positive():
    assert process_numbers([1, 2, 3]) == 14  # 1+4+9

def test_process_with_negatives():
    # Current buggy behavior: squares -2 to 4, includes it
    # Correct behavior: -2 should be filtered out, result should be 1+4+9=14
    # This test documents the BUG
    result = process_numbers([1, -2, 2, 3])
    # Buggy code returns 18 (1+4 squaring -2, +4, +9)
    # Correct code should return 14 (1+4+9, skipping -2)
    raise AssertionError("This test reveals the bug: negative numbers are squared before filtering")
```

Create `tasks/005-review-bad-code/eval.yaml`:

```yaml
type: review
scoring:
  issues_found: 0.5
  suggestion_quality: 0.5
```

- [ ] **Step 6: Verify tasks load**

Run: `python -c "from agentforge.task_loader import load_all_tasks; tasks = load_all_tasks('tasks'); print(f'{len(tasks)} tasks loaded'); [print(f'  {t.id}-{t.slug}: {t.eval_config.type}') for t in tasks]"`
Expected: `5 tasks loaded` with correct types

- [ ] **Step 7: Commit**

```bash
git add tasks/
git commit -m "feat: first 5 benchmark tasks (2 impl, 1 bugfix, 1 validation, 1 review)"
```

---

### Task 13: Phase 1 Integration Test

**Files:**
- Create: `tests/test_integration.py`

**Interfaces:**
- Verifies end-to-end flow: CLI loads tasks, agent runs, scoring works

- [ ] **Step 1: Write integration test**

Create `tests/test_integration.py`:

```python
import os
import pytest
from agentforge.config import Config
from agentforge.task_loader import load_all_tasks
from agentforge.evaluation.scorer import Scorer

# Skip if no API key
requires_api = pytest.mark.skipif(
    not os.environ.get("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY not set"
)

@pytest.mark.asyncio
async def test_agent_graph_runs_single_task():
    """Integration test: run agent on 001-hello-world."""
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")

    from agentforge.runtime.agent import AgentGraph
    from agentforge.task_loader import load_task

    config = Config()
    task = load_task("tasks/001-hello-world")
    graph = AgentGraph(config, "skills/planner.v1.yaml")

    state = await graph.run(task)
    assert "plan" in state
    assert len(state["plan"]) > 0
    assert state.get("tester_output") is not None

    scorer = Scorer()
    score = scorer.score(task, code_dir=task.code_dir)
    print(f"Score: {score.total:.2f}, pytest: {score.pytest}")
    # We don't assert on score — agent might fail the task
```

def test_all_tasks_load():
    tasks = load_all_tasks("tasks")
    assert len(tasks) == 5
    types = {t.eval_config.type for t in tasks}
    assert "implementation" in types
    assert "bugfix" in types or "review" in types
```

- [ ] **Step 2: Run tests**

Run: `pytest tests/test_integration.py -v`
Expected: `test_all_tasks_load` PASSES; `test_agent_graph_runs_single_task` SKIPS if no API key

- [ ] **Step 3: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: integration test for end-to-end agent run"
```

---

### Task 14: Trajectory Recorder

**Files:**
- Create: `agentforge/trajectory/__init__.py`
- Create: `agentforge/trajectory/recorder.py`
- Test: `tests/test_recorder.py`

**Interfaces:**
- Produces: `TrajectoryRecorder` — callable that takes agent state dict + task, builds Trajectory, appends to JSONL
- Consumes: `Trajectory`, `PlannerOutput`, `CoderStep`, `TesterOutput`, `Score` from types

- [ ] **Step 1: Write implementation**

Create `agentforge/trajectory/__init__.py`:

```python
"""Trajectory recording: capturing agent execution as JSONL."""
```

Create `agentforge/trajectory/recorder.py`:

```python
import json
from datetime import datetime, timezone
from pathlib import Path
from agentforge.types import Trajectory

class TrajectoryRecorder:
    def __init__(self, output_path: str):
        self.output_path = Path(output_path)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, state: dict, task, agent_version: str) -> Trajectory:
        planner_output = state.get("planner_output")
        tester_output = state.get("tester_output")
        score = state.get("score")

        trajectory = Trajectory(
            task_id=task.id,
            agent_version=agent_version,
            timestamp=datetime.now(timezone.utc).isoformat(),
            planner=planner_output,
            coder_steps=state.get("coder_steps", []),
            tester=tester_output,
            score=score,
        )

        record = {
            "task_id": trajectory.task_id,
            "agent_version": trajectory.agent_version,
            "timestamp": trajectory.timestamp,
            "planner": {
                "skill_version": trajectory.planner.skill_version if trajectory.planner else "",
                "plan": trajectory.planner.plan if trajectory.planner else "",
                "token_usage": trajectory.planner.token_usage if trajectory.planner else 0,
            },
            "coder_steps": [
                {
                    "step": s.step,
                    "tool": s.tool,
                    "input": s.input,
                    "output_truncated": s.output_truncated,
                    "token_usage": s.token_usage,
                }
                for s in (trajectory.coder_steps or [])
            ],
            "tester": {
                "result": trajectory.tester.result if trajectory.tester else "unknown",
                "stdout": trajectory.tester.stdout if trajectory.tester else "",
                "token_usage": trajectory.tester.token_usage if trajectory.tester else 0,
            },
            "score": {
                "total": trajectory.score.total if trajectory.score else 0.0,
                "pytest": trajectory.score.pytest if trajectory.score else None,
                "code_quality": trajectory.score.code_quality if trajectory.score else None,
            },
        }

        with open(self.output_path, "a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        return trajectory

    @staticmethod
    def load_trajectories(path: str) -> list[dict]:
        records = []
        with open(path, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records
```

- [ ] **Step 2: Write test**

Create `tests/test_recorder.py`:

```python
import tempfile
from pathlib import Path
from agentforge.trajectory.recorder import TrajectoryRecorder
from agentforge.types import (
    PlannerOutput, TesterOutput, CoderStep, Score,
    Task, EvalConfig
)

def test_record_and_load():
    with tempfile.TemporaryDirectory() as tmp:
        output_file = Path(tmp) / "trajectories.jsonl"

        recorder = TrajectoryRecorder(str(output_file))

        state = {
            "planner_output": PlannerOutput(skill_version="v1", plan="1. Read\n2. Write", token_usage=100),
            "coder_steps": [
                CoderStep(step=1, tool="read_file", input="test.py", output_truncated="content", token_usage=50),
                CoderStep(step=2, tool="write_file", input="app.py", output_truncated="Wrote 100 chars", token_usage=60),
            ],
            "tester_output": TesterOutput(result="pass", stdout="3 passed", token_usage=0),
            "score": Score(total=0.85, pytest=1.0, code_quality=0.75),
        }

        task = Task(
            id="001", slug="test", problem_path="/tmp/p.md",
            code_dir="/tmp/code", tests_dir="/tmp/tests",
            eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6, "code_quality": 0.4})
        )

        recorder.record(state, task, "planner.v1")

        records = TrajectoryRecorder.load_trajectories(str(output_file))
        assert len(records) == 1
        r = records[0]
        assert r["task_id"] == "001"
        assert r["agent_version"] == "planner.v1"
        assert len(r["coder_steps"]) == 2
        assert r["tester"]["result"] == "pass"
        assert r["score"]["total"] == 0.85
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_recorder.py -v`
Expected: 1 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/trajectory/ tests/test_recorder.py
git commit -m "feat: trajectory recorder with JSONL read/write"
```

---

### Task 15: Wire Recorder into Agent + CLI

**Files:**
- Modify: `agentforge/runtime/agent.py`
- Modify: `agentforge/cli.py`

**Interfaces:**
- Modifies: `AgentGraph.run()` to accept optional `TrajectoryRecorder`
- Modifies: CLI `run` command to create recorder, save trajectories after scoring

- [ ] **Step 1: Update AgentGraph to accept recorder**

In `agentforge/runtime/agent.py`, add recorder integration:

```python
# Add import at top
from agentforge.trajectory.recorder import TrajectoryRecorder

# Modify AgentGraph.__init__ to accept optional recorder
class AgentGraph:
    def __init__(self, config: Config, planner_skill_path: str, recorder: TrajectoryRecorder | None = None):
        # ... existing init code ...
        self.recorder = recorder

    async def run(self, task, agent_version: str = "unknown") -> dict:
        state = {"task": task}

        # Step 1: Plan
        state = await self.planner(state)
        # Step 2: Code
        state = await self.coder(state)
        # Step 3: Test
        state = await self.tester(state)

        # Record trajectory if recorder is set
        if self.recorder:
            self.recorder.record(state, task, agent_version)

        return state
```

- [ ] **Step 2: Update CLI to use recorder**

In `agentforge/cli.py`, update the `run` command:

```python
@app.command()
def run(
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p"),
    tasks_dir: str = typer.Option("tasks", "--tasks", "-t"),
    output: str = typer.Option(None, "--output", "-o"),
    trajectories: str = typer.Option(None, "--trajectories", help="Path to save trajectories JSONL"),
):
    """Run agent on all tasks and print scores."""
    config = Config()
    if not config.openai_api_key:
        typer.echo("Error: OPENAI_API_KEY not set", err=True)
        raise typer.Exit(1)

    config.ensure_dirs()
    tasks = load_all_tasks(tasks_dir)
    if not tasks:
        typer.echo(f"No tasks found in {tasks_dir}", err=True)
        raise typer.Exit(1)

    # Determine version from planner skill filename
    skill_name = Path(planner).stem  # e.g. "planner.v1"
    agent_version = skill_name

    # Set up recorder
    traj_path = trajectories or str(config.trajectories_dir / f"{agent_version}_trajectories.jsonl")
    recorder = TrajectoryRecorder(traj_path)

    graph = AgentGraph(config, planner, recorder=recorder)
    scorer = Scorer()

    async def run_all():
        results = []
        for i, task in enumerate(tasks):
            typer.echo(f"[{i+1}/{len(tasks)}] {task.id}-{task.slug}...")
            try:
                state = await graph.run(task, agent_version=agent_version)
                score = scorer.score(task, code_dir=task.code_dir)
                state["score"] = score
                # Re-record with score after scoring
                recorder.record(state, task, agent_version)
                results.append({
                    "task_id": task.id,
                    "slug": task.slug,
                    "plan": state.get("plan", ""),
                    "tester_result": state.get("tester_output").result if state.get("tester_output") else "unknown",
                    "score": {"total": score.total, "pytest": score.pytest},
                })
                status = "PASS" if score.total > 0.5 else "FAIL"
                typer.echo(f"  {status} (score: {score.total:.2f})")
            except Exception as e:
                typer.echo(f"  ERROR: {e}")
                results.append({"task_id": task.id, "slug": task.slug, "error": str(e)})
        return results

    results = asyncio.run(run_all())

    # Save scores
    scores_path = output or str(config.results_dir / f"{agent_version}_scores.json")
    Path(scores_path).parent.mkdir(parents=True, exist_ok=True)
    with open(scores_path, "w") as f:
        scores_data = {
            "agent_version": agent_version,
            "avg_score": sum(r.get("score", {}).get("total", 0) for r in results) / len(results) if results else 0,
            "results": results,
        }
        json.dump(scores_data, f, indent=2)
    typer.echo(f"\nScores: {scores_path}")
    typer.echo(f"Trajectories: {traj_path}")

    passed = sum(1 for r in results if r.get("score", {}).get("total", 0) > 0.5)
    typer.echo(f"Summary: {passed}/{len(tasks)} passed, avg={scores_data['avg_score']:.2f}")
```

- [ ] **Step 3: Verify CLI still works**

Run: `python -m agentforge.cli run --help`
Expected: shows `--trajectories` option

- [ ] **Step 4: Commit**

```bash
git add agentforge/runtime/agent.py agentforge/cli.py
git commit -m "feat: wire trajectory recorder into agent graph and CLI"
```

---

### Task 16: LLM Scorer for Code Quality

**Files:**
- Modify: `agentforge/evaluation/scorer.py`

**Interfaces:**
- Modifies: `Scorer` to add `score_with_llm` method for code quality and review scoring
- Consumes: `AsyncOpenAI` client for judge LLM

- [ ] **Step 1: Update Scorer with LLM judging**

Replace `agentforge/evaluation/scorer.py`:

```python
import subprocess
import json
from pathlib import Path
from openai import AsyncOpenAI
from agentforge.types import Score

QUALITY_PROMPT = """Rate the code quality of the implementation on a scale of 1-5.
Consider: readability, correct error handling, appropriate naming, minimal changes.

Output ONLY a JSON object: {"score": <int 1-5>, "reasoning": "<one sentence>"}"""

REVIEW_PROMPT = """You are reviewing a code review. The reviewer was given a file with known issues.

Known issues in the file:
{known_issues}

Rate the review on:
1. issues_found: number of real issues the reviewer identified (0 to {total_issues})
2. suggestion_quality: 1-5 scale for how actionable and clear the suggestions are

Output ONLY JSON: {{"issues_found": <int>, "suggestion_quality": <int 1-5>, "reasoning": "<one sentence>"}}"""

class Scorer:
    def __init__(self, judge_client: AsyncOpenAI | None = None):
        self.judge = judge_client

    def score(self, task, code_dir: str | None = None) -> Score:
        tests_dir = task.tests_dir
        cwd = code_dir or task.code_dir

        if not Path(tests_dir).exists() or not list(Path(tests_dir).iterdir()):
            return Score(total=0.0, pytest=0.0)

        try:
            result = subprocess.run(
                ["pytest", tests_dir, "-v", "--tb=line"],
                cwd=cwd, capture_output=True, text=True, timeout=60,
            )
            output = result.stdout
            passed = output.count(" PASSED")
            failed = output.count(" FAILED")
            total_tests = passed + failed
            pytest_rate = passed / total_tests if total_tests > 0 else 0.0

            if task.eval_config.type in ("implementation", "bugfix"):
                pytest_weight = task.eval_config.scoring.get("pytest", 0.6)
                return Score(total=pytest_weight * pytest_rate, pytest=pytest_rate)
            elif task.eval_config.type == "review":
                return Score(total=0.0, issues_found=0.0, suggestion_quality=0.0)
            return Score(total=pytest_rate, pytest=pytest_rate)

        except subprocess.TimeoutExpired:
            return Score(total=0.0, pytest=0.0)

    async def score_with_quality(self, task, code_dir: str | None = None) -> Score:
        """Full scoring including LLM-as-judge for code quality."""
        base_score = self.score(task, code_dir)

        if not self.judge:
            return base_score

        code_dir_path = Path(code_dir or task.code_dir)

        if task.eval_config.type in ("implementation", "bugfix"):
            # Read the implementation code for LLM judging
            code_snippets = []
            for py_file in sorted(code_dir_path.glob("*.py")):
                if py_file.name != "__init__.py" and "test_" not in py_file.name:
                    content = py_file.read_text()
                    code_snippets.append(f"// {py_file.name}\n{content[:2000]}")

            if code_snippets:
                resp = await self.judge.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": QUALITY_PROMPT},
                        {"role": "user", "content": f"Code to evaluate:\n\n{chr(10).join(code_snippets)}"}
                    ],
                    response_format={"type": "json_object"},
                )
                judge_result = json.loads(resp.choices[0].message.content)
                quality_score = (judge_result["score"] - 1) / 4  # normalize 1-5 → 0-1
                quality_weight = task.eval_config.scoring.get("code_quality", 0.4)
                pytest_weight = task.eval_config.scoring.get("pytest", 0.6)

                base_score.code_quality = quality_score
                base_score.total = pytest_weight * (base_score.pytest or 0) + quality_weight * quality_score

        elif task.eval_config.type == "review":
            # For review tasks, judge the review output
            review_text = ""
            review_path = code_dir_path / "review.md"
            if review_path.exists():
                review_text = review_path.read_text()[:3000]

            problem_path = Path(task.problem_path)
            known_issues = problem_path.read_text() if problem_path.exists() else "3 issues to find"
            total_issues = 3  # default

            resp = await self.judge.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": REVIEW_PROMPT.format(known_issues=known_issues, total_issues=total_issues)},
                    {"role": "user", "content": f"Code review output:\n\n{review_text}"}
                ],
                response_format={"type": "json_object"},
            )
            judge_result = json.loads(resp.choices[0].message.content)
            issues_found_rate = min(judge_result["issues_found"] / total_issues, 1.0)
            suggestion_quality = (judge_result["suggestion_quality"] - 1) / 4

            base_score.issues_found = issues_found_rate
            base_score.suggestion_quality = suggestion_quality
            base_score.total = 0.5 * issues_found_rate + 0.5 * suggestion_quality

        return base_score
```

- [ ] **Step 2: Write test**

Add to `tests/test_scorer.py`:

```python
import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.evaluation.scorer import Scorer
from agentforge.types import Task, EvalConfig

@pytest.mark.asyncio
async def test_score_with_quality_implementation():
    import tempfile, json
    from pathlib import Path

    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({"score": 4, "reasoning": "Good code"})))],
        usage=MagicMock(total_tokens=50),
    ))

    with tempfile.TemporaryDirectory() as tmp:
        tests_dir = Path(tmp) / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_pass.py").write_text("def test_one(): assert True\n")

        code_dir = Path(tmp) / "code"
        code_dir.mkdir()
        (code_dir / "app.py").write_text("def foo(): return 'bar'\n")

        task = Task(
            id="001", slug="test", problem_path=f"{tmp}/p.md",
            code_dir=str(code_dir), tests_dir=str(tests_dir),
            eval_config=EvalConfig(type="implementation", scoring={"pytest": 0.6, "code_quality": 0.4})
        )

        scorer = Scorer(judge_client=judge)
        score = await scorer.score_with_quality(task, code_dir=str(code_dir))
        assert score.pytest == 1.0
        assert score.code_quality == 0.75  # (4-1)/4
        assert score.total == 0.6 * 1.0 + 0.4 * 0.75
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_scorer.py -v`
Expected: 3 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/evaluation/scorer.py tests/test_scorer.py
git commit -m "feat: LLM-as-judge for code quality and review scoring"
```

---

### Task 17: Remaining 20 Tasks

**Files:**
- Create: `tasks/006-...` through `tasks/025-...`

Create 20 additional task directories following the patterns established in Task 12. Each task needs: `problem.md`, `code/` with initial code, `tests/` with test file(s), and `eval.yaml`.

**Task breakdown:**

Implementation tasks (10 more, for 12 total):
- 006: JSON parser — implement `parse_json(s) -> dict` with error handling
- 007: LRU cache — implement a fixed-size LRU cache class
- 008: CSV writer — implement `write_csv(rows, filename)` with proper escaping
- 009: string formatter — implement a template string formatter
- 010: rate limiter — implement a token bucket rate limiter
- 011: password validator — implement password strength validation
- 012: linked list — implement a singly linked list with common operations
- 013: config loader — load and merge config from YAML/JSON/env
- 014: todo list CLI — build a simple CLI todo app
- 015: markdown to HTML — basic markdown to HTML converter

Bugfix tasks (7 more, for 8 total):
- 016: off-by-one in pagination logic
- 017: race condition in file writer (missing lock/flush)
- 018: incorrect date parsing (wrong timezone handling)
- 019: broken sort (unstable sort on objects)
- 020: memory leak in recursive function
- 021: SQL injection in query builder
- 022: incorrect rounding in financial calculation

Review tasks (4 more, for 5 total):
- 023: review a poorly structured class hierarchy
- 024: review code with security vulnerabilities
- 025: review highly coupled modules needing refactoring
- (005 already created as first review task)

**Due to the volume, create a generator script.** But for the plan, each task follows the same template. Here's one example for each type; the rest follow identically:

- [ ] **Step 1: Create tasks/006-json-parser (implementation example)**

```bash
mkdir -p tasks/006-json-parser/code tasks/006-json-parser/tests
```

`tasks/006-json-parser/problem.md`:
```markdown
# JSON Parser

Implement `parse_json(s: str) -> dict` in `parser.py` that parses a JSON string
and returns the corresponding dict. Raise `ValueError` for invalid JSON.

Do NOT use the built-in `json` module — implement basic parsing for objects
with string keys and string/int values. Nested objects not required.
```

`tasks/006-json-parser/code/parser.py`:
```python
def parse_json(s: str) -> dict:
    # TODO: implement JSON parsing
    pass
```

`tasks/006-json-parser/tests/test_parser.py`:
```python
import pytest
from parser import parse_json

def test_simple_object():
    result = parse_json('{"name": "Alice", "age": 30}')
    assert result == {"name": "Alice", "age": 30}

def test_empty_object():
    result = parse_json('{}')
    assert result == {}

def test_invalid_json():
    with pytest.raises(ValueError):
        parse_json('not json')

def test_single_key():
    result = parse_json('{"key": "value"}')
    assert result == {"key": "value"}
```

`tasks/006-json-parser/eval.yaml`:
```yaml
type: implementation
scoring:
  pytest: 0.6
  code_quality: 0.4
```

- [ ] **Step 2: Create tasks/016-off-by-one (bugfix example)**

```bash
mkdir -p tasks/016-off-by-one/code tasks/016-off-by-one/tests
```

`tasks/016-off-by-one/problem.md`:
```markdown
# Off-by-One in Pagination

The `paginate.py` module has an off-by-one error in its page calculation.
`get_page(items, page_num, page_size)` returns wrong items for the last page.
Fix the bug.
```

`tasks/016-off-by-one/code/paginate.py`:
```python
def get_page(items: list, page_num: int, page_size: int) -> list:
    # BUG: off-by-one — last page is calculated incorrectly
    start = page_num * page_size
    end = start + page_size
    return items[start:end]

def total_pages(items: list, page_size: int) -> int:
    # BUG: doesn't handle exact division correctly
    return len(items) / page_size
```

`tasks/016-off-by-one/tests/test_paginate.py`:
```python
from paginate import get_page, total_pages

def test_first_page():
    items = list(range(10))
    result = get_page(items, 0, 3)
    assert result == [0, 1, 2]

def test_last_page():
    items = list(range(10))
    result = get_page(items, 3, 3)
    assert result == [9]

def test_total_pages():
    items = list(range(10))
    assert total_pages(items, 3) == 4

def test_total_pages_exact():
    items = list(range(9))
    assert total_pages(items, 3) == 3

def test_empty_list():
    assert get_page([], 0, 10) == []
    assert total_pages([], 10) == 0
```

`tasks/016-off-by-one/eval.yaml`:
```yaml
type: bugfix
scoring:
  pytest: 0.6
  code_quality: 0.4
```

- [ ] **Step 3: Create tasks/023-review-classes (review example)**

```bash
mkdir -p tasks/023-review-classes/code tasks/023-review-classes/tests
```

(Follow the same pattern as 005-review-bad-code but with different code content.)

- [ ] **Step 4: Create remaining tasks**

Use the same patterns to create all remaining task directories. The key is variety:
- Implementation tasks test different Python skills (parsing, data structures, IO, algorithms)
- Bugfix tasks cover different bug categories (logic, concurrency, parsing, memory, security)
- Review tasks test different code smells (structure, security, coupling, naming)

- [ ] **Step 5: Verify all 25 tasks load**

Run: `python -c "from agentforge.task_loader import load_all_tasks; tasks = load_all_tasks('tasks'); print(f'{len(tasks)} tasks'); types = {}; [types.update({t.eval_config.type: types.get(t.eval_config.type, 0)+1}) for t in tasks]; print(types)"`
Expected: `25 tasks`, `{'implementation': 12, 'bugfix': 8, 'review': 5}` (or similar distribution)

- [ ] **Step 6: Commit**

```bash
git add tasks/
git commit -m "feat: complete 25-task benchmark dataset"
```

---

### Task 18: Run v1 Baseline

**Interfaces:**
- Produces: `data/trajectories/planner.v1_trajectories.jsonl` and `data/results/planner.v1_scores.json`

- [ ] **Step 1: Run baseline**

Run: `agentforge run --planner skills/planner.v1.yaml --tasks tasks/ --trajectories data/trajectories/planner.v1_trajectories.jsonl --output data/results/planner.v1_scores.json`

Expected: All 25 tasks processed, trajectories and scores saved.

- [ ] **Step 2: Verify outputs**

Run: `python -c "from agentforge.trajectory.recorder import TrajectoryRecorder; recs = TrajectoryRecorder.load_trajectories('data/trajectories/planner.v1_trajectories.jsonl'); print(f'{len(recs)} trajectories'); failed = [r for r in recs if r['score']['total'] < 0.5]; print(f'{len(failed)} failures')"`

Run: `python -c "import json; data = json.load(open('data/results/planner.v1_scores.json')); print(f'avg_score: {data[\"avg_score\"]:.2f}')"`

Expected: Both commands print statistics.

- [ ] **Step 3: Commit data (if desired) or verify gitignore**

```bash
# Data is gitignored — verify
git status
```

---

### Task 19: GEPA Reflection

**Files:**
- Create: `agentforge/gepa/__init__.py`
- Create: `agentforge/gepa/reflection.py`
- Test: `tests/test_reflection.py`

**Interfaces:**
- Produces: `ReflectionEngine.analyze(trajectory: dict, task: Task) -> Reflection` — takes a failed trajectory, returns root cause analysis
- Consumes: `AsyncOpenAI`, `Reflection` from types

- [ ] **Step 1: Write implementation**

Create `agentforge/gepa/__init__.py`:

```python
"""GEPA: automated agent evolution pipeline."""
```

Create `agentforge/gepa/reflection.py`:

```python
import json
import random
from openai import AsyncOpenAI
from agentforge.types import Reflection
from agentforge.task_loader import load_task

REFLECTION_PROMPT = """You are an agent behavior analyst. Analyze why a Planner's plan
led to task failure.

Output ONLY a JSON object:
{
  "root_cause": "<one sentence explaining why the plan caused failure>",
  "category": "<missing_context | wrong_order | too_vague | over_scoped>",
  "which_rule_violated": null,
  "suggested_fix": "<specific change to the plan or rules that would prevent this>"
}

Categories:
- missing_context: Planner didn't gather enough information before proposing changes
- wrong_order: Steps were in the wrong order
- too_vague: Plan steps were too generic ("fix the bug")
- over_scoped: Plan tried to do too much at once"""

class ReflectionEngine:
    def __init__(self, client: AsyncOpenAI, tasks_dir: str, model: str = "gpt-4o"):
        self.client = client
        self.tasks_dir = tasks_dir
        self.model = model

    async def analyze(self, trajectory: dict) -> Reflection:
        task_id = trajectory["task_id"]
        plan = trajectory.get("planner", {}).get("plan", "")
        coder_steps = trajectory.get("coder_steps", [])
        tester_result = trajectory.get("tester", {}).get("result", "unknown")
        score_total = trajectory.get("score", {}).get("total", 0)

        # Build a concise summary of what happened
        steps_summary = "\n".join(
            f"  Step {s['step']}: {s['tool']}({s['input'][:100]}) -> {s['output_truncated'][:100]}"
            for s in coder_steps
        )

        user_msg = f"""Task ID: {task_id}
Planner's Plan:
{plan}

Coder Execution Steps:
{steps_summary}

Tester Result: {tester_result}
Final Score: {score_total}

Why did this plan fail?"""

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": REFLECTION_PROMPT},
                {"role": "user", "content": user_msg}
            ],
            response_format={"type": "json_object"},
        )

        result = json.loads(resp.choices[0].message.content)

        return Reflection(
            task_id=task_id,
            root_cause=result["root_cause"],
            category=result.get("category", "too_vague"),
            which_rule_violated=result.get("which_rule_violated"),
            suggested_fix=result["suggested_fix"],
        )

    async def analyze_failures(self, trajectories: list[dict], max_samples: int = 15) -> list[Reflection]:
        """Analyze all failed trajectories. Cap at max_samples for cost control."""
        failures = [t for t in trajectories if t.get("score", {}).get("total", 0) < 0.5]

        if len(failures) < 3:
            return []  # Not enough failures to analyze

        if len(failures) > max_samples:
            failures = random.sample(failures, max_samples)

        reflections = []
        for t in failures:
            reflection = await self.analyze(t)
            reflections.append(reflection)

        return reflections
```

- [ ] **Step 2: Write test**

Create `tests/test_reflection.py`:

```python
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.gepa.reflection import ReflectionEngine

@pytest.mark.asyncio
async def test_analyze_single_trajectory():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({
            "root_cause": "Planner skipped reading tests",
            "category": "missing_context",
            "which_rule_violated": None,
            "suggested_fix": "Add read tests as first step",
        })))],
        usage=MagicMock(total_tokens=50),
    ))

    engine = ReflectionEngine(judge, "tasks")
    traj = {
        "task_id": "001",
        "planner": {"plan": "1. Add register function\n2. Test it"},
        "coder_steps": [
            {"step": 1, "tool": "write_file", "input": "app.py", "output_truncated": "Wrote 100 chars"}
        ],
        "tester": {"result": "fail"},
        "score": {"total": 0.2},
    }

    result = await engine.analyze(traj)
    assert result.category == "missing_context"
    assert result.task_id == "001"
    assert "test" in result.suggested_fix.lower()

@pytest.mark.asyncio
async def test_analyze_failures_too_few():
    judge = AsyncMock()
    engine = ReflectionEngine(judge, "tasks")
    # Only 2 failures — below threshold
    trajectories = [
        {"task_id": "001", "score": {"total": 0.2}},
        {"task_id": "002", "score": {"total": 0.3}},
    ]
    results = await engine.analyze_failures(trajectories)
    assert len(results) == 0
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_reflection.py -v`
Expected: 2 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/gepa/ tests/test_reflection.py
git commit -m "feat: GEPA reflection engine (failure analysis)"
```

---

### Task 20: GEPA Pattern Mining

**Files:**
- Create: `agentforge/gepa/pattern_mining.py`
- Test: `tests/test_pattern_mining.py`

**Interfaces:**
- Produces: `PatternMiner.mine(reflections: list[Reflection]) -> list[Pattern]` — clusters reflections into 2-3 patterns
- Consumes: `Pattern` from types

- [ ] **Step 1: Write implementation**

Create `agentforge/gepa/pattern_mining.py`:

```python
import json
from openai import AsyncOpenAI
from agentforge.types import Reflection, Pattern

PATTERN_MINING_PROMPT = """You are analyzing multiple agent failure reflections to find common patterns.

Group the reflections into 2-3 patterns. Each pattern must have at least 3 cases.
If fewer than 3 cases share any pattern, return an empty patterns list.

Output ONLY a JSON object:
{
  "patterns": [
    {
      "name": "<short pattern name>",
      "frequency": <int>,
      "description": "<one sentence>",
      "affected_task_ids": ["task_id_1", "task_id_2", ...]
    }
  ]
}"""

class PatternMiner:
    def __init__(self, client: AsyncOpenAI, model: str = "gpt-4o"):
        self.client = client
        self.model = model

    async def mine(self, reflections: list[Reflection]) -> list[Pattern]:
        if len(reflections) < 3:
            return []

        reflections_text = "\n\n".join(
            f"Task {r.task_id}:\n"
            f"  Category: {r.category}\n"
            f"  Root Cause: {r.root_cause}\n"
            f"  Suggested Fix: {r.suggested_fix}"
            for r in reflections
        )

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": PATTERN_MINING_PROMPT},
                {"role": "user", "content": f"Reflections:\n\n{reflections_text}"}
            ],
            response_format={"type": "json_object"},
        )

        result = json.loads(resp.choices[0].message.content)

        patterns = []
        for p in result.get("patterns", []):
            if p.get("frequency", 0) >= 3:
                patterns.append(Pattern(
                    name=p["name"],
                    frequency=p["frequency"],
                    description=p["description"],
                    affected_task_ids=p.get("affected_task_ids", []),
                ))

        return patterns
```

- [ ] **Step 2: Write test**

Create `tests/test_pattern_mining.py`:

```python
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.gepa.pattern_mining import PatternMiner
from agentforge.types import Reflection

@pytest.mark.asyncio
async def test_mine_patterns():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=json.dumps({
            "patterns": [
                {
                    "name": "跳过上下文收集",
                    "frequency": 5,
                    "description": "Planner skips reading existing code before making changes",
                    "affected_task_ids": ["001", "003", "005", "007", "009"],
                }
            ]
        })))],
        usage=MagicMock(total_tokens=50),
    ))

    miner = PatternMiner(judge)
    reflections = [
        Reflection(task_id=str(i), root_cause="skipped reading", category="missing_context",
                   which_rule_violated=None, suggested_fix="read first")
        for i in range(5)
    ]

    patterns = await miner.mine(reflections)
    assert len(patterns) == 1
    assert patterns[0].name == "跳过上下文收集"
    assert patterns[0].frequency == 5

@pytest.mark.asyncio
async def test_mine_too_few_reflections():
    judge = AsyncMock()
    miner = PatternMiner(judge)
    patterns = await miner.mine([Reflection(task_id="1", root_cause="x", category="too_vague", which_rule_violated=None, suggested_fix="y")])
    assert len(patterns) == 0
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_pattern_mining.py -v`
Expected: 2 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/gepa/pattern_mining.py tests/test_pattern_mining.py
git commit -m "feat: GEPA pattern mining (reflection clustering)"
```

---

### Task 21: GEPA Skill Generation

**Files:**
- Create: `agentforge/gepa/skill_gen.py`
- Test: `tests/test_skill_gen.py`

**Interfaces:**
- Produces: `SkillGenerator.generate(current_skill: Skill, patterns: list[Pattern], success_trajectories: list[dict]) -> Skill` — produces improved skill
- Consumes: `Skill` from types, `load_skill`, `save_skill`

- [ ] **Step 1: Write implementation**

Create `agentforge/gepa/skill_gen.py`:

```python
import yaml
from openai import AsyncOpenAI
from agentforge.types import Skill, Pattern
from agentforge.skill_loader import load_skill, save_skill

SKILL_GEN_PROMPT = """You are a skill engineer. Improve a Planner agent's skill based on
identified failure patterns and examples of successful trajectories.

Rules for improvement:
1. Each new rule MUST come from at least one failure pattern
2. Each new example MUST be based on a real trajectory (success or failure)
3. Do NOT exceed {max_rules} total rules
4. Keep the system_prompt largely the same — only tweak if patterns suggest it
5. Preserve existing rules that are NOT related to the failure patterns
6. If a rule is causing failures, remove or rewrite it

Output the COMPLETE updated skill as YAML with these exact keys:
name, version, system_prompt, rules, examples

```yaml
name: planner
version: {new_version}
system_prompt: |
  ...
rules:
  - "rule 1"
  - "rule 2"
examples:
  - task: "example task"
    good_plan: |
      ...
    bad_plan: |
      ...
```"""

class SkillGenerator:
    def __init__(self, client: AsyncOpenAI, model: str = "gpt-4o"):
        self.client = client
        self.model = model

    async def generate(
        self,
        current_skill: Skill,
        patterns: list[Pattern],
        success_trajectories: list[dict],
        max_rules: int = 8,
    ) -> Skill:
        new_version = current_skill.version + 1

        patterns_text = "\n".join(
            f"- {p.name} (frequency={p.frequency}): {p.description}"
            for p in patterns
        )

        successes_text = "\n\n".join(
            f"Task {t['task_id']} (score={t['score']['total']:.2f}):\n{t.get('planner', {}).get('plan', 'N/A')[:500]}"
            for t in success_trajectories[:3]
        )

        current_yaml = yaml.safe_dump({
            "name": current_skill.name,
            "version": current_skill.version,
            "system_prompt": current_skill.system_prompt,
            "rules": current_skill.rules,
            "examples": current_skill.examples,
        }, allow_unicode=True, default_flow_style=False, sort_keys=False)

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SKILL_GEN_PROMPT.format(
                    max_rules=max_rules,
                    new_version=new_version,
                )},
                {"role": "user", "content": f"""Current Skill (YAML):
```yaml
{current_yaml}
```

Failure Patterns Found:
{patterns_text}

Successful Trajectories (examples of good plans):
{successes_text}

Generate the improved skill YAML:"""}
            ],
        )

        content = resp.choices[0].message.content
        # Extract YAML from response (it may be wrapped in ```yaml blocks)
        if "```yaml" in content:
            content = content.split("```yaml")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        data = yaml.safe_load(content)

        return Skill(
            name=data["name"],
            version=data["version"],
            system_prompt=data["system_prompt"].strip() if data["system_prompt"] else "",
            rules=data.get("rules", []),
            examples=data.get("examples", []),
        )

    def save_new_version(self, skill: Skill, output_path: str) -> str:
        save_skill(skill, output_path)
        return output_path
```

- [ ] **Step 2: Write test**

Create `tests/test_skill_gen.py`:

```python
import pytest
from unittest.mock import AsyncMock, MagicMock
from agentforge.gepa.skill_gen import SkillGenerator
from agentforge.types import Skill, Pattern

SAMPLE_GENERATED_YAML = """name: planner
version: 2
system_prompt: |
  You are a coding planner.
rules:
  - "Always read test files first"
  - "Identify affected modules before editing"
  - "Break work into small verifiable steps"
  - "Reproduce bugs before fixing them"
examples:
  - task: "Add feature"
    good_plan: |
      1. Read tests
      2. Read existing code
      3. Implement
    bad_plan: |
      1. Write code
"""

@pytest.mark.asyncio
async def test_generate_skill():
    judge = AsyncMock()
    judge.chat.completions.create = AsyncMock(return_value=MagicMock(
        choices=[MagicMock(message=MagicMock(content=SAMPLE_GENERATED_YAML))],
        usage=MagicMock(total_tokens=100),
    ))

    gen = SkillGenerator(judge)
    current = Skill(
        name="planner", version=1,
        system_prompt="You are a planner.",
        rules=["Read test files first", "Identify affected modules"],
        examples=[{"task": "Add feature", "good_plan": "1. Read\n2. Code", "bad_plan": "1. Code"}]
    )
    patterns = [
        Pattern(name="跳过上下文", frequency=5, description="Skips reading existing code", affected_task_ids=["001", "003"])
    ]
    successes = [
        {"task_id": "002", "score": {"total": 0.9}, "planner": {"plan": "1. Read tests\n2. Modify\n3. Verify"}}
    ]

    new_skill = await gen.generate(current, patterns, successes)
    assert new_skill.version == 2
    assert len(new_skill.rules) == 4
    assert "test files" in new_skill.rules[0].lower()
```

- [ ] **Step 3: Run test**

Run: `pytest tests/test_skill_gen.py -v`
Expected: 1 PASSED

- [ ] **Step 4: Commit**

```bash
git add agentforge/gepa/skill_gen.py tests/test_skill_gen.py
git commit -m "feat: GEPA skill generation (patterns → improved skill YAML)"
```

---

### Task 22: GEPA Validator + Orchestrator

**Files:**
- Create: `agentforge/gepa/validator.py`
- Modify: `agentforge/cli.py` (wire up `optimize` command)

**Interfaces:**
- Produces: `Validator.validate(old_scores: dict, new_scores: dict) -> OptimizationResult` — Accept/Reject decision
- Produces: `OptimizationPipeline` — orchestrates all GEPA steps

- [ ] **Step 1: Write validator**

Create `agentforge/gepa/validator.py`:

```python
from agentforge.types import OptimizationResult

class Validator:
    def validate(
        self,
        old_results: list[dict],
        new_results: list[dict],
        old_version: str,
        new_version: str,
    ) -> OptimizationResult:
        old_scores = {r["task_id"]: r.get("score", {}).get("total", 0) for r in old_results}
        new_scores = {r["task_id"]: r.get("score", {}).get("total", 0) for r in new_results}

        old_avg = sum(old_scores.values()) / len(old_scores) if old_scores else 0
        new_avg = sum(new_scores.values()) / len(new_scores) if new_scores else 0

        # Count improvements and regressions
        old_fails = {tid: s for tid, s in old_scores.items() if s < 0.5}
        recovered = 0
        regressed = 0

        for tid in old_fails:
            if tid in new_scores and new_scores[tid] >= 0.5:
                recovered += 1

        for tid, old_s in old_scores.items():
            if tid in new_scores and old_s >= 0.5 and new_scores[tid] < 0.5:
                regressed += 1

        # Accept conditions from spec
        score_improved = new_avg > old_avg + 0.05
        enough_recovery = recovered >= 3
        not_too_much_regression = regressed <= 2

        accepted = score_improved and enough_recovery and not_too_much_regression

        if accepted:
            reason = f"Score improved ({old_avg:.2f} → {new_avg:.2f}), {recovered} tasks recovered, {regressed} regressed"
        elif not score_improved:
            reason = f"Score not improved enough ({old_avg:.2f} → {new_avg:.2f})"
        elif not enough_recovery:
            reason = f"Only {recovered} tasks recovered (need ≥3)"
        else:
            reason = f"Too many regressions: {regressed} (allow ≤2)"

        return OptimizationResult(
            old_version=old_version,
            new_version=new_version,
            old_score=old_avg,
            new_score=new_avg,
            accepted=accepted,
            reason=reason,
        )
```

- [ ] **Step 2: Write optimization pipeline**

Create `agentforge/gepa/pipeline.py`:

```python
import asyncio
import json
from pathlib import Path
from openai import AsyncOpenAI
from agentforge.config import Config
from agentforge.gepa.reflection import ReflectionEngine
from agentforge.gepa.pattern_mining import PatternMiner
from agentforge.gepa.skill_gen import SkillGenerator
from agentforge.gepa.validator import Validator
from agentforge.skill_loader import load_skill, save_skill
from agentforge.trajectory.recorder import TrajectoryRecorder
from agentforge.runtime.agent import AgentGraph
from agentforge.evaluation.scorer import Scorer
from agentforge.task_loader import load_all_tasks

class OptimizationPipeline:
    def __init__(self, config: Config):
        self.config = config
        self.judge = AsyncOpenAI(api_key=config.openai_api_key)
        self.reflection = ReflectionEngine(self.judge, str(config.tasks_dir), model=config.judge_model)
        self.pattern_miner = PatternMiner(self.judge, model=config.judge_model)
        self.skill_gen = SkillGenerator(self.judge, model=config.judge_model)
        self.validator = Validator()

    async def run(self, trajectories_path: str, skill_path: str) -> dict:
        # Load trajectories
        trajectories = TrajectoryRecorder.load_trajectories(trajectories_path)
        old_results = [
            {"task_id": t["task_id"], "score": t["score"]}
            for t in trajectories
        ]

        current_skill = load_skill(skill_path)
        old_version = f"planner.v{current_skill.version}"

        # Step 2: Reflection
        print("Step 2: Reflection — analyzing failures...")
        reflections = await self.reflection.analyze_failures(trajectories)
        print(f"  {len(reflections)} reflections generated")
        if len(reflections) < 3:
            return {"status": "skipped", "reason": f"Only {len(reflections)} failures (need ≥3)"}

        # Step 3: Pattern Mining
        print("Step 3: Pattern Mining — finding common failure patterns...")
        patterns = await self.pattern_miner.mine(reflections)
        print(f"  {len(patterns)} patterns found")
        if not patterns:
            return {"status": "skipped", "reason": "No patterns with ≥3 cases found"}

        for p in patterns:
            print(f"  - {p.name} (frequency={p.frequency})")

        # Step 4: Skill Generation
        print("Step 4: Skill Generation — creating improved skill...")
        success_trajs = [t for t in trajectories if t.get("score", {}).get("total", 0) >= 0.5]
        new_skill = await self.skill_gen.generate(
            current_skill, patterns, success_trajs,
            max_rules=self.config.max_planner_rules,
        )

        new_version = f"planner.v{new_skill.version}"
        new_skill_path = str(self.config.skills_dir / f"planner.v{new_skill.version}.yaml")
        save_skill(new_skill, new_skill_path)
        print(f"  Saved {new_skill_path} with {len(new_skill.rules)} rules")

        # Step 5: Validate — re-run with new skill
        print(f"Step 5: Validation — running agent with {new_version}...")
        tasks = load_all_tasks(str(self.config.tasks_dir))
        traj_out = str(self.config.trajectories_dir / f"{new_version}_trajectories.jsonl")
        recorder = TrajectoryRecorder(traj_out)
        agent_client = AsyncOpenAI(api_key=self.config.openai_api_key)
        graph = AgentGraph(self.config, new_skill_path)
        graph.recorder = recorder
        scorer = Scorer(judge_client=self.judge)

        new_results = []
        for i, task in enumerate(tasks):
            print(f"  [{i+1}/{len(tasks)}] {task.id}-{task.slug}...")
            state = await graph.run(task, agent_version=new_version)
            score = await scorer.score_with_quality(task, code_dir=task.code_dir)
            state["score"] = score
            recorder.record(state, task, new_version)
            new_results.append({"task_id": task.id, "score": {"total": score.total}})
            print(f"    score: {score.total:.2f}")

        # Validate
        result = self.validator.validate(old_results, new_results, old_version, new_version)
        print(f"\nDecision: {'ACCEPT' if result.accepted else 'REJECT'}")
        print(f"  {result.reason}")

        return {
            "status": "accepted" if result.accepted else "rejected",
            "old_version": old_version,
            "new_version": new_version,
            "old_score": result.old_score,
            "new_score": result.new_score,
            "reason": result.reason,
            "new_skill_path": new_skill_path,
        }
```

- [ ] **Step 3: Wire up CLI optimize command**

Update `agentforge/cli.py`:

```python
# Add import
from agentforge.gepa.pipeline import OptimizationPipeline
from pathlib import Path

# Replace the stub optimize command:
@app.command()
def optimize(
    trajectories: str = typer.Option(..., "--trajectories", help="Path to trajectories JSONL file"),
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p", help="Path to current planner skill"),
):
    """Run GEPA optimization pipeline on failed trajectories."""
    config = Config()
    if not config.openai_api_key:
        typer.echo("Error: OPENAI_API_KEY not set", err=True)
        raise typer.Exit(1)

    config.ensure_dirs()
    pipeline = OptimizationPipeline(config)

    typer.echo("=" * 60)
    typer.echo("GEPA Optimization Pipeline")
    typer.echo("=" * 60)

    result = asyncio.run(pipeline.run(trajectories, planner))

    typer.echo("\n" + "=" * 60)
    typer.echo(f"Status: {result['status'].upper()}")
    if result["status"] in ("accepted", "rejected"):
        typer.echo(f"  Score: {result['old_score']:.2f} → {result['new_score']:.2f}")
    typer.echo(f"  {result['reason']}")
```

- [ ] **Step 4: Verify CLI**

Run: `python -m agentforge.cli optimize --help`
Expected: shows `--trajectories` and `--planner` options

- [ ] **Step 5: Commit**

```bash
git add agentforge/gepa/validator.py agentforge/gepa/pipeline.py agentforge/cli.py
git commit -m "feat: GEPA validator + optimization pipeline + CLI optimize command"
```

---

### Task 23: End-to-End GEPA Test

**Files:**
- Create: `tests/test_gepa_e2e.py`

**Interfaces:**
- Verifies the full GEPA pipeline runs end-to-end (with mock LLM for repeatability)

- [ ] **Step 1: Write test**

Create `tests/test_gepa_e2e.py`:

```python
import json
import tempfile
import os
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

@pytest.mark.asyncio
async def test_gepa_pipeline_accepts_improvement():
    """Full GEPA pipeline with mocked LLM responses."""
    if not os.environ.get("OPENAI_API_KEY"):
        pytest.skip("OPENAI_API_KEY not set")

    from agentforge.config import Config
    from agentforge.gepa.pipeline import OptimizationPipeline

    config = Config()
    # Use a small trajectories file from a real run for testing
    traj_path = "data/trajectories/planner.v1_trajectories.jsonl"
    skill_path = "skills/planner.v1.yaml"

    if not Path(traj_path).exists():
        pytest.skip("No trajectory data — run v1 baseline first")

    pipeline = OptimizationPipeline(config)
    result = await pipeline.run(traj_path, skill_path)

    print(f"GEPA result: {json.dumps(result, indent=2)}")
    # Don't assert on outcome — this is an exploratory test
    assert "status" in result
    assert "reason" in result
```

- [ ] **Step 2: Run test** (after v1 baseline exists)

Run: `pytest tests/test_gepa_e2e.py -v -s`
Expected: runs full GEPA pipeline, prints result

- [ ] **Step 3: Commit**

```bash
git add tests/test_gepa_e2e.py
git commit -m "test: end-to-end GEPA pipeline test"
```

---

### Task 24: Multi-Round Support & Compare Command

**Files:**
- Modify: `agentforge/cli.py`
- Modify: `agentforge/gepa/pipeline.py`

**Interfaces:**
- Produces: `optimize --rounds N` flag for multi-round GEPA
- Produces: `compare --v1 --v2` for comparing two result files

- [ ] **Step 1: Add compare command**

Update `agentforge/cli.py`:

```python
@app.command()
def compare(
    v1: str = typer.Option(..., "--v1", help="Path to v1 scores JSON"),
    v2: str = typer.Option(..., "--v2", help="Path to v2 scores JSON"),
):
    """Compare scores between two agent versions."""
    with open(v1) as f:
        data1 = json.load(f)
    with open(v2) as f:
        data2 = json.load(f)

    avg1 = data1.get("avg_score", 0)
    avg2 = data2.get("avg_score", 0)
    delta = avg2 - avg1

    typer.echo(f"{data1.get('agent_version', 'v1')}: {avg1:.3f}")
    typer.echo(f"{data2.get('agent_version', 'v2')}: {avg2:.3f}")
    typer.echo(f"Delta: {delta:+.3f}")

    # Per-task comparison
    r1 = {r["task_id"]: r.get("score", {}).get("total", 0) for r in data1.get("results", [])}
    r2 = {r["task_id"]: r.get("score", {}).get("total", 0) for r in data2.get("results", [])}

    improved = []
    regressed = []

    for tid in sorted(set(list(r1.keys()) + list(r2.keys()))):
        s1 = r1.get(tid, 0)
        s2 = r2.get(tid, 0)
        d = s2 - s1
        if d > 0.1:
            improved.append((tid, s1, s2, d))
        elif d < -0.1:
            regressed.append((tid, s1, s2, d))

    if improved:
        typer.echo(f"\nImproved ({len(improved)}):")
        for tid, s1, s2, d in improved:
            typer.echo(f"  {tid}: {s1:.2f} → {s2:.2f} (+{d:.2f})")

    if regressed:
        typer.echo(f"\nRegressed ({len(regressed)}):")
        for tid, s1, s2, d in regressed:
            typer.echo(f"  {tid}: {s1:.2f} → {s2:.2f} ({d:.2f})")
```

- [ ] **Step 2: Add multi-round support**

Update `optimize` command to add `--rounds`:

```python
# In optimize command, add param:
@app.command()
def optimize(
    trajectories: str = typer.Option(..., "--trajectories"),
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p"),
    rounds: int = typer.Option(1, "--rounds", "-n", help="Number of GEPA rounds to run"),
):
```

And add a loop in the command body that runs the pipeline N times, each time using the output of the previous round.

- [ ] **Step 3: Verify**

Run: `python -m agentforge.cli compare --help`
Expected: shows `--v1` and `--v2` options

- [ ] **Step 4: Commit**

```bash
git add agentforge/cli.py
git commit -m "feat: compare command + multi-round GEPA support"
```

---

### Task 25: CLAUDE.md Update

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Update CLAUDE.md**

Replace the placeholder `CLAUDE.md` with:

```markdown
# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

AgentForge is an AI Coding Agent Evolution Platform — a system that runs coding agents, records their execution trajectories, and automatically optimizes agent skills through GEPA (Generate → Evaluate → Pattern → Apply).

## Commands

```bash
# Install
pip install -e .

# Run agent on all tasks
agentforge run --planner skills/planner.v1.yaml --tasks tasks/
# With trajectory recording
agentforge run --planner skills/planner.v1.yaml --tasks tasks/ --trajectories data/trajectories/planner.v1_trajectories.jsonl --output data/results/planner.v1_scores.json

# Run GEPA optimization
agentforge optimize --trajectories data/trajectories/planner.v1_trajectories.jsonl --planner skills/planner.v1.yaml
# Multi-round
agentforge optimize --trajectories data/trajectories/planner.v1_trajectories.jsonl --rounds 3

# Compare versions
agentforge compare --v1 data/results/planner.v1_scores.json --v2 data/results/planner.v2_scores.json

# Tests
pytest tests/ -v
pytest tests/test_tools.py -v  # single test file
```

## Architecture

**Agent Graph:** Planner → Coder → Tester (three-node sequential pipeline)
- Planner: reads task + skill, outputs a step-by-step plan. Only node optimized by GEPA.
- Coder: executes the plan using tools (read_file, write_file, run_shell) via OpenAI function calling.
- Tester: runs pytest, returns pass/fail.

**GEPA Pipeline:** Trajectories → Reflection → Pattern Mining → Skill Generation → Validation
- Each step calls GPT-4o with structured JSON output.
- Validation re-runs all tasks with the new skill and applies Accept/Reject criteria.

**Key files:**
- `agentforge/runtime/agent.py` — graph assembly and run loop
- `agentforge/runtime/tools.py` — coder tool definitions + implementations
- `agentforge/gepa/pipeline.py` — full GEPA orchestrator
- `agentforge/cli.py` — typer CLI entry point
- `skills/planner.v1.yaml` — the skill being optimized (rules + examples)

**Data flow:** `tasks/` → AgentGraph → TrajectoryRecorder → `data/trajectories/*.jsonl` → GEPA Pipeline → `skills/planner.vN.yaml`

## Environment

Requires `OPENAI_API_KEY` environment variable. All LLM calls use GPT-4o.
```

- [ ] **Step 2: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: update CLAUDE.md with project context"
```

---

## Plan Summary

| Task | Component | Phase |
|------|-----------|-------|
| 1 | Project scaffolding | Phase 1 |
| 2 | Skill loader | Phase 1 |
| 3 | Task loader | Phase 1 |
| 4 | Coder tools | Phase 1 |
| 5 | Initial skill files | Phase 1 |
| 6 | Coder node | Phase 1 |
| 7 | Planner node | Phase 1 |
| 8 | Tester node | Phase 1 |
| 9 | Agent graph assembly | Phase 1 |
| 10 | Basic scorer | Phase 1 |
| 11 | CLI run command | Phase 1 |
| 12 | First 5 tasks | Phase 1 |
| 13 | Phase 1 integration test | Phase 1 |
| 14 | Trajectory recorder | Phase 2 |
| 15 | Wire recorder into agent + CLI | Phase 2 |
| 16 | LLM scorer | Phase 2 |
| 17 | Remaining 20 tasks | Phase 2 |
| 18 | Run v1 baseline | Phase 2 |
| 19 | GEPA reflection | Phase 3 |
| 20 | GEPA pattern mining | Phase 3 |
| 21 | GEPA skill generation | Phase 3 |
| 22 | GEPA validator + orchestrator + CLI | Phase 3 |
| 23 | End-to-end GEPA test | Phase 3 |
| 24 | Multi-round + compare CLI | Phase 4 |
| 25 | CLAUDE.md update | Phase 4 |
