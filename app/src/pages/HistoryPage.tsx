import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ArrowRight, Clock3, FileText, LoaderCircle, Trash2 } from 'lucide-react'
import { api, ensureSession, formatDate } from '../lib/api'

interface HistoryItem { assessment_id: string; mode: string; question: string; status: string; created_at: string; headline: string | null; decision: string | null }
export default function HistoryPage() {
  const [items, setItems] = useState<HistoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const load = async () => {
    setLoading(true)
    try { await ensureSession(); const result = await api<{ items: HistoryItem[] }>('/assessments'); setItems(result.items) }
    catch (e) { setError(e instanceof Error ? e.message : '读取失败') } finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])
  const remove = async (id: string) => {
    if (!window.confirm('确定删除这份评估吗？此操作不可撤销。')) return
    try { await api(`/assessments/${id}`, { method: 'DELETE' }); setItems(v => v.filter(x => x.assessment_id !== id)) }
    catch (e) { setError(e instanceof Error ? e.message : '删除失败') }
  }
  return <div className="standard-page history-page"><div className="page-heading"><div><p className="section-overline">只属于你的记录</p><h1>我的历史评估</h1><p>记录保存在当前账号下；手机号登录可在下次找回，访客模式依赖当前浏览器 Cookie。</p></div><Link to="/" className="primary-button">新建判断<ArrowRight size={18} /></Link></div>
    {error && <div className="form-error">{error}</div>}
    {loading ? <div className="loading-line"><LoaderCircle className="spin" />正在读取历史记录</div> : items.length ? <div className="history-list">{items.map(item => <article key={item.assessment_id}>
      <div className="history-icon"><FileText size={20} /></div><div className="history-copy"><div><span className="mode-label">{item.mode === 'EVALUATE' ? '机会鉴定' : '发现方向'}</span><span className={`status-text status-${item.status.toLowerCase()}`}>{({ COMPLETED: '已完成', PENDING: '排队中', RUNNING: '分析中', FAILED: '未完成' } as Record<string, string>)[item.status] || item.status}</span></div>
      <Link to={`/analysis/${item.assessment_id}`}><h2>{item.headline || item.question}</h2></Link><p>{item.headline ? item.question : '尚未生成结果'}</p><small><Clock3 size={13} />{formatDate(item.created_at)}</small></div>
      <div className="history-actions"><Link to={`/analysis/${item.assessment_id}`} aria-label="查看评估"><ArrowRight size={19} /></Link><button onClick={() => remove(item.assessment_id)} aria-label="删除评估"><Trash2 size={17} /></button></div>
    </article>)}</div> : <div className="empty-state"><FileText size={34} /><h2>还没有历史评估</h2><p>从一个你正在犹豫的真实问题开始。</p><Link to="/">去提问<ArrowRight size={17} /></Link></div>}
  </div>
}
