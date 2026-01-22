# module_s2s_new/controller/manager_controller.py
from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect, Cookie
from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
import asyncio
from ..services.websocket_service import connection_manager
from ..init import get_module_status, health_check
from config.get_db import get_db
from utils.response_util import ResponseUtil
from ..utils.config import config
import time

# 创建管理员路由器
managerController = APIRouter(
    prefix='/s2s_manager', 
    tags=['S2S连接管理-管理员']
)

# 数据模型
class ConnectionInfo(BaseModel):
    """连接信息模型"""
    connection_id: str
    device_id: str
    connected: bool
    ai_connected: bool
    ai_config_id: Optional[str] = None
    ai_app_id: Optional[str] = None
    ai_app_id_hash: Optional[str] = None
    created_at: float
    created_at_str: str
    last_activity_time: float
    last_activity_str: str
    duration: str
    idle_time: str
    messages_sent: int = 0
    messages_received: int = 0
    bytes_sent: int = 0
    bytes_received: int = 0
    disconnect_reason: Optional[str] = None

class ConnectionStats(BaseModel):
    """连接统计模型"""
    total_connections: int
    active_connections: int
    ai_connections: int
    connections_by_device: Dict[str, int]
    average_duration: str

class DisconnectRequest(BaseModel):
    """断开连接请求模型"""
    connection_id: str
    reason: str = "管理员手动断开"
    send_session_event: bool = True  # 添加选项是否发送会话结束事件

def get_token_from_request(request: Request) -> Optional[str]:
    """
    从请求中获取token，支持多种方式：
    1. Authorization头 (Bearer格式)
    2. Cookie中的Admin-Token
    """
    # 1. 尝试从Authorization头获取
    auth_header = request.headers.get("Authorization")
    if auth_header:
        if auth_header.startswith("Bearer "):
            return auth_header[7:]
        return auth_header
    
    # 2. 尝试从Cookie获取
    cookies = request.cookies
    if "Admin-Token" in cookies:
        return cookies["Admin-Token"]
    
    # 3. 尝试从headers中直接获取（有些前端会直接发送token）
    token_header = request.headers.get("Admin-Token")
    if token_header:
        return token_header
    
    return None

    
async def authenticate_and_check_permissions(
    request: Request,
    query_db: AsyncSession,
    required_role_key: str = None  # e.g. 'device'
):
    """
    通用权限检查：支持超级权限 + 指定角色权限
    """
    token = get_token_from_request(request)
    if not token:
        return None, "未提供认证令牌"
    
    try:
        from module_admin.service.login_service import LoginService
        current_user = await LoginService.get_current_user(request, token, query_db)
        
        user_perms = getattr(current_user, 'permissions', []) or []
        has_super_perm = '*:*:*' in user_perms
        
        # 检查是否有指定角色（或超级管理员角色）
        user_roles = getattr(current_user.user, 'role', [])
        has_required_role = any(
            getattr(role, 'role_key', None) == required_role_key 
            or getattr(role, 'role_key', None) == 'admin'  # admin角色也放行
            for role in user_roles
        )
        
        # 权限通过条件：超级权限 或 指定角色
        if not (has_super_perm or has_required_role):
            return None, f"权限不足：需要角色 {required_role_key}"
        
        return current_user, None
        
    except Exception as e:
        return None, f"认证失败: {str(e)}"

# async def authenticate_and_check_admin(
#     request: Request,
#     query_db: AsyncSession
# ):
#     """
#     通用的认证和权限检查函数
#     返回 (current_user, error_message)
#     """
#     try:
#         from module_admin.service.login_service import LoginService
        
#         # 获取token
#         token = get_token_from_request(request)
#         if not token:
#             return None, "未提供认证令牌"
        
#         # 调用LoginService.get_current_user
#         try:
#             current_user = await LoginService.get_current_user(request, token, query_db)
#         except Exception as e:
#             # 尝试从异常信息中提取更友好的错误信息
#             error_msg = str(e)
#             if "token已失效" in error_msg:
#                 return None, "认证令牌已失效，请重新登录"
#             elif "token不合法" in error_msg:
#                 return None, "认证令牌不合法"
#             else:
#                 return None, f"认证失败: {error_msg}"
        
#         # 权限检查
#         user_perms = current_user.permissions if hasattr(current_user, 'permissions') else []
#         is_admin = hasattr(current_user.user, 'admin') and current_user.user.admin

#         if not ('*:*:*' in user_perms or is_admin):
#             return None, "权限不足"
        
#         return current_user, None
        
#     except Exception as e:
#         return None, f"认证失败: {str(e)}"

@managerController.get("/connections", 
                      summary="获取所有连接",
                      description="获取当前所有WebSocket连接信息")
async def get_all_connections(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取所有连接信息
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        connections = []
        current_time = time.time()
        
        for connection_id, conn_info in connection_manager.connections.items():
            # 计算连接持续时间
            created_at = conn_info.get("created_at", 0)
            duration_seconds = current_time - created_at if created_at > 0 else 0
            duration_str = format_duration(duration_seconds)
            
            # 计算空闲时间
            last_activity = conn_info.get("last_activity_time", created_at)
            idle_seconds = current_time - last_activity if last_activity > 0 else 0
            idle_str = format_duration(idle_seconds)
            
            # 格式化时间
            created_at_str = datetime.fromtimestamp(created_at).strftime("%Y-%m-%d %H:%M:%S") if created_at > 0 else "N/A"
            last_activity_str = datetime.fromtimestamp(last_activity).strftime("%Y-%m-%d %H:%M:%S") if last_activity > 0 else "N/A"
            
            connection = ConnectionInfo(
                connection_id=connection_id,
                device_id=conn_info.get("device_id", "unknown"),
                connected=conn_info.get("connected", False),
                ai_connected=conn_info.get("ai_connected", False),
                ai_config_id=conn_info.get("ai_config_id"),
                ai_app_id=conn_info.get("ai_app_id"),
                ai_app_id_hash=conn_info.get("ai_app_id_hash"),
                created_at=created_at,
                created_at_str=created_at_str,
                last_activity_time=last_activity,
                last_activity_str=last_activity_str,
                duration=duration_str,
                idle_time=idle_str,
                messages_sent=conn_info.get("messages_sent", 0),
                messages_received=conn_info.get("messages_received", 0),
                bytes_sent=conn_info.get("bytes_sent", 0),
                bytes_received=conn_info.get("bytes_received", 0),
                disconnect_reason=conn_info.get("disconnect_reason"),
            )
            connections.append(connection)
        
        # 按创建时间排序（最新的在前）
        connections.sort(key=lambda x: x.created_at, reverse=True)
        
        return ResponseUtil.success(data={
            "connections": connections,
            "count": len(connections),
            "idle_timeout": config.CONNECTION_CONFIG["idle_timeout_seconds"],
        })
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取连接失败: {str(e)}")

@managerController.get("/connections/{connection_id}",
                      summary="获取特定连接信息",
                      description="根据连接ID获取特定连接的详细信息")
async def get_connection_info(
    request: Request,
    connection_id: str,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取特定连接信息
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    conn_info = connection_manager.connections.get(connection_id)
    
    if not conn_info:
        return ResponseUtil.failure(msg=f"连接 {connection_id} 不存在")
    
    # 计算连接持续时间
    duration_seconds = time.time() - conn_info.get("created_at", 0)
    duration_str = format_duration(duration_seconds)
    
    # 格式化创建时间
    created_at = conn_info.get("created_at", 0)
    created_at_str = datetime.fromtimestamp(created_at).strftime("%Y-%m-%d %H:%M:%S") if created_at > 0 else "N/A"
    
    # 获取AI连接状态
    ai_connected = connection_id in connection_manager.ai_connections
    
    connection_detail = {
        "connection_id": connection_id,
        "device_id": conn_info.get("device_id", "unknown"),
        "connected": conn_info.get("connected", False),
        "ai_connected": ai_connected,
        "created_at": created_at,
        "created_at_str": created_at_str,
        "duration": duration_str,
        "session_id": conn_info.get("session_id"),
        "mode": conn_info.get("mode"),
        "has_ai_receive_task": connection_id in connection_manager.ai_receive_tasks
    }
    
    return ResponseUtil.success(data=connection_detail)

@managerController.post("/disconnect",
                       summary="断开指定连接",
                       description="手动断开指定的WebSocket连接，可选择是否发送会话结束事件")
async def disconnect_connection(
    request: Request,
    disconnect_request: DisconnectRequest,
    query_db: AsyncSession = Depends(get_db)
):
    """
    断开指定连接
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    connection_id = disconnect_request.connection_id
    reason = disconnect_request.reason
    send_event = disconnect_request.send_session_event
    
    if connection_id not in connection_manager.connections:
        return ResponseUtil.failure(msg=f"连接 {connection_id} 不存在")
    
    try:
        # 获取连接信息以便返回
        conn_info = connection_manager.connections[connection_id]
        device_id = conn_info.get("device_id", "unknown")
        
        # 执行断开连接
        await connection_manager.disconnect_device(
            connection_id, 
            send_event=send_event,
            reason=reason
        )
        
        return ResponseUtil.success(data={
            "connection_id": connection_id,
            "device_id": device_id,
            "reason": reason,
            "disconnected_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"断开连接失败: {str(e)}")

@managerController.post("/end-session",
                       summary="优雅结束会话",
                       description="发送153会话结束事件后断开连接")
async def end_session_gracefully(
    request: Request,
    disconnect_request: DisconnectRequest,
    query_db: AsyncSession = Depends(get_db)
):
    """
    优雅结束会话：先发送153会话失败事件，然后断开连接
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    connection_id = disconnect_request.connection_id
    reason = disconnect_request.reason
    
    if connection_id not in connection_manager.connections:
        return ResponseUtil.failure(msg=f"连接 {connection_id} 不存在")
    
    try:
        # 获取连接信息
        conn_info = connection_manager.connections[connection_id]
        device_id = conn_info.get("device_id", "unknown")
        
        # 先发送153会话失败事件
        success = await connection_manager.send_session_failed_event(
            connection_id, 
            reason
        )
        
        if not success:
            return ResponseUtil.failure(msg="发送会话结束事件失败")
        
        # 等待设备处理事件
        await asyncio.sleep(0.5)
        
        # 然后断开连接
        await connection_manager.disconnect_device(
            connection_id, 
            send_event=False,  # 不再发送事件，因为已经发送过了
            reason=reason
        )
        
        return ResponseUtil.success(data={
            "connection_id": connection_id,
            "device_id": device_id,
            "reason": reason,
            "session_event_sent": True,
            "disconnected_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"结束会话失败: {str(e)}")

@managerController.post("/disconnect-all",
                       summary="断开所有连接",
                       description="断开所有WebSocket连接，可选择是否发送会话结束事件")
async def disconnect_all_connections(
    request: Request,
    disconnect_request: DisconnectRequest = None,
    query_db: AsyncSession = Depends(get_db)
):
    """
    断开所有连接
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 获取参数
        reason = "批量断开连接"
        send_event = True
        if disconnect_request:
            reason = disconnect_request.reason
            send_event = disconnect_request.send_session_event
        
        # 获取所有连接ID的副本
        connection_ids = list(connection_manager.connections.keys())
        disconnected = []
        failed = []
        
        for connection_id in connection_ids:
            try:
                conn_info = connection_manager.connections.get(connection_id)
                if conn_info:
                    device_id = conn_info.get("device_id", "unknown")
                    
                    # 执行断开连接
                    await connection_manager.disconnect_device(
                        connection_id, 
                        send_event=send_event,
                        reason=reason
                    )
                    
                    disconnected.append({
                        "connection_id": connection_id,
                        "device_id": device_id
                    })
            except Exception as e:
                failed.append({
                    "connection_id": connection_id,
                    "error": str(e)
                })
        
        return ResponseUtil.success(data={
            "disconnected": disconnected,
            "failed": failed,
            "total_disconnected": len(disconnected),
            "total_failed": len(failed),
            "session_events_sent": send_event
        }, msg=f"已断开 {len(disconnected)} 个连接，失败 {len(failed)} 个")
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"断开所有连接失败: {str(e)}")

@managerController.get("/stats",
                      summary="获取连接统计信息",
                      description="获取连接统计信息和系统状态")
@managerController.get("/detailed-stats",
                      summary="获取详细统计信息",
                      description="获取连接详细统计信息和AI配置使用情况")
async def get_detailed_stats(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取详细统计信息
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 获取连接管理器统计
        stats = await connection_manager.get_connection_stats()
        
        # 获取AI配置信息
        ai_configs = []
        for cfg in config.AI_CONFIGS:
            app_id = cfg["app_id"]
            current = connection_manager.get_connections_count_by_app_id(app_id)
            max_limit = cfg.get("max_connections", config.CONNECTION_CONFIG["default_max_connections"])
            
            ai_configs.append({
                "id": cfg.get("id", ""),
                "app_id": app_id,
                "description": cfg.get("description", ""),
                "current_connections": current,
                "max_connections": max_limit,
                "usage_percentage": round((current / max_limit) * 100, 2) if max_limit > 0 else 0,
                "available": current < max_limit,
                "hash": config.hash_app_id(app_id),
            })
        
        # 计算按设备统计
        devices = {}
        for conn_info in connection_manager.connections.values():
            device_id = conn_info.get("device_id", "unknown")
            if device_id not in devices:
                devices[device_id] = {
                    "total_connections": 0,
                    "active_connections": 0,
                    "total_bytes_sent": 0,
                    "total_bytes_received": 0,
                }
            
            devices[device_id]["total_connections"] += 1
            if conn_info.get("connected"):
                devices[device_id]["active_connections"] += 1
            
            devices[device_id]["total_bytes_sent"] += conn_info.get("bytes_sent", 0)
            devices[device_id]["total_bytes_received"] += conn_info.get("bytes_received", 0)
        
        return ResponseUtil.success(data={
            "connection_stats": stats,
            "ai_configs": ai_configs,
            "device_stats": devices,
            "connection_config": config.CONNECTION_CONFIG,
            "current_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取统计信息失败: {str(e)}")

@managerController.get("/ai-connections",
                      summary="获取AI连接信息",
                      description="获取所有AI服务连接信息")
async def get_ai_connections(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取所有AI连接信息
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        ai_connections_info = []
        
        for connection_id, ai_conn in connection_manager.ai_connections.items():
            try:
                # 获取AI连接状态
                state = "unknown"
                if hasattr(ai_conn, 'state'):
                    from websockets.protocol import State
                    if ai_conn.state == State.OPEN:
                        state = "open"
                    elif ai_conn.state == State.CLOSING:
                        state = "closing"
                    elif ai_conn.state == State.CLOSED:
                        state = "closed"
                
                # 获取对应的设备信息
                device_id = "unknown"
                if connection_id in connection_manager.connections:
                    device_id = connection_manager.connections[connection_id].get("device_id", "unknown")
                
                ai_connections_info.append({
                    "connection_id": connection_id,
                    "device_id": device_id,
                    "state": state,
                    "has_receive_task": connection_id in connection_manager.ai_receive_tasks
                })
            except Exception as e:
                ai_connections_info.append({
                    "connection_id": connection_id,
                    "error": str(e)
                })
        
        return ResponseUtil.success(data={
            "ai_connections": ai_connections_info,
            "count": len(ai_connections_info)
        })
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取AI连接信息失败: {str(e)}")

@managerController.get("/health",
                      summary="管理服务健康检查",
                      description="检查管理服务运行状态")
async def manager_health():
    """
    管理服务健康检查
    """
    return ResponseUtil.success(data={
        "status": "healthy",
        "service": "manager_controller",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "connections_count": len(connection_manager.connections),
        "ai_connections_count": len(connection_manager.ai_connections)
    })

# 调试接口 - 修复后的版本
@managerController.get("/debug/user-info",
                      summary="调试接口-查看当前用户信息",
                      description="查看当前登录用户的权限信息")
async def debug_user_info(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    调试接口：查看当前用户权限
    """
    try:
        from module_admin.service.login_service import LoginService
        
        # 获取token
        token = get_token_from_request(request)
        if not token:
            # 检查Cookie中的Admin-Token
            cookies = request.cookies
            cookie_token = cookies.get("Admin-Token")
            
            return ResponseUtil.success(data={
                "message": "没有找到认证令牌",
                "token_from_cookie": cookie_token is not None,
                "cookies_received": list(cookies.keys()),
                "headers_received": list(request.headers.keys()),
                "request_url": str(request.url)
            })
        
        # 调用LoginService.get_current_user
        try:
            current_user = await LoginService.get_current_user(request, token, query_db)
        except Exception as e:
            return ResponseUtil.success(data={
                "message": f"认证失败: {str(e)}",
                "token_found": True,
                "token_length": len(token),
                "token_prefix": token[:20] + "..." if len(token) > 20 else token
            })
        
        return ResponseUtil.success(data={
            "user_id": current_user.user.user_id,
            "user_name": current_user.user.user_name,
            "permissions": current_user.permissions if hasattr(current_user, 'permissions') else [],
            "admin": current_user.user.admin if hasattr(current_user.user, 'admin') else False,
            "roles": [role.role_key for role in current_user.user.role] if hasattr(current_user.user, 'role') and current_user.user.role else [],
            "has_wildcard_permission": '*:*:*' in current_user.permissions if hasattr(current_user, 'permissions') else False,
            "token_found": True,
            "token_length": len(token),
            "cookies_received": list(request.cookies.keys())
        })
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取用户信息失败: {str(e)}")

# 更简单的测试接口
@managerController.get("/test-cookie",
                      summary="测试Cookie接收",
                      description="测试是否接收到Cookie")
async def test_cookie(
    request: Request,
    admin_token: Optional[str] = Cookie(None, alias="Admin-Token")
):
    """
    测试是否接收到Cookie
    """
    cookies = request.cookies
    
    return ResponseUtil.success(data={
        "cookies_received": dict(cookies),
        "admin_token_from_cookie": admin_token,
        "admin_token_length": len(admin_token) if admin_token else 0,
        "headers": dict(request.headers)
    })


@managerController.get("/module/status",
                      summary="获取模块状态",
                      description="获取S2S模块的运行状态和统计信息")
async def get_s2s_module_status(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取S2S模块状态
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 获取模块状态
        status = await get_module_status()
        
        return ResponseUtil.success(data={
            "module_status": status,
            "timestamp": time.time(),
        })
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取模块状态失败: {str(e)}")

@managerController.get("/module/health",
                      summary="模块健康检查",
                      description="检查S2S模块的健康状态")
async def module_health_check(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    模块健康检查
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        health_info = await health_check()
        return ResponseUtil.success(data=health_info)
    except Exception as e:
        return ResponseUtil.failure(msg=f"健康检查失败: {str(e)}")

@managerController.post("/module/cleanup/manual",
                       summary="手动触发清理",
                       description="手动触发连接清理任务")
async def manual_cleanup(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    手动触发连接清理
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        from ..services.connection_cleaner import connection_cleaner
        
        # 执行手动清理
        result = await connection_cleaner.manual_cleanup(reason="管理员手动触发")
        
        return ResponseUtil.success(data=result)
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"手动清理失败: {str(e)}")

@managerController.get("/module/cleanup/stats",
                      summary="获取清理服务统计",
                      description="获取连接清理服务的统计信息")
async def get_cleanup_stats(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取清理服务统计
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        from ..services.connection_cleaner import connection_cleaner
        
        stats = connection_cleaner.get_stats()
        
        return ResponseUtil.success(data=stats)
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取清理统计失败: {str(e)}")

@managerController.post("/module/cleanup/start",
                       summary="启动清理服务",
                       description="启动连接自动清理服务")
async def start_cleanup_service(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    启动清理服务
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        from ..services.connection_cleaner import connection_cleaner
        
        await connection_cleaner.start()
        
        return ResponseUtil.success(
            msg="连接清理服务已启动",
            data={
                "is_running": connection_cleaner.is_running,
                "config": connection_cleaner.get_stats().get("config", {})
            }
        )
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"启动清理服务失败: {str(e)}")

@managerController.post("/module/cleanup/stop",
                       summary="停止清理服务",
                       description="停止连接自动清理服务")
async def stop_cleanup_service(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    停止清理服务
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        from ..services.connection_cleaner import connection_cleaner
        
        await connection_cleaner.stop()
        
        return ResponseUtil.success(
            msg="连接清理服务已停止",
            data={"is_running": connection_cleaner.is_running}
        )
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"停止清理服务失败: {str(e)}")

@managerController.get("/module/connections/stats",
                      summary="获取连接统计",
                      description="获取当前连接统计信息")
async def get_connections_stats_module(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取连接统计（模块版本）
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        stats = await connection_manager.get_connection_stats()
        
        return ResponseUtil.success(data=stats)
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取连接统计失败: {str(e)}")

@managerController.get("/module/config",
                      summary="获取模块配置",
                      description="获取S2S模块的配置信息")
async def get_module_config(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取模块配置
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 获取AI配置
        ai_configs = []
        for cfg in config.AI_CONFIGS:
            app_id = cfg["app_id"]
            current = connection_manager.get_connections_count_by_app_id(app_id) if hasattr(connection_manager, 'get_connections_count_by_app_id') else 0
            max_limit = cfg.get("max_connections", config.CONNECTION_CONFIG.get("default_max_connections", 100))
            
            ai_configs.append({
                "id": cfg.get("id", ""),
                "app_id": app_id,
                "description": cfg.get("description", ""),
                "current_connections": current,
                "max_connections": max_limit,
                "usage_percentage": round((current / max_limit) * 100, 2) if max_limit > 0 else 0,
                "available": current < max_limit,
                "hash": config.hash_app_id(app_id),
            })
        
        # 获取清理服务状态
        from ..services.connection_cleaner import connection_cleaner
        cleaner_stats = connection_cleaner.get_stats()
        
        return ResponseUtil.success(data={
            "ai_configs": ai_configs,
            "connection_config": config.CONNECTION_CONFIG,
            "cleaner_service": {
                "is_running": connection_cleaner.is_running,
                "config": cleaner_stats.get("config", {}),
                "stats": cleaner_stats.get("cleanup_stats", {})
            },
            "device_tokens_count": len(config.DEVICE_TOKENS),
            "current_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        })
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取模块配置失败: {str(e)}")

@managerController.post("/module/reload-config",
                       summary="重新加载配置",
                       description="重新加载S2S模块的配置")
async def reload_module_config(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    重新加载模块配置
    """
    # 认证和权限检查
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 重新加载配置（这里可以扩展为从数据库或文件重新加载）
        # 目前我们只是返回当前的配置状态
        
        from ..services.connection_cleaner import connection_cleaner
        
        # 获取清理服务状态
        was_running = connection_cleaner.is_running
        
        # 如果之前运行，先停止
        if was_running:
            await connection_cleaner.stop()
        
        # 这里可以添加重新加载配置的逻辑
        # 例如：重新读取配置文件、从数据库加载配置等
        
        # 如果之前运行，重新启动
        if was_running and config.CONNECTION_CONFIG.get("enable_auto_cleanup", True):
            await connection_cleaner.start()
        
        return ResponseUtil.success(
            msg="配置重新加载完成",
            data={
                "cleaner_service_restarted": was_running,
                "auto_cleanup_enabled": config.CONNECTION_CONFIG.get("enable_auto_cleanup", True),
                "reload_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    
    except Exception as e:
        return ResponseUtil.failure(msg=f"重新加载配置失败: {str(e)}")


# 辅助函数
def format_duration(seconds: float) -> str:
    """格式化时间间隔为易读字符串"""
    if seconds < 0:
        return "N/A"
    
    if seconds < 60:
        return f"{seconds:.1f}秒"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}分钟"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{hours:.1f}小时"
    else:
        days = seconds / 86400
        return f"{days:.1f}天"

# 导入time模块
import time
