import re
from decimal import Decimal
from ..models import RiskRule

PATTERNS = {
    "RF01": r"押金|报名费|入职费|保证金|先交|培训费|服务费",
    "RF02": r"贷款|分期|网贷|借条",
    "RF03": r"保底|保本|保证.{0,6}(收益|盈利|收入)|包赚|稳赚|一个月回本|固定回本|包就业",
    "RF04": r"日入|月入|年薪|收益截图|轻松赚|赚.{0,4}(万|千)|高收益",
    "RF05": r"主体不一致|签约方.{0,8}不同|付款给个人|代缴|第三方收款",
    "RF06": r"不退|退款|违约金|终止合同|退出机制|合同未给|没有合同",
    "RF07": r"身份证|银行卡|手持证件|验证码|支付密码",
    "RF09": r"加盟|医疗|金融|证券|食品|教育资质|许可证",
    "RF10": r"流量|平台扶持|短视频|直播|无人直播|账号权重",
}


def run_rules(text: str, rules: list[RiskRule], max_loss: float | None = None) -> list[dict]:
    hits = []
    for rule in rules:
        if not rule.enabled:
            continue
        pattern = PATTERNS.get(rule.code)
        if pattern and re.search(pattern, text, re.I):
            hits.append({"code": rule.code, "title": rule.title, "severity": rule.severity,
                         "explanation": rule.description, "evidence_note": "由用户文本中的相关表述触发，需进一步核查"})
    upfront = extract_upfront_cost(text)
    if max_loss is not None and upfront is not None and upfront > max_loss:
        rf08 = next((r for r in rules if r.code == "RF08" and r.enabled), None)
        if rf08:
            hits.append({"code": "RF08", "title": rf08.title, "severity": rf08.severity,
                         "explanation": f"文本中可识别的前期支出为 {upfront:g} 元，高于你填写的最大可承受损失 {max_loss:g} 元。",
                         "evidence_note": "仅基于用户明确提供的数字计算"})
    return hits


def extract_upfront_cost(text: str) -> float | None:
    match = re.search(r"(?:交|缴纳|支付|投入|加盟费|培训费|押金|报名费|费用)[^0-9]{0,8}([0-9]+(?:\.[0-9]+)?)\s*(万|千|元|块)?", text)
    if not match:
        return None
    value = Decimal(match.group(1))
    unit = match.group(2)
    if unit == "万":
        value *= 10000
    elif unit == "千":
        value *= 1000
    return float(value)


def base_economics(text: str) -> dict:
    upfront = extract_upfront_cost(text)
    return {
        "currency": "CNY",
        "upfront_cost": upfront,
        "monthly_revenue": None,
        "monthly_cost": None,
        "monthly_profit": None,
        "payback_months": None,
        "assumptions": ["前期支出来自用户文本；未提供可靠月度收入或成本数据"] if upfront is not None else ["未从用户文本中识别出确定金额"],
        "limitations": "收益、持续成本与回本周期的数据不足，不作推测；宣传收入不等于普通参与者净收益。",
    }
