import asyncio
import json
from pathlib import Path
import typer
from agentforge.config import Config
from agentforge.gepa.pipeline import OptimizationPipeline
from agentforge.runtime.agent import AgentGraph
from agentforge.evaluation.scorer import Scorer
from agentforge.task_loader import load_all_tasks
from agentforge.trajectory.recorder import TrajectoryRecorder

app = typer.Typer()

@app.command()
def run(
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p"),
    tasks_dir: str = typer.Option("tasks", "--tasks", "-t"),
    output: str = typer.Option(None, "--output", "-o"),
    trajectories: str = typer.Option(None, "--trajectories", help="Path to save trajectories JSONL"),
):
    """Run agent on all tasks and print scores."""
    config = Config()
    if not config.openai_api_key:
        typer.echo("Error: OPENAI_API_KEY not set", err=True)
        raise typer.Exit(1)

    config.ensure_dirs()
    tasks = load_all_tasks(tasks_dir)
    if not tasks:
        typer.echo(f"No tasks found in {tasks_dir}", err=True)
        raise typer.Exit(1)

    # Determine version from planner skill filename
    skill_name = Path(planner).stem  # e.g. "planner.v1"
    agent_version = skill_name

    # Set up recorder
    traj_path = trajectories or str(config.trajectories_dir / f"{agent_version}_trajectories.jsonl")
    recorder = TrajectoryRecorder(traj_path)

    graph = AgentGraph(config, planner, recorder=recorder)
    scorer = Scorer()

    async def run_all():
        results = []
        for i, task in enumerate(tasks):
            typer.echo(f"[{i+1}/{len(tasks)}] {task.id}-{task.slug}...")
            try:
                state = await graph.run(task, agent_version=agent_version)
                score = scorer.score(task, code_dir=task.code_dir)
                state["score"] = score
                # Re-record with score after scoring
                recorder.record(state, task, agent_version)
                results.append({
                    "task_id": task.id,
                    "slug": task.slug,
                    "plan": state.get("plan", ""),
                    "tester_result": state.get("tester_output").result if state.get("tester_output") else "unknown",
                    "score": {"total": score.total, "pytest": score.pytest},
                })
                status = "PASS" if score.total > 0.5 else "FAIL"
                typer.echo(f"  {status} (score: {score.total:.2f})")
            except Exception as e:
                typer.echo(f"  ERROR: {e}")
                results.append({"task_id": task.id, "slug": task.slug, "error": str(e)})
        return results

    results = asyncio.run(run_all())

    # Save scores
    scores_path = output or str(config.results_dir / f"{agent_version}_scores.json")
    Path(scores_path).parent.mkdir(parents=True, exist_ok=True)
    with open(scores_path, "w") as f:
        scores_data = {
            "agent_version": agent_version,
            "avg_score": sum(r.get("score", {}).get("total", 0) for r in results) / len(results) if results else 0,
            "results": results,
        }
        json.dump(scores_data, f, indent=2)
    typer.echo(f"\nScores: {scores_path}")
    typer.echo(f"Trajectories: {traj_path}")

    passed = sum(1 for r in results if r.get("score", {}).get("total", 0) > 0.5)
    typer.echo(f"Summary: {passed}/{len(tasks)} passed, avg={scores_data['avg_score']:.2f}")

@app.command()
def optimize(
    trajectories: str = typer.Option(..., "--trajectories", help="Path to trajectories JSONL file"),
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p", help="Path to current planner skill"),
):
    """Run GEPA optimization pipeline on failed trajectories."""
    config = Config()
    if not config.openai_api_key:
        typer.echo("Error: OPENAI_API_KEY not set", err=True)
        raise typer.Exit(1)

    config.ensure_dirs()
    pipeline = OptimizationPipeline(config)

    typer.echo("=" * 60)
    typer.echo("GEPA Optimization Pipeline")
    typer.echo("=" * 60)

    result = asyncio.run(pipeline.run(trajectories, planner))

    typer.echo("\n" + "=" * 60)
    typer.echo(f"Status: {result['status'].upper()}")
    if result["status"] in ("accepted", "rejected"):
        typer.echo(f"  Score: {result['old_score']:.2f} → {result['new_score']:.2f}")
    typer.echo(f"  {result['reason']}")

@app.command()
def compare():
    """Compare two agent version results."""
    typer.echo("Not yet implemented. Coming in Phase 3.")

if __name__ == "__main__":
    app()
