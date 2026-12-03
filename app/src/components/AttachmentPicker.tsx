import { useRef, useState } from 'react'
import { FileImage, LoaderCircle, Plus, X } from 'lucide-react'
import { api, ensureSession } from '../lib/api'

interface Uploaded { id: string; name: string; size: number }
export default function AttachmentPicker({ value, onChange }: { value: Uploaded[]; onChange: (items: Uploaded[]) => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const upload = async (files: FileList | null) => {
    if (!files?.length) return
    setError('')
    if (value.length + files.length > 3) { setError('最多上传 3 张图片'); return }
    setBusy(true)
    try {
      await ensureSession()
      for (const file of Array.from(files)) {
        if (file.size > 10 * 1024 * 1024) throw new Error(`${file.name} 超过 10 MiB`)
        const body = new FormData(); body.append('file', file)
        const result = await api<{ asset_id: string; size: number }>('/uploads', { method: 'POST', body })
        onChange([...value, { id: result.asset_id, name: file.name, size: result.size }])
        value = [...value, { id: result.asset_id, name: file.name, size: result.size }]
      }
    } catch (e) { setError(e instanceof Error ? e.message : '上传失败') } finally {
      setBusy(false); if (input.current) input.current.value = ''
    }
  }
  return <div className="attachment-wrap">
    <input ref={input} className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={e => upload(e.target.files)} aria-label="上传图片" />
    <div className="attachment-list">
      {value.map((item, index) => <span className="attachment-chip" key={item.id}><FileImage size={15} /><span>{item.name}</span>
        <button type="button" onClick={() => onChange(value.filter((_, i) => i !== index))} aria-label={`移除 ${item.name}`}><X size={15} /></button></span>)}
      {value.length < 3 && <button type="button" className="upload-button" onClick={() => input.current?.click()} disabled={busy}>
        {busy ? <LoaderCircle className="spin" size={17} /> : <Plus size={17} />}添加图片<span>（可选，{value.length}/3）</span>
      </button>}
    </div>
    {error && <p className="field-error" role="alert">{error}</p>}
    <p className="field-hint">支持 JPG、PNG、WebP，每张不超过 10 MiB。请遮盖身份证、银行卡等敏感信息。</p>
  </div>
}
