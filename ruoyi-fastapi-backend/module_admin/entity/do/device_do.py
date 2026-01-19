# module_admin/entity/do/device_do.py

from sqlalchemy import Column, BIGINT, VARCHAR, INTEGER, DATETIME
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class SysDevice(Base):
    __tablename__ = 'sys_device'

    device_id = Column(BIGINT, primary_key=True, autoincrement=True)
    device_name = Column(VARCHAR(100), nullable=False)
    sn = Column(VARCHAR(100), unique=True, nullable=False)
    model = Column(VARCHAR(100))  # ← 新增：设备型号（关键！）
    status = Column(INTEGER, default=0)  # 0:未启用, 1:已启用
    online_status = Column(VARCHAR(20), default='offline')  # online/offline/banned
    user_id = Column(BIGINT, nullable=True)
    allow_access = Column(INTEGER, default=1)  # 0:不允许访问, 1:允许
    create_by = Column(BIGINT, nullable=True)
    create_time = Column(DATETIME, nullable=True)
    update_by = Column(BIGINT, nullable=True)
    update_time = Column(DATETIME, nullable=True)