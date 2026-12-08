import io

import pandas as pd

from app import db


def test_sample_data_loaded():
    assert "sales" in db.list_tables()
    assert len(db.run_query("SELECT * FROM sales")) > 0


def test_snake_case():
    assert db.snake_case("Order Date (UTC)") == "order_date_utc"
    assert db.snake_case("2024 Sales") == "c_2024_sales"


def test_load_csv_cleans_columns_and_duplicates():
    csv = io.StringIO("Product Name,Unit Price\nPen,10\nPen,10\nBook,50\n")
    info = db.load_csv(csv, "My Items")
    assert info["table"] == "my_items"
    assert info["columns"] == ["product_name", "unit_price"]
    assert info["rows"] == 2  # duplicate row removed


def test_run_query_is_read_only():
    import pytest
    with pytest.raises(Exception, match="readonly"):
        db.run_query("DELETE FROM sales")


def test_schema_text_mentions_columns():
    text = db.schema_text()
    assert "Table sales" in text and "revenue" in text
