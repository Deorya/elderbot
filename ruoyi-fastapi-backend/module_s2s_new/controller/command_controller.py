# module_s2s_new/controller/function_recognition_controller.py
from fastapi import APIRouter, Depends, Request, Query, HTTPException
from typing import List, Dict, Any, Optional, Union
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, and_, or_
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, Field, validator, ConfigDict
from datetime import datetime
import re
import json

from config.get_db import get_db
from utils.response_util import ResponseUtil
from ..models.function_recognition import FunctionRecognition
from ..utils.command_handler import CommandHandler

# 创建功能识别路由器
functionRecognitionController = APIRouter(
    prefix='/s2s_function_recognition',
    tags=['S2S命令识别']
)

# 数据模型
class FunctionRecognitionBase(BaseModel):
    """功能识别基础模型"""
    regex_pattern: str = Field(..., min_length=1, max_length=500, description="正则表达式模式")
    function_id: str = Field(..., min_length=1, max_length=100, description="功能ID")
    description: str = Field(..., min_length=1, max_length=500, description="功能描述")
    is_active: bool = Field(default=True, description="是否启用")

    @validator('regex_pattern')
    def validate_regex_pattern(cls, v):
        """验证正则表达式是否有效"""
        try:
            re.compile(v)
            return v
        except re.error as e:
            raise ValueError(f"无效的正则表达式: {str(e)}")
    
    model_config = ConfigDict(from_attributes=True)

class FunctionRecognitionCreate(FunctionRecognitionBase):
    """创建功能识别模型"""
    pass

class FunctionRecognitionUpdate(BaseModel):
    """更新功能识别模型"""
    regex_pattern: Optional[str] = Field(None, min_length=1, max_length=500, description="正则表达式模式")
    function_id: Optional[str] = Field(None, min_length=1, max_length=100, description="功能ID")
    description: Optional[str] = Field(None, min_length=1, max_length=500, description="功能描述")
    is_active: Optional[bool] = Field(None, description="是否启用")

    @validator('regex_pattern')
    def validate_regex_pattern(cls, v):
        if v is not None:
            try:
                re.compile(v)
                return v
            except re.error as e:
                raise ValueError(f"无效的正则表达式: {str(e)}")
        return v
    
    model_config = ConfigDict(from_attributes=True)

class FunctionRecognitionResponse(FunctionRecognitionBase):
    """功能识别响应模型"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)
    
class FunctionRecognitionListResponse(BaseModel):
    """功能识别列表响应模型"""
    items: List[FunctionRecognitionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    model_config = ConfigDict(from_attributes=True)

class FunctionRecognitionSearch(BaseModel):
    """功能识别搜索模型"""
    regex_pattern: Optional[str] = None
    function_id: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None

class FunctionRecognitionTestRequest(BaseModel):
    """功能识别测试请求模型"""
    text: str = Field(..., min_length=1, description="测试文本")
    regex_pattern: Optional[str] = Field(None, description="正则表达式模式")

class FunctionRecognitionTestResponse(BaseModel):
    """功能识别测试响应模型"""
    text: str
    matched: bool
    match_info: Optional[Dict[str, Any]] = None
    function_id: Optional[str] = None
    error_message: Optional[str] = None

class FunctionRecognitionBatchRequest(BaseModel):
    """批量操作请求模型"""
    ids: List[int] = Field(..., min_length=1, description="ID列表")
    action: str = Field(..., description="操作类型：enable, disable, delete")

# 权限检查函数（复用自manager_controller）
def get_token_from_request(request: Request) -> Optional[str]:
    """
    从请求中获取token，支持多种方式：
    1. Authorization头 (Bearer格式)
    2. Cookie中的Admin-Token
    """
    # 1. 尝试从Authorization头获取
    auth_header = request.headers.get("Authorization")
    if auth_header:
        if auth_header.startswith("Bearer "):
            return auth_header[7:]
        return auth_header
    
    # 2. 尝试从Cookie获取
    cookies = request.cookies
    if "Admin-Token" in cookies:
        return cookies["Admin-Token"]
    
    # 3. 尝试从headers中直接获取
    token_header = request.headers.get("Admin-Token")
    if token_header:
        return token_header
    
    return None

async def authenticate_and_check_permissions(
    request: Request,
    query_db: AsyncSession,
    required_role_key: str = None
):
    """
    通用权限检查：支持超级权限 + 指定角色权限
    """
    token = get_token_from_request(request)
    if not token:
        return None, "未提供认证令牌"
    
    try:
        from module_admin.service.login_service import LoginService
        current_user = await LoginService.get_current_user(request, token, query_db)
        
        user_perms = getattr(current_user, 'permissions', []) or []
        has_super_perm = '*:*:*' in user_perms
        
        # 检查是否有指定角色（或超级管理员角色）
        user_roles = getattr(current_user.user, 'role', [])
        has_required_role = any(
            getattr(role, 'role_key', None) == required_role_key 
            or getattr(role, 'role_key', None) == 'admin'  # admin角色也放行
            for role in user_roles
        )
        
        # 权限通过条件：超级权限 或 指定角色
        if not (has_super_perm or has_required_role):
            return None, f"权限不足：需要角色 {required_role_key}"
        
        return current_user, None
        
    except Exception as e:
        return None, f"认证失败: {str(e)}"

@functionRecognitionController.get("/list", 
                                  summary="获取功能识别列表",
                                  description="获取所有功能识别规则，支持分页和搜索")
async def get_function_recognition_list(
    request: Request,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词（在所有字段中搜索）"),
    function_id: Optional[str] = Query(None, description="按功能ID搜索"),
    is_active: Optional[bool] = Query(None, description="按启用状态筛选"),
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取功能识别列表
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 构建查询条件
        conditions = []
        
        if search:
            # 在所有字段中搜索
            search_condition = or_(
                FunctionRecognition.regex_pattern.like(f"%{search}%"),
                FunctionRecognition.function_id.like(f"%{search}%"),
                FunctionRecognition.description.like(f"%{search}%")
            )
            conditions.append(search_condition)
        
        if function_id:
            conditions.append(FunctionRecognition.function_id.like(f"%{function_id}%"))
        
        if is_active is not None:
            conditions.append(FunctionRecognition.is_active == is_active)
        
        # 构建查询
        query = select(FunctionRecognition)
        if conditions:
            query = query.where(and_(*conditions))
        
        # 计算总数
        count_query = select(func.count()).select_from(FunctionRecognition)
        if conditions:
            count_query = count_query.where(and_(*conditions))
        
        total_result = await query_db.execute(count_query)
        total = total_result.scalar()
        
        # 分页查询
        offset = (page - 1) * page_size
        query = query.order_by(FunctionRecognition.id.desc()).offset(offset).limit(page_size)
        
        result = await query_db.execute(query)
        items = result.scalars().all()
        
        # 计算总页数
        total_pages = (total + page_size - 1) // page_size
        
        # 转换为响应模型
        items_response = [
            FunctionRecognitionResponse.from_orm(item) for item in items
        ]
        
        return ResponseUtil.success(data={
            "items": items_response,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages
        })
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取功能识别列表失败: {str(e)}")

@functionRecognitionController.post("/",
                                   summary="创建功能识别规则",
                                   description="创建新的功能识别规则")
async def create_function_recognition(
    request: Request,
    data: FunctionRecognitionCreate,
    query_db: AsyncSession = Depends(get_db)
):
    """
    创建功能识别规则
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 检查功能ID是否已存在
        existing_query = select(FunctionRecognition).where(
            FunctionRecognition.function_id == data.function_id
        )
        existing_result = await query_db.execute(existing_query)
        existing_item = existing_result.scalar_one_or_none()
        
        if existing_item:
            return ResponseUtil.failure(msg=f"功能ID '{data.function_id}' 已存在")
        
        # 创建新记录
        new_item = FunctionRecognition(
            regex_pattern=data.regex_pattern,
            function_id=data.function_id,
            description=data.description,
            is_active=data.is_active
        )
        
        query_db.add(new_item)
        await query_db.commit()
        await query_db.refresh(new_item)
        
        # 标记CommandHandler需要刷新
        CommandHandler._is_initialized = False
        
        return ResponseUtil.success(
            data=FunctionRecognitionResponse.from_orm(new_item),
            msg="功能识别规则创建成功"
        )
        
    except Exception as e:
        await query_db.rollback()
        return ResponseUtil.failure(msg=f"创建功能识别规则失败: {str(e)}")

@functionRecognitionController.put("/{id}",
                                  summary="更新功能识别规则",
                                  description="更新现有的功能识别规则")
async def update_function_recognition(
    request: Request,
    id: int,
    data: FunctionRecognitionUpdate,
    query_db: AsyncSession = Depends(get_db)
):
    """
    更新功能识别规则
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 检查记录是否存在
        query = select(FunctionRecognition).where(FunctionRecognition.id == id)
        result = await query_db.execute(query)
        item = result.scalar_one_or_none()
        
        if not item:
            return ResponseUtil.failure(msg=f"功能识别规则 ID {id} 不存在")
        
        # 检查功能ID是否与其他记录冲突
        if data.function_id and data.function_id != item.function_id:
            existing_query = select(FunctionRecognition).where(
                FunctionRecognition.function_id == data.function_id,
                FunctionRecognition.id != id
            )
            existing_result = await query_db.execute(existing_query)
            existing_item = existing_result.scalar_one_or_none()
            
            if existing_item:
                return ResponseUtil.failure(msg=f"功能ID '{data.function_id}' 已存在")
        
        # 更新字段
        update_data = data.dict(exclude_unset=True)
        if update_data:
            update_stmt = (
                update(FunctionRecognition)
                .where(FunctionRecognition.id == id)
                .values(**update_data)
            )
            await query_db.execute(update_stmt)
            await query_db.commit()
            
            # 标记CommandHandler需要刷新
            CommandHandler._is_initialized = False
            
            # 获取更新后的记录
            await query_db.refresh(item)
        
        return ResponseUtil.success(
            data=FunctionRecognitionResponse.from_orm(item),
            msg="功能识别规则更新成功"
        )
        
    except Exception as e:
        await query_db.rollback()
        return ResponseUtil.failure(msg=f"更新功能识别规则失败: {str(e)}")

@functionRecognitionController.delete("/{id}",
                                     summary="删除功能识别规则",
                                     description="删除功能识别规则（物理删除）")
async def delete_function_recognition(
    request: Request,
    id: int,
    query_db: AsyncSession = Depends(get_db)
):
    """
    删除功能识别规则
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 检查记录是否存在
        query = select(FunctionRecognition).where(FunctionRecognition.id == id)
        result = await query_db.execute(query)
        item = result.scalar_one_or_none()
        
        if not item:
            return ResponseUtil.failure(msg=f"功能识别规则 ID {id} 不存在")
        
        # 删除记录
        delete_stmt = delete(FunctionRecognition).where(FunctionRecognition.id == id)
        await query_db.execute(delete_stmt)
        await query_db.commit()
        
        # 标记CommandHandler需要刷新
        CommandHandler._is_initialized = False
        
        return ResponseUtil.success(
            data={"id": id},
            msg="功能识别规则删除成功"
        )
        
    except Exception as e:
        await query_db.rollback()
        return ResponseUtil.failure(msg=f"删除功能识别规则失败: {str(e)}")

@functionRecognitionController.post("/{id}/enable",
                                   summary="启用功能识别规则",
                                   description="启用指定的功能识别规则")
async def enable_function_recognition(
    request: Request,
    id: int,
    query_db: AsyncSession = Depends(get_db)
):
    """
    启用功能识别规则
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 检查记录是否存在
        query = select(FunctionRecognition).where(FunctionRecognition.id == id)
        result = await query_db.execute(query)
        item = result.scalar_one_or_none()
        
        if not item:
            return ResponseUtil.failure(msg=f"功能识别规则 ID {id} 不存在")
        
        if item.is_active:
            return ResponseUtil.failure(msg="功能识别规则已经是启用状态")
        
        # 启用规则
        update_stmt = (
            update(FunctionRecognition)
            .where(FunctionRecognition.id == id)
            .values(is_active=True)
        )
        await query_db.execute(update_stmt)
        await query_db.commit()
        
        # 标记CommandHandler需要刷新
        CommandHandler._is_initialized = False
        
        return ResponseUtil.success(
            data={"id": id, "is_active": True},
            msg="功能识别规则已启用"
        )
        
    except Exception as e:
        await query_db.rollback()
        return ResponseUtil.failure(msg=f"启用功能识别规则失败: {str(e)}")

@functionRecognitionController.post("/{id}/disable",
                                   summary="禁用功能识别规则",
                                   description="禁用指定的功能识别规则")
async def disable_function_recognition(
    request: Request,
    id: int,
    query_db: AsyncSession = Depends(get_db)
):
    """
    禁用功能识别规则
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 检查记录是否存在
        query = select(FunctionRecognition).where(FunctionRecognition.id == id)
        result = await query_db.execute(query)
        item = result.scalar_one_or_none()
        
        if not item:
            return ResponseUtil.failure(msg=f"功能识别规则 ID {id} 不存在")
        
        if not item.is_active:
            return ResponseUtil.failure(msg="功能识别规则已经是禁用状态")
        
        # 禁用规则
        update_stmt = (
            update(FunctionRecognition)
            .where(FunctionRecognition.id == id)
            .values(is_active=False)
        )
        await query_db.execute(update_stmt)
        await query_db.commit()
        
        # 标记CommandHandler需要刷新
        CommandHandler._is_initialized = False
        
        return ResponseUtil.success(
            data={"id": id, "is_active": False},
            msg="功能识别规则已禁用"
        )
        
    except Exception as e:
        await query_db.rollback()
        return ResponseUtil.failure(msg=f"禁用功能识别规则失败: {str(e)}")

@functionRecognitionController.post("/test",
                                   summary="测试正则表达式匹配",
                                   description="测试文本是否匹配正则表达式")
async def test_regex_pattern(
    request: Request,
    test_request: FunctionRecognitionTestRequest,
    query_db: AsyncSession = Depends(get_db)
):
    """
    测试正则表达式匹配
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        text = test_request.text.strip()
        regex_pattern = test_request.regex_pattern
        
        if not regex_pattern:
            # 测试所有已启用的规则
            query = select(FunctionRecognition).where(FunctionRecognition.is_active == True)
            result = await query_db.execute(query)
            items = result.scalars().all()
            
            matches = []
            for item in items:
                try:
                    pattern = re.compile(item.regex_pattern, re.IGNORECASE)
                    match = pattern.search(text)
                    if match:
                        matches.append({
                            "function_id": item.function_id,
                            "description": item.description,
                            "regex_pattern": item.regex_pattern,
                            "matched_text": match.group(),
                            "match_start": match.start(),
                            "match_end": match.end(),
                            "groups": match.groupdict() if match.groupdict() else None
                        })
                except re.error as e:
                    matches.append({
                        "function_id": item.function_id,
                        "regex_pattern": item.regex_pattern,
                        "error": f"正则表达式错误: {str(e)}"
                    })
            
            response = FunctionRecognitionTestResponse(
                text=text,
                matched=len(matches) > 0,
                match_info={"matches": matches} if matches else None
            )
            
            return ResponseUtil.success(data=response)
        else:
            # 测试指定的正则表达式
            try:
                pattern = re.compile(regex_pattern, re.IGNORECASE)
                match = pattern.search(text)
                
                if match:
                    response = FunctionRecognitionTestResponse(
                        text=text,
                        matched=True,
                        match_info={
                            "matched_text": match.group(),
                            "match_start": match.start(),
                            "match_end": match.end(),
                            "groups": match.groupdict() if match.groupdict() else None
                        }
                    )
                else:
                    response = FunctionRecognitionTestResponse(
                        text=text,
                        matched=False,
                        match_info={"message": "文本不匹配正则表达式"}
                    )
                
                return ResponseUtil.success(data=response)
                
            except re.error as e:
                response = FunctionRecognitionTestResponse(
                    text=text,
                    matched=False,
                    error_message=f"正则表达式语法错误: {str(e)}"
                )
                return ResponseUtil.success(data=response)
                
    except Exception as e:
        return ResponseUtil.failure(msg=f"测试正则表达式失败: {str(e)}")

@functionRecognitionController.post("/batch",
                                   summary="批量操作",
                                   description="批量启用、禁用或删除功能识别规则")
async def batch_operation(
    request: Request,
    batch_request: FunctionRecognitionBatchRequest,
    query_db: AsyncSession = Depends(get_db)
):
    """
    批量操作
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        action = batch_request.action.lower()
        ids = batch_request.ids
        
        if action not in ['enable', 'disable', 'delete']:
            return ResponseUtil.failure(msg="不支持的操作类型")
        
        # 检查所有ID是否存在
        query = select(FunctionRecognition).where(FunctionRecognition.id.in_(ids))
        result = await query_db.execute(query)
        items = result.scalars().all()
        
        if len(items) != len(ids):
            existing_ids = [item.id for item in items]
            missing_ids = [id for id in ids if id not in existing_ids]
            return ResponseUtil.failure(msg=f"以下ID不存在: {missing_ids}")
        
        # 执行批量操作
        if action == 'delete':
            # 物理删除
            delete_stmt = delete(FunctionRecognition).where(FunctionRecognition.id.in_(ids))
            await query_db.execute(delete_stmt)
            message = "批量删除成功"
        else:
            # 启用或禁用
            is_active = (action == 'enable')
            update_stmt = (
                update(FunctionRecognition)
                .where(FunctionRecognition.id.in_(ids))
                .values(is_active=is_active)
            )
            await query_db.execute(update_stmt)
            message = f"批量{'启用' if is_active else '禁用'}成功"
        
        await query_db.commit()
        
        # 标记CommandHandler需要刷新
        CommandHandler._is_initialized = False
        
        return ResponseUtil.success(
            data={
                "action": action,
                "affected_ids": ids,
                "count": len(ids)
            },
            msg=message
        )
        
    except Exception as e:
        await query_db.rollback()
        return ResponseUtil.failure(msg=f"批量操作失败: {str(e)}")

@functionRecognitionController.post("/refresh",
                                   summary="刷新命令处理器缓存",
                                   description="强制刷新CommandHandler的命令模式缓存")
async def refresh_command_handler(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    刷新命令处理器缓存
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 强制刷新CommandHandler
        await CommandHandler.refresh_patterns()
        
        return ResponseUtil.success(
            data={
                "is_initialized": CommandHandler._is_initialized,
                "pattern_count": len(CommandHandler._command_patterns)
            },
            msg="命令处理器缓存已刷新"
        )
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"刷新命令处理器缓存失败: {str(e)}")

@functionRecognitionController.get("/stats",
                                  summary="获取统计信息",
                                  description="获取功能识别规则的统计信息")
async def get_function_recognition_stats(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取统计信息
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 查询统计信息
        from sqlalchemy import func
        
        # 总数量
        total_query = select(func.count(FunctionRecognition.id))
        total_result = await query_db.execute(total_query)
        total = total_result.scalar()
        
        # 启用数量
        active_query = select(func.count(FunctionRecognition.id)).where(FunctionRecognition.is_active == True)
        active_result = await query_db.execute(active_query)
        active_count = active_result.scalar()
        
        # 禁用数量
        inactive_count = total - active_count
        
        # 最近创建的记录
        recent_query = select(FunctionRecognition).order_by(FunctionRecognition.created_at.desc()).limit(5)
        recent_result = await query_db.execute(recent_query)
        recent_items = recent_result.scalars().all()
        
        # 命令处理器状态
        handler_status = {
            "is_initialized": CommandHandler._is_initialized,
            "pattern_count": len(CommandHandler._command_patterns)
        }
        
        return ResponseUtil.success(data={
            "total_count": total,
            "active_count": active_count,
            "inactive_count": inactive_count,
            "enabled_percentage": round((active_count / total * 100), 2) if total > 0 else 0,
            "recent_items": [
                {
                    "id": item.id,
                    "function_id": item.function_id,
                    "description": item.description,
                    "created_at": item.created_at
                } for item in recent_items
            ],
            "command_handler_status": handler_status,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取统计信息失败: {str(e)}")


@functionRecognitionController.get("/{id}",
                                  summary="获取功能识别详情",
                                  description="根据ID获取功能识别规则详情")
async def get_function_recognition(
    request: Request,
    id: int,
    query_db: AsyncSession = Depends(get_db)
):
    """
    获取功能识别详情
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        query = select(FunctionRecognition).where(FunctionRecognition.id == id)
        result = await query_db.execute(query)
        item = result.scalar_one_or_none()
        
        if not item:
            return ResponseUtil.failure(msg=f"功能识别规则 ID {id} 不存在")
        
        return ResponseUtil.success(data=FunctionRecognitionResponse.from_orm(item))
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"获取功能识别详情失败: {str(e)}")

@functionRecognitionController.get("/export",
                                  summary="导出功能识别规则",
                                  description="导出所有功能识别规则为JSON格式")
async def export_function_recognition(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    导出功能识别规则
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 查询所有记录
        query = select(FunctionRecognition).order_by(FunctionRecognition.id)
        result = await query_db.execute(query)
        items = result.scalars().all()
        
        # 转换为字典格式
        export_data = [
            {
                "id": item.id,
                "regex_pattern": item.regex_pattern,
                "function_id": item.function_id,
                "description": item.description,
                "is_active": item.is_active,
                "created_at": item.created_at.isoformat() if item.created_at else None,
                "updated_at": item.updated_at.isoformat() if item.updated_at else None
            }
            for item in items
        ]
        
        return ResponseUtil.success(data={
            "total": len(export_data),
            "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data": export_data
        })
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"导出功能识别规则失败: {str(e)}")

@functionRecognitionController.get("/health",
                                  summary="功能识别服务健康检查",
                                  description="检查功能识别服务运行状态")
async def function_recognition_health(
    request: Request,
    query_db: AsyncSession = Depends(get_db)
):
    """
    功能识别服务健康检查
    """
    # 认证和权限检查 - 需要device角色
    current_user, error = await authenticate_and_check_permissions(request, query_db, required_role_key='device')
    if error:
        return ResponseUtil.failure(msg=error)
    
    try:
        # 查询数据库连接状态
        from sqlalchemy import text
        
        # 测试数据库连接
        test_query = text("SELECT 1")
        await query_db.execute(test_query)
        db_status = "healthy"
        
        # 获取记录数量
        count_query = select(func.count(FunctionRecognition.id))
        count_result = await query_db.execute(count_query)
        record_count = count_result.scalar()
        
        return ResponseUtil.success(data={
            "status": "healthy",
            "service": "function_recognition_controller",
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "database": db_status,
            "record_count": record_count,
            "command_handler": {
                "is_initialized": CommandHandler._is_initialized,
                "pattern_count": len(CommandHandler._command_patterns)
            }
        })
        
    except Exception as e:
        return ResponseUtil.failure(msg=f"健康检查失败: {str(e)}")

# 导入sqlalchemy函数
from sqlalchemy import func