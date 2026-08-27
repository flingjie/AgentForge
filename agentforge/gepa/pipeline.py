import asyncio
import logging
from agentforge.llm_utils import create_async_client
from agentforge.config import Config
from agentforge.gepa.reflection import ReflectionEngine
from agentforge.gepa.pattern_mining import PatternMiner
from agentforge.gepa.skill_gen import SkillGenerator
from agentforge.gepa.validator import Validator
from agentforge.skill_loader import load_skill, save_skill
from agentforge.gepa.defect_report import partition_reflections, write_defect_report
from agentforge.trajectory.recorder import TrajectoryRecorder
from agentforge.runtime.agent import AgentGraph
from agentforge.evaluation.scorer import Scorer
from agentforge.task_loader import load_all_tasks

logger = logging.getLogger("agentforge")

class OptimizationPipeline:
    def __init__(self, config: Config):
        self.config = config
        self.judge = create_async_client(config.openai_api_key, config.openai_base_url)
        self.reflection = ReflectionEngine(
            self.judge, str(config.tasks_dir), model=config.judge_model,
            max_samples=config.gepa_max_reflection_samples,
            min_failures=config.gepa_min_failures,
        )
        self.pattern_miner = PatternMiner(self.judge, model=config.judge_model, min_cases=config.gepa_min_pattern_cases)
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
        logger.info("Step 2: Reflection — analyzing failures...")
        reflections = await self.reflection.analyze_failures(trajectories)
        logger.info(f"  {len(reflections)} reflections generated")

        # Partition: agent failures vs non-agent (task/verifier/leakage/infra) defects
        agent_reflections, defect_reflections = partition_reflections(reflections)
        if defect_reflections:
            report_path = write_defect_report(
                defect_reflections, self.config.reports_dir, old_version,
            )
            logger.info(
                f"  {len(defect_reflections)} non-agent failure(s) → {report_path}"
            )

        if len(agent_reflections) < self.config.gepa_min_failures:
            return {
                "status": "skipped",
                "reason": (
                    f"Only {len(agent_reflections)} agent failures "
                    f"(need ≥{self.config.gepa_min_failures}); "
                    f"{len(defect_reflections)} non-agent failure(s) excluded"
                ),
            }

        # Step 3: Pattern Mining
        logger.info("Step 3: Pattern Mining — finding common failure patterns...")
        patterns = await self.pattern_miner.mine(agent_reflections)
        logger.info(f"  {len(patterns)} patterns found")
        if not patterns:
            return {"status": "skipped", "reason": "No patterns with ≥3 cases found"}

        for p in patterns:
            logger.info(f"  - {p.name} (frequency={p.frequency})")

        # Step 4: Skill Generation
        logger.info("Step 4: Skill Generation — creating improved skill...")
        success_trajs = [t for t in trajectories if t.get("score", {}).get("total", 0) >= 0.5]
        new_skill = await self.skill_gen.generate(
            current_skill, patterns, success_trajs,
            max_rules=self.config.max_planner_rules,
        )

        new_version = f"planner.v{new_skill.version}"
        new_skill_path = str(self.config.skills_dir / f"planner.v{new_skill.version}.yaml")
        save_skill(new_skill, new_skill_path)
        logger.info(f"  Saved {new_skill_path} with {len(new_skill.rules)} rules")

        # Step 5: Validate — selectively re-run affected tasks with new skill
        logger.info(f"Step 5: Validation — running agent with {new_version}...")
        tasks = load_all_tasks(str(self.config.tasks_dir))
        traj_out = str(self.config.trajectories_dir / f"{new_version}_trajectories.jsonl")
        recorder = TrajectoryRecorder(traj_out)
        graph = AgentGraph(self.config, new_skill_path)
        scorer = Scorer(judge_client=self.judge, judge_model=self.config.judge_model)

        # Determine which tasks are affected by the identified patterns
        affected_ids: set[str] = set()
        for p in patterns:
            affected_ids.update(p.affected_task_ids)

        # Fall back to all tasks if affected set is too small for meaningful validation
        MIN_VALIDATION_TASKS = 3
        if len(affected_ids) >= MIN_VALIDATION_TASKS:
            validation_tasks = [t for t in tasks if t.id in affected_ids]
            logger.info(
                f"  Selective validation: {len(validation_tasks)}/{len(tasks)} tasks "
                f"(affected by patterns: {', '.join(sorted(affected_ids)[:5])}...)"
            )
        else:
            validation_tasks = tasks
            logger.info(
                f"  Full validation: only {len(affected_ids)} affected tasks "
                f"(need ≥{MIN_VALIDATION_TASKS}), running all {len(tasks)} tasks"
            )

        new_results = []
        total_tokens = 0
        for i, task in enumerate(validation_tasks):
            logger.info(f"  [{i+1}/{len(validation_tasks)}] {task.id}-{task.slug}...")
            state = await graph.run(task)
            score = await scorer.score_with_quality(task, code_dir=task.code_dir, tester_output=state.get("tester_output"))
            state["score"] = score
            recorder.record(state, task, new_version)
            new_results.append({"task_id": task.id, "score": {"total": score.total}})
            task_tokens = state.get("coder_token_usage", 0) + state.get("planner", {}).get("token_usage", 0)
            total_tokens += task_tokens
            logger.info(f"    score: {score.total:.2f}")

        # Carry forward old scores for tasks not re-run
        rerun_ids = {r["task_id"] for r in new_results}
        for old in old_results:
            if old["task_id"] not in rerun_ids:
                new_results.append(old)

        logger.info(f"  Total tokens used: {total_tokens:,} across {len(validation_tasks)} tasks")

        # Validate
        result = self.validator.validate(old_results, new_results, old_version, new_version)
        logger.info(f"\nDecision: {'ACCEPT' if result.accepted else 'REJECT'}")
        logger.info(f"  {result.reason}")

        return {
            "status": "accepted" if result.accepted else "rejected",
            "old_version": old_version,
            "new_version": new_version,
            "old_score": result.old_score,
            "new_score": result.new_score,
            "reason": result.reason,
            "new_skill_path": new_skill_path,
        }
