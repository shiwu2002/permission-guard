"""
Permission Guard - Web UI 服务器
提供权限管理界面
"""
import json
import logging
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory
from flask_cors import CORS

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.guard import get_guard, init_guard, PermissionGuard

logger = logging.getLogger(__name__)

app = Flask(__name__, 
            template_folder=Path(__file__).parent.parent / "ui" / "templates",
            static_folder=Path(__file__).parent.parent / "ui" / "static")
CORS(app)

guard: PermissionGuard = None


def init_app(config_path: str = None):
    """初始化应用"""
    global guard
    guard = init_guard(config_path)
    logger.info("Permission Guard UI initialized")


@app.route('/')
def index():
    """主页"""
    return render_template('index.html')


@app.route('/api/status')
def get_status():
    """获取状态"""
    summary = guard.get_summary()
    return jsonify({
        "status": "running",
        "mode": guard.config.get("mode", "strict"),
        "session_id": guard.session_id,
        "temp_allowed_count": len(guard.temp_allowed),
        "summary": summary
    })


@app.route('/api/logs')
def get_logs():
    """获取日志"""
    limit = request.args.get('limit', 100, type=int)
    logs = guard.get_logs(limit)
    return jsonify({
        "logs": logs,
        "total": len(logs)
    })


@app.route('/api/rules', methods=['GET'])
def get_rules():
    """获取规则"""
    return jsonify({
        "mode": guard.config.get("mode", "strict"),
        "rules": guard.config.get("rules", {}),
        "auto_confirm_patterns": guard.config.get("auto_confirm_patterns", []),
        "block_patterns": guard.config.get("block_patterns", [])
    })


@app.route('/api/rules', methods=['POST'])
def update_rules():
    """更新规则"""
    data = request.json
    
    if "mode" in data:
        guard.config["mode"] = data["mode"]
    
    if "rules" in data:
        guard.config["rules"].update(data["rules"])
    
    if "auto_confirm_patterns" in data:
        guard.config["auto_confirm_patterns"] = data["auto_confirm_patterns"]
    
    if "block_patterns" in data:
        guard.config["block_patterns"] = data["block_patterns"]
    
    # 保存配置
    config_path = guard.config_path
    if config_path:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(guard.config, f, indent=2, ensure_ascii=False)
    
    return jsonify({"status": "ok", "config": guard.config})


@app.route('/api/allow', methods=['POST'])
def temp_allow():
    """临时允许"""
    data = request.json
    tool_name = data.get("tool")
    params = data.get("params", {})
    duration = data.get("duration", 300)
    
    guard.temp_allow(tool_name, params, duration)
    
    return jsonify({
        "status": "ok",
        "message": f"Temp allowed {tool_name} for {duration}s"
    })


@app.route('/api/deny', methods=['POST'])
def temp_deny():
    """临时拒绝（从临时允许中移除）"""
    data = request.json
    tool_name = data.get("tool")
    params = data.get("params", {})
    
    temp_key = f"{tool_name}:{json.dumps(params, sort_keys=True)}"
    if temp_key in guard.temp_allowed:
        del guard.temp_allowed[temp_key]
        return jsonify({"status": "ok", "message": "Removed from temp allowed"})
    
    return jsonify({"status": "not_found", "message": "Not in temp allowed"})


@app.route('/api/confirm', methods=['POST'])
def confirm_request():
    """处理确认请求（由确认回调使用）"""
    data = request.json
    action = data.get("action")  # allow, deny
    always = data.get("always", False)
    duration = data.get("duration", 300)
    
    # 这里需要与实际的确认流程集成
    # 目前只是一个占位符
    return jsonify({
        "status": "ok",
        "action": action,
        "always": always,
        "duration": duration
    })


@app.route('/api/stats')
def get_stats():
    """获取详细统计"""
    summary = guard.get_summary()
    logs = guard.get_logs(1000)
    
    # 按时间统计
    time_stats = {}
    for log in logs:
        hour = datetime.fromtimestamp(log["timestamp"]).strftime("%Y-%m-%d %H:00")
        if hour not in time_stats:
            time_stats[hour] = {"allowed": 0, "denied": 0}
        if log["status"] in ["allowed", "confirmed"]:
            time_stats[hour]["allowed"] += 1
        elif log["status"] == "denied":
            time_stats[hour]["denied"] += 1
    
    return jsonify({
        "summary": summary,
        "time_stats": time_stats,
        "recent_logs": logs[-20:]
    })


@app.route('/static/<path:filename>')
def serve_static(filename):
    """提供静态文件"""
    return send_from_directory(app.static_folder, filename)


def run_server(host='0.0.0.0', port=8080, debug=False):
    """运行服务器"""
    app.run(host=host, port=port, debug=debug)


if __name__ == '__main__':
    init_app()
    run_server(debug=True)
