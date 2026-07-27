import subprocess
from pathlib import Path


class ToolError(Exception):
    """Custom error raised when a tool operation fails."""
    pass


MAX_OUTPUT_LENGTH = 2000


def read_file(path: str) -> str:
    """Read the contents of a file at the given path.

    Args:
        path: Absolute path to the file.

    Returns:
        The file contents, truncated to MAX_OUTPUT_LENGTH if necessary.

    Raises:
        ToolError: If the file does not exist.
    """
    p = Path(path)
    if not p.exists():
        raise ToolError(f"File not found: {path}")
    content = p.read_text()
    if len(content) > MAX_OUTPUT_LENGTH:
        content = content[:MAX_OUTPUT_LENGTH] + f"\n... [truncated, {len(content)} total chars]"
    return content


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
        ToolError: If the command times out (30s limit).
    """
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
