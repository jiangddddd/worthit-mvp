import io
import time
import uuid
from PIL import Image


def guest(client):
    response = client.post('/api/v1/sessions/guest', json={})
    assert response.status_code == 200, response.text
    return response.json()['user']


def create(client, payload):
    key = str(uuid.uuid4())
    response = client.post('/api/v1/assessments', json=payload, headers={'Idempotency-Key': key})
    assert response.status_code == 202, response.text
    return response.json(), key


def wait(client, assessment_id):
    for _ in range(100):
        response = client.get(f'/api/v1/assessments/{assessment_id}')
        assert response.status_code == 200, response.text
        data = response.json()
        if data['status'] not in {'PENDING', 'RUNNING'}:
            return data
        time.sleep(.05)
    raise AssertionError('job did not finish')


def test_guest_health_and_logout(client):
    assert client.get('/api/v1/health').json()['database'] == 'sqlite'
    local_preview = client.post('/api/v1/sessions/guest', json={}, headers={'Origin': 'http://localhost:8123'})
    assert local_preview.status_code == 200
    assert local_preview.json()['user']['user_type'] == 'GUEST'
    assert client.get('/api/v1/sessions/me').status_code == 200
    assert client.post('/api/v1/sessions/logout').status_code == 200
    assert client.get('/api/v1/sessions/me').status_code == 401
    rejected = client.post('/api/v1/sessions/guest', json={}, headers={'Origin': 'https://example.com'})
    assert rejected.status_code == 403
    assert rejected.json()['error']['code'] == 'ORIGIN_REJECTED'


def test_evaluate_idempotency_failure_and_delete(client):
    guest(client)
    payload = {'mode': 'EVALUATE', 'question': '远程客服要求先交3000元押金，这个机会值得做吗？', 'attachment_ids': [],
               'profile': {'skills': ['客服'], 'hours_per_week': 8, 'max_loss_cny': 1000}}
    created, key = create(client, payload)
    repeated = client.post('/api/v1/assessments', json=payload, headers={'Idempotency-Key': key})
    assert repeated.status_code == 202
    assert repeated.json()['assessment_id'] == created['assessment_id']
    conflict = client.post('/api/v1/assessments', json={**payload, 'question': '这是完全不同的请求内容'}, headers={'Idempotency-Key': key})
    assert conflict.status_code == 409
    result = wait(client, created['assessment_id'])
    assert result['status'] == 'FAILED'
    assert result['error_code'] == 'MODEL_UNAVAILABLE'
    assert result['result'] is None
    history = client.get('/api/v1/assessments').json()['items']
    assert any(x['assessment_id'] == created['assessment_id'] for x in history)
    assert client.delete(f"/api/v1/assessments/{created['assessment_id']}").status_code == 202
    assert client.get(f"/api/v1/assessments/{created['assessment_id']}").status_code == 404


def test_cross_user_access_and_upload_ownership(client):
    guest(client)
    created, _ = create(client, {'mode': 'EVALUATE', 'question': '加盟商声称一个月回本但没有提供合同', 'attachment_ids': [], 'profile': {}})
    image = io.BytesIO()
    Image.new('RGB', (4, 4), 'white').save(image, format='PNG')
    upload = client.post('/api/v1/uploads', files={'file': ('poster.png', image.getvalue(), 'image/png')})
    assert upload.status_code == 201, upload.text
    asset_id = upload.json()['asset_id']
    bad = client.post('/api/v1/uploads', files={'file': ('fake.png', b'not-image', 'image/png')})
    assert bad.status_code == 400
    client.cookies.clear()
    guest(client)
    assert client.get(f"/api/v1/assessments/{created['assessment_id']}").status_code == 404
    response = client.post('/api/v1/assessments', json={'mode': 'EVALUATE', 'question': '尝试绑定其他用户的图片作为分析材料', 'attachment_ids': [asset_id], 'profile': {}}, headers={'Idempotency-Key': str(uuid.uuid4())})
    assert response.status_code == 403


def test_admin_publish_discover_feedback(client):
    headers = {'X-Admin-Token': 'test-admin'}
    assert client.get('/api/v1/admin/rules').status_code == 401
    rules = client.get('/api/v1/admin/rules', headers=headers)
    assert rules.status_code == 200, rules.text
    assert len(rules.json()['items']) == 10
    cards = client.get('/api/v1/admin/opportunities', headers=headers).json()['items']
    assert len(cards) >= 12
    for card in cards[:4]:
        response = client.patch(f"/api/v1/admin/opportunities/{card['slug']}", json={'status': 'PUBLISHED'}, headers=headers)
        assert response.status_code == 200, response.text
    assert len(client.get('/api/v1/opportunities').json()['items']) == 4
    no_matches = client.get('/api/v1/opportunities', params={'skill': '绝不存在的技能关键词'})
    assert no_matches.status_code == 200
    assert no_matches.json()['items'] == []
    guest(client)
    created, _ = create(client, {'mode': 'DISCOVER', 'question': '我会Python，每周末有半天，想找低成本副业方向', 'attachment_ids': [],
                                'profile': {'skills': ['Python'], 'hours_per_week': 4, 'max_loss_cny': 3000}})
    result = wait(client, created['assessment_id'])
    assert result['status'] == 'COMPLETED', result
    assert result['result']['kind'] == 'DISCOVER'
    assert 1 <= len(result['result']['recommendations']) <= 3
    assert result['model_name'] == 'rules-v1.0'
    assert '规则匹配' in result['result']['limitations'][0]
    feedback = client.post(f"/api/v1/assessments/{created['assessment_id']}/feedback", json={'type': 'HELPFUL', 'comment': '步骤清楚'})
    assert feedback.status_code == 201
    reviews = client.get('/api/v1/admin/reviews', headers=headers).json()
    assert reviews['feedback'][0]['comment'] == '步骤清楚'
    audits = client.get('/api/v1/admin/audits', headers=headers).json()['items']
    assert any(x['action'] == 'UPDATE_OPPORTUNITY' for x in audits)

    unknown = {'slug': 'unknown-budget-test', 'title': '投入待核实方向',
               'summary': '用于验证未知预算不会被错误格式化', 'suitable_conditions': ['愿意小范围验证'],
               'risk_notes': ['实际费用未知'], 'action_steps': ['先核实全部费用'],
               'source_notes': '测试候选，不代表实际报价'}
    response = client.post('/api/v1/admin/opportunities', json=unknown, headers=headers)
    assert response.status_code == 201, response.text
    assert client.patch('/api/v1/admin/opportunities/unknown-budget-test', json={'status': 'PUBLISHED'}, headers=headers).status_code == 200
    created_unknown, _ = create(client, {'mode': 'DISCOVER', 'question': '请给我一个投入仍需核实的候选方向', 'attachment_ids': [], 'profile': {}})
    unknown_result = wait(client, created_unknown['assessment_id'])
    assert unknown_result['status'] == 'COMPLETED', unknown_result
    unknown_rec = next(x for x in unknown_result['result']['recommendations'] if x['title'] == '投入待核实方向')
    assert unknown_rec['budget_note'] == '投入未知，需重新核实。'
