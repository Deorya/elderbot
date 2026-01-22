# module_s2s_new/utils/protocol_utils.py
# -*- 协议处理工具类 -*-

import gzip
import json
from typing import Dict, Any, Tuple, Optional
import struct

class ProtocolUtils:
    """协议工具类，处理设备端和AI服务的协议转换"""

    @staticmethod
    def generate_session_failed_event(session_id: str, error_message: str) -> bytes:
        """
        生成153会话失败事件消息
        
        Args:
            session_id: 会话ID
            error_message: 错误信息
            
        Returns:
            完整的二进制消息
        """
        # 构建payload
        payload = {
            "error": error_message,
            "reason": "session_failed"
        }
        
        # 生成协议头
        header = ProtocolUtils.generate_header(
            message_type=0b1001,  # SERVER_FULL_RESPONSE
            message_type_specific_flags=0b0100,  # MSG_WITH_EVENT
            serial_method=0b0001,  # JSON
            compression_type=0b0001  # GZIP
        )
        
        # 事件码 (153)
        event_code = 153
        event_bytes = struct.pack('>I', event_code)
        
        # session_id
        session_id_bytes = session_id.encode('utf-8')
        session_id_len_bytes = struct.pack('>I', len(session_id_bytes))
        
        # payload
        payload_bytes = ProtocolUtils.json_to_bytes(payload)
        payload_len_bytes = struct.pack('>I', len(payload_bytes))
        
        # 组合完整消息
        full_message = (
            header +                # 4字节
            event_bytes +           # 4字节
            session_id_len_bytes +  # 4字节
            session_id_bytes +      # 变长
            payload_len_bytes +     # 4字节
            payload_bytes           # 变长
        )
        
        return full_message
    
    @staticmethod
    def generate_session_end_event(session_id: str, reason: str = "normal_end") -> bytes:
        """
        生成152会话结束事件消息
        
        Args:
            session_id: 会话ID
            reason: 结束原因
            
        Returns:
            完整的二进制消息
        """
        # 构建payload
        payload = {
            "reason": reason,
            "end_type": "normal"
        }
        
        # 生成协议头
        header = ProtocolUtils.generate_header(
            message_type=0b1001,  # SERVER_FULL_RESPONSE
            message_type_specific_flags=0b0100,  # MSG_WITH_EVENT
            serial_method=0b0001,  # JSON
            compression_type=0b0001  # GZIP
        )
        
        # 事件码 (152)
        event_code = 152
        event_bytes = struct.pack('>I', event_code)
        
        # session_id
        session_id_bytes = session_id.encode('utf-8')
        session_id_len_bytes = struct.pack('>I', len(session_id_bytes))
        
        # payload
        payload_bytes = ProtocolUtils.json_to_bytes(payload)
        payload_len_bytes = struct.pack('>I', len(payload_bytes))
        
        # 组合完整消息
        full_message = (
            header +                # 4字节
            event_bytes +           # 4字节
            session_id_len_bytes +  # 4字节
            session_id_bytes +      # 变长
            payload_len_bytes +     # 4字节
            payload_bytes           # 变长
        )
        
        return full_message

    
    @staticmethod
    def parse_header(data: bytes) -> Tuple[int, int, int, int, int, int, int]:
        """
        解析协议头
        返回: (protocol_version, header_size, message_type, message_type_specific_flags, 
               serial_method, compression_type, reserved_data)
        """
        if len(data) < 4:
            raise ValueError("协议头长度不足4字节")
        
        # 解析第一个字节
        byte1 = data[0]
        protocol_version = byte1 >> 4
        header_size = byte1 & 0x0f
        
        # 解析第二个字节
        byte2 = data[1]
        message_type = byte2 >> 4
        message_type_specific_flags = byte2 & 0x0f
        
        # 解析第三个字节
        byte3 = data[2]
        serial_method = byte3 >> 4
        compression_type = byte3 & 0x0f
        
        # 解析第四个字节
        byte4 = data[3]
        reserved_data = byte4
        
        return (protocol_version, header_size, message_type, message_type_specific_flags,
                serial_method, compression_type, reserved_data)
    
    @staticmethod
    def generate_header(
        message_type: int = 0b0001,
        message_type_specific_flags: int = 0b0100,
        serial_method: int = 0b0001,
        compression_type: int = 0b0001,
        reserved_data: int = 0x00
    ) -> bytes:
        """生成协议头"""
        header = bytearray()
        header_size = 1  # 固定header大小
        protocol_version = 0b0001
        
        header.append((protocol_version << 4) | header_size)
        header.append((message_type << 4) | message_type_specific_flags)
        header.append((serial_method << 4) | compression_type)
        header.append(reserved_data)
        
        return bytes(header)
    
    @staticmethod
    def extract_command(data: bytes) -> int:
        """从消息中提取命令码"""
        if len(data) < 8:  # 4字节header + 4字节命令码
            raise ValueError("消息长度不足")
        
        # 命令码位于header之后的4个字节
        command = struct.unpack('>I', data[4:8])[0]
        return command
    
    @staticmethod
    def replace_command(data: bytes, new_command: int) -> bytes:
        """替换消息中的命令码"""
        if len(data) < 8:
            raise ValueError("消息长度不足")
        
        # 替换命令码
        new_data = bytearray(data)
        new_data[4:8] = struct.pack('>I', new_command)
        return bytes(new_data)
    
    @staticmethod
    def gzip_compress(data: bytes) -> bytes:
        """gzip压缩"""
        return gzip.compress(data)
    
    @staticmethod
    def gzip_decompress(data: bytes) -> bytes:
        """gzip解压"""
        return gzip.decompress(data)
    
    @staticmethod
    def json_to_bytes(data: Dict[str, Any]) -> bytes:
        """JSON序列化并压缩"""
        json_str = json.dumps(data, ensure_ascii=False)
        return gzip.compress(json_str.encode('utf-8'))
    
    @staticmethod
    def bytes_to_json(data: bytes) -> Dict[str, Any]:
        """解压并JSON反序列化"""
        decompressed = gzip.decompress(data)
        return json.loads(decompressed.decode('utf-8'))
    
    @staticmethod
    def extract_event_code(data: bytes) -> Optional[int]:
        """从消息中提取事件码（如果有）"""
        if len(data) < 12:  # 4字节header + 4字节命令码 + 4字节事件码(可选)
            return None
        
        try:
            # 解析协议头
            message_type_specific_flags = data[1] & 0x0f
            
            # 检查是否有事件标志
            MSG_WITH_EVENT = 0b0100
            if message_type_specific_flags & MSG_WITH_EVENT:
                # 事件码位于命令码之后的4个字节
                event = struct.unpack('>I', data[8:12])[0]
                return event
        except:
            pass
        
        return None
    
    @staticmethod
    def extract_ai_event_code(data: bytes) -> Optional[int]:
        """从AI服务响应中提取事件码"""
        if len(data) < 8:
            return None
        
        try:
            # AI服务的协议格式可能不同
            # 尝试不同的偏移量
            for offset in [4, 8, 12]:
                if len(data) >= offset + 4:
                    event = struct.unpack('>I', data[offset:offset+4])[0]
                    # 过滤掉太大的值（可能是错误的偏移）
                    if event < 0xFFFF:
                        return event
        except:
            pass
        
        return None
    
    @staticmethod
    def replace_event_code(data: bytes, new_event_code: int) -> bytes:
        """替换消息中的事件码"""
        if len(data) < 12:
            return data
        
        # 检查是否有事件标志
        message_type_specific_flags = data[1] & 0x0f
        MSG_WITH_EVENT = 0b0100
        
        if message_type_specific_flags & MSG_WITH_EVENT:
            # 替换事件码
            new_data = bytearray(data)
            new_data[8:12] = struct.pack('>I', new_event_code)
            return bytes(new_data)
        
        return data