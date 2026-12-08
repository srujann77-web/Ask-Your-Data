"""Streamlit dashboard that talks to the FastAPI backend."""
import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Ask Your Data", page_icon="📊", layout="wide")
st.title("📊 Ask Your Data")
st.caption("Ask questions about your data in plain English. An LLM writes the SQL, a safety guard checks it, and you get the answer.")

if "history" not in st.session_state:
    st.session_state.history = []


def api(method, path, **kwargs):
    try:
        r = requests.request(method, f"{API_URL}{path}", timeout=120, **kwargs)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        st.error(f"Backend error: {e}")
        return None


# ---------- sidebar ----------
with st.sidebar:
    st.header("Data")
    up = st.file_uploader("Upload a CSV", type="csv")
    if up and st.button("Load file"):
        info = api("POST", "/upload", files={"file": (up.name, up.getvalue(), "text/csv")})
        if info:
            st.success(f"Loaded table `{info['table']}` ({info['rows']} rows)")
    schema = api("GET", "/schema")
    if schema:
        for table, cols in schema.items():
            with st.expander(f"Table: {table}", expanded=True):
                st.write(", ".join(f"`{c['name']}`" for c in cols))
    st.header("History")
    for item in reversed(st.session_state.history[-8:]):
        st.write("• " + item["question"])

# ---------- main ----------
examples = ["Total revenue by region", "Monthly revenue trend", "Top 5 products by quantity sold"]
cols = st.columns(len(examples))
chosen = None
for col, ex in zip(cols, examples):
    if col.button(ex):
        chosen = ex

question = st.text_input("Your question", value=chosen or "", placeholder="e.g. Which category has the highest average discount?")

if st.button("Ask", type="primary") or chosen:
    if question.strip():
        with st.spinner("Thinking..."):
            res = api("POST", "/ask", json={"question": question})
        if res:
            st.session_state.history.append(res)
            if res.get("error"):
                st.warning(res["error"])
            if res.get("answer"):
                st.success(res["answer"])
            if res.get("rows"):
                df = pd.DataFrame(res["rows"])
                chart = res.get("chart")
                if chart:
                    plot = df.set_index(chart["x"])[chart["y"]]
                    (st.line_chart if chart["type"] == "line" else st.bar_chart)(plot)
                st.dataframe(df, use_container_width=True)
                                st.download_button("Download CSV", df.to_csv(index=False), "results.csv", "text/csv")
            if res.get("sql"):
                with st.expander("Generated SQL"):
                    st.code(res["sql"], language="sql")
    else:
        st.info("Type a question first.")
