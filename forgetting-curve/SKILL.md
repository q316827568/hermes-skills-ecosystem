---
name: forgetting-curve
description: 遗忘曲线技能管理 - 基于艾宾浩斯遗忘曲线自动管理 skills 活跃度
---
# 遗忘曲线技能管理 (Forgetting Curve Skill Management)

## 概念

借鉴艾宾浩斯遗忘曲线原理：记忆如果不强化，会随时间指数衰减。应用于 skills 管理，实现"常用技能优先、不常用技能自动遗忘"。

## 核心参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| 初始强度 | 19 | 新技能默认强度（低于折叠阈值20，直接进入折叠模式） |
| 衰减率 | 0.15/天 | 每天衰减约15%（类似记忆遗忘） |
| 折叠阈值 | 20 | 强度 ≥ 20 为活跃；12 ≤ 强度 < 20 为折叠 |
| 删除阈值 | 12 | 强度 < 12 标记待审批删除（不再自动删除） |
| 强化增量 | +10 | 每次使用技能增加的强度 |

## 三态说明

| 状态 | 强度范围 | 说明 |
|------|---------|------|
| 活跃（active） | ≥ 20 | 正常使用，在列表中完整显示 |
| 折叠（folded） | 12~20 | 低于折叠阈值，在列表中折叠显示 |
| 待删除（pending） | < 12 | 标记待审批，等待用户确认后删除 |

## 遗忘判定与审批流程

```python
if strength < 12:
    mark_pending_deletion()  # 标记待审批，不再自动删除
elif strength < 20:
    fold_skill()             # 折叠模式
```

### 审批删除流程

当技能强度衰减至 < 12 时：
1. **不再自动删除**，改为标记 `pending_deletion = True`
2. Cron 任务通知用户，列出所有待删除技能及其用途
3. 用户决定：
   - **批准删除**：`--approve <skill_name>` → 确认删除技能目录
   - **取消删除**：`--cancel <skill_name>` → 强度恢复为默认值 19

## 算法

### 衰减公式（指数衰减）
```
strength(t) = initial_strength * e^(-decay_rate * days_elapsed)
```

### 强化公式
```
strength = min(100, current_strength + REINFORCEMENT_BOOST)
```

## 文件结构

```
forgetting-curve/
├── SKILL.md                           # 本文件
├── scripts/
│   ├── skill_memory.py               # 核心记忆管理
│   └── skill_memory_cron.sh           # 每日 cron 脚本
└── references/
    └── memory_state.json              # 技能记忆状态（自动生成）
```

## 使用方式

### 1. 查看所有技能状态
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --list
```

### 2. 查看单个技能
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --view <skill_name>
```

### 3. 强化技能（使用后调用）
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --reinforce <skill_name>
```

### 4. 初始化（扫描所有 skills 建立记忆）
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --init
```

### 5. 手动执行每日衰减
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --decay
```

### 6. 查看待删除技能列表
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --pending
```

### 7. 审批删除技能（批准后执行）
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --approve <skill_name>
```

### 8. 取消删除（恢复默认强度）
```bash
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --cancel <skill_name>
```

## Cron 配置

每日凌晨执行衰减，有待删除技能时自动通知用户：
```bash
0 0 * * * /home/reload/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory_cron.sh
```

## 遗忘曲线图示

```
强度
100 |████████████  ← 使用时强化（+10）
 80 |██████████
 60 |████████      ← 缓慢遗忘
 40 |██████
 20 |████          ← 折叠阈值（<20 进入折叠）
 12 |██             ← 删除阈值（<12 标记待审批）
    0 |___待审批____
    0  1  2  3  4  5  6  7  (天数)
```

## 与 tiered-skills-index 集成

`skills_usage_stats.py` 已改用遗忘曲线判断 hot skills：
- 强度 ≥ 20 的技能为活跃（hot）
- 强度 < 12 的技能在待审批状态
- 存储文件：`~/.hermes/skills/skill_memory.json`
- Hot skills 文件：`~/.hermes/.hot_skills.json`（method=forgetting-curve）

## 已知问题 / 调试记录

### Bug: 技能扫描只返回2个而非117个
**原因**: 初始实现用 `SKILLS_DIR.iterdir()` 只扫描一层目录，但 skills 实际是嵌套在 category 子目录下的（如 `creative/ascii-art`）。

**修复**: 使用 `SKILLS_DIR.rglob("SKILL.md")` 递归扫描所有子目录，从文件反推技能名称。

```python
# 错误 ❌
for item in SKILLS_DIR.iterdir():
    if item.is_dir() and (item / "SKILL.md").exists():
        skills.append(item.name)

# 正确 ✅
for item in SKILLS_DIR.rglob("SKILL.md"):
    rel_path = item.parent.relative_to(SKILLS_DIR)
    skill_name = str(rel_path).replace(os.sep, "/")
    if skill_name != ".":
        skills.append(skill_name)
```

### Bug: 删除操作改为审批制
**原因**: 用户要求技能删除前必须确认，防止误删重要技能。

**修复**: 低于删除阈值时标记 `pending_deletion = True`，不自动删除目录，等待用户 `--approve` 或 `--cancel`。

## ⚠️ 已知断链问题

`.hot_skills.json` 由 `skills_usage_stats.py` 写入，但 **`prompt_builder.py` 从不读取它**。hot skills 文件处于断链状态：

- `skills_usage_stats.py` → 写入 `.hot_skills.json` ✅
- `prompt_builder.py` → **从未读取** `.hot_skills.json` ❌

因此即使用遗忘曲线过滤了 hot skills，这些信息也不会影响系统 prompt 中的 skills 列表显示。如需完整集成，需要在 `prompt_builder.py` 中读取 `.hot_skills.json` 并对 folded 技能（强度 12-20）添加折叠标记。

手动更新：
```bash
cd ~/.hermes/hermes-agent && python3 tools/skills_usage_stats.py update
```
