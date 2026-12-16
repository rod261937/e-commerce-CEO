"""Compatibility tests for preserved legacy endpoints.

The original ITD 100.1 endpoints (/api/health, /api/dimensions) are preserved.
Full ERP functional tests live in test_erp.py.

Run:  python test_api.py
"""

import os
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
TMP_DB_PATH = tmp_db.name
tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB_PATH}"
os.environ["CORS_ORIGINS"] = "*"
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key")

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
API = "/api"


def test_health():
    resp = client.get(f"{API}/health")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    print("PASS test_health")


def test_health_alias():
    # Canonical /api/health and backward-compatible alias /health must agree.
    canonical = client.get(f"{API}/health")
    alias = client.get("/health")
    assert canonical.status_code == 200, canonical.text
    assert alias.status_code == 200, alias.text
    assert alias.json() == canonical.json(), (alias.json(), canonical.json())
    print("PASS test_health_alias")


def test_dimensions_requires_auth():
    resp = client.get(f"{API}/dimensions")
    assert resp.status_code == 401, resp.text
    print("PASS test_dimensions_requires_auth")


def test_dimensions_with_auth():
    login = client.post(f"{API}/auth/login", json={"username": "admin@example.com", "password": "AdminPass123!"})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    resp = client.get(f"{API}/dimensions", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    for key in ("departments", "categories", "products", "customers", "payment_channels"):
        assert key in data and len(data[key]) > 0, key
    print("PASS test_dimensions_with_auth")


if __name__ == "__main__":
    test_health()
    test_health_alias()
    test_dimensions_requires_auth()
    test_dimensions_with_auth()
    try:
        os.remove(TMP_DB_PATH)
    except OSError:
        pass
    print("\nAll compatibility tests passed")
