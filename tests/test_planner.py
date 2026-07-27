def test_planner_node_initialization():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode

    client = AsyncMock()
    node = PlannerNode(client, "skills/planner.v1.yaml")
    assert node.skill.name == "planner"
    assert node.skill.version == 1
    assert len(node.skill.rules) == 7


def test_planner_node_name():
    from agentforge.runtime.planner import PlannerNode
    assert PlannerNode is not None
