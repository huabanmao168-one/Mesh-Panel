import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

export function useBatch() {
  const progress = ref('')
  async function run(items, action, title) {
    if (progress.value) return false
    try {
      while (items.length) {
        let next = 0, done = 0
        const failed = []
        const update = () => { progress.value = title + ' ' + done + '/' + items.length }
        update()
        async function worker() {
          while (next < items.length) {
            const node = items[next++]
            try {
              const r = await action(node.id, { timeout: 120000, _suppressToast: true })
              if (!r.data?.success) throw new Error(r.data?.message || '未确认成功')
            } catch (e) {
              failed.push({ node, reason: e.response?.data?.detail || e.message })
            }
            done++
            update()
          }
        }
        await Promise.all(Array.from({ length: Math.min(3, items.length) }, worker))
        if (!failed.length) {
          ElMessage.success(title + '完成')
          return true
        }
        try {
          await ElMessageBox.confirm(
            failed.map(f => f.node.name + '：' + f.reason).join('\n'),
            title + '失败 ' + failed.length + ' 台',
            { confirmButtonText: '仅重试失败项', cancelButtonText: '关闭', type: 'warning' })
        } catch { return false }
        items = failed.map(f => f.node)
      }
    } finally { progress.value = '' }
  }
  return { progress, run }
}
