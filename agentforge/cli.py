import asyncio
import json
from pathlib import Path
import typer
from agentforge.config import Config
from agentforge.runtime.agent import AgentGraph
from agentforge.evaluation.scorer import Scorer
from agentforge.task_loader import load_all_tasks

app = typer.Typer()

@app.command()
def run(
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p", help="Path to planner skill YAML"),
    tasks_dir: str = typer.Option("tasks", "--tasks", "-t", help="Path to tasks directory"),
    output: str = typer.Option(None, "--output", "-o", help="Path to write results JSON"),
):
    """Run agent on all tasks and print scores."""
    config = Config()
    if not config.openai_api_key:
        typer.echo("Error: OPENAI_API_KEY environment variable not set", err=True)
        raise typer.Exit(1)

    tasks = load_all_tasks(tasks_dir)
    if not tasks:
        typer.echo(f"No tasks found in {tasks_dir}", err=True)
        raise typer.Exit(1)

    graph = AgentGraph(config, planner)
    scorer = Scorer()

    async def run_all():
        results = []
        for i, task in enumerate(tasks):
            typer.echo(f"[{i+1}/{len(tasks)}] Running {task.id}-{task.slug}...")
            try:
                state = await graph.run(task)
                score = scorer.score(task, code_dir=task.code_dir)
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

    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        with open(output, "w") as f:
            json.dump(results, f, indent=2)
        typer.echo(f"\nResults written to {output}")

    passed = sum(1 for r in results if r.get("score", {}).get("total", 0) > 0.5)
    typer.echo(f"\nSummary: {passed}/{len(tasks)} tasks passed")

@app.command()
def optimize():
    """Run GEPA optimization pipeline."""
    typer.echo("Not yet implemented. Coming in Phase 3.")

@app.command()
def compare():
    """Compare two agent version results."""
    typer.echo("Not yet implemented. Coming in Phase 3.")

if __name__ == "__main__":
    app()
