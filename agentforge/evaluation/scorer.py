import re
import subprocess
import json
from pathlib import Path
from openai import AsyncOpenAI
from agentforge.types import Score
from agentforge.llm_utils import get_content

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
    def __init__(self, judge_client: AsyncOpenAI | None = None, judge_model: str = "qwen3-max"):
        self.judge = judge_client
        self.judge_model = judge_model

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
            # pytest may emit ANSI color codes, stripping them for reliable parsing.
            # Also strip ANSI from stderr if present in combined output.
            clean = re.sub(r'\x1b\[[0-9;]*m', '', output)
            # pytest -v format: "path::test_name PASSED [ xx%]" or "path::test_name FAILED [ xx%]"
            passed = len(re.findall(r'::\S+\s+PASSED\s+\[', clean))
            failed = len(re.findall(r'::\S+\s+FAILED\s+\[', clean))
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

            problem_path = Path(task.problem_path)
            known_issues = problem_path.read_text() if problem_path.exists() else "3 issues to find"
            total_issues = 3  # default

            resp = await self.judge.chat.completions.create(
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
