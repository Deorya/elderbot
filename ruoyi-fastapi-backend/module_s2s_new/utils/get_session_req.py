# get_session_req.py
from typing import Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from ..models.device_persona import DevicePersonaConfig
from config.get_db import get_db

async def get_or_create_device_config(device_id: str, db: AsyncSession) -> DevicePersonaConfig:
    """获取或创建设备配置"""
    # 查询设备配置
    result = await db.execute(
        select(DevicePersonaConfig).where(DevicePersonaConfig.device_id == device_id)
    )
    device_config = result.scalar_one_or_none()
    
    # 如果设备配置不存在，创建默认配置
    if not device_config:
        default_config = {
            "device_id": device_id,
            "dialog_id": "",  # 默认为空
            "bot_name": "小微",  # 默认机器人名称
            "system_role": "你使用活泼灵动的女声，性格开朗，热爱生活。",  # 默认系统角色
            "speaking_style": "你的说话风格简洁明了，语速适中，语调自然。",  # 默认对话风格
            "speaker": "zh_female_vv_jupiter_bigtts",  # 默认说话人
            "city": "北京",  # 默认城市
            "is_active": True,  # 默认启用
            "version": 1  # 默认版本
        }
        
        device_config = DevicePersonaConfig(**default_config)
        db.add(device_config)
        await db.commit()
        await db.refresh(device_config)
        print(f"✅ 为设备 {device_id} 创建了默认配置并保存到数据库")
    
    return device_config

async def generate_start_session_req(device_id: str) -> Dict[str, Any]:
    """
    根据设备ID生成start_session_req配置
    从数据库中读取设备配置，如果不存在则创建默认配置
    返回: start_session_req配置字典
    """
    # 获取数据库会话
    db_gen = get_db()
    db = await anext(db_gen)
    
    try:
        # 获取或创建设备配置
        device_config = await get_or_create_device_config(device_id, db)
        
        # 构建配置字典
        start_session_req = {
            "asr": {
                "extra": {
                    "end_smooth_window_ms": 1500
                }
            },
            "tts": {
                "speaker": device_config.speaker,
                "audio_config": {
                    "channel": 1,
                    "format": "pcm",
                    "sample_rate": 24000
                }
            },
            "dialog": {
                "bot_name": device_config.bot_name,
                "system_role": device_config.system_role or "你使用活泼灵动的女声，性格开朗，热爱生活。",
                "speaking_style": device_config.speaking_style or "你的说话风格简洁明了，语速适中，语调自然。",
                "location": {
                    "city": device_config.city
                },
                "extra": {
                    "strict_audit": False,
                    "input_mod": "audio",
                    "model": "O",
                    "recv_timeout": 10
                }
            }
        }
        
        # 如果dialog_id不为空，添加到配置中
        if device_config.dialog_id:
            start_session_req["dialog"]["dialog_id"] = device_config.dialog_id
        
        return start_session_req
        
    except Exception as e:
        print(f"❌ 获取设备配置时出错: {e}")
        # 发生错误时返回默认配置
        return get_default_start_session_req()
    finally:
        # 确保数据库连接关闭
        await db.close()

def get_default_start_session_req() -> Dict[str, Any]:
    """返回默认的start_session_req配置"""
    return {
        "asr": {
            "extra": {
                "end_smooth_window_ms": 1500
            }
        },
        "tts": {
            "speaker": "zh_female_vv_jupiter_bigtts",
            "audio_config": {
                "channel": 1,
                "format": "pcm",
                "sample_rate": 24000
            }
        },
        "dialog": {
            "bot_name": "豆包",
            "system_role": "你使用活泼灵动的女声，性格开朗，热爱生活。",
            "speaking_style": "你的说话风格简洁明了，语速适中，语调自然。",
            "location": {
                "city": "北京"
            },
            "extra": {
                "strict_audit": False,
                "input_mod": "audio",
                "model": "O",
                "recv_timeout": 10
            }
        }
    }

# 同步版本，方便在非异步上下文中使用
def generate_start_session_req_sync(device_id: str) -> Dict[str, Any]:
    """
    同步版本的generate_start_session_req
    注意：这个函数会创建新的事件循环
    """
    import asyncio
    
    try:
        # 尝试获取当前事件循环
        loop = asyncio.get_event_loop()
    except RuntimeError:
        # 如果没有事件循环，创建新的
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(generate_start_session_req(device_id))