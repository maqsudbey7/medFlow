from fastapi import FastAPI
from fastapi.testclient import TestClient

from web import mount_web


def test_serves_the_app_without_leaving_its_folder(tmp_path):
    (tmp_path / "secret.txt").write_text("secret")
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text("<p>app</p>")
    app = FastAPI()
    mount_web(app, str(site))
    client = TestClient(app)
    for path in ["/", "/patients/123", "/..%2fsecret.txt", "/%2e%2e/secret.txt"]:
        assert client.get(path).text == "<p>app</p>", path
    assert "frame-ancestors 'none'" in client.get("/").headers["content-security-policy"]
    assert client.get("/api/v1/unknown").status_code == 404
