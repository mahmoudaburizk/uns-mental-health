"""Serving the built React app (single-process deployment)."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.frontend import mount_frontend


def make(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>uns</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    (tmp_path.parent / "secret.txt").write_text("nope")
    app = FastAPI()

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    assert mount_frontend(app, tmp_path)
    return TestClient(app)


def test_spa_routes_assets_and_api(tmp_path):
    c = make(tmp_path)
    assert c.get("/").text == "<html>uns</html>"
    assert c.get("/chat/12").text == "<html>uns</html>"          # client-side route on refresh
    assert c.get("/assets/app.js").text == "console.log(1)"
    assert c.get("/favicon.svg").text == "<svg/>"
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.get("/api/unknown").status_code == 404               # API typos are not masked by index.html
    assert "nope" not in c.get("/../secret.txt").text


def test_no_build_means_no_mount(tmp_path):
    assert mount_frontend(FastAPI(), tmp_path) is False
