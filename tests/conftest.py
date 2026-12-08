import pytest

from app import db


class FakeLLM:
    """Returns scripted replies so tests never call a real API."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system, prompt):
        self.calls.append(prompt)
        return self.replies.pop(0) if self.replies else "ok"


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    db.init_db()  # loads bundled sample data
    yield
