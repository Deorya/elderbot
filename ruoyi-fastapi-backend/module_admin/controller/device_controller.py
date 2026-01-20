# module_admin/controller/device_controller.py

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Body
from sqlalchemy.ext.asyncio import AsyncSession
from module_admin.service.device_service import DeviceService
from module_admin.entity.vo.device_vo import AddDeviceModel, EditDeviceModel, DeviceModel
from config.get_db import get_db
import pandas as pd
import io


deviceController = APIRouter(prefix='/device')


@deviceController.post("/add")
async def add_device(
    device_data: AddDeviceModel,
    db: AsyncSession = Depends(get_db)
):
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
    result = await DeviceService.edit_device(db, device_data, update_by=1)
    return {
        "code": 200,
        "msg": "修改成功",
        "data": result.dict()
    }


# ✅ 修改删除接口：接收 reason
@deviceController.delete("/delete/{device_id}")
async def delete_device(
    device_id: int,
    reason: str = Body(..., embed=True),  # 前端传 { "reason": "xxx" }
    db: AsyncSession = Depends(get_db)
):
    # 操作人先写死为 1（后续用 JWT 替换）
    operator_id = 1
    await DeviceService.delete_device(db, device_id, reason=reason, operator_id=operator_id)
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


@deviceController.post("/import")
async def import_devices(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    # 校验文件类型
    if not file.filename.lower().endswith(('.csv', '.xlsx')):
        raise HTTPException(status_code=400, detail="仅支持 .csv 或 .xlsx 文件")

    try:
        contents = await file.read()
        if file.filename.lower().endswith('.xlsx'):
            df = pd.read_excel(io.BytesIO(contents))
        else:
            df = pd.read_csv(io.BytesIO(contents), encoding='utf-8')
    except UnicodeDecodeError:
        # 尝试 gbk（中文 Windows 常见）
        try:
            contents = await file.read()
            df = pd.read_csv(io.BytesIO(contents), encoding='gbk')
        except Exception as e2:
            raise HTTPException(status_code=400, detail=f"CSV 编码错误，仅支持 UTF-8 或 GBK: {str(e2)}")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文件解析失败: {str(e)}")

    # 检查必填列
    required_columns = ['device_name', 'sn']
    missing_cols = [col for col in required_columns if col not in df.columns]
    if missing_cols:
        raise HTTPException(status_code=400, detail=f"缺少必要列: {', '.join(missing_cols)}")

    success_count = 0
    error_list = []

    for idx, row in df.iterrows():
        try:
            # 必填字段
            device_name = str(row['device_name']).strip()
            sn = str(row['sn']).strip()
            if not device_name or not sn:
                raise ValueError("device_name 和 sn 不能为空")

            # 可选字段处理
            model = row.get('model')
            model = str(model).strip() if pd.notna(model) and str(model).lower() not in ('nan', 'none', '') else None

            status = int(row.get('status', 0)) if pd.notna(row.get('status')) else 0
            online_status = str(row.get('online_status', 'offline')).strip()
            allow_access = int(row.get('allow_access', 1)) if pd.notna(row.get('allow_access')) else 1

            user_id_raw = row.get('user_id')
            user_id = int(user_id_raw) if pd.notna(user_id_raw) and str(user_id_raw).strip() not in ('', 'nan', 'None') else None

            # 构造模型
            device_data = AddDeviceModel(
                device_name=device_name,
                sn=sn,
                model=model,
                status=status,
                online_status=online_status,
                allow_access=allow_access,
                user_id=user_id
            )

            # 调用服务层
            await DeviceService.add_device(db, device_data, create_by=1)
            success_count += 1

        except Exception as e:
            error_list.append(f"第{idx + 2}行错误: {str(e)[:150]}")

    # 返回结果
    if error_list:
        return {
            "code": 207,
            "msg": f"成功导入 {success_count} 条，失败 {len(error_list)} 条",
            "data": {"errors": error_list[:10]}
        }
    else:
        return {
            "code": 200,
            "msg": f"全部 {success_count} 条设备导入成功！",
            "data": {}
        }