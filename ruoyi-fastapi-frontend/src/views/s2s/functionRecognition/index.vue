<!-- src/views/functionRecognition/index.vue -->
<template>
  <div class="function-recognition-container">
    <!-- 页面标题和操作按钮 -->
    <div class="page-header">
      <div class="header-left">
        <h2 class="page-title">功能识别规则管理</h2>
        <el-tag type="info">管理正则表达式匹配规则</el-tag>
      </div>
      <div class="header-right">
        <el-button type="primary" @click="handleCreate">
          <el-icon><Plus /></el-icon> 新增规则
        </el-button>
        <el-button @click="handleRefreshCache">
          <el-icon><Refresh /></el-icon> 刷新缓存
        </el-button>
        <el-button @click="handleExport">
          <el-icon><Download /></el-icon> 导出
        </el-button>
      </div>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-cards" v-if="stats">
      <el-row :gutter="16">
        <el-col :xs="24" :sm="12" :md="6" :lg="6" :xl="6">
          <el-card class="stat-card total-card">
            <div class="stat-content">
              <div class="stat-icon">
                <el-icon><Document /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-label">总规则数</div>
                <div class="stat-value">{{ stats.total_count || 0 }}</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="6" :xl="6">
          <el-card class="stat-card active-card">
            <div class="stat-content">
              <div class="stat-icon">
                <el-icon><Check /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-label">启用规则</div>
                <div class="stat-value">{{ stats.active_count || 0 }}</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="6" :xl="6">
          <el-card class="stat-card inactive-card">
            <div class="stat-content">
              <div class="stat-icon">
                <el-icon><Close /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-label">禁用规则</div>
                <div class="stat-value">{{ stats.inactive_count || 0 }}</div>
              </div>
            </div>
          </el-card>
        </el-col>
        <el-col :xs="24" :sm="12" :md="6" :lg="6" :xl="6">
          <el-card class="stat-card cache-card">
            <div class="stat-content">
              <div class="stat-icon">
                <el-icon><Cpu /></el-icon>
              </div>
              <div class="stat-info">
                <div class="stat-label">缓存规则</div>
                <div class="stat-value">{{ stats.command_handler_status?.pattern_count || 0 }}</div>
                <div class="stat-subtext" :class="{ 'text-success': stats.command_handler_status?.is_initialized, 'text-danger': !stats.command_handler_status?.is_initialized }">
                  {{ stats.command_handler_status?.is_initialized ? '已加载' : '未加载' }}
                </div>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </div>

    <!-- 搜索和过滤区域 -->
    <el-card class="search-card">
      <div class="search-form">
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="8" :lg="6" :xl="6">
            <el-input
              v-model="searchParams.search"
              placeholder="搜索正则/功能ID/描述"
              clearable
              @clear="handleSearch"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
          </el-col>
          <el-col :xs="24" :sm="12" :md="8" :lg="6" :xl="6">
            <el-input
              v-model="searchParams.function_id"
              placeholder="按功能ID搜索"
              clearable
              @clear="handleSearch"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <el-icon><Key /></el-icon>
              </template>
            </el-input>
          </el-col>
            <el-col :xs="24" :sm="12" :md="8" :lg="6" :xl="6">
            <el-select
                v-model="searchParams.is_active"
                placeholder="状态筛选"
                clearable
                @change="handleSearch"
            >
                <!-- 使用空字符串而不是 undefined -->
                <el-option label="全部" value="" />
                <el-option label="启用" :value="true" />
                <el-option label="禁用" :value="false" />
            </el-select>
            </el-col>
          <el-col :xs="24" :sm="12" :md="8" :lg="6" :xl="6">
            <el-button-group>
              <el-button type="primary" @click="handleSearch">
                <el-icon><Search /></el-icon> 搜索
              </el-button>
              <el-button @click="handleReset">
                <el-icon><Refresh /></el-icon> 重置
              </el-button>
            </el-button-group>
          </el-col>
        </el-row>
      </div>
    </el-card>

    <!-- 数据表格 -->
    <el-card class="table-card">
      <template #header>
        <div class="table-header">
          <span>规则列表</span>
          <div class="table-actions">
            <el-button
              type="danger"
              :disabled="selection.length === 0"
              @click="handleBatchDelete"
            >
              <el-icon><Delete /></el-icon> 批量删除
            </el-button>
            <el-button
              :disabled="selection.length === 0"
              @click="handleBatchEnable"
            >
              <el-icon><Check /></el-icon> 批量启用
            </el-button>
            <el-button
              :disabled="selection.length === 0"
              @click="handleBatchDisable"
            >
              <el-icon><Close /></el-icon> 批量禁用
            </el-button>
          </div>
        </div>
      </template>

      <el-table
        v-loading="loading"
        :data="tableData"
        @selection-change="handleSelectionChange"
        style="width: 100%"
      >
        <el-table-column type="selection" width="55" />
        <el-table-column prop="id" label="ID" width="80" sortable />
        <el-table-column prop="function_id" label="功能ID" width="150">
          <template #default="{ row }">
            <el-tag type="info">{{ row.function_id }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="功能描述" min-width="150" />
        <el-table-column prop="regex_pattern" label="正则表达式" min-width="200">
          <template #default="{ row }">
            <el-tooltip :content="row.regex_pattern" placement="top">
              <span class="regex-pattern">{{ truncateText(row.regex_pattern, 30) }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="is_active" label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-switch
              v-model="row.is_active"
              :loading="row.statusLoading"
              @change="(val) => handleToggleStatus(row, val)"
            />
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="updated_at" label="更新时间" width="180">
          <template #default="{ row }">
            {{ row.updated_at ? formatDate(row.updated_at) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button-group>
              <el-button
                type="primary"
                size="small"
                @click="handleEdit(row)"
                title="编辑"
              >
                <el-icon><Edit /></el-icon>
              </el-button>
              <el-button
                type="success"
                size="small"
                @click="handleTestRegex(row)"
                title="测试"
              >
                <el-icon><MagicStick /></el-icon>
              </el-button>
              <el-button
                type="warning"
                size="small"
                @click="handleCopy(row)"
                title="复制"
              >
                <el-icon><CopyDocument /></el-icon>
              </el-button>
              <el-button
                type="danger"
                size="small"
                @click="handleDelete(row)"
                title="删除"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </el-button-group>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-container">
        <el-pagination
          v-model:current-page="pagination.current"
          v-model:page-size="pagination.size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-card>

    <!-- 正则测试对话框 -->
    <el-dialog
      v-model="testDialog.visible"
      title="正则表达式测试"
      width="600px"
      @close="handleTestDialogClose"
    >
      <div class="test-container">
        <el-form label-width="100px">
          <el-form-item label="测试文本">
            <el-input
              v-model="testDialog.testText"
              placeholder="输入要测试的文本"
              clearable
              @keyup.enter="handleTestExecute"
            />
          </el-form-item>
          <el-form-item label="正则表达式">
            <el-input
              v-model="testDialog.regexPattern"
              placeholder="输入正则表达式（留空则测试所有规则）"
              clearable
            />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="handleTestExecute" :loading="testDialog.loading">
              <el-icon><MagicStick /></el-icon> 执行测试
            </el-button>
          </el-form-item>
        </el-form>

        <!-- 测试结果 -->
        <div v-if="testDialog.result" class="test-result">
          <h4>测试结果：</h4>
          <div class="result-item">
            <span class="result-label">输入文本：</span>
            <span class="result-value">{{ testDialog.result.text }}</span>
          </div>
          <div class="result-item">
            <span class="result-label">匹配结果：</span>
            <span class="result-value">
              <el-tag :type="testDialog.result.matched ? 'success' : 'danger'">
                {{ testDialog.result.matched ? '匹配成功' : '匹配失败' }}
              </el-tag>
            </span>
          </div>
          <div v-if="testDialog.result.matched && testDialog.result.match_info" class="result-details">
            <h5>匹配详情：</h5>
            <pre>{{ JSON.stringify(testDialog.result.match_info, null, 2) }}</pre>
          </div>
          <div v-if="testDialog.result.error_message" class="result-error">
            <h5>错误信息：</h5>
            <el-alert type="error" :title="testDialog.result.error_message" />
          </div>
        </div>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="testDialog.visible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 编辑/创建对话框 -->
    <el-dialog
      v-model="editDialog.visible"
      :title="editDialog.isEdit ? '编辑规则' : '创建规则'"
      width="600px"
      @close="handleEditDialogClose"
    >
      <el-form
        ref="editFormRef"
        :model="editDialog.form"
        :rules="editDialog.rules"
        label-width="120px"
      >
        <el-form-item label="功能ID" prop="function_id">
          <el-input
            v-model="editDialog.form.function_id"
            placeholder="请输入功能ID，如：get_device_status"
            clearable
          />
        </el-form-item>
        <el-form-item label="功能描述" prop="description">
          <el-input
            v-model="editDialog.form.description"
            placeholder="请输入功能描述"
            clearable
            type="textarea"
            :rows="2"
          />
        </el-form-item>
        <el-form-item label="正则表达式" prop="regex_pattern">
          <el-input
            v-model="editDialog.form.regex_pattern"
            placeholder="请输入正则表达式，如：^status$"
            clearable
            type="textarea"
            :rows="3"
          />
          <div class="form-tips">
            <el-icon><InfoFilled /></el-icon> 支持正则表达式语法，建议使用命名分组：(?P&lt;param&gt;pattern)
          </div>
        </el-form-item>
        <el-form-item label="是否启用" prop="is_active">
          <el-switch v-model="editDialog.form.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="editDialog.visible = false">取消</el-button>
          <el-button type="primary" @click="handleSave" :loading="editDialog.loading">
            {{ editDialog.isEdit ? '更新' : '创建' }}
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 健康检查对话框 -->
    <el-dialog
      v-model="healthDialog.visible"
      title="服务健康检查"
      width="500px"
    >
      <div v-if="healthDialog.data" class="health-container">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="服务状态">
            <el-tag type="success">健康</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="服务名称">
            {{ healthDialog.data.service }}
          </el-descriptions-item>
          <el-descriptions-item label="数据库状态">
            <el-tag :type="healthDialog.data.database === 'healthy' ? 'success' : 'danger'">
              {{ healthDialog.data.database }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="规则总数">
            {{ healthDialog.data.record_count }}
          </el-descriptions-item>
          <el-descriptions-item label="命令处理器状态">
            <el-tag :type="healthDialog.data.command_handler?.is_initialized ? 'success' : 'warning'">
              {{ healthDialog.data.command_handler?.is_initialized ? '已初始化' : '未初始化' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="缓存规则数">
            {{ healthDialog.data.command_handler?.pattern_count || 0 }}
          </el-descriptions-item>
          <el-descriptions-item label="检查时间">
            {{ healthDialog.data.timestamp }}
          </el-descriptions-item>
        </el-descriptions>
      </div>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="healthDialog.visible = false">关闭</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox, ElNotification } from 'element-plus'
import {
  Plus,
  Refresh,
  Download,
  Document,
  Check,
  Close,
  Cpu,
  Search,
  Key,
  Delete,
  Edit,
  MagicStick,
  CopyDocument,
  InfoFilled
} from '@element-plus/icons-vue'
import functionRecognitionApi from '@/api/functionRecognition'

// 响应式数据
const loading = ref(false)
const tableData = ref([])
const selection = ref([])
const stats = ref(null)

// 搜索参数
const searchParams = reactive({
  search: '',
  function_id: '',
  is_active: null,
  page: 1,
  page_size: 20
})

// 分页参数
const pagination = reactive({
  current: 1,
  size: 20,
  total: 0
})

// 测试对话框
const testDialog = reactive({
  visible: false,
  testText: '',
  regexPattern: '',
  result: null,
  loading: false
})

// 编辑对话框
const editDialog = reactive({
  visible: false,
  isEdit: false,
  loading: false,
  form: {
    id: null,
    function_id: '',
    description: '',
    regex_pattern: '',
    is_active: true
  },
  rules: {
    function_id: [
      { required: true, message: '请输入功能ID', trigger: 'blur' },
      { min: 1, max: 100, message: '长度在 1 到 100 个字符', trigger: 'blur' }
    ],
    description: [
      { required: true, message: '请输入功能描述', trigger: 'blur' },
      { min: 1, max: 500, message: '长度在 1 到 500 个字符', trigger: 'blur' }
    ],
    regex_pattern: [
      { required: true, message: '请输入正则表达式', trigger: 'blur' },
      { min: 1, max: 500, message: '长度在 1 到 500 个字符', trigger: 'blur' }
    ]
  }
})

// 健康检查对话框
const healthDialog = reactive({
  visible: false,
  data: null
})

// 表单引用
const editFormRef = ref()

// 生命周期钩子
onMounted(() => {
  fetchData()
  fetchStats()
})

// 获取数据
const fetchData = async () => {
  try {
    loading.value = true
    
    // 构建查询参数
    const params = {
      page: searchParams.page,
      page_size: searchParams.page_size,
      search: searchParams.search,
      function_id: searchParams.function_id
    }
    
    // 只有当 is_active 不是空字符串时才添加
    if (searchParams.is_active !== '' && searchParams.is_active !== undefined) {
      params.is_active = searchParams.is_active
    }
    
    const response = await functionRecognitionApi.getList(params)
    
    if (response.code === 200) {
      tableData.value = response.data.items.map(item => ({
        ...item,
        // 确保日期格式正确
        created_at: item.created_at ? new Date(item.created_at) : null,
        updated_at: item.updated_at ? new Date(item.updated_at) : null,
        statusLoading: false
      }))
      pagination.total = response.data.total
      pagination.current = response.data.page
      pagination.size = response.data.page_size
    } else {
      ElMessage.error(response.msg || '获取数据失败')
    }
  } catch (error) {
    console.error('获取数据失败:', error)
    ElMessage.error('获取数据失败')
  } finally {
    loading.value = false
  }
}

// 获取统计信息
const fetchStats = async () => {
  try {
    const response = await functionRecognitionApi.getStats()
    if (response.code === 200) {
      stats.value = response.data
    }
  } catch (error) {
    console.error('获取统计信息失败:', error)
  }
}

// 搜索处理
const handleSearch = () => {
  searchParams.page = 1
  fetchData()
}

// 重置搜索
const handleReset = () => {
  searchParams.search = ''
  searchParams.function_id = ''
  searchParams.is_active = ''  // 重置为空字符串
  searchParams.page = 1
  fetchData()
}

// 表格选择变化
const handleSelectionChange = (val) => {
  selection.value = val
}

// 切换状态
const handleToggleStatus = async (row, newStatus) => {
  try {
    row.statusLoading = true
    const apiMethod = newStatus ? functionRecognitionApi.enable : functionRecognitionApi.disable
    const response = await apiMethod(row.id)
    
    if (response.code === 200) {
      ElMessage.success(newStatus ? '规则已启用' : '规则已禁用')
      // 更新本地数据
      const index = tableData.value.findIndex(item => item.id === row.id)
      if (index !== -1) {
        tableData.value[index].is_active = newStatus
      }
      // 刷新统计信息
      fetchStats()
    } else {
      ElMessage.error(response.msg || '操作失败')
      // 恢复状态
      row.is_active = !newStatus
    }
  } catch (error) {
    console.error('状态切换失败:', error)
    ElMessage.error('操作失败')
    // 恢复状态
    row.is_active = !newStatus
  } finally {
    row.statusLoading = false
  }
}

// 创建规则
const handleCreate = () => {
  editDialog.isEdit = false
  editDialog.form = {
    id: null,
    function_id: '',
    description: '',
    regex_pattern: '',
    is_active: true
  }
  editDialog.visible = true
}

// 编辑规则
const handleEdit = (row) => {
  editDialog.isEdit = true
  editDialog.form = {
    id: row.id,
    function_id: row.function_id,
    description: row.description,
    regex_pattern: row.regex_pattern,
    is_active: row.is_active
  }
  editDialog.visible = true
}

// 保存规则
const handleSave = async () => {
  try {
    await editFormRef.value.validate()
    editDialog.loading = true
    
    const apiMethod = editDialog.isEdit 
      ? (id, data) => functionRecognitionApi.update(id, data)
      : (data) => functionRecognitionApi.create(data)
    
    const response = editDialog.isEdit
      ? await apiMethod(editDialog.form.id, editDialog.form)
      : await apiMethod(editDialog.form)
    
    if (response.code === 200) {
      ElMessage.success(editDialog.isEdit ? '更新成功' : '创建成功')
      editDialog.visible = false
      fetchData()
      fetchStats()
    } else {
      ElMessage.error(response.msg || '操作失败')
    }
  } catch (error) {
    console.error('保存失败:', error)
    if (error.name !== 'ValidateError') {
      ElMessage.error('操作失败')
    }
  } finally {
    editDialog.loading = false
  }
}

// 删除规则
const handleDelete = (row) => {
  ElMessageBox.confirm(
    `确定要删除规则 "${row.function_id}" 吗？`,
    '警告',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    }
  ).then(async () => {
    try {
      const response = await functionRecognitionApi.delete(row.id)
      if (response.code === 200) {
        ElMessage.success('删除成功')
        fetchData()
        fetchStats()
      } else {
        ElMessage.error(response.msg || '删除失败')
      }
    } catch (error) {
      console.error('删除失败:', error)
      ElMessage.error('删除失败')
    }
  }).catch(() => {
    // 用户取消
  })
}

// 复制规则
const handleCopy = (row) => {
  editDialog.isEdit = false
  editDialog.form = {
    id: null,
    function_id: `${row.function_id}_copy`,
    description: `${row.description} (副本)`,
    regex_pattern: row.regex_pattern,
    is_active: row.is_active
  }
  editDialog.visible = true
}

// 测试正则表达式
const handleTestRegex = (row) => {
  testDialog.visible = true
  testDialog.testText = ''
  testDialog.regexPattern = row.regex_pattern
  testDialog.result = null
}

// 执行测试
const handleTestExecute = async () => {
  if (!testDialog.testText.trim()) {
    ElMessage.warning('请输入测试文本')
    return
  }
  
  try {
    testDialog.loading = true
    const data = {
      text: testDialog.testText,
      regex_pattern: testDialog.regexPattern || undefined
    }
    
    const response = await functionRecognitionApi.testRegex(data)
    if (response.code === 200) {
      testDialog.result = response.data
    } else {
      ElMessage.error(response.msg || '测试失败')
    }
  } catch (error) {
    console.error('测试失败:', error)
    ElMessage.error('测试失败')
  } finally {
    testDialog.loading = false
  }
}

// 批量删除
const handleBatchDelete = () => {
  if (selection.value.length === 0) return
  
  ElMessageBox.confirm(
    `确定要删除选中的 ${selection.value.length} 条规则吗？`,
    '警告',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    }
  ).then(async () => {
    try {
      const ids = selection.value.map(item => item.id)
      const response = await functionRecognitionApi.batchOperation({
        ids,
        action: 'delete'
      })
      
      if (response.code === 200) {
        ElMessage.success(`成功删除 ${response.data.count} 条规则`)
        selection.value = []
        fetchData()
        fetchStats()
      } else {
        ElMessage.error(response.msg || '批量删除失败')
      }
    } catch (error) {
      console.error('批量删除失败:', error)
      ElMessage.error('批量删除失败')
    }
  }).catch(() => {
    // 用户取消
  })
}

// 批量启用
const handleBatchEnable = () => {
  if (selection.value.length === 0) return
  
  ElMessageBox.confirm(
    `确定要启用选中的 ${selection.value.length} 条规则吗？`,
    '提示',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'info',
    }
  ).then(async () => {
    try {
      const ids = selection.value.map(item => item.id)
      const response = await functionRecognitionApi.batchOperation({
        ids,
        action: 'enable'
      })
      
      if (response.code === 200) {
        ElMessage.success(`成功启用 ${response.data.count} 条规则`)
        selection.value = []
        fetchData()
        fetchStats()
      } else {
        ElMessage.error(response.msg || '批量启用失败')
      }
    } catch (error) {
      console.error('批量启用失败:', error)
      ElMessage.error('批量启用失败')
    }
  }).catch(() => {
    // 用户取消
  })
}

// 批量禁用
const handleBatchDisable = () => {
  if (selection.value.length === 0) return
  
  ElMessageBox.confirm(
    `确定要禁用选中的 ${selection.value.length} 条规则吗？`,
    '提示',
    {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'info',
    }
  ).then(async () => {
    try {
      const ids = selection.value.map(item => item.id)
      const response = await functionRecognitionApi.batchOperation({
        ids,
        action: 'disable'
      })
      
      if (response.code === 200) {
        ElMessage.success(`成功禁用 ${response.data.count} 条规则`)
        selection.value = []
        fetchData()
        fetchStats()
      } else {
        ElMessage.error(response.msg || '批量禁用失败')
      }
    } catch (error) {
      console.error('批量禁用失败:', error)
      ElMessage.error('批量禁用失败')
    }
  }).catch(() => {
    // 用户取消
  })
}

// 刷新缓存
const handleRefreshCache = async () => {
  try {
    const response = await functionRecognitionApi.refreshCache()
    if (response.code === 200) {
      ElMessage.success('缓存刷新成功')
      fetchStats()
    } else {
      ElMessage.error(response.msg || '刷新缓存失败')
    }
  } catch (error) {
    console.error('刷新缓存失败:', error)
    ElMessage.error('刷新缓存失败')
  }
}

// 导出数据
const handleExport = async () => {
  try {
    const response = await functionRecognitionApi.exportData()
    if (response.code === 200) {
      const data = response.data.data
      const jsonStr = JSON.stringify(data, null, 2)
      const blob = new Blob([jsonStr], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `function_recognition_export_${new Date().getTime()}.json`
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      URL.revokeObjectURL(url)
      
      ElMessage.success(`成功导出 ${data.length} 条规则`)
    } else {
      ElMessage.error(response.msg || '导出失败')
    }
  } catch (error) {
    console.error('导出失败:', error)
    ElMessage.error('导出失败')
  }
}

// 健康检查
const handleHealthCheck = async () => {
  try {
    const response = await functionRecognitionApi.healthCheck()
    if (response.code === 200) {
      healthDialog.data = response.data
      healthDialog.visible = true
    } else {
      ElMessage.error(response.msg || '健康检查失败')
    }
  } catch (error) {
    console.error('健康检查失败:', error)
    ElMessage.error('健康检查失败')
  }
}

// 分页大小变化
const handleSizeChange = (size) => {
  searchParams.page_size = size
  searchParams.page = 1
  fetchData()
}

// 当前页变化
const handleCurrentChange = (page) => {
  searchParams.page = page
  fetchData()
}

// 测试对话框关闭
const handleTestDialogClose = () => {
  testDialog.testText = ''
  testDialog.regexPattern = ''
  testDialog.result = null
}

// 编辑对话框关闭
const handleEditDialogClose = () => {
  if (editFormRef.value) {
    editFormRef.value.resetFields()
  }
}

// 工具函数：格式化日期
const formatDate = (dateString) => {
  if (!dateString) return '-'
  const date = new Date(dateString)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

// 工具函数：截断文本
const truncateText = (text, maxLength) => {
  if (!text) return ''
  if (text.length <= maxLength) return text
  return text.substring(0, maxLength) + '...'
}
</script>

<style scoped>
.function-recognition-container {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.page-title {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
}

.header-right {
  display: flex;
  gap: 12px;
}

.stats-cards {
  margin-bottom: 24px;
}

.stat-card {
  margin-bottom: 0;
}

.stat-card .stat-content {
  display: flex;
  align-items: center;
}

.stat-card .stat-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  margin-right: 16px;
  border-radius: 8px;
  font-size: 24px;
}

.total-card .stat-icon {
  background-color: #ecf5ff;
  color: #409eff;
}

.active-card .stat-icon {
  background-color: #f0f9eb;
  color: #67c23a;
}

.inactive-card .stat-icon {
  background-color: #fef0f0;
  color: #f56c6c;
}

.cache-card .stat-icon {
  background-color: #f4f4f5;
  color: #909399;
}

.stat-info .stat-label {
  font-size: 14px;
  color: #909399;
  margin-bottom: 4px;
}

.stat-info .stat-value {
  font-size: 24px;
  font-weight: 600;
  color: #303133;
}

.stat-info .stat-subtext {
  font-size: 12px;
  margin-top: 2px;
}

.text-success {
  color: #67c23a;
}

.text-danger {
  color: #f56c6c;
}

.search-card {
  margin-bottom: 24px;
}

.search-form {
  padding: 16px 0;
}

.table-card {
  margin-bottom: 24px;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.table-actions {
  display: flex;
  gap: 8px;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

.test-container {
  padding: 20px 0;
}

.test-result {
  margin-top: 24px;
  padding: 16px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.result-item {
  display: flex;
  margin-bottom: 12px;
}

.result-label {
  font-weight: 600;
  min-width: 80px;
}

.result-details {
  margin-top: 16px;
}

.result-details pre {
  margin: 0;
  padding: 12px;
  background-color: #2d2d2d;
  color: #f8f8f2;
  border-radius: 4px;
  overflow: auto;
}

.result-error {
  margin-top: 16px;
}

.health-container {
  padding: 20px 0;
}

.regex-pattern {
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 12px;
  color: #409eff;
  background-color: #f0f9ff;
  padding: 2px 6px;
  border-radius: 3px;
  cursor: pointer;
}

.regex-pattern:hover {
  background-color: #e6f7ff;
}

.form-tips {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
  display: flex;
  align-items: center;
  gap: 4px;
}
</style>