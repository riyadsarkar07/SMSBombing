import os

os.environ.setdefault("API_KEY", "test-key-123")
os.environ.setdefault("MAX_TEST_COUNT", "10")
os.environ.setdefault("RATE_LIMIT_PER_MINUTE", "100")
os.environ.setdefault("MOCK_FAILURE_RATE", "0.0")
os.environ.setdefault("MOCK_TIMEOUT_RATE", "0.0")
os.environ.setdefault("MOCK_LATENCY_MIN", "0")
os.environ.setdefault("MOCK_LATENCY_MAX", "0")
os.environ.setdefault("COOLDOWN_SECONDS", "0")

from fastapi.testclient import TestClient

import main

client = TestClient(main.app)
HEADERS = {"X-API-Key": "test-key-123"}
VALID_NUMBER = "01700000000"


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["mode"].startswith("educational")


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["provider"] == "mock"


def test_help():
    response = client.get("/help")
    assert response.status_code == 200
    data = response.json()
    assert "endpoints" in data
    assert "limits" in data


def test_missing_api_key_rejected():
    response = client.post("/test", json={"number": VALID_NUMBER, "count": 3})
    assert response.status_code == 401


def test_create_job_success_post():
    response = client.post(
        "/test", json={"number": VALID_NUMBER, "count": 3}, headers=HEADERS
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["job_id"]
    assert data["requested"] == 3
    assert data["mode"] == "educational_mock"
    assert data["status"] == "completed"


def test_create_job_success_get():
    response = client.get(
        "/test", params={"number": VALID_NUMBER, "count": 2}, headers=HEADERS
    )
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_invalid_phone_rejected():
    response = client.post("/test", json={"number": "123"}, headers=HEADERS)
    assert response.status_code == 400


def test_invalid_count_rejected():
    response = client.post("/test", json={"number": VALID_NUMBER, "count": 0}, headers=HEADERS)
    assert response.status_code == 400


def test_excessive_count_rejected():
    response = client.post(
        "/test", json={"number": VALID_NUMBER, "count": 9999}, headers=HEADERS
    )
    assert response.status_code == 400


def test_status_endpoint():
    created = client.post(
        "/test", json={"number": VALID_NUMBER, "count": 2}, headers=HEADERS
    ).json()
    response = client.get("/status/" + created["job_id"], headers=HEADERS)
    assert response.status_code == 200
    job = response.json()
    assert job["job_id"] == created["job_id"]
    assert job["processed"] == 2
    assert job["success"] == 2
    assert job["status"] == "completed"


def test_status_not_found():
    response = client.get("/status/nonexistent", headers=HEADERS)
    assert response.status_code == 404


def test_bomb_legacy_alias():
    response = client.get(
        "/bomb",
        params={"number": VALID_NUMBER, "noOfMsg": 2},
        headers=HEADERS,
    )
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_telegram_webhook_unauthorized(monkeypatch):
    monkeypatch.setattr(main.settings, "telegram_webhook_secret", "secret-xyz")
    response = client.post("/telegram/webhook", json={"update_id": 1})
    assert response.status_code == 401
    response = client.post(
        "/telegram/webhook",
        json={"update_id": 1},
        headers={"X-Telegram-Webhook-Secret": "secret-xyz"},
    )
    assert response.status_code == 200


def test_legacy_bomber_wrapper():
    from smsbomber import Bomber

    result = Bomber(VALID_NUMBER, 2).startBombing()
    assert result["success"] == 2
    assert result["status"] == "completed"


def test_mock_provider_failure(monkeypatch):
    from config import Settings
    from providers.mock_provider import MockProvider

    monkeypatch.setenv("MOCK_FAILURE_RATE", "1.0")
    monkeypatch.setenv("MOCK_TIMEOUT_RATE", "0.0")
    monkeypatch.setenv("MOCK_LATENCY_MIN", "0")
    monkeypatch.setenv("MOCK_LATENCY_MAX", "0")
    settings = Settings()
    provider = MockProvider(settings)
    result = provider.send_request(VALID_NUMBER)
    assert result.success is False
    assert result.status_code == 500


def test_rate_limiter(monkeypatch):
    from security import RateLimiter

    limiter = RateLimiter(2, 60)
    assert limiter.allow("a") is True
    assert limiter.allow("a") is True
    assert limiter.allow("a") is False
    assert limiter.allow("b") is True
