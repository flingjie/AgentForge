# AgentForge MVP Design Spec

**Date:** 2026-07-27
**Status:** draft

## Overview

AgentForge MVP 验证一个核心假设：**自动化 GEPA pipeline（Reflection → Pattern Mining → Skill Generation）能产出比人工调 prompt 更有效的 agent 改进。**

MVP 聚焦于优化一个特定的 agent 组件——**Planner**。不对 Coder 和 Tester 做自动优化。

---

## 1. Agent Architecture

三个角色组成的 agent graph：

```
Planner ──▶ Coder ──▶ Tester
(optimized)  (fixed)    (fixed)
```

- **Planner**：接收任务描述 → 输出执行计划（结构化步骤列表）。它的 system prompt（`planner.skill`）是 GEPA 唯一优化的对象。
- **Coder**：接收 Planner 的计划 + 任务描述 → 读文件 / 写代码 / 跑命令 → 产出代码变更。固定不动。
- **Tester**：接收 Coder 的输出 → 跑测试验证 → pass/fail。固定不动。

**设计理由：** Planner 的质量直接决定 Coder 是否会走弯路。聚焦 Planner 让 GEPA 的 credit assignment 变得简单——失败大概率是计划问题，而非 Coder 能力不足。

---

## 2. Task Design

### Task Format

每个任务是一个独立目录：

```
tasks/
├── <id>-<slug>/
│   ├── problem.md        # 任务描述
│   ├── code/             # 初始代码（agent 的工作目录）
│   ├── tests/            # 评分用的测试
│   └── eval.yaml         # 评估配置
```

### Task Types

| Type | Count | Description |
|------|-------|-------------|
| implementation | 13 | 根据需求实现功能，code/ 里有骨架代码 |
| bugfix | 8 | code/ 里包含预置 bug，agent 需要找到并修复 |
| review | 4 | code/ 里有待审查的代码，agent 输出 review 意见 |

**Total: 25 tasks.**

### eval.yaml Examples

Implementation task:
```yaml
type: implementation
scoring:
  pytest: 0.6
  code_quality: 0.4
```

Review task:
```yaml
type: review
scoring:
  issues_found: 0.5
  suggestion_quality: 0.5
```

---

## 3. Skill Format

Planner skill 是 YAML 文件，包含 rules 和 examples：

```yaml
name: planner
version: 1
system_prompt: |
  You are a coding planner. Given a task, produce a step-by-step plan.

rules:
  - "Read all test files before proposing any code change"
  - "Identify which modules are affected and list them explicitly"
  - "Each step must have a verifiable outcome"

examples:
  - task: "Add user registration endpoint"
    good_plan: |
      1. Read tests/test_app.py to understand expected behavior
      2. Read app.py to find existing route patterns
      3. Design the register route following existing patterns
      4. Implement the route
      5. Run tests to verify
    bad_plan: |
      1. Add a register function to app.py
```

- **rules** 是可检查的约束，GEPA 可以新增或修改
- **examples** 提供正反例示范，GEPA 可以从真实 trajectory 中抽取
- **最多 8 条 rules**（防止 prompt 膨胀）

Coder 和 Tester 的 skill 文件也是同样格式，但固定不参与 GEPA 优化。

---

## 4. Trajectory Recorder

### Data Schema

每条 trajectory 是 JSONL 的一行：

```json
{
  "task_id": "001-add-user-auth",
  "agent_version": "planner.v1",
  "timestamp": "2026-07-27T14:00:00Z",
  "planner": {
    "skill_version": "v1",
    "plan": "1. Read tests/test_app.py\n2. ...",
    "token_usage": 1200
  },
  "coder_steps": [
    {
      "step": 1,
      "tool": "read_file",
      "input": "tests/test_app.py",
      "output_truncated": "def test_register(): ...",
      "token_usage": 800
    }
  ],
  "tester": {
    "result": "pass",
    "stdout": "3 passed in 0.5s",
    "token_usage": 300
  },
  "score": {
    "total": 0.85,
    "pytest": 1.0,
    "code_quality": 0.75
  }
}
```

### Implementation

`TrajectoryRecorder` 在 AgentGraph 完成一次完整 run（Planner → Coder → Tester → Scorer）后被 CLI 或 GEPA pipeline 调用，将 state dict 序列化为 JSONL 并追加写入文件。记录在评分之后进行，确保 trajectory 包含 score 字段。

### What's NOT Recorded

- Planner 内部完整 LLM 思维链（GEPA 分析 plan 文本 + coder steps + 分数就足够）
- 完整文件内容（存 diff 或 truncated 即可）

---

## 5. GEPA Pipeline

### Flow

```
25 tasks → Agent v1 → trajectories.jsonl → avg_score
                                    │
                    ┌───────────────▼────────────────┐
                    │  Step 2: Reflection             │
                    │  每条失败轨迹 → LLM 分析根因      │
                    │  10 条失败 → 10 条 reflection   │
                    └───────────────┬────────────────┘
                                    │
                    ┌───────────────▼────────────────┐
                    │  Step 3: Pattern Mining         │
                    │  10 条 reflection → 2-3 个模式  │
                    │  每个模式 >=3 个 case 支撑       │
                    └───────────────┬────────────────┘
                                    │
                    ┌───────────────▼────────────────┐
                    │  Step 4: Skill Generation       │
                    │  模式 + 当前 skill + 成功案例    │
                    │  → planner.v2.yaml              │
                    └───────────────┬────────────────┘
                                    │
                    ┌───────────────▼────────────────┐
                    │  Step 5: Validate & Decide       │
                    │  用 v2 重跑 25 tasks             │
                    │  Accept / Reject                │
                    └─────────────────────────────────┘
```

**Invocation:**
```bash
agentforge optimize --trajectories data/trajectories/planner.v1_trajectories.jsonl --planner skills/planner.v1.yaml
```

**Edge cases:**
- 如果失败任务 < 3 个：跳过本轮 GEPA，agent 已经足够好，不需要优化
- 如果失败任务 > 15 个：随机采样 15 条做 reflection（控制 token 成本）

### Step 2: Reflection

只分析失败任务。LLM prompt（model 由 config.judge_model 控制）：

```
System: 分析 Planner 的计划为什么导致失败。

Input:  任务描述 + Planner 计划 + Coder tool call 序列 + 失败结果

Output JSON:
{
  "root_cause": "Planner 没有要求先读 tests，Coder 改了错误的方向",
  "category": "missing_context",
  "which_rule_violated": null,
  "suggested_fix": "第一步加入 Read all test files"
}
```

Categories: `missing_context | wrong_order | too_vague | over_scoped`

### Step 3: Pattern Mining

LLM 聚合所有 reflection（model 由 config.judge_model 控制）：

```
System: 找出最常见的 2-3 个失败模式，每个模式至少 3 个 case。
        如果找不到满足条件的模式，返回空 patterns 列表。

Input:  所有 reflection JSON

Output JSON:
{
  "patterns": [
    {
      "name": "跳过上下文收集",
      "frequency": 6,
      "description": "Planner 跳过了读取现有代码/测试，直接给修改方案",
      "affected_task_ids": ["001", "003", "007"]
    }
  ]
}
```

如果 patterns 为空：GEPA 本轮终止，记录"无可识别模式"，需要更大的样本量。

### Step 4: Skill Generation

LLM 生成新 skill（model 由 config.judge_model 控制）：

```
System: 根据失败模式和成功案例，改进 Planner skill。
        只增/改 rules 和 examples。不能超过 8 条 rules。

Input:  当前 planner.v1.yaml + 失败模式 + 3 条成功 trajectory

Output: 完整的 planner.v2.yaml
```

约束：
- 每条新 rule 必须来自至少 1 个失败模式
- 每个新 example 必须来自真实 trajectory（成功或失败）
- 不超过 8 条 rules

### Step 5: Accept/Reject

```
Planner v2 → 25 tasks → v2 avg_score

Accept 条件（全部满足）：
  - v2 score > v1 score + 0.05
  - 原来失败的任务中，≥3 个变成 pass
  - 原来 pass 的任务中，≤2 个退化

接受 → planner.v2.yaml 成为新基线
拒绝 → 记录失败原因，人工介入
```

---

## 6. Scoring

```python
# Implementation & Bugfix tasks
score = 0.6 * pytest_pass_rate + 0.4 * code_quality_score

# Review tasks
score = 0.5 * issues_found_rate + 0.5 * suggestion_quality_score
```

- **pytest_pass_rate**: 自动跑 pytest，passed / total
- **code_quality_score**: LLM 评分 1-5，归一化 `(score - 1) / 4` 到 0-1
- **issues_found_rate**: 命中了几个预设问题 / 预设问题总数
- **suggestion_quality_score**: LLM 评分 1-5，归一化 `(score - 1) / 4` 到 0-1

LLM-as-judge 使用独立于 agent 的 LLM 实例（model 由 config.judge_model 配置，默认 qwen3-max）。

---

## 7. Project Structure

```
AgentForge/
├── agentforge/
│   ├── __init__.py
│   ├── config.py               # 配置、环境变量、路径
│   ├── types.py                # 共享 dataclass
│   ├── skill_loader.py         # 加载/解析 skill YAML
│   ├── task_loader.py          # 加载 task 目录、解析 eval.yaml
│   ├── llm_utils.py            # LLM 响应格式适配（处理非标准 API 网关）
│   ├── runtime/
│   │   ├── agent.py            # 顺序 pipeline 组装
│   │   ├── planner.py          # Planner node
│   │   ├── coder.py            # Coder node
│   │   ├── tester.py           # Tester node
│   │   └── tools.py            # Coder 工具定义 + 实现
│   ├── trajectory/
│   │   └── recorder.py         # TrajectoryRecorder + JSONL 读写
│   ├── evaluation/
│   │   └── scorer.py           # pytest + LLM-as-judge
│   ├── gepa/
│   │   ├── pipeline.py         # GEPA 编排器
│   │   ├── reflection.py       # Step 2
│   │   ├── pattern_mining.py   # Step 3
│   │   ├── skill_gen.py        # Step 4
│   │   └── validator.py        # Step 5
│   └── cli.py
├── skills/
│   ├── planner.v1.yaml
│   ├── planner.v2.yaml
│   ├── coder.yaml
│   └── tester.yaml
├── tasks/                      # 25 个任务
├── data/                       # 运行产物 (gitignore)
│   ├── trajectories/
│   └── results/
├── tests/                      # AgentForge 自身测试
├── pyproject.toml
└── CLAUDE.md
```

---

## 8. Tech Stack

| Layer | Choice | Reason |
|-------|--------|--------|
| Agent framework | 自建 async pipeline（LangGraph 依赖已声明但未使用） | 简化 MVP |
| Agent LLM | OpenAI-compatible API（默认 qwen3-coder-next） | 通过 OPENAI_BASE_URL 灵活切换 |
| GEPA/Scoring LLM | OpenAI-compatible API（默认 qwen3-max，独立实例） | 与 agent 逻辑隔离 |
| Storage | JSONL + YAML | Zero deps, human readable |
| CLI | typer | Lightweight |
| Concurrency | asyncio | Tasks are independent |

---

## 9. Development Phases

| Phase | Content | Time | Acceptance Criteria |
|-------|---------|------|---------------------|
| 1 | Agent Runtime: agent graph + 5 tasks + basic scorer | Week 1-2 | `agentforge run` completes 5 tasks |
| 2 | Trajectory Recorder + full 25-task set + mixed scoring | Week 3-4 | 25 trajectories recorded, v1 baseline score |
| 3 | GEPA Pipeline: Reflection → Pattern Mining → Skill Gen → Validate | Week 5-7 | `agentforge optimize` produces v2, visible score delta |
| 4 | Multi-round GEPA iteration + tuning | Week 8 | Answer: does GEPA make Planner consistently better? |
| **Total** | | **8 weeks** | |

---

## 10. Key Risks

1. **GEPA 产出无效改进**：LLM 生成的 skill 可能和 v1 一样差甚至更差。缓解：Accept/Reject gate 能拦住退化；如果拦不住则人工介入分析 reflection 质量。
2. **LLM-as-judge 不可靠**：LLM 对代码质量的评分可能不稳定。缓解：pytest 权重 0.6 是客观的；如果 quality 评分方差过大，改为只靠 pytest + 规则检查。
3. **25 个任务不够统计显著**：缓解：这就是 MVP 的固有限制。如果效果接近但不够显著，可以增加任务量或者把 bootstrap CI 写入 validator。
4. **模型 API 兼容性**：通过 OPENAI_BASE_URL 接入的第三方网关可能返回非标准格式。缓解：llm_utils.py 已处理 delta/message 两种格式差异。
