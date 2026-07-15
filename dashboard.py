from pathlib import Path

import streamlit as st

from homework import (
    DEFAULT_DB_PATH,
    duration_by_span,
    input_token_values,
    spans_dataframe,
    token_variation,
)


st.set_page_config(page_title="HW5 Trace Dashboard", layout="wide")
st.title("HW5 Trace Dashboard")

db_path = Path(DEFAULT_DB_PATH)

if not db_path.exists():
    st.info("Run `uv run python homework.py --exporter sqlite --reset-db --runs 4` first.")
    st.stop()

df = spans_dataframe(db_path)

if df.empty:
    st.info("No spans found in traces.db yet.")
    st.stop()

llm_spans = df[df["name"] == "llm"].copy()
tokens = input_token_values(df)
variation = token_variation(tokens)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total spans", len(df))
col2.metric("LLM calls", len(llm_spans))
col3.metric("Total cost", f"${llm_spans['cost'].fillna(0).sum():.6f}")
col4.metric("Avg LLM time", f"{llm_spans['duration_ms'].mean():.0f} ms")

st.subheader("Total Duration By Span")
duration_df = duration_by_span(df)
st.bar_chart(duration_df, x="name", y="duration_ms")

st.subheader("LLM Input Tokens")
if tokens:
    st.line_chart(llm_spans.reset_index(drop=True), y="input_tokens")
    st.write(
        {
            "input_tokens": tokens,
            "min": variation["min"],
            "max": variation["max"],
            "relative_range": variation["relative_range"],
        }
    )
else:
    st.write("No token attributes found on LLM spans yet.")

st.subheader("Raw Spans")
st.dataframe(df, use_container_width=True)
