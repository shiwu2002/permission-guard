#!/bin/bash
# Permission Guard - 增强日志查看

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 彩色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 查看最近的日志
view_logs() {
    local limit=${1:-10}
    local file="logs/audit.jsonl"
    
    if [ ! -f "$file" ]; then
        echo -e "${YELLOW}日志文件不存在${NC}"
        exit 1
    fi
    
    echo -e "${CYAN}======================================================================${NC}"
    echo -e "${CYAN}🛡️  Permission Guard - 最近${limit}条操作记录${NC}"
    echo -e "${CYAN}======================================================================${NC}"
    echo ""
    
    # 使用 Python 格式化输出
    source venv/bin/activate
    python3 << EOF
import json

with open('$file', 'r', encoding='utf-8') as f:
    lines = f.readlines()

logs = [json.loads(line) for line in lines[-$limit:]]

for i, log in enumerate(reversed(logs), 1):
    timestamp = log.get('timestamp', 0)
    from datetime import datetime
    dt = datetime.fromtimestamp(timestamp)
    time_str = dt.strftime('%H:%M:%S')
    
    tool = log.get('tool_name', 'unknown')
    operation = log.get('operation_description', 'N/A')
    command = log.get('command_string', '')
    status = log.get('status', 'unknown')
    risk = log.get('risk_level', 'unknown')
    decision = log.get('user_decision', '-')
    
    # 状态颜色
    if status == 'confirmed' or status == 'allowed':
        status_color = '${GREEN}'
    elif status == 'denied' or status == 'blocked':
        status_color = '${RED}'
    else:
        status_color = '${YELLOW}'
    
    # 风险颜色
    if risk == 'critical':
        risk_color = '${RED}'
    elif risk == 'high':
        risk_color = '${YELLOW}'
    else:
        risk_color = '${GREEN}'
    
    print(f"${CYAN}#{i}${NC} [{time_str}] ${BLUE}{tool}${NC}")
    print(f"   操作：{operation}")
    if command and len(command) < 100:
        print(f"   命令：{command}")
    print(f"   状态：${status_color}{status}${NC} | 风险：${risk_color}{risk}${NC} | 决策：{decision}")
    print()
EOF
}

# 查看统计
view_stats() {
    local file="logs/summary.json"
    
    if [ ! -f "$file" ]; then
        echo -e "${YELLOW}统计文件不存在${NC}"
        exit 1
    fi
    
    echo -e "${CYAN}======================================================================${NC}"
    echo -e "${CYAN}📊 Permission Guard - 统计信息${NC}"
    echo -e "${CYAN}======================================================================${NC}"
    echo ""
    
    source venv/bin/activate
    python3 << EOF
import json

with open('$file', 'r', encoding='utf-8') as f:
    stats = json.load(f)

print(f"总调用：${stats.get('total_calls', 0)}")
print(f"允许：${GREEN}${stats.get('allowed', 0)}${NC}")
print(f"拒绝：${RED}${stats.get('denied', 0)}${NC}")
print(f"待确认：${YELLOW}${stats.get('pending', 0)}${NC}")
print()

print("按工具统计:")
by_tool = stats.get('by_tool', {})
for tool, counts in sorted(by_tool.items(), key=lambda x: x[1].get('allowed', 0) + x[1].get('denied', 0), reverse=True)[:10]:
    total = counts.get('allowed', 0) + counts.get('denied', 0) + counts.get('pending', 0)
    print(f"  {tool}: {total} (允许:{counts.get('allowed', 0)}, 拒绝:{counts.get('denied', 0)}, 待确认:{counts.get('pending', 0)})")
print()

print("按风险等级统计:")
by_risk = stats.get('by_risk', {})
for risk in ['critical', 'high', 'medium', 'low']:
    count = by_risk.get(risk, 0)
    if risk == 'critical':
        color = '${RED}'
    elif risk == 'high':
        color = '${YELLOW}'
    else:
        color = '${GREEN}'
    print(f"  {color}{risk}${NC}: {count}")
EOF
}

# 实时监控
watch_logs() {
    local file="logs/audit.jsonl"
    
    echo -e "${CYAN}======================================================================${NC}"
    echo -e "${CYAN}👁️  Permission Guard - 实时监控日志${NC}"
    echo -e "${CYAN}======================================================================${NC}"
    echo -e "${YELLOW}按 Ctrl+C 停止${NC}"
    echo ""
    
    if [ ! -f "$file" ]; then
        touch "$file"
    fi
    
    tail -f "$file" | while read line; do
        source venv/bin/activate
        python3 << EOF
import json
import sys
from datetime import datetime

try:
    log = json.loads('$line')
    timestamp = log.get('timestamp', 0)
    dt = datetime.fromtimestamp(timestamp)
    time_str = dt.strftime('%H:%M:%S')
    
    tool = log.get('tool_name', 'unknown')
    operation = log.get('operation_description', 'N/A')
    status = log.get('status', 'unknown')
    risk = log.get('risk_level', 'unknown')
    
    if status in ['confirmed', 'allowed']:
        status_icon = '✅'
    elif status in ['denied', 'blocked']:
        status_icon = '❌'
    else:
        status_icon = '⏳'
    
    print(f"[{time_str}] {status_icon} {tool}: {operation} ({risk})")
except Exception as e:
    pass
EOF
    done
}

# 搜索日志
search_logs() {
    local keyword="$1"
    
    if [ -z "$keyword" ]; then
        echo -e "${YELLOW}请提供搜索关键字${NC}"
        echo "用法：$0 search <关键字>"
        exit 1
    fi
    
    local file="logs/audit.jsonl"
    
    if [ ! -f "$file" ]; then
        echo -e "${YELLOW}日志文件不存在${NC}"
        exit 1
    fi
    
    echo -e "${CYAN}======================================================================${NC}"
    echo -e "${CYAN}🔍 搜索日志：${keyword}${NC}"
    echo -e "${CYAN}======================================================================${NC}"
    echo ""
    
    source venv/bin/activate
    python3 << EOF
import json

with open('$file', 'r', encoding='utf-8') as f:
    lines = f.readlines()

matched = []
for line in lines:
    try:
        log = json.loads(line)
        text = json.dumps(log, ensure_ascii=False)
        if '$keyword' in text.lower():
            matched.append(log)
    except:
        pass

if not matched:
    print("未找到匹配的记录")
else:
    print(f"找到 {len(matched)} 条匹配记录:\n")
    for log in matched[-20:]:  # 最多显示 20 条
        operation = log.get('operation_description', 'N/A')
        status = log.get('status', 'unknown')
        print(f"  [{log.get('tool_name')}] {operation} - {status}")
EOF
}

# 主逻辑
case "${1:-recent}" in
    "recent"|"logs")
        view_logs ${2:-10}
        ;;
    "stats"|"status")
        view_stats
        ;;
    "watch"|"realtime")
        watch_logs
        ;;
    "search")
        search_logs "$2"
        ;;
    "clear")
        echo -n "" > logs/audit.jsonl
        echo -e "${GREEN}✅ 日志已清空${NC}"
        ;;
    "help"|"-h"|"--help")
        cat << EOF
Permission Guard - 日志查看工具

用法:
  $0 [command] [options]

命令:
  recent [n]     查看最近 n 条日志 (默认 10)
  stats          查看统计信息
  watch          实时监控日志
  search <key>   搜索日志
  clear          清空日志
  help           显示帮助

示例:
  $0 recent 20   # 查看最近 20 条日志
  $0 stats       # 查看统计
  $0 watch       # 实时监控
  $0 search clawhub  # 搜索包含 clawhub 的日志
EOF
        ;;
    *)
        echo -e "${YELLOW}未知命令：${1:-}${NC}"
        echo "使用 '$0 help' 查看帮助"
        exit 1
        ;;
esac
