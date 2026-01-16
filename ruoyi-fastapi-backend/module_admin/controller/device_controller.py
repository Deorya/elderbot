# module_admin/controller/device_controller.py

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from module_admin.service.device_service import DeviceService
from module_admin.entity.vo.device_vo import AddDeviceModel, EditDeviceModel, DeviceModel
from utils.response_util import ResponseUtil
from config.get_db import get_db   # 👈 关键：必须导入 get_db


deviceController = APIRouter()


@deviceController.post("/add", response_model=DeviceModel)
async def add_device(
    device_data: AddDeviceModel,
    db: AsyncSession = Depends(get_db)
):
    result = await DeviceService.add_device(db, device_data)
    return ResponseUtil.success(model_content=result)


@deviceController.put("/edit", response_model=DeviceModel)
async def edit_device(
    device_data: EditDeviceModel,
    db: AsyncSession = Depends(get_db)
):
    result = await DeviceService.edit_device(db, device_data)
    return ResponseUtil.success(model_content=result)


@deviceController.delete("/delete/{device_id}")
async def delete_device(
    device_id: int,
    db: AsyncSession = Depends(get_db)
):
    await DeviceService.delete_device(db, device_id)
    return ResponseUtil.success(msg="删除成功")


@deviceController.get("/list", response_model=list[DeviceModel])
async def get_device_list(
    db: AsyncSession = Depends(get_db)
):
    devices = await DeviceService.get_device_list(db)
    return ResponseUtil.success(data=devices)