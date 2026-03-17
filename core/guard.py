"""
Permission Guard - 核心权限控制模块
拦截工具调用、用户确认、操作记录
"""
import json
import logging
import os
import time
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)


class PermissionAction(Enum):
    """权限动作"""
    ALLOW = "allow"       # 允许
    DENY = "deny"         # 拒绝
    CONFIRM = "confirm"   # 需要用户确认


class RiskLevel(Enum):
    """风险等级"""
    LOW = "low"           # 低风险
    MEDIUM = "medium"     # 中风险
    HIGH = "high"         # 高风险
    CRITICAL = "critical" # 严重风险


@dataclass
class ToolCall:
    """工具调用记录"""
    tool_name: str
    params: Dict[str, Any]
    timestamp: float
    session_id: str
    status: str = "pending"  # pending, allowed, denied, confirmed
    risk_level: str = "medium"
    user_decision: Optional[str] = None
    decision_time: Optional[float] = None
    execution_time: Optional[float] = None
    result: Optional[str] = None
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PermissionRule:
    """权限规则"""
    pattern: str
    action: PermissionAction
    description: str = ""


class PermissionGuard:
    """权限守卫"""
    
    # 工具风险等级定义
    TOOL_RISK_LEVELS = {
        # 严重风险
        "exec": RiskLevel.CRITICAL,
        "nodes": RiskLevel.CRITICAL,
        
        # 高风险
        "write": RiskLevel.HIGH,
        "edit": RiskLevel.HIGH,
        "browser": RiskLevel.HIGH,
        "message": RiskLevel.HIGH,
        "sessions_spawn": RiskLevel.HIGH,
        
        # 中风险
        "read": RiskLevel.MEDIUM,
        "web_fetch": RiskLevel.MEDIUM,
        "canvas": RiskLevel.MEDIUM,
        
        # 低风险
        "web_search": RiskLevel.LOW,
        "session_status": RiskLevel.LOW,
        "sessions_list": RiskLevel.LOW,
        "feishu_app_scopes": RiskLevel.LOW,
    }
    
    # 系统目录保护（拦截系统级操作）
    SYSTEM_PATHS = [
        "/", "/etc/", "/usr/", "/System/", "/Applications/",
        "/bin/", "/sbin/", "/var/", "/Library/", "/Network/",
        "/private/", "/cores/", "/dev/", "/tmp/lock",
    ]
    
    # 用户敏感信息路径（防止信息泄漏）
    SENSITIVE_PATHS = [
        ".ssh/", ".gnupg/", "keychain/", "Credentials/",
        ".aws/", ".azure/", ".config/", "Passwords/",
        "Wallet/", "钥匙串/", "密码/", ".password",
        ".secret", ".token", ".credential",
    ]
    
    # 危险命令模式（防止系统损坏）
    DANGEROUS_COMMANDS = [
        "rm -rf /", "rm -rf ~", "rm -rf /*",
        "dd if=/dev/zero", "mkfs", "fdisk",
        "chmod 777 /", "chown -R", "curl.*|.*bash",
        "wget.*|.*bash", "sudo rm", "pkill -9",
        "kill -9 1", ":(){:|:&}", "fork bomb",
        "shutdown", "reboot", "poweroff",
        "format", "diskutil erase",
    ]
    
    # 信息泄漏命令模式
    INFO_LEAK_COMMANDS = [
        "cat.*\\.ssh/", "cat.*password", "cat.*credential",
        "grep.*password", "grep.*secret", "grep.*token",
        "find.*-name.*password", "find.*-name.*secret",
        "curl.*-d.*@", "scp.*@", "rsync.*@",
        "git push.*password", "curl.*-u.*:",
        "base64.*|.*curl", "cat.*|.*nc ",
    ]
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化权限守卫
        
        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config = self._load_config()
        self.logs_dir = Path(__file__).parent.parent / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        
        # 临时允许列表（带过期时间）
        self.temp_allowed: Dict[str, float] = {}
        
        # 回调函数
        self.confirm_callback: Optional[Callable] = None
        
        # 会话 ID
        self.session_id = f"session_{int(time.time())}"
        
        logger.info(f"PermissionGuard initialized, mode: {self.config.get('mode', 'strict')}")
    
    def _load_config(self) -> dict:
        """加载配置"""
        if self.config_path and Path(self.config_path).exists():
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        # 默认配置
        return {
            "mode": "strict",
            "rules": {
                "exec": "confirm",
                "message": "confirm",
                "browser": "confirm",
                "read": "allow",
                "write": "confirm",
                "edit": "confirm",
                "web_search": "allow",
                "web_fetch": "allow"
            },
            "auto_confirm_patterns": [],
            "block_patterns": ["rm -rf", "sudo"]
        }
    
    def _get_risk_level(self, tool_name: str, params: dict) -> RiskLevel:
        """获取工具的风险等级"""
        # 基础风险等级
        base_level = self.TOOL_RISK_LEVELS.get(tool_name, RiskLevel.MEDIUM)
        
        # 检查系统目录操作
        if self._is_system_path_operation(params):
            return RiskLevel.CRITICAL
        
        # 检查敏感信息访问
        if self._is_sensitive_path_operation(params):
            return RiskLevel.CRITICAL
        
        # 根据参数调整风险等级
        if tool_name == "exec":
            command = params.get("command", "")
            
            # 检查危险命令
            if self._is_dangerous_command(command):
                return RiskLevel.CRITICAL
            
            # 检查信息泄漏命令
            if self._is_info_leak_command(command):
                return RiskLevel.CRITICAL
            
            if any(p in command for p in ["chmod", "chown", "kill"]):
                return RiskLevel.HIGH
        
        if tool_name == "write":
            path = params.get("path", "")
            if any(p in path for p in ["/etc/", "/usr/", "/System/"]):
                return RiskLevel.CRITICAL
        
        if tool_name == "message":
            if params.get("action") == "broadcast":
                return RiskLevel.HIGH
        
        return base_level
    
    def _is_system_path_operation(self, params: dict) -> bool:
        """检查是否操作系统目录"""
        path = params.get("path", "") or params.get("command", "")
        
        for sys_path in self.SYSTEM_PATHS:
            if sys_path in path:
                # 排除工作区路径
                if ".openclaw/workspace" in path or "projects/" in path:
                    return False
                return True
        return False
    
    def _is_sensitive_path_operation(self, params: dict) -> bool:
        """检查是否访问敏感信息"""
        path = params.get("path", "") or params.get("command", "")
        
        for sensitive in self.SENSITIVE_PATHS:
            if sensitive.lower() in path.lower():
                return True
        return False
    
    def _is_dangerous_command(self, command: str) -> bool:
        """检查是否是危险命令"""
        import re
        for pattern in self.DANGEROUS_COMMANDS:
            if re.search(pattern, command, re.IGNORECASE):
                return True
        return False
    
    def _is_info_leak_command(self, command: str) -> bool:
        """检查是否会导致信息泄漏"""
        import re
        for pattern in self.INFO_LEAK_COMMANDS:
            if re.search(pattern, command, re.IGNORECASE):
                return True
        return False
    
    def _check_patterns(self, tool_name: str, params: dict) -> Optional[PermissionAction]:
        """检查模式匹配"""
        import re
        
        # 检查阻止模式
        block_patterns = self.config.get("block_patterns", [])
        command = params.get("command", "") or params.get("text", "") or params.get("path", "")
        
        for pattern in block_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                logger.warning(f"Blocked by pattern: {pattern}")
                return PermissionAction.DENY
        
        # 检查自动确认模式
        auto_patterns = self.config.get("auto_confirm_patterns", [])
        tool_call_str = f"{tool_name} {command}"
        
        for pattern in auto_patterns:
            if re.search(pattern, tool_call_str, re.IGNORECASE):
                logger.info(f"Auto-allowed by pattern: {pattern}")
                return PermissionAction.ALLOW
        
        return None
    
    def _get_rule_action(self, tool_name: str) -> PermissionAction:
        """获取工具对应的规则动作"""
        rules = self.config.get("rules", {})
        
        # 精确匹配
        if tool_name in rules:
            action = rules[tool_name]
            return PermissionAction(action)
        
        # 前缀匹配
        for rule, action in rules.items():
            if tool_name.startswith(rule):
                return PermissionAction(action)
        
        # 默认动作
        mode = self.config.get("mode", "strict")
        if mode == "permissive":
            return PermissionAction.ALLOW
        return PermissionAction.CONFIRM
    
    def check_permission(self, tool_name: str, params: dict) -> tuple[bool, str]:
        """
        检查权限
        
        Args:
            tool_name: 工具名称
            params: 工具参数
            
        Returns:
            (是否允许，原因)
        """
        # 检查临时允许
        temp_key = f"{tool_name}:{json.dumps(params, sort_keys=True)}"
        if temp_key in self.temp_allowed:
            if time.time() < self.temp_allowed[temp_key]:
                return True, "临时允许（未过期）"
            else:
                del self.temp_allowed[temp_key]
        
        # 检查模式匹配
        pattern_result = self._check_patterns(tool_name, params)
        if pattern_result == PermissionAction.DENY:
            return False, "匹配阻止模式"
        if pattern_result == PermissionAction.ALLOW:
            return True, "匹配自动确认模式"
        
        # 获取规则动作
        action = self._get_rule_action(tool_name)
        
        if action == PermissionAction.ALLOW:
            return True, "规则允许"
        elif action == PermissionAction.DENY:
            return False, "规则拒绝"
        else:  # CONFIRM
            # 需要用户确认
            return self._request_confirmation(tool_name, params)
    
    def _request_confirmation(self, tool_name: str, params: dict) -> tuple[bool, str]:
        """请求用户确认"""
        risk_level = self._get_risk_level(tool_name, params)
        
        # 记录待确认请求
        call = ToolCall(
            tool_name=tool_name,
            params=params,
            timestamp=time.time(),
            session_id=self.session_id,
            status="pending",
            risk_level=risk_level.value
        )
        
        self._log_audit(call)
        
        # 如果有确认回调，调用它
        if self.confirm_callback:
            try:
                result = self.confirm_callback(call.to_dict())
                if result.get("action") == "allow":
                    # 记录确认
                    call.status = "confirmed"
                    call.user_decision = "allow"
                    call.decision_time = time.time()
                    self._log_audit(call)
                    
                    # 如果选择"总是允许"，添加到临时允许
                    if result.get("always"):
                        duration = result.get("duration", 300)  # 默认 5 分钟
                        temp_key = f"{tool_name}:{json.dumps(params, sort_keys=True)}"
                        self.temp_allowed[temp_key] = time.time() + duration
                    
                    return True, "用户确认允许"
                else:
                    call.status = "denied"
                    call.user_decision = "deny"
                    call.decision_time = time.time()
                    self._log_audit(call)
                    return False, "用户拒绝"
            except Exception as e:
                logger.error(f"Confirmation callback error: {e}")
                return False, f"确认失败：{e}"
        
        # 没有回调时，根据模式决定
        mode = self.config.get("mode", "strict")
        if mode == "permissive":
            call.status = "allowed"
            self._log_audit(call)
            return True, "宽松模式自动允许"
        else:
            call.status = "denied"
            call.user_decision = "no_callback"
            self._log_audit(call)
            return False, "无确认回调，严格模式拒绝"
    
    def _log_audit(self, call: ToolCall):
        """记录审计日志"""
        log_file = self.logs_dir / "audit.jsonl"
        
        # 创建详细日志记录
        log_entry = call.to_dict()
        
        # 添加可读的命令/操作描述
        log_entry["operation_description"] = self._generate_operation_description(call)
        
        # 添加格式化的命令字符串
        log_entry["command_string"] = self._generate_command_string(call)
        
        with open(log_file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(log_entry, ensure_ascii=False, default=str) + '\n')
        
        # 更新统计
        self._update_summary(call)
    
    def _generate_operation_description(self, call: ToolCall) -> str:
        """生成可读的操作描述"""
        tool = call.tool_name
        params = call.params
        
        if tool == "exec":
            return f"执行命令：{params.get('command', '未知命令')}"
        elif tool == "write":
            return f"写入文件：{params.get('path', '未知路径')} ({len(str(params.get('content', '')))} 字节)"
        elif tool == "read":
            return f"读取文件：{params.get('path', '未知路径')}"
        elif tool == "edit":
            return f"编辑文件：{params.get('path', '未知路径')}"
        elif tool == "browser":
            action = params.get('action', '未知操作')
            url = params.get('url', '')
            return f"浏览器{action}: {url}" if url else f"浏览器{action}"
        elif tool == "message":
            channel = params.get('channel', '未知频道')
            msg_len = len(str(params.get('message', '')))
            return f"发送消息到 {channel} ({msg_len} 字符)"
        elif tool == "web_search":
            return f"搜索：{params.get('query', '未知查询')}"
        elif tool == "web_fetch":
            return f"抓取网页：{params.get('url', '未知 URL')}"
        elif tool == "clawhub":
            return f"ClawHub: {params.get('command', '未知命令')}"
        elif tool == "sessions_spawn":
            task = params.get('task', '未知任务')[:50]
            return f"生成子代理：{task}..."
        elif tool == "nodes":
            return f"设备操作：{params.get('action', '未知操作')}"
        else:
            return f"{tool}: {json.dumps(params, ensure_ascii=False)[:100]}"
    
    def _generate_command_string(self, call: ToolCall) -> str:
        """生成格式化的命令字符串"""
        tool = call.tool_name
        params = call.params
        
        if tool == "exec":
            return params.get('command', '')
        elif tool == "write":
            return f"write {params.get('path', '')}"
        elif tool == "read":
            return f"read {params.get('path', '')}"
        elif tool == "browser":
            return f"browser {params.get('action', '')} {params.get('url', '')}"
        elif tool == "message":
            return f"message to {params.get('channel', '')}"
        elif tool == "web_search":
            return f"search: {params.get('query', '')}"
        else:
            parts = [tool]
            for k, v in params.items():
                parts.append(f"--{k}={v}" if len(str(v)) < 50 else f"--{k}=...")
            return ' '.join(parts)
    
    def _update_summary(self, call: ToolCall):
        """更新统计信息"""
        summary_file = self.logs_dir / "summary.json"
        
        if summary_file.exists():
            with open(summary_file, 'r', encoding='utf-8') as f:
                summary = json.load(f)
        else:
            summary = {
                "total_calls": 0,
                "allowed": 0,
                "denied": 0,
                "pending": 0,
                "by_tool": {},
                "by_risk": {},
                "last_updated": None
            }
        
        summary["total_calls"] += 1
        summary["last_updated"] = time.time()
        
        # 按状态统计
        if call.status in summary:
            summary[call.status] += 1
        
        # 按工具统计
        tool = call.tool_name
        if tool not in summary["by_tool"]:
            summary["by_tool"][tool] = {"allowed": 0, "denied": 0, "pending": 0}
        if call.status in summary["by_tool"][tool]:
            summary["by_tool"][tool][call.status] += 1
        
        # 按风险等级统计
        risk = call.risk_level
        if risk not in summary["by_risk"]:
            summary["by_risk"][risk] = 0
        summary["by_risk"][risk] += 1
        
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
    
    def set_confirm_callback(self, callback: Callable):
        """设置确认回调函数"""
        self.confirm_callback = callback
    
    def temp_allow(self, tool_name: str, params: dict, duration: int = 300):
        """临时允许某个工具调用"""
        temp_key = f"{tool_name}:{json.dumps(params, sort_keys=True)}"
        self.temp_allowed[temp_key] = time.time() + duration
        logger.info(f"Temp allowed {tool_name} for {duration}s")
    
    def get_logs(self, limit: int = 100) -> List[dict]:
        """获取最近的日志"""
        log_file = self.logs_dir / "audit.jsonl"
        
        if not log_file.exists():
            return []
        
        logs = []
        with open(log_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    logs.append(json.loads(line))
        
        return logs[-limit:]
    
    def get_summary(self) -> dict:
        """获取统计信息"""
        summary_file = self.logs_dir / "summary.json"
        
        if summary_file.exists():
            with open(summary_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        
        return {
            "total_calls": 0,
            "allowed": 0,
            "denied": 0,
            "pending": 0,
            "by_tool": {},
            "by_risk": {},
            "last_updated": None
        }


# 全局实例
_guard: Optional[PermissionGuard] = None


def get_guard(config_path: Optional[str] = None) -> PermissionGuard:
    """获取全局权限守卫实例"""
    global _guard
    if _guard is None:
        _guard = PermissionGuard(config_path)
    return _guard


def init_guard(config_path: Optional[str] = None):
    """初始化全局权限守卫"""
    global _guard
    _guard = PermissionGuard(config_path)
    return _guard
