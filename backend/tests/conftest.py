import os
from pathlib import Path
import pytest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./data/test_worthit.db"
os.environ["UPLOAD_ROOT"] = "./data/test_uploads"
os.environ["AI_PROVIDER"] = "none"
os.environ["AI_API_KEY"] = ""
os.environ["WORKER_POLL_SECONDS"] = "0.05"
os.environ["ADMIN_TOKEN"] = "test-admin"

for path in [Path("data/test_worthit.db")]:
    if path.exists():
        path.unlink()

from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client
