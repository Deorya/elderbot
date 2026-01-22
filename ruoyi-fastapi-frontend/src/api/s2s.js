// src/api/s2s.js
import request from '@/utils/request'

// S2S配置管理API
export function getAIConfigs() {
  return request({
    url: '/s2s/config/ai-configs',
    method: 'get'
  })
}

export function getAIConfig(configId) {
  return request({
    url: `/s2s/config/ai-configs/${configId}`,
    method: 'get'
  })
}

export function createAIConfig(data) {
  return request({
    url: '/s2s/config/ai-configs',
    method: 'post',
    data
  })
}

export function updateAIConfig(configId, data) {
  // 重要：确保URL没有末尾斜杠，并且正确拼接configId
  const url = `/s2s/config/ai-configs/${configId}`;
  console.log('Update AI Config URL:', url); // 调试用
  return request({
    url: url,
    method: 'put',
    data
  })
}

export function deleteAIConfig(configId) {
  return request({
    url: `/s2s/config/ai-configs/${configId}`,
    method: 'delete'
  })
}

export function reloadConfigs() {
  return request({
    url: '/s2s/config/reload',
    method: 'post'
  })
}

// 注意：修复路径，不要重复前缀
// S2S连接管理API - 注意这些接口路径以 /s2s_manager 开头
export function getConnections() {
  return request({
    url: '/s2s_manager/connections',
    method: 'get'
  })
}

export function getConnectionStats() {
  return request({
    url: '/s2s_manager/detailed-stats',
    method: 'get'
  })
}

export function disconnectConnection(data) {
  return request({
    url: '/s2s_manager/disconnect',
    method: 'post',
    data
  })
}

export function endSession(data) {
  return request({
    url: '/s2s_manager/end-session',
    method: 'post',
    data
  })
}