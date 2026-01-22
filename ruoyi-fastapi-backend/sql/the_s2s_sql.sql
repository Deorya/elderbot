-- 创建 AI 服务配置表
CREATE TABLE IF NOT EXISTS s2s_ai_service_config (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '配置ID',
    config_id VARCHAR(50) UNIQUE NOT NULL COMMENT '配置唯一标识',
    app_id VARCHAR(50) NOT NULL COMMENT '应用ID',
    access_key VARCHAR(100) NOT NULL COMMENT '访问密钥',
    resource_id VARCHAR(100) NOT NULL COMMENT '资源ID',
    app_key VARCHAR(100) NOT NULL COMMENT '应用密钥',
    websocket_url VARCHAR(255) DEFAULT 'wss://openspeech.bytedance.com/api/v3/realtime/dialogue' COMMENT 'WebSocket地址',
    max_connections INT DEFAULT 100 COMMENT '最大连接数',
    description VARCHAR(255) DEFAULT '' COMMENT '配置描述',
    is_active TINYINT(1) DEFAULT 1 COMMENT '是否启用，1-启用，0-禁用',
    priority INT DEFAULT 0 COMMENT '优先级，数字越大优先级越高',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_app_id (app_id),
    INDEX idx_is_active (is_active),
    INDEX idx_priority (priority)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='S2S中间层AI服务配置表';

-- 插入默认配置
INSERT INTO s2s_ai_service_config 
(config_id, app_id, access_key, resource_id, app_key, websocket_url, max_connections, description, is_active, priority)
VALUES 
(
    'config_001', 
    '9010156589', 
    'a3Nz48vsjZxrGTxWffxzDfnBSi5_Hswi', 
    'volc.speech.dialog', 
    'PlgvMymc7f3tQnJ6', 
    'wss://openspeech.bytedance.com/api/v3/realtime/dialogue', 
    100, 
    '主要配置', 
    1, 
    10
);