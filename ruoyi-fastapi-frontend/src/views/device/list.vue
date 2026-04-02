<template>
  <div class="app-container">
    <!-- 搜索区 -->
    <el-form :model="queryParams" ref="queryFormRef" :inline="true" label-width="80px">
      <el-form-item label="设备名称" prop="device_name">
        <el-input v-model="queryParams.device_name" placeholder="请输入设备名称" clearable size="small" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="SN号" prop="sn">
        <el-input v-model="queryParams.sn" placeholder="请输入SN号" clearable size="small" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="绑定用户" prop="user_id">
        <el-input v-model.number="queryParams.user_id" placeholder="请输入绑定用户ID" clearable size="small" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" size="small" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" size="small" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <!-- 操作按钮 -->
    <el-row :gutter="10" class="mb8">
      <el-col :span="1.5">
        <el-button type="primary" plain icon="Plus" size="small" @click="handleAdd">新增</el-button>
      </el-col>
      <el-col :span="1.5">
        <el-upload
          action="#"
          :show-file-list="false"
          :before-upload="beforeImport"
          :http-request="handleImport"
          accept=".csv,.xlsx,.xls"
        >
          <el-button type="success" plain icon="Upload" size="small">导入</el-button>
        </el-upload>
      </el-col>
    </el-row>

    <!-- 设备表格 -->
    <el-table v-loading="loading" :data="devices" border style="width: 100%" stripe>
      <el-table-column type="index" width="60" align="center" label="序号" />
      <el-table-column prop="device_name" label="设备名称" min-width="120" show-overflow-tooltip />
      <el-table-column prop="sn" label="SN号" min-width="140" show-overflow-tooltip />
      <el-table-column prop="model" label="型号" min-width="100" />
      <el-table-column prop="status" label="状态" width="80">
        <template #default="scope">
          <el-tag :type="scope.row.status === 1 ? 'success' : 'danger'" size="small">
            {{ scope.row.status === 1 ? '正常' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="online_status" label="在线状态" width="90">
        <template #default="scope">
          <el-tag
            :type="
              scope.row.online_status === 'online' ? 'success' :
              scope.row.online_status === 'forbidden' ? 'danger' : 'warning'
            "
            size="small"
          >
            {{
              scope.row.online_status === 'online' ? '在线' :
              scope.row.online_status === 'forbidden' ? '禁止' : '离线'
            }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="allow_access" label="访问控制" width="90">
        <template #default="scope">
          <el-tag :type="scope.row.allow_access === 1 ? 'success' : 'danger'" size="small">
            {{ scope.row.allow_access === 1 ? '允许' : '禁止' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="user_id" label="绑定用户ID" width="100" />
      <el-table-column prop="bind_time" label="绑定时间" width="160">
        <template #default="scope">
          {{ scope.row.bind_time ? formatDate(scope.row.bind_time) : '未绑定' }}
        </template>
      </el-table-column>

      <!-- Token 列 -->
      <el-table-column prop="token" label="设备Token" min-width="120">
        <template #default="scope">
          <el-tag
            v-if="scope.row.token"
            type="info"
            size="small"
            @click="copyToken(scope.row.token)"
            style="cursor: pointer; background-color: #f0f9ff; color: #3a86ff;"
          >
            已生成
          </el-tag>
          <el-tag v-else type="info" size="small">未生成</el-tag>
        </template>
      </el-table-column>

      <!-- 操作列 -->
      <el-table-column label="操作" fixed="right" width="360">
        <template #default="scope">
          <el-button size="small" type="primary" @click="handleEdit(scope.row)">
            <el-icon><Edit /></el-icon> 编辑
          </el-button>
          <el-button size="small" type="info" @click="handleGenerateToken(scope.row)">
            <el-icon><Refresh /></el-icon> Token
          </el-button>

          <!-- 【新】个性化按钮 -->
          <el-button size="small" type="warning" @click="openVoiceDialog(scope.row)">
            <el-icon><Setting /></el-icon> 个性化
          </el-button>

          <el-button 
            size="small" 
            :type="scope.row.user_id ? 'warning' : 'success'" 
            @click="scope.row.user_id ? openUnbindDialog(scope.row) : openBindDialog(scope.row)"
          >
            <el-icon><Link /></el-icon> 
            {{ scope.row.user_id ? '解绑' : '绑定' }}
          </el-button>
          <el-button size="small" type="danger" @click="handleDelete(scope.row)">
            <el-icon><Delete /></el-icon> 删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <pagination
      v-show="total > 0"
      :total="total"
      v-model:page="queryParams.page_num"
      v-model:limit="queryParams.page_size"
      @pagination="fetchData"
    />

    <!-- 新增/编辑弹窗 -->
    <el-dialog
      :title="dialogMode === 'add' ? '新增设备' : '编辑设备'"
      v-model="open"
      width="600px"
      top="5vh"
      append-to-body
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="120px">
        <el-form-item label="设备ID" prop="device_id" :required="dialogMode === 'add'">
          <el-input
            v-model.number="form.device_id"
            :placeholder="dialogMode === 'add' ? '请输入设备ID（必须大于0）' : ''"
            :disabled="dialogMode === 'edit'"
            clearable
          />
          <div class="el-form-item__tip" v-if="dialogMode === 'add'">
            <small style="color: #909399;">设备ID必须大于0且唯一</small>
          </div>
        </el-form-item>

        <el-form-item label="设备名称" prop="device_name">
          <el-input v-model="form.device_name" placeholder="请输入设备名称" maxlength="64" show-word-limit />
        </el-form-item>

        <el-form-item label="SN号" prop="sn">
          <el-input v-model="form.sn" placeholder="请输入唯一SN号" maxlength="64" show-word-limit />
        </el-form-item>

        <el-form-item label="设备型号" prop="model">
          <el-input v-model="form.model" placeholder="请输入设备型号" maxlength="100" show-word-limit />
        </el-form-item>

        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="form.status">
            <el-radio :label="1">正常</el-radio>
            <el-radio :label="0">停用</el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="在线状态" prop="online_status">
          <el-select v-model="form.online_status" placeholder="请选择在线状态" style="width: 100%">
            <el-option label="在线" value="online" />
            <el-option label="离线" value="offline" />
            <el-option label="禁用" value="forbidden" />
          </el-select>
        </el-form-item>

        <el-form-item label="允许访问" prop="allow_access">
          <el-switch
            v-model="form.allow_access"
            :active-value="1"
            :inactive-value="0"
            active-text="允许"
            inactive-text="禁止"
          />
        </el-form-item>

        <el-form-item label="绑定用户ID" prop="user_id">
          <el-input
            v-model.number="form.user_id"
            placeholder="输入用户ID进行绑定，留空则不绑定"
            clearable
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="open = false">取 消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitLoading">确 定</el-button>
      </template>
    </el-dialog>

    <!-- 绑定用户弹窗 -->
    <el-dialog title="绑定用户" v-model="bindDialogVisible" width="400px" append-to-body>
      <el-form :model="bindForm" label-width="80px">
        <el-form-item label="用户ID" required>
          <el-input v-model.number="bindForm.user_id" placeholder="请输入用户ID" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="bindDialogVisible = false">取 消</el-button>
        <el-button type="primary" @click="confirmBind" :loading="bindLoading">绑 定</el-button>
      </template>
    </el-dialog>

    <!-- 解绑弹窗 -->
    <el-dialog title="解绑设备" v-model="unbindDialogVisible" width="500px" append-to-body>
      <el-form :model="unbindForm" label-width="100px">
        <el-form-item label="设备ID">
          <el-input v-model.number="unbindForm.device_id" disabled />
        </el-form-item>
        <el-form-item label="当前用户ID">
          <el-input v-model.number="unbindForm.user_id" disabled />
        </el-form-item>
        <el-form-item label="解绑原因" prop="reason">
          <el-input
            v-model="unbindForm.reason"
            type="textarea"
            placeholder="请输入解绑原因（可选）"
            :rows="3"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="unbindDialogVisible = false">取 消</el-button>
        <el-button type="warning" @click="confirmUnbind" :loading="unbindLoading">解 绑</el-button>
      </template>
    </el-dialog>

<!-- 【关键】个性化设置弹窗：4个选项垂直排列 -->
<el-dialog
  title="个性化设置"
  v-model="voiceDialogVisible"
  width="500px"
  append-to-body
>
  <div class="persona-settings">
    <!-- 1. 音色选择（使用speaker字段） -->
    <div class="setting-item">
      <div class="setting-label">选择AI音色</div>
      <div class="voice-options">
        <div
          v-for="(item, index) in voiceOptions"
          :key="index"
          class="voice-option"
          @click="selectVoice(item.value)"
        >
          <div class="option-label">
            <el-radio
              v-model="selectedVoice"
              :value="item.value"
              size="small"
              style="margin-right: 8px;"
            />
            <span>{{ item.name }}</span>
          </div>
          <div class="option-desc">{{ item.desc }}</div>
        </div>
      </div>
    </div>

    <!-- 2. 自定义名字（使用bot_name字段） -->
    <div class="setting-item">
      <el-form-item label="机器人名称：">
        <el-input
          v-model="botName"
          placeholder="例如：小助手"
          maxlength="20"
          show-word-limit
        />
      </el-form-item>
    </div>

    <!-- 3. 角色城市（使用city字段） -->
    <div class="setting-item">
      <el-form-item label="角色所在城市：">
        <el-input
          v-model="city"
          placeholder="例如：北京"
          maxlength="10"
        />
      </el-form-item>
    </div>

    <!-- 4. 系统角色（使用system_role字段） -->
    <div class="setting-item">
      <el-form-item label="系统角色设定：">
        <el-input
          v-model="systemRole"
          type="textarea"
          placeholder="例如：你是AI助手，帮助用户解决问题"
          :rows="3"
        />
      </el-form-item>
    </div>

    <!-- 5. 说话风格（使用speaking_style字段） -->
    <div class="setting-item">
      <el-form-item label="说话风格描述：">
        <el-input
          v-model="speakingStyle"
          type="textarea"
          placeholder="例如：亲切友好，带点幽默感"
          :rows="3"
        />
      </el-form-item>
    </div>
  </div>

  <template #footer>
    <el-button @click="voiceDialogVisible = false">取 消</el-button>
    <el-button type="primary" @click="savePersonaConfig" :loading="saving">
      保 存
    </el-button>
  </template>
</el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Plus, Edit, Delete, Link, Upload, Setting } from '@element-plus/icons-vue'
import request from '@/utils/request'

// ========== 数据定义 ==========
const queryParams = reactive({
  device_name: undefined,
  sn: undefined,
  user_id: undefined,
  page_num: 1,
  page_size: 10
})

const devices = ref([])
const total = ref(0)
const loading = ref(false)

// 弹窗控制
const open = ref(false)
const dialogMode = ref('add')
const form = reactive({})
const formRef = ref()
const submitLoading = ref(false)

// 绑定弹窗
const bindDialogVisible = ref(false)
const bindForm = reactive({ device_id: null, user_id: null })
const bindLoading = ref(false)

// 解绑弹窗
const unbindDialogVisible = ref(false)
const unbindForm = reactive({ device_id: null, user_id: null, reason: '' })
const unbindLoading = ref(false)

// 个性化弹窗
const voiceDialogVisible = ref(false)
const selectedVoice = ref('')
const botName = ref('') // 新增：机器人名称
const city = ref('北京') // 新增：角色所在城市（默认值）
const systemRole = ref('') // 新增：系统角色设定
const speakingStyle = ref('') // 新增：说话风格描述
const saving = ref(false) // 新增：保存状态
let currentRow = null // 用于保存当前操作的设备行

// AI 音色选项（豆包接口）
const voiceOptions = [
  {
    name: 'vv音色',
    desc: '活泼灵动的女声，有很强的分享欲',
    value: 'zh_female_vv_jupiter_bigtts'
  },
  {
    name: 'xiaohé音色',
    desc: '甜美活泼的女声，有明显的台湾口音',
    value: 'zh_female_xiaohe_jupiter_bigtts'
  },
  {
    name: 'xiaotian音色',
    desc: '清爽磁性的男声',
    value: 'zh_male_xiaotian_jupiter_bigtts'
  },
  {
    name: 'yunzhou音色',
    desc: '清爽沉稳的男声',
    value: 'zh_male_yunzhou_jupiter_bigtts'
  }
]

// 表单规则
const rules = computed(() => {
  const baseRules = {
    device_name: [
      { required: true, message: '设备名称不能为空', trigger: 'blur' },
      { min: 1, max: 64, message: '设备名称长度在1-64个字符', trigger: 'blur' }
    ],
    sn: [
      { required: true, message: 'SN号不能为空', trigger: 'blur' },
      { min: 1, max: 64, message: 'SN号长度在1-64个字符', trigger: 'blur' }
    ],
    model: [
      { max: 100, message: '型号不能超过100个字符', trigger: 'blur' }
    ],
    online_status: [
      { validator: (rule, value, callback) => {
        if (value && !['online', 'offline', 'forbidden'].includes(value)) {
          callback(new Error('在线状态必须是 online、offline 或 forbidden'))
        } else {
          callback()
        }
      }, trigger: 'change' }
    ],
    user_id: [
      { validator: (rule, value, callback) => {
        if (value !== undefined && value !== null && value !== '') {
          if (isNaN(value) || value <= 0) {
            callback(new Error('用户ID必须大于0'))
          } else {
            callback()
          }
        } else {
          callback()
        }
      }, trigger: 'blur' }
    ]
  }

  if (dialogMode.value === 'add') {
    return {
      ...baseRules,
      device_id: [
        { required: true, message: '设备ID不能为空', trigger: 'blur' },
        { type: 'number', message: '设备ID必须为数字', trigger: 'blur' },
        { validator: (rule, value, callback) => {
          if (value <= 0) {
            callback(new Error('设备ID必须大于0'))
          } else {
            callback()
          }
        }, trigger: 'blur' }
      ]
    }
  } else {
    return baseRules
  }
})

// ========== 工具方法 ==========
const formatDate = (dateStr) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN')
}

// ========== API 方法 ==========
const fetchData = async () => {
  loading.value = true
  try {
    const params = {}
    Object.keys(queryParams).forEach(key => {
      if (queryParams[key] !== undefined && queryParams[key] !== '') {
        params[key] = queryParams[key]
      }
    })

    const res = await request({
      url: '/device/list',
      method: 'get',
      params
    })

    if (res.code === 200) {
      devices.value = res.data?.items || []
      total.value = res.data?.total || 0
    } else {
      ElMessage.error(res.msg || '获取设备列表失败')
    }
  } catch (error) {
    console.error('获取设备列表失败:', error)
    ElMessage.error('获取设备列表失败')
  } finally {
    loading.value = false
  }
}

// ========== 操作处理 ==========
const handleAdd = () => {
  resetForm()
  dialogMode.value = 'add'
  open.value = true
}

const handleEdit = (row) => {
  Object.assign(form, { ...row })
  dialogMode.value = 'edit'
  open.value = true
}

const resetForm = () => {
  Object.assign(form, {
    device_id: undefined,
    device_name: '',
    sn: '',
    model: '',
    status: 1,
    online_status: 'offline',
    allow_access: 1,
    user_id: undefined
  })
}

const submitForm = async () => {
  await formRef.value.validate()
  submitLoading.value = true

  try {
    let res
    if (dialogMode.value === 'edit') {
      const updateData = {
        device_id: form.device_id,
        device_name: form.device_name,
        sn: form.sn,
        model: form.model,
        status: form.status,
        online_status: form.online_status,
        allow_access: form.allow_access,
        user_id: form.user_id || null
      }

      res = await request({
        url: `/device/update/${form.device_id}`,
        method: 'put',
        data: updateData
      })
    } else {
      if (!form.device_id || form.device_id <= 0) {
        ElMessage.error('设备ID必须大于0')
        submitLoading.value = false
        return
      }

      const createData = {
        device_id: form.device_id,
        device_name: form.device_name,
        sn: form.sn,
        model: form.model,
        status: form.status,
        online_status: form.online_status,
        allow_access: form.allow_access,
        user_id: form.user_id || null
      }

      res = await request({
        url: '/device/add',
        method: 'post',
        data: createData
      })
    }

    if (res.code === 200) {
      ElMessage.success(res.msg || '操作成功')
      open.value = false
      fetchData()
    } else {
      ElMessage.error(res.msg || '操作失败')
    }
  } catch (error) {
    console.error('提交失败:', error)
    ElMessage.error('操作失败')
  } finally {
    submitLoading.value = false
  }
}

// 🔑 生成 Token（已修复 422/404）
const handleGenerateToken = async (row) => {
  const deviceId = Number(row.device_id)
  if (isNaN(deviceId) || deviceId <= 0) {
    ElMessage.error('设备ID无效')
    return
  }

  try {
    const res = await request({
      url: `/device/token/${deviceId}`, // 确保是数字，不是字符串
      method: 'post'
    })

    if (res.code === 200) {
      ElMessage.success('Token 已生成')
      row.token = res.data?.token || ''

      if (res.data?.token) {
        await navigator.clipboard.writeText(res.data.token)
        ElMessage.success('Token 已复制到剪贴板')
      }
    } else {
      ElMessage.error(res.msg || '生成 Token 失败')
    }
  } catch (error) {
    console.error('生成 Token 失败:', error)
    ElMessage.error('生成 Token 失败')
  }
}

// 复制 Token
const copyToken = (token) => {
  navigator.clipboard.writeText(token).then(() => {
    ElMessage.success('Token 已复制')
  }).catch(() => {
    ElMessage.error('复制失败')
  })
}

// 获取设备人设配置
const fetchPersona = async (deviceId) => {
  try {
    const res = await request({
      url: `/device/persona/${deviceId}`,  // ✅ 修正：添加 /device 前缀
      method: 'get'
    })
    return res.data
  } catch (error) {
    // 如果设备没有配置，后端返回默认值
    console.warn('获取人设配置失败，使用默认值:', error)
    return {
      bot_name: '',
      speaker: 'zh_female_vv_jupiter_bigtts',
      city: '北京',
      system_role: '',
      speaking_style: ''
    }
  }
}

const savePersona = async () => {
  try {
    const res = await request({
      url: '/persona/save',
      method: 'post',
      data: {
        device_id: currentDeviceId, // 从URL或上下文获取
        bot_name: formData.bot_name, // 使用bot_name字段
        speaker: formData.speaker,   // 使用speaker字段（不是voice_code！）
        city: formData.city,
        system_role: formData.system_role,
        speaking_style: formData.speaking_style
      }
    });
    
    // 保存成功处理
    ElMessage.success('人设配置已保存');
  } catch (error) {
    ElMessage.error('保存失败: ' + error.message);
  }
}

// 打开个性化设置弹窗
const openVoiceDialog = async (row) => {
  currentRow = row
  
  // 先用设备行的数据初始化（如果已有）
  selectedVoice.value = row.speaker || 'zh_female_vv_jupiter_bigtts'
  botName.value = row.bot_name || ''
  city.value = row.city || '北京'
  systemRole.value = row.system_role || ''
  speakingStyle.value = row.speaking_style || ''
  
  voiceDialogVisible.value = true
  
  // ✅ 从后端获取最新数据
  saving.value = true
  try {
    const personaData = await fetchPersona(row.device_id)  // ✅ 这里会调用修正后的函数
    if (personaData) {
      selectedVoice.value = personaData.speaker || selectedVoice.value
      botName.value = personaData.bot_name || ''
      city.value = personaData.city || '北京'
      systemRole.value = personaData.system_role || ''
      speakingStyle.value = personaData.speaking_style || ''
    }
  } catch (error) {
    console.warn('获取人设配置失败:', error)
    // 保持当前显示的数据
  } finally {
    saving.value = false
  }
}

// 选择音色
const selectVoice = (value) => {
  selectedVoice.value = value
}


// 保存个性化设置
const savePersonaConfig = async () => {
  if (!selectedVoice.value) {
    ElMessage.warning('请先选择一个音色')
    return
  }
  if (!currentRow) {
    ElMessage.error('设备信息异常')
    return
  }
  
  saving.value = true
  try {
    const res = await request({
      url: '/device/persona/save',  // ✅ 修正：添加 /device 前缀
      method: 'post',
      data: {
        device_id: String(currentRow.device_id),  // ✅ 注意：后端要求字符串类型
        bot_name: botName.value.trim() || '',
        speaker: selectedVoice.value,
        city: city.value.trim() || '北京',
        system_role: systemRole.value.trim() || '',
        speaking_style: speakingStyle.value.trim() || ''
      }
    })
    
    if (res.code === 200) {
      ElMessage.success('人设配置已保存')
      // 更新本地数据
      currentRow.bot_name = botName.value.trim() || ''
      currentRow.speaker = selectedVoice.value
      currentRow.city = city.value.trim() || '北京'
      currentRow.system_role = systemRole.value.trim() || ''
      currentRow.speaking_style = speakingStyle.value.trim() || ''
      voiceDialogVisible.value = false
    } else {
      ElMessage.error(res.msg || '设置失败')
    }
  } catch (error) {
    console.error('设置失败:', error)
    ElMessage.error('网络错误')
  } finally {
    saving.value = false
  }
}

// 保存个性化设置
//const saveVoiceSetting = async () => {
//  if (!selectedVoice.value) {
//    ElMessage.warning('请先选择一个音色')
//    return
//  }
//
//  if (!currentRow) {
//    ElMessage.error('设备信息异常')
//    return
//  }
//
//  voiceLoading.value = true
//  try {
//    const res = await request({
//      url: `/device/set-voice`,
//      method: 'post',
//      data: {
//        device_id: ` ${row.device_id}`,
//        voice_code: selectedVoice.value,
//        custom_name: customName.value.trim() || null
//      }
//    })
//
//    if (res.code === 200) {
//      ElMessage.success('音色设置成功')
//      // 更新本地数据（避免刷新）
//      currentRow.voice_config = selectedVoice.value
//      currentRow.custom_name = customName.value.trim() || ''
//      voiceDialogVisible.value = false
//    } else {
//      ElMessage.error(res.msg || '设置失败')
//    }
//  } catch (error) {
//    console.error('设置失败:', error)
//    ElMessage.error('网络错误')
//  } finally {
//    voiceLoading.value = false
//  }
//}

// 绑定用户
const openBindDialog = (row) => {
  bindForm.device_id = row.device_id
  bindForm.user_id = null
  bindDialogVisible.value = true
}

const confirmBind = async () => {
  if (!bindForm.user_id) {
    ElMessage.warning('请输入用户ID')
    return
  }

  if (bindForm.user_id <= 0) {
    ElMessage.warning('用户ID必须大于0')
    return
  }

  bindLoading.value = true
  try {
    const res = await request({
      url: `/device/bind/${bindForm.device_id}`,
      method: 'post',
      params: { user_id: bindForm.user_id }
    })

    if (res.code === 200) {
      ElMessage.success('绑定成功')
      bindDialogVisible.value = false
      fetchData()
    } else {
      ElMessage.error(res.msg || '绑定失败')
    }
  } catch (error) {
    console.error('绑定失败:', error)
    ElMessage.error('绑定失败')
  } finally {
    bindLoading.value = false
  }
}

// 解绑用户
const openUnbindDialog = (row) => {
  unbindForm.device_id = row.device_id
  unbindForm.user_id = row.user_id
  unbindForm.reason = ''
  unbindDialogVisible.value = true
}

const confirmUnbind = async () => {
  unbindLoading.value = true
  try {
    const params = {}
    if (unbindForm.reason) {
      params.reason = unbindForm.reason
    }

    const res = await request({
      url: `/device/unbind/${unbindForm.device_id}`,
      method: 'post',
      params
    })

    if (res.code === 200) {
      ElMessage.success('解绑成功')
      unbindDialogVisible.value = false
      fetchData()
    } else {
      ElMessage.error(res.msg || '解绑失败')
    }
  } catch (error) {
    console.error('解绑失败:', error)
    ElMessage.error('解绑失败')
  } finally {
    unbindLoading.value = false
  }
}

// 删除
const handleDelete = (row) => {
  ElMessageBox.confirm(`确定删除设备【 ${row.device_name}】吗？`, '警告', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    ElMessageBox.prompt('请输入删除原因', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPlaceholder: '请输入删除原因（1-200字符）',
      inputValidator: (value) => {
        if (!value || value.trim().length === 0) {
          return '删除原因不能为空'
        }
        if (value.length > 200) {
          return '删除原因不能超过200字符'
        }
        return true
      }
    }).then(async ({ value }) => {
      try {
        const res = await request({
          url: `/device/delete/ ${row.device_id}`,
          method: 'delete',
          data: { delete_reason: value.trim() }
        })

        if (res.code === 200) {
          ElMessage.success('删除成功')
          fetchData()
        } else {
          ElMessage.error(res.msg || '删除失败')
        }
      } catch (error) {
        console.error('删除失败:', error)
        ElMessage.error('删除失败')
      }
    }).catch(() => {})
  }).catch(() => {})
}

// 导入设备
const beforeImport = (file) => {
  const isCSV = file.name.endsWith('.csv')
  const isExcel = file.name.endsWith('.xlsx') || file.name.endsWith('.xls')

  if (!isCSV && !isExcel) {
    ElMessage.error('只能上传 CSV 或 Excel 文件')
    return false
  }

  const isLt10M = file.size / 1024 / 1024 < 10
  if (!isLt10M) {
    ElMessage.error('文件大小不能超过 10MB')
    return false
  }

  return true
}

const handleImport = async (options) => {
  const formData = new FormData()
  formData.append('file', options.file)

  try {
    const res = await request({
      url: '/device/import',
      method: 'post',
      data: formData,
      headers: { 'Content-Type': 'multipart/form-data' }
    })

    if (res.code === 200) {
      ElMessage.success(res.msg || '导入成功')
      fetchData()

      if (res.data?.fail_count > 0) {
        ElMessage.warning(`成功导入  ${res.data.success_count} 条，失败  ${res.data.fail_count} 条`)
      }
    } else {
      ElMessage.error(res.msg || '导入失败')
    }
  } catch (error) {
    console.error('导入失败:', error)
    ElMessage.error('导入失败')
  }
}

// 搜索 & 重置
const handleQuery = () => {
  queryParams.page_num = 1
  fetchData()
}

const resetQuery = () => {
  queryParams.device_name = undefined
  queryParams.sn = undefined
  queryParams.user_id = undefined
  handleQuery()
}

// 初始化
onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.app-container {
  padding: 20px;
}
.mb8 {
  margin-bottom: 8px;
}
.el-form-item__tip {
  margin-top: 4px;
}

/* 个性化弹窗样式 */
.voice-options {
  margin-bottom: 20px;
}

.voice-option {
  display: flex;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid #e6e6e6;
  cursor: pointer;
  transition: background-color 0.2s;
}

.voice-option:hover {
  background-color: #f5f7fa;
}

.option-label {
  flex: 1;
  display: flex;
  align-items: center;
  font-size: 14px;
  color: #303133;
}

.option-desc {
  flex: 1;
  font-size: 12px;
  color: #909399;
  text-align: right;
  margin-left: 10px;
}
</style>