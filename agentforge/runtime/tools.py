import re
import subprocess
import time
from pathlib import Path


class ToolError(Exception):
    """Custom error raised when a tool operation fails."""
    pass


# Retry configuration for read-after-write scenarios
MAX_READ_RETRIES = 3
READ_RETRY_DELAY = 0.1  # seconds


MAX_OUTPUT_LENGTH = 2000

# Dangerous shell patterns blocked for safety
_BLOCKED_PATTERNS: list[tuple[str, str]] = [
    # Pattern -> Reason
    (r"\brm\s+-rf\s+/", "recursive force delete on root directory"),
    (r"\brm\s+-rf\s+\S*\*\S*", "recursive force delete with wildcard"),
    (r"\bsudo\b", "privilege escalation via sudo"),
    (r"\bchmod\s+777\s+/", "world-writable permission on root path"),
    (r"\bchmod\s+-R\s+777", "recursive world-writable permission"),
    (r"\bchown\s+-R\s", "recursive ownership change"),
    (r":\(\)\s*\{", "fork bomb pattern"),
    (r"\bdd\s+if=", "raw disk write"),
    (r"\bmkfs\.", "filesystem format"),
    (r"\bwget\s+.*\|\s*(ba)?sh\b", "pipe download to shell (wget)"),
    (r"\bcurl\s+.*\|\s*(ba)?sh\b", "pipe download to shell (curl)"),
    (r"\b>+\s*/dev/sd[a-z]", "overwrite block device"),
    (r"\bgit\s+push\s+.*--force\b", "force push"),
    (r"\beval\s+", "evaluating arbitrary string"),
    (r"\bkill\s+-9\s+-1\b", "kill all processes"),
    (r"\breboot\b", "system reboot"),
    (r"\bshutdown\b", "system shutdown"),
    (r"\bpasswd\b", "password change attempt"),
    (r"\biptables\s+-F\b", "flush firewall rules"),
]


def _check_shell_safety(command: str) -> str | None:
    """Check a shell command for dangerous patterns. Returns error message or None if safe."""
    for pattern, reason in _BLOCKED_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return f"Blocked for safety: {reason} (matched: '{pattern}')"
    return None


def read_file(path: str) -> str:
    """Read the contents of a file at the given path.

    Args:
        path: Absolute path to the file.

    Returns:
        The file contents, truncated to MAX_OUTPUT_LENGTH if necessary.

    Raises:
        ToolError: If the file does not exist or cannot be read after retries.
    """
    p = Path(path)
    last_error = None
    for attempt in range(MAX_READ_RETRIES):
        try:
            if not p.exists():
                raise ToolError(f"File not found: {path}")
            content = p.read_text()
            if len(content) > MAX_OUTPUT_LENGTH:
                content = content[:MAX_OUTPUT_LENGTH] + f"\n... [truncated, {len(content)} total chars]"
            return content
        except (OSError, PermissionError) as e:
            last_error = e
            if attempt < MAX_READ_RETRIES - 1:
                time.sleep(READ_RETRY_DELAY)
    raise ToolError(f"Cannot read file after {MAX_READ_RETRIES} attempts: {last_error}")


def write_file(path: str, content: str) -> str:
    """Write content to a file, creating parent directories if needed.

    Args:
        path: Absolute path to write to.
        content: Content to write.

    Returns:
        A confirmation message with character count.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"Wrote {len(content)} chars to {path}"


def run_shell(command: str, cwd: str = "/tmp") -> str:
    """Run a shell command and return its output.

    Args:
        command: Shell command to execute.
        cwd: Working directory for the command (default: /tmp).

    Returns:
        Combined stdout and stderr output, truncated to MAX_OUTPUT_LENGTH.

    Raises:
        ToolError: If the command times out (30s limit) or is blocked by safety check.
    """
    safety_error = _check_shell_safety(command)
    if safety_error:
        return safety_error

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
                    "path": {"type": "string", "description": "Path to the file (relative to workspace, or absolute)"}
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
