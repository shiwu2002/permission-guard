# 🛡️ Permission Guard for OpenClaw

**OpenClaw 权限控制与审计系统** - 保护系统安全，防止信息泄漏和系统损坏

[![Version](https://img.shields.io/badge/version-2.0.0-blue.svg)](https://github.com/your-username/permission-guard)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

---

## 🎯 功能特性

- 🔒 **系统目录保护** - 拦截对 `/etc/`, `/usr/`, `/System/` 等系统目录的操作
- 🔐 **敏感信息保护** - 防止 `.ssh/`, 密码，令牌等敏感信息泄漏
- ⚠️ **危险命令拦截** - 阻止 `rm -rf /`, `curl | bash`, Fork 炸弹等
- 🛡️ **信息泄漏防护** - 检测并阻止信息泄漏命令
- ✅ **实时确认系统** - WebSocket 实时推送，Web UI 图形化确认
- 📊 **完整审计日志** - 记录所有操作，生成可读描述

---

## 📦 安装

### 方式一：通过 ClawHub（推荐）

```bash
clawhub install permission-guard
```

### 方式二：手动安装

```bash
# 1. 克隆或下载到 OpenClaw skills 目录
cd ~/.openclaw/workspace/skills
git clone https://github.com/your-username/permission-guard.git

# 2. 进入目录
cd permission-guard

# 3. 安装依赖
pip3 install -r requirements.txt

# 4. 复制配置文件
cp config.example.json config.json

# 5. 启动服务
./run.sh start

# 6. 访问 Web UI
# http://localhost:8080
```

---

## 🚀 快速开始

### 启动服务
```bash
cd ~/.openclaw/workspace/skills/permission-guard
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

### 查看日志
```bash
./view_logs.sh recent 10
```

---

## 🛡️ 防护层级

### 第一层：直接阻止（Block）
这些操作**立即被阻止**：
- `rm -rf /` - 删除根目录
- `curl | bash` - 远程代码执行
- `:(){:|:&}` - Fork 炸弹
- `dd if=/dev/zero` - 磁盘擦除

### 第二层：需要确认（Confirm）
这些操作**需要用户确认**：
- `exec` - 所有命令执行
- `write` - 写文件
- `browser` - 浏览器操作
- `message` - 发送消息

### 第三层：自动允许（Allow）
这些操作**自动允许**：
- `read` - 读取文件（系统目录除外）
- `web_search` - 网络搜索
- `session_status` - 查看状态

---

## ⚙️ 配置

### 配置文件位置
`~/.openclaw/workspace/skills/permission-guard/config.json`

### 示例配置
```json
{
  "mode": "strict",
  "rules": {
    "exec": "confirm",
    "write": "confirm",
    "read": "allow"
  },
  "auto_confirm_patterns": [
    "read.*\\.md",
    "ls ",
    "pwd"
  ],
  "block_patterns": [
    "rm -rf /",
    "curl.*\\|.*bash"
  ]
}
```

### 自定义规则

编辑 `config.json`，添加你的规则：

```json
{
  "auto_confirm_patterns": [
    "your-safe-command",
    "another-safe-command"
  ],
  "block_patterns": [
    "your-dangerous-command"
  ]
}
```

---

## 📊 Web UI 功能

- **实时监控** - WebSocket 连接状态，操作统计
- **操作日志** - 时间、工具、命令、风险等级、状态
- **模式切换** - 严格/宽松/自定义模式
- **确认对话框** - 实时弹出确认请求

---

## 🔧 常用命令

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

# 停止服务
./run.sh stop
```

---

## 📚 文档

| 文档 | 说明 |
|------|------|
| [README.md](README.md) | 项目文档 |
| [SKILL.md](SKILL.md) | Skill 元数据 |
| [QUICKSTART.md](QUICKSTART.md) | 快速入门 |
| [USAGE.md](USAGE.md) | 使用指南 |
| [SECURITY_RULES.md](SECURITY_RULES.md) | 安全规则 |
| [CHANGELOG.md](CHANGELOG.md) | 更新日志 |

---

## ⚠️ 注意事项

1. **首次安装** - 先使用宽松模式测试，确认无误后切换到严格模式
2. **定期查看日志** - 了解系统操作，调整规则
3. **备份配置** - 修改前先备份 `config.json`
4. **谨慎授权** - 特别是系统目录和敏感信息操作

---

## 🐛 故障排查

### WebSocket 未连接
```bash
# 重启服务
./run.sh restart
```

### 日志不显示
```bash
# 查看日志文件
./view_logs.sh recent 5

# 清空日志
./view_logs.sh clear
```

### 服务无法启动
```bash
# 清理端口
pkill -9 -f "python.*server.py"

# 重启服务
./run.sh restart
```

---

## 🎯 使用场景

### 场景 1: 系统目录保护
```bash
# 尝试删除系统目录
rm -rf /tmp/test

# ❌ 被阻止 - 操作系统目录
```

### 场景 2: 敏感信息保护
```bash
# 尝试读取 SSH 密钥
cat ~/.ssh/id_rsa

# ❌ 被阻止 - 访问敏感信息
```

### 场景 3: 危险命令拦截
```bash
# 尝试执行 Fork 炸弹
:(){:|:&}

# ❌ 被阻止 - 匹配阻止模式
```

---

## 🤝 贡献

欢迎提交 Issue 和 PR！

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

---

## 📄 许可证

MIT License - 详见 [LICENSE](LICENSE)

---

## 🙏 致谢

- OpenClaw Community
- 所有贡献者

---

**Made with ❤️ for OpenClaw Community**

**版本**: 2.0.0 (安全增强版)  
**更新**: 2026-03-17  
**作者**: mengjinzhou
