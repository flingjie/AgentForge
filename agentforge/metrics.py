"""Loop health metrics: timing, tool usage, token tracking, and retry stats.

Captures per-run metrics for the agent execution loop (Planner → Coder → Tester)
so operators can answer questions like: "How many turns does the coder typically take?",
"What's the retry success rate?", "Which tool is used most?"
"""

import time
from dataclasses import dataclass, field


@dataclass
class LoopMetrics:
    """Per-run metrics for a single task execution."""

    # Timing (milliseconds)
    planner_ms: float = 0.0
    coder_ms: float = 0.0
    tester_ms: float = 0.0

    # Coder stats
    coder_turns: int = 0
    tools_called: dict[str, int] = field(default_factory=dict)  # tool_name → count
    coder_token_usage: int = 0

    # Planner stats
    planner_token_usage: int = 0
    planner_validation_retries: int = 0
    rule_coverage_pct: float = 0.0

    # Retry stats
    total_retries: int = 0
    retry_success: bool = False  # True if a retry fixed the issue

    # Overall
    task_passed: bool = False

    def to_dict(self) -> dict:
        """Serialize to a JSON-compatible dict for trajectory recording."""
        return {
            "planner_ms": round(self.planner_ms, 1),
            "coder_ms": round(self.coder_ms, 1),
            "tester_ms": round(self.tester_ms, 1),
            "coder_turns": self.coder_turns,
            "tools_called": self.tools_called,
            "coder_token_usage": self.coder_token_usage,
            "planner_token_usage": self.planner_token_usage,
            "planner_validation_retries": self.planner_validation_retries,
            "rule_coverage_pct": round(self.rule_coverage_pct, 3),
            "total_retries": self.total_retries,
            "retry_success": self.retry_success,
            "task_passed": self.task_passed,
        }


class MetricsCollector:
    """Collects and aggregates metrics across multiple task runs."""

    def __init__(self):
        self.metrics: list[LoopMetrics] = []

    def add(self, metrics: LoopMetrics):
        self.metrics.append(metrics)

    def summary(self) -> dict:
        """Return aggregated summary across all collected runs."""
        if not self.metrics:
            return {"runs": 0}

        count = len(self.metrics)
        passed = sum(1 for m in self.metrics if m.task_passed)

        avg_planner_ms = sum(m.planner_ms for m in self.metrics) / count
        avg_coder_ms = sum(m.coder_ms for m in self.metrics) / count
        avg_tester_ms = sum(m.tester_ms for m in self.metrics) / count
        avg_turns = sum(m.coder_turns for m in self.metrics) / count
        avg_tokens = sum(m.coder_token_usage + m.planner_token_usage for m in self.metrics) / count

        retry_count = sum(1 for m in self.metrics if m.total_retries > 0)
        retry_success_count = sum(1 for m in self.metrics if m.retry_success)

        # Aggregate tool usage
        tool_totals: dict[str, int] = {}
        for m in self.metrics:
            for tool, c in m.tools_called.items():
                tool_totals[tool] = tool_totals.get(tool, 0) + c

        return {
            "runs": count,
            "pass_rate": passed / count if count > 0 else 0.0,
            "avg_planner_ms": round(avg_planner_ms, 1),
            "avg_coder_ms": round(avg_coder_ms, 1),
            "avg_tester_ms": round(avg_tester_ms, 1),
            "avg_coder_turns": round(avg_turns, 1),
            "avg_tokens_per_task": round(avg_tokens),
            "retry_rate": retry_count / count if count > 0 else 0.0,
            "retry_success_rate": (
                retry_success_count / retry_count if retry_count > 0 else 0.0
            ),
            "tool_usage": tool_totals,
        }

    def format_summary(self) -> str:
        """Return a human-readable summary string for CLI output."""
        s = self.summary()
        if not s.get("runs"):
            return "Metrics: no data"

        lines = [
            "Metrics Summary:",
            f"  Runs: {s['runs']} | Pass rate: {s['pass_rate']:.1%}",
            f"  Timing: planner {s['avg_planner_ms']:.0f}ms | "
            f"coder {s['avg_coder_ms']:.0f}ms ({s['avg_coder_turns']:.1f} turns) | "
            f"tester {s['avg_tester_ms']:.0f}ms",
            f"  Tokens: {s['avg_tokens_per_task']:,}/task avg",
            f"  Retry: {s['retry_rate']:.1%} rate | "
            f"{s['retry_success_rate']:.1%} success",
        ]

        if s.get("tool_usage"):
            tools = ", ".join(f"{k}: {v}" for k, v in s["tool_usage"].items())
            lines.append(f"  Tools: {tools}")

        return "\n".join(lines)
