#!/bin/bash
# 每日技能衰减 cron 脚本

LOG_FILE="/home/reload/.hermes/logs/skill_memory.log"
cd /home/reload/.hermes

# 执行衰减
RESULT=$(/home/reload/.hermes/hermes-agent/venv/bin/python3 /home/reload/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --decay 2>&1)
echo "$RESULT" >> "$LOG_FILE"

# 检查是否有待删除技能
if echo "$RESULT" | grep -q "等待审批删除"; then
    # 提取待删除技能列表
    PENDING=$(echo "$RESULT" | grep -A 20 "等待审批删除")
    
    # 读取 skill_memory.json 获取技能描述
    SKILLS_JSON="/home/reload/.hermes/skills/skill_memory.json"
    
    # 构造飞书消息
    MESSAGE="📉 **每日技能衰减报告**

$PENDING

---
💡 **操作说明：**
• 回复 \`--approve <技能名>\` 确认删除该技能
• 回复 \`--cancel <技能名>\` 取消删除（强度恢复默认值）
• 回复 \`--pending\` 查看所有待删除技能"
    
    # 输出到 stdout，供 cron 系统捕获并发送
    echo "HERMES_NOTIFICATION=$MESSAGE"
fi
