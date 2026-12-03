import pytest
from app.services import ai


def valid_result():
    return {
        'kind': 'EVALUATE', 'decision': 'CAUTION', 'headline': '先核实合同与退款条款', 'summary': '现有信息提示收费风险，需先核实。',
        'confidence': 'LOW', 'evidence_level': 'INSUFFICIENT',
        'reasons': [{'text': '用户描述了入职前收费。', 'basis': 'USER_CLAIM'}], 'facts': [],
        'user_claims': ['对方要求先交押金'], 'unknowns': ['合同全文未知'],
        'risk_flags': [{'code': 'RF01', 'severity': 'HIGH', 'explanation': '入职前收费需要核查'}],
        'economics': {'currency': 'CNY', 'upfront_cost': 3000, 'monthly_revenue': None, 'monthly_cost': None,
                      'monthly_profit': None, 'payback_months': None, 'assumptions': [], 'limitations': '收益未知'},
        'actions': [{'step': '先不要付款并索取合同', 'why': '降低不可逆损失', 'estimated_cost_cny': 0}],
        'reversal_conditions': ['可靠的合同和公开主体信息'], 'follow_up': None,
    }


class FakeResponse:
    status_code = 200
    def json(self):
        return {'choices': [{'message': {'content': __import__('json').dumps(valid_result())}}]}


class FakeClient:
    last_body = None
    def __init__(self, *args, **kwargs): pass
    async def __aenter__(self): return self
    async def __aexit__(self, *args): return None
    async def post(self, url, **kwargs):
        FakeClient.last_body = kwargs['json']
        return FakeResponse()


@pytest.mark.asyncio
async def test_openai_compatible_provider_and_schema(monkeypatch):
    monkeypatch.setattr(ai.settings, 'ai_provider', 'moonshot')
    monkeypatch.setattr(ai.settings, 'ai_api_key', 'test-key')
    monkeypatch.setattr(ai.settings, 'ai_model', 'kimi-k2.6')
    monkeypatch.setattr(ai.httpx, 'AsyncClient', FakeClient)
    result, model = await ai.generate_structured('EVALUATE', {'question_and_followups': ['先交押金']})
    assert result['decision'] == 'CAUTION'
    assert model == 'kimi-k2.6'
    assert FakeClient.last_body['response_format'] == {'type': 'json_object'}
    assert FakeClient.last_body['messages'][0]['role'] == 'system'
    assert '必须遵守的实际 JSON Schema' in FakeClient.last_body['messages'][0]['content']
    assert '"risk_flags"' in FakeClient.last_body['messages'][0]['content']
    assert FakeClient.last_body['temperature'] == 1


@pytest.mark.asyncio
async def test_unconfigured_provider_fails(monkeypatch):
    monkeypatch.setattr(ai.settings, 'ai_provider', 'none')
    monkeypatch.setattr(ai.settings, 'ai_api_key', '')
    with pytest.raises(ai.AIUnavailable):
        await ai.generate_structured('EVALUATE', {})
