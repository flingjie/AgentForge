import hashlib
import json
from pathlib import Path

from openai import AsyncOpenAI

from agentforge.llm_utils import call_llm, get_message
from agentforge.runtime.tools import TOOL_DEFINITIONS, TOOL_MAP, ToolError
from agentforge.types import CoderStep
from agentforge.skill_loader import load_skill


class CoderNode:
    def __init__(self, client: AsyncOpenAI, skill_path: str, model: str = "gpt-4o",
                 max_turns: int = 15, max_tokens: int = 50000):
        self.client = client
        self.skill = load_skill(skill_path)
        self.model = model
        self.max_turns = max_turns
        self.max_tokens = max_tokens
        # Token budget: warn at 80%, force-stop at 100%
        self._token_warn_ratio = 0.8

    async def __call__(self, state: dict, feedback: str | None = None) -> dict:
        task = state["task"]
        plan = state["plan"]
        code_dir = task.code_dir

        # Reuse existing conversation if this is a feedback/retry call
        if feedback and "coder_messages" in state:
            messages = state["coder_messages"]
            messages.append({"role": "user", "content": feedback})
            steps: list[CoderStep] = state.get("coder_steps", [])
            total_tokens = state.get("coder_token_usage", 0)
            file_hashes: dict[str, str] = state.get("coder_file_hashes", {})
        else:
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
            file_hashes: dict[str, str] = {}

        # Track recent write hashes for loop detection
        recent_write_hashes: list[tuple[str, str]] = []  # [(path, content_hash), ...]

        for turn in range(self.max_turns):
            # Token budget check before each turn
            if total_tokens > self.max_tokens:
                messages.append({
                    "role": "user",
                    "content": (
                        "[System: Token budget exhausted. Stop making changes and "
                        "summarize what was accomplished. Do not call any more tools.]"
                    )
                })
                # Force-break: let the model send one final message, then stop
                resp = await call_llm(
                    self.client,
                    model=self.model,
                    messages=messages,
                    tools=TOOL_DEFINITIONS,
                    tool_choice="none",  # force text-only response
                )
                msg = get_message(resp)
                total_tokens += resp.usage.total_tokens if resp.usage else 0
                if msg.content:
                    messages.append({"role": "assistant", "content": msg.content})
                break

            resp = await call_llm(
                self.client,
                model=self.model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
            )
            msg = get_message(resp)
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
                        path = tool_args["path"]
                        if not path.startswith("/"):
                            path = f"{code_dir}/{path}"
                        result = TOOL_MAP[tool_name](path, tool_args["content"])
                        # Post-write verification: confirm file was written correctly
                        try:
                            verify_path = Path(path)
                            if verify_path.exists():
                                verify_content = verify_path.read_text()
                                result += (
                                    f"\n[Verified: wrote {len(tool_args['content'])} chars, "
                                    f"file now has {len(verify_content)} chars]"
                                )
                                # Loop detection: track content hash
                                content_hash = hashlib.sha256(
                                    verify_content.encode()
                                ).hexdigest()
                                recent_write_hashes.append((path, content_hash))
                                # Check if same content was written to same file recently
                                same_file_writes = [
                                    (p, h) for p, h in recent_write_hashes[-5:]
                                    if p == path and h == content_hash
                                ]
                                if len(same_file_writes) >= 2:
                                    result += (
                                        "\n[Warning: Same content written to this file "
                                        f"{len(same_file_writes)} times recently. "
                                        "Are you stuck in a loop? Consider a different approach.]"
                                    )
                                file_hashes[path] = content_hash
                        except Exception:
                            pass  # Verification is best-effort, never fail on it
                    elif tool_name == "read_file":
                        path = tool_args["path"]
                        if not path.startswith("/"):
                            path = f"{code_dir}/{path}"
                        result = TOOL_MAP[tool_name](path)
                    else:
                        result = f"Unknown tool: {tool_name}"
                except ToolError as e:
                    result = f"Tool Error: {e}"
                except FileNotFoundError as e:
                    result = f"File Not Found: {e}"
                except PermissionError as e:
                    result = f"Permission Denied: {e}"
                except OSError as e:
                    result = f"OS Error: {e}"
                except Exception as e:
                    result = f"Unexpected Error: {e}"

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

            # Token budget warning
            if total_tokens > self.max_tokens * self._token_warn_ratio:
                messages.append({
                    "role": "user",
                    "content": (
                        "[System: Token budget nearly exhausted "
                        f"({total_tokens}/{self.max_tokens}). "
                        "Finish your current step and stop.]"
                    )
                })

        state["coder_messages"] = messages
        state["coder_steps"] = steps
        state["coder_token_usage"] = total_tokens
        state["coder_file_hashes"] = file_hashes
        return state

    def _build_system_prompt(self, code_dir: str) -> str:
        rules_text = "\n".join(f"- {r}" for r in self.skill.rules)
        return (
            f"{self.skill.system_prompt}\n\n"
            f"## Rules\n{rules_text}\n\n"
            f"## Working Directory\nAll file paths are relative to: {code_dir}\n"
            f"Use relative paths for read_file/write_file. They will be resolved automatically."
        )
