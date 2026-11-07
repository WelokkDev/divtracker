from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import api, app, mount_spa


def test_health_reports_ok() -> None:
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def _spa_client(tmp_path: Path) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('app')")
    (tmp_path / "index.html").write_text("<html>spa</html>")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    spa_app = FastAPI()
    spa_app.include_router(api)
    mount_spa(spa_app, tmp_path)
    return TestClient(spa_app)


def test_spa_serves_index_for_client_routes(tmp_path: Path) -> None:
    client = _spa_client(tmp_path)
    assert client.get("/").text == "<html>spa</html>"
    assert client.get("/holdings/abc").text == "<html>spa</html>"


def test_spa_serves_static_files(tmp_path: Path) -> None:
    client = _spa_client(tmp_path)
    assert client.get("/assets/app.js").text == "console.log('app')"
    assert client.get("/favicon.svg").text == "<svg/>"


def test_spa_does_not_swallow_unknown_api_paths(tmp_path: Path) -> None:
    client = _spa_client(tmp_path)
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/nope").status_code == 404


def test_spa_does_not_serve_files_outside_dist(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (tmp_path / "secret.txt").write_text("secret")
    client = _spa_client(dist)
    assert "secret" not in client.get("/../secret.txt").text
    assert "secret" not in client.get("/%2e%2e/secret.txt").text
