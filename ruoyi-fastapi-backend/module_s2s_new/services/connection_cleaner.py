# module_s2s_new/services/connection_cleaner.py
import asyncio
import time
from typing import List, Dict, Any
from utils.log_util import logger

from .websocket_service import connection_manager
from ..utils.config import config


class ConnectionCleaner:
    """连接清理服务"""
    
    def __init__(self):
        self.is_running = False
        self.cleanup_task = None
        self.last_cleanup_time = 0
        self.disconnected_connections = {}  # 存储已断开连接的断开时间
        self.cleanup_stats = {
            "idle_disconnections": 0,
            "expired_disconnections": 0,
            "disconnected_cleanups": 0,  # 新增：清理已断开连接的统计
            "last_cleanup": 0,
            "total_cleanups": 0,
        }
    
    async def start(self):
        """启动清理服务"""
        if self.is_running:
            logger.warning("清理服务已经在运行中")
            return
        
        self.is_running = True
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info("🚀 连接清理服务已启动")
    
    async def stop(self):
        """停止清理服务"""
        if not self.is_running:
            logger.warning("清理服务未在运行")
            return
        
        self.is_running = False
        if self.cleanup_task:
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
            self.cleanup_task = None
        
        logger.info("🛑 连接清理服务已停止")
    
    async def _cleanup_loop(self):
        """清理循环"""
        logger.info("🔄 开始连接清理循环...")
        
        while self.is_running:
            try:
                await asyncio.sleep(config.CONNECTION_CONFIG.get("connection_cleanup_interval", 60))
                
                # 执行清理任务
                idle_count = await self.cleanup_idle_connections()
                expired_count = await self.cleanup_expired_sessions()
                disconnected_count = await self.cleanup_disconnected_connections()  # 新增：清理已断开连接

                # 更新统计
                self.last_cleanup_time = time.time()
                self.cleanup_stats["total_cleanups"] += 1
                self.cleanup_stats["last_cleanup"] = self.last_cleanup_time
                self.cleanup_stats["idle_disconnections"] += idle_count
                self.cleanup_stats["expired_disconnections"] += expired_count
                self.cleanup_stats["disconnected_cleanups"] += disconnected_count
                
            except asyncio.CancelledError:
                logger.info("清理循环被取消")
                break
            except Exception as e:
                logger.error(f"清理循环出错: {e}")
                await asyncio.sleep(10)
    
    async def cleanup_idle_connections(self) -> int:
        """清理空闲连接，返回清理的连接数"""
        idle_timeout = config.CONNECTION_CONFIG.get("idle_timeout_seconds", 600)
        current_time = time.time()
        idle_connections = []
        
        for connection_id, conn_info in connection_manager.connections.items():
            if not conn_info.get("connected", False):
                continue
            
            last_activity = conn_info.get("last_activity_time", 0)
            if current_time - last_activity > idle_timeout:
                idle_connections.append((connection_id, conn_info))
        
        count = 0
        if idle_connections:
            logger.info(f"🔍 发现 {len(idle_connections)} 个空闲连接需要清理")
            
            for connection_id, conn_info in idle_connections:
                device_id = conn_info.get("device_id", "unknown")
                last_activity = conn_info.get("last_activity_time", 0)
                idle_duration = current_time - last_activity
                
                logger.info(f"🔄 清理空闲连接: {connection_id}, 设备: {device_id}, "
                          f"空闲时间: {int(idle_duration)}秒")
                
                try:
                    # 发送153事件通知
                    await connection_manager.send_session_failed_event(
                        connection_id,
                        f"连接空闲超时 ({int(idle_duration)}秒)"
                    )
                    
                    # 断开连接
                    await connection_manager.disconnect_device(
                        connection_id,
                        send_event=False,
                        reason=f"空闲超时 ({int(idle_duration)}秒未活动)"
                    )
                    
                    count += 1
                    
                except Exception as e:
                    logger.error(f"清理空闲连接 {connection_id} 失败: {e}")
        else:
            logger.debug("✅ 未发现空闲连接")
        
        return count
    
    async def cleanup_expired_sessions(self) -> int:
        """清理过期会话（超过24小时），返回清理的会话数"""
        max_session_age = 24 * 3600  # 24小时
        current_time = time.time()
        expired_sessions = []
        
        for connection_id, conn_info in connection_manager.connections.items():
            created_at = conn_info.get("created_at", 0)
            if created_at > 0 and current_time - created_at > max_session_age:
                expired_sessions.append((connection_id, conn_info))
        
        count = 0
        if expired_sessions:
            logger.info(f"🔍 发现 {len(expired_sessions)} 个过期会话需要清理")
            
            for connection_id, conn_info in expired_sessions:
                device_id = conn_info.get("device_id", "unknown")
                created_at = conn_info.get("created_at", 0)
                session_age = current_time - created_at
                
                logger.info(f"🔄 清理过期会话: {connection_id}, 设备: {device_id}, "
                          f"会话年龄: {int(session_age/3600)}小时")
                
                try:
                    # 发送153事件通知
                    await connection_manager.send_session_failed_event(
                        connection_id,
                        "会话已过期"
                    )
                    
                    # 断开连接
                    await connection_manager.disconnect_device(
                        connection_id,
                        send_event=False,
                        reason="会话过期"
                    )
                    
                    count += 1
                    
                except Exception as e:
                    logger.error(f"清理过期会话 {connection_id} 失败: {e}")
        else:
            logger.debug("✅ 未发现过期会话")
        
        return count
    
    async def cleanup_disconnected_connections(self) -> int:
        """清理已断开超过一定时间的连接，返回清理的连接数"""
        disconnect_cleanup_delay = config.CONNECTION_CONFIG.get("disconnect_cleanup_delay_seconds", 300)  # 默认5分钟
        current_time = time.time()
        connections_to_remove = []
        
        for connection_id, conn_info in connection_manager.connections.items():
            # 只处理已断开的连接
            if conn_info.get("connected", False):
                continue
            
            # 获取断开时间
            disconnect_time = conn_info.get("disconnect_time")
            if disconnect_time is None:
                # 如果没有断开时间，说明这是第一次扫描到已断开连接
                # 记录当前时间为断开时间，方便下次清理
                conn_info["disconnect_time"] = current_time
                disconnect_time = current_time
            
            # 如果断开时间超过延迟时间，标记为需要清理
            if current_time - disconnect_time > disconnect_cleanup_delay:
                connections_to_remove.append((connection_id, conn_info))
        
        count = 0
        if connections_to_remove:
            logger.info(f"🔍 发现 {len(connections_to_remove)} 个已断开连接需要清理")
            
            for connection_id, conn_info in connections_to_remove:
                device_id = conn_info.get("device_id", "unknown")
                disconnect_time = conn_info.get("disconnect_time", current_time)
                disconnect_duration = current_time - disconnect_time
                
                logger.info(f"🗑️ 清理已断开连接: {connection_id}, 设备: {device_id}, "
                          f"已断开时间: {int(disconnect_duration)}秒")
                
                try:
                    # 从连接管理器中移除
                    if connection_id in connection_manager.connections:
                        del connection_manager.connections[connection_id]
                    
                    # 清理相关锁
                    if connection_id in connection_manager.connection_locks:
                        del connection_manager.connection_locks[connection_id]
                    
                    # 记录清理时间
                    self.disconnected_connections[connection_id] = time.time()
                    
                    count += 1
                    
                except Exception as e:
                    logger.error(f"清理已断开连接 {connection_id} 失败: {e}")
        else:
            logger.debug("✅ 未发现需要清理的已断开连接")
        
        return count

    def get_stats(self):
        """获取清理服务统计信息"""
        # 获取当前已断开但未清理的连接数量
        disconnected_count = 0
        disconnect_cleanup_delay = config.CONNECTION_CONFIG.get("disconnect_cleanup_delay_seconds", 300)
        current_time = time.time()
        
        for conn_info in connection_manager.connections.values():
            if not conn_info.get("connected", False):
                disconnect_time = conn_info.get("disconnect_time", 0)
                # 如果还没有断开时间，说明刚断开，还没有被清理过
                if disconnect_time == 0 or current_time - disconnect_time <= disconnect_cleanup_delay:
                    disconnected_count += 1
        
        return {
            "is_running": self.is_running,
            "last_cleanup_time": self.last_cleanup_time,
            "cleanup_stats": self.cleanup_stats,
            "disconnected_connections_count": disconnected_count,
            "disconnected_connections_cleaned": len(self.disconnected_connections),
            "config": {
                "idle_timeout": config.CONNECTION_CONFIG.get("idle_timeout_seconds", 600),
                "cleanup_interval": config.CONNECTION_CONFIG.get("connection_cleanup_interval", 60),
                "enable_auto_cleanup": config.CONNECTION_CONFIG.get("enable_auto_cleanup", True),
                "disconnect_cleanup_delay": disconnect_cleanup_delay,
            }
        }

    async def manual_cleanup(self, reason: str = "管理员手动触发") -> Dict[str, Any]:
        """手动触发清理"""
        logger.info(f"🔧 手动触发清理: {reason}")
        
        try:
            idle_count = await self.cleanup_idle_connections()
            expired_count = await self.cleanup_expired_sessions()
            disconnected_count = await self.cleanup_disconnected_connections()
            
            total_cleaned = idle_count + expired_count + disconnected_count
            
            result = {
                "idle_connections_cleaned": idle_count,
                "expired_sessions_cleaned": expired_count,
                "disconnected_connections_cleaned": disconnected_count,
                "total_cleaned": total_cleaned,
                "reason": reason,
                "timestamp": time.time(),
            }
            
            logger.info(f"✅ 手动清理完成: 清理了 {total_cleaned} 个连接")
            return result
            
        except Exception as e:
            logger.error(f"手动清理失败: {e}")
            raise



# 全局清理器实例
connection_cleaner = ConnectionCleaner()