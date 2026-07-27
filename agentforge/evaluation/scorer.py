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
