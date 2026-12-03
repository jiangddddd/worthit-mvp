import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { ArrowLeft, ArrowRight, CheckCircle2, ShieldAlert } from 'lucide-react'
import { api, formatDate, money } from '../lib/api'
import type { Opportunity } from '../types'

export default function OpportunityPage() {
  const { slug = '' } = useParams()
  const [item, setItem] = useState<Opportunity | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { api<Opportunity>(`/opportunities/${slug}`).then(setItem).catch(e => setError(e.message)) }, [slug])
  if (error) return <div className="state-page"><h1>方向不可见</h1><p>{error}</p><Link to="/discover" className="primary-button">返回方向库</Link></div>
  if (!item) return <div className="state-page">正在读取方向详情…</div>
  return <div className="standard-page opportunity-detail"><Link to="/discover" className="back-link"><ArrowLeft size={16} />返回方向库</Link><p className="section-overline">编辑审核 · {formatDate(item.reviewed_at)}</p><h1>{item.title}</h1><p className="detail-lead">{item.summary}</p>
    <div className="detail-metrics"><div><span>参考起步投入</span><strong>{item.budget_min_cny != null ? `${money(item.budget_min_cny)}—${money(item.budget_max_cny)}` : '未知'}</strong></div><div><span>建议每周时间</span><strong>{item.hours_per_week_min ?? '—'} 小时起</strong></div></div>
    <div className="detail-columns"><section><h2><CheckCircle2 size={21} />适合条件</h2>{item.suitable_conditions.map(x => <p key={x}>{x}</p>)}</section><section><h2><ShieldAlert size={21} />小心的坑</h2>{item.risk_notes.map(x => <p key={x}>{x}</p>)}</section></div>
    <section className="validation-steps"><h2>先做这三步验证</h2><ol>{item.action_steps?.map((x, i) => <li key={x}><span>{i + 1}</span><p>{x}</p></li>)}</ol></section>
    <div className="configuration-note"><strong>审核不等于背书</strong><span>{item.source_notes}。本页不构成收益、就业或成交承诺。</span></div>
    <Link to="/" className="primary-button">结合我的情况找方向<ArrowRight size={18} /></Link>
  </div>
}
