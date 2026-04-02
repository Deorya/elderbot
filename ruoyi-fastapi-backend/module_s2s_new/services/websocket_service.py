# module_s2s_new/services/websocket_service.py
import asyncio
import gzip
import struct
import json
import websockets
from typing import Dict, Any, Optional, List
from fastapi import WebSocket
from utils.log_util import logger
from ..utils.message_handler import MessageHandler
from ..utils.command_handler import CommandHandler
from ..utils.config import config
import uuid
import time
from module_s2s_new.utils.protocol_utils import ProtocolUtils
from module_s2s_new.utils.message_handler import MessageHandler


class ConnectionManager:
    def __init__(self):
        # 存储设备连接，key为连接ID
        self.connections: Dict[str, Dict[str, Any]] = {}
        # 存储AI服务连接，key为连接ID
        self.ai_connections: Dict[str, Any] = {}
        # 连接锁
        self.connection_locks: Dict[str, asyncio.Lock] = {}
        # AI连接接收任务
        self.ai_receive_tasks: Dict[str, asyncio.Task] = {}
        # 清理任务
        self._cleanup_task: Optional[asyncio.Task] = None
        # 连接统计
        self.connection_stats: Dict[str, Any] = {
            "total_connections": 0,
            "total_disconnections": 0,
            "failed_connections": 0,
            "app_id_usage": {},  # 按app_id统计使用量
        }
        
        print("ConnectionManager初始化完成")
    
    async def _start_auto_cleanup(self):
        """启动自动清理任务（内部方法）"""
        if self._cleanup_task and not self._cleanup_task.done():
            return
        
        async def cleanup_loop():
            while True:
                try:
                    await asyncio.sleep(config.CONNECTION_CONFIG.get("connection_cleanup_interval", 60))
                    await self._cleanup_idle_connections()
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    print(f"清理循环出错: {e}")
                    await asyncio.sleep(10)  # 出错后等待10秒
        
        self._cleanup_task = asyncio.create_task(cleanup_loop())
        print("启动连接自动清理任务")

    async def _cleanup_idle_connections(self):
        """清理空闲连接"""
        idle_timeout = config.CONNECTION_CONFIG.get("idle_timeout_seconds", 600)
        current_time = time.time()
        connections_to_cleanup = []
        
        for connection_id, conn_info in self.connections.items():
            if not conn_info.get("connected", False):
                continue
            
            last_activity = conn_info.get("last_activity_time", 0)
            if current_time - last_activity > idle_timeout:
                connections_to_cleanup.append((connection_id, conn_info))
        
        if connections_to_cleanup:
            print(f"发现 {len(connections_to_cleanup)} 个空闲连接需要清理")
        
        for connection_id, conn_info in connections_to_cleanup:
            device_id = conn_info.get("device_id", "unknown")
            last_activity = conn_info.get("last_activity_time", 0)
            idle_duration = current_time - last_activity
            reason = f"空闲超时 ({int(idle_duration)}秒未活动)"
            
            print(f"清理空闲连接: connection_id={connection_id}, device_id={device_id}, {reason}")
            
            try:
                # 发送153事件通知设备
                await self.send_session_failed_event(
                    connection_id, 
                    f"连接空闲超时，已自动断开"
                )
                
                # 断开连接
                await self.disconnect_device(connection_id, send_event=False, reason=reason)
            except Exception as e:
                print(f"清理空闲连接 {connection_id} 失败: {e}")

    async def stop_auto_cleanup(self):
        """停止自动清理任务"""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None

    def _generate_connection_id(self, device_id: str) -> str:
        """生成唯一的连接ID"""
        timestamp = int(time.time() * 1000)
        return f"{device_id}_{uuid.uuid4().hex[:8]}"

    async def get_or_create_ai_connection(self, connection_id: str, ai_config: Optional[Dict] = None) -> Any:
        """获取或创建AI连接（基于连接ID）"""
        if connection_id not in self.connection_locks:
            self.connection_locks[connection_id] = asyncio.Lock()
        
        async with self.connection_locks[connection_id]:
            # 获取连接信息
            conn_info = self.connections.get(connection_id)
            if not conn_info or not conn_info.get("connected"):
                raise Exception(f"连接 {connection_id} 不存在或已断开")
            
            # 检查是否已有AI连接
            if connection_id in self.ai_connections:
                conn = self.ai_connections[connection_id]
                try:
                    if hasattr(conn, 'state'):
                        from websockets.protocol import State
                        if conn.state != State.CLOSED and conn.state != State.CLOSING:
                            # 更新活动时间
                            if conn_info:
                                conn_info["last_activity_time"] = time.time()
                            return conn
                except:
                    pass
                
                # 清理旧连接
                await self._cleanup_ai_connection(connection_id)
            
            # 如果没有提供AI配置，使用默认的负载均衡策略
            if ai_config is None:
                ai_config = config.get_ai_config_by_load()
                if ai_config is None:
                    # 检查是否所有配置都达到上限
                    error_msg = self._check_all_configs_limit()
                    raise Exception(f"所有AI配置都已达到连接上限: {error_msg}")
            
            # 验证AI配置
            if not config.validate_ai_config(ai_config):
                raise Exception("AI配置无效")
            
            # 检查连接数限制
            app_id = ai_config["app_id"]
            current_count = self.get_connections_count_by_app_id(app_id)
            max_connections = ai_config.get("max_connections", config.CONNECTION_CONFIG["default_max_connections"])
            
            if current_count >= max_connections:
                # 更新连接统计
                self.connection_stats["failed_connections"] += 1
                raise Exception(f"AI配置 {app_id} 已达到最大连接数限制: {current_count}/{max_connections}")
            
            print(f"为连接 {connection_id} 创建新的AI连接，使用配置: {ai_config.get('id', 'unknown')}")
            
            try:
                # 准备AI连接头信息
                ai_headers = {
                    "X-Api-App-ID": ai_config["app_id"],
                    "X-Api-Access-Key": ai_config["access_key"],
                    "X-Api-Resource-Id": ai_config["resource_id"],
                    "X-Api-App-Key": ai_config["app_key"],
                    "X-Api-Connect-Id": str(uuid.uuid4()),
                }
                
                # 创建AI连接
                conn = await websockets.connect(
                    ai_config.get("websocket_url", "wss://openspeech.bytedance.com/api/v3/realtime/dialogue"),
                    additional_headers=ai_headers,
                    ping_interval=30,
                    ping_timeout=10,
                    max_size=10 * 1024 * 1024  # 10MB最大消息大小
                )
                
                # 存储连接
                self.ai_connections[connection_id] = conn
                
                # 更新连接信息
                if conn_info:
                    conn_info.update({
                        "ai_config_id": ai_config.get("id"),
                        "ai_app_id": ai_config["app_id"],
                        "ai_app_id_hash": config.hash_app_id(ai_config["app_id"]),
                        "ai_connected": True,
                        "ai_connection_time": time.time(),
                        "last_activity_time": time.time(),
                        "messages_sent": 0,
                        "messages_received": 0,
                        "bytes_sent": 0,
                        "bytes_received": 0,
                    })
                
                # 更新统计
                self._update_app_id_statistics(app_id, 1)
                
                # 启动接收任务
                self.ai_receive_tasks[connection_id] = asyncio.create_task(
                    self._ai_receive_loop(connection_id, conn)
                )
                
                print(f"AI连接创建成功: connection_id={connection_id}, app_id={app_id}")
                return conn
                
            except Exception as e:
                print(f"创建AI连接失败: {e}")
                # 清理可能已创建的连接
                if connection_id in self.ai_connections:
                    del self.ai_connections[connection_id]
                raise
    
    def _check_all_configs_limit(self) -> str:
        """检查所有配置是否都达到上限"""
        limits = []
        for ai_config in config.AI_CONFIGS:
            app_id = ai_config["app_id"]
            current = self.get_connections_count_by_app_id(app_id)
            max_limit = ai_config.get("max_connections", config.CONNECTION_CONFIG["default_max_connections"])
            limits.append(f"{app_id}: {current}/{max_limit}")
        return "; ".join(limits)

    def _update_app_id_statistics(self, app_id: str, delta: int):
        """更新app_id使用统计"""
        if app_id not in self.connection_stats["app_id_usage"]:
            self.connection_stats["app_id_usage"][app_id] = {
                "current_connections": 0,
                "total_connections": 0,
                "failed_connections": 0,
            }
        
        stats = self.connection_stats["app_id_usage"][app_id]
        stats["current_connections"] += delta
        if delta > 0:
            stats["total_connections"] += 1
        elif delta < 0:
            stats["failed_connections"] += 1
    
    def get_connections_count_by_app_id(self, app_id: str) -> int:
        """获取指定app_id的当前连接数"""
        count = 0
        for conn_info in self.connections.values():
            if conn_info.get("ai_app_id") == app_id and conn_info.get("connected"):
                count += 1
        return count
    
    def get_connections_by_app_id(self, app_id: str) -> List[Dict]:
        """获取指定app_id的所有连接信息"""
        connections = []
        for conn_id, conn_info in self.connections.items():
            if conn_info.get("ai_app_id") == app_id:
                connections.append({
                    "connection_id": conn_id,
                    "device_id": conn_info.get("device_id"),
                    "connected": conn_info.get("connected", False),
                    "created_at": conn_info.get("created_at"),
                    "last_activity": conn_info.get("last_activity_time"),
                })
        return connections

    async def send_session_failed_event(self, connection_id: str, reason: str = "管理员强制结束"):
        """
        向设备发送153会话失败事件
        """
        conn = self.connections.get(connection_id)
        if not conn:
            print(f"连接 {connection_id} 不存在")
            return False
        
        # 检查连接是否还连接着
        if not conn.get("connected", False):
            print(f"连接 {connection_id} 已断开，跳过发送153事件")
            return False
        
        # 检查是否正在断开中
        if conn.get("disconnecting", False):
            print(f"连接 {connection_id} 正在断开中，跳过发送153事件")
            return False
        
        try:
            # 生成153事件消息
            event_message = self._generate_session_failed_message(
                connection_id, 
                reason
            )
            
            # 发送给设备
            await self.send_to_device(connection_id, event_message)
            print(f"已向连接 {connection_id} 发送153会话失败事件")
            return True
            
        except Exception as e:
            print(f"发送会话失败事件出错: {e}")
            import traceback
            print(f"详细错误: {traceback.format_exc()}")
            return False
    
    def _generate_session_failed_message(self, connection_id: str, error_msg: str):
        """
        生成153会话失败事件的消息
        
        根据协议，153事件格式：
        - header (4字节)
        - 事件码 (4字节, 153 = 0x99)
        - session_id长度 (4字节) + session_id (变长)
        - payload长度 (4字节) + payload (JSON格式)
        """
        # 获取连接信息
        conn = self.connections.get(connection_id)
        session_id = conn.get("session_id", "")
        device_id = conn.get("device_id", "unknown")
        
        # 如果没有session_id，生成一个默认的
        if not session_id:
            session_id = f"session_{device_id}"
            conn["session_id"] = session_id
        
        # 构建payload
        payload = {
            "error": error_msg,
            "reason": "session_failed",
            "device_id": device_id,
            "timestamp": time.time()
        }
        
        # 1. 生成协议头 (4字节)
        # protocol_version(4 bits) + header_size(4 bits)
        protocol_version = 0b0001  # v1
        header_size = 0b0001      # 1个header大小 (4字节)
        byte1 = (protocol_version << 4) | header_size  # 0x11
        
        # message_type(4 bits) + message_type_specific_flags(4 bits)
        message_type = 0b1001     # SERVER_FULL_RESPONSE
        message_type_specific_flags = 0b0100  # MSG_WITH_EVENT
        byte2 = (message_type << 4) | message_type_specific_flags  # 0x94
        
        # serialization_method(4 bits) + message_compression(4 bits)
        serial_method = 0b0001    # JSON
        compression_type = 0b0001 # GZIP
        byte3 = (serial_method << 4) | compression_type  # 0x11
        
        # reserved (8 bits)
        byte4 = 0x00
        
        header = bytes([byte1, byte2, byte3, byte4])
        
        # 2. 事件码 (4字节) - 153
        event_code = 153
        event_bytes = struct.pack('>I', event_code)
        
        # 3. session_id (4字节长度 + 变长数据)
        session_id_bytes = session_id.encode('utf-8')
        session_id_len_bytes = struct.pack('>I', len(session_id_bytes))
        
        # 4. payload (JSON压缩)
        payload_json = json.dumps(payload, ensure_ascii=False)
        payload_bytes = gzip.compress(payload_json.encode('utf-8'))
        payload_len_bytes = struct.pack('>I', len(payload_bytes))
        
        # 5. 组合完整消息
        full_message = (
            header +           # 4字节
            event_bytes +      # 4字节
            session_id_len_bytes +  # 4字节
            session_id_bytes +      # 变长
            payload_len_bytes +     # 4字节
            payload_bytes           # 变长
        )
        
        print(f"生成153事件消息: 事件码={event_code}, session_id={session_id}, "
              f"error_msg={error_msg}, 消息长度={len(full_message)}")
        
        return full_message

    async def _ai_receive_loop(self, connection_id: str, ai_websocket: Any):
        """AI连接接收循环"""
        print(f"启动AI接收循环: connection_id={connection_id}")
        
        try:
            while True:
                # 检查设备是否还连接
                conn = self.connections.get(connection_id)
                if not conn or not conn.get("connected"):
                    print(f"连接 {connection_id} 已断开，停止AI接收循环")
                    break
                
                # 接收AI响应
                try:
                    ai_response = await asyncio.wait_for(
                        ai_websocket.recv(),
                        timeout=60.0
                    )
                    
                    # 更新活动时间和统计
                    if conn:
                        conn["last_activity_time"] = time.time()
                        conn["messages_received"] = conn.get("messages_received", 0) + 1
                        conn["bytes_received"] = conn.get("bytes_received", 0) + len(ai_response)
                    
                    # 直接转发给设备
                    await self.send_to_device(connection_id, ai_response)
                    
                except asyncio.TimeoutError:
                    # 发送ping保持连接
                    try:
                        if hasattr(ai_websocket, 'ping'):
                            await ai_websocket.ping()
                    except:
                        break
                except (websockets.ConnectionClosed, websockets.ConnectionClosedOK, 
                        websockets.ConnectionClosedError) as e:
                    print(f"AI连接已关闭: connection_id={connection_id}")
                    break
                except Exception as e:
                    print(f"接收AI响应出错: {e}")
                    await asyncio.sleep(1)
                    
        except Exception as e:
            print(f"AI接收循环异常: {e}")
        finally:
            # 清理AI连接
            await self._cleanup_ai_connection(connection_id)
            print(f"AI接收循环结束: connection_id={connection_id}")
    
    async def _cleanup_ai_connection(self, connection_id: str):
        """清理AI连接"""
        # 取消接收任务
        if connection_id in self.ai_receive_tasks:
            task = self.ai_receive_tasks[connection_id]
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass
            self.ai_receive_tasks.pop(connection_id, None)
        
        # 关闭连接并更新统计
        if connection_id in self.ai_connections:
            conn = self.ai_connections[connection_id]
            # 获取app_id用于更新统计
            conn_info = self.connections.get(connection_id)
            app_id = conn_info.get("ai_app_id") if conn_info else None
            
            try:
                await conn.close()
            except:
                pass
            finally:
                del self.ai_connections[connection_id]
                # 更新统计
                if app_id:
                    self._update_app_id_statistics(app_id, -1)
        
        # 更新状态
        conn = self.connections.get(connection_id)
        if conn:
            conn["ai_connected"] = False
            conn["ai_disconnect_time"] = time.time()
    
    async def connect_device(self, websocket: WebSocket, device_id: str, initial_ai_config: Optional[Dict] = None) -> str:
        """连接设备，返回连接ID"""
        connection_id = self._generate_connection_id(device_id)
        current_time = time.time()
        
        # 创建连接记录
        self.connections[connection_id] = {
            "device_id": device_id,
            "websocket": websocket,
            "connected": True,
            "created_at": current_time,
            "last_activity_time": current_time,
            "session_id": None,
            "mode": None,
            "ai_config_id": None,
            "ai_app_id": None,
            "ai_app_id_hash": None,
            "ai_connected": False,
            "ai_connection_time": None,
            "messages_sent": 0,
            "messages_received": 0,
            "bytes_sent": 0,
            "bytes_received": 0,
        }
        
        # 更新统计
        self.connection_stats["total_connections"] += 1
        
        print(f"设备连接建立: connection_id={connection_id}, device_id={device_id}")
        
        # 如果提供了初始AI配置，立即尝试连接
        if initial_ai_config:
            try:
                await self.get_or_create_ai_connection(connection_id, initial_ai_config)
            except Exception as e:
                print(f"初始AI连接失败: {e}")
                # 发送153事件通知设备
                await self.send_session_failed_event(
                    connection_id,
                    f"AI服务连接失败: {str(e)}"
                )
        
        return connection_id
    
    async def send_to_device(self, connection_id: str, message: bytes):
        """发送消息给设备"""
        conn = self.connections.get(connection_id)
        if not conn or not conn.get("connected", False):
            print(f"设备连接 {connection_id} 未连接或已断开")
            return
        
        # 检查是否正在断开中
        if conn.get("disconnecting", False):
            print(f"连接 {connection_id} 正在断开中，跳过发送")
            return
        
        try:
            # 更新活动时间
            conn["last_activity_time"] = time.time()

            # 处理并记录特定消息码（事件码150、550、559）
            try:
                # 直接调用日志方法，不需要返回值
                command_code= MessageHandler.parse_message_code(message)

                #print(f"发送消息到设备: connection_id={connection_id}, 消息码={command_code}")

                if command_code == 150:
                    await MessageHandler.process_event_150_and_update_dialog_id(message,conn["device_id"])
                elif command_code == 550:
                    self._handle_event_550(connection_id, message)
                elif command_code == 559:
                    await self._handle_event_559(connection_id, message)
                elif command_code is not None:
                    pass
                    
            except Exception as e:
                print(f"处理发送消息失败: {e}")
            
            await conn["websocket"].send_bytes(message)
            #print(f"消息已发送给设备: connection_id={connection_id}, 长度: {len(message)}")
        except Exception as e:
            print(f"发送消息到设备 {connection_id} 失败: {e}")
            # 标记连接为断开
            conn["connected"] = False
            # 不再调用disconnect_device，避免循环调用

    def _handle_event_550(self, connection_id: str, message: bytes):
        """
        处理事件码550，累积content内容
        """
        conn = self.connections.get(connection_id)
        if not conn:
            return
        
        # 解析550事件内容
        event_data = MessageHandler.parse_event_550_content(message)
        if not event_data or "content" not in event_data:
            return
        
        content = event_data["content"]
        question_id = event_data.get("question_id", "")
        reply_id = event_data.get("reply_id", "")
        
        # 确保accumulated_content字段存在
        if "accumulated_content" not in conn:
            conn["accumulated_content"] = ""
        
        # 将内容追加到累积文本中
        conn["accumulated_content"] += content
        
        # 记录日志
        # print(f"📥 累积550内容: connection_id={connection_id}, "
        #       f"question_id={question_id[:8]}..., reply_id={reply_id[:8]}..., "
        #       f"content片段: '{content[:50]}...', 累积长度: {len(conn['accumulated_content'])}")
        
        # 记录完整事件日志
        #MessageHandler.log_event_550(message, connection_id)
    
    async def _handle_event_559(self, connection_id: str, message: bytes):
        """
        处理事件码559，处理累积的content并重置
        """
        conn = self.connections.get(connection_id)
        if not conn:
            return
        
        # 解析559事件信息
        event_data = MessageHandler.parse_event_559_info(message)
        if not event_data:
            return
        
        question_id = event_data.get("question_id", "")
        reply_id = event_data.get("reply_id", "")
        
        # 获取累积的文本内容
        accumulated_content = conn.get("accumulated_content", "")
        
        # 记录日志
        print(f"🎬 处理559事件: connection_id={connection_id}, "
              f"question_id={question_id[:8]}..., reply_id={reply_id[:8]}..., "
              f"累积文本长度: {len(accumulated_content)}")
        
        # 记录事件日志
        MessageHandler.log_event_559(message, connection_id)
        # 如果您想记录559，可以创建一个新的log_event_559函数
        
        # 处理累积的文本
        if accumulated_content:
            # 使用CommandHandler处理文本
            is_command, function_id = await CommandHandler.process_accumulated_text(accumulated_content)
            
            if is_command and function_id:
                print(f"✅ 识别到命令，准备发送750事件: function_id={function_id}")
                
                # 获取session_id
                session_id = conn.get("session_id", "")
                if not session_id:
                    # 如果没有session_id，使用设备ID作为默认
                    session_id = f"session_{conn.get('device_id', 'unknown')}"
                    conn["session_id"] = session_id
                
                # 生成并发送750事件
                event_750_message = MessageHandler.generate_event_750_message(session_id, function_id)
                
                if event_750_message:
                    # 立即发送给设备
                    await self.send_to_device(connection_id, event_750_message)
                    print(f"📤 已发送750事件: function_id={function_id}")
            
            # 重置累积内容
            conn["accumulated_content"] = ""
            print(f"🔄 重置累积内容，connection_id={connection_id}")
        else:
            print(f"ℹ️ 无累积内容可处理，connection_id={connection_id}")


    async def forward_to_ai(self, connection_id: str, message: bytes):
        """
        【正式模式】转发消息到AI服务
        """
        conn = self.connections.get(connection_id)
        if not conn or not conn.get("connected"):
            return
        
        # 1. 更新统计
        conn["last_activity_time"] = time.time()
        conn["messages_sent"] = conn.get("messages_sent", 0) + 1
        conn["bytes_sent"] = conn.get("bytes_sent", 0) + len(message)
        
        try:
            # 2. 获取或创建AI连接 (懒加载：有数据发时才连接AI)
            # 这里会自动处理鉴权、连接池满等情况
            ai_websocket = await self.get_or_create_ai_connection(connection_id)
            
            # 3. 透明转发给AI
            # 无论是 JSON (握手/文本) 还是 Binary (音频)，直接甩给 AI
            await ai_websocket.send(message)
            
            # print(f"已转发到AI: {len(message)} bytes")

        except Exception as e:
            print(f"转发AI失败: {e}")
            # 如果AI连接断了，清理状态以便下次重连
            await self._cleanup_ai_connection(connection_id)
            
            # 可选：告诉设备AI挂了
            # await self.send_session_failed_event(connection_id, f"AI Error: {str(e)}")

    # async def forward_to_ai(self, connection_id: str, message: bytes):
    #     """
    #     【调试模式 - Echo Loopback】
    #     不连接AI，直接将收到的数据修改协议头后，原样发回给设备。
    #     用于验证网络通路和二进制流传输稳定性。
    #     """
    #     conn = self.connections.get(connection_id)
    #     if not conn or not conn.get("connected"):
    #         return
        
    #     # 1. 更新心跳/统计
    #     conn["last_activity_time"] = time.time()
    #     conn["messages_sent"] = conn.get("messages_sent", 0) + 1
        
    #     try:
    #         # 2. 【关键】修改协议头，伪装成服务端响应
    #         # 客户端发送的是 0x1? (JSON Request) 或 0x2? (Audio Request)
    #         # 我们需要改成 0x9? (JSON Response) 或 0xB? (Audio Response)
    #         # 否则客户端收到回包会认为是"UNKNOWN"类型
            
    #         if len(message) >= 4:
    #             header = bytearray(message[:4])
    #             msg_type = (header[1] & 0xF0) >> 4
                
    #             # 如果是 Audio Request (0x2)，改成 Server Audio Response (0xB)
    #             if msg_type == 0x2:
    #                 header[1] = (0xB << 4) | (header[1] & 0x0F)
    #                 new_message = bytes(header) + message[4:]
    #                 # print(f"Echo Audio: {len(message)} bytes")
    #                 await self.send_to_device(connection_id, new_message)
                    
    #             # 如果是 JSON Request (0x1)，改成 Server Full Response (0x9)
    #             elif msg_type == 0x1:
    #                 header[1] = (0x9 << 4) | (header[1] & 0x0F)
    #                 new_message = bytes(header) + message[4:]
    #                 print(f"Echo JSON: {len(message)} bytes")
    #                 await self.send_to_device(connection_id, new_message)
    #             else:
    #                 # 其他类型直接原样返回
    #                 await self.send_to_device(connection_id, message)
    #         else:
    #             pass

    #     except Exception as e:
    #         print(f"Echo转发失败: {e}")
    
    async def disconnect_device(self, connection_id: str, send_event: bool = True, reason: str = None):
        """断开设备连接"""
        print(f"断开设备连接: connection_id={connection_id}")
        
        # 获取连接信息
        conn = self.connections.get(connection_id)
        if not conn:
            print(f"连接 {connection_id} 不存在")
            return
        
        # 检查连接是否已经断开，避免重复处理
        if not conn.get("connected", False):
            print(f"连接 {connection_id} 已经断开，跳过处理")
            return
        
        # 默认原因
        if reason is None:
            reason = "管理员强制结束"
        
        # 标记为正在断开中，防止重复处理
        conn["disconnecting"] = True
        
        try:
            # 发送153会话失败事件（如果连接还存在且允许发送）
            if send_event and conn.get("connected"):
                try:
                    # 检查WebSocket状态
                    websocket = conn.get("websocket")
                    if websocket:
                        # 发送153事件
                        await self.send_session_failed_event(connection_id, reason)
                        # 等待一小段时间确保消息发送出去
                        await asyncio.sleep(0.1)
                except Exception as e:
                    print(f"发送会话失败事件时出错: {e}")
                    # 发送失败不中断断开流程
        except Exception as e:
            print(f"准备发送断开事件时出错: {e}")
        
        try:
            # 标记为已断开
            conn["connected"] = False
            conn["disconnect_time"] = time.time()
            conn["disconnect_reason"] = reason
            
            # 更新统计
            self.connection_stats["total_disconnections"] += 1
            
            # 清理AI连接
            if connection_id in self.ai_connections:
                await self._cleanup_ai_connection(connection_id)
            
            # 关闭设备WebSocket连接
            websocket = conn.get("websocket")
            if websocket:
                try:
                    # 检查WebSocket状态，避免重复关闭
                    from fastapi import WebSocketDisconnect
                    try:
                        # 检查WebSocket是否还连接
                        from fastapi.websockets import WebSocketState
                        
                        # 尝试获取状态，但FastAPI可能没有直接的状态属性
                        # 我们可以尝试发送一个ping来检测连接状态
                        try:
                            # 尝试发送一个很小的消息来检测连接是否存活
                            # 如果连接已关闭，这里会抛出异常
                            await websocket.send_json({"type": "ping"})
                        except Exception:
                            # 连接可能已经关闭，跳过关闭操作
                            print(f"WebSocket可能已断开，跳过关闭: connection_id={connection_id}")
                            return
                        
                        # 如果上面的ping成功，说明连接还活着，需要关闭
                        await websocket.close(code=1000, reason=reason[:123])
                        print(f"WebSocket连接已关闭: connection_id={connection_id}")
                    except (WebSocketDisconnect, RuntimeError) as e:
                        # 已经断开，或者已经发送过关闭消息
                        print(f"WebSocket已断开（正常）: connection_id={connection_id}")
                    except Exception as e:
                        print(f"关闭WebSocket连接时出错: {e}")
                except Exception as e:
                    print(f"处理WebSocket关闭时出错: {e}")
        
        finally:
            # 清理断开标记
            if "disconnecting" in conn:
                del conn["disconnecting"]
        
        print(f"连接 {connection_id} 已完全断开")

    async def get_connection_stats(self) -> Dict:
        """获取连接统计信息"""
        current_time = time.time()
        
        # 计算活跃连接数
        active_connections = 0
        idle_connections = 0
        idle_timeout = config.CONNECTION_CONFIG.get("idle_timeout_seconds", 600)
        
        for conn_info in self.connections.values():
            if conn_info.get("connected", False):
                active_connections += 1
                
                # 检查是否空闲
                last_activity = conn_info.get("last_activity_time", 0)
                if current_time - last_activity > idle_timeout:
                    idle_connections += 1
        
        return {
            "total_connections": self.connection_stats["total_connections"],
            "total_disconnections": self.connection_stats["total_disconnections"],
            "failed_connections": self.connection_stats["failed_connections"],
            "app_id_usage": self.connection_stats["app_id_usage"],
            "current_active_connections": active_connections,
            "current_idle_connections": idle_connections,
            "current_ai_connections": len(self.ai_connections),
            "total_connections_in_memory": len(self.connections),
            "connection_locks": len(self.connection_locks),
            "ai_receive_tasks": len(self.ai_receive_tasks),
            "cleanup_enabled": config.CONNECTION_CONFIG.get("enable_auto_cleanup", True),
            "idle_timeout_seconds": idle_timeout,
            "timestamp": current_time,
        }
    
    async def cleanup_all(self):
        """清理所有资源"""
        print("清理所有连接资源...")
        
        # 停止清理任务
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # 断开所有连接
        connection_ids = list(self.connections.keys())
        for connection_id in connection_ids:
            try:
                await self.disconnect_device(connection_id, send_event=False, reason="服务关闭")
            except Exception as e:
                print(f"断开连接 {connection_id} 时出错: {e}")
        
        print("所有连接资源已清理")
    

# 全局连接管理器实例
connection_manager = ConnectionManager()