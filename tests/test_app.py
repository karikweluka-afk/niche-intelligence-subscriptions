import app

def test_health():
    assert app.health()["status"]=="ok"

def test_feed_url_requires_https():
    for url in ["http://example.com/feed","file:///etc/passwd","https://localhost/feed"]:
        try: app.check_feed_url(url)
        except ValueError: pass
        else: assert False, url
