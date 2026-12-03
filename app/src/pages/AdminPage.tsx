import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Check, ClipboardCheck, Eye, KeyRound, LoaderCircle, Plus, RefreshCw, ShieldCheck } from 'lucide-react'
import { adminHeaders, api, formatDate, json } from '../lib/api'
import type { Opportunity } from '../types'

interface Rule { code: string; title: string; description: string; severity: string; enabled: boolean; rule_version: string; updated_at: string }
interface ReviewData { feedback: { id: number; type: string; comment: string | null; assessment_id: string; question: string; created_at: string }[]; failed_jobs: { job_id: string; assessment_id: string; question: string; error_code: string; created_at: string }[] }
interface Audit { id: number; action: string; target_type: string; target_public_id: string; summary: string; created_at: string }

export default function AdminPage() {
  const [token, setToken] = useState(() => sessionStorage.getItem('worthit_admin') || '')
  const [inputToken, setInputToken] = useState('')
  const [authenticated, setAuthenticated] = useState(false)
  const [tab, setTab] = useState<'cards' | 'rules' | 'quality' | 'audit'>('cards')
  const [rules, setRules] = useState<Rule[]>([])
  const [cards, setCards] = useState<Opportunity[]>([])
  const [reviews, setReviews] = useState<ReviewData>({ feedback: [], failed_jobs: [] })
  const [audits, setAudits] = useState<Audit[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [notice, setNotice] = useState('')

  const load = async (value = token) => {
    if (!value) return
    setLoading(true); setError('')
    try {
      const [r, c, q, a] = await Promise.all([
        api<{ items: Rule[] }>('/admin/rules', adminHeaders(value)), api<{ items: Opportunity[] }>('/admin/opportunities', adminHeaders(value)),
        api<ReviewData>('/admin/reviews', adminHeaders(value)), api<{ items: Audit[] }>('/admin/audits', adminHeaders(value)),
      ])
      setRules(r.items); setCards(c.items); setReviews(q); setAudits(a.items); setAuthenticated(true); sessionStorage.setItem('worthit_admin', value)
    } catch (e) { setAuthenticated(false); setError(e instanceof Error ? e.message : '管理接口连接失败') } finally { setLoading(false) }
  }
  // Auto-login only once when a local admin token was saved in this tab.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { if (token) load(token) }, [])
  const login = (e: FormEvent) => { e.preventDefault(); setToken(inputToken); load(inputToken) }
  const updateCard = async (slug: string, status: string) => {
    setNotice(''); setError('')
    try { await api(`/admin/opportunities/${slug}`, { ...json('PATCH', { status }), headers: { 'Content-Type': 'application/json', 'X-Admin-Token': token } }); setNotice(`已${status === 'PUBLISHED' ? '发布' : '更新'} ${slug}`); await load() }
    catch (e) { setError(e instanceof Error ? e.message : '操作失败') }
  }
  const toggleRule = async (rule: Rule) => {
    try { await api(`/admin/risk-rules/${rule.code}`, { ...json('PATCH', { enabled: !rule.enabled }), headers: { 'Content-Type': 'application/json', 'X-Admin-Token': token } }); await load() }
    catch (e) { setError(e instanceof Error ? e.message : '操作失败') }
  }
  const changeSeverity = async (rule: Rule, severity: string) => {
    try { await api(`/admin/risk-rules/${rule.code}`, { ...json('PATCH', { severity }), headers: { 'Content-Type': 'application/json', 'X-Admin-Token': token } }); await load() }
    catch (e) { setError(e instanceof Error ? e.message : '操作失败') }
  }
  const createCard = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault(); const form = new FormData(e.currentTarget)
    const lines = (name: string) => String(form.get(name)).split('\n').map(x => x.trim()).filter(Boolean)
    try {
      await api('/admin/opportunities', { ...json('POST', { slug: form.get('slug'), title: form.get('title'), category: 'SIDE_HUSTLE', summary: form.get('summary'),
        suitable_conditions: lines('suitable'), risk_notes: lines('risks'), action_steps: lines('actions'), budget_min_cny: Number(form.get('budget_min') || 0),
        budget_max_cny: Number(form.get('budget_max') || 0), hours_per_week_min: Number(form.get('hours') || 1), source_notes: form.get('source_notes') }),
        headers: { 'Content-Type': 'application/json', 'X-Admin-Token': token } })
      setShowCreate(false); setNotice('候选方向已创建为草稿'); await load()
    } catch (e) { setError(e instanceof Error ? e.message : '创建失败') }
  }

  if (!authenticated) return <div className="admin-login"><form onSubmit={login}><div className="admin-login-icon"><KeyRound size={26} /></div><p className="section-overline">独立管理员鉴权</p><h1>管理后台</h1><p>请输入 backend/.env 中的 ADMIN_TOKEN。默认 local-admin 仅用于本地开发，公开部署前必须更换。</p><label>管理员凭据<input type="password" value={inputToken} onChange={e => setInputToken(e.target.value)} required autoComplete="current-password" /></label>{error && <div className="form-error">{error}</div>}<button className="primary-button" disabled={loading}>{loading ? <LoaderCircle className="spin" size={18} /> : <ShieldCheck size={18} />}验证并进入</button></form></div>

  return <div className="standard-page admin-page"><div className="page-heading"><div><p className="section-overline">RBAC · 全量操作审计</p><h1>管理后台</h1><p>候选必须先审核后发布。规则修改与内容查看均记录操作日志。</p></div><button className="secondary-button" onClick={() => load()}><RefreshCw size={17} />刷新</button></div>
    <div className="admin-tabs" role="tablist">{([['cards', '方向审核'], ['rules', '风险规则'], ['quality', '质量队列'], ['audit', '审计日志']] as const).map(([key, label]) => <button role="tab" aria-selected={tab === key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)} key={key}>{label}{key === 'quality' && reviews.feedback.length + reviews.failed_jobs.length > 0 && <span>{reviews.feedback.length + reviews.failed_jobs.length}</span>}</button>)}</div>
    {error && <div className="form-error">{error}</div>}{notice && <div className="success-notice"><Check size={16} />{notice}</div>}
    {tab === 'cards' && <section className="admin-section"><div className="admin-section-title"><h2>候选方向 <span>{cards.length}</span></h2><button onClick={() => setShowCreate(v => !v)}><Plus size={16} />新建候选</button></div>
      {showCreate && <form className="create-card-form" onSubmit={createCard}><div className="form-two"><label>Slug<input name="slug" required pattern="[a-z0-9-]{3,120}" placeholder="my-direction" /></label><label>标题<input name="title" required /></label></div><label>摘要<textarea name="summary" required /></label><div className="form-two"><label>适合条件（每行一项）<textarea name="suitable" required /></label><label>风险说明（每行一项）<textarea name="risks" required /></label></div><label>验证步骤（每行一项）<textarea name="actions" required /></label><div className="form-three"><label>预算下限<input name="budget_min" type="number" min="0" defaultValue="0" /></label><label>预算上限<input name="budget_max" type="number" min="0" defaultValue="500" /></label><label>每周小时<input name="hours" type="number" min="1" defaultValue="2" /></label></div><label>编辑依据与数据局限<textarea name="source_notes" required /></label><button className="primary-button">保存为草稿</button></form>}
      <div className="admin-card-list">{cards.map(card => <article key={card.slug}><div><span className={`publish-status publish-${card.status?.toLowerCase()}`}>{({ DRAFT: '草稿', IN_REVIEW: '待审核', PUBLISHED: '已发布', ARCHIVED: '已下架' } as Record<string, string>)[card.status || 'DRAFT']}</span><small>{card.slug}</small></div><h3>{card.title}</h3><p>{card.summary}</p><small>审核：{formatDate(card.reviewed_at)} · {card.source_notes}</small><div className="admin-card-actions">{card.status !== 'PUBLISHED' ? <button onClick={() => updateCard(card.slug, 'PUBLISHED')}><Eye size={15} />审核并发布</button> : <button onClick={() => updateCard(card.slug, 'ARCHIVED')}>下架</button>}{card.status === 'DRAFT' && <button onClick={() => updateCard(card.slug, 'IN_REVIEW')}>标记待审</button>}</div></article>)}</div>
    </section>}
    {tab === 'rules' && <section className="admin-section"><h2>RF 风险规则</h2><div className="rule-table-wrap"><table><thead><tr><th>规则</th><th>说明</th><th>严重度</th><th>状态</th></tr></thead><tbody>{rules.map(rule => <tr key={rule.code}><td><strong>{rule.code} · {rule.title}</strong><small>版本 {rule.rule_version}</small></td><td>{rule.description}</td><td><select value={rule.severity} onChange={e => changeSeverity(rule, e.target.value)} aria-label={`${rule.code} 严重度`}><option value="HIGH">高</option><option value="MEDIUM">中</option><option value="LOW">低</option></select></td><td><button className={`toggle ${rule.enabled ? 'on' : ''}`} onClick={() => toggleRule(rule)} role="switch" aria-checked={rule.enabled} aria-label={`${rule.code} 启用状态`}><span></span>{rule.enabled ? '启用' : '停用'}</button></td></tr>)}</tbody></table></div></section>}
    {tab === 'quality' && <section className="admin-section"><h2><ClipboardCheck size={21} />质量与反馈队列</h2><h3>模型失败</h3>{reviews.failed_jobs.length ? reviews.failed_jobs.map(j => <div className="review-item" key={j.job_id}><span>{j.error_code}</span><div><strong>{j.question}</strong><small>{j.assessment_id} · {formatDate(j.created_at)}</small></div></div>) : <p className="muted">暂无失败任务。</p>}<h3>用户反馈</h3>{reviews.feedback.length ? reviews.feedback.map(f => <div className="review-item" key={f.id}><span>{f.type}</span><div><strong>{f.comment || '未填写文字说明'}</strong><small>{f.question} · {formatDate(f.created_at)}</small></div></div>) : <p className="muted">暂无用户反馈。</p>}</section>}
    {tab === 'audit' && <section className="admin-section"><h2>最近审计记录</h2>{audits.map(a => <div className="audit-item" key={a.id}><code>{a.action}</code><span>{a.target_type} / {a.target_public_id}</span><p>{a.summary}</p><small>{formatDate(a.created_at)}</small></div>)}</section>}
  </div>
}
