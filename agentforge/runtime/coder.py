import json

from openai import AsyncOpenAI

from agentforge.llm_utils import call_llm, get_message
from agentforge.runtime.tools import TOOL_DEFINITIONS, TOOL_MAP, ToolError
from agentforge.types import CoderStep
from agentforge.skill_loader import load_skill


class CoderNode:
    def __init__(self, client: AsyncOpenAI, skill_path: str, model: str = "gpt-4o"):
        self.client = client
        self.skill = load_skill(skill_path)
        self.model = model
        self.max_turns = 15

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

        for turn in range(self.max_turns):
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
                    elif tool_name == "read_file":
                        path = tool_args["path"]
                        if not path.startswith("/"):
                            path = f"{code_dir}/{path}"
                        result = TOOL_MAP[tool_name](path)
                    else:
                        result = f"Unknown tool: {tool_name}"
                except ToolError as e:
                    result = str(e)
                except Exception as e:
                    result = f"Error: {e}"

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

        state["coder_messages"] = messages
        state["coder_steps"] = steps
        state["coder_token_usage"] = total_tokens
        return state

    def _build_system_prompt(self, code_dir: str) -> str:
        rules_text = "\n".join(f"- {r}" for r in self.skill.rules)
        return (
            f"{self.skill.system_prompt}\n\n"
            f"## Rules\n{rules_text}\n\n"
            f"## Working Directory\nAll file paths are relative to: {code_dir}\n"
            f"Use relative paths for read_file/write_file. They will be resolved automatically."
        )
