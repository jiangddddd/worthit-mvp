import { Link } from 'react-router'
import { ArrowLeft } from 'lucide-react'

export default function LegalPage({ type }: { type: 'privacy' | 'terms' }) {
  const privacy = type === 'privacy'
  return <article className="standard-page legal-page"><Link to="/" className="back-link"><ArrowLeft size={16} />返回首页</Link><p className="section-overline">本地 MVP 说明</p><h1>{privacy ? '隐私与数据删除' : '用户协议与 AI 使用说明'}</h1>
    {privacy ? <><section><h2>我们处理哪些信息</h2><p>仅处理你的提问、可选技能/时间/预算和主动上传的图片。请不要上传身份证、银行卡、验证码等与服务无关的敏感信息。</p></section><section><h2>保存在哪里</h2><p>本地运行时，业务数据保存在 SQLite 文件中，图片保存在后端 data/uploads 目录。配置第三方 AI 或检索服务后，必要内容会发送给你配置的服务商；上线前需补充对应服务商、存储地和保存期限。</p></section><section><h2>如何删除</h2><p>历史记录和结果页都提供删除入口。删除后正文不可访问，附件进入清理队列。访客身份由浏览器 Cookie 识别，清除 Cookie 可能导致历史记录无法找回。</p></section><section><h2>公共来源</h2><p>只有真实检索返回的公开网页会进入来源快照；你的截图不会被作为公共证据展示。</p></section></> : <><section><h2>服务性质</h2><p>“什么值得做”是 AI 决策辅助工具，不是招聘中介、投资机构、法律顾问或资质认证服务，不承诺任何收入或工作机会。</p></section><section><h2>AI 内容标识</h2><p>标记为 AI 生成的报告由模型输出并经结构校验；规则匹配结果会单独标注为“非 AI 报告”。两者都可能受信息完整度影响。</p></section><section><h2>不得伪造事实</h2><p>未配置联网检索时，系统明确显示“未联网核验”。模型引用通过服务端来源编号校验，无法验证的收入、合同或企业信息不能作为已核实事实。</p></section><section><h2>你的责任</h2><p>不要上传他人隐私或违法内容。涉及合同、法律、财务和重大职业选择时，请结合合格专业人士意见独立决策。</p></section></>}
  </article>
}
