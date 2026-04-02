# models/device_persona.py
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP
from sqlalchemy.sql import func
from config.database import Base

class DevicePersonaConfig(Base):
    __tablename__ = 'device_persona_config'
    __table_args__ = {'extend_existing': True}
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment='主键ID')
    device_id = Column(String(100), unique=True, nullable=False, comment='设备ID，唯一标识设备')
    dialog_id = Column(String(100), default='', comment='对话ID')
    bot_name = Column(String(100), default='', comment='机器人名称')
    system_role = Column(Text, comment='系统角色配置')
    speaking_style = Column(String(1000), default='', comment='对话风格配置')
    speaker = Column(String(100), default='zh_female_vv_jupiter_bigtts', comment='语音合成说话人标识')
    city = Column(String(50), default='北京', comment='角色所在城市')
    created_at = Column(TIMESTAMP, server_default=func.now(), comment='创建时间')
    updated_at = Column(TIMESTAMP, server_default=func.now(), onupdate=func.now(), comment='更新时间')
    is_active = Column(Boolean, default=True, comment='是否启用')
    version = Column(Integer, default=1, comment='配置版本号')