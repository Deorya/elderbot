import re
import ast
from typing import Tuple, Optional, Dict, Any
from utils.log_util import logger
from config.database import AsyncSessionLocal
from sqlalchemy import select
from ..models.function_recognition import FunctionRecognition


class CommandHandler:
    """命令处理工具类，用于识别和处理累积文本中的指令"""
    
    # 类变量，用于存储命令模式
    _command_patterns = {}
    _is_initialized = False
    
    @classmethod
    async def _load_patterns_from_db(cls):
        """从数据库加载正则表达式和功能ID"""
        logger.info("📥 从数据库加载命令模式...")
        try:
            async with AsyncSessionLocal() as session:
                # 查询所有启用的命令模式
                query = select(FunctionRecognition).where(
                    FunctionRecognition.is_active == 1
                )
                result = await session.execute(query)
                patterns = result.scalars().all()
                
                # 清空现有模式
                cls._command_patterns = {}
                
                # 加载新的模式
                for pattern in patterns:
                    try:
                        # 解析正则表达式字符串
                        compiled_patterns = cls._parse_regex_patterns(pattern.regex_pattern)
                        
                        if compiled_patterns:
                            # 将多个正则表达式组合成一个，用|分隔
                            combined_pattern = "|".join([p.pattern for p in compiled_patterns])
                            compiled_pattern = re.compile(combined_pattern, re.IGNORECASE)
                            cls._command_patterns[pattern.function_id] = compiled_pattern
                            logger.debug(f"✅ 加载命令模式: {pattern.function_id}")
                        else:
                            logger.warning(f"⚠️ 命令模式 {pattern.function_id} 没有有效的正则表达式")
                            
                    except Exception as e:
                        logger.error(f"❌ 正则表达式处理失败: {pattern.regex_pattern}, 错误: {e}")
                
                cls._is_initialized = True
                logger.info(f"✅ 从数据库加载了 {len(cls._command_patterns)} 个命令模式")
                
        except Exception as e:
            logger.error(f"❌ 从数据库加载命令模式失败: {e}")
    
    @classmethod
    def _parse_regex_patterns(cls, pattern_str: str):
        """
        解析正则表达式字符串，支持多种格式
        """
        patterns = []
        
        try:
            pattern_str = pattern_str.strip()
            
            # 检测是否为列表格式
            if pattern_str.startswith('[') and pattern_str.endswith(']'):
                try:
                    parsed_list = ast.literal_eval(pattern_str)
                    
                    if isinstance(parsed_list, list):
                        for item in parsed_list:
                            try:
                                if isinstance(item, str):
                                    pattern = re.compile(item, re.IGNORECASE)
                                    patterns.append(pattern)
                            except re.error:
                                pass
                except:
                    # 解析失败，尝试作为单个正则表达式
                    try:
                        pattern = re.compile(pattern_str, re.IGNORECASE)
                        patterns.append(pattern)
                    except re.error:
                        pass
            else:
                # 单个正则表达式
                try:
                    pattern = re.compile(pattern_str, re.IGNORECASE)
                    patterns.append(pattern)
                except re.error:
                    pass
                    
        except Exception:
            pass
        
        return patterns
    
    @classmethod
    async def refresh_patterns(cls):
        """刷新命令模式，重新从数据库加载"""
        cls._is_initialized = False
        await cls._load_patterns_from_db()
    
    @classmethod
    async def process_text(cls, text: str) -> Tuple[bool, Optional[str], Optional[dict]]:
        """
        处理文本，判断是否为命令并提取相关信息
        """
        if not text:
            return False, None, None
        
        # 检查是否已初始化，如果没有则初始化
        if not cls._is_initialized:
            await cls._load_patterns_from_db()
        
        # 去除首尾空白
        text = text.strip()
        
        # 检查是否匹配任何命令模式
        for function_id, pattern in cls._command_patterns.items():
            match = pattern.search(text)
            if match:
                matched_text = match.group()
                if matched_text and len(matched_text.strip()) > 0:
                    logger.info(f"✅ 识别到命令: {function_id}")
                    return True, function_id, {}
        
        return False, None, None
    
    @classmethod
    async def process_accumulated_text(cls, accumulated_text: str) -> Tuple[bool, str]:
        """
        处理累积的文本，返回是否为命令和对应的function_id
        """
        is_command, function_id, extra_data = await cls.process_text(accumulated_text)
        
        print(accumulated_text,cls._command_patterns)

        if is_command and function_id:
            logger.info(f"🎯 识别到命令: {function_id}")
            return True, function_id
        
        return False, ""
