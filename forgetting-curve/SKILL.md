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
| 遗忘阈值 | 12 | 强度低于此值自动删除技能 |
| 强化增量 | +10 | 每次使用技能增加的强度 |

## 算法

### 衰减公式（指数衰减）
```
strength(t) = initial_strength * e^(-decay_rate * days_elapsed)
```

### 遗忘判定
```python
if strength < 12:
    delete_skill()  # 自动删除
elif strength < 20:
    fold_skill()    # 折叠模式
```

### 使用强化
```python
strength = min(100, strength + REINFORCEMENT_BOOST)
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

### 3. 重置/强化技能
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

## Cron 配置

每日凌晨执行衰减：
```bash
0 0 * * * /home/reload/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory_cron.sh
```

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

## 遗忘曲线图示

```
强度
100 |████████████  ← 使用时强化
 80 |██████████
 60 |████████      ← 缓慢遗忘
 40 |██████
 20 |████          ← 折叠阈值（<20 进入折叠）
 12 |██             ← 删除阈值（<12 自动删除）
    0 |___删除______
    0  1  2  3  4  5  6  7  (天数)
```

## 与 tiered-skills-index 集成

`skills_usage_stats.py` 已改用遗忘曲线判断 hot skills：
- 强度 ≥ 20 的技能为活跃（hot）
- 强度 < 12 的技能在下次衰减时被自动删除
- 存储文件：`~/.hermes/skills/skill_memory.json`
- Hot skills 文件：`~/.hermes/.hot_skills.json`（method=forgetting-curve）

## ⚠️ 已知断链问题

`.hot_skills.json` 由 `skills_usage_stats.py` 写入，但 **`prompt_builder.py` 从不读取它**。hot skills 文件处于断链状态：

- `skills_usage_stats.py` → 写入 `.hot_skills.json` ✅
- `prompt_builder.py` → **从未读取** `.hot_skills.json` ❌

因此即使用遗忘曲线过滤了 hot skills，这些信息也不会影响系统 prompt 中的 skills 列表显示。如需完整集成，需要在 `prompt_builder.py` 中读取 `.hot_skills.json` 并对 folded 技能（强度 12-20）添加折叠标记。

手动更新：
```bash
cd ~/.hermes/hermes-agent && python3 tools/skills_usage_stats.py update
```
