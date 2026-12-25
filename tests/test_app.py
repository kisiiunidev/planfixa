import sqlite3

from app import create_app


def test_page_and_order(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "t.db")})
    client = app.test_client()
    assert client.get("/").status_code == 200
    with client.session_transaction() as s:
        token = s["csrf"]
    good = {"csrf_token": token, "name": "A", "email": "a@b.co",
            "service": "Full Brand & Website Package"}
    assert client.post("/order", data={**good, "csrf_token": "x"}).status_code == 400
    assert client.post("/order", data={**good, "email": "bad"}).status_code == 400
    assert client.post("/order", data=good).status_code == 303
    with sqlite3.connect(tmp_path / "t.db") as con:
        assert con.execute("select count(*) from inquiries").fetchone()[0] == 1
