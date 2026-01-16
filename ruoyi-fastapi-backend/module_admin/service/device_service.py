# module_admin/service/device_service.py

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from module_admin.entity.do.device_do import SysDevice
from module_admin.entity.vo.device_vo import AddDeviceModel, EditDeviceModel, DeviceModel
from exceptions.exception import ServiceException  # ✅ 正确导入


class DeviceService:

    @staticmethod
    async def add_device(db: AsyncSession, device_data: AddDeviceModel) -> DeviceModel:
        if await DeviceService.is_sn_exist(db, device_data.sn):
            raise ServiceException(message="设备SN已存在")  # ✅ 正确用法

        new_device = SysDevice(**device_data.dict())
        db.add(new_device)
        await db.commit()
        await db.refresh(new_device)
        return DeviceModel.from_orm(new_device)

    @staticmethod
    async def edit_device(db: AsyncSession, device_data: EditDeviceModel) -> DeviceModel:
        result = await db.execute(
            select(SysDevice).where(SysDevice.device_id == device_data.device_id)
        )
        device = result.scalar_one_or_none()
        if not device:
            raise ServiceException(message="设备不存在")  # ✅ 正确用法

        for key, value in device_data.dict(exclude_unset=True).items():
            if hasattr(device, key):
                setattr(device, key, value)

        await db.commit()
        await db.refresh(device)
        return DeviceModel.from_orm(device)

    @staticmethod
    async def delete_device(db: AsyncSession, device_id: int):
        result = await db.execute(
            select(SysDevice).where(SysDevice.device_id == device_id)
        )
        device = result.scalar_one_or_none()
        if not device:
            raise ServiceException(message="设备不存在")  # ✅ 正确用法
        await db.delete(device)
        await db.commit()

    @staticmethod
    async def get_device_list(db: AsyncSession) -> list[DeviceModel]:
        result = await db.execute(select(SysDevice))
        devices = result.scalars().all()
        return [DeviceModel.from_orm(device) for device in devices]

    @staticmethod
    async def is_sn_exist(db: AsyncSession, sn: str, exclude_id: int = None) -> bool:
        query = select(1).where(SysDevice.sn == sn)
        if exclude_id is not None:
            query = query.where(SysDevice.device_id != exclude_id)
        result = await db.execute(query)
        return result.scalar() is not None