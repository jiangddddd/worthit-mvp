import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ArrowRight, CheckCircle2, CircleDollarSign, Clock3, FileSearch, SearchCheck, Sparkles } from 'lucide-react'
import AttachmentPicker from '../components/AttachmentPicker'
import { useHealth } from '../hooks/useHealth'
import { api, ensureSession, json } from '../lib/api'
import type { Mode } from '../types'

const examples = [
  '有人让我交 9800 元培训费，承诺包就业，值得做吗？',
  '远程客服要求先交 3000 元押金，这个机会靠谱吗？',
  '加盟商称一个月回本，但合同还没有给我，该怎么判断？',
  '朋友说做 AI 视频可以日入千元，我想辞职尝试。',
  '我做了十年 IT，想周末学家电维修，是否合适？',
  '社区店加盟要投入 15 万，我最多能承受 5 万损失。',
]

export default function Home() {
  const [mode, setMode] = useState<Mode>('EVALUATE')
  const [question, setQuestion] = useState('')
  const [skills, setSkills] = useState('')
  const [hours, setHours] = useState('')
  const [maxLoss, setMaxLoss] = useState('')
  const [files, setFiles] = useState<{ id: string; name: string; size: number }[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const health = useHealth()

  const create = async (event: FormEvent) => {
    event.preventDefault(); setError('')
    if (question.trim().length < 5) { setError('请至少用 5 个字符描述你正在考虑的事情'); return }
    setBusy(true)
    try {
      await ensureSession()
      const result = await api<{ assessment_id: string }>('/assessments', {
        ...json('POST', { mode, question: question.trim(), attachment_ids: mode === 'EVALUATE' ? files.map(f => f.id) : [],
          profile: { skills: skills.split(/[、,，]/).map(s => s.trim()).filter(Boolean), hours_per_week: hours ? Number(hours) : null, max_loss_cny: maxLoss ? Number(maxLoss) : null } }),
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
      })
      navigate(`/analysis/${result.assessment_id}`)
    } catch (e) { setError(e instanceof Error ? e.message : '提交失败'); setBusy(false) }
  }

  return <>
    <section className="hero-section">
      <div className="hero-copy">
        <div className="hero-kicker"><span></span>清醒地做选择</div>
        <h1>你正在考虑的这件事，<em>值得做吗？</em></h1>
        <p>求职、兼职、副业、转行、创业。先看清风险和投入，再决定要不要做。</p>
        <div className="hero-proof"><span><CheckCircle2 size={16} />给结论</span><span><SearchCheck size={16} />摆证据</span><span><CircleDollarSign size={16} />算成本</span></div>
      </div>
      <div className="hero-aside" aria-hidden="true"><span>不替你做决定</span><strong>帮你看清<br />决定的依据</strong><FileSearch size={40} strokeWidth={1.25} /></div>
    </section>

    <section className="decision-panel" aria-label="创建分析">
      <div className="mode-tabs" role="tablist" aria-label="分析模式">
        <button role="tab" aria-selected={mode === 'EVALUATE'} className={mode === 'EVALUATE' ? 'active' : ''} onClick={() => setMode('EVALUATE')}><SearchCheck size={18} />帮我判断</button>
        <button role="tab" aria-selected={mode === 'DISCOVER'} className={mode === 'DISCOVER' ? 'active' : ''} onClick={() => setMode('DISCOVER')}><Sparkles size={18} />给我方向</button>
      </div>
      <form onSubmit={create}>
        <label className="input-label" htmlFor="question">{mode === 'EVALUATE' ? '说说你遇到的机会' : '说说你的情况与期待'}</label>
        <textarea id="question" value={question} onChange={e => setQuestion(e.target.value)} maxLength={5000} rows={5}
          placeholder={mode === 'EVALUATE' ? '例如：对方是谁、要交多少钱、承诺什么、合同和退款怎么约定……' : '例如：我会 Python，每周末有半天，预算 3000 元，想找一个能长期积累的副业方向。'} />
        <div className="character-count">{question.length} / 5000</div>
        {mode === 'EVALUATE' && <>
          <div className="example-row" aria-label="示例问题">{examples.slice(0, 3).map(text => <button type="button" key={text} onClick={() => setQuestion(text)}>{text.split('，')[0]}</button>)}</div>
          <AttachmentPicker value={files} onChange={setFiles} />
        </>}
        <div className="profile-grid">
          <label><span>现有技能 <small>可选</small></span><input value={skills} onChange={e => setSkills(e.target.value)} placeholder="如：客服、Python" /></label>
          <label><span><Clock3 size={14} />每周可用时间</span><div className="input-unit"><input type="number" min="0" max="168" value={hours} onChange={e => setHours(e.target.value)} placeholder="8" /><i>小时</i></div></label>
          <label><span>最多可承受损失</span><div className="input-unit"><input type="number" min="0" value={maxLoss} onChange={e => setMaxLoss(e.target.value)} placeholder="3000" /><i>元</i></div></label>
        </div>
        {health && !health.ai_configured && <div className="configuration-note" role="status">
          <strong>{mode === 'EVALUATE' ? 'AI 模型尚未配置' : '当前使用可解释的规则匹配'}</strong>
          <span>{mode === 'EVALUATE' ? '提交后会明确返回 MODEL_UNAVAILABLE，不会生成模拟报告。配置 backend/.env 后即可生成真实 AI 报告。' : '发现方向可从已审核候选库中按预算与时间筛选；未配置 AI 时会明确标注为规则结果。'}</span>
        </div>}
        {error && <div className="form-error" role="alert">{error}</div>}
        <div className="submit-row">
          <p>提交即表示你理解：分析受信息完整度影响，不构成收益保证。</p>
          <button className="primary-button" disabled={busy}>{busy ? '正在创建…' : mode === 'EVALUATE' ? '帮我判断' : '发现适合我的方向'}<ArrowRight size={19} /></button>
        </div>
      </form>
    </section>

    <section className="principles-section">
      <p className="section-overline">我们的判断方式</p>
      <div className="principles-grid">
        <div><span>01</span><h3>宣传，不等于事实</h3><p>截图里写着“月入两万”，只能证明对方如此宣传，不能证明你能赚到。</p></div>
        <div><span>02</span><h3>先验证，再投入</h3><p>优先成本低、可逆、容易退出的行动，不因焦虑支付高额费用。</p></div>
        <div><span>03</span><h3>新证据，可以改判</h3><p>合同、收费明细或真实业务数据会生成新版本，保留判断变化。</p></div>
      </div>
    </section>
  </>
}
