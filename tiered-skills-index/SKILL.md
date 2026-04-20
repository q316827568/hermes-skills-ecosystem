---
name: tiered-skills-index
description: 分层 skills 索引管理 - 混合模式减少 70% 上下文占用，支持动态调整常用 skills
version: 1.3.0
tags: [skills, optimization, context-management, dynamic]
---

# 分层 Skills 索引管理

## 概述

此 skill 用于管理 Hermes Agent 的分层 skills 索引系统。

**核心优化：** 将 skills 索引从"完整展开"改为"分层显示"，只在 system prompt 中显示 category 级别，使用 `skills_list(category='xxx')` 按需展开。

## 优化效果

| 指标 | 优化前 | 优化后 | 节省 |
|------|--------|--------|------|
| 字符数 | ~9,600 | ~3,900 | 60% |
| tokens | ~2,400 | ~970 | 60% |

## 工作原理

### 修改的文件

`~/.hermes/hermes-agent/agent/prompt_builder.py` 中的 `build_skills_system_prompt()` 函数

### 核心变更

```python
# 优化前：显示每个 skill 的名称和描述
for name, desc in skills_by_category[category]:
    index_lines.append(f"    - {name}: {desc}")

# 优化后：只显示 category 和 skill 数量
index_lines.append(f"  {category} ({skill_count} skills): {cat_desc}")
```

### 使用方法

1. **查看所有 categories**: 自动显示在 system prompt 中
2. **展开某个 category**: `skills_list(category='productivity')` 或 `skills_list(category='mlops/training')`
3. **加载具体 skill**: `skill_view(name='znp-catalog-lookup')`

### 嵌套 Category 支持

支持多级嵌套目录结构，例如：
- `mlops/training` - 训练相关 skills
- `mlops/inference` - 推理相关 skills
- `mlops/evaluation` - 评估相关 skills

查询嵌套 category：`skills_list(category='mlops/training')`

**技术实现：** 修改 `tools/skills_tool.py` 中的 `_get_category_from_path()`:

```python
# 支持嵌套 category: mlops/training/axolotl -> "mlops/training"
if len(parts) >= 3:
    return "/".join(parts[:-2])  # 所有部分除最后两个(skill_dir, SKILL.md)
```

## 按请求次数计费的考虑

如果你的 LLM 是按请求次数计费：

| 场景 | 全量索引 | 混合模式 | 说明 |
|------|---------|---------|------|
| 使用 hot skill | 1次请求 | 1次请求 | 相同 |
| 使用 cold skill | 1次请求 | 2次请求 | 多1次 skills_list |
| 未知 skill 需搜索 | 1次请求 | 2次请求 | 多1次 skills_list |

**混合模式优势**：
- 每次请求节省 ~1,700 tokens
- 对于 hot skills（约 70% 使用场景），不增加请求次数
- Cold skill 的额外请求仅在使用时发生

**建议**：定期统计使用情况，将高频 skills 加入 HOT_SKILLS 列表。

## 混合索引模式

将 skills 分为两类：

### Hot Skills（热门）
- 常用 skill，完整显示名称和描述
- 直接可见，无需额外请求
- 当前定义：`plan`, `claude-code`, `markitdown`, `arxiv` 等 17 个

### Cold Skills（冷门）
- 按 category 分组，只显示数量
- 需要 `skills_list(category='xxx')` 展开
- 适合不常用但需要时可以发现的 skills

### 优化效果

| 模式 | Token 占用 | 请求次数 |
|------|-----------|---------|
| 全量索引 | ~2,400 | 1次 |
| 纯分类索引 | ~970 | 2次 |
| **混合模式** | **~700** | **1-2次** |

对于常用 skill，混合模式既节省 token 又不增加请求次数。

## 新增 Skills 的规范

### 目录结构规则

1. **新 skills 默认放在最外层**（顶层 category，不要嵌套）
   ```bash
   # 正确 ✅ - 新 skill 直接放在 category 下
   ~/.hermes/skills/productivity/my-new-skill/SKILL.md
   
   # 错误 ❌ - 不要放在嵌套子目录
   ~/.hermes/skills/productivity/ocr/my-new-skill/SKILL.md
   ```

2. **嵌套 category 仅用于已确认的大型分组**
   - `mlops/training` - 训练相关（6个skills）
   - `mlops/inference` - 推理相关（6个skills）
   - `mlops/models` - 模型相关（5个skills）
   - 新增嵌套目录需要明确规划，避免过度嵌套

### 添加 Hot Skill

编辑 `~/.hermes/hermes-agent/agent/prompt_builder.py`，在 `HOT_SKILLS` 集合中添加：

```python
HOT_SKILLS = {
    # ... existing skills ...
    "your-new-skill",  # 描述
}
```

### 目录结构示例
~/.hermes/skills/
├── productivity/          # 生产力相关
│   ├── znp-catalog-lookup/
│   │   └── SKILL.md
│   └── markitdown/
│       └── SKILL.md
├── mlops/                 # 机器学习运维
│   ├── training/
│   │   └── axolotl/
│   └── inference/
│       └── vllm/
└── custom/                # 自定义 skills
    └── my-skill/
        └── SKILL.md
```

### 添加新 Skill

1. 创建目录: `mkdir -p ~/.hermes/skills/<category>/<skill-name>`
2. 创建 SKILL.md 文件，包含 YAML frontmatter
3. 清除缓存: `rm ~/.hermes/.skills_prompt_snapshot.json`
4. 重启服务或等待下次对话

### SKILL.md 模板

```markdown
---
name: skill-name
description: 简短描述（会出现在索引中）
version: 1.0.0
tags: [tag1, tag2]
---

# Skill 标题

## 用途

描述这个 skill 的用途。

## 使用方法

步骤化的使用说明。

## 注意事项

- 注意点1
- 注意点2
```

## 动态调整 Hot Skills（进阶）

### 方案设计

创建定时任务，定期统计 skills 使用情况，动态调整 HOT_SKILLS 列表。

### 统计脚本

创建 `~/.hermes/skills-analytics/collect_stats.py`:

```python
#!/usr/bin/env python3
"""从会话日志中统计 skill_view 调用频率"""
import json
from pathlib import Path
from collections import Counter
import re

STATS_FILE = Path.home() / ".hermes" / "skills-analytics" / "usage_stats.json"

def extract_skill_usage():
    """从日志提取 skill 使用记录"""
    usage = Counter()
    # 匹配 skill_view(name='xxx') 模式
    # ... 实现略 ...
    return usage

def get_hot_skills(stats, threshold=5, min_days=3):
    """根据统计确定 hot skills"""
    # 使用次数 >= threshold 且至少 min_days 天有使用
    # ... 实现略 ...
    return hot_skills

def update_hot_skills_config(hot_skills):
    """更新 prompt_builder.py 中的 HOT_SKILLS"""
    # 读取文件，替换 HOT_SKILLS 集合
    # ... 实现略 ...
```

### 定时任务配置

**2026-04-20 更新：已改用遗忘曲线判断 hot skills**

```bash
# 每天凌晨 3 点统计并更新（基于遗忘曲线）
cronjob(action='create', 
        name='skills-usage-stats',
        schedule='0 3 * * *',
        prompt='运行 ~/.hermes/hermes-agent/tools/skills_usage_stats.py update')
```

**技术变更：**
- 旧逻辑：30天内使用≥3次才为 hot skill（计数法）
- 新逻辑：直接从 `~/.hermes/skills/skill_memory.json` 读取技能强度，≥5为活跃
- 文件：`~/.hermes/.hot_skills.json` 的 `method` 字段为 `"forgetting-curve"`

### 手动更新 Hot Skills

编辑 `~/.hermes/hermes-agent/agent/prompt_builder.py`:

```python
HOT_SKILLS = {
    # Core workflow
    "plan", "writing-plans", "systematic-debugging", "test-driven-development",
    # Code agents
    "claude-code", "codex", "hermes-agent",
    # File handling
    "markitdown", "ocr-and-documents", "nano-pdf",
    # Research
    "arxiv", "deep-research",
    # Devops
    "hermes-webui-setup", "hermes-api-503-troubleshooting",
    # User-specific (根据你的使用习惯调整)
    "znp-catalog-lookup", "pdf-scanned-lookup",
}
```

## 维护命令

```bash
# 清除 skills 缓存
rm ~/.hermes/.skills_prompt_snapshot.json

# 查看当前 skills 数量
find ~/.hermes/skills -name "SKILL.md" | wc -l

# 查看所有 categories
ls ~/.hermes/skills/

# ============ 遗忘曲线相关 ============
# 查看技能记忆状态
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --list

# 强化技能（使用后调用）
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --reinforce <skill_name>

# 手动执行衰减
python3 ~/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --decay

# ============ Hot Skills 相关 ============
# 手动更新 hot skills（基于遗忘曲线）
cd ~/.hermes/hermes-agent && python3 tools/skills_usage_stats.py update

# 查看当前 hot skills
cd ~/.hermes/hermes-agent && python3 tools/skills_usage_stats.py hot

# 重启服务或等待下次对话
pkill -f "hermes.*gateway"
```

## 定时任务

系统已配置定时任务，每天 00:30 自动执行：

```bash
# 查看定时任务
crontab -l

# 手动执行维护任务
~/.hermes/scripts/skills_daily_maintenance.sh

# 查看日志
cat ~/.hermes/logs/skills_maintenance.log
```

### 定时任务内容

1. 清理过期缓存（超过 24 小时）
2. 根据使用频率更新 hot skills 列表
3. 生成使用报告

## 测试

```bash
# 测试混合索引效果
cd ~/.hermes/hermes-agent && source venv/bin/activate
python3 -c "from agent.prompt_builder import build_skills_system_prompt; print(build_skills_system_prompt())"
```

## 回滚方案

如果需要恢复完整索引，修改 `prompt_builder.py`:

```python
# 找到这段代码并恢复原来的格式
for category in sorted(skills_by_category.keys()):
    cat_desc = category_descriptions.get(category, "")
    if cat_desc:
        index_lines.append(f"  {category}: {cat_desc}")
    else:
        index_lines.append(f"  {category}:")
    # 恢复：显示每个 skill
    seen = set()
    for name, desc in sorted(skills_by_category[category], key=lambda x: x[0]):
        if name in seen:
            continue
        seen.add(name)
        if desc:
            index_lines.append(f"    - {name}: {desc}")
        else:
            index_lines.append(f"    - {name}")
```

## 相关文件

- `agent/prompt_builder.py` - 索引生成逻辑
- `tools/skills_tool.py` - skills_list, skill_view 工具
- `~/.hermes/.skills_prompt_snapshot.json` - 缓存文件
