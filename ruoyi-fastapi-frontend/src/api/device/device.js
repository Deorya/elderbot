// device.js
import request from '@/utils/request'

// 获取设备列表
export function listDevice(query) {
  return request({
    url: '/device/list',
    method: 'get',
    params: query
  })
}

// 获取设备详情
export function getDevice(deviceId) {
  return request({
    url: `/device/${deviceId}`,
    method: 'get'
  })
}

// 添加设备
export function addDevice(data) {
  return request({
    url: '/device/add',
    method: 'post',
    data: data
  })
}

// 更新设备
export function updateDevice(data) {
  return request({
    url: `/device/update/${data.device_id}`,
    method: 'put',
    data: data
  })
}

// 删除设备
export function delDevice(deviceId, deleteReason) {
  return request({
    url: `/device/delete/${deviceId}`,
    method: 'delete',
    data: { delete_reason: deleteReason }
  })
}

// 绑定用户到设备
export function bindDevice(deviceId, userId) {
  return request({
    url: `/device/bind/${deviceId}`,
    method: 'post',
    params: { user_id: userId }
  })
}

// 解绑设备
export function unbindDevice(deviceId, reason) {
  const params = reason ? { reason } : {}
  return request({
    url: `/device/unbind/${deviceId}`,
    method: 'post',
    params
  })
}

// 导入设备
export function importDevice(file) {
  const formData = new FormData()
  formData.append('file', file)
  return request({
    url: '/device/import',
    method: 'post',
    data: formData,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

export default {
  listDevice,
  getDevice,
  addDevice,
  updateDevice,
  delDevice,
  bindDevice,
  unbindDevice,
  importDevice
}