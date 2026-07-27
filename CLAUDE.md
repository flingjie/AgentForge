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
- Coder: executes the plan using tools (read_file, write_file, run_shell) via OpenAI function calling.
- Tester: runs pytest, returns pass/fail.

**GEPA Pipeline:** Trajectories -> Reflection -> Pattern Mining -> Skill Generation -> Validation
- Each step calls GPT-4o with structured JSON output.
- Validation re-runs all tasks with the new skill and applies Accept/Reject criteria.

**Key files:**
- `agentforge/runtime/agent.py` -- graph assembly and run loop
- `agentforge/runtime/tools.py` -- coder tool definitions + implementations
- `agentforge/gepa/pipeline.py` -- full GEPA orchestrator
- `agentforge/cli.py` -- typer CLI entry point
- `skills/planner.v1.yaml` -- the skill being optimized (rules + examples)

**Data flow:** `tasks/` -> AgentGraph -> TrajectoryRecorder -> `data/trajectories/*.jsonl` -> GEPA Pipeline -> `skills/planner.vN.yaml`

## Environment

Requires `OPENAI_API_KEY` environment variable. All LLM calls use GPT-4o.
