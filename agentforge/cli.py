import asyncio
import json
import logging
from pathlib import Path
import typer
from agentforge.config import Config
from agentforge.gepa.pipeline import OptimizationPipeline
from agentforge.runtime.agent import AgentGraph
from agentforge.evaluation.scorer import Scorer
from agentforge.task_loader import load_all_tasks
from agentforge.trajectory.recorder import TrajectoryRecorder
from agentforge.metrics import MetricsCollector

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)
logger = logging.getLogger("agentforge")

app = typer.Typer()

@app.command()
def run(
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p"),
    tasks_dir: str = typer.Option("tasks", "--tasks", "-t"),
    output: str = typer.Option(None, "--output", "-o"),
    trajectories: str = typer.Option(None, "--trajectories", help="Path to save trajectories JSONL"),
    concurrency: int = typer.Option(1, "--concurrency", "-c", help="Max concurrent task executions"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Plan only — skip code execution and testing"),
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

    graph = AgentGraph(config, planner)
    scorer = Scorer()

    sem = asyncio.Semaphore(concurrency)
    rec_lock = asyncio.Lock()
    total_tokens = 0
    tok_lock = asyncio.Lock()
    collector = MetricsCollector()

    async def run_one(task, index: int):
        nonlocal total_tokens
        async with sem:
            typer.echo(f"[{index+1}/{len(tasks)}] {task.id}-{task.slug}...")
            try:
                state = await graph.run(task, dry_run=dry_run)

                if dry_run:
                    plan = state.get("plan", "")
                    rule_cov = state.get("rule_coverage", {})
                    typer.echo(f"  Plan ({len(plan.split(chr(10)))} lines):")
                    for line in plan.strip().split("\n")[:10]:
                        typer.echo(f"    {line}")
                    if len(plan.strip().split("\n")) > 10:
                        typer.echo(f"    ... ({len(plan.strip().split(chr(10)))} lines total)")
                    if rule_cov:
                        covered = rule_cov.get("referenced", [])
                        total = rule_cov.get("total_rules", 0)
                        pct = rule_cov.get("coverage_pct", 0)
                        typer.echo(f"  Rule coverage: {len(covered)}/{total} ({pct:.0%}) rules referenced")
                    return {
                        "task_id": task.id,
                        "slug": task.slug,
                        "plan": plan[:500],
                        "rule_coverage": rule_cov,
                    }

                score = scorer.score(task, code_dir=task.code_dir, tester_output=state.get("tester_output"))
                state["score"] = score
                # Thread-safe recording + token accumulation
                task_tokens = state.get("coder_token_usage", 0) + (
                    state.get("planner_output").token_usage if state.get("planner_output") else 0
                )
                async with rec_lock:
                    recorder.record(state, task, agent_version)
                async with tok_lock:
                    total_tokens += task_tokens
                    metrics_obj = state.get("metrics")
                    if metrics_obj:
                        collector.add(metrics_obj)
                result = {
                    "task_id": task.id,
                    "slug": task.slug,
                    "plan": state.get("plan", ""),
                    "tester_result": state.get("tester_output").result if state.get("tester_output") else "unknown",
                    "score": {"total": score.total, "pytest": score.pytest},
                }
                status = "PASS" if score.total > 0.5 else "FAIL"
                typer.echo(f"  {task.id}-{task.slug}: {status} (score: {score.total:.2f})")
                return result
            except Exception as e:
                typer.echo(f"  {task.id}-{task.slug}: ERROR: {e}")
                return {"task_id": task.id, "slug": task.slug, "error": str(e)}

    async def run_all():
        return await asyncio.gather(*[run_one(t, i) for i, t in enumerate(tasks)])

    results = asyncio.run(run_all())

    if dry_run:
        # Dry run: print plan summaries, no scoring
        for r in results:
            cov = r.get("rule_coverage", {})
            if cov:
                typer.echo(f"\n{r['task_id']}-{r['slug']}: {cov.get('coverage_pct', 0):.0%} rule coverage "
                           f"({', '.join(f'#{n}' for n in cov.get('referenced', []))})")
        typer.echo(f"\nDry run complete: {len(results)} plans generated")
        return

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
    typer.echo(f"Tokens: {total_tokens:,} total across {len(tasks)} tasks")
    typer.echo(f"\n{collector.format_summary()}")

@app.command()
def optimize(
    trajectories: str = typer.Option(..., "--trajectories", help="Path to trajectories JSONL file"),
    planner: str = typer.Option("skills/planner.v1.yaml", "--planner", "-p", help="Path to current planner skill"),
    rounds: int = typer.Option(1, "--rounds", "-n", help="Number of GEPA rounds to run"),
):
    """Run GEPA optimization pipeline on failed trajectories."""
    config = Config()
    if not config.openai_api_key:
        typer.echo("Error: OPENAI_API_KEY not set", err=True)
        raise typer.Exit(1)

    config.ensure_dirs()

    current_planner = planner
    current_trajectories = trajectories

    for r in range(1, rounds + 1):
        pipeline = OptimizationPipeline(config)

        typer.echo("=" * 60)
        typer.echo(f"GEPA Optimization Pipeline - Round {r}/{rounds}")
        typer.echo("=" * 60)

        result = asyncio.run(pipeline.run(current_trajectories, current_planner))

        typer.echo("\n" + "=" * 60)
        typer.echo(f"Round {r} Status: {result['status'].upper()}")
        if result["status"] in ("accepted", "rejected"):
            typer.echo(f"  Score: {result['old_score']:.2f} -> {result['new_score']:.2f}")
        typer.echo(f"  {result['reason']}")

        # Prepare next round with output of this round
        if result["status"] in ("accepted", "rejected") and "new_skill_path" in result:
            current_planner = result["new_skill_path"]
            new_version = Path(current_planner).stem
            current_trajectories = str(config.trajectories_dir / f"{new_version}_trajectories.jsonl")
        else:
            typer.echo("Pipeline skipped or no improvement -- stopping multi-round loop.")
            break

@app.command()
def compare(
    v1: str = typer.Option(..., "--v1", help="Path to v1 scores JSON"),
    v2: str = typer.Option(..., "--v2", help="Path to v2 scores JSON"),
):
    """Compare scores between two agent versions."""
    with open(v1) as f:
        data1 = json.load(f)
    with open(v2) as f:
        data2 = json.load(f)

    avg1 = data1.get("avg_score", 0)
    avg2 = data2.get("avg_score", 0)
    delta = avg2 - avg1

    typer.echo(f"{data1.get('agent_version', 'v1')}: {avg1:.3f}")
    typer.echo(f"{data2.get('agent_version', 'v2')}: {avg2:.3f}")
    typer.echo(f"Delta: {delta:+.3f}")

    # Per-task comparison
    r1 = {r["task_id"]: r.get("score", {}).get("total", 0) for r in data1.get("results", [])}
    r2 = {r["task_id"]: r.get("score", {}).get("total", 0) for r in data2.get("results", [])}

    improved = []
    regressed = []

    for tid in sorted(set(list(r1.keys()) + list(r2.keys()))):
        s1 = r1.get(tid, 0)
        s2 = r2.get(tid, 0)
        d = s2 - s1
        if d > 0.1:
            improved.append((tid, s1, s2, d))
        elif d < -0.1:
            regressed.append((tid, s1, s2, d))

    if improved:
        typer.echo(f"\nImproved ({len(improved)}):")
        for tid, s1, s2, d in improved:
            typer.echo(f"  {tid}: {s1:.2f} -> {s2:.2f} (+{d:.2f})")

    if regressed:
        typer.echo(f"\nRegressed ({len(regressed)}):")
        for tid, s1, s2, d in regressed:
            typer.echo(f"  {tid}: {s1:.2f} -> {s2:.2f} ({d:.2f})")

if __name__ == "__main__":
    app()
