# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

AgentForge is an AI Coding Agent Evolution Platform -- a system that runs coding agents, records their execution trajectories, and automatically optimizes agent skills through GEPA (Generate -> Evaluate -> Pattern -> Apply).

## Commands

```bash
# Install
uv sync

# Run agent on all tasks
uv run agentforge run --planner skills/planner.v1.yaml --tasks tasks/
# With trajectory recording
uv run agentforge run --planner skills/planner.v1.yaml --tasks tasks/ --trajectories data/trajectories/planner.v1_trajectories.jsonl --output data/results/planner.v1_scores.json

# Run GEPA optimization
uv run agentforge optimize --trajectories data/trajectories/planner.v1_trajectories.jsonl --planner skills/planner.v1.yaml
# Multi-round
uv run agentforge optimize --trajectories data/trajectories/planner.v1_trajectories.jsonl --rounds 3

# Compare versions
uv run agentforge compare --v1 data/results/planner.v1_scores.json --v2 data/results/planner.v2_scores.json

# Tests
uv run pytest tests/ -v
uv run pytest tests/test_tools.py -v  # single test file
```

## Architecture

**Agent Graph:** Planner -> Coder -> Tester (three-node sequential pipeline)

- Planner: reads task + skill, outputs a step-by-step plan. Only node optimized by GEPA.
- Coder: executes the plan using tools (read_file, write_file, run_shell) via OpenAI-compatible tool calling.
- Tester: runs pytest, returns pass/fail.

The agent pipeline is a hand-rolled sequential async runner (`AgentGraph.run()` calls planner → coder → tester in order). The LangGraph and DeepAgents dependencies are declared in pyproject.toml but not currently used in the runtime.

**GEPA Pipeline:** Trajectories -> Reflection -> Pattern Mining -> Skill Generation -> Validation

- Each step calls an LLM (configurable via `judge_model`) with structured JSON output.
- Validation re-runs all tasks with the new skill and applies Accept/Reject criteria.

**Key files:**
- `agentforge/runtime/agent.py` -- sequential pipeline assembly and run loop
- `agentforge/runtime/tools.py` -- coder tool definitions + implementations
- `agentforge/runtime/planner.py` -- planner node (creates plan from task + skill)
- `agentforge/runtime/coder.py` -- coder node (executes plan with tool-calling loop)
- `agentforge/runtime/tester.py` -- tester node (runs pytest in task code dir)
- `agentforge/gepa/pipeline.py` -- full GEPA orchestrator
- `agentforge/llm_utils.py` -- normalizes API responses for non-standard gateways that return `delta` instead of `message`
- `agentforge/cli.py` -- typer CLI entry point
- `skills/planner.v1.yaml` -- the skill being optimized (rules + examples)

**Data flow:** `tasks/` -> AgentGraph -> TrajectoryRecorder -> `data/trajectories/*.jsonl` -> GEPA Pipeline -> `skills/planner.vN.yaml`

## Environment

Requires `OPENAI_API_KEY` environment variable. Optionally set `OPENAI_BASE_URL` for custom API endpoints (e.g., model gateways). A `.env` file in the project root is auto-loaded via python-dotenv.

Default models (configured in `agentforge/config.py`):
- Agent: `qwen3-coder-next`
- Judge (scoring/GEPA): `qwen3-max`

All LLM calls use the OpenAI-compatible SDK (`openai` Python package) with these models.
