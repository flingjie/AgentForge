import pytest


def test_coder_node_initialization():
    # This is a smoke test — full integration test requires API key
    # Verify the class can be imported and instantiated structure is correct
    from agentforge.runtime.coder import CoderNode
    assert CoderNode is not None


def test_build_system_prompt():
    from unittest.mock import AsyncMock
    from agentforge.runtime.coder import CoderNode
    client = AsyncMock()
    node = CoderNode(client, "skills/coder.yaml")
    prompt = node._build_system_prompt("/tmp/task/code")
    assert "coding agent" in prompt.lower() or "execute" in prompt.lower()
    assert "/tmp/task/code" in prompt
