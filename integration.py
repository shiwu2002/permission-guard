"""
Permission Guard - OpenClaw 集成模块

使用方法：
1. 在 OpenClaw 启动时加载此模块
2. 所有工具调用会被拦截并请求确认
3. 用户通过 Web UI 或回调确认

示例：
```python
from permission_guard.integration import setup_permission_guard

# 设置确认回调（例如通过 WebSocket 推送给用户）
def confirm_callback(call_info):
    # 显示确认对话框
    # 返回 {"action": "allow", "always": False} 或 {"action": "deny"}
    pass

guard = setup_permission_guard(confirm_callback)
```
"""
import json
import logging
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional

# 导入核心模块
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.guard import get_guard, PermissionGuard, ToolCall, PermissionAction

logger = logging.getLogger(__name__)


class OpenClawPermissionInterceptor:
    """OpenClaw 工具调用拦截器"""
    
    def __init__(self, guard: PermissionGuard, confirm_callback: Optional[Callable] = None):
        """
        初始化拦截器
        
        Args:
            guard: 权限守卫实例
            confirm_callback: 确认回调函数，接收 call_info 字典，返回决策
        """
        self.guard = guard
        self.confirm_callback = confirm_callback
        
        if confirm_callback:
            self.guard.set_confirm_callback(self._handle_confirmation)
        
        logger.info("OpenClawPermissionInterceptor initialized")
    
    def _handle_confirmation(self, call_info: dict) -> dict:
        """处理确认请求"""
        if not self.confirm_callback:
            return {"action": "deny", "reason": "no_callback"}
        
        try:
            result = self.confirm_callback(call_info)
            return result
        except Exception as e:
            logger.error(f"Confirmation error: {e}")
            return {"action": "deny", "reason": str(e)}
    
    def intercept_tool_call(self, tool_name: str, params: dict) -> tuple[bool, str]:
        """
        拦截工具调用
        
        Args:
            tool_name: 工具名称
            params: 工具参数
            
        Returns:
            (是否允许，原因)
        """
        return self.guard.check_permission(tool_name, params)
    
    def wrap_tool(self, tool_func: Callable, tool_name: str) -> Callable:
        """
        包装工具函数，添加权限检查
        
        Args:
            tool_func: 原始工具函数
            tool_name: 工具名称
            
        Returns:
            包装后的函数
        """
        def wrapped(*args, **kwargs):
            # 提取参数
            params = {}
            if args:
                # 如果有位置参数，尝试映射到参数名
                import inspect
                sig = inspect.signature(tool_func)
                param_names = list(sig.parameters.keys())
                for i, arg in enumerate(args):
                    if i < len(param_names):
                        params[param_names[i]] = arg
            
            # 合并关键字参数
            params.update(kwargs)
            
            # 检查权限
            allowed, reason = self.intercept_tool_call(tool_name, params)
            
            if not allowed:
                logger.warning(f"Tool call blocked: {tool_name} - {reason}")
                raise PermissionError(f"Permission denied: {tool_name} - {reason}")
            
            logger.info(f"Tool call allowed: {tool_name} - {reason}")
            
            # 记录执行时间
            start_time = time.time()
            try:
                result = tool_func(*args, **kwargs)
                execution_time = time.time() - start_time
                
                # 记录成功执行
                self._log_execution(tool_name, params, "success", execution_time, str(result)[:500])
                return result
            except Exception as e:
                execution_time = time.time() - start_time
                self._log_execution(tool_name, params, "error", execution_time, str(e))
                raise
        
        return wrapped
    
    def _log_execution(self, tool_name: str, params: dict, status: str, 
                       execution_time: float, result: str):
        """记录执行日志"""
        # 这里可以添加到审计日志
        pass


def setup_permission_guard(confirm_callback: Optional[Callable] = None,
                           config_path: Optional[str] = None) -> PermissionGuard:
    """
    设置权限守卫
    
    Args:
        confirm_callback: 确认回调函数
        config_path: 配置文件路径
        
    Returns:
        权限守卫实例
    """
    guard = get_guard(config_path)
    
    if confirm_callback:
        guard.set_confirm_callback(confirm_callback)
    
    logger.info(f"Permission guard setup complete, mode: {guard.config.get('mode', 'strict')}")
    return guard


def create_interceptor(guard: PermissionGuard, 
                       confirm_callback: Optional[Callable] = None) -> OpenClawPermissionInterceptor:
    """
    创建拦截器
    
    Args:
        guard: 权限守卫实例
        confirm_callback: 确认回调函数
        
    Returns:
        拦截器实例
    """
    return OpenClawPermissionInterceptor(guard, confirm_callback)


# 示例：确认回调实现
def example_confirm_callback(call_info: dict) -> dict:
    """
    示例确认回调 - 实际使用时需要替换为真正的用户交互
    
    Args:
        call_info: 调用信息字典
            {
                "tool_name": "exec",
                "params": {"command": "ls -la"},
                "timestamp": 1234567890,
                "session_id": "session_xxx",
                "risk_level": "critical"
            }
    
    Returns:
        决策字典
            {"action": "allow", "always": False, "duration": 300}
            或
            {"action": "deny"}
    """
    print("\n" + "="*60)
    print("⚠️  权限请求确认")
    print("="*60)
    print(f"工具：{call_info.get('tool_name')}")
    print(f"风险等级：{call_info.get('risk_level')}")
    print(f"参数：{json.dumps(call_info.get('params', {}), indent=2)}")
    print("="*60)
    
    # 在实际应用中，这里应该：
    # 1. 通过 WebSocket 推送给前端
    # 2. 显示确认对话框
    # 3. 等待用户响应
    
    # 示例：自动允许低风险操作
    if call_info.get('risk_level') in ['low']:
        print("✅ 自动允许（低风险）")
        return {"action": "allow"}
    
    # 示例：自动拒绝严重风险操作
    if call_info.get('risk_level') == 'critical':
        print("❌ 自动拒绝（严重风险）")
        return {"action": "deny"}
    
    # 其他情况需要用户确认
    print("需要用户确认...")
    # 实际应用中这里会等待用户输入
    # response = wait_for_user_confirmation()
    # return response
    
    # 示例默认：拒绝
    return {"action": "deny", "reason": "requires_user_confirmation"}


# WebSocket 确认处理器（用于与前端交互）
class WebSocketConfirmHandler:
    """WebSocket 确认处理器"""
    
    def __init__(self, websocket):
        self.websocket = websocket
        self.pending_confirmations = {}
    
    async def send_confirmation_request(self, call_info: dict) -> dict:
        """发送确认请求到前端"""
        confirmation_id = f"conf_{int(time.time() * 1000)}"
        call_info['confirmation_id'] = confirmation_id
        
        # 发送到前端
        await self.websocket.send_json({
            "type": "permission_confirmation",
            "data": call_info
        })
        
        # 等待响应（这里需要实际的等待逻辑）
        # response = await self.wait_for_response(confirmation_id)
        # return response
        
        return {"action": "deny", "reason": "timeout"}
    
    async def handle_response(self, confirmation_id: str, response: dict):
        """处理前端响应"""
        if confirmation_id in self.pending_confirmations:
            self.pending_confirmations[confirmation_id].set_result(response)
            del self.pending_confirmations[confirmation_id]


if __name__ == '__main__':
    # 测试
    logging.basicConfig(level=logging.INFO)
    
    guard = setup_permission_guard(example_confirm_callback)
    
    # 测试权限检查
    print("\n测试 1: exec 命令")
    allowed, reason = guard.check_permission("exec", {"command": "ls -la"})
    print(f"结果：{allowed}, {reason}")
    
    print("\n测试 2: web_search")
    allowed, reason = guard.check_permission("web_search", {"query": "test"})
    print(f"结果：{allowed}, {reason}")
