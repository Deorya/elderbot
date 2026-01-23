from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP
from sqlalchemy.sql import func
from config.database import Base


class FunctionRecognition(Base):
    """功能识别表模型"""
    __tablename__ = 'function_recognition'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    regex_pattern = Column(String(500), nullable=False)
    function_id = Column(String(100), nullable=False)
    description = Column(String(500), nullable=False)
    created_at = Column(TIMESTAMP, server_default=func.current_timestamp())
    updated_at = Column(TIMESTAMP, server_default=func.current_timestamp(), onupdate=func.current_timestamp())
    is_active = Column(Boolean, default=True)
