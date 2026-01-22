from ..utils.config import config

class AuthService:
    @staticmethod
    def validate_token(device_id: str, token: str) -> bool:
        """验证设备token"""
        if device_id not in config.DEVICE_TOKENS:
            return False
        return config.DEVICE_TOKENS[device_id] == token

auth_service = AuthService()