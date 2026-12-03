import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { AlertCircle, ArrowLeft, ArrowRight, Check, ChevronRight, CircleHelp, Clock3, ExternalLink, FileWarning, Lightbulb, LoaderCircle, MessageSquarePlus, RotateCcw, ShieldAlert, ThumbsDown, ThumbsUp, Trash2, WalletCards } from 'lucide-react'
import AttachmentPicker from '../components/AttachmentPicker'
import { useAssessment } from '../hooks/useAssessment'
import { api, ensureSession, formatDate, json, money } from '../lib/api'
import type { Decision, EvaluationResult } from '../types'

const decisionText: Record<Decision, string> = { TRY: '值得尝试', CAUTION: '谨慎尝试', AVOID: '建议放弃', INSUFFICIENT: '信息不足' }
const basisText: Record<string, string> = { VERIFIED_FACT: '已核实事实', USER_CLAIM: '用户/广告声明', INFERENCE: '模型推断', GENERAL_KNOWLEDGE: '一般性知识' }

function EvaluationReport({ result }: { result: EvaluationResult }) {
  return <>
    <section className="report-summary">
      <div className={`decision-badge decision-${result.decision.toLowerCase()}`}><span>我的建议</span><strong>{decisionText[result.decision]}</strong></div>
      <div className="summary-copy"><h1>{result.headline}</h1><p>{result.summary}</p>
        <div className="evidence-meta"><span>结论可信度 <strong>{{ HIGH: '高', MEDIUM: '中', LOW: '低' }[result.confidence]}</strong></span><span>证据充分度 <strong>{{ SUFFICIENT: '充分', PARTIAL: '部分', INSUFFICIENT: '不足' }[result.evidence_level]}</strong></span></div>
      </div>
    </section>
    <section className="first-action"><div><Lightbulb size={22} /><span>首要行动</span></div><strong>{result.actions[0]?.step}</strong><p>{result.actions[0]?.why}</p></section>

    <div className="report-layout">
      <div className="report-main">
        <section className="report-section"><div className="section-title"><span>01</span><h2>为何这样判断</h2></div>
          <div className="reason-list">{result.reasons.map((reason, i) => <div key={i}><span>{i + 1}</span><div><p>{reason.text}</p><small>{basisText[reason.basis]}</small></div></div>)}</div>
        </section>
        <section className="report-section"><div className="section-title"><span>02</span><h2>钱与时间</h2><WalletCards size={20} /></div>
          <div className="economics-grid"><div><span>前期投入</span><strong>{money(result.economics.upfront_cost)}</strong></div><div><span>月收益</span><strong>{money(result.economics.monthly_revenue)}</strong></div><div><span>月持续成本</span><strong>{money(result.economics.monthly_cost)}</strong></div><div><span>回本月数</span><strong>{result.economics.payback_months ?? '—'}</strong></div></div>
          <p className="section-note">{result.economics.limitations}</p>
          {result.economics.assumptions.map(x => <p className="assumption" key={x}>{x}</p>)}
        </section>
        <section className="report-section"><div className="section-title"><span>03</span><h2>主要风险</h2><ShieldAlert size={20} /></div>
          {result.risk_flags.length ? <div className="risk-list">{result.risk_flags.map(risk => <div key={risk.code}><span className={`severity severity-${risk.severity.toLowerCase()}`}>{risk.code} · {{ HIGH: '高', MEDIUM: '中', LOW: '低' }[risk.severity]}风险</span><p>{risk.explanation}</p></div>)}</div> : <p className="muted">本次未命中已启用的风险规则。这不代表没有风险。</p>}
        </section>
        <section className="report-section"><div className="section-title"><span>04</span><h2>下一步怎么做</h2></div>
          <ol className="action-list">{result.actions.map((action, i) => <li key={i}><span>{i + 1}</span><div><strong>{action.step}</strong><p>{action.why}</p><small>预计验证成本：{money(action.estimated_cost_cny)}</small></div></li>)}</ol>
        </section>
      </div>
      <aside className="report-aside">
        <details open><summary><FileWarning size={18} />查到了什么<ChevronRight size={16} /></summary><div className="details-body">
          {result.facts.length ? <>{<h4>公开事实</h4>}{result.facts.map(f => <p key={f.claim_id}>{f.text}</p>)}</> : <p>本次没有可引用的已核实公开事实。</p>}
          {!!result.user_claims.length && <><h4>用户 / 广告声明</h4>{result.user_claims.map(x => <p key={x}>{x}</p>)}</>}
          {!!result.unknowns.length && <><h4>仍无法确认</h4>{result.unknowns.map(x => <p key={x}>{x}</p>)}</>}
        </div></details>
        <details><summary><RotateCcw size={18} />哪些条件会改判<ChevronRight size={16} /></summary><div className="details-body">{result.reversal_conditions.map(x => <p key={x}>{x}</p>)}</div></details>
        {result.follow_up && <div className="key-question"><CircleHelp size={18} /><span>最关键的一个问题</span><strong>{result.follow_up}</strong></div>}
      </aside>
    </div>
  </>
}

export default function AnalysisPage() {
  const { id = '' } = useParams()
  const { data, error, reload } = useAssessment(id)
  const [message, setMessage] = useState('')
  const [files, setFiles] = useState<{ id: string; name: string; size: number }[]>([])
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [versions, setVersions] = useState<{ version_no: number; headline: string; decision: Decision | null; result: EvaluationResult; created_at: string }[]>([])
  const [viewVersion, setViewVersion] = useState<number | null>(null)
  const navigate = useNavigate()
  useEffect(() => {
    if (data?.status === 'COMPLETED' && data.mode === 'EVALUATE') {
      api<{ items: typeof versions }>(`/assessments/${id}/versions`).then(r => setVersions(r.items)).catch(() => {})
    }
  }, [data?.status, data?.current_version, data?.mode, id])
  if (error) return <div className="state-page"><AlertCircle size={36} /><h1>无法打开这份评估</h1><p>{error}</p><Link className="primary-button" to="/">返回首页</Link></div>
  if (!data) return <div className="state-page"><LoaderCircle className="spin" size={34} /><h1>正在读取评估</h1></div>
  if (['PENDING', 'RUNNING'].includes(data.status)) return <div className="state-page analysis-progress">
    <div className="progress-orbit"><LoaderCircle className="spin" size={36} /></div><p className="section-overline">{data.mode === 'EVALUATE' ? '机会鉴定' : '方向筛选'} · {data.assessment_id}</p>
    <h1>{data.status === 'PENDING' ? '任务已进入分析队列' : '正在整理判断依据'}</h1><p>系统正在处理你提供的信息。请保持页面打开，结果会自动更新。</p>
    <div className="indeterminate-bar"><span></span></div><small>分析需要时间，页面不会展示虚假进度百分比。</small>
  </div>
  if (data.status === 'FAILED') return <div className="state-page failed-state"><AlertCircle size={40} /><p className="section-overline">没有生成报告</p><h1>暂时无法完成 AI 分析</h1>
    <p>{data.error_code === 'MODEL_UNAVAILABLE' ? '尚未配置真实 AI 模型。系统没有伪造结论，也没有把规则预检冒充 AI 报告。' : `模型服务返回了可诊断错误：${data.error_code || '未知错误'}`}</p>
    <div className="error-detail">错误码：{data.error_code || 'UNKNOWN'}<br />请在 backend/.env 配置 AI_PROVIDER、AI_API_KEY、AI_API_BASE_URL 和 AI_MODEL，然后重新提交。</div>
    <Link className="primary-button" to="/">返回重新提交<ArrowRight size={18} /></Link>
  </div>

  const result = viewVersion ? versions.find(v => v.version_no === viewVersion)?.result : data.result
  const followUp = async (event: FormEvent) => {
    event.preventDefault(); setActionError('')
    if (message.trim().length < 2) { setActionError('请填写需要补充的信息'); return }
    setBusy(true)
    try {
      await ensureSession()
      await api(`/assessments/${id}/follow-ups`, { ...json('POST', { message: message.trim(), attachment_ids: files.map(f => f.id) }),
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() } })
      setMessage(''); setFiles([]); setViewVersion(null); reload()
    } catch (e) { setActionError(e instanceof Error ? e.message : '提交失败') } finally { setBusy(false) }
  }
  const remove = async () => {
    if (!window.confirm('确定删除这份评估吗？报告正文和附件将不可再访问。')) return
    try { await api(`/assessments/${id}`, { method: 'DELETE' }); navigate('/history') } catch (e) { setActionError(e instanceof Error ? e.message : '删除失败') }
  }
  const sendFeedback = async (type: string) => {
    try { await api(`/assessments/${id}/feedback`, json('POST', { type, comment: null })); setFeedback(type) } catch (e) { setActionError(e instanceof Error ? e.message : '反馈失败') }
  }

  return <div className="analysis-page">
    <div className="analysis-topline"><Link to="/history"><ArrowLeft size={16} />我的历史</Link><div><span>{data.model_name?.startsWith('rules') ? '基于审核库的规则匹配 · 非 AI 报告' : 'AI 生成的决策辅助内容'}</span><button onClick={remove}><Trash2 size={15} />删除</button></div></div>
    <p className="analysis-question">{data.question}</p>
    {data.mode === 'EVALUATE' && versions.length > 1 && <div className="version-picker"><Clock3 size={16} /><span>查看版本：</span>{versions.map(v => <button className={(viewVersion ?? data.current_version) === v.version_no ? 'active' : ''} key={v.version_no} onClick={() => setViewVersion(v.version_no)}>第 {v.version_no} 版</button>)}</div>}
    {data.mode === 'EVALUATE' && result && 'decision' in result && <EvaluationReport result={result as EvaluationResult} />}
    {data.mode === 'DISCOVER' && data.result && 'recommendations' in data.result && <section className="discover-result">
      <div className="result-model-label">{data.model_name?.startsWith('rules') ? '规则匹配结果 · 非 AI 报告' : `AI 推荐 · ${data.model_name}`}</div>
      <h1>{data.result.headline}</h1><p className="profile-summary">{data.result.profile_summary}</p>
      {data.result.recommendations.length ? <div className="recommendation-list">{data.result.recommendations.map((rec, index) => <article key={rec.opportunity_id}><span className="rec-index">0{index + 1}</span><h2>{rec.title}</h2><dl><div><dt>为什么适合</dt><dd>{rec.fit_reason}</dd></div><div><dt>主要障碍</dt><dd>{rec.main_risk}</dd></div><div><dt>第一步验证</dt><dd>{rec.first_validation_step}</dd></div><div><dt>投入说明</dt><dd>{rec.budget_note}</dd></div></dl></article>)}</div> : <div className="empty-inline">没有符合预算和时间硬条件的已发布候选。不会为了凑数编造方向。</div>}
      <div className="result-limitations">{data.result.limitations.map(x => <p key={x}>{x}</p>)}</div><Link to="/discover" className="secondary-button">浏览完整方向库<ArrowRight size={17} /></Link>
    </section>}

    {data.result && data.sources.length > 0 && !viewVersion && <section className="sources-section"><h2>资料来源</h2><p>以下来源由真实检索接口返回并保存快照；未检索到时不会生成链接。</p>{data.sources.map(source => <a key={source.source_snapshot_id} href={source.url} target="_blank" rel="noreferrer"><span><strong>{source.title}</strong><small>{source.publisher} · {formatDate(source.fetched_at)}</small></span><ExternalLink size={17} /></a>)}</section>}
    {data.result && <section className="feedback-section"><span>这份结果对你的决策有帮助吗？</span>{feedback ? <p className="feedback-thanks"><Check size={17} />已收到反馈，感谢帮助我们改进。</p> : <div><button onClick={() => sendFeedback('HELPFUL')}><ThumbsUp size={16} />有帮助</button><button onClick={() => sendFeedback('NOT_HELPFUL')}><ThumbsDown size={16} />没帮助</button><button onClick={() => sendFeedback('FACT_ERROR')}>指出事实错误</button></div>}</section>}
    {data.mode === 'EVALUATE' && data.status === 'COMPLETED' && <section className="followup-section"><div><MessageSquarePlus size={22} /><div><h2>补充新证据，重新判断</h2><p>合同、退款条款、收费明细等会生成一个独立新版本。</p></div></div>
      <form onSubmit={followUp}><textarea value={message} onChange={e => setMessage(e.target.value)} rows={3} placeholder="例如：合同规定退款最多 10%，请重新判断……" /><AttachmentPicker value={files} onChange={setFiles} />{actionError && <p className="form-error">{actionError}</p>}<button className="primary-button" disabled={busy}>{busy ? '正在创建新版本…' : '提交并生成新版本'}<ArrowRight size={18} /></button></form>
    </section>}
  </div>
}
