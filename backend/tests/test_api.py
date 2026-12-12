from fastapi.testclient import TestClient

from app.main import app


def test_studio_homepage() -> None:
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert "AI VIDEO AGENT" in response.text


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
        assert job["render"] is None

        fetched = client.get(f"/api/v1/jobs/{job['id']}")
        assert fetched.status_code == 200
        assert fetched.json()["id"] == job["id"]


def test_render_requires_storyboard_and_assets() -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/jobs",
            json={"prompt": "Buat video tentang keindahan alam Indonesia"},
        )
        job_id = created.json()["id"]
        response = client.post(f"/api/v1/jobs/{job_id}/render")

    assert response.status_code == 409


def test_automatic_pipeline_rejects_long_form_jobs() -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/jobs",
            json={
                "prompt": "Buat video dokumenter panjang tentang sejarah Indonesia",
                "video_format": "long",
                "target_duration_seconds": 600,
            },
        )
        job_id = created.json()["id"]
        response = client.post(f"/api/v1/jobs/{job_id}/run")

    assert response.status_code == 422
    assert "hanya mendukung video pendek" in response.json()["detail"]


def test_automatic_pipeline_rejects_shorts_over_three_minutes() -> None:
    with TestClient(app) as client:
        created = client.post(
            "/api/v1/jobs",
            json={
                "prompt": "Buat video singkat edukasi tentang planet Mars",
                "video_format": "short",
                "target_duration_seconds": 240,
            },
        )
        job_id = created.json()["id"]
        response = client.post(f"/api/v1/jobs/{job_id}/run")

    assert response.status_code == 422
    assert "maksimal 180 detik" in response.json()["detail"]
