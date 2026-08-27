import re
import subprocess
import json
from pathlib import Path
from openai import AsyncOpenAI
from agentforge.types import Score
from agentforge.llm_utils import call_llm, get_content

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


def _parse_known_issues(spec_text: str) -> tuple[str, int]:
    """Extract the Known Issues section and count enumerated issues from a Task.md.

    Returns (known_issues_text, total_issues). Returns ("", 1) if no Known Issues
    section exists to avoid counting unrelated numbered lists.
    """
    m = re.search(r"##\s*Known Issues\s*\n(.*?)(?=\n##\s|\Z)", spec_text, re.DOTALL)
    if not m:
        raise ValueError("Task.md is missing a '## Known Issues' section")
    section = m.group(1).strip()
    count = len(re.findall(r"^\s*\d+[\.\)]\s+", section, re.MULTILINE))
    return section, count if count > 0 else 1


class Scorer:
    def __init__(self, judge_client: AsyncOpenAI | None = None, judge_model: str = "qwen3-max"):
        self.judge = judge_client
        self.judge_model = judge_model

    @staticmethod
    def _parse_pytest_output(output: str) -> tuple[int, int]:
        """Parse pytest -v output to count passed/failed tests.

        Returns (passed, failed) tuple. If parsing fails, returns (0, 0).
        """
        clean = re.sub(r'\x1b\[[0-9;]*m', '', output)
        passed = len(re.findall(r'::\S+\s+PASSED\s+\[', clean))
        failed = len(re.findall(r'::\S+\s+FAILED\s+\[', clean))
        return passed, failed

    def score(self, task, code_dir: str | None = None, tester_output=None) -> Score:
        """Score a task using pytest results.

        If tester_output is provided (from a prior TesterNode run), parse its stdout
        instead of re-running pytest. Falls back to running pytest when not available.
        """
        tests_dir = task.tests_dir
        cwd = code_dir or task.code_dir

        # Reuse tester output when available
        if tester_output is not None and tester_output.stdout:
            passed, failed = self._parse_pytest_output(tester_output.stdout)
            total_tests = passed + failed
            pytest_rate = passed / total_tests if total_tests > 0 else 0.0
        else:
            # Fall back to running pytest
            if not Path(tests_dir).exists() or not list(Path(tests_dir).iterdir()):
                return Score(total=0.0, pytest=0.0)

            try:
                result = subprocess.run(
                    ["pytest", tests_dir, "-v", "--tb=line"],
                    cwd=cwd, capture_output=True, text=True, timeout=60,
                )
                output = result.stdout
                passed, failed = self._parse_pytest_output(output)
                total_tests = passed + failed
                pytest_rate = passed / total_tests if total_tests > 0 else 0.0
            except subprocess.TimeoutExpired:
                return Score(total=0.0, pytest=0.0)

        if task.eval_config.type in ("implementation", "bugfix"):
            pytest_weight = task.eval_config.scoring.get("pytest", 0.6)
            return Score(total=pytest_weight * pytest_rate, pytest=pytest_rate)
        elif task.eval_config.type == "review":
            return Score(total=0.0, issues_found=0.0, suggestion_quality=0.0)
        return Score(total=pytest_rate, pytest=pytest_rate)

    async def score_with_quality(self, task, code_dir: str | None = None, tester_output=None) -> Score:
        """Full scoring including LLM-as-judge for code quality.

        Accepts optional tester_output to avoid re-running pytest.
        """
        if task.eval_config.type == "review" and (not task.spec_path or not Path(task.spec_path).exists()):
            raise ValueError(
                f"Review task {task.id} is missing its control-plane Task.md "
                f"(spec_path={task.spec_path}). Hidden truth must live in "
                f"Task.md, not problem.md."
            )

        base_score = self.score(task, code_dir, tester_output=tester_output)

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
                resp = await call_llm(self.judge,
                    model=self.judge_model,
                    messages=[
                        {"role": "system", "content": QUALITY_PROMPT},
                        {"role": "user", "content": f"Code to evaluate:\n\n{chr(10).join(code_snippets)}"}
                    ],
                    response_format={"type": "json_object"},
                )
                judge_result = json.loads(get_content(resp))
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

            spec_text = Path(task.spec_path).read_text()
            known_issues, total_issues = _parse_known_issues(spec_text)

            resp = await call_llm(self.judge,
                model=self.judge_model,
                messages=[
                    {"role": "system", "content": REVIEW_PROMPT.format(known_issues=known_issues, total_issues=total_issues)},
                    {"role": "user", "content": f"Code review output:\n\n{review_text}"}
                ],
                response_format={"type": "json_object"},
            )
            judge_result = json.loads(get_content(resp))
            issues_found_rate = min(judge_result["issues_found"] / total_issues, 1.0)
            suggestion_quality = (judge_result["suggestion_quality"] - 1) / 4

            base_score.issues_found = issues_found_rate
            base_score.suggestion_quality = suggestion_quality
            base_score.total = 0.5 * issues_found_rate + 0.5 * suggestion_quality

        return base_score
