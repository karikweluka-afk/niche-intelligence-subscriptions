import app
from fastapi.testclient import TestClient

def test_health():
    assert app.health()["status"]=="ok"

def test_feed_url_requires_https():
    for url in ["http://example.com/feed","file:///etc/passwd","https://localhost/feed"]:
        try: app.check_feed_url(url)
        except ValueError: pass
        else: assert False, url

def test_subscriber_recorded_as_pending(tmp_path, monkeypatch):
    monkeypatch.setattr(app,"DB",str(tmp_path/"intel.db"))
    client=TestClient(app.app)
    result=client.post("/api/subscribers",json={"email":"reader@example.com","niche":"Kenya travel"})
    assert result.status_code==200
    assert result.json()["status"]=="pending"
    assert client.get("/api/briefings").json()==[]

def test_source_requires_admin_key(tmp_path, monkeypatch):
    monkeypatch.setattr(app,"DB",str(tmp_path/"intel.db"))
    client=TestClient(app.app)
    result=client.post("/api/admin/sources",json={"name":"Example feed","url":"https://localhost/feed","permission_confirmed":True})
    assert result.status_code==401
