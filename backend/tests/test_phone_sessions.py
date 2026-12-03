import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from app.db import _migrate_user_phone


def test_phone_login_validation_cookie_and_account_recovery(client):
    invalid = client.post('/api/v1/sessions/phone', json={'phone': '12345'})
    assert invalid.status_code == 422
    assert invalid.json()['error']['code'] == 'VALIDATION_ERROR'

    response = client.post('/api/v1/sessions/phone', json={'phone': '+86 138-0013-8000'})
    assert response.status_code == 200, response.text
    first_user = response.json()['user']
    assert first_user['user_type'] == 'PHONE'
    assert first_user['display_name'] == '138****8000'
    assert first_user['phone_masked'] == '138****8000'
    assert '13800138000' not in response.text
    cookie = response.headers['set-cookie']
    assert 'HttpOnly' in cookie
    assert 'Max-Age=2592000' in cookie
    assert 'Path=/' in cookie
    assert 'samesite=lax' in cookie.lower()

    assert client.get('/api/v1/sessions/me').json()['user'] == first_user
    created = client.post('/api/v1/assessments', json={
        'mode': 'EVALUATE', 'question': '用于验证手机号登录后的历史归属',
        'attachment_ids': [], 'profile': {},
    }, headers={'Idempotency-Key': str(uuid.uuid4())})
    assert created.status_code == 202, created.text
    assessment_id = created.json()['assessment_id']

    assert client.post('/api/v1/sessions/logout').status_code == 200
    assert client.get('/api/v1/sessions/me').status_code == 401
    again = client.post('/api/v1/sessions/phone', json={'phone': '13800138000'})
    assert again.status_code == 200, again.text
    assert again.json()['user']['public_id'] == first_user['public_id']
    assert any(item['assessment_id'] == assessment_id
               for item in client.get('/api/v1/assessments').json()['items'])


def test_existing_users_table_is_migrated_idempotently(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as conn:
        conn.execute(text('''CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            public_id TEXT UNIQUE NOT NULL,
            user_type TEXT NOT NULL,
            display_name TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )'''))
        _migrate_user_phone(conn)
        _migrate_user_phone(conn)
        columns = {row[1] for row in conn.exec_driver_sql('PRAGMA table_info(users)')}
        assert {'phone_hash', 'phone_masked'} <= columns
        conn.execute(text('''INSERT INTO users
            (public_id, user_type, phone_hash, phone_masked, created_at, updated_at)
            VALUES ('u1', 'PHONE', :digest, '138****8000', 'now', 'now')'''), {'digest': b'unique-phone'})
        with pytest.raises(IntegrityError):
            conn.execute(text('''INSERT INTO users
                (public_id, user_type, phone_hash, phone_masked, created_at, updated_at)
                VALUES ('u2', 'PHONE', :digest, '138****8000', 'now', 'now')'''), {'digest': b'unique-phone'})
