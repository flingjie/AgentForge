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
