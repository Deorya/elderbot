# module_admin/entity/do/device_do.py

from sqlalchemy import Column, BIGINT, VARCHAR, INTEGER, DATETIME
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class SysDevice(Base):
    __tablename__ = 'sys_device'

    device_id = Column(BIGINT, primary_key=True, autoincrement=True)
    device_name = Column(VARCHAR(100), nullable=False)
    sn = Column(VARCHAR(100), unique=True, nullable=False)
    model = Column(VARCHAR(100), nullable=True)
    status = Column(INTEGER, default=0, nullable=False)
    online_status = Column(VARCHAR(20), default='offline', nullable=False)
    user_id = Column(BIGINT, nullable=True)
    allow_access = Column(INTEGER, default=1, nullable=False)
    create_by = Column(BIGINT, nullable=True)
    create_time = Column(DATETIME, nullable=True)
    update_by = Column(BIGINT, nullable=True)
    update_time = Column(DATETIME, nullable=True)
    bind_time = Column(DATETIME, nullable=True)  # 设备绑定时间

    # ✅ 新增字段：软删除支持
    is_deleted = Column(INTEGER, default=0, nullable=False)      # 0=未删除, 1=已删除
    delete_reason = Column(VARCHAR(200), nullable=True)         # 删除原因
    delete_by = Column(BIGINT, nullable=True)                   # 操作人ID
    delete_time = Column(DATETIME, nullable=True)               # 删除时间