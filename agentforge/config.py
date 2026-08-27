import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class Config:
    def __init__(self):
        self.openai_api_key = os.environ.get("OPENAI_API_KEY", "")
        self.openai_base_url = os.environ.get("OPENAI_BASE_URL", None)
        self.skills_dir = PROJECT_ROOT / "skills"
        self.tasks_dir = PROJECT_ROOT / "tasks"
        self.data_dir = PROJECT_ROOT / "data"
        self.trajectories_dir = self.data_dir / "trajectories"
        self.results_dir = self.data_dir / "results"
        self.reports_dir = self.data_dir / "reports"
        self.agent_model = "qwen3-coder-next"
        self.judge_model = "qwen3-max"
        self.max_planner_rules = 8
        self.max_coder_turns = 15
        self.coder_max_tokens = 50000
        self.gepa_max_reflection_samples = 15
        self.gepa_min_failures = 3
        self.gepa_min_pattern_cases = 3

    def ensure_dirs(self):
        for d in [self.trajectories_dir, self.results_dir, self.reports_dir]:
            d.mkdir(parents=True, exist_ok=True)
