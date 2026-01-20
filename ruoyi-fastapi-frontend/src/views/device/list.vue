<template>
  <div style="padding: 20px;">
    <h2>设备管理 - 列表页</h2>

    <!-- 操作按钮 -->
    <el-button @click="fetchData">获取设备数据</el-button>
    <el-button type="primary" @click="showAddDialog = true">单设备新增</el-button>
    <el-button type="success" @click="importBatch">批量导入设备</el-button>
    <el-button type="warning" @click="toggleDevice">启停设备</el-button>

    <!-- 加载中提示 -->
    <div v-if="loading" style="margin-top: 10px; color: #999;">
      正在调用后端接口...
    </div>

    <!-- 数据表格 -->
    <div v-else-if="devices.length > 0" style="margin-top: 20px;">
      <el-table :data="devices" border>
        <el-table-column prop="device_id" label="ID" width="80" />
        <el-table-column prop="device_name" label="设备名称" />
        <el-table-column prop="sn" label="SN号" />
        <el-table-column prop="model" label="设备型号" />
        <el-table-column prop="status" label="状态">
          <template #default="{ row }">
            {{ row.status === 1 ? '启用' : '禁用' }}
          </template>
        </el-table-column>
        <el-table-column prop="online_status" label="在线状态">
          <template #default="{ row }">
            <span v-if="row.online_status === 'online'" style="color: green;">在线</span>
            <span v-else-if="row.online_status === 'offline'" style="color: gray;">离线</span>
            <span v-else-if="row.online_status === 'forbidden'" style="color: red;">禁止运行</span>
            <span v-else>{{ row.online_status }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="user_id" label="绑定用户ID" />
        
        <!-- 👇 新增：绑定时间列 -->
        <el-table-column prop="bind_time" label="绑定时间" width="180">
          <template #default="{ row }">
            {{ row.bind_time ? row.bind_time : '未绑定' }}
          </template>
        </el-table-column>

        <!-- 操作列 -->
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="editDevice(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="deleteDevice(row.device_id)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 无数据提示 -->
    <div v-else style="margin-top: 20px; color: #999;">
      暂无设备数据
    </div>

    <!-- 单设备新增/编辑弹窗 -->
    <el-dialog
      :title="form.device_id ? '编辑设备' : '单设备新增'"
      v-model="showAddDialog"
      width="500px"
    >
      <el-form :model="form" label-width="100px" :rules="rules" ref="addFormRef">
        <el-form-item label="设备名称" prop="device_name">
          <el-input v-model="form.device_name" placeholder="请输入设备名称" />
        </el-form-item>
        <el-form-item label="SN号" prop="sn">
          <el-input v-model="form.sn" placeholder="请输入SN号" />
        </el-form-item>
        <el-form-item label="设备型号">
          <el-input v-model="form.model" placeholder="可选，例如 ZTE-A100" />
        </el-form-item>
        <el-form-item label="运行状态" prop="online_status">
          <el-select v-model="form.online_status" placeholder="请选择">
            <el-option label="在线" value="online" />
            <el-option label="离线" value="offline" />
            <el-option label="禁止运行" value="forbidden" />
          </el-select>
        </el-form-item>
        <el-form-item label="是否启用" prop="status">
          <el-radio-group v-model="form.status">
            <el-radio :label="1">启用</el-radio>
            <el-radio :label="0">禁用</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="允许访问" prop="allow_access">
          <el-switch v-model="form.allow_access" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="绑定用户ID">
          <el-input-number
            v-model="form.user_id"
            :min="0"
            placeholder="留空表示不绑定"
            controls-position="right"
            style="width: 100%"
          />
          <div style="color: #999; font-size: 12px; margin-top: 4px;">
            输入用户ID，或留空（自动设为 null）
          </div>
        </el-form-item>
      </el-form>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showAddDialog = false">取消</el-button>
          <el-button type="primary" @click="submitAdd">确认</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script>
import request from '@/utils/request'

export default {
  name: 'DeviceList',
  data() {
    return {
      devices: [],
      loading: false,
      showAddDialog: false,
      form: {
        device_id: null,
        device_name: '',
        sn: '',
        model: '',
        online_status: 'offline',
        status: 0,
        allow_access: 1,
        user_id: null
      },
      rules: {
        device_name: [{ required: true, message: '请输入设备名称', trigger: 'blur' }],
        sn: [{ required: true, message: '请输入SN号', trigger: 'blur' }]
      }
    }
  },
  mounted() {
    this.fetchData()
  },
  methods: {
    async fetchData() {
      this.loading = true
      try {
        const res = await request({ url: '/device/list', method: 'get' })
        this.devices = res.data.list || []
      } catch (error) {
        console.error('获取设备失败:', error)
        this.$message.error('获取设备失败，请检查后端服务')
      } finally {
        this.loading = false
      }
    },

    editDevice(row) {
      this.form = { ...row }
      this.showAddDialog = true
    },

    // ✅ 修改后的 deleteDevice 方法（核心改动）
    deleteDevice(deviceId) {
      this.$prompt('请输入解绑原因', '确认删除', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        inputPlaceholder: '例如：设备报废、用户解绑等',
        inputValidator: (value) => {
          if (!value || value.trim() === '') {
            return '解绑原因不能为空';
          }
          return true;
        }
      }).then(async ({ value }) => {
        const reason = value.trim();
        try {
          // ✅ 关键：DELETE 请求带 body，必须用 data 字段！
          await request({
            url: `/device/delete/${deviceId}`,
            method: 'delete',
            data: { reason } // ← 后端需要这个字段
          });
          this.$message.success('删除成功');
          this.fetchData();
        } catch (error) {
          console.error('删除失败:', error);
          if (error.response?.status === 422) {
            this.$message.error('请填写有效的解绑原因');
          } else {
            this.$message.error('删除失败，请稍后重试');
          }
        }
      }).catch(() => {
        // 用户取消操作，静默处理
      });
    },

    async submitAdd() {
      this.$refs.addFormRef.validate(async (valid) => {
        if (!valid) return

        let userId = this.form.user_id
        if (userId === '' || userId === 0 || userId == null) {
          userId = null
        }

        const payload = {
          device_name: this.form.device_name,
          sn: this.form.sn,
          model: this.form.model || undefined,
          online_status: this.form.online_status,
          status: this.form.status,
          allow_access: this.form.allow_access,
          user_id: userId
        }

        if (this.form.device_id) {
          payload.device_id = this.form.device_id
        }

        try {
          const url = this.form.device_id ? '/device/edit' : '/device/add'
          const method = this.form.device_id ? 'put' : 'post'

          const res = await request({ url, method, data: payload })

          if (res.code === 200) {
            this.$message.success(this.form.device_id ? '修改成功' : '添加成功')
            this.showAddDialog = false
            this.fetchData()
            this.resetForm()
          } else {
            this.$message.error(res.msg || '操作失败')
          }
        } catch (error) {
          console.error('操作失败:', error)
          if (error.response?.status === 422) {
            this.$message.error('参数错误：请检查输入内容')
          } else {
            this.$message.error('操作失败，请检查网络或参数')
          }
        }
      })
    },

    resetForm() {
      this.form = {
        device_id: null,
        device_name: '',
        sn: '',
        model: '',
        online_status: 'offline',
        status: 0,
        allow_access: 1,
        user_id: null
      }
    },

    importBatch() {
      const input = document.createElement('input');
      input.type = 'file';
      input.accept = '.csv,.xlsx';
      input.onchange = async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        const formData = new FormData();
        formData.append('file', file);

        try {
          const res = await request({
            url: '/device/import',
            method: 'post',
            data: formData,
            headers: {
              'Content-Type': 'multipart/form-data'
            }
          });

          if (res.code === 200 || res.code === 207) {
            this.$message.success(res.msg);
            if (res.data?.errors) {
              this.$alert(`<pre>${res.data.errors.join('\n')}</pre>`, '部分失败', {
                dangerouslyUseHTMLString: true,
                type: 'warning'
              });
            }
            this.fetchData();
          } else {
            this.$message.error(res.msg || '导入失败');
          }
        } catch (error) {
          console.error('导入异常:', error);
          let msg = '导入失败';
          if (error.response?.data?.msg) {
            msg = error.response.data.msg;
          } else if (error.message) {
            msg = error.message;
          }
          this.$message.error(msg);
        }
      };
      input.click();
    },

    toggleDevice() {
      this.$message.info('启停设备功能待开发');
    }
  }
}
</script>

<style scoped>
.el-button {
  margin-right: 10px;
  margin-bottom: 10px;
}

.el-table {
  border: 1px solid #ebeef5;
}
</style>