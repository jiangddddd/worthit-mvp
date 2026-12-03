import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { ArrowRight, CheckCircle2, Clock3, Filter, ShieldAlert, WalletCards } from 'lucide-react'
import { api, formatDate, money } from '../lib/api'
import type { Opportunity } from '../types'

export default function DiscoverPage() {
  const [items, setItems] = useState<Opportunity[]>([])
  const [skill, setSkill] = useState('')
  const [budget, setBudget] = useState('')
  const [time, setTime] = useState('')
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let active = true
    api<{ items: Opportunity[] }>(`/opportunities?skill=${encodeURIComponent(skill)}&budget_band=${budget}&time_band=${time}`)
      .then(r => { if (active) setItems(r.items) }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [skill, budget, time])
  return <div className="standard-page discover-page"><div className="discover-heading"><p className="section-overline">精选方向库</p><h1>不是找风口，<br />是找你能验证的一步。</h1><p>这里只展示经过编辑审核的方向，不提供实时岗位，也不承诺收入。用现有技能、小预算和可逆行动开始。</p></div>
    <div className="filter-bar"><div><Filter size={17} /><span>筛选</span></div><input value={skill} onChange={e => setSkill(e.target.value)} placeholder="输入技能，如 Python" aria-label="按技能筛选" />
      <select value={budget} onChange={e => setBudget(e.target.value)} aria-label="按起步预算筛选"><option value="">全部预算</option><option value="ZERO">零元可开始验证</option><option value="UNDER_1000">千元内起步</option></select>
      <select value={time} onChange={e => setTime(e.target.value)} aria-label="按时间筛选"><option value="">全部时间</option><option value="LIGHT">每周约 3 小时以内</option><option value="FOCUSED">每周约 4 小时以上</option></select>
      <span className="filter-count">{items.length} 个方向</span></div>
    {loading ? <p className="loading-line">正在筛选候选方向…</p> : items.length ? <div className="opportunity-grid">{items.map((card, i) => <article key={card.slug}>
      <div className="card-top"><span>{String(i + 1).padStart(2, '0')}</span><small>编辑审核 {formatDate(card.reviewed_at)}</small></div><h2>{card.title}</h2><p>{card.summary}</p>
      <div className="card-facts"><span><WalletCards size={15} />{card.budget_min_cny != null ? `${money(card.budget_min_cny)} 起` : '投入未知'}</span><span><Clock3 size={15} />每周约 {card.hours_per_week_min ?? '—'} 小时起</span></div>
      <div className="card-condition"><CheckCircle2 size={16} /><p><strong>适合条件</strong>{card.suitable_conditions[0]}</p></div><div className="card-risk"><ShieldAlert size={16} /><p><strong>主要风险</strong>{card.risk_notes[0]}</p></div>
      <Link to={`/opportunity/${card.slug}`}>查看验证步骤<ArrowRight size={17} /></Link>
    </article>)}</div> : <div className="empty-state"><h2>当前没有匹配的已发布方向</h2><p>可以放宽筛选，或先在管理后台完成候选审核。系统不会编造新方向。</p><button onClick={() => { setSkill(''); setBudget(''); setTime('') }}>清除筛选</button></div>}
  </div>
}
