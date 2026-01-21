#dao/device_dao.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, or_
from sqlalchemy.orm import selectinload
from typing import Optional, List, Tuple
from datetime import datetime
from utils.log_util import logger
from ..entity.do.device_do import SysDevice, SysDeviceBindHistory


class DeviceDao:
    """设备数据访问层"""

    # dao/device_dao.py 中的 get_device_by_id 方法
    @staticmethod
    async def get_device_by_id(db: AsyncSession, device_id: int) -> Optional[SysDevice]:
        """根据ID获取设备"""
        try:
            query = select(SysDevice).where(
                SysDevice.device_id == device_id,
                SysDevice.is_deleted == 0
            )
            result = await db.execute(query)  # 确保这里是 await
            return result.scalars().first()
        except Exception as e:
            logger.error(f"获取设备失败 device_id={device_id}: {str(e)}")
            return None

    @staticmethod
    async def check_user_exists(db: AsyncSession, user_id: int) -> bool:
        """检查用户是否存在且未停用"""
        try:
            # 动态导入用户实体以避免循环导入
            from ..entity.do.user_do import SysUser

            query = select(SysUser).where(
                SysUser.user_id == user_id,
                SysUser.del_flag == '0',  # 未删除
                SysUser.status == '0'  # 正常状态（根据 user_dao.py，'0' 是正常）
            )
            result = await db.execute(query)
            user = result.scalar_one_or_none()
            return user is not None
        except Exception as e:
            logger.error(f"检查用户存在性失败: {str(e)}")
            return False

    @staticmethod
    async def get_device_by_sn(db: AsyncSession, sn: str) -> Optional[SysDevice]:
        """根据序列号获取设备"""
        query = select(SysDevice).where(
            SysDevice.sn == sn,
            SysDevice.is_deleted == 0
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_device_list(
            db: AsyncSession,
            device_name: Optional[str] = None,
            sn: Optional[str] = None,
            model: Optional[str] = None,
            status: Optional[int] = None,
            online_status: Optional[str] = None,
            user_id: Optional[int] = None,
            offset: int = 0,
            limit: int = 10
    ) -> Tuple[List[SysDevice], int]:
        """获取设备列表（只包含未删除的）"""
        # 构建查询条件
        conditions = [SysDevice.is_deleted == 0]

        if device_name:
            conditions.append(SysDevice.device_name.like(f"%{device_name}%"))
        if sn:
            conditions.append(SysDevice.sn.like(f"%{sn}%"))
        if model:
            conditions.append(SysDevice.model.like(f"%{model}%"))
        if status is not None:
            conditions.append(SysDevice.status == status)
        if online_status:
            conditions.append(SysDevice.online_status == online_status)
        if user_id is not None:
            conditions.append(SysDevice.user_id == user_id)

        # 查询总数
        count_query = select(func.count()).select_from(SysDevice).where(*conditions)
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # 查询数据
        data_query = (
            select(SysDevice)
            .where(*conditions)
            .order_by(SysDevice.create_time.desc())
            .offset(offset)
            .limit(limit)
        )

        result = await db.execute(data_query)
        devices = result.scalars().all()

        return devices, total

    @staticmethod
    async def get_all_device_list(
            db: AsyncSession,
            device_name: Optional[str] = None,
            sn: Optional[str] = None,
            model: Optional[str] = None,
            status: Optional[int] = None,
            online_status: Optional[str] = None,
            user_id: Optional[int] = None,
            offset: int = 0,
            limit: int = 10
    ) -> Tuple[List[SysDevice], int]:
        """获取所有设备列表（包含已删除的）"""
        # 构建查询条件
        conditions = []

        if device_name:
            conditions.append(SysDevice.device_name.like(f"%{device_name}%"))
        if sn:
            conditions.append(SysDevice.sn.like(f"%{sn}%"))
        if model:
            conditions.append(SysDevice.model.like(f"%{model}%"))
        if status is not None:
            conditions.append(SysDevice.status == status)
        if online_status:
            conditions.append(SysDevice.online_status == online_status)
        if user_id is not None:
            conditions.append(SysDevice.user_id == user_id)

        # 查询总数
        count_query = select(func.count()).select_from(SysDevice)
        if conditions:
            count_query = count_query.where(*conditions)
        total_result = await db.execute(count_query)
        total = total_result.scalar()

        # 查询数据
        data_query = select(SysDevice)
        if conditions:
            data_query = data_query.where(*conditions)
        data_query = data_query.order_by(SysDevice.create_time.desc()).offset(offset).limit(limit)

        result = await db.execute(data_query)
        devices = result.scalars().all()

        return devices, total

    @staticmethod
    async def create_device(db: AsyncSession, device_data: dict) -> SysDevice:
        """创建设备，支持手动指定device_id"""
        device = SysDevice(**device_data)

        # 如果提供了device_id，手动设置
        if 'device_id' in device_data and device_data['device_id'] is not None:
            device.device_id = device_data['device_id']

        db.add(device)
        await db.flush()  # 确保这里是 await
        await db.refresh(device)  # 添加这行以确保获取到所有字段（如自动生成的ID）
        return device

    @staticmethod
    async def check_device_id_exists(db: AsyncSession, device_id: int) -> bool:
        """检查device_id是否已存在"""
        query = select(SysDevice.device_id).where(
            SysDevice.device_id == device_id,
            SysDevice.is_deleted == 0
        )
        result = await db.execute(query)
        return result.scalar() is not None

    @staticmethod
    async def create_bind_history(db: AsyncSession, bind_data: dict) -> SysDeviceBindHistory:
        """创建设备绑定历史记录"""
        bind_history = SysDeviceBindHistory(**bind_data)
        db.add(bind_history)
        await db.flush()
        return bind_history

    @staticmethod
    async def update_device(db: AsyncSession, device_id: int, update_data: dict) -> bool:
        """更新设备"""
        query = (
            update(SysDevice)
            .where(SysDevice.device_id == device_id, SysDevice.is_deleted == 0)
            .values(**update_data)
        )
        result = await db.execute(query)
        return result.rowcount > 0

    @staticmethod
    async def soft_delete_device(
            db: AsyncSession,
            device_id: int,
            delete_reason: str,
            delete_by: int
    ) -> bool:
        """软删除设备"""
        query = (
            update(SysDevice)
            .where(SysDevice.device_id == device_id, SysDevice.is_deleted == 0)
            .values(
                is_deleted=1,
                delete_reason=delete_reason,
                delete_by=delete_by,
                delete_time=datetime.now(),
                update_by=delete_by,
                update_time=datetime.now()
            )
        )
        result = await db.execute(query)
        return result.rowcount > 0

    @staticmethod
    async def get_existing_sns(db: AsyncSession) -> List[str]:
        """获取所有已存在的序列号"""
        query = select(SysDevice.sn).where(SysDevice.is_deleted == 0)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def batch_create_devices(db: AsyncSession, devices_data: List[dict]) -> List[SysDevice]:
        """批量创建设备"""
        devices = [SysDevice(**data) for data in devices_data]
        db.add_all(devices)
        await db.flush()
        return devices

    @staticmethod
    async def update_bind_history(
            db: AsyncSession,
            device_id: int,
            user_id: int,
            unbind_time: datetime,
            reason: Optional[str] = None,
            operator_id: Optional[int] = None
    ) -> bool:
        """更新绑定历史记录（设置解绑时间）"""
        # 查找最近一条未解绑的记录
        query = (
            select(SysDeviceBindHistory)
            .where(
                SysDeviceBindHistory.device_id == device_id,
                SysDeviceBindHistory.user_id == user_id,
                SysDeviceBindHistory.unbind_time.is_(None)
            )
            .order_by(SysDeviceBindHistory.bind_time.desc())
            .limit(1)
        )

        result = await db.execute(query)
        bind_history = result.scalar_one_or_none()

        if bind_history:
            bind_history.unbind_time = unbind_time
            bind_history.reason = reason
            if operator_id:
                bind_history.operator_id = operator_id
            await db.flush()
            return True

        return False