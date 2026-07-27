from openai import AsyncOpenAI
from agentforge.runtime.planner import PlannerNode
from agentforge.runtime.coder import CoderNode
from agentforge.runtime.tester import TesterNode
from agentforge.config import Config
from agentforge.trajectory.recorder import TrajectoryRecorder


class AgentGraph:
    def __init__(self, config: Config, planner_skill_path: str, recorder: TrajectoryRecorder | None = None):
        self.config = config
        self.recorder = recorder
        kwargs = {"api_key": config.openai_api_key}
        if config.openai_base_url:
            kwargs["base_url"] = config.openai_base_url
        agent_client = AsyncOpenAI(**kwargs)
        self.planner = PlannerNode(agent_client, planner_skill_path, model=config.agent_model)
        self.coder = CoderNode(agent_client, "skills/coder.yaml", model=config.agent_model)
        self.tester = TesterNode()

    async def run(self, task, agent_version: str = "unknown") -> dict:
        state = {"task": task}

        # Step 1: Plan
        state = await self.planner(state)

        # Step 2: Code
        state = await self.coder(state)

        # Step 3: Test
        state = await self.tester(state)

        # Record trajectory if recorder is set
        if self.recorder:
            self.recorder.record(state, task, agent_version)

        return state
