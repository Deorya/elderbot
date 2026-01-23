// src/api/functionRecognition.js
import request from '@/utils/request'

// 基础URL
const BASE_URL = '/s2s_function_recognition'

/**
 * 功能识别管理API
 */
export default {
  /**
   * 获取功能识别列表
   * @param {Object} params 查询参数
   * @returns {Promise}
   */
  getList(params) {
    return request({
      url: `${BASE_URL}/list`,
      method: 'get',
      params
    })
  },

  /**
   * 获取功能识别详情
   * @param {Number} id ID
   * @returns {Promise}
   */
  getDetail(id) {
    return request({
      url: `${BASE_URL}/${id}`,
      method: 'get'
    })
  },

  /**
   * 创建功能识别规则
   * @param {Object} data 规则数据
   * @returns {Promise}
   */
  create(data) {
    return request({
      url: BASE_URL,
      method: 'post',
      data
    })
  },

  /**
   * 更新功能识别规则
   * @param {Number} id ID
   * @param {Object} data 规则数据
   * @returns {Promise}
   */
  update(id, data) {
    return request({
      url: `${BASE_URL}/${id}`,
      method: 'put',
      data
    })
  },

  /**
   * 删除功能识别规则
   * @param {Number} id ID
   * @returns {Promise}
   */
  delete(id) {
    return request({
      url: `${BASE_URL}/${id}`,
      method: 'delete'
    })
  },

  /**
   * 启用功能识别规则
   * @param {Number} id ID
   * @returns {Promise}
   */
  enable(id) {
    return request({
      url: `${BASE_URL}/${id}/enable`,
      method: 'post'
    })
  },

  /**
   * 禁用功能识别规则
   * @param {Number} id ID
   * @returns {Promise}
   */
  disable(id) {
    return request({
      url: `${BASE_URL}/${id}/disable`,
      method: 'post'
    })
  },

  /**
   * 测试正则表达式匹配
   * @param {Object} data 测试数据
   * @returns {Promise}
   */
  testRegex(data) {
    return request({
      url: `${BASE_URL}/test`,
      method: 'post',
      data
    })
  },

  /**
   * 批量操作
   * @param {Object} data 批量操作数据
   * @returns {Promise}
   */
  batchOperation(data) {
    return request({
      url: `${BASE_URL}/batch`,
      method: 'post',
      data
    })
  },

  /**
   * 刷新命令处理器缓存
   * @returns {Promise}
   */
  refreshCache() {
    return request({
      url: `${BASE_URL}/refresh`,
      method: 'post'
    })
  },

  /**
   * 获取统计信息
   * @returns {Promise}
   */
  getStats() {
    return request({
      url: `${BASE_URL}/stats`,
      method: 'get'
    })
  },

  /**
   * 导出功能识别规则
   * @returns {Promise}
   */
  exportData() {
    return request({
      url: `${BASE_URL}/export`,
      method: 'get'
    })
  },

  /**
   * 健康检查
   * @returns {Promise}
   */
  healthCheck() {
    return request({
      url: `${BASE_URL}/health`,
      method: 'get'
    })
  }
}