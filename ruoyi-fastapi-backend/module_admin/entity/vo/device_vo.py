# module_admin/entity/vo/device_vo.py

from pydantic import BaseModel, ConfigDict, field_serializer
from typing import Optional
from datetime import datetime

class AddDeviceModel(BaseModel):
    device_name: str
    sn: str
    model: Optional[str] = None
    status: int = 0
    online_status: str = "offline"
    user_id: Optional[int] = None
    allow_access: int = 1

    model_config = ConfigDict(extra="ignore")


class EditDeviceModel(BaseModel):
    device_id: int
    device_name: str
    sn: str
    model: Optional[str] = None
    status: int = 0
    online_status: str = "offline"
    user_id: Optional[int] = None
    allow_access: int = 1

    model_config = ConfigDict(extra="ignore")


class DeviceModel(BaseModel):
    device_id: int
    device_name: str
    sn: str
    model: Optional[str] = None
    status: int
    online_status: str
    user_id: Optional[int] = None
    allow_access: int
    create_by: Optional[int] = None
    create_time: Optional[datetime] = None      # ← 保持为 datetime
    update_by: Optional[int] = None
    update_time: Optional[datetime] = None      # ← 保持为 datetime

    @field_serializer('create_time', 'update_time')
    def serialize_datetime(self, dt: datetime) -> Optional[str]:
        if dt is None:
            return None
        return dt.strftime('%Y-%m-%d %H:%M:%S')  # 或用 .isoformat() 如果你希望 ISO8601

    model_config = ConfigDict(from_attributes=True, extra="ignore")