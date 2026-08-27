from dataclasses import dataclass, field
from typing import Optional


NON_AGENT_CATEGORIES = ("task_defect", "verifier_defect", "leakage", "infrastructure")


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
    spec_path: Optional[str] = None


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
    final_diff: dict = field(default_factory=dict)


@dataclass
class Reflection:
    task_id: str
    root_cause: str
    category: str  # agent: missing_context|wrong_order|too_vague|over_scoped; non-agent: see NON_AGENT_CATEGORIES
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
