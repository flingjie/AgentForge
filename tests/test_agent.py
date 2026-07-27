import pytest
from agentforge.runtime.agent import AgentGraph
from agentforge.config import Config


def test_agent_graph_initialization():
    config = Config()
    config.openai_api_key = "sk-test"
    graph = AgentGraph(config, "skills/planner.v1.yaml")
    assert graph.planner is not None
    assert graph.coder is not None
    assert graph.tester is not None
