# Hermes Skills 生态系统

两个互补的 skills 管理工具，基于记忆和遗忘原理实现自动化维护。

## 📁 目录结构

```
hermes-skills-ecosystem/
├── forgetting-curve/           # 遗忘曲线技能记忆
│   ├── SKILL.md               # 使用文档
│   └── scripts/
│       ├── skill_memory.py    # 核心管理脚本
│       └── skill_memory_cron.sh
├── tiered-skills-index/       # 分层索引管理
│   └── SKILL.md               # 使用文档
└── scripts/
    └── skills_usage_stats.py  # Hot Skills 动态计算
```

## 🧠 遗忘曲线技能记忆

基于艾宾浩斯遗忘曲线原理，自动管理 skills 的活跃状态。

### 核心参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| 初始强度 | 19 | 新技能默认强度（低于折叠阈值，直接进入折叠模式） |
| 衰减率 | 0.15/天 | 每天衰减约15% |
| 折叠阈值 | 20 | 强度 ≥ 20 为活跃；12 ≤ 强度 < 20 为折叠 |
| 删除阈值 | 12 | 强度 < 12 自动从磁盘删除技能 |
| 强化增量 | +10 | 每次使用技能增加的强度 |

### 状态转换

```
强度 100 (活跃) ──衰减至<20──→ 折叠(12~20) ──衰减至<12──→ 删除
    ↑                                              │
    └────────────── 每次使用 +10 ──────────────────┘
```

### 衰减公式

```
strength(t) = initial × e^(-decay_rate × days_elapsed)
```

**示例**：从强度 100 衰减到删除阈值 12，约需 14 天（不使用的情况下）。

### 使用命令

```bash
# 列出所有技能状态
python3 forgetting-curve/scripts/skill_memory.py --list

# 查看单个技能
python3 forgetting-curve/scripts/skill_memory.py --view <skill_name>

# 强化技能（使用后调用）
python3 forgetting-curve/scripts/skill_memory.py --reinforce <skill_name>

# 执行每日衰减
python3 forgetting-curve/scripts/skill_memory.py --decay

# 初始化（扫描所有 skills）
python3 forgetting-curve/scripts/skill_memory.py --init

# 只列出折叠状态的技能
python3 forgetting-curve/scripts/skill_memory.py --list-folded
```

### Cron 配置

每日凌晨自动衰减：

```bash
0 0 * * * /home/reload/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory_cron.sh
```

## 📊 分层索引管理

将 skills 索引从"完整展开"改为"分层显示"，减少约 60% tokens 占用。

### 工作原理

- **Hot Skills**：完整显示名称和描述，直接可见
- **Cold Skills**：按 category 分组，只显示数量，需要 `skills_list(category='xxx')` 展开

### 判断标准

> ⚠️ **已迁移至遗忘曲线**：Hot Skills 的判定不再使用计数法，直接使用技能的遗忘曲线强度作为判断标准。

- 强度 ≥ 20 的技能为 **活跃（Hot）**
- 强度 < 20 的技能为 **折叠（Cold）**
- 强度 < 12 的技能被自动删除

由 `skills_usage_stats.py` 的 `compute_hot_skills()` 函数自动计算。

## 🔄 两者的关系

```
遗忘曲线 (forgetting-curve)
    │
    ├── 追踪每个 skill 的强度
    ├── 每日衰减
    └── 强度决定 hot/cold 分层
            │
            ▼
tiered-skills-index
    │
    ├── Hot Skills → 完整显示
    └── Cold Skills → 按 category 折叠
```

## 📝 更新日志

### 2026-04-20
- 重构阈值体系：新增折叠状态（12~20）和删除阈值（<12）
- 折叠阈值从 5 调整为 20
- 强化增量从 +30 调整为 +10
- 新技能默认强度从 100 调整为 19（直接进入折叠模式）
- 活跃技能（hot skills）保持强度 100，非活跃技能设为 19

### 2026-04-20（早期）
- 将 Hot Skills 判断标准从「计数法」改为「遗忘曲线强度」
- `skills_usage_stats.py` 重写 `compute_hot_skills()` 函数

## 📝 维护指南

每次更新本仓库时，请同步更新以下内容：

1. **新功能**：在「更新日志」中添加条目
2. **参数变更**：更新表格中的默认值
3. **命令变更**：更新使用命令部分
4. **架构变更**：更新关系图

---

> 💡 这是 [Hermes Agent](https://github.com/q316827568/hermes-agent) 的生态系统组件。
