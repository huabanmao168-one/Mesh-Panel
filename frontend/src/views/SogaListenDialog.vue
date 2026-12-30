<template>
  <el-dialog v-model="visible" append-to-body title="批量改 Listen" width="min(460px, 94vw)" :close-on-click-modal="false" :show-close="!busy" :close-on-press-escape="!busy">
    <el-form label-position="top" :disabled="busy">
      <el-form-item :label="name + ' · 目标实例'">
        <el-select v-model="ids" multiple collapse-tags collapse-tags-tooltip filterable>
          <el-option v-for="i in items" :key="i.id" :value="i.id" :label="i.folder_name" />
        </el-select>
      </el-form-item>
      <el-form-item label="原 Listen IP">
        <el-input v-model.trim="old" clearable placeholder="留空匹配所有已填写的 IP" />
      </el-form-item>
      <el-form-item label="新 Listen IP">
        <el-input v-model.trim="next" placeholder="IPv4 或 IPv6" />
      </el-form-item>
      <el-checkbox v-model="fill" :disabled="!!old">同时填充空 Listen</el-checkbox>
    </el-form>
    <template #footer>
      <el-button :disabled="busy" @click="visible = false">取消</el-button>
      <el-button type="primary" :disabled="!next || !ids.length" :loading="busy" @click="apply">预览并替换</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '../api.js'
const visible = ref(false), busy = ref(false), items = ref([]), ids = ref([])
const name = ref(''), old = ref(''), next = ref(''), fill = ref(false)
let url
function open(node, instances) {
  url = '/soga/' + node.id + '/batch-listen'
  name.value = node.name + ' · ' + node.host
  items.value = instances.filter(i => i.enabled)
  ids.value = items.value.map(i => i.id)
  old.value = next.value = ''
  fill.value = false
  visible.value = true
}
defineExpose({ open })
async function apply() {
  if (busy.value) return
  busy.value = true
  const data = { instance_ids: ids.value, old_ip: old.value, new_ip: next.value, include_empty: !old.value && fill.value }
  try {
    const r = await http.post(url, data)
    if (!r.count) return ElMessage.info('没有需要更改的出口')
    await ElMessageBox.confirm(
      name.value + '，共 ' + r.instances + ' 个实例、' + r.count + ' 个出口将改为 ' + next.value,
      '确认替换 Listen', { confirmButtonText: '确认替换', cancelButtonText: '取消', type: 'warning' })
    const result = await http.post(url, { ...data, preview: false })
    ElMessage.success('已更新 ' + result.count + ' 个出口，下次拉取路由时生效')
    visible.value = false
  } catch { /* cancellation or shared HTTP error toast */ }
  finally { busy.value = false }
}
</script>
