# module_s2s_new/models/device_model.py
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, BigInteger
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()

class SysDevice(Base):
    """设备主表模型"""
    __tablename__ = "sys_device"
    
    device_id = Column(BigInteger, primary_key=True, autoincrement=True, comment="设备ID")
    device_name = Column(String(64), nullable=False, comment="设备名称")
    sn = Column(String(64), nullable=False, comment="序列号")
    model = Column(String(100), nullable=True, comment="设备型号")
    status = Column(Integer, default=1, comment="状态（0停用 1正常）")
    online_status = Column(String(20), default="offline", comment="在线状态")
    allow_access = Column(Integer, default=1, comment="是否允许访问（启停控制）")
    user_id = Column(BigInteger, nullable=True, comment="当前绑定用户ID")
    bind_time = Column(DateTime, nullable=True, comment="当前绑定时间")
    create_by = Column(BigInteger, nullable=True, comment="创建者用户ID")
    create_time = Column(DateTime, default=datetime.now, comment="创建时间")
    update_by = Column(BigInteger, nullable=True, comment="更新者用户ID")
    update_time = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment="更新时间")
    is_deleted = Column(Integer, default=0, comment="是否删除（0否 1是）")
    delete_reason = Column(String(200), nullable=True, comment="删除原因")
    delete_by = Column(BigInteger, nullable=True, comment="删除人用户ID")
    delete_time = Column(DateTime, nullable=True, comment="删除时间")
    token = Column(String(64), nullable=True, comment="设备访问令牌")
    token_expire = Column(DateTime, nullable=True, comment="Token 过期时间")
    
    def to_dict(self):
        """转换为字典格式"""
        return {
            "device_id": self.device_id,
            "device_name": self.device_name,
            "sn": self.sn,
            "model": self.model,
            "status": self.status,
            "online_status": self.online_status,
            "allow_access": self.allow_access,
            "token": self.token,
            "token_expire": self.token_expire.isoformat() if self.token_expire else None,
            "user_id": self.user_id,
            "bind_time": self.bind_time.isoformat() if self.bind_time else None,
            "create_time": self.create_time.isoformat() if self.create_time else None,
            "update_time": self.update_time.isoformat() if self.update_time else None,
        }
    
    def is_token_valid(self) -> bool:
        """检查token是否有效（未过期）"""
        if not self.token:
            return False
        
        if self.token_expire:
            return datetime.now() < self.token_expire
        
        return True  # 如果没有过期时间，则认为永久有效
    
    def can_access(self) -> bool:
        """检查设备是否可以访问"""
        # 状态检查：status=1（正常）且 allow_access=1（允许访问）
        return self.status == 1 and self.allow_access == 1 and not self.is_deleted