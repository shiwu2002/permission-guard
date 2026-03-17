---
name: permission-guard
description: OpenClaw 权限控制与审计系统 - 拦截危险操作、保护系统安全、防止信息泄漏
version: 2.0.0
author: mengjinzhou
metadata:
  {
    "openclaw":
      {
        "requires": { "bins": ["python3"] },
        "install":
          [
            {
              "id": "requirements",
              "kind": "pip",
              "requirements": "./requirements.txt",
              "label": "Install Python dependencies",
            },
          ],
      },
  }
---

# Permission Guard - 权限控制与审计系统

## 🎯 核心功能

1. **系统目录保护** - 拦截对 `/etc/`, `/usr/`, `/System/` 等系统目录的操作
2. **敏感信息保护** - 防止 `.ssh/`, 密码，令牌等敏感信息泄漏
3. **危险命令拦截** - 阻止 `rm -rf /`, `curl | bash` 等危险命令
4. **实时确认系统** - WebSocket 实时推送，Web UI 图形化确认
5. **完整审计日志** - 记录所有操作，生成可读描述

## 📦 安装

```bash
cd ~/.openclaw/workspace/skills/permission-guard
pip3 install -r requirements.txt
```

## 🚀 使用

### 启动服务
```bash
./run.sh start
```

### 访问 Web UI
```
http://localhost:8080
```

### 查看状态
```bash
./run.sh status
```

## 🛡️ 防护层级

### 直接阻止（Block）
- `rm -rf /` - 删除根目录
- `curl | bash` - 远程代码执行
- `dd if=/dev/zero` - 磁盘擦除
- `sudo rm` - 权限提升删除

### 需要确认（Confirm）
- `exec` - 所有命令执行
- `write` - 写文件
- `browser` - 浏览器操作
- `message` - 发送消息

### 自动允许（Allow）
- `read` - 读取文件（系统目录除外）
- `web_search` - 网络搜索
- `session_status` - 查看状态

## 📋 常用命令

```bash
# 启动服务
./run.sh start

# 查看状态
./run.sh status

# 查看日志
./view_logs.sh recent 10

# 实时监控
./view_logs.sh watch

# 搜索日志
./view_logs.sh search clawhub

# 重启服务
./run.sh restart
```

## ⚙️ 配置

编辑 `config.json`:

```json
{
  "mode": "strict",
  "rules": {
    "exec": "confirm",
    "write": "confirm",
    "read": "allow"
  },
  "block_patterns": [
    "rm -rf /",
    "curl.*\\|.*bash"
  ]
}
```

## ⚠️ 注意事项

1. 不要关闭保护（除非完全信任环境）
2. 定期查看日志
3. 谨慎授权系统目录和敏感信息操作
4. 备份配置文件

---

项目位置：`~/.openclaw/workspace/skills/permission-guard`
Web UI: http://localhost:8080
