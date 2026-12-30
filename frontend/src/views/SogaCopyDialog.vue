<template>
  <el-dialog v-model="visible" title="复制入口路由" width="min(580px, 94vw)" append-to-body
    :close-on-click-modal="false" :close-on-press-escape="!busy" :show-close="!busy">
    <div class="source">源入口机 · {{ source.name }} ({{ source.host }})</div>
    <el-select v-model="target" filterable placeholder="选择目标入口机" :disabled="busy"
      :loading="loading" no-data-text="暂无其他入口机" @change="match">
      <el-option v-for="n in nodes" :key="n.id" :value="n.id" :label="n.name + ' · ' + n.host"
        :disabled="n.agent_status !== 'online'">
        {{ n.name }} · {{ n.host }} {{ n.agent_status === 'online' ? '' : '（离线）' }}
      </el-option>
    </el-select>
    <el-empty v-if="target && !loading && !options.length" description="目标机暂无有效实例，请先在目标机加载配置" />
    <template v-if="options.length">
      <div class="pair header"><span>源实例</span><span>目标实例 · 已有路由</span></div>
      <div class="pairs">
        <div class="pair" v-for="row in rows" :key="row.id">
          <span>{{ row.folder_name }} · {{ row.route_count }} 条</span>
          <el-select v-model="row.to" clearable filterable :disabled="busy || row.done" placeholder="跳过">
            <el-option v-for="o in options" :key="o.id" :value="o.id"
              :disabled="rows.some(r => r !== row && r.to === o.id)"
              :label="o.folder_name + ' · ' + o.route_count + ' 条'" />
          </el-select>
          <span v-if="row.status" class="status" :class="{ ok: row.done }">{{ row.status }}</span>
        </div>
      </div>
    </template>
    <SogaListenDialog ref="listenDialog" />
    <template #footer>
      <el-button v-if="!busy && rows.some(r => r.done)" :icon="Edit" @click="editCopied">批量改 Listen</el-button>
      <el-button :disabled="busy" @click="visible = false">关闭</el-button>
      <el-button type="primary" :loading="busy" :disabled="!selected.length" @click="submit">
        {{ busy ? progress : '复制并重启 (' + selected.length + ')' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { ElMessageBox } from 'element-plus'
import http, { nodeApi } from '../api.js'
import { Edit } from '@element-plus/icons-vue'
import SogaListenDialog from './SogaListenDialog.vue'
const listenDialog = ref(null)
function editCopied() {
  const copied = rows.value.filter(r => r.done).map(r => r.to)
  listenDialog.value.open(nodes.value.find(n => n.id === target.value), options.value.filter(i => copied.includes(i.id)))
}
const props = defineProps({ source: Object, instances: Array })
const visible = ref(false)
const busy = ref(false)
const loading = ref(false)
const target = ref(null)
const nodes = ref([])
const rows = ref([])
const options = ref([])
const progress = ref('')
const selected = computed(() => rows.value.filter(r => r.to && !r.done))
let seq = 0
async function open() {
  const id = ++seq
  visible.value = true
  target.value = null
  nodes.value = []
  options.value = []
  rows.value = []
  loading.value = true
  try {
    const r = await nodeApi.list()
    if (id === seq) nodes.value = r.data.filter(n => n.kind === 'soga' && n.id !== props.source.id)
  } catch { /* HTTP interceptor */ }
  finally { if (id === seq) loading.value = false }
}
defineExpose({ open })
async function match() {
  const id = ++seq
  loading.value = true
  options.value = []
  rows.value = []
  try {
    const r = await http.get('/soga/' + target.value + '/instances')
    if (id !== seq) return
    options.value = r.instances.filter(i => i.enabled)
    rows.value = props.instances.filter(i => i.enabled && i.route_count).map(i => ({
      id: i.id, folder_name: i.folder_name, route_count: i.route_count,
      to: options.value.find(o => o.folder_name === i.folder_name)?.id
    }))
  } catch { /* HTTP interceptor */ }
  finally { if (id === seq) loading.value = false }
}
async function submit() {
  if (busy.value) return
  const jobs = selected.value.map(row => ({ row, dest: options.value.find(o => o.id === row.to) }))
  const node = nodes.value.find(n => n.id === target.value)
  const names = jobs.map(({dest}) => dest.folder_name + '（覆盖 ' + dest.route_count + ' 条）')
  try {
    await ElMessageBox.confirm(names.join('、') + '。将更换目标 Token，写入 routes_url 并重启选中实例。旧链接将失效。',
      node.name + ' · ' + node.host, { type: 'warning', confirmButtonText: '确认复制', cancelButtonText: '取消' })
  } catch { return }
  busy.value = true
  try {
    let index = 0
    for (const { row, dest } of jobs) {
      progress.value = '复制中 ' + (++index) + '/' + jobs.length
      row.status = '处理中'
      try {
        const r = await http.post('/soga/instances/' + dest.id + '/copy-routes',
          { source_id: row.id, target_node_id: node.id, overwrite: dest.route_count > 0 },
          { timeout: 150000, _suppressToast: true })
        row.done = true
        row.status = '已复制 ' + r.copied + ' 条，目标实例已重启'
      } catch (e) {
        row.status = e.response?.data?.detail || '结果未确认，请先核对目标实例'
      }
    }
  } finally { busy.value = false }
}
</script>

<style scoped>
.source { margin-bottom: 12px; overflow-wrap: anywhere; }
.pairs { max-height: 46vh; overflow: auto; }
.pair { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 8px; align-items: center; padding: 10px 0; border-bottom: 1px solid var(--el-border-color-lighter); overflow-wrap: anywhere; }
.header { margin-top: 14px; color: var(--el-text-color-secondary); }
.status { grid-column: 1 / -1; color: var(--el-color-danger); }
.ok { color: var(--el-color-success); }
</style>
