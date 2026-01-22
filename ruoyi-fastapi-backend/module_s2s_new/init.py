# module_s2s_new/init.py
# -*- 模块初始化 -*-

import asyncio
import time
from utils.log_util import logger
from config.get_db import get_db

# 导入模块相关服务
from .services.connection_cleaner import connection_cleaner
from .services.websocket_service import connection_manager
from .utils.config import config


async def init_s2s_module():
    """初始化S2S模块"""
    try:
        logger.info("🚀 初始化S2S中间层模块...")
        
        # 记录启动时间
        start_time = time.time()
        
        # 1. 从数据库加载AI配置
        try:
            # 创建数据库会话
            async for db in get_db():
                await config.load_ai_configs_from_db(db)
                break
            
            logger.info(f"📋 从数据库加载了 {len(config.AI_CONFIGS)} 个AI配置")
        except Exception as e:
            logger.error(f"从数据库加载AI配置失败: {e}")
            logger.warning("将使用默认配置")
        
        # 2. 启动连接清理服务（如果配置启用）
        if config.CONNECTION_CONFIG.get("enable_auto_cleanup", True):
            try:
                # 注意：connection_cleaner也需要修复，避免在__init__中创建任务
                await connection_cleaner.start()
                logger.info("✅ 连接自动清理服务已启动")
            except Exception as e:
                logger.error(f"启动连接清理服务失败: {e}")
        else:
            logger.info("ℹ️ 连接自动清理服务已禁用")
        
        # 3. 记录AI配置信息
        ai_configs = config.AI_CONFIGS
        if ai_configs:
            logger.info(f"📋 加载了 {len(ai_configs)} 个AI配置:")
            for cfg in ai_configs:
                logger.info(f"  - {cfg.get('id', 'unknown')}: {cfg.get('app_id')} "
                          f"(最大连接数: {cfg.get('max_connections', '无限制')}, "
                          f"优先级: {cfg.get('priority', 0)}, "
                          f"状态: {'启用' if cfg.get('is_active', True) else '禁用'})")
                
        # 4. 记录连接配置
        connection_config = config.CONNECTION_CONFIG
        logger.info(f"⚙️ 连接配置: 空闲超时={connection_config.get('idle_timeout_seconds', 600)}秒, "
                   f"清理间隔={connection_config.get('connection_cleanup_interval', 60)}秒")
        
        # 5. 记录设备令牌信息
        device_tokens = config.DEVICE_TOKENS
        if device_tokens:
            logger.info(f"🔑 加载了 {len(device_tokens)} 个设备令牌")
        
        # 计算初始化耗时
        init_time = time.time() - start_time
        logger.info(f"✅ S2S中间层模块初始化完成，耗时: {init_time:.2f}秒")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ S2S中间层模块初始化失败: {e}")
        import traceback
        logger.error(f"详细错误: {traceback.format_exc()}")
        return False


async def close_s2s_module():
    """关闭S2S模块"""
    try:
        logger.info("🛑 关闭S2S中间层模块...")
        start_time = time.time()
        
        # 1. 停止连接清理服务
        try:
            await connection_cleaner.stop()
            logger.info("✅ 连接清理服务已停止")
        except Exception as e:
            logger.error(f"停止连接清理服务失败: {e}")
        
        # 2. 清理所有连接资源
        try:
            await connection_manager.cleanup_all()
            logger.info("✅ 所有连接资源已清理")
        except Exception as e:
            logger.error(f"清理连接资源失败: {e}")
        
        # 3. 获取连接统计信息
        try:
            stats = await connection_manager.get_connection_stats()
            
            # 计算连接成功率
            total_connections = stats.get('total_connections', 0)
            total_disconnections = stats.get('total_disconnections', 0)
            failed_connections = stats.get('failed_connections', 0)
            
            if total_connections > 0:
                success_rate = ((total_connections - failed_connections) / total_connections) * 100
                logger.info(f"📊 连接统计: 总连接数={total_connections}, "
                           f"总断开数={total_disconnections}, "
                           f"失败连接数={failed_connections}, "
                           f"成功率={success_rate:.2f}%")
            else:
                logger.info(f"📊 连接统计: 总连接数=0")
            
            # 记录AI配置使用情况
            app_id_usage = stats.get('app_id_usage', {})
            if app_id_usage:
                logger.info("📈 AI配置使用情况:")
                for app_id, usage in app_id_usage.items():
                    logger.info(f"  - {app_id}: 当前连接={usage.get('current_connections', 0)}, "
                              f"总连接={usage.get('total_connections', 0)}, "
                              f"失败连接={usage.get('failed_connections', 0)}")
        except Exception as e:
            logger.error(f"获取连接统计失败: {e}")
        
        # 计算关闭耗时
        close_time = time.time() - start_time
        logger.info(f"✅ S2S中间层模块已关闭，耗时: {close_time:.2f}秒")
        
    except Exception as e:
        logger.error(f"❌ 关闭S2S中间层模块失败: {e}")
        import traceback
        logger.error(f"详细错误: {traceback.format_exc()}")


async def get_module_status():
    """获取模块状态"""
    try:
        # 获取连接管理器状态
        stats = await connection_manager.get_connection_stats()
        
        # 检查清理服务状态
        cleaner_running = connection_cleaner.is_running if hasattr(connection_cleaner, 'is_running') else False
        
        # 检查AI配置状态
        ai_configs_status = []
        for cfg in config.AI_CONFIGS:
            app_id = cfg.get("app_id")
            current = connection_manager.get_connections_count_by_app_id(app_id) if hasattr(connection_manager, 'get_connections_count_by_app_id') else 0
            max_limit = cfg.get("max_connections", config.CONNECTION_CONFIG.get("default_max_connections", 100))
            
            ai_configs_status.append({
                "id": cfg.get("id", "unknown"),
                "app_id": app_id,
                "current_connections": current,
                "max_connections": max_limit,
                "available": current < max_limit,
                "usage_percentage": round((current / max_limit) * 100, 2) if max_limit > 0 else 0,
            })
        
        return {
            "status": "healthy",
            "cleaner_service": {
                "running": cleaner_running,
            },
            "connection_manager": {
                "active_connections": len([c for c in connection_manager.connections.values() if c.get("connected")]),
                "total_connections": stats.get("total_connections", 0),
                "ai_connections": stats.get("current_ai_connections", 0),
            },
            "ai_configs": ai_configs_status,
            "config": {
                "auto_cleanup_enabled": config.CONNECTION_CONFIG.get("enable_auto_cleanup", True),
                "idle_timeout": config.CONNECTION_CONFIG.get("idle_timeout_seconds", 600),
                "ai_configs_count": len(config.AI_CONFIGS),
                "device_tokens_count": len(config.DEVICE_TOKENS),
            },
            "timestamp": time.time(),
        }
        
    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "timestamp": time.time(),
        }


async def health_check():
    """模块健康检查"""
    try:
        status = await get_module_status()
        return {
            "status": status.get("status", "unknown"),
            "message": "S2S模块运行正常" if status.get("status") == "healthy" else "S2S模块异常",
            "data": status,
            "timestamp": time.time(),
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"S2S模块健康检查失败: {str(e)}",
            "data": None,
            "timestamp": time.time(),
        }