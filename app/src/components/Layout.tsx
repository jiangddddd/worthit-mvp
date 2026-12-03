import { useEffect, useState } from 'react'
import { NavLink, Link, Outlet, useLocation, useNavigate } from 'react-router'
import { ArrowUpRight, Compass, History, LogIn, LogOut, ShieldCheck, Smartphone } from 'lucide-react'
import { ApiError, api } from '../lib/api'
import type { SessionResponse } from '../types'

export default function Layout() {
  const [user, setUser] = useState<SessionResponse['user'] | null>(null)
  const [logoutError, setLogoutError] = useState('')
  const [loggingOut, setLoggingOut] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    let active = true
    api<SessionResponse>('/sessions/me')
      .then(result => { if (active) setUser(result.user) })
      .catch(reason => {
        if (active && reason instanceof ApiError && reason.status === 401) setUser(null)
      })
    return () => { active = false }
  }, [location.pathname])

  const logout = async () => {
    setLogoutError('')
    setLoggingOut(true)
    try {
      await api('/sessions/logout', { method: 'POST', body: '{}' })
      setUser(null)
      navigate('/login')
    } catch (reason) {
      setLogoutError(reason instanceof Error ? reason.message : '退出失败，请重试')
    } finally {
      setLoggingOut(false)
    }
  }

  const phoneUser = user?.user_type === 'PHONE'

  return <div className="site-shell">
    <header className="site-header">
      <Link to="/" className="brand" aria-label="什么值得做首页">
        <span className="brand-mark"><Compass size={21} strokeWidth={1.8} /></span>
        <span>什么值得做</span>
      </Link>
      <nav className="main-nav" aria-label="主导航">
        <NavLink to="/" end>帮我判断</NavLink>
        <NavLink to="/discover">发现方向</NavLink>
        <NavLink to="/history"><History size={16} />我的历史</NavLink>
      </nav>
      <Link to="/privacy" className="header-privacy"><ShieldCheck size={16} /><span>隐私说明</span></Link>
      <div className="header-actions">
        {logoutError && <span className="header-error" role="alert">{logoutError}</span>}
        {phoneUser ? <>
          <span className="header-account" title="当前登录账号"><Smartphone size={16} />{user.phone_masked}</span>
          <button type="button" className="header-logout" onClick={logout} disabled={loggingOut}>
            <LogOut size={15} /><span>{loggingOut ? '退出中' : '退出'}</span>
          </button>
        </> : <Link to="/login" className="header-login"><LogIn size={16} /><span>手机号登录</span></Link>}
      </div>
    </header>
    <main><Outlet /></main>
    <footer className="site-footer">
      <div><strong>机会很多，真正值得做的事不多。</strong><p>AI 决策辅助，不承诺收益，不替代法律、财务或职业资质服务。</p></div>
      <div className="footer-links">
        <Link to="/privacy">隐私与删除</Link><Link to="/terms">用户协议</Link>
        <Link to="/admin">管理后台<ArrowUpRight size={14} /></Link>
      </div>
    </footer>
  </div>
}
