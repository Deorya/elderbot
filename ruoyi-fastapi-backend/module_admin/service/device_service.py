# module_admin/service/device_service.py

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from module_admin.entity.do.device_do import SysDevice
from module_admin.entity.vo.device_vo import AddDeviceModel, EditDeviceModel, DeviceModel
from exceptions.exception import ServiceException
from datetime import datetime


class DeviceService:

    @staticmethod
    async def add_device(db: AsyncSession, device_data: AddDeviceModel, create_by: int) -> DeviceModel:
        if await DeviceService.is_sn_exist(db, device_data.sn):
            raise ServiceException(message="设备SN已存在")

        bind_time = datetime.utcnow() if device_data.user_id is not None else None

        new_device = SysDevice(
            device_name=device_data.device_name,
            sn=device_data.sn,
            model=device_data.model,
            status=device_data.status,
            online_status=device_data.online_status,
            allow_access=device_data.allow_access,
            user_id=device_data.user_id,
            create_by=create_by,
            create_time=datetime.utcnow(),
            update_by=create_by,
            update_time=datetime.utcnow(),
            bind_time=bind_time
        )
        db.add(new_device)
        await db.commit()
        await db.refresh(new_device)
        return DeviceModel.model_validate(new_device)

    @staticmethod
    async def edit_device(db: AsyncSession, device_data: EditDeviceModel, update_by: int = None) -> DeviceModel:
        result = await db.execute(
            select(SysDevice).where(SysDevice.device_id == device_data.device_id)
        )
        device = result.scalar_one_or_none()
        if not device:
            raise ServiceException(message="设备不存在")

        # 获取原始 user_id（用于判断是否首次绑定）
        original_user_id = device.user_id

        # ✅ 只更新前端实际传入的字段（排除 device_id）
        update_data = device_data.model_dump(exclude_unset=True, exclude={'device_id'})
        for key, value in update_data.items():
            if hasattr(device, key):
                setattr(device, key, value)

        # 设置更新人和时间
        if update_by is not None:
            device.update_by = update_by
        device.update_time = datetime.utcnow()

        # 🔑 仅当从“未绑定”变为“已绑定”时记录 bind_time
        if device.user_id is not None and original_user_id is None:
            device.bind_time = datetime.utcnow()

        await db.commit()
        await db.refresh(device)
        return DeviceModel.model_validate(device)

    # ✅ 修改 delete_device：支持 reason 和 operator_id
    @staticmethod
    async def delete_device(db: AsyncSession, device_id: int, reason: str, operator_id: int):
        result = await db.execute(
            select(SysDevice).where(SysDevice.device_id == device_id)
        )
        device = result.scalar_one_or_none()
        if not device:
            raise ServiceException(message="设备不存在")

        # 🔒 软删除：不删数据，只标记状态
        device.is_deleted = 1
        device.delete_reason = reason
        device.delete_by = operator_id
        device.delete_time = datetime.utcnow()

        await db.commit()
        await db.refresh(device)

    @staticmethod
    async def get_device_list(db: AsyncSession) -> list[DeviceModel]:
        # ✅ 默认只查未删除的设备
        result = await db.execute(
            select(SysDevice).where(SysDevice.is_deleted == 0)
        )
        devices = result.scalars().all()
        return [DeviceModel.model_validate(device) for device in devices]

    @staticmethod
    async def is_sn_exist(db: AsyncSession, sn: str, exclude_id: int = None) -> bool:
        query = select(1).where(SysDevice.sn == sn).where(SysDevice.is_deleted == 0)
        if exclude_id is not None:
            query = query.where(SysDevice.device_id != exclude_id)
        result = await db.execute(query)
        return result.scalar() is not None