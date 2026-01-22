# module_s2s_new/services/auth_service.py
from typing import Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_
from datetime import datetime

from ..models.device_model import SysDevice


class AuthService:
    """认证服务"""
    
    @staticmethod
    async def validate_device(
        db: AsyncSession, 
        device_id: str, 
        token: str
    ) -> tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """
        验证设备token
        
        Args:
            db: 数据库会话
            device_id: 设备ID
            token: 设备token
            
        Returns:
            tuple: (是否验证通过, 设备信息字典, 错误消息)
        """
        try:
            # 将device_id转换为整数（如果可能）
            try:
                device_id_int = int(device_id)
            except ValueError:
                return False, None, f"设备ID格式错误: {device_id}"
            
            # 查询设备
            query = select(SysDevice).where(
                and_(
                    SysDevice.device_id == device_id_int,
                    SysDevice.is_deleted == 0  # 未删除
                )
            )
            result = await db.execute(query)
            device = result.scalar_one_or_none()
            
            if not device:
                return False, None, f"设备不存在: {device_id}"
            
            # 检查设备状态
            if not device.can_access():
                return False, None, "设备不可用或被禁用"
            
            # 检查token
            if not device.token:
                return False, None, "设备未设置访问令牌"
            
            if device.token != token:
                return False, None, "访问令牌无效"
            
            # 检查token是否过期
            if not device.is_token_valid():
                return False, None, "访问令牌已过期"
            
            # 更新设备在线状态（可选）
            # device.online_status = "online"
            # await db.commit()
            
            return True, device.to_dict(), None
            
        except Exception as e:
            return False, None, f"认证失败: {str(e)}"
    
    @staticmethod
    async def update_device_online_status(
        db: AsyncSession,
        device_id: str,
        online_status: str = "online"
    ) -> bool:
        """更新设备在线状态"""
        try:
            device_id_int = int(device_id)
            query = select(SysDevice).where(
                and_(
                    SysDevice.device_id == device_id_int,
                    SysDevice.is_deleted == 0
                )
            )
            result = await db.execute(query)
            device = result.scalar_one_or_none()
            
            if not device:
                return False
            
            device.online_status = online_status
            device.update_time = datetime.now()
            await db.commit()
            return True
            
        except Exception:
            return False

# 全局实例
auth_service = AuthService()