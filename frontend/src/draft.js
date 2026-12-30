import { onUnmounted, watch } from 'vue'
import { ElMessageBox } from 'element-plus'

// Scoped to this editor's lifetime. Never persist credentials to browser storage.
export function useDraft(visible, read, write, busy) {
  const drafts = new Map()
  let key, base
  const dirty = () => visible.value && key != null && JSON.stringify(read()) !== base
  function reset() { key = null }
  function saved() {
    drafts.delete(key)
    base = JSON.stringify(read())
  }
  async function begin(id) {
    key = id
    base = JSON.stringify(read())
    if (!drafts.has(id)) return
    try {
      await ElMessageBox.confirm('恢复上次未保存的修改？请核对后再保存。', '发现本页草稿',
        { confirmButtonText: '恢复', cancelButtonText: '丢弃', distinguishCancelAndClose: true })
      if (key === id && visible.value) write(JSON.parse(drafts.get(id)))
    } catch (reason) {
      if (reason === 'cancel') drafts.delete(id)
    }
  }
  watch(() => JSON.stringify(read()), value => {
    if (key == null || !visible.value) return
    if (value === base) drafts.delete(key)
    else drafts.set(key, value)
  }, { flush: 'sync' })
  watch(visible, open => { if (!open) reset() }, { flush: 'sync' })
  async function close(done) {
    if (busy()) return
    if (dirty()) {
      try {
        await ElMessageBox.confirm('修改尚未保存。关闭后草稿仅保留在当前页面，刷新将丢失。', '未保存的修改',
          { confirmButtonText: '保留草稿并关闭', cancelButtonText: '继续编辑' })
      } catch { return }
    }
    done()
  }
  function unload(e) {
    if (!drafts.size) return
    e.preventDefault()
    e.returnValue = true
  }
  window.addEventListener('beforeunload', unload)
  onUnmounted(() => window.removeEventListener('beforeunload', unload))
  return { begin, saved, reset, close }
}
