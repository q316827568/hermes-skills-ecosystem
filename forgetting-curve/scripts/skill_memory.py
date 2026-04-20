#!/usr/bin/env python3
"""
技能遗忘曲线管理 - 基于艾宾浩斯遗忘曲线

核心公式: strength(t) = initial * e^(-decay_rate * days_elapsed)
"""

import json
import os
import sys
import time
import math
import shutil
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

# 核心参数
INITIAL_STRENGTH = 19       # 新技能默认强度
DECAY_RATE = 0.15           # 每天衰减率（约15%）
FOLD_THRESHOLD = 20         # 折叠阈值（强度 < 20 进入折叠模式）
DELETE_THRESHOLD = 12       # 删除阈值（强度 < 12 删除技能）
REINFORCEMENT_BOOST = 10   # 每次使用强化的增量
MEMORY_FILE = Path.home() / ".hermes" / "skills" / "skill_memory.json"
SKILLS_DIR = Path.home() / ".hermes" / "skills"


def load_memory() -> dict:
    """加载技能记忆状态"""
    if MEMORY_FILE.exists():
        with open(MEMORY_FILE, 'r') as f:
            return json.load(f)
    return {"skills": {}, "last_decay": datetime.now().isoformat()}


def save_memory(memory: dict):
    """保存技能记忆状态"""
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(MEMORY_FILE, 'w') as f:
        json.dump(memory, f, indent=2, ensure_ascii=False)


def get_skill_files() -> list:
    """获取所有 skills 目录下的技能（递归扫描所有子目录）"""
    skills = []
    if SKILLS_DIR.exists():
        for item in SKILLS_DIR.rglob("SKILL.md"):
            # 获取相对于 skills 目录的路径
            rel_path = item.parent.relative_to(SKILLS_DIR)
            # 构建技能名称（用目录路径表示，如 "creative/ascii-art"）
            skill_name = str(rel_path).replace(os.sep, "/")
            # 跳过最顶层的（如果有的话）
            if skill_name != ".":
                skills.append(skill_name)
    return sorted(skills)


def calculate_strength(last_used: str, strength: float, decay_rate: float = DECAY_RATE) -> float:
    """根据时间计算当前强度（指数衰减）"""
    if not last_used:
        return strength
    
    last_time = datetime.fromisoformat(last_used)
    days_elapsed = (datetime.now() - last_time).total_seconds() / 86400
    
    # 指数衰减: strength(t) = initial * e^(-decay_rate * t)
    new_strength = strength * math.exp(-decay_rate * days_elapsed)
    return max(0, new_strength)


def get_skill_status(memory: dict, skill_name: str) -> dict:
    """获取单个技能的状态"""
    skill_data = memory["skills"].get(skill_name, {})
    strength = skill_data.get("strength", INITIAL_STRENGTH)
    last_used = skill_data.get("last_used")
    
    current_strength = calculate_strength(last_used, strength)
    
    if current_strength < DELETE_THRESHOLD:
        status = "deleted"
    elif current_strength < FOLD_THRESHOLD:
        status = "folded"
    else:
        status = "active"
    
    return {
        "name": skill_name,
        "strength": round(current_strength, 1),
        "last_used": last_used,
        "status": status,
        "times_used": skill_data.get("times_used", 0),
        "decay_rate": DECAY_RATE,
        "fold_threshold": FOLD_THRESHOLD,
        "delete_threshold": DELETE_THRESHOLD
    }


def reinforce_skill(memory: dict, skill_name: str) -> dict:
    """强化技能（使用后调用）"""
    if skill_name not in memory["skills"]:
        memory["skills"][skill_name] = {
            "strength": INITIAL_STRENGTH,  # 新技能默认19
            "last_used": datetime.now().isoformat(),
            "times_used": 1,
            "created": datetime.now().isoformat()
        }
    else:
        data = memory["skills"][skill_name]
        # 先计算当前强度（考虑衰减）
        current = calculate_strength(data["last_used"], data["strength"])
        # 强化：min(100, 当前 + 强化量)
        new_strength = min(100, current + REINFORCEMENT_BOOST)
        memory["skills"][skill_name]["strength"] = new_strength
        memory["skills"][skill_name]["last_used"] = datetime.now().isoformat()
        memory["skills"][skill_name]["times_used"] = data.get("times_used", 0) + 1
    
    save_memory(memory)
    return get_skill_status(memory, skill_name)


def apply_decay(memory: dict) -> dict:
    """对所有技能应用衰减（不再自动删除，改为标记待审批）"""
    now = datetime.now()
    last_decay = datetime.fromisoformat(memory.get("last_decay", now.isoformat()))
    days_elapsed = (now - last_decay).total_seconds() / 86400
    
    if days_elapsed < 0.01:  # 不到15分钟不重复衰减
        return {"message": "距离上次衰减不足15分钟，跳过", "skills_updated": 0, "pending_deletion": []}
    
    updated = 0
    pending_deletion = []
    for skill_name in list(memory["skills"].keys()):
        data = memory["skills"][skill_name]
        # 计算从上次衰减到现在的衰减
        current_strength = calculate_strength(
            data.get("last_used", data.get("created", now.isoformat())),
            data.get("strength", INITIAL_STRENGTH)
        )
        # 应用额外的一天衰减（简化处理）
        extra_decay_days = min(days_elapsed, 1.0)  # 最多按1天算
        new_strength = current_strength * math.exp(-DECAY_RATE * extra_decay_days)
        memory["skills"][skill_name]["strength"] = max(0, new_strength)
        
        # 低于删除阈值：不再自动删除，改为标记为待审批删除
        if new_strength < DELETE_THRESHOLD:
            memory["skills"][skill_name]["pending_deletion"] = True
            memory["skills"][skill_name]["pending_since"] = now.isoformat()
            pending_deletion.append({
                "name": skill_name,
                "strength": round(new_strength, 1),
                "last_used": data.get("last_used"),
                "times_used": data.get("times_used", 0)
            })
            logger.info(f"标记待审批删除: {skill_name} (强度 {new_strength:.1f})")
        else:
            updated += 1
    
    memory["last_decay"] = now.isoformat()
    save_memory(memory)
    
    return {
        "message": f"衰减完成（{days_elapsed:.2f}天）",
        "skills_updated": updated,
        "pending_deletion": pending_deletion,
        "next_decay_after_hours": 24
    }


def approve_delete(memory: dict, skill_name: str) -> dict:
    """审批删除技能（用户批准后执行）"""
    if skill_name not in memory["skills"]:
        return {"success": False, "message": f"技能 {skill_name} 不在记忆中"}
    
    data = memory["skills"][skill_name]
    if not data.get("pending_deletion"):
        return {"success": False, "message": f"技能 {skill_name} 不在待删除状态"}
    
    skill_path = SKILLS_DIR / skill_name.replace("/", os.sep)
    if skill_path.exists():
        shutil.rmtree(skill_path)
        logger.info(f"已删除遗忘技能: {skill_name}")
    
    del memory["skills"][skill_name]
    save_memory(memory)
    
    return {"success": True, "message": f"已删除技能: {skill_name}"}


def cancel_deletion(memory: dict, skill_name: str) -> dict:
    """取消删除，将技能强度恢复为默认值（用户拒绝删除时调用）"""
    if skill_name not in memory["skills"]:
        return {"success": False, "message": f"技能 {skill_name} 不在记忆中"}
    
    data = memory["skills"][skill_name]
    data["strength"] = INITIAL_STRENGTH
    data["pending_deletion"] = False
    data["pending_since"] = None
    data["last_used"] = datetime.now().isoformat()
    save_memory(memory)
    
    new_status = get_skill_status(memory, skill_name)
    return {
        "success": True,
        "message": f"已取消删除，{skill_name} 强度恢复为 {new_status['strength']}",
        "new_status": new_status
    }


def list_pending_deletions(memory: dict) -> list:
    """列出所有待删除技能"""
    pending = []
    for skill_name, data in memory["skills"].items():
        if data.get("pending_deletion"):
            pending.append({
                "name": skill_name,
                "strength": round(data.get("strength", 0), 1),
                "pending_since": data.get("pending_since"),
                "times_used": data.get("times_used", 0),
                "last_used": data.get("last_used")
            })
    return pending


def init_skills(memory: dict) -> dict:
    """初始化所有 skills（扫描并添加到记忆）"""
    all_skills = get_skill_files()
    added = 0
    
    for skill_name in all_skills:
        if skill_name not in memory["skills"]:
            memory["skills"][skill_name] = {
                "strength": INITIAL_STRENGTH,  # 新技能默认19
                "last_used": None,
                "times_used": 0,
                "created": datetime.now().isoformat()
            }
            added += 1
    
    save_memory(memory)
    return {
        "message": f"初始化完成",
        "total_skills": len(all_skills),
        "newly_added": added
    }


def list_skills(memory: dict, filter_status: Optional[str] = None) -> dict:
    """列出所有技能状态"""
    all_skills = get_skill_files()
    statuses = []
    
    for skill_name in all_skills:
        status = get_skill_status(memory, skill_name)
        if filter_status is None or status["status"] == filter_status:
            statuses.append(status)
    
    # 按强度排序
    statuses.sort(key=lambda x: x["strength"], reverse=True)
    
    active = [s for s in statuses if s["status"] == "active"]
    folded = [s for s in statuses if s["status"] == "folded"]
    
    return {
        "total": len(all_skills),
        "active_count": len(active),
        "folded_count": len(folded),
        "active": active,
        "folded": folded
    }


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n用法:")
        print("  --list              列出所有技能状态")
        print("  --list-active       只列出活跃技能")
        print("  --list-forgotten    只列出已遗忘技能")
        print("  --view <name>       查看单个技能详情")
        print("  --reinforce <name>  强化技能（使用后调用）")
        print("  --decay             执行每日衰减")
        print("  --init              初始化（扫描所有skills）")
        sys.exit(1)
    
    memory = load_memory()
    cmd = sys.argv[1]
    
    if cmd == "--list":
        result = list_skills(memory)
        print(f"\n{'='*60}")
        print(f"技能记忆状态 ({result['active_count']} 活跃 / {result['folded_count']} 折叠)")
        print(f"{'='*60}")
        print(f"\n【活跃技能】(强度 >= {FOLD_THRESHOLD})")
        print("-" * 60)
        for s in result["active"]:
            print(f"  {s['strength']:5.1f}  {s['name']:<40} (使用{s['times_used']}次)")
        
        if result["folded"]:
            print(f"\n【折叠技能】({FOLD_THRESHOLD} > 强度 >= {DELETE_THRESHOLD})")
            print("-" * 60)
            for s in result["folded"]:
                print(f"  {s['strength']:5.1f}  {s['name']:<40} (使用{s['times_used']}次)")
        print()
    
    elif cmd == "--list-active":
        result = list_skills(memory, "active")
        print(f"活跃技能 ({result['active_count']}):")
        for s in result["active"]:
            print(f"  {s['strength']:5.1f}  {s['name']}")
    
    elif cmd == "--list-folded":
        result = list_skills(memory, "folded")
        print(f"折叠技能 ({result['folded_count']}):")
        for s in result["folded"]:
            print(f"  {s['strength']:5.1f}  {s['name']}")
    
    elif cmd == "--view" and len(sys.argv) >= 3:
        name = sys.argv[2]
        status = get_skill_status(memory, name)
        print(f"\n技能: {name}")
        print(f"  强度: {status['strength']}")
        print(f"  状态: {status['status']}")
        print(f"  使用次数: {status['times_used']}")
        print(f"  最后使用: {status['last_used'] or '从未使用'}")
        print(f"  衰减率: {status['decay_rate']}/天")
        print(f"  折叠阈值: {status['fold_threshold']}，删除阈值: {status['delete_threshold']}")
        # 显示状态
        if status['status'] == 'deleted':
            print(f"  ⚠️ 此技能已低于删除阈值 {DELETE_THRESHOLD}，将被删除")
        elif status['status'] == 'folded':
            print(f"  📁 此技能已折叠，低于阈值 {FOLD_THRESHOLD}")
    
    elif cmd == "--reinforce" and len(sys.argv) >= 3:
        name = sys.argv[2]
        status = reinforce_skill(memory, name)
        print(f"✅ 强化成功: {name}")
        print(f"   新强度: {status['strength']}")
        print(f"   状态: {status['status']}")
    
    elif cmd == "--decay":
        result = apply_decay(memory)
        print(f"✅ {result['message']}")
        print(f"   更新技能数: {result['skills_updated']}")
        if result['pending_deletion']:
            print(f"\n⚠️ 以下技能已遗忘，等待审批删除:")
            for s in result['pending_deletion']:
                print(f"   - {s['name']} (强度 {s['strength']}, 使用{s['times_used']}次)")
            print(f"\n审批命令:")
            print(f"   python3 ...skill_memory.py --approve <skill_name>   # 确认删除")
            print(f"   python3 ...skill_memory.py --cancel <skill_name>    # 取消删除，恢复强度")
            print(f"   python3 ...skill_memory.py --pending                # 查看待删除列表")
    
    elif cmd == "--pending":
        pending = list_pending_deletions(memory)
        if not pending:
            print("没有待删除的技能")
        else:
            print(f"\n待删除技能 ({len(pending)}):")
            for s in pending:
                print(f"  {s['name']} (强度 {s['strength']}, 待批于 {s['pending_since']}, 使用{s['times_used']}次)")
    
    elif cmd == "--approve" and len(sys.argv) >= 3:
        name = sys.argv[2]
        result = approve_delete(memory, name)
        print(f"{'✅' if result['success'] else '❌'} {result['message']}")
    
    elif cmd == "--cancel" and len(sys.argv) >= 3:
        name = sys.argv[2]
        result = cancel_deletion(memory, name)
        print(f"{'✅' if result['success'] else '❌'} {result['message']}")
    
    elif cmd == "--init":
        result = init_skills(memory)
        print(f"✅ {result['message']}")
        print(f"   总技能数: {result['total_skills']}")
        print(f"   新增: {result['newly_added']}")
    
    else:
        print(f"未知命令: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
