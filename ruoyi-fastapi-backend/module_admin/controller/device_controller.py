# module_admin/controller/device_controller.py

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from module_admin.service.device_service import DeviceService
from module_admin.entity.vo.device_vo import AddDeviceModel, EditDeviceModel, DeviceModel
from config.get_db import get_db


deviceController = APIRouter(prefix='/device')


@deviceController.post("/add")
async def add_device(
    device_data: AddDeviceModel,
    db: AsyncSession = Depends(get_db)
):
    # 临时：创建人固定为用户ID=1（等有登录后再改）
    result = await DeviceService.add_device(db, device_data, create_by=1)
    return {
        "code": 200,
        "msg": "新增成功",
        "data": result.dict()
    }


@deviceController.put("/edit")
async def edit_device(
    device_data: EditDeviceModel,
    db: AsyncSession = Depends(get_db)
):
    # 临时：更新人固定为用户ID=1
    result = await DeviceService.edit_device(db, device_data, update_by=1)
    return {
        "code": 200,
        "msg": "修改成功",
        "data": result.dict()
    }


@deviceController.delete("/delete/{device_id}")
async def delete_device(
    device_id: int,
    db: AsyncSession = Depends(get_db)
):
    await DeviceService.delete_device(db, device_id)
    return {
        "code": 200,
        "msg": "删除成功",
        "data": {}
    }


@deviceController.get("/list")
async def get_device_list(
    db: AsyncSession = Depends(get_db)
):
    devices = await DeviceService.get_device_list(db)
    return {
        "code": 200,
        "msg": "success",
        "data": {
            "list": [device.dict() for device in devices]
        }
    }