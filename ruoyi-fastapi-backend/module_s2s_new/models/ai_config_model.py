# module_s2s_new/models/ai_config_model.py
from sqlalchemy import Column, Integer, String, Boolean, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class AiServiceConfig(Base):
    """AI服务配置模型"""
    __tablename__ = "s2s_ai_service_config"
    
    id = Column(Integer, primary_key=True, autoincrement=True, comment="配置ID")
    config_id = Column(String(50), unique=True, nullable=False, comment="配置唯一标识")
    app_id = Column(String(50), nullable=False, comment="应用ID")
    access_key = Column(String(100), nullable=False, comment="访问密钥")
    resource_id = Column(String(100), nullable=False, comment="资源ID")
    app_key = Column(String(100), nullable=False, comment="应用密钥")
    websocket_url = Column(String(255), nullable=False, default="wss://openspeech.bytedance.com/api/v3/realtime/dialogue", comment="WebSocket地址")
    max_connections = Column(Integer, default=100, comment="最大连接数")
    description = Column(String(255), default="", comment="配置描述")
    is_active = Column(Boolean, default=True, comment="是否启用")
    priority = Column(Integer, default=0, comment="优先级，数字越大优先级越高")
    created_at = Column(String(50), comment="创建时间")
    updated_at = Column(String(50), comment="更新时间")
    
    def to_dict(self):
        """转换为字典格式"""
        return {
            "id": self.config_id,
            "app_id": self.app_id,
            "access_key": self.access_key,
            "resource_id": self.resource_id,
            "app_key": self.app_key,
            "websocket_url": self.websocket_url,
            "max_connections": self.max_connections,
            "description": self.description,
            "is_active": self.is_active,
            "priority": self.priority
        }