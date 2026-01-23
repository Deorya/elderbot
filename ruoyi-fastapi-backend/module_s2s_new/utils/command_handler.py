import re
from typing import Tuple, Optional, Dict, Any
from utils.log_util import logger

class CommandHandler:
    """命令处理工具类，用于识别和处理累积文本中的指令"""
    
    # 预定义的命令模式 - 修正正则表达式
    COMMAND_PATTERNS = {
        # 智能家居控制 - 添加具体的关键词匹配
        "light_on": re.compile(
            r'(?:好的，)?(?:已|已经|正在|马上)?(?:为您)?(?:打开|开启|开)(?:灯|电灯|照明|灯光)|'  # 第一种表达方式
            r'请?(?:打开|开启|开)灯|'  # 第二种表达方式
            r'灯?打开了?吧?',  # 第三种表达方式
            re.IGNORECASE
        ),
        "light_off": re.compile(
            r'(?:好的，)?(?:已|已经|正在|马上)?(?:为您)?(?:关闭|关掉|关)(?:灯|电灯|照明|灯光)|'  # 第一种表达方式
            r'请?(?:关闭|关掉|关)灯|'  # 第二种表达方式
            r'灯?关了?吧?',  # 第三种表达方式
            re.IGNORECASE
        ),
    }
    
    # 命令到function_id的映射
    COMMAND_TO_FUNCTION_ID = {
        "light_on": "LIGHT_ON",
        "light_off": "LIGHT_OFF",
    }
    
    @staticmethod
    def process_text(text: str) -> Tuple[bool, Optional[str], Optional[dict]]:
        """
        处理文本，判断是否为命令并提取相关信息
        
        Args:
            text: 累积的文本内容
            
        Returns:
            Tuple[bool, Optional[str], Optional[dict]]:
                - is_command: 是否为命令
                - function_id: 命令ID（如果是命令）
                - extra_data: 额外数据
        """
        if not text:
            return False, None, None
        
        # 去除首尾空白
        text = text.strip()
        logger.debug(f"🔍 处理文本: '{text}'")
        
        # 检查是否匹配任何命令模式
        for command_type, pattern in CommandHandler.COMMAND_PATTERNS.items():
            match = pattern.search(text)
            if match:
                # 检查是否是真的匹配到了关键词，而不是空匹配
                matched_text = match.group()
                if matched_text and len(matched_text.strip()) > 0:
                    function_id = CommandHandler.COMMAND_TO_FUNCTION_ID.get(command_type)
                    extra_data = {}
                    
                    logger.info(f"✅ 识别到命令: {command_type} -> {function_id}, 匹配内容: '{matched_text}'")
                    return True, function_id, extra_data
        
        logger.debug(f"📝 非命令文本: '{text}'")
        return False, None, None
    
    @staticmethod
    def process_accumulated_text(accumulated_text: str) -> Tuple[bool, str]:
        """
        处理累积的文本，返回是否为命令和对应的function_id
        
        Args:
            accumulated_text: 累积的文本
            
        Returns:
            Tuple[bool, str]: (is_command, function_id)
        """
        is_command, function_id, extra_data = CommandHandler.process_text(accumulated_text)
        
        if is_command and function_id:
            logger.info(f"🎯 识别到命令: {function_id}, 文本: '{accumulated_text}'")
            return True, function_id
        
        logger.debug(f"📝 非命令文本: '{accumulated_text}'")
        return False, ""