from app.agent import ask, suggest_chart
from tests.conftest import FakeLLM
import pandas as pd


def test_happy_path_returns_sql_rows_answer_and_chart():
    llm = FakeLLM(
        "SELECT region, SUM(revenue) AS total FROM sales GROUP BY region",
        "North leads on revenue.",
    )
    res = ask("Total revenue by region?", llm)
    assert res.error is None
    assert res.columns == ["region", "total"]
    assert len(res.rows) == 4
    assert res.answer == "North leads on revenue."
    assert res.chart == {"type": "bar", "x": "region", "y": ["total"]}


def test_unsafe_sql_is_blocked_and_never_run():
    llm = FakeLLM("DROP TABLE sales")
    res = ask("delete everything", llm)
    assert res.error and "Blocked" in res.error
    assert res.rows == []


def test_bad_sql_is_repaired_once():
    llm = FakeLLM(
        "SELECT nonexistent_col FROM sales",   # fails
        "SELECT COUNT(*) AS n FROM sales",      # repaired
        "There are many orders.",
    )
    res = ask("How many orders?", llm)
    assert res.error is None
    assert res.rows[0]["n"] > 0
    assert "failed with" in llm.calls[1]  # error was fed back to the model


def test_empty_question():
    assert ask("   ", FakeLLM()).error


def test_chart_suggestion_line_for_dates():
    df = pd.DataFrame({"month": ["2025-01", "2025-02"], "rev": [1, 2]})
    assert suggest_chart(df)["type"] == "line"


def test_chart_suggestion_none_without_numbers():
    assert suggest_chart(pd.DataFrame({"a": ["x", "y"], "b": ["p", "q"]})) is None
