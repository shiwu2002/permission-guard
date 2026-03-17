# Permission Guard 使用指南

## 🎯 功能概述

Permission Guard 是一个 OpenClaw 权限控制与审计系统，提供：

1. **权限拦截** - 拦截所有工具调用请求
2. **用户确认** - 敏感操作前弹窗确认
3. **操作记录** - 详细审计日志
4. **Web UI** - 可视化管理界面
5. **规则引擎** - 自定义允许/拒绝/确认规则

---

## 📦 快速开始

### 1. 安装依赖

```bash
cd ~/.openclaw/workspace/skills/permission-guard
pip3 install -r requirements.txt
```

### 2. 启动服务

```bash
# 启动 Web UI 服务
./run.sh ui

# 访问 http://localhost:8080
```

### 3. 配置规则

编辑 `config.json`:

```json
{
  "mode": "strict",  // strict | permissive | custom
  "rules": {
    "exec": "confirm",      // 命令执行需要确认
    "write": "confirm",     // 写文件需要确认
    "read": "allow"         // 读文件允许
  }
}
```

---

## 🔧 配置详解

### 运行模式

| 模式 | 说明 |
|------|------|
| `strict` | 严格模式，所有需要确认的操作都会拦截 |
| `permissive` | 宽松模式，只记录不拦截 |
| `custom` | 自定义规则模式 |

### 规则动作

| 动作 | 说明 |
|------|------|
| `allow` | 自动允许 |
| `deny` | 自动拒绝 |
| `confirm` | 需要用户确认 |

### 模式匹配

**自动确认模式** (`auto_confirm_patterns`):
```json
"auto_confirm_patterns": [
  "read.*memory",      // 读取 memory 目录自动允许
  "session_status"     // 查看状态自动允许
]
```

**阻止模式** (`block_patterns`):
```json
"block_patterns": [
  "rm -rf /",          // 禁止删除根目录
  "sudo.*rm",          // 禁止 sudo rm
  "dd if=/dev/zero"    // 禁止磁盘操作
]
```

---

## 🌐 Web UI 功能

### 主页概览

访问 `http://localhost:8080` 查看：

- **统计卡片**: 总调用数、允许/拒绝/待确认数量
- **风险等级**: 严重/高/中/低风险分布
- **工具图表**: 各工具调用频率
- **配置区域**: 修改运行模式
- **操作日志**: 最近的操作记录

### API 接口

```bash
# 获取状态
curl http://localhost:8080/api/status

# 获取日志
curl http://localhost:8080/api/logs?limit=100

# 获取规则
curl http://localhost:8080/api/rules

# 更新规则
curl -X POST http://localhost:8080/api/rules \
  -H "Content-Type: application/json" \
  -d '{"mode": "strict"}'

# 临时允许
curl -X POST http://localhost:8080/api/allow \
  -H "Content-Type: application/json" \
  -d '{"tool": "exec", "duration": 300}'
```

---

## 🔌 OpenClaw 集成

### 方式一：Python 集成

```python
from permission_guard.integration import (
    setup_permission_guard,
    create_interceptor,
    example_confirm_callback
)

# 设置权限守卫
guard = setup_permission_guard(
    confirm_callback=example_confirm_callback,
    config_path="config.json"
)

# 创建拦截器
interceptor = create_interceptor(guard)

# 包装工具函数
def my_exec(command):
    import subprocess
    return subprocess.run(command, shell=True)

wrapped_exec = interceptor.wrap_tool(my_exec, "exec")

# 现在调用会被拦截
wrapped_exec("ls -la")  # 会触发确认
```

### 方式二：自定义确认回调

```python
async def websocket_confirm_callback(call_info: dict) -> dict:
    """通过 WebSocket 推送确认请求"""
    # 1. 生成确认 ID
    confirmation_id = f"conf_{int(time.time())}"
    
    # 2. 推送到前端
    await websocket.send({
        "type": "confirmation",
        "id": confirmation_id,
        "tool": call_info["tool_name"],
        "params": call_info["params"],
        "risk": call_info["risk_level"]
    })
    
    # 3. 等待用户响应
    response = await wait_for_user_response(confirmation_id)
    
    # 4. 返回决策
    return {
        "action": response["action"],  # "allow" or "deny"
        "always": response.get("always", False),
        "duration": response.get("duration", 300)
    }

guard = setup_permission_guard(websocket_confirm_callback)
```

---

## 📊 日志管理

### 日志文件

- **审计日志**: `logs/audit.jsonl` - 详细操作记录
- **统计信息**: `logs/summary.json` - 聚合统计
- **运行日志**: `logs/permission-guard.log` - 系统日志

### 查看日志

```bash
# 查看最近 20 条操作
./run.sh logs

# 查看统计
./run.sh status

# 实时查看审计日志
tail -f logs/audit.jsonl
```

### 日志格式

```json
{
  "tool_name": "exec",
  "params": {"command": "ls -la"},
  "timestamp": 1710676800,
  "session_id": "session_1710676800",
  "status": "confirmed",
  "risk_level": "critical",
  "user_decision": "allow",
  "decision_time": 1710676805,
  "execution_time": 0.123,
  "result": "total 0..."
}
```

---

## ⚠️ 紧急操作

### 临时禁用

```bash
# 切换到宽松模式（只记录不拦截）
./run.sh disable

# 或通过 API
curl -X POST http://localhost:8080/api/rules \
  -d '{"mode": "permissive"}'
```

### 重新启用

```bash
# 切换回严格模式
./run.sh enable

# 或通过 API
curl -X POST http://localhost:8080/api/rules \
  -d '{"mode": "strict"}'
```

### 清除日志

```bash
# 清空审计日志
> logs/audit.jsonl

# 重置统计
rm logs/summary.json
```

---

## 🔐 安全建议

### 1. 默认规则

```json
{
  "exec": "confirm",          // 所有命令执行都要确认
  "write": "confirm",         // 写文件要确认
  "message": "confirm",       // 发消息要确认
  "browser": "confirm",       // 浏览器操作要确认
  "read": "allow",            // 读文件允许
  "web_search": "allow"       // 搜索允许
}
```

### 2. 危险命令阻止

```json
"block_patterns": [
  "rm -rf /",
  "rm -rf ~",
  "sudo.*rm",
  "dd if=",
  "mkfs\\.",
  "fdisk.*-y",
  ":(){:|:&}",
  "chmod 777 /"
]
```

### 3. 自动允许的安全操作

```json
"auto_confirm_patterns": [
  "read.*\\.md",              // 读取 markdown 文件
  "session_status",           // 查看状态
  "sessions_list",            // 列出会话
  "feishu_app_scopes"         // 查看权限
]
```

---

## 🛠️ 故障排查

### 问题：Web UI 无法访问

```bash
# 检查服务是否运行
lsof -i :8080

# 检查日志
tail logs/permission-guard.log

# 重启服务
./run.sh ui
```

### 问题：确认回调不触发

```python
# 检查回调是否正确设置
guard = setup_permission_guard(your_callback)
print(guard.confirm_callback)  # 应该不是 None

# 检查模式是否为 strict
print(guard.config.get("mode"))  # 应该是 "strict"
```

### 问题：日志不记录

```bash
# 检查日志目录权限
ls -la logs/

# 确保目录存在
mkdir -p logs

# 检查磁盘空间
df -h
```

---

## 📈 性能优化

### 1. 日志轮转

```python
# 在 config.json 中配置
"logging": {
  "max_size_mb": 10,
  "backup_count": 5
}
```

### 2. 自动清理

```bash
# 添加 cron 任务每天清理旧日志
0 2 * * * find ~/.openclaw/workspace/skills/permission-guard/logs -name "*.jsonl" -mtime +7 -delete
```

### 3. 异步确认

对于高频率调用，使用异步确认队列：

```python
import asyncio

confirmation_queue = asyncio.Queue()

async def process_confirmations():
    while True:
        call_info = await confirmation_queue.get()
        # 处理确认
```

---

## 🎓 最佳实践

1. **从宽松模式开始**: 先使用 `permissive` 模式观察操作模式
2. **逐步收紧规则**: 根据日志分析，逐步添加确认规则
3. **定期审查日志**: 每周审查操作日志，调整规则
4. **备份配置**: 定期备份 `config.json`
5. **测试规则**: 修改规则后先测试再应用

---

**版本**: 1.0.0  
**文档**: https://github.com/your-repo/permission-guard  
**支持**: 提交 Issue 或 PR
