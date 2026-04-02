# entity/do/device_do.py
from sqlalchemy import Column, Integer, String, DateTime, Text, BigInteger, SmallInteger, Boolean, Index
from sqlalchemy.sql import func
from config.database import Base  # ← 这个是对的，来自项目根配置


class SysDevice(Base):
    """设备主表实体"""
    __tablename__ = 'sys_device'

    device_id = Column(BigInteger, primary_key=True, autoincrement=True, comment='设备ID')
    device_name = Column(String(64), nullable=False, comment='设备名称')
    sn = Column(String(64), nullable=False, comment='序列号')
    model = Column(String(100), nullable=True, comment='设备型号')
    status = Column(SmallInteger, default=1, comment='状态（0停用 1正常）')
    online_status = Column(String(20), default='offline', nullable=False, comment='在线状态')
    allow_access = Column(SmallInteger, default=1, comment='是否允许访问（启停控制）')

    # 绑定信息
    user_id = Column(BigInteger, nullable=True, comment='当前绑定用户ID')
    bind_time = Column(DateTime, nullable=True, comment='当前绑定时间')

    # ========== 新增：设备 Token 支持（2026年1月）==========
    token = Column(String(255), nullable=True, comment='设备访问Token')
    token_expire = Column(DateTime, nullable=True, comment='Token过期时间')

    # 审计字段
    create_by = Column(BigInteger, nullable=True, comment='创建者用户ID')
    create_time = Column(DateTime, server_default=func.now(), comment='创建时间')
    update_by = Column(BigInteger, nullable=True, comment='更新者用户ID')
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='更新时间')

    # 软删除
    is_deleted = Column(SmallInteger, default=0, nullable=False, comment='是否删除（0否 1是）')
    delete_reason = Column(String(200), nullable=True, comment='删除原因')
    delete_by = Column(BigInteger, nullable=True, comment='删除人用户ID')
    delete_time = Column(DateTime, nullable=True, comment='删除时间')

    __table_args__ = (
        Index('uk_sn', 'sn', unique=True),
        Index('idx_user_id', 'user_id'),
        Index('idx_status', 'status'),
        Index('idx_online_status', 'online_status'),
        Index('idx_create_by', 'create_by'),
        Index('idx_update_by', 'update_by'),
        {'comment': '设备主表'}
    )


class SysDeviceBindHistory(Base):
    """设备绑定历史记录表实体"""
    __tablename__ = 'sys_device_bind_history'

    history_id = Column(BigInteger, primary_key=True, autoincrement=True, comment='历史记录ID')
    device_id = Column(BigInteger, nullable=False, comment='设备ID')
    user_id = Column(BigInteger, nullable=False, comment='绑定用户ID')
    bind_time = Column(DateTime, nullable=False, comment='绑定时间')
    unbind_time = Column(DateTime, nullable=True, comment='解绑时间')
    operator_id = Column(BigInteger, nullable=False, comment='操作人用户ID')
    reason = Column(Text, nullable=True, comment='解绑原因')
    create_time = Column(DateTime, server_default=func.now(), comment='记录创建时间')
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='记录更新时间')

    __table_args__ = (
        Index('idx_device_id', 'device_id'),
        Index('idx_user_id', 'user_id'),
        Index('idx_bind_time', 'bind_time'),
        Index('idx_unbind_time', 'unbind_time'),
        Index('idx_operator_id', 'operator_id'),
        {'comment': '设备绑定历史记录'}
    )


# ========== 新增：设备人设配置表 ==========
class DevicePersonaConfigDO(Base):
    """设备人设配置 DO（对应 device_persona_config 表）"""
    __tablename__ = "device_persona_config"

    id = Column(Integer, primary_key=True, autoincrement=True, comment='主键ID')
    device_id = Column(String(100), nullable=False, unique=True, comment='设备ID，唯一标识设备')
    dialog_id = Column(String(100), default='', comment='对话ID')
    bot_name = Column(String(100), default='', comment='机器人名称')
    system_role = Column(Text, comment='系统角色配置')
    speaking_style = Column(String(1000), default='', comment='对话风格配置')
    speaker = Column(String(100), default='zh_female_vv_jupiter_bigtts', comment='语音合成说话人标识')
    city = Column(String(50), default='北京', comment='角色所在城市')
    created_at = Column(DateTime, server_default=func.now(), comment='创建时间')
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), comment='更新时间')
    is_active = Column(Boolean, default=True, comment='是否启用（1启用，0禁用）')
    version = Column(Integer, default=1, comment='配置版本号')

    __table_args__ = (
        Index('idx_dialog_id', 'dialog_id'),
        Index('idx_bot_name', 'bot_name'),
        Index('idx_created_at', 'created_at'),
        {'comment': '设备人设配置表'}
    )

    def __repr__(self):
        return f"<DevicePersonaConfigDO(device_id={self.device_id}, bot_name={self.bot_name})>"