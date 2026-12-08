"""SQL safety guard.

The LLM writes SQL, and LLM output must never be trusted. This module makes sure
only a single read-only SELECT statement can ever reach the database.
"""
import re


class UnsafeQueryError(ValueError):
    """Raised when generated SQL is not a single, read-only SELECT."""


BLOCKED_KEYWORDS = {
    "insert", "update", "delete", "drop", "alter", "create", "replace",
    "truncate", "attach", "detach", "pragma", "vacuum", "reindex",
    "grant", "revoke", "merge", "exec", "execute", "load_extension",
}

_FENCE = re.compile(r"^```(?:sql)?\s*|\s*```$", re.IGNORECASE)
_LINE_COMMENT = re.compile(r"--[^\n]*")
_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")


def _strip_fences(sql: str) -> str:
    return _FENCE.sub("", sql.strip()).strip()


def validate_sql(sql: str) -> str:
    """Return a cleaned, safe SELECT statement or raise UnsafeQueryError."""
    if not sql or not sql.strip():
        raise UnsafeQueryError("Empty query.")

    cleaned = _strip_fences(sql)
    cleaned = _BLOCK_COMMENT.sub(" ", cleaned)
    cleaned = _LINE_COMMENT.sub(" ", cleaned).strip()
    cleaned = cleaned.rstrip(";").strip()

    # Look at the query with string literals removed, so a value such as
    # WHERE note = 'please delete' is not mistaken for a DELETE statement.
    skeleton = _STRING_LITERAL.sub("''", cleaned)

    if ";" in skeleton:
        raise UnsafeQueryError("Only one statement is allowed.")

    first_word = skeleton.split(None, 1)[0].lower() if skeleton.split() else ""
    if first_word not in {"select", "with"}:
        raise UnsafeQueryError("Only SELECT queries are allowed.")

    words = set(re.findall(r"[a-zA-Z_]+", skeleton.lower()))
    bad = words & BLOCKED_KEYWORDS
    if bad:
        raise UnsafeQueryError(f"Blocked keyword(s): {', '.join(sorted(bad))}")

    return cleaned
