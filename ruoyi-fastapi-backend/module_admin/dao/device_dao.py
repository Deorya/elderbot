# dao/device_dao.py
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func
from typing import Optional, List, Tuple
from datetime import datetime
from utils.log_util import logger
from ..entity.do.device_do import SysDevice, SysDeviceBindHistory, DevicePersonaConfigDO  # ✅ 已修正


class DeviceDao:
    """设备数据访问层"""

    @staticmethod
    async def get_device_by_id(db: AsyncSession, device_id: int) -> Optional[SysDevice]:
        """根据ID获取设备（仅未删除）"""
        try:
            query = select(SysDevice).where(
                SysDevice.device_id == device_id,
                SysDevice.is_deleted == 0
            )
            result = await db.execute(query)
            return result.scalars().first()
        except Exception as e:
            logger.error(f"获取设备失败 device_id={device_id}: {str(e)}")
            return None

    @staticmethod
    async def get_device_by_sn(db: AsyncSession, sn: str) -> Optional[SysDevice]:
        """根据序列号获取设备（仅未删除）"""
        query = select(SysDevice).where(
            SysDevice.sn == sn,
            SysDevice.is_deleted == 0
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def check_device_id_exists(db: AsyncSession, device_id: int) -> bool:
        """检查device_id是否已存在（仅未删除）"""
        query = select(SysDevice.device_id).where(
            SysDevice.device_id == device_id,
            SysDevice.is_deleted == 0
        )
        result = await db.execute(query)
        return result.scalar() is not None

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

        # 如果提供了device_id，手动设置（需确保模型支持）
        if 'device_id' in device_data and device_data['device_id'] is not None:
            device.device_id = device_data['device_id']

        db.add(device)
        await db.flush()
        await db.refresh(device)
        return device

    @staticmethod
    async def create_bind_history(db: AsyncSession, bind_data: dict) -> SysDeviceBindHistory:
        """创建设备绑定历史记录"""
        bind_history = SysDeviceBindHistory(**bind_data)
        db.add(bind_history)
        await db.flush()
        return bind_history

    @staticmethod
    async def update_device(db: AsyncSession, device_id: int, update_data: dict) -> bool:
        """更新设备（仅未删除）"""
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
        """获取所有已存在的序列号（仅未删除）"""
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
            if operator_id is not None:
                bind_history.operator_id = operator_id
            await db.flush()
            return True

        return False

    @staticmethod
    async def check_user_exists(db: AsyncSession, user_id: int) -> bool:
        """检查用户是否存在且未停用（避免循环导入）"""
        try:
            from ..entity.do.user_do import SysUser
            query = select(SysUser).where(
                SysUser.user_id == user_id,
                SysUser.del_flag == '0',
                SysUser.status == '0'
            )
            result = await db.execute(query)
            return result.scalar_one_or_none() is not None
        except Exception as e:
            logger.error(f"检查用户存在性失败: {str(e)}")
            return False

    # ========== 新增：设备人设配置 DAO（2026年1月新增）==========
    @staticmethod
    async def get_device_persona_config_by_device_id(
        db: AsyncSession, device_id: str
    ) -> Optional[DevicePersonaConfigDO]:  # ✅ 类型注解修正
        """根据设备ID获取个性化配置"""
        try:
            query = select(DevicePersonaConfigDO).where(  # ✅ 查询对象修正
                DevicePersonaConfigDO.device_id == device_id
            )
            result = await db.execute(query)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"DAO 获取设备人设配置失败 (device_id={device_id}): {str(e)}")
            raise

    @staticmethod
    async def create_device_persona_config(
        db: AsyncSession, config_data: dict
    ) -> DevicePersonaConfigDO:  # ✅ 返回类型修正
        """创建设备人设配置"""
        config = DevicePersonaConfigDO(**config_data)  # ✅ 实例化修正
        db.add(config)
        await db.flush()
        await db.refresh(config)
        return config

    @staticmethod
    async def update_device_persona_config(
        db: AsyncSession, device_id: str, update_data: dict
    ) -> DevicePersonaConfigDO:  # ✅ 返回类型修正
        """更新设备人设配置（调用方需确保 version 乐观锁校验）"""
        query = (
            update(DevicePersonaConfigDO)  # ✅ 更新对象修正
            .where(DevicePersonaConfigDO.device_id == device_id)
            .values(**update_data)
        )
        await db.execute(query)

        # 重新查询返回完整对象
        result = await db.execute(
            select(DevicePersonaConfigDO).where(DevicePersonaConfigDO.device_id == device_id)  # ✅ 查询修正
        )
        updated = result.scalar_one_or_none()
        if not updated:
            raise RuntimeError("更新后未找到配置记录")
        return updated