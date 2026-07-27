import json
from openai import AsyncOpenAI
from agentforge.types import Reflection, Pattern
from agentforge.llm_utils import get_content

PATTERN_MINING_PROMPT = """You are analyzing multiple agent failure reflections to find common patterns.

Group the reflections into 2-3 patterns. Each pattern must have at least 3 cases.
If fewer than 3 cases share any pattern, return an empty patterns list.

Output ONLY a JSON object:
{
  "patterns": [
    {
      "name": "<short pattern name>",
      "frequency": <int>,
      "description": "<one sentence>",
      "affected_task_ids": ["task_id_1", "task_id_2", ...]
    }
  ]
}"""

class PatternMiner:
    def __init__(self, client: AsyncOpenAI, model: str = "gpt-4o"):
        self.client = client
        self.model = model

    async def mine(self, reflections: list[Reflection]) -> list[Pattern]:
        if len(reflections) < 3:
            return []

        reflections_text = "\n\n".join(
            f"Task {r.task_id}:\n"
            f"  Category: {r.category}\n"
            f"  Root Cause: {r.root_cause}\n"
            f"  Suggested Fix: {r.suggested_fix}"
            for r in reflections
        )

        resp = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": PATTERN_MINING_PROMPT},
                {"role": "user", "content": f"Reflections:\n\n{reflections_text}"}
            ],
            response_format={"type": "json_object"},
        )

        result = json.loads(get_content(resp))

        patterns = []
        for p in result.get("patterns", []):
            if p.get("frequency", 0) >= 3:
                patterns.append(Pattern(
                    name=p["name"],
                    frequency=p["frequency"],
                    description=p["description"],
                    affected_task_ids=p.get("affected_task_ids", []),
                ))

        return patterns
