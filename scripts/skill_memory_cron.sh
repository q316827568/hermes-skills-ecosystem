#!/bin/bash
# 每日技能衰减 cron 脚本

cd /home/reload/.hermes
/home/reload/.hermes/hermes-agent/venv/bin/python3 /home/reload/.hermes/skills/productivity/forgetting-curve/scripts/skill_memory.py --decay >> /home/reload/.hermes/logs/skill_memory.log 2>&1
