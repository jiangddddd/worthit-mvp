import { Route, Routes } from 'react-router'
import Layout from './components/Layout'
import Home from './pages/Home'
import AnalysisPage from './pages/AnalysisPage'
import HistoryPage from './pages/HistoryPage'
import DiscoverPage from './pages/DiscoverPage'
import OpportunityPage from './pages/OpportunityPage'
import AdminPage from './pages/AdminPage'
import LegalPage from './pages/LegalPage'
import LoginPage from './pages/LoginPage'

export default function App() {
  return <Routes><Route element={<Layout />}>
    <Route path="/" element={<Home />} />
    <Route path="/login" element={<LoginPage />} />
    <Route path="/analysis/:id" element={<AnalysisPage />} />
    <Route path="/history" element={<HistoryPage />} />
    <Route path="/discover" element={<DiscoverPage />} />
    <Route path="/opportunity/:slug" element={<OpportunityPage />} />
    <Route path="/privacy" element={<LegalPage type="privacy" />} />
    <Route path="/terms" element={<LegalPage type="terms" />} />
    <Route path="/admin" element={<AdminPage />} />
    <Route path="*" element={<div className="state-page"><h1>页面不存在</h1><a href="/" className="primary-button">返回首页</a></div>} />
  </Route></Routes>
}
