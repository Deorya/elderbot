<!-- src/views/device/list.vue -->

<template>
  <div style="padding: 20px;">
    <h2>设备管理 - 列表页</h2>
    <p>这是设备列表页面，正在调用后端接口...</p>
    <el-button @click="fetchData">获取设备数据</el-button>
  </div>
</template>

<script>
export default {
  methods: {
    async fetchData() {
      const res = await this.$http.get('/device/list')
      console.log('设备列表:', res.data)
    }
  }
}
</script>