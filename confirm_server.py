"""
WebSocket 实时确认服务器
配合前端 Web UI 实现实时确认对话框
"""
import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, Optional

import websockets
from websockets.server import WebSocketServerProtocol

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ConfirmationServer:
    """WebSocket 确认服务器"""
    
    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.clients: Dict[str, WebSocketServerProtocol] = {}
        self.pending_confirmations: Dict[str, asyncio.Future] = {}
        self.server = None
    
    async def register(self, websocket: WebSocketServerProtocol):
        """注册客户端连接"""
        client_id = f"client_{id(websocket)}"
        self.clients[client_id] = websocket
        logger.info(f"客户端 {client_id} 已连接，当前连接数：{len(self.clients)}")
    
    async def unregister(self, websocket: WebSocketServerProtocol):
        """注销客户端连接"""
        client_id = f"client_{id(websocket)}"
        if client_id in self.clients:
            del self.clients[client_id]
            logger.info(f"客户端 {client_id} 已断开，当前连接数：{len(self.clients)}")
    
    async def send_confirmation_request(self, call_info: dict) -> dict:
        """发送确认请求到所有客户端"""
        confirmation_id = call_info.get('confirmation_id', f"conf_{id(call_info)}")
        
        message = {
            "type": "confirmation_request",
            "data": call_info,
            "confirmation_id": confirmation_id
        }
        
        logger.info(f"发送确认请求：{confirmation_id}")
        logger.info(f"工具：{call_info.get('tool_name')}, 风险：{call_info.get('risk_level')}")
        
        # 创建 Future 等待响应
        loop = asyncio.get_event_loop()
        future = loop.create_future()
        self.pending_confirmations[confirmation_id] = future
        
        # 发送到所有客户端
        if not self.clients:
            logger.warning("没有客户端连接，使用默认拒绝")
            return {"action": "deny", "reason": "no_clients"}
        
        disconnected = []
        for client_id, client in self.clients.items():
            try:
                await client.send(json.dumps(message, ensure_ascii=False))
                logger.info(f"已发送到客户端 {client_id}")
            except Exception as e:
                logger.error(f"发送到客户端 {client_id} 失败：{e}")
                disconnected.append(client)
        
        # 清理断开的连接
        for client in disconnected:
            await self.unregister(client)
        
        # 等待响应（超时 300 秒）
        try:
            result = await asyncio.wait_for(future, timeout=300)
            logger.info(f"收到确认响应：{confirmation_id} - {result}")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"确认超时：{confirmation_id}")
            return {"action": "deny", "reason": "timeout"}
        finally:
            if confirmation_id in self.pending_confirmations:
                del self.pending_confirmations[confirmation_id]
    
    async def handle_message(self, websocket: WebSocketServerProtocol, message: str):
        """处理客户端消息"""
        try:
            data = json.loads(message)
            msg_type = data.get('type')
            
            if msg_type == 'confirmation_response':
                confirmation_id = data.get('confirmation_id')
                response = data.get('response')
                
                logger.info(f"收到确认响应：{confirmation_id} = {response}")
                
                # 设置 Future 结果
                if confirmation_id in self.pending_confirmations:
                    self.pending_confirmations[confirmation_id].set_result(response)
                else:
                    logger.warning(f"未找到确认 ID: {confirmation_id}")
            
            elif msg_type == 'ping':
                await websocket.send(json.dumps({"type": "pong"}))
            
            else:
                logger.warning(f"未知消息类型：{msg_type}")
        
        except json.JSONDecodeError:
            logger.error(f"无效的 JSON: {message}")
        except Exception as e:
            logger.error(f"处理消息错误：{e}")
    
    async def handler(self, websocket: WebSocketServerProtocol):
        """WebSocket 连接处理器"""
        await self.register(websocket)
        try:
            async for message in websocket:
                await self.handle_message(websocket, message)
        except websockets.exceptions.ConnectionClosed:
            logger.info("客户端连接关闭")
        finally:
            await self.unregister(websocket)
    
    async def start(self):
        """启动服务器"""
        self.server = await websockets.serve(
            self.handler,
            self.host,
            self.port,
            ping_interval=30,
            ping_timeout=10,
            # 增加最大消息大小
            max_size=10 * 1024 * 1024
        )
        logger.info(f"✅ WebSocket 确认服务器启动")
        logger.info(f"监听地址：ws://{self.host}:{self.port}")
        logger.info(f"等待客户端连接...")
        await self.server.wait_closed()
    
    def stop(self):
        """停止服务器"""
        if self.server:
            self.server.close()
            logger.info("WebSocket 服务器已停止")


# 确认回调函数（供 Permission Guard 使用）
async def create_confirmation_callback(server: ConfirmationServer):
    """创建确认回调函数"""
    
    async def confirmation_callback(call_info: dict) -> dict:
        # 生成确认 ID
        import time
        call_info['confirmation_id'] = f"conf_{int(time.time() * 1000)}"
        
        # 发送确认请求并等待响应
        result = await server.send_confirmation_request(call_info)
        return result
    
    return confirmation_callback


# 主程序
async def main():
    server = ConfirmationServer(host="0.0.0.0", port=8765)
    
    print("=" * 70)
    print("🛡️  Permission Guard - WebSocket 确认服务器")
    print("=" * 70)
    print(f"监听地址：ws://0.0.0.0:8765")
    print(f"等待客户端连接...")
    print("=" * 70)
    print("按 Ctrl+C 停止")
    print("=" * 70)
    
    try:
        await server.start()
    except KeyboardInterrupt:
        print("\n收到中断信号，正在停止...")
        server.stop()


if __name__ == '__main__':
    asyncio.run(main())
