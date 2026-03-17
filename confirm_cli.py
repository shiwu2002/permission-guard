"""
简单的命令行确认回调
适用于测试和命令行环境
"""
import sys
from core.guard import PermissionGuard

def simple_confirm_callback(call_info: dict) -> dict:
    """
    简单的命令行确认
    
    在终端显示确认信息，等待用户输入
    """
    print("\n" + "=" * 70)
    print("🛡️  Permission Guard - 权限请求确认")
    print("=" * 70)
    print(f"工具：{call_info.get('tool_name')}")
    print(f"风险等级：{call_info.get('risk_level', 'unknown').upper()}")
    print(f"参数：")
    
    params = call_info.get('params', {})
    for key, value in params.items():
        print(f"  {key}: {value}")
    
    print("=" * 70)
    print("操作选项:")
    print("  [a] 允许一次 (Allow once)")
    print("  [t] 临时允许 5 分钟 (Temp allow 5 min)")
    print("  [p] 总是允许此操作 (Permanently allow)")
    print("  [d] 拒绝 (Deny)")
    print("=" * 70)
    
    while True:
        try:
            choice = input("请选择 (a/t/p/d): ").strip().lower()
            
            if choice in ['a', 'allow', '一次']:
                return {"action": "allow", "always": False}
            elif choice in ['t', 'temp', '临时']:
                return {"action": "allow", "always": False, "duration": 300}
            elif choice in ['p', 'perm', '总是']:
                return {"action": "allow", "always": True, "duration": 3600}
            elif choice in ['d', 'deny', '拒绝', 'n', 'no']:
                return {"action": "deny"}
            else:
                print("无效选择，请输入 a/t/p/d")
        except KeyboardInterrupt:
            print("\n操作取消")
            return {"action": "deny", "reason": "用户取消"}
        except EOFError:
            return {"action": "deny", "reason": "无输入"}


# 测试
if __name__ == '__main__':
    guard = PermissionGuard()
    guard.set_confirm_callback(simple_confirm_callback)
    
    # 测试确认
    print("测试 1: exec 命令")
    allowed, reason = guard.check_permission("exec", {"command": "ls -la"})
    print(f"结果：{'✅ 允许' if allowed else '❌ 拒绝'} - {reason}")
    
    print("\n测试 2: web_search")
    allowed, reason = guard.check_permission("web_search", {"query": "test"})
    print(f"结果：{'✅ 允许' if allowed else '❌ 拒绝'} - {reason}")
