def test_planner_node_initialization():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode

    client = AsyncMock()
    node = PlannerNode(client, "skills/planner.v1.yaml")
    assert node.skill.name == "planner"
    assert node.skill.version == 1
    assert len(node.skill.rules) == 7


def test_planner_node_name():
    from agentforge.runtime.planner import PlannerNode
    assert PlannerNode is not None


def test_parse_rule_references_single():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    refs = node._parse_rule_references("1. Do something [R#5]")
    assert refs == {5}


def test_parse_rule_references_multiple():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    refs = node._parse_rule_references("1. Read file [R#1, #3]\n2. Write code [R#5, #6]")
    assert refs == {1, 3, 5, 6}


def test_parse_rule_references_no_refs():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    refs = node._parse_rule_references("1. Do something\n2. Do more")
    assert refs == set()


def test_parse_rule_references_all_seven():
    """Verify all 7 rules from the plan examples are captured."""
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    plan = (
        "1. Read problem.md to understand the full requirements [R#1, #6]\n"
        "2. Read tests/test_app.py to see what tests exist for registration [R#2]\n"
        "3. Read code/app.py to understand existing route structure [R#3, #4]\n"
        "4. Read code/models.py to understand the User model [R#3]\n"
        "5. Add the /register route with request parsing [R#4, #5]\n"
        "6. Add user creation logic [R#5]\n"
        "7. Run tests to verify the endpoint works [R#5, #7]"
    )
    refs = node._parse_rule_references(plan)
    # Should capture all 7 rules
    assert refs == {1, 2, 3, 4, 5, 6, 7}, f"Got: {refs}"


def test_validate_plan_valid():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    plan = (
        "1. Read the problem file to understand requirements [R#1]\n"
        "2. Read the existing test files [R#2]\n"
        "3. Read the code files for current structure [R#3, #4]\n"
        "4. Implement the required changes [R#5, #6]\n"
        "5. Run tests to verify everything passes [R#5, #7]"
    )
    errors = node._validate_plan(plan)
    assert errors == [], f"Unexpected errors: {errors}"


def test_validate_plan_missing_rule_refs():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    plan = "1. Do something\n2. Do more"
    errors = node._validate_plan(plan)
    assert len(errors) >= 2  # both steps missing rule refs
    assert any("missing rule reference" in e.lower() for e in errors)


def test_validate_plan_empty():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    errors = node._validate_plan("")
    assert len(errors) >= 1
    assert any("empty" in e.lower() for e in errors)


def test_validate_plan_uncovered_rules():
    from unittest.mock import AsyncMock
    from agentforge.runtime.planner import PlannerNode
    node = PlannerNode(AsyncMock(), "skills/planner.v1.yaml")
    # Only reference rules 1 and 2, leave 3-7 uncovered
    plan = "1. Read problem [R#1]\n2. Read tests [R#2]"
    errors = node._validate_plan(plan)
    assert any("not referenced" in e.lower() for e in errors)
