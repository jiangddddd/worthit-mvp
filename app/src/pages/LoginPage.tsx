import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowRight, CheckCircle2, LoaderCircle, LockKeyhole, Smartphone } from 'lucide-react'
import { Link, useNavigate } from 'react-router'
import { ApiError, api, json } from '../lib/api'
import type { SessionResponse } from '../types'

function normalizePhone(value: string) {
  return value.replace(/[\s-]/g, '').replace(/^\+86/, '')
}

export default function LoginPage() {
  const [phone, setPhone] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  const login = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    const normalized = normalizePhone(phone)
    if (!/^1[3-9]\d{9}$/.test(normalized)) {
      setError('请输入有效的 11 位中国大陆手机号')
      return
    }
    setBusy(true)
    try {
      await api<SessionResponse>('/sessions/phone', json('POST', { phone: normalized }))
      navigate('/')
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 422
        ? '请输入有效的 11 位中国大陆手机号'
        : reason instanceof Error ? reason.message : '登录失败，请稍后重试')
      setBusy(false)
    }
  }

  const continueAsGuest = async () => {
    setError('')
    setBusy(true)
    try {
      await api<SessionResponse>('/sessions/guest', { method: 'POST', body: '{}' })
      navigate('/')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : '暂时无法进入，请稍后重试')
      setBusy(false)
    }
  }

  return <section className="login-page">
    <div className="login-intro">
      <p className="section-overline">留住每一次思考</p>
      <h1>换一个时间，<br />继续你的判断。</h1>
      <p>使用手机号登录，找回这个号码下的鉴定记录。无需注册，也不用记住密码。</p>
      <ul>
        <li><CheckCircle2 size={18} />同一手机号，自动找回历史记录</li>
        <li><CheckCircle2 size={18} />登录状态保留 30 天</li>
        <li><CheckCircle2 size={18} />不明文保存手机号</li>
      </ul>
    </div>

    <div className="login-card">
      <div className="login-icon"><Smartphone size={26} strokeWidth={1.6} /></div>
      <h2>手机号登录</h2>
      <p className="login-description">输入手机号即可进入，无需密码。</p>
      <form onSubmit={login} noValidate>
        <label htmlFor="login-phone">手机号码</label>
        <input id="login-phone" name="phone" type="tel" inputMode="numeric" autoComplete="tel"
          value={phone} onChange={event => { setPhone(event.target.value); setError('') }}
          placeholder="请输入 11 位手机号" maxLength={20} required aria-invalid={Boolean(error)}
          aria-describedby={error ? 'login-error' : 'phone-hint'} autoFocus />
        <p id="phone-hint" className="field-hint">支持中国大陆手机号，可带 +86 区号</p>
        {error && <div id="login-error" className="form-error" role="alert">{error}</div>}
        <button type="submit" className="primary-button login-submit" disabled={busy}>
          {busy ? <LoaderCircle className="spin" size={18} /> : <ArrowRight size={18} />}
          {busy ? '正在登录…' : '登录并找回记录'}
        </button>
      </form>
      <div className="login-divider"><span>或者</span></div>
      <button type="button" className="secondary-button guest-button" onClick={continueAsGuest} disabled={busy}>暂不登录，以访客身份继续</button>
      <div className="login-safety">
        <LockKeyhole size={16} />
        <p>免密登录仅用于本地体验。公共设备请谨慎使用；公开上线必须接入短信验证码。</p>
      </div>
      <Link to="/privacy" className="login-privacy">了解手机号与隐私数据如何处理</Link>
    </div>
  </section>
}
