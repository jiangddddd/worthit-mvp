-- 什么值得做 / MVP V1.0 / SQLite seed data
-- 运行前需先执行 001_schema.sqlite.sql；连接时保持 PRAGMA foreign_keys = ON。
PRAGMA foreign_keys = ON;

-- Risk rules flag potential concerns, NOT a legal finding.
INSERT INTO risk_rules (code,title,description,severity,rule_version) VALUES
('RF01','招聘前收费','招聘或入职环节要求支付押金、报名费、服务费等，需要核查是否合法、合理及退款条件','HIGH','1.0'),
('RF02','培训贷款','项目要求通过贷款或分期支付培训/入职费用','HIGH','1.0'),
('RF03','保底收益承诺','存在固定回本、保证盈利或远超常态的收益承诺，缺少可信证据','HIGH','1.0'),
('RF04','收益数据不足','用个别案例或截图宣传收入，无法验证普通参与者净收益','MEDIUM','1.0'),
('RF05','主体不一致','招聘方、签约方、付款方或实际服务方存在差异','HIGH','1.0'),
('RF06','退出机制不透明','退款、违约金、终止合同等退出条件不明确','MEDIUM','1.0'),
('RF07','敏感信息异常索取','要求提供与服务不相称的个人身份或金融账户数据','HIGH','1.0'),
('RF08','现金流不匹配','投入可能超过用户明确可承受的资金损失','HIGH','1.0'),
('RF09','资质/监管待核查','项目涉及许可资质、交易或其他监管要求，需要进一步查验','HIGH','1.0'),
('RF10','流量平台依赖','收益高度依赖单一平台规则、渠道或不可控流量','MEDIUM','1.0')
ON CONFLICT(code) DO UPDATE SET title=excluded.title, description=excluded.description, severity=excluded.severity;

-- Opportunity templates start as DRAFT. Editors MUST review before publishing.
INSERT INTO opportunity_cards
(slug,title,category,summary,suitable_conditions,risk_notes,action_steps,status,source_notes)
VALUES
('home-appliance-repair','家电维修服务','SIDE_HUSTLE','学习安全维修技能并验证本地维修需求；收入和获客成本须实地核实',
 json_array('愿意学习动手技能','具备可持续练习时间'),
 json_array('电气安全与资质要求','本地订单不稳定','售后纠纷'),
 json_array('学习基本电气安全','联系本地持证机构了解培训要求','在合法安全前提下观察真实订单和服务流程'),
 'DRAFT','仅为编辑候选；未核实具体收入、价格或资质'),
('ai-content-services','AI 辅助内容制作服务','SIDE_HUSTLE','向真实客户提供内容制作与编辑交付，先用作品集验证需求',
 json_array('有基本文字或视觉编辑能力','愿意寻找真实客户'),
 json_array('获客成本','版权与平台合规','交付返工'),
 json_array('制作三个示例作品','访谈五位潜在客户','明确服务交付范围和定价'),
 'DRAFT','不代表自动产生客户或保证成交'),
('small-business-tech-support','小微企业技术支持','SIDE_HUSTLE','将已有 IT 技能用于本地小企业的合规技术支持场景',
 json_array('具备 IT 故障排查经验','能提供清晰服务边界'),
 json_array('上门服务安全','客户数据保护','售后责任'),
 json_array('列出可提供的三项服务','核查客户实际需求','小范围试点并记录工时'),
 'DRAFT','仅供方向研究；具体工作需核查当地服务要求')
ON CONFLICT(slug) DO UPDATE SET summary=excluded.summary, source_notes=excluded.source_notes;
