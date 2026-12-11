from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_and_get_job() -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/jobs",
            json={
                "prompt": "Buat video tentang keindahan alam Indonesia",
                "video_format": "short",
                "target_duration_seconds": 30,
            },
        )
        assert created.status_code == 201
        job = created.json()
        assert job["status"] == "queued"
        assert job["aspect_ratio"] == "9:16"

        fetched = client.get(f"/api/v1/jobs/{job['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["id"] == job["id"]
