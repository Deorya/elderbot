# module_admin/entity/vo/device_vo.py

from pydantic import BaseModel

class AddDeviceModel(BaseModel):
    device_name: str
    sn: str
    status: int = 0
    online_status: str = "offline"
    user_id: int = None
    allow_access: int = 1
    create_by: int = None

class EditDeviceModel(BaseModel):
    device_id: int
    device_name: str
    sn: str
    status: int = 0
    online_status: str = "offline"
    user_id: int = None
    allow_access: int = 1

class DeviceModel(BaseModel):
    device_id: int
    device_name: str
    sn: str
    status: int
    online_status: str
    user_id: int
    allow_access: int
    create_by: int
    create_time: str
    update_by: int
    update_time: str