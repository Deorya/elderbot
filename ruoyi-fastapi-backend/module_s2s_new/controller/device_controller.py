# module_s2s_new/controller/device_controller.py
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect, Request, Query
from pydantic import BaseModel
from typing import Dict, Optional

from ..services.auth_service import auth_service
from ..services.websocket_service import connection_manager
from ..utils.config import config

# 创建路由器
deviceController = APIRouter(prefix='/s2s', tags=['设备管理-S2S中间层'])

class DeviceAuthRequest(BaseModel):
    device_id: str
    token: str
    ai_config_id: Optional[str] = None  # 指定AI配置ID
    prefer_app_id: Optional[str] = None  # 优先使用的app_id

class DeviceAuthResponse(BaseModel):
    ws_url: str
    headers: Dict[str, str]
    ai_config_info: Optional[Dict[str, str]] = None  # 返回使用的AI配置信息

@deviceController.post("/auth")
async def device_auth(request: Request, auth_request: DeviceAuthRequest):
    """
    设备鉴权接口
    """
    try:
        # 验证设备token
        if not auth_service.validate_token(auth_request.device_id, auth_request.token):
            raise HTTPException(status_code=401, detail="设备令牌无效")
        
        # 构建WebSocket URL
        request_url = str(request.url)
        from urllib.parse import urlparse
        
        parsed_url = urlparse(request_url)
        scheme = "wss" if parsed_url.scheme == "https" else "ws"
        host = parsed_url.hostname or "localhost"
        port = parsed_url.port or 8000
        
        # 构建完整的WebSocket URL
        ws_url = f"{scheme}://{host}:{port}/s2s/ws"
        
        # 添加认证信息到URL
        ws_url += f"?device_id={auth_request.device_id}&token={auth_request.token}"
        if auth_request.ai_config_id:
            ws_url += f"&ai_config_id={auth_request.ai_config_id}"
        if auth_request.prefer_app_id:
            ws_url += f"&prefer_app_id={auth_request.prefer_app_id}"
        
        # 查找AI配置
        ai_config_info = None
        if auth_request.ai_config_id:
            # 查找指定ID的配置
            for cfg in config.AI_CONFIGS:
                if cfg.get("id") == auth_request.ai_config_id:
                    ai_config_info = {
                        "id": cfg["id"],
                        "app_id": cfg["app_id"],
                        "description": cfg.get("description", ""),
                        "max_connections": cfg.get("max_connections", config.CONNECTION_CONFIG["default_max_connections"]),
                    }
                    break
        elif auth_request.prefer_app_id:
            # 查找指定app_id的配置
            cfg = config.get_ai_config_by_app_id(auth_request.prefer_app_id)
            if cfg:
                ai_config_info = {
                    "id": cfg.get("id", ""),
                    "app_id": cfg["app_id"],
                    "description": cfg.get("description", ""),
                    "max_connections": cfg.get("max_connections", config.CONNECTION_CONFIG["default_max_connections"]),
                }
        
        # 生成headers
        import uuid
        headers = {
            "X-Device-ID": auth_request.device_id,
            "X-Session-ID": str(uuid.uuid4()),
        }
        
        if ai_config_info:
            headers["X-AI-Config-ID"] = ai_config_info["id"]
        
        return DeviceAuthResponse(
            ws_url=ws_url,
            headers=headers,
            ai_config_info=ai_config_info
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"鉴权失败: {str(e)}")

@deviceController.websocket("/ws")
async def device_websocket(websocket: WebSocket):
    """设备WebSocket连接接口"""
    await websocket.accept()
    
    # 从查询参数获取认证信息
    query_params = websocket.query_params
    device_id = query_params.get("device_id")
    token = query_params.get("token")
    ai_config_id = query_params.get("ai_config_id")
    prefer_app_id = query_params.get("prefer_app_id")
    
    # 验证认证信息
    if not device_id or not token:
        await websocket.close(code=1008, reason="缺少认证信息")
        return
    
    # 验证token
    if not auth_service.validate_token(device_id, token):
        await websocket.close(code=1008, reason="认证失败")
        return
    
    # 查找AI配置
    ai_config = None
    if ai_config_id:
        # 查找指定ID的配置
        for cfg in config.AI_CONFIGS:
            if cfg.get("id") == ai_config_id:
                ai_config = cfg
                break
    elif prefer_app_id:
        # 查找指定app_id的配置
        ai_config = config.get_ai_config_by_app_id(prefer_app_id)
    
    # 如果没找到指定配置，使用负载均衡
    if not ai_config:
        ai_config = config.get_ai_config_by_load()
        if not ai_config:
            # 所有配置都达到上限
            error_msg = connection_manager._check_all_configs_limit()
            await websocket.close(code=1013, reason=f"AI服务不可用: {error_msg}")
            return
    
    # 连接设备，传入AI配置
    connection_id = await connection_manager.connect_device(websocket, device_id, ai_config)
    
    try:
        while True:
            # 接收设备消息
            data = await websocket.receive_bytes()
            
            # 转发到AI服务，使用连接ID而不是设备ID
            await connection_manager.forward_to_ai(connection_id, data)
    
    except WebSocketDisconnect:
        print(f"设备断开连接: connection_id={connection_id}")
    except Exception as e:
        print(f"处理设备消息时出错: {e}")
    finally:
        # 清理连接
        await connection_manager.disconnect_device(connection_id)

@deviceController.get("/health")
async def device_health():
    """健康检查"""
    stats = await connection_manager.get_connection_stats()
    return {
        "status": "healthy", 
        "service": "device_websocket",
        "stats": stats
    }

@deviceController.get("/configs")
async def get_ai_configs():
    """获取可用的AI配置"""
    configs = []
    for cfg in config.AI_CONFIGS:
        # 计算当前连接数
        current_connections = connection_manager.get_connections_count_by_app_id(cfg["app_id"])
        max_connections = cfg.get("max_connections", config.CONNECTION_CONFIG["default_max_connections"])
        
        configs.append({
            "id": cfg.get("id", ""),
            "app_id": cfg["app_id"],
            "description": cfg.get("description", ""),
            "current_connections": current_connections,
            "max_connections": max_connections,
            "available": current_connections < max_connections,
            "websocket_url": cfg.get("websocket_url", "wss://openspeech.bytedance.com/api/v3/realtime/dialogue"),
        })
    
    return {
        "configs": configs,
        "total": len(configs),
        "connection_config": config.CONNECTION_CONFIG,
    }