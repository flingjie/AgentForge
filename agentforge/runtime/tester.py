import re
import subprocess
from agentforge.types import TesterOutput


def parse_test_failures(stdout: str) -> dict:
    """Parse pytest output to extract structured failure information.

    Returns a dict with:
      - total: total test count
      - passed: number passed
      - failed: number failed
      - failures: list of {name, error_type, message, file, line}
    """
    # Strip ANSI color codes
    clean = re.sub(r'\x1b\[[0-9;]*m', '', stdout)

    # Count tests
    passed = len(re.findall(r'::\S+\s+PASSED\s+\[', clean))
    failed = len(re.findall(r'::\S+\s+FAILED\s+\[', clean))
    total = passed + failed

    # Extract individual failure details
    failures = []
    # Pattern: "FAILED test_file.py::test_name - ErrorType: message"
    fail_lines = re.findall(
        r'FAILED\s+(\S+?::(\S+))\s+-\s+(\S+?):\s*(.+)',
        clean
    )
    for full_name, test_name, error_type, message in fail_lines:
        # Try to extract file and line from traceback
        file_match = re.search(r'File\s+"([^"]+)",\s+line\s+(\d+)', clean)
        failures.append({
            "name": test_name,
            "error_type": error_type,
            "message": message.strip()[:200],
            "file": file_match.group(1) if file_match else "unknown",
            "line": int(file_match.group(2)) if file_match else 0,
        })

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "failures": failures,
    }


def _format_failure_feedback(stdout: str) -> str:
    """Build a structured feedback message from pytest output.

    Used by the self-correction loop to give the Coder actionable information
    instead of raw truncated pytest output.
    """
    parsed = parse_test_failures(stdout)

    if parsed["failed"] == 0:
        # Fall back to raw output if parsing found nothing
        return (
            f"Tests failed. Here is the test output:\n\n"
            f"```\n{stdout[:1500]}\n```\n\n"
            f"Analyze the failures and fix the code."
        )

    lines = [
        "Tests failed. Summary:",
        f"- {parsed['passed']}/{parsed['total']} tests passed",
        f"- {parsed['failed']} failure(s):",
    ]

    for i, f in enumerate(parsed["failures"][:10], 1):  # cap at 10 failures
        lines.append(
            f"  {i}. {f['name']} ({f['error_type']}): {f['message']}"
        )
        if f["file"] != "unknown":
            lines.append(f"     File: {f['file']}:{f['line']}")

    lines.extend([
        "",
        "Analyze the specific failures above and fix the code.",
        "Read the failing test files and the implementation, then make targeted changes.",
        "Do NOT rewrite everything — focus only on what caused these failures.",
    ])

    return "\n".join(lines)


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
