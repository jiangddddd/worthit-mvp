import json
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from .config import settings
from .models import Base, OpportunityCard, RiskRule

engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@event.listens_for(engine.sync_engine, "connect")
def _sqlite_pragmas(dbapi_connection, _):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


RISK_RULES = [
    ("RF01", "招聘前收费", "招聘或入职环节要求支付押金、报名费、服务费等，需要核查是否合法、合理及退款条件", "HIGH"),
    ("RF02", "培训贷款", "项目要求通过贷款或分期支付培训/入职费用", "HIGH"),
    ("RF03", "保底收益承诺", "存在固定回本、保证盈利或远超常态的收益承诺，缺少可信证据", "HIGH"),
    ("RF04", "收益数据不足", "用个别案例或截图宣传收入，无法验证普通参与者净收益", "MEDIUM"),
    ("RF05", "主体不一致", "招聘方、签约方、付款方或实际服务方存在差异", "HIGH"),
    ("RF06", "退出机制不透明", "退款、违约金、终止合同等退出条件不明确", "MEDIUM"),
    ("RF07", "敏感信息异常索取", "要求提供与服务不相称的个人身份或金融账户数据", "HIGH"),
    ("RF08", "现金流不匹配", "投入可能超过用户明确可承受的资金损失", "HIGH"),
    ("RF09", "资质/监管待核查", "项目涉及许可资质、交易或其他监管要求，需要进一步查验", "HIGH"),
    ("RF10", "流量平台依赖", "收益高度依赖单一平台规则、渠道或不可控流量", "MEDIUM"),
]


OPPORTUNITIES = [
    ("home-appliance-repair", "家电维修服务", "学习安全维修技能并验证本地维修需求；收入和获客成本须实地核实", ["愿意学习动手技能", "具备可持续练习时间"], ["电气安全与资质要求", "本地订单不稳定", "售后纠纷"], ["学习基本电气安全", "联系本地持证机构了解培训要求", "在合法安全前提下观察真实订单和服务流程"], 500, 5000, 6),
    ("ai-content-services", "AI 辅助内容制作服务", "向真实客户提供内容制作与编辑交付，先用作品集验证需求", ["有基本文字或视觉编辑能力", "愿意寻找真实客户"], ["获客成本", "版权与平台合规", "交付返工"], ["制作三个示例作品", "访谈五位潜在客户", "明确服务交付范围和定价"], 0, 1000, 4),
    ("small-business-tech-support", "小微企业技术支持", "将已有 IT 技能用于本地小企业的合规技术支持场景", ["具备 IT 故障排查经验", "能提供清晰服务边界"], ["上门服务安全", "客户数据保护", "售后责任"], ["列出可提供的三项服务", "核查客户实际需求", "小范围试点并记录工时"], 0, 1500, 4),
    ("spreadsheet-automation", "表格与办公流程优化", "帮助小微团队整理表格、规范数据录入并减少重复操作", ["会使用电子表格", "能梳理简单业务流程"], ["客户数据保密", "需求边界蔓延", "交付验收争议"], ["用自己的表格做一个可展示案例", "访谈三家小团队的重复工作", "先交付一个限定范围的小改进"], 0, 800, 3),
    ("technical-writing", "技术文档与教程整理", "把已有专业知识整理为清晰文档、操作手册或入门教程", ["具备一项可解释的专业技能", "有基本文字表达能力"], ["内容准确性", "版权归属", "需求不稳定"], ["选择一个熟悉主题写样章", "请目标读者试读并记录疑问", "按明确范围报价一次小交付"], 0, 500, 3),
    ("local-photography", "本地活动记录服务", "在取得被摄者同意的前提下，为小型活动提供拍摄与整理服务", ["具备基础拍摄和修图能力", "能提前沟通交付范围"], ["肖像权与隐私", "设备投入", "改片争议"], ["用现有设备完成一组样片", "明确授权、张数和修改次数", "先做一次低成本可退出的试单"], 0, 2000, 4),
    ("digital-declutter", "数字资料整理协助", "帮助个人或小团队建立文件命名、备份和检索规则，不接触无关隐私", ["有耐心且重视条理性", "能清楚说明操作边界"], ["隐私泄露", "误删文件", "远程操作安全"], ["用自己的文件设计整理模板", "演练备份与恢复", "只在客户监督下做最小范围试用"], 0, 300, 2),
    ("language-practice", "语言陪练与学习陪伴", "围绕明确主题提供练习反馈，不承诺考试结果或资质背书", ["具备对应语言实际能力", "愿意准备练习材料"], ["能力定位不清", "时间被过度占用", "效果难以量化"], ["设计一节 30 分钟练习课", "找一名目标学习者试讲", "记录可观察的改进点"], 0, 300, 2),
    ("accessibility-audit", "网站基础可用性检查", "为小网站提供键盘操作、文字对比度和表单可用性检查清单", ["了解网页基础操作", "能准确记录复现步骤"], ["非专业认证边界", "遗漏问题", "客户系统权限"], ["先检查自己的示例页面", "使用公开清单记录问题", "只交付可复现的问题报告"], 0, 500, 3),
    ("community-event-support", "社区活动执行协助", "为真实社区活动提供签到、物料和现场流程支持，先核实主办方", ["时间可靠", "能清晰沟通和协作"], ["临时变更", "安全责任", "费用结算"], ["确认主办方与结算方式", "列出一次活动的物料清单", "从短时、公开场景的活动开始"], 0, 300, 4),
    ("product-listing-cleanup", "商品信息规范化整理", "帮助小商户统一商品标题、属性和图片命名，不代做虚假宣传", ["细致且会处理表格或图片", "能理解商品信息"], ["虚假宣传边界", "图片版权", "平台规则变化"], ["用虚拟商品做一份整理样例", "与客户确认信息来源", "小批量交付并抽查错误"], 0, 500, 3),
    ("personal-knowledge-base", "个人知识库搭建辅导", "辅导用户搭建简单可迁移的笔记与检索流程，不绑定单一付费软件", ["具备结构化整理习惯", "能耐心演示操作"], ["账号与数据安全", "过度工具化", "需求因人而异"], ["制作一个不依赖付费软件的示例", "让一名用户完成一次录入与检索", "交付导出和备份方法"], 0, 300, 2),
]


def _migrate_user_phone(conn) -> None:
    columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)").fetchall()}
    for name, column_type in (("phone_hash", "BLOB"), ("phone_masked", "TEXT")):
        if name not in columns:
            conn.execute(text(f"ALTER TABLE users ADD COLUMN {name} {column_type}"))
    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_phone_hash ON users(phone_hash) WHERE phone_hash IS NOT NULL"))


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_user_phone)
    async with SessionLocal() as db:
        for code, title, description, severity in RISK_RULES:
            existing = await db.scalar(select(RiskRule).where(RiskRule.code == code))
            if not existing:
                db.add(RiskRule(code=code, title=title, description=description, severity=severity))
        for slug, title, summary, suitable, risks, actions, budget_min, budget_max, hours in OPPORTUNITIES:
            existing = await db.scalar(select(OpportunityCard).where(OpportunityCard.slug == slug))
            if not existing:
                db.add(OpportunityCard(
                    slug=slug, title=title, summary=summary,
                    suitable_conditions=json.dumps(suitable, ensure_ascii=False),
                    risk_notes=json.dumps(risks, ensure_ascii=False),
                    action_steps=json.dumps(actions, ensure_ascii=False),
                    budget_min_cny=budget_min, budget_max_cny=budget_max,
                    hours_per_week_min=hours, status="DRAFT",
                    source_notes="编辑候选；预算仅为待审核区间，不代表收益或实际报价",
                ))
        await db.commit()


async def get_db():
    async with SessionLocal() as session:
        yield session
