# module_s2s_new/services/db_service.py
from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc

from ..models.ai_config_model import AiServiceConfig


class DatabaseService:
    """数据库服务类"""
    
    @staticmethod
    async def get_all_ai_configs(db: AsyncSession, active_only: bool = True) -> List[Dict]:
        """获取所有AI配置"""
        try:
            query = select(AiServiceConfig)
            if active_only:
                query = query.where(AiServiceConfig.is_active == True)
            query = query.order_by(desc(AiServiceConfig.priority), AiServiceConfig.id)
            
            result = await db.execute(query)
            configs = result.scalars().all()
            
            return [config.to_dict() for config in configs]
        except Exception as e:
            print(f"获取AI配置失败: {e}")
            return []
    
    @staticmethod
    async def get_ai_config_by_id(db: AsyncSession, config_id: str) -> Optional[Dict]:
        """根据配置ID获取AI配置"""
        try:
            query = select(AiServiceConfig).where(
                AiServiceConfig.config_id == config_id,
                AiServiceConfig.is_active == True
            )
            result = await db.execute(query)
            config = result.scalar_one_or_none()
            return config.to_dict() if config else None
        except Exception as e:
            print(f"获取AI配置失败 (ID={config_id}): {e}")
            return None
    
    @staticmethod
    async def get_ai_config_by_app_id(db: AsyncSession, app_id: str) -> Optional[Dict]:
        """根据app_id获取AI配置"""
        try:
            query = select(AiServiceConfig).where(
                AiServiceConfig.app_id == app_id,
                AiServiceConfig.is_active == True
            ).order_by(desc(AiServiceConfig.priority))
            
            result = await db.execute(query)
            config = result.scalar_one_or_none()
            return config.to_dict() if config else None
        except Exception as e:
            print(f"获取AI配置失败 (app_id={app_id}): {e}")
            return None
    
    @staticmethod
    async def add_ai_config(db: AsyncSession, config_data: Dict) -> bool:
        """添加AI配置"""
        try:
            # 检查是否已存在
            existing = await db.execute(
                select(AiServiceConfig).where(
                    AiServiceConfig.config_id == config_data["config_id"]
                )
            )
            if existing.scalar_one_or_none():
                return False
            
            # 创建新配置
            config = AiServiceConfig(**config_data)
            db.add(config)
            await db.commit()
            await db.refresh(config)
            return True
        except Exception as e:
            await db.rollback()
            print(f"添加AI配置失败: {e}")
            return False
    
    @staticmethod
    async def update_ai_config(db: AsyncSession, config_id: str, update_data: Dict) -> bool:
        """更新AI配置"""
        try:
            query = select(AiServiceConfig).where(AiServiceConfig.config_id == config_id)
            result = await db.execute(query)
            config = result.scalar_one_or_none()
            
            if not config:
                return False
            
            # 更新字段
            for key, value in update_data.items():
                if hasattr(config, key):
                    setattr(config, key, value)
            
            await db.commit()
            await db.refresh(config)
            return True
        except Exception as e:
            await db.rollback()
            print(f"更新AI配置失败: {e}")
            return False
    
    @staticmethod
    async def delete_ai_config(db: AsyncSession, config_id: str) -> bool:
        """删除AI配置"""
        try:
            query = select(AiServiceConfig).where(AiServiceConfig.config_id == config_id)
            result = await db.execute(query)
            config = result.scalar_one_or_none()
            
            if not config:
                return False
            
            await db.delete(config)
            await db.commit()
            return True
        except Exception as e:
            await db.rollback()
            print(f"删除AI配置失败: {e}")
            return False


# 全局实例
db_service = DatabaseService()