"""The question -> SQL -> result -> explanation agent."""
import json
from dataclasses import dataclass, field

import pandas as pd

from . import db
from .guard import UnsafeQueryError, validate_sql
from .llm import LLM, LLMError

SQL_SYSTEM = """You are an expert SQLite analyst. Given a database schema and a
question, write ONE read-only SQLite SELECT query that answers it.
Rules:
- Return ONLY the SQL, with no explanation and no markdown fences.
- Use only the tables and columns in the schema.
- Never modify data. SELECT (or WITH ... SELECT) only.
- Alias computed columns with clear names. Order results sensibly.
- Dates are stored as text in YYYY-MM-DD format; use strftime for date parts."""

EXPLAIN_SYSTEM = """You are a data analyst. In 1-3 plain sentences, answer the
user's question using ONLY the query result given. Quote the key numbers.
If the result is empty, say that no matching data was found."""

MAX_REPAIR_ATTEMPTS = 1


@dataclass
class AskResult:
    question: str
    sql: str = ""
    columns: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    answer: str = ""
    chart: dict | None = None
    error: str | None = None

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def suggest_chart(df: pd.DataFrame) -> dict | None:
    """Pick a simple chart from the shape of the result (no LLM needed)."""
    if df.empty or len(df.columns) < 2 or len(df) < 2:
        return None
    x = df.columns[0]
    numeric = [c for c in df.columns[1:] if pd.api.types.is_numeric_dtype(df[c])]
    if not numeric:
        return None
    looks_like_date = df[x].astype(str).str.match(r"^\d{4}-\d{2}(-\d{2})?$").all()
    kind = "line" if looks_like_date else "bar"
    if kind == "bar" and len(df) > 30:
        return None
    return {"type": kind, "x": x, "y": numeric}


def _to_records(df: pd.DataFrame) -> list:
    return json.loads(df.to_json(orient="records", date_format="iso"))


def ask(question: str, llm: LLM) -> AskResult:
    result = AskResult(question=question.strip())
    if not result.question:
        result.error = "Please enter a question."
        return result

    schema = db.schema_text()
    prompt = f"Schema:\n{schema}\n\nQuestion: {result.question}\n\nSQL:"

    df = None
    last_error = ""
    for attempt in range(MAX_REPAIR_ATTEMPTS + 1):
        try:
            if attempt:
                prompt += f"\n\nYour previous query failed with: {last_error}\nWrite a corrected query."
            raw = llm.complete(SQL_SYSTEM, prompt)
            result.sql = validate_sql(raw)
            df = db.run_query(result.sql)
            break
        except UnsafeQueryError as e:
            result.error = f"Blocked for safety: {e}"
            return result
        except LLMError as e:
            result.error = str(e)
            return result
        except Exception as e:  # bad SQL (unknown column, syntax error, ...)
            last_error = str(e)
            result.error = f"The generated query failed: {last_error}"
    if df is None:
        return result

    result.error = None
    result.columns = list(df.columns)
    result.rows = _to_records(df)
    result.chart = suggest_chart(df)

    preview = df.head(20).to_string(index=False)
    try:
        result.answer = llm.complete(
            EXPLAIN_SYSTEM,
            f"Question: {result.question}\nSQL: {result.sql}\nResult:\n{preview}",
        ).strip()
    except LLMError:
        result.answer = f"Query returned {len(df)} row(s)."
    return result
