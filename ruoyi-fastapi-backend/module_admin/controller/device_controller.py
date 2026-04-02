# device_controller.py
from fastapi import APIRouter, Depends, UploadFile, File, Query, Request, HTTPException, Body
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import jwt
from config.env import JwtConfig
from config.get_db import get_db
from ..entity.vo.device_vo import (
    DeviceQueryVO, DeviceDeleteVO, DeviceResponseVO,
    DeviceCreateRequestVO, DeviceUpdateVO,
    DevicePersonaConfigVO, DevicePersonaConfigResponseVO
)
from ..service.device_service import DeviceService
from ..dao.device_dao import DeviceDao
from ..dao.user_dao import UserDao
from utils.response_util import ResponseUtil
from utils.log_util import logger

# 注意：主应用应在 server.py 中通过 prefix="/dev-api" 包裹此 router
deviceController = APIRouter(prefix="/device")


async def get_token_from_request(request: Request) -> str:
    """
    从请求中提取 token
    1. 从 Cookie 中获取 Admin-Token
    2. 从 Authorization 头获取 Bearer token
    """
    # 1. 从 Cookie 中获取 Admin-Token
    admin_token_cookie = request.cookies.get("Admin-Token")
    if admin_token_cookie:
        return admin_token_cookie

    # 2. 从 Authorization 头获取
    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.split(" ")[1]

    # 3. 直接尝试获取 Admin-Token 头（非标准）
    admin_token_header = request.headers.get("Admin-Token")
    if admin_token_header:
        return admin_token_header

    raise HTTPException(status_code=401, detail="未提供认证凭证")


def get_user_id_from_token(token: str) -> int:
    """
    直接从 token 解析用户ID
    """
    try:
        # 解码 token
        payload = jwt.decode(token, JwtConfig.jwt_secret_key, algorithms=[JwtConfig.jwt_algorithm])
        user_id = payload.get('user_id')

        if not user_id:
            raise HTTPException(status_code=401, detail="无效的token")

        return int(user_id)

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="token已过期")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="无效的token")


@deviceController.get("/list", summary="获取设备列表")
async def get_device_list(
        request: Request,
        device_name: Optional[str] = Query(None, description="设备名称"),
        sn: Optional[str] = Query(None, description="序列号"),
        model: Optional[str] = Query(None, description="设备型号"),
        status: Optional[int] = Query(None, description="状态"),
        online_status: Optional[str] = Query(None, description="在线状态"),
        user_id: Optional[int] = Query(None, description="绑定用户ID"),
        include_deleted: bool = Query(False, description="是否包含已删除的设备"),
        page_num: int = Query(1, ge=1, description="页码"),
        page_size: int = Query(10, ge=1, le=100, description="每页数量"),
        db: AsyncSession = Depends(get_db),
):
    """
    获取设备分页列表
    """
    try:
        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 3. 构建查询对象
        query = DeviceQueryVO(
            device_name=device_name,
            sn=sn,
            model=model,
            status=status,
            online_status=online_status,
            user_id=user_id,
            page_num=page_num,
            page_size=page_size
        )

        device_service = DeviceService(db)
        result = await device_service.get_device_list(query, include_deleted)

        return ResponseUtil.success(data=result.dict())

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except Exception as e:
        logger.error(f"获取设备列表失败: {str(e)}")
        return ResponseUtil.error(msg="获取设备列表失败")


@deviceController.post("/add", summary="添加设备")
async def add_device(
        request: Request,
        device_data: DeviceCreateRequestVO,
        db: AsyncSession = Depends(get_db),
):
    """
    添加新设备

    设备创建时不强制绑定用户，user_id 为可选字段
    如果提供了 user_id，则自动绑定该用户并记录绑定时间

    必需字段：
    - device_id: 设备ID
    - device_name: 设备名称
    - sn: 序列号（唯一）

    可选字段：
    - model: 设备型号
    - status: 状态（0停用 1正常，默认1）
    - online_status: 在线状态（默认offline）
    - allow_access: 是否允许访问（0否 1是，默认1）
    - user_id: 绑定用户ID（可选）
    """
    try:
        logger.info(f"开始添加设备: {device_data.dict()}")

        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 2. 从 token 解析用户ID
        operator_id = get_user_id_from_token(token)
        logger.info(f"操作人ID: {operator_id}")

        # 3. 检查用户是否存在（如果提供了user_id）
        if device_data.user_id:
            logger.info(f"检查用户 {device_data.user_id} 是否存在")
            user_exists = await DeviceDao.check_user_exists(db, device_data.user_id)
            if not user_exists:
                logger.warning(f"用户ID {device_data.user_id} 不存在或已停用")
                return ResponseUtil.error(msg=f"用户ID {device_data.user_id} 不存在或已停用")

        # 4. 调用服务层创建设备
        device_service = DeviceService(db)
        logger.info(f"调用 DeviceService.create_device")
        created_device = await device_service.create_device(device_data, operator_id)
        logger.info(f"设备创建成功: device_id={created_device.device_id}")

        return ResponseUtil.success(
            data=created_device.dict(),
            msg="设备添加成功"
        )

    except HTTPException as e:
        logger.error(f"HTTP异常: {e.detail}")
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        logger.error(f"业务逻辑错误: {str(e)}")
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"添加设备失败: {str(e)}", exc_info=True)  # exc_info=True 会打印完整的堆栈跟踪
        return ResponseUtil.error(msg="添加设备失败")


@deviceController.delete("/delete/{device_id}", summary="删除设备")
async def delete_device(
        request: Request,
        device_id: int,
        delete_data: DeviceDeleteVO,
        db: AsyncSession = Depends(get_db),
):
    """
    软删除设备
    """
    try:
        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 2. 从 token 解析用户ID
        operator_id = get_user_id_from_token(token)

        device_service = DeviceService(db)
        success_flag = await device_service.delete_device(
            device_id=device_id,
            delete_data=delete_data,
            operator_id=operator_id
        )

        if success_flag:
            return ResponseUtil.success(msg="删除成功")
        else:
            return ResponseUtil.error(msg="设备不存在或删除失败")

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        # 处理业务逻辑错误，如序列号重复
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"添加设备失败: {str(e)}", exc_info=True)
        return ResponseUtil.error(msg="添加设备失败")


@deviceController.put("/update/{device_id}", summary="更新设备信息")
async def update_device(
        request: Request,
        device_id: int,
        update_data: DeviceUpdateVO,
        db: AsyncSession = Depends(get_db),
):
    """
    更新设备信息
    可以修改：设备名称、型号、状态、在线状态、启停控制、绑定用户
    绑定用户时会自动更新绑定历史记录
    """
    try:
        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 2. 从 token 解析用户ID
        operator_id = get_user_id_from_token(token)

        device_service = DeviceService(db)

        # 3. 检查用户是否存在（如果提供了user_id）
        if update_data.user_id:
            user_exists = await DeviceDao.check_user_exists(db, update_data.user_id)
            if not user_exists:
                return ResponseUtil.error(msg=f"用户ID {update_data.user_id} 不存在或已停用")

        # 4. 调用服务层更新设备
        updated_device = await device_service.update_device(
            device_id=device_id,
            update_data=update_data,
            operator_id=operator_id
        )

        if updated_device:
            return ResponseUtil.success(
                data=updated_device.dict(),
                msg="设备更新成功"
            )
        else:
            return ResponseUtil.error(msg="设备不存在或更新失败")

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"更新设备失败: {str(e)}")
        return ResponseUtil.error(msg="更新设备失败")


@deviceController.post("/import", summary="导入设备")
async def import_devices(
        request: Request,
        file: UploadFile = File(..., description="设备数据文件（CSV/Excel）"),
        db: AsyncSession = Depends(get_db),
):
    """
    从CSV或Excel文件导入设备数据
    """
    try:
        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 2. 从 token 解析用户ID
        operator_id = get_user_id_from_token(token)

        # 检查文件类型
        if not file.filename:
            return ResponseUtil.error(msg="文件名为空")

        if not (file.filename.endswith('.csv') or
                file.filename.endswith('.xlsx') or
                file.filename.endswith('.xls')):
            return ResponseUtil.error(msg="仅支持 CSV 和 Excel 文件")

        # 读取文件内容
        content = await file.read()
        if not content:
            return ResponseUtil.error(msg="文件内容为空")

        device_service = DeviceService(db)
        result = await device_service.import_devices_from_file(
            file_content=content,
            filename=file.filename,
            operator_id=operator_id
        )

        return ResponseUtil.success(
            data=result.dict(),
            msg=f"导入完成，成功 {result.success_count} 条，失败 {result.fail_count} 条"
        )

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"导入设备失败: {str(e)}")
        return ResponseUtil.error(msg=f"导入失败: {str(e)}")


@deviceController.get("/{device_id}", summary="获取设备详情")
async def get_device_detail(
        request: Request,
        device_id: int,
        db: AsyncSession = Depends(get_db),
):
    """
    根据ID获取设备详情
    """
    try:
        # 验证 token（可选）
        token = await get_token_from_request(request)
        # 如果您需要记录操作人，可以获取：operator_id = get_user_id_from_token(token)

        device = await DeviceDao.get_device_by_id(db, device_id)

        if device:
            device_vo = DeviceResponseVO.from_orm(device)
            return ResponseUtil.success(data=device_vo.dict())
        else:
            return ResponseUtil.error(msg="设备不存在或已被删除")

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except Exception as e:
        logger.error(f"获取设备详情失败: {str(e)}")
        return ResponseUtil.error(msg="获取设备详情失败")


@deviceController.post("/bind/{device_id}", summary="绑定用户到设备")
async def bind_user_to_device(
        request: Request,
        device_id: int,
        user_id: int,
        db: AsyncSession = Depends(get_db)
):
    """将用户绑定到设备"""
    try:
        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 2. 从 token 解析操作人ID
        operator_id = get_user_id_from_token(token)

        # 3. 检查用户是否存在
        user_exists = await DeviceDao.check_user_exists(db, user_id)
        if not user_exists:
            return ResponseUtil.error(msg=f"用户ID {user_id} 不存在或已停用")

        device_service = DeviceService(db)
        success = await device_service.bind_user_to_device(
            device_id=device_id,
            user_id=user_id,
            operator_id=operator_id
        )

        if success:
            return ResponseUtil.success(msg="绑定成功")
        else:
            return ResponseUtil.error(msg="绑定失败，设备可能不存在或已删除")

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"绑定用户到设备失败: {str(e)}")
        return ResponseUtil.error(msg="绑定失败")


@deviceController.post("/unbind/{device_id}", summary="解绑设备")
async def unbind_device(
        request: Request,
        device_id: int,
        reason: Optional[str] = Query(None, description="解绑原因"),
        db: AsyncSession = Depends(get_db)
):
    """解绑设备"""
    try:
        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 2. 从 token 解析操作人ID
        operator_id = get_user_id_from_token(token)

        device_service = DeviceService(db)
        success = await device_service.unbind_device(
            device_id=device_id,
            reason=reason,
            operator_id=operator_id
        )

        if success:
            return ResponseUtil.success(msg="解绑成功")
        else:
            return ResponseUtil.error(msg="解绑失败，设备可能不存在或未绑定")

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except Exception as e:
        logger.error(f"解绑设备失败: {str(e)}")
        return ResponseUtil.error(msg="解绑失败")


# ========== 新增：生成设备 Token 接口（2026年1月新增）==========
@deviceController.post("/token/{device_id}", summary="为设备生成访问 Token")
async def generate_device_token(
    request: Request,
    device_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    为指定设备生成新的安全访问 Token（有效期7天）
    """
    try:
        # 1. 验证操作人身份
        token = await get_token_from_request(request)
        operator_id = get_user_id_from_token(token)

        # 2. 调用服务层生成 Token
        device_service = DeviceService(db)
        new_token = await device_service.generate_device_token(device_id)

        return ResponseUtil.success(
            data={"token": new_token},
            msg="Token 生成成功"
        )

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"生成设备 Token 失败: {str(e)}")
        return ResponseUtil.error(msg="生成 Token 失败")


# ========== 新增：设备人设配置接口（2026年1月新增）==========
@deviceController.get("/persona/{device_id}", summary="获取设备人设配置")
async def get_device_persona_config(
    request: Request,
    device_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    根据设备ID获取个性化配置（音色、名字等）
    """
    try:
        # 验证身份（保留原有风格）
        token = await get_token_from_request(request)
        # operator_id = get_user_id_from_token(token)  # 如需记录操作人可启用

        device_service = DeviceService(db)
        config = await device_service.get_device_persona_config(device_id)

        if config:
            response_vo = DevicePersonaConfigResponseVO.from_orm(config)
            return ResponseUtil.success(data=response_vo.dict())
        else:
            # 返回默认结构，避免前端报错
            default_vo = DevicePersonaConfigResponseVO(
                device_id=device_id,
                bot_name="",
                speaker="zh_female_vv_jupiter_bigtts",
                city="北京",
                dialog_id="",
                system_role="",
                speaking_style="",
                is_active=True,
                version=1,
                created_at=None,
                updated_at=None
            )
            return ResponseUtil.success(data=default_vo.dict())

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except Exception as e:
        logger.error(f"获取设备人设配置失败: {str(e)}")
        return ResponseUtil.error(msg="获取设备人设配置失败")


@deviceController.post("/persona/save", summary="保存设备人设配置")
async def save_device_persona_config(
    request: Request,
    config: DevicePersonaConfigVO = Body(..., description="设备人设配置"),
    db: AsyncSession = Depends(get_db)
):
    """
    保存设备的个性化设置（名字、音色等）
    """
    try:
        # 1. 从请求获取 token
        token = await get_token_from_request(request)

        # 2. 从 token 解析用户ID
        operator_id = get_user_id_from_token(token)

        device_service = DeviceService(db)
        saved_config = await device_service.save_device_persona_config(config, operator_id)

        response_vo = DevicePersonaConfigResponseVO.from_orm(saved_config)
        return ResponseUtil.success(data=response_vo.dict(), msg="设备人设配置保存成功")

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"保存设备人设配置失败: {str(e)}")
        return ResponseUtil.error(msg="保存设备人设配置失败")


# ========== 【关键新增】兼容旧版前端的 /set-voice 接口 ==========
@deviceController.post("/set-voice", summary="【兼容】设置设备语音配置（旧版接口）")
async def set_device_voice(
    request: Request,
    config: DevicePersonaConfigVO = Body(..., description="设备人设配置（含音色等）"),
    db: AsyncSession = Depends(get_db)
):
    """
    兼容旧版前端调用的 /set-voice 接口
    实际复用 persona/save 的逻辑，确保 POST /dev-api/device/set-voice 可用
    """
    try:
        token = await get_token_from_request(request)
        operator_id = get_user_id_from_token(token)

        device_service = DeviceService(db)
        saved_config = await device_service.save_device_persona_config(config, operator_id)

        response_vo = DevicePersonaConfigResponseVO.from_orm(saved_config)
        return ResponseUtil.success(data=response_vo.dict(), msg="语音配置设置成功")

    except HTTPException as e:
        return ResponseUtil.error(msg=e.detail)
    except ValueError as e:
        return ResponseUtil.error(msg=str(e))
    except Exception as e:
        logger.error(f"设置语音配置失败 (/set-voice): {str(e)}")
        return ResponseUtil.error(msg="设置语音配置失败")