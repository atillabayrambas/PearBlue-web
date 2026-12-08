"""Regression tests for time-limited sneak-peek links.

Covers:
- Admin routes are guarded (401/403 without a token).
- Generate rejects durations outside the allowed set {1,2,4,8,16,24,48}.
- The public /api/site/maintenance endpoint reports peek_valid=true ONLY for a
  valid, unexpired, non-revoked token; false for absent/garbage/revoked tokens.
- List returns the created token; revoke flips it off and double-delete 404s.

These run against a live backend (BASE_URL comes from REACT_APP_BACKEND_URL,
mirroring the rest of this suite). The fixture always cleans up its token.
"""
import os
import requests
import pytest

API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"

ADMIN_EMAIL = "admin@pearblue.nl"
ADMIN_PASSWORD = "PearBlue2026!"


@pytest.fixture(scope="module")
def headers():
    r = requests.post(
        f"{API}/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        timeout=15,
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}", "Content-Type": "application/json"}


@pytest.fixture
def created_token(headers):
    r = requests.post(
        f"{API}/admin/sneak-peek",
        json={"validity_hours": 1, "note": "test"},
        headers=headers,
        timeout=15,
    )
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    yield token
    requests.delete(f"{API}/admin/sneak-peek/{token}", headers=headers, timeout=15)


def test_requires_admin():
    assert requests.get(f"{API}/admin/sneak-peek", timeout=10).status_code in (401, 403)
    assert requests.post(f"{API}/admin/sneak-peek", json={"validity_hours": 1, "note": ""}, timeout=10).status_code in (401, 403)
    assert requests.delete(f"{API}/admin/sneak-peek/xxx", timeout=10).status_code in (401, 403)


def test_rejects_invalid_duration(headers):
    r = requests.post(f"{API}/admin/sneak-peek", json={"validity_hours": 3, "note": ""}, headers=headers, timeout=10)
    assert r.status_code == 400
    r2 = requests.post(f"{API}/admin/sneak-peek", json={"validity_hours": 100, "note": ""}, headers=headers, timeout=10)
    assert r2.status_code == 400


def test_create_shape_and_gate(headers, created_token):
    token = created_token
    assert requests.get(f"{API}/site/maintenance", timeout=10).json()["peek_valid"] is False
    assert requests.get(f"{API}/site/maintenance", params={"peek": "garbage"}, timeout=10).json()["peek_valid"] is False
    m = requests.get(f"{API}/site/maintenance", params={"peek": token}, timeout=10).json()
    assert m["peek_valid"] is True
    assert m["site_status"] in ("live", "maintenance", "coming_soon")


def test_list_and_revoke(headers, created_token):
    token = created_token
    lst = requests.get(f"{API}/admin/sneak-peek", headers=headers, timeout=10).json()
    assert any(t["token"] == token for t in lst)
    assert requests.delete(f"{API}/admin/sneak-peek/{token}", headers=headers, timeout=10).status_code == 200
    m = requests.get(f"{API}/site/maintenance", params={"peek": token}, timeout=10).json()
    assert m["peek_valid"] is False
    assert requests.delete(f"{API}/admin/sneak-peek/{token}", headers=headers, timeout=10).status_code == 404
