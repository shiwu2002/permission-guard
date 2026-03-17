"""
OpenClaw Permission Guard - 主流程集成

这个模块会拦截 OpenClaw 的所有工具调用，并通过 Permission Guard 进行权限检查。

使用方法：
1. 在 OpenClaw 启动时加载此模块
2. 所有工具调用会被自动拦截
3. 用户通过 Web UI (http://localhost:8080) 确认操作

配置：
编辑 ~/.openclaw/workspace/skills/permission-guard/config.json
"""
import asyncio
import json
import logging
import os
import time
import websockets
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Optional

# 添加项目路径
import sys
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.guard import get_guard, init_guard, PermissionGuard, ToolCall

logger = logging.getLogger(__name__)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class OpenClawPermissionMiddleware:
    """
    OpenClaw 权限中间件
    
    拦截所有工具调用，进行权限检查
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化中间件
        
        Args:
            config_path: 配置文件路径
        """
        self.config_path = config_path or (PROJECT_ROOT / "config.json")
        self.guard = init_guard(str(self.config_path))
        
        # WebSocket 连接（用于推送确认请求）
        self.websocket_clients = set()
        
        # 待确认队列
        self.pending_confirmations = {}
        
        # 确认超时（秒）
        self.confirm_timeout = 300
        
        logger.info(f"OpenClawPermissionMiddleware initialized, mode: {self.guard.config.get('mode', 'strict')}")
    
    def register_websocket(self, websocket):
        """注册 WebSocket 客户端"""
        self.websocket_clients.add(websocket)
        logger.info(f"WebSocket client connected, total: {len(self.websocket_clients)}")
    
    def unregister_websocket(self, websocket):
        """注销 WebSocket 客户端"""
        self.websocket_clients.discard(websocket)
        logger.info(f"WebSocket client disconnected, total: {len(self.websocket_clients)}")
    
    async def broadcast_confirmation(self, call_info: dict):
        """广播确认请求到所有 WebSocket 客户端"""
        if not self.websocket_clients:
            logger.warning("No WebSocket clients connected")
            return None
        
        message = {
            "type": "permission_confirmation",
            "data": call_info,
            "timestamp": time.time()
        }
        
        # 发送到所有客户端
        disconnected = set()
        for client in self.websocket_clients:
            try:
                await client.send(json.dumps(message, ensure_ascii=False))
            except Exception as e:
                logger.error(f"Failed to send to client: {e}")
                disconnected.add(client)
        
        # 清理断开的连接
        for client in disconnected:
            self.unregister_websocket(client)
    
    async def wait_for_confirmation(self, confirmation_id: str) -> Optional[dict]:
        """等待用户确认"""
        logger.info(f"Waiting for confirmation: {confirmation_id}")
        
        start_time = time.time()
        while time.time() - start_time < self.confirm_timeout:
            if confirmation_id in self.pending_confirmations:
                result = self.pending_confirmations[confirmation_id]
                del self.pending_confirmations[confirmation_id]
                return result
            
            await asyncio.sleep(0.5)
        
        logger.warning(f"Confirmation timeout: {confirmation_id}")
        return {"action": "deny", "reason": "timeout"}
    
    async def check_permission_async(self, tool_name: str, params: dict) -> tuple[bool, str]:
        """
        异步检查权限
        
        Args:
            tool_name: 工具名称
            params: 工具参数
            
        Returns:
            (是否允许，原因)
        """
        # 生成确认 ID
        confirmation_id = f"conf_{int(time.time() * 1000)}"
        
        # 获取风险等级
        risk_level = self.guard._get_risk_level(tool_name, params)
        
        # 创建调用记录
        call = ToolCall(
            tool_name=tool_name,
            params=params,
            timestamp=time.time(),
            session_id=self.guard.session_id,
            status="pending",
            risk_level=risk_level.value
        )
        
        # 检查模式匹配
        pattern_result = self.guard._check_patterns(tool_name, params)
        if pattern_result:
            if pattern_result.value == "allow":
                call.status = "allowed"
                call.user_decision = "auto"
                self.guard._log_audit(call)
                return True, "匹配自动确认模式"
            else:
                call.status = "denied"
                call.user_decision = "blocked"
                self.guard._log_audit(call)
                return False, "匹配阻止模式"
        
        # 获取规则动作
        action = self.guard._get_rule_action(tool_name)
        
        if action.value == "allow":
            call.status = "allowed"
            call.user_decision = "rule"
            self.guard._log_audit(call)
            return True, "规则允许"
        elif action.value == "deny":
            call.status = "denied"
            call.user_decision = "rule"
            self.guard._log_audit(call)
            return False, "规则拒绝"
        
        # 需要用户确认
        logger.info(f"Permission required: {tool_name} (risk: {risk_level.value})")
        
        # 广播确认请求
        call_info = call.to_dict()
        call_info["confirmation_id"] = confirmation_id
        
        await self.broadcast_confirmation(call_info)
        
        # 等待确认
        result = await self.wait_for_confirmation(confirmation_id)
        
        if result is None:
            call.status = "denied"
            call.user_decision = "timeout"
            self.guard._log_audit(call)
            return False, "确认超时"
        
        if result.get("action") == "allow":
            call.status = "confirmed"
            call.user_decision = "allow"
            call.decision_time = time.time()
            
            # 如果选择"总是允许"，添加到临时允许
            if result.get("always"):
                duration = result.get("duration", 300)
                self.guard.temp_allow(tool_name, params, duration)
            
            self.guard._log_audit(call)
            return True, "用户确认允许"
        else:
            call.status = "denied"
            call.user_decision = "deny"
            call.decision_time = time.time()
            self.guard._log_audit(call)
            return False, result.get("reason", "用户拒绝")
    
    def check_permission(self, tool_name: str, params: dict) -> tuple[bool, str]:
        """
        同步检查权限（用于非异步环境）
        
        Args:
            tool_name: 工具名称
            params: 工具参数
            
        Returns:
            (是否允许，原因)
        """
        # 在非异步环境中，使用同步方式
        return self.guard.check_permission(tool_name, params)
    
    def wrap_tool_call(self, tool_name: str, params: dict) -> tuple[bool, str, Any]:
        """
        包装工具调用
        
        Args:
            tool_name: 工具名称
            params: 工具参数
            
        Returns:
            (是否允许，原因，结果)
        """
        try:
            # 检查权限
            allowed, reason = self.check_permission(tool_name, params)
            
            if not allowed:
                logger.warning(f"🛡️  工具调用被阻止：{tool_name} - {reason}")
                return False, reason, None
            
            logger.info(f"✅ 工具调用允许：{tool_name} - {reason}")
            return True, reason, None
            
        except Exception as e:
            logger.error(f"Permission check error: {e}")
            return False, f"检查失败：{e}", None
    
    def intercept_tool(self, tool_name: str, tool_func: Callable) -> Callable:
        """
        拦截工具函数
        
        Args:
            tool_name: 工具名称
            tool_func: 原始工具函数
            
        Returns:
            包装后的函数
        """
        async def wrapped(*args, **kwargs):
            # 提取参数
            params = self._extract_params(tool_func, args, kwargs)
            
            # 检查权限
            allowed, reason = await self.check_permission_async(tool_name, params)
            
            if not allowed:
                raise PermissionError(f"🛡️  Permission denied: {tool_name} - {reason}")
            
            # 执行原始函数
            try:
                result = await tool_func(*args, **kwargs) if asyncio.iscoroutinefunction(tool_func) else tool_func(*args, **kwargs)
                return result
            except Exception as e:
                logger.error(f"Tool execution error: {e}")
                raise
        
        return wrapped
    
    def _extract_params(self, tool_func: Callable, args: tuple, kwargs: dict) -> dict:
        """提取工具参数"""
        params = dict(kwargs)
        
        if args:
            import inspect
            sig = inspect.signature(tool_func)
            param_names = list(sig.parameters.keys())
            for i, arg in enumerate(args):
                if i < len(param_names):
                    params[param_names[i]] = arg
        
        return params
    
    def get_status(self) -> dict:
        """获取状态"""
        return {
            "mode": self.guard.config.get("mode", "strict"),
            "session_id": self.guard.session_id,
            "websocket_clients": len(self.websocket_clients),
            "pending_confirmations": len(self.pending_confirmations),
            "summary": self.guard.get_summary()
        }
    
    def handle_confirmation_response(self, confirmation_id: str, response: dict):
        """处理确认响应"""
        logger.info(f"Confirmation response: {confirmation_id} - {response}")
        self.pending_confirmations[confirmation_id] = response


# 全局中间件实例
_middleware: Optional[OpenClawPermissionMiddleware] = None


def get_middleware(config_path: Optional[str] = None) -> OpenClawPermissionMiddleware:
    """获取全局中间件实例"""
    global _middleware
    if _middleware is None:
        _middleware = OpenClawPermissionMiddleware(config_path)
    return _middleware


def init_middleware(config_path: Optional[str] = None) -> OpenClawPermissionMiddleware:
    """初始化全局中间件"""
    global _middleware
    _middleware = OpenClawPermissionMiddleware(config_path)
    return _middleware


# WebSocket 处理器
async def websocket_handler(websocket, path):
    """WebSocket 连接处理器"""
    middleware = get_middleware()
    middleware.register_websocket(websocket)
    
    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                
                # 处理确认响应
                if data.get("type") == "confirmation_response":
                    confirmation_id = data.get("confirmation_id")
                    response = data.get("response")
                    
                    if confirmation_id and response:
                        middleware.handle_confirmation_response(confirmation_id, response)
                
            except json.JSONDecodeError:
                logger.error(f"Invalid JSON: {message}")
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        middleware.unregister_websocket(websocket)


async def start_websocket_server(host: str = "localhost", port: int = 8765):
    """启动 WebSocket 服务器"""
    server = await websockets.serve(websocket_handler, host, port)
    logger.info(f"WebSocket server started on ws://{host}:{port}")
    await server.wait_closed()


# 测试代码
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # 初始化中间件
    middleware = init_middleware()
    
    print("\n🛡️  Permission Guard - OpenClaw 集成测试")
    print("=" * 60)
    
    # 测试 1: 读取文件（应该自动允许）
    print("\n测试 1: read (应该自动允许)")
    allowed, reason = middleware.check_permission("read", {"path": "SOUL.md"})
    print(f"结果：{'✅' if allowed else '❌'} {reason}")
    
    # 测试 2: 执行命令（需要确认）
    print("\n测试 2: exec (需要确认)")
    allowed, reason = middleware.check_permission("exec", {"command": "ls -la"})
    print(f"结果：{'✅' if allowed else '❌'} {reason}")
    
    # 测试 3: 搜索（应该自动允许）
    print("\n测试 3: web_search (应该自动允许)")
    allowed, reason = middleware.check_permission("web_search", {"query": "test"})
    print(f"结果：{'✅' if allowed else '❌'} {reason}")
    
    # 测试 4: 写文件（需要确认）
    print("\n测试 4: write (需要确认)")
    allowed, reason = middleware.check_permission("write", {"path": "test.txt", "content": "test"})
    print(f"结果：{'✅' if allowed else '❌'} {reason}")
    
    # 测试 5: 危险命令（应该阻止）
    print("\n测试 5: exec rm -rf (应该阻止)")
    allowed, reason = middleware.check_permission("exec", {"command": "rm -rf /"})
    print(f"结果：{'✅' if allowed else '❌'} {reason}")
    
    print("\n" + "=" * 60)
    print("状态:", middleware.get_status())
