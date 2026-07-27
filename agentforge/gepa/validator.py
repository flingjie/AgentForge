from agentforge.types import OptimizationResult

class Validator:
    def validate(
        self,
        old_results: list[dict],
        new_results: list[dict],
        old_version: str,
        new_version: str,
    ) -> OptimizationResult:
        old_scores = {r["task_id"]: r.get("score", {}).get("total", 0) for r in old_results}
        new_scores = {r["task_id"]: r.get("score", {}).get("total", 0) for r in new_results}

        old_avg = sum(old_scores.values()) / len(old_scores) if old_scores else 0
        new_avg = sum(new_scores.values()) / len(new_scores) if new_scores else 0

        # Count improvements and regressions
        old_fails = {tid: s for tid, s in old_scores.items() if s < 0.5}
        recovered = 0
        regressed = 0

        for tid in old_fails:
            if tid in new_scores and new_scores[tid] >= 0.5:
                recovered += 1

        for tid, old_s in old_scores.items():
            if tid in new_scores and old_s >= 0.5 and new_scores[tid] < 0.5:
                regressed += 1

        # Accept conditions from spec
        score_improved = new_avg > old_avg + 0.05
        enough_recovery = recovered >= 3
        not_too_much_regression = regressed <= 2

        accepted = score_improved and enough_recovery and not_too_much_regression

        if accepted:
            reason = f"Score improved ({old_avg:.2f} → {new_avg:.2f}), {recovered} tasks recovered, {regressed} regressed"
        elif not score_improved:
            reason = f"Score not improved enough ({old_avg:.2f} → {new_avg:.2f})"
        elif not enough_recovery:
            reason = f"Only {recovered} tasks recovered (need ≥3)"
        else:
            reason = f"Too many regressions: {regressed} (allow ≤2)"

        return OptimizationResult(
            old_version=old_version,
            new_version=new_version,
            old_score=old_avg,
            new_score=new_avg,
            accepted=accepted,
            reason=reason,
        )
