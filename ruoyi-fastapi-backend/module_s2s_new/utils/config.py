# module_s2s_new/utils/config.py
from typing import Dict, List
import hashlib
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession

# 导入数据库服务
from ..services.db_service import db_service


class Config:
    # 默认的AI配置（缓存）
    _ai_configs_cache: List[Dict[str, str]] = []
    _config_loaded: bool = False
    
    # 连接管理配置
    CONNECTION_CONFIG = {
        "idle_timeout_seconds": 600,  # 10分钟无活动自动断开
        "connection_cleanup_interval": 60,  # 清理检查间隔（秒）
        "default_max_connections": 100,  # 默认最大连接数
        "enable_auto_cleanup": True,  # 启用自动清理
    }
    
    # 设备鉴权配置
    DEVICE_TOKENS: Dict[str, str] = {
        "device_001": "token_001",
        "device_002": "token_002",
    }
    
    @property
    def AI_CONFIGS(self) -> List[Dict]:
        """获取AI配置（属性访问器）"""
        return self._ai_configs_cache
    
    async def load_ai_configs_from_db(self, db: AsyncSession):
        """从数据库加载AI配置"""
        try:
            self._ai_configs_cache = await db_service.get_all_ai_configs(db)
            self._config_loaded = True
            print(f"从数据库加载了 {len(self._ai_configs_cache)} 个AI配置")
        except Exception as e:
            print(f"从数据库加载AI配置失败: {e}")
            # 使用默认配置作为回退
            if not self._ai_configs_cache:
                self._ai_configs_cache = [self._get_default_config()]
    
    def _get_default_config(self) -> Dict:
        """获取默认配置（当数据库不可用时使用）"""
        return {
            "id": "config_001",
            "app_id": "9010156589",
            "access_key": "a3Nz48vsjZxrGTxWffxzDfnBSi5_Hswi",
            "resource_id": "volc.speech.dialog",
            "app_key": "PlgvMymc7f3tQnJ6",
            "websocket_url": "wss://openspeech.bytedance.com/api/v3/realtime/dialogue",
            "max_connections": 100,
            "description": "主要配置（默认）",
            "is_active": True,
            "priority": 0
        }
    
    async def reload_ai_configs(self, db: AsyncSession):
        """重新加载AI配置"""
        await self.load_ai_configs_from_db(db)
    
    def get_ai_config_by_app_id(self, app_id: str) -> Dict:
        """根据app_id获取AI配置"""
        for config in self._ai_configs_cache:
            if config.get("app_id") == app_id and config.get("is_active", True):
                return config
        return None
    
    def get_default_ai_config(self) -> Dict:
        """获取默认AI配置"""
        if not self._ai_configs_cache:
            return self._get_default_config()
        
        # 优先返回优先级最高的活跃配置
        active_configs = [c for c in self._ai_configs_cache if c.get("is_active", True)]
        if not active_configs:
            return self._get_default_config()
        
        # 按优先级降序排序
        active_configs.sort(key=lambda x: x.get("priority", 0), reverse=True)
        return active_configs[0]
    
    def get_ai_config_round_robin(self) -> Dict:
        """轮询获取AI配置（负载均衡）"""
        if not hasattr(self, '_config_index'):
            self._config_index = 0
        
        if not self._ai_configs_cache:
            return self._get_default_config()
        
        # 只选择活跃配置
        active_configs = [c for c in self._ai_configs_cache if c.get("is_active", True)]
        if not active_configs:
            return self._get_default_config()
        
        config = active_configs[self._config_index % len(active_configs)]
        self._config_index += 1
        return config
    
    def get_ai_config_by_load(self) -> Dict:
        """根据负载获取AI配置"""
        from ..services.websocket_service import connection_manager
        
        if not self._ai_configs_cache:
            return self._get_default_config()
        
        # 选择当前连接数最少的活跃配置
        config_loads = []
        for config in self._ai_configs_cache:
            if not config.get("is_active", True):
                continue
                
            app_id = config["app_id"]
            current_connections = connection_manager.get_connections_count_by_app_id(app_id) if hasattr(connection_manager, 'get_connections_count_by_app_id') else 0
            max_connections = config.get("max_connections", self.CONNECTION_CONFIG["default_max_connections"])
            available_slots = max_connections - current_connections
            
            if available_slots > 0:
                config_loads.append((config, current_connections, available_slots))
        
        if not config_loads:
            return None
        
        # 按可用槽位降序排序，再按优先级降序排序
        config_loads.sort(key=lambda x: (x[2], x[0].get("priority", 0)), reverse=True)
        return config_loads[0][0]
    
    @staticmethod
    def hash_app_id(app_id: str) -> str:
        """哈希app_id（用于安全存储）"""
        return hashlib.sha256(app_id.encode()).hexdigest()[:16]
    
    @staticmethod
    def validate_ai_config(config: Dict) -> bool:
        """验证AI配置有效性"""
        required_fields = ["app_id", "access_key", "resource_id", "app_key"]
        return all(field in config for field in required_fields)


# 全局配置实例
config = Config()