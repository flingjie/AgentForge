import json
import yaml
import logging
from openai import AsyncOpenAI
from agentforge.types import Skill, Pattern
from agentforge.skill_loader import save_skill
from agentforge.llm_utils import call_llm, get_content

logger = logging.getLogger("agentforge")

INCREMENTAL_SKILL_PROMPT = """You are a skill engineer. Improve a Planner agent's skill based on
identified failure patterns and examples of successful trajectories.

IMPORTANT: Make INCREMENTAL changes only. Do NOT rewrite the entire skill.
Only add, modify, or remove rules that are directly related to the failure patterns.
Rules not related to the patterns should be preserved exactly as-is.

Output a JSON object with this exact structure:
{{
  "version": {new_version},
  "system_prompt_change": null,
  "rule_changes": [
    {{
      "action": "<add | modify | remove>",
      "rule": "<for add: the full new rule text including its #N number>",
      "old": "<for modify/remove: the exact old rule text to match>",
      "new": "<for modify: the updated rule text>",
      "reason": "<one sentence explaining why, referencing the pattern>"
    }}
  ],
  "example_changes": []
}}

Rules for improvements:
1. Each rule change MUST come from at least one failure pattern
2. Do NOT exceed {max_rules} total rules (after adds/removes)
3. Only change the system_prompt if patterns strongly suggest it
4. Preserve all existing rules that are NOT related to the failure patterns
5. Renumber rules after adds/removes to keep sequential numbering (R#1, R#2, ...)
6. Example changes should only be added if a success trajectory demonstrates a clearly better pattern

For rule numbering: when adding a rule, assign it the next available number.
When removing a rule, note that other rules will be renumbered."""


def apply_incremental_changes(current_skill: Skill, changes: dict) -> Skill:
    """Apply incremental changes to a skill without rewriting it entirely.

    Args:
        current_skill: The current Skill object.
        changes: Dict with 'version', 'system_prompt_change', 'rule_changes', 'example_changes'.

    Returns:
        A new Skill with changes applied.
    """
    new_version = changes.get("version", current_skill.version + 1)
    new_system_prompt = current_skill.system_prompt
    new_rules = list(current_skill.rules)
    new_examples = list(current_skill.examples)

    # Apply system prompt change if any
    sys_change = changes.get("system_prompt_change")
    if sys_change:
        new_system_prompt = sys_change
        logger.info("  Updated system prompt")

    # Apply rule changes
    for rc in changes.get("rule_changes", []):
        action = rc["action"]
        reason = rc.get("reason", "")

        if action == "add":
            new_rule = rc["rule"]
            new_rules.append(new_rule)
            logger.info(f"  + Added rule: {new_rule[:60]}... ({reason})")

        elif action == "modify":
            old = rc.get("old", "")
            new = rc.get("new", "")
            found = False
            for i, rule in enumerate(new_rules):
                if rule.strip() == old.strip():
                    new_rules[i] = new
                    found = True
                    logger.info(f"  ~ Modified rule: {old[:40]}... → {new[:40]}... ({reason})")
                    break
            if not found:
                logger.warning(f"  ! Could not find rule to modify: '{old[:60]}...' — skipping")

        elif action == "remove":
            rule = rc.get("rule", "")
            found = False
            for i, r in enumerate(new_rules):
                if r.strip() == rule.strip():
                    removed = new_rules.pop(i)
                    logger.info(f"  - Removed rule: {removed[:60]}... ({reason})")
                    found = True
                    break
            if not found:
                logger.warning(f"  ! Could not find rule to remove: '{rule[:60]}...' — skipping")

    # Handle renumbering after add/remove
    new_rules = _renumber_rules(new_rules)

    # Apply example changes
    for ec in changes.get("example_changes", []):
        action = ec.get("action", "add")
        if action == "add":
            new_examples.append(ec["example"])
            logger.info(f"  + Added example")
        elif action == "remove":
            # Remove by matching task name
            task_name = ec.get("task", "")
            new_examples = [e for e in new_examples if e.get("task") != task_name]

    return Skill(
        name=current_skill.name,
        version=new_version,
        system_prompt=new_system_prompt,
        rules=new_rules,
        examples=new_examples,
    )


def _renumber_rules(rules: list[str]) -> list[str]:
    """Re-number rules to keep sequential #1, #2, #3, ... after add/remove operations."""
    import re
    renumbered = []
    for i, rule in enumerate(rules, 1):
        # Replace "#N:" at the start with the new number
        new_rule = re.sub(r'^"#\d+:', f'"#{i}:', rule)
        renumbered.append(new_rule)
    return renumbered


class SkillGenerator:
    def __init__(self, client: AsyncOpenAI, model: str = "gpt-4o"):
        self.client = client
        self.model = model

    async def generate(
        self,
        current_skill: Skill,
        patterns: list[Pattern],
        success_trajectories: list[dict],
        max_rules: int = 8,
    ) -> Skill:
        new_version = current_skill.version + 1

        patterns_text = "\n".join(
            f"- {p.name} (frequency={p.frequency}): {p.description}\n"
            f"  Affected tasks: {', '.join(p.affected_task_ids[:5])}"
            for p in patterns
        )

        successes_text = "\n\n".join(
            f"Task {t['task_id']} (score={t['score']['total']:.2f}):\n"
            f"{t.get('planner', {}).get('plan', 'N/A')[:500]}"
            for t in success_trajectories[:3]
        )

        # Send only the rules (not full YAML) to reduce prompt size
        rules_text = "\n".join(f"{i+1}. {r}" for i, r in enumerate(current_skill.rules))

        resp = await call_llm(self.client,
            model=self.model,
            messages=[
                {"role": "system", "content": INCREMENTAL_SKILL_PROMPT.format(
                    max_rules=max_rules,
                    new_version=new_version,
                )},
                {"role": "user", "content": f"""Current Skill:
System Prompt: {current_skill.system_prompt[:500]}...

Current Rules:
{rules_text}

Failure Patterns Found:
{patterns_text}

Successful Trajectories (examples of good plans):
{successes_text}

Output the incremental changes as JSON:"""}
            ],
            response_format={"type": "json_object"},
        )

        content = get_content(resp)
        try:
            changes = json.loads(content)
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"  Failed to parse incremental changes JSON: {e}")
            logger.warning(f"  Raw response: {content[:300]}...")
            # Fall back: return current skill with bumped version
            return Skill(
                name=current_skill.name,
                version=new_version,
                system_prompt=current_skill.system_prompt,
                rules=list(current_skill.rules),
                examples=list(current_skill.examples),
            )

        new_skill = apply_incremental_changes(current_skill, changes)
        return new_skill

    def save_new_version(self, skill: Skill, output_path: str) -> str:
        save_skill(skill, output_path)
        return output_path
