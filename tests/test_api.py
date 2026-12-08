import io

from fastapi.testclient import TestClient

from app.api import app
from app.llm import get_llm
from tests.conftest import FakeLLM


def client(llm=None):
    if llm:
        app.dependency_overrides[get_llm] = lambda: llm
    return TestClient(app)


def test_health():
    with client() as c:
        assert c.get("/health").json() == {"status": "ok"}


def test_schema_endpoint():
    with client() as c:
        assert "sales" in c.get("/schema").json()


def test_ask_endpoint():
    llm = FakeLLM("SELECT COUNT(*) AS n FROM sales", "Lots of orders.")
    with client(llm) as c:
        r = c.post("/ask", json={"question": "How many orders?"})
    assert r.status_code == 200
    assert r.json()["rows"][0]["n"] == 1200
    app.dependency_overrides.clear()


def test_ask_rejects_empty_question():
    with client() as c:
        assert c.post("/ask", json={"question": ""}).status_code == 422


def test_upload_csv_then_schema():
    data = b"Name,Score\nA,1\nB,2\n"
    with client() as c:
        r = c.post("/upload", files={"file": ("grades.csv", io.BytesIO(data), "text/csv")})
        assert r.status_code == 200 and r.json()["table"] == "grades"
        assert "grades" in c.get("/schema").json()


def test_upload_rejects_non_csv():
    with client() as c:
        r = c.post("/upload", files={"file": ("x.txt", io.BytesIO(b"hi"), "text/plain")})
    assert r.status_code == 400
