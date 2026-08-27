# SP1 — Eval Trustworthiness Design Spec

**Date:** 2026-08-27
**Status:** draft

## Overview

这是 AgentForge 按 eval-engineering 启示重构的 **第一个子项目**。目标：**让 GEPA 的优化信号可信**——评分不被泄漏污染、非-agent 失败不被洗成 planner 规则、trajectory 记下足够状态来区分"agent 不行"与"task/verifier 有缺陷"。

整体路线图（本 spec 只覆盖 SP1）：

```
SP1 评测可信基座 → SP2 世界知识 artifact → SP4 环境/格式富化 → SP3 富格式任务生成
```

SP1 成功标准（对齐过）：

1. 泄漏不污染分数
2. 非-agent 失败不会被洗成 planner 规则
3. trajectory 记下足够的状态来区分 agent 失败 vs task/verifier 缺陷

三个已确认的设计决策：

| 决策点 | 选择 |
|---|---|
| 非-agent 失败处置 | 排除 + 报告（不进 pattern mining，产出缺陷报告给人审） |
| trajectory 终态粒度 | 存内容 diff，reflection 只喂尺寸封顶摘要 |
| review hidden truth 位置 | 新增控制面文件 `Task.md` |

---

## 1. Reflection 分类 + 分流

### 1.1 分类扩展

`agentforge/gepa/reflection.py` 的 `REFLECTION_PROMPT` 从 4 类扩到 8 类：

| category | 含义 | 归属 |
|---|---|---|
| `missing_context` | 计划没收集够信息 | agent（进 pattern mining） |
| `wrong_order` | 步骤顺序错 | agent |
| `too_vague` | 步骤太泛（"fix the bug"） | agent |
| `over_scoped` | 一步做太多 | agent |
| `task_defect` | `problem.md`/`eval.yaml`/`tests/` 本身写错或不一致 | 非-agent |
| `verifier_defect` | 测试误拒/误纳、评分 bug、reward 可 hack | 非-agent |
| `leakage` | 隐藏真值暴露给 agent（如 review 答案清单） | 非-agent |
| `infrastructure` | 超时、pytest 缺失、环境没起 | 非-agent |

`Reflection` dataclass 的 `category: str` 字段不变；新增常量元组 `NON_AGENT_CATEGORIES = ("task_defect", "verifier_defect", "leakage", "infrastructure")` 供 pipeline 过滤。

### 1.2 Pipeline 分流

`agentforge/gepa/pipeline.py` 的 `run()` 在 reflection 之后、pattern mining 之前插入分区逻辑：

```
reflections = await reflection.analyze_failures(trajectories)
agent_reflections = [r for r in reflections if r.category not in NON_AGENT_CATEGORIES]
defect_reflections = [r for r in reflections if r.category in NON_AGENT_CATEGORIES]

# 仅在存在非-agent 失败时写出缺陷报告；空则跳过（不写空文件）
if defect_reflections:
    write_defect_report(defect_reflections)      # data/reports/task-defects.json

# 触发门槛改成基于 agent 类数量
if len(agent_reflections) < min_failures: return skipped
patterns = await pattern_miner.mine(agent_reflections)
```

关键改动：原来 `pipeline.py:45-46` 的 `if len(reflections) < 3` 门槛，改为**基于过滤后的 agent 类数量**；非-agent 失败不计入 skill 优化的触发门槛。

### 1.3 缺陷报告

新文件 `agentforge/gepa/defect_report.py`，写 `data/reports/task-defects.json`：

```json
{
  "generated_at": "2026-08-27T12:00:00Z",
  "skill_version": "planner.v1",
  "defects": [
    {
      "task_id": "005",
      "category": "leakage",
      "root_cause": "problem.md 把 known issues 直接写给 agent 看",
      "suggested_fix": "把答案迁到 Task.md"
    }
  ]
}
```

同时 console 打印一行汇总（"3 non-agent failures → see data/reports/task-defects.json"）。报告是**给人审的产物**，也是 SP3 生成器将来要消费的原料。

---

## 2. Trajectory 终态（final_diff）

### 2.1 快照时机

`agentforge/runtime/agent.py` 的 `run()`：

- **before**：`run()` 一开始（planner 前，planner 只读不写，等价于 coder 前）快照 `code_dir` 文件树。
- **after**：self-correction 循环结束后（tester 后）再快照一次。

快照格式 `{相对路径: 文件内容}`，含 `tests/`（用于抓"agent 改测试让它通过"的 reward hack）。快照 helper 放 `agentforge/trajectory/snapshot.py`：`snapshot_tree(dir) -> dict[str, str]`（递归读文本文件，跳过 `__pycache__`/`.pytest_cache`）。

两份快照存入 state：`state["snapshot_before"]` / `state["snapshot_after"]`。

### 2.2 Recorder 算 diff

`agentforge/trajectory/recorder.py` 在 `record()` 里用 `difflib.unified_diff` 对两份快照算 diff，写入轨迹新字段：

```json
"final_diff": {
  "unified": "--- code/process.py\n+++ code/process.py\n@@ -1,3 +1,5 @@\n...",
  "changed_files": ["code/process.py", "tests/test_process.py"],
  "tests_changed": true,
  "additions": 12,
  "deletions": 3
}
```

- `unified`：全量内容 diff（存轨迹，供人 / SP3 用）
- `changed_files`：内容发生变化的相对路径列表
- `tests_changed`：任一 changed file 在 `tests/` 下
- `additions` / `deletions`：diff 行数统计

**向后兼容**：旧 `data/trajectories/*.jsonl` 无 `final_diff`；`load_trajectories` 与 reflection 一律 `.get()` 容错（缺省 `{}`）。

### 2.3 Reflection 摘要

`reflection.py` 的 `analyze()` 新增输入：**尺寸封顶的 diff 摘要**（不是全量）。构造规则：`unified` 截到 ~1500 字符，前置一行 stat（`changed: N files, +A/-D, tests_changed=T/F`）。给 reflection LLM 作为判断"改对地方没有 / 是不是在动测试"的依据。

---

## 3. 泄漏修复 / Task.md 控制面

### 3.1 控制面文件

新增控制面文件 `Task.md`，放在 task 根目录（与 `problem.md`、`eval.yaml` 平级）：

```
tasks/005-review-bad-code/
├── Task.md          # 控制面：hidden truth + 评分规则，agent 永不读
├── problem.md       # 可见面：agent 的 instruction
├── code/
├── tests/
└── eval.yaml
```

- `Task.md` 含 `## Known Issues` 段：**显式的、可枚举的** planted issue 编号列表（`1. ... 2. ... 3. ...`）。
- 只被 `scorer.py` 读。planner（只读 `problem_path`）、coder（工作目录是 `code_dir`）、tester（只跑 pytest）都不读它。

### 3.2 迁移 4 个 review 任务

| task | 当前 problem.md | 迁移后 |
|---|---|---|
| 005-review-bad-code | 含 3 条答案清单 | problem.md 删清单，Task.md 写 3 条具体 issue |
| 023-review-classes | 含类别提示 | problem.md 只留指令，Task.md 枚举 code/ 里实际 planted 的 issue |
| 024-review-security | 含类别提示 | 同上 |
| 025-review-coupling | 含类别提示 | 同上 |

实现时对 023/024/025：以 `code/` 里的真实 planted bug 为准，把 Task.md 写成确定的编号列表（使 `total_issues` 可计算）。其余 21 个非-review 任务**不建** Task.md。

### 3.3 loader + scorer

- `agentforge/task_loader.py`：`Task` 新增 `spec_path: str | None`（Task.md 不存在则为 None）。
- `agentforge/evaluation/scorer.py` 的 review 分支：`known_issues` 改从 Task.md 读；`total_issues` 改为解析 Task.md `## Known Issues` 里编号条目的数量，替换写死的 `3`。Task.md 缺失时报错（不再静默回退到 `problem.md`）。

### 3.4 已知边界（诚实声明）

控制面分离在 SP1 是**"不主动暴露"而非沙箱**：`run_shell`（`tools.py:97`）无沙箱，agent 理论上可用 `../` 或绝对路径读到 task 根目录。真正的隔离（mount/镜像层面不放进 agent 环境）是 **SP4（Docker/environment）** 的职责。SP1 的目标是：默认路径下答案不再进 prompt，且评分逻辑不再依赖可见面。

---

## 4. 数据模型变更

`agentforge/types.py`：

- `Task` 增加 `spec_path: str | None`。
- `Trajectory` 增加 `final_diff: dict`（默认 `{}`）。
- `Reflection.category` 不变（仍是 `str`），新增常量元组 `NON_AGENT_CATEGORIES`。

## 5. 文件级变更清单

| 文件 | 变更 |
|---|---|
| `agentforge/types.py` | `Task.spec_path`、`Trajectory.final_diff`、`NON_AGENT_CATEGORIES` |
| `agentforge/gepa/reflection.py` | 8 类 prompt；`analyze()` 吃 diff 摘要 |
| `agentforge/gepa/pipeline.py` | 分区 + 门槛改 agent 类 + 写缺陷报告 |
| `agentforge/gepa/defect_report.py` | **新增** 缺陷报告写入 |
| `agentforge/trajectory/snapshot.py` | **新增** `snapshot_tree()` |
| `agentforge/trajectory/recorder.py` | 算并写 `final_diff` |
| `agentforge/runtime/agent.py` | before/after 快照入 state |
| `agentforge/task_loader.py` | 解析 `Task.spec_path` |
| `agentforge/evaluation/scorer.py` | review 从 Task.md 读 known_issues / total_issues |
| `tasks/005,023,024,025-review-*` | 拆出 Task.md，problem.md 删答案 |
| `tests/` | 新增/更新见下 |

## 6. 测试

- `tests/test_scorer.py` — review 从 Task.md 读 known_issues；total_issues 由条目数解析；Task.md 缺失报错。
- `tests/test_recorder.py` — `final_diff` 存在、含对 tests/ 的改动时 `tests_changed=true`。
- `tests/test_reflection.py` — 8 类都能解析。
- `tests/test_gepa_e2e.py` — 非-agent reflection 不进 pattern mining、缺陷报告被写出、触发门槛只看 agent 类。
- `tests/test_task_loader.py` — `spec_path` 在有无 Task.md 时分别正确。

## 7. Out of Scope（留给后续子项目）

- SP2：`world.yaml` 世界知识 artifact。
- SP3：任务生成器。
- SP4：环境/格式富化，含真正的沙箱隔离、服务、multi-turn、世界终态 verifier。
