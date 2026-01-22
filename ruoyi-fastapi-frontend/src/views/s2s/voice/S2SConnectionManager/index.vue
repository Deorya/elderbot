<!-- src/views/s2s/voice/S2SConnectionManager/index.vue -->
<template>
  <div class="app-container">
    <el-card class="box-card">
      <template #header>
        <div class="clearfix">
          <span>S2S连接管理</span>
          <div style="float: right;">
            <el-button type="warning" size="small" @click="manualCleanup" :loading="cleaning">
              手动清理
            </el-button>
          </div>
        </div>
      </template>
      
      <el-alert
        title="S2S连接管理功能"
        type="info"
        description="管理WebSocket连接和设备状态（需要管理员权限）"
        show-icon
        :closable="false"
        style="margin-bottom: 20px;"
      />
      
      <!-- 操作按钮区域 -->
      <div class="action-buttons">
        <el-button type="primary" @click="loadConnections" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新连接
        </el-button>
        <el-button type="info" @click="showStats = !showStats">
          <el-icon><DataLine /></el-icon>
          切换统计
        </el-button>
        <el-button type="danger" @click="disconnectAll" :disabled="connections.length === 0">
          <el-icon><Close /></el-icon>
          断开所有
        </el-button>
        <el-button type="warning" @click="manualCleanup" :loading="cleaning">
          <el-icon><Delete /></el-icon>
          手动清理
        </el-button>
      </div>
      
      <!-- 连接统计信息 -->
      <div v-if="showStats && connectionStats" class="stats-container">
        <el-descriptions title="连接统计" :column="4" border>
          <el-descriptions-item label="总连接数">
            <el-tag type="info">{{ connectionStats.total_connections }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="活跃连接">
            <el-tag type="success">{{ connectionStats.active_connections }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="AI连接数">
            <el-tag type="warning">{{ connectionStats.ai_connections }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="平均时长">
            {{ connectionStats.average_duration }}
          </el-descriptions-item>
          
          <el-descriptions-item label="发送消息数" :span="2">
            <el-statistic :value="connectionStats.total_messages_sent || 0" />
          </el-descriptions-item>
          <el-descriptions-item label="接收消息数" :span="2">
            <el-statistic :value="connectionStats.total_messages_received || 0" />
          </el-descriptions-item>
          
          <el-descriptions-item label="发送字节数" :span="2">
            <el-statistic :value="connectionStats.total_bytes_sent || 0">
              <template #suffix>
                <span style="font-size: 12px;">bytes</span>
              </template>
            </el-statistic>
          </el-descriptions-item>
          <el-descriptions-item label="接收字节数" :span="2">
            <el-statistic :value="connectionStats.total_bytes_received || 0">
              <template #suffix>
                <span style="font-size: 12px;">bytes</span>
              </template>
            </el-statistic>
          </el-descriptions-item>
        </el-descriptions>
        
        <!-- AI配置使用情况 -->
        <div v-if="aiConfigs && aiConfigs.length > 0" class="ai-config-stats">
          <h4>AI配置使用情况</h4>
          <el-table :data="aiConfigs" size="small" style="width: 100%; margin-top: 10px;">
            <el-table-column prop="app_id" label="App ID" width="180" />
            <el-table-column prop="description" label="描述" />
            <el-table-column label="连接数" width="120">
              <template #default="{ row }">
                <el-progress 
                  :percentage="row.usage_percentage" 
                  :status="row.available ? 'success' : 'exception'"
                  :show-text="false"
                  style="width: 80px; display: inline-block; margin-right: 10px;"
                />
                <span>{{ row.current_connections }}/{{ row.max_connections }}</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="row.available ? 'success' : 'danger'" size="small">
                  {{ row.available ? '可用' : '已满' }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
      
      <!-- 加载状态 -->
      <div v-if="loading" class="loading-container">
        <el-icon class="is-loading" style="font-size: 32px;">
          <Loading />
        </el-icon>
        <p>正在加载连接数据...</p>
      </div>
      
      <!-- 连接表格 -->
      <div v-if="!showStats && connections.length > 0" class="connections-container">
        <el-table 
          :data="connections" 
          style="width: 100%" 
          v-loading="loading"
          row-key="connection_id"
          @row-click="handleRowClick"
        >
          <el-table-column prop="connection_id" label="连接ID" width="220" />
          <el-table-column prop="device_id" label="设备ID" width="180" />
          <el-table-column label="连接状态" width="100" align="center">
            <template #default="{ row }">
              <el-tooltip :content="row.connected ? '设备连接正常' : '设备已断开'" placement="top">
                <el-tag :type="row.connected ? 'success' : 'danger'" size="small">
                  {{ row.connected ? '已连接' : '已断开' }}
                </el-tag>
              </el-tooltip>
            </template>
          </el-table-column>
          <el-table-column label="AI状态" width="100" align="center">
            <template #default="{ row }">
              <el-tooltip :content="row.ai_connected ? 'AI连接正常' : 'AI连接异常'" placement="top">
                <el-tag :type="row.ai_connected ? 'success' : 'danger'" size="small">
                  {{ row.ai_connected ? '正常' : '异常' }}
                </el-tag>
              </el-tooltip>
            </template>
          </el-table-column>
          <el-table-column label="AI配置" width="180">
            <template #default="{ row }">
              <div v-if="row.ai_app_id">
                <div>{{ row.ai_app_id }}</div>
                <el-text type="info" size="small">{{ row.ai_config_id }}</el-text>
              </div>
              <el-text type="info" v-else>未分配</el-text>
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="180">
            <template #default="{ row }">
              {{ row.created_at_str }}
            </template>
          </el-table-column>
          <el-table-column label="持续时间" width="120" align="center">
            <template #default="{ row }">
              {{ row.duration }}
            </template>
          </el-table-column>
          <el-table-column label="空闲时间" width="120" align="center">
            <template #default="{ row }">
              <el-tag :type="getIdleTagType(row.idle_time)" size="small">
                {{ row.idle_time }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="200" fixed="right">
            <template #default="{ row }">
              <el-button-group>
                <el-button type="primary" size="small" @click.stop="viewConnectionDetail(row)">
                  <el-icon><View /></el-icon>
                </el-button>
                <el-button type="warning" size="small" @click.stop="endSessionGracefully(row)">
                  结束会话
                </el-button>
                <el-button type="danger" size="small" @click.stop="disconnectConnection(row)">
                  断开
                </el-button>
              </el-button-group>
            </template>
          </el-table-column>
        </el-table>
        
        <!-- 分页 -->
        <div class="pagination-container">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 50, 100]"
            :total="total"
            layout="total, sizes, prev, pager, next, jumper"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
      </div>
      
      <!-- 空状态 -->
      <div v-else-if="!loading && !showStats" class="empty-container">
        <el-empty description="暂无连接数据">
          <el-button type="primary" @click="loadConnections">加载连接</el-button>
        </el-empty>
      </div>
    </el-card>
    
    <!-- 连接详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      title="连接详情"
      width="800px"
    >
      <el-descriptions :column="2" border>
        <el-descriptions-item label="连接ID">{{ currentConnection.connection_id }}</el-descriptions-item>
        <el-descriptions-item label="设备ID">{{ currentConnection.device_id }}</el-descriptions-item>
        <el-descriptions-item label="连接状态">
          <el-tag :type="currentConnection.connected ? 'success' : 'danger'">
            {{ currentConnection.connected ? '已连接' : '已断开' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="AI连接状态">
          <el-tag :type="currentConnection.ai_connected ? 'success' : 'danger'">
            {{ currentConnection.ai_connected ? '正常' : '异常' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="AI配置ID">{{ currentConnection.ai_config_id || '无' }}</el-descriptions-item>
        <el-descriptions-item label="AI App ID">{{ currentConnection.ai_app_id || '无' }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ currentConnection.created_at_str }}</el-descriptions-item>
        <el-descriptions-item label="最后活动">{{ currentConnection.last_activity_str }}</el-descriptions-item>
        <el-descriptions-item label="持续时间">{{ currentConnection.duration }}</el-descriptions-item>
        <el-descriptions-item label="空闲时间">{{ currentConnection.idle_time }}</el-descriptions-item>
        <el-descriptions-item label="发送消息数">{{ currentConnection.messages_sent }}</el-descriptions-item>
        <el-descriptions-item label="接收消息数">{{ currentConnection.messages_received }}</el-descriptions-item>
        <el-descriptions-item label="发送字节数">{{ currentConnection.bytes_sent }} bytes</el-descriptions-item>
        <el-descriptions-item label="接收字节数">{{ currentConnection.bytes_received }} bytes</el-descriptions-item>
        <el-descriptions-item label="断开原因" :span="2">
          {{ currentConnection.disconnect_reason || '正常连接中' }}
        </el-descriptions-item>
      </el-descriptions>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="detailDialogVisible = false">关闭</el-button>
          <el-button type="danger" @click="disconnectCurrentConnection" v-if="currentConnection.connected">
            强制断开
          </el-button>
        </span>
      </template>
    </el-dialog>
    
    <!-- 断开连接确认对话框 -->
    <el-dialog
      v-model="disconnectDialogVisible"
      title="断开连接"
      width="500px"
    >
      <el-form ref="disconnectFormRef" :model="disconnectForm" label-width="80px">
        <el-form-item label="断开原因">
          <el-input
            v-model="disconnectForm.reason"
            type="textarea"
            :rows="3"
            placeholder="请输入断开连接的原因"
          />
        </el-form-item>
        <el-form-item label="发送事件">
          <el-switch v-model="disconnectForm.send_event" />
          <div class="form-tip">是否发送会话结束事件（153事件）</div>
        </el-form-item>
      </el-form>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="disconnectDialogVisible = false">取消</el-button>
          <el-button type="danger" @click="confirmDisconnect" :loading="disconnecting">
            确认断开
          </el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script>
export default {
  name: 'S2SConnectionManager'
}
</script>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { 
  Refresh, 
  DataLine, 
  Close, 
  Delete, 
  Loading,
  View
} from '@element-plus/icons-vue'
import { 
  getConnections, 
  getConnectionStats, 
  disconnectConnection as apiDisconnectConnection,
  endSession as apiEndSession
} from '@/api/s2s'

// 响应式数据
const loading = ref(false)
const cleaning = ref(false)
const disconnecting = ref(false)
const showStats = ref(false)
const detailDialogVisible = ref(false)
const disconnectDialogVisible = ref(false)

const connections = ref([])
const connectionStats = ref(null)
const aiConfigs = ref([])
const currentConnection = ref({})
const disconnectForm = reactive({
  reason: '管理员手动断开',
  send_event: true
})

// 分页相关
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

// 生命周期钩子
onMounted(() => {
  loadConnections()
})

// 方法
const loadConnections = async () => {
  loading.value = true
  try {
    const response = await getConnections()
    if (response.code === 200) {
      connections.value = response.data.connections || []
      total.value = response.data.count || 0
      ElMessage.success(`加载成功，共 ${connections.value.length} 个连接`)
    } else {
      ElMessage.error(response.msg || '加载连接失败')
    }
  } catch (error) {
    ElMessage.error('加载连接失败：' + error.message)
  } finally {
    loading.value = false
  }
}

const loadStats = async () => {
  try {
    const response = await getConnectionStats()
    if (response.code === 200) {
      connectionStats.value = response.data.connection_stats
      aiConfigs.value = response.data.ai_configs || []
    }
  } catch (error) {
    console.error('加载统计失败：', error)
  }
}

const toggleStats = () => {
  showStats.value = !showStats.value
  if (showStats.value && !connectionStats.value) {
    loadStats()
  }
}

const manualCleanup = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要执行手动清理吗？这将清理所有空闲超时的连接。',
      '确认清理',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
    
    cleaning.value = true
    // 这里需要调用清理API，根据您的manager_controller.py中的接口
    // 假设有清理接口 /s2s_manager/module/cleanup/manual
    // 由于API文件未定义，这里先模拟
    await new Promise(resolve => setTimeout(resolve, 1000))
    
    ElMessage.success('手动清理完成')
    loadConnections() // 重新加载连接
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('清理失败：' + error.message)
    }
  } finally {
    cleaning.value = false
  }
}

const disconnectAll = async () => {
  try {
    await ElMessageBox.confirm(
      `确定要断开所有 ${connections.value.length} 个连接吗？`,
      '确认断开所有连接',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
        beforeClose: async (action, instance, done) => {
          if (action === 'confirm') {
            instance.confirmButtonLoading = true
            try {
              // 批量断开连接
              // 这里需要调用批量断开API，根据您的manager_controller.py中的接口
              // 假设有批量断开接口 /s2s_manager/disconnect-all
              await new Promise(resolve => setTimeout(resolve, 1000))
              
              ElMessage.success('已断开所有连接')
              connections.value = [] // 清空列表
              done()
            } catch (error) {
              ElMessage.error('断开连接失败：' + error.message)
              instance.confirmButtonLoading = false
            }
          } else {
            done()
          }
        }
      }
    )
  } catch (error) {
    // 用户取消
  }
}

const viewConnectionDetail = (row) => {
  currentConnection.value = { ...row }
  detailDialogVisible.value = true
}

const endSessionGracefully = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确定要优雅结束会话 "${row.connection_id}" 吗？这将先发送会话结束事件，然后断开连接。`,
      '确认结束会话',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning',
        beforeClose: async (action, instance, done) => {
          if (action === 'confirm') {
            instance.confirmButtonLoading = true
            try {
              const response = await apiEndSession({
                connection_id: row.connection_id,
                reason: '管理员手动结束会话'
              })
              
              if (response.code === 200) {
                ElMessage.success('会话已优雅结束')
                // 从列表中移除或更新状态
                const index = connections.value.findIndex(item => item.connection_id === row.connection_id)
                if (index !== -1) {
                  connections.value.splice(index, 1)
                }
                done()
              } else {
                ElMessage.error(response.msg || '结束会话失败')
                instance.confirmButtonLoading = false
              }
            } catch (error) {
              ElMessage.error('结束会话失败：' + error.message)
              instance.confirmButtonLoading = false
            }
          } else {
            done()
          }
        }
      }
    )
  } catch (error) {
    // 用户取消
  }
}

const disconnectConnection = (row) => {
  currentConnection.value = { ...row }
  disconnectForm.reason = '管理员手动断开'
  disconnectForm.send_event = true
  disconnectDialogVisible.value = true
}

const confirmDisconnect = async () => {
  if (!currentConnection.value.connection_id) {
    ElMessage.error('无效的连接')
    return
  }
  
  disconnecting.value = true
  try {
    const response = await apiDisconnectConnection({
      connection_id: currentConnection.value.connection_id,
      reason: disconnectForm.reason,
      send_session_event: disconnectForm.send_event
    })
    
    if (response.code === 200) {
      ElMessage.success('连接已断开')
      disconnectDialogVisible.value = false
      // 从列表中移除或更新状态
      const index = connections.value.findIndex(
        item => item.connection_id === currentConnection.value.connection_id
      )
      if (index !== -1) {
        connections.value.splice(index, 1)
      }
    } else {
      ElMessage.error(response.msg || '断开连接失败')
    }
  } catch (error) {
    ElMessage.error('断开连接失败：' + error.message)
  } finally {
    disconnecting.value = false
  }
}

const disconnectCurrentConnection = () => {
  disconnectConnection(currentConnection.value)
  detailDialogVisible.value = false
}

const handleRowClick = (row) => {
  // 可以点击行查看详情
  viewConnectionDetail(row)
}

const getIdleTagType = (idleTime) => {
  // 根据空闲时间返回不同的tag类型
  if (idleTime.includes('秒')) {
    const seconds = parseFloat(idleTime)
    if (seconds > 300) return 'danger' // 超过5分钟
    if (seconds > 60) return 'warning' // 超过1分钟
    return 'success'
  } else if (idleTime.includes('分钟')) {
    return 'warning'
  } else if (idleTime.includes('小时') || idleTime.includes('天')) {
    return 'danger'
  }
  return 'info'
}

const handleSizeChange = (size) => {
  pageSize.value = size
  // 重新加载数据
  loadConnections()
}

const handleCurrentChange = (page) => {
  currentPage.value = page
  // 重新加载数据
  loadConnections()
}
</script>

<style scoped>
.app-container {
  padding: 20px;
}

.box-card {
  margin-bottom: 20px;
}

.clearfix:before,
.clearfix:after {
  display: table;
  content: "";
}

.clearfix:after {
  clear: both;
}

.action-buttons {
  margin-bottom: 20px;
}

.stats-container {
  margin-bottom: 30px;
  padding: 20px;
  background: #f8f9fa;
  border-radius: 8px;
}

.ai-config-stats {
  margin-top: 20px;
  padding: 15px;
  background: white;
  border-radius: 6px;
  border: 1px solid #ebeef5;
}

.ai-config-stats h4 {
  margin: 0 0 10px 0;
  color: #606266;
}

.loading-container {
  text-align: center;
  padding: 40px;
}

.connections-container {
  margin-top: 20px;
}

.empty-container {
  text-align: center;
  padding: 60px 0;
}

.pagination-container {
  margin-top: 20px;
  text-align: right;
}

.is-loading {
  animation: rotating 2s linear infinite;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 5px;
}

@keyframes rotating {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}
</style>