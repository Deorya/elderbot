<!-- src/views/s2s/voice/S2SConfigManager/index.vue -->
<template>
  <div class="app-container">
    <el-card class="box-card">
      <template #header>
        <div class="clearfix">
          <span>S2S配置管理</span>
          <div style="float: right;">
            <el-button type="info" size="small" @click="reloadConfigs">
              重新加载
            </el-button>
          </div>
        </div>
      </template>
      
      <el-alert
        title="S2S配置管理功能"
        type="info"
        description="管理AI服务配置和连接参数"
        show-icon
        :closable="false"
        style="margin-bottom: 20px;"
      />
      
      <!-- 操作按钮区域 -->
      <div class="action-buttons">
        <el-button type="primary" @click="loadConfigs" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新配置
        </el-button>
        <el-button type="success" @click="showAddDialog">
          <el-icon><Plus /></el-icon>
          添加配置
        </el-button>
        <el-button type="warning" @click="reloadConfigs" :loading="reloading">
          <el-icon><RefreshRight /></el-icon>
          重新加载
        </el-button>
      </div>
      
      <!-- 统计信息 -->
      <div v-if="stats" class="stats-container">
        <el-row :gutter="20">
          <el-col :span="6">
            <el-statistic title="配置总数" :value="stats.total" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="活跃配置" :value="stats.active" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="非活跃配置" :value="stats.inactive" />
          </el-col>
          <el-col :span="6">
            <div class="statistic-item">
              <div class="statistic-title">最后更新</div>
              <div class="statistic-content">{{ stats.lastUpdated }}</div>
            </div>
          </el-col>
        </el-row>
      </div>
      
      <!-- 加载状态 -->
      <div v-if="loading" class="loading-container">
        <el-icon class="is-loading" style="font-size: 32px;">
          <Loading />
        </el-icon>
        <p>正在加载配置数据...</p>
      </div>
      
      <!-- 配置表格 -->
      <div v-if="configs.length > 0" class="configs-container">
        <el-table :data="configs" style="width: 100%" v-loading="loading">
          <el-table-column prop="id" label="配置ID" width="200" />
          <el-table-column prop="app_id" label="App ID" width="180" />
          <el-table-column prop="description" label="描述" />
          <el-table-column prop="max_connections" label="最大连接数" width="120" align="center">
            <template #default="{ row }">
              <el-tag :type="row.current_connections >= row.max_connections ? 'danger' : 'success'">
                {{ row.current_connections || 0 }}/{{ row.max_connections }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="优先级" width="100" align="center">
            <template #default="{ row }">
              <el-tag :type="row.priority === 0 ? 'info' : 'warning'">
                {{ row.priority }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100" align="center">
            <template #default="{ row }">
              <el-switch
                v-model="row.is_active"
                :active-value="true"
                :inactive-value="false"
                @change="toggleStatus(row)"
                :loading="row.statusLoading"
              />
            </template>
          </el-table-column>
          <el-table-column label="创建时间" width="180">
            <template #default="{ row }">
              {{ formatDate(row.created_at) }}
            </template>
          </el-table-column>
          <el-table-column label="操作" width="200" fixed="right">
            <template #default="{ row }">
              <el-button-group>
                <el-button type="primary" size="small" @click="showEditDialog(row)">
                  编辑
                </el-button>
                <el-button type="info" size="small" @click="viewConfigDetail(row)">
                  详情
                </el-button>
                <el-button type="danger" size="small" @click="deleteConfig(row)">
                  删除
                </el-button>
              </el-button-group>
            </template>
          </el-table-column>
        </el-table>
      </div>
      
      <!-- 空状态 -->
      <div v-else-if="!loading" class="empty-container">
        <el-empty description="暂无配置数据">
          <el-button type="primary" @click="showAddDialog">添加配置</el-button>
        </el-empty>
      </div>
    </el-card>
    
    <!-- 添加/编辑配置对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="600px"
      :before-close="handleDialogClose"
    >
      <el-form
        ref="configFormRef"
        :model="configForm"
        :rules="configRules"
        label-width="120px"
      >

        <el-form-item label="配置ID" prop="config_id" v-if="!isEdit">
          <el-input v-model="configForm.config_id" placeholder="请输入配置ID，如：ai-config-001" />
        </el-form-item>

        <el-form-item v-else label="配置ID">
          <el-input v-model="configForm.config_id" disabled placeholder="配置ID不可编辑" />
        </el-form-item>
        
        <el-form-item label="App ID" prop="app_id">
          <el-input v-model="configForm.app_id" placeholder="请输入App ID" />
        </el-form-item>
        
        <el-form-item label="Access Key" prop="access_key">
          <el-input v-model="configForm.access_key" type="password" show-password placeholder="请输入Access Key" />
        </el-form-item>
        
        <el-form-item label="Resource ID" prop="resource_id">
          <el-input v-model="configForm.resource_id" placeholder="请输入Resource ID" />
        </el-form-item>
        
        <el-form-item label="App Key" prop="app_key">
          <el-input v-model="configForm.app_key" type="password" show-password placeholder="请输入App Key" />
        </el-form-item>
        
        <el-form-item label="WebSocket URL" prop="websocket_url">
          <el-input v-model="configForm.websocket_url" placeholder="请输入WebSocket URL" />
        </el-form-item>
        
        <el-form-item label="最大连接数" prop="max_connections">
          <el-input-number
            v-model="configForm.max_connections"
            :min="1"
            :max="1000"
            controls-position="right"
            style="width: 100%"
          />
        </el-form-item>
        
        <el-form-item label="优先级" prop="priority">
          <el-input-number
            v-model="configForm.priority"
            :min="0"
            :max="10"
            controls-position="right"
            style="width: 100%"
          />
          <div class="form-tip">数字越小优先级越高，0为最高优先级</div>
        </el-form-item>
        
        <el-form-item label="描述" prop="description">
          <el-input
            v-model="configForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入配置描述"
          />
        </el-form-item>
        
        <el-form-item label="状态" prop="is_active">
          <el-switch v-model="configForm.is_active" />
        </el-form-item>
      </el-form>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" @click="submitConfigForm" :loading="submitting">
            确认
          </el-button>
        </span>
      </template>
    </el-dialog>
    
    <!-- 配置详情对话框 -->
    <el-dialog
      v-model="detailDialogVisible"
      title="配置详情"
      width="700px"
    >
      <el-descriptions :column="2" border>
        <el-descriptions-item label="配置ID">{{ currentConfig.id }}</el-descriptions-item>
        <el-descriptions-item label="App ID">{{ currentConfig.app_id }}</el-descriptions-item>
        <el-descriptions-item label="Resource ID">{{ currentConfig.resource_id }}</el-descriptions-item>
        <el-descriptions-item label="最大连接数">
          <el-tag>{{ currentConfig.max_connections }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="优先级">
          <el-tag :type="currentConfig.priority === 0 ? 'info' : 'warning'">
            {{ currentConfig.priority }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="currentConfig.is_active ? 'success' : 'danger'">
            {{ currentConfig.is_active ? '活跃' : '非活跃' }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="WebSocket URL" :span="2">
          <el-text type="info" truncated>{{ currentConfig.websocket_url }}</el-text>
        </el-descriptions-item>
        <el-descriptions-item label="描述" :span="2">
          {{ currentConfig.description || '无描述' }}
        </el-descriptions-item>
        <el-descriptions-item label="创建时间">{{ formatDate(currentConfig.created_at) }}</el-descriptions-item>
        <el-descriptions-item label="更新时间">{{ formatDate(currentConfig.updated_at) }}</el-descriptions-item>
      </el-descriptions>
      
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="detailDialogVisible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script>
export default {
  name: 'S2SConfigManager'
}
</script>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, ElNotification } from 'element-plus'
import { 
  Loading, 
  Refresh, 
  Plus, 
  RefreshRight,
  View,
  Edit,
  Delete 
} from '@element-plus/icons-vue'
import { 
  getAIConfigs, 
  createAIConfig, 
  updateAIConfig, 
  deleteAIConfig,
  reloadConfigs as apiReloadConfigs
} from '@/api/s2s'

const configFormRef = ref()

// 响应式数据
const loading = ref(false)
const reloading = ref(false)
const submitting = ref(false)
const dialogVisible = ref(false)
const detailDialogVisible = ref(false)
const isEdit = ref(false)
const currentConfig = ref({})

const configs = ref([])
const stats = ref({
  total: 0,
  active: 0,
  inactive: 0,
  lastUpdated: '-'
})

// 表单数据
const configForm = reactive({
  config_id: '',
  app_id: '',
  access_key: '',
  resource_id: '',
  app_key: '',
  websocket_url: 'wss://openspeech.bytedance.com/api/v3/realtime/dialogue',
  max_connections: 100,
  description: '',
  is_active: true,
  priority: 0
})

// 表单验证规则
const configRules = {
  config_id: [
    { required: true, message: '请输入配置ID', trigger: 'blur' }
  ],
  app_id: [
    { required: true, message: '请输入App ID', trigger: 'blur' }
  ],
  access_key: [
    { required: true, message: '请输入Access Key', trigger: 'blur' }
  ],
  resource_id: [
    { required: true, message: '请输入Resource ID', trigger: 'blur' }
  ],
  app_key: [
    { required: true, message: '请输入App Key', trigger: 'blur' }
  ],
  max_connections: [
    { required: true, message: '请输入最大连接数', trigger: 'blur' }
  ]
}

// 计算属性
const dialogTitle = computed(() => {
  return isEdit.value ? '编辑AI配置' : '添加AI配置'
})

// 生命周期钩子
onMounted(() => {
  loadConfigs()
})

// 方法
const loadConfigs = async () => {
  loading.value = true
  try {
    const response = await getAIConfigs()
    if (response.code === 200) {
      configs.value = response.data.configs || []
      updateStats()
      ElMessage.success(`加载成功，共 ${configs.value.length} 个配置`)
    } else {
      ElMessage.error(response.msg || '加载配置失败')
    }
  } catch (error) {
    ElMessage.error('加载配置失败：' + error.message)
  } finally {
    loading.value = false
  }
}

const updateStats = () => {
  const active = configs.value.filter(item => item.is_active).length
  stats.value = {
    total: configs.value.length,
    active: active,
    inactive: configs.value.length - active,
    lastUpdated: new Date().toLocaleTimeString()
  }
}

const reloadConfigs = async () => {
  reloading.value = true
  try {
    const response = await apiReloadConfigs()
    if (response.code === 200) {
      ElNotification.success({
        title: '配置重载成功',
        message: `已重载 ${response.data.config_count} 个配置`,
        duration: 3000
      })
      // 重新加载配置列表
      await loadConfigs()
    } else {
      ElMessage.error(response.msg || '重载配置失败')
    }
  } catch (error) {
    ElMessage.error('重载配置失败：' + error.message)
  } finally {
    reloading.value = false
  }
}

const showAddDialog = () => {
  isEdit.value = false
  // 重置表单
  Object.keys(configForm).forEach(key => {
    if (key === 'websocket_url') {
      configForm[key] = 'wss://openspeech.bytedance.com/api/v3/realtime/dialogue'
    } else if (key === 'max_connections') {
      configForm[key] = 100
    } else if (key === 'is_active') {
      configForm[key] = true
    } else if (key === 'priority') {
      configForm[key] = 0
    } else {
      configForm[key] = ''
    }
  })
  dialogVisible.value = true
}

const editingConfigId = ref('')

const showEditDialog = (row) => {
  isEdit.value = true
  editingConfigId.value = row.id  // 保存当前编辑的配置ID
  
  // 复制数据，注意密码字段留空
  Object.keys(configForm).forEach(key => {
    if (key === 'websocket_url') {
      configForm[key] = row[key] || 'wss://openspeech.bytedance.com/api/v3/realtime/dialogue'
    } else if (key === 'max_connections') {
      configForm[key] = row[key] || 100
    } else if (key === 'is_active') {
      configForm[key] = row[key] !== false
    } else if (key === 'priority') {
      configForm[key] = row[key] || 0
    } else if (key === 'access_key' || key === 'app_key') {
      // 密码字段留空，不显示原密码
      configForm[key] = ''
    } else if (key === 'config_id') {
      // config_id字段显示配置ID，但不作为提交参数
      configForm[key] = row.id || ''
    } else {
      configForm[key] = row[key] || ''
    }
  })
  
  dialogVisible.value = true
}

const viewConfigDetail = (row) => {
  currentConfig.value = { ...row }
  detailDialogVisible.value = true
}

const toggleStatus = async (row) => {
  try {
    row.statusLoading = true
    const updateData = {
      is_active: row.is_active
    }
    
    const response = await updateAIConfig(row.id, updateData)
    if (response.code === 200) {
      ElMessage.success(`配置 ${row.is_active ? '已启用' : '已禁用'}`)
      updateStats()
    } else {
      // 恢复状态
      row.is_active = !row.is_active
      ElMessage.error(response.msg || '更新状态失败')
    }
  } catch (error) {
    // 恢复状态
    row.is_active = !row.is_active
    ElMessage.error('更新状态失败：' + error.message)
  } finally {
    row.statusLoading = false
  }
}

const submitConfigForm = async () => {
  // 检查表单引用是否存在
  if (!configFormRef.value) {
    console.error('表单引用不存在')
    return
  }
  
  try {
    // 验证表单
    await configFormRef.value.validate()
  } catch (error) {
    console.log('表单验证失败:', error)
    ElMessage.warning('请填写完整表单信息')
    return
  }
  
  submitting.value = true
  try {
    let response
    
    if (isEdit.value) {
      // 使用保存的配置ID
      const configId = editingConfigId.value
      if (!configId) {
        ElMessage.error('配置ID不能为空')
        submitting.value = false
        return
      }
      
      // 创建更新数据，排除config_id字段
      const updateData = { ...configForm }
      delete updateData.config_id
      
      // 如果是密码字段为空，表示用户不想修改密码，删除这些字段
      if (!updateData.access_key) delete updateData.access_key
      if (!updateData.app_key) delete updateData.app_key
      
      response = await updateAIConfig(configId, updateData)
    } else {
      // 创建配置
      response = await createAIConfig(configForm)
    }
    
    if (response.code === 200) {
      ElMessage.success(isEdit.value ? '配置更新成功' : '配置创建成功')
      dialogVisible.value = false
      await loadConfigs()
    } else {
      ElMessage.error(response.msg || '操作失败')
    }
  } catch (error) {
    console.error('API调用错误:', error)
    ElMessage.error('操作失败：' + error.message)
  } finally {
    submitting.value = false
  }
}

const deleteConfig = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除配置 "${row.description || row.id}" 吗？此操作不可恢复。`,
      '确认删除',
      {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning',
        beforeClose: async (action, instance, done) => {
          if (action === 'confirm') {
            instance.confirmButtonLoading = true
            try {
              const response = await deleteAIConfig(row.id)
              if (response.code === 200) {
                ElMessage.success('配置删除成功')
                // 从列表中移除
                const index = configs.value.findIndex(item => item.id === row.id)
                if (index !== -1) {
                  configs.value.splice(index, 1)
                  updateStats()
                }
                done()
              } else {
                ElMessage.error(response.msg || '删除配置失败')
                instance.confirmButtonLoading = false
              }
            } catch (error) {
              ElMessage.error('删除配置失败：' + error.message)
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

const handleDialogClose = (done) => {
  ElMessageBox.confirm('确定要关闭吗？未保存的更改将会丢失。', '确认关闭', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    done()
  }).catch(() => {
    // 用户取消
  })
}

const formatDate = (timestamp) => {
  if (!timestamp) return '-'
  return new Date(timestamp * 1000).toLocaleString()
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

.loading-container {
  text-align: center;
  padding: 40px;
}

.configs-container {
  margin-top: 20px;
}

.empty-container {
  text-align: center;
  padding: 60px 0;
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

.statistic-item {
  text-align: center;
  padding: 20px;
  background: #f8f9fa;
  border-radius: 8px;
}

.statistic-title {
  font-size: 14px;
  color: #909399;
  margin-bottom: 8px;
}

.statistic-content {
  font-size: 24px;
  font-weight: bold;
  color: #303133;
}
</style>