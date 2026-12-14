"""Community: FR-12, FR-13 (TC-12, TC-13)."""
from app.models import Comment, Post, Report
from tests.helpers import auth, therapist


def post(client, h, text="أول بوست"):
    r = client.post("/api/posts", json={"content": text}, headers=h)
    assert r.status_code == 201
    return r.json()


def test_feed_is_anonymous(client):  # TC-12
    a = auth(client, email="a@example.com")
    b = auth(client, email="b@example.com")
    p = post(client, a)
    feed = client.get("/api/posts", headers=b).json()
    assert len(feed) == 1
    item = feed[0]
    assert set(item) == {"id", "author", "content", "created_at", "comment_count", "is_mine"}
    assert item["author"].startswith("Anonymous-") and item["is_mine"] is False
    assert "a@example.com" not in str(feed) and "Sara" not in str(feed)
    assert client.get("/api/posts", headers=a).json()[0]["is_mine"] is True
    assert p["comment_count"] == 0


def test_comments_and_detail(client):
    a = auth(client, email="a@example.com")
    b = auth(client, email="b@example.com")
    p = post(client, a)
    c = client.post(f"/api/posts/{p['id']}/comments", json={"content": "ربنا معاك"}, headers=b)
    assert c.status_code == 201 and c.json()["is_mine"] is True
    detail = client.get(f"/api/posts/{p['id']}", headers=a).json()
    assert detail["comment_count"] == 1
    assert detail["comments"][0]["author"].startswith("Anonymous-")
    assert detail["comments"][0]["is_mine"] is False
    assert client.get("/api/posts", headers=a).json()[0]["comment_count"] == 1


def test_pagination(client):
    h = auth(client)
    for i in range(25):
        post(client, h, f"post {i}")
    page1 = client.get("/api/posts", headers=h).json()
    page2 = client.get("/api/posts?page=2", headers=h).json()
    assert len(page1) == 20 and len(page2) == 5
    assert page1[0]["content"] == "post 24"            # newest first


def test_hidden_content_is_invisible(client, db_session):
    h = auth(client)
    p = post(client, h)
    c = client.post(f"/api/posts/{p['id']}/comments", json={"content": "x"}, headers=h).json()
    db_session.get(Comment, c["id"]).is_hidden = True
    db_session.commit()
    assert client.get(f"/api/posts/{p['id']}", headers=h).json()["comments"] == []
    db_session.get(Post, p["id"]).is_hidden = True
    db_session.commit()
    assert client.get("/api/posts", headers=h).json() == []
    assert client.get(f"/api/posts/{p['id']}", headers=h).status_code == 404
    assert client.post(f"/api/posts/{p['id']}/comments", json={"content": "y"}, headers=h).status_code == 404


def test_report_post_and_comment(client, db_session):  # TC-13
    a = auth(client, email="a@example.com")
    b = auth(client, email="b@example.com")
    p = post(client, a)
    c = client.post(f"/api/posts/{p['id']}/comments", json={"content": "rude"}, headers=a).json()
    r1 = client.post("/api/reports", json={"post_id": p["id"], "reason": "spam"}, headers=b)
    r2 = client.post("/api/reports", json={"comment_id": c["id"], "reason": "rude"}, headers=b)
    assert r1.status_code == 201 and r1.json()["status"] == "pending"
    assert r2.status_code == 201
    assert db_session.query(Report).count() == 2


def test_report_validation(client):
    h = auth(client)
    p = post(client, h)
    assert client.post("/api/reports", json={"reason": "x"}, headers=h).status_code == 422
    both = {"post_id": p["id"], "comment_id": 1, "reason": "x"}
    assert client.post("/api/reports", json=both, headers=h).status_code == 422
    assert client.post("/api/reports", json={"post_id": 999, "reason": "x"}, headers=h).status_code == 404


def test_blank_post_rejected_and_therapist_blocked(client, db_session):
    h = auth(client)
    assert client.post("/api/posts", json={"content": "  "}, headers=h).status_code == 422
    t = therapist(client, db_session)
    assert client.get("/api/posts", headers=t).status_code == 403
