#!/bin/bash
# Permission Guard - 一键启动完整服务（含确认功能）

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 检查依赖
check_deps() {
    if [ ! -d "venv" ]; then
        echo "📦 创建虚拟环境..."
        python3 -m venv venv
    fi
    
    source venv/bin/activate
    
    if ! python3 -c "import flask" 2>/dev/null; then
        echo "⚠️  Python 依赖未安装，正在安装..."
        pip install -r requirements.txt
    fi
    
    if ! python3 -c "import websockets" 2>/dev/null; then
        echo "⚠️  安装 websockets..."
        pip install websockets
    fi
}

# 启动服务
start_all() {
    echo "🛡️  Permission Guard - 启动完整服务"
    echo "======================================"
    echo ""
    
    # 启动 WebSocket 服务器（后台）
    echo "📡 启动 WebSocket 确认服务器..."
    source venv/bin/activate
    nohup python3 confirm_server.py > logs/websocket.log 2>&1 &
    WS_PID=$!
    echo $WS_PID > logs/websocket.pid
    echo "   ✅ WebSocket 服务器已启动 (PID: $WS_PID)"
    echo "   地址：ws://localhost:8765"
    echo ""
    
    # 等待 WebSocket 服务器启动
    sleep 2
    
    # 启动 Web UI（后台）
    echo "🌐 启动 Web UI..."
    cd ui
    nohup python3 server.py > ../logs/web.log 2>&1 &
    WEB_PID=$!
    echo $WEB_PID > ../logs/web.pid
    echo "   ✅ Web UI 已启动 (PID: $WEB_PID)"
    echo "   地址：http://localhost:8080"
    echo ""
    
    # 显示状态
    echo "======================================"
    echo "✅ 所有服务已启动"
    echo "======================================"
    echo ""
    echo "📱 访问地址:"
    echo "   Web UI: http://localhost:8080"
    echo "   WebSocket: ws://localhost:8765"
    echo ""
    echo "📋 查看日志:"
    echo "   tail -f logs/websocket.log"
    echo "   tail -f logs/web.log"
    echo ""
    echo "🛑 停止服务:"
    echo "   ./run.sh stop"
    echo ""
    echo "======================================"
}

# 停止服务
stop_all() {
    echo "🛑 停止服务..."
    
    if [ -f "logs/websocket.pid" ]; then
        WS_PID=$(cat logs/websocket.pid)
        if ps -p $WS_PID > /dev/null 2>&1; then
            kill $WS_PID
            echo "   ✅ WebSocket 服务器已停止"
        fi
        rm logs/websocket.pid
    fi
    
    if [ -f "logs/web.pid" ]; then
        WEB_PID=$(cat logs/web.pid)
        if ps -p $WEB_PID > /dev/null 2>&1; then
            kill $WEB_PID
            echo "   ✅ Web UI 已停止"
        fi
        rm logs/web.pid
    fi
    
    echo "✅ 所有服务已停止"
}

# 查看状态
show_status() {
    echo "📊 服务状态"
    echo "======================================"
    
    if [ -f "logs/websocket.pid" ]; then
        WS_PID=$(cat logs/websocket.pid)
        if ps -p $WS_PID > /dev/null 2>&1; then
            echo "✅ WebSocket 服务器：运行中 (PID: $WS_PID)"
        else
            echo "❌ WebSocket 服务器：已停止"
        fi
    else
        echo "❌ WebSocket 服务器：未启动"
    fi
    
    if [ -f "logs/web.pid" ]; then
        WEB_PID=$(cat logs/web.pid)
        if ps -p $WEB_PID > /dev/null 2>&1; then
            echo "✅ Web UI: 运行中 (PID: $WEB_PID)"
        else
            echo "❌ Web UI: 已停止"
        fi
    else
        echo "❌ Web UI: 未启动"
    fi
    
    echo "======================================"
    echo ""
    echo "🌐 访问地址:"
    echo "   Web UI: http://localhost:8080"
    echo "   WebSocket: ws://localhost:8765"
}

# 主逻辑
case "${1:-start}" in
    "start"|"run")
        check_deps
        start_all
        ;;
    "stop")
        stop_all
        ;;
    "restart")
        stop_all
        sleep 1
        check_deps
        start_all
        ;;
    "status")
        show_status
        ;;
    "websocket"|"ws")
        check_deps
        source venv/bin/activate
        python3 confirm_server.py
        ;;
    "ui"|"web")
        check_deps
        source venv/bin/activate
        cd ui
        python3 server.py
        ;;
    "cli"|"confirm")
        check_deps
        source venv/bin/activate
        python3 confirm_cli.py
        ;;
    "help"|"-h"|"--help")
        cat << EOF
Permission Guard - 权限控制与确认系统

用法:
  $0 start        启动所有服务（WebSocket + Web UI）
  $0 stop         停止所有服务
  $0 restart      重启所有服务
  $0 status       查看服务状态
  $0 websocket    只启动 WebSocket 服务器（前台）
  $0 ui           只启动 Web UI（前台）
  $0 cli          使用命令行确认模式
  
示例:
  $0 start        # 启动完整服务
  $0 stop         # 停止服务
  $0 status       # 查看状态
  $0 ui           # 只启动 Web UI

访问:
  Web UI: http://localhost:8080
  WebSocket: ws://localhost:8765
EOF
        ;;
    *)
        echo "未知命令：${1:-}"
        echo "使用 '$0 help' 查看帮助"
        exit 1
        ;;
esac
