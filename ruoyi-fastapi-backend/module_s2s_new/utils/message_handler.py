# file name: message_handler.py (修复版)
import struct
import gzip
import json
from typing import Optional, Tuple, Dict, Any
from utils.log_util import logger
from ..utils.get_session_req import generate_start_session_req
from ..models.device_persona import DevicePersonaConfig
import uuid

class MessageHandler:
    """消息处理工具类，基于设备端协议解析"""
    
    @staticmethod
    def parse_message_code(data: bytes) -> Optional[int]:
        """
        解析消息码（只返回命令码/事件码）
        只有当Message type specific flags == 0b0100时才返回事件码
        """
        if len(data) < 4:
            return None
        
        try:
            # 解析头部信息
            protocol_version = data[0] >> 4
            header_size = data[0] & 0x0f
            message_type = data[1] >> 4
            message_type_specific_flags = data[1] & 0x0f
            
            # 检查是否是0b0100（有事件）
            if message_type_specific_flags != 0b0100:
                return None
            
            # 计算头部总字节数
            header_total_bytes = header_size * 4
            
            if len(data) < header_total_bytes + 4:
                return None
            
            # 跳过头部
            offset = header_total_bytes
            
            # 命令码/事件码在头部之后
            command_or_event_code = int.from_bytes(data[offset:offset+4], 'big', signed=False)
            
            return command_or_event_code
            
        except Exception as e:
            logger.debug(f"解析消息码失败: {e}")
            return None
    
    @staticmethod
    def parse_session_id_and_payload(data: bytes) -> Tuple[Optional[str], Optional[Dict]]:
        """
        解析session_id和payload
        返回: (session_id, payload_dict)
        """
        try:
            if len(data) < 4:
                return None, None
            
            # 解析头部信息
            protocol_version = data[0] >> 4
            header_size = data[0] & 0x0f
            message_type = data[1] >> 4
            message_type_specific_flags = data[1] & 0x0f
            serialization_method = data[2] >> 4
            message_compression = data[2] & 0x0f
            
            # 计算头部总字节数
            header_total_bytes = header_size * 4
            offset = header_total_bytes
            
            # 跳过命令码/事件码（4字节）
            offset += 4
            
            # 解析session_id长度（4字节）
            if len(data) < offset + 4:
                return None, None
            
            session_id_len = int.from_bytes(data[offset:offset+4], 'big', signed=True)
            offset += 4
            
            # 解析session_id
            session_id = None
            if session_id_len > 0 and len(data) >= offset + session_id_len:
                session_id = data[offset:offset+session_id_len].decode('utf-8', errors='ignore')
                offset += session_id_len
            
            # 解析payload长度（4字节）
            if len(data) < offset + 4:
                return session_id, None
            
            payload_len = int.from_bytes(data[offset:offset+4], 'big', signed=False)
            offset += 4
            
            # 解析payload
            if payload_len > 0 and len(data) >= offset + payload_len:
                payload_raw = data[offset:offset+payload_len]
                
                # 解析payload
                try:
                    # 根据压缩类型解压
                    if message_compression == 0b0001:  # GZIP
                        decompressed = gzip.decompress(payload_raw)
                    else:
                        decompressed = payload_raw
                    
                    # 根据序列化方法解析
                    if serialization_method == 0b0001:  # JSON
                        payload_str = decompressed.decode('utf-8', errors='ignore')
                        payload_dict = json.loads(payload_str)
                        return session_id, payload_dict
                except Exception as e:
                    logger.debug(f"解析payload失败: {e}")
            
            return session_id, None
            
        except Exception as e:
            logger.error(f"解析session_id和payload失败: {e}")
            return None, None

    @staticmethod
    def log_command_100(data: bytes, connection_id: str, device_id: str):
        """处理并记录命令码100的消息 - StartSession请求"""
        try:
            # 解析session_id和payload
            session_id, payload = MessageHandler.parse_session_id_and_payload(data)
            
            logger.info(
                f"🔵 捕获命令码100 (StartSession): "
                f"connection_id={connection_id}, "
                f"device_id={device_id}, "
                f"session_id={session_id if session_id else 'None'}"
            )
            
            logger.info(f"📦 消息长度: {len(data)}字节")
            
            if payload:
                # 直接输出完整的JSON
                logger.info("📋 StartSession请求配置:")
                formatted_json = json.dumps(payload, ensure_ascii=False, indent=2)
                logger.info(f"\n{formatted_json}")
            else:
                logger.warning("⚠️  StartSession请求payload解析失败")
                
        except Exception as e:
            logger.error(f"处理命令码100失败: {e}")
        
        return True
    
    @staticmethod
    async def process_command_100_and_replace_payload(data: bytes, device_id: str) -> bytes:
        """
        处理命令码100的消息，替换或生成payload
        返回: 处理后的完整消息字节
        """
        try:
            if len(data) < 4:
                logger.warning("消息长度不足，无法处理")
                return data
            
            # 1. 解析原消息的头部
            protocol_version = data[0] >> 4
            header_size = data[0] & 0x0f
            message_type = data[1] >> 4
            message_type_specific_flags = data[1] & 0x0f
            serialization_method = data[2] >> 4
            message_compression = data[2] & 0x0f
            reserved = data[3]
            
            # 计算头部总字节数
            header_total_bytes = header_size * 4
            
            if len(data) < header_total_bytes:
                logger.warning("消息长度不足，无法处理")
                return data
            
            # 2. 获取完整的原消息结构
            offset = header_total_bytes
            
            # 检查是否是命令码100
            if len(data) < offset + 4:
                logger.warning("无法解析命令码")
                return data
            
            command_code = int.from_bytes(data[offset:offset+4], 'big', signed=False)
            if command_code != 100:
                logger.warning(f"不是命令码100，而是{command_code}，跳过处理")
                return data
            
            offset += 4
            
            # 3. 获取session_id长度和session_id
            if len(data) < offset + 4:
                logger.warning("无法解析session_id长度")
                return data
            
            session_id_len = int.from_bytes(data[offset:offset+4], 'big', signed=True)
            offset += 4
            
            session_id = ""
            if session_id_len > 0 and len(data) >= offset + session_id_len:
                session_id = data[offset:offset+session_id_len].decode('utf-8', errors='ignore')
                offset += session_id_len
            else:
                # 如果没有session_id，生成一个
                session_id = str(uuid.uuid4())
                session_id_len = len(session_id.encode('utf-8'))
            
            # 4. 获取原payload长度
            if len(data) < offset + 4:
                logger.warning("无法解析原payload长度")
                return data
            
            original_payload_len = int.from_bytes(data[offset:offset+4], 'big', signed=False)
            offset += 4
            
            # 记录原始payload内容（如果需要调试）
            original_payload = data[offset:offset+original_payload_len] if original_payload_len > 0 else b''
            
            # 5. 生成新的payload配置
            new_payload_dict = await generate_start_session_req(device_id)
            
            # 6. 序列化和压缩新的payload（保持与原始相同的格式）
            # 序列化为JSON
            payload_str = json.dumps(new_payload_dict, ensure_ascii=False)
            payload_bytes = payload_str.encode('utf-8')
            
            # 压缩payload（保持与原始相同的压缩方式）
            if message_compression == 0b0001:  # GZIP
                compressed_payload = gzip.compress(payload_bytes)
            else:
                compressed_payload = payload_bytes
            
            # 7. 重新计算payload长度
            new_payload_len = len(compressed_payload)
            
            # 8. 构建新消息（保持与原始完全相同的结构）
            new_message = bytearray()
            
            # 添加头部（保持原始头部不变）
            new_message.extend(data[:header_total_bytes])
            
            # 添加命令码100
            new_message.extend((100).to_bytes(4, 'big'))
            
            # 添加session_id长度和session_id
            session_id_bytes = session_id.encode('utf-8')
            new_message.extend(len(session_id_bytes).to_bytes(4, 'big', signed=True))
            new_message.extend(session_id_bytes)
            
            # 添加新的payload长度
            new_message.extend(new_payload_len.to_bytes(4, 'big'))
            
            # 添加新的payload
            new_message.extend(compressed_payload)
            
            # 转换为bytes
            result_bytes = bytes(new_message)
            
            logger.info(f"✅ 成功处理命令码100消息，设备ID: {device_id}")
            logger.info(f"📦 原始消息长度: {len(data)}字节")
            logger.info(f"📦 新消息长度: {len(result_bytes)}字节")
            logger.info(f"🔑 session_id: {session_id}")
            logger.info(f"📊 session_id长度: {len(session_id_bytes)}字节")
            logger.info(f"📊 新payload长度: {new_payload_len}字节")
            
            # 如果需要调试，可以输出JSON内容
            # logger.info(f"📋 新payload内容:")
            # formatted_json = json.dumps(new_payload_dict, ensure_ascii=False, indent=2)
            # logger.info(f"\n{formatted_json}")
            
            return result_bytes
            
        except Exception as e:
            logger.error(f"处理命令码100消息失败: {e}")
            import traceback
            logger.error(f"详细错误: {traceback.format_exc()}")
            # 如果处理失败，返回原始数据
            return data

    @staticmethod
    def log_event_150(data: bytes, connection_id: str):
        """处理并记录事件码150的消息"""
        try:
            # 解析session_id和payload
            session_id, payload = MessageHandler.parse_session_id_and_payload(data)
            
            logger.info(
                f"🟡 捕获事件码150: "
                f"connection_id={connection_id}, "
                f"session_id={session_id if session_id else 'None'}"
            )
            
            if payload:
                # 直接输出完整的JSON
                logger.info("📋 事件150 payload内容:")
                formatted_json = json.dumps(payload, ensure_ascii=False, indent=2)
                logger.info(f"\n{formatted_json}")
            else:
                logger.warning("⚠️  事件150 payload解析失败")
                
        except Exception as e:
            logger.error(f"处理事件码150失败: {e}")
        
        return True

    @staticmethod
    async def process_event_150_and_update_dialog_id(data: bytes, device_id: str) -> bool:
        """
        处理事件码150的消息，提取dialog_id并更新到数据库
        只更新dialog_id字段，其他配置保持不变
        返回: 是否成功更新
        """
        try:
            logger.info(f"🟡 处理事件码150，设备ID: {device_id}")
            
            # 1. 解析payload
            _, payload = MessageHandler.parse_session_id_and_payload(data)
            
            if not payload:
                logger.warning(f"⚠️  事件码150 payload解析失败")
                return False
            
            # 2. 提取dialog_id
            dialog_id = payload.get("dialog_id") if isinstance(payload, dict) else None
            
            if not dialog_id:
                logger.warning(f"⚠️  事件码150中未找到dialog_id")
                return False
            
            logger.info(f"📝 提取到dialog_id: {dialog_id}")
            
            # 3. 获取数据库连接
            from config.get_db import get_db
            from sqlalchemy.future import select
            from sqlalchemy import update
            
            db_gen = get_db()
            db = await anext(db_gen)
            
            try:
                # 4. 检查设备是否存在
                result = await db.execute(
                    select(DevicePersonaConfig).where(DevicePersonaConfig.device_id == device_id)
                )
                device_config = result.scalar_one_or_none()
                
                if not device_config:
                    logger.warning(f"⚠️  数据库中未找到设备 {device_id}，跳过更新")
                    return False
                
                # 5. 检查是否已有dialog_id
                if device_config.dialog_id:
                    logger.info(f"📊 设备 {device_id} 已有dialog_id: {device_config.dialog_id}，跳过更新")
                    return True
                
                # 6. 更新dialog_id
                await db.execute(
                    update(DevicePersonaConfig)
                    .where(DevicePersonaConfig.device_id == device_id)
                    .values(dialog_id=dialog_id)
                )
                await db.commit()
                
                logger.info(f"✅ 成功更新设备 {device_id} 的dialog_id: {dialog_id}")
                return True
                
            finally:
                await db.close()
                
        except Exception as e:
            logger.error(f"❌ 处理事件码150失败: {e}")
            return False

    @staticmethod
    def log_event_550(data: bytes, connection_id: str):
        """处理并记录事件码550的消息 - ChatTTSText相关"""
        try:
            # 解析session_id和payload
            session_id, payload = MessageHandler.parse_session_id_and_payload(data)
            
            logger.info(
                f"🟣 捕获事件码550 (ChatTTSText相关): "
                f"connection_id={connection_id}, "
                f"session_id={session_id if session_id else 'None'}"
            )
            
            if payload:
                # 直接输出完整的JSON
                logger.info("📋 事件550 payload内容:")
                formatted_json = json.dumps(payload, ensure_ascii=False, indent=2)
                logger.info(f"\n{formatted_json}")
            else:
                logger.warning("⚠️  事件550 payload解析失败")
                
        except Exception as e:
            logger.error(f"处理事件码550失败: {e}")
        
        return True

    @staticmethod
    def log_event_559(data: bytes, connection_id: str):
        """处理并记录事件码559的消息 - ChatRAGText相关"""
        try:
            # 解析session_id和payload
            session_id, payload = MessageHandler.parse_session_id_and_payload(data)
            
            logger.info(
                f"🟢 捕获事件码559 (ChatRAGText相关): "
                f"connection_id={connection_id}, "
                f"session_id={session_id if session_id else 'None'}"
            )
            
            if payload:
                # 直接输出完整的JSON
                logger.info("📋 事件559 payload内容:")
                formatted_json = json.dumps(payload, ensure_ascii=False, indent=2)
                logger.info(f"\n{formatted_json}")
            else:
                logger.warning("⚠️  事件559 payload解析失败")
                
        except Exception as e:
            logger.error(f"处理事件码559失败: {e}")
        
        return True
    
    @staticmethod
    def parse_event_550_content(data: bytes) -> Optional[Dict]:
        """解析事件码550的内容"""
        try:
            _, payload = MessageHandler.parse_session_id_and_payload(data)
            
            if not payload:
                return None
            
            # 提取content和相关信息
            content = payload.get("content", "")
            question_id = payload.get("question_id", "")
            reply_id = payload.get("reply_id", "")
            
            return {
                "content": content,
                "question_id": question_id,
                "reply_id": reply_id
            }
        except Exception as e:
            logger.debug(f"解析事件550内容失败: {e}")
            return None

    @staticmethod
    def parse_event_559_info(data: bytes) -> Optional[Dict]:
        """解析事件码559的信息"""
        try:
            _, payload = MessageHandler.parse_session_id_and_payload(data)
            
            if not payload:
                return None
            
            # 提取相关信息
            question_id = payload.get("question_id", "")
            reply_id = payload.get("reply_id", "")
            
            return {
                "question_id": question_id,
                "reply_id": reply_id
            }
        except Exception as e:
            logger.debug(f"解析事件559信息失败: {e}")
            return None

    @staticmethod
    def generate_event_750_message(session_id: str, function_id: str) -> bytes:
        """
        生成事件码750的消息
        
        格式:
        - 头部: (0b0001, 0b0001, 0b1001, 0b0100, 0b0001, 0b0001, 0x00)
        - 事件码: 750 (4字节)
        - payload大小: (4字节)
        - payload: GZIP压缩的JSON {"function_id": FUNCTION_ID}
        """
        try:
            # 1. 构建协议头 (4字节)
            byte1 = (0b0001 << 4) | 0b0001  # protocol_version=1, header_size=1
            byte2 = (0b1001 << 4) | 0b0100  # SERVER_FULL_RESPONSE, MSG_WITH_EVENT
            byte3 = (0b0001 << 4) | 0b0001  # JSON序列化, GZIP压缩
            byte4 = 0x00  # reserved
            
            header = bytes([byte1, byte2, byte3, byte4])
            
            # 2. 事件码 (4字节) - 750
            event_code = 750
            event_bytes = struct.pack('>I', event_code)
            
            # 3. session_id (4字节长度 + 变长数据)
            session_id_bytes = session_id.encode('utf-8') if session_id else b''
            session_id_len_bytes = struct.pack('>I', len(session_id_bytes))
            
            # 4. payload (JSON压缩)
            payload_dict = {"function_id": function_id}
            payload_json = json.dumps(payload_dict, ensure_ascii=False)
            payload_bytes = gzip.compress(payload_json.encode('utf-8'))
            payload_len_bytes = struct.pack('>I', len(payload_bytes))
            
            # 5. 组合完整消息
            full_message = (
                header +           # 4字节
                event_bytes +      # 4字节
                session_id_len_bytes +  # 4字节
                session_id_bytes +      # 变长
                payload_len_bytes +     # 4字节
                payload_bytes           # 变长
            )
            
            logger.info(f"📤 生成750事件消息: function_id={function_id}, "
                    f"session_id={session_id}, 消息长度={len(full_message)}")
            
            return full_message
            
        except Exception as e:
            logger.error(f"生成750事件消息失败: {e}")
            import traceback
            logger.error(f"详细错误: {traceback.format_exc()}")
            return b""
    
    @staticmethod
    def process_forward_message(data: bytes, connection_id: str, device_id: str):
        """处理转发到AI的消息"""
        # 解析消息码
        message_code = MessageHandler.parse_message_code(data)
        
        if message_code == 100:
            MessageHandler.log_command_100(data, connection_id, device_id)
    
    @staticmethod
    def process_send_message(data: bytes, connection_id: str):
        """处理发送到设备的消息"""
        # 解析消息码
        message_code = MessageHandler.parse_message_code(data)
        
        if message_code == 150:
            MessageHandler.log_event_150(data, connection_id)
        elif message_code == 550:
            MessageHandler.log_event_550(data, connection_id)
        elif message_code == 559:
            MessageHandler.log_event_559(data, connection_id)