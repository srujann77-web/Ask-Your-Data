import pytest

from app.guard import UnsafeQueryError, validate_sql


def test_allows_plain_select():
    assert validate_sql("SELECT * FROM sales") == "SELECT * FROM sales"


def test_strips_markdown_fences_and_semicolon():
    assert validate_sql("```sql\nSELECT 1;\n```") == "SELECT 1"


def test_allows_cte():
    assert validate_sql("WITH t AS (SELECT 1 AS a) SELECT a FROM t").startswith("WITH")


@pytest.mark.parametrize("sql", [
    "DROP TABLE sales",
    "DELETE FROM sales",
    "UPDATE sales SET revenue = 0",
    "INSERT INTO sales VALUES (1)",
    "SELECT 1; DROP TABLE sales",
    "PRAGMA table_info(sales)",
    "ATTACH DATABASE 'x.db' AS x",
    "SELECT * FROM sales; DELETE FROM sales",
    "",
])
def test_blocks_dangerous_or_empty(sql):
    with pytest.raises(UnsafeQueryError):
        validate_sql(sql)


def test_keyword_inside_string_literal_is_allowed():
    assert "delete" in validate_sql("SELECT * FROM sales WHERE product = 'delete me'")


def test_comment_cannot_hide_statement():
    with pytest.raises(UnsafeQueryError):
        validate_sql("SELECT 1 /* harmless */; DROP TABLE sales")
