# 🚀 Permission Guard 快速入门

## 5 分钟上手指南

### 步骤 1: 安装依赖 (1 分钟)

```bash
cd ~/.openclaw/workspace/skills/permission-guard
./run.sh start
```

等待虚拟环境创建和依赖安装完成。

---

### 步骤 2: 启动 Web UI (30 秒)

```bash
./run.sh ui
```

打开浏览器访问：**http://localhost:8080**

---

### 步骤 3: 查看界面

你会看到：

```
┌─────────────────────────────────────────┐
│  🛡️ Permission Guard    ● Running     │
├─────────────────────────────────────────┤
│  📊 总览                                │
│  总调用：0    允许：0    拒绝：0       │
│                                         │
│  ⚠️ 风险等级                            │
│  严重：0    高：0    中：0    低：0    │
│                                         │
│  📋 最近操作                            │
│  暂无操作记录                           │
└─────────────────────────────────────────┘
```

---

### 步骤 4: 配置规则 (2 分钟)

#### 方式一：通过 Web UI

1. 点击"权限配置"卡片
2. 选择运行模式：
   - **严格模式**: 所有敏感操作都要确认
   - **宽松模式**: 只记录不拦截
   - **自定义规则**: 精细控制
3. 点击"保存配置"

#### 方式二：编辑配置文件

```bash
vim config.json
```

推荐配置：

```json
{
  "mode": "strict",
  "rules": {
    "exec": "confirm",
    "write": "confirm",
    "message": "confirm",
    "read": "allow",
    "web_search": "allow"
  },
  "block_patterns": [
    "rm -rf /",
    "sudo.*rm"
  ]
}
```

---

### 步骤 5: 测试拦截 (1 分钟)

#### 测试 1: 查看状态（应该自动允许）

在 OpenClaw 中：
```
查看当前会话状态
```

预期结果：
- ✅ 操作允许
- Web UI 显示一条"allowed"记录

#### 测试 2: 执行命令（应该需要确认）

在 OpenClaw 中：
```
执行命令：ls -la
```

预期结果：
- ⚠️ 触发确认
- Web UI 显示一条"pending"记录

---

## 常用命令速查

```bash
# 启动服务
./run.sh start

# 启动 Web UI
./run.sh ui

# 查看状态
./run.sh status

# 查看日志
./run.sh logs

# 临时禁用（紧急情况）
./run.sh disable

# 重新启用
./run.sh enable

# 查看帮助
./run.sh help
```

---

## API 速查

```bash
# 获取状态
curl http://localhost:8080/api/status

# 获取日志
curl http://localhost:8080/api/logs?limit=10

# 更新规则
curl -X POST http://localhost:8080/api/rules \
  -H "Content-Type: application/json" \
  -d '{"mode": "strict"}'

# 临时允许 5 分钟
curl -X POST http://localhost:8080/api/allow \
  -H "Content-Type: application/json" \
  -d '{"tool": "exec", "duration": 300}'
```

---

## 常见问题

### Q: 忘记保存配置怎么办？

A: 在 Web UI 修改规则后，记得点击"💾 保存配置"按钮。

### Q: 误操作被阻止了怎么办？

A: 两种方式：
1. 在 Web UI 点击"临时禁用"切换到宽松模式
2. 运行 `./run.sh disable`

### Q: 如何查看谁在什么时候做了什么？

A: 查看 Web UI 的"最近操作"表格，或运行：
```bash
./run.sh logs
```

### Q: 日志文件太大了怎么办？

A: 清理旧日志：
```bash
# 清空审计日志
> logs/audit.jsonl

# 重置统计
rm logs/summary.json
```

### Q: 如何集成到 OpenClaw？

A: 参考 `integration.py` 中的示例代码，设置确认回调函数。

---

## 下一步

- 📖 阅读完整文档：`USAGE.md`
- 🔧 自定义规则：编辑 `config.json`
- 🎨 定制 UI: 修改 `ui/templates/index.html`
- 🐛 遇到问题？查看 `README.md` 的故障排查部分

---

**祝你使用愉快！🛡️**
