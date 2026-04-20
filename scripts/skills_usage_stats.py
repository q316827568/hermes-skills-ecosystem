#!/usr/bin/env python3
"""
Skills 使用统计和动态调整 Hot Skills 列表

基于遗忘曲线技能记忆系统：
- 使用强度判断 skills 所属层级（不再使用计数法）
- 强度 >= 遗忘阈值(5) 的技能为 hot skill
"""

import json
import os
import math
import sys
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter
import logging

logger = logging.getLogger(__name__)

# ============ 遗忘曲线配置 ============
MEMORY_FILE = Path.home() / ".hermes" / "skills" / "skill_memory.json"
SKILLS_DIR = Path.home() / ".hermes" / "skills"
INITIAL_STRENGTH = 100
DECAY_RATE = 0.15
FORGET_THRESHOLD = 5  # 强度 >= 5 为活跃

# ============ 旧配置（保留兼容） ============
STATS_DIR = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
STATS_FILE = STATS_DIR / ".skills_usage_stats.json"
HOT_SKILLS_FILE = STATS_DIR / ".hot_skills.json"

DEFAULT_HOT_SKILLS = {
    "plan", "writing-plans", "systematic-debugging", "test-driven-development",
    "claude-code", "codex", "hermes-agent",
    "markitdown", "ocr-and-documents", "nano-pdf",
    "arxiv", "deep-research",
    "hermes-webui-setup", "hermes-api-503-troubleshooting",
}

MAX_HOT_SKILLS = 20


def record_skill_usage(skill_name: str) -> None:
    """记录 skill 使用"""
    try:
        stats = _load_stats()
        today = datetime.now().strftime("%Y-%m-%d")
        
        if "daily" not in stats:
            stats["daily"] = {}
        if today not in stats["daily"]:
            stats["daily"][today] = []
        
        stats["daily"][today].append({
            "skill": skill_name,
            "time": datetime.now().isoformat(),
        })
        
        # 清理过期数据
        _cleanup_old_stats(stats)
        
        _save_stats(stats)
        logger.debug(f"Recorded skill usage: {skill_name}")
    except Exception as e:
        logger.error(f"Failed to record skill usage: {e}")


def get_usage_counts(days: int = 30) -> Counter:
    """获取最近 N 天的使用统计"""
    stats = _load_stats()
    counter = Counter()
    
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    for date, usages in stats.get("daily", {}).items():
        if date >= cutoff_date:
            for usage in usages:
                counter[usage["skill"]] += 1
    
    return counter


def _calculate_current_strength(skill_data: dict) -> float:
    """根据遗忘曲线计算当前强度"""
    strength = skill_data.get("strength", INITIAL_STRENGTH)
    last_used = skill_data.get("last_used")
    
    if not last_used:
        return strength
    
    last_time = datetime.fromisoformat(last_used)
    days_elapsed = (datetime.now() - last_time).total_seconds() / 86400
    
    # 指数衰减
    return max(0, strength * math.exp(-DECAY_RATE * days_elapsed))


def _get_all_skills_from_memory() -> dict:
    """从记忆文件获取所有技能状态"""
    if not MEMORY_FILE.exists():
        return {}
    try:
        with open(MEMORY_FILE) as f:
            data = json.load(f)
            return data.get("skills", {})
    except Exception:
        return {}


def _get_all_skills_from_disk() -> list:
    """从磁盘扫描所有 skills"""
    skills = []
    if SKILLS_DIR.exists():
        for item in SKILLS_DIR.rglob("SKILL.md"):
            rel_path = item.parent.relative_to(SKILLS_DIR)
            skill_name = str(rel_path).replace(os.sep, "/")
            if skill_name != ".":
                skills.append(skill_name)
    return sorted(skills)


def compute_hot_skills() -> set[str]:
    """根据遗忘曲线强度计算 Hot Skills（强度 >= 阈值）"""
    memory_skills = _get_all_skills_from_memory()
    disk_skills = _get_all_skills_from_disk()
    
    hot_skills = set()
    
    # 1. 记忆文件中的技能：用强度判断
    for skill_name, data in memory_skills.items():
        current_strength = _calculate_current_strength(data)
        if current_strength >= FORGET_THRESHOLD:
            hot_skills.add(skill_name)
    
    # 2. 记忆文件中没有但磁盘有的新技能：初始强度100，视为活跃
    for skill_name in disk_skills:
        if skill_name not in memory_skills:
            hot_skills.add(skill_name)
    
    # 3. 限制数量，按强度排序
    if len(hot_skills) > MAX_HOT_SKILLS:
        # 按强度排序
        def get_strength(s):
            if s in memory_skills:
                return _calculate_current_strength(memory_skills[s])
            return INITIAL_STRENGTH  # 新技能默认为100
        
        sorted_skills = sorted(hot_skills, key=get_strength, reverse=True)
        hot_skills = set(sorted_skills[:MAX_HOT_SKILLS])
    
    return hot_skills


def update_hot_skills_file() -> None:
    """更新 hot skills 配置文件"""
    hot_skills = compute_hot_skills()
    
    config = {
        "skills": list(hot_skills),
        "updated": datetime.now().isoformat(),
        "method": "forgetting-curve",
        "threshold": FORGET_THRESHOLD,
    }
    
    try:
        with open(HOT_SKILLS_FILE, "w") as f:
            json.dump(config, f, indent=2)
        logger.info(f"Updated hot skills: {len(hot_skills)} skills (by forgetting-curve)")
    except Exception as e:
        logger.error(f"Failed to update hot skills file: {e}")


def get_current_hot_skills() -> set[str]:
    """获取当前的 Hot Skills 列表"""
    try:
        if HOT_SKILLS_FILE.exists():
            with open(HOT_SKILLS_FILE) as f:
                config = json.load(f)
                return set(config.get("skills", []))
    except Exception:
        pass
    return DEFAULT_HOT_SKILLS


def _load_stats() -> dict:
    """加载使用统计"""
    try:
        if STATS_FILE.exists():
            with open(STATS_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {"daily": {}}


def _save_stats(stats: dict) -> None:
    """保存使用统计"""
    STATS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATS_FILE, "w") as f:
        json.dump(stats, f, indent=2)


def _cleanup_old_stats(stats: dict) -> None:
    """清理过期数据"""
    cutoff_date = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
    
    daily = stats.get("daily", {})
    stats["daily"] = {
        date: usages for date, usages in daily.items()
        if date >= cutoff_date
    }


def _load_hot_skills_config() -> set[str]:
    """加载基础 hot skills 配置"""
    config_file = STATS_DIR / "hot_skills_base.json"
    try:
        if config_file.exists():
            with open(config_file) as f:
                return set(json.load(f).get("skills", []))
    except Exception:
        pass
    return DEFAULT_HOT_SKILLS


# CLI 接口
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: skills_usage_stats.py <command> [args]")
        print("Commands:")
        print("  record <skill_name>  - Record skill usage")
        print("  stats                - Show usage statistics")
        print("  update               - Update hot skills file")
        print("  hot                  - Show current hot skills")
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == "record" and len(sys.argv) >= 3:
        record_skill_usage(sys.argv[2])
        print(f"Recorded: {sys.argv[2]}")
    
    elif cmd == "stats":
        counts = get_usage_counts()
        print("Skill usage (last 30 days):")
        for skill, count in counts.most_common(20):
            print(f"  {skill}: {count}")
    
    elif cmd == "update":
        update_hot_skills_file()
        print(f"Updated hot skills file: {HOT_SKILLS_FILE}")
    
    elif cmd == "hot":
        hot = get_current_hot_skills()
        print(f"Current hot skills ({len(hot)}):")
        for skill in sorted(hot):
            print(f"  {skill}")
    
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)
