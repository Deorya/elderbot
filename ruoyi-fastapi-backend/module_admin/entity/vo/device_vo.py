# entity/vo/device_vo.py
from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Optional, List
from enum import Enum


class DeviceStatusEnum(int, Enum):
    """设备状态枚举"""
    DISABLED = 0
    NORMAL = 1


class OnlineStatusEnum(str, Enum):
    """在线状态枚举"""
    OFFLINE = "offline"
    ONLINE = "online"
    FORBIDDEN = "forbidden"


class AccessControlEnum(int, Enum):
    """访问控制枚举"""
    DENY = 0
    ALLOW = 1


class DeviceCreateRequestVO(BaseModel):
    """设备创建请求视图对象"""
    device_id: Optional[int] = Field(None, description="设备ID（可选，如不提供则系统生成）")
    device_name: str = Field(..., description="设备名称", min_length=1, max_length=64)
    sn: str = Field(..., description="序列号", min_length=1, max_length=64)
    model: Optional[str] = Field(None, description="设备型号", max_length=100)
    status: Optional[int] = Field(1, description="状态（0停用 1正常）")
    online_status: Optional[str] = Field("offline", description="在线状态")
    allow_access: Optional[int] = Field(1, description="是否允许访问（启停控制）")
    user_id: Optional[int] = Field(None, description="绑定用户ID")

    @validator('device_id')
    def validate_device_id(cls, v):
        if v is not None and v <= 0:
            raise ValueError('设备ID必须大于0')
        return v

    @validator('online_status')
    def validate_online_status(cls, v):
        if v and v not in ['offline', 'online', 'forbidden']:
            raise ValueError('在线状态必须是 offline、online 或 forbidden')
        return v


class DeviceBaseVO(BaseModel):
    """设备基础视图对象"""
    device_name: str = Field(..., description="设备名称")
    sn: str = Field(..., description="序列号")
    model: Optional[str] = Field(None, description="设备型号")
    status: Optional[int] = Field(1, description="状态（0停用 1正常）")
    online_status: Optional[str] = Field("offline", description="在线状态")
    allow_access: Optional[int] = Field(1, description="是否允许访问（启停控制）")


class DeviceCreateVO(DeviceBaseVO):
    """设备创建视图对象"""
    pass


class DeviceUpdateVO(BaseModel):
    """设备更新视图对象"""
    device_id: int = Field(..., description="设备ID")
    device_name: Optional[str] = Field(None, description="设备名称", min_length=1, max_length=64)
    sn: Optional[str] = Field(None, description="序列号", min_length=1, max_length=64)
    model: Optional[str] = Field(None, description="设备型号", max_length=100)
    status: Optional[int] = Field(None, description="状态（0停用 1正常）")
    online_status: Optional[str] = Field(None, description="在线状态")
    allow_access: Optional[int] = Field(None, description="是否允许访问（启停控制）")
    user_id: Optional[int] = Field(None, description="绑定用户ID")

    @validator('online_status')
    def validate_online_status(cls, v):
        if v and v not in ['offline', 'online', 'forbidden']:
            raise ValueError('在线状态必须是 offline、online 或 forbidden')
        return v


class DeviceQueryVO(BaseModel):
    """设备查询参数"""
    device_name: Optional[str] = Field(None, description="设备名称")
    sn: Optional[str] = Field(None, description="序列号")
    model: Optional[str] = Field(None, description="设备型号")
    status: Optional[int] = Field(None, description="状态")
    online_status: Optional[str] = Field(None, description="在线状态")
    user_id: Optional[int] = Field(None, description="绑定用户ID")
    page_num: int = Field(1, description="页码", ge=1)
    page_size: int = Field(10, description="每页数量", ge=1, le=100)


class DeviceResponseVO(BaseModel):
    """设备响应视图对象"""
    device_id: int = Field(..., description="设备ID", gt=0)
    device_name: str = Field(..., description="设备名称")
    sn: str = Field(..., description="序列号")
    model: Optional[str] = Field(None, description="设备型号")
    status: int = Field(..., description="状态（0停用 1正常）")
    online_status: str = Field(..., description="在线状态")
    allow_access: int = Field(..., description="是否允许访问（启停控制）")
    user_id: Optional[int] = Field(None, description="当前绑定用户ID")
    bind_time: Optional[datetime] = Field(None, description="当前绑定时间")
    create_by: Optional[int] = Field(None, description="创建者用户ID")
    create_time: Optional[datetime] = Field(None, description="创建时间")
    update_by: Optional[int] = Field(None, description="更新者用户ID")
    update_time: Optional[datetime] = Field(None, description="更新时间")
    is_deleted: int = Field(..., description="是否删除（0否 1是）")
    # ========== 新增 Token 相关字段（2026年1月）==========
    token: Optional[str] = Field(None, description="设备访问Token")
    token_expire: Optional[datetime] = Field(None, description="Token 过期时间")

    class Config:
        from_attributes = True


class DeviceListVO(BaseModel):
    """设备列表响应"""
    total: int = Field(..., description="总记录数")
    page_num: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")
    total_pages: int = Field(..., description="总页数")
    items: List[DeviceResponseVO] = Field(..., description="设备列表")


class DeviceDeleteVO(BaseModel):
    """设备删除参数"""
    delete_reason: str = Field(..., description="删除原因", min_length=1, max_length=200)


class DeviceImportResultVO(BaseModel):
    """设备导入结果"""
    success_count: int = Field(..., description="成功导入数量")
    fail_count: int = Field(..., description="导入失败数量")
    fail_items: List[dict] = Field(default_factory=list, description="失败详情")