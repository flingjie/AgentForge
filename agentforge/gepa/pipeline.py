import asyncio
from openai import AsyncOpenAI
from agentforge.config import Config
from agentforge.gepa.reflection import ReflectionEngine
from agentforge.gepa.pattern_mining import PatternMiner
from agentforge.gepa.skill_gen import SkillGenerator
from agentforge.gepa.validator import Validator
from agentforge.skill_loader import load_skill, save_skill
from agentforge.trajectory.recorder import TrajectoryRecorder
from agentforge.runtime.agent import AgentGraph
from agentforge.evaluation.scorer import Scorer
from agentforge.task_loader import load_all_tasks

class OptimizationPipeline:
    def __init__(self, config: Config):
        self.config = config
        kwargs = {"api_key": config.openai_api_key}
        if config.openai_base_url:
            kwargs["base_url"] = config.openai_base_url
        self.judge = AsyncOpenAI(**kwargs)
        self.reflection = ReflectionEngine(self.judge, str(config.tasks_dir), model=config.judge_model)
        self.pattern_miner = PatternMiner(self.judge, model=config.judge_model)
        self.skill_gen = SkillGenerator(self.judge, model=config.judge_model)
        self.validator = Validator()

    async def run(self, trajectories_path: str, skill_path: str) -> dict:
        # Load trajectories
        trajectories = TrajectoryRecorder.load_trajectories(trajectories_path)
        old_results = [
            {"task_id": t["task_id"], "score": t["score"]}
            for t in trajectories
        ]

        current_skill = load_skill(skill_path)
        old_version = f"planner.v{current_skill.version}"

        # Step 2: Reflection
        print("Step 2: Reflection — analyzing failures...")
        reflections = await self.reflection.analyze_failures(trajectories)
        print(f"  {len(reflections)} reflections generated")
        if len(reflections) < 3:
            return {"status": "skipped", "reason": f"Only {len(reflections)} failures (need ≥3)"}

        # Step 3: Pattern Mining
        print("Step 3: Pattern Mining — finding common failure patterns...")
        patterns = await self.pattern_miner.mine(reflections)
        print(f"  {len(patterns)} patterns found")
        if not patterns:
            return {"status": "skipped", "reason": "No patterns with ≥3 cases found"}

        for p in patterns:
            print(f"  - {p.name} (frequency={p.frequency})")

        # Step 4: Skill Generation
        print("Step 4: Skill Generation — creating improved skill...")
        success_trajs = [t for t in trajectories if t.get("score", {}).get("total", 0) >= 0.5]
        new_skill = await self.skill_gen.generate(
            current_skill, patterns, success_trajs,
            max_rules=self.config.max_planner_rules,
        )

        new_version = f"planner.v{new_skill.version}"
        new_skill_path = str(self.config.skills_dir / f"planner.v{new_skill.version}.yaml")
        save_skill(new_skill, new_skill_path)
        print(f"  Saved {new_skill_path} with {len(new_skill.rules)} rules")

        # Step 5: Validate — re-run with new skill
        print(f"Step 5: Validation — running agent with {new_version}...")
        tasks = load_all_tasks(str(self.config.tasks_dir))
        traj_out = str(self.config.trajectories_dir / f"{new_version}_trajectories.jsonl")
        recorder = TrajectoryRecorder(traj_out)
        graph = AgentGraph(self.config, new_skill_path)
        scorer = Scorer(judge_client=self.judge, judge_model=self.config.judge_model)

        new_results = []
        for i, task in enumerate(tasks):
            print(f"  [{i+1}/{len(tasks)}] {task.id}-{task.slug}...")
            state = await graph.run(task, agent_version=new_version)
            score = await scorer.score_with_quality(task, code_dir=task.code_dir)
            state["score"] = score
            recorder.record(state, task, new_version)
            new_results.append({"task_id": task.id, "score": {"total": score.total}})
            print(f"    score: {score.total:.2f}")

        # Validate
        result = self.validator.validate(old_results, new_results, old_version, new_version)
        print(f"\nDecision: {'ACCEPT' if result.accepted else 'REJECT'}")
        print(f"  {result.reason}")

        return {
            "status": "accepted" if result.accepted else "rejected",
            "old_version": old_version,
            "new_version": new_version,
            "old_score": result.old_score,
            "new_score": result.new_score,
            "reason": result.reason,
            "new_skill_path": new_skill_path,
        }
