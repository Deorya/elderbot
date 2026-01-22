# module_s2s_new/controller/config_controller.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict
from pydantic import BaseModel

from config.get_db import get_db
from ..services.db_service import db_service
from ..utils.config import config
from utils.response_util import ResponseUtil

# 创建路由器
configController = APIRouter(
    prefix='/s2s/config', 
    tags=['S2S配置管理']
)

# 数据模型
class AiConfigCreate(BaseModel):
    """创建AI配置请求模型"""
    config_id: str
    app_id: str
    access_key: str
    resource_id: str
    app_key: str
    websocket_url: str = "wss://openspeech.bytedance.com/api/v3/realtime/dialogue"
    max_connections: int = 100
    description: str = ""
    is_active: bool = True
    priority: int = 0

class AiConfigUpdate(BaseModel):
    """更新AI配置请求模型"""
    app_id: str = None
    access_key: str = None
    resource_id: str = None
    app_key: str = None
    websocket_url: str = None
    max_connections: int = None
    description: str = None
    is_active: bool = None
    priority: int = None

@configController.get("/ai-configs", summary="获取所有AI配置")
async def get_ai_configs(
    db: AsyncSession = Depends(get_db)
):
    """获取所有AI配置"""
    try:
        configs = await db_service.get_all_ai_configs(db, active_only=False)
        return ResponseUtil.success(data={"configs": configs, "total": len(configs)})
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取配置失败: {str(e)}")

@configController.get("/ai-configs/{config_id}", summary="获取指定AI配置")
async def get_ai_config(
    config_id: str,
    db: AsyncSession = Depends(get_db)
):
    """获取指定AI配置"""
    try:
        config_data = await db_service.get_ai_config_by_id(db, config_id)
        if not config_data:
            return ResponseUtil.failure(msg=f"配置 {config_id} 不存在")
        return ResponseUtil.success(data=config_data)
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取配置失败: {str(e)}")

@configController.post("/ai-configs", summary="创建AI配置")
async def create_ai_config(
    config_data: AiConfigCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建AI配置"""
    try:
        success = await db_service.add_ai_config(db, config_data.dict())
        if not success:
            return ResponseUtil.failure(msg="配置已存在或创建失败")
        
        # 重新加载配置
        await config.reload_ai_configs(db)
        
        return ResponseUtil.success(msg="配置创建成功")
    except Exception as e:
        return ResponseUtil.failure(msg=f"创建配置失败: {str(e)}")

@configController.put("/ai-configs/{config_id}", summary="更新AI配置")
async def update_ai_config(
    config_id: str,
    update_data: AiConfigUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新AI配置"""
    try:
        # 过滤掉None值
        update_dict = {k: v for k, v in update_data.dict().items() if v is not None}
        
        success = await db_service.update_ai_config(db, config_id, update_dict)
        if not success:
            return ResponseUtil.failure(msg=f"配置 {config_id} 不存在")
        
        # 重新加载配置
        await config.reload_ai_configs(db)
        
        return ResponseUtil.success(msg="配置更新成功")
    except Exception as e:
        return ResponseUtil.failure(msg=f"更新配置失败: {str(e)}")

@configController.delete("/ai-configs/{config_id}", summary="删除AI配置")
async def delete_ai_config(
    config_id: str,
    db: AsyncSession = Depends(get_db)
):
    """删除AI配置"""
    try:
        success = await db_service.delete_ai_config(db, config_id)
        if not success:
            return ResponseUtil.failure(msg=f"配置 {config_id} 不存在")
        
        # 重新加载配置
        await config.reload_ai_configs(db)
        
        return ResponseUtil.success(msg="配置删除成功")
    except Exception as e:
        return ResponseUtil.failure(msg=f"删除配置失败: {str(e)}")

@configController.post("/reload", summary="重新加载配置")
async def reload_configs(
    db: AsyncSession = Depends(get_db)
):
    """重新加载所有配置"""
    try:
        await config.reload_ai_configs(db)
        return ResponseUtil.success(msg="配置重新加载成功", data={
            "config_count": len(config.AI_CONFIGS),
            "configs": config.AI_CONFIGS
        })
    except Exception as e:
        return ResponseUtil.failure(msg=f"重新加载配置失败: {str(e)}")

@configController.get("/current", summary="获取当前配置")
async def get_current_config():
    """获取当前内存中的配置"""
    try:
        return ResponseUtil.success(data={
            "ai_configs": config.AI_CONFIGS,
            "connection_config": config.CONNECTION_CONFIG,
            "device_tokens": config.DEVICE_TOKENS,
            "config_loaded": config._config_loaded
        })
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取当前配置失败: {str(e)}")